"""Deterministic Step 3 write-surface guardrails before git commit, push, or PR creation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from platodoom.rsi.config import is_allowed_worktree_rel_path
from platodoom.rsi.git_gh import inspect_worktree_diff


class GuardrailViolationError(RuntimeError):
    """Raised when Step 3 edits violate the minimal markdown write-surface boundary."""

    def __init__(
        self,
        violations: Sequence[str],
        preserved_worktrees: Optional[Mapping[str, Path | str]] = None,
    ) -> None:
        items = [str(v) for v in violations] if not isinstance(violations, str) else [violations]
        plural = "" if len(items) == 1 else "s"
        joined = "\n- ".join(items)
        super().__init__(
            f"Step 3 write-surface guard rejected worktree edits ({len(items)} violation{plural}):\n- {joined}"
        )
        self.violations: List[str] = items
        self.preserved_worktrees: Dict[str, Path] = {
            str(k): Path(v) for k, v in (preserved_worktrees or {}).items()
        }


def verify_worktree_edits(
    *,
    repo_key: str,
    worktree_path: Path | str,
    base_sha: str,
) -> Dict[str, Any]:
    """
    Minimal write-surface guard:
    Verifies every added, modified, deleted, renamed, or untracked path in the isolated
    worktree falls strictly inside the permitted markdown write surface for `repo_key`.
    """
    diff_info = inspect_worktree_diff(worktree_path, base_sha)
    changed_files: List[Dict[str, str]] = list(diff_info["changed_files"])
    full_patch: str = str(diff_info["full_patch"])
    violations: List[str] = []

    for change in changed_files:
        rel_path = str(change.get("rel_path") or "")
        status = str(change.get("status") or "M")
        allowed, reason = is_allowed_worktree_rel_path(repo_key, rel_path)
        if not allowed:
            violations.append(
                f"[{repo_key}] Disallowed path '{rel_path}' (status={status}): {reason}"
            )

    return {
        "ok": len(violations) == 0,
        "changed_files": changed_files,
        "full_patch": full_patch,
        "violations": violations,
    }
