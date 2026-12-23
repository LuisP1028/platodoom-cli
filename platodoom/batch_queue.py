"""
platodoom/batch_queue.py — Canonical GCS Sharded FIFO Batch Queue Engine, Covering Metadata
Index, OCC Atomic Claiming, Fencing-Token Lease Heartbeats, Stale-Lease Reclamation,
Per-Clip Checkpoint Tracking, Bounded Transient Retries & Archive Compaction.

Storage & Concurrency Architecture (Spec 004):
  - Dual independent FIFO queues in `{GCS Single Source of Truth}`:
      * `gs://<bucket>/queue/episodes/<batch_job_id>.json` (drained by `MiniMax_H3_Episode_Batch.ipynb`)
      * `gs://<bucket>/queue/swap/<batch_job_id>.json` (drained by `MiniMax_H3_Character_Swap_Batch.ipynb`)
  - Cold archive partition (`queue/<kind>/archive/<YYYY-MM>/<batch_job_id>.json`) isolated via
    `delimiter="/"` so hot queue inspections stay `O(active_hot_set)` forever (`<= 3 s`, `0` `get_json` reads).
  - Inline GCS custom `metadata` (`bj_*` keys) written atomically in every multipart JSON upload.
  - Single-object strong linearizability via GCS `ifGenerationMatch` CAS + UUID `lease_token` fencing.
  - Pure Python standard library (`<= 50 ms` import budget; zero eager third-party imports).
"""

from __future__ import annotations

import collections
import copy
from datetime import datetime, timezone
import os
import re
import secrets
import threading
import time
from typing import Any, Callable, Dict, List, Literal, Mapping, Optional, Sequence, Set, Tuple
import uuid

from platodoom.config import DEFAULT_USER_CONFIG_SCHEMA
from platodoom.gcs_storage import FilmsGCSStore, GCSStorageError

QueueKind = Literal["episodes", "swap"]
BatchJobState = Literal[
    "PENDING_COMPILE",
    "QUEUED",
    "CLAIMED",
    "RENDERING",
    "POST_PROCESSING",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
]

VALID_QUEUE_KINDS: Tuple[str, ...] = ("episodes", "swap")
VALID_JOB_SOURCES: Tuple[str, ...] = ("studio", "website")
VALID_JOB_STATES: Tuple[str, ...] = (
    "PENDING_COMPILE",
    "QUEUED",
    "CLAIMED",
    "RENDERING",
    "POST_PROCESSING",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)
ACTIVE_LEASED_STATES: frozenset[str] = frozenset({"CLAIMED", "RENDERING", "POST_PROCESSING"})
TERMINAL_STATES: frozenset[str] = frozenset({"COMPLETED", "FAILED", "CANCELLED"})

DEFAULT_LEASE_TTL_SEC: int = int(DEFAULT_USER_CONFIG_SCHEMA["batch"]["lease_ttl_sec"])
DEFAULT_HEARTBEAT_INTERVAL_SEC: int = int(DEFAULT_USER_CONFIG_SCHEMA["batch"]["heartbeat_interval_sec"])
DEFAULT_MAX_TRANSIENT_RETRIES: int = int(DEFAULT_USER_CONFIG_SCHEMA["batch"]["max_transient_retries"])
DEFAULT_ARCHIVE_AFTER_HOURS: float = float(DEFAULT_USER_CONFIG_SCHEMA["batch"]["archive_completed_after_hours"])
FAILED_RETENTION_DAYS: float = 90.0

BATCH_JOB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,79}$")
MAX_JOB_CACHE_ENTRIES: int = 1024

_MONOTONIC_CLOCK_LOCK = threading.Lock()
_LAST_MONOTONIC_US: int = 0

_JOB_CACHE_LOCK = threading.Lock()
_JOB_DOC_CACHE: "collections.OrderedDict[Tuple[str, str, str], Dict[str, Any]]" = collections.OrderedDict()


class BatchQueueError(GCSStorageError):
    """Structured batch queue state-machine, validation, or fencing error."""


class LeaseFencedOutError(BatchQueueError):
    """Raised when a zombie/preempted worker's `lease_token` no longer owns the job."""

    def __init__(self, message: str, *, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            "LEASE_LOST_TO_NEWER_WORKER",
            message,
            status_code=409,
            details=details or {},
        )


class JobCancelledError(BatchQueueError):
    """Raised when an active worker observes operator cancellation on a batch job."""

    def __init__(self, message: str, *, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            "JOB_CANCELLED",
            message,
            status_code=409,
            details=details or {},
        )


# ---------------------------------------------------------------------------
# Deterministic Timestamps, IDs & Path Helpers
# ---------------------------------------------------------------------------
def _monotonic_utc_iso(now_epoch: Optional[float] = None) -> str:
    """
    Returns a fixed-width microsecond UTC ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SS.ffffffZ`).
    Enforces strict process-local monotonicity when `now_epoch is None` so back-to-back
    enqueues never collide on `queued_at`.
    """
    global _LAST_MONOTONIC_US
    if now_epoch is not None:
        us = int(round(float(now_epoch) * 1_000_000))
    else:
        with _MONOTONIC_CLOCK_LOCK:
            raw_us = int(time.time() * 1_000_000)
            if raw_us <= _LAST_MONOTONIC_US:
                raw_us = _LAST_MONOTONIC_US + 1
            _LAST_MONOTONIC_US = raw_us
            us = raw_us
    sec, rem_us = divmod(us, 1_000_000)
    dt_obj = datetime.fromtimestamp(sec, tz=timezone.utc).replace(microsecond=rem_us)
    return dt_obj.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _epoch_to_utc_iso(epoch_sec: float) -> str:
    dt_obj = datetime.fromtimestamp(float(epoch_sec), tz=timezone.utc)
    return dt_obj.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _parse_iso_or_epoch_to_float(raw: Any) -> float:
    if raw is None:
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw) if float(raw) > 0 else 0.0
    s = str(raw).strip()
    if not s or s == "0":
        return 0.0
    try:
        val = float(s)
        return val if val > 0 else 0.0
    except ValueError:
        pass
    norm = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        parsed = datetime.fromisoformat(norm)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return float(parsed.timestamp())
    except ValueError:
        return 0.0


def normalize_queue_kind(raw_kind: Any) -> QueueKind:
    cleaned = str(raw_kind or "").strip().lower()
    if cleaned in ("episode", "episodes", "scene", "scenes", "ref2va"):
        return "episodes"
    if cleaned in ("swap", "swaps", "character_swap", "character-swap"):
        return "swap"
    raise BatchQueueError(
        "INVALID_QUEUE_KIND",
        f"Unsupported queue_kind {raw_kind!r}. Expected 'episodes' or 'swap'.",
        status_code=400,
    )


def generate_batch_job_id(queue_kind: str = "episodes", *, explicit_id: Optional[str] = None) -> str:
    qkind = normalize_queue_kind(queue_kind)
    if explicit_id is not None and str(explicit_id).strip():
        slug = re.sub(r"[^a-z0-9_-]+", "_", str(explicit_id).strip().lower()).strip("_-")
        if slug and not slug[0].isalnum():
            slug = f"bj_{slug}"
        if len(slug) < 4:
            slug = f"bj_{slug}_{secrets.token_hex(3)}"
        slug = slug[:80].rstrip("_-")
        if BATCH_JOB_ID_RE.fullmatch(slug):
            return slug
    prefix = "bje" if qkind == "episodes" else "bjs"
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%Sz")
    return f"{prefix}_{ts}_{secrets.token_hex(4)}"


def validate_batch_job_id(batch_job_id: Any) -> str:
    cleaned = str(batch_job_id or "").strip().lower()
    if not BATCH_JOB_ID_RE.fullmatch(cleaned):
        raise BatchQueueError(
            "INVALID_BATCH_JOB_ID",
            f"Invalid batch_job_id {batch_job_id!r}; expected lowercase alphanumeric/hyphen/underscore (4..80 chars).",
            status_code=400,
        )
    return cleaned


def queue_prefix_for_kind(queue_kind: str) -> str:
    qkind = normalize_queue_kind(queue_kind)
    return f"queue/{qkind}/"


def job_object_path(queue_kind: str, batch_job_id: str) -> str:
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    return f"queue/{qkind}/{jid}.json"


def archive_object_path(queue_kind: str, batch_job_id: str, *, timestamp_iso: Optional[str] = None) -> str:
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    ym = "1970-01"
    ts = str(timestamp_iso or "").strip()
    if len(ts) >= 7 and re.fullmatch(r"\d{4}-\d{2}", ts[:7]):
        ym = ts[:7]
    else:
        ym = datetime.now(timezone.utc).strftime("%Y-%m")
    return f"queue/{qkind}/archive/{ym}/{jid}.json"


# ---------------------------------------------------------------------------
# Generation-Keyed In-Memory LRU Cache (Eliminates Repeated Poll GETs)
# ---------------------------------------------------------------------------
def _cache_put_job_doc(bucket: str, object_path: str, generation: str, doc: Mapping[str, Any]) -> None:
    if not bucket or not object_path or not generation or generation == "0":
        return
    key = (str(bucket), str(object_path), str(generation))
    snap = copy.deepcopy(dict(doc))
    with _JOB_CACHE_LOCK:
        if key in _JOB_DOC_CACHE:
            _JOB_DOC_CACHE.move_to_end(key)
        _JOB_DOC_CACHE[key] = snap
        while len(_JOB_DOC_CACHE) > MAX_JOB_CACHE_ENTRIES:
            _JOB_DOC_CACHE.popitem(last=False)


def _cache_get_job_doc(bucket: str, object_path: str, generation: str) -> Optional[Dict[str, Any]]:
    if not bucket or not object_path or not generation or generation == "0":
        return None
    key = (str(bucket), str(object_path), str(generation))
    with _JOB_CACHE_LOCK:
        hit = _JOB_DOC_CACHE.get(key)
        if hit is None:
            return None
        _JOB_DOC_CACHE.move_to_end(key)
        return copy.deepcopy(hit)


def _get_job_json_cached(
    gcs: FilmsGCSStore,
    object_path: str,
    *,
    expected_generation: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], str]:
    bucket = str(getattr(gcs, "bucket", "") or "")
    if expected_generation and expected_generation != "0":
        cached = _cache_get_job_doc(bucket, object_path, expected_generation)
        if cached is not None:
            return _normalize_and_sync_job_record(cached), expected_generation
    doc, gen = gcs.get_json(object_path, default=None)
    if doc is None:
        return None, "0"
    norm = _normalize_and_sync_job_record(doc)
    _cache_put_job_doc(bucket, object_path, gen, norm)
    return norm, gen


# ---------------------------------------------------------------------------
# Canonical Schema Normalization & Covering GCS Metadata (`bj_*`)
# ---------------------------------------------------------------------------
def _normalize_and_sync_job_record(raw: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Ensures canonical nested structures (`lease`, `attempts`, `progress`, `error`, `outputs`)
    and top-level convenience fields (`render_profile_id`, `render_profile`, `worker_id`,
    `lease_token`, `lease_expires_at`, `attempt`, `last_error`, `submission_payload`, `compile_input`)
    stay strictly synchronized across all producers and consumers.
    """
    doc = copy.deepcopy(dict(raw))
    qkind = normalize_queue_kind(doc.get("queue_kind") or "episodes")
    jid = validate_batch_job_id(doc.get("batch_job_id") or generate_batch_job_id(qkind))
    state = str(doc.get("state") or "QUEUED").strip().upper()
    if state not in VALID_JOB_STATES:
        raise BatchQueueError("INVALID_JOB_STATE", f"Invalid batch job state {state!r}.", status_code=400)

    source = str(doc.get("source") or "studio").strip().lower()
    if source not in VALID_JOB_SOURCES:
        source = "website" if state == "PENDING_COMPILE" else "studio"

    channel_id = str(doc.get("channel_id") or ("character-swap" if qkind == "swap" else "knightcore")).strip().lower()
    channel_title = str(doc.get("channel_title") or channel_id).strip() or channel_id
    aspect_ratio = str(doc.get("aspect_ratio") or "9:16").strip()
    if aspect_ratio not in ("9:16", "16:9", "1:1"):
        aspect_ratio = "9:16"

    rp_id = str(
        doc.get("render_profile_id")
        or doc.get("render_profile")
        or ("swap_hero_30step" if qkind == "swap" else "realism_30step")
    ).strip()
    exec_mode = str(
        doc.get("execution_mode")
        or ("full_swap" if qkind == "swap" else "episode")
    ).strip()
    watermark_enabled = bool(doc.get("watermark_enabled", True))

    now_iso = _monotonic_utc_iso()
    created_at = str(doc.get("created_at") or now_iso)
    queued_at_raw = doc.get("queued_at")
    queued_at: Optional[str] = str(queued_at_raw).strip() if queued_at_raw else None
    if state != "PENDING_COMPILE" and not queued_at and state not in ("CANCELLED", "FAILED"):
        queued_at = created_at
    started_at = str(doc["started_at"]).strip() if doc.get("started_at") else None
    completed_at = str(doc["completed_at"]).strip() if doc.get("completed_at") else None
    updated_at = str(doc.get("updated_at") or now_iso)

    target_id = str(doc.get("target_id") or "").strip()
    manifest_obj = str(doc["manifest_object_path"]).strip() if doc.get("manifest_object_path") else None
    sub_payload = doc.get("submission_payload") if doc.get("submission_payload") is not None else doc.get("compile_input")
    submission_payload = copy.deepcopy(dict(sub_payload)) if isinstance(sub_payload, Mapping) else None
    submission_obj_path = str(doc["submission_object_path"]).strip() if doc.get("submission_object_path") else None

    clip_count = max(1, int(doc.get("clip_count") or 1))
    completed_clips_raw = doc.get("completed_clips")
    if isinstance(completed_clips_raw, Sequence) and not isinstance(completed_clips_raw, (str, bytes)):
        completed_clips = sorted({int(x) for x in completed_clips_raw if int(x) >= 1})
    else:
        completed_clips = []

    default_ckpt_prefix = (
        f"channels/{channel_id}/episodes/{target_id}/"
        if (qkind == "episodes" and target_id)
        else (f"channels/{channel_id}/jobs/{target_id}/" if target_id else "")
    )
    checkpoint_prefix = str(doc.get("checkpoint_prefix") or default_ckpt_prefix)

    # Lease normalization
    raw_lease = doc.get("lease") if isinstance(doc.get("lease"), Mapping) else {}
    worker_id = raw_lease.get("worker_id") if "worker_id" in raw_lease else doc.get("worker_id")
    lease_token = raw_lease.get("lease_token") if "lease_token" in raw_lease else doc.get("lease_token")
    claimed_at = raw_lease.get("claimed_at") if "claimed_at" in raw_lease else doc.get("claimed_at")
    heartbeat_at = raw_lease.get("heartbeat_at") if "heartbeat_at" in raw_lease else doc.get("heartbeat_at")
    lease_exp_at = raw_lease.get("lease_expires_at") if "lease_expires_at" in raw_lease else doc.get("lease_expires_at")
    lease_exp_epoch = float(raw_lease.get("lease_expires_epoch") or 0.0)
    if lease_exp_epoch <= 0.0 and lease_exp_at:
        lease_exp_epoch = _parse_iso_or_epoch_to_float(lease_exp_at)
    elif lease_exp_epoch > 0.0 and not lease_exp_at:
        lease_exp_at = _epoch_to_utc_iso(lease_exp_epoch)
    if state not in ACTIVE_LEASED_STATES:
        lease_exp_epoch = 0.0
        lease_exp_at = None

    lease_block: Dict[str, Any] = {
        "worker_id": str(worker_id) if worker_id else None,
        "lease_token": str(lease_token) if lease_token else None,
        "claimed_at": str(claimed_at) if claimed_at else None,
        "heartbeat_at": str(heartbeat_at) if heartbeat_at else None,
        "lease_expires_at": str(lease_exp_at) if lease_exp_at else None,
        "lease_expires_epoch": round(lease_exp_epoch, 3) if lease_exp_epoch > 0 else 0.0,
    }

    # Attempts normalization
    raw_attempts = doc.get("attempts") if isinstance(doc.get("attempts"), Mapping) else {}
    attempt_count = int(
        raw_attempts.get("attempt_count")
        if raw_attempts.get("attempt_count") is not None
        else (doc.get("attempt") or 0)
    )
    max_retries = int(doc.get("max_transient_retries", DEFAULT_MAX_TRANSIENT_RETRIES))
    max_attempts = int(raw_attempts.get("max_attempts") or (1 + max(0, max_retries)))
    history = list(raw_attempts.get("history") or [])
    attempts_block: Dict[str, Any] = {
        "attempt_count": max(0, attempt_count),
        "max_attempts": max(1, max_attempts),
        "history": history,
    }

    # Progress normalization
    raw_prog = doc.get("progress") if isinstance(doc.get("progress"), Mapping) else {}
    prog_stage = str(raw_prog.get("stage") or state.lower()).strip()
    prog_label = str(raw_prog.get("label") or raw_prog.get("detail") or state).strip()
    clip_curr = int(raw_prog.get("clip_current") if raw_prog.get("clip_current") is not None else raw_prog.get("current_clip") or len(completed_clips))
    clip_tot = int(raw_prog.get("clip_total") if raw_prog.get("clip_total") is not None else raw_prog.get("total_clips") or clip_count)
    win_curr = int(raw_prog.get("window_current") or 0)
    win_tot = int(raw_prog.get("window_total") or 0)
    progress_block: Dict[str, Any] = {
        "stage": prog_stage,
        "label": prog_label,
        "detail": prog_label,
        "clip_current": clip_curr,
        "clip_total": clip_tot,
        "completed_clips": len(completed_clips),
        "total_clips": clip_tot,
        "current_clip": clip_curr,
        "window_current": win_curr,
        "window_total": win_tot,
    }

    # Error normalization
    raw_err = doc.get("error") if doc.get("error") is not None else doc.get("last_error")
    error_block: Optional[Dict[str, Any]] = None
    if isinstance(raw_err, Mapping) and (raw_err.get("code") or raw_err.get("message")):
        error_block = {
            "code": str(raw_err.get("code") or "BATCH_JOB_ERROR"),
            "message": str(raw_err.get("message") or ""),
            "stage": str(raw_err.get("stage") or prog_stage),
            "retryable": bool(raw_err.get("retryable", False)),
            "failed_at": str(raw_err.get("failed_at") or updated_at),
        }

    outputs_block = copy.deepcopy(dict(doc["outputs"])) if isinstance(doc.get("outputs"), Mapping) else None
    cancel_requested = bool(doc.get("cancel_requested", False)) or (state == "CANCELLED")

    return {
        "schema_version": 1,
        "batch_job_id": jid,
        "queue_kind": qkind,
        "state": state,
        "source": source,
        "channel_id": channel_id,
        "channel_title": channel_title,
        "aspect_ratio": aspect_ratio,
        "render_profile_id": rp_id,
        "render_profile": rp_id,
        "execution_mode": exec_mode,
        "watermark_enabled": watermark_enabled,
        "created_at": created_at,
        "queued_at": queued_at,
        "started_at": started_at,
        "updated_at": updated_at,
        "completed_at": completed_at,
        "target_id": target_id,
        "manifest_object_path": manifest_obj,
        "submission_object_path": submission_obj_path,
        "submission_payload": submission_payload,
        "compile_input": submission_payload,
        "checkpoint_prefix": checkpoint_prefix,
        "completed_clips": completed_clips,
        "clip_count": clip_count,
        "progress": progress_block,
        "lease": lease_block,
        "worker_id": lease_block["worker_id"],
        "lease_token": lease_block["lease_token"],
        "claimed_at": lease_block["claimed_at"],
        "heartbeat_at": lease_block["heartbeat_at"],
        "lease_expires_at": lease_block["lease_expires_at"],
        "attempts": attempts_block,
        "attempt": attempts_block["attempt_count"],
        "max_transient_retries": max(0, attempts_block["max_attempts"] - 1),
        "cancel_requested": cancel_requested,
        "error": error_block,
        "last_error": error_block,
        "outputs": outputs_block,
    }


def build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]:
    """
    Projects a `BatchJobRecord` into compact GCS custom `metadata` (`bj_*` string keys, `< 450 B`)
    enabling `O(1)` covering-index pre-checks (`<= 3 s` across both queues, `0` `get_json` reads).
    """
    norm = _normalize_and_sync_job_record(job)
    lease = norm["lease"]
    attempts = norm["attempts"]
    prog = norm["progress"]
    err = norm["error"]
    lease_exp_epoch = float(lease.get("lease_expires_epoch") or 0.0)
    return {
        "bj_schema": "1",
        "bj_id": str(norm["batch_job_id"]),
        "bj_queue": str(norm["queue_kind"]),
        "bj_state": str(norm["state"]),
        "bj_queued_at": str(norm["queued_at"] or ""),
        "bj_created_at": str(norm["created_at"] or ""),
        "bj_lease_exp": f"{lease_exp_epoch:.3f}" if lease_exp_epoch > 0.0 else "0",
        "bj_attempt": str(attempts["attempt_count"]),
        "bj_max_attempts": str(attempts["max_attempts"]),
        "bj_channel": str(norm["channel_id"]),
        "bj_source": str(norm["source"]),
        "bj_aspect": str(norm["aspect_ratio"]),
        "bj_profile": str(norm["render_profile_id"]),
        "bj_exec_mode": str(norm["execution_mode"]),
        "bj_target": str(norm["target_id"] or ""),
        "bj_progress": str(prog.get("label") or norm["state"])[:64],
        "bj_error_code": str(err["code"])[:48] if isinstance(err, Mapping) and err.get("code") else "",
    }


def _extract_index_summary_from_list_item(
    gcs: FilmsGCSStore,
    item: Mapping[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Extracts covering-index fields from a `gcs.list_objects` item without calling `get_json`.
    Falls back to a single targeted `_get_job_json_cached` ONLY if an object lacks `bj_state`.
    """
    obj_path = str(item.get("object_path") or item.get("name") or "").strip()
    if not obj_path.endswith(".json") or "/archive/" in obj_path or "/staged/" in obj_path:
        return None
    gen = str(item.get("generation") or "1")
    meta = item.get("metadata") if isinstance(item.get("metadata"), Mapping) else {}
    bj_state = str(meta.get("bj_state") or "").strip().upper()
    if bj_state in VALID_JOB_STATES:
        jid_fallback = os.path.basename(obj_path)[:-5]
        qkind_fallback = "swap" if obj_path.startswith("queue/swap/") else "episodes"
        lease_exp_epoch = _parse_iso_or_epoch_to_float(meta.get("bj_lease_exp"))
        try:
            att = int(meta.get("bj_attempt") or 0)
        except ValueError:
            att = 0
        try:
            max_att = int(meta.get("bj_max_attempts") or 3)
        except ValueError:
            max_att = 3
        return {
            "object_path": obj_path,
            "generation": gen,
            "updated_at": str(item.get("updated_at") or item.get("updated") or ""),
            "batch_job_id": str(meta.get("bj_id") or jid_fallback),
            "queue_kind": str(meta.get("bj_queue") or qkind_fallback),
            "state": bj_state,
            "queued_at": str(meta.get("bj_queued_at") or ""),
            "created_at": str(meta.get("bj_created_at") or item.get("created_at") or ""),
            "lease_expires_epoch": lease_exp_epoch,
            "attempt_count": att,
            "max_attempts": max_att,
            "channel_id": str(meta.get("bj_channel") or ""),
            "source": str(meta.get("bj_source") or "studio"),
            "aspect_ratio": str(meta.get("bj_aspect") or "9:16"),
            "render_profile_id": str(meta.get("bj_profile") or ""),
            "execution_mode": str(meta.get("bj_exec_mode") or ""),
            "target_id": str(meta.get("bj_target") or ""),
            "progress_label": str(meta.get("bj_progress") or bj_state),
            "error_code": str(meta.get("bj_error_code") or ""),
            "from_covering_metadata": True,
        }

    # Fallback for manually uploaded objects missing bj_state custom metadata
    doc, loaded_gen = _get_job_json_cached(gcs, obj_path, expected_generation=gen)
    if doc is None:
        return None
    proj = build_job_custom_metadata(doc)
    return {
        "object_path": obj_path,
        "generation": loaded_gen,
        "updated_at": str(doc.get("updated_at") or item.get("updated_at") or ""),
        "batch_job_id": proj["bj_id"],
        "queue_kind": proj["bj_queue"],
        "state": proj["bj_state"],
        "queued_at": proj["bj_queued_at"],
        "created_at": proj["bj_created_at"],
        "lease_expires_epoch": _parse_iso_or_epoch_to_float(proj["bj_lease_exp"]),
        "attempt_count": int(proj["bj_attempt"]),
        "max_attempts": int(proj["bj_max_attempts"]),
        "channel_id": proj["bj_channel"],
        "source": proj["bj_source"],
        "aspect_ratio": proj["bj_aspect"],
        "render_profile_id": proj["bj_profile"],
        "execution_mode": proj["bj_exec_mode"],
        "target_id": proj["bj_target"],
        "progress_label": proj["bj_progress"],
        "error_code": proj["bj_error_code"],
        "from_covering_metadata": False,
        "_hydrated_doc": doc,
    }


# ---------------------------------------------------------------------------
# Fast Covering-Index Queue Demand Inspection (`<= 3 s`, Zero `get_json` Calls)
# ---------------------------------------------------------------------------
def _summarize_single_queue_demand(
    gcs: FilmsGCSStore,
    queue_kind: str,
    *,
    now_epoch: float,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    qkind = normalize_queue_kind(queue_kind)
    listed = gcs.list_objects(queue_prefix_for_kind(qkind), delimiter="/", max_results=1000)
    raw_items = listed.get("items") or []

    pending_compile_count = 0
    queued_count = 0
    stale_reclaimable_count = 0
    active_leased_count = 0
    failed_count = 0
    completed_count = 0
    cancelled_count = 0
    required_profiles: Set[str] = set()
    summaries: List[Dict[str, Any]] = []

    for item in raw_items:
        if not isinstance(item, Mapping):
            continue
        s = _extract_index_summary_from_list_item(gcs, item)
        if s is None:
            continue
        summaries.append(s)
        st = s["state"]
        prof = s["render_profile_id"]
        if st == "PENDING_COMPILE":
            pending_compile_count += 1
        elif st == "QUEUED":
            queued_count += 1
            if prof:
                required_profiles.add(prof)
        elif st in ACTIVE_LEASED_STATES:
            exp = float(s["lease_expires_epoch"] or 0.0)
            if exp > 0.0 and exp < now_epoch:
                # Reclaimable (or needs immediate max-retry fail cleanup by worker)
                stale_reclaimable_count += 1
                if prof:
                    required_profiles.add(prof)
            else:
                active_leased_count += 1
                if prof:
                    required_profiles.add(prof)
        elif st == "FAILED":
            failed_count += 1
        elif st == "COMPLETED":
            completed_count += 1
        elif st == "CANCELLED":
            cancelled_count += 1

    eligible_gpu_count = queued_count + stale_reclaimable_count
    return (
        {
            "queue_kind": qkind,
            "pending_compile_count": pending_compile_count,
            "queued_count": queued_count,
            "stale_reclaimable_count": stale_reclaimable_count,
            "active_leased_count": active_leased_count,
            "failed_count": failed_count,
            "completed_count": completed_count,
            "cancelled_count": cancelled_count,
            "eligible_gpu_count": eligible_gpu_count,
            "required_profiles": sorted(required_profiles),
            "needs_turbo_lora": any(
                p in ("turbo_8step", "draft_turbo_8step", "swap_turbo_8step") for p in required_profiles
            ),
            "needs_realism_lora": (
                qkind == "episodes"
                and any(
                    p in ("realism_30step", "final_30step_realism", "final_30step", "realism")
                    for p in required_profiles
                )
            ),
            "total_hot_objects": len(summaries),
        },
        summaries,
    )


def inspect_queues_demand(
    gcs: FilmsGCSStore,
    *,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Executes 2 concurrent `list_objects(..., delimiter="/")` calls over `queue/episodes/`
    and `queue/swap/` (`<= 3 s` budget, `0` `get_json` calls when covering metadata is present).
    """
    from concurrent.futures import ThreadPoolExecutor

    t0 = time.perf_counter()
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_ep = pool.submit(_summarize_single_queue_demand, gcs, "episodes", now_epoch=eff_now)
        fut_sw = pool.submit(_summarize_single_queue_demand, gcs, "swap", now_epoch=eff_now)
        ep_demand, _ = fut_ep.result()
        sw_demand, _ = fut_sw.result()

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    any_pending = (ep_demand["pending_compile_count"] + sw_demand["pending_compile_count"]) > 0
    any_gpu = (ep_demand["eligible_gpu_count"] + sw_demand["eligible_gpu_count"]) > 0
    return {
        "ok": True,
        "elapsed_ms": elapsed_ms,
        "inspected_at": _monotonic_utc_iso(eff_now),
        "episodes": ep_demand,
        "swap": sw_demand,
        "any_pending_compile": any_pending,
        "any_gpu_demand": any_gpu,
    }


# ---------------------------------------------------------------------------
# Queue Listing for Studio UI & CLI (Generation-Cached Hydration)
# ---------------------------------------------------------------------------
def _hydrate_queue_jobs_for_display(
    gcs: FilmsGCSStore,
    summaries: Sequence[Mapping[str, Any]],
    *,
    include_completed: bool,
    limit: int,
    now_epoch: float,
) -> List[Dict[str, Any]]:
    active_group: List[Mapping[str, Any]] = []
    queued_group: List[Mapping[str, Any]] = []
    pending_group: List[Mapping[str, Any]] = []
    failed_group: List[Mapping[str, Any]] = []
    terminal_group: List[Mapping[str, Any]] = []

    for s in summaries:
        st = str(s.get("state") or "")
        if st in ACTIVE_LEASED_STATES:
            active_group.append(s)
        elif st == "QUEUED":
            queued_group.append(s)
        elif st == "PENDING_COMPILE":
            pending_group.append(s)
        elif st == "FAILED":
            failed_group.append(s)
        elif st in ("COMPLETED", "CANCELLED"):
            if include_completed:
                terminal_group.append(s)

    # Strict FIFO ascending order for active, queued, and pending_compile
    active_group.sort(key=lambda x: (str(x.get("queued_at") or x.get("created_at") or ""), str(x.get("batch_job_id") or "")))
    queued_group.sort(key=lambda x: (str(x.get("queued_at") or x.get("created_at") or ""), str(x.get("batch_job_id") or "")))
    pending_group.sort(key=lambda x: (str(x.get("created_at") or ""), str(x.get("batch_job_id") or "")))
    # Recent failures & completions newest first
    failed_group.sort(key=lambda x: (str(x.get("updated_at") or ""), str(x.get("batch_job_id") or "")), reverse=True)
    terminal_group.sort(key=lambda x: (str(x.get("updated_at") or ""), str(x.get("batch_job_id") or "")), reverse=True)

    ordered_summaries = (active_group + queued_group + pending_group + failed_group + terminal_group)[: max(1, int(limit))]

    fifo_pos_counter = 0
    hydrated_out: List[Dict[str, Any]] = []
    for s in ordered_summaries:
        obj_path = str(s["object_path"])
        gen = str(s["generation"])
        doc = s.get("_hydrated_doc")
        if not isinstance(doc, dict):
            doc, _ = _get_job_json_cached(gcs, obj_path, expected_generation=gen)
        if not isinstance(doc, dict):
            continue
        job_view = copy.deepcopy(doc)
        job_view["object_path"] = obj_path
        job_view["generation"] = gen
        st = job_view["state"]
        lease_exp = float((job_view.get("lease") or {}).get("lease_expires_epoch") or 0.0)
        is_stale = st in ACTIVE_LEASED_STATES and 0.0 < lease_exp < now_epoch
        job_view["lease_expired"] = is_stale
        if st in ("CLAIMED", "RENDERING", "POST_PROCESSING", "QUEUED", "PENDING_COMPILE"):
            fifo_pos_counter += 1
            job_view["fifo_position"] = fifo_pos_counter
        else:
            job_view["fifo_position"] = None
        hydrated_out.append(job_view)

    return hydrated_out


def list_batch_queue_jobs(
    gcs: FilmsGCSStore,
    *,
    queue_kind: Optional[str] = None,
    include_completed: bool = True,
    limit: int = 200,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Lists batch jobs in deterministic FIFO display order with generation-keyed LRU caching
    so Studio UI polling incurs zero `get_json` roundtrips on unchanged jobs.
    """
    t0 = time.perf_counter()
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    kinds: List[QueueKind] = (
        [normalize_queue_kind(queue_kind)]
        if (queue_kind and str(queue_kind).strip().lower() not in ("all", "*"))
        else ["episodes", "swap"]
    )

    counts_map: Dict[str, Dict[str, Any]] = {}
    jobs_map: Dict[str, List[Dict[str, Any]]] = {"episodes": [], "swap": []}

    if len(kinds) == 2:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_ep = pool.submit(_summarize_single_queue_demand, gcs, "episodes", now_epoch=eff_now)
            f_sw = pool.submit(_summarize_single_queue_demand, gcs, "swap", now_epoch=eff_now)
            ep_cnt, ep_sums = f_ep.result()
            sw_cnt, sw_sums = f_sw.result()
        counts_map["episodes"] = ep_cnt
        counts_map["swap"] = sw_cnt
        jobs_map["episodes"] = _hydrate_queue_jobs_for_display(
            gcs, ep_sums, include_completed=include_completed, limit=limit, now_epoch=eff_now
        )
        jobs_map["swap"] = _hydrate_queue_jobs_for_display(
            gcs, sw_sums, include_completed=include_completed, limit=limit, now_epoch=eff_now
        )
    else:
        only_k = kinds[0]
        cnt, sums = _summarize_single_queue_demand(gcs, only_k, now_epoch=eff_now)
        counts_map[only_k] = cnt
        jobs_map[only_k] = _hydrate_queue_jobs_for_display(
            gcs, sums, include_completed=include_completed, limit=limit, now_epoch=eff_now
        )
        other_k: QueueKind = "swap" if only_k == "episodes" else "episodes"
        counts_map[other_k] = {
            "queue_kind": other_k,
            "pending_compile_count": 0,
            "queued_count": 0,
            "stale_reclaimable_count": 0,
            "active_leased_count": 0,
            "failed_count": 0,
            "completed_count": 0,
            "cancelled_count": 0,
            "eligible_gpu_count": 0,
            "required_profiles": [],
            "needs_turbo_lora": False,
            "needs_realism_lora": False,
            "total_hot_objects": 0,
        }

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": True,
        "elapsed_ms": elapsed_ms,
        "episodes": jobs_map["episodes"],
        "swap": jobs_map["swap"],
        "counts": counts_map,
        "any_pending_compile": (
            counts_map["episodes"]["pending_compile_count"] + counts_map["swap"]["pending_compile_count"]
        ) > 0,
        "any_gpu_demand": (
            counts_map["episodes"]["eligible_gpu_count"] + counts_map["swap"]["eligible_gpu_count"]
        ) > 0,
    }


list_batch_jobs = list_batch_queue_jobs


# ---------------------------------------------------------------------------
# Enqueue Operations (Topological Commit Order: Assets -> Manifest -> Queue Job)
# ---------------------------------------------------------------------------
def _write_new_job_record(
    gcs: FilmsGCSStore,
    job_record: Mapping[str, Any],
) -> Tuple[Dict[str, Any], str, str]:
    norm = _normalize_and_sync_job_record(job_record)
    obj_path = job_object_path(norm["queue_kind"], norm["batch_job_id"])
    meta = build_job_custom_metadata(norm)
    written = gcs.put_json(obj_path, norm, if_generation_match=0, custom_metadata=meta)
    gen = str(written.get("generation") or "1")
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), obj_path, gen, norm)
    return norm, obj_path, gen


def enqueue_studio_episode_job(
    store: Any,
    channel_id: str,
    manifest: Mapping[str, Any],
    *,
    source: str = "studio",
    batch_job_id: Optional[str] = None,
    max_transient_retries: int = DEFAULT_MAX_TRANSIENT_RETRIES,
) -> Dict[str, Any]:
    """
    Validates & publishes `episode.json` (plus GCS asset verification and watermark logo sync)
    via `ChannelGCSStore.publish_episode_manifest`, then atomically commits a `QUEUED`
    `BatchJobRecord` at `queue/episodes/<batch_job_id>.json` (`ifGenerationMatch=0`).
    """
    pub = store.publish_episode_manifest(channel_id, manifest)
    normalized_ep = pub["episode"]
    gcs: FilmsGCSStore = store._gcs()
    cid = str(pub["channel_id"])
    ep_id = str(pub["episode_id"])
    manifest_path = str(pub["object_path"])

    vspec = normalized_ep.get("video_spec") if isinstance(normalized_ep.get("video_spec"), Mapping) else {}
    aspect = str(vspec.get("aspect_ratio") or normalized_ep.get("aspect_ratio") or "9:16")
    rp = normalized_ep.get("render_profile") if isinstance(normalized_ep.get("render_profile"), Mapping) else {}
    rp_id = str(rp.get("profile_id") or normalized_ep.get("render_profile") or "realism_30step")
    clip_count = max(1, int(normalized_ep.get("clip_count") or len(normalized_ep.get("clips") or []) or 1))
    wm_enabled = bool(normalized_ep.get("watermark_enabled", True))
    ch_title = str(normalized_ep.get("channel_title") or cid)

    now_iso = _monotonic_utc_iso()
    jid = generate_batch_job_id("episodes", explicit_id=batch_job_id)
    eff_source = str(source or "studio").strip().lower()
    if eff_source not in VALID_JOB_SOURCES:
        eff_source = "studio"

    record = {
        "schema_version": 1,
        "batch_job_id": jid,
        "queue_kind": "episodes",
        "state": "QUEUED",
        "source": eff_source,
        "channel_id": cid,
        "channel_title": ch_title,
        "aspect_ratio": aspect,
        "render_profile_id": rp_id,
        "execution_mode": "episode",
        "watermark_enabled": wm_enabled,
        "created_at": now_iso,
        "queued_at": now_iso,
        "updated_at": now_iso,
        "completed_at": None,
        "target_id": ep_id,
        "manifest_object_path": manifest_path,
        "submission_payload": None,
        "checkpoint_prefix": f"channels/{cid}/episodes/{ep_id}/",
        "completed_clips": [],
        "clip_count": clip_count,
        "progress": {
            "stage": "queued",
            "label": f"QUEUED ({clip_count} clip{'s' if clip_count != 1 else ''})",
            "clip_current": 0,
            "clip_total": clip_count,
            "window_current": 0,
            "window_total": 0,
        },
        "lease": {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        },
        "attempts": {
            "attempt_count": 0,
            "max_attempts": 1 + max(0, int(max_transient_retries)),
            "history": [],
        },
        "cancel_requested": False,
        "error": None,
        "outputs": None,
    }
    saved_job, obj_path, gen = _write_new_job_record(gcs, record)
    return {
        "ok": True,
        "batch_job_id": jid,
        "queue_kind": "episodes",
        "object_path": obj_path,
        "gcs_uri": f"gs://{gcs.bucket}/{obj_path}",
        "generation": gen,
        "episode_id": ep_id,
        "manifest_object_path": manifest_path,
        "job": saved_job,
    }


def enqueue_studio_swap_job(
    store: Any,
    channel_id: str,
    manifest: Mapping[str, Any],
    *,
    source: str = "studio",
    batch_job_id: Optional[str] = None,
    max_transient_retries: int = DEFAULT_MAX_TRANSIENT_RETRIES,
) -> Dict[str, Any]:
    """
    Validates & publishes `swap_job.json` (plus `<Video 1>`, `<Picture 1>`, LoRA/no-`r34l1sm`
    safety checks, and watermark logo sync) via `ChannelGCSStore.publish_swap_job_manifest`,
    then atomically commits a `QUEUED` `BatchJobRecord` at `queue/swap/<batch_job_id>.json`.
    """
    pub = store.publish_swap_job_manifest(channel_id, manifest)
    normalized_sw = pub["job"]
    gcs: FilmsGCSStore = store._gcs()
    cid = str(pub["channel_id"])
    swap_job_id = str(pub["job_id"])
    manifest_path = str(pub["object_path"])

    sv = normalized_sw.get("source_video") if isinstance(normalized_sw.get("source_video"), Mapping) else {}
    est = normalized_sw.get("estimates") if isinstance(normalized_sw.get("estimates"), Mapping) else {}
    aspect = str(sv.get("aspect_ratio") or est.get("aspect_ratio") or "9:16")
    if aspect not in ("9:16", "16:9", "1:1"):
        w = int(sv.get("width") or 0)
        h = int(sv.get("height") or 0)
        aspect = "16:9" if (w > h > 0) else "9:16"
    rp = normalized_sw.get("render_profile") if isinstance(normalized_sw.get("render_profile"), Mapping) else {}
    rp_id = str(rp.get("profile_id") or "swap_turbo_8step")
    exec_mode = str(normalized_sw.get("execution_mode") or "full_swap")
    wm_enabled = bool(normalized_sw.get("watermark_enabled", True))
    win_est = int(est.get("estimated_windows") or 1)

    now_iso = _monotonic_utc_iso()
    jid = generate_batch_job_id("swap", explicit_id=batch_job_id)
    eff_source = str(source or "studio").strip().lower()
    if eff_source not in VALID_JOB_SOURCES:
        eff_source = "studio"

    record = {
        "schema_version": 1,
        "batch_job_id": jid,
        "queue_kind": "swap",
        "state": "QUEUED",
        "source": eff_source,
        "channel_id": cid,
        "channel_title": str(normalized_sw.get("channel_title") or cid),
        "aspect_ratio": aspect,
        "render_profile_id": rp_id,
        "execution_mode": exec_mode,
        "watermark_enabled": wm_enabled,
        "created_at": now_iso,
        "queued_at": now_iso,
        "updated_at": now_iso,
        "completed_at": None,
        "target_id": swap_job_id,
        "manifest_object_path": manifest_path,
        "submission_payload": None,
        "checkpoint_prefix": f"channels/{cid}/jobs/{swap_job_id}/",
        "completed_clips": [],
        "clip_count": 1,
        "progress": {
            "stage": "queued",
            "label": "QUEUED (Character Swap)" if exec_mode == "full_swap" else "QUEUED (SAM Mask Preview)",
            "clip_current": 0,
            "clip_total": 1,
            "window_current": 0,
            "window_total": win_est,
        },
        "lease": {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        },
        "attempts": {
            "attempt_count": 0,
            "max_attempts": 1 + max(0, int(max_transient_retries)),
            "history": [],
        },
        "cancel_requested": False,
        "error": None,
        "outputs": None,
    }
    saved_job, obj_path, gen = _write_new_job_record(gcs, record)
    return {
        "ok": True,
        "batch_job_id": jid,
        "queue_kind": "swap",
        "object_path": obj_path,
        "gcs_uri": f"gs://{gcs.bucket}/{obj_path}",
        "generation": gen,
        "swap_job_id": swap_job_id,
        "manifest_object_path": manifest_path,
        "job": saved_job,
    }


def enqueue_website_submission_job(
    gcs: FilmsGCSStore,
    *,
    queue_kind: str,
    channel_id: str,
    submission_payload: Mapping[str, Any],
    submission_id: Optional[str] = None,
    submission_object_path: Optional[str] = None,
    max_transient_retries: int = DEFAULT_MAX_TRANSIENT_RETRIES,
) -> Dict[str, Any]:
    """
    Idempotently creates a `PENDING_COMPILE` website submission job (`source="website"`)
    awaiting SSH Server Mac Gemini API prompt compilation.
    """
    if not isinstance(submission_payload, Mapping):
        raise BatchQueueError("INVALID_SUBMISSION_PAYLOAD", "submission_payload must be a JSON object.", status_code=400)
    qkind = normalize_queue_kind(queue_kind)
    cid = str(channel_id or submission_payload.get("channel_id") or ("character-swap" if qkind == "swap" else "knightcore")).strip().lower()
    if not cid:
        raise BatchQueueError("INVALID_CHANNEL_ID", "channel_id is required.", status_code=400)

    explicit_jid: Optional[str] = None
    if submission_id and str(submission_id).strip():
        clean_sub = re.sub(r"[^a-z0-9_-]+", "_", str(submission_id).strip().lower()).strip("_-")
        prefix = "bje_web" if qkind == "episodes" else "bjs_web"
        explicit_jid = clean_sub if clean_sub.startswith(("bje_", "bjs_", "bj_")) else f"{prefix}_{clean_sub}"

    jid = generate_batch_job_id(qkind, explicit_id=explicit_jid)
    obj_path = job_object_path(qkind, jid)

    aspect = str(submission_payload.get("aspect_ratio") or "9:16").strip()
    if aspect not in ("9:16", "16:9"):
        aspect = "9:16"
    rp_id = "swap_hero_30step" if qkind == "swap" else "realism_30step"
    exec_mode = "full_swap" if qkind == "swap" else "episode"
    wm_enabled = bool(submission_payload.get("watermark_enabled", True))
    now_iso = _monotonic_utc_iso()

    record = {
        "schema_version": 1,
        "batch_job_id": jid,
        "queue_kind": qkind,
        "state": "PENDING_COMPILE",
        "source": "website",
        "channel_id": cid,
        "channel_title": str(submission_payload.get("channel_title") or cid),
        "aspect_ratio": aspect,
        "render_profile_id": rp_id,
        "execution_mode": exec_mode,
        "watermark_enabled": wm_enabled,
        "created_at": now_iso,
        "queued_at": None,
        "updated_at": now_iso,
        "completed_at": None,
        "target_id": str(submission_payload.get("target_id") or ""),
        "manifest_object_path": None,
        "submission_object_path": submission_object_path or (
            str(submission_payload["submission_object_path"]) if submission_payload.get("submission_object_path") else None
        ),
        "submission_payload": copy.deepcopy(dict(submission_payload)),
        "checkpoint_prefix": "",
        "completed_clips": [],
        "clip_count": 1,
        "progress": {
            "stage": "pending_compile",
            "label": "PENDING_COMPILE (awaiting Gemini API)",
            "clip_current": 0,
            "clip_total": 1,
            "window_current": 0,
            "window_total": 0,
        },
        "lease": {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        },
        "attempts": {
            "attempt_count": 0,
            "max_attempts": 1 + max(0, int(max_transient_retries)),
            "history": [],
        },
        "cancel_requested": False,
        "error": None,
        "outputs": None,
    }
    try:
        saved_job, _, gen = _write_new_job_record(gcs, record)
        created_new = True
    except GCSStorageError as exc:
        if exc.status_code == 412 and explicit_jid is not None:
            existing_doc, gen = _get_job_json_cached(gcs, obj_path)
            if existing_doc is not None:
                saved_job = existing_doc
                created_new = False
            else:
                raise
        else:
            raise

    return {
        "ok": True,
        "created": created_new,
        "batch_job_id": jid,
        "queue_kind": qkind,
        "object_path": obj_path,
        "gcs_uri": f"gs://{gcs.bucket}/{obj_path}",
        "generation": gen,
        "job": saved_job,
    }


enqueue_pending_compile_job = enqueue_website_submission_job


def transition_compiled_job_to_queued(
    store: Any,
    batch_job_id: str,
    *,
    queue_kind: str,
    compiled_manifest: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Topological Commit Order for SSH Server Mac Gemini Compiler (`PENDING_COMPILE -> QUEUED`):
      1. Publishes & validates `episode.json` / `swap_job.json` + verifies every referenced GCS asset.
      2. Atomically CAS-transitions the queue record from `PENDING_COMPILE` to `QUEUED`
         with monotonic UTC `queued_at` (respecting concurrent operator cancellation!).
    """
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    obj_path = job_object_path(qkind, jid)
    gcs: FilmsGCSStore = store._gcs()

    existing, _ = _get_job_json_cached(gcs, obj_path)
    if existing is None:
        raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' not found at '{obj_path}'.", status_code=404)
    if existing["state"] == "CANCELLED" or existing.get("cancel_requested"):
        raise JobCancelledError(f"Batch job '{jid}' was cancelled before compilation finished.", details={"batch_job_id": jid})
    if existing["state"] == "QUEUED" and existing.get("manifest_object_path"):
        return {
            "ok": True,
            "batch_job_id": jid,
            "queue_kind": qkind,
            "object_path": obj_path,
            "job": existing,
            "already_queued": True,
        }
    if existing["state"] != "PENDING_COMPILE":
        raise BatchQueueError(
            "INVALID_STATE_TRANSITION",
            f"Cannot transition job '{jid}' from '{existing['state']}' to 'QUEUED' (expected 'PENDING_COMPILE').",
            status_code=409,
        )

    cid = str(compiled_manifest.get("channel_id") or existing["channel_id"])
    if qkind == "episodes":
        pub = store.publish_episode_manifest(cid, compiled_manifest)
        norm_m = pub["episode"]
        target_id = str(pub["episode_id"])
        manifest_path = str(pub["object_path"])
        vspec = norm_m.get("video_spec") if isinstance(norm_m.get("video_spec"), Mapping) else {}
        aspect = str(vspec.get("aspect_ratio") or existing["aspect_ratio"] or "9:16")
        rp = norm_m.get("render_profile") if isinstance(norm_m.get("render_profile"), Mapping) else {}
        rp_id = str(rp.get("profile_id") or "realism_30step")
        clip_count = max(1, int(norm_m.get("clip_count") or 1))
        wm_enabled = bool(norm_m.get("watermark_enabled", True))
        ckpt_prefix = f"channels/{pub['channel_id']}/episodes/{target_id}/"
        exec_mode = "episode"
        win_est = 0
    else:
        pub = store.publish_swap_job_manifest(cid, compiled_manifest)
        norm_m = pub["job"]
        target_id = str(pub["job_id"])
        manifest_path = str(pub["object_path"])
        sv = norm_m.get("source_video") if isinstance(norm_m.get("source_video"), Mapping) else {}
        est = norm_m.get("estimates") if isinstance(norm_m.get("estimates"), Mapping) else {}
        aspect = str(sv.get("aspect_ratio") or est.get("aspect_ratio") or existing["aspect_ratio"] or "9:16")
        rp = norm_m.get("render_profile") if isinstance(norm_m.get("render_profile"), Mapping) else {}
        rp_id = str(rp.get("profile_id") or "swap_hero_30step")
        clip_count = 1
        wm_enabled = bool(norm_m.get("watermark_enabled", True))
        ckpt_prefix = f"channels/{pub['channel_id']}/jobs/{target_id}/"
        exec_mode = str(norm_m.get("execution_mode") or "full_swap")
        win_est = int(est.get("estimated_windows") or 1)

    def _mutate_to_queued(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' disappeared during compile.", status_code=404)
        norm_curr = _normalize_and_sync_job_record(curr)
        if norm_curr["state"] == "CANCELLED" or norm_curr["cancel_requested"]:
            raise JobCancelledError(f"Batch job '{jid}' was cancelled concurrently.", details={"batch_job_id": jid})
        if norm_curr["state"] == "QUEUED" and norm_curr.get("manifest_object_path"):
            return norm_curr
        if norm_curr["state"] != "PENDING_COMPILE":
            raise BatchQueueError(
                "INVALID_STATE_TRANSITION",
                f"Cannot transition job '{jid}' from '{norm_curr['state']}' to 'QUEUED'.",
                status_code=409,
            )
        queued_ts = _monotonic_utc_iso()
        norm_curr["state"] = "QUEUED"
        norm_curr["channel_id"] = str(pub["channel_id"])
        norm_curr["aspect_ratio"] = aspect
        norm_curr["render_profile_id"] = rp_id
        norm_curr["execution_mode"] = exec_mode
        norm_curr["watermark_enabled"] = wm_enabled
        norm_curr["target_id"] = target_id
        norm_curr["manifest_object_path"] = manifest_path
        norm_curr["checkpoint_prefix"] = ckpt_prefix
        norm_curr["clip_count"] = clip_count
        norm_curr["queued_at"] = queued_ts
        norm_curr["updated_at"] = queued_ts
        norm_curr["error"] = None
        norm_curr["last_error"] = None
        norm_curr["progress"] = {
            "stage": "queued",
            "label": "QUEUED (compiled via Gemini API)",
            "clip_current": 0,
            "clip_total": clip_count,
            "window_current": 0,
            "window_total": win_est,
        }
        return _normalize_and_sync_job_record(norm_curr)

    updated_doc, new_gen = gcs.cas_update_json(obj_path, _mutate_to_queued, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), obj_path, new_gen, updated_doc)
    return {
        "ok": True,
        "batch_job_id": jid,
        "queue_kind": qkind,
        "object_path": obj_path,
        "generation": new_gen,
        "manifest_object_path": manifest_path,
        "target_id": target_id,
        "job": updated_doc,
    }


# ---------------------------------------------------------------------------
# Atomic OCC Worker Claiming, Stale-Lease Reclamation & Fencing Heartbeats
# ---------------------------------------------------------------------------
def claim_next_fifo_job(
    gcs: FilmsGCSStore,
    queue_kind: str,
    *,
    worker_id: str,
    lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
    now_epoch: Optional[float] = None,
) -> Optional[Tuple[Dict[str, Any], str]]:
    """
    Scans `queue/<queue_kind>/` (`delimiter="/"`), sorts eligible `QUEUED` + stale-leased jobs
    strictly ascending by `(queued_at, batch_job_id)`, and atomically claims the head eligible job
    via `ifGenerationMatch` (`<= 500 ms` budget, `0` duplicate claims under concurrent workers).

    If a crashed worker's stale lease has already exhausted `max_attempts` (`>= 3`), transitions
    that poison job cleanly to `FAILED` (`LEASE_EXPIRED_MAX_RETRIES`) and immediately claims
    the next FIFO job behind it.
    """
    qkind = normalize_queue_kind(queue_kind)
    wid = str(worker_id or "").strip()
    if not wid:
        raise BatchQueueError("INVALID_WORKER_ID", "worker_id must be non-empty.", status_code=400)
    ttl = max(30, int(lease_ttl_sec))
    eff_now = float(now_epoch) if now_epoch is not None else time.time()

    listed = gcs.list_objects(queue_prefix_for_kind(qkind), delimiter="/", max_results=1000)
    candidates: List[Dict[str, Any]] = []
    for item in listed.get("items") or []:
        if not isinstance(item, Mapping):
            continue
        s = _extract_index_summary_from_list_item(gcs, item)
        if s is None:
            continue
        st = s["state"]
        exp = float(s["lease_expires_epoch"] or 0.0)
        if st == "QUEUED" or (st in ACTIVE_LEASED_STATES and 0.0 < exp < eff_now):
            candidates.append(s)

    if not candidates:
        return None

    # Monotonic chronological FIFO sort: oldest queued_at first, deterministic tie-breaker by batch_job_id
    candidates.sort(
        key=lambda c: (
            str(c.get("queued_at") or c.get("created_at") or "9999"),
            str(c.get("batch_job_id") or ""),
        )
    )

    bucket = str(getattr(gcs, "bucket", "") or "")
    for cand in candidates:
        obj_path = str(cand["object_path"])
        try:
            raw_doc, gen = gcs.get_json(obj_path, default=None)
        except GCSStorageError as exc:
            if exc.status_code == 404:
                continue
            raise
        if raw_doc is None:
            continue

        doc = _normalize_and_sync_job_record(raw_doc)
        st = doc["state"]

        # Skip cancelled or terminal jobs cleanly
        if doc["cancel_requested"] or st in TERMINAL_STATES:
            if doc["cancel_requested"] and st not in TERMINAL_STATES:
                cancel_ts = _monotonic_utc_iso(eff_now)
                doc["state"] = "CANCELLED"
                doc["completed_at"] = cancel_ts
                doc["updated_at"] = cancel_ts
                doc["lease"]["lease_expires_epoch"] = 0.0
                doc["lease"]["lease_expires_at"] = None
                norm_cancel = _normalize_and_sync_job_record(doc)
                try:
                    w_meta = gcs.put_json(
                        obj_path,
                        norm_cancel,
                        if_generation_match=gen,
                        custom_metadata=build_job_custom_metadata(norm_cancel),
                    )
                    _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_cancel)
                except GCSStorageError as c_exc:
                    if c_exc.status_code != 412:
                        raise
            continue

        cur_exp = float(doc["lease"].get("lease_expires_epoch") or 0.0)
        is_stale_reclaim = st in ACTIVE_LEASED_STATES and (0.0 < cur_exp < eff_now)
        if st != "QUEUED" and not is_stale_reclaim:
            continue

        cur_attempts = int(doc["attempts"]["attempt_count"])
        max_attempts = int(doc["attempts"]["max_attempts"])

        # Stale lease with exhausted retries -> transition cleanly to FAILED and advance to next FIFO job
        if is_stale_reclaim and cur_attempts >= max_attempts:
            fail_ts = _monotonic_utc_iso(eff_now)
            err_obj = {
                "code": "LEASE_EXPIRED_MAX_RETRIES",
                "message": (
                    f"Worker '{doc['lease'].get('worker_id')}' lease expired after {cur_attempts}/{max_attempts} "
                    "attempts (session disconnected or timed out)."
                ),
                "stage": str(doc["progress"].get("stage") or st.lower()),
                "retryable": False,
                "failed_at": fail_ts,
            }
            doc["state"] = "FAILED"
            doc["updated_at"] = fail_ts
            doc["completed_at"] = fail_ts
            doc["error"] = err_obj
            doc["lease"] = {
                "worker_id": None,
                "lease_token": None,
                "claimed_at": None,
                "heartbeat_at": None,
                "lease_expires_at": None,
                "lease_expires_epoch": 0.0,
            }
            doc["progress"]["stage"] = "failed"
            doc["progress"]["label"] = "FAILED (stale lease retries exhausted)"
            doc["attempts"]["history"].append(
                {
                    "attempt": cur_attempts,
                    "outcome": "LEASE_EXPIRED_MAX_RETRIES",
                    "timestamp": fail_ts,
                }
            )
            norm_failed = _normalize_and_sync_job_record(doc)
            try:
                w_meta = gcs.put_json(
                    obj_path,
                    norm_failed,
                    if_generation_match=gen,
                    custom_metadata=build_job_custom_metadata(norm_failed),
                )
                _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_failed)
            except GCSStorageError as f_exc:
                if f_exc.status_code != 412:
                    raise
            continue

        # Construct atomic CLAIMED state (preserving original queued_at for strict FIFO!)
        claim_now = float(now_epoch) if now_epoch is not None else time.time()
        claim_iso = _monotonic_utc_iso(claim_now)
        exp_epoch = round(claim_now + float(ttl), 3)
        exp_iso = _epoch_to_utc_iso(exp_epoch)
        fresh_token = uuid.uuid4().hex
        next_attempt = cur_attempts + 1

        if is_stale_reclaim:
            doc["attempts"]["history"].append(
                {
                    "attempt": cur_attempts,
                    "worker_id": doc["lease"].get("worker_id"),
                    "outcome": "STALE_LEASE_RECLAIMED",
                    "reclaimed_by": wid,
                    "timestamp": claim_iso,
                }
            )

        doc["state"] = "CLAIMED"
        doc["started_at"] = doc.get("started_at") or claim_iso
        doc["updated_at"] = claim_iso
        doc["attempts"]["attempt_count"] = next_attempt
        doc["lease"] = {
            "worker_id": wid,
            "lease_token": fresh_token,
            "claimed_at": claim_iso,
            "heartbeat_at": claim_iso,
            "lease_expires_at": exp_iso,
            "lease_expires_epoch": exp_epoch,
        }
        resumed_note = (
            f"CLAIMED (resume after {len(doc['completed_clips'])}/{doc['clip_count']} clips)"
            if doc["completed_clips"]
            else f"CLAIMED (attempt {next_attempt}/{max_attempts})"
        )
        doc["progress"]["stage"] = "claimed"
        doc["progress"]["label"] = resumed_note
        claimed_doc = _normalize_and_sync_job_record(doc)

        try:
            w_meta = gcs.put_json(
                obj_path,
                claimed_doc,
                if_generation_match=gen,
                custom_metadata=build_job_custom_metadata(claimed_doc),
            )
            _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), claimed_doc)
            return claimed_doc, obj_path
        except GCSStorageError as exc:
            if exc.status_code == 412:
                # Lost atomic precondition race to a peer worker or concurrent cancel; advance immediately
                continue
            raise

    return None


def _assert_active_lease_fencing(norm_curr: Mapping[str, Any], expected_lease_token: str, job_path: str) -> None:
    if norm_curr["state"] == "CANCELLED" or norm_curr["cancel_requested"]:
        raise JobCancelledError(
            f"Batch job '{norm_curr['batch_job_id']}' was cancelled by the operator.",
            details={"batch_job_id": norm_curr["batch_job_id"], "job_path": job_path},
        )
    if norm_curr["state"] in TERMINAL_STATES:
        raise LeaseFencedOutError(
            f"Batch job '{norm_curr['batch_job_id']}' is already in terminal state '{norm_curr['state']}'.",
            details={"batch_job_id": norm_curr["batch_job_id"], "state": norm_curr["state"]},
        )
    actual_token = str((norm_curr.get("lease") or {}).get("lease_token") or "")
    if not expected_lease_token or actual_token != expected_lease_token:
        raise LeaseFencedOutError(
            f"Fencing token mismatch on '{norm_curr['batch_job_id']}' (lease reclaimed by a newer worker).",
            details={"batch_job_id": norm_curr["batch_job_id"], "job_path": job_path},
        )


def renew_job_lease(
    gcs: FilmsGCSStore,
    job_path: str,
    *,
    lease_token: str,
    lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """Renews `heartbeat_at` and `lease_expires_at` via fenced `ifGenerationMatch` CAS."""
    ttl = max(30, int(lease_ttl_sec))
    eff_now = float(now_epoch) if now_epoch is not None else time.time()

    def _mutate_hb(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise LeaseFencedOutError(f"Batch job object '{job_path}' no longer exists.")
        norm = _normalize_and_sync_job_record(curr)
        _assert_active_lease_fencing(norm, lease_token, job_path)
        hb_now = float(now_epoch) if now_epoch is not None else time.time()
        hb_iso = _monotonic_utc_iso(hb_now)
        exp_epoch = round(hb_now + float(ttl), 3)
        norm["lease"]["heartbeat_at"] = hb_iso
        norm["lease"]["lease_expires_epoch"] = exp_epoch
        norm["lease"]["lease_expires_at"] = _epoch_to_utc_iso(exp_epoch)
        norm["updated_at"] = hb_iso
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(job_path, _mutate_hb, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), job_path, gen, updated)
    return updated


class BatchLeaseHeartbeat:
    """
    Background daemon lease-renewal manager (`<= 60 s` budget) protecting multi-minute
    ComfyUI diffusion calls from false stale-lease preemption while immediately surfacing
    operator cancellation (`is_cancelled`) and zombie-worker fencing (`lease_lost`).
    """

    def __init__(
        self,
        gcs: FilmsGCSStore,
        job_path: str,
        *,
        lease_token: str,
        heartbeat_interval_sec: float = float(DEFAULT_HEARTBEAT_INTERVAL_SEC),
        lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
    ) -> None:
        self.gcs = gcs
        self.job_path = str(job_path)
        self.lease_token = str(lease_token)
        self.heartbeat_interval_sec = max(1.0, min(60.0, float(heartbeat_interval_sec)))
        self.lease_ttl_sec = max(30, int(lease_ttl_sec))
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.is_cancelled: bool = False
        self.lease_lost: bool = False
        self.last_error: Optional[BaseException] = None
        self.renewal_count: int = 0

    def renew_once(self) -> Optional[Dict[str, Any]]:
        try:
            doc = renew_job_lease(
                self.gcs,
                self.job_path,
                lease_token=self.lease_token,
                lease_ttl_sec=self.lease_ttl_sec,
            )
            self.renewal_count += 1
            return doc
        except JobCancelledError as exc:
            self.is_cancelled = True
            self.last_error = exc
            self._stop_event.set()
            return None
        except LeaseFencedOutError as exc:
            self.lease_lost = True
            self.last_error = exc
            self._stop_event.set()
            return None
        except Exception as exc:
            self.last_error = exc
            return None

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.heartbeat_interval_sec):
            self.renew_once()

    def start(self) -> "BatchLeaseHeartbeat":
        if self._thread is not None and self._thread.is_alive():
            return self
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name=f"platodoom-batch-hb-{os.path.basename(self.job_path)}",
            daemon=True,
        )
        self._thread.start()
        return self

    def stop(self, *, join_timeout_sec: float = 3.0) -> None:
        self._stop_event.set()
        t = self._thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=max(0.1, float(join_timeout_sec)))

    def raise_if_aborted(self) -> None:
        if self.is_cancelled:
            raise JobCancelledError(f"Batch job '{self.job_path}' was cancelled by the operator.")
        if self.lease_lost:
            raise LeaseFencedOutError(f"Batch job '{self.job_path}' lease was fenced out by a newer worker.")

    def __enter__(self) -> "BatchLeaseHeartbeat":
        return self.start()

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()


def record_job_progress(
    gcs: FilmsGCSStore,
    job_path: str,
    *,
    lease_token: str,
    state: str,
    stage: str,
    label: str,
    completed_clips: Optional[Sequence[int]] = None,
    lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
    **counters: int,
) -> Dict[str, Any]:
    """
    Atomically updates job execution state (`RENDERING` / `POST_PROCESSING`), checkpointed
    `completed_clips`, and granular progress counters while renewing the fenced lease.
    """
    target_state = str(state or "RENDERING").strip().upper()
    if target_state not in ACTIVE_LEASED_STATES:
        raise BatchQueueError(
            "INVALID_PROGRESS_STATE",
            f"record_job_progress requires active state in {sorted(ACTIVE_LEASED_STATES)}; got {target_state!r}.",
            status_code=400,
        )
    ttl = max(30, int(lease_ttl_sec))

    def _mutate_progress(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise LeaseFencedOutError(f"Batch job '{job_path}' no longer exists.")
        norm = _normalize_and_sync_job_record(curr)
        _assert_active_lease_fencing(norm, lease_token, job_path)

        now_s = time.time()
        now_iso = _monotonic_utc_iso(now_s)
        exp_epoch = round(now_s + float(ttl), 3)

        norm["state"] = target_state
        norm["started_at"] = norm.get("started_at") or now_iso
        norm["updated_at"] = now_iso
        norm["lease"]["heartbeat_at"] = now_iso
        norm["lease"]["lease_expires_epoch"] = exp_epoch
        norm["lease"]["lease_expires_at"] = _epoch_to_utc_iso(exp_epoch)

        if completed_clips is not None:
            merged_done = sorted({*norm["completed_clips"], *(int(x) for x in completed_clips if int(x) >= 1)})
            norm["completed_clips"] = merged_done

        norm["progress"]["stage"] = str(stage or target_state.lower())
        norm["progress"]["label"] = str(label or target_state)
        if "clip_current" in counters:
            norm["progress"]["clip_current"] = int(counters["clip_current"])
        if "clip_total" in counters:
            norm["progress"]["clip_total"] = int(counters["clip_total"])
        if "window_current" in counters:
            norm["progress"]["window_current"] = int(counters["window_current"])
        if "window_total" in counters:
            norm["progress"]["window_total"] = int(counters["window_total"])
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(job_path, _mutate_progress, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), job_path, gen, updated)
    return updated


def complete_batch_job(
    gcs: FilmsGCSStore,
    job_path: str,
    *,
    lease_token: str,
    outputs: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Final topological commit step (`POST_PROCESSING -> COMPLETED`), invoked ONLY after
    `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` have committed.
    Verifies `lease_token` fencing and `cancel_requested == False`.
    """
    out_copy = copy.deepcopy(dict(outputs))

    def _mutate_complete(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise LeaseFencedOutError(f"Batch job '{job_path}' no longer exists.")
        norm = _normalize_and_sync_job_record(curr)
        _assert_active_lease_fencing(norm, lease_token, job_path)

        done_iso = _monotonic_utc_iso()
        norm["state"] = "COMPLETED"
        norm["completed_at"] = done_iso
        norm["updated_at"] = done_iso
        norm["completed_clips"] = list(range(1, norm["clip_count"] + 1))
        norm["outputs"] = out_copy
        norm["error"] = None
        norm["last_error"] = None
        norm["lease"] = {
            "worker_id": norm["lease"].get("worker_id"),
            "lease_token": None,
            "claimed_at": norm["lease"].get("claimed_at"),
            "heartbeat_at": done_iso,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        }
        norm["progress"]["stage"] = "completed"
        norm["progress"]["label"] = "COMPLETED"
        norm["progress"]["clip_current"] = norm["clip_count"]
        norm["attempts"]["history"].append(
            {
                "attempt": norm["attempts"]["attempt_count"],
                "worker_id": norm["lease"].get("worker_id"),
                "outcome": "COMPLETED",
                "timestamp": done_iso,
            }
        )
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(job_path, _mutate_complete, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), job_path, gen, updated)
    return updated


def fail_or_requeue_batch_job(
    gcs: FilmsGCSStore,
    job_path: str,
    *,
    lease_token: Optional[str],
    error_code: str,
    message: str,
    stage: str,
    retryable: bool,
) -> Dict[str, Any]:
    """
    Enforces the Spec 004 Bounded Retry Policy:
      - Transient failures (`retryable=True`) when `attempt_count < max_attempts` (`3`):
        re-queues to `QUEUED` while **preserving original `queued_at` and `completed_clips`**
        so the interrupted job resumes at the head of FIFO without repeating finished clips.
      - Structural/validation/zero-mask errors (`retryable=False`) OR exhausted transient
        attempts (`attempt_count >= max_attempts`): transitions immediately to terminal `FAILED`
        with `0` wasted GPU retries so subsequent FIFO jobs proceed immediately.
    """
    code_clean = str(error_code or "BATCH_EXECUTION_FAILED").strip() or "BATCH_EXECUTION_FAILED"
    msg_clean = str(message or "Batch job failed.").strip()
    stage_clean = str(stage or "rendering").strip()

    def _mutate_fail(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{job_path}' not found.", status_code=404)
        norm = _normalize_and_sync_job_record(curr)

        # Never clobber operator cancellation or an already-completed job
        if norm["state"] in ("CANCELLED", "COMPLETED") or norm["cancel_requested"]:
            if norm["cancel_requested"] and norm["state"] != "CANCELLED":
                ts = _monotonic_utc_iso()
                norm["state"] = "CANCELLED"
                norm["completed_at"] = ts
                norm["updated_at"] = ts
                norm["lease"]["lease_expires_epoch"] = 0.0
                norm["lease"]["lease_expires_at"] = None
            return _normalize_and_sync_job_record(norm)

        # If lease_token was supplied and no longer matches, this worker was fenced out; do not clobber newer worker!
        actual_token = str(norm["lease"].get("lease_token") or "")
        if lease_token is not None and norm["state"] in ACTIVE_LEASED_STATES and actual_token and actual_token != lease_token:
            raise LeaseFencedOutError(
                f"Worker lease_token mismatch during failure transition on '{norm['batch_job_id']}'.",
                details={"batch_job_id": norm["batch_job_id"]},
            )

        now_iso = _monotonic_utc_iso()
        att_cnt = int(norm["attempts"]["attempt_count"])
        max_att = int(norm["attempts"]["max_attempts"])
        can_requeue = bool(retryable) and (att_cnt < max_att) and (norm["state"] != "PENDING_COMPILE")

        err_record = {
            "code": code_clean,
            "message": msg_clean[:2000],
            "stage": stage_clean,
            "retryable": bool(retryable),
            "failed_at": now_iso,
        }
        norm["error"] = err_record
        norm["updated_at"] = now_iso
        prev_worker = norm["lease"].get("worker_id")
        norm["lease"] = {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        }

        if can_requeue:
            norm["state"] = "QUEUED"
            # Preserve original queued_at so interrupted job retains head-of-line FIFO order
            if not norm.get("queued_at"):
                norm["queued_at"] = norm["created_at"]
            norm["progress"]["stage"] = "queued_retry"
            norm["progress"]["label"] = f"QUEUED (retry {att_cnt}/{max_att - 1} after {code_clean})"
            norm["attempts"]["history"].append(
                {
                    "attempt": att_cnt,
                    "worker_id": prev_worker,
                    "outcome": "TRANSIENT_REQUEUED",
                    "error_code": code_clean,
                    "message": msg_clean[:500],
                    "timestamp": now_iso,
                }
            )
        else:
            norm["state"] = "FAILED"
            norm["completed_at"] = now_iso
            norm["progress"]["stage"] = "failed"
            norm["progress"]["label"] = f"FAILED ({code_clean})"
            norm["attempts"]["history"].append(
                {
                    "attempt": att_cnt,
                    "worker_id": prev_worker,
                    "outcome": "FAILED",
                    "error_code": code_clean,
                    "message": msg_clean[:500],
                    "timestamp": now_iso,
                }
            )

        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(job_path, _mutate_fail, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), job_path, gen, updated)
    return updated


# ---------------------------------------------------------------------------
# Operator Controls: Cancel, Retry & Hot-to-Cold Archive Rotation
# ---------------------------------------------------------------------------
def resolve_batch_job_location(
    gcs: FilmsGCSStore,
    batch_job_id: str,
    *,
    queue_kind: Optional[str] = None,
) -> Tuple[QueueKind, str]:
    jid = validate_batch_job_id(batch_job_id)
    if queue_kind and str(queue_kind).strip().lower() not in ("all", "*"):
        qkind = normalize_queue_kind(queue_kind)
        p = job_object_path(qkind, jid)
        if gcs.head_object(p) is not None:
            return qkind, p
        raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' was not found in queue '{qkind}'.", status_code=404)

    # Fast prefix heuristic first (bje_* -> episodes, bjs_* -> swap), then fallback check
    ordered: Tuple[QueueKind, QueueKind] = (
        ("swap", "episodes") if jid.startswith("bjs_") else ("episodes", "swap")
    )
    for qk in ordered:
        p = job_object_path(qk, jid)
        if gcs.head_object(p) is not None:
            return qk, p
    raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' was not found in episodes or swap queues.", status_code=404)


def cancel_batch_job(
    gcs: FilmsGCSStore,
    batch_job_id: str,
    *,
    queue_kind: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Operator cancellation (`PENDING_COMPILE` / `QUEUED` / `CLAIMED` / `RENDERING` -> `CANCELLED`).
    Sets `cancel_requested = True` and `state = "CANCELLED"` so active workers detect it on
    heartbeat/pre-publish checks and skip `feeds/catalog.json` publication.
    """
    qkind, obj_path = resolve_batch_job_location(gcs, batch_job_id, queue_kind=queue_kind)

    def _mutate_cancel(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{batch_job_id}' not found.", status_code=404)
        norm = _normalize_and_sync_job_record(curr)
        if norm["state"] == "COMPLETED":
            raise BatchQueueError(
                "CANNOT_CANCEL_COMPLETED_JOB",
                f"Batch job '{norm['batch_job_id']}' has already completed and cannot be cancelled.",
                status_code=409,
            )
        if norm["state"] == "CANCELLED":
            return norm
        now_iso = _monotonic_utc_iso()
        norm["state"] = "CANCELLED"
        norm["cancel_requested"] = True
        norm["completed_at"] = now_iso
        norm["updated_at"] = now_iso
        norm["lease"]["lease_token"] = None
        norm["lease"]["lease_expires_at"] = None
        norm["lease"]["lease_expires_epoch"] = 0.0
        norm["progress"]["stage"] = "cancelled"
        norm["progress"]["label"] = "CANCELLED"
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(obj_path, _mutate_cancel, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), obj_path, gen, updated)
    return {
        "ok": True,
        "batch_job_id": updated["batch_job_id"],
        "queue_kind": qkind,
        "object_path": obj_path,
        "generation": gen,
        "job": updated,
    }


def retry_batch_job(
    gcs: FilmsGCSStore,
    batch_job_id: str,
    *,
    queue_kind: Optional[str] = None,
    reset_checkpoints: bool = False,
) -> Dict[str, Any]:
    """
    Operator Retry (`FAILED` or `CANCELLED` -> `QUEUED` or `PENDING_COMPILE`):
    Resets `attempt_count = 0`, clears `error` & `cancel_requested`, and assigns a fresh
    `queued_at = _monotonic_utc_iso()` (tail of FIFO) if compiled `manifest_object_path` exists,
    or returns to `PENDING_COMPILE` if compilation failed prior to manifest generation.
    """
    qkind, obj_path = resolve_batch_job_location(gcs, batch_job_id, queue_kind=queue_kind)

    existing, _ = _get_job_json_cached(gcs, obj_path)
    if existing is None:
        raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{batch_job_id}' not found.", status_code=404)
    if existing["state"] not in ("FAILED", "CANCELLED"):
        raise BatchQueueError(
            "INVALID_RETRY_STATE",
            f"Only FAILED or CANCELLED jobs can be retried (current state: '{existing['state']}').",
            status_code=409,
        )

    manifest_path = existing.get("manifest_object_path")
    has_valid_manifest = bool(manifest_path and gcs.head_object(manifest_path) is not None)
    if not has_valid_manifest and not (existing["source"] == "website" and existing.get("submission_payload")):
        raise BatchQueueError(
            "MISSING_JOB_MANIFEST",
            f"Cannot retry job '{existing['batch_job_id']}': manifest '{manifest_path}' does not exist in GCS.",
            status_code=400,
        )

    def _mutate_retry(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{batch_job_id}' not found.", status_code=404)
        norm = _normalize_and_sync_job_record(curr)
        if norm["state"] not in ("FAILED", "CANCELLED"):
            raise BatchQueueError(
                "INVALID_RETRY_STATE",
                f"Only FAILED or CANCELLED jobs can be retried (current state: '{norm['state']}').",
                status_code=409,
            )
        now_iso = _monotonic_utc_iso()
        norm["attempts"]["attempt_count"] = 0
        norm["cancel_requested"] = False
        norm["error"] = None
        norm["last_error"] = None
        norm["completed_at"] = None
        norm["updated_at"] = now_iso
        norm["lease"] = {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        }
        if reset_checkpoints:
            norm["completed_clips"] = []

        if has_valid_manifest:
            norm["state"] = "QUEUED"
            norm["queued_at"] = now_iso
            norm["progress"]["stage"] = "queued"
            norm["progress"]["label"] = "QUEUED (operator retry)"
        else:
            norm["state"] = "PENDING_COMPILE"
            norm["queued_at"] = None
            norm["progress"]["stage"] = "pending_compile"
            norm["progress"]["label"] = "PENDING_COMPILE (operator retry)"

        norm["attempts"]["history"].append({"attempt": 0, "outcome": "OPERATOR_RETRY", "timestamp": now_iso})
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(obj_path, _mutate_retry, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), obj_path, gen, updated)
    return {
        "ok": True,
        "batch_job_id": updated["batch_job_id"],
        "queue_kind": qkind,
        "object_path": obj_path,
        "generation": gen,
        "job": updated,
    }


def archive_expired_terminal_jobs(
    gcs: FilmsGCSStore,
    *,
    older_than_hours: float = DEFAULT_ARCHIVE_AFTER_HOURS,
    max_to_archive: int = 50,
    now_epoch: Optional[float] = None,
) -> int:
    """
    Compacts terminal `COMPLETED` and `CANCELLED` job records older than `older_than_hours`
    (plus stale `FAILED` jobs older than 90 days) into `queue/<kind>/archive/<YYYY-MM>/<id>.json`
    so hot `delimiter="/"` queue scans stay `O(active_hot_set)` indefinitely.
    """
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    cutoff_terminal = eff_now - max(0.0, float(older_than_hours)) * 3600.0
    cutoff_failed = eff_now - (FAILED_RETENTION_DAYS * 86400.0)
    remaining_budget = max(1, int(max_to_archive))
    archived_count = 0

    for qkind in VALID_QUEUE_KINDS:
        if remaining_budget <= 0:
            break
        listed = gcs.list_objects(queue_prefix_for_kind(qkind), delimiter="/", max_results=1000)
        for item in listed.get("items") or []:
            if remaining_budget <= 0:
                break
            if not isinstance(item, Mapping):
                continue
            s = _extract_index_summary_from_list_item(gcs, item)
            if s is None:
                continue
            st = s["state"]
            if st not in TERMINAL_STATES:
                continue
            updated_epoch = _parse_iso_or_epoch_to_float(s.get("updated_at") or s.get("created_at"))
            if updated_epoch <= 0.0:
                continue
            if st in ("COMPLETED", "CANCELLED") and updated_epoch > cutoff_terminal:
                continue
            if st == "FAILED" and updated_epoch > cutoff_failed:
                continue

            src_path = str(s["object_path"])
            dst_path = archive_object_path(
                qkind,
                str(s["batch_job_id"]),
                timestamp_iso=str(s.get("created_at") or s.get("updated_at") or ""),
            )
            gcs.copy_or_move_object(src_path, dst_path, delete_source=True, conflict_policy="skip")
            archived_count += 1
            remaining_budget -= 1

    return archived_count


compact_archived_jobs = archive_expired_terminal_jobs


# ---------------------------------------------------------------------------
# Object-Oriented Facade (`BatchQueueStore` — Aligns `storage-architecture.md` §8)
# ---------------------------------------------------------------------------
class BatchQueueStore:
    """Ergonomic object-oriented facade over `FilmsGCSStore` & `ChannelGCSStore` batch operations."""

    def __init__(self, gcs: FilmsGCSStore, *, channel_store: Optional[Any] = None) -> None:
        self.gcs = gcs
        self.channel_store = channel_store

    def _require_channel_store(self) -> Any:
        if self.channel_store is not None:
            return self.channel_store
        from platodoom.channels import ChannelGCSStore

        self.channel_store = ChannelGCSStore(gcs_store=self.gcs)
        return self.channel_store

    def has_eligible_jobs(self, *, queue_kind: Optional[str] = None, now_epoch: Optional[float] = None) -> Dict[str, Any]:
        demand = inspect_queues_demand(self.gcs, now_epoch=now_epoch)
        if queue_kind and str(queue_kind).strip().lower() not in ("all", "*"):
            qk = normalize_queue_kind(queue_kind)
            demand["eligible"] = demand[qk]["eligible_gpu_count"] > 0
        else:
            demand["eligible"] = demand["any_gpu_demand"]
        return demand

    def inspect_demand(self, *, now_epoch: Optional[float] = None) -> Dict[str, Any]:
        return inspect_queues_demand(self.gcs, now_epoch=now_epoch)

    def list_batch_jobs(
        self,
        *,
        queue_kind: Optional[str] = None,
        include_completed: bool = True,
        limit: int = 200,
    ) -> Dict[str, Any]:
        return list_batch_queue_jobs(
            self.gcs,
            queue_kind=queue_kind,
            include_completed=include_completed,
            limit=limit,
        )

    def enqueue_episode_job(self, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]:
        return enqueue_studio_episode_job(self._require_channel_store(), channel_id, manifest, source=source)

    def enqueue_swap_job(self, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]:
        return enqueue_studio_swap_job(self._require_channel_store(), channel_id, manifest, source=source)

    def enqueue_pending_compile_job(
        self,
        *,
        queue_kind: str,
        channel_id: str,
        submission_payload: Mapping[str, Any],
        submission_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return enqueue_website_submission_job(
            self.gcs,
            queue_kind=queue_kind,
            channel_id=channel_id,
            submission_payload=submission_payload,
            submission_id=submission_id,
        )

    def claim_next_job(
        self,
        queue_kind: str,
        *,
        worker_id: str,
        lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
        now_epoch: Optional[float] = None,
    ) -> Optional[Tuple[Dict[str, Any], str]]:
        return claim_next_fifo_job(
            self.gcs,
            queue_kind,
            worker_id=worker_id,
            lease_ttl_sec=lease_ttl_sec,
            now_epoch=now_epoch,
        )

    def heartbeat_job(
        self,
        job_path: str,
        *,
        lease_token: str,
        lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC,
    ) -> Dict[str, Any]:
        return renew_job_lease(self.gcs, job_path, lease_token=lease_token, lease_ttl_sec=lease_ttl_sec)

    def transition_job_state(
        self,
        job_path: str,
        *,
        lease_token: str,
        state: str,
        stage: str = "",
        label: str = "",
        completed_clips: Optional[Sequence[int]] = None,
        outputs: Optional[Mapping[str, Any]] = None,
        **counters: int,
    ) -> Dict[str, Any]:
        st = str(state or "").strip().upper()
        if st == "COMPLETED":
            return complete_batch_job(self.gcs, job_path, lease_token=lease_token, outputs=outputs or {})
        return record_job_progress(
            self.gcs,
            job_path,
            lease_token=lease_token,
            state=st,
            stage=stage or st.lower(),
            label=label or st,
            completed_clips=completed_clips,
            **counters,
        )

    def cancel_batch_job(self, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]:
        return cancel_batch_job(self.gcs, batch_job_id, queue_kind=queue_kind)

    def retry_batch_job(self, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]:
        return retry_batch_job(self.gcs, batch_job_id, queue_kind=queue_kind)

    def compact_archived_jobs(self, *, older_than_hours: float = DEFAULT_ARCHIVE_AFTER_HOURS, max_to_archive: int = 50) -> int:
        return archive_expired_terminal_jobs(self.gcs, older_than_hours=older_than_hours, max_to_archive=max_to_archive)
