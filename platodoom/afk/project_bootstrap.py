"""Transactional phone-driven project creation (`/new`, `new project:`).

Creates a real local `main`-branch git repository with starter `QUALITY.md`,
`specs/001-initial-build.md`, and `.gitignore`, enrolls it atomically into `repos.json`,
optionally creates a private GitHub repository + webhook (cleanly degrading to local-only
mode when `gh` is unauthenticated), and enqueues the initial v1 build in `EventQueue`.
Rolls back the local directory cleanly on any failure prior to enrollment.
"""

from __future__ import annotations

import datetime as _dt
import re
import shutil
import time
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

from platodoom.afk.config_schema import append_enrolled_repo, load_and_validate_repos
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import (
    check_gh_auth_detailed,
    check_github_repo_exists,
    create_private_github_repo,
    git_get_blob_sha,
)
from platodoom.afk.paths import AFK_MAX_AGENTS_LIMIT, resolve_afk_paths
from platodoom.afk.webhook_server import sync_single_repo_webhook
from platodoom.rsi.fs_utils import write_atomic
from platodoom.rsi.git_gh import exec_cmd

STARTER_QUALITY_MD = """# Project Quality Contract (`QUALITY.md`)

## Core Standards
- Deliver complete, end-to-end working software directly satisfying every user requirement.
- Fail fast on invalid input or missing prerequisites; never swallow exceptions or ship hollow stubs.
- Keep all automated tests deterministic, fast, and verified against live runtime execution.
- Keep user interfaces clean, responsive, and free of console errors or uncaught runtime exceptions.

## Verification Requirements
- All automated test suites and verification commands must pass cleanly before stacking commits.
- Never commit secrets, `.env` files, or transient build/log artifacts.
"""

_DEFAULT_GITIGNORE = """node_modules/
.env
.env.local
.DS_Store
__pycache__/
*.pyc
.venv/
dist/
build/
coverage/
*.log
"""

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "for",
        "with",
        "and",
        "or",
        "to",
        "of",
        "in",
        "on",
        "that",
        "this",
        "build",
        "create",
        "make",
        "new",
        "project",
        "app",
        "application",
        "tool",
        "my",
        "please",
        "simple",
    }
)
_CLI_HINT_RE = re.compile(
    r"\b(?:cli|command[- ]line|terminal|daemon|script|worker|cron|scraper|pipeline|"
    r"backend api|rest api|mcp server|library|npm package|python package)\b",
    re.IGNORECASE,
)
_GUI_HINT_RE = re.compile(
    r"\b(?:web|ui|gui|dashboard|tracker|website|landing page|frontend|react|next\.js|"
    r"svelte|vue|canvas|game|3d|three\.js|mobile|ios|editor|viewer|calendar|budget|notes|todo|kanban)\b",
    re.IGNORECASE,
)


class ProjectBootstrapError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "PROJECT_BOOTSTRAP_FAILED",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details = details


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def derive_repo_slug(description: str, explicit_name: Optional[str] = None) -> str:
    """Derives a clean kebab-case slug (`<= 36` chars)."""
    if isinstance(explicit_name, str) and explicit_name.strip():
        cleaned = re.sub(r"[^a-z0-9]+", "-", explicit_name.strip().lower()).strip("-")[:36].rstrip("-")
        if not cleaned or not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", cleaned):
            raise ProjectBootstrapError(
                f"Invalid project name '{explicit_name}'. Use letters, numbers, and hyphens.",
                code="INVALID_NAME",
            )
        return cleaned

    raw_desc = str(description or "").strip()
    if not raw_desc:
        raise ProjectBootstrapError(
            "Please provide a project description or name.",
            code="INVALID_DESCRIPTION",
        )

    tokens = [
        t.strip()
        for t in re.split(r"[\s-]+", re.sub(r"[^a-z0-9\s-]+", " ", raw_desc.lower()))
        if len(t.strip()) >= 2
    ]
    meaningful = [t for t in tokens if t not in _STOP_WORDS]
    chosen = (meaningful if len(meaningful) >= 2 else tokens)[:4]
    slug = re.sub(r"-+", "-", "-".join(chosen)).strip("-")[:36].rstrip("-")
    if not slug or not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", slug):
        slug = f"project-{int(time.time()) % 1000000}"
    return slug


def infer_interface_type(description: str, default_type: str = "gui") -> str:
    text = str(description or "")
    has_cli = bool(_CLI_HINT_RE.search(text))
    has_gui = bool(_GUI_HINT_RE.search(text))
    if has_cli and not has_gui:
        return "cli"
    if has_gui and not has_cli:
        return "gui"
    return "cli" if default_type == "cli" else "gui"


def build_initial_spec_markdown(
    slug: str,
    description: str,
    created_at_iso: Optional[str] = None,
) -> str:
    created = created_at_iso or _utc_now_iso()
    verbatim = str(description or "").strip()
    return "\n".join(
        [
            "---",
            f'title: "Initial Build — {slug}"',
            "status: ready",
            "source: telegram-new-project",
            f'created_at: "{created}"',
            "---",
            "",
            f"# Initial Build Specification: {slug}",
            "",
            "## Operator Request (Verbatim)",
            "",
            verbatim,
            "",
            "## Acceptance & Verification",
            "",
            "- Implement a complete, working v1 directly satisfying the operator's request above.",
            "- Include automated tests and a clear way to run and verify the application locally.",
            "- Honor the repository's `QUALITY.md` standards and keep all work cleanly stacked on the AFK integration branch.",
            "",
        ]
    )


def _git_must(args: Sequence[str], cwd: Path) -> str:
    res = exec_cmd(["git", *args], cwd=str(cwd), timeout_sec=15.0)
    if res.get("code") != 0:
        raise ProjectBootstrapError(
            f"git {' '.join(args)} failed: {str(res.get('stderr') or res.get('stdout') or '').strip()[:300]}",
            code="GIT_INIT_FAILED",
        )
    return str(res.get("stdout") or "").strip()


def create_and_bootstrap_project_from_telegram(
    *,
    description: str,
    explicit_name: Optional[str] = None,
    max_agents: Optional[int] = None,
    settings: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    gh_user: Optional[str] = None,
    allow_local_only_fallback: bool = True,
    tunnel_config: Optional[Mapping[str, Any]] = None,
    webhook_secret: Optional[str] = None,
    event_queue: Optional[EventQueue] = None,
    local_watchers: Any = None,
    on_repo_enrolled: Optional[Callable[[Dict[str, Any]], Any]] = None,
    on_webhook_synced: Optional[Callable[[Dict[str, Any]], Any]] = None,
    logger: Any = None,
    repos_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    queue_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Transactionally creates & enrolls a new project repo (private GitHub if authed, else clean local-only)."""
    clean_desc = str(description or "").strip()
    if len(clean_desc) < 3:
        raise ProjectBootstrapError(
            "Please include a short description of what to build (e.g., `new project: minimalist cli tool`).",
            code="INVALID_DESCRIPTION",
        )

    norm_max_agents: Optional[int] = None
    if max_agents is not None:
        if not isinstance(max_agents, int) or isinstance(max_agents, bool) or not (1 <= max_agents <= AFK_MAX_AGENTS_LIMIT):
            raise ProjectBootstrapError(
                f"Invalid max_agents '{max_agents}': must be an integer between 1 and {AFK_MAX_AGENTS_LIMIT}.",
                code="INVALID_MAX_AGENTS",
            )
        norm_max_agents = max_agents

    paths = resolve_afk_paths(env=env)
    eff_repos_path = Path(repos_path).expanduser().resolve() if repos_path else paths.repos_path

    # Check GitHub auth cleanly (never hard-fails when allow_local_only_fallback=True!)
    owner: Optional[str] = gh_user.strip() if isinstance(gh_user, str) and gh_user.strip() else None
    github_mode = "remote"
    if not owner:
        auth = check_gh_auth_detailed(gh_bin=paths.gh_bin)
        if auth.get("ok") and auth.get("username"):
            owner = str(auth["username"]).strip()
        elif allow_local_only_fallback:
            owner = None
            github_mode = "local_only"
        else:
            raise ProjectBootstrapError(
                f"GitHub CLI is not authenticated ({auth.get('detail')}). Run `gh auth login` first.",
                code="GITHUB_AUTH_FAILED",
            )

    projects_cfg = settings.get("projects") if isinstance(settings.get("projects"), Mapping) else {}
    projects_dir = Path(
        str(projects_cfg.get("default_projects_dir") or paths.default_projects_dir)
    ).expanduser().resolve()
    projects_dir.mkdir(parents=True, exist_ok=True)

    disk_repos: Sequence[Mapping[str, Any]] = ()
    try:
        disk_repos = load_and_validate_repos(eff_repos_path, check_paths_exist=False).get("repos") or ()
    except Exception:
        disk_repos = ()

    enrolled_ids = {
        str(r.get("id"))
        for r in [*repos, *disk_repos]
        if isinstance(r, Mapping) and r.get("id")
    }

    base_slug = derive_repo_slug(clean_desc, explicit_name)
    slug = base_slug
    local_path = projects_dir / slug
    if local_path.exists() or slug in enrolled_ids:
        if explicit_name:
            raise ProjectBootstrapError(
                f"Project '{slug}' already exists at '{local_path}' or is already enrolled.",
                code="PROJECT_COLLISION",
            )
        for suffix in range(2, 50):
            cand = f"{base_slug[:32]}-{suffix}"
            if not (projects_dir / cand).exists() and cand not in enrolled_ids:
                slug = cand
                local_path = projects_dir / slug
                break
        else:
            raise ProjectBootstrapError(
                f"Unable to allocate unique directory under '{projects_dir}' for '{base_slug}'.",
                code="PROJECT_COLLISION",
            )

    github_slug: Optional[str] = f"{owner}/{slug}" if owner else None
    if github_slug and check_github_repo_exists(github_slug, gh_bin=paths.gh_bin):
        if explicit_name:
            raise ProjectBootstrapError(
                f"GitHub repository '{github_slug}' already exists.",
                code="GITHUB_COLLISION",
            )
        github_slug = None
        github_mode = "local_only"

    default_iface = str(projects_cfg.get("default_interface_type") or "gui")
    interface_type = infer_interface_type(clean_desc, default_type=default_iface)
    now_iso = _utc_now_iso()
    created_dir = False
    enrolled_ok = False

    try:
        local_path.mkdir(parents=True, exist_ok=False)
        created_dir = True

        # Initialize `main` branch cleanly across all git versions
        init_res = exec_cmd(["git", "init", "-b", "main"], cwd=str(local_path), timeout_sec=10.0)
        if init_res.get("code") != 0:
            _git_must(["init"], local_path)
            _git_must(["checkout", "-b", "main"], local_path)

        # Ensure commit author identity exists in isolated environments
        for cfg_k, cfg_v in (
            ("user.name", "PlatoDoom AFK Factory"),
            ("user.email", "afk-factory@local.invalid"),
        ):
            chk = exec_cmd(["git", "config", "--get", cfg_k], cwd=str(local_path), timeout_sec=5.0)
            if chk.get("code") != 0 or not str(chk.get("stdout") or "").strip():
                _git_must(["config", cfg_k, cfg_v], local_path)

        write_atomic(local_path / ".gitignore", _DEFAULT_GITIGNORE, mode=0o644)
        write_atomic(local_path / "QUALITY.md", STARTER_QUALITY_MD, mode=0o644)
        spec_rel = "specs/001-initial-build.md"
        write_atomic(
            local_path / spec_rel,
            build_initial_spec_markdown(slug, clean_desc, created_at_iso=now_iso),
            mode=0o644,
        )

        _git_must(["add", ".gitignore", "QUALITY.md", spec_rel], local_path)
        _git_must(["commit", "-m", f"chore: bootstrap {slug} initial spec and QUALITY.md"], local_path)
        spec_sha = git_get_blob_sha(local_path, "main", spec_rel) or "initial"

        github_url: Optional[str] = None
        webhook_status = "skipped_no_github"
        if github_slug:
            created_gh = create_private_github_repo(
                github_slug,
                description=clean_desc[:200],
                gh_bin=paths.gh_bin,
            )
            github_url = created_gh.get("url")
            _git_must(["remote", "add", "origin", f"https://github.com/{github_slug}.git"], local_path)
            _git_must(["push", "-u", "origin", "main"], local_path)

        repo_entry: Dict[str, Any] = {
            "id": slug,
            "local_path": str(local_path),
            "github_slug": github_slug,
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
            "interface_type": interface_type,
            "runtime": {
                "bootstrap": True,
                "supports_ephemeral_port": True,
            },
            "goals_path": "GOALS.md",
            "manual_queue_path": "AFK_QUEUE.md",
            "specs_dir": "specs",
            "quality_path": "QUALITY.md",
            "suggestions_enabled": False,
            "chores": [],
        }
        if norm_max_agents is not None:
            repo_entry["max_agents"] = norm_max_agents

        updated_registry = append_enrolled_repo(
            repo_entry,
            repos_path=eff_repos_path,
            check_paths_exist=True,
            validate_catalog=False,
            paths=paths,
        )
        enrolled_ok = True

        if github_slug and tunnel_config and tunnel_config.get("webhook_hostname") and webhook_secret:
            try:
                wh_res = sync_single_repo_webhook(
                    repo_entry,
                    tunnel_config=tunnel_config,
                    webhook_secret=webhook_secret,
                    state_path=state_path,
                    gh_bin=paths.gh_bin,
                )
                webhook_status = str(wh_res.get("status") or "synced")
                if callable(on_webhook_synced):
                    on_webhook_synced(wh_res)
            except Exception as exc:
                webhook_status = f"error:{exc}"
        elif github_slug:
            webhook_status = "skipped_unconfigured_tunnel"

        if local_watchers is not None and hasattr(local_watchers, "sync_repos"):
            try:
                local_watchers.sync_repos(updated_registry["repos"])
            except Exception:
                pass
        if callable(on_repo_enrolled):
            on_repo_enrolled(repo_entry)

        signal_id = f"human-spec:{slug}:{spec_rel}@{spec_sha[:12]}"
        queue = event_queue or EventQueue(
            queue_path=queue_path or paths.event_queue_path,
            state_path=state_path or paths.afk_state_path,
        )
        enqueued = queue.enqueue(
            {
                "kind": "work_signal",
                "dedupe_key": signal_id,
                "priority": EVENT_PRIORITIES["telegram_task"],
                "repo_id": slug,
                "source": "telegram-new-project",
                "signal": {
                    "signal_id": signal_id,
                    "repo_id": slug,
                    "source_type": "human-spec",
                    "priority_tier": 1,
                    "priority_subrank": 3,
                    "summary": f"Initial build ({slug}): {clean_desc[:140]}",
                    "raw_evidence_paths": [spec_rel],
                    "metadata": {
                        "spec_path": spec_rel,
                        "spec_content_hash": spec_sha,
                        "bootstrap_new_project": True,
                        "max_agents": norm_max_agents,
                    },
                    "discovered_at": now_iso,
                },
            }
        )

        return {
            "ok": True,
            "slug": slug,
            "local_path": str(local_path),
            "github_slug": github_slug,
            "github_url": github_url,
            "github_mode": github_mode,
            "interface_type": interface_type,
            "max_agents": norm_max_agents,
            "spec_path": spec_rel,
            "webhook_status": webhook_status,
            "repo": repo_entry,
            "enqueued": enqueued,
        }
    except Exception:
        if created_dir and not enrolled_ok and local_path.exists():
            shutil.rmtree(local_path, ignore_errors=True)
        raise
