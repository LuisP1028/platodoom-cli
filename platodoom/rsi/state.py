"""Atomic, cross-process & cross-thread synchronized `watermark.json` state management.

Uses a two-tier pessimistic mutex (`threading.RLock` + POSIX `fcntl.flock(LOCK_EX)` on
`~/.rsi/state/.watermark.lock`) wrapping Read -> Normalize -> Set-Union Merge -> Atomic Write.
"""

from __future__ import annotations

import fcntl
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Sequence, Set

from .config import RsiPaths, resolve_rsi_paths
from .fs_utils import ensure_dir_cached, read_json_safe, to_sqlite_utc_now, write_atomic_json

_STATE_RLOCK = threading.RLock()


def _dedupe_str_list(raw_list: Any) -> list[str]:
    if not isinstance(raw_list, list):
        return []
    seen: Set[str] = set()
    out: list[str] = []
    for item in raw_list:
        if isinstance(item, str) and item:
            if item not in seen:
                seen.add(item)
                out.append(item)
    return out


def normalize_watermark_shape(raw: Any) -> Dict[str, Any]:
    """Normalizes loaded `watermark.json` dict into exact `myCastle` key order and types."""
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "last_run_at": None,
            "last_run_id": None,
            "scored_ids": [],
            "rsi_internal_ids": [],
        }
    version = raw.get("version")
    last_run_at = raw.get("last_run_at")
    last_run_id = raw.get("last_run_id")
    return {
        "version": version if isinstance(version, (int, float)) and not isinstance(version, bool) else 1,
        "last_run_at": last_run_at if isinstance(last_run_at, str) else None,
        "last_run_id": last_run_id if isinstance(last_run_id, str) else None,
        "scored_ids": _dedupe_str_list(raw.get("scored_ids")),
        "rsi_internal_ids": _dedupe_str_list(raw.get("rsi_internal_ids")),
    }


@contextmanager
def _watermark_mutex(paths: RsiPaths) -> Iterator[None]:
    """Acquires in-process `RLock` and cross-process exclusive `flock` on `.watermark.lock`."""
    with _STATE_RLOCK:
        ensure_dir_cached(paths.state_dir)
        lock_path: Path = paths.watermark_lock_path
        with open(lock_path, "a+", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def load_watermark(paths: Optional[RsiPaths] = None) -> Dict[str, Any]:
    """Loads `watermark.json` under the state lock and returns `raw`, `scored_set`, and `internal_set`."""
    resolved = paths or resolve_rsi_paths()
    with _STATE_RLOCK:
        loaded = read_json_safe(resolved.watermark_path)
        raw = normalize_watermark_shape(loaded)
        return {
            "raw": raw,
            "scored_set": set(raw["scored_ids"]),
            "internal_set": set(raw["rsi_internal_ids"]),
        }


def register_rsi_internal_id(
    conversation_id: str,
    paths: Optional[RsiPaths] = None,
) -> None:
    """Idempotently appends `conversation_id` to `watermark.json:rsi_internal_ids`."""
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        return
    clean_id = conversation_id.strip()
    resolved = paths or resolve_rsi_paths()
    with _watermark_mutex(resolved):
        state = normalize_watermark_shape(read_json_safe(resolved.watermark_path))
        if clean_id in state["rsi_internal_ids"]:
            return
        state["rsi_internal_ids"].append(clean_id)
        write_atomic_json(resolved.watermark_path, state, fsync_dir=True)


def commit_scored_sessions(
    run_id: str,
    completed_session_ids: Sequence[str],
    no_watermark: bool = False,
    advance_last_run: bool = True,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Merges completed session IDs into `watermark.json:scored_ids` and conditionally advances `last_run_*`."""
    resolved = paths or resolve_rsi_paths()
    with _watermark_mutex(resolved):
        state = normalize_watermark_shape(read_json_safe(resolved.watermark_path))
        if no_watermark:
            return state
        merged: list[str] = list(state["scored_ids"])
        seen: Set[str] = set(merged)
        for sid in completed_session_ids or ():
            if isinstance(sid, str):
                clean = sid.strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    merged.append(clean)
        state["scored_ids"] = merged
        if advance_last_run:
            if isinstance(run_id, str) and run_id.strip():
                state["last_run_id"] = run_id.strip()
            state["last_run_at"] = to_sqlite_utc_now()
        write_atomic_json(resolved.watermark_path, state, fsync_dir=True)
        return state


def flush_watermark_queue() -> None:
    """Barrier ensuring any in-flight in-process watermark mutation has completed."""
    with _STATE_RLOCK:
        return None
