"""Out-of-repo hidden holdout checklist generation & mathematical isolation guards.

Enforces strict information barrier between Stage 1-4 coding workers and Stage B/C evaluation:
- Visible goals checklist -> `<run_dir>/visible-seeds/visible-checklist.md` (safe for workers).
- Hidden holdout checklist -> `<afk_home>/holdouts/<repo_id>/<turn_id>/holdout-checklist.json`
  (`0o700` dir / `0o600` file), mathematically verified outside `worktree_path`, `repo.local_path`,
  and `run_dir`, and NEVER passed to Orchestrator or Stage 1-4 workers.
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    build_holdout_plan_json_schema,
    validate_holdout_plan_output,
)
from platodoom.afk.llm_runner import run_structured_control_plane_turn
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths
from platodoom.rsi.fs_utils import ensure_dir_cached, read_json_safe, write_atomic, write_atomic_json
from platodoom.rsi.git_gh import exec_cmd

_FORBIDDEN_HOLDOUT_FILENAMES = (
    "holdout-checklist.json",
    "holdout.json",
    ".holdout-checklist.json",
)
_SAFE_SEG_RE = re.compile(r"[^A-Za-z0-9._-]+")
_MAX_LEAK_SCAN_BYTES = 256 * 1024


class HoldoutIsolationError(RuntimeError):
    """Fail-fast breach raised if a hidden holdout path leaks into a worktree, repo, or visible text."""

    def __init__(
        self,
        message: str,
        *,
        holdout_path: Optional[str] = None,
        code: str = "HOLDOUT_ISOLATION_BREACH",
        leaking_paths: Optional[Sequence[str]] = None,
    ) -> None:
        super().__init__(message)
        self.holdout_path = holdout_path
        self.code = code
        self.leaking_paths = list(leaking_paths or ())


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _safe_seg(raw: str, fallback: str) -> str:
    cleaned = _SAFE_SEG_RE.sub("-", str(raw or "").strip()).strip("-")[:80]
    return cleaned or fallback


def _is_same_or_inside(candidate: Path | str, parent: Path | str) -> bool:
    cand_real = os.path.realpath(str(candidate))
    parent_real = os.path.realpath(str(parent))
    return cand_real == parent_real or cand_real.startswith(f"{parent_real}{os.sep}")


def resolve_holdout_dir(
    repo_id: str,
    turn_id: str,
    *,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    resolved = paths or resolve_afk_paths(env=env)
    return resolved.holdouts_dir / _safe_seg(repo_id, "repo") / _safe_seg(turn_id, "turn")


def resolve_holdout_path(
    repo_id: str,
    turn_id: str,
    *,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    return resolve_holdout_dir(repo_id, turn_id, paths=paths, env=env) / "holdout-checklist.json"


def assert_holdout_outside_repo(
    holdout_path: Path | str,
    worktree_path: Path | str,
    *,
    repo_local_path: Optional[Path | str] = None,
    run_dir: Optional[Path | str] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Proves via `os.path.realpath` that `holdout_path` lives inside `paths.holdouts_dir` and
    strictly outside `worktree_path`, `repo_local_path`, and `run_dir`."""
    resolved = paths or resolve_afk_paths()
    canon_holdout = os.path.realpath(str(Path(holdout_path).expanduser()))
    canon_holdouts_root = os.path.realpath(str(resolved.holdouts_dir))

    if not _is_same_or_inside(canon_holdout, canon_holdouts_root):
        raise HoldoutIsolationError(
            f"Holdout file '{canon_holdout}' must reside inside private holdouts_dir '{canon_holdouts_root}'",
            holdout_path=canon_holdout,
            code="HOLDOUT_OUTSIDE_PRIVATE_ROOT",
        )

    for label, forbidden_root in (
        ("worktree_path", worktree_path),
        ("repo_local_path", repo_local_path),
        ("run_dir", run_dir),
    ):
        if forbidden_root is None or not str(forbidden_root).strip():
            continue
        if _is_same_or_inside(canon_holdout, forbidden_root):
            raise HoldoutIsolationError(
                f"Holdout isolation breach: '{canon_holdout}' resolves inside {label} '{forbidden_root}'!",
                holdout_path=canon_holdout,
                code="HOLDOUT_INSIDE_CODING_TREE",
            )

    return {"ok": True, "canonical_holdout_path": canon_holdout}


def assert_visible_text_clean_of_holdout(
    text: str,
    holdout_path: Path | str,
    *,
    holdout_dir: Optional[Path | str] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Fail-fast guard ensuring coding-visible text never references hidden holdout paths."""
    body = str(text or "")
    needles: List[str] = []
    if holdout_path:
        hp = str(holdout_path)
        needles.append(hp)
        needles.append(os.path.realpath(hp))
        needles.append(str(Path(hp).parent))
    if holdout_dir:
        hd = str(holdout_dir)
        needles.append(hd)
        needles.append(os.path.realpath(hd))
    if paths is not None:
        needles.append(str(paths.holdouts_dir))
        needles.append(os.path.realpath(str(paths.holdouts_dir)))

    for needle in dict.fromkeys(n for n in needles if n and len(n) > 4):
        if needle in body:
            raise HoldoutIsolationError(
                f"Coding-visible text leaked private holdout path '{needle}'!",
                holdout_path=str(holdout_path),
                code="HOLDOUT_PATH_IN_VISIBLE_TEXT",
            )
    return {"ok": True}


def assert_no_holdout_leak_in_worktree(
    worktree_path: Path | str,
    *,
    holdout_path: Optional[Path | str] = None,
    holdout_id: Optional[str] = None,
    base_sha: Optional[str] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Scans git status and committed diff for any forbidden holdout file or leaked private path."""
    wt = Path(worktree_path).expanduser().resolve()
    candidates: List[str] = []

    st_res = exec_cmd(["git", "status", "--porcelain", "-uall"], cwd=str(wt), timeout_sec=10.0)
    if st_res.get("code") == 0:
        for line in str(st_res.get("stdout") or "").splitlines():
            if len(line) >= 4:
                rel = line[3:].strip()
                if " -> " in rel:
                    rel = rel.split(" -> ", 1)[1].strip()
                if rel:
                    candidates.append(rel)

    if base_sha:
        diff_res = exec_cmd(["git", "diff", "--name-only", f"{base_sha}..HEAD"], cwd=str(wt), timeout_sec=10.0)
        if diff_res.get("code") == 0:
            for line in str(diff_res.get("stdout") or "").splitlines():
                if line.strip():
                    candidates.append(line.strip())

    leaking: List[str] = []
    needles: List[str] = []
    if holdout_path:
        hp = str(holdout_path)
        needles.extend([hp, os.path.realpath(hp)])
    if holdout_id and len(str(holdout_id)) >= 8:
        needles.append(str(holdout_id))
    if paths is not None:
        needles.append(str(paths.holdouts_dir))

    for rel in dict.fromkeys(candidates):
        low = rel.replace("\\", "/").lower()
        base = os.path.basename(low)
        if base in _FORBIDDEN_HOLDOUT_FILENAMES or "/holdouts/" in f"/{low}":
            leaking.append(rel)
            continue
        fp = wt / rel
        if fp.is_file() and needles:
            try:
                if fp.stat().st_size <= _MAX_LEAK_SCAN_BYTES:
                    content = fp.read_text(encoding="utf-8", errors="ignore")
                    if any(n in content for n in needles if n):
                        leaking.append(rel)
            except OSError:
                continue

    if leaking:
        return {
            "ok": False,
            "leaking_paths": leaking,
            "reason": f"Holdout leak detected in worktree files: {', '.join(leaking)}",
        }
    return {"ok": True, "leaking_paths": [], "reason": None}


def _render_holdout_planner_prompt(
    *,
    repo: Mapping[str, Any],
    spec_path: Path | str,
    quality_contract: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    paths: AfkPaths,
) -> str:
    prompt_file = paths.control_plane_prompts_dir / "holdout-planner.md"
    template = prompt_file.read_text(encoding="utf-8")
    parsed_qc = quality_contract.get("parsed") if isinstance(quality_contract.get("parsed"), Mapping) else {}
    variables = {
        "{{REPO_ID}}": str(repo.get("id") or "repo"),
        "{{REPO_SLUG}}": str(repo.get("github_slug") or f"local/{repo.get('id') or 'repo'}"),
        "{{INTERFACE_TYPE}}": str(repo.get("interface_type") or "cli"),
        "{{WORKTREE_PATH}}": str(worktree_path),
        "{{RUN_DIR}}": str(run_dir),
        "{{SPEC_PATH}}": str(spec_path),
        "{{QUALITY_MD_PATH}}": str(quality_contract.get("quality_path") or Path(worktree_path) / "QUALITY.md"),
        "{{QUALITY_TIER}}": str(parsed_qc.get("quality_tier") or "production"),
    }
    rendered = template
    for k, v in variables.items():
        rendered = rendered.replace(k, v)
    return rendered


def generate_dual_checklists(
    *,
    repo: Mapping[str, Any],
    signal: Mapping[str, Any],
    triage: Optional[Mapping[str, Any]],
    spec_path: Path | str,
    quality_contract: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    turn_id: str,
    settings: Mapping[str, Any],
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs read-only `holdout-planner` and writes paired visible checklist + isolated hidden holdouts."""
    del signal, triage
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    repo_id = str(repo.get("id") or "repo")
    eff_run_dir = Path(run_dir).expanduser().resolve()
    eff_wt = Path(worktree_path).expanduser().resolve()

    holdout_dir = resolve_holdout_dir(repo_id, turn_id, paths=eff_paths)
    holdout_path = holdout_dir / "holdout-checklist.json"

    assert_holdout_outside_repo(
        holdout_path,
        eff_wt,
        repo_local_path=repo.get("local_path"),
        run_dir=eff_run_dir,
        paths=eff_paths,
    )

    prompt = _render_holdout_planner_prompt(
        repo=repo,
        spec_path=spec_path,
        quality_contract=quality_contract,
        worktree_path=eff_wt,
        run_dir=eff_run_dir,
        paths=eff_paths,
    )

    turn_res = run_structured_control_plane_turn(
        prompt=prompt,
        model="gemini-4-neon-high",
        role="holdout-planner",
        settings=settings,
        repo=repo,
        requires_vision=False,
        schema_obj=build_holdout_plan_json_schema(),
        validate_fn=validate_holdout_plan_output,
        add_dirs=(eff_wt, eff_run_dir),
        cwd=eff_wt,
        run_dir=eff_run_dir,
        allowed_mcp_servers=(),
        read_only=True,
        deny_shell=True,
        fail_on_read_only_violation=True,
        cancel_event=cancel_event,
        active_session=active_session,
        env=env,
        logger=logger,
        label="holdout-planner",
    )
    validated = turn_res["parsed"]

    # 1. Persist visible user checklist inside `run_dir/visible-seeds/` (verified clean of holdout paths)
    visible_dir = eff_run_dir / "visible-seeds"
    ensure_dir_cached(visible_dir)
    visible_path = visible_dir / "visible-checklist.md"
    vis_lines = [
        f"# Visible Acceptance Goals ({repo_id} / {turn_id})",
        "",
        "Implement and verify all user-facing goals below completely (zero stubs or shortcuts):",
        "",
        *[f"- [ ] {item}" for item in validated["visible_user_checklist"]],
        "",
    ]
    visible_md = "\n".join(vis_lines)
    assert_visible_text_clean_of_holdout(visible_md, holdout_path, holdout_dir=holdout_dir, paths=eff_paths)
    write_atomic(visible_path, visible_md, mode=0o600)

    # 2. Persist hidden holdouts strictly out-of-repo under `0o700` dir with `0o600` file
    ensure_dir_cached(holdout_dir)
    try:
        os.chmod(holdout_dir, 0o700)
    except OSError:
        pass

    holdout_doc = {
        "version": 1,
        "holdout_id": f"ho-{repo_id}-{turn_id}",
        "repo_id": repo_id,
        "turn_id": turn_id,
        "created_at": _utc_now_iso(),
        "visible_user_checklist": list(validated["visible_user_checklist"]),
        "holdout_scenarios": list(validated["holdout_scenarios"]),
    }
    write_atomic_json(holdout_path, holdout_doc, fsync_dir=True, mode=0o600)
    try:
        os.chmod(holdout_path, 0o600)
    except OSError:
        pass

    if logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[holdouts] Generated {len(holdout_doc['holdout_scenarios'])} hidden holdouts "
            f"out-of-repo at {holdout_path} (provider={turn_res['provider']})"
        )

    return {
        "visible_checklist_path": str(visible_path),
        "holdout_dir": str(holdout_dir),
        "holdout_path": str(holdout_path),
        "holdout_checklist": holdout_doc,
        "conversation_id": turn_res.get("conversation_id"),
        "provider": turn_res.get("provider"),
        "model_used": turn_res.get("model_used"),
        "session_dir": turn_res.get("session_dir"),
    }


def load_holdout_checklist(holdout_path: Path | str) -> Dict[str, Any]:
    raw = read_json_safe(Path(holdout_path))
    if not isinstance(raw, dict) or not isinstance(raw.get("holdout_scenarios"), list):
        raise HoldoutIsolationError(
            f"Missing or corrupt holdout checklist at '{holdout_path}'",
            holdout_path=str(holdout_path),
            code="HOLDOUT_UNREADABLE",
        )
    return raw


def append_holdout_regression_checks(
    holdout_path: Path | str,
    new_checks: Sequence[Mapping[str, Any]],
    round_num: int,
) -> Dict[str, Any]:
    """Atomically appends Judge-discovered regression checks as `H<next>` scenarios (`0o600`)."""
    doc = load_holdout_checklist(holdout_path)
    if not new_checks:
        return doc

    scenarios: List[Dict[str, Any]] = list(doc.get("holdout_scenarios") or [])
    max_num = 0
    existing_titles = {str(s.get("title") or "").strip().lower() for s in scenarios}
    for s in scenarios:
        m = re.match(r"^H(\d+)$", str(s.get("id") or ""))
        if m:
            max_num = max(max_num, int(m.group(1)))

    added = False
    for chk in new_checks:
        if not isinstance(chk, Mapping):
            continue
        title = str(chk.get("title") or "").strip()
        desc = str(chk.get("description") or "").strip()
        exp = str(chk.get("expected_outcome") or "").strip()
        if not title or not desc or not exp or title.lower() in existing_titles:
            continue
        max_num += 1
        existing_titles.add(title.lower())
        scenarios.append(
            {
                "id": f"H{max_num}",
                "category": "error_recovery",
                "title": title,
                "description": desc,
                "expected_outcome": exp,
                "applicable_surfaces": ["gui", "cli"],
                "discovered_in_round": int(round_num),
                "probe": {"kind": "manual_evidence", "gui_steps": [], "cli_commands": []},
            }
        )
        added = True

    if added:
        doc["holdout_scenarios"] = scenarios
        doc["updated_at"] = _utc_now_iso()
        write_atomic_json(Path(holdout_path), doc, fsync_dir=True, mode=0o600)
    return doc
