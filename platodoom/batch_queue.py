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
import contextlib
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
from platodoom.gcs_storage import (
    FilmsGCSStore,
    GCSStorageError,
    normalize_creator_handle,
    normalize_creator_user_id,
)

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
VALID_JOB_SOURCES: Tuple[str, ...] = ("studio", "website", "platodoomsocial")
SOCIAL_QUEUE_NAMESPACE: str = "platodoomsocial"
SOCIAL_QUEUE_PREFIX: str = "platodoomsocial/queue/"
VALID_QUEUE_SCOPES: Tuple[str, ...] = ("all", "platodoomsocial", "studio")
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
ACTIVE_NON_TERMINAL_STATES: frozenset[str] = frozenset(
    {"PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING"}
)
TERMINAL_STATES: frozenset[str] = frozenset({"COMPLETED", "FAILED", "CANCELLED"})
VALID_STATUS_FILTERS: frozenset[str] = frozenset(
    {"all", "active", "queued", "running", "failed", "completed", "cancelled", "terminal"}
)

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

_ENQUEUE_KEY_LOCKS_GUARD = threading.Lock()
_ENQUEUE_KEY_LOCKS: Dict[Tuple[str, str, str, str], threading.Lock] = {}


def _get_enqueue_lock(bucket: str, queue_kind: str, channel_id: str, target_id: str) -> threading.Lock:
    key = (
        str(bucket or "").strip(),
        str(queue_kind or "episodes").strip().lower(),
        str(channel_id or "").strip().lower(),
        str(target_id or "").strip(),
    )
    with _ENQUEUE_KEY_LOCKS_GUARD:
        lock = _ENQUEUE_KEY_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _ENQUEUE_KEY_LOCKS[key] = lock
        return lock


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


def normalize_queue_scope(raw_scope: Optional[str]) -> str:
    cleaned = str(raw_scope or "all").strip().lower()
    if not cleaned or cleaned in ("*", "both"):
        return "all"
    if cleaned not in VALID_QUEUE_SCOPES:
        raise BatchQueueError(
            "INVALID_QUEUE_SCOPE",
            f"Unsupported queue_scope {raw_scope!r}. Expected one of {list(VALID_QUEUE_SCOPES)}.",
            status_code=400,
        )
    return cleaned


def queue_prefix_for_kind(queue_kind: str) -> str:
    qkind = normalize_queue_kind(queue_kind)
    return f"queue/{qkind}/"


def queue_prefixes_for_scope(queue_kind: str, *, queue_scope: str = "all") -> Tuple[str, ...]:
    qkind = normalize_queue_kind(queue_kind)
    scope = normalize_queue_scope(queue_scope)
    if scope == "platodoomsocial":
        return (SOCIAL_QUEUE_PREFIX,)
    if scope == "studio":
        return (f"queue/{qkind}/",)
    return (SOCIAL_QUEUE_PREFIX, f"queue/{qkind}/")


def job_object_path(queue_kind: str, batch_job_id: str, *, queue_namespace: str = "studio") -> str:
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    ns = str(queue_namespace or "studio").strip().lower()
    if ns == SOCIAL_QUEUE_NAMESPACE:
        return f"{SOCIAL_QUEUE_PREFIX}{jid}.json"
    return f"queue/{qkind}/{jid}.json"


def archive_object_path(
    queue_kind: str,
    batch_job_id: str,
    *,
    timestamp_iso: Optional[str] = None,
    queue_namespace: str = "studio",
) -> str:
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    ym = "1970-01"
    ts = str(timestamp_iso or "").strip()
    if len(ts) >= 7 and re.fullmatch(r"\d{4}-\d{2}", ts[:7]):
        ym = ts[:7]
    else:
        ym = datetime.now(timezone.utc).strftime("%Y-%m")
    ns = str(queue_namespace or "studio").strip().lower()
    if ns == SOCIAL_QUEUE_NAMESPACE:
        return f"{SOCIAL_QUEUE_PREFIX}archive/{ym}/{jid}.json"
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
# Pure Native Audio Fail-Fast Guard (FS-050 §3.4) & Canonical Schema Metadata
# ---------------------------------------------------------------------------
def _assert_no_retired_voice_payload(
    payload: Mapping[str, Any],
    *,
    context: str,
) -> None:
    """
    Fail-fast FS-050 §3.4 pure native audio guard for batch queue episode
    enqueue and transition entrypoints. Rejects retired video voice modes
    (`voice_swap`, `precision_override`, `hybrid`), video `voice_references` /
    `assets.voices`, `dialogue_track`, and `<Audio N>` tokens BEFORE any GCS
    read/write or manifest publication.
    """
    if not isinstance(payload, Mapping):
        return
    from platodoom.channels import FilmsValidationError, assert_pure_native_video_audio

    def _check_doc(doc: Mapping[str, Any], ctx: str) -> None:
        _ = ctx
        assets = doc.get("assets") if isinstance(doc.get("assets"), Mapping) else {}
        assets_voices = assets.get("voices") if isinstance(assets, Mapping) else None
        top_voices = doc.get("voices")
        merged_voices: Any = assets_voices if assets_voices else top_voices
        assert_pure_native_video_audio(
            voice_mode=doc.get("voice_mode"),
            voice_swap=doc.get("voice_swap"),
            voice_references=doc.get("voice_references"),
            voice_refs=doc.get("voice_refs"),
            voices=merged_voices,
            dialogue_track=doc.get("dialogue_track"),
            prompt_texts=doc.get("prompt") if isinstance(doc.get("prompt"), str) else (),
        )
        raw_clips = doc.get("clips")
        if isinstance(raw_clips, Sequence) and not isinstance(raw_clips, (str, bytes)):
            for idx, clip in enumerate(raw_clips, start=1):
                if not isinstance(clip, Mapping):
                    continue
                assert_pure_native_video_audio(
                    voice_mode=clip.get("voice_mode"),
                    voice_swap=clip.get("voice_swap"),
                    voice_references=clip.get("voice_references"),
                    voice_refs=clip.get("voice_refs"),
                    voices=clip.get("voices"),
                    dialogue_track=clip.get("dialogue_track"),
                    prompt_texts=clip.get("prompt") if isinstance(clip.get("prompt"), str) else (),
                    clip_index=idx,
                )

    try:
        _check_doc(payload, context)
        nested_ep = payload.get("episode")
        if isinstance(nested_ep, Mapping):
            _check_doc(nested_ep, f"{context}.episode")
    except FilmsValidationError as exc:
        raise BatchQueueError(
            exc.code,
            exc.message,
            status_code=exc.status_code,
            details=dict(exc.details or {}),
        ) from exc


def _compute_episode_manifest_metadata(manifest: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Computes enriched cross-channel episode display metadata (`title`, `summary`, `clip_count`,
    exact FS-042 visible `total_duration_sec`, and pure-native `dialogue_lock_active=False` /
    `dialogue_locked_clip_count=0`) using lazy imports from `platodoom.channels` so cold-import
    budgets stay `<= 50 ms`.
    """
    from platodoom.channels import (
        FilmsValidationError,
        effective_clip_visible_duration_sec,
    )

    title = str(manifest.get("title") or "").strip()
    summary = str(
        manifest.get("description")
        or manifest.get("premise")
        or manifest.get("summary")
        or ""
    ).strip()

    raw_clips = manifest.get("clips")
    clips = [c for c in raw_clips if isinstance(c, Mapping)] if isinstance(raw_clips, Sequence) else []
    clip_count = max(1, int(manifest.get("clip_count") or len(clips) or 1))
    vspec = manifest.get("video_spec") if isinstance(manifest.get("video_spec"), Mapping) else {}
    try:
        default_frames = max(1, int(vspec.get("num_frames") or 124))
    except (TypeError, ValueError):
        default_frames = 124

    total_dur = 0.0
    if clips:
        for clip in clips:
            raw_frames = clip.get("num_frames")
            try:
                c_frames = max(1, int(raw_frames if raw_frames is not None else default_frames))
            except (TypeError, ValueError):
                c_frames = default_frames
            chained = bool(clip.get("chain_from_previous", False))
            cont = clip.get("continuation") if isinstance(clip.get("continuation"), Mapping) else None
            try:
                dur = float(
                    effective_clip_visible_duration_sec(
                        c_frames,
                        chain_from_previous=chained,
                        continuation=cont,
                    )
                )
            except (FilmsValidationError, ValueError, TypeError):
                dur = round(max(1, c_frames) / 24.0, 2)
            total_dur += max(0.0, dur)
    elif manifest.get("total_duration_sec") is not None:
        try:
            total_dur = max(0.0, float(manifest["total_duration_sec"]))
        except (TypeError, ValueError):
            total_dur = 0.0
    else:
        try:
            per_clip_dur = float(effective_clip_visible_duration_sec(default_frames))
        except (FilmsValidationError, ValueError, TypeError):
            per_clip_dur = round(max(1, default_frames) / 24.0, 2)
        total_dur = float(clip_count) * max(0.0, per_clip_dur)

    return {
        "title": title,
        "summary": summary,
        "clip_count": clip_count,
        "total_duration_sec": round(total_dur, 2),
        "dialogue_lock_active": False,
        "dialogue_locked_clip_count": 0,
    }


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

    raw_ns = str(doc.get("queue_namespace") or "").strip().lower()
    queue_namespace = (
        SOCIAL_QUEUE_NAMESPACE
        if (source == SOCIAL_QUEUE_NAMESPACE or raw_ns == SOCIAL_QUEUE_NAMESPACE)
        else "studio"
    )
    gcs_output_prefix = str(doc.get("gcs_output_prefix") or "").strip().rstrip("/") or None
    metadata_object_path = (
        str(doc.get("metadata_object_path") or "").strip()
        or (f"{gcs_output_prefix}/metadata.json" if (gcs_output_prefix and gcs_output_prefix.startswith("platodoomsocial/")) else None)
    )
    episode_date = str(doc.get("episode_date") or "").strip() or None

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
    episode_id = target_id if qkind == "episodes" else str(doc.get("episode_id") or "").strip()
    title = str(doc.get("title") or "").strip()
    summary = str(doc.get("summary") or "").strip()
    try:
        total_duration_sec = round(max(0.0, float(doc.get("total_duration_sec") or 0.0)), 2)
    except (TypeError, ValueError):
        total_duration_sec = 0.0
    try:
        dialogue_locked_clip_count = max(0, int(doc.get("dialogue_locked_clip_count") or 0))
    except (TypeError, ValueError):
        dialogue_locked_clip_count = 0
    dialogue_lock_active = bool(doc.get("dialogue_lock_active", False)) or (dialogue_locked_clip_count > 0)

    manifest_obj = str(doc["manifest_object_path"]).strip() if doc.get("manifest_object_path") else None
    sub_payload = doc.get("submission_payload") if doc.get("submission_payload") is not None else doc.get("compile_input")
    submission_payload = copy.deepcopy(dict(sub_payload)) if isinstance(sub_payload, Mapping) else None
    submission_obj_path = str(doc["submission_object_path"]).strip() if doc.get("submission_object_path") else None

    creator_user_id = normalize_creator_user_id(
        doc.get("creator_user_id")
        if doc.get("creator_user_id") is not None
        else (submission_payload.get("creator_user_id") if isinstance(submission_payload, Mapping) else None)
    )
    creator_handle = normalize_creator_handle(
        doc.get("creator_handle")
        if str(doc.get("creator_handle") or "").strip()
        else (submission_payload.get("creator_handle") if isinstance(submission_payload, Mapping) else "")
    )

    clip_count = max(1, int(doc.get("clip_count") or 1))
    completed_clips_raw = doc.get("completed_clips")
    if isinstance(completed_clips_raw, Sequence) and not isinstance(completed_clips_raw, (str, bytes)):
        completed_clips = sorted({int(x) for x in completed_clips_raw if int(x) >= 1})
    else:
        completed_clips = []

    default_ckpt_prefix = (
        f"{gcs_output_prefix}/"
        if gcs_output_prefix
        else (
            f"channels/{channel_id}/episodes/{target_id}/"
            if (qkind == "episodes" and target_id)
            else (f"channels/{channel_id}/jobs/{target_id}/" if target_id else "")
        )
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
    raw_clip_curr = (
        raw_prog.get("clip_current")
        if raw_prog.get("clip_current") is not None
        else (
            raw_prog.get("active_clip_index")
            if raw_prog.get("active_clip_index") is not None
            else (
                raw_prog.get("current_clip")
                if raw_prog.get("current_clip") is not None
                else (
                    doc.get("active_clip_index")
                    if doc.get("active_clip_index") is not None
                    else len(completed_clips)
                )
            )
        )
    )
    clip_curr = max(0, int(raw_clip_curr or 0))
    raw_clip_tot = (
        raw_prog.get("clip_total")
        if raw_prog.get("clip_total") is not None
        else (
            raw_prog.get("total_clips")
            if raw_prog.get("total_clips") is not None
            else (doc.get("total_clips") if doc.get("total_clips") is not None else clip_count)
        )
    )
    clip_tot = max(1, int(raw_clip_tot or clip_count))
    win_curr = int(raw_prog.get("window_current") or 0)
    win_tot = int(raw_prog.get("window_total") or 0)
    progress_block: Dict[str, Any] = {
        "stage": prog_stage,
        "label": prog_label,
        "detail": prog_label,
        "clip_current": clip_curr,
        "clip_total": clip_tot,
        "active_clip_index": clip_curr,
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
        "queue_namespace": queue_namespace,
        "state": state,
        "source": source,
        "creator_user_id": creator_user_id,
        "creator_handle": creator_handle,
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
        "episode_id": episode_id,
        "title": title,
        "summary": summary,
        "total_duration_sec": total_duration_sec,
        "dialogue_lock_active": dialogue_lock_active,
        "dialogue_locked_clip_count": dialogue_locked_clip_count,
        "gcs_output_prefix": gcs_output_prefix,
        "metadata_object_path": metadata_object_path,
        "episode_date": episode_date,
        "manifest_object_path": manifest_obj,
        "submission_object_path": submission_obj_path,
        "submission_payload": submission_payload,
        "compile_input": submission_payload,
        "checkpoint_prefix": checkpoint_prefix,
        "completed_clips": completed_clips,
        "completed_clips_count": len(completed_clips),
        "clip_count": clip_count,
        "total_clips": clip_tot,
        "active_clip_index": clip_curr,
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
    Projects a `BatchJobRecord` into compact GCS custom `metadata` (`bj_*` string keys, `<= 588 B`)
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
        "bj_ns": str(norm["queue_namespace"]),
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
        "bj_prefix": str(norm.get("gcs_output_prefix") or "")[:120],
        "bj_progress": str(prog.get("label") or norm["state"])[:64],
        "bj_error_code": str(err["code"])[:48] if isinstance(err, Mapping) and err.get("code") else "",
        "bj_clips": str(max(1, int(norm.get("clip_count") or 1))),
        "bj_dur_sec": f"{float(norm.get('total_duration_sec') or 0.0):.2f}",
        "bj_dlg_lock": "1" if norm.get("dialogue_lock_active") else "0",
        "bj_title": str(norm.get("title") or "")[:80],
        "bj_done_clips": str(len(norm.get("completed_clips") or [])),
        "bj_act_clip": str(int(norm.get("active_clip_index") or 0)),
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
        qkind_fallback = "swap" if (obj_path.startswith("queue/swap/") or jid_fallback.startswith("bjs_")) else "episodes"
        raw_q = str(meta.get("bj_queue") or meta.get("bj_kind") or qkind_fallback).strip().lower()
        qkind_norm = "swap" if raw_q in ("swap", "swaps", "character_swap", "character-swap") else "episodes"
        q_ns = SOCIAL_QUEUE_NAMESPACE if obj_path.startswith(SOCIAL_QUEUE_PREFIX) else "studio"
        lease_exp_epoch = _parse_iso_or_epoch_to_float(meta.get("bj_lease_exp"))
        try:
            att = int(meta.get("bj_attempt") or 0)
        except ValueError:
            att = 0
        try:
            max_att = int(meta.get("bj_max_attempts") or 3)
        except ValueError:
            max_att = 3
        try:
            clip_count_meta = max(1, int(meta.get("bj_clips") or 1))
        except ValueError:
            clip_count_meta = 1
        try:
            dur_sec_meta = round(max(0.0, float(meta.get("bj_dur_sec") or 0.0)), 2)
        except ValueError:
            dur_sec_meta = 0.0
        dlg_lock_meta = str(meta.get("bj_dlg_lock") or "").strip().lower() in ("1", "true", "yes")
        title_meta = str(meta.get("bj_title") or "")
        done_clips_meta: Optional[int] = None
        if "bj_done_clips" in meta and str(meta.get("bj_done_clips") or "").strip() != "":
            try:
                done_clips_meta = max(0, int(meta.get("bj_done_clips") or 0))
            except ValueError:
                done_clips_meta = None
        try:
            act_clip_meta = max(0, int(meta.get("bj_act_clip") or 0))
        except ValueError:
            act_clip_meta = 0
        target_val = str(meta.get("bj_target") or "")
        return {
            "object_path": obj_path,
            "generation": gen,
            "updated_at": str(item.get("updated_at") or item.get("updated") or ""),
            "batch_job_id": str(meta.get("bj_id") or jid_fallback),
            "queue_kind": qkind_norm,
            "queue_namespace": q_ns,
            "state": bj_state,
            "queued_at": str(meta.get("bj_queued_at") or ""),
            "created_at": str(meta.get("bj_created_at") or item.get("created_at") or ""),
            "lease_expires_epoch": lease_exp_epoch,
            "attempt_count": att,
            "max_attempts": max_att,
            "channel_id": str(meta.get("bj_channel") or ""),
            "source": str(meta.get("bj_source") or ("platodoomsocial" if q_ns == SOCIAL_QUEUE_NAMESPACE else "studio")),
            "aspect_ratio": str(meta.get("bj_aspect") or "9:16"),
            "render_profile_id": str(meta.get("bj_profile") or ""),
            "execution_mode": str(meta.get("bj_exec_mode") or ""),
            "target_id": target_val,
            "episode_id": target_val if qkind_norm == "episodes" else "",
            "clip_count": clip_count_meta,
            "total_duration_sec": dur_sec_meta,
            "dialogue_lock_active": dlg_lock_meta,
            "title": title_meta,
            "completed_clips_count": done_clips_meta,
            "active_clip_index": act_clip_meta,
            "gcs_output_prefix": str(meta.get("bj_prefix") or ""),
            "progress_label": str(meta.get("bj_progress") or bj_state),
            "error_code": str(meta.get("bj_error_code") or ""),
            "from_covering_metadata": True,
        }

    # Fallback for manually uploaded objects missing bj_state custom metadata
    doc, loaded_gen = _get_job_json_cached(gcs, obj_path, expected_generation=gen)
    if doc is None:
        return None
    proj = build_job_custom_metadata(doc)
    q_ns = SOCIAL_QUEUE_NAMESPACE if obj_path.startswith(SOCIAL_QUEUE_PREFIX) else str(doc.get("queue_namespace") or "studio")
    return {
        "object_path": obj_path,
        "generation": loaded_gen,
        "updated_at": str(doc.get("updated_at") or item.get("updated_at") or ""),
        "batch_job_id": proj["bj_id"],
        "queue_kind": proj["bj_queue"],
        "queue_namespace": q_ns,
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
        "episode_id": proj["bj_target"] if proj["bj_queue"] == "episodes" else "",
        "clip_count": int(proj["bj_clips"]),
        "total_duration_sec": float(proj["bj_dur_sec"]),
        "dialogue_lock_active": proj["bj_dlg_lock"] == "1",
        "title": proj["bj_title"],
        "completed_clips_count": int(proj["bj_done_clips"]),
        "active_clip_index": int(proj["bj_act_clip"]),
        "gcs_output_prefix": str(doc.get("gcs_output_prefix") or ""),
        "progress_label": proj["bj_progress"],
        "error_code": proj["bj_error_code"],
        "from_covering_metadata": False,
        "_hydrated_doc": doc,
    }


# ---------------------------------------------------------------------------
# Fast Covering-Index Queue Demand Inspection (`<= 3 s`, Zero `get_json` Calls)
# ---------------------------------------------------------------------------
def _aggregate_queue_demand_from_summaries(
    qkind: QueueKind,
    summaries: Sequence[Mapping[str, Any]],
    *,
    now_epoch: float,
) -> Dict[str, Any]:
    pending_compile_count = 0
    queued_count = 0
    stale_retryable_count = 0
    stale_exhausted_count = 0
    active_leased_count = 0
    failed_count = 0
    completed_count = 0
    cancelled_count = 0
    required_profiles: Set[str] = set()
    earliest_queued_at: Optional[str] = None
    eligible_signatures: List[Tuple[str, str, str]] = []

    for s in summaries:
        st = str(s.get("state") or "")
        prof = str(s.get("render_profile_id") or "")
        if st == "PENDING_COMPILE":
            pending_compile_count += 1
        elif st == "QUEUED":
            queued_count += 1
            if prof:
                required_profiles.add(prof)
            ts_key = str(s.get("queued_at") or s.get("created_at") or "")
            if ts_key and (earliest_queued_at is None or ts_key < earliest_queued_at):
                earliest_queued_at = ts_key
            eligible_signatures.append(
                (str(s.get("batch_job_id") or ""), str(s.get("generation") or ""), st)
            )
        elif st in ACTIVE_LEASED_STATES:
            exp = float(s.get("lease_expires_epoch") or 0.0)
            if exp > 0.0 and exp < now_epoch:
                att = int(s.get("attempt_count") or 0)
                max_att = max(1, int(s.get("max_attempts") or 3))
                if att < max_att:
                    stale_retryable_count += 1
                    if prof:
                        required_profiles.add(prof)
                    ts_key = str(s.get("queued_at") or s.get("created_at") or "")
                    if ts_key and (earliest_queued_at is None or ts_key < earliest_queued_at):
                        earliest_queued_at = ts_key
                    eligible_signatures.append(
                        (str(s.get("batch_job_id") or ""), str(s.get("generation") or ""), st)
                    )
                else:
                    stale_exhausted_count += 1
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

    stale_reclaimable_count = stale_retryable_count + stale_exhausted_count
    eligible_gpu_count = queued_count + stale_retryable_count
    eligible_signatures.sort()
    return {
        "queue_kind": qkind,
        "pending_compile_count": pending_compile_count,
        "queued_count": queued_count,
        "stale_reclaimable_count": stale_reclaimable_count,
        "stale_retryable_count": stale_retryable_count,
        "stale_exhausted_count": stale_exhausted_count,
        "active_leased_count": active_leased_count,
        "failed_count": failed_count,
        "completed_count": completed_count,
        "cancelled_count": cancelled_count,
        "eligible_gpu_count": eligible_gpu_count,
        "earliest_queued_at": earliest_queued_at,
        "eligible_signatures": eligible_signatures,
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
    }


def _list_and_partition_summaries(
    gcs: FilmsGCSStore,
    *,
    queue_scope: str = "all",
    queue_kind: Optional[str] = None,
) -> Dict[QueueKind, List[Dict[str, Any]]]:
    """
    Lists active hot queue tickets across the requested `queue_scope` in parallel using
    `delimiter="/"` (at most 3 parallel calls for `"all"`, 1 for `"platodoomsocial"`,
    2 for `"studio"`) and partitions them into `{"episodes": [...], "swap": [...]}`.
    """
    from concurrent.futures import ThreadPoolExecutor

    scope = normalize_queue_scope(queue_scope)
    only_kind: Optional[QueueKind] = (
        normalize_queue_kind(queue_kind)
        if (queue_kind and str(queue_kind).strip().lower() not in ("all", "*"))
        else None
    )

    prefixes: List[str] = []
    if scope in ("all", "platodoomsocial"):
        prefixes.append(SOCIAL_QUEUE_PREFIX)
    if scope in ("all", "studio"):
        if only_kind is None:
            prefixes.extend(["queue/episodes/", "queue/swap/"])
        else:
            prefixes.append(f"queue/{only_kind}/")

    def _list_prefix(pfx: str) -> List[Dict[str, Any]]:
        listed = gcs.list_objects(pfx, delimiter="/", max_results=1000)
        out: List[Dict[str, Any]] = []
        for item in listed.get("items") or []:
            if not isinstance(item, Mapping):
                continue
            s = _extract_index_summary_from_list_item(gcs, item)
            if s is not None:
                out.append(s)
        return out

    all_summaries: List[Dict[str, Any]] = []
    if len(prefixes) == 1:
        all_summaries.extend(_list_prefix(prefixes[0]))
    elif prefixes:
        with ThreadPoolExecutor(max_workers=len(prefixes)) as pool:
            futs = [pool.submit(_list_prefix, pfx) for pfx in prefixes]
            for fut in futs:
                all_summaries.extend(fut.result())

    partitioned: Dict[QueueKind, List[Dict[str, Any]]] = {"episodes": [], "swap": []}
    seen_paths: Set[str] = set()
    for s in all_summaries:
        p = str(s.get("object_path") or "")
        if not p or p in seen_paths:
            continue
        seen_paths.add(p)
        qk: QueueKind = "swap" if str(s.get("queue_kind") or "") == "swap" else "episodes"
        if only_kind is not None and qk != only_kind:
            continue
        partitioned[qk].append(s)
    return partitioned


def _summarize_single_queue_demand(
    gcs: FilmsGCSStore,
    queue_kind: str,
    *,
    now_epoch: float,
    queue_scope: str = "all",
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    qkind = normalize_queue_kind(queue_kind)
    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope, queue_kind=qkind)
    summaries = part[qkind]
    return _aggregate_queue_demand_from_summaries(qkind, summaries, now_epoch=now_epoch), summaries


def inspect_queues_demand(
    gcs: FilmsGCSStore,
    *,
    now_epoch: Optional[float] = None,
    queue_scope: str = "all",
) -> Dict[str, Any]:
    """
    Executes up to 3 concurrent `list_objects(..., delimiter="/")` calls over
    `platodoomsocial/queue/`, `queue/episodes/`, and `queue/swap/` (`<= 3 s` budget,
    `0` `get_json` calls when covering metadata is present).
    """
    t0 = time.perf_counter()
    scope = normalize_queue_scope(queue_scope)
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    part = _list_and_partition_summaries(gcs, queue_scope=scope)
    ep_demand = _aggregate_queue_demand_from_summaries("episodes", part["episodes"], now_epoch=eff_now)
    sw_demand = _aggregate_queue_demand_from_summaries("swap", part["swap"], now_epoch=eff_now)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    any_pending = (ep_demand["pending_compile_count"] + sw_demand["pending_compile_count"]) > 0
    any_gpu = (ep_demand["eligible_gpu_count"] + sw_demand["eligible_gpu_count"]) > 0
    return {
        "ok": True,
        "queue_scope": scope,
        "elapsed_ms": elapsed_ms,
        "inspected_at": _monotonic_utc_iso(eff_now),
        "episodes": ep_demand,
        "swap": sw_demand,
        "any_pending_compile": any_pending,
        "any_gpu_demand": any_gpu,
    }


# ---------------------------------------------------------------------------
# Global FIFO Queue Positioning & Active Duplicate Lookup (Zero `get_json`)
# ---------------------------------------------------------------------------
def _ordered_active_fifo_ids(summaries: Sequence[Mapping[str, Any]]) -> List[str]:
    """
    Returns non-terminal `batch_job_id`s in strict global FIFO execution order:
      1. `ACTIVE_LEASED_STATES` ascending by `(queued_at or created_at, batch_job_id)`
      2. `QUEUED` ascending by `(queued_at or created_at, batch_job_id)`
      3. `PENDING_COMPILE` ascending by `(created_at, batch_job_id)`
    """
    active_group: List[Mapping[str, Any]] = []
    queued_group: List[Mapping[str, Any]] = []
    pending_group: List[Mapping[str, Any]] = []

    for s in summaries:
        st = str(s.get("state") or "").strip().upper()
        if st in ACTIVE_LEASED_STATES:
            active_group.append(s)
        elif st == "QUEUED":
            queued_group.append(s)
        elif st == "PENDING_COMPILE":
            pending_group.append(s)

    active_group.sort(key=lambda x: (str(x.get("queued_at") or x.get("created_at") or ""), str(x.get("batch_job_id") or "")))
    queued_group.sort(key=lambda x: (str(x.get("queued_at") or x.get("created_at") or ""), str(x.get("batch_job_id") or "")))
    pending_group.sort(key=lambda x: (str(x.get("created_at") or ""), str(x.get("batch_job_id") or "")))

    return [str(s.get("batch_job_id") or "") for s in (active_group + queued_group + pending_group) if s.get("batch_job_id")]


def compute_fifo_queue_position(
    gcs: FilmsGCSStore,
    queue_kind: str,
    batch_job_id: str,
    *,
    queue_scope: str = "all",
    summaries: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Optional[int]:
    """
    Computes the 1-indexed global FIFO position across all channels for `batch_job_id`
    (or `None` if terminal/not present). Accepts pre-fetched `summaries` to incur `0` extra GCS calls.
    """
    qkind = normalize_queue_kind(queue_kind)
    jid = str(batch_job_id or "").strip().lower()
    if not jid:
        return None
    if summaries is None:
        sums: Sequence[Mapping[str, Any]] = _list_and_partition_summaries(
            gcs, queue_scope=queue_scope, queue_kind=qkind
        )[qkind]
    else:
        sums = summaries
    ordered_ids = _ordered_active_fifo_ids(sums)
    for idx, cur_id in enumerate(ordered_ids, start=1):
        if cur_id.lower() == jid:
            return idx
    return None


def find_active_duplicate_job(
    gcs: FilmsGCSStore,
    queue_kind: str,
    channel_id: str,
    target_id: str,
    *,
    queue_scope: str = "all",
    exclude_batch_job_id: Optional[str] = None,
    summaries: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Returns the earliest active (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`,
    `POST_PROCESSING`) job summary matching `(channel_id, target_id)` enriched with global
    1-indexed `queue_position` & `fifo_position`, or `None` if no active entry exists.
    Terminal entries (`COMPLETED`, `FAILED`, `CANCELLED`) are ignored cleanly.
    """
    qkind = normalize_queue_kind(queue_kind)
    cid = str(channel_id or "").strip().lower()
    tid = str(target_id or "").strip()
    if not cid or not tid:
        return None
    excl = str(exclude_batch_job_id or "").strip().lower()

    if summaries is None:
        sums: Sequence[Mapping[str, Any]] = _list_and_partition_summaries(
            gcs, queue_scope=queue_scope, queue_kind=qkind
        )[qkind]
    else:
        sums = summaries

    matches: List[Mapping[str, Any]] = []
    for s in sums:
        st = str(s.get("state") or "").strip().upper()
        if st not in ACTIVE_NON_TERMINAL_STATES:
            continue
        if str(s.get("channel_id") or "").strip().lower() != cid:
            continue
        if str(s.get("target_id") or "").strip() != tid:
            continue
        cur_jid = str(s.get("batch_job_id") or "").strip().lower()
        if excl and cur_jid == excl:
            continue
        matches.append(s)

    if not matches:
        return None

    matches.sort(
        key=lambda x: (
            str(x.get("queued_at") or x.get("created_at") or "9999"),
            str(x.get("batch_job_id") or ""),
        )
    )
    winner = dict(matches[0])
    pos = compute_fifo_queue_position(
        gcs, qkind, str(winner.get("batch_job_id") or ""), queue_scope=queue_scope, summaries=sums
    )
    winner["queue_position"] = pos
    winner["fifo_position"] = pos
    return winner


def _matches_status_filter(state: str, status_filter: Optional[str]) -> bool:
    if not status_filter or status_filter == "all":
        return True
    st = str(state or "").strip().upper()
    if status_filter == "active":
        return st in ACTIVE_NON_TERMINAL_STATES
    if status_filter == "queued":
        return st in ("QUEUED", "PENDING_COMPILE")
    if status_filter == "running":
        return st in ACTIVE_LEASED_STATES
    if status_filter == "failed":
        return st == "FAILED"
    if status_filter == "completed":
        return st == "COMPLETED"
    if status_filter == "cancelled":
        return st == "CANCELLED"
    if status_filter == "terminal":
        return st in TERMINAL_STATES
    return True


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
    global_fifo_positions: Optional[Mapping[str, int]] = None,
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
        if st in ACTIVE_NON_TERMINAL_STATES:
            if global_fifo_positions is not None:
                pos = global_fifo_positions.get(str(job_view["batch_job_id"]))
            else:
                fifo_pos_counter += 1
                pos = fifo_pos_counter
            job_view["fifo_position"] = pos
            job_view["queue_position"] = pos
        else:
            job_view["fifo_position"] = None
            job_view["queue_position"] = None
        hydrated_out.append(job_view)

    return hydrated_out


def list_batch_queue_jobs(
    gcs: FilmsGCSStore,
    *,
    queue_kind: Optional[str] = None,
    include_completed: bool = True,
    limit: int = 200,
    now_epoch: Optional[float] = None,
    queue_scope: str = "all",
    status_filter: Optional[str] = None,
    channel_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Lists batch jobs in deterministic FIFO display order across `platodoomsocial/queue/` and
    `queue/{episodes,swap}/` with generation-keyed LRU caching so Studio UI polling incurs zero
    `get_json` roundtrips on unchanged jobs.

    Global unfiltered `counts` and global 1-indexed `queue_position` / `fifo_position` are ALWAYS
    computed across ALL channels/statuses BEFORE applying `status_filter` or `channel_id` display
    filters so filtered views never distort true execution order or summary bar totals.
    """
    t0 = time.perf_counter()
    scope = normalize_queue_scope(queue_scope)
    eff_now = float(now_epoch) if now_epoch is not None else time.time()

    norm_status: Optional[str] = None
    if status_filter is not None and str(status_filter).strip():
        cand_status = str(status_filter).strip().lower()
        if cand_status not in VALID_STATUS_FILTERS:
            raise BatchQueueError(
                "INVALID_STATUS_FILTER",
                f"Unsupported status_filter {status_filter!r}. Expected one of {sorted(VALID_STATUS_FILTERS)}.",
                status_code=400,
            )
        norm_status = cand_status

    norm_channel: Optional[str] = None
    if channel_id is not None and str(channel_id).strip():
        cand_ch = str(channel_id).strip().lower()
        if cand_ch not in ("all", "*"):
            norm_channel = cand_ch

    kinds: List[QueueKind] = (
        [normalize_queue_kind(queue_kind)]
        if (queue_kind and str(queue_kind).strip().lower() not in ("all", "*"))
        else ["episodes", "swap"]
    )

    part = _list_and_partition_summaries(
        gcs,
        queue_scope=scope,
        queue_kind=(kinds[0] if len(kinds) == 1 else None),
    )

    counts_map: Dict[str, Dict[str, Any]] = {}
    jobs_map: Dict[str, List[Dict[str, Any]]] = {"episodes": [], "swap": []}
    distinct_channels: Set[str] = set()

    # If caller explicitly requests completed/cancelled/terminal/all status_filter, ensure terminal entries aren't hidden
    eff_include_completed = (
        True
        if norm_status in ("completed", "cancelled", "terminal")
        else bool(include_completed)
    )

    for qk in ("episodes", "swap"):
        if qk in kinds:
            sums = part[qk]
            counts_map[qk] = _aggregate_queue_demand_from_summaries(qk, sums, now_epoch=eff_now)
            global_positions = {
                jid: idx for idx, jid in enumerate(_ordered_active_fifo_ids(sums), start=1)
            }
            for s in sums:
                ch_val = str(s.get("channel_id") or "").strip().lower()
                if ch_val:
                    distinct_channels.add(ch_val)

            filtered_sums = sums
            if norm_status is not None and norm_status != "all":
                filtered_sums = [
                    s for s in filtered_sums if _matches_status_filter(str(s.get("state") or ""), norm_status)
                ]
            if norm_channel is not None:
                filtered_sums = [
                    s for s in filtered_sums if str(s.get("channel_id") or "").strip().lower() == norm_channel
                ]

            jobs_map[qk] = _hydrate_queue_jobs_for_display(
                gcs,
                filtered_sums,
                include_completed=eff_include_completed,
                limit=limit,
                now_epoch=eff_now,
                global_fifo_positions=global_positions,
            )
        else:
            counts_map[qk] = _aggregate_queue_demand_from_summaries(qk, [], now_epoch=eff_now)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": True,
        "queue_scope": scope,
        "elapsed_ms": elapsed_ms,
        "episodes": jobs_map["episodes"],
        "swap": jobs_map["swap"],
        "counts": counts_map,
        "channels": sorted(distinct_channels),
        "filters": {
            "status": norm_status or "all",
            "channel_id": norm_channel or "all",
        },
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
    obj_path = job_object_path(
        norm["queue_kind"],
        norm["batch_job_id"],
        queue_namespace=norm["queue_namespace"],
    )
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
    on_duplicate: str = "return",
) -> Dict[str, Any]:
    """
    Validates pure native audio invariants & publishes `episode.json` (plus GCS asset
    verification and watermark logo sync) via `ChannelGCSStore.publish_episode_manifest`,
    then atomically commits a `QUEUED` `BatchJobRecord` at
    `queue/episodes/<batch_job_id>.json` (`ifGenerationMatch=0`).

    Atomic Duplicate Protection (`EC-03`):
      If `(channel_id, episode_id)` already has an active non-terminal entry (`PENDING_COMPILE`,
      `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`), returns idempotently (`already_queued=True`,
      `duplicate=True`, existing `batch_job_id` & `queue_position`) with `0` GCS writes when
      `on_duplicate == "return"`, or raises `BatchQueueError("DUPLICATE_ACTIVE_JOB", status_code=409)`
      when `on_duplicate == "raise"`. Terminal entries (`COMPLETED`, `FAILED`, `CANCELLED`) never block
      re-enqueue.
    """
    dup_policy = str(on_duplicate or "return").strip().lower()
    if dup_policy not in ("return", "raise"):
        raise BatchQueueError(
            "INVALID_ON_DUPLICATE",
            f"Unsupported on_duplicate policy {on_duplicate!r}. Expected 'return' or 'raise'.",
            status_code=400,
        )

    if isinstance(manifest, Mapping):
        _assert_no_retired_voice_payload(manifest, context="studio_episode_enqueue")

    gcs: FilmsGCSStore = store._gcs()
    bucket = str(getattr(gcs, "bucket", "") or "")
    raw_cid = str(channel_id or "").strip().lower()
    raw_ep_id = str(manifest.get("episode_id") or "").strip() if isinstance(manifest, Mapping) else ""

    def _build_duplicate_response(
        dup_summary: Mapping[str, Any],
        all_sums: Sequence[Mapping[str, Any]],
        eff_cid: str,
        eff_ep_id: str,
    ) -> Dict[str, Any]:
        dup_jid = str(dup_summary.get("batch_job_id") or "")
        dup_obj_path = str(dup_summary.get("object_path") or "")
        dup_gen = str(dup_summary.get("generation") or "1")
        pos = dup_summary.get("queue_position")
        if pos is None:
            pos = compute_fifo_queue_position(gcs, "episodes", dup_jid, summaries=all_sums)
        dup_state = str(dup_summary.get("state") or "QUEUED")
        if dup_policy == "raise":
            raise BatchQueueError(
                "DUPLICATE_ACTIVE_JOB",
                (
                    f"Episode '{eff_ep_id}' in channel '{eff_cid}' is already {dup_state} "
                    f"in the batch backlog (#{pos}, job {dup_jid})."
                ),
                status_code=409,
                details={
                    "batch_job_id": dup_jid,
                    "state": dup_state,
                    "channel_id": eff_cid,
                    "episode_id": eff_ep_id,
                    "queue_position": pos,
                    "fifo_position": pos,
                },
            )
        existing_doc, loaded_gen = _get_job_json_cached(gcs, dup_obj_path, expected_generation=dup_gen)
        final_doc = existing_doc if isinstance(existing_doc, dict) else dict(dup_summary)
        final_state = str(final_doc.get("state") or dup_state)
        manifest_obj = str(
            final_doc.get("manifest_object_path") or f"channels/{eff_cid}/episodes/{eff_ep_id}/episode.json"
        )
        pos_lbl = f"#{pos}" if pos is not None else "active"
        return {
            "ok": True,
            "already_queued": True,
            "duplicate": True,
            "batch_job_id": dup_jid,
            "queue_kind": "episodes",
            "state": final_state,
            "object_path": dup_obj_path,
            "gcs_uri": f"gs://{gcs.bucket}/{dup_obj_path}",
            "generation": str(loaded_gen or dup_gen),
            "channel_id": eff_cid,
            "episode_id": eff_ep_id,
            "manifest_object_path": manifest_obj,
            "queue_position": pos,
            "fifo_position": pos,
            "message": f"Already in Batch Backlog ({pos_lbl}, {final_state}) — {eff_cid}",
            "job": final_doc,
        }

    with contextlib.ExitStack() as stack:
        locked_key: Optional[Tuple[str, str]] = None
        if raw_cid and raw_ep_id:
            stack.enter_context(_get_enqueue_lock(bucket, "episodes", raw_cid, raw_ep_id))
            locked_key = (raw_cid, raw_ep_id)
            pre_sums = _list_and_partition_summaries(gcs, queue_scope="all", queue_kind="episodes")["episodes"]
            pre_dup = find_active_duplicate_job(
                gcs, "episodes", raw_cid, raw_ep_id, summaries=pre_sums
            )
            if pre_dup is not None:
                return _build_duplicate_response(pre_dup, pre_sums, raw_cid, raw_ep_id)

        pub = store.publish_episode_manifest(channel_id, manifest)
        normalized_ep = pub["episode"]
        cid = str(pub["channel_id"]).strip().lower()
        ep_id = str(pub["episode_id"]).strip()
        manifest_path = str(pub["object_path"])

        if (cid, ep_id) != locked_key and cid and ep_id:
            stack.enter_context(_get_enqueue_lock(bucket, "episodes", cid, ep_id))
            mid_sums = _list_and_partition_summaries(gcs, queue_scope="all", queue_kind="episodes")["episodes"]
            mid_dup = find_active_duplicate_job(gcs, "episodes", cid, ep_id, summaries=mid_sums)
            if mid_dup is not None:
                return _build_duplicate_response(mid_dup, mid_sums, cid, ep_id)

        vspec = normalized_ep.get("video_spec") if isinstance(normalized_ep.get("video_spec"), Mapping) else {}
        aspect = str(vspec.get("aspect_ratio") or normalized_ep.get("aspect_ratio") or "9:16")
        rp = normalized_ep.get("render_profile") if isinstance(normalized_ep.get("render_profile"), Mapping) else {}
        rp_id = str(rp.get("profile_id") or normalized_ep.get("render_profile") or "realism_30step")
        ep_meta = _compute_episode_manifest_metadata(normalized_ep)
        clip_count = int(ep_meta["clip_count"])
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
            "episode_id": ep_id,
            "title": ep_meta["title"],
            "summary": ep_meta["summary"],
            "total_duration_sec": ep_meta["total_duration_sec"],
            "dialogue_lock_active": ep_meta["dialogue_lock_active"],
            "dialogue_locked_clip_count": ep_meta["dialogue_locked_clip_count"],
            "manifest_object_path": manifest_path,
            "submission_payload": None,
            "checkpoint_prefix": f"channels/{cid}/episodes/{ep_id}/",
            "completed_clips": [],
            "completed_clips_count": 0,
            "clip_count": clip_count,
            "total_clips": clip_count,
            "active_clip_index": 0,
            "progress": {
                "stage": "queued",
                "label": f"QUEUED ({clip_count} clip{'s' if clip_count != 1 else ''})",
                "clip_current": 0,
                "clip_total": clip_count,
                "active_clip_index": 0,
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

        # Single post-write covering scan: reconcile any cross-process concurrent duplicate race AND compute global queue_position
        post_sums = _list_and_partition_summaries(gcs, queue_scope="all", queue_kind="episodes")["episodes"]
        active_matches = [
            s
            for s in post_sums
            if str(s.get("state") or "").upper() in ACTIVE_NON_TERMINAL_STATES
            and str(s.get("channel_id") or "").strip().lower() == cid
            and str(s.get("target_id") or "").strip() == ep_id
        ]
        if len(active_matches) > 1:
            active_matches.sort(
                key=lambda x: (
                    str(x.get("queued_at") or x.get("created_at") or "9999"),
                    str(x.get("batch_job_id") or ""),
                )
            )
            winner = active_matches[0]
            if str(winner.get("batch_job_id") or "") != jid:
                gcs.delete_object(obj_path, ignore_missing=True)
                reconciled_sums = [s for s in post_sums if str(s.get("batch_job_id") or "") != jid]
                return _build_duplicate_response(winner, reconciled_sums, cid, ep_id)

        pos = compute_fifo_queue_position(gcs, "episodes", jid, summaries=post_sums)
        pos_lbl = f"#{pos}" if pos is not None else "#1"
        return {
            "ok": True,
            "already_queued": False,
            "duplicate": False,
            "batch_job_id": jid,
            "queue_kind": "episodes",
            "state": "QUEUED",
            "object_path": obj_path,
            "gcs_uri": f"gs://{gcs.bucket}/{obj_path}",
            "generation": gen,
            "channel_id": cid,
            "episode_id": ep_id,
            "manifest_object_path": manifest_path,
            "queue_position": pos,
            "fifo_position": pos,
            "message": f"Queued {pos_lbl} in Batch Backlog — {cid}",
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
    queue_namespace: str = "studio",
    source: str = "website",
    gcs_output_prefix: Optional[str] = None,
    metadata_object_path: Optional[str] = None,
    episode_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Idempotently creates a `PENDING_COMPILE` website or Platodoom Social submission job
    awaiting SSH Server Mac Gemini API prompt compilation.
    """
    if not isinstance(submission_payload, Mapping):
        raise BatchQueueError("INVALID_SUBMISSION_PAYLOAD", "submission_payload must be a JSON object.", status_code=400)
    qkind = normalize_queue_kind(queue_kind)
    _assert_no_retired_voice_payload(submission_payload, context="website_submission_enqueue")
    cid = str(channel_id or submission_payload.get("channel_id") or ("character-swap" if qkind == "swap" else "knightcore")).strip().lower()
    if not cid:
        raise BatchQueueError("INVALID_CHANNEL_ID", "channel_id is required.", status_code=400)

    eff_source = str(source or submission_payload.get("source") or "website").strip().lower()
    if eff_source not in VALID_JOB_SOURCES:
        eff_source = "website"
    eff_ns = (
        SOCIAL_QUEUE_NAMESPACE
        if (str(queue_namespace or "").strip().lower() == SOCIAL_QUEUE_NAMESPACE or eff_source == SOCIAL_QUEUE_NAMESPACE)
        else "studio"
    )
    eff_output_prefix = str(gcs_output_prefix or submission_payload.get("gcs_output_prefix") or "").strip().rstrip("/") or None
    eff_meta_path = (
        str(metadata_object_path or submission_payload.get("metadata_object_path") or "").strip()
        or (f"{eff_output_prefix}/metadata.json" if (eff_output_prefix and eff_output_prefix.startswith("platodoomsocial/")) else None)
    )
    eff_ep_date = str(episode_date or submission_payload.get("date") or "").strip() or None

    explicit_jid: Optional[str] = None
    if submission_id and str(submission_id).strip():
        clean_sub = re.sub(r"[^a-z0-9_-]+", "_", str(submission_id).strip().lower()).strip("_-")
        prefix = "bje_web" if qkind == "episodes" else "bjs_web"
        explicit_jid = clean_sub if clean_sub.startswith(("bje_", "bjs_", "bj_")) else f"{prefix}_{clean_sub}"

    jid = generate_batch_job_id(qkind, explicit_id=explicit_jid)
    obj_path = job_object_path(qkind, jid, queue_namespace=eff_ns)

    aspect = str(submission_payload.get("aspect_ratio") or "9:16").strip()
    if aspect not in ("9:16", "16:9"):
        aspect = "9:16"
    raw_rp = submission_payload.get("render_profile") or submission_payload.get("render_profile_id")
    if isinstance(raw_rp, Mapping):
        rp_id = str(raw_rp.get("profile_id") or "").strip()
    else:
        rp_id = str(raw_rp or "").strip()
    if not rp_id:
        rp_id = "swap_hero_30step" if qkind == "swap" else "realism_30step"
    exec_mode = "full_swap" if qkind == "swap" else "episode"
    wm_enabled = bool(submission_payload.get("watermark_enabled", True))
    now_iso = _monotonic_utc_iso()

    record = {
        "schema_version": 1,
        "batch_job_id": jid,
        "queue_kind": qkind,
        "queue_namespace": eff_ns,
        "state": "PENDING_COMPILE",
        "source": eff_source,
        "creator_user_id": normalize_creator_user_id(submission_payload.get("creator_user_id")),
        "creator_handle": normalize_creator_handle(submission_payload.get("creator_handle")),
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
        "target_id": str(submission_payload.get("target_id") or submission_payload.get("episode_id") or submission_payload.get("job_id") or ""),
        "gcs_output_prefix": eff_output_prefix,
        "metadata_object_path": eff_meta_path,
        "episode_date": eff_ep_date,
        "manifest_object_path": None,
        "submission_object_path": submission_object_path or (
            str(submission_payload["submission_object_path"]) if submission_payload.get("submission_object_path") else None
        ),
        "submission_payload": copy.deepcopy(dict(submission_payload)),
        "checkpoint_prefix": f"{eff_output_prefix}/" if eff_output_prefix else "",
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
    job_object_path_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Topological Commit Order for SSH Server Mac Gemini Compiler (`PENDING_COMPILE -> QUEUED`):
      1. Publishes & validates `episode.json` / `swap_job.json` + verifies every referenced GCS asset.
      2. Atomically CAS-transitions the queue record from `PENDING_COMPILE` to `QUEUED`
         with monotonic UTC `queued_at` (respecting concurrent operator cancellation!).
    """
    qkind = normalize_queue_kind(queue_kind)
    jid = validate_batch_job_id(batch_job_id)
    if qkind == "episodes" and isinstance(compiled_manifest, Mapping):
        _assert_no_retired_voice_payload(compiled_manifest, context="compiled_job_transition")
    gcs: FilmsGCSStore = store._gcs()
    if job_object_path_override and str(job_object_path_override).strip():
        obj_path = str(job_object_path_override).strip()
    else:
        _, obj_path = resolve_batch_job_location(gcs, jid, queue_kind=qkind)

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
    eff_output_prefix = (
        str(existing.get("gcs_output_prefix") or compiled_manifest.get("gcs_output_prefix") or "").strip().rstrip("/")
        or None
    )
    ep_compiled_meta: Optional[Dict[str, Any]] = None
    if qkind == "episodes":
        pub = store.publish_episode_manifest(cid, compiled_manifest, gcs_output_prefix=eff_output_prefix)
        norm_m = pub["episode"]
        target_id = str(pub["episode_id"])
        manifest_path = str(pub["object_path"])
        vspec = norm_m.get("video_spec") if isinstance(norm_m.get("video_spec"), Mapping) else {}
        aspect = str(vspec.get("aspect_ratio") or existing["aspect_ratio"] or "9:16")
        rp = norm_m.get("render_profile") if isinstance(norm_m.get("render_profile"), Mapping) else {}
        rp_id = str(rp.get("profile_id") or "realism_30step")
        ep_compiled_meta = _compute_episode_manifest_metadata(norm_m)
        clip_count = int(ep_compiled_meta["clip_count"])
        wm_enabled = bool(norm_m.get("watermark_enabled", True))
        ckpt_prefix = f"{eff_output_prefix}/" if eff_output_prefix else f"channels/{pub['channel_id']}/episodes/{target_id}/"
        exec_mode = "episode"
        win_est = 0
    else:
        pub = store.publish_swap_job_manifest(cid, compiled_manifest, gcs_output_prefix=eff_output_prefix)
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
        ckpt_prefix = f"{eff_output_prefix}/" if eff_output_prefix else f"channels/{pub['channel_id']}/jobs/{target_id}/"
        exec_mode = str(norm_m.get("execution_mode") or "full_swap")
        win_est = int(est.get("estimated_windows") or 1)

    # Root-Cause Trap Mitigation (FS-039 §6.2): ChannelGCSStore.publish_*_manifest() re-runs
    # fixed-key validators that strip creator_user_id & creator_handle. Re-attach and persist
    # onto the published GCS manifest BEFORE CAS-transitioning the queue record to QUEUED.
    existing_sub = existing.get("submission_payload") if isinstance(existing.get("submission_payload"), Mapping) else {}
    eff_creator_uid = normalize_creator_user_id(
        compiled_manifest.get("creator_user_id")
        if compiled_manifest.get("creator_user_id") is not None
        else (
            existing.get("creator_user_id")
            if existing.get("creator_user_id") is not None
            else existing_sub.get("creator_user_id")
        )
    )
    eff_creator_handle = normalize_creator_handle(
        compiled_manifest.get("creator_handle")
        or existing.get("creator_handle")
        or existing_sub.get("creator_handle")
    )
    has_attribution_context = (
        "creator_user_id" in compiled_manifest
        or "creator_handle" in compiled_manifest
        or eff_creator_uid is not None
        or eff_creator_handle != ""
        or str(existing.get("source") or "").strip().lower() in ("website", "platodoomsocial")
    )
    if has_attribution_context and (
        "creator_user_id" not in norm_m
        or "creator_handle" not in norm_m
        or norm_m.get("creator_user_id") != eff_creator_uid
        or norm_m.get("creator_handle") != eff_creator_handle
    ):
        norm_m["creator_user_id"] = eff_creator_uid
        norm_m["creator_handle"] = eff_creator_handle
        gcs.put_json(manifest_path, norm_m)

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
        norm_curr["creator_user_id"] = eff_creator_uid
        norm_curr["creator_handle"] = eff_creator_handle
        norm_curr["aspect_ratio"] = aspect
        norm_curr["render_profile_id"] = rp_id
        norm_curr["execution_mode"] = exec_mode
        norm_curr["watermark_enabled"] = wm_enabled
        norm_curr["target_id"] = target_id
        if ep_compiled_meta is not None:
            norm_curr["episode_id"] = target_id
            norm_curr["title"] = ep_compiled_meta["title"]
            norm_curr["summary"] = ep_compiled_meta["summary"]
            norm_curr["total_duration_sec"] = ep_compiled_meta["total_duration_sec"]
            norm_curr["dialogue_lock_active"] = ep_compiled_meta["dialogue_lock_active"]
            norm_curr["dialogue_locked_clip_count"] = ep_compiled_meta["dialogue_locked_clip_count"]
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
    queue_scope: str = "all",
) -> Optional[Tuple[Dict[str, Any], str]]:
    """
    Scans `platodoomsocial/queue/` and/or `queue/<queue_kind>/` (`delimiter="/"`), sorts eligible
    `QUEUED` + stale-leased jobs strictly ascending by `(queued_at, batch_job_id)`, and atomically
    claims the head eligible job via `ifGenerationMatch` (`<= 500 ms` budget, `0` duplicate claims
    under concurrent workers).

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

    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope, queue_kind=qkind)
    candidates: List[Dict[str, Any]] = []
    for s in part[qkind]:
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
            norm["progress"]["active_clip_index"] = int(counters["clip_current"])
        elif "active_clip_index" in counters:
            norm["progress"]["clip_current"] = int(counters["active_clip_index"])
            norm["progress"]["active_clip_index"] = int(counters["active_clip_index"])
        if "clip_total" in counters:
            norm["progress"]["clip_total"] = int(counters["clip_total"])
            norm["progress"]["total_clips"] = int(counters["clip_total"])
        elif "total_clips" in counters:
            norm["progress"]["clip_total"] = int(counters["total_clips"])
            norm["progress"]["total_clips"] = int(counters["total_clips"])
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


def release_job_for_session_soft_limit(
    gcs: FilmsGCSStore,
    job_path: str,
    *,
    lease_token: str,
    completed_clips: Optional[Sequence[int]] = None,
    clip_current: Optional[int] = None,
    clip_total: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Fenced CAS handoff invoked when a Colab batch session hits its `<= 10h` (`36,000 s`) soft
    limit mid-episode (`EC-06`). Returns the job cleanly to `QUEUED` while:
      - preserving original `queued_at` (stays at head of FIFO) and merged `completed_clips`,
      - clearing `lease` and `error`,
      - restoring `attempt_count = max(0, cur_att - 1)` so multi-session episodes never exhaust
        failure retries (`max_attempts = 3`),
      - recording `outcome="SESSION_SOFT_LIMIT_HANDOFF"` in `attempts.history`.
    """

    def _mutate_soft_limit(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise LeaseFencedOutError(f"Batch job '{job_path}' no longer exists.")
        norm = _normalize_and_sync_job_record(curr)
        _assert_active_lease_fencing(norm, lease_token, job_path)

        now_iso = _monotonic_utc_iso()
        if completed_clips is not None:
            merged_done = sorted({*norm["completed_clips"], *(int(x) for x in completed_clips if int(x) >= 1)})
            norm["completed_clips"] = merged_done
        if clip_total is not None:
            norm["progress"]["clip_total"] = max(1, int(clip_total))
            norm["progress"]["total_clips"] = max(1, int(clip_total))
        if clip_current is not None:
            norm["progress"]["clip_current"] = max(0, int(clip_current))
            norm["progress"]["active_clip_index"] = max(0, int(clip_current))

        prev_worker = norm["lease"].get("worker_id")
        cur_att = int(norm["attempts"]["attempt_count"])
        norm["attempts"]["attempt_count"] = max(0, cur_att - 1)
        norm["attempts"]["history"].append(
            {
                "attempt": cur_att,
                "worker_id": prev_worker,
                "outcome": "SESSION_SOFT_LIMIT_HANDOFF",
                "completed_clips_count": len(norm["completed_clips"]),
                "timestamp": now_iso,
            }
        )
        norm["state"] = "QUEUED"
        if not norm.get("queued_at"):
            norm["queued_at"] = norm["created_at"]
        norm["updated_at"] = now_iso
        norm["error"] = None
        norm["last_error"] = None
        norm["lease"] = {
            "worker_id": None,
            "lease_token": None,
            "claimed_at": None,
            "heartbeat_at": None,
            "lease_expires_at": None,
            "lease_expires_epoch": 0.0,
        }
        norm["progress"]["stage"] = "queued_handoff"
        norm["progress"]["label"] = (
            f"QUEUED (10h session handoff after {len(norm['completed_clips'])}/{norm['clip_count']} clips)"
        )
        return _normalize_and_sync_job_record(norm)

    updated, gen = gcs.cas_update_json(job_path, _mutate_soft_limit, metadata_fn=build_job_custom_metadata)
    _cache_put_job_doc(str(getattr(gcs, "bucket", "") or ""), job_path, gen, updated)
    return updated


def reclaim_jobs_for_dead_worker(
    gcs: FilmsGCSStore,
    worker_id: str,
    *,
    queue_kind: Optional[str] = None,
    queue_scope: str = "all",
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Reclaims active leases owned by an exact dead `worker_id` after abnormal supervisor session
    exit (`EC-07`), even when the dead worker's `lease_expires_epoch` has not yet elapsed.
    Strictly leaves any other live/remote worker's leases (`EC-13`) untouched.
    """
    wid = str(worker_id or "").strip()
    if not wid:
        return {
            "ok": True,
            "worker_id": "",
            "reclaimed_count": 0,
            "failed_count": 0,
            "reclaimed_job_ids": [],
            "failed_job_ids": [],
        }

    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    kinds: List[QueueKind] = (
        [normalize_queue_kind(queue_kind)]
        if (queue_kind and str(queue_kind).strip().lower() not in ("all", "*"))
        else list(VALID_QUEUE_KINDS)
    )
    part = _list_and_partition_summaries(
        gcs,
        queue_scope=queue_scope,
        queue_kind=(kinds[0] if len(kinds) == 1 else None),
    )
    bucket = str(getattr(gcs, "bucket", "") or "")
    reclaimed_ids: List[str] = []
    failed_ids: List[str] = []

    for qk in kinds:
        for s in part[qk]:
            if str(s.get("state") or "").upper() not in ACTIVE_LEASED_STATES:
                continue
            obj_path = str(s["object_path"])
            try:
                raw_doc, gen = gcs.get_json(obj_path, default=None)
            except GCSStorageError as exc:
                if exc.status_code == 404:
                    continue
                raise
            if raw_doc is None:
                continue
            doc = _normalize_and_sync_job_record(raw_doc)
            if doc["cancel_requested"] or doc["state"] not in ACTIVE_LEASED_STATES:
                continue
            if str((doc.get("lease") or {}).get("worker_id") or "").strip() != wid:
                continue

            now_iso = _monotonic_utc_iso(eff_now)
            cur_attempts = int(doc["attempts"]["attempt_count"])
            max_attempts = int(doc["attempts"]["max_attempts"])
            cur_stage = str(doc["progress"].get("stage") or doc["state"].lower())
            doc["lease"] = {
                "worker_id": None,
                "lease_token": None,
                "claimed_at": None,
                "heartbeat_at": None,
                "lease_expires_at": None,
                "lease_expires_epoch": 0.0,
            }
            doc["updated_at"] = now_iso

            if cur_attempts >= max_attempts:
                doc["state"] = "FAILED"
                doc["completed_at"] = now_iso
                doc["error"] = {
                    "code": "WORKER_SESSION_DISCONNECTED_MAX_RETRIES",
                    "message": (
                        f"Worker '{wid}' disconnected mid-episode after {cur_attempts}/{max_attempts} attempts."
                    ),
                    "stage": cur_stage,
                    "retryable": False,
                    "failed_at": now_iso,
                }
                doc["progress"]["stage"] = "failed"
                doc["progress"]["label"] = "FAILED (worker session disconnected; retries exhausted)"
                doc["attempts"]["history"].append(
                    {
                        "attempt": cur_attempts,
                        "worker_id": wid,
                        "outcome": "WORKER_SESSION_DISCONNECTED_MAX_RETRIES",
                        "timestamp": now_iso,
                    }
                )
                norm_next = _normalize_and_sync_job_record(doc)
                try:
                    w_meta = gcs.put_json(
                        obj_path,
                        norm_next,
                        if_generation_match=gen,
                        custom_metadata=build_job_custom_metadata(norm_next),
                    )
                    _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_next)
                    failed_ids.append(norm_next["batch_job_id"])
                except GCSStorageError as exc:
                    if exc.status_code != 412:
                        raise
            else:
                doc["state"] = "QUEUED"
                if not doc.get("queued_at"):
                    doc["queued_at"] = doc["created_at"]
                doc["progress"]["stage"] = "queued_reclaimed"
                doc["progress"]["label"] = (
                    f"QUEUED (dead worker '{wid}' reclaimed; "
                    f"{len(doc['completed_clips'])}/{doc['clip_count']} clips preserved)"
                )
                doc["attempts"]["history"].append(
                    {
                        "attempt": cur_attempts,
                        "worker_id": wid,
                        "outcome": "DEAD_WORKER_LEASE_RECLAIMED",
                        "completed_clips_count": len(doc["completed_clips"]),
                        "timestamp": now_iso,
                    }
                )
                norm_next = _normalize_and_sync_job_record(doc)
                try:
                    w_meta = gcs.put_json(
                        obj_path,
                        norm_next,
                        if_generation_match=gen,
                        custom_metadata=build_job_custom_metadata(norm_next),
                    )
                    _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_next)
                    reclaimed_ids.append(norm_next["batch_job_id"])
                except GCSStorageError as exc:
                    if exc.status_code != 412:
                        raise

    return {
        "ok": True,
        "worker_id": wid,
        "reclaimed_count": len(reclaimed_ids),
        "failed_count": len(failed_ids),
        "reclaimed_job_ids": reclaimed_ids,
        "failed_job_ids": failed_ids,
    }


def snapshot_queue_progress(
    gcs: FilmsGCSStore,
    queue_kind: str = "episodes",
    *,
    queue_scope: str = "all",
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Captures a lightweight `{GCS Single Source of Truth}` progress snapshot (`0` `get_json` reads
    for modern records carrying `bj_done_clips` / `bj_act_clip`, with LRU-cached fallback only for
    legacy records or enriching the single active leased job's `worker_id`).
    Shared by both `platodoom/films_colab.py` and `platodoom/batch_orchestrator.py`.
    """
    qkind = normalize_queue_kind(queue_kind)
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope, queue_kind=qkind)
    sums = part[qkind]
    demand = _aggregate_queue_demand_from_summaries(qkind, sums, now_epoch=eff_now)

    completed_ids: Set[str] = set()
    failed_ids: Set[str] = set()
    cancelled_ids: Set[str] = set()
    clips_done_by_job: Dict[str, int] = {}
    active_candidates: List[Mapping[str, Any]] = []

    for s in sums:
        jid = str(s.get("batch_job_id") or "")
        st = str(s.get("state") or "").upper()
        if not jid:
            continue
        if st == "COMPLETED":
            completed_ids.add(jid)
        elif st == "FAILED":
            failed_ids.add(jid)
        elif st == "CANCELLED":
            cancelled_ids.add(jid)
        elif st in ACTIVE_LEASED_STATES:
            exp = float(s.get("lease_expires_epoch") or 0.0)
            if exp <= 0.0 or exp >= eff_now:
                active_candidates.append(s)

        done_cnt = s.get("completed_clips_count")
        if done_cnt is None:
            doc, _ = _get_job_json_cached(
                gcs, str(s.get("object_path") or ""), expected_generation=str(s.get("generation") or "")
            )
            done_cnt = len((doc or {}).get("completed_clips") or [])
        clip_total_est = max(1, int(s.get("clip_count") or 1))
        if st == "COMPLETED":
            done_cnt = max(int(done_cnt), clip_total_est)
        clips_done_by_job[jid] = max(0, int(done_cnt))

    active_job: Optional[Dict[str, Any]] = None
    if active_candidates:
        active_candidates.sort(
            key=lambda x: (
                str(x.get("queued_at") or x.get("created_at") or ""),
                str(x.get("batch_job_id") or ""),
            )
        )
        head = active_candidates[0]
        head_doc, _ = _get_job_json_cached(
            gcs, str(head.get("object_path") or ""), expected_generation=str(head.get("generation") or "")
        )
        worker_id_val = str(((head_doc or {}).get("lease") or {}).get("worker_id") or "")
        clip_tot_val = max(
            1,
            int(
                (head_doc or {}).get("clip_count")
                or head.get("clip_count")
                or 1
            ),
        )
        act_clip_val = int(
            (head_doc or {}).get("active_clip_index")
            if isinstance(head_doc, dict) and head_doc.get("active_clip_index") is not None
            else (head.get("active_clip_index") or 0)
        )
        active_job = {
            "batch_job_id": str(head.get("batch_job_id") or ""),
            "channel_id": str(head.get("channel_id") or ""),
            "episode_id": str(head.get("target_id") or ""),
            "title": str((head_doc or {}).get("title") or head.get("title") or ""),
            "active_clip_index": max(0, act_clip_val),
            "clip_count": clip_tot_val,
            "completed_clips_count": clips_done_by_job.get(str(head.get("batch_job_id") or ""), 0),
            "worker_id": worker_id_val,
            "state": str(head.get("state") or ""),
        }

    return {
        "queue_kind": qkind,
        "captured_at": _monotonic_utc_iso(eff_now),
        "completed_ids": completed_ids,
        "failed_ids": failed_ids,
        "cancelled_ids": cancelled_ids,
        "clips_done_by_job": clips_done_by_job,
        "eligible_gpu_count": int(demand["eligible_gpu_count"]),
        "active_leased_count": int(demand["active_leased_count"]),
        "active_job": active_job,
    }


def compute_progress_delta(
    before_snap: Mapping[str, Any],
    after_snap: Mapping[str, Any],
    *,
    receipt: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deterministically computes concrete forward progress between pre-session and post-session
    GCS snapshots combined with any emitted `PLATODOOM_BATCH_RECEIPT_JSON`.
    Works even on receipt-less mid-episode VM disconnects (`EC-07`) via per-clip GCS checkpoints!
    """
    before_done = set(before_snap.get("completed_ids") or set())
    after_done = set(after_snap.get("completed_ids") or set())
    gcs_episodes_completed_delta = len(after_done - before_done)

    before_clips = before_snap.get("clips_done_by_job") or {}
    after_clips = after_snap.get("clips_done_by_job") or {}
    gcs_clips_checkpointed_delta = 0
    for jid, after_cnt in after_clips.items():
        prev_cnt = int(before_clips.get(jid, 0) or 0)
        cur_cnt = int(after_cnt or 0)
        if cur_cnt > prev_cnt:
            gcs_clips_checkpointed_delta += cur_cnt - prev_cnt

    rec_map = receipt if isinstance(receipt, Mapping) else {}
    try:
        receipt_episodes_completed = max(0, int(rec_map.get("jobs_completed") or 0))
    except (TypeError, ValueError):
        receipt_episodes_completed = 0
    try:
        receipt_clips_rendered = max(0, int(rec_map.get("clips_rendered") or 0))
    except (TypeError, ValueError):
        receipt_clips_rendered = 0

    episodes_completed_delta = max(gcs_episodes_completed_delta, receipt_episodes_completed)
    clip_checkpoints_advanced_delta = max(gcs_clips_checkpointed_delta, receipt_clips_rendered)
    made_progress = (episodes_completed_delta > 0) or (clip_checkpoints_advanced_delta > 0)

    return {
        "gcs_episodes_completed_delta": gcs_episodes_completed_delta,
        "gcs_clips_checkpointed_delta": gcs_clips_checkpointed_delta,
        "receipt_episodes_completed": receipt_episodes_completed,
        "receipt_clips_rendered": receipt_clips_rendered,
        "episodes_completed_delta": episodes_completed_delta,
        "clip_checkpoints_advanced_delta": clip_checkpoints_advanced_delta,
        "made_progress": bool(made_progress),
    }


def reclaim_or_fail_expired_leases(
    gcs: FilmsGCSStore,
    *,
    queue_scope: str = "all",
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Server-side stale-lease reclamation executed by `batch_orchestrator.py` BEFORE cold-booting
    any Colab GPU notebook:
      - Expired leases with `attempt_count >= max_attempts` transition cleanly to terminal `FAILED`
        (`LEASE_EXPIRED_MAX_RETRIES`) on the Server Mac (`0` wasted GPU units!).
      - Expired leases with `attempt_count < max_attempts` transition back to `QUEUED` while
        preserving original `queued_at` and `completed_clips` for immediate FIFO resumption.
    """
    from platodoom.gcs_storage import write_social_metadata_json

    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope)
    bucket = str(getattr(gcs, "bucket", "") or "")
    reclaimed_ids: List[str] = []
    failed_ids: List[str] = []

    for qkind in VALID_QUEUE_KINDS:
        for s in part[qkind]:
            st = str(s.get("state") or "")
            exp = float(s.get("lease_expires_epoch") or 0.0)
            if not (st in ACTIVE_LEASED_STATES and 0.0 < exp < eff_now):
                continue
            obj_path = str(s["object_path"])
            try:
                raw_doc, gen = gcs.get_json(obj_path, default=None)
            except GCSStorageError as exc:
                if exc.status_code == 404:
                    continue
                raise
            if raw_doc is None:
                continue
            doc = _normalize_and_sync_job_record(raw_doc)
            cur_st = doc["state"]
            cur_exp = float(doc["lease"].get("lease_expires_epoch") or 0.0)
            if doc["cancel_requested"] or cur_st not in ACTIVE_LEASED_STATES or not (0.0 < cur_exp < eff_now):
                continue

            now_iso = _monotonic_utc_iso(eff_now)
            cur_attempts = int(doc["attempts"]["attempt_count"])
            max_attempts = int(doc["attempts"]["max_attempts"])
            prev_worker = doc["lease"].get("worker_id")
            doc["lease"] = {
                "worker_id": None,
                "lease_token": None,
                "claimed_at": None,
                "heartbeat_at": None,
                "lease_expires_at": None,
                "lease_expires_epoch": 0.0,
            }
            doc["updated_at"] = now_iso

            if cur_attempts >= max_attempts:
                err_obj = {
                    "code": "LEASE_EXPIRED_MAX_RETRIES",
                    "message": (
                        f"Worker '{prev_worker}' lease expired after {cur_attempts}/{max_attempts} "
                        "attempts (session disconnected or timed out)."
                    ),
                    "stage": str(doc["progress"].get("stage") or cur_st.lower()),
                    "retryable": False,
                    "failed_at": now_iso,
                }
                doc["state"] = "FAILED"
                doc["completed_at"] = now_iso
                doc["error"] = err_obj
                doc["progress"]["stage"] = "failed"
                doc["progress"]["label"] = "FAILED (stale lease retries exhausted)"
                doc["attempts"]["history"].append(
                    {
                        "attempt": cur_attempts,
                        "worker_id": prev_worker,
                        "outcome": "LEASE_EXPIRED_MAX_RETRIES",
                        "timestamp": now_iso,
                    }
                )
                norm_next = _normalize_and_sync_job_record(doc)
                try:
                    w_meta = gcs.put_json(
                        obj_path,
                        norm_next,
                        if_generation_match=gen,
                        custom_metadata=build_job_custom_metadata(norm_next),
                    )
                    _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_next)
                    failed_ids.append(norm_next["batch_job_id"])
                    out_pfx = str(norm_next.get("gcs_output_prefix") or "")
                    if out_pfx.startswith("platodoomsocial/"):
                        try:
                            write_social_metadata_json(
                                gcs,
                                gcs_output_prefix=out_pfx,
                                updates={"status": "failed", "updated_at": now_iso},
                            )
                        except Exception:
                            pass
                except GCSStorageError as exc:
                    if exc.status_code != 412:
                        raise
            else:
                doc["state"] = "QUEUED"
                if not doc.get("queued_at"):
                    doc["queued_at"] = doc["created_at"]
                doc["progress"]["stage"] = "queued_retry"
                doc["progress"]["label"] = f"QUEUED (stale lease reclaimed after attempt {cur_attempts}/{max_attempts})"
                doc["attempts"]["history"].append(
                    {
                        "attempt": cur_attempts,
                        "worker_id": prev_worker,
                        "outcome": "STALE_LEASE_RECLAIMED",
                        "timestamp": now_iso,
                    }
                )
                norm_next = _normalize_and_sync_job_record(doc)
                try:
                    w_meta = gcs.put_json(
                        obj_path,
                        norm_next,
                        if_generation_match=gen,
                        custom_metadata=build_job_custom_metadata(norm_next),
                    )
                    _cache_put_job_doc(bucket, obj_path, str(w_meta.get("generation") or ""), norm_next)
                    reclaimed_ids.append(norm_next["batch_job_id"])
                except GCSStorageError as exc:
                    if exc.status_code != 412:
                        raise

    return {
        "ok": True,
        "reclaimed_count": len(reclaimed_ids),
        "failed_count": len(failed_ids),
        "reclaimed_job_ids": reclaimed_ids,
        "failed_job_ids": failed_ids,
    }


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
    req_kind: Optional[QueueKind] = (
        normalize_queue_kind(queue_kind)
        if (queue_kind and str(queue_kind).strip().lower() not in ("all", "*"))
        else None
    )

    # Probe platodoomsocial/queue/<batch_job_id>.json first
    social_path = job_object_path(req_kind or "episodes", jid, queue_namespace=SOCIAL_QUEUE_NAMESPACE)
    social_head = gcs.head_object(social_path)
    if social_head is not None:
        meta = social_head.get("metadata") if isinstance(social_head.get("metadata"), Mapping) else {}
        raw_q = str(meta.get("bj_queue") or meta.get("bj_kind") or "").strip().lower()
        if raw_q in ("swap", "swaps", "character_swap", "character-swap"):
            found_qk: QueueKind = "swap"
        elif raw_q in ("episode", "episodes", "scene", "scenes", "ref2va"):
            found_qk = "episodes"
        elif jid.startswith("bjs_"):
            found_qk = "swap"
        elif jid.startswith("bje_"):
            found_qk = "episodes"
        else:
            doc, _ = _get_job_json_cached(gcs, social_path)
            found_qk = "swap" if (doc and doc.get("queue_kind") == "swap") else "episodes"
        if req_kind is None or req_kind == found_qk:
            return found_qk, social_path

    if req_kind is not None:
        p = job_object_path(req_kind, jid, queue_namespace="studio")
        if gcs.head_object(p) is not None:
            return req_kind, p
        raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' was not found in queue '{req_kind}'.", status_code=404)

    # Fast prefix heuristic first (bje_* -> episodes, bjs_* -> swap), then fallback check
    ordered: Tuple[QueueKind, QueueKind] = (
        ("swap", "episodes") if jid.startswith("bjs_") else ("episodes", "swap")
    )
    for qk in ordered:
        p = job_object_path(qk, jid, queue_namespace="studio")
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
    channel_store: Optional[Any] = None,
    validate_assets: bool = True,
) -> Dict[str, Any]:
    """
    Operator Retry (`FAILED` or `CANCELLED` -> `QUEUED` or `PENDING_COMPILE`):
      - Rejects retry if another active job for the same `(channel_id, target_id)` already exists (`409`).
      - For `episodes` with a manifest and `validate_assets=True`, re-validates every referenced
        GCS visual/voice/music/dialogue asset via `ChannelGCSStore.validate_episode_assets_on_gcs`
        BEFORE mutating queue state (failing fast with `MISSING_ASSET` / `DIALOGUE_AUDIO_MISSING`).
      - Resets `attempt_count = 0`, clears `error` & `cancel_requested`, assigns a fresh
        `queued_at = _monotonic_utc_iso()`, and returns updated global `queue_position`.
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

    # Duplicate-active guard: never re-insert if another active job for the same (channel_id, target_id) exists
    dup_active = find_active_duplicate_job(
        gcs,
        qkind,
        existing["channel_id"],
        existing["target_id"],
        exclude_batch_job_id=existing["batch_job_id"],
    )
    if dup_active is not None:
        raise BatchQueueError(
            "DUPLICATE_ACTIVE_JOB",
            (
                f"Cannot retry '{existing['batch_job_id']}': another active job "
                f"('{dup_active['batch_job_id']}', {dup_active['state']}, #{dup_active.get('queue_position')}) "
                f"already exists for {existing['channel_id']}/{existing['target_id']}."
            ),
            status_code=409,
            details={
                "existing_batch_job_id": dup_active["batch_job_id"],
                "state": dup_active["state"],
                "queue_position": dup_active.get("queue_position"),
            },
        )

    manifest_path = existing.get("manifest_object_path")
    has_valid_manifest = bool(manifest_path and gcs.head_object(manifest_path) is not None)
    if not has_valid_manifest and not (existing["source"] in ("website", "platodoomsocial") and existing.get("submission_payload")):
        raise BatchQueueError(
            "MISSING_JOB_MANIFEST",
            f"Cannot retry job '{existing['batch_job_id']}': manifest '{manifest_path}' does not exist in GCS.",
            status_code=400,
        )

    refreshed_ep_meta: Optional[Dict[str, Any]] = None
    if qkind == "episodes" and has_valid_manifest and validate_assets:
        ep_manifest, _ = gcs.get_json(str(manifest_path), default=None)
        if not isinstance(ep_manifest, Mapping):
            raise BatchQueueError(
                "MISSING_JOB_MANIFEST",
                f"Cannot retry job '{existing['batch_job_id']}': manifest '{manifest_path}' could not be read from GCS.",
                status_code=400,
            )
        if channel_store is not None:
            c_store = channel_store
        else:
            from platodoom.channels import ChannelGCSStore

            c_store = ChannelGCSStore(gcs_store=gcs)
        c_store.validate_episode_assets_on_gcs(ep_manifest)
        refreshed_ep_meta = _compute_episode_manifest_metadata(ep_manifest)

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
        if refreshed_ep_meta is not None:
            norm["title"] = refreshed_ep_meta["title"]
            norm["summary"] = refreshed_ep_meta["summary"]
            norm["clip_count"] = refreshed_ep_meta["clip_count"]
            norm["total_clips"] = refreshed_ep_meta["clip_count"]
            norm["total_duration_sec"] = refreshed_ep_meta["total_duration_sec"]
            norm["dialogue_lock_active"] = refreshed_ep_meta["dialogue_lock_active"]
            norm["dialogue_locked_clip_count"] = refreshed_ep_meta["dialogue_locked_clip_count"]
            norm["progress"]["clip_total"] = refreshed_ep_meta["clip_count"]
            norm["progress"]["total_clips"] = refreshed_ep_meta["clip_count"]
        if reset_checkpoints:
            norm["completed_clips"] = []
            norm["progress"]["clip_current"] = 0
            norm["progress"]["active_clip_index"] = 0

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
    pos = compute_fifo_queue_position(gcs, qkind, updated["batch_job_id"])
    return {
        "ok": True,
        "batch_job_id": updated["batch_job_id"],
        "queue_kind": qkind,
        "object_path": obj_path,
        "generation": gen,
        "queue_position": pos,
        "fifo_position": pos,
        "job": updated,
    }


def archive_expired_terminal_jobs(
    gcs: FilmsGCSStore,
    *,
    older_than_hours: float = DEFAULT_ARCHIVE_AFTER_HOURS,
    max_to_archive: int = 50,
    now_epoch: Optional[float] = None,
    queue_scope: str = "all",
) -> int:
    """
    Compacts terminal `COMPLETED` and `CANCELLED` job records older than `older_than_hours`
    (plus stale `FAILED` jobs older than 90 days) into `platodoomsocial/queue/archive/<YYYY-MM>/<id>.json`
    and `queue/<kind>/archive/<YYYY-MM>/<id>.json` so hot `delimiter="/"` queue scans stay
    `O(active_hot_set)` indefinitely.
    """
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    cutoff_terminal = eff_now - max(0.0, float(older_than_hours)) * 3600.0
    cutoff_failed = eff_now - (FAILED_RETENTION_DAYS * 86400.0)
    remaining_budget = max(1, int(max_to_archive))
    archived_count = 0

    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope)
    for qkind in VALID_QUEUE_KINDS:
        if remaining_budget <= 0:
            break
        for s in part[qkind]:
            if remaining_budget <= 0:
                break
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
            q_ns = str(s.get("queue_namespace") or (SOCIAL_QUEUE_NAMESPACE if src_path.startswith(SOCIAL_QUEUE_PREFIX) else "studio"))
            dst_path = archive_object_path(
                qkind,
                str(s["batch_job_id"]),
                timestamp_iso=str(s.get("created_at") or s.get("updated_at") or ""),
                queue_namespace=q_ns,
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
        status_filter: Optional[str] = None,
        channel_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return list_batch_queue_jobs(
            self.gcs,
            queue_kind=queue_kind,
            include_completed=include_completed,
            limit=limit,
            status_filter=status_filter,
            channel_id=channel_id,
        )

    def enqueue_episode_job(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
        *,
        source: str = "studio",
        on_duplicate: str = "return",
    ) -> Dict[str, Any]:
        return enqueue_studio_episode_job(
            self._require_channel_store(),
            channel_id,
            manifest,
            source=source,
            on_duplicate=on_duplicate,
        )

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

    def retry_batch_job(
        self,
        batch_job_id: str,
        *,
        queue_kind: Optional[str] = None,
        reset_checkpoints: bool = False,
        validate_assets: bool = True,
    ) -> Dict[str, Any]:
        return retry_batch_job(
            self.gcs,
            batch_job_id,
            queue_kind=queue_kind,
            reset_checkpoints=reset_checkpoints,
            channel_store=self.channel_store,
            validate_assets=validate_assets,
        )

    def release_for_soft_limit(
        self,
        job_path: str,
        *,
        lease_token: str,
        completed_clips: Optional[Sequence[int]] = None,
        clip_current: Optional[int] = None,
        clip_total: Optional[int] = None,
    ) -> Dict[str, Any]:
        return release_job_for_session_soft_limit(
            self.gcs,
            job_path,
            lease_token=lease_token,
            completed_clips=completed_clips,
            clip_current=clip_current,
            clip_total=clip_total,
        )

    def reclaim_dead_worker(
        self,
        worker_id: str,
        *,
        queue_kind: Optional[str] = None,
        queue_scope: str = "all",
    ) -> Dict[str, Any]:
        return reclaim_jobs_for_dead_worker(
            self.gcs,
            worker_id,
            queue_kind=queue_kind,
            queue_scope=queue_scope,
        )

    def snapshot_progress(
        self,
        queue_kind: str = "episodes",
        *,
        queue_scope: str = "all",
    ) -> Dict[str, Any]:
        return snapshot_queue_progress(self.gcs, queue_kind=queue_kind, queue_scope=queue_scope)

    def compact_archived_jobs(self, *, older_than_hours: float = DEFAULT_ARCHIVE_AFTER_HOURS, max_to_archive: int = 50) -> int:
        return archive_expired_terminal_jobs(self.gcs, older_than_hours=older_than_hours, max_to_archive=max_to_archive)
