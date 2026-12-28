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

import datetime as _dt
import fcntl
import hashlib
import os
import re
import threading
import time as _time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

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
# Part 2 / FS-044 Part 3 AFK-Integrated RSI State Helpers
# (Outage SSOT, Exponential Backoff, Cold-Boot Circuit Breaker,
#  Deduplicated Turn Failures, Bounded Quota Queue, Improve Runs)
# =========================================================================

PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC: Tuple[float, ...] = (300.0, 600.0, 1200.0, 1800.0)
MAX_QUOTA_QUEUE_ATTEMPTS: int = 5
TERMINAL_COLD_BOOT_CODES: FrozenSet[str] = frozenset(
    {
        "COLAB_SESSION_LIMIT",
        "COLAB_VLLM_INCOMPATIBLE",
        "COLAB_AUTH_EXPIRED",
    }
)
INFRA_OUTAGE_ERROR_CODES: FrozenSet[str] = frozenset(
    {
        "COLAB_UNAVAILABLE",
        "COLAB_SESSION_LIMIT",
        "COLAB_VLLM_INCOMPATIBLE",
        "COLAB_AUTH_EXPIRED",
        "COLAB_RATE_LIMIT",
        "COLAB_ENDPOINT_DROPPED",
        "COLAB_RUNTIME_OUTAGE",
        "COLAB_PROVISIONING_ERROR",
        "AGY_QUOTA_EXHAUSTED",
        "PROVIDER_COOLDOWN",
    }
)
_INFRA_OUTAGE_TEXT_MARKERS: Tuple[str, ...] = (
    "too many sessions",
    "too many active sessions",
    "terminate an existing session",
    "terminate other sessions",
    "out of compute units",
    "colab_unavailable",
    "colab_session_limit",
    "colab_vllm_incompatible",
    "colab_auth_expired",
    "colab_endpoint_dropped",
    "colab_rate_limit",
    "endpoint unreachable",
    "colab endpoint probe failed",
    "no compatible warm colab",
    "tunnel dropped",
    "connection refused",
    "connection reset",
    "connection aborted",
    "bad gateway",
    "service unavailable",
    "502",
    "503",
    "504",
    "agy_quota_exhausted",
    "provider_cooldown",
    "quota exhausted",
)

_FP_URL_RE = re.compile(r"https?://[^\s'\"<>]+", re.IGNORECASE)
_FP_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b")
_FP_RUN_ID_RE = re.compile(
    r"\b(?:imp-|afk-|tfe-|qq-)?20\d{6}T\d{6}(?:-\d+-[0-9a-f]+)?\b",
    re.IGNORECASE,
)
_FP_PATH_RE = re.compile(r"(?:~)?(?:/[A-Za-z0-9._-]+){2,}")
_FP_HEX_RE = re.compile(r"\b(?:0x)?[0-9a-f]{8,}\b", re.IGNORECASE)
_FP_PID_RE = re.compile(r"\bpid[=:\s]*\d+\b", re.IGNORECASE)
_FP_PORT_RE = re.compile(r":\d{2,5}\b")
_FP_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?(?:ms|s)?\b", re.IGNORECASE)


def _format_epoch_iso(epoch_sec: float) -> str:
    return (
        _dt.datetime.fromtimestamp(float(epoch_sec), tz=_dt.timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def compute_provider_outage_backoff_sec(consecutive_failures: int) -> float:
    """Bounded exponential outage backoff: 5m -> 10m -> 20m -> 30m (hard cap)."""
    try:
        n = int(consecutive_failures)
    except (TypeError, ValueError):
        n = 1
    if n <= 1:
        return PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC[0]
    idx = min(n - 1, len(PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC) - 1)
    return float(PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC[idx])


def compute_outage_failure_fingerprint(
    failure_category: str,
    error_code: Optional[str],
    summary: str,
) -> str:
    """Produces a deterministic outage fingerprint invariant across run/turn IDs, URLs, ports, and timestamps."""
    norm_cat = str(failure_category or "").strip().lower()
    norm_code = str(error_code or norm_cat or "OUTAGE").strip().upper()
    s = str(summary or "").strip()
    s = _FP_URL_RE.sub("<url>", s)
    s = _FP_ISO_TS_RE.sub("<ts>", s)
    s = _FP_RUN_ID_RE.sub("<run>", s)
    s = _FP_PATH_RE.sub("<path>", s)
    s = _FP_PID_RE.sub("pid=<n>", s)
    s = _FP_PORT_RE.sub(":<port>", s)
    s = _FP_HEX_RE.sub("<hex>", s)
    s = _FP_NUM_RE.sub("<n>", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    basis = f"{norm_cat}|{norm_code}|{s}"
    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]
    return f"outage:{norm_code}:{digest}"


def _classify_cold_boot_safe(summary: str, explicit_error_code: Optional[str]) -> Dict[str, Any]:
    try:
        from scripts.provision_colab_serving import classify_colab_cold_boot_error

        res = classify_colab_cold_boot_error(summary, explicit_error_code=explicit_error_code)
        if isinstance(res, Mapping):
            return dict(res)
    except Exception:
        pass
    low = f"{explicit_error_code or ''} {summary}".lower()
    if any(
        tok in low
        for tok in (
            "too many sessions",
            "terminate an existing session",
            "out of compute units",
            "colab_session_limit",
        )
    ):
        return {"error_code": "COLAB_SESSION_LIMIT", "terminal_cold_boot": True, "category": "session_quota"}
    if "colab_vllm_incompatible" in low or "unsupported_vllm_auto_context" in low or (
        ("max-model-len" in low or "max_model_len" in low)
        and any(t in low for t in ("auto", "-1"))
        and any(t in low for t in ("invalid", "unsupported", "incompatible", "not support", "error"))
    ):
        return {"error_code": "COLAB_VLLM_INCOMPATIBLE", "terminal_cold_boot": True, "category": "engine_incompatible"}
    if "colab_auth_expired" in low or "accounts.google.com" in low or "requires google sign-in" in low:
        return {"error_code": "COLAB_AUTH_EXPIRED", "terminal_cold_boot": True, "category": "auth_expired"}
    return {"error_code": explicit_error_code, "terminal_cold_boot": False, "category": "transient"}


def _event_has_transcripts(event: Mapping[str, Any]) -> bool:
    for list_key in ("session_ids", "agent_conversation_ids", "transcript_paths"):
        vals = event.get(list_key)
        if isinstance(vals, (list, tuple, set)):
            if any(isinstance(v, str) and v.strip() for v in vals):
                return True
    for path_key in ("filtered_path", "transcript_path", "transcript_full_path"):
        val = event.get(path_key)
        if isinstance(val, str) and val.strip():
            return True
    if event.get("has_transcripts") is True:
        return True
    return False


def classify_turn_failure_infra(event: Mapping[str, Any]) -> Dict[str, Any]:
    """Classifies whether a turn failure event is a pure infrastructure/provider outage and whether transcripts exist."""
    if not isinstance(event, Mapping):
        return {
            "is_infra_outage": False,
            "error_code": None,
            "has_transcripts": False,
            "is_pure_outage_no_transcript": False,
            "outage_fingerprint": None,
        }

    raw_code = str(event.get("error_code") or "").strip().upper() or None
    failure_category = str(event.get("failure_category") or "").strip()
    summary = str(event.get("summary") or event.get("error") or "").strip()
    has_transcripts = _event_has_transcripts(event)

    is_infra = bool(event.get("is_infra_outage") is True)
    eff_code = raw_code

    if raw_code and raw_code in INFRA_OUTAGE_ERROR_CODES:
        is_infra = True

    cb_cls = _classify_cold_boot_safe(summary, explicit_error_code=raw_code)
    if cb_cls.get("terminal_cold_boot"):
        is_infra = True
        if not eff_code or eff_code == "COLAB_UNAVAILABLE":
            eff_code = str(cb_cls.get("error_code") or eff_code or "COLAB_UNAVAILABLE")

    if not is_infra:
        combined_low = f"{failure_category} {summary}".lower()
        if any(marker in combined_low for marker in _INFRA_OUTAGE_TEXT_MARKERS):
            is_infra = True

    if is_infra and not eff_code:
        low_s = f"{failure_category} {summary}".lower()
        if "agy" in low_s and "quota" in low_s:
            eff_code = "AGY_QUOTA_EXHAUSTED"
        elif any(t in low_s for t in ("colab", "endpoint", "tunnel", "502", "503", "504", "connection")):
            eff_code = "COLAB_UNAVAILABLE"
        else:
            eff_code = "PROVIDER_COOLDOWN"

    fingerprint = (
        str(event.get("outage_fingerprint") or "").strip()
        or compute_outage_failure_fingerprint(failure_category, eff_code, summary)
        if is_infra
        else None
    )
    return {
        "is_infra_outage": bool(is_infra),
        "error_code": eff_code,
        "has_transcripts": bool(has_transcripts),
        "is_pure_outage_no_transcript": bool(is_infra and not has_transcripts),
        "outage_fingerprint": fingerprint,
    }


def _parse_iso_epoch_sec(raw: Any) -> Optional[float]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None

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
    """Records a deduplicated inner-loop turn failure event into `unreviewed-failures.json:turn_failure_events` (`0o600`).

    Consecutive identical unreviewed infrastructure outage events (same `outage_fingerprint` within the
    same outage episode) collapse into strictly `1` record with an incrementing `occurrence_count`.
    """
    if not isinstance(event, Mapping):
        raise ValueError("event must be a mapping")
    resolved = paths or resolve_rsi_paths()
    now_ts = to_sqlite_utc_now()
    rec = dict(event)
    cls = classify_turn_failure_infra(rec)
    rec["is_infra_outage"] = cls["is_infra_outage"]
    rec["has_transcripts"] = cls["has_transcripts"]
    if cls["error_code"] and not rec.get("error_code"):
        rec["error_code"] = cls["error_code"]
    if cls["outage_fingerprint"]:
        rec["outage_fingerprint"] = cls["outage_fingerprint"]

    event_id = str(rec.get("event_id") or "").strip()
    if not event_id:
        basis = f"{rec.get('turn_id', '')}|{rec.get('repo_id', '')}|{rec.get('failure_category', '')}|{rec.get('summary', '')}"
        event_id = f"tfe-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:16]}"
        rec["event_id"] = event_id
    rec.setdefault("recorded_at", now_ts)
    rec.setdefault("first_seen_at", rec["recorded_at"])
    rec.setdefault("last_seen_at", now_ts)
    rec.setdefault("latest_turn_id", rec.get("turn_id"))
    rec["occurrence_count"] = max(1, int(rec.get("occurrence_count") or 1))
    rec.setdefault("reviewed", False)
    rec.setdefault("reviewed_run_id", None)
    rec.setdefault("reviewed_at", None)

    with _state_file_mutex(resolved, resolved.unreviewed_failures_lock_path):
        doc = _normalize_unreviewed_failures(read_json_safe(resolved.unreviewed_failures_path))
        for existing in doc["turn_failure_events"]:
            if str(existing.get("event_id") or "") == event_id:
                return {
                    "recorded": False,
                    "deduplicated": True,
                    "event_id": event_id,
                    "occurrence_count": int(existing.get("occurrence_count") or 1),
                    "doc": doc,
                }

        if rec["is_infra_outage"] and rec.get("outage_fingerprint"):
            target_fp = str(rec["outage_fingerprint"])
            target_ep = str(rec.get("outage_episode_id") or "").strip()
            for existing in reversed(doc["turn_failure_events"]):
                if existing.get("reviewed"):
                    continue
                ex_cls = classify_turn_failure_infra(existing)
                if not ex_cls["is_infra_outage"]:
                    continue
                ex_fp = str(existing.get("outage_fingerprint") or ex_cls.get("outage_fingerprint") or "")
                if ex_fp != target_fp:
                    continue
                ex_ep = str(existing.get("outage_episode_id") or "").strip()
                if target_ep and ex_ep and target_ep != ex_ep:
                    continue
                existing["occurrence_count"] = int(existing.get("occurrence_count") or 1) + 1
                existing["last_seen_at"] = now_ts
                existing.setdefault("first_seen_at", existing.get("recorded_at") or now_ts)
                if rec.get("turn_id"):
                    existing["latest_turn_id"] = rec["turn_id"]
                existing["is_infra_outage"] = True
                existing["outage_fingerprint"] = ex_fp
                if target_ep and not ex_ep:
                    existing["outage_episode_id"] = target_ep
                if rec["has_transcripts"]:
                    existing["has_transcripts"] = True
                    merged_sids = _dedupe_str_list(
                        list(existing.get("session_ids") or ()) + list(rec.get("session_ids") or ())
                    )
                    if merged_sids:
                        existing["session_ids"] = merged_sids
                doc["updated_at"] = now_ts
                write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
                return {
                    "recorded": False,
                    "deduplicated": True,
                    "event_id": str(existing.get("event_id") or ""),
                    "occurrence_count": int(existing["occurrence_count"]),
                    "doc": doc,
                }

        doc["turn_failure_events"].append(rec)
        if len(doc["turn_failure_events"]) > 500:
            doc["turn_failure_events"] = doc["turn_failure_events"][-500:]
        doc["updated_at"] = now_ts
        write_atomic_json(resolved.unreviewed_failures_path, doc, fsync_dir=True, mode=0o600)
        return {
            "recorded": True,
            "deduplicated": False,
            "event_id": event_id,
            "occurrence_count": int(rec["occurrence_count"]),
            "doc": doc,
        }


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
    """Aggregates unreviewed scored failures, actionable turn failures (excluding pure 0-transcript outages), and feedback."""
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    uf_doc = load_unreviewed_failures(paths=paths)
    entries = list(uf_doc.get("entries") or [])
    raw_unreviewed_tfe = [e for e in (uf_doc.get("turn_failure_events") or []) if not e.get("reviewed")]

    actionable_tfe: List[Dict[str, Any]] = []
    infra_outage_tfe: List[Dict[str, Any]] = []
    for ev in raw_unreviewed_tfe:
        cls = classify_turn_failure_infra(ev)
        if cls["is_pure_outage_no_transcript"]:
            infra_outage_tfe.append(ev)
        else:
            actionable_tfe.append(ev)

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
        "unreviewed_turn_failure_count": len(actionable_tfe),
        "unreviewed_turn_failure_events": actionable_tfe,
        "unreviewed_infra_outage_count": len(infra_outage_tfe),
        "unreviewed_infra_outage_events": infra_outage_tfe,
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


def _normalize_cooldown_record(provider_key: str, raw: Mapping[str, Any]) -> Dict[str, Any]:
    pk = str(raw.get("provider") or provider_key).strip() or str(provider_key)
    next_retry = raw.get("next_retry_at") or raw.get("reset_at_iso")
    next_retry_str = str(next_retry).strip() if isinstance(next_retry, str) and next_retry.strip() else None
    cb_tripped = bool(raw.get("circuit_breaker_tripped") or raw.get("cold_boot_circuit_open"))
    if "outage_active" in raw:
        outage_active = bool(raw.get("outage_active"))
    else:
        outage_active = bool(next_retry_str or cb_tripped)
    reason_code_raw = raw.get("reason_code") or raw.get("reason")
    reason_code = (
        str(reason_code_raw).strip()
        if isinstance(reason_code_raw, str) and reason_code_raw.strip()
        else None
    )
    reason_raw = raw.get("reason") or reason_code
    reason = (
        str(reason_raw).strip()
        if isinstance(reason_raw, str) and reason_raw.strip()
        else (None if not (outage_active or cb_tripped or next_retry_str) else "rate_limited")
    )
    reason_detail_raw = raw.get("reason_detail")
    reason_detail = (
        str(reason_detail_raw).strip()
        if isinstance(reason_detail_raw, str) and reason_detail_raw.strip()
        else None
    )
    first_failed = raw.get("first_failed_at") or raw.get("recorded_at")
    last_failed = raw.get("last_failed_at") or raw.get("recorded_at")
    recorded_at = raw.get("recorded_at") or last_failed
    recovered_at = raw.get("recovered_at") if isinstance(raw.get("recovered_at"), str) else None
    tg_notified = raw.get("telegram_notified_at") if isinstance(raw.get("telegram_notified_at"), str) else None
    raw_fails = raw.get("consecutive_failures")
    if isinstance(raw_fails, (int, float)) and not isinstance(raw_fails, bool):
        consec = max(0, int(raw_fails))
    else:
        consec = 1 if (outage_active or cb_tripped or next_retry_str) else 0
    cb_code = raw.get("cold_boot_circuit_reason_code") or (reason_code if cb_tripped else None)
    cb_reason = raw.get("cold_boot_circuit_reason") or (reason_detail if cb_tripped else None)
    cb_opened = raw.get("cold_boot_circuit_opened_at") or (last_failed if cb_tripped else None)
    return {
        "provider": pk,
        "outage_active": outage_active,
        "reason": reason,
        "reason_code": reason_code,
        "reason_detail": reason_detail,
        "first_failed_at": str(first_failed) if isinstance(first_failed, str) and first_failed.strip() else None,
        "last_failed_at": str(last_failed) if isinstance(last_failed, str) and last_failed.strip() else None,
        "recorded_at": str(recorded_at) if isinstance(recorded_at, str) and recorded_at.strip() else None,
        "recovered_at": recovered_at,
        "consecutive_failures": consec,
        "next_retry_at": next_retry_str,
        "reset_at_iso": next_retry_str,
        "telegram_notified_at": tg_notified,
        "circuit_breaker_tripped": cb_tripped,
        "cold_boot_circuit_open": cb_tripped,
        "cold_boot_circuit_reason_code": str(cb_code) if isinstance(cb_code, str) and cb_code.strip() else None,
        "cold_boot_circuit_reason": str(cb_reason) if isinstance(cb_reason, str) and cb_reason.strip() else None,
        "cold_boot_circuit_opened_at": str(cb_opened) if isinstance(cb_opened, str) and cb_opened.strip() else None,
        "waiting_repos": _dedupe_str_list(raw.get("waiting_repos")),
    }


def _normalize_quota_item(raw: Mapping[str, Any]) -> Dict[str, Any]:
    rec = dict(raw)
    raw_att = rec.get("attempts")
    attempts = (
        max(0, int(raw_att))
        if isinstance(raw_att, (int, float)) and not isinstance(raw_att, bool)
        else 0
    )
    raw_max = rec.get("max_attempts")
    if isinstance(raw_max, (int, float)) and not isinstance(raw_max, bool) and int(raw_max) > 0:
        max_attempts = max(1, min(int(raw_max), MAX_QUOTA_QUEUE_ATTEMPTS))
    else:
        max_attempts = MAX_QUOTA_QUEUE_ATTEMPTS
    status = str(rec.get("status") or "pending").strip().lower()
    if status not in ("pending", "deferred_waiting_for_provider", "expired"):
        status = "pending"
    expired_at = rec.get("expired_at") if isinstance(rec.get("expired_at"), str) else None
    if attempts >= max_attempts:
        status = "expired"
        if not expired_at:
            expired_at = rec.get("last_attempt_at") or rec.get("enqueued_at") or to_sqlite_utc_now()
    rec["attempts"] = attempts
    rec["max_attempts"] = max_attempts
    rec["status"] = status
    rec["expired_at"] = expired_at
    rec.setdefault("last_attempt_at", None)
    rec.setdefault("last_error", None)
    return rec


def _normalize_quota_queue(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "updated_at": None,
            "pending_items": [],
            "provider_cooldowns": {},
        }
    items = (
        [_normalize_quota_item(it) for it in (raw.get("pending_items") or []) if isinstance(it, Mapping)]
        if isinstance(raw.get("pending_items"), list)
        else []
    )
    cooldowns: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw.get("provider_cooldowns"), Mapping):
        for k, v in raw["provider_cooldowns"].items():
            if isinstance(v, Mapping):
                pk = str(k).strip()
                if pk:
                    cooldowns[pk] = _normalize_cooldown_record(pk, v)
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
    *,
    increment_attempt: bool = False,
    max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Enqueues or updates deferred scoring/improve work in `state/quota-queue.json` (`0o600`).

    When `increment_attempt=False` (default — pre-execution cooldown deferral), `attempts` starts at `0`
    and never increments on repeated cooldown deferrals. When `increment_attempt=True` (real post-cooldown
    failure), `attempts` increments by `1`, applies exponential backoff, and transitions to `expired` at
    `max_attempts` (`<= 5`).
    """
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    eff_max = max(1, min(int(max_attempts), MAX_QUOTA_QUEUE_ATTEMPTS))

    rec = dict(item)
    item_id = str(rec.get("id") or "").strip()
    if not item_id:
        basis = f"{rec.get('kind', '')}|{rec.get('run_id', '')}|{rec.get('turn_id', '')}|{rec.get('provider', '')}"
        item_id = f"qq-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:14]}"
        rec["id"] = item_id
    rec.setdefault("enqueued_at", now_ts)

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        updated = False
        for i, existing in enumerate(doc["pending_items"]):
            if str(existing.get("id") or "") == item_id:
                merged = dict(existing)
                prev_attempts = max(0, int(existing.get("attempts") or 0))
                prev_status = str(existing.get("status") or "pending").lower()
                for k, v in rec.items():
                    if k in ("attempts", "max_attempts", "expired_at"):
                        continue
                    if v is not None or k not in merged:
                        merged[k] = v
                new_attempts = (prev_attempts + 1) if increment_attempt else prev_attempts
                merged["attempts"] = new_attempts
                merged["max_attempts"] = eff_max
                if increment_attempt:
                    merged["last_attempt_at"] = now_ts
                    if not rec.get("not_before_iso"):
                        merged["not_before_iso"] = _format_epoch_iso(
                            now_sec + compute_provider_outage_backoff_sec(new_attempts)
                        )
                if new_attempts >= eff_max or prev_status == "expired":
                    merged["status"] = "expired"
                    merged["expired_at"] = existing.get("expired_at") or now_ts
                else:
                    merged["status"] = str(rec.get("status") or prev_status or "deferred_waiting_for_provider")
                doc["pending_items"][i] = _normalize_quota_item(merged)
                updated = True
                break
        if not updated:
            init_attempts = 1 if increment_attempt else max(0, int(rec.get("attempts") or 0))
            rec["attempts"] = init_attempts
            rec["max_attempts"] = eff_max
            if increment_attempt:
                rec["last_attempt_at"] = now_ts
                if not rec.get("not_before_iso"):
                    rec["not_before_iso"] = _format_epoch_iso(
                        now_sec + compute_provider_outage_backoff_sec(init_attempts)
                    )
            else:
                rec.setdefault("last_attempt_at", None)
            if init_attempts >= eff_max:
                rec["status"] = "expired"
                rec["expired_at"] = now_ts
            else:
                rec["status"] = str(
                    rec.get("status") or ("deferred_waiting_for_provider" if not increment_attempt else "pending")
                )
                rec.setdefault("expired_at", None)
            rec.setdefault("last_error", None)
            doc["pending_items"].append(_normalize_quota_item(rec))
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return doc


def record_quota_work_attempt_failure(
    item_id: str,
    *,
    reason: Optional[str] = None,
    not_before_iso: Optional[str] = None,
    max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Increments `attempts` by 1 after a real post-cooldown failure, advances backoff, and expires at ceiling."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    target_id = str(item_id or "").strip()
    if not target_id:
        return {"found": False, "item": None, "expired": False}

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        for i, item in enumerate(doc["pending_items"]):
            if str(item.get("id") or "") != target_id:
                continue
            eff_max = max(1, min(int(item.get("max_attempts") or max_attempts), MAX_QUOTA_QUEUE_ATTEMPTS))
            if str(item.get("status") or "").lower() == "expired" or int(item.get("attempts") or 0) >= eff_max:
                item["status"] = "expired"
                item["expired_at"] = item.get("expired_at") or now_ts
                doc["pending_items"][i] = _normalize_quota_item(item)
                doc["updated_at"] = now_ts
                write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
                return {"found": True, "item": dict(doc["pending_items"][i]), "expired": True}

            new_attempts = int(item.get("attempts") or 0) + 1
            item["attempts"] = new_attempts
            item["max_attempts"] = eff_max
            item["last_attempt_at"] = now_ts
            if reason:
                item["last_error"] = str(reason)
            if new_attempts >= eff_max:
                item["status"] = "expired"
                item["expired_at"] = now_ts
            else:
                item["status"] = "deferred_waiting_for_provider"
                if not_before_iso:
                    item["not_before_iso"] = str(not_before_iso)
                else:
                    item["not_before_iso"] = _format_epoch_iso(
                        now_sec + compute_provider_outage_backoff_sec(new_attempts)
                    )
            doc["pending_items"][i] = _normalize_quota_item(item)
            doc["updated_at"] = now_ts
            write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
            return {
                "found": True,
                "item": dict(doc["pending_items"][i]),
                "expired": doc["pending_items"][i]["status"] == "expired",
            }
        return {"found": False, "item": None, "expired": False}


def _eval_cooldown_record(
    provider_key: str,
    rec: Optional[Mapping[str, Any]],
    now_sec: float,
) -> Dict[str, Any]:
    if not isinstance(rec, Mapping):
        return {
            "provider": str(provider_key),
            "in_cooldown": False,
            "blocked": False,
            "outage_active": False,
            "reset_at_iso": None,
            "next_retry_at": None,
            "wait_sec": 0.0,
            "reason": None,
            "reason_code": None,
            "reason_detail": None,
            "first_failed_at": None,
            "last_failed_at": None,
            "consecutive_failures": 0,
            "telegram_notified_at": None,
            "circuit_breaker_tripped": False,
            "cold_boot_circuit_open": False,
            "cold_boot_circuit_reason_code": None,
            "cold_boot_circuit_reason": None,
            "cold_boot_circuit_opened_at": None,
            "waiting_repos": [],
        }

    norm = _normalize_cooldown_record(provider_key, rec)
    next_retry_iso = norm.get("next_retry_at") or norm.get("reset_at_iso")
    reset_ep = _parse_iso_epoch_sec(next_retry_iso)
    in_cooldown = bool(reset_ep is not None and now_sec < reset_ep)
    wait_sec = round(max(0.0, reset_ep - now_sec), 2) if (in_cooldown and reset_ep is not None) else 0.0
    cb_tripped = bool(norm.get("circuit_breaker_tripped"))
    outage_active = bool(norm.get("outage_active") or in_cooldown or cb_tripped)
    blocked = bool(in_cooldown or cb_tripped)
    eff_reason = norm.get("reason") if (in_cooldown or cb_tripped or outage_active) else None
    eff_reason_code = norm.get("reason_code") if (in_cooldown or cb_tripped or outage_active) else None
    return {
        "provider": norm["provider"],
        "in_cooldown": in_cooldown,
        "blocked": blocked,
        "outage_active": outage_active,
        "reset_at_iso": next_retry_iso,
        "next_retry_at": next_retry_iso,
        "wait_sec": wait_sec,
        "reason": eff_reason,
        "reason_code": eff_reason_code,
        "reason_detail": norm.get("reason_detail"),
        "first_failed_at": norm.get("first_failed_at"),
        "last_failed_at": norm.get("last_failed_at"),
        "consecutive_failures": int(norm.get("consecutive_failures") or 0),
        "telegram_notified_at": norm.get("telegram_notified_at"),
        "circuit_breaker_tripped": cb_tripped,
        "cold_boot_circuit_open": cb_tripped,
        "cold_boot_circuit_reason_code": norm.get("cold_boot_circuit_reason_code"),
        "cold_boot_circuit_reason": norm.get("cold_boot_circuit_reason"),
        "cold_boot_circuit_opened_at": norm.get("cold_boot_circuit_opened_at"),
        "waiting_repos": list(norm.get("waiting_repos") or ()),
    }


def get_due_quota_work(
    now_epoch: Optional[float] = None,
    *,
    include_cooled_down: bool = False,
    include_expired: bool = False,
    paths: Optional[RsiPaths] = None,
) -> List[Dict[str, Any]]:
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    cooldowns = doc.get("provider_cooldowns") or {}
    due: List[Dict[str, Any]] = []
    for item in doc["pending_items"]:
        attempts = int(item.get("attempts") or 0)
        max_att = int(item.get("max_attempts") or MAX_QUOTA_QUEUE_ATTEMPTS)
        is_exp = str(item.get("status") or "").lower() == "expired" or attempts >= max_att
        if is_exp and not include_expired:
            continue
        if not include_cooled_down:
            item_prov = str(item.get("provider") or "").strip()
            if item_prov and item_prov in cooldowns:
                cd_state = _eval_cooldown_record(item_prov, cooldowns.get(item_prov), now_sec)
                if cd_state["blocked"]:
                    continue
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
    cooldown_sec: Optional[float] = None,
    reason: str = "rate_limited",
    reason_code: Optional[str] = None,
    reason_detail: Optional[str] = None,
    terminal_cold_boot: bool = False,
    waiting_repos: Optional[Sequence[str]] = None,
    increment_failure: bool = True,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Atomically records a provider outage/cooldown with bounded exponential backoff (`5m->10m->20m->30m`) and optional circuit breaker."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        prev = doc["provider_cooldowns"].get(pk)
        prev_active = bool(
            isinstance(prev, Mapping)
            and (
                prev.get("outage_active")
                or prev.get("circuit_breaker_tripped")
                or (
                    _parse_iso_epoch_sec(prev.get("next_retry_at") or prev.get("reset_at_iso")) is not None
                    and now_sec < (_parse_iso_epoch_sec(prev.get("next_retry_at") or prev.get("reset_at_iso")) or 0.0)
                )
            )
        )
        prev_fails = int(prev.get("consecutive_failures") or 0) if (prev and prev_active) else 0
        new_fails = (prev_fails + 1) if increment_failure else max(1, prev_fails)

        if reset_at_iso:
            eff_reset = str(reset_at_iso)
        elif cooldown_sec is not None:
            eff_reset = _format_epoch_iso(now_sec + max(1.0, float(cooldown_sec)))
        else:
            eff_reset = _format_epoch_iso(now_sec + compute_provider_outage_backoff_sec(new_fails))

        eff_code = str(reason_code or reason or "rate_limited").strip() or "rate_limited"
        eff_reason = str(reason or eff_code or "rate_limited").strip() or eff_code
        eff_detail = (
            str(reason_detail).strip()
            if isinstance(reason_detail, str) and reason_detail.strip()
            else (str(prev.get("reason_detail") or "").strip() or None if (prev and prev_active) else None)
        )
        is_terminal = bool(terminal_cold_boot) or (eff_code.upper() in TERMINAL_COLD_BOOT_CODES)
        cb_open = bool(is_terminal or (prev.get("circuit_breaker_tripped") if (prev and prev_active) else False))
        prev_repos = list(prev.get("waiting_repos") or ()) if (prev and prev_active) else []
        merged_repos = _dedupe_str_list([*prev_repos, *(waiting_repos or ())])

        first_failed_at = (
            str(prev.get("first_failed_at") or prev.get("recorded_at") or now_ts)
            if (prev and prev_active)
            else now_ts
        )
        tg_notified_at = prev.get("telegram_notified_at") if (prev and prev_active) else None

        if is_terminal:
            cb_reason_code: Optional[str] = eff_code
            cb_reason: Optional[str] = eff_detail or eff_code
            cb_opened_at: Optional[str] = (
                str(prev.get("cold_boot_circuit_opened_at"))
                if (prev and prev.get("circuit_breaker_tripped") and prev.get("cold_boot_circuit_opened_at"))
                else now_ts
            )
        elif cb_open and prev:
            cb_reason_code = prev.get("cold_boot_circuit_reason_code") or eff_code
            cb_reason = prev.get("cold_boot_circuit_reason") or eff_detail
            cb_opened_at = prev.get("cold_boot_circuit_opened_at") or now_ts
        else:
            cb_reason_code = None
            cb_reason = None
            cb_opened_at = None

        doc["provider_cooldowns"][pk] = {
            "provider": pk,
            "outage_active": True,
            "reason": eff_reason,
            "reason_code": eff_code,
            "reason_detail": eff_detail,
            "first_failed_at": first_failed_at,
            "last_failed_at": now_ts,
            "recorded_at": now_ts,
            "recovered_at": None,
            "consecutive_failures": new_fails,
            "next_retry_at": eff_reset,
            "reset_at_iso": eff_reset,
            "telegram_notified_at": tg_notified_at,
            "circuit_breaker_tripped": cb_open,
            "cold_boot_circuit_open": cb_open,
            "cold_boot_circuit_reason_code": cb_reason_code,
            "cold_boot_circuit_reason": cb_reason,
            "cold_boot_circuit_opened_at": cb_opened_at,
            "waiting_repos": merged_repos,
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
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    rec = doc["provider_cooldowns"].get(str(provider_key))
    return _eval_cooldown_record(str(provider_key), rec, now_sec)


def get_all_provider_outages(
    *,
    only_active: bool = True,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Dict[str, Any]]:
    """Returns normalized provider outage/cooldown/circuit-breaker records keyed by provider."""
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    out: Dict[str, Dict[str, Any]] = {}
    for pk, rec in sorted((doc.get("provider_cooldowns") or {}).items()):
        st = _eval_cooldown_record(pk, rec, now_sec)
        if only_active and not (st["outage_active"] or st["in_cooldown"] or st["circuit_breaker_tripped"]):
            continue
        out[pk] = st
    return out


def is_cold_boot_circuit_open(
    provider_key: str = "platodoom-colab",
    *,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Returns whether the terminal cold-boot circuit breaker is currently open for `provider_key`."""
    st = is_provider_in_cooldown(provider_key, paths=paths)
    is_open = bool(st.get("circuit_breaker_tripped"))
    return {
        "open": is_open,
        "provider": str(provider_key),
        "reason_code": st.get("cold_boot_circuit_reason_code") or (st.get("reason_code") if is_open else None),
        "reason": st.get("cold_boot_circuit_reason") or (st.get("reason_detail") if is_open else None),
        "opened_at": st.get("cold_boot_circuit_opened_at") if is_open else None,
    }


def claim_provider_outage_telegram_alert(
    provider_key: str,
    *,
    waiting_repos: Optional[Sequence[str]] = None,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Atomically claims the single consolidated Telegram outage alert for an active provider outage."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        rec = doc["provider_cooldowns"].get(pk)
        if rec is None:
            rec = _normalize_cooldown_record(
                pk,
                {
                    "provider": pk,
                    "outage_active": True,
                    "reason": "COLAB_UNAVAILABLE",
                    "reason_code": "COLAB_UNAVAILABLE",
                    "first_failed_at": now_ts,
                    "last_failed_at": now_ts,
                    "recorded_at": now_ts,
                    "consecutive_failures": 1,
                },
            )
            doc["provider_cooldowns"][pk] = rec

        merged_repos = _dedupe_str_list([*(rec.get("waiting_repos") or ()), *(waiting_repos or ())])
        repos_changed = merged_repos != list(rec.get("waiting_repos") or ())
        rec["waiting_repos"] = merged_repos

        existing_notified = rec.get("telegram_notified_at")
        if isinstance(existing_notified, str) and existing_notified.strip():
            if repos_changed:
                doc["updated_at"] = now_ts
                write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
            return {
                "should_notify": False,
                "notified_at": existing_notified,
                "outage": dict(rec),
            }

        rec["telegram_notified_at"] = now_ts
        rec["outage_active"] = True
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return {
            "should_notify": True,
            "notified_at": now_ts,
            "outage": dict(rec),
        }


def clear_provider_cooldown(
    provider_key: str,
    *,
    clear_circuit_breaker: bool = True,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Atomically clears an active provider outage/cooldown, resets `consecutive_failures = 0`, and optionally closes the circuit breaker."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        prev = doc["provider_cooldowns"].get(pk)
        if prev is None:
            return {
                "cleared": False,
                "was_outage_active": False,
                "was_telegram_notified": False,
                "previous": None,
            }
        prev_copy = dict(prev)
        was_outage = bool(
            prev.get("outage_active")
            or prev.get("circuit_breaker_tripped")
            or prev.get("next_retry_at")
            or prev.get("reset_at_iso")
        )
        was_notified = bool(prev.get("telegram_notified_at"))

        prev["outage_active"] = False
        prev["consecutive_failures"] = 0
        prev["next_retry_at"] = None
        prev["reset_at_iso"] = None
        prev["telegram_notified_at"] = None
        prev["waiting_repos"] = []
        prev["recovered_at"] = now_ts
        prev["reason"] = None
        prev["reason_code"] = None
        prev["reason_detail"] = None
        if clear_circuit_breaker:
            prev["circuit_breaker_tripped"] = False
            prev["cold_boot_circuit_open"] = False
            prev["cold_boot_circuit_reason_code"] = None
            prev["cold_boot_circuit_reason"] = None
            prev["cold_boot_circuit_opened_at"] = None

        doc["provider_cooldowns"][pk] = prev
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return {
            "cleared": bool(was_outage or was_notified),
            "was_outage_active": was_outage,
            "was_telegram_notified": was_notified,
            "previous": prev_copy,
        }


def reset_cold_boot_circuit_breaker(
    provider_key: str = "platodoom-colab",
    *,
    clear_cooldown: bool = True,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Atomically resets the cold-boot circuit breaker (and clears outage cooldown when `clear_cooldown=True`)."""
    resolved, store_path, lock_path = _quota_queue_paths(paths)
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    now_ts = _format_epoch_iso(now_sec)
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"

    with _state_file_mutex(resolved, lock_path):
        doc = _normalize_quota_queue(read_json_safe(store_path))
        prev = doc["provider_cooldowns"].get(pk)
        if prev is None:
            return {"was_open": False, "cleared_cooldown": False, "previous": None}
        prev_copy = dict(prev)
        was_open = bool(prev.get("circuit_breaker_tripped") or prev.get("cold_boot_circuit_open"))
        was_cd = bool(
            prev.get("outage_active")
            or prev.get("next_retry_at")
            or prev.get("reset_at_iso")
            or prev.get("telegram_notified_at")
        )
        prev["circuit_breaker_tripped"] = False
        prev["cold_boot_circuit_open"] = False
        prev["cold_boot_circuit_reason_code"] = None
        prev["cold_boot_circuit_reason"] = None
        prev["cold_boot_circuit_opened_at"] = None
        if clear_cooldown:
            prev["outage_active"] = False
            prev["consecutive_failures"] = 0
            prev["next_retry_at"] = None
            prev["reset_at_iso"] = None
            prev["telegram_notified_at"] = None
            prev["waiting_repos"] = []
            prev["reason"] = None
            prev["reason_code"] = None
            prev["reason_detail"] = None
            prev["recovered_at"] = now_ts
        doc["provider_cooldowns"][pk] = prev
        doc["updated_at"] = now_ts
        write_atomic_json(store_path, doc, fsync_dir=True, mode=0o600)
        return {
            "was_open": was_open,
            "cleared_cooldown": bool(clear_cooldown and was_cd),
            "previous": prev_copy,
        }


def get_earliest_quota_reset(
    *,
    provider_keys: Optional[Sequence[str]] = None,
    now_epoch: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
) -> Optional[Dict[str, Any]]:
    now_sec = float(now_epoch) if now_epoch is not None else _time.time()
    doc = load_quota_queue(paths=paths)
    allowed = {str(k) for k in provider_keys} if provider_keys is not None else None
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    for pk, rec in doc["provider_cooldowns"].items():
        if allowed is not None and pk not in allowed:
            continue
        next_iso = rec.get("next_retry_at") or rec.get("reset_at_iso")
        ep = _parse_iso_epoch_sec(next_iso)
        if ep is not None and ep > now_sec:
            if best is None or ep < best[0]:
                best = (
                    ep,
                    {
                        "provider": pk,
                        "reset_at_iso": next_iso,
                        "next_retry_at": next_iso,
                        "wait_sec": round(ep - now_sec, 2),
                        "reason": rec.get("reason"),
                        "reason_code": rec.get("reason_code"),
                    },
                )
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

