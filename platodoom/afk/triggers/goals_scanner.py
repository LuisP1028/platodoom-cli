"""Blob-SHA-cached committed `GOALS.md` proactive milestone scanner (`active` repos only)."""

from __future__ import annotations

import datetime as _dt
import hashlib
import re
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.git_gh import (
    git_get_blob_sha,
    git_show_file_at_ref,
    resolve_committed_scan_ref,
)

_CHECKBOX_RE = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(.+)$")


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def parse_goals_markdown(markdown: str) -> List[Dict[str, Any]]:
    """Extracts unchecked `- [ ] ...` milestones from `GOALS.md` ignoring fenced code blocks."""
    if not isinstance(markdown, str) or not markdown.strip():
        return []
    milestones: List[Dict[str, Any]] = []
    in_fence = False
    current_heading = ""
    for line_no, raw_line in enumerate(markdown.splitlines(), start=1):
        trimmed = raw_line.strip()
        if trimmed.startswith("```") or trimmed.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if trimmed.startswith("#"):
            current_heading = trimmed.lstrip("#").strip()
            continue
        m = _CHECKBOX_RE.match(raw_line)
        if m:
            checked = m.group(1).lower() == "x"
            text = m.group(2).strip()
            if not checked and text:
                key_hash = hashlib.sha256(f"{current_heading}|{text}".encode("utf-8")).hexdigest()[:12]
                milestones.append(
                    {
                        "id": key_hash,
                        "text": text,
                        "section": current_heading or None,
                        "line": line_no,
                    }
                )
    return milestones


def scan_goals_trigger(
    repo: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Scans committed `GOALS.md` for `active` repos only using blob-SHA short-circuiting."""
    if not isinstance(repo, Mapping) or repo.get("mode") != "active":
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    repo_id = str(repo.get("id") or "")
    goals_path = str(repo.get("goals_path") or "GOALS.md").strip()
    scan = resolve_committed_scan_ref(repo)
    if not scan:
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    ref = scan["ref"]
    blob_sha = git_get_blob_sha(repo["local_path"], ref, goals_path)
    if not blob_sha:
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    cached_entry = ((state.get("file_blob_sha_by_repo") or {}).get(repo_id) or {}).get("goals")
    used_cache = False
    if (
        isinstance(cached_entry, Mapping)
        and cached_entry.get("blob_sha") == blob_sha
        and isinstance(cached_entry.get("milestones"), list)
    ):
        milestones = list(cached_entry["milestones"])
        used_cache = True
    else:
        raw_md = git_show_file_at_ref(repo["local_path"], ref, goals_path) or ""
        milestones = parse_goals_markdown(raw_md)

    completed_set = set((state.get("completed_goals_by_repo") or {}).get(repo_id) or [])
    now = now_iso or _utc_now_iso()
    signals: List[Dict[str, Any]] = []
    for item in milestones:
        gid = str(item.get("id") or "")
        if not gid or gid in completed_set:
            continue
        signals.append(
            {
                "signal_id": f"goal:{repo_id}:{gid}",
                "repo_id": repo_id,
                "source_type": "goal-milestone",
                "priority_tier": 2,
                "priority_subrank": 1,
                "summary": f"Goal milestone ({repo_id}): {item['text']}",
                "raw_evidence_paths": [goals_path],
                "metadata": {
                    "goal_id": gid,
                    "goal_text": item["text"],
                    "section": item.get("section"),
                    "goals_path": goals_path,
                    "blob_sha": blob_sha,
                },
                "discovered_at": now,
            }
        )
        break  # Emit next pending milestone cleanly

    return {
        "signals": signals,
        "blob_sha": blob_sha,
        "cached": used_cache,
        "cache_entry": {"blob_sha": blob_sha, "milestones": milestones},
    }
