"""Cadence- and commit-change-gated proactive Exploratory QA trigger scheduler."""

from __future__ import annotations

import datetime as _dt
import time
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.git_gh import git_list_tree_at_ref, resolve_committed_scan_ref

_NON_BOOTSTRAP_FILES = frozenset({"readme.md", "quality.md", ".gitignore", "license", "goals.md", "afk_queue.md"})


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def has_bootstrapped_project_in_git(
    repo: Mapping[str, Any],
    head_ref: str,
    state: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Returns True if the committed repository has real source files beyond bootstrap scaffolding."""
    repo_path = str(repo.get("local_path") or "").strip()
    if not repo_path or not head_ref:
        return False
    _, entries = git_list_tree_at_ref(repo_path, head_ref, "")
    specs_dir = str(repo.get("specs_dir") or "specs").strip().strip("/")
    for e in entries:
        if e.get("type") != "blob":
            continue
        p = str(e.get("path") or "").strip()
        pl = p.lower()
        if pl in _NON_BOOTSTRAP_FILES:
            continue
        if specs_dir and (pl == specs_dir.lower() or pl.startswith(f"{specs_dir.lower()}/")):
            continue
        return True
    return False


def scan_exploratory_qa_trigger(
    repo: Mapping[str, Any],
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_ms: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Emits an `exploratory-qa` Priority 2 signal ONLY when repo is `active`, `suggestions_enabled=True`,
    bootstrapped in git, cadence has elapsed, and (if required) HEAD SHA changed since last QA run.
    """
    if not isinstance(repo, Mapping):
        return []
    if repo.get("mode") != "active" or repo.get("suggestions_enabled") is not True:
        return []

    repo_id = str(repo.get("id") or "")
    scan = resolve_committed_scan_ref(repo)
    if not scan:
        return []
    head_ref, head_sha = scan["ref"], scan["sha"]

    if not has_bootstrapped_project_in_git(repo, head_ref, state):
        return []

    sched = settings.get("scheduling") if isinstance(settings.get("scheduling"), Mapping) else {}
    cadence_hours = float(sched.get("exploratory_qa_cadence_hours") or 24.0)
    require_new_commit = bool(sched.get("exploratory_qa_require_new_commit", True))
    cur_ms = float(now_ms) if now_ms is not None else time.time() * 1000.0

    last_info = (state.get("exploratory_qa_last_run_by_repo") or {}).get(repo_id)
    if isinstance(last_info, Mapping):
        last_ts = last_info.get("ran_at_ms")
        last_sha = last_info.get("head_sha")
        if isinstance(last_ts, (int, float)) and (cur_ms - float(last_ts)) < (cadence_hours * 3_600_000.0):
            return []
        if require_new_commit and last_sha and str(last_sha) == head_sha:
            return []

    return [
        {
            "signal_id": f"exploratory-qa:{repo_id}:{head_sha[:12]}",
            "repo_id": repo_id,
            "source_type": "exploratory-qa",
            "priority_tier": 2,
            "priority_subrank": 2,
            "summary": f"Exploratory QA pass ({repo_id} @ {head_sha[:8]})",
            "raw_evidence_paths": [],
            "metadata": {
                "head_ref": head_ref,
                "head_sha": head_sha,
            },
            "discovered_at": _utc_now_iso(),
        }
    ]
