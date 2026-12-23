"""Blob-SHA-cached committed `AFK_QUEUE.md` manual queue scanner (`active` + `maintenance`)."""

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
_BULLET_RE = re.compile(r"^\s*[-*+]\s+(.+)$")


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def parse_manual_queue_markdown(markdown: str) -> List[Dict[str, Any]]:
    """Extracts unchecked tasks from `AFK_QUEUE.md`."""
    if not isinstance(markdown, str) or not markdown.strip():
        return []
    items: List[Dict[str, Any]] = []
    in_fence = False
    for line_no, raw_line in enumerate(markdown.splitlines(), start=1):
        trimmed = raw_line.strip()
        if trimmed.startswith("```") or trimmed.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence or not trimmed or trimmed.startswith("#"):
            continue
        m_cb = _CHECKBOX_RE.match(raw_line)
        if m_cb:
            if m_cb.group(1).lower() == "x":
                continue
            text = m_cb.group(2).strip()
        else:
            m_b = _BULLET_RE.match(raw_line)
            if not m_b:
                continue
            text = m_b.group(1).strip()
        if not text:
            continue
        item_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
        items.append({"hash": item_hash, "text": text, "line": line_no})
    return items


def scan_manual_queue_trigger(
    repo: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Scans committed `AFK_QUEUE.md` using blob-SHA caching."""
    if not isinstance(repo, Mapping) or repo.get("mode") not in ("active", "maintenance"):
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    repo_id = str(repo.get("id") or "")
    queue_path = str(repo.get("manual_queue_path") or "AFK_QUEUE.md").strip()
    scan = resolve_committed_scan_ref(repo)
    if not scan:
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    ref = scan["ref"]
    blob_sha = git_get_blob_sha(repo["local_path"], ref, queue_path)
    if not blob_sha:
        return {"signals": [], "blob_sha": None, "cached": False, "cache_entry": None}

    cached_entry = ((state.get("file_blob_sha_by_repo") or {}).get(repo_id) or {}).get("manual_queue")
    used_cache = False
    if (
        isinstance(cached_entry, Mapping)
        and cached_entry.get("blob_sha") == blob_sha
        and isinstance(cached_entry.get("items"), list)
    ):
        items = list(cached_entry["items"])
        used_cache = True
    else:
        raw_md = git_show_file_at_ref(repo["local_path"], ref, queue_path) or ""
        items = parse_manual_queue_markdown(raw_md)

    processed = set((state.get("processed_queue_hashes_by_repo") or {}).get(repo_id) or [])
    now = now_iso or _utc_now_iso()
    signals: List[Dict[str, Any]] = []

    for item in items:
        h = str(item.get("hash") or "")
        if not h or h in processed:
            continue
        signals.append(
            {
                "signal_id": f"manual-queue:{repo_id}:{h}",
                "repo_id": repo_id,
                "source_type": "manual-queue",
                "priority_tier": 1,
                "priority_subrank": 5,
                "summary": f"Manual queue ({repo_id}): {item['text']}",
                "raw_evidence_paths": [queue_path],
                "metadata": {
                    "item_hash": h,
                    "item_text": item["text"],
                    "manual_queue_path": queue_path,
                    "blob_sha": blob_sha,
                },
                "discovered_at": now,
            }
        )

    return {
        "signals": signals,
        "blob_sha": blob_sha,
        "cached": used_cache,
        "cache_entry": {"blob_sha": blob_sha, "items": items},
    }
