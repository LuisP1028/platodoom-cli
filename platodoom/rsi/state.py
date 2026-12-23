"""Atomic, cross-process & cross-thread synchronized `~/.platodoom/rsi/state/` management.

Uses a two-tier pessimistic mutex (`threading.RLock` + POSIX `fcntl.flock(LOCK_EX)`)
wrapping Read -> Normalize -> Merge -> Atomic `0o600` Write for:
  - `state/watermark.json`
  - `state/unreviewed-failures.json`
  - `state/resume-queue.json`
  - `state/afk-status.json`
  - `state/.afk.lock` (non-blocking single-instance AFK daemon PID lock)
"""

from __future__ import annotations

import fcntl
import os
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

from .config import RsiPaths, resolve_rsi_paths
from .fs_utils import ensure_dir_cached, read_json_safe, to_sqlite_utc_now, write_atomic_json

_STATE_RLOCK = threading.RLock()


def _ensure_state_dir_0700(paths: RsiPaths) -> None:
    ensure_dir_cached(paths.state_dir)
    try:
        os.chmod(paths.state_dir, 0o700)
    except OSError:
        pass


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
    """Normalizes loaded `watermark.json` dict into exact schema key order and types."""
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
def _state_file_mutex(paths: RsiPaths, lock_path: Path) -> Iterator[None]:
    """Acquires in-process `RLock` and cross-process exclusive `flock` on `lock_path`."""
    with _STATE_RLOCK:
        _ensure_state_dir_0700(paths)
        with open(lock_path, "a+", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


@contextmanager
def _watermark_mutex(paths: RsiPaths) -> Iterator[None]:
    with _state_file_mutex(paths, paths.watermark_lock_path):
        yield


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
    """Idempotently appends `conversation_id` to `watermark.json:rsi_internal_ids` (0o600)."""
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        return
    clean_id = conversation_id.strip()
    resolved = paths or resolve_rsi_paths()
    with _watermark_mutex(resolved):
        state = normalize_watermark_shape(read_json_safe(resolved.watermark_path))
        if clean_id in state["rsi_internal_ids"]:
            return
        state["rsi_internal_ids"].append(clean_id)
        write_atomic_json(resolved.watermark_path, state, fsync_dir=True, mode=0o600)


def commit_scored_sessions(
    run_id: str,
    completed_session_ids: Sequence[str],
    no_watermark: bool = False,
    advance_last_run: bool = True,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Merges completed session IDs into `watermark.json:scored_ids` (0o600) and conditionally advances `last_run_*`."""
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
        write_atomic_json(resolved.watermark_path, state, fsync_dir=True, mode=0o600)
        return state


def flush_watermark_queue() -> None:
    """Barrier ensuring any in-flight in-process watermark mutation has completed."""
    with _STATE_RLOCK:
        return None


def _normalize_unreviewed_failures(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "updated_at": None,
            "last_reviewed_run_id": None,
            "last_reviewed_at": None,
            "entries": [],
            "turn_failure_events": [],
        }
    raw_entries = raw.get("entries")
    entries: List[Dict[str, Any]] = [dict(e) for e in raw_entries if isinstance(e, Mapping)] if isinstance(raw_entries, list) else []
    raw_tfe = raw.get("turn_failure_events")
    turn_failure_events: List[Dict[str, Any]] = [dict(e) for e in raw_tfe if isinstance(e, Mapping)] if isinstance(raw_tfe, list) else []
    return {
        "version": 1,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        "last_reviewed_run_id": raw.get("last_reviewed_run_id") if isinstance(raw.get("last_reviewed_run_id"), str) else None,
        "last_reviewed_at": raw.get("last_reviewed_at") if isinstance(raw.get("last_reviewed_at"), str) else None,
        "entries": entries,
        "turn_failure_events": turn_failure_events,
    }


def load_unreviewed_failures(paths: Optional[RsiPaths] = None) -> Dict[str, Any]:
    """Loads `state/unreviewed-failures.json`."""
    resolved = paths or resolve_rsi_paths()
    with _STATE_RLOCK:
        return _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))


def append_unreviewed_failures(
    entries: Sequence[Mapping[str, Any]],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Appends FAIL entries deduped by `(run_id, session_id, scorer_name)` and persists `0o600`."""
    resolved = paths or resolve_rsi_paths()
    with _state_file_mutex(resolved, resolved.unreviewed_failures_lock_path):
        doc = _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))
        if not entries:
            return doc
        seen_keys: Set[Tuple[str, str, str]] = {
            (
                str(e.get("run_id") or ""),
                str(e.get("session_id") or ""),
                str(e.get("scorer_name") or ""),
            )
            for e in doc["entries"]
        }
        changed = False
        now_ts = to_sqlite_utc_now()
        for raw_e in entries:
            if not isinstance(raw_e, Mapping):
                continue
            key = (
                str(raw_e.get("run_id") or ""),
                str(raw_e.get("session_id") or ""),
                str(raw_e.get("scorer_name") or ""),
            )
            if not key[1] or not key[2] or key in seen_keys:
                continue
            seen_keys.add(key)
            rec = dict(raw_e)
            rec.setdefault("recorded_at", now_ts)
            doc["entries"].append(rec)
            changed = True
        if changed:
            doc["updated_at"] = now_ts
            write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
        return doc


def mark_failures_reviewed(
    run_id: str,
    reviewed_keys: Sequence[Tuple[str, str, str]],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Removes reviewed `(run_id, session_id, scorer_name)` keys from `unreviewed-failures.json` (0o600)."""
    resolved = paths or resolve_rsi_paths()
    drop_set = {(str(a), str(b), str(c)) for a, b, c in reviewed_keys}
    with _state_file_mutex(resolved, resolved.unreviewed_failures_lock_path):
        doc = _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))
        if drop_set:
            doc["entries"] = [
                e
                for e in doc["entries"]
                if (
                    str(e.get("run_id") or ""),
                    str(e.get("session_id") or ""),
                    str(e.get("scorer_name") or ""),
                )
                not in drop_set
            ]
        now_ts = to_sqlite_utc_now()
        doc["updated_at"] = now_ts
        doc["last_reviewed_run_id"] = str(run_id)
        doc["last_reviewed_at"] = now_ts
        write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
        return doc


def _normalize_resume_queue(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "updated_at": None,
            "items": [],
        }
    raw_items = raw.get("items")
    items: List[Dict[str, Any]] = [dict(i) for i in raw_items if isinstance(i, Mapping)] if isinstance(raw_items, list) else []
    return {
        "version": 1,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        "items": items,
    }


def load_resume_queue(paths: Optional[RsiPaths] = None) -> Dict[str, Any]:
    """Loads `state/resume-queue.json`."""
    resolved = paths or resolve_rsi_paths()
    with _STATE_RLOCK:
        return _normalize_resume_queue(read_json_safe(resolved.resume_queue_path))


def enqueue_resume_sessions(
    items: Sequence[Mapping[str, Any]],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Parks unfinished sessions in `state/resume-queue.json` (deduped by `session_id`, incrementing `attempts`)."""
    resolved = paths or resolve_rsi_paths()
    with _state_file_mutex(resolved, resolved.resume_queue_lock_path):
        doc = _normalize_resume_queue(read_json_safe(resolved.resume_queue_path))
        if not items:
            return doc
        by_sid: Dict[str, Dict[str, Any]] = {
            str(it.get("session_id")): it for it in doc["items"] if it.get("session_id")
        }
        now_ts = to_sqlite_utc_now()
        changed = False
        for raw_item in items:
            if not isinstance(raw_item, Mapping):
                continue
            sid = str(raw_item.get("session_id") or "").strip()
            if not sid:
                continue
            existing = by_sid.get(sid)
            if existing is not None:
                existing["attempts"] = int(existing.get("attempts") or 1) + 1
                existing["last_enqueued_at"] = now_ts
                if raw_item.get("reason"):
                    existing["reason"] = str(raw_item["reason"])
                if raw_item.get("run_id"):
                    existing["last_run_id"] = str(raw_item["run_id"])
                if raw_item.get("session_snapshot"):
                    existing["session_snapshot"] = dict(raw_item["session_snapshot"])
            else:
                new_rec = {
                    "session_id": sid,
                    "first_enqueued_at": now_ts,
                    "last_enqueued_at": now_ts,
                    "attempts": int(raw_item.get("attempts") or 1),
                    "reason": str(raw_item.get("reason") or "endpoint_unavailable"),
                    "last_run_id": str(raw_item.get("run_id") or ""),
                    "source": str(raw_item.get("source") or "platodoom-interactive"),
                    "primary_path": raw_item.get("primary_path"),
                    "workspace_path": raw_item.get("workspace_path"),
                }
                if isinstance(raw_item.get("session_snapshot"), Mapping):
                    new_rec["session_snapshot"] = dict(raw_item["session_snapshot"])
                doc["items"].append(new_rec)
                by_sid[sid] = new_rec
            changed = True
        if changed:
            doc["updated_at"] = now_ts
            write_atomic_json(resolved.resume_queue_path, doc, fsync_dir=True, mode=0o600)
        return doc


def dequeue_resume_sessions(
    completed_session_ids: Sequence[str],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Removes scored session IDs from `state/resume-queue.json` (0o600)."""
    resolved = paths or resolve_rsi_paths()
    drop = {str(s).strip() for s in completed_session_ids if isinstance(s, str) and s.strip()}
    if not drop:
        return load_resume_queue(resolved)
    with _state_file_mutex(resolved, resolved.resume_queue_lock_path):
        doc = _normalize_resume_queue(read_json_safe(resolved.resume_queue_path))
        before = len(doc["items"])
        doc["items"] = [it for it in doc["items"] if str(it.get("session_id") or "") not in drop]
        if len(doc["items"]) != before:
            doc["updated_at"] = to_sqlite_utc_now()
            write_atomic_json(resolved.resume_queue_path, doc, fsync_dir=True, mode=0o600)
        return doc


def write_afk_status(
    status_doc: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Path:
    """Atomically persists live AFK daemon status to `state/afk-status.json` (`0o600`)."""
    resolved = paths or resolve_rsi_paths()
    _ensure_state_dir_0700(resolved)
    payload = dict(status_doc)
    payload["updated_at"] = to_sqlite_utc_now()
    payload.setdefault("pid", os.getpid())
    return write_atomic_json(resolved.afk_status_path, payload, fsync_dir=False, mode=0o600)


def read_afk_status(paths: Optional[RsiPaths] = None) -> Optional[Dict[str, Any]]:
    """Reads `state/afk-status.json` if present."""
    resolved = paths or resolve_rsi_paths()
    loaded = read_json_safe(resolved.afk_status_path)
    return dict(loaded) if isinstance(loaded, dict) else None


@contextmanager
def afk_instance_lock(paths: Optional[RsiPaths] = None) -> Iterator[None]:
    """Non-blocking single-instance POSIX flock on `state/.afk.lock`; fails fast if another AFK daemon holds it."""
    resolved = paths or resolve_rsi_paths()
    _ensure_state_dir_0700(resolved)
    lock_path = resolved.afk_lock_path
    fh = open(lock_path, "a+", encoding="utf-8")
    try:
        try:
            os.chmod(lock_path, 0o600)
        except OSError:
            pass
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            fh.seek(0)
            holder = fh.read().strip() or "unknown"
            raise RuntimeError(
                f"Another platodoom rsi afk instance already owns {resolved.rsi_home} (lock holder PID: {holder})."
            ) from exc
        fh.seek(0)
        fh.truncate()
        fh.write(f"{os.getpid()}\n")
        fh.flush()
        try:
            yield
        finally:
            try:
                fh.seek(0)
                fh.truncate()
                fh.flush()
            except OSError:
                pass
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()


_HUMAN_FEEDBACK_MAX_EVENTS = 500


def _human_feedback_paths(paths: Optional[RsiPaths] = None) -> Tuple[RsiPaths, Path, Path]:
    resolved = paths or resolve_rsi_paths()
    return (
        resolved,
        resolved.state_dir / "human-feedback.json",
        resolved.state_dir / ".human-feedback.lock",
    )


def _normalize_human_feedback_store(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "updated_at": None,
            "events": [],
        }
    raw_events = raw.get("events")
    events: List[Dict[str, Any]] = (
        [dict(item) for item in raw_events if isinstance(item, Mapping)]
        if isinstance(raw_events, list)
        else []
    )
    if len(events) > _HUMAN_FEEDBACK_MAX_EVENTS:
        events = events[-_HUMAN_FEEDBACK_MAX_EVENTS:]
    return {
        "version": 1,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        "events": events,
    }


def load_human_feedback_events(paths: Optional[RsiPaths] = None) -> Dict[str, Any]:
    """Loads `state/human-feedback.json` (`0600`) for outer-loop RSI consumption."""
    _, store_path, _ = _human_feedback_paths(paths)
    with _STATE_RLOCK:
        return _normalize_human_feedback_store(read_json_safe(store_path))


def record_human_feedback_event(
    event: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Atomically appends a deduplicated operator feedback event (`<= 500` ring) to `state/human-feedback.json` (`0600`)."""
    if not isinstance(event, Mapping):
        raise ValueError("event must be a mapping")
    resolved, store_path, lock_path = _human_feedback_paths(paths)
    now_ts = to_sqlite_utc_now()
    rec = dict(event)
    event_id = str(rec.get("event_id") or "").strip()
    if not event_id:
        import hashlib

        basis = f"{rec.get('source', '')}|{rec.get('repo_id', '')}|{rec.get('note', '')}|{rec.get('created_at', now_ts)}"
        event_id = f"hfb-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:16]}"
        rec["event_id"] = event_id
    rec.setdefault("created_at", now_ts)
    rec.setdefault("processed", False)
    rec.setdefault("processed_run_id", None)
    rec.setdefault("processed_at", None)

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_human_feedback_store(read_json_safe(store_path))
        existing_ids = {str(item.get("event_id") or "") for item in doc["events"]}
        if event_id in existing_ids:
            return doc
        doc["events"].append(rec)
        if len(doc["events"]) > _HUMAN_FEEDBACK_MAX_EVENTS:
            doc["events"] = doc["events"][-_HUMAN_FEEDBACK_MAX_EVENTS:]
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def mark_human_feedback_processed(
    event_ids: Sequence[str],
    run_id: str,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Marks matching `event_id` entries as processed by `run_id` in `state/human-feedback.json` (`0600`)."""
    resolved, store_path, lock_path = _human_feedback_paths(paths)
    target_ids = {str(eid).strip() for eid in (event_ids or ()) if isinstance(eid, str) and eid.strip()}
    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_human_feedback_store(read_json_safe(store_path))
        if not target_ids:
            return doc
        now_ts = to_sqlite_utc_now()
        changed = False
        for item in doc["events"]:
            if str(item.get("event_id") or "") in target_ids:
                item["processed"] = True
                item["processed_run_id"] = str(run_id)
                item["processed_at"] = now_ts
                changed = True
        if changed:
            doc["updated_at"] = now_ts
            write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


# =========================================================================
# Part 2 AFK-Integrated RSI State Helpers (Turn Failures, Quota Queue, Improve Runs)
# =========================================================================


def _parse_iso_epoch_sec(raw: Any) -> Optional[float]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None
    import datetime as _dt

    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    elif " " in s and "T" not in s and "+" not in s:
        s = s.replace(" ", "T", 1) + "+00:00"
    try:
        dt = _dt.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_dt.timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def record_human_feedback_event_result(
    event: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Like `record_human_feedback_event`, returning `{recorded: bool, event_id: str, doc}`."""
    if not isinstance(event, Mapping):
        raise ValueError("event must be a mapping")
    resolved, store_path, lock_path = _human_feedback_paths(paths)
    now_ts = to_sqlite_utc_now()
    rec = dict(event)
    event_id = str(rec.get("event_id") or "").strip()
    if not event_id:
        import hashlib

        basis = f"{rec.get('source', '')}|{rec.get('repo_id', '')}|{rec.get('note', '')}|{rec.get('created_at', now_ts)}"
        event_id = f"hfb-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:16]}"
        rec["event_id"] = event_id
    rec.setdefault("created_at", now_ts)
    rec.setdefault("processed", False)
    rec.setdefault("processed_run_id", None)
    rec.setdefault("processed_at", None)

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_human_feedback_store(read_json_safe(store_path))
        existing_ids = {str(item.get("event_id") or "") for item in doc["events"]}
        if event_id in existing_ids:
            return {"recorded": False, "event_id": event_id, "doc": doc}
        doc["events"].append(rec)
        if len(doc["events"]) > _HUMAN_FEEDBACK_MAX_EVENTS:
            doc["events"] = doc["events"][-_HUMAN_FEEDBACK_MAX_EVENTS:]
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return {"recorded": True, "event_id": event_id, "doc": doc}


def record_turn_failure_event(
    event: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Records a deduplicated inner-loop turn failure event into `unreviewed-failures.json:turn_failure_events` (`0o600`)."""
    if not isinstance(event, Mapping):
        raise ValueError("event must be a mapping")
    resolved = paths or resolve_rsi_paths()
    now_ts = to_sqlite_utc_now()
    rec = dict(event)
    event_id = str(rec.get("event_id") or "").strip()
    if not event_id:
        import hashlib

        basis = f"{rec.get('turn_id', '')}|{rec.get('repo_id', '')}|{rec.get('failure_category', '')}|{rec.get('summary', '')}"
        event_id = f"tfe-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:16]}"
        rec["event_id"] = event_id
    rec.setdefault("recorded_at", now_ts)
    rec.setdefault("reviewed", False)
    rec.setdefault("reviewed_run_id", None)
    rec.setdefault("reviewed_at", None)

    with _state_file_mutex(resolved, resolved.unreviewed_failures_lock_path):
        doc = _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))
        existing_ids = {str(e.get("event_id") or "") for e in doc["turn_failure_events"]}
        if event_id in existing_ids:
            return {"recorded": False, "event_id": event_id, "doc": doc}
        doc["turn_failure_events"].append(rec)
        if len(doc["turn_failure_events"]) > 500:
            doc["turn_failure_events"] = doc["turn_failure_events"][-500:]
        doc["updated_at"] = now_ts
        write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
        return {"recorded": True, "event_id": event_id, "doc": doc}


def load_turn_failure_events(
    *,
    only_unreviewed: bool = True,
    paths: Optional[RsiPaths] = None,
) -> List[Dict[str, Any]]:
    doc = load_unreviewed_failures(paths=paths)
    events = list(doc.get("turn_failure_events") or [])
    if only_unreviewed:
        return [e for e in events if not e.get("reviewed")]
    return events


def mark_turn_failures_reviewed(
    run_id: str,
    event_ids: Sequence[str],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    resolved = paths or resolve_rsi_paths()
    drop = {str(eid).strip() for eid in (event_ids or ()) if isinstance(eid, str) and eid.strip()}
    with _state_file_mutex(resolved, resolved.unreviewed_failures_lock_path):
        doc = _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))
        if not drop:
            return doc
        now_ts = to_sqlite_utc_now()
        changed = False
        for ev in doc["turn_failure_events"]:
            if str(ev.get("event_id") or "") in drop:
                ev["reviewed"] = True
                ev["reviewed_run_id"] = str(run_id)
                ev["reviewed_at"] = now_ts
                changed = True
        if changed:
            doc["updated_at"] = now_ts
            doc["last_reviewed_run_id"] = str(run_id)
            doc["last_reviewed_at"] = now_ts
            write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
        return doc


def get_unreviewed_failure_stats(
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Aggregates unreviewed scored failures, unreviewed turn failure events, and unprocessed human feedback."""
    import time as _time

    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    uf_doc = load_unreviewed_failures(paths=paths)
    entries = list(uf_doc.get("entries") or [])
    unreviewed_tfe = [e for e in (uf_doc.get("turn_failure_events") or []) if not e.get("reviewed")]
    hf_doc = load_human_feedback_events(paths=paths)
    unreviewed_hf = [e for e in (hf_doc.get("events") or []) if not e.get("processed")]

    distinct_sids = {
        str(e.get("session_id") or "").strip()
        for e in entries
        if str(e.get("session_id") or "").strip()
    }

    oldest_age_days = 0.0
    for e in entries:
        ep = _parse_iso_epoch_sec(e.get("recorded_at") or e.get("completed_at") or e.get("created_at"))
        if ep is not None and now_sec >= ep:
            age_d = (now_sec - ep) / 86400.0
            if age_d > oldest_age_days:
                oldest_age_days = age_d

    return {
        "distinct_failed_sessions": len(distinct_sids),
        "oldest_failure_age_days": round(oldest_age_days, 3),
        "unreviewed_failures": entries,
        "unreviewed_turn_failure_count": len(unreviewed_tfe),
        "unreviewed_turn_failure_events": unreviewed_tfe,
        "unreviewed_human_feedback_count": len(unreviewed_hf),
        "unreviewed_human_feedback_events": unreviewed_hf,
    }


def _quota_queue_paths(paths: Optional[RsiPaths] = None) -> Tuple[RsiPaths, Path, Path]:
    resolved = paths or resolve_rsi_paths()
    return (
        resolved,
        resolved.state_dir / "quota-queue.json",
        resolved.state_dir / ".quota-queue.lock",
    )


def _normalize_quota_queue(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "updated_at": None,
            "pending_items": [],
            "provider_cooldowns": {},
        }
    items = [dict(it) for it in (raw.get("pending_items") or []) if isinstance(it, Mapping)] if isinstance(raw.get("pending_items"), list) else []
    cooldowns: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw.get("provider_cooldowns"), Mapping):
        for k, v in raw["provider_cooldowns"].items():
            if isinstance(v, Mapping):
                cooldowns[str(k)] = dict(v)
    return {
        "version": 1,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        "pending_items": items,
        "provider_cooldowns": cooldowns,
    }


def load_quota_queue(paths: Optional[RsiPaths] = None) -> Dict[str, Any]:
    _, store_path, _ = _quota_queue_paths(paths)
    with _STATE_RLOCK:
        return _normalize_quota_queue(read_json_safe(store_path))


def enqueue_quota_work(
    item: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Enqueues deferred scoring/improve work into `state/quota-queue.json` (`0o600`)."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_ts = to_sqlite_utc_now()
    rec = dict(item)
    item_id = str(rec.get("id") or "").strip()
    if not item_id:
        import hashlib

        basis = f"{rec.get('kind', '')}|{rec.get('run_id', '')}|{rec.get('turn_id', '')}|{rec.get('provider', '')}"
        item_id = f"qq-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:14]}"
        rec["id"] = item_id
    rec.setdefault("enqueued_at", now_ts)
    rec.setdefault("attempts", 1)

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        updated = False
        for i, existing in enumerate(doc["pending_items"]):
            if str(existing.get("id") or "") == item_id:
                merged = dict(existing)
                merged.update(rec)
                merged["attempts"] = int(existing.get("attempts") or 1) + 1
                doc["pending_items"][i] = merged
                updated = True
                break
        if not updated:
            doc["pending_items"].append(rec)
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def get_due_quota_work(
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> List[Dict[str, Any]]:
    import time as _time

    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    due: List[Dict[str, Any]] = []
    for item in doc["pending_items"]:
        not_before = _parse_iso_epoch_sec(item.get("not_before_iso") or item.get("reset_at_iso"))
        if not_before is None or now_sec >= not_before:
            due.append(dict(item))
    return due


def dequeue_quota_work(
    item_ids: Sequence[str],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    drop = {str(i).strip() for i in (item_ids or ()) if isinstance(i, str) and i.strip()}
    if not drop:
        return load_quota_queue(paths=resolved)
    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        before = len(doc["pending_items"])
        doc["pending_items"] = [it for it in doc["pending_items"] if str(it.get("id") or "") not in drop]
        if len(doc["pending_items"]) != before:
            doc["updated_at"] = to_sqlite_utc_now()
            write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def record_provider_cooldown(
    provider_key: str,
    *,
    reset_at_iso: Optional[str] = None,
    cooldown_sec: float = 300.0,
    reason: str = "rate_limited",
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    import datetime as _dt
    import time as _time

    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_ts = to_sqlite_utc_now()
    eff_reset = reset_at_iso
    if not eff_reset:
        until_dt = _dt.datetime.fromtimestamp(_time.time() + max(1.0, float(cooldown_sec)), tz=_dt.timezone.utc)
        eff_reset = until_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        doc["provider_cooldowns"][str(provider_key)] = {
            "provider": str(provider_key),
            "reset_at_iso": eff_reset,
            "reason": str(reason or "rate_limited"),
            "recorded_at": now_ts,
        }
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def is_provider_in_cooldown(
    provider_key: str,
    *,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    import time as _time

    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    rec = doc["provider_cooldowns"].get(str(provider_key))
    if not isinstance(rec, Mapping):
        return {"in_cooldown": False, "reset_at_iso": None, "wait_sec": 0.0, "reason": None}
    reset_ep = _parse_iso_epoch_sec(rec.get("reset_at_iso"))
    if reset_ep is None or now_sec >= reset_ep:
        return {"in_cooldown": False, "reset_at_iso": rec.get("reset_at_iso"), "wait_sec": 0.0, "reason": None}
    return {
        "in_cooldown": True,
        "reset_at_iso": rec.get("reset_at_iso"),
        "wait_sec": round(max(0.0, reset_ep - now_sec), 2),
        "reason": rec.get("reason"),
    }


def get_earliest_quota_reset(
    *,
    provider_keys: Optional[Sequence[str]] = None,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Optional[Dict[str, Any]]:
    import time as _time

    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    allowed = {str(k) for k in provider_keys} if provider_keys is not None else None
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    for pk, rec in doc["provider_cooldowns"].items():
        if allowed is not None and pk not in allowed:
            continue
        ep = _parse_iso_epoch_sec(rec.get("reset_at_iso"))
        if ep is not None and ep > now_sec:
            if best is None or ep < best[0]:
                best = (ep, {"provider": pk, "reset_at_iso": rec.get("reset_at_iso"), "wait_sec": round(ep - now_sec, 2), "reason": rec.get("reason")})
    return best[1] if best is not None else None


def _improve_runs_paths(paths: Optional[RsiPaths] = None) -> Tuple[RsiPaths, Path, Path]:
    resolved = paths or resolve_rsi_paths()
    return (
        resolved,
        resolved.state_dir / "improve-runs.json",
        resolved.state_dir / ".improve-runs.lock",
    )


def _normalize_improve_runs(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {"version": 1, "updated_at": None, "runs": []}
    runs = [dict(r) for r in (raw.get("runs") or []) if isinstance(r, Mapping)] if isinstance(raw.get("runs"), list) else []
    return {
        "version": 1,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
        "runs": runs[-200:],
    }


def record_improve_run(
    run_entry: Mapping[str, Any],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    resolved, store_path, lock_path = _improve_runs_paths(paths)
    now_ts = to_sqlite_utc_now()
    rec = dict(run_entry)
    rec.setdefault("completed_at", now_ts)
    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_improve_runs(read_json_safe(store_path))
        doc["runs"].append(rec)
        doc["runs"] = doc["runs"][-200:]
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def load_last_improve_run(paths: Optional[RsiPaths] = None) -> Optional[Dict[str, Any]]:
    _, store_path, _ = _improve_runs_paths(paths)
    with _STATE_RLOCK:
        doc = _normalize_improve_runs(read_json_safe(store_path))
        return dict(doc["runs"][-1]) if doc["runs"] else None

