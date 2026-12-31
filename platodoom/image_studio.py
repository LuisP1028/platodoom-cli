"""
Live Interactive `Qwen/Qwen-Image-2.1` Image Studio Domain Engine & GCS Store (FS-037 / FS-040).

Pure-stdlib domain validation and `{GCS Single Source of Truth}` orchestration under
`gs://<bucket>/image_studio/` for the native headless ComfyUI (`127.0.0.1:8188`)
`Comfy-Org/Qwen-Image-2.1` worker (`bf16` / `int8_convrot` / `auto`, dynamic VRAM
streaming via `comfy.model_management`, and native `QwenImage21Cache`).

Design Invariants:
  - Zero eager heavy imports (`PIL`, `numpy`, `torch`, `selenium`, `websocket`, `google.*`)
    so cold import stays strictly <= 500 ms.
  - Zero custom VRAM/token rejection math and zero silent fallbacks or dimension clamping:
    every contract violation fails fast with structured HTTP error codes
    (`FilmsValidationError` / `FilmsError`).
  - Strict `{GCS Single Source of Truth}` isolation under `image_studio/` with
    server-side GCS `rewriteTo` promotion into `refs/{people,scenes,assets,styles}/`.
  - Linearizable OCC CAS (`ifGenerationMatch`) for job cancellation, session fencing,
    and `> 45s` stale-worker `WORKER_LOST` recovery.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import secrets
import struct
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.parse

from platodoom.channels import VALID_ASSET_SUBFOLDERS
from platodoom.films import (
    DEFAULT_CONFLICT_POLICY,
    FilmsError,
    FilmsValidationError,
    MAX_UPLOAD_FILE_BYTES,
    VALID_CONFLICT_POLICIES,
    inspect_image_payload,
    sanitize_reference_filename,
)
from platodoom.gcs_storage import FilmsGCSStore, GCSStorageError, validate_gcs_object_path
from platodoom.visual_styles import validate_stylized_promotion_provenance

# ---------------------------------------------------------------------------
# Authoritative Qwen/Qwen-Image-2.1 & Image Studio Domain Constants (§2, §4.1)
# ---------------------------------------------------------------------------
IMAGE_STUDIO_SCHEMA_VERSION: str = "1.0"
QWEN_IMAGE_MODEL_ID: str = "Qwen/Qwen-Image-2.1"

IMAGE_STUDIO_PREFIX: str = "image_studio/"
SESSION_ACTIVE_PATH: str = "image_studio/session/active.json"
SESSION_CONTROL_PATH: str = "image_studio/session/control.json"
INBOX_PREFIX: str = "image_studio/inbox/"
JOBS_PREFIX: str = "image_studio/jobs/"
UPLOADS_PREFIX: str = "image_studio/uploads/"
LAUNCHERS_PREFIX: str = "image_studio/launchers/"
ALLOWED_MEDIA_PROXY_PREFIXES: Tuple[str, ...] = ("image_studio/", "refs/", "channels/")
VALID_REF_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets", "styles", "state_variants")
_CHANNEL_SET_PATH_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]{1,63})/sets/([^/\x00-\x1f\x7f]+)$")
_STATE_VARIANT_ENTITY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
_STATE_VARIANT_HASH_RE = re.compile(r"^[0-9a-f]{8,64}$")

DIM_MULTIPLE: int = 32
MIN_SIDE_PX: int = 512
MAX_SIDE_PX: int = 2752
MAX_PIXEL_AREA: int = 4_300_800  # Exact 2400 x 1792 official 2K ceiling

OFFICIAL_2K_ASPECT_RATIOS: Dict[str, Tuple[int, int]] = {
    "1:1": (2048, 2048),
    "4:3": (2400, 1792),
    "3:4": (1792, 2400),
    "3:2": (2528, 1696),
    "2:3": (1696, 2528),
    "16:9": (2752, 1536),
    "9:16": (1536, 2752),
}
OFFICIAL_1K_ASPECT_RATIOS: Dict[str, Tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:3": (1184, 896),
    "3:4": (896, 1184),
    "3:2": (1248, 832),
    "2:3": (832, 1248),
    "16:9": (1376, 768),
    "9:16": (768, 1376),
}
VALID_RESOLUTION_TIERS: Tuple[str, ...] = ("2k", "1k")
MAX_REFERENCE_IMAGES: int = 10
VALID_CONDITION_RESOLUTIONS: Tuple[int, ...] = (0, 1024, 1536, 2048)
DEFAULT_CONDITION_RESOLUTION: int = 1024

VALID_KV_CACHE_DEVICES: Tuple[str, ...] = ("auto", "gpu", "cpu", "off")
DEFAULT_KV_CACHE_DEVICE: str = "auto"
VALID_KV_CACHE_DTYPES: Tuple[str, ...] = ("default", "int8")
DEFAULT_KV_CACHE_DTYPE: str = "default"
VALID_WEIGHT_PRECISIONS: Tuple[str, ...] = ("bf16", "int8_convrot", "auto")
DEFAULT_WEIGHT_PRECISION: str = "bf16"
VALID_PROMPT_MODES: Tuple[str, ...] = ("compiled", "raw")
DEFAULT_PROMPT_MODE: str = "raw"
VALID_COMPILER_BACKENDS: Tuple[str, ...] = (
    "auto",
    "agy-local",
    "hf_router",
    "hf-router",
    "openai_compat",
    "openai-compat",
    "anthropic",
    "gemini",
    "claude_cli",
    "claude-cli",
    "codex_cli",
    "codex-cli",
    "gemini_cli",
    "gemini-cli",
    "qwen3.8-27b",
    "openrouter",
    "openai",
    "xai",
    "ollama",
    "lmstudio",
    "llamacpp",
    "mlx",
    "colab_supervisor",
    "custom",
)
VALID_SAMPLER_NAMES: Tuple[str, ...] = ("euler",)
DEFAULT_SAMPLER_NAME: str = "euler"
VALID_SCHEDULERS: Tuple[str, ...] = ("simple",)
DEFAULT_SCHEDULER: str = "simple"

MIN_INFERENCE_STEPS: int = 10
MAX_INFERENCE_STEPS: int = 60
DEFAULT_INFERENCE_STEPS: int = 40
MIN_TRUE_CFG_SCALE: float = 1.0
MAX_TRUE_CFG_SCALE: float = 10.0
DEFAULT_TRUE_CFG_SCALE: float = 1.0
MIN_NUM_IMAGES: int = 1
MAX_NUM_IMAGES: int = 4
DEFAULT_NUM_IMAGES: int = 1
MAX_SEED_VALUE: int = (2 ** 31) - 1  # 2_147_483_647

RGBA_PROMPT_PREFIX: str = "This is an RGBA image with transparency."
RGBA_PROMPT_SUFFIX: str = "The image has alpha channel and the background is transparent."

SESSION_STALE_AFTER_SEC: float = 45.0
LIVE_SESSION_STATES: Tuple[str, ...] = (
    "booting",
    "downloading_model",
    "loading_pipeline",
    "ready",
    "generating",
    "shutting_down",
)
TERMINAL_SESSION_STATES: Tuple[str, ...] = ("offline", "error")
VALID_JOB_STATUSES: Tuple[str, ...] = ("queued", "running", "completed", "cancelled", "failed")
TERMINAL_JOB_STATUSES: Tuple[str, ...] = ("completed", "cancelled", "failed")
VALID_REFERENCE_SOURCE_KINDS: Tuple[str, ...] = ("library_ref", "studio_upload", "job_output")

_SAFE_JOB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,79}$")
_MATCH_IMAGE_SPEC_RE = re.compile(r"^match_image_([1-9]|10)$")


def _utc_now_iso(epoch_sec: Optional[float] = None) -> str:
    dt = (
        datetime.fromtimestamp(float(epoch_sec), tz=timezone.utc)
        if epoch_sec is not None
        else datetime.now(timezone.utc)
    )
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc_iso_epoch(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = float(raw)
        return val if math.isfinite(val) and val > 0 else None
    text = str(raw).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


# ---------------------------------------------------------------------------
# Pure-Stdlib Image Alpha Inspection, Prompt Formatting & Dimension Math (§2)
# ---------------------------------------------------------------------------
def detect_image_has_alpha(data: bytes, fmt: str) -> bool:
    """
    Pure-stdlib lossless alpha-channel detector for verified PNG, JPEG, and WebP payloads.
    Never mutates or re-encodes image bytes.
    """
    if not isinstance(data, (bytes, bytearray)) or not data:
        return False
    raw = bytes(data)
    norm_fmt = str(fmt or "").strip().lower()

    if norm_fmt in ("jpeg", "jpg"):
        return False

    if norm_fmt == "png":
        if len(raw) < 26 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
            return False
        color_type = raw[25]
        if color_type in (4, 6):
            return True
        # Walk chunks prior to IDAT/IEND looking for transparency chunk `tRNS`
        offset = 8
        total = len(raw)
        max_chunks = 512
        for _ in range(max_chunks):
            if offset + 8 > total:
                break
            chunk_len = struct.unpack(">I", raw[offset : offset + 4])[0]
            chunk_type = raw[offset + 4 : offset + 8]
            if chunk_type == b"tRNS":
                return True
            if chunk_type in (b"IDAT", b"IEND"):
                break
            next_offset = offset + 12 + chunk_len
            if next_offset <= offset or next_offset > total:
                break
            offset = next_offset
        return False

    if norm_fmt == "webp":
        if len(raw) < 30 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
            return False
        chunk = raw[12:16]
        if chunk == b"VP8X":
            return bool(raw[20] & 0x10)
        if chunk == b"VP8L":
            if raw[20] != 0x2F:
                return False
            bits = struct.unpack("<I", raw[21:25])[0]
            return bool((bits >> 28) & 1)
        return False

    return False


def inspect_studio_image_payload(
    data: bytes,
    filename: str = "upload.png",
    *,
    max_bytes: int = MAX_UPLOAD_FILE_BYTES,
) -> Dict[str, Any]:
    """
    Validates raw PNG/JPEG/WebP bytes via `platodoom.films.inspect_image_payload`
    (enforcing magic bytes, corrupt-header detection, unsupported format rejection,
    and <= 25 MiB cap) and enriches the result with lossless `has_alpha`.
    """
    info = inspect_image_payload(data, filename, max_bytes=max_bytes)
    has_alpha = detect_image_has_alpha(bytes(data), str(info.get("format") or ""))
    return {
        "ok": True,
        "filename": info["filename"],
        "format": info["format"],
        "mime_type": info["mime_type"],
        "size_bytes": int(info["size_bytes"]),
        "width": int(info["width"]),
        "height": int(info["height"]),
        "short_edge": int(info["short_edge"]),
        "is_grayscale": bool(info["is_grayscale"]),
        "has_alpha": bool(has_alpha),
    }


def format_rgba_effective_prompt(prompt: str, transparent_background: bool) -> str:
    """
    Returns the exact prompt sent to ComfyUI `TextEncodeQwenImage21`:
      - When `transparent_background` is False: stripped user prompt verbatim.
      - When `transparent_background` is True: wraps in Qwen's official RGBA prompt
        format without double-wrapping if already present.
    """
    cleaned = str(prompt or "").strip()
    if not transparent_background:
        return cleaned

    lower = cleaned.lower()
    pref_l = RGBA_PROMPT_PREFIX.lower()
    suff_l = RGBA_PROMPT_SUFFIX.lower()

    if lower.startswith(pref_l) and lower.endswith(suff_l):
        return cleaned

    core = cleaned
    if core.lower().startswith(pref_l):
        core = core[len(RGBA_PROMPT_PREFIX) :].strip()
    if core.lower().endswith(suff_l):
        core = core[: -len(RGBA_PROMPT_SUFFIX)].strip()

    if not core:
        return f"{RGBA_PROMPT_PREFIX} {RGBA_PROMPT_SUFFIX}"

    if core[-1] in ".!?":
        body = core
    else:
        body = f"{core}."
    return f"{RGBA_PROMPT_PREFIX} {body} {RGBA_PROMPT_SUFFIX}"


def compute_match_image_dimensions(
    src_width: int,
    src_height: int,
    resolution_tier: str = "2k",
) -> Tuple[int, int]:
    """
    Deterministically computes exact multiple-of-32 `(width, height)` matching
    `(src_width, src_height)` aspect ratio at the official 2K (`R=2048`) or
    1K (`R=1024`) target area envelope, bounded within `[512, 2752]` and
    `width * height <= 4,300,800`.
    """
    if (
        isinstance(src_width, bool)
        or isinstance(src_height, bool)
        or not isinstance(src_width, int)
        or not isinstance(src_height, int)
        or src_width <= 0
        or src_height <= 0
    ):
        raise FilmsValidationError(
            "INVALID_DIMENSIONS",
            f"Source image dimensions must be positive integers (got {src_width!r}x{src_height!r}).",
            status_code=400,
        )

    tier = str(resolution_tier or "2k").strip().lower()
    if tier not in VALID_RESOLUTION_TIERS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_TIER",
            f"Unsupported resolution_tier '{resolution_tier}'. Expected '2k' or '1k'.",
            status_code=400,
        )

    target_r = 2048 if tier == "2k" else 1024
    ratio = float(src_width) / float(src_height)

    raw_w = int(round(math.sqrt((target_r * target_r) * ratio) / float(DIM_MULTIPLE))) * DIM_MULTIPLE
    eff_w_for_h = max(raw_w, DIM_MULTIPLE)
    raw_h = int(round((float(eff_w_for_h) / ratio) / float(DIM_MULTIPLE))) * DIM_MULTIPLE

    w = max(MIN_SIDE_PX, min(MAX_SIDE_PX, int(raw_w)))
    h = max(MIN_SIDE_PX, min(MAX_SIDE_PX, int(raw_h)))

    while w * h > MAX_PIXEL_AREA:
        if w >= h and w > MIN_SIDE_PX:
            w -= DIM_MULTIPLE
        elif h > MIN_SIDE_PX:
            h -= DIM_MULTIPLE
        else:
            break

    return int(w), int(h)


# Backwards-compatible alias referenced in blueprint summary
calculate_dimensions = compute_match_image_dimensions


def validate_explicit_dimensions(width: Any, height: Any) -> Tuple[int, int]:
    """
    Strictly validates explicit raw `(width, height)` with ZERO silent clamping:
    must be ints divisible by 32, within `[512, 2752]`, and area `<= 4,300,800`.
    """
    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
    ):
        raise FilmsValidationError(
            "INVALID_DIMENSIONS",
            f"Explicit width and height must be integers (got width={width!r}, height={height!r}).",
            status_code=400,
        )
    if width < MIN_SIDE_PX or width > MAX_SIDE_PX or height < MIN_SIDE_PX or height > MAX_SIDE_PX:
        raise FilmsValidationError(
            "INVALID_DIMENSIONS",
            f"Dimensions {width}x{height} are outside the allowed [{MIN_SIDE_PX}, {MAX_SIDE_PX}] per-side range.",
            status_code=400,
        )
    if (width % DIM_MULTIPLE) != 0 or (height % DIM_MULTIPLE) != 0:
        raise FilmsValidationError(
            "INVALID_DIMENSIONS",
            f"Dimensions {width}x{height} must be exact multiples of {DIM_MULTIPLE}.",
            status_code=400,
        )
    if (width * height) > MAX_PIXEL_AREA:
        raise FilmsValidationError(
            "INVALID_DIMENSIONS",
            f"Pixel area {width}x{height} ({width * height:,} px) exceeds the 2K ceiling of {MAX_PIXEL_AREA:,} px.",
            status_code=400,
        )
    return int(width), int(height)


def resolve_and_validate_dimensions(
    *,
    width: Any = None,
    height: Any = None,
    aspect_ratio_spec: Optional[str] = None,
    resolution_tier: str = "2k",
    references: Sequence[Mapping[str, Any]] = (),
) -> Tuple[int, int, str, str]:
    """
    Resolves and validates explicit `(width, height, resolution_tier, aspect_ratio_spec)`.
    Never allows the ComfyUI worker to silently infer dimensions from a reference image.
    """
    tier = str(resolution_tier if resolution_tier is not None else "2k").strip().lower()
    if tier not in VALID_RESOLUTION_TIERS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_TIER",
            f"Unsupported resolution_tier '{resolution_tier}'. Expected '2k' or '1k'.",
            status_code=400,
        )

    preset_table = OFFICIAL_2K_ASPECT_RATIOS if tier == "2k" else OFFICIAL_1K_ASPECT_RATIOS

    if width is not None or height is not None:
        if width is None or height is None:
            raise FilmsValidationError(
                "INVALID_DIMENSIONS",
                "Both width and height must be provided when supplying explicit dimensions.",
                status_code=400,
            )
        w, h = validate_explicit_dimensions(width, height)
        if aspect_ratio_spec is None or not str(aspect_ratio_spec).strip():
            spec = "custom"
        else:
            spec = str(aspect_ratio_spec).strip().lower()
            m = _MATCH_IMAGE_SPEC_RE.fullmatch(spec)
            if spec == "custom" or spec in preset_table:
                pass
            elif m is not None:
                k = int(m.group(1))
                if k < 1 or k > len(references):
                    raise FilmsValidationError(
                        "INVALID_DIMENSIONS",
                        f"aspect_ratio_spec '{spec}' references slot {k}, but only {len(references)} reference(s) were attached.",
                        status_code=400,
                    )
            else:
                raise FilmsValidationError(
                    "INVALID_DIMENSIONS",
                    f"Unsupported aspect_ratio_spec '{aspect_ratio_spec}'.",
                    status_code=400,
                )
        return w, h, tier, spec

    if aspect_ratio_spec is None or not str(aspect_ratio_spec).strip():
        spec = "1:1" if len(references) == 0 else "match_image_1"
    else:
        spec = str(aspect_ratio_spec).strip().lower()

    if spec in preset_table:
        w, h = preset_table[spec]
        return w, h, tier, spec

    m = _MATCH_IMAGE_SPEC_RE.fullmatch(spec)
    if m is not None:
        k = int(m.group(1))
        if k < 1 or k > len(references):
            raise FilmsValidationError(
                "INVALID_DIMENSIONS",
                f"aspect_ratio_spec '{spec}' requires at least {k} attached reference image(s) (got {len(references)}).",
                status_code=400,
            )
        ref_k = references[k - 1]
        src_w = ref_k.get("width")
        src_h = ref_k.get("height")
        w, h = compute_match_image_dimensions(src_w, src_h, tier)  # type: ignore[arg-type]
        return w, h, tier, spec

    raise FilmsValidationError(
        "INVALID_DIMENSIONS",
        f"Unsupported aspect_ratio_spec '{aspect_ratio_spec}'. Use one of {sorted(preset_table.keys())} or 'match_image_1'..'match_image_10'.",
        status_code=400,
    )


def validate_media_proxy_path(object_path: str) -> str:
    """
    Gate 1 — Validates a GCS object path for Image Studio media access and reference resolution (FS-050 §3.3.3):
      - Rejects empty strings, traversal (`..`/`.`), backslashes, leading/trailing `/`,
        double slashes, or control characters with HTTP `400` (`INVALID_MEDIA_PATH`).
      - Permits:
          * `image_studio/<non-empty>`
          * `refs/<non-empty>` (including `refs/state_variants/<entity_id>/<state_hash>.png`)
          * strictly 4-segment `channels/<cid>/sets/<filename>`
      - Rejects all other syntactically safe paths (including non-set `channels/<cid>/*` and
        nested `channels/<cid>/sets/nested/x.png`) with HTTP `403` (`FORBIDDEN_MEDIA_PATH`).
    """
    if not isinstance(object_path, str):
        raise FilmsValidationError("INVALID_MEDIA_PATH", "Media object path must be a string.", status_code=400)
    p = object_path.strip()
    if not p:
        raise FilmsValidationError("INVALID_MEDIA_PATH", "Media object path cannot be empty.", status_code=400)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in p):
        raise FilmsValidationError("INVALID_MEDIA_PATH", "Media object path contains control characters.", status_code=400)
    if "\\" in p or p.startswith("/") or p.endswith("/") or "//" in p:
        raise FilmsValidationError("INVALID_MEDIA_PATH", f"Unsafe media object path: '{p}'.", status_code=400)
    segments = p.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        raise FilmsValidationError("INVALID_MEDIA_PATH", f"Path traversal is forbidden: '{p}'.", status_code=400)

    if p.startswith("image_studio/"):
        if len(p) <= len("image_studio/"):
            raise FilmsValidationError("INVALID_MEDIA_PATH", f"Incomplete media object path: '{p}'.", status_code=400)
        return p
    if p.startswith("refs/"):
        if len(p) <= len("refs/"):
            raise FilmsValidationError("INVALID_MEDIA_PATH", f"Incomplete media object path: '{p}'.", status_code=400)
        return p
    if _CHANNEL_SET_PATH_RE.fullmatch(p):
        return p

    raise FilmsError(
        "FORBIDDEN_MEDIA_PATH",
        (
            f"Access to GCS prefix for '{p}' is forbidden. Only 'image_studio/', 'refs/', "
            "and 4-segment 'channels/<channel_id>/sets/<filename>' are permitted."
        ),
        status_code=403,
    )


def derive_reference_source_kind(gcs_object_path: str, explicit_kind: Optional[str] = None) -> str:
    """Gate 2 — Derives and verifies canonical `source_kind` from a validated GCS object path (FS-050 §3.3.3)."""
    valid_path = validate_media_proxy_path(gcs_object_path)
    if valid_path.startswith("refs/") or _CHANNEL_SET_PATH_RE.fullmatch(valid_path):
        derived = "library_ref"
    elif valid_path.startswith(UPLOADS_PREFIX):
        derived = "studio_upload"
    elif valid_path.startswith(JOBS_PREFIX):
        derived = "job_output"
    else:
        raise FilmsValidationError(
            "INVALID_REFERENCE_PATH",
            f"Reference path '{valid_path}' must reside under 'refs/', 'channels/<cid>/sets/', '{UPLOADS_PREFIX}', or '{JOBS_PREFIX}'.",
            status_code=400,
        )

    if explicit_kind is not None and str(explicit_kind).strip():
        norm_explicit = str(explicit_kind).strip().lower()
        if norm_explicit not in VALID_REFERENCE_SOURCE_KINDS:
            raise FilmsValidationError(
                "INVALID_REFERENCE_SOURCE_KIND",
                f"Unsupported reference source_kind '{explicit_kind}'. Expected one of {VALID_REFERENCE_SOURCE_KINDS}.",
                status_code=400,
            )
        if norm_explicit != derived:
            raise FilmsValidationError(
                "INVALID_REFERENCE_SOURCE_KIND",
                f"Reference source_kind '{norm_explicit}' does not match path '{valid_path}' (expected '{derived}').",
                status_code=400,
            )
    return derived


def validate_job_id(job_id: str) -> str:
    text = str(job_id or "").strip()
    if not _SAFE_JOB_ID_RE.fullmatch(text):
        raise FilmsValidationError(
            "INVALID_JOB_ID",
            f"Invalid job_id '{job_id}'. Expected lowercase alphanumeric/underscore/hyphen ID (4-80 chars).",
            status_code=400,
        )
    return text


_JOB_ID_LOCK = threading.Lock()
_LAST_JOB_ID_SEC: int = -1
_LAST_JOB_ID_SUBSEC: int = -1


def generate_job_id(epoch_sec: Optional[float] = None) -> str:
    """
    UTC-prefixed lexicographically sortable job ID (`img_<YYYYMMDD_HHMMSS>_<hex6>`)
    encoding 12-bit monotonic sub-second precision in the top 3 hex chars so rapid
    same-second submissions remain strictly FIFO-ordered.
    """
    global _LAST_JOB_ID_SEC, _LAST_JOB_ID_SUBSEC
    eff_epoch = float(epoch_sec) if epoch_sec is not None else time.time()
    sec_int = int(math.floor(eff_epoch))
    subsec = min(0xFFF, max(0, int((eff_epoch - sec_int) * 4096.0)))
    with _JOB_ID_LOCK:
        if sec_int == _LAST_JOB_ID_SEC and subsec <= _LAST_JOB_ID_SUBSEC:
            subsec = _LAST_JOB_ID_SUBSEC + 1
            if subsec > 0xFFF:
                sec_int += 1
                subsec = 0
        _LAST_JOB_ID_SEC = sec_int
        _LAST_JOB_ID_SUBSEC = subsec
    ts_str = datetime.fromtimestamp(sec_int, tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    rand_hex3 = secrets.token_hex(2)[:3]
    return f"img_{ts_str}_{subsec:03x}{rand_hex3}"


def generate_upload_id() -> str:
    return f"upl_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def _normalize_single_reference_record(item: Mapping[str, Any], slot: int) -> Dict[str, Any]:
    if not isinstance(item, Mapping):
        raise FilmsValidationError(
            "INVALID_REFERENCES",
            f"Reference entry at slot {slot} must be a JSON object.",
            status_code=400,
        )
    raw_path = item.get("gcs_object_path") or item.get("object_path") or ""
    valid_path = validate_media_proxy_path(str(raw_path))
    source_kind = derive_reference_source_kind(valid_path, item.get("source_kind"))
    filename = str(item.get("filename") or Path(valid_path).name).strip() or Path(valid_path).name

    rec: Dict[str, Any] = {
        "slot": int(slot),
        "tag": f"<image{slot}>",
        "source_kind": source_kind,
        "gcs_object_path": valid_path,
        "filename": filename,
    }
    if item.get("width") is not None:
        w = item["width"]
        if isinstance(w, bool) or not isinstance(w, int) or w <= 0:
            raise FilmsValidationError("INVALID_DIMENSIONS", f"Reference slot {slot} has invalid width {w!r}.", status_code=400)
        rec["width"] = int(w)
    if item.get("height") is not None:
        h = item["height"]
        if isinstance(h, bool) or not isinstance(h, int) or h <= 0:
            raise FilmsValidationError("INVALID_DIMENSIONS", f"Reference slot {slot} has invalid height {h!r}.", status_code=400)
        rec["height"] = int(h)
    if "has_alpha" in item:
        rec["has_alpha"] = bool(item["has_alpha"])
    return rec


def validate_weight_precision(precision: Any = DEFAULT_WEIGHT_PRECISION) -> str:
    """
    Validates Image Studio Colab worker weight precision (`'bf16'`, `'int8_convrot'`, or `'auto'`).
    Defaults `None` to `'bf16'`; fails fast with HTTP 400 (`INVALID_WEIGHT_PRECISION`) otherwise.
    """
    if precision is None:
        return DEFAULT_WEIGHT_PRECISION
    if not isinstance(precision, str):
        raise FilmsValidationError(
            "INVALID_WEIGHT_PRECISION",
            f"precision must be a string in {VALID_WEIGHT_PRECISIONS} (got {precision!r}).",
            status_code=400,
        )
    norm = precision.strip().lower()
    if norm not in VALID_WEIGHT_PRECISIONS:
        raise FilmsValidationError(
            "INVALID_WEIGHT_PRECISION",
            f"Unsupported weight precision '{precision}'. Expected one of {VALID_WEIGHT_PRECISIONS}.",
            status_code=400,
        )
    return norm


def normalize_job_record_for_read(doc: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Non-destructively normalizes a `job.json` document on read so historical FS-037
    records seamlessly expose defaults for all additive FS-040 §4.1 fields while
    preserving every stored key intact.
    """
    out: Dict[str, Any] = dict(doc)
    stored_prompt = str(out.get("prompt") or "")
    if "raw_prompt" not in out or out.get("raw_prompt") is None:
        out["raw_prompt"] = stored_prompt
    if "compiled_prompt" not in out:
        out["compiled_prompt"] = None
    if "prompt_mode" not in out or not str(out.get("prompt_mode") or "").strip():
        out["prompt_mode"] = DEFAULT_PROMPT_MODE
    if "compiler_backend" not in out:
        out["compiler_backend"] = None
    if "compiler_ratio_suggestion" not in out:
        out["compiler_ratio_suggestion"] = None
    if "syntax_warnings" not in out or out.get("syntax_warnings") is None:
        out["syntax_warnings"] = []

    raw_kv_dev = out.get("kv_cache_device")
    if raw_kv_dev is None or not str(raw_kv_dev).strip():
        legacy_use_kv = out.get("use_kv_cache", True)
        out["kv_cache_device"] = DEFAULT_KV_CACHE_DEVICE if bool(legacy_use_kv) else "off"
    if "use_kv_cache" not in out or out.get("use_kv_cache") is None:
        out["use_kv_cache"] = str(out["kv_cache_device"]).strip().lower() != "off"

    if "kv_cache_dtype" not in out or not str(out.get("kv_cache_dtype") or "").strip():
        out["kv_cache_dtype"] = DEFAULT_KV_CACHE_DTYPE
    if "sampler_name" not in out or not str(out.get("sampler_name") or "").strip():
        out["sampler_name"] = DEFAULT_SAMPLER_NAME
    if "scheduler" not in out or not str(out.get("scheduler") or "").strip():
        out["scheduler"] = DEFAULT_SCHEDULER
    return out


def _validate_non_reference_fields(payload: Mapping[str, Any], ref_count: int) -> Dict[str, Any]:
    """Validates all scalar §2 / §4.1 fields fail-fast before or after GCS reference verification."""
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Job payload must be a JSON object.", status_code=400)

    raw_model = payload.get("model_id")
    model_id = QWEN_IMAGE_MODEL_ID if raw_model is None or not str(raw_model).strip() else str(raw_model).strip()
    if model_id != QWEN_IMAGE_MODEL_ID:
        raise FilmsValidationError(
            "UNSUPPORTED_MODEL_ID",
            f"Unsupported model_id '{model_id}'. Only '{QWEN_IMAGE_MODEL_ID}' is permitted.",
            status_code=400,
        )

    raw_prompt_mode = payload.get("prompt_mode", None)
    if raw_prompt_mode is None:
        prompt_mode = DEFAULT_PROMPT_MODE
    elif not isinstance(raw_prompt_mode, str) or raw_prompt_mode.strip().lower() not in VALID_PROMPT_MODES:
        raise FilmsValidationError(
            "INVALID_PROMPT_MODE",
            f"prompt_mode must be one of {VALID_PROMPT_MODES} (got {raw_prompt_mode!r}).",
            status_code=400,
        )
    else:
        prompt_mode = raw_prompt_mode.strip().lower()

    cand_prompt = payload.get("prompt", None)
    cand_raw_prompt = payload.get("raw_prompt", None)
    cand_compiled = payload.get("compiled_prompt", None)

    if cand_prompt is not None and not isinstance(cand_prompt, str):
        raise FilmsValidationError("EMPTY_PROMPT", "Prompt must be a non-empty string.", status_code=400)
    if cand_raw_prompt is not None and not isinstance(cand_raw_prompt, str):
        raise FilmsValidationError("EMPTY_PROMPT", "raw_prompt must be a non-empty string.", status_code=400)

    stripped_prompt = cand_prompt.strip() if isinstance(cand_prompt, str) else ""
    stripped_raw = cand_raw_prompt.strip() if isinstance(cand_raw_prompt, str) else ""

    if prompt_mode == "raw":
        if cand_compiled is not None and not isinstance(cand_compiled, str):
            raise FilmsValidationError(
                "INVALID_COMPILED_PROMPT",
                "compiled_prompt must be null or a string.",
                status_code=400,
            )
        if not stripped_prompt and not stripped_raw:
            raise FilmsValidationError("EMPTY_PROMPT", "Prompt must be a non-empty string.", status_code=400)
        raw_prompt = stripped_raw if stripped_raw else stripped_prompt
        prompt = stripped_prompt if stripped_prompt else raw_prompt
        compiled_prompt: Optional[str] = None
    else:
        if cand_compiled is None:
            raise FilmsValidationError(
                "MISSING_COMPILED_PROMPT",
                "compiled_prompt is required when prompt_mode is 'compiled'.",
                status_code=400,
            )
        if not isinstance(cand_compiled, str):
            raise FilmsValidationError(
                "INVALID_COMPILED_PROMPT",
                "compiled_prompt must be a non-empty string.",
                status_code=400,
            )
        stripped_compiled = cand_compiled.strip()
        if not stripped_compiled:
            raise FilmsValidationError(
                "MISSING_COMPILED_PROMPT",
                "compiled_prompt must be a non-empty string when prompt_mode is 'compiled'.",
                status_code=400,
            )
        compiled_prompt = stripped_compiled
        prompt = compiled_prompt
        raw_prompt = stripped_raw if stripped_raw else (stripped_prompt if stripped_prompt else compiled_prompt)

    raw_transparent = payload.get("transparent_background", False)
    if not isinstance(raw_transparent, bool):
        raise FilmsValidationError(
            "INVALID_TRANSPARENT_BACKGROUND",
            "transparent_background must be a boolean.",
            status_code=400,
        )
    effective_prompt = format_rgba_effective_prompt(prompt, raw_transparent)

    raw_compiler_backend = payload.get("compiler_backend", None)
    if raw_compiler_backend is None or (isinstance(raw_compiler_backend, str) and not raw_compiler_backend.strip()):
        compiler_backend: Optional[str] = None
    elif not isinstance(raw_compiler_backend, str):
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"compiler_backend must be null or a valid LLM provider string (got {raw_compiler_backend!r}).",
            status_code=400,
        )
    else:
        cand_backend = raw_compiler_backend.strip().lower()
        from platodoom.llm_providers import LLMProviderError, normalize_provider_spec

        try:
            normalize_provider_spec(cand_backend)
        except LLMProviderError as exc:
            raise FilmsValidationError(
                "INVALID_COMPILER_BACKEND",
                f"Unsupported compiler_backend {raw_compiler_backend!r}: {exc.message}",
                status_code=400,
            ) from exc
        compiler_backend = cand_backend

    raw_ratio_sugg = payload.get("compiler_ratio_suggestion", None)
    if raw_ratio_sugg is None:
        compiler_ratio_suggestion: Optional[Dict[str, str]] = None
    elif not isinstance(raw_ratio_sugg, Mapping):
        raise FilmsValidationError(
            "INVALID_COMPILER_RATIO_SUGGESTION",
            "compiler_ratio_suggestion must be null or an object with string 'wh_ratio' and 'ratio_follow' fields.",
            status_code=400,
        )
    else:
        wh_r = raw_ratio_sugg.get("wh_ratio", "")
        rf_r = raw_ratio_sugg.get("ratio_follow", "")
        if wh_r is None:
            wh_r = ""
        if rf_r is None:
            rf_r = ""
        if not isinstance(wh_r, str) or not isinstance(rf_r, str):
            raise FilmsValidationError(
                "INVALID_COMPILER_RATIO_SUGGESTION",
                "compiler_ratio_suggestion 'wh_ratio' and 'ratio_follow' must be strings.",
                status_code=400,
            )
        compiler_ratio_suggestion = {"wh_ratio": wh_r.strip(), "ratio_follow": rf_r.strip()}

    raw_warnings = payload.get("syntax_warnings", None)
    if raw_warnings is None:
        syntax_warnings: List[Dict[str, str]] = []
    elif not isinstance(raw_warnings, (list, tuple)):
        raise FilmsValidationError(
            "INVALID_SYNTAX_WARNINGS",
            "syntax_warnings must be a list of {code, severity, message} objects.",
            status_code=400,
        )
    else:
        syntax_warnings = []
        for idx, item in enumerate(raw_warnings):
            if not isinstance(item, Mapping):
                raise FilmsValidationError(
                    "INVALID_SYNTAX_WARNINGS",
                    f"syntax_warnings[{idx}] must be an object with non-empty 'code', 'severity', and 'message' strings.",
                    status_code=400,
                )
            w_code = item.get("code")
            w_sev = item.get("severity")
            w_msg = item.get("message")
            if (
                not isinstance(w_code, str)
                or not w_code.strip()
                or not isinstance(w_sev, str)
                or not w_sev.strip()
                or not isinstance(w_msg, str)
                or not w_msg.strip()
            ):
                raise FilmsValidationError(
                    "INVALID_SYNTAX_WARNINGS",
                    f"syntax_warnings[{idx}] must include non-empty string 'code', 'severity', and 'message' fields.",
                    status_code=400,
                )
            syntax_warnings.append(
                {
                    "code": w_code.strip(),
                    "severity": w_sev.strip(),
                    "message": w_msg.strip(),
                }
            )

    raw_cond_res = payload.get("condition_resolution", DEFAULT_CONDITION_RESOLUTION)
    if raw_cond_res is None:
        raw_cond_res = DEFAULT_CONDITION_RESOLUTION
    if isinstance(raw_cond_res, bool) or not isinstance(raw_cond_res, int) or raw_cond_res not in VALID_CONDITION_RESOLUTIONS:
        raise FilmsValidationError(
            "INVALID_CONDITION_RESOLUTION",
            f"condition_resolution must be one of {VALID_CONDITION_RESOLUTIONS} (got {raw_cond_res!r}).",
            status_code=400,
        )
    condition_resolution = int(raw_cond_res)

    raw_steps = payload.get("num_inference_steps", DEFAULT_INFERENCE_STEPS)
    if raw_steps is None:
        raw_steps = DEFAULT_INFERENCE_STEPS
    if (
        isinstance(raw_steps, bool)
        or not isinstance(raw_steps, int)
        or raw_steps < MIN_INFERENCE_STEPS
        or raw_steps > MAX_INFERENCE_STEPS
    ):
        raise FilmsValidationError(
            "INVALID_STEPS",
            f"num_inference_steps must be an integer in [{MIN_INFERENCE_STEPS}, {MAX_INFERENCE_STEPS}] (got {raw_steps!r}).",
            status_code=400,
        )
    num_inference_steps = int(raw_steps)

    raw_cfg = payload.get("true_cfg_scale", DEFAULT_TRUE_CFG_SCALE)
    if raw_cfg is None:
        raw_cfg = DEFAULT_TRUE_CFG_SCALE
    if isinstance(raw_cfg, bool) or not isinstance(raw_cfg, (int, float)):
        raise FilmsValidationError(
            "INVALID_CFG_CONFIGURATION",
            f"true_cfg_scale must be a number in [{MIN_TRUE_CFG_SCALE}, {MAX_TRUE_CFG_SCALE}] (got {raw_cfg!r}).",
            status_code=400,
        )
    true_cfg_scale = float(raw_cfg)
    if not math.isfinite(true_cfg_scale) or true_cfg_scale < MIN_TRUE_CFG_SCALE or true_cfg_scale > MAX_TRUE_CFG_SCALE:
        raise FilmsValidationError(
            "INVALID_CFG_CONFIGURATION",
            f"true_cfg_scale must be within [{MIN_TRUE_CFG_SCALE}, {MAX_TRUE_CFG_SCALE}] (got {raw_cfg!r}).",
            status_code=400,
        )

    raw_neg = payload.get("negative_prompt", None)
    if raw_neg is None:
        negative_prompt: Optional[str] = None
    elif isinstance(raw_neg, str):
        stripped_neg = raw_neg.strip()
        negative_prompt = stripped_neg if stripped_neg else None
    else:
        raise FilmsValidationError(
            "INVALID_CFG_CONFIGURATION",
            "negative_prompt must be a string or null.",
            status_code=400,
        )

    cfg_enabled = true_cfg_scale > MIN_TRUE_CFG_SCALE
    has_neg = negative_prompt is not None
    if cfg_enabled != has_neg:
        raise FilmsValidationError(
            "INVALID_CFG_CONFIGURATION",
            "Qwen/Qwen-Image-2.1 requires BOTH true_cfg_scale > 1.0 AND a non-empty negative_prompt to activate CFG "
            "(or true_cfg_scale = 1.0 with negative_prompt = null to keep CFG OFF).",
            status_code=400,
        )

    raw_num_images = payload.get("num_images_per_prompt", DEFAULT_NUM_IMAGES)
    if raw_num_images is None:
        raw_num_images = DEFAULT_NUM_IMAGES
    if (
        isinstance(raw_num_images, bool)
        or not isinstance(raw_num_images, int)
        or raw_num_images < MIN_NUM_IMAGES
        or raw_num_images > MAX_NUM_IMAGES
    ):
        raise FilmsValidationError(
            "INVALID_NUM_IMAGES",
            f"num_images_per_prompt must be an integer in [{MIN_NUM_IMAGES}, {MAX_NUM_IMAGES}] (got {raw_num_images!r}).",
            status_code=400,
        )
    num_images_per_prompt = int(raw_num_images)

    raw_seed = payload.get("seed", None)
    if raw_seed is None or (isinstance(raw_seed, str) and raw_seed.strip().lower() in ("", "random")):
        seed = secrets.randbelow(MAX_SEED_VALUE + 1)
    elif isinstance(raw_seed, bool) or not isinstance(raw_seed, int) or raw_seed < 0 or raw_seed > MAX_SEED_VALUE:
        raise FilmsValidationError(
            "INVALID_SEED",
            f"seed must be null/'random' or an integer in [0, {MAX_SEED_VALUE}] (got {raw_seed!r}).",
            status_code=400,
        )
    else:
        seed = int(raw_seed)

    raw_use_kv = payload.get("use_kv_cache", None)
    if raw_use_kv is not None and not isinstance(raw_use_kv, bool):
        raise FilmsValidationError(
            "INVALID_KV_CACHE_SETTING",
            f"use_kv_cache must be a boolean when provided (got {raw_use_kv!r}).",
            status_code=400,
        )

    raw_kv_device = payload.get("kv_cache_device", None)
    if raw_kv_device is not None:
        if not isinstance(raw_kv_device, str) or raw_kv_device.strip().lower() not in VALID_KV_CACHE_DEVICES:
            raise FilmsValidationError(
                "INVALID_KV_CACHE_DEVICE",
                f"kv_cache_device must be one of {VALID_KV_CACHE_DEVICES} (got {raw_kv_device!r}).",
                status_code=400,
            )
        kv_cache_device = raw_kv_device.strip().lower()
        if (raw_use_kv is False and kv_cache_device != "off") or (raw_use_kv is True and kv_cache_device == "off"):
            raise FilmsValidationError(
                "INVALID_KV_CACHE_SETTING",
                f"Contradictory KV cache settings: use_kv_cache={raw_use_kv!r} conflicts with kv_cache_device={kv_cache_device!r}.",
                status_code=400,
            )
    else:
        kv_cache_device = "off" if raw_use_kv is False else DEFAULT_KV_CACHE_DEVICE
    use_kv_cache = kv_cache_device != "off"

    raw_kv_dtype = payload.get("kv_cache_dtype", None)
    if raw_kv_dtype is None:
        kv_cache_dtype = DEFAULT_KV_CACHE_DTYPE
    elif not isinstance(raw_kv_dtype, str) or raw_kv_dtype.strip().lower() not in VALID_KV_CACHE_DTYPES:
        raise FilmsValidationError(
            "INVALID_KV_CACHE_DTYPE",
            f"kv_cache_dtype must be one of {VALID_KV_CACHE_DTYPES} (got {raw_kv_dtype!r}).",
            status_code=400,
        )
    else:
        kv_cache_dtype = raw_kv_dtype.strip().lower()

    raw_sampler = payload.get("sampler_name", None)
    if raw_sampler is None:
        sampler_name = DEFAULT_SAMPLER_NAME
    elif not isinstance(raw_sampler, str) or raw_sampler.strip().lower() not in VALID_SAMPLER_NAMES:
        raise FilmsValidationError(
            "INVALID_SAMPLER_NAME",
            f"sampler_name must be one of {VALID_SAMPLER_NAMES} (got {raw_sampler!r}).",
            status_code=400,
        )
    else:
        sampler_name = raw_sampler.strip().lower()

    raw_scheduler = payload.get("scheduler", None)
    if raw_scheduler is None:
        scheduler = DEFAULT_SCHEDULER
    elif not isinstance(raw_scheduler, str) or raw_scheduler.strip().lower() not in VALID_SCHEDULERS:
        raise FilmsValidationError(
            "INVALID_SCHEDULER",
            f"scheduler must be one of {VALID_SCHEDULERS} (got {raw_scheduler!r}).",
            status_code=400,
        )
    else:
        scheduler = raw_scheduler.strip().lower()

    return {
        "model_id": model_id,
        "prompt": prompt,
        "raw_prompt": raw_prompt,
        "compiled_prompt": compiled_prompt,
        "effective_prompt": effective_prompt,
        "prompt_mode": prompt_mode,
        "compiler_backend": compiler_backend,
        "compiler_ratio_suggestion": compiler_ratio_suggestion,
        "syntax_warnings": syntax_warnings,
        "transparent_background": raw_transparent,
        "condition_resolution": condition_resolution,
        "num_inference_steps": num_inference_steps,
        "true_cfg_scale": true_cfg_scale,
        "negative_prompt": negative_prompt,
        "num_images_per_prompt": num_images_per_prompt,
        "seed": seed,
        "kv_cache_device": kv_cache_device,
        "kv_cache_dtype": kv_cache_dtype,
        "use_kv_cache": use_kv_cache,
        "sampler_name": sampler_name,
        "scheduler": scheduler,
    }


def validate_job_request(
    payload: Mapping[str, Any],
    *,
    resolved_references: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Pure, side-effect-free validator enforcing ALL §2 `Qwen/Qwen-Image-2.1` contracts
    fail-fast and returning a normalized parameter dict ready for `job.json`.
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Job payload must be a JSON object.", status_code=400)

    if resolved_references is not None:
        raw_refs: Sequence[Any] = list(resolved_references)
    else:
        cand_refs = payload.get("references")
        if cand_refs is None:
            raw_refs = []
        elif isinstance(cand_refs, (list, tuple)):
            raw_refs = list(cand_refs)
        else:
            raise FilmsValidationError("INVALID_REFERENCES", "references must be a list of 0..10 items.", status_code=400)

    if len(raw_refs) > MAX_REFERENCE_IMAGES:
        raise FilmsValidationError(
            "TOO_MANY_REFERENCE_IMAGES",
            f"Qwen/Qwen-Image-2.1 supports at most {MAX_REFERENCE_IMAGES} reference images (got {len(raw_refs)}).",
            status_code=400,
        )

    normalized_refs = [_normalize_single_reference_record(item, idx + 1) for idx, item in enumerate(raw_refs)]
    ref_count = len(normalized_refs)

    scalars = _validate_non_reference_fields(payload, ref_count)

    width, height, resolution_tier, aspect_ratio_spec = resolve_and_validate_dimensions(
        width=payload.get("width"),
        height=payload.get("height"),
        aspect_ratio_spec=payload.get("aspect_ratio_spec"),
        resolution_tier=payload.get("resolution_tier", "2k"),
        references=normalized_refs,
    )

    if ref_count == 0:
        mode = "t2i"
    elif ref_count == 1:
        mode = "single_edit"
    else:
        mode = "multi_ref"

    return {
        "model_id": scalars["model_id"],
        "mode": mode,
        "prompt": scalars["prompt"],
        "raw_prompt": scalars["raw_prompt"],
        "compiled_prompt": scalars["compiled_prompt"],
        "effective_prompt": scalars["effective_prompt"],
        "prompt_mode": scalars["prompt_mode"],
        "compiler_backend": scalars["compiler_backend"],
        "compiler_ratio_suggestion": scalars["compiler_ratio_suggestion"],
        "syntax_warnings": scalars["syntax_warnings"],
        "negative_prompt": scalars["negative_prompt"],
        "transparent_background": scalars["transparent_background"],
        "references": normalized_refs,
        "width": width,
        "height": height,
        "resolution_tier": resolution_tier,
        "aspect_ratio_spec": aspect_ratio_spec,
        "condition_resolution": scalars["condition_resolution"],
        "num_inference_steps": scalars["num_inference_steps"],
        "true_cfg_scale": scalars["true_cfg_scale"],
        "num_images_per_prompt": scalars["num_images_per_prompt"],
        "seed": scalars["seed"],
        "kv_cache_device": scalars["kv_cache_device"],
        "kv_cache_dtype": scalars["kv_cache_dtype"],
        "use_kv_cache": scalars["use_kv_cache"],
        "sampler_name": scalars["sampler_name"],
        "scheduler": scalars["scheduler"],
    }


# ---------------------------------------------------------------------------
# `{GCS Single Source of Truth}` Image Studio Orchestrator (`image_studio/`)
# ---------------------------------------------------------------------------
class ImageStudioGCSStore:
    """
    No-tunnel `{GCS Single Source of Truth}` orchestrator for Image Studio sessions,
    uploads, FIFO jobs, live cancellation, stale-worker recovery, media proxy reads,
    and server-side Reference Library promotion.
    """

    def __init__(
        self,
        gcs: Optional[FilmsGCSStore] = None,
        *,
        config: Optional[Mapping[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        now_fn: Optional[Callable[[], float]] = None,
    ) -> None:
        self._injected_gcs = gcs
        self._config = dict(config) if isinstance(config, Mapping) else None
        self._env = dict(env) if env is not None else None
        self._now_fn: Callable[[], float] = now_fn if callable(now_fn) else time.time

    def _eff_env(self) -> Dict[str, str]:
        return dict(self._env) if self._env is not None else dict(os.environ)

    def _gcs(self) -> FilmsGCSStore:
        if self._injected_gcs is not None:
            return self._injected_gcs
        self._injected_gcs = FilmsGCSStore(env=self._env)
        return self._injected_gcs

    def _reconcile_lost_worker_jobs(
        self,
        dead_session_id: str,
        active_job_id: Optional[str] = None,
    ) -> List[str]:
        """
        Inspects `active_job_id` + all `image_studio/inbox/*.json` pointers (`O(waiting + running)`)
        and transitions any `running` job still claimed by `dead_session_id` to `failed`
        (`code="WORKER_LOST"`) via OCC CAS, deleting its stale inbox pointer afterwards.
        """
        sid = str(dead_session_id or "").strip()
        if not sid:
            return []

        gcs = self._gcs()
        candidate_ids: List[str] = []
        seen: set[str] = set()

        def _add_candidate(raw_jid: Any) -> None:
            jid = str(raw_jid or "").strip()
            if jid and _SAFE_JOB_ID_RE.fullmatch(jid) and jid not in seen:
                seen.add(jid)
                candidate_ids.append(jid)

        if active_job_id:
            _add_candidate(active_job_id)

        listed_inbox = gcs.list_objects(INBOX_PREFIX, max_results=1000)
        for item in listed_inbox.get("items") or []:
            obj_path = str(item.get("object_path") or item.get("name") or "")
            if obj_path.startswith(INBOX_PREFIX) and obj_path.endswith(".json"):
                stem = obj_path[len(INBOX_PREFIX) : -len(".json")]
                _add_candidate(stem)

        reconciled: List[str] = []
        now_iso = _utc_now_iso(self._now_fn())

        class _NoChange(Exception):
            pass

        for jid in candidate_ids:
            job_path = f"{JOBS_PREFIX}{jid}/job.json"
            inbox_path = f"{INBOX_PREFIX}{jid}.json"

            def _reconcile_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
                if not isinstance(curr, dict):
                    raise _NoChange()
                if curr.get("status") == "running" and str(curr.get("claimed_by_session_id") or "") == sid:
                    curr["status"] = "failed"
                    curr["error"] = {
                        "code": "WORKER_LOST",
                        "message": (
                            f"Colab session '{sid}' stopped reporting heartbeats (>{int(SESSION_STALE_AFTER_SEC)}s) "
                            "while running this job. Boot a new session and retry."
                        ),
                    }
                    curr["finished_at"] = now_iso
                    curr["updated_at"] = now_iso
                    return curr
                raise _NoChange()

            try:
                gcs.cas_update_json(job_path, _reconcile_mut)
            except _NoChange:
                continue
            except (FilmsError, GCSStorageError):
                continue

            reconciled.append(jid)
            try:
                gcs.delete_object(inbox_path, ignore_missing=True)
            except GCSStorageError:
                pass

        return reconciled

    def get_session_status(self, *, reconcile_stale_jobs: bool = True) -> Dict[str, Any]:
        """
        Reads `image_studio/session/active.json`, computes `45s` heartbeat staleness,
        reconciles stuck `WORKER_LOST` running jobs when stale, counts waiting inbox items,
        and merges isolated `films_image_studio` Auto-Run + Drive auth readiness.
        """
        from platodoom.films_colab import (
            get_image_studio_colab_autorun_status,
            inspect_colab_drive_auth_status,
        )

        eff_env = self._eff_env()
        autorun = get_image_studio_colab_autorun_status()
        drive_auth = inspect_colab_drive_auth_status(config=self._config, env=eff_env)

        gcs = self._gcs()
        if not gcs.configured:
            return {
                "ok": True,
                "configured": False,
                "bucket": None,
                "state": "offline",
                "raw_state": "offline",
                "effective_state": "offline",
                "is_live": False,
                "is_stale": False,
                "age_sec": None,
                "stale_after_sec": SESSION_STALE_AFTER_SEC,
                "session": None,
                "inbox_count": 0,
                "reconciled_job_ids": [],
                "autorun": autorun,
                "drive_auth": drive_auth,
            }

        bucket = gcs.require_bucket()
        active_doc, _gen = gcs.get_json(SESSION_ACTIVE_PATH, default=None)
        now_epoch = float(self._now_fn())

        raw_state = "offline"
        effective_state = "offline"
        is_live = False
        is_stale = False
        age_sec: Optional[float] = None
        reconciled_job_ids: List[str] = []

        if isinstance(active_doc, dict) and active_doc:
            raw_state = str(active_doc.get("state") or "offline").strip().lower()
            updated_epoch = _parse_utc_iso_epoch(active_doc.get("updated_at")) or _parse_utc_iso_epoch(
                active_doc.get("started_at")
            )
            if updated_epoch is not None:
                age_sec = round(max(0.0, now_epoch - updated_epoch), 3)

            if raw_state in LIVE_SESSION_STATES:
                if age_sec is None or age_sec > SESSION_STALE_AFTER_SEC:
                    is_stale = True
                    is_live = False
                    effective_state = "stale"
                    if reconcile_stale_jobs:
                        stale_sid = str(active_doc.get("session_id") or "").strip()
                        active_jid = active_doc.get("active_job_id")
                        reconciled_job_ids = self._reconcile_lost_worker_jobs(stale_sid, active_job_id=active_jid)
                else:
                    is_live = True
                    is_stale = False
                    effective_state = raw_state
            else:
                is_live = False
                is_stale = False
                effective_state = raw_state if raw_state in TERMINAL_SESSION_STATES else "offline"

        inbox_listing = gcs.list_objects(INBOX_PREFIX, max_results=1000)
        inbox_count = len(inbox_listing.get("items") or [])

        return {
            "ok": True,
            "configured": True,
            "bucket": bucket,
            "state": effective_state,
            "raw_state": raw_state,
            "effective_state": effective_state,
            "is_live": is_live,
            "is_stale": is_stale,
            "age_sec": age_sec,
            "stale_after_sec": SESSION_STALE_AFTER_SEC,
            "session": active_doc if isinstance(active_doc, dict) else None,
            "inbox_count": inbox_count,
            "reconciled_job_ids": reconciled_job_ids,
            "autorun": autorun,
            "drive_auth": drive_auth,
        }

    def boot_session(
        self,
        *,
        mode: str = "open_tab",
        idle_timeout_min: int = 30,
        session_soft_limit_sec: int = 28800,
        precision: Any = DEFAULT_WEIGHT_PRECISION,
        headless: bool = False,
        repo_dir: Optional[Path | str] = None,
        worker_fn: Optional[Callable[..., Any]] = None,
        drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Stages and launches `Qwen_Image_2_1_Studio.ipynb` via isolated `films_colab` helpers."""
        eff_precision = validate_weight_precision(precision)
        from platodoom.films_colab import launch_image_studio_on_colab

        return launch_image_studio_on_colab(
            self._gcs(),
            mode=mode,
            idle_timeout_min=idle_timeout_min,
            session_soft_limit_sec=session_soft_limit_sec,
            precision=eff_precision,
            headless=headless,
            config=self._config,
            repo_dir=repo_dir,
            env=self._env,
            worker_fn=worker_fn,
            drive_sync_fn=drive_sync_fn,
        )

    def request_shutdown(
        self,
        *,
        session_id: Optional[str] = None,
        stop_autorun: bool = False,
    ) -> Dict[str, Any]:
        """
        Writes an atomic remote shutdown command to `image_studio/session/control.json`.
        By default (`stop_autorun=False`) leaves the local Selenium Auto-Run monitor alive
        so it can capture the worker's `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` and cleanly
        finish after `runtime.unassign()`; pass `stop_autorun=True` to force-close the browser.
        """
        gcs = self._gcs()
        gcs.require_bucket()

        target_sid = str(session_id or "").strip()
        if not target_sid:
            active_doc, _ = gcs.get_json(SESSION_ACTIVE_PATH, default=None)
            if isinstance(active_doc, dict) and str(active_doc.get("session_id") or "").strip():
                target_sid = str(active_doc["session_id"]).strip()
            else:
                target_sid = "*"

        now_iso = _utc_now_iso(self._now_fn())
        control_payload = {
            "session_id": target_sid,
            "action": "shutdown",
            "requested_at": now_iso,
        }
        gcs.put_json(
            SESSION_CONTROL_PATH,
            control_payload,
            cache_control="no-cache, max-age=0",
        )

        autorun_stopped = False
        if stop_autorun:
            from platodoom.films_colab import (
                get_image_studio_colab_autorun_status,
                stop_image_studio_colab_autorun,
            )

            cur_ar = get_image_studio_colab_autorun_status()
            if cur_ar.get("active"):
                stop_image_studio_colab_autorun(wait_sec=0.0)
                autorun_stopped = True

        return {
            "ok": True,
            "session_id": target_sid,
            "action": "shutdown",
            "control_path": SESSION_CONTROL_PATH,
            "requested_at": now_iso,
            "autorun_stopped": autorun_stopped,
        }

    def upload_reference_image(self, data: bytes, filename: str) -> Dict[str, Any]:
        """
        Validates PNG/JPEG/WebP bytes (`<= 25 MiB`), preserves native alpha channel
        losslessly without re-encoding, and uploads to `image_studio/uploads/<upload_id>/<filename>`.
        """
        info = inspect_studio_image_payload(data, filename, max_bytes=MAX_UPLOAD_FILE_BYTES)
        gcs = self._gcs()
        gcs.require_bucket()

        upload_id = generate_upload_id()
        object_path = f"{UPLOADS_PREFIX}{upload_id}/{info['filename']}"
        meta = gcs.put_bytes(
            object_path,
            bytes(data),
            content_type=info["mime_type"],
            custom_metadata={
                "platodoom_width": str(info["width"]),
                "platodoom_height": str(info["height"]),
                "platodoom_has_alpha": "true" if info["has_alpha"] else "false",
                "platodoom_format": str(info["format"]),
            },
            conflict_policy="replace",
        )

        return {
            "ok": True,
            "upload_id": upload_id,
            "source_kind": "studio_upload",
            "gcs_object_path": object_path,
            "gcs_uri": meta.get("gcs_uri") or f"gs://{gcs.require_bucket()}/{object_path}",
            "filename": info["filename"],
            "format": info["format"],
            "mime_type": info["mime_type"],
            "size_bytes": info["size_bytes"],
            "width": info["width"],
            "height": info["height"],
            "has_alpha": info["has_alpha"],
        }

    def _resolve_and_verify_references(
        self,
        raw_references: Sequence[Mapping[str, Any]],
        *,
        need_dimensions: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Verifies all `0..10` referenced GCS objects exist under `refs/` or `image_studio/`
        and populates exact `(width, height, has_alpha)` from custom metadata or inspected bytes.
        """
        if len(raw_references) > MAX_REFERENCE_IMAGES:
            raise FilmsValidationError(
                "TOO_MANY_REFERENCE_IMAGES",
                f"Qwen/Qwen-Image-2.1 supports at most {MAX_REFERENCE_IMAGES} reference images (got {len(raw_references)}).",
                status_code=400,
            )

        gcs = self._gcs()
        gcs.require_bucket()
        resolved: List[Dict[str, Any]] = []

        for idx, raw_item in enumerate(raw_references):
            slot = idx + 1
            if not isinstance(raw_item, Mapping):
                raise FilmsValidationError(
                    "INVALID_REFERENCES",
                    f"Reference entry at slot {slot} must be an object.",
                    status_code=400,
                )
            raw_path = raw_item.get("gcs_object_path") or raw_item.get("object_path") or ""
            valid_path = validate_media_proxy_path(str(raw_path))
            source_kind = derive_reference_source_kind(valid_path, raw_item.get("source_kind"))

            head = gcs.head_object(valid_path)
            if head is None:
                raise FilmsValidationError(
                    "REFERENCE_NOT_FOUND",
                    f"Referenced GCS object '{valid_path}' (slot {slot}) does not exist.",
                    status_code=400,
                )

            custom_meta = head.get("metadata") if isinstance(head.get("metadata"), Mapping) else {}
            width: Optional[int] = None
            height: Optional[int] = None
            has_alpha: Optional[bool] = None

            # 1. Prefer authoritative GCS custom metadata
            meta_w = custom_meta.get("platodoom_width")
            meta_h = custom_meta.get("platodoom_height")
            meta_alpha = custom_meta.get("platodoom_has_alpha")
            if meta_w is not None and meta_h is not None:
                try:
                    w_i, h_i = int(str(meta_w)), int(str(meta_h))
                    if w_i > 0 and h_i > 0:
                        width, height = w_i, h_i
                except ValueError:
                    pass
            if meta_alpha is not None:
                has_alpha = str(meta_alpha).strip().lower() in ("true", "1", "yes")

            # 2. Fallback to caller-provided positive ints + bool when present
            if width is None or height is None:
                cw, ch = raw_item.get("width"), raw_item.get("height")
                if (
                    isinstance(cw, int)
                    and not isinstance(cw, bool)
                    and cw > 0
                    and isinstance(ch, int)
                    and not isinstance(ch, bool)
                    and ch > 0
                ):
                    width, height = cw, ch
            if has_alpha is None and isinstance(raw_item.get("has_alpha"), bool):
                has_alpha = bool(raw_item["has_alpha"])

            # 3. Inspect raw GCS bytes (up to 25 MiB) when metadata is absent (e.g. legacy refs/)
            if (need_dimensions and (width is None or height is None)) or has_alpha is None:
                raw_bytes, _ = gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)
                inspected = inspect_studio_image_payload(
                    raw_bytes,
                    Path(valid_path).name,
                    max_bytes=MAX_UPLOAD_FILE_BYTES,
                )
                width = int(inspected["width"])
                height = int(inspected["height"])
                has_alpha = bool(inspected["has_alpha"])

            filename = str(raw_item.get("filename") or Path(valid_path).name).strip() or Path(valid_path).name
            resolved.append(
                {
                    "slot": slot,
                    "tag": f"<image{slot}>",
                    "source_kind": source_kind,
                    "gcs_object_path": valid_path,
                    "filename": filename,
                    "width": int(width or 0),
                    "height": int(height or 0),
                    "has_alpha": bool(has_alpha),
                }
            )

        return resolved

    def create_job(self, payload: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Validates all §2 contracts fail-fast (before any GCS I/O), verifies every
        attached reference exists in GCS, and writes `image_studio/jobs/<job_id>/job.json`
        FIRST followed by `image_studio/inbox/<job_id>.json` SECOND.
        """
        if not isinstance(payload, Mapping):
            raise FilmsValidationError("INVALID_PAYLOAD", "Job payload must be a JSON object.", status_code=400)

        cand_refs = payload.get("references")
        if cand_refs is None:
            raw_refs: List[Any] = []
        elif isinstance(cand_refs, (list, tuple)):
            raw_refs = list(cand_refs)
        else:
            raise FilmsValidationError("INVALID_REFERENCES", "references must be a list of 0..10 items.", status_code=400)

        if len(raw_refs) > MAX_REFERENCE_IMAGES:
            raise FilmsValidationError(
                "TOO_MANY_REFERENCE_IMAGES",
                f"Qwen/Qwen-Image-2.1 supports at most {MAX_REFERENCE_IMAGES} reference images (got {len(raw_refs)}).",
                status_code=400,
            )

        # Fast pre-validation before any GCS network RTTs
        _validate_non_reference_fields(payload, len(raw_refs))
        if payload.get("width") is not None or payload.get("height") is not None:
            if payload.get("width") is None or payload.get("height") is None:
                raise FilmsValidationError(
                    "INVALID_DIMENSIONS",
                    "Both width and height must be provided when supplying explicit dimensions.",
                    status_code=400,
                )
            validate_explicit_dimensions(payload.get("width"), payload.get("height"))
        for idx, item in enumerate(raw_refs):
            _normalize_single_reference_record(item, idx + 1)

        gcs = self._gcs()
        gcs.require_bucket()

        resolved_refs = self._resolve_and_verify_references(raw_refs, need_dimensions=True)
        validated = validate_job_request(payload, resolved_references=resolved_refs)

        now_epoch = float(self._now_fn())
        job_id = generate_job_id(now_epoch)
        now_iso = _utc_now_iso(now_epoch)
        job_object_path = f"{JOBS_PREFIX}{job_id}/job.json"
        inbox_object_path = f"{INBOX_PREFIX}{job_id}.json"

        job_doc: Dict[str, Any] = {
            "schema_version": IMAGE_STUDIO_SCHEMA_VERSION,
            "job_id": job_id,
            "status": "queued",
            "cancel_requested": False,
            "model_id": validated["model_id"],
            "mode": validated["mode"],
            "prompt": validated["prompt"],
            "raw_prompt": validated["raw_prompt"],
            "compiled_prompt": validated["compiled_prompt"],
            "effective_prompt": validated["effective_prompt"],
            "prompt_mode": validated["prompt_mode"],
            "compiler_backend": validated["compiler_backend"],
            "compiler_ratio_suggestion": validated["compiler_ratio_suggestion"],
            "syntax_warnings": validated["syntax_warnings"],
            "negative_prompt": validated["negative_prompt"],
            "transparent_background": validated["transparent_background"],
            "references": validated["references"],
            "width": validated["width"],
            "height": validated["height"],
            "resolution_tier": validated["resolution_tier"],
            "aspect_ratio_spec": validated["aspect_ratio_spec"],
            "condition_resolution": validated["condition_resolution"],
            "num_inference_steps": validated["num_inference_steps"],
            "true_cfg_scale": validated["true_cfg_scale"],
            "num_images_per_prompt": validated["num_images_per_prompt"],
            "seed": validated["seed"],
            "kv_cache_device": validated["kv_cache_device"],
            "kv_cache_dtype": validated["kv_cache_dtype"],
            "use_kv_cache": validated["use_kv_cache"],
            "sampler_name": validated["sampler_name"],
            "scheduler": validated["scheduler"],
            "claimed_by_session_id": None,
            "progress": {
                "step_current": 0,
                "step_total": validated["num_inference_steps"],
                "image_index": 0,
                "image_total": validated["num_images_per_prompt"],
                "elapsed_sec": 0.0,
                "message": "Queued — waiting for live Colab Qwen-Image-2.1 worker.",
            },
            "outputs": [],
            "timings": {},
            "error": None,
            "created_at": now_iso,
            "started_at": None,
            "updated_at": now_iso,
            "finished_at": None,
        }

        # Topological write order: job.json FIRST, inbox pointer SECOND
        gcs.put_json(
            job_object_path,
            job_doc,
            if_generation_match=0,
            cache_control="no-cache, max-age=0",
        )
        gcs.put_json(
            inbox_object_path,
            {
                "job_id": job_id,
                "job_object_path": job_object_path,
                "created_at": now_iso,
            },
            if_generation_match=0,
            cache_control="no-cache, max-age=0",
        )

        return {
            "ok": True,
            "job": job_doc,
            "job_object_path": job_object_path,
            "inbox_object_path": inbox_object_path,
        }

    def get_job(self, job_id: str) -> Dict[str, Any]:
        jid = validate_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()
        doc, _ = gcs.get_json(f"{JOBS_PREFIX}{jid}/job.json", default=None)
        if not isinstance(doc, dict):
            raise FilmsError("JOB_NOT_FOUND", f"Image Studio job '{jid}' was not found.", status_code=404)
        return {"ok": True, "job": normalize_job_record_for_read(doc)}

    def list_jobs(self, *, limit: int = 50) -> Dict[str, Any]:
        """
        Lists recent jobs newest-first using a single `delimiter="/"` directory listing
        plus bounded parallel `get_json` reads on the top `limit` job IDs.
        """
        if isinstance(limit, bool) or not isinstance(limit, int):
            eff_limit = 50
        else:
            eff_limit = max(1, min(200, int(limit)))

        gcs = self._gcs()
        gcs.require_bucket()
        listed = gcs.list_objects(JOBS_PREFIX, delimiter="/", max_results=1000)

        job_ids: List[str] = []
        seen: set[str] = set()
        for raw_pfx in listed.get("prefixes") or []:
            pfx = str(raw_pfx or "")
            if pfx.startswith(JOBS_PREFIX):
                jid = pfx[len(JOBS_PREFIX) :].strip("/")
                if jid and "/" not in jid and _SAFE_JOB_ID_RE.fullmatch(jid) and jid not in seen:
                    seen.add(jid)
                    job_ids.append(jid)

        selected_ids = sorted(job_ids, reverse=True)[:eff_limit]
        jobs: List[Dict[str, Any]] = []

        if selected_ids:
            def _fetch_one(jid: str) -> Optional[Dict[str, Any]]:
                doc, _ = gcs.get_json(f"{JOBS_PREFIX}{jid}/job.json", default=None)
                return normalize_job_record_for_read(doc) if isinstance(doc, dict) else None

            workers = max(1, min(8, len(selected_ids)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for doc in pool.map(_fetch_one, selected_ids):
                    if doc is not None:
                        jobs.append(doc)

        jobs.sort(key=lambda d: (str(d.get("created_at") or ""), str(d.get("job_id") or "")), reverse=True)
        return {
            "ok": True,
            "jobs": jobs,
            "count": len(jobs),
            "limit": eff_limit,
        }

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """
        Cancels a queued or running job via OCC CAS:
          - `queued`: transitions immediately to `cancelled` + deletes `inbox/<job_id>.json`.
          - `running`: sets `cancel_requested=True` for the Colab ComfyUI worker (`POST /interrupt`).
          - `cancelled`: idempotent no-op.
          - `completed` / `failed`: raises HTTP `409` (`JOB_ALREADY_TERMINAL`).
        """
        jid = validate_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()

        job_path = f"{JOBS_PREFIX}{jid}/job.json"
        inbox_path = f"{INBOX_PREFIX}{jid}.json"
        outcome = {"immediate": False}

        def _cancel_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            if not isinstance(curr, dict):
                raise FilmsError("JOB_NOT_FOUND", f"Image Studio job '{jid}' was not found.", status_code=404)
            status = str(curr.get("status") or "")
            now_iso = _utc_now_iso(self._now_fn())
            if status == "queued":
                curr["status"] = "cancelled"
                curr["cancel_requested"] = True
                curr["finished_at"] = now_iso
                curr["updated_at"] = now_iso
                prog = curr.get("progress") if isinstance(curr.get("progress"), dict) else {}
                prog["message"] = "Cancelled while queued."
                curr["progress"] = prog
                outcome["immediate"] = True
                return curr
            if status == "running":
                curr["cancel_requested"] = True
                curr["updated_at"] = now_iso
                outcome["immediate"] = False
                return curr
            if status == "cancelled":
                outcome["immediate"] = True
                return curr
            raise FilmsError(
                "JOB_ALREADY_TERMINAL",
                f"Cannot cancel job '{jid}' because it is already in terminal state '{status}'.",
                status_code=409,
            )

        updated_doc, _gen = gcs.cas_update_json(job_path, _cancel_mut)
        if outcome["immediate"]:
            gcs.delete_object(inbox_path, ignore_missing=True)

        return {
            "ok": True,
            "job": updated_doc,
            "cancelled_immediately": bool(outcome["immediate"]),
        }

    def delete_job(self, job_id: str) -> Dict[str, Any]:
        """
        Reverse-topologically deletes `inbox/<job_id>.json` and every object strictly
        under `image_studio/jobs/<job_id>/` (outputs first, `job.json` last).
        Never touches promoted `refs/` objects or `image_studio/uploads/`.
        """
        jid = validate_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()

        job_prefix = f"{JOBS_PREFIX}{jid}/"
        job_json_path = f"{job_prefix}job.json"
        inbox_path = f"{INBOX_PREFIX}{jid}.json"

        existing = gcs.head_object(job_json_path)
        if existing is None:
            raise FilmsError("JOB_NOT_FOUND", f"Image Studio job '{jid}' was not found.", status_code=404)

        deleted_objects: List[str] = []
        if gcs.delete_object(inbox_path, ignore_missing=True):
            deleted_objects.append(inbox_path)

        listed = gcs.list_objects(job_prefix, max_results=1000)
        obj_paths = [
            str(it.get("object_path") or it.get("name") or "")
            for it in (listed.get("items") or [])
        ]
        # Strict prefix guard: NEVER allow deletion outside `image_studio/jobs/<jid>/`
        scoped_paths = [p for p in obj_paths if p.startswith(job_prefix)]
        non_manifest = sorted(p for p in scoped_paths if p != job_json_path)
        ordered_delete = non_manifest + ([job_json_path] if job_json_path in scoped_paths else [job_json_path])

        for obj_p in ordered_delete:
            if not obj_p.startswith(job_prefix):
                continue
            if gcs.delete_object(obj_p, ignore_missing=True):
                deleted_objects.append(obj_p)

        return {
            "ok": True,
            "job_id": jid,
            "deleted_count": len(deleted_objects),
            "deleted_objects": deleted_objects,
        }

    @staticmethod
    def _rewrite_object_with_metadata(
        gcs: Any,
        src_path: str,
        dst_path: str,
        *,
        conflict_policy: str,
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Zero-download server-side GCS `rewriteTo` copy that atomically persists
        `custom_metadata` (e.g., `provenance` + `style_label`) in the single `rewriteTo`
        JSON resource body without downloading any image bytes or editing `gcs_storage.py`.
        """
        if not custom_metadata:
            return gcs.copy_or_move_object(
                src_path,
                dst_path,
                delete_source=False,
                conflict_policy=conflict_policy,
            )

        bucket = gcs.require_bucket()
        valid_src = validate_gcs_object_path(src_path)
        valid_dst = validate_gcs_object_path(dst_path)

        src_meta = gcs.head_object(valid_src)
        if src_meta is None:
            raise GCSStorageError("GCS_NOT_FOUND", f"Source object '{valid_src}' not found.", status_code=404)

        merged_meta: Dict[str, str] = {}
        existing_cm = (
            src_meta.get("metadata")
            if isinstance(src_meta.get("metadata"), Mapping)
            else src_meta.get("custom_metadata")
        )
        if isinstance(existing_cm, Mapping):
            for k, v in existing_cm.items():
                if v is not None:
                    merged_meta[str(k)] = str(v)
        for k, v in custom_metadata.items():
            if v is not None:
                merged_meta[str(k)] = str(v)

        if not (hasattr(gcs, "_resolve_conflict_write") and hasattr(gcs, "_gcs_request") and hasattr(gcs, "api_base")):
            copied = gcs.copy_or_move_object(
                valid_src,
                valid_dst,
                delete_source=False,
                conflict_policy=conflict_policy,
            )
            if isinstance(copied, dict):
                copied.setdefault("custom_metadata", dict(merged_meta))
            return copied

        content_type = str(src_meta.get("content_type") or "image/png").strip() or "image/png"
        resource_body = json.dumps(
            {
                "contentType": content_type,
                "metadata": merged_meta,
            },
            ensure_ascii=False,
        ).encode("utf-8")

        def _rewrite_once(target_dst: str, gen_match: Optional[Any]) -> Dict[str, Any]:
            src_enc = urllib.parse.quote(valid_src, safe="")
            dst_enc = urllib.parse.quote(target_dst, safe="")
            b_enc = urllib.parse.quote(bucket, safe="")
            rewrite_token: Optional[str] = None
            while True:
                q: Dict[str, str] = {}
                if gen_match is not None:
                    q["ifGenerationMatch"] = str(gen_match)
                if rewrite_token:
                    q["rewriteToken"] = rewrite_token
                qs = f"?{urllib.parse.urlencode(q)}" if q else ""
                url = f"{gcs.api_base}/b/{b_enc}/o/{src_enc}/rewriteTo/b/{b_enc}/o/{dst_enc}{qs}"
                _, _, resp = gcs._gcs_request(
                    "POST",
                    url,
                    data=resource_body,
                    headers={"Content-Type": "application/json; charset=UTF-8"},
                    timeout=60.0,
                )
                if isinstance(resp, Mapping) and resp.get("done") is True:
                    res_obj = resp.get("resource")
                    return dict(res_obj) if isinstance(res_obj, Mapping) else {"name": target_dst, "metadata": dict(merged_meta)}
                next_rt = str(resp.get("rewriteToken") or "").strip() if isinstance(resp, Mapping) else ""
                if not next_rt:
                    raise GCSStorageError("GCS_API_ERROR", "GCS rewrite response omitted rewriteToken.", status_code=502)
                rewrite_token = next_rt

        return gcs._resolve_conflict_write(
            valid_dst,
            _rewrite_once,
            conflict_policy=conflict_policy,
            if_generation_match=None,
        )

    def promote_output_to_reference_library(
        self,
        job_id: str,
        *,
        output_index: int = 0,
        category: str,
        asset_subfolder: Optional[str] = None,
        filename: Optional[str] = None,
        conflict_policy: str = DEFAULT_CONFLICT_POLICY,
        entity_id: Optional[str] = None,
        state_hash: Optional[str] = None,
        provenance: Optional[str] = None,
        style_label: Optional[str] = None,
        visual_style: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Gate 3 — Performs a zero-download server-side GCS `rewriteTo` copy of a completed
        job output PNG into `refs/{people,scenes,assets/<sub_folder>,styles}/<file>.png` or
        `refs/state_variants/<entity_id>/<state_hash>.png`, enforcing mandatory dual stylized
        `provenance` + `style_label` metadata (`MISSING_STYLE_LABEL` fail-fast) before copying.
        """
        jid = validate_job_id(job_id)

        if isinstance(output_index, bool) or not isinstance(output_index, int) or output_index < 0:
            raise FilmsValidationError(
                "INVALID_OUTPUT_INDEX",
                f"output_index must be a non-negative integer (got {output_index!r}).",
                status_code=400,
            )

        cat = str(category or "").strip().lower()
        if cat not in VALID_REF_CATEGORIES:
            raise FilmsValidationError(
                "INVALID_CATEGORY",
                f"Unsupported reference category '{category}'. Expected one of {VALID_REF_CATEGORIES}.",
                status_code=400,
            )

        policy = str(conflict_policy or DEFAULT_CONFLICT_POLICY).strip().lower()
        if policy not in VALID_CONFLICT_POLICIES:
            raise FilmsValidationError(
                "INVALID_CONFLICT_POLICY",
                f"Unsupported conflict_policy '{conflict_policy}'. Expected one of {VALID_CONFLICT_POLICIES}.",
                status_code=400,
            )

        sub_norm: Optional[str] = None
        clean_entity_id: Optional[str] = None
        clean_state_hash: Optional[str] = None

        if cat == "state_variants":
            if asset_subfolder is not None and str(asset_subfolder).strip():
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"asset_subfolder is forbidden for category 'state_variants' (got '{asset_subfolder}').",
                    status_code=400,
                )
            clean_entity_id = str(entity_id or "").strip()
            if not clean_entity_id or not _STATE_VARIANT_ENTITY_ID_RE.fullmatch(clean_entity_id):
                raise FilmsValidationError(
                    "INVALID_ENTITY_ID",
                    f"state_variants promotion requires entity_id matching {_STATE_VARIANT_ENTITY_ID_RE.pattern} (got {entity_id!r}).",
                    status_code=400,
                )
            raw_hash = str(state_hash or "").strip().lower()
            if filename is not None and str(filename).strip():
                raw_fn = str(filename).strip()
                if "/" in raw_fn or "\\" in raw_fn or ".." in raw_fn or not raw_fn.lower().endswith(".png"):
                    raise FilmsValidationError(
                        "INVALID_FILENAME",
                        f"state_variants filename '{raw_fn}' must be a plain '<state_hash>.png' basename.",
                        status_code=400,
                    )
                fn_stem = raw_fn[:-4].lower()
                if raw_hash and raw_hash != fn_stem:
                    raise FilmsValidationError(
                        "INVALID_STATE_HASH",
                        f"state_hash '{raw_hash}' does not match filename stem '{fn_stem}'.",
                        status_code=400,
                    )
                raw_hash = raw_hash or fn_stem
            if not raw_hash or not _STATE_VARIANT_HASH_RE.fullmatch(raw_hash):
                raise FilmsValidationError(
                    "INVALID_STATE_HASH",
                    f"state_variants promotion requires lowercase hex state_hash (8..64 hex chars, got {raw_hash!r}).",
                    status_code=400,
                )
            clean_state_hash = raw_hash
            target_dir = f"refs/state_variants/{clean_entity_id}"
        elif cat == "assets":
            sub_raw = str(asset_subfolder).strip().lower() if asset_subfolder is not None and str(asset_subfolder).strip() else "props"
            if sub_raw not in VALID_ASSET_SUBFOLDERS:
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"Unsupported asset_subfolder '{asset_subfolder}'. Expected one of {VALID_ASSET_SUBFOLDERS}.",
                    status_code=400,
                )
            sub_norm = sub_raw
            target_dir = f"refs/assets/{sub_norm}"
        else:
            if asset_subfolder is not None and str(asset_subfolder).strip():
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"asset_subfolder is only valid for category 'assets' (got category='{cat}', asset_subfolder='{asset_subfolder}').",
                    status_code=400,
                )
            target_dir = f"refs/{cat}"

        # Mandatory dual provenance validation BEFORE any GCS copy (EC-12)
        custom_meta: Optional[Dict[str, str]] = None
        eff_prov: str = "raw_photo"
        eff_style_label: str = ""
        has_provenance_args = (
            provenance is not None
            or style_label is not None
            or visual_style is not None
        )
        if has_provenance_args:
            try:
                eff_prov, eff_style_label = validate_stylized_promotion_provenance(
                    provenance,
                    style_label,
                    visual_style=visual_style,
                )
            except ValueError as exc:
                raise FilmsValidationError(
                    "MISSING_STYLE_LABEL",
                    str(exc),
                    status_code=400,
                    details={"provenance": provenance, "style_label": style_label},
                ) from exc
            custom_meta = {
                "provenance": eff_prov,
                "style_label": eff_style_label,
            }
            if cat == "state_variants":
                assert clean_entity_id is not None and clean_state_hash is not None
                custom_meta["entity_id"] = clean_entity_id
                custom_meta["state_hash"] = clean_state_hash
        elif cat == "state_variants":
            assert clean_entity_id is not None and clean_state_hash is not None
            custom_meta = {
                "provenance": eff_prov,
                "style_label": eff_style_label,
                "entity_id": clean_entity_id,
                "state_hash": clean_state_hash,
            }

        gcs = self._gcs()
        gcs.require_bucket()
        job_doc, _ = gcs.get_json(f"{JOBS_PREFIX}{jid}/job.json", default=None)
        if not isinstance(job_doc, dict):
            raise FilmsError("JOB_NOT_FOUND", f"Image Studio job '{jid}' was not found.", status_code=404)

        outputs = job_doc.get("outputs") if isinstance(job_doc.get("outputs"), list) else []
        target_out: Optional[Mapping[str, Any]] = None
        for out_item in outputs:
            if isinstance(out_item, Mapping) and out_item.get("index") == output_index:
                target_out = out_item
                break
        if target_out is None and 0 <= output_index < len(outputs) and isinstance(outputs[output_index], Mapping):
            target_out = outputs[output_index]
        if target_out is None:
            raise FilmsError(
                "OUTPUT_NOT_FOUND",
                f"Output index {output_index} was not found on job '{jid}'.",
                status_code=404,
            )

        src_path = validate_media_proxy_path(str(target_out.get("gcs_object_path") or ""))
        expected_out_prefix = f"{JOBS_PREFIX}{jid}/outputs/"
        if not src_path.startswith(expected_out_prefix):
            raise FilmsError(
                "INVALID_OUTPUT_PATH",
                f"Output object '{src_path}' does not reside under '{expected_out_prefix}'.",
                status_code=400,
            )

        if cat == "state_variants":
            assert clean_state_hash is not None
            clean_name = f"{clean_state_hash}.png"
        else:
            default_out_name = str(target_out.get("filename") or Path(src_path).name)
            raw_name = str(filename).strip() if filename is not None and str(filename).strip() else f"{jid}_{default_out_name}"
            clean_name = sanitize_reference_filename(raw_name, expected_ext=".png")
            if not clean_name.lower().endswith(".png"):
                raise FilmsValidationError(
                    "INVALID_FILENAME",
                    f"Promoted Image Studio output filename '{clean_name}' must use the '.png' extension to preserve lossless RGBA.",
                    status_code=400,
                )

        dst_path = f"{target_dir}/{clean_name}"
        copied = self._rewrite_object_with_metadata(
            gcs,
            src_path,
            dst_path,
            conflict_policy=policy,
            custom_metadata=custom_meta,
        )

        final_dst_path = str(copied.get("object_path") or dst_path)
        return {
            "ok": True,
            "job_id": jid,
            "output_index": output_index,
            "category": cat,
            "asset_subfolder": sub_norm,
            "entity_id": clean_entity_id,
            "state_hash": clean_state_hash,
            "provenance": eff_prov,
            "style_label": eff_style_label,
            "source_gcs_path": src_path,
            "destination_gcs_path": final_dst_path,
            "filename": Path(final_dst_path).name,
            "gcs_uri": str(copied.get("gcs_uri") or f"gs://{gcs.require_bucket()}/{final_dst_path}"),
            "generation": str(copied.get("generation") or ""),
            "conflict_mode": copied.get("mode"),
            "size_bytes": int(copied.get("size_bytes") or target_out.get("size_bytes") or 0),
            "has_alpha": bool(target_out.get("has_alpha", False)),
        }

    def read_media_bytes(self, object_path: str) -> Tuple[bytes, Dict[str, Any]]:
        """
        Strictly scoped media read supporting up to `MAX_UPLOAD_FILE_BYTES` (25 MiB)
        for `image_studio/` and `refs/` objects only.
        """
        valid_path = validate_media_proxy_path(object_path)
        gcs = self._gcs()
        gcs.require_bucket()
        return gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)
