"""Authoritative AFK factory paths, 0600 secret vault helpers, and shared constants.

Strictly resolves user-global AFK storage under `~/.platodoom/afk/` (overrideable via
`PLATODOOM_AFK_HOME` or `AFK_HOME`) using `platodoom.config.resolve_user_platodoom_home`
so workspace-local `.platodoom/` never hijacks global factory state, and performs zero
reads or writes against `~/.rsi/` or external repositories.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, FrozenSet, Mapping, Optional, Tuple

from platodoom.config import resolve_user_platodoom_home
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic

AFK_STAGE_ROLES: Mapping[int, Tuple[str, ...]] = {
    1: (
        "codebase-mapper",
        "api-schema-mapper",
        "mcp-provisioner",
        "library-installer",
        "function-mapper",
        "spec-refiner",
    ),
    2: (
        "architecture-planner",
        "storage-planner",
        "stack-planner",
        "optimization-planner",
        "visual-planner",
    ),
    3: (
        "architecture-implementer",
        "storage-implementer",
        "stack-implementer",
        "optimization-implementer",
        "visual-implementer",
    ),
    4: (
        "visual-tester",
        "e2e-validator",
    ),
}

AFK_ALLOWED_ROLES: Tuple[str, ...] = tuple(
    role for stage in sorted(AFK_STAGE_ROLES.keys()) for role in AFK_STAGE_ROLES[stage]
)
AFK_ALLOWED_ROLE_SET: FrozenSet[str] = frozenset(AFK_ALLOWED_ROLES)

AFK_EXCLUDED_ROLES: FrozenSet[str] = frozenset(
    {
        "planning-coordinator",
        "implementation-coordinator",
        "verification-coordinator",
        "branch-merger",
        "unit-tester",
        "architecture-tester",
        "storage-tester",
        "stack-tester",
    }
)

AFK_MAX_AGENTS_LIMIT: int = 18
AFK_DEFAULT_MAX_PIPELINE_ITERATIONS: int = 1
AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND: int = 3

VALID_PROVIDER_MODES: FrozenSet[str] = frozenset({"platodoom-colab", "hybrid", "agy"})
DEFAULT_PROVIDER_MODE: str = "platodoom-colab"

VALID_FAILOVER_POLICIES: FrozenSet[str] = frozenset({"fail-fast", "queue", "fallback-agy"})
DEFAULT_FAILOVER_POLICY: str = "queue"
DEFAULT_PLATODOOM_MODEL: str = "active"

VALID_AGY_MODELS: FrozenSet[str] = frozenset(
    {
        "gemini-4-neon-xhigh",
        "gemini-4-neon-high",
        "gemini-4-neon-medium",
        "gemini-4-neon-low",
        "gemini-4-hydrogen-xhigh",
        "gemini-4-hydrogen-high",
        "gemini-4-hydrogen-medium",
        "gemini-4-hydrogen-low",
        "gemini-4-carbon-high",
        "gemini-4-carbon-medium",
        "gemini-4-carbon-low",
    }
)

_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class AfkPaths:
    afk_home: Path
    env_file: Path
    settings_path: Path
    repos_path: Path
    state_dir: Path
    runs_dir: Path
    logs_dir: Path
    holdouts_dir: Path
    worktrees_dir: Path
    afk_lock_path: Path
    afk_state_path: Path
    afk_runtime_pids_path: Path
    daemon_status_path: Path
    agy_usage_cache_path: Path
    event_queue_path: Path
    human_questions_path: Path
    suggestions_path: Path
    cli_version_cache_path: Path
    tools_turn_state_fallback_path: Path
    cloudflared_cred_path: Path
    cloudflared_config_path: Path
    cloudflared_cert_path: Path
    default_projects_dir: Path
    prompts_dir: Path
    control_plane_prompts_dir: Path
    role_prompts_dir: Path
    gh_bin: str
    cloudflared_bin: Optional[str]
    platodoom_user_home: Path


def _resolve_user_home_dir(env: Mapping[str, str]) -> Path:
    raw_home = str(env.get("HOME") or "").strip()
    if raw_home:
        return Path(raw_home).expanduser().resolve()
    return Path.home().resolve()


def resolve_afk_paths(env: Optional[Mapping[str, str]] = None) -> AfkPaths:
    """Resolves `~/.platodoom/afk/` paths with precedence:
    `PLATODOOM_AFK_HOME` > `AFK_HOME` > `resolve_user_platodoom_home(env) / 'afk'`.
    """
    eff_env: Mapping[str, str] = env if env is not None else os.environ
    platodoom_user_home = resolve_user_platodoom_home(env=eff_env)

    explicit_afk = str(
        eff_env.get("PLATODOOM_AFK_HOME") or eff_env.get("AFK_HOME") or ""
    ).strip()
    if explicit_afk:
        afk_home = Path(explicit_afk).expanduser().resolve()
    else:
        afk_home = (platodoom_user_home / "afk").resolve()

    state_dir = afk_home / "state"
    runs_dir = afk_home / "runs"
    logs_dir = afk_home / "logs"
    holdouts_dir = afk_home / "holdouts"
    worktrees_dir = afk_home / "worktrees"
    prompts_dir = (Path(__file__).resolve().parent / "prompts").resolve()
    control_plane_prompts_dir = prompts_dir / "control-plane"
    role_prompts_dir = prompts_dir / "roles"

    user_home = _resolve_user_home_dir(eff_env)
    explicit_projects = str(eff_env.get("PLATODOOM_AFK_PROJECTS_DIR") or "").strip()
    default_projects_dir = (
        Path(explicit_projects).expanduser().resolve()
        if explicit_projects
        else (user_home / "platodoom-projects").resolve()
    )

    explicit_cert = str(eff_env.get("PLATODOOM_CLOUDFLARED_CERT") or "").strip()
    cloudflared_cert_path = (
        Path(explicit_cert).expanduser().resolve()
        if explicit_cert
        else (user_home / ".cloudflared" / "cert.pem").resolve()
    )

    search_path = eff_env.get("PATH")
    gh_override = str(eff_env.get("GH_BIN") or "").strip()
    gh_bin = gh_override or (shutil.which("gh", path=search_path) or "gh")

    cf_override = str(eff_env.get("PLATODOOM_CLOUDFLARED_BIN") or "").strip()
    cloudflared_bin: Optional[str] = cf_override or shutil.which("cloudflared", path=search_path)

    return AfkPaths(
        afk_home=afk_home,
        env_file=afk_home / ".env",
        settings_path=afk_home / "settings.json",
        repos_path=afk_home / "repos.json",
        state_dir=state_dir,
        runs_dir=runs_dir,
        logs_dir=logs_dir,
        holdouts_dir=holdouts_dir,
        worktrees_dir=worktrees_dir,
        afk_lock_path=state_dir / "afk.lock",
        afk_state_path=state_dir / "afk-state.json",
        afk_runtime_pids_path=state_dir / "afk-runtime-pids.json",
        daemon_status_path=state_dir / "daemon-status.json",
        agy_usage_cache_path=state_dir / "agy-usage-cache.json",
        event_queue_path=state_dir / "event-queue.json",
        human_questions_path=state_dir / "human-questions.json",
        suggestions_path=state_dir / "suggestions.json",
        cli_version_cache_path=state_dir / "cli-version-cache.json",
        tools_turn_state_fallback_path=state_dir / "tools-turn-state.json",
        cloudflared_cred_path=afk_home / "cloudflared-webhook-creds.json",
        cloudflared_config_path=afk_home / "cloudflared-webhook.yml",
        cloudflared_cert_path=cloudflared_cert_path,
        default_projects_dir=default_projects_dir,
        prompts_dir=prompts_dir,
        control_plane_prompts_dir=control_plane_prompts_dir,
        role_prompts_dir=role_prompts_dir,
        gh_bin=gh_bin,
        cloudflared_bin=cloudflared_bin,
        platodoom_user_home=platodoom_user_home,
    )


def ensure_afk_layout(paths: Optional[AfkPaths] = None) -> AfkPaths:
    """Creates `~/.platodoom/afk/` and subdirectories with strict `0o700` permissions."""
    resolved = paths or resolve_afk_paths()
    for d in (
        resolved.afk_home,
        resolved.state_dir,
        resolved.runs_dir,
        resolved.logs_dir,
        resolved.holdouts_dir,
        resolved.worktrees_dir,
    ):
        ensure_dir_cached(d)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
    return resolved


def parse_dotenv_file(env_path: Path | str) -> Dict[str, str]:
    """Parses a `.env` file into key/value pairs without mutating `os.environ`."""
    p = Path(env_path)
    out: Dict[str, str] = {}
    try:
        raw_text = p.read_text(encoding="utf-8")
    except OSError:
        return out

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key or not _ENV_KEY_RE.match(key):
            continue
        if len(val) >= 2 and (
            (val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")
        ):
            val = val[1:-1]
        out[key] = val
    return out


def resolve_env_secret(
    key_name: str,
    env: Optional[Mapping[str, str]] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Optional[str]]:
    """Looks up `key_name` in process `env` first, then `<afk_home>/.env`.

    Returns `{"key": Optional[str], "source": Optional[str]}` and never logs raw values.
    """
    clean_key = str(key_name or "").strip()
    if not clean_key:
        return {"key": None, "source": None}
    eff_env: Mapping[str, str] = env if env is not None else os.environ
    env_val = str(eff_env.get(clean_key) or "").strip()
    if env_val:
        return {"key": env_val, "source": "env"}

    resolved = paths or resolve_afk_paths(env=eff_env)
    file_vars = parse_dotenv_file(resolved.env_file)
    file_val = str(file_vars.get(clean_key) or "").strip()
    if file_val:
        return {"key": file_val, "source": "afk_env_file"}
    return {"key": None, "source": None}


def _format_dotenv_value(value: str) -> str:
    clean = str(value).replace("\r", "").replace("\n", "")
    if not clean:
        return '""'
    if any(ch in clean for ch in (" ", "\t", "#", '"', "'", "$")):
        escaped = clean.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return clean


def upsert_afk_env_secret(
    key_name: str,
    value: str,
    *,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Atomically inserts or updates `key_name` in `<afk_home>/.env` with `0o600` mode."""
    clean_key = str(key_name or "").strip()
    if not _ENV_KEY_RE.match(clean_key):
        raise ValueError(f"Invalid .env secret key name: {clean_key!r}")
    resolved = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    env_path = resolved.env_file

    existing_lines: list[str] = []
    if env_path.is_file():
        try:
            existing_lines = env_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            existing_lines = []

    formatted_line = f"{clean_key}={_format_dotenv_value(value)}"
    replaced = False
    out_lines: list[str] = []
    for raw_line in existing_lines:
        stripped = raw_line.strip()
        candidate = stripped[7:].strip() if stripped.startswith("export ") else stripped
        if "=" in candidate and not stripped.startswith("#"):
            k = candidate.split("=", 1)[0].strip()
            if k == clean_key:
                if not replaced:
                    out_lines.append(formatted_line)
                    replaced = True
                continue
        out_lines.append(raw_line)

    if not replaced:
        out_lines.append(formatted_line)

    content = "\n".join(out_lines).rstrip("\n") + "\n"
    write_atomic(env_path, content, fsync_dir=True, mode=0o600)
    try:
        os.chmod(env_path, 0o600)
    except OSError:
        pass
    return env_path
