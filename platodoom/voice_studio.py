"""
Official `VoxCPM2` & `Qwen3-TTS` (`VoiceDesign` + `Base`) Colab Voice Studio
Domain Engine, Input Contracts, Audio Hygiene / LoRA Config Builders, MiniMax-H3
Clip-Duration Gate & `{GCS Single Source of Truth}` Store (FS-041 Part 1 of 3).

Design Invariants (`LANGUAGE.md` & `RULE[user_global]`):
  - Pure Python stdlib + lightweight `platodoom.{channels,films,gcs_storage}` imports ONLY;
    zero eager `torch`, `transformers`, `voxcpm`, `qwen_tts`, `librosa`, `soundfile`,
    `numpy`, `scipy`, `PIL`, `selenium`, `yaml`, or `google.*` imports so local M1 Mac
    cold import stays strictly `<= 500 ms` and resident memory stays `<= 200 MiB`.
  - Fail-fast upstream contract enforcement (zero silent degradation or dropped cues):
      * `openbmb/VoxCPM2`: exact 3 modes (`voice_design`, `controllable_clone`,
        `ultimate_clone`), mutual exclusion of `(control)` with `prompt_wav_path`/`prompt_text`
        (`INVALID_VOXCPM_MODE_CONFLICT`), inner `()（）` stripping, `normalize=False`
        safety (`VOXCPM_NORMALIZE_UNSAFE`), `load_denoiser=False` & `denoise=False`
        (`VOXCPM_DENOISER_FORBIDDEN`), exact 11-tag case-sensitive inline non-verbal enum,
        1-3 sentence chunking, LoRA JSONL + deterministic YAML locking `sample_rate: 16000`
        & `out_sample_rate: 48000`, and zero-skipped-keys hot-swap assertion.
      * `Qwen/Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base}` & `0.6B-Base`: exact 11-language enum,
        `<= 500` char original `instruct` on `VoiceDesign`, hard fail-fast
        `QWEN_BASE_INSTRUCT_UNSUPPORTED` on `Base`, mandatory ICL `ref_text`, `.pt` model-size
        (`1b7` vs `0b6`) lock, `data:audio/wav;base64,` normalization, T4 batch `<= 4` guard,
        and unconditional `QWEN_SFT_PROHIBITED` blocking broken upstream `sft_12hz.py`.
  - Canonical `{GCS Single Source of Truth}` Voice Library (`refs/voices/<voice_id>/`)
    with 100% backward compatibility for flat `refs/voices/*.<ext>` files and OCC CAS
    (`ifGenerationMatch`) control plane under `voice_studio/`.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import unicodedata
import urllib.parse
import wave

from platodoom.channels import (
    CANONICAL_CLIP_NUM_FRAMES,
    CLIP_FPS,
    ChannelGCSStore,
    MAX_AUDIO_UPLOAD_BYTES,
    MAX_VOICE_UPLOAD_BYTES,
    clip_duration_for_frames,
    inspect_audio_payload,
    inspect_voice_audio_payload,
    sanitize_audio_filename,
)
from platodoom.films import (
    FilmsError,
    FilmsValidationError,
    MAX_UPLOAD_FILE_BYTES,
)
from platodoom.gcs_storage import FilmsGCSStore, GCSStorageError

# ===========================================================================
# Section A — Authoritative Constants & Time / ID / Path Helpers
# ===========================================================================
VOICE_STUDIO_SCHEMA_VERSION: str = "1.0"
VOICE_STUDIO_PREFIX: str = "voice_studio/"
VOICE_SESSION_ACTIVE_PATH: str = "voice_studio/session/active.json"
VOICE_SESSION_CONTROL_PATH: str = "voice_studio/session/control.json"
VOICE_INBOX_PREFIX: str = "voice_studio/inbox/"
VOICE_JOBS_PREFIX: str = "voice_studio/jobs/"
VOICE_OUTPUTS_PREFIX: str = "voice_studio/outputs/"
VOICE_UPLOADS_PREFIX: str = "voice_studio/uploads/"
VOICE_LAUNCHERS_PREFIX: str = "voice_studio/launchers/"
VOICE_LIBRARY_PREFIX: str = "refs/voices/"
ALLOWED_VOICE_MEDIA_PROXY_PREFIXES: Tuple[str, ...] = ("voice_studio/", "refs/voices/")
SESSION_STALE_AFTER_SEC: float = 45.0

# Canonical Model IDs, Sample Rates & Hardware/Dependency Pins (§2, §3, §4)
VOXCPM2_MODEL_ID: str = "openbmb/VoxCPM2"
VOXCPM2_PINNED_COMMIT: str = "300e4260"
VOXCPM2_ENCODER_SAMPLE_RATE: int = 16000
VOXCPM2_OUTPUT_SAMPLE_RATE: int = 48000
VOXCPM2_LM_PATCH_HZ: float = 6.25
VOXCPM2_MAX_CONTEXT_TOKENS: int = 8192

QWEN_VOICE_DESIGN_MODEL_ID: str = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
QWEN_BASE_1B7_MODEL_ID: str = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
QWEN_BASE_0B6_MODEL_ID: str = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
WHISPER_ASR_MODEL_ID: str = "openai/whisper-small"
QWEN_OUTPUT_SAMPLE_RATE: int = 24000
QWEN_MODEL_SIZE_BY_ID: Dict[str, str] = {
    QWEN_BASE_1B7_MODEL_ID: "1b7",
    QWEN_BASE_0B6_MODEL_ID: "0b6",
}
QWEN_EMBED_DIM_BY_SIZE: Dict[str, int] = {
    "1b7": 2048,
    "0b6": 1024,
}

REQUIRED_TRANSFORMERS_VERSION: str = "4.57.3"
REQUIRED_ACCELERATE_VERSION: str = "1.12.0"
MIN_TORCH_VERSION: Tuple[int, int, int] = (2, 5, 0)
MAX_TORCH_VERSION_EXCLUSIVE: Tuple[int, int, int] = (2, 16, 0)
MIN_PYTHON_VERSION: Tuple[int, int] = (3, 10)
MAX_PYTHON_VERSION_EXCLUSIVE: Tuple[int, int] = (3, 14)

MIN_GPU_VRAM_GIB: float = 14.5
LORA_MIN_VRAM_GIB: float = 21.0
A100_MIN_VRAM_GIB: float = 35.0
FULL_SFT_MIN_VRAM_GIB: float = 38.0
MIN_NVME_FREE_GIB: float = 25.0
T4_CODE2WAV_MAX_BATCH: int = 4

# Domain Enums & Bounds
VALID_VOICE_JOB_TYPES: Tuple[str, ...] = (
    "voice_design",
    "voice_synthesize",
    "voice_cleanup",
    "voice_lora_train",
    "voice_transcribe",
)
VALID_VOICE_ENGINES: Tuple[str, ...] = ("voxcpm2", "qwen3_tts", "audio_hygiene", "whisper_asr")
VALID_VOXCPM2_MODES: Tuple[str, ...] = ("voice_design", "controllable_clone", "ultimate_clone")
VALID_SYNTHESIS_MODES: Tuple[str, ...] = (
    "voice_design",
    "controllable_clone",
    "ultimate_clone",
    "voice_clone",
    "audio_cleanup",
    "lora_train",
    "transcribe",
)

VOXCPM2_INLINE_TAGS: Tuple[str, ...] = (
    "[laughing]",
    "[sigh]",
    "[Uhm]",
    "[Shh]",
    "[Question-ah]",
    "[Question-ei]",
    "[Question-en]",
    "[Question-oh]",
    "[Surprise-wa]",
    "[Surprise-yo]",
    "[Dissatisfaction-hnn]",
)
_VOXCPM2_INLINE_TAG_SET = frozenset(VOXCPM2_INLINE_TAGS)

QWEN3_TTS_LANGUAGES: Tuple[str, ...] = (
    "Auto",
    "Chinese",
    "English",
    "French",
    "German",
    "Italian",
    "Japanese",
    "Korean",
    "Portuguese",
    "Russian",
    "Spanish",
)
_QWEN_LANG_BY_LOWER: Dict[str, str] = {lang.lower(): lang for lang in QWEN3_TTS_LANGUAGES}
_WHISPER_LANG_CODE_TO_CANONICAL: Dict[str, str] = {
    "en": "English",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "it": "Italian",
    "pt": "Portuguese",
    "ru": "Russian",
    "ar": "Arabic",
}

VALID_VOICE_ORIGINS: Tuple[str, ...] = (
    "designed_voxcpm2",
    "designed_qwen3",
    "cloned_recording",
    "lora_trained",
)
VALID_MASTER_REF_SAMPLE_RATES: Tuple[int, ...] = (24000, 48000)
VALID_QWEN_PROMPT_MODEL_SIZES: Tuple[str, ...] = ("1b7", "0b6")
VALID_UPLOAD_PURPOSES: Tuple[str, ...] = ("clone_ref", "lora_clip", "long_raw_for_slicing")

MINIMAX_H3_CLIP_TIERS: Tuple[Tuple[float, int], ...] = (
    (5.0, 124),
    (10.0, 243),
    (15.0, 362),
)
MINIMAX_H3_CONTINUATION_CLIP_TIERS: Tuple[Tuple[float, int], ...] = (
    (4.25, 102),
    (6.375, 153),
    (8.5, 204),
    (10.625, 255),
    (12.75, 306),
)
MINIMAX_H3_ALL_CLIP_TIERS: Tuple[Dict[str, Any], ...] = (
    {
        "mode": "standalone",
        "duration_sec": 5.0,
        "num_frames": 124,
        "max_audio_sec": 4.85,
        "label": "5s (124f)",
        "aliases_sec": (5.0,),
    },
    {
        "mode": "standalone",
        "duration_sec": 10.0,
        "num_frames": 243,
        "max_audio_sec": 9.85,
        "label": "10s (243f)",
        "aliases_sec": (10.0,),
    },
    {
        "mode": "standalone",
        "duration_sec": 15.0,
        "num_frames": 362,
        "max_audio_sec": 14.85,
        "label": "15s (362f)",
        "aliases_sec": (15.0,),
    },
    {
        "mode": "continuation",
        "duration_sec": 4.25,
        "num_frames": 102,
        "max_audio_sec": 4.10,
        "label": "4.25s (102f)",
        "aliases_sec": (4.25,),
    },
    {
        "mode": "continuation",
        "duration_sec": 6.375,
        "num_frames": 153,
        "max_audio_sec": 6.225,
        "label": "6.38s (153f)",
        "aliases_sec": (6.375, 6.38),
    },
    {
        "mode": "continuation",
        "duration_sec": 8.5,
        "num_frames": 204,
        "max_audio_sec": 8.35,
        "label": "8.50s (204f)",
        "aliases_sec": (8.5,),
    },
    {
        "mode": "continuation",
        "duration_sec": 10.625,
        "num_frames": 255,
        "max_audio_sec": 10.475,
        "label": "10.63s (255f)",
        "aliases_sec": (10.625, 10.63),
    },
    {
        "mode": "continuation",
        "duration_sec": 12.75,
        "num_frames": 306,
        "max_audio_sec": 12.60,
        "label": "12.75s (306f)",
        "aliases_sec": (12.75,),
    },
)
MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC: float = 0.15

TRANSCRIPT_SANITY_MIN_DURATION_SEC: float = 6.0
RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC: float = 6.0
SYNTHETIC_VOICE_ORIGINS: Tuple[str, ...] = ("designed_voxcpm2", "designed_qwen3")
TRANSCRIPT_LATIN_MIN_WPS: float = 0.75
TRANSCRIPT_LATIN_MAX_WPS: float = 5.5
TRANSCRIPT_CJK_MIN_CPS: float = 1.2
TRANSCRIPT_CJK_MAX_CPS: float = 11.0
LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC: float = 15.0

LIVE_VOICE_SESSION_STATES: Tuple[str, ...] = (
    "booting",
    "installing_deps",
    "downloading_models",
    "loading_model",
    "ready",
    "synthesizing",
    "cleaning_audio",
    "transcribing",
    "training_lora",
    "shutting_down",
)
TERMINAL_VOICE_SESSION_STATES: Tuple[str, ...] = ("offline", "error")
VALID_VOICE_JOB_STATUSES: Tuple[str, ...] = ("queued", "running", "completed", "cancelled", "failed")
TERMINAL_VOICE_JOB_STATUSES: Tuple[str, ...] = ("completed", "cancelled", "failed")

MAX_SEED_VALUE: int = (2 ** 31) - 1  # 2_147_483_647
MAX_VOICE_DESIGN_INSTRUCT_CHARS: int = 500
MIN_VOICE_REF_DURATION_SEC: float = 3.0
MAX_VOICE_REF_DURATION_SEC: float = 30.0
MIN_LORA_TOTAL_DURATION_SEC: float = 60.0
MIN_LORA_CLIP_DURATION_SEC: float = 3.0
MAX_LORA_CLIP_DURATION_SEC: float = 30.0
MAX_TRAILING_SILENCE_SEC: float = 0.50
MIN_VOICE_PITCH_SHIFT_SEMITONES: float = -12.0
MAX_VOICE_PITCH_SHIFT_SEMITONES: float = 12.0
VALID_RVC_MODEL_EXTENSIONS: Tuple[str, ...] = (".pth", ".zip")
_VALID_VOICE_AUDIO_EXTENSIONS: Tuple[str, ...] = (".wav", ".mp3", ".m4a", ".flac", ".ogg")

_SAFE_JOB_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,79}$")
_SAFE_VOICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
_SAFE_PEOPLE_REF_RE = re.compile(r"^refs/people/[^/\\]+$")
_VOXCPM_PAREN_RE = re.compile(r"[()（）]+")
_BRACKET_TOKEN_RE = re.compile(r"\[[^\]]*\]")
_STACKED_TAG_RE = re.compile(r"\]\s*\[")
_PHONEME_OVERRIDE_RE = re.compile(r"\{[^{}]+\}")
_DATA_URI_RE = re.compile(r"^data:([a-zA-Z0-9.+/-]+);base64,(.+)$", flags=re.DOTALL)
_VERSION_INT_PREFIX_RE = re.compile(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?")

_CELEBRITY_IMITATION_RE = re.compile(
    r"(?:"
    r"\b(?:sound\s+like|voice\s+of|imitate|impersonate|mimic|clone\s+the\s+voice\s+of|impression\s+of)\s+"
    r"(?:a\s+celebrity|a\s+famous\s+actor|[A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+)"
    r"|\b(?:morgan\s+freeman|scarlett\s+johansson|david\s+attenborough|james\s+earl\s+jones|"
    r"samuel\s+l\.?\s+jackson|keanu\s+reeves|taylor\s+swift|elon\s+musk|barack\s+obama|"
    r"donald\s+trump|joe\s+biden|arnold\s+schwarzenegger|christopher\s+walken|"
    r"benedict\s+cumberbatch|ryan\s+reynolds|dwayne\s+johnson|oprah\s+winfrey|"
    r"celebrity\s+voice|famous\s+actor)\b"
    r")",
    flags=re.IGNORECASE,
)
_VAGUE_INSTRUCT_RE = re.compile(r"\b(?:nice|pleasant|good|great|awesome|cool\s+voice|my\s+favorite)\b", flags=re.IGNORECASE)
_CHEERFUL_INSTRUCT_RE = re.compile(r"\b(?:cheerful|happy|excited|joyful|lively|upbeat|bubbly)\b", flags=re.IGNORECASE)
_NO_LAUGH_GUARD_RE = re.compile(r"\b(?:without\s+laughing|no\s+laughing|no\s+laughter|do\s+not\s+laugh)\b", flags=re.IGNORECASE)

_SPOKEN_TOKEN_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
    r"|[^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+"
    r"(?:['’][^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+)*",
    flags=re.UNICODE,
)

_COMMON_ABBREVIATIONS = frozenset(
    {
        "mr.",
        "mrs.",
        "ms.",
        "dr.",
        "prof.",
        "sr.",
        "jr.",
        "st.",
        "vs.",
        "etc.",
        "e.g.",
        "i.e.",
        "u.s.",
        "u.k.",
        "a.m.",
        "p.m.",
        "fig.",
        "no.",
    }
)

_COMPOUND_JOB_ALIASES: Dict[str, Tuple[str, str, str]] = {
    "voxcpm2_voice_design": ("voice_design", "voxcpm2", "voice_design"),
    "voxcpm2_controllable_clone": ("voice_synthesize", "voxcpm2", "controllable_clone"),
    "voxcpm2_ultimate_clone": ("voice_synthesize", "voxcpm2", "ultimate_clone"),
    "qwen3_voice_design": ("voice_design", "qwen3_tts", "voice_design"),
    "qwen3_voice_clone": ("voice_synthesize", "qwen3_tts", "voice_clone"),
    "audio_cleanup": ("voice_cleanup", "audio_hygiene", "audio_cleanup"),
    "voxcpm2_lora_train": ("voice_lora_train", "voxcpm2", "lora_train"),
    "whisper_transcribe": ("voice_transcribe", "whisper_asr", "transcribe"),
}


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


_VOICE_JOB_ID_LOCK = threading.Lock()
_LAST_VOICE_JOB_SEC: int = -1
_LAST_VOICE_JOB_SUBSEC: int = -1


def generate_voice_job_id(epoch_sec: Optional[float] = None) -> str:
    """
    Monotonic UTC-sortable Voice Studio job ID (`voc_<YYYYMMDD_HHMMSS>_<subsec3><rand3>`).
    Uses a thread-safe monotonic 12-bit sub-second counter so rapid same-second
    submissions maintain strict ascending FIFO order in `voice_studio/inbox/`.
    """
    global _LAST_VOICE_JOB_SEC, _LAST_VOICE_JOB_SUBSEC
    now_f = float(time.time() if epoch_sec is None else epoch_sec)
    sec_int = int(math.floor(now_f))
    frac = max(0.0, min(0.999999, now_f - sec_int))
    subsec = min(4095, int(frac * 4096.0))

    with _VOICE_JOB_ID_LOCK:
        if sec_int < _LAST_VOICE_JOB_SEC:
            sec_int = _LAST_VOICE_JOB_SEC
            subsec = _LAST_VOICE_JOB_SUBSEC + 1
        elif sec_int == _LAST_VOICE_JOB_SEC and subsec <= _LAST_VOICE_JOB_SUBSEC:
            subsec = _LAST_VOICE_JOB_SUBSEC + 1
        if subsec > 4095:
            sec_int += 1
            subsec = 0
        _LAST_VOICE_JOB_SEC = sec_int
        _LAST_VOICE_JOB_SUBSEC = subsec

    stamp = datetime.fromtimestamp(sec_int, tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    rand_hex = f"{secrets.randbelow(4096):03x}"
    return f"voc_{stamp}_{subsec:03x}{rand_hex}"


def validate_voice_job_id(job_id: str) -> str:
    text = str(job_id or "").strip()
    if not _SAFE_JOB_ID_RE.fullmatch(text):
        raise FilmsValidationError(
            "INVALID_JOB_ID",
            f"Invalid Voice Studio job_id '{job_id}'. Expected lowercase alphanumeric/underscore/hyphen ID (4-80 chars).",
            status_code=400,
        )
    return text


def generate_voice_upload_id(epoch_sec: Optional[float] = None) -> str:
    dt = (
        datetime.fromtimestamp(float(epoch_sec), tz=timezone.utc)
        if epoch_sec is not None
        else datetime.now(timezone.utc)
    )
    return f"vup_{dt.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def validate_voice_id(voice_id: str) -> str:
    if not isinstance(voice_id, str):
        raise FilmsValidationError(
            "INVALID_VOICE_ID",
            f"voice_id must be a lowercase slug string (got {voice_id!r}).",
            status_code=400,
        )
    slug = voice_id.strip()
    if not _SAFE_VOICE_ID_RE.fullmatch(slug):
        raise FilmsValidationError(
            "INVALID_VOICE_ID",
            f"Invalid voice_id '{voice_id}'. Expected lowercase slug matching '^[a-z0-9][a-z0-9_-]{{1,63}}$'.",
            status_code=400,
        )
    return slug


def build_structured_voice_paths(voice_id: str) -> Dict[str, str]:
    """Returns canonical `{GCS Single Source of Truth}` paths for `refs/voices/<voice_id>/`."""
    vid = validate_voice_id(voice_id)
    folder = f"{VOICE_LIBRARY_PREFIX}{vid}/"
    lora_prefix = f"{folder}lora/"
    return {
        "voice_id": vid,
        "folder_prefix": folder,
        "master_ref": f"{folder}master_ref.wav",
        "voice_meta": f"{folder}voice_meta.json",
        "qwen_prompt_1b7": f"{folder}qwen_prompt_1b7.pt",
        "qwen_prompt_0b6": f"{folder}qwen_prompt_0b6.pt",
        "lora_prefix": lora_prefix,
        "lora_weights": f"{lora_prefix}lora_weights.safetensors",
        "lora_config": f"{lora_prefix}lora_config.json",
    }


def validate_voice_media_proxy_path(object_path: str) -> str:
    """
    Strictly validates a GCS object path for Voice Studio media access and reference checks:
      - Rejects empty strings, traversal (`..`/`.`), backslashes, leading/trailing `/`,
        double slashes, or control characters with HTTP `400` (`INVALID_MEDIA_PATH`).
      - Rejects syntactically valid paths outside `voice_studio/` and `refs/voices/` with
        HTTP `403` (`FORBIDDEN_MEDIA_PATH`).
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

    matched_prefix = next((pfx for pfx in ALLOWED_VOICE_MEDIA_PROXY_PREFIXES if p.startswith(pfx)), None)
    if matched_prefix is None:
        raise FilmsError(
            "FORBIDDEN_MEDIA_PATH",
            f"Access to GCS prefix for '{p}' is forbidden. Only 'voice_studio/' and 'refs/voices/' are permitted.",
            status_code=403,
        )
    if len(p) <= len(matched_prefix):
        raise FilmsValidationError("INVALID_MEDIA_PATH", f"Incomplete media object path: '{p}'.", status_code=400)
    return p


def build_voice_studio_media_url(gcs_object_path: str, *, download: bool = False) -> str:
    """
    Pure URL helper matching `platodoom/films.py` `/api/voice-studio/media` endpoint
    for previewing or downloading strictly scoped `voice_studio/` and `refs/voices/` media.
    """
    valid = validate_voice_media_proxy_path(gcs_object_path)
    base = f"/api/voice-studio/media?path={urllib.parse.quote(valid, safe='')}"
    return f"{base}&download=1" if download else base


def resolve_voice_master_ref_gcs_path(voice_id_or_path: str) -> Dict[str, Any]:
    """
    Resolves a Voice Studio voice identifier or canonical GCS reference path into its
    authoritative `{GCS Single Source of Truth}` `master_ref.wav` (or flat voice audio) path
    and optional `voice_meta.json` path (FS-046 §3.1, EC-06).
    Fails fast with `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", status_code=400)`
    on empty, malformed, traversal, `gs://`, or out-of-scope inputs.
    """
    if not isinstance(voice_id_or_path, str) or not voice_id_or_path.strip():
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            "Voice Studio reference voice_id or GCS object path is required.",
            status_code=400,
            details={"voice_id": voice_id_or_path if isinstance(voice_id_or_path, str) else None, "object_path": None},
        )
    raw = voice_id_or_path.strip()
    if (
        raw.lower().startswith("gs://")
        or "\\" in raw
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw)
    ):
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            f"Invalid Voice Studio reference '{raw}'. Expected structured voice_id or canonical 'refs/voices/...' path.",
            status_code=400,
            details={"voice_id": raw, "object_path": raw},
        )

    if "/" not in raw:
        if not _SAFE_VOICE_ID_RE.fullmatch(raw):
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"Invalid Voice Studio voice_id '{raw}'. Expected lowercase slug matching '^[a-z0-9][a-z0-9_-]{{1,63}}$'.",
                status_code=400,
                details={"voice_id": raw, "object_path": None},
            )
        vpaths = build_structured_voice_paths(raw)
        return {
            "voice_id": vpaths["voice_id"],
            "structured": True,
            "master_ref_gcs_path": vpaths["master_ref"],
            "voice_meta_gcs_path": vpaths["voice_meta"],
        }

    try:
        valid_path = validate_voice_media_proxy_path(raw)
    except FilmsError as exc:
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            f"Invalid Voice Studio reference path '{raw}': {exc.message}",
            status_code=400,
            details={"voice_id": None, "object_path": raw},
        ) from exc

    if not valid_path.startswith(VOICE_LIBRARY_PREFIX):
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            f"Voice Studio reference path must reside under '{VOICE_LIBRARY_PREFIX}' (got '{valid_path}').",
            status_code=400,
            details={"voice_id": None, "object_path": valid_path},
        )

    parts = valid_path.split("/")
    if len(parts) == 4 and parts[3].lower() == "master_ref.wav":
        if not _SAFE_VOICE_ID_RE.fullmatch(parts[2]):
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"Invalid structured voice_id '{parts[2]}' in '{valid_path}'.",
                status_code=400,
                details={"voice_id": parts[2], "object_path": valid_path},
            )
        vpaths = build_structured_voice_paths(parts[2])
        return {
            "voice_id": vpaths["voice_id"],
            "structured": True,
            "master_ref_gcs_path": vpaths["master_ref"],
            "voice_meta_gcs_path": vpaths["voice_meta"],
        }

    if len(parts) == 3 and Path(parts[2]).suffix.lower() in _VALID_VOICE_AUDIO_EXTENSIONS:
        return {
            "voice_id": None,
            "structured": False,
            "master_ref_gcs_path": valid_path,
            "voice_meta_gcs_path": None,
        }

    raise FilmsValidationError(
        "MISSING_VOICE_STUDIO_REFERENCE",
        (
            f"Unsupported Voice Studio reference path '{valid_path}'. Expected structured voice_id, "
            "'refs/voices/<voice_id>/master_ref.wav', or flat 'refs/voices/<file>.<audio_ext>'."
        ),
        status_code=400,
        details={"voice_id": None, "object_path": valid_path},
    )


def evaluate_voice_reference_hygiene(
    voice_meta: Optional[Mapping[str, Any]],
    *,
    voice_id: Optional[str] = None,
    rvc_model_gcs_path: Optional[str] = None,
    clip_index: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Deterministic, strictly non-blocking Voice Studio reference hygiene evaluator
    (FS-047 Part 1 — ERR-04, FM-03). Never raises; surfaces structured advisories when:
      - `duration_sec < 6.0` (`VOICE_REF_SHORT_DURATION`),
      - `cleanup_applied is False` (`VOICE_REF_NOT_CLEANED`), or
      - `origin in ("designed_voxcpm2", "designed_qwen3")` (`VOICE_REF_SYNTHETIC_ORIGIN`).
    Downgrades severity from `"warning"` to `"info"` when an RVC model is bound.
    """
    if not isinstance(voice_meta, Mapping):
        return []

    vid = str(voice_id or voice_meta.get("voice_id") or "").strip() or None
    eff_rvc = str(rvc_model_gcs_path or voice_meta.get("rvc_model_gcs_path") or "").strip() or None
    eff_severity = "info" if eff_rvc else "warning"

    raw_dur = voice_meta.get("duration_sec")
    dur_val: Optional[float] = None
    if (
        not isinstance(raw_dur, bool)
        and isinstance(raw_dur, (int, float))
        and math.isfinite(float(raw_dur))
        and float(raw_dur) > 0.0
    ):
        dur_val = float(raw_dur)

    has_cleanup_key = "cleanup_applied" in voice_meta
    cleanup_val = voice_meta.get("cleanup_applied") if has_cleanup_key else None
    origin_val = str(voice_meta.get("origin") or "").strip()

    base_details: Dict[str, Any] = {
        "duration_sec": round(dur_val, 3) if dur_val is not None else None,
        "recommended_min_duration_sec": RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC,
        "cleanup_applied": cleanup_val if has_cleanup_key else None,
        "origin": origin_val or None,
        "has_rvc_model": bool(eff_rvc),
    }

    advisories: List[Dict[str, Any]] = []
    label = vid or "voice"

    if dur_val is not None and dur_val < RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC:
        advisories.append(
            {
                "code": "VOICE_REF_SHORT_DURATION",
                "severity": eff_severity,
                "voice_id": vid,
                "clip_index": clip_index,
                "message": (
                    f"Voice reference '{label}' is {dur_val:.2f}s (< {RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC:.1f}s "
                    "recommended for zero-shot Voice Swap; aim for 6–10s of clean speech for stable speaker likeness)."
                ),
                "details": dict(base_details),
            }
        )

    if has_cleanup_key and cleanup_val is False:
        advisories.append(
            {
                "code": "VOICE_REF_NOT_CLEANED",
                "severity": eff_severity,
                "voice_id": vid,
                "clip_index": clip_index,
                "message": (
                    f"Voice reference '{label}' has cleanup_applied=false. Run Voice Studio Audio Hygiene "
                    "(dereverb + denoise + normalize) on master_ref.wav before zero-shot Voice Swap to prevent "
                    "background room tone from smearing likeness."
                ),
                "details": dict(base_details),
            }
        )

    if origin_val in SYNTHETIC_VOICE_ORIGINS:
        advisories.append(
            {
                "code": "VOICE_REF_SYNTHETIC_ORIGIN",
                "severity": eff_severity,
                "voice_id": vid,
                "clip_index": clip_index,
                "message": (
                    f"Voice reference '{label}' originated from synthetic TTS ('{origin_val}'). "
                    "Synthetic takes can reduce zero-shot Voice Swap likeness; consider cleaning a 6–10s sample "
                    "or using Precision Override to lock the exact pre-recorded Voice Studio take."
                ),
                "details": dict(base_details),
            }
        )

    return advisories


def verify_voice_studio_reference_on_gcs(
    gcs_store: FilmsGCSStore,
    voice_id_or_path: str,
    *,
    rvc_model_gcs_path: Optional[str] = None,
    clip_index: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Fail-fast `{GCS Single Source of Truth}` existence verifier for Voice Studio references
    (FS-046 EC-06):
      - Resolves `master_ref.wav` (or flat voice audio) via `resolve_voice_master_ref_gcs_path`.
      - Verifies non-null, non-empty (`size_bytes > 0`) object via `gcs_store.head_object`.
      - Hydrates optional `voice_meta.json` when structured (raising `INVALID_VOICE_META` if corrupt).
      - Verifies optional `rvc_model_gcs_path` (explicit or from `voice_meta.json`) via `head_object`.
      - Raises `FilmsValidationError("MISSING_VOICE_STUDIO_REFERENCE", status_code=400)`
        whenever the Voice Studio reference or configured RVC model is missing/empty in GCS.
    """
    resolved = resolve_voice_master_ref_gcs_path(voice_id_or_path)
    master_path = str(resolved["master_ref_gcs_path"])
    vid = resolved["voice_id"]
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""

    try:
        head = gcs_store.head_object(master_path)
    except GCSStorageError as exc:
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            f"{clip_prefix}failed verifying Voice Studio reference '{master_path}' in GCS: {exc.message}",
            status_code=400,
            details={"voice_id": vid, "object_path": master_path, "clip_index": clip_index},
        ) from exc

    size_bytes = int((head or {}).get("size_bytes") or (head or {}).get("size") or 0) if isinstance(head, Mapping) else 0
    if head is None or size_bytes <= 0:
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            (
                f"{clip_prefix}Voice Studio reference '{vid or master_path}' is missing or empty at "
                f"'{master_path}' in GCS. Re-save or re-select a valid Voice Studio voice before publishing."
            ),
            status_code=400,
            details={
                "voice_id": vid,
                "object_path": master_path,
                "clip_index": clip_index,
                "size_bytes": size_bytes,
            },
        )

    voice_meta: Optional[Dict[str, Any]] = None
    vmeta_path = resolved.get("voice_meta_gcs_path")
    if resolved["structured"] and vmeta_path:
        try:
            raw_meta, _ = gcs_store.get_json(str(vmeta_path), default=None)
        except (GCSStorageError, json.JSONDecodeError, ValueError) as exc:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"{clip_prefix}corrupt voice_meta.json at '{vmeta_path}': {exc}",
                status_code=400,
                details={"voice_id": vid, "object_path": vmeta_path, "clip_index": clip_index},
            ) from exc
        if raw_meta is not None:
            if not isinstance(raw_meta, Mapping):
                raise FilmsValidationError(
                    "INVALID_VOICE_META",
                    f"{clip_prefix}voice_meta.json at '{vmeta_path}' must be a JSON object.",
                    status_code=400,
                    details={"voice_id": vid, "object_path": vmeta_path, "clip_index": clip_index},
                )
            voice_meta = dict(raw_meta)

    eff_rvc_raw = (
        str(rvc_model_gcs_path).strip()
        if (rvc_model_gcs_path is not None and str(rvc_model_gcs_path).strip())
        else str((voice_meta or {}).get("rvc_model_gcs_path") or "").strip()
    )
    eff_rvc_path: Optional[str] = None
    if eff_rvc_raw:
        if eff_rvc_raw.lower().startswith("gs://"):
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"{clip_prefix}invalid rvc_model_gcs_path '{eff_rvc_raw}' (must be relative GCS path).",
                status_code=400,
                details={"voice_id": vid, "object_path": eff_rvc_raw, "clip_index": clip_index},
            )
        try:
            eff_rvc_path = validate_voice_media_proxy_path(eff_rvc_raw)
        except FilmsError as exc:
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"{clip_prefix}invalid rvc_model_gcs_path '{eff_rvc_raw}': {exc.message}",
                status_code=400,
                details={"voice_id": vid, "object_path": eff_rvc_raw, "clip_index": clip_index},
            ) from exc
        if Path(eff_rvc_path).suffix.lower() not in VALID_RVC_MODEL_EXTENSIONS:
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"{clip_prefix}rvc_model_gcs_path '{eff_rvc_path}' must have suffix in {VALID_RVC_MODEL_EXTENSIONS}.",
                status_code=400,
                details={"voice_id": vid, "object_path": eff_rvc_path, "clip_index": clip_index},
            )
        if vid and eff_rvc_path.startswith(VOICE_LIBRARY_PREFIX):
            expected_folder = build_structured_voice_paths(vid)["folder_prefix"]
            if not eff_rvc_path.startswith(expected_folder):
                raise FilmsValidationError(
                    "MISSING_VOICE_STUDIO_REFERENCE",
                    f"{clip_prefix}rvc_model_gcs_path '{eff_rvc_path}' is outside '{expected_folder}'.",
                    status_code=400,
                    details={"voice_id": vid, "object_path": eff_rvc_path, "clip_index": clip_index},
                )
        try:
            rvc_head = gcs_store.head_object(eff_rvc_path)
        except GCSStorageError as exc:
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"{clip_prefix}failed verifying RVC model '{eff_rvc_path}' in GCS: {exc.message}",
                status_code=400,
                details={"voice_id": vid, "object_path": eff_rvc_path, "clip_index": clip_index},
            ) from exc
        rvc_size = int((rvc_head or {}).get("size_bytes") or (rvc_head or {}).get("size") or 0) if isinstance(rvc_head, Mapping) else 0
        if rvc_head is None or rvc_size <= 0:
            raise FilmsValidationError(
                "MISSING_VOICE_STUDIO_REFERENCE",
                f"{clip_prefix}configured RVC model '{eff_rvc_path}' for voice '{vid or master_path}' is missing or empty in GCS.",
                status_code=400,
                details={
                    "voice_id": vid,
                    "object_path": eff_rvc_path,
                    "master_ref_gcs_path": master_path,
                    "clip_index": clip_index,
                },
            )

    bucket_name = getattr(gcs_store, "bucket", None)
    fallback_uri = f"gs://{bucket_name}/{master_path}" if bucket_name else master_path
    advisories = evaluate_voice_reference_hygiene(
        voice_meta,
        voice_id=vid,
        rvc_model_gcs_path=eff_rvc_path,
        clip_index=clip_index,
    )
    return {
        "ok": True,
        "voice_id": vid,
        "structured": bool(resolved["structured"]),
        "master_ref_gcs_path": master_path,
        "gcs_uri": str(head.get("gcs_uri") or fallback_uri),
        "generation": str(head.get("generation") or ""),
        "size_bytes": size_bytes,
        "voice_meta": voice_meta,
        "rvc_model_gcs_path": eff_rvc_path,
        "voice_ref_advisories": advisories,
    }


# ===========================================================================
# Section B — Colab GPU Tier & Dependency Coexistence Policy Validators (§2)
# ===========================================================================
def _parse_version_tuple(raw: Any, *, parts: int = 3) -> Optional[Tuple[int, ...]]:
    if not isinstance(raw, str):
        return None
    m = _VERSION_INT_PREFIX_RE.match(raw.strip())
    if m is None:
        return None
    nums = [int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)]
    return tuple(nums[:parts])


def classify_colab_gpu_tier(
    vram_gib: float,
    *,
    cuda_available: bool = True,
    nvme_free_gib: Optional[float] = None,
    requested_capability: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Enforces FS-041 §2.1 Colab hardware tier matrix & NVMe floor fail-fast.
    Never silently degrades unsupported GPUs to CPU or allows LoRA on T4 (`< 21 GiB`).
    """
    if not isinstance(cuda_available, bool):
        raise FilmsValidationError(
            "INSUFFICIENT_GPU_VRAM",
            f"cuda_available must be a boolean (got {cuda_available!r}).",
            status_code=400,
        )
    if isinstance(vram_gib, bool) or not isinstance(vram_gib, (int, float)) or not math.isfinite(float(vram_gib)):
        raise FilmsValidationError(
            "INSUFFICIENT_GPU_VRAM",
            f"vram_gib must be a finite number (got {vram_gib!r}).",
            status_code=400,
        )
    eff_vram = float(vram_gib)
    if not cuda_available or eff_vram < MIN_GPU_VRAM_GIB:
        raise FilmsValidationError(
            "INSUFFICIENT_GPU_VRAM",
            (
                f"Voice Studio requires a CUDA GPU with >= {MIN_GPU_VRAM_GIB:.1f} GiB VRAM "
                f"(detected cuda_available={cuda_available}, vram_gib={eff_vram:.2f}). "
                "Silent CPU fallback is prohibited."
            ),
            status_code=400,
            details={"cuda_available": cuda_available, "vram_gib": eff_vram, "min_vram_gib": MIN_GPU_VRAM_GIB},
        )

    eff_nvme: Optional[float] = None
    if nvme_free_gib is not None:
        if (
            isinstance(nvme_free_gib, bool)
            or not isinstance(nvme_free_gib, (int, float))
            or not math.isfinite(float(nvme_free_gib))
        ):
            raise FilmsValidationError(
                "INSUFFICIENT_NVME_SPACE",
                f"nvme_free_gib must be a finite number when supplied (got {nvme_free_gib!r}).",
                status_code=400,
            )
        eff_nvme = float(nvme_free_gib)
        if eff_nvme < MIN_NVME_FREE_GIB:
            raise FilmsValidationError(
                "INSUFFICIENT_NVME_SPACE",
                (
                    f"Colab NVMe free space ({eff_nvme:.2f} GiB) is below the required "
                    f"{MIN_NVME_FREE_GIB:.1f} GiB floor for VoxCPM2 + Qwen3-TTS weights and scratch."
                ),
                status_code=400,
                details={"nvme_free_gib": eff_nvme, "min_nvme_free_gib": MIN_NVME_FREE_GIB},
            )

    if eff_vram < LORA_MIN_VRAM_GIB:
        policy: Dict[str, Any] = {
            "tier": "t4",
            "label": "NVIDIA T4 (16 GiB Class — Inference Only)",
            "vram_gib": round(eff_vram, 2),
            "nvme_free_gib": round(eff_nvme, 2) if eff_nvme is not None else None,
            "qwen_dtype": "float16",
            "voxcpm_dtype": "bfloat16",
            "voxcpm_vae_dtype": "float32",
            "attn_implementation": "sdpa",
            "code2wav_max_batch": T4_CODE2WAV_MAX_BATCH,
            "max_resident_models": 1,
            "allow_lora": False,
            "allow_full_sft": False,
            "recommended_lora_batch_size": None,
            "recommended_lora_grad_accum_steps": None,
            "warnings": [
                "T4 (SM 7.5) lacks native BF16 tensor cores: strict single-model residency, Code2Wav batch <= 4, and VoxCPM2 LoRA disabled."
            ],
        }
    elif eff_vram < A100_MIN_VRAM_GIB:
        policy = {
            "tier": "l4",
            "label": "NVIDIA L4 (24 GiB Class — Recommended Default)",
            "vram_gib": round(eff_vram, 2),
            "nvme_free_gib": round(eff_nvme, 2) if eff_nvme is not None else None,
            "qwen_dtype": "bfloat16",
            "voxcpm_dtype": "bfloat16",
            "voxcpm_vae_dtype": "float32",
            "attn_implementation": "sdpa",
            "code2wav_max_batch": 8,
            "max_resident_models": 1,
            "allow_lora": True,
            "allow_full_sft": False,
            "recommended_lora_batch_size": 2,
            "recommended_lora_grad_accum_steps": 8,
            "warnings": [],
        }
    else:
        policy = {
            "tier": "a100_h100",
            "label": "NVIDIA A100 / H100 (40–80 GiB Class)",
            "vram_gib": round(eff_vram, 2),
            "nvme_free_gib": round(eff_nvme, 2) if eff_nvme is not None else None,
            "qwen_dtype": "bfloat16",
            "voxcpm_dtype": "bfloat16",
            "voxcpm_vae_dtype": "float32",
            "attn_implementation": "sdpa",
            "code2wav_max_batch": 16,
            "max_resident_models": 2,
            "allow_lora": True,
            "allow_full_sft": eff_vram >= FULL_SFT_MIN_VRAM_GIB,
            "recommended_lora_batch_size": 4,
            "recommended_lora_grad_accum_steps": 4,
            "warnings": [],
        }

    if requested_capability is not None and str(requested_capability).strip():
        cap = str(requested_capability).strip().lower()
        if cap in ("qwen3_sft", "qwen_sft", "sft_12hz"):
            raise FilmsValidationError(
                "QWEN_SFT_PROHIBITED",
                "Upstream Qwen3-TTS SFT (sft_12hz.py) is broken and strictly prohibited. Use VoxCPM2 LoRA instead.",
                status_code=400,
            )
        if cap in ("lora", "voxcpm2_lora", "voice_lora_train") and not policy["allow_lora"]:
            raise FilmsValidationError(
                "INSUFFICIENT_VRAM_FOR_LORA",
                (
                    f"VoxCPM2 LoRA training requires >= {LORA_MIN_VRAM_GIB:.1f} GiB VRAM (Colab L4/A100); "
                    f"detected {eff_vram:.2f} GiB ({policy['tier']})."
                ),
                status_code=400,
                details={"vram_gib": eff_vram, "required_vram_gib": LORA_MIN_VRAM_GIB, "tier": policy["tier"]},
            )
        if cap in ("full_sft", "voxcpm2_full_sft") and not policy["allow_full_sft"]:
            raise FilmsValidationError(
                "INSUFFICIENT_VRAM_FOR_FULL_SFT",
                (
                    f"VoxCPM2 Full SFT requires >= {FULL_SFT_MIN_VRAM_GIB:.1f} GiB VRAM (Colab A100/H100); "
                    f"detected {eff_vram:.2f} GiB ({policy['tier']})."
                ),
                status_code=400,
                details={"vram_gib": eff_vram, "required_vram_gib": FULL_SFT_MIN_VRAM_GIB, "tier": policy["tier"]},
            )

    return policy


def validate_colab_environment_versions(
    *,
    torch_version: str,
    transformers_version: str,
    accelerate_version: str,
    python_version: Optional[str] = None,
    cuda_available: bool = True,
    voxcpm_has_seed: bool = True,
    voxcpm_denoiser_loaded: bool = False,
    gcc_available: bool = True,
    voxcpm_optimize_requested: bool = True,
) -> Dict[str, Any]:
    """
    Enforces FS-041 §2.2 dependency coexistence invariants & EC-01..EC-04, EC-15 fail-fast.
    """
    if python_version is not None:
        py_tup = _parse_version_tuple(python_version, parts=2)
        if py_tup is None or py_tup < MIN_PYTHON_VERSION or py_tup >= MAX_PYTHON_VERSION_EXCLUSIVE:
            raise FilmsValidationError(
                "UNSUPPORTED_PYTHON_VERSION",
                (
                    f"Colab Voice Studio requires Python >= {MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]} "
                    f"and < {MAX_PYTHON_VERSION_EXCLUSIVE[0]}.{MAX_PYTHON_VERSION_EXCLUSIVE[1]} "
                    f"(got {python_version!r})."
                ),
                status_code=400,
                details={"python_version": python_version},
            )

    torch_tup = _parse_version_tuple(torch_version, parts=3)
    if torch_tup is None or torch_tup < MIN_TORCH_VERSION or torch_tup >= MAX_TORCH_VERSION_EXCLUSIVE:
        raise FilmsValidationError(
            "UNSUPPORTED_TORCH_VERSION",
            (
                f"PyTorch must satisfy >= 2.5.0 and < 2.16.0 (PyTorch 2.16+ removes @torch.jit.script "
                f"and breaks VoxCPM2 AudioVAE, Issue #496; got {torch_version!r})."
            ),
            status_code=400,
            details={"torch_version": torch_version},
        )

    if not isinstance(cuda_available, bool) or not cuda_available:
        raise FilmsValidationError(
            "INSUFFICIENT_GPU_VRAM",
            "torch.cuda.is_available() is False. Voice Studio requires an active CUDA GPU runtime.",
            status_code=400,
        )

    tf_ver = str(transformers_version or "").strip()
    if tf_ver != REQUIRED_TRANSFORMERS_VERSION:
        raise FilmsValidationError(
            "TRANSFORMERS_VERSION_CONFLICT",
            (
                f"Expected transformers=={REQUIRED_TRANSFORMERS_VERSION} (required by qwen-tts==0.1.1, "
                f"Issue #237), got {transformers_version!r}. Install VoxCPM with --no-deps."
            ),
            status_code=400,
            details={"expected": REQUIRED_TRANSFORMERS_VERSION, "actual": tf_ver},
        )

    acc_ver = str(accelerate_version or "").strip()
    if acc_ver != REQUIRED_ACCELERATE_VERSION:
        raise FilmsValidationError(
            "ACCELERATE_VERSION_CONFLICT",
            f"Expected accelerate=={REQUIRED_ACCELERATE_VERSION}, got {accelerate_version!r}.",
            status_code=400,
            details={"expected": REQUIRED_ACCELERATE_VERSION, "actual": acc_ver},
        )

    if not voxcpm_has_seed:
        raise FilmsValidationError(
            "OUTDATED_VOXCPM_BUILD",
            (
                "Installed VoxCPM.generate() lacks the 'seed' parameter (stale PyPI 2.0.3 detected, "
                f"Issue #351). Install GitHub main @{VOXCPM2_PINNED_COMMIT} with --no-deps."
            ),
            status_code=400,
            details={"required_commit": VOXCPM2_PINNED_COMMIT},
        )

    if voxcpm_denoiser_loaded:
        raise FilmsValidationError(
            "VOXCPM_DENOISER_FORBIDDEN",
            "VoxCPM2 MUST initialize with load_denoiser=False (model.denoiser is None) to prevent ModelScope pulls and 16kHz timbre degradation.",
            status_code=400,
        )

    warnings: List[str] = []
    effective_optimize = bool(voxcpm_optimize_requested and gcc_available)
    if voxcpm_optimize_requested and not gcc_available:
        warnings.append(
            "gcc is unavailable on this Colab VM (VoxCPM Issue #419); falling back deterministically to optimize=False."
        )

    return {
        "ok": True,
        "python_version": python_version,
        "torch_version": torch_version,
        "transformers_version": tf_ver,
        "accelerate_version": acc_ver,
        "cuda_available": True,
        "voxcpm_has_seed": True,
        "voxcpm_denoiser_loaded": False,
        "gcc_available": bool(gcc_available),
        "voxcpm_optimize_requested": bool(voxcpm_optimize_requested),
        "effective_voxcpm_optimize": effective_optimize,
        "attn_implementation": "sdpa",
        "pytorch_cuda_alloc_conf": "expandable_segments:True",
        "use_hf_home_env_cache": True,
        "warnings": warnings,
    }


# ===========================================================================
# Section C — Official `VoxCPM2` Synthesis, Sanitization, Tagging & Chunking
# ===========================================================================
def sanitize_voxcpm_control(control: Optional[str]) -> str:
    """
    Strips all nested ASCII and full-width parentheses `(`, `)`, `（`, `）`
    from a VoxCPM2 control cue and collapses whitespace/newlines to single spaces
    (matching official `OpenBMB/VoxCPM` `app.py:325`).
    """
    if control is None:
        return ""
    if not isinstance(control, str):
        raise FilmsValidationError(
            "INVALID_VOXCPM_CONTROL",
            f"VoxCPM2 control must be a string or null (got {type(control).__name__}).",
            status_code=400,
        )
    stripped = _VOXCPM_PAREN_RE.sub("", control)
    return re.sub(r"\s+", " ", stripped).strip()


def normalize_voxcpm_text_whitespace(text: str) -> str:
    """
    BUG-04: Deterministically collapses embedded CR/LF newlines, tabs, and runs of
    Unicode whitespace to single ASCII spaces so single-take `VoxCPM.generate` and
    multi-take/chunk `generate_with_prompt_cache` are bit-consistent.
    """
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _is_cjk_no_space_boundary_char(ch: str) -> bool:
    if not ch:
        return False
    cp = ord(ch)
    return (
        (0x3000 <= cp <= 0x30FF)
        or (0x3400 <= cp <= 0x4DBF)
        or (0x4E00 <= cp <= 0x9FFF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0xFF00 <= cp <= 0xFFEF)
        or (0x20000 <= cp <= 0x2EBEF)
    )


def _is_cjk_or_hangul_char(ch: str) -> bool:
    if not ch:
        return False
    cp = ord(ch)
    return (
        (0x3040 <= cp <= 0x309F)
        or (0x30A0 <= cp <= 0x30FF)
        or (0x31F0 <= cp <= 0x31FF)
        or (0x3400 <= cp <= 0x4DBF)
        or (0x4E00 <= cp <= 0x9FFF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0x20000 <= cp <= 0x2EBEF)
        or (0xAC00 <= cp <= 0xD7AF)
        or (0x1100 <= cp <= 0x11FF)
        or (0x3130 <= cp <= 0x318F)
    )


def format_voxcpm_wire_prompt_text(prompt_text: Optional[str]) -> Optional[str]:
    """
    BUG-01 + BUG-04: Normalizes whitespace on `prompt_text` and ensures non-CJK
    prompts end with a single ASCII space `' '` on the wire so upstream
    `OpenBMB/VoxCPM` (`prompt_text + target_text`) never fuses boundary words
    (e.g., `democratsStarling`), while persisted metadata keeps trimmed `prompt_text`.
    """
    if prompt_text is None:
        return None
    clean = normalize_voxcpm_text_whitespace(str(prompt_text))
    if not clean:
        return None
    if _is_cjk_no_space_boundary_char(clean[-1]):
        return clean
    return clean + " "


def evaluate_transcript_duration_sanity(
    transcript: str,
    reference_duration_sec: Optional[float],
) -> Dict[str, Any]:
    """
    Pure deterministic Transcript-vs-Duration Sanity Guard (FS-043 §2.2 #3, EC-01, EC-02).
    Enforced on `VoxCPM2 Ultimate` (`ultimate_clone`) and `Qwen3-TTS Base` ICL
    (`x_vector_only_mode=False`) whenever `reference_duration_sec >= 6.0s`:
      - Latin / space-delimited alphabetic scripts (`>= 50%` Latin letters):
        `words_per_sec` must lie in `[0.75, 5.5]`.
      - CJK / non-space-delimited scripts:
        `chars_per_sec` must lie in `[1.2, 11.0]`.
    """
    raw = str(transcript or "")
    stripped = _BRACKET_TOKEN_RE.sub(" ", raw)
    stripped = _PHONEME_OVERRIDE_RE.sub(" ", stripped)
    plain = re.sub(r"\s+", " ", stripped).strip()

    total_letters = 0
    latin_letters = 0
    cjk_chars = 0
    for ch in plain:
        if ch.isalpha():
            total_letters += 1
            if "LATIN" in unicodedata.name(ch, ""):
                latin_letters += 1
            if _is_cjk_or_hangul_char(ch):
                cjk_chars += 1

    if total_letters > 0 and (latin_letters / float(total_letters)) >= 0.50:
        script_class = "latin"
        unit = "words_per_sec"
        count = len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", plain, flags=re.UNICODE))
        min_rate = TRANSCRIPT_LATIN_MIN_WPS
        max_rate = TRANSCRIPT_LATIN_MAX_WPS
    elif cjk_chars > 0 and (cjk_chars / float(max(1, total_letters))) >= 0.50:
        script_class = "cjk"
        unit = "chars_per_sec"
        count = sum(1 for ch in plain if ch.isalnum())
        min_rate = TRANSCRIPT_CJK_MIN_CPS
        max_rate = TRANSCRIPT_CJK_MAX_CPS
    elif len(plain.split()) <= 2 and total_letters >= 10:
        script_class = "non_space_other"
        unit = "chars_per_sec"
        count = sum(1 for ch in plain if ch.isalnum())
        min_rate = TRANSCRIPT_CJK_MIN_CPS
        max_rate = TRANSCRIPT_CJK_MAX_CPS
    else:
        script_class = "alphabetic_other"
        unit = "words_per_sec"
        count = len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", plain, flags=re.UNICODE))
        min_rate = TRANSCRIPT_LATIN_MIN_WPS
        max_rate = TRANSCRIPT_LATIN_MAX_WPS

    dur: Optional[float] = None
    if (
        reference_duration_sec is not None
        and not isinstance(reference_duration_sec, bool)
        and isinstance(reference_duration_sec, (int, float))
        and math.isfinite(float(reference_duration_sec))
        and float(reference_duration_sec) > 0.0
    ):
        dur = float(reference_duration_sec)

    if dur is None or dur < TRANSCRIPT_SANITY_MIN_DURATION_SEC:
        return {
            "ok": True,
            "enforced": False,
            "code": None,
            "direction": None,
            "reference_duration_sec": round(dur, 4) if dur is not None else None,
            "script_class": script_class,
            "unit": unit,
            "count": int(count),
            "rate": round(float(count) / dur, 4) if (dur is not None and dur > 0.0) else None,
            "min_rate": min_rate,
            "max_rate": max_rate,
            "message": None,
        }

    rate = float(count) / dur
    eps = 1e-9
    if (rate + eps) >= min_rate and (rate - eps) <= max_rate:
        return {
            "ok": True,
            "enforced": True,
            "code": None,
            "direction": None,
            "reference_duration_sec": round(dur, 4),
            "script_class": script_class,
            "unit": unit,
            "count": int(count),
            "rate": round(rate, 4),
            "min_rate": min_rate,
            "max_rate": max_rate,
            "message": None,
        }

    direction = "too_short" if rate < min_rate else "too_long"
    unit_label = "words/sec" if unit == "words_per_sec" else "chars/sec"
    count_label = "words" if unit == "words_per_sec" else "chars"
    qual = "too short for" if direction == "too_short" else "too long/dense for"
    message = (
        f"Reference transcript ({count} {count_label}) is {qual} the {dur:.2f}s reference audio "
        f"(computed rate {rate:.2f} {unit_label}; expected [{min_rate:.2f}, {max_rate:.2f}] {unit_label}). "
        "A mismatched or partial reference transcript causes garbled or cut-off cloning. "
        "Remedies: (a) switch to VoxCPM2 Controllable (no reference transcript required), or "
        "(b) run Auto-Transcribe / provide the complete verbatim transcript of the entire reference clip (0.0s to end)."
    )
    return {
        "ok": False,
        "enforced": True,
        "code": "TRANSCRIPT_DURATION_MISMATCH",
        "direction": direction,
        "reference_duration_sec": round(dur, 4),
        "script_class": script_class,
        "unit": unit,
        "count": int(count),
        "rate": round(rate, 4),
        "min_rate": min_rate,
        "max_rate": max_rate,
        "message": message,
    }


def validate_transcript_duration_sanity(
    transcript: str,
    reference_duration_sec: Optional[float],
) -> Dict[str, Any]:
    """Fail-fast wrapper raising `HTTP 400` `TRANSCRIPT_DURATION_MISMATCH` on speaking-rate violations."""
    res = evaluate_transcript_duration_sanity(transcript, reference_duration_sec)
    if not res["ok"]:
        raise FilmsValidationError(
            "TRANSCRIPT_DURATION_MISMATCH",
            str(res["message"]),
            status_code=400,
            details=res,
        )
    return res


def format_voxcpm_wire_text(
    mode: str,
    target_text: str,
    control: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Formats exact wire `text` passed to `VoxCPM.generate()` for each of the 3 official modes:
      - `voice_design`: `f"({sanitized_control}){target_text}"` (zero space after `)`)
      - `controllable_clone`: `f"({sanitized_control}){target_text}"` if control non-empty else `target_text`
      - `ultimate_clone`: plain `target_text` ONLY; non-empty `control` fails fast (`INVALID_VOXCPM_MODE_CONFLICT`).
    """
    norm_mode = str(mode or "").strip().lower()
    if norm_mode not in VALID_VOXCPM2_MODES:
        raise FilmsValidationError(
            "INVALID_VOXCPM_MODE",
            f"Unsupported VoxCPM2 synthesis mode '{mode}'. Expected one of {VALID_VOXCPM2_MODES}.",
            status_code=400,
        )
    if not isinstance(target_text, str) or not target_text.strip():
        raise FilmsValidationError(
            "MISSING_TEXT",
            "VoxCPM2 target text must be a non-empty string.",
            status_code=400,
        )
    clean_text = normalize_voxcpm_text_whitespace(target_text)

    if norm_mode == "ultimate_clone":
        if control is not None and str(control).strip():
            raise FilmsValidationError(
                "INVALID_VOXCPM_MODE_CONFLICT",
                (
                    "VoxCPM2 Ultimate Cloning (reference_wav_path + prompt_wav_path + prompt_text) "
                    "forbids (control) prompts because VoxCPM2 concatenates prompt_text + text and "
                    "would speak the control instruction aloud (Issues #360/#465). Use 'controllable_clone' "
                    "without prompt_wav_path/prompt_text for mood steering."
                ),
                status_code=400,
            )
        return clean_text, ""

    sanitized_control = sanitize_voxcpm_control(control)
    if norm_mode == "voice_design":
        if not sanitized_control:
            raise FilmsValidationError(
                "MISSING_VOXCPM_CONTROL",
                "VoxCPM2 Mode 1 (voice_design) requires a non-empty natural-language control description.",
                status_code=400,
            )
        return f"({sanitized_control}){clean_text}", sanitized_control

    # Mode 2: controllable_clone
    if sanitized_control:
        return f"({sanitized_control}){clean_text}", sanitized_control
    return clean_text, ""


def lint_voxcpm_inline_tags(text: str) -> Dict[str, Any]:
    """
    Validates all `[...]` inline non-verbal tags against VoxCPM2's exact 11-tag
    case-sensitive enum and detects `{...}` phoneme overrides.
    """
    if not isinstance(text, str):
        raise FilmsValidationError("MISSING_TEXT", "text must be a string.", status_code=400)

    found_tags = _BRACKET_TOKEN_RE.findall(text)
    invalid_tags = [tok for tok in found_tags if tok not in _VOXCPM2_INLINE_TAG_SET]
    if invalid_tags:
        raise FilmsValidationError(
            "INVALID_VOXCPM_INLINE_TAG",
            (
                f"Unsupported or wrongly cased VoxCPM2 inline tag(s): {', '.join(invalid_tags)}. "
                f"Valid case-sensitive tags: {', '.join(VOXCPM2_INLINE_TAGS)}."
            ),
            status_code=400,
            details={"invalid_tags": invalid_tags, "valid_tags": list(VOXCPM2_INLINE_TAGS)},
        )

    has_phonemes = bool(_PHONEME_OVERRIDE_RE.search(text))
    warnings: List[str] = []
    if _STACKED_TAG_RE.search(text):
        warnings.append("Avoid stacking VoxCPM2 inline non-verbal tags back-to-back (e.g. '[laughing][sigh]').")
    if len(found_tags) > 2:
        warnings.append(
            f"Line contains {len(found_tags)} inline non-verbal tags; official VoxCPM2 guidance recommends at most 1–2 per short line."
        )

    return {
        "inline_tags": found_tags,
        "has_phoneme_overrides": has_phonemes,
        "warnings": warnings,
    }


def _split_into_sentences(text: str) -> List[str]:
    """
    Pure-stdlib deterministic sentence splitter supporting ASCII (`.`, `!`, `?`)
    and CJK (`。`, `！`, `？`) boundaries while preserving common abbreviations
    (`Mr.`, `Dr.`, `e.g.`, `i.e.`), ellipses, decimals, and closing quotes/brackets.
    """
    cleaned = re.sub(r"\s+", " ", str(text or "").strip())
    if not cleaned:
        return []

    sentences: List[str] = []
    start = 0
    n = len(cleaned)
    i = 0
    closing_chars = "\"'”’)]」』》】"

    while i < n:
        ch = cleaned[i]
        is_cjk_end = ch in "。！？"
        is_ascii_end = ch in ".!?"

        if not is_cjk_end and not is_ascii_end:
            i += 1
            continue

        # Consume repeated terminal punctuation (e.g. '...', '?!', '!!')
        end = i
        while end + 1 < n and cleaned[end + 1] in ".!?。！？":
            end += 1

        # Skip decimal numbers like `3.14`
        if (
            ch == "."
            and end == i
            and i > 0
            and i + 1 < n
            and cleaned[i - 1].isdigit()
            and cleaned[i + 1].isdigit()
        ):
            i += 1
            continue

        # Skip common abbreviations like `Dr.`, `Mr.`, `e.g.`, `i.e.`, `U.S.`
        if ch == "." and end == i:
            # Grab token ending at i
            tok_start = i
            while tok_start > start and not cleaned[tok_start - 1].isspace():
                tok_start -= 1
            token = cleaned[tok_start : i + 1].lstrip("\"'([")
            if token.lower() in _COMMON_ABBREVIATIONS or re.fullmatch(r"(?:[A-Za-z]\.){2,}", token):
                i += 1
                continue

        # Consume trailing closing quotes/brackets
        j = end + 1
        while j < n and cleaned[j] in closing_chars:
            j += 1

        if is_cjk_end or j >= n or cleaned[j].isspace():
            seg = cleaned[start:j].strip()
            if seg:
                sentences.append(seg)
            while j < n and cleaned[j].isspace():
                j += 1
            start = j
            i = j
        else:
            i = end + 1

    if start < n:
        tail = cleaned[start:].strip()
        if tail:
            sentences.append(tail)

    return sentences


def chunk_dialogue_sentences(text: str, *, max_sentences: int = 3) -> Dict[str, Any]:
    """
    Chunks dialogue scripts into deterministic `1..max_sentences` segments (`max_sentences` in `1..3`)
    to prevent confirmed long-text distortion/screeching (`VoxCPM #234/#372`, `Qwen3-TTS #239`)
    and emits an advisory warning on isolated `< 1s` short single-word utterances (`VoxCPM #357`).
    """
    if not isinstance(text, str) or not text.strip():
        raise FilmsValidationError("MISSING_TEXT", "Dialogue text must be a non-empty string.", status_code=400)
    if isinstance(max_sentences, bool) or not isinstance(max_sentences, int) or max_sentences < 1 or max_sentences > 3:
        raise FilmsValidationError(
            "INVALID_CHUNK_SIZE",
            f"max_sentences must be an integer in [1, 3] (got {max_sentences!r}).",
            status_code=400,
        )

    sentences = _split_into_sentences(text)
    if not sentences:
        sentences = [text.strip()]

    chunks: List[str] = []
    for idx in range(0, len(sentences), max_sentences):
        chunks.append(" ".join(sentences[idx : idx + max_sentences]))

    # Check isolated short utterance (< 1s risk, VoxCPM #357)
    stripped_for_words = _BRACKET_TOKEN_RE.sub(" ", text)
    stripped_for_words = _PHONEME_OVERRIDE_RE.sub(" ", stripped_for_words)
    tokens = _SPOKEN_TOKEN_RE.findall(stripped_for_words)
    joined_plain = "".join(tokens)
    short_warning: Optional[str] = None
    if len(tokens) <= 1 and len(joined_plain) <= 8:
        short_warning = (
            "Isolated single-word / <1s utterance detected (VoxCPM Issue #357): "
            "short utterances risk end-word truncation; consider adding brief surrounding context or punctuation."
        )

    return {
        "chunks": chunks,
        "sentence_count": len(sentences),
        "was_chunked": len(chunks) > 1,
        "short_utterance_warning": short_warning,
    }


def validate_voxcpm2_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Pure side-effect-free validator enforcing ALL official `openbmb/VoxCPM2`
    §3.1–§3.3 input, mode, sanitization, normalization, tag, context-window, and
    chunking contracts fail-fast.
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "VoxCPM2 request payload must be a JSON object.", status_code=400)

    # §3.1 / EC-04: Denoiser strictly forbidden
    raw_load_denoiser = payload.get("load_denoiser", False)
    raw_denoise = payload.get("denoise", False)
    if not isinstance(raw_load_denoiser, bool) or raw_load_denoiser:
        raise FilmsValidationError(
            "VOXCPM_DENOISER_FORBIDDEN",
            "VoxCPM2 load_denoiser MUST be False (prevents ModelScope ZipEnhancer pull and 16kHz timbre degradation).",
            status_code=400,
        )
    if not isinstance(raw_denoise, bool) or raw_denoise:
        raise FilmsValidationError(
            "VOXCPM_DENOISER_FORBIDDEN",
            "VoxCPM2 denoise MUST be False (reference audio cleanup runs explicitly via the audio hygiene pipeline).",
            status_code=400,
        )

    # §3.3: Streaming disables retry_badcase upstream -> forbidden in studio rendering
    raw_streaming = payload.get("streaming", False)
    if not isinstance(raw_streaming, bool) or raw_streaming:
        raise FilmsValidationError(
            "VOXCPM_STREAMING_UNSUPPORTED",
            "VoxCPM2 streaming=True disables retry_badcase upstream and is prohibited for studio synthesis.",
            status_code=400,
        )

    raw_mode = payload.get("synthesis_mode") if payload.get("synthesis_mode") is not None else payload.get("mode")
    mode = str(raw_mode or "").strip().lower()
    if mode not in VALID_VOXCPM2_MODES:
        raise FilmsValidationError(
            "INVALID_VOXCPM_MODE",
            f"Unsupported VoxCPM2 mode '{raw_mode}'. Expected one of {VALID_VOXCPM2_MODES}.",
            status_code=400,
        )

    raw_text = payload.get("text") if payload.get("text") is not None else payload.get("target_text")
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise FilmsValidationError("MISSING_TEXT", "VoxCPM2 synthesis requires non-empty 'text'.", status_code=400)
    target_text = normalize_voxcpm_text_whitespace(raw_text)

    raw_control = payload.get("control")
    if raw_control is not None and not isinstance(raw_control, str):
        raise FilmsValidationError("INVALID_VOXCPM_CONTROL", "control must be a string or null.", status_code=400)
    has_raw_control = bool(raw_control is not None and raw_control.strip())

    raw_ref_wav = payload.get("reference_wav_path") or payload.get("ref_audio_gcs_path")
    ref_wav = str(raw_ref_wav).strip() if raw_ref_wav is not None and str(raw_ref_wav).strip() else None

    raw_prompt_wav = payload.get("prompt_wav_path")
    prompt_wav = str(raw_prompt_wav).strip() if raw_prompt_wav is not None and str(raw_prompt_wav).strip() else None

    raw_prompt_text = payload.get("prompt_text")
    prompt_text = (
        normalize_voxcpm_text_whitespace(str(raw_prompt_text))
        if raw_prompt_text is not None and str(raw_prompt_text).strip()
        else None
    )
    wire_prompt_text = format_voxcpm_wire_prompt_text(prompt_text)

    # Universal EC-05 mutual-exclusion guard: NEVER combine (control) with prompt_wav_path or prompt_text
    if has_raw_control and (prompt_wav is not None or prompt_text is not None):
        raise FilmsValidationError(
            "INVALID_VOXCPM_MODE_CONFLICT",
            (
                "Cannot combine (control) with prompt_wav_path / prompt_text: VoxCPM2 concatenates "
                "prompt_text + target_text and will speak the control description aloud (Issues #360/#465)."
            ),
            status_code=400,
        )

    # Exact Mode 1 / 2 / 3 structural validation
    if mode == "voice_design":
        if ref_wav is not None or prompt_wav is not None or prompt_text is not None:
            raise FilmsValidationError(
                "INVALID_VOXCPM_MODE_CONFLICT",
                "VoxCPM2 Mode 1 (voice_design) forbids reference_wav_path, prompt_wav_path, and prompt_text.",
                status_code=400,
            )
    elif mode == "controllable_clone":
        if prompt_wav is not None or prompt_text is not None:
            raise FilmsValidationError(
                "INVALID_VOXCPM_MODE_CONFLICT",
                "VoxCPM2 Mode 2 (controllable_clone) forbids prompt_wav_path and prompt_text; use reference_wav_path + optional control only.",
                status_code=400,
            )
        if ref_wav is None:
            raise FilmsValidationError(
                "MISSING_REFERENCE_AUDIO",
                "VoxCPM2 Mode 2 (controllable_clone) requires reference_wav_path.",
                status_code=400,
            )
    else:  # ultimate_clone
        if has_raw_control:
            raise FilmsValidationError(
                "INVALID_VOXCPM_MODE_CONFLICT",
                "VoxCPM2 Mode 3 (ultimate_clone) forbids control prompts (Issues #360/#465).",
                status_code=400,
            )
        if ref_wav is None:
            raise FilmsValidationError(
                "MISSING_REFERENCE_AUDIO",
                "VoxCPM2 Mode 3 (ultimate_clone) requires reference_wav_path.",
                status_code=400,
            )
        if (prompt_wav is None) != (prompt_text is None) or prompt_wav is None or prompt_text is None:
            raise FilmsValidationError(
                "MISSING_PROMPT_TEXT_OR_WAV",
                "VoxCPM2 Mode 3 (ultimate_clone) requires BOTH prompt_wav_path and non-empty verbatim prompt_text.",
                status_code=400,
            )
        if prompt_wav != ref_wav:
            raise FilmsValidationError(
                "MISMATCHED_ULTIMATE_CLONE_WAV",
                (
                    f"VoxCPM2 Mode 3 (ultimate_clone) requires prompt_wav_path ('{prompt_wav}') to match "
                    f"reference_wav_path ('{ref_wav}') exactly."
                ),
                status_code=400,
            )

    wire_text, sanitized_control = format_voxcpm_wire_text(mode, target_text, raw_control)
    lint_info = lint_voxcpm_inline_tags(target_text)

    # EC-06: normalize=False required whenever control, inline tags, or phonemes are active
    raw_normalize = payload.get("normalize", False)
    if not isinstance(raw_normalize, bool):
        raise FilmsValidationError(
            "VOXCPM_NORMALIZE_UNSAFE",
            f"normalize must be a boolean (got {raw_normalize!r}).",
            status_code=400,
        )
    if raw_normalize and (
        bool(sanitized_control) or bool(lint_info["inline_tags"]) or bool(lint_info["has_phoneme_overrides"])
    ):
        raise FilmsValidationError(
            "VOXCPM_NORMALIZE_UNSAFE",
            "normalize=True is forbidden when (control), inline [tags], or {phonemes} are active (EC-06).",
            status_code=400,
        )

    # Inference numeric bounds
    raw_cfg = payload.get("cfg_value", 2.0)
    if raw_cfg is None:
        raw_cfg = 2.0
    if isinstance(raw_cfg, bool) or not isinstance(raw_cfg, (int, float)) or not math.isfinite(float(raw_cfg)):
        raise FilmsValidationError(
            "INVALID_CFG_VALUE",
            f"cfg_value must be a finite number in [0.1, 10.0] (got {raw_cfg!r}).",
            status_code=400,
        )
    cfg_value = float(raw_cfg)
    if cfg_value < 0.1 or cfg_value > 10.0:
        raise FilmsValidationError(
            "INVALID_CFG_VALUE",
            f"cfg_value {cfg_value} is outside allowed range [0.1, 10.0].",
            status_code=400,
        )

    raw_steps = payload.get("inference_timesteps", 10)
    if raw_steps is None:
        raw_steps = 10
    if isinstance(raw_steps, bool) or not isinstance(raw_steps, int) or raw_steps < 1 or raw_steps > 100:
        raise FilmsValidationError(
            "INVALID_INFERENCE_TIMESTEPS",
            f"inference_timesteps must be an integer in [1, 100] (got {raw_steps!r}).",
            status_code=400,
        )
    inference_timesteps = int(raw_steps)

    raw_min_len = payload.get("min_len", 2)
    if raw_min_len is None:
        raw_min_len = 2
    if isinstance(raw_min_len, bool) or not isinstance(raw_min_len, int) or raw_min_len < 1:
        raise FilmsValidationError(
            "INVALID_MIN_LEN",
            f"min_len must be an integer >= 1 (got {raw_min_len!r}).",
            status_code=400,
        )
    min_len = int(raw_min_len)

    raw_max_len = payload.get("max_len", 4096)
    if raw_max_len is None:
        raw_max_len = 4096
    if isinstance(raw_max_len, bool) or not isinstance(raw_max_len, int) or raw_max_len < min_len:
        raise FilmsValidationError(
            "INVALID_MAX_LEN",
            f"max_len must be an integer >= min_len ({min_len}) (got {raw_max_len!r}).",
            status_code=400,
        )
    max_len = int(raw_max_len)

    # StaticKVCache context-window guard (`estimated_prefix_tokens + max_len < 8192`)
    # BUG-03: Ultimate cloning encodes BOTH ref_audio_feat and prompt_audio_feat -> 2 * audio_patches
    audio_dur = 0.0
    for d_key in ("prompt_duration_sec", "reference_duration_sec"):
        dv = payload.get(d_key)
        if not isinstance(dv, bool) and isinstance(dv, (int, float)) and math.isfinite(float(dv)) and float(dv) > 0:
            audio_dur = max(audio_dur, float(dv))

    # FS-043 EC-01/EC-02: Enforce transcript-vs-duration sanity guard for Ultimate Cloning (>= 6.0s)
    if mode == "ultimate_clone" and prompt_text is not None and audio_dur >= TRANSCRIPT_SANITY_MIN_DURATION_SEC:
        validate_transcript_duration_sanity(prompt_text, audio_dur)

    base_audio_patches = int(math.ceil(audio_dur * VOXCPM2_LM_PATCH_HZ)) if audio_dur > 0 else 0
    if mode == "ultimate_clone":
        effective_audio_patches = 2 * base_audio_patches
    elif mode == "controllable_clone":
        effective_audio_patches = base_audio_patches
    else:
        effective_audio_patches = 0

    raw_prefix_toks = payload.get("estimated_prefix_tokens")
    if raw_prefix_toks is not None:
        if isinstance(raw_prefix_toks, bool) or not isinstance(raw_prefix_toks, int) or raw_prefix_toks < 0:
            raise FilmsValidationError(
                "VOXCPM_CONTEXT_OVERFLOW",
                f"estimated_prefix_tokens must be a non-negative integer (got {raw_prefix_toks!r}).",
                status_code=400,
            )
        estimated_prefix_tokens = int(raw_prefix_toks)
    else:
        text_chars = len(wire_prompt_text or "") + len(wire_text)
        estimated_prefix_tokens = effective_audio_patches + max(1, int(math.ceil(text_chars / 2.0)))

    if estimated_prefix_tokens + max_len >= VOXCPM2_MAX_CONTEXT_TOKENS:
        raise FilmsValidationError(
            "VOXCPM_CONTEXT_OVERFLOW",
            (
                f"estimated_prefix_tokens ({estimated_prefix_tokens}) + max_len ({max_len}) = "
                f"{estimated_prefix_tokens + max_len} meets or exceeds VoxCPM2's StaticKVCache limit "
                f"({VOXCPM2_MAX_CONTEXT_TOKENS}). Lower max_len or chunk the script."
            ),
            status_code=400,
            details={
                "estimated_prefix_tokens": estimated_prefix_tokens,
                "max_len": max_len,
                "max_context_tokens": VOXCPM2_MAX_CONTEXT_TOKENS,
            },
        )

    raw_retry = payload.get("retry_badcase", True)
    if not isinstance(raw_retry, bool):
        raise FilmsValidationError("INVALID_PAYLOAD", "retry_badcase must be a boolean.", status_code=400)
    raw_retry_max = payload.get("retry_badcase_max_times", 3)
    if isinstance(raw_retry_max, bool) or not isinstance(raw_retry_max, int) or raw_retry_max < 1 or raw_retry_max > 10:
        raise FilmsValidationError("INVALID_PAYLOAD", "retry_badcase_max_times must be an integer in [1, 10].", status_code=400)
    raw_retry_ratio = payload.get("retry_badcase_ratio_threshold", 6.0)
    if (
        isinstance(raw_retry_ratio, bool)
        or not isinstance(raw_retry_ratio, (int, float))
        or not math.isfinite(float(raw_retry_ratio))
        or float(raw_retry_ratio) <= 1.0
    ):
        raise FilmsValidationError("INVALID_PAYLOAD", "retry_badcase_ratio_threshold must be > 1.0.", status_code=400)

    raw_takes = payload.get("num_takes") if payload.get("num_takes") is not None else payload.get("audition_count", 1)
    if raw_takes is None:
        raw_takes = 1
    if isinstance(raw_takes, bool) or not isinstance(raw_takes, int) or raw_takes < 1 or raw_takes > 4:
        raise FilmsValidationError(
            "INVALID_NUM_TAKES",
            f"num_takes must be an integer in [1, 4] (got {raw_takes!r}).",
            status_code=400,
        )
    num_takes = int(raw_takes)

    raw_opt = payload.get("optimize") if payload.get("optimize") is not None else payload.get("voxcpm_optimize", True)
    if raw_opt is None:
        raw_opt = True
    if not isinstance(raw_opt, bool):
        raise FilmsValidationError("INVALID_VOXCPM_OPTIMIZE", "optimize must be a boolean.", status_code=400)

    raw_seed = payload.get("seed")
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

    raw_max_sent = payload.get("max_sentences_per_chunk", 3)
    if raw_max_sent is None:
        raw_max_sent = 3
    chunk_info = chunk_dialogue_sentences(target_text, max_sentences=raw_max_sent)
    wire_chunks = [format_voxcpm_wire_text(mode, ch, sanitized_control or None)[0] for ch in chunk_info["chunks"]]

    lora_gcs_prefix: Optional[str] = None
    raw_lora_pfx = payload.get("lora_gcs_prefix")
    if raw_lora_pfx is not None and str(raw_lora_pfx).strip():
        lp = str(raw_lora_pfx).strip()
        if not lp.endswith("/"):
            lp = lp + "/"
        if not lp.startswith(VOICE_LIBRARY_PREFIX) or ".." in lp.split("/") or "\\" in lp:
            raise FilmsValidationError(
                "INVALID_LORA_PREFIX",
                f"lora_gcs_prefix must reside under '{VOICE_LIBRARY_PREFIX}<voice_id>/lora/' (got '{raw_lora_pfx}').",
                status_code=400,
            )
        lora_gcs_prefix = lp

    warnings = list(lint_info["warnings"])
    if chunk_info["short_utterance_warning"]:
        warnings.append(chunk_info["short_utterance_warning"])

    return {
        "model_id": VOXCPM2_MODEL_ID,
        "output_sample_rate": VOXCPM2_OUTPUT_SAMPLE_RATE,
        "encoder_sample_rate": VOXCPM2_ENCODER_SAMPLE_RATE,
        "synthesis_mode": mode,
        "text": target_text,
        "control": sanitized_control,
        "wire_text": wire_text,
        "chunks": chunk_info["chunks"],
        "wire_chunks": wire_chunks,
        "sentence_count": chunk_info["sentence_count"],
        "was_chunked": chunk_info["was_chunked"],
        "reference_wav_path": ref_wav,
        "prompt_wav_path": prompt_wav,
        "prompt_text": prompt_text,
        "wire_prompt_text": wire_prompt_text,
        "reference_duration_sec": audio_dur if audio_dur > 0 else None,
        "audio_patches": effective_audio_patches,
        "lora_gcs_prefix": lora_gcs_prefix,
        "load_denoiser": False,
        "denoise": False,
        "streaming": False,
        "normalize": bool(raw_normalize),
        "cfg_value": cfg_value,
        "inference_timesteps": inference_timesteps,
        "min_len": min_len,
        "max_len": max_len,
        "estimated_prefix_tokens": estimated_prefix_tokens,
        "retry_badcase": bool(raw_retry),
        "retry_badcase_max_times": int(raw_retry_max),
        "retry_badcase_ratio_threshold": float(raw_retry_ratio),
        "num_takes": num_takes,
        "optimize": bool(raw_opt),
        "seed": seed,
        "inline_tags": lint_info["inline_tags"],
        "has_phoneme_overrides": lint_info["has_phoneme_overrides"],
        "warnings": warnings,
    }


# ===========================================================================
# Section D — Official `VoxCPM2` Own-Voice LoRA Manifest, YAML & Hot-Swap
# ===========================================================================
def _is_all_caps_transcript(text: str) -> bool:
    cased = [ch for ch in text if ch.isalpha() and ch.lower() != ch.upper()]
    return len(cased) >= 2 and all(ch.isupper() for ch in cased)


def populate_lora_ref_audio_pairs(
    train_rows: Sequence[Mapping[str, Any]],
    *,
    target_ratio: float = 0.40,
) -> List[Dict[str, Any]]:
    """
    Deterministically attaches `ref_audio` + `ref_duration` (from a distinct clip in
    `train_rows`) to `round(len(train_rows) * target_ratio)` rows so the paired ratio
    lands cleanly inside `[0.30, 0.50]` whenever `len(train_rows) >= 3`.
    """
    if isinstance(target_ratio, bool) or not isinstance(target_ratio, (int, float)):
        raise FilmsValidationError("INVALID_LORA_REF_RATIO", "target_ratio must be a float in [0.30, 0.50].", status_code=400)
    eff_ratio = float(target_ratio)
    if not math.isfinite(eff_ratio) or eff_ratio < 0.30 or eff_ratio > 0.50:
        raise FilmsValidationError(
            "INVALID_LORA_REF_RATIO",
            f"target_ratio must be in [0.30, 0.50] (got {target_ratio!r}).",
            status_code=400,
        )

    rows = [dict(r) for r in train_rows]
    n = len(rows)
    if n < 2:
        return rows

    desired = int(round(n * eff_ratio))
    min_k = int(math.ceil(n * 0.30 - 1e-9))
    max_k = int(math.floor(n * 0.50 + 1e-9))
    if n >= 3 and min_k <= max_k:
        desired = max(min_k, min(max_k, desired))
    else:
        desired = max(1, min(n - 1, desired))

    # Evenly space paired row indices deterministically
    selected_indices: set[int] = set()
    if desired > 0:
        for k in range(desired):
            idx = int(math.floor((k * n) / desired))
            while idx in selected_indices and idx + 1 < n:
                idx += 1
            selected_indices.add(idx)

    for idx in sorted(selected_indices):
        row = rows[idx]
        cur_audio = str(row.get("audio") or "").strip()
        partner: Optional[Dict[str, Any]] = None
        for step in range(1, n):
            cand = rows[(idx + step) % n]
            if str(cand.get("audio") or "").strip() != cur_audio:
                partner = cand
                break
        if partner is not None:
            row["ref_audio"] = str(partner["audio"]).strip()
            if partner.get("duration") is not None:
                row["ref_duration"] = float(partner["duration"])

    return rows


def _validate_single_lora_row(raw: Mapping[str, Any], *, split_name: str, index: int) -> Dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise FilmsValidationError(
            "INVALID_LORA_MANIFEST",
            f"{split_name}[{index}] must be a JSON object.",
            status_code=400,
        )
    audio = str(raw.get("audio") or "").strip()
    if not audio:
        raise FilmsValidationError(
            "INVALID_LORA_MANIFEST",
            f"{split_name}[{index}] is missing a non-empty 'audio' path.",
            status_code=400,
        )
    text = str(raw.get("text") or "").strip()
    if not text:
        raise FilmsValidationError(
            "INVALID_LORA_MANIFEST",
            f"{split_name}[{index}] is missing a non-empty verbatim 'text' transcript.",
            status_code=400,
        )
    if _is_all_caps_transcript(text):
        raise FilmsValidationError(
            "INVALID_LORA_TRANSCRIPT_CASE",
            (
                f"{split_name}[{index}] uses an ALL-CAPS transcript ('{text[:60]}'). "
                "VoxCPM2 LoRA datasets strictly require sentence-cased verbatim transcripts."
            ),
            status_code=400,
        )

    raw_dur = raw.get("duration")
    if isinstance(raw_dur, bool) or not isinstance(raw_dur, (int, float)) or not math.isfinite(float(raw_dur)):
        raise FilmsValidationError(
            "INVALID_LORA_CLIP_DURATION",
            f"{split_name}[{index}] requires numeric 'duration' in [{MIN_LORA_CLIP_DURATION_SEC}, {MAX_LORA_CLIP_DURATION_SEC}]s.",
            status_code=400,
        )
    dur = float(raw_dur)
    if dur < MIN_LORA_CLIP_DURATION_SEC or dur > MAX_LORA_CLIP_DURATION_SEC:
        raise FilmsValidationError(
            "INVALID_LORA_CLIP_DURATION",
            (
                f"{split_name}[{index}] duration {dur:.2f}s is outside allowed "
                f"[{MIN_LORA_CLIP_DURATION_SEC:.1f}s, {MAX_LORA_CLIP_DURATION_SEC:.1f}s] clip bounds."
            ),
            status_code=400,
            details={"split": split_name, "index": index, "duration": dur},
        )

    raw_tail = raw.get("trailing_silence_sec")
    if raw_tail is not None:
        if isinstance(raw_tail, bool) or not isinstance(raw_tail, (int, float)) or not math.isfinite(float(raw_tail)) or float(raw_tail) < 0:
            raise FilmsValidationError(
                "EXCESSIVE_TRAILING_SILENCE",
                f"{split_name}[{index}] trailing_silence_sec must be a non-negative number (got {raw_tail!r}).",
                status_code=400,
            )
        if float(raw_tail) >= MAX_TRAILING_SILENCE_SEC:
            raise FilmsValidationError(
                "EXCESSIVE_TRAILING_SILENCE",
                (
                    f"{split_name}[{index}] has {float(raw_tail):.3f}s trailing silence (>= {MAX_TRAILING_SILENCE_SEC:.2f}s). "
                    "Trim trailing silence below 0.50s to prevent runaway infinite generation after LoRA fine-tuning."
                ),
                status_code=400,
                details={"split": split_name, "index": index, "trailing_silence_sec": float(raw_tail)},
            )

    out: Dict[str, Any] = {
        "audio": audio,
        "text": text,
        "duration": round(dur, 4),
    }

    raw_ref_audio = raw.get("ref_audio")
    if raw_ref_audio is not None and str(raw_ref_audio).strip():
        ref_audio = str(raw_ref_audio).strip()
        if ref_audio == audio:
            raise FilmsValidationError(
                "INVALID_LORA_REF_RATIO",
                f"{split_name}[{index}] ref_audio ('{ref_audio}') cannot self-pair with its own audio clip.",
                status_code=400,
            )
        out["ref_audio"] = ref_audio
        raw_ref_dur = raw.get("ref_duration")
        if raw_ref_dur is not None:
            if isinstance(raw_ref_dur, bool) or not isinstance(raw_ref_dur, (int, float)) or not math.isfinite(float(raw_ref_dur)):
                raise FilmsValidationError(
                    "INVALID_LORA_CLIP_DURATION",
                    f"{split_name}[{index}] ref_duration must be a finite number in [3.0, 30.0]s.",
                    status_code=400,
                )
            rd = float(raw_ref_dur)
            if rd < MIN_LORA_CLIP_DURATION_SEC or rd > MAX_LORA_CLIP_DURATION_SEC:
                raise FilmsValidationError(
                    "INVALID_LORA_CLIP_DURATION",
                    f"{split_name}[{index}] ref_duration {rd:.2f}s is outside allowed [3.0s, 30.0s] bounds.",
                    status_code=400,
                )
            out["ref_duration"] = round(rd, 4)

    return out


def validate_voxcpm2_lora_dataset(
    train_rows: Sequence[Mapping[str, Any]],
    val_rows: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    auto_split_val: bool = False,
    auto_populate_ref_pairs: bool = False,
    require_ref_ratio: bool = False,
) -> Dict[str, Any]:
    """
    Validates & serializes official `VoxCPM2` LoRA `train.jsonl` + `val.jsonl` manifests (§3.4, EC-10):
      - Per-clip duration in `[3.0, 30.0]s`, sentence-cased verbatim `text`, `< 0.50s` trailing silence.
      - Total clean speech `>= 60.0s` (`INSUFFICIENT_LORA_AUDIO`).
      - Validation reserve `>= max(2, ceil(0.10 * total_clips))` (`MISSING_LORA_VAL_SPLIT` / `INSUFFICIENT_LORA_VAL_SPLIT`).
      - `30%–50%` `ref_audio` pairing on `train_rows` (advisory by default, fail-fast if `require_ref_ratio=True`).
    """
    if not isinstance(train_rows, Sequence) or isinstance(train_rows, (str, bytes)) or len(train_rows) == 0:
        raise FilmsValidationError(
            "INSUFFICIENT_LORA_AUDIO",
            "VoxCPM2 LoRA training requires a non-empty list of cleaned speech clips (>= 60.0s total).",
            status_code=400,
        )

    raw_train = list(train_rows)
    raw_val: Optional[List[Mapping[str, Any]]] = None
    if val_rows is not None:
        if not isinstance(val_rows, Sequence) or isinstance(val_rows, (str, bytes)):
            raise FilmsValidationError("MISSING_LORA_VAL_SPLIT", "val_rows must be a list of manifest rows.", status_code=400)
        raw_val = list(val_rows)

    if auto_split_val and (raw_val is None or len(raw_val) == 0):
        total_n = len(raw_train)
        val_n = max(2, int(math.ceil(total_n * 0.10)))
        if total_n <= val_n:
            raise FilmsValidationError(
                "INSUFFICIENT_LORA_VAL_SPLIT",
                f"Cannot auto-split {total_n} clip(s) into train + >= {val_n} validation clips.",
                status_code=400,
            )
        raw_val = raw_train[-val_n:]
        raw_train = raw_train[:-val_n]

    if raw_val is None:
        raise FilmsValidationError(
            "MISSING_LORA_VAL_SPLIT",
            "VoxCPM2 LoRA training requires a non-empty val_rows split (>= 10%, min 2 clips) for early-stopping validation.",
            status_code=400,
        )

    clean_train = [_validate_single_lora_row(r, split_name="train_rows", index=i) for i, r in enumerate(raw_train)]
    clean_val = [_validate_single_lora_row(r, split_name="val_rows", index=i) for i, r in enumerate(raw_val)]

    if auto_populate_ref_pairs:
        existing_paired = sum(1 for r in clean_train if r.get("ref_audio"))
        ratio_now = existing_paired / max(1, len(clean_train))
        if ratio_now < 0.30:
            clean_train = populate_lora_ref_audio_pairs(clean_train, target_ratio=0.40)

    total_clips = len(clean_train) + len(clean_val)
    total_duration = round(
        sum(float(r["duration"]) for r in clean_train) + sum(float(r["duration"]) for r in clean_val),
        4,
    )
    if total_duration < MIN_LORA_TOTAL_DURATION_SEC:
        raise FilmsValidationError(
            "INSUFFICIENT_LORA_AUDIO",
            (
                f"Total clean LoRA audio duration is {total_duration:.2f}s across {total_clips} clip(s), "
                f"below the mandatory {MIN_LORA_TOTAL_DURATION_SEC:.0f}s minimum (5–10 min recommended)."
            ),
            status_code=400,
            details={"total_duration_sec": total_duration, "min_duration_sec": MIN_LORA_TOTAL_DURATION_SEC},
        )

    min_val_clips = max(2, int(math.ceil(total_clips * 0.10)))
    if len(clean_val) < min_val_clips:
        raise FilmsValidationError(
            "INSUFFICIENT_LORA_VAL_SPLIT",
            (
                f"Validation split has {len(clean_val)} clip(s); VoxCPM2 LoRA requires at least "
                f"{min_val_clips} validation clip(s) (10%, minimum 2) across {total_clips} total clips."
            ),
            status_code=400,
            details={"val_count": len(clean_val), "min_val_count": min_val_clips, "total_clips": total_clips},
        )

    paired_count = sum(1 for r in clean_train if r.get("ref_audio"))
    ref_ratio = round(paired_count / max(1, len(clean_train)), 4)
    warnings: List[str] = []
    if ref_ratio < 0.30 or ref_ratio > 0.50:
        msg = (
            f"ref_audio pairing ratio is {ref_ratio:.1%} ({paired_count}/{len(clean_train)} train rows); "
            "official VoxCPM2 LoRA guidance recommends 30%–50% paired rows to retain reference conditioning."
        )
        if require_ref_ratio:
            raise FilmsValidationError(
                "INVALID_LORA_REF_RATIO",
                msg,
                status_code=400,
                details={"ref_audio_ratio": ref_ratio, "paired_count": paired_count, "train_count": len(clean_train)},
            )
        warnings.append(msg)

    train_jsonl = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in clean_train)
    val_jsonl = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in clean_val)

    return {
        "train_rows": clean_train,
        "val_rows": clean_val,
        "train_jsonl": train_jsonl,
        "val_jsonl": val_jsonl,
        "total_clips": total_clips,
        "train_count": len(clean_train),
        "val_count": len(clean_val),
        "total_duration_sec": total_duration,
        "ref_audio_paired_count": paired_count,
        "ref_audio_ratio": ref_ratio,
        "warnings": warnings,
    }


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        # Emit clean decimal/scientific representation parseable by YAML 1.1/1.2
        return repr(value)
    text = str(value)
    # Single-quote strings safely (`'` -> `''`) so special chars like `/`, `:`, `@` parse cleanly
    escaped = text.replace("'", "''")
    return f"'{escaped}'"


def _yaml_key(key: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_.-]+", key):
        return key
    return _yaml_scalar(key)


def render_voxcpm2_lora_yaml(config: Mapping[str, Any]) -> str:
    """
    Pure-stdlib deterministic YAML renderer (zero `PyYAML` import) producing clean
    official `VoxCPM2` LoRA YAML that round-trips identically through `yaml.safe_load()`.
    """
    lines: List[str] = []

    def _emit_mapping(mapping: Mapping[str, Any], indent: int) -> None:
        pad = " " * indent
        for k, v in mapping.items():
            key_str = _yaml_key(str(k))
            if isinstance(v, Mapping):
                if not v:
                    lines.append(f"{pad}{key_str}: {{}}")
                else:
                    lines.append(f"{pad}{key_str}:")
                    _emit_mapping(v, indent + 2)
            elif isinstance(v, (list, tuple)):
                if not v:
                    lines.append(f"{pad}{key_str}: []")
                else:
                    lines.append(f"{pad}{key_str}:")
                    for item in v:
                        lines.append(f"{pad}  - {_yaml_scalar(item)}")
            else:
                lines.append(f"{pad}{key_str}: {_yaml_scalar(v)}")

    _emit_mapping(config, 0)
    return "\n".join(lines) + "\n"


def build_voxcpm2_lora_config(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Validates & generates official `VoxCPM2` LoRA training configuration & YAML
    grounded in `conf/voxcpm_v2/voxcpm_finetune_lora.yaml` (§3.4, EC-10):
      - Strictly locks `sample_rate: 16000` (rejects `48000` -> `INVALID_LORA_SAMPLE_RATE`)
        and `out_sample_rate: 48000`.
      - Enforces `gpu_vram_gib >= 21.0` (`INSUFFICIENT_VRAM_FOR_LORA`) when supplied.
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "LoRA config payload must be a JSON object.", status_code=400)

    if payload.get("gpu_vram_gib") is not None:
        classify_colab_gpu_tier(
            float(payload["gpu_vram_gib"]),
            cuda_available=bool(payload.get("cuda_available", True)),
            requested_capability="lora",
        )

    pretrained_path = str(payload.get("pretrained_path") or VOXCPM2_MODEL_ID).strip()
    if not pretrained_path or "qwen" in pretrained_path.lower():
        raise FilmsValidationError(
            "QWEN_SFT_PROHIBITED" if "qwen" in pretrained_path.lower() else "INVALID_PAYLOAD",
            f"Unsupported pretrained_path '{pretrained_path}'. LoRA training is supported strictly for '{VOXCPM2_MODEL_ID}'.",
            status_code=400,
        )

    raw_sr = payload.get("sample_rate", VOXCPM2_ENCODER_SAMPLE_RATE)
    if isinstance(raw_sr, bool) or not isinstance(raw_sr, int) or raw_sr != VOXCPM2_ENCODER_SAMPLE_RATE:
        raise FilmsValidationError(
            "INVALID_LORA_SAMPLE_RATE",
            (
                f"VoxCPM2 LoRA training strictly requires sample_rate={VOXCPM2_ENCODER_SAMPLE_RATE} "
                f"(encoder input rate assertion — never 48000; got {raw_sr!r})."
            ),
            status_code=400,
            details={"sample_rate": raw_sr, "required_sample_rate": VOXCPM2_ENCODER_SAMPLE_RATE},
        )

    raw_out_sr = payload.get("out_sample_rate", VOXCPM2_OUTPUT_SAMPLE_RATE)
    if isinstance(raw_out_sr, bool) or not isinstance(raw_out_sr, int) or raw_out_sr != VOXCPM2_OUTPUT_SAMPLE_RATE:
        raise FilmsValidationError(
            "INVALID_LORA_SAMPLE_RATE",
            f"VoxCPM2 LoRA out_sample_rate must be {VOXCPM2_OUTPUT_SAMPLE_RATE} (got {raw_out_sr!r}).",
            status_code=400,
            details={"out_sample_rate": raw_out_sr, "required_out_sample_rate": VOXCPM2_OUTPUT_SAMPLE_RATE},
        )

    batch_size = payload.get("batch_size", 2)
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1 or batch_size > 8:
        raise FilmsValidationError("INVALID_PAYLOAD", f"batch_size must be an integer in [1, 8] (got {batch_size!r}).", status_code=400)

    grad_accum_steps = payload.get("grad_accum_steps", 8)
    if isinstance(grad_accum_steps, bool) or not isinstance(grad_accum_steps, int) or grad_accum_steps < 1 or grad_accum_steps > 32:
        raise FilmsValidationError("INVALID_PAYLOAD", f"grad_accum_steps must be an integer in [1, 32] (got {grad_accum_steps!r}).", status_code=400)

    max_batch_tokens = payload.get("max_batch_tokens", VOXCPM2_MAX_CONTEXT_TOKENS)
    if isinstance(max_batch_tokens, bool) or not isinstance(max_batch_tokens, int) or max_batch_tokens < 1024 or max_batch_tokens > 16384:
        raise FilmsValidationError("INVALID_PAYLOAD", f"max_batch_tokens must be an integer in [1024, 16384] (got {max_batch_tokens!r}).", status_code=400)

    lr = payload.get("learning_rate", 0.0001)
    if isinstance(lr, bool) or not isinstance(lr, (int, float)) or not math.isfinite(float(lr)) or float(lr) <= 0 or float(lr) > 0.01:
        raise FilmsValidationError("INVALID_PAYLOAD", f"learning_rate must be in (0, 0.01] (got {lr!r}).", status_code=400)

    weight_decay = payload.get("weight_decay", 0.01)
    if isinstance(weight_decay, bool) or not isinstance(weight_decay, (int, float)) or float(weight_decay) < 0:
        raise FilmsValidationError("INVALID_PAYLOAD", "weight_decay must be >= 0.", status_code=400)

    max_grad_norm = payload.get("max_grad_norm", 1.0)
    if isinstance(max_grad_norm, bool) or not isinstance(max_grad_norm, (int, float)) or float(max_grad_norm) <= 0:
        raise FilmsValidationError("INVALID_PAYLOAD", "max_grad_norm must be > 0.", status_code=400)

    num_epochs = payload.get("num_epochs", 2)
    if isinstance(num_epochs, bool) or not isinstance(num_epochs, int) or num_epochs < 1 or num_epochs > 3:
        raise FilmsValidationError(
            "INVALID_LORA_STEPS",
            f"num_epochs must be in [1, 3] to prevent overfitting (got {num_epochs!r}).",
            status_code=400,
        )

    max_steps = payload.get("max_steps", 300)
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 100 or max_steps > 500:
        raise FilmsValidationError(
            "INVALID_LORA_STEPS",
            f"max_steps must be in [100, 500] for 5–10 min single-speaker LoRA (got {max_steps!r}).",
            status_code=400,
        )

    save_interval = payload.get("save_interval", 50)
    if isinstance(save_interval, bool) or not isinstance(save_interval, int) or save_interval < 50 or save_interval > 100:
        raise FilmsValidationError(
            "INVALID_LORA_STEPS",
            f"save_interval must be in [50, 100] steps (got {save_interval!r}).",
            status_code=400,
        )

    valid_interval = payload.get("valid_interval", 50)
    if isinstance(valid_interval, bool) or not isinstance(valid_interval, int) or valid_interval < 50 or valid_interval > 100:
        raise FilmsValidationError(
            "INVALID_LORA_STEPS",
            f"valid_interval must be in [50, 100] steps (got {valid_interval!r}).",
            status_code=400,
        )

    lora_in = payload.get("lora") if isinstance(payload.get("lora"), Mapping) else {}
    lora_r = lora_in.get("r", payload.get("lora_r", 32))
    if isinstance(lora_r, bool) or not isinstance(lora_r, int) or lora_r < 8 or lora_r > 32:
        raise FilmsValidationError(
            "INVALID_LORA_RANK",
            f"LoRA rank 'r' must be an integer in [8, 32] (got {lora_r!r}).",
            status_code=400,
        )
    lora_alpha = lora_in.get("alpha", payload.get("lora_alpha", 32))
    if isinstance(lora_alpha, bool) or not isinstance(lora_alpha, int) or lora_alpha < 1:
        raise FilmsValidationError(
            "INVALID_LORA_RANK",
            f"LoRA 'alpha' must be a positive integer (got {lora_alpha!r}).",
            status_code=400,
        )
    lora_dropout = lora_in.get("dropout", payload.get("lora_dropout", 0.0))
    if isinstance(lora_dropout, bool) or not isinstance(lora_dropout, (int, float)) or float(lora_dropout) < 0.0 or float(lora_dropout) > 0.5:
        raise FilmsValidationError("INVALID_LORA_RANK", f"LoRA dropout must be in [0.0, 0.5] (got {lora_dropout!r}).", status_code=400)

    enable_lm = lora_in.get("enable_lm", True)
    enable_dit = lora_in.get("enable_dit", True)
    enable_proj = lora_in.get("enable_proj", False)
    if not isinstance(enable_lm, bool) or not isinstance(enable_dit, bool) or not isinstance(enable_proj, bool):
        raise FilmsValidationError("INVALID_LORA_RANK", "LoRA enable_lm/enable_dit/enable_proj must be booleans.", status_code=400)

    train_manifest_path = str(payload.get("train_manifest_path") or "train.jsonl").strip() or "train.jsonl"
    val_manifest_path = str(payload.get("val_manifest_path") or "val.jsonl").strip() or "val.jsonl"
    save_path = str(payload.get("save_path") or "checkpoints/lora").strip() or "checkpoints/lora"

    config_dict: Dict[str, Any] = {
        "pretrained_path": pretrained_path,
        "train_manifest_path": train_manifest_path,
        "val_manifest_path": val_manifest_path,
        "save_path": save_path,
        "sample_rate": VOXCPM2_ENCODER_SAMPLE_RATE,
        "out_sample_rate": VOXCPM2_OUTPUT_SAMPLE_RATE,
        "batch_size": int(batch_size),
        "grad_accum_steps": int(grad_accum_steps),
        "max_batch_tokens": int(max_batch_tokens),
        "learning_rate": float(lr),
        "weight_decay": float(weight_decay),
        "max_grad_norm": float(max_grad_norm),
        "num_epochs": int(num_epochs),
        "max_steps": int(max_steps),
        "save_interval": int(save_interval),
        "valid_interval": int(valid_interval),
        "lambdas": {
            "loss/diff": 1.0,
            "loss/stop": 1.0,
        },
        "lora": {
            "enable_lm": bool(enable_lm),
            "enable_dit": bool(enable_dit),
            "enable_proj": bool(enable_proj),
            "r": int(lora_r),
            "alpha": int(lora_alpha),
            "dropout": float(lora_dropout),
        },
        "distribute": True,
        "hf_model_id": VOXCPM2_MODEL_ID,
    }

    yaml_text = render_voxcpm2_lora_yaml(config_dict)
    return {
        "config": config_dict,
        "yaml_text": yaml_text,
    }


def assert_voxcpm2_lora_loaded_clean(
    loaded_keys: Sequence[str],
    skipped_keys: Sequence[str],
) -> Dict[str, Any]:
    """
    EC-11 Fail-Fast Hot-Swap Assertion: immediately after `model.load_lora(lora_dir)`,
    verify `skipped_keys == []` and `len(loaded_keys) > 0` so mismatched rank/config
    adapters never silently produce degraded audio.
    """
    loaded = [str(k) for k in (loaded_keys or []) if str(k).strip()]
    skipped = [str(k) for k in (skipped_keys or []) if str(k).strip()]
    if skipped or not loaded:
        raise FilmsValidationError(
            "LORA_WEIGHT_MISMATCH",
            (
                f"VoxCPM2 LoRA hot-swap failed integrity check: loaded={len(loaded)}, "
                f"skipped={len(skipped)} ({', '.join(skipped[:6])})."
            ),
            status_code=400,
            details={"loaded_count": len(loaded), "skipped_keys": skipped},
        )
    return {"ok": True, "loaded_count": len(loaded), "skipped_count": 0}


# ===========================================================================
# Section E — Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Contracts (§4)
# ===========================================================================
def normalize_qwen_language(language: Any) -> str:
    """
    Case-insensitive validator against Qwen3-TTS's exact official 11-language enum.
    Rejects dialects, ISO codes, or unknown values with `INVALID_QWEN_LANGUAGE` (EC-13).
    """
    if not isinstance(language, str) or not language.strip():
        raise FilmsValidationError(
            "INVALID_QWEN_LANGUAGE",
            f"Qwen3-TTS language must be one of {QWEN3_TTS_LANGUAGES} (got {language!r}).",
            status_code=400,
        )
    canon = _QWEN_LANG_BY_LOWER.get(language.strip().lower())
    if canon is None:
        raise FilmsValidationError(
            "INVALID_QWEN_LANGUAGE",
            (
                f"Unsupported Qwen3-TTS language '{language}'. Official 11-language enum: "
                f"{', '.join(QWEN3_TTS_LANGUAGES)} (dialects/codes are rejected)."
            ),
            status_code=400,
            details={"language": language, "valid_languages": list(QWEN3_TTS_LANGUAGES)},
        )
    return canon


def ensure_base64_audio_data_uri(raw: str, *, mime_type: str = "audio/wav") -> str:
    """
    EC-08 / PR `#413` Guard: normalizes raw base64 audio payloads to
    `data:audio/wav;base64,<b64>` so `qwen-tts` never misclassifies base64 strings
    containing `/` as filesystem paths. Strictly validates base64 decoding (`INVALID_BASE64_AUDIO`).
    """
    if not isinstance(raw, str) or not raw.strip():
        raise FilmsValidationError(
            "INVALID_BASE64_AUDIO",
            "Base64 audio payload must be a non-empty string.",
            status_code=400,
        )
    text = raw.strip()
    eff_mime = str(mime_type or "audio/wav").strip() or "audio/wav"

    m = _DATA_URI_RE.match(text)
    if m is not None:
        eff_mime = m.group(1).strip().lower()
        b64_payload = re.sub(r"\s+", "", m.group(2))
    else:
        b64_payload = re.sub(r"\s+", "", text)

    if not b64_payload:
        raise FilmsValidationError("INVALID_BASE64_AUDIO", "Base64 audio payload is empty.", status_code=400)

    try:
        decoded = base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise FilmsValidationError(
            "INVALID_BASE64_AUDIO",
            f"Malformed base64 audio string: {exc}",
            status_code=400,
        ) from exc
    if not decoded:
        raise FilmsValidationError("INVALID_BASE64_AUDIO", "Decoded base64 audio payload is empty.", status_code=400)

    return f"data:{eff_mime};base64,{b64_payload}"


def validate_qwen_prompt_model_compatibility(
    prompt_model_size: Optional[str],
    target_model_id: str,
) -> Dict[str, Any]:
    """
    EC-09 Guard: enforces exact speaker-embedding compatibility between cached `.pt`
    `VoiceClonePromptItem` files (`1b7` = 2048-dim vs `0b6` = 1024-dim) and the active Base model.
    """
    tid = str(target_model_id or "").strip()
    expected_size = QWEN_MODEL_SIZE_BY_ID.get(tid)
    if expected_size is None:
        raise FilmsValidationError(
            "INVALID_QWEN_MODEL_ID",
            f"Unsupported Qwen3-TTS Base model_id '{target_model_id}'. Expected '{QWEN_BASE_1B7_MODEL_ID}' or '{QWEN_BASE_0B6_MODEL_ID}'.",
            status_code=400,
        )
    expected_dim = QWEN_EMBED_DIM_BY_SIZE[expected_size]

    if prompt_model_size is None or not str(prompt_model_size).strip():
        return {
            "compatible": True,
            "prompt_model_size": None,
            "expected_model_size": expected_size,
            "embedding_dim": expected_dim,
        }

    norm_size = str(prompt_model_size).strip().lower()
    if norm_size not in VALID_QWEN_PROMPT_MODEL_SIZES or norm_size != expected_size:
        actual_dim = QWEN_EMBED_DIM_BY_SIZE.get(norm_size)
        raise FilmsValidationError(
            "QWEN_PROMPT_MODEL_MISMATCH",
            (
                f"Cached Qwen3-TTS prompt model_size '{prompt_model_size}' "
                f"({actual_dim or 'unknown'}-dim) is incompatible with active model '{tid}' "
                f"(requires '{expected_size}', {expected_dim}-dim speaker embedding)."
            ),
            status_code=400,
            details={
                "prompt_model_size": norm_size,
                "expected_model_size": expected_size,
                "actual_embedding_dim": actual_dim,
                "expected_embedding_dim": expected_dim,
                "target_model_id": tid,
            },
        )

    return {
        "compatible": True,
        "prompt_model_size": norm_size,
        "expected_model_size": expected_size,
        "embedding_dim": expected_dim,
    }


def validate_qwen3_voice_design_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Pure side-effect-free validator enforcing ALL official
    `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` §4.1–§4.2 contracts (EC-13).
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Qwen3-TTS VoiceDesign payload must be a JSON object.", status_code=400)

    # Hard capability boundary: VoiceDesign does NOT accept ref_audio or voice_clone_prompt
    for forbidden_key in ("ref_audio", "ref_audio_gcs_path", "ref_audio_base64", "reference_wav_path", "voice_clone_prompt", "voice_clone_prompt_gcs_path"):
        val = payload.get(forbidden_key)
        if val is not None and (not isinstance(val, str) or val.strip()):
            raise FilmsValidationError(
                "QWEN_VOICE_DESIGN_REF_AUDIO_UNSUPPORTED",
                f"Qwen3-TTS-12Hz-1.7B-VoiceDesign does not accept '{forbidden_key}'. Use 1.7B-Base or VoxCPM2 for voice cloning.",
                status_code=400,
            )

    raw_text = payload.get("text")
    if isinstance(raw_text, str):
        if not raw_text.strip():
            raise FilmsValidationError("MISSING_TEXT", "VoiceDesign requires non-empty 'text'.", status_code=400)
        texts = [raw_text.strip()]
    elif isinstance(raw_text, (list, tuple)) and len(raw_text) > 0 and all(isinstance(t, str) and t.strip() for t in raw_text):
        texts = [t.strip() for t in raw_text]
    else:
        raise FilmsValidationError("MISSING_TEXT", "VoiceDesign 'text' must be a non-empty string or list of strings.", status_code=400)

    raw_lang = payload.get("language", "Auto")
    if raw_lang is None:
        raw_lang = "Auto"
    if isinstance(raw_lang, (list, tuple)):
        if len(raw_lang) != len(texts):
            raise FilmsValidationError(
                "INVALID_QWEN_LANGUAGE",
                f"language list length ({len(raw_lang)}) must match text list length ({len(texts)}).",
                status_code=400,
            )
        languages = [normalize_qwen_language(l) for l in raw_lang]
        canonical_language = languages[0]
    else:
        canonical_language = normalize_qwen_language(raw_lang)
        languages = [canonical_language] * len(texts)

    raw_instruct = payload.get("instruct")
    if raw_instruct is None or (isinstance(raw_instruct, str) and not raw_instruct.strip()):
        raise FilmsValidationError(
            "MISSING_VOICE_DESIGN_INSTRUCT",
            "Qwen3-TTS-12Hz-1.7B-VoiceDesign requires a non-empty natural-language 'instruct' voice description.",
            status_code=400,
        )
    if not isinstance(raw_instruct, str):
        raise FilmsValidationError(
            "INVALID_VOICE_DESIGN_INSTRUCT",
            f"VoiceDesign 'instruct' must be a string (got {type(raw_instruct).__name__}).",
            status_code=400,
        )
    instruct = raw_instruct.strip()
    if len(instruct) > MAX_VOICE_DESIGN_INSTRUCT_CHARS:
        raise FilmsValidationError(
            "INVALID_VOICE_DESIGN_INSTRUCT",
            (
                f"VoiceDesign 'instruct' is {len(instruct)} characters, exceeding the official "
                f"{MAX_VOICE_DESIGN_INSTRUCT_CHARS}-character cap (EC-13)."
            ),
            status_code=400,
            details={"length": len(instruct), "max_length": MAX_VOICE_DESIGN_INSTRUCT_CHARS},
        )
    if _CELEBRITY_IMITATION_RE.search(instruct):
        raise FilmsValidationError(
            "INVALID_VOICE_DESIGN_INSTRUCT",
            "VoiceDesign 'instruct' must describe original audible vocal qualities and MUST NOT request celebrity or real-actor imitation (EC-13).",
            status_code=400,
        )

    raw_auditions = payload.get("audition_count") if payload.get("audition_count") is not None else payload.get("num_takes", 2)
    if raw_auditions is None:
        raw_auditions = 2
    if isinstance(raw_auditions, bool) or not isinstance(raw_auditions, int) or raw_auditions < 1 or raw_auditions > 4:
        raise FilmsValidationError(
            "INVALID_AUDITION_COUNT",
            f"audition_count must be an integer in [1, 4] (got {raw_auditions!r}).",
            status_code=400,
        )

    raw_non_stream = payload.get("non_streaming_mode", True)
    if not isinstance(raw_non_stream, bool) or not raw_non_stream:
        raise FilmsValidationError(
            "INVALID_PAYLOAD",
            "Qwen3-TTS VoiceDesign requires non_streaming_mode=True.",
            status_code=400,
        )

    raw_max_toks = payload.get("max_new_tokens", 2048)
    if raw_max_toks is None:
        raw_max_toks = 2048
    if isinstance(raw_max_toks, bool) or not isinstance(raw_max_toks, int) or raw_max_toks < 64 or raw_max_toks > 2048:
        raise FilmsValidationError(
            "INVALID_MAX_NEW_TOKENS",
            f"max_new_tokens must be an integer in [64, 2048] (got {raw_max_toks!r}).",
            status_code=400,
        )

    warnings: List[str] = []
    if _VAGUE_INSTRUCT_RE.search(instruct):
        warnings.append(
            "VoiceDesign instruct contains vague subjective words (e.g. 'nice', 'pleasant'); prefer concrete acoustic terms (pitch, timbre, pace, age)."
        )
    if _CHEERFUL_INSTRUCT_RE.search(instruct) and not _NO_LAUGH_GUARD_RE.search(instruct):
        warnings.append(
            "Expressive/cheerful VoiceDesign prompt without 'without laughing' may trigger spontaneous laughter (Qwen3-TTS Issue #16)."
        )

    return {
        "model_id": QWEN_VOICE_DESIGN_MODEL_ID,
        "output_sample_rate": QWEN_OUTPUT_SAMPLE_RATE,
        "synthesis_mode": "voice_design",
        "text": texts[0] if len(texts) == 1 else texts,
        "texts": texts,
        "language": canonical_language,
        "languages": languages,
        "instruct": instruct,
        "audition_count": int(raw_auditions),
        "num_takes": int(raw_auditions),
        "non_streaming_mode": True,
        "max_new_tokens": int(raw_max_toks),
        "attn_implementation": "sdpa",
        "warnings": warnings,
    }


def validate_qwen3_base_clone_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Pure side-effect-free validator enforcing ALL official
    `Qwen/Qwen3-TTS-12Hz-1.7B-Base` / `0.6B-Base` §4.1 & §4.3 contracts (EC-07..EC-09):
      - Hard fail-fast `QWEN_BASE_INSTRUCT_UNSUPPORTED` on any non-empty `instruct`/`control`.
      - Mandatory verbatim `ref_text` when `x_vector_only_mode=False` (`MISSING_REF_TEXT_FOR_ICL`).
      - Strict `.pt` `model_size` (`1b7` vs `0b6`) match (`QWEN_PROMPT_MODEL_MISMATCH`).
      - Base64 data-URI normalization (`ensure_base64_audio_data_uri`).
      - T4 `Code2Wav` batch cap `<= 4` (`QWEN_BATCH_SIZE_EXCEEDED`).
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Qwen3-TTS Base clone payload must be a JSON object.", status_code=400)

    # EC-07: Hard fail-fast on ANY non-empty instruct or control
    for bad_key in ("instruct", "control"):
        raw_val = payload.get(bad_key)
        if raw_val is not None and str(raw_val).strip():
            raise FilmsValidationError(
                "QWEN_BASE_INSTRUCT_UNSUPPORTED",
                (
                    f"Qwen3-TTS Base models do NOT support '{bad_key}' mood/style steering "
                    "(upstream silently ignores it — Issue #25). Use VoxCPM2 Controllable Cloning "
                    "or record a mood-specific reference clip instead."
                ),
                status_code=400,
            )

    model_id = str(payload.get("model_id") or QWEN_BASE_1B7_MODEL_ID).strip()
    if model_id not in QWEN_MODEL_SIZE_BY_ID:
        raise FilmsValidationError(
            "INVALID_QWEN_MODEL_ID",
            f"Unsupported Qwen3-TTS Base model_id '{model_id}'. Expected '{QWEN_BASE_1B7_MODEL_ID}' or '{QWEN_BASE_0B6_MODEL_ID}'.",
            status_code=400,
        )

    raw_text = payload.get("text")
    if isinstance(raw_text, str):
        if not raw_text.strip():
            raise FilmsValidationError("MISSING_TEXT", "Qwen3-TTS Base cloning requires non-empty 'text'.", status_code=400)
        texts = [raw_text.strip()]
    elif isinstance(raw_text, (list, tuple)) and len(raw_text) > 0 and all(isinstance(t, str) and t.strip() for t in raw_text):
        texts = [t.strip() for t in raw_text]
    else:
        raise FilmsValidationError("MISSING_TEXT", "Qwen3-TTS Base 'text' must be a non-empty string or list of strings.", status_code=400)

    raw_lang = payload.get("language", "Auto")
    if raw_lang is None:
        raw_lang = "Auto"
    if isinstance(raw_lang, (list, tuple)):
        if len(raw_lang) != len(texts):
            raise FilmsValidationError(
                "INVALID_QWEN_LANGUAGE",
                f"language list length ({len(raw_lang)}) must match text list length ({len(texts)}).",
                status_code=400,
            )
        languages = [normalize_qwen_language(l) for l in raw_lang]
        canonical_language = languages[0]
    else:
        canonical_language = normalize_qwen_language(raw_lang)
        languages = [canonical_language] * len(texts)

    raw_xvec = payload.get("x_vector_only_mode", False)
    if not isinstance(raw_xvec, bool):
        raise FilmsValidationError("INVALID_PAYLOAD", "x_vector_only_mode must be a boolean.", status_code=400)

    # BUG-02: Qwen3-TTS Base cloning MUST use non_streaming_mode=True
    raw_non_streaming = payload.get("non_streaming_mode", True)
    if raw_non_streaming is not True:
        raise FilmsValidationError(
            "QWEN_STREAMING_MODE_UNSUPPORTED",
            (
                "Qwen3-TTS Base cloning requires non_streaming_mode=True (upstream default streaming mode "
                "overlays and exhausts short target_text + eos tokens inside long reference audio frames — BUG-02)."
            ),
            status_code=400,
        )

    raw_ref_text = payload.get("ref_text") if payload.get("ref_text") is not None else payload.get("prompt_text")
    ref_text = str(raw_ref_text).strip() if raw_ref_text is not None and str(raw_ref_text).strip() else None

    audio_dur = 0.0
    for d_key in ("reference_duration_sec", "prompt_duration_sec"):
        dv = payload.get(d_key)
        if not isinstance(dv, bool) and isinstance(dv, (int, float)) and math.isfinite(float(dv)) and float(dv) > 0:
            audio_dur = max(audio_dur, float(dv))

    warnings: List[str] = []
    if not raw_xvec:
        if not ref_text:
            raise FilmsValidationError(
                "MISSING_REF_TEXT_FOR_ICL",
                "Qwen3-TTS Base ICL mode (x_vector_only_mode=False) requires non-empty verbatim 'ref_text'.",
                status_code=400,
            )
        if audio_dur >= TRANSCRIPT_SANITY_MIN_DURATION_SEC:
            validate_transcript_duration_sanity(ref_text, audio_dur)
    else:
        warnings.append(
            "x_vector_only_mode=True skips ICL transcript conditioning and produces noticeably reduced speaker likeness."
        )

    raw_ref_path = payload.get("ref_audio_gcs_path") or payload.get("reference_wav_path") or payload.get("ref_audio")
    ref_audio_path = str(raw_ref_path).strip() if raw_ref_path is not None and str(raw_ref_path).strip() else None

    raw_ref_b64 = payload.get("ref_audio_base64")
    ref_audio_data_uri: Optional[str] = None
    if raw_ref_b64 is not None and str(raw_ref_b64).strip():
        ref_audio_data_uri = ensure_base64_audio_data_uri(str(raw_ref_b64))

    raw_prompt_path = payload.get("voice_clone_prompt_gcs_path") or payload.get("qwen_prompt_gcs_path")
    prompt_gcs_path = str(raw_prompt_path).strip() if raw_prompt_path is not None and str(raw_prompt_path).strip() else None

    if not ref_audio_path and not ref_audio_data_uri and not prompt_gcs_path:
        raise FilmsValidationError(
            "MISSING_REFERENCE_AUDIO",
            "Qwen3-TTS Base cloning requires ref_audio_gcs_path, ref_audio_base64, or voice_clone_prompt_gcs_path.",
            status_code=400,
        )

    # Infer prompt_model_size from cached `.pt` filename if not explicitly passed
    prompt_model_size = payload.get("prompt_model_size")
    if (prompt_model_size is None or not str(prompt_model_size).strip()) and prompt_gcs_path:
        low_p = prompt_gcs_path.lower()
        if low_p.endswith("qwen_prompt_1b7.pt"):
            prompt_model_size = "1b7"
        elif low_p.endswith("qwen_prompt_0b6.pt"):
            prompt_model_size = "0b6"

    compat = validate_qwen_prompt_model_compatibility(
        str(prompt_model_size).strip() if prompt_model_size is not None and str(prompt_model_size).strip() else None,
        model_id,
    )

    # T4 Code2Wav batch decode ceiling (<= 4 on <= 20.9 GiB GPU, Issue #410)
    raw_batch_size = payload.get("batch_size")
    eff_batch = len(texts) if raw_batch_size is None else raw_batch_size
    if isinstance(eff_batch, bool) or not isinstance(eff_batch, int) or eff_batch < 1:
        raise FilmsValidationError("INVALID_PAYLOAD", f"batch_size must be a positive integer (got {eff_batch!r}).", status_code=400)
    eff_batch = max(eff_batch, len(texts))

    raw_vram = payload.get("gpu_vram_gib")
    raw_tier = str(payload.get("gpu_tier") or "").strip().lower()
    is_t4_class = raw_tier == "t4" or (
        raw_vram is not None
        and not isinstance(raw_vram, bool)
        and isinstance(raw_vram, (int, float))
        and float(raw_vram) < LORA_MIN_VRAM_GIB
    )
    if is_t4_class and eff_batch > T4_CODE2WAV_MAX_BATCH:
        raise FilmsValidationError(
            "QWEN_BATCH_SIZE_EXCEEDED",
            (
                f"Qwen3-TTS Base batch size {eff_batch} exceeds T4 (<= 20.9 GiB VRAM) Code2Wav safe "
                f"ceiling of {T4_CODE2WAV_MAX_BATCH} (Issue #410)."
            ),
            status_code=400,
            details={"batch_size": eff_batch, "max_batch_size": T4_CODE2WAV_MAX_BATCH},
        )

    raw_max_toks = payload.get("max_new_tokens", 2048)
    if raw_max_toks is None:
        raw_max_toks = 2048
    if isinstance(raw_max_toks, bool) or not isinstance(raw_max_toks, int) or raw_max_toks < 64 or raw_max_toks > 2048:
        raise FilmsValidationError(
            "INVALID_MAX_NEW_TOKENS",
            f"max_new_tokens must be an integer in [64, 2048] (got {raw_max_toks!r}).",
            status_code=400,
        )

    raw_max_sent = payload.get("max_sentences_per_chunk", 3)
    if raw_max_sent is None:
        raw_max_sent = 3
    all_chunks: List[str] = []
    total_sentences = 0
    for seg_text in texts:
        ci = chunk_dialogue_sentences(seg_text, max_sentences=raw_max_sent)
        all_chunks.extend(ci["chunks"])
        total_sentences += ci["sentence_count"]
        if ci["short_utterance_warning"]:
            warnings.append(ci["short_utterance_warning"])

    return {
        "model_id": model_id,
        "model_size": compat["expected_model_size"],
        "embedding_dim": compat["embedding_dim"],
        "output_sample_rate": QWEN_OUTPUT_SAMPLE_RATE,
        "synthesis_mode": "voice_clone",
        "text": texts[0] if len(texts) == 1 else texts,
        "texts": texts,
        "chunks": all_chunks,
        "sentence_count": total_sentences,
        "was_chunked": len(all_chunks) > len(texts),
        "language": canonical_language,
        "languages": languages,
        "x_vector_only_mode": bool(raw_xvec),
        "icl_mode": not bool(raw_xvec),
        "non_streaming_mode": True,
        "ref_text": ref_text,
        "reference_duration_sec": audio_dur if audio_dur > 0 else None,
        "ref_audio_gcs_path": ref_audio_path,
        "ref_audio_data_uri": ref_audio_data_uri,
        "voice_clone_prompt_gcs_path": prompt_gcs_path,
        "prompt_model_size": compat["prompt_model_size"],
        "batch_size": eff_batch,
        "max_new_tokens": int(raw_max_toks),
        "ref_audio_mono_float32_required": True,
        "prompt_format": "voice_clone_prompt_item_list",
        "attn_implementation": "sdpa",
        "warnings": warnings,
    }


# ===========================================================================
# Section F — Audio Cleanup, Unified Job Validator, Voice Library & Clip Gate
# ===========================================================================
def validate_voice_cleanup_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Validates §5.1 Pre-Clone Audio Hygiene pipeline parameters fail-fast."""
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Audio cleanup payload must be a JSON object.", status_code=400)

    raw_src = payload.get("source_gcs_path") or payload.get("raw_upload_gcs_path") or ""
    src_path = validate_voice_media_proxy_path(str(raw_src))
    if not (src_path.startswith(VOICE_UPLOADS_PREFIX) or src_path.startswith(VOICE_LIBRARY_PREFIX)):
        raise FilmsValidationError(
            "INVALID_MEDIA_PATH",
            f"source_gcs_path must reside under '{VOICE_UPLOADS_PREFIX}' or '{VOICE_LIBRARY_PREFIX}' (got '{src_path}').",
            status_code=400,
        )

    sr = payload.get("target_sample_rate", VOXCPM2_OUTPUT_SAMPLE_RATE)
    if sr is None:
        sr = VOXCPM2_OUTPUT_SAMPLE_RATE
    if isinstance(sr, bool) or not isinstance(sr, int) or sr not in (16000, 48000):
        raise FilmsValidationError(
            "INVALID_CLEANUP_PARAMS",
            f"target_sample_rate must be 16000 or 48000 (got {sr!r}).",
            status_code=400,
        )

    lufs = payload.get("target_lufs", -17.0)
    if lufs is None:
        lufs = -17.0
    if isinstance(lufs, bool) or not isinstance(lufs, (int, float)) or not (-18.0 <= float(lufs) <= -16.0):
        raise FilmsValidationError(
            "INVALID_CLEANUP_PARAMS",
            f"target_lufs must be within [-18.0, -16.0] LUFS (got {lufs!r}).",
            status_code=400,
        )

    peak = payload.get("true_peak_dbfs", -1.5)
    if peak is None:
        peak = -1.5
    if isinstance(peak, bool) or not isinstance(peak, (int, float)) or float(peak) > -1.5 or float(peak) < -6.0:
        raise FilmsValidationError(
            "INVALID_CLEANUP_PARAMS",
            f"true_peak_dbfs must be <= -1.5 and >= -6.0 dBFS (got {peak!r}).",
            status_code=400,
        )

    hp = payload.get("highpass_hz", 80)
    if hp is None:
        hp = 80
    if isinstance(hp, bool) or not isinstance(hp, int) or hp < 60 or hp > 120:
        raise FilmsValidationError(
            "INVALID_CLEANUP_PARAMS",
            f"highpass_hz must be an integer in [60, 120] (default 80; got {hp!r}).",
            status_code=400,
        )

    lead_in = payload.get("lead_in_ms", 200)
    if lead_in is None:
        lead_in = 200
    if isinstance(lead_in, bool) or not isinstance(lead_in, int) or lead_in < 150 or lead_in > 250:
        raise FilmsValidationError(
            "INVALID_CLEANUP_PARAMS",
            f"lead_in_ms must be an integer in [150, 250] ms (got {lead_in!r}).",
            status_code=400,
        )

    max_tail = payload.get("max_trailing_silence_sec", 0.35)
    if max_tail is None:
        max_tail = 0.35
    if isinstance(max_tail, bool) or not isinstance(max_tail, (int, float)) or not (0.0 < float(max_tail) < MAX_TRAILING_SILENCE_SEC):
        raise FilmsValidationError(
            "EXCESSIVE_TRAILING_SILENCE",
            f"max_trailing_silence_sec must be strictly within (0.0, {MAX_TRAILING_SILENCE_SEC})s (got {max_tail!r}).",
            status_code=400,
        )

    resemble_opt = payload.get("enable_resemble_enhance_denoise_only", False)
    if not isinstance(resemble_opt, bool):
        raise FilmsValidationError("INVALID_CLEANUP_PARAMS", "enable_resemble_enhance_denoise_only must be a boolean.", status_code=400)

    return {
        "source_gcs_path": src_path,
        "target_sample_rate": int(sr),
        "target_lufs": float(lufs),
        "true_peak_dbfs": float(peak),
        "highpass_hz": int(hp),
        "lead_in_ms": int(lead_in),
        "max_trailing_silence_sec": float(max_tail),
        "dereverb_backend": "python-audio-separator",
        "denoise_backend": "deepfilternet",
        "enable_resemble_enhance_denoise_only": bool(resemble_opt),
        "warnings": [],
    }


def validate_voice_transcribe_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Pure side-effect-free validator for FS-043 §2.2 #2 `voice_transcribe` jobs
    (native `transformers==4.57.3` `openai/whisper-small` ASR).
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Transcribe payload must be a JSON object.", status_code=400)

    voice_id: Optional[str] = None
    if payload.get("voice_id") is not None and str(payload.get("voice_id")).strip():
        voice_id = validate_voice_id(str(payload["voice_id"]))

    raw_src = payload.get("source_gcs_path") or payload.get("audio_gcs_path") or payload.get("ref_audio_gcs_path")
    if raw_src is not None and str(raw_src).strip():
        src_path = validate_voice_media_proxy_path(str(raw_src))
    elif voice_id is not None:
        src_path = build_structured_voice_paths(voice_id)["master_ref"]
    else:
        raise FilmsValidationError(
            "MISSING_TRANSCRIBE_SOURCE",
            "voice_transcribe requires either 'voice_id' or a valid 'source_gcs_path' under 'voice_studio/' or 'refs/voices/'.",
            status_code=400,
        )

    raw_apply = payload.get("apply_to_voice_meta", False)
    if not isinstance(raw_apply, bool):
        raise FilmsValidationError("INVALID_PAYLOAD", "apply_to_voice_meta must be a boolean.", status_code=400)
    if raw_apply and voice_id is None:
        raise FilmsValidationError(
            "MISSING_VOICE_ID_FOR_META_UPDATE",
            "apply_to_voice_meta=True requires 'voice_id' so refs/voices/<voice_id>/voice_meta.json can be updated atomically.",
            status_code=400,
        )

    raw_lang = payload.get("language")
    eff_lang: Optional[str] = None
    if raw_lang is not None:
        if not isinstance(raw_lang, str):
            raise FilmsValidationError("INVALID_LANGUAGE", f"language must be a string or null (got {raw_lang!r}).", status_code=400)
        clean_l = raw_lang.strip()
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in clean_l):
            raise FilmsValidationError("INVALID_LANGUAGE", "language contains invalid control characters.", status_code=400)
        low_l = clean_l.lower()
        if low_l in ("", "auto"):
            eff_lang = None
        elif low_l in _QWEN_LANG_BY_LOWER:
            eff_lang = _QWEN_LANG_BY_LOWER[low_l]
        elif low_l in _WHISPER_LANG_CODE_TO_CANONICAL:
            eff_lang = _WHISPER_LANG_CODE_TO_CANONICAL[low_l]
        else:
            raise FilmsValidationError(
                "INVALID_LANGUAGE",
                f"Unsupported transcription language hint '{raw_lang}'. Expected null/'Auto', a canonical language name, or ISO-639-1 code.",
                status_code=400,
            )

    return {
        "asr_model_id": WHISPER_ASR_MODEL_ID,
        "voice_id": voice_id,
        "source_gcs_path": src_path,
        "apply_to_voice_meta": bool(raw_apply),
        "language": eff_lang,
        "warnings": [],
    }


def _find_clip_tier_entry(
    *,
    duration_sec: Optional[float] = None,
    num_frames: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    if num_frames is not None:
        for entry in MINIMAX_H3_ALL_CLIP_TIERS:
            if int(entry["num_frames"]) == int(num_frames):
                return entry
        return None
    if duration_sec is not None:
        for entry in MINIMAX_H3_ALL_CLIP_TIERS:
            for alias in entry["aliases_sec"]:
                if abs(float(duration_sec) - float(alias)) <= 1e-6:
                    return entry
        return None
    return None


def _resolve_optional_clip_tier(
    *,
    target_clip_duration_sec: Any = None,
    target_num_frames: Any = None,
) -> Tuple[Optional[float], Optional[int]]:
    if target_clip_duration_sec is None and target_num_frames is None:
        return None, None

    resolved_entry_sec: Optional[Dict[str, Any]] = None
    resolved_entry_frames: Optional[Dict[str, Any]] = None

    if target_clip_duration_sec is not None:
        if (
            isinstance(target_clip_duration_sec, bool)
            or not isinstance(target_clip_duration_sec, (int, float))
            or not math.isfinite(float(target_clip_duration_sec))
        ):
            raise FilmsValidationError(
                "INVALID_CLIP_DURATION",
                f"target_clip_duration_sec must be a valid MiniMax-H3 standalone or continuation tier (got {target_clip_duration_sec!r}).",
                status_code=400,
            )
        cand_sec = float(target_clip_duration_sec)
        resolved_entry_sec = _find_clip_tier_entry(duration_sec=cand_sec)
        if resolved_entry_sec is None:
            valid_labels = ", ".join(str(e["label"]) for e in MINIMAX_H3_ALL_CLIP_TIERS)
            raise FilmsValidationError(
                "INVALID_CLIP_DURATION",
                f"Unsupported MiniMax-H3 clip duration {cand_sec}s. Expected one of: {valid_labels}.",
                status_code=400,
            )

    if target_num_frames is not None:
        if isinstance(target_num_frames, bool) or not isinstance(target_num_frames, int):
            valid_frames = tuple(int(e["num_frames"]) for e in MINIMAX_H3_ALL_CLIP_TIERS)
            raise FilmsValidationError(
                "INVALID_CLIP_DURATION",
                f"target_num_frames must be one of {valid_frames} (got {target_num_frames!r}).",
                status_code=400,
            )
        resolved_entry_frames = _find_clip_tier_entry(num_frames=int(target_num_frames))
        if resolved_entry_frames is None:
            valid_frames = tuple(int(e["num_frames"]) for e in MINIMAX_H3_ALL_CLIP_TIERS)
            raise FilmsValidationError(
                "INVALID_CLIP_DURATION",
                f"Unsupported MiniMax-H3 target_num_frames {target_num_frames}. Expected one of {valid_frames}.",
                status_code=400,
            )

    if resolved_entry_sec is not None and resolved_entry_frames is not None:
        if int(resolved_entry_sec["num_frames"]) != int(resolved_entry_frames["num_frames"]):
            raise FilmsValidationError(
                "INVALID_CLIP_DURATION",
                (
                    f"Conflicting clip tier: target_clip_duration_sec={resolved_entry_sec['duration_sec']}s "
                    f"({resolved_entry_sec['num_frames']}f) does not match target_num_frames={target_num_frames} "
                    f"({resolved_entry_frames['duration_sec']}s)."
                ),
                status_code=400,
            )

    chosen = resolved_entry_frames or resolved_entry_sec
    assert chosen is not None
    return float(chosen["duration_sec"]), int(chosen["num_frames"])


def validate_voice_studio_job_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Unified pure side-effect-free Voice Studio job validator.
    Accepts BOTH canonical `(job_type, engine, synthesis_mode)` AND compound aliases
    (`voxcpm2_voice_design`, `voxcpm2_controllable_clone`, `voxcpm2_ultimate_clone`,
    `qwen3_voice_design`, `qwen3_voice_clone`, `audio_cleanup`, `voxcpm2_lora_train`),
    and unconditionally fails fast with `QWEN_SFT_PROHIBITED` on any Qwen SFT request.
    """
    if not isinstance(payload, Mapping):
        raise FilmsValidationError("INVALID_PAYLOAD", "Job payload must be a JSON object.", status_code=400)

    raw_jt = str(payload.get("job_type") or "").strip().lower()
    raw_eng = str(payload.get("engine") or "").strip().lower()
    raw_mode = str(payload.get("synthesis_mode") or payload.get("mode") or "").strip().lower()

    # Unconditional Qwen3-TTS SFT block (§1.2, §4.1)
    if (
        raw_jt in ("qwen3_sft", "qwen_sft", "sft_12hz")
        or raw_mode in ("qwen3_sft", "qwen_sft", "sft_12hz")
        or (raw_jt in ("voice_lora_train", "lora_train", "fine_tune", "sft") and raw_eng in ("qwen3_tts", "qwen3", "qwen"))
    ):
        raise FilmsValidationError(
            "QWEN_SFT_PROHIBITED",
            (
                "Upstream Qwen3-TTS SFT (finetuning/sft_12hz.py) is broken upstream (triple-shift causal loss #371/#179, "
                "missing text_projection #198, hardcoded flash_attention_2 #372) and is strictly prohibited. "
                "Use VoxCPM2 LoRA ('voice_lora_train' / 'voxcpm2_lora_train') instead."
            ),
            status_code=400,
        )

    if raw_jt in _COMPOUND_JOB_ALIASES:
        job_type, engine, synthesis_mode = _COMPOUND_JOB_ALIASES[raw_jt]
        if raw_eng and raw_eng != engine:
            raise FilmsValidationError(
                "INVALID_JOB_TYPE",
                f"Job type alias '{raw_jt}' requires engine='{engine}', got '{raw_eng}'.",
                status_code=400,
            )
        if raw_mode and raw_mode != synthesis_mode:
            raise FilmsValidationError(
                "INVALID_JOB_TYPE",
                f"Job type alias '{raw_jt}' requires synthesis_mode='{synthesis_mode}', got '{raw_mode}'.",
                status_code=400,
            )
    elif raw_jt in VALID_VOICE_JOB_TYPES:
        job_type = raw_jt
        if job_type == "voice_design":
            engine = raw_eng or "voxcpm2"
            if engine not in ("voxcpm2", "qwen3_tts"):
                raise FilmsValidationError(
                    "INVALID_ENGINE",
                    f"voice_design supports engine 'voxcpm2' or 'qwen3_tts' (got '{engine}').",
                    status_code=400,
                )
            if raw_mode and raw_mode != "voice_design":
                raise FilmsValidationError(
                    "INVALID_JOB_TYPE",
                    f"voice_design requires synthesis_mode='voice_design' (got '{raw_mode}').",
                    status_code=400,
                )
            synthesis_mode = "voice_design"
        elif job_type == "voice_synthesize":
            engine = raw_eng or "voxcpm2"
            if engine not in ("voxcpm2", "qwen3_tts"):
                raise FilmsValidationError(
                    "INVALID_ENGINE",
                    f"voice_synthesize supports engine 'voxcpm2' or 'qwen3_tts' (got '{engine}').",
                    status_code=400,
                )
            if engine == "voxcpm2":
                if raw_mode:
                    if raw_mode not in ("controllable_clone", "ultimate_clone"):
                        raise FilmsValidationError(
                            "INVALID_VOXCPM_MODE",
                            f"voice_synthesize with engine='voxcpm2' requires synthesis_mode 'controllable_clone' or 'ultimate_clone' (got '{raw_mode}').",
                            status_code=400,
                        )
                    synthesis_mode = raw_mode
                else:
                    has_prompt = bool(payload.get("prompt_wav_path") or payload.get("prompt_text"))
                    synthesis_mode = "ultimate_clone" if has_prompt else "controllable_clone"
            else:
                if raw_mode and raw_mode != "voice_clone":
                    raise FilmsValidationError(
                        "INVALID_JOB_TYPE",
                        f"voice_synthesize with engine='qwen3_tts' requires synthesis_mode='voice_clone' (got '{raw_mode}').",
                        status_code=400,
                    )
                synthesis_mode = "voice_clone"
        elif job_type == "voice_cleanup":
            engine = raw_eng or "audio_hygiene"
            if engine != "audio_hygiene":
                raise FilmsValidationError(
                    "INVALID_ENGINE",
                    f"voice_cleanup requires engine='audio_hygiene' (got '{engine}').",
                    status_code=400,
                )
            synthesis_mode = "audio_cleanup"
        elif job_type == "voice_transcribe":
            engine = raw_eng or "whisper_asr"
            if engine != "whisper_asr":
                raise FilmsValidationError(
                    "INVALID_ENGINE",
                    f"voice_transcribe requires engine='whisper_asr' (got '{engine}').",
                    status_code=400,
                )
            if raw_mode and raw_mode != "transcribe":
                raise FilmsValidationError(
                    "INVALID_JOB_TYPE",
                    f"voice_transcribe requires synthesis_mode='transcribe' (got '{raw_mode}').",
                    status_code=400,
                )
            synthesis_mode = "transcribe"
        else:  # voice_lora_train
            engine = raw_eng or "voxcpm2"
            if engine != "voxcpm2":
                raise FilmsValidationError(
                    "INVALID_ENGINE",
                    f"voice_lora_train requires engine='voxcpm2' (got '{engine}').",
                    status_code=400,
                )
            synthesis_mode = "lora_train"
    else:
        raise FilmsValidationError(
            "INVALID_JOB_TYPE",
            f"Unsupported job_type '{payload.get('job_type')}'. Expected one of {VALID_VOICE_JOB_TYPES} or supported compound aliases.",
            status_code=400,
        )

    voice_id: Optional[str] = None
    if payload.get("voice_id") is not None and str(payload.get("voice_id")).strip():
        voice_id = validate_voice_id(str(payload["voice_id"]))

    target_sec, target_frames = _resolve_optional_clip_tier(
        target_clip_duration_sec=payload.get("target_clip_duration_sec"),
        target_num_frames=payload.get("target_num_frames"),
    )

    # Merge top-level + nested `params` if caller structured request with a params dict
    nested = payload.get("params") if isinstance(payload.get("params"), Mapping) else {}
    merged: Dict[str, Any] = {**dict(nested), **dict(payload)}
    merged["synthesis_mode"] = synthesis_mode

    if voice_id and job_type == "voice_synthesize":
        master_ref_path = build_structured_voice_paths(voice_id)["master_ref"]
        if engine == "voxcpm2":
            if not merged.get("reference_wav_path") and not merged.get("ref_audio_gcs_path"):
                merged["reference_wav_path"] = master_ref_path
            if synthesis_mode == "ultimate_clone" and not merged.get("prompt_wav_path"):
                merged["prompt_wav_path"] = merged["reference_wav_path"]
        elif engine == "qwen3_tts":
            if (
                not merged.get("ref_audio_gcs_path")
                and not merged.get("reference_wav_path")
                and not merged.get("ref_audio")
                and not merged.get("ref_audio_base64")
                and not merged.get("voice_clone_prompt_gcs_path")
            ):
                merged["ref_audio_gcs_path"] = master_ref_path

    if engine == "voxcpm2" and job_type in ("voice_design", "voice_synthesize"):
        params = validate_voxcpm2_request(merged)
    elif engine == "qwen3_tts" and job_type == "voice_design":
        params = validate_qwen3_voice_design_request(merged)
    elif engine == "qwen3_tts" and job_type == "voice_synthesize":
        params = validate_qwen3_base_clone_request(merged)
    elif job_type == "voice_cleanup":
        params = validate_voice_cleanup_request(merged)
    elif job_type == "voice_transcribe":
        params = validate_voice_transcribe_request(merged)
    else:  # voice_lora_train
        ds = validate_voxcpm2_lora_dataset(
            merged.get("train_rows") or [],
            merged.get("val_rows"),
            auto_split_val=bool(merged.get("auto_split_val", False)),
            auto_populate_ref_pairs=bool(merged.get("auto_populate_ref_pairs", False)),
            require_ref_ratio=bool(merged.get("require_ref_ratio", False)),
        )
        cfg_in = dict(merged.get("lora_config") or {}) if isinstance(merged.get("lora_config"), Mapping) else {}
        for k in (
            "gpu_vram_gib",
            "cuda_available",
            "pretrained_path",
            "sample_rate",
            "out_sample_rate",
            "batch_size",
            "grad_accum_steps",
            "max_batch_tokens",
            "learning_rate",
            "weight_decay",
            "max_grad_norm",
            "num_epochs",
            "max_steps",
            "save_interval",
            "valid_interval",
            "lora",
            "lora_r",
            "lora_alpha",
            "lora_dropout",
            "train_manifest_path",
            "val_manifest_path",
            "save_path",
        ):
            if k in merged and k not in cfg_in:
                cfg_in[k] = merged[k]
        cfg_bundle = build_voxcpm2_lora_config(cfg_in)
        params = {
            "model_id": VOXCPM2_MODEL_ID,
            "dataset": ds,
            "config": cfg_bundle["config"],
            "yaml_text": cfg_bundle["yaml_text"],
            "target_voice_id": voice_id,
            "warnings": list(ds["warnings"]),
        }

    return {
        "job_type": job_type,
        "engine": engine,
        "synthesis_mode": synthesis_mode,
        "voice_id": voice_id,
        "target_clip_duration_sec": target_sec,
        "target_num_frames": target_frames,
        "params": params,
        "warnings": list(params.get("warnings") or []),
    }


def validate_voice_meta(
    meta: Mapping[str, Any],
    *,
    require_timestamps: bool = False,
) -> Dict[str, Any]:
    """
    Validates all 15 canonical `refs/voices/<voice_id>/voice_meta.json` fields (§5.2)
    and returns a clean normalized dict ready for atomic GCS persistence.
    """
    if not isinstance(meta, Mapping):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta must be a JSON object.", status_code=400)

    voice_id = validate_voice_id(str(meta.get("voice_id") or ""))

    display_name = meta.get("display_name")
    if not isinstance(display_name, str) or not display_name.strip() or len(display_name.strip()) > 120:
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            "voice_meta.display_name must be a non-empty string (<= 120 chars).",
            status_code=400,
        )
    clean_display_name = display_name.strip()

    origin = str(meta.get("origin") or "").strip()
    if origin not in VALID_VOICE_ORIGINS:
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            f"voice_meta.origin must be one of {VALID_VOICE_ORIGINS} (got {meta.get('origin')!r}).",
            status_code=400,
        )

    raw_lang = meta.get("language")
    if not isinstance(raw_lang, str) or not raw_lang.strip():
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.language must be a non-empty string.", status_code=400)
    lang_stripped = raw_lang.strip()
    if origin == "designed_qwen3":
        language = normalize_qwen_language(lang_stripped)
    else:
        language = _QWEN_LANG_BY_LOWER.get(lang_stripped.lower(), lang_stripped[:40])

    raw_ref_text = meta.get("ref_text")
    if not isinstance(raw_ref_text, str):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.ref_text must be a string.", status_code=400)
    ref_text = raw_ref_text.strip()

    raw_design_instruct = meta.get("design_instruct", "")
    if raw_design_instruct is None:
        raw_design_instruct = ""
    if not isinstance(raw_design_instruct, str):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.design_instruct must be a string.", status_code=400)
    design_instruct = raw_design_instruct.strip()

    raw_dur = meta.get("duration_sec")
    if isinstance(raw_dur, bool) or not isinstance(raw_dur, (int, float)) or not math.isfinite(float(raw_dur)):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.duration_sec must be a finite number.", status_code=400)
    duration_sec = float(raw_dur)
    if duration_sec < MIN_VOICE_REF_DURATION_SEC or duration_sec > MAX_VOICE_REF_DURATION_SEC:
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            (
                f"voice_meta.duration_sec ({duration_sec:.3f}s) must be within "
                f"[{MIN_VOICE_REF_DURATION_SEC:.1f}s, {MAX_VOICE_REF_DURATION_SEC:.1f}s]."
            ),
            status_code=400,
        )

    raw_sr = meta.get("sample_rate")
    if isinstance(raw_sr, bool) or not isinstance(raw_sr, int) or raw_sr not in VALID_MASTER_REF_SAMPLE_RATES:
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            f"voice_meta.sample_rate must be one of {VALID_MASTER_REF_SAMPLE_RATES} (got {raw_sr!r}).",
            status_code=400,
        )

    has_lora = meta.get("has_lora", False)
    if not isinstance(has_lora, bool):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.has_lora must be a boolean.", status_code=400)

    expected_lora_pfx = build_structured_voice_paths(voice_id)["lora_prefix"]
    raw_lora_pfx = meta.get("lora_gcs_prefix")
    if has_lora:
        if raw_lora_pfx is None or not str(raw_lora_pfx).strip():
            lora_gcs_prefix: Optional[str] = expected_lora_pfx
        else:
            lp = str(raw_lora_pfx).strip()
            if not lp.endswith("/"):
                lp += "/"
            if lp != expected_lora_pfx:
                raise FilmsValidationError(
                    "INVALID_VOICE_META",
                    f"voice_meta.lora_gcs_prefix must be '{expected_lora_pfx}' when has_lora=True (got '{raw_lora_pfx}').",
                    status_code=400,
                )
            lora_gcs_prefix = lp
    else:
        if raw_lora_pfx is not None and str(raw_lora_pfx).strip():
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                "voice_meta.lora_gcs_prefix must be null when has_lora=False.",
                status_code=400,
            )
        lora_gcs_prefix = None

    raw_qwen_size = meta.get("qwen_prompt_model_size")
    if raw_qwen_size is None or (isinstance(raw_qwen_size, str) and not raw_qwen_size.strip()):
        qwen_prompt_model_size: Optional[str] = None
    elif isinstance(raw_qwen_size, str) and raw_qwen_size.strip().lower() in VALID_QWEN_PROMPT_MODEL_SIZES:
        qwen_prompt_model_size = raw_qwen_size.strip().lower()
    else:
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            f"voice_meta.qwen_prompt_model_size must be null, '1b7', or '0b6' (got {raw_qwen_size!r}).",
            status_code=400,
        )

    raw_char_ref = meta.get("default_character_ref")
    if raw_char_ref is None or (isinstance(raw_char_ref, str) and not raw_char_ref.strip()):
        default_character_ref: Optional[str] = None
    elif isinstance(raw_char_ref, str):
        cref = raw_char_ref.strip()
        if (
            not _SAFE_PEOPLE_REF_RE.fullmatch(cref)
            or ".." in cref.split("/")
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in cref)
        ):
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"voice_meta.default_character_ref must be null or 'refs/people/<file>' (got '{raw_char_ref}').",
                status_code=400,
            )
        default_character_ref = cref
    else:
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.default_character_ref must be a string or null.", status_code=400)

    cleanup_applied = meta.get("cleanup_applied", False)
    if not isinstance(cleanup_applied, bool):
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.cleanup_applied must be a boolean.", status_code=400)

    raw_pitch = meta.get("pitch_shift_semitones")
    if raw_pitch is None or (isinstance(raw_pitch, str) and not raw_pitch.strip()):
        pitch_shift_semitones: Optional[float] = None
    elif isinstance(raw_pitch, bool) or not isinstance(raw_pitch, (int, float)) or not math.isfinite(float(raw_pitch)):
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            (
                f"voice_meta.pitch_shift_semitones must be null or a finite number in "
                f"[{MIN_VOICE_PITCH_SHIFT_SEMITONES}, {MAX_VOICE_PITCH_SHIFT_SEMITONES}] (got {raw_pitch!r})."
            ),
            status_code=400,
        )
    else:
        pitch_f = float(raw_pitch)
        if pitch_f < MIN_VOICE_PITCH_SHIFT_SEMITONES or pitch_f > MAX_VOICE_PITCH_SHIFT_SEMITONES:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                (
                    f"voice_meta.pitch_shift_semitones ({pitch_f}) must be within "
                    f"[{MIN_VOICE_PITCH_SHIFT_SEMITONES}, {MAX_VOICE_PITCH_SHIFT_SEMITONES}]."
                ),
                status_code=400,
            )
        pitch_shift_semitones = round(pitch_f, 3)

    raw_rvc = meta.get("rvc_model_gcs_path")
    if raw_rvc is None or (isinstance(raw_rvc, str) and not raw_rvc.strip()):
        rvc_model_gcs_path: Optional[str] = None
    elif isinstance(raw_rvc, str):
        rvc_raw = raw_rvc.strip()
        if rvc_raw.lower().startswith("gs://"):
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"voice_meta.rvc_model_gcs_path must be a relative GCS object path (got '{raw_rvc}').",
                status_code=400,
            )
        try:
            rvc_clean = validate_voice_media_proxy_path(rvc_raw)
        except FilmsError as exc:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"Invalid voice_meta.rvc_model_gcs_path '{raw_rvc}': {exc.message}",
                status_code=400,
            ) from exc
        if Path(rvc_clean).suffix.lower() not in VALID_RVC_MODEL_EXTENSIONS:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"voice_meta.rvc_model_gcs_path must end with one of {VALID_RVC_MODEL_EXTENSIONS} (got '{rvc_clean}').",
                status_code=400,
            )
        expected_voice_folder = build_structured_voice_paths(voice_id)["folder_prefix"]
        if rvc_clean.startswith(VOICE_LIBRARY_PREFIX) and not rvc_clean.startswith(expected_voice_folder):
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"voice_meta.rvc_model_gcs_path under '{VOICE_LIBRARY_PREFIX}' must reside under '{expected_voice_folder}' (got '{rvc_clean}').",
                status_code=400,
            )
        rvc_model_gcs_path = rvc_clean
    else:
        raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.rvc_model_gcs_path must be a string or null.", status_code=400)

    now_iso = _utc_now_iso()
    raw_created = meta.get("created_at")
    raw_updated = meta.get("updated_at")
    if require_timestamps:
        if not isinstance(raw_created, str) or _parse_utc_iso_epoch(raw_created) is None:
            raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.created_at must be a valid ISO-8601 UTC timestamp.", status_code=400)
        if not isinstance(raw_updated, str) or _parse_utc_iso_epoch(raw_updated) is None:
            raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.updated_at must be a valid ISO-8601 UTC timestamp.", status_code=400)
        created_at = raw_created.strip()
        updated_at = raw_updated.strip()
    else:
        if raw_created is not None and str(raw_created).strip():
            if _parse_utc_iso_epoch(raw_created) is None:
                raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.created_at must be a valid ISO-8601 UTC timestamp.", status_code=400)
            created_at = str(raw_created).strip()
        else:
            created_at = now_iso
        if raw_updated is not None and str(raw_updated).strip():
            if _parse_utc_iso_epoch(raw_updated) is None:
                raise FilmsValidationError("INVALID_VOICE_META", "voice_meta.updated_at must be a valid ISO-8601 UTC timestamp.", status_code=400)
            updated_at = str(raw_updated).strip()
        else:
            updated_at = created_at

    return {
        "voice_id": voice_id,
        "display_name": clean_display_name,
        "origin": origin,
        "language": language,
        "ref_text": ref_text,
        "design_instruct": design_instruct,
        "duration_sec": round(duration_sec, 6),
        "sample_rate": int(raw_sr),
        "has_lora": bool(has_lora),
        "lora_gcs_prefix": lora_gcs_prefix,
        "qwen_prompt_model_size": qwen_prompt_model_size,
        "default_character_ref": default_character_ref,
        "cleanup_applied": bool(cleanup_applied),
        "pitch_shift_semitones": pitch_shift_semitones,
        "rvc_model_gcs_path": rvc_model_gcs_path,
        "created_at": created_at,
        "updated_at": updated_at,
    }


def _probe_audio_duration_exact_ffprobe(data: bytes, ext: str) -> Optional[Dict[str, Any]]:
    fp_bin = shutil.which("ffprobe")
    if not fp_bin:
        return None
    suffix = ext if ext.startswith(".") else f".{ext}"
    tmp_path: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile(prefix="platodoom_voice_exact_", suffix=suffix, delete=False) as tf:
            tf.write(data)
            tmp_path = tf.name
        proc = subprocess.run(
            [
                fp_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,sample_rate,channels,duration",
                "-of",
                "json",
                tmp_path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        info = json.loads(proc.stdout)
        streams = [s for s in (info.get("streams") or []) if s.get("codec_type") == "audio"]
        if not streams:
            return None
        a0 = streams[0]
        raw_dur = (info.get("format") or {}).get("duration") or a0.get("duration")
        if raw_dur in (None, "", "N/A"):
            return None
        dur_f = float(raw_dur)
        if not math.isfinite(dur_f) or dur_f <= 0:
            return None
        sr_val = int(a0.get("sample_rate") or 0) or None
        ch_val = int(a0.get("channels") or 0) or None
        return {
            "duration_sec": dur_f,
            "sample_rate": sr_val,
            "channels": ch_val,
            "bits_per_sample": None,
            "sample_count": int(round(dur_f * sr_val)) if sr_val else None,
            "source": "ffprobe",
        }
    except Exception:
        return None
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def measure_wav_duration_exact(
    data: Optional[bytes] = None,
    *,
    sample_count: Optional[int] = None,
    sample_rate: Optional[int] = None,
    filename: str = "audio.wav",
) -> Dict[str, Any]:
    """
    Computes exact UNROUNDED audio duration (critical for MiniMax-H3's `0.15s` safety
    margin so a `4.854s` WAV never rounds down to `4.85s` and slips past `> 4.85s`).
    """
    if sample_count is not None or sample_rate is not None:
        if (
            isinstance(sample_count, bool)
            or isinstance(sample_rate, bool)
            or not isinstance(sample_count, int)
            or not isinstance(sample_rate, int)
            or sample_count <= 0
            or sample_rate <= 0
        ):
            raise FilmsValidationError(
                "INVALID_AUDIO_FORMAT",
                f"sample_count and sample_rate must both be positive integers (got {sample_count!r}, {sample_rate!r}).",
                status_code=400,
            )
        return {
            "duration_sec": float(sample_count) / float(sample_rate),
            "sample_count": int(sample_count),
            "sample_rate": int(sample_rate),
            "channels": 1,
            "bits_per_sample": None,
            "source": "sample_count",
        }

    if not isinstance(data, (bytes, bytearray)) or not data:
        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Audio payload bytes are empty.", status_code=400)

    raw = bytes(data)
    if len(raw) >= 44 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        offset = 12
        total = len(raw)
        channels: Optional[int] = None
        sr: Optional[int] = None
        byte_rate: Optional[int] = None
        block_align: Optional[int] = None
        bps: Optional[int] = None
        data_chunk_size: Optional[int] = None

        while offset + 8 <= total:
            chunk_id = raw[offset : offset + 4]
            chunk_size = struct.unpack("<I", raw[offset + 4 : offset + 8])[0]
            chunk_start = offset + 8
            chunk_end = min(total, chunk_start + chunk_size)

            if chunk_id == b"fmt ":
                if chunk_end - chunk_start < 16:
                    raise FilmsValidationError(
                        "INVALID_AUDIO_FORMAT",
                        "Corrupted WAV file: truncated 'fmt ' chunk.",
                        status_code=400,
                    )
                _fmt, channels, sr, byte_rate, block_align, bps = struct.unpack(
                    "<HHIIHH", raw[chunk_start : chunk_start + 16]
                )
            elif chunk_id == b"data":
                data_chunk_size = chunk_size

            step = chunk_size + (chunk_size & 1)
            if step == 0 and chunk_id == b"\x00\x00\x00\x00":
                break
            offset = chunk_start + step

        if (
            channels is None
            or sr is None
            or byte_rate is None
            or byte_rate <= 0
            or data_chunk_size is None
            or data_chunk_size <= 0
            or channels < 1
            or channels > 8
            or sr < 8000
        ):
            raise FilmsValidationError(
                "INVALID_AUDIO_FORMAT",
                "Corrupted WAV file: missing valid 'fmt ' or 'data' chunk.",
                status_code=400,
            )

        exact_dur = float(data_chunk_size) / float(byte_rate)
        eff_align = block_align if (block_align and block_align > 0) else (channels * max(1, (bps or 16) // 8))
        sc = data_chunk_size // eff_align if eff_align > 0 else int(round(exact_dur * sr))
        return {
            "duration_sec": exact_dur,
            "sample_count": int(sc),
            "sample_rate": int(sr),
            "channels": int(channels),
            "bits_per_sample": int(bps or 16),
            "source": "wav_riff",
        }

    ext = Path(str(filename or "audio.bin")).suffix.lower() or ".wav"
    probed = _probe_audio_duration_exact_ffprobe(raw, ext)
    if probed is not None:
        return probed

    raise FilmsValidationError(
        "INVALID_AUDIO_FORMAT",
        f"Could not measure exact audio duration for '{filename}'. Provide a valid PCM WAV file or install ffprobe.",
        status_code=400,
    )


def evaluate_clip_duration_compatibility(
    audio_duration_sec: float,
    *,
    target_clip_duration_sec: Optional[float] = None,
    target_num_frames: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Non-destructive standalone Voice Studio clip-fit evaluator (FS-043 §2.1 #2, EC-04).
    Supports BOTH standalone tiers (`5s/124f`, `10s/243f`, `15s/362f`) AND FS-042 `51m`
    continuation tiers (`4.25s/102f`, `6.375s[6.38s]/153f`, `8.5s/204f`,
    `10.625s[10.63s]/255f`, `12.75s/306f`). Never throws on duration overflow so
    generated WAV audio is always preserved.
    """
    if (
        isinstance(audio_duration_sec, bool)
        or not isinstance(audio_duration_sec, (int, float))
        or not math.isfinite(float(audio_duration_sec))
        or float(audio_duration_sec) <= 0.0
    ):
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"audio_duration_sec must be a positive finite number (got {audio_duration_sec!r}).",
            status_code=400,
        )

    dur = float(audio_duration_sec)
    target_sec, target_frames = _resolve_optional_clip_tier(
        target_clip_duration_sec=target_clip_duration_sec,
        target_num_frames=target_num_frames,
    )
    if target_sec is None or target_frames is None:
        return {
            "ok": True,
            "gated": False,
            "fits": True,
            "audio_duration_sec": dur,
            "target_clip_duration_sec": None,
            "target_num_frames": None,
            "target_tier_mode": None,
            "target_tier_label": None,
            "max_allowed_sec": None,
            "safety_margin_sec": MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC,
            "excess_sec": 0.0,
            "headroom_sec": None,
            "recommended_clip_duration_sec": None,
            "recommended_num_frames": None,
            "recommended_tier_label": None,
            "warning_code": None,
            "message": None,
        }

    tier_entry = _find_clip_tier_entry(num_frames=target_frames)
    assert tier_entry is not None
    tier_mode = str(tier_entry["mode"])
    tier_label = str(tier_entry["label"])
    max_allowed = round(target_sec - MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC, 6)

    if dur <= max_allowed:
        return {
            "ok": True,
            "gated": True,
            "fits": True,
            "audio_duration_sec": dur,
            "target_clip_duration_sec": target_sec,
            "target_num_frames": target_frames,
            "target_tier_mode": tier_mode,
            "target_tier_label": tier_label,
            "max_allowed_sec": max_allowed,
            "safety_margin_sec": MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC,
            "excess_sec": 0.0,
            "headroom_sec": round(max_allowed - dur, 6),
            "recommended_clip_duration_sec": None,
            "recommended_num_frames": None,
            "recommended_tier_label": None,
            "warning_code": None,
            "message": None,
        }

    rec_entry: Optional[Dict[str, Any]] = None
    same_family = sorted(
        (e for e in MINIMAX_H3_ALL_CLIP_TIERS if e["mode"] == tier_mode),
        key=lambda e: float(e["duration_sec"]),
    )
    for cand in same_family:
        if float(cand["duration_sec"]) > target_sec and dur <= round(
            float(cand["duration_sec"]) - MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC, 6
        ):
            rec_entry = cand
            break
    if rec_entry is None and tier_mode == "continuation":
        standalone_sorted = sorted(
            (e for e in MINIMAX_H3_ALL_CLIP_TIERS if e["mode"] == "standalone"),
            key=lambda e: float(e["duration_sec"]),
        )
        for cand in standalone_sorted:
            if dur <= round(float(cand["duration_sec"]) - MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC, 6):
                rec_entry = cand
                break

    excess = round(dur - max_allowed, 6)
    if rec_entry is not None:
        rec_sec: Optional[float] = float(rec_entry["duration_sec"])
        rec_frames: Optional[int] = int(rec_entry["num_frames"])
        rec_label = str(rec_entry["label"])
        rec_hint = f"Select {rec_label} or shorten the dialogue line."
    else:
        rec_sec = None
        rec_frames = None
        rec_label = "Split across chained clips"
        rec_hint = "Audio exceeds the 15s (362f) standalone ceiling (14.85s); split across chained clips or tighten wording."

    msg = (
        f"Synthesized dialogue ({dur:.3f}s) exceeds target {tier_label} window "
        f"(ceiling {max_allowed:.3f}s with 0.15s safety margin; +{excess:.3f}s over). "
        f"Audio was preserved. {rec_hint}"
    )
    return {
        "ok": True,
        "gated": True,
        "fits": False,
        "audio_duration_sec": dur,
        "target_clip_duration_sec": target_sec,
        "target_num_frames": target_frames,
        "target_tier_mode": tier_mode,
        "target_tier_label": tier_label,
        "max_allowed_sec": max_allowed,
        "safety_margin_sec": MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC,
        "excess_sec": excess,
        "headroom_sec": 0.0,
        "recommended_clip_duration_sec": rec_sec,
        "recommended_num_frames": rec_frames,
        "recommended_tier_label": rec_label,
        "warning_code": "DIALOGUE_EXCEEDS_TARGET_WINDOW",
        "message": msg,
    }


def validate_dialogue_clip_duration(
    audio_duration_sec: float,
    *,
    target_clip_duration_sec: Optional[float] = None,
    target_num_frames: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Downstream MiniMax-H3 Clip-Duration Compatibility Gate (§5.3, EC-14):
      - Canonical standalone tiers: `5.0s` (`124f`), `10.0s` (`243f`), `15.0s` (`362f`) @ `24 fps`,
        plus FS-042 `51m` continuation tiers (`102f`, `153f`, `204f`, `255f`, `306f`).
      - Enforces `audio_duration_sec <= target_clip_duration_sec - 0.15s` at full precision.
      - Fails fast with `DIALOGUE_EXCEEDS_CLIP_DURATION` recommending the next valid clip tier
        (or tighter wording above `14.85s`) — NEVER silently truncating spoken dialogue.
    """
    if target_clip_duration_sec is None and target_num_frames is None:
        target_clip_duration_sec = 5.0

    fit = evaluate_clip_duration_compatibility(
        audio_duration_sec,
        target_clip_duration_sec=target_clip_duration_sec,
        target_num_frames=target_num_frames,
    )
    target_sec = float(fit["target_clip_duration_sec"])
    target_frames = int(fit["target_num_frames"])
    max_allowed = float(fit["max_allowed_sec"])
    dur = float(fit["audio_duration_sec"])

    if not fit["fits"]:
        rec_sec = fit["recommended_clip_duration_sec"]
        rec_frames = fit["recommended_num_frames"]
        if rec_sec is not None and rec_frames is not None:
            recommendation = (
                f"Upsize target MiniMax-H3 clip to {fit['recommended_tier_label']} (@ {CLIP_FPS} fps) "
                "or shorten the dialogue line."
            )
        else:
            recommendation = (
                "Dialogue exceeds the maximum 15s (362f) MiniMax-H3 clip window (14.85s audio ceiling). "
                "Split into two clips or tighten the wording."
            )
        excess = float(fit["excess_sec"])
        raise FilmsValidationError(
            "DIALOGUE_EXCEEDS_CLIP_DURATION",
            (
                f"Synthesized dialogue ({dur:.3f}s) exceeds the {fit['target_tier_label']} "
                f"MiniMax-H3 clip audio ceiling of {max_allowed:.2f}s (0.15s safety margin; +{excess:.3f}s over). "
                f"{recommendation}"
            ),
            status_code=400,
            details={
                "audio_duration_sec": dur,
                "target_clip_duration_sec": target_sec,
                "target_num_frames": target_frames,
                "max_allowed_sec": max_allowed,
                "safety_margin_sec": MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC,
                "excess_sec": excess,
                "recommended_clip_duration_sec": rec_sec,
                "recommended_num_frames": rec_frames,
                "recommended_tier_label": fit["recommended_tier_label"],
                "recommendation": recommendation,
            },
        )

    return {
        "ok": True,
        "audio_duration_sec": dur,
        "target_clip_duration_sec": target_sec,
        "target_num_frames": target_frames,
        "max_allowed_sec": max_allowed,
        "safety_margin_sec": MINIMAX_H3_DIALOGUE_SAFETY_MARGIN_SEC,
        "headroom_sec": float(fit["headroom_sec"]),
        "clip_duration_sec_exact": clip_duration_for_frames(target_frames),
    }


def resolve_default_voice_for_character(
    voices: Sequence[Mapping[str, Any]],
    character_ref: str,
) -> Dict[str, Any]:
    """
    FS-043 §3.1 deterministic resolver for a character's default Voice Studio voice.
    Selects the most recently `updated_at` voice claiming `character_ref` and emits
    a non-silent warning + `duplicate_voice_ids` list if multiple legacy bindings exist.
    """
    clean_ref = str(character_ref or "").strip()
    if not _SAFE_PEOPLE_REF_RE.fullmatch(clean_ref) or ".." in clean_ref.split("/"):
        raise FilmsValidationError(
            "INVALID_CHARACTER_REF",
            f"character_ref must match 'refs/people/<filename>' (got '{character_ref}').",
            status_code=400,
        )

    matches: List[Mapping[str, Any]] = []
    for item in voices:
        if not isinstance(item, Mapping):
            continue
        if str(item.get("default_character_ref") or "").strip() == clean_ref:
            matches.append(item)

    matches.sort(
        key=lambda v: (
            _parse_utc_iso_epoch(v.get("updated_at")) or 0.0,
            str(v.get("voice_id") or v.get("object_path") or ""),
        ),
        reverse=True,
    )

    winner = dict(matches[0]) if matches else None
    winner_vid = str(winner.get("voice_id") or "").strip() or None if winner is not None else None
    dup_vids = [
        str(v.get("voice_id") or v.get("object_path") or "").strip()
        for v in matches[1:]
        if str(v.get("voice_id") or v.get("object_path") or "").strip()
    ]
    warning: Optional[str] = None
    if dup_vids:
        warning = (
            f"Multiple voices ({len(matches)}) claim default_character_ref='{clean_ref}'; "
            f"deterministically selected most recently updated voice '{winner_vid}' "
            f"(older duplicates: {', '.join(dup_vids)})."
        )

    return {
        "character_ref": clean_ref,
        "voice": winner,
        "voice_id": winner_vid,
        "duplicate_voice_ids": dup_vids,
        "warning": warning,
    }


def _trim_pcm16_wav_bytes_stdlib(
    raw_wav: bytes,
    *,
    start_sec: float,
    end_sec: float,
    target_sample_rate: int,
) -> bytes:
    """Pure-stdlib PCM16 WAV excerpt slicer with 10 ms linear edge fades (fallback when ffmpeg is absent)."""
    with tempfile.NamedTemporaryFile(prefix="platodoom_trim_in_", suffix=".wav", delete=False) as tf:
        tf.write(raw_wav)
        in_path = tf.name
    try:
        with wave.open(in_path, "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            nframes = wf.getnframes()
            if sw != 2:
                raise FilmsError(
                    "WAV_TRIM_FAILED",
                    f"Pure-stdlib trim fallback requires 16-bit PCM WAV (got sampwidth={sw}) and ffmpeg is unavailable.",
                    status_code=500,
                )
            if sr != target_sample_rate:
                raise FilmsError(
                    "WAV_TRIM_FAILED",
                    f"Pure-stdlib trim fallback cannot resample {sr} Hz -> {target_sample_rate} Hz without ffmpeg.",
                    status_code=500,
                )
            start_frame = max(0, min(nframes, int(round(start_sec * sr))))
            end_frame = max(start_frame, min(nframes, int(round(end_sec * sr))))
            wf.setpos(start_frame)
            raw_slice = wf.readframes(end_frame - start_frame)
    finally:
        try:
            os.unlink(in_path)
        except OSError:
            pass

    total_ints = len(raw_slice) // 2
    samples = struct.unpack(f"<{total_ints}h", raw_slice[: total_ints * 2])
    if ch > 1:
        mono = [
            int(round(sum(samples[i : i + ch]) / float(ch)))
            for i in range(0, len(samples), ch)
        ]
    else:
        mono = list(samples)

    n = len(mono)
    fade_n = min(n // 4, max(0, int(round(0.010 * target_sample_rate))))
    if fade_n > 1:
        for i in range(fade_n):
            g = float(i) / float(fade_n - 1)
            mono[i] = int(round(mono[i] * g))
            mono[n - 1 - i] = int(round(mono[n - 1 - i] * g))

    pcm_out = struct.pack(f"<{n}h", *(max(-32768, min(32767, v)) for v in mono))
    with tempfile.NamedTemporaryFile(prefix="platodoom_trim_out_", suffix=".wav", delete=False) as tf_out:
        out_path = tf_out.name
    try:
        with wave.open(out_path, "wb") as wf_out:
            wf_out.setnchannels(1)
            wf_out.setsampwidth(2)
            wf_out.setframerate(target_sample_rate)
            wf_out.writeframes(pcm_out)
        return Path(out_path).read_bytes()
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass


def trim_wav_bytes_excerpt(
    raw_wav: bytes,
    *,
    trim_start_sec: Optional[float] = None,
    trim_end_sec: Optional[float] = None,
    target_sample_rate: Optional[int] = None,
    ffmpeg_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    FS-043 §2.1 #3 lock-time excerpt trimmer.
    Validates `[trim_start_sec, trim_end_sec]` fail-fast (`3.0..30.0s` resulting excerpt),
    executes real local `ffmpeg` with 10 ms click-free edge fades (mono PCM16), and falls
    back to pure-stdlib PCM16 slicing only if no `ffmpeg` binary is installed.
    """
    src_info = measure_wav_duration_exact(bytes(raw_wav), filename="source.wav")
    src_dur = float(src_info["duration_sec"])
    src_sr = int(src_info["sample_rate"])

    for name, val in (("trim_start_sec", trim_start_sec), ("trim_end_sec", trim_end_sec)):
        if val is not None and (
            isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val))
        ):
            raise FilmsValidationError(
                "INVALID_TRIM_RANGE",
                f"{name} must be a finite number in seconds (got {val!r}).",
                status_code=400,
            )

    eff_start = 0.0 if trim_start_sec is None else float(trim_start_sec)
    eff_end = src_dur if trim_end_sec is None else float(trim_end_sec)

    if eff_start < 0.0:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            f"trim_start_sec ({eff_start:.3f}s) must be >= 0.0s.",
            status_code=400,
        )
    if eff_end <= eff_start:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            f"trim_end_sec ({eff_end:.3f}s) must be strictly greater than trim_start_sec ({eff_start:.3f}s).",
            status_code=400,
        )
    if eff_end > src_dur + 1e-3:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            f"trim_end_sec ({eff_end:.3f}s) exceeds source audio duration ({src_dur:.3f}s).",
            status_code=400,
        )

    clamped_end = min(eff_end, src_dur)
    excerpt_dur = clamped_end - eff_start
    if excerpt_dur < MIN_VOICE_REF_DURATION_SEC - 1e-6 or excerpt_dur > MAX_VOICE_REF_DURATION_SEC + 1e-6:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            (
                f"Trimmed excerpt duration ({excerpt_dur:.3f}s) must be within "
                f"[{MIN_VOICE_REF_DURATION_SEC:.1f}s, {MAX_VOICE_REF_DURATION_SEC:.1f}s] (5-12s recommended)."
            ),
            status_code=400,
            details={
                "trim_start_sec": eff_start,
                "trim_end_sec": clamped_end,
                "excerpt_duration_sec": round(excerpt_dur, 6),
                "source_duration_sec": round(src_dur, 6),
            },
        )

    if target_sample_rate is not None:
        if isinstance(target_sample_rate, bool) or not isinstance(target_sample_rate, int) or target_sample_rate not in VALID_MASTER_REF_SAMPLE_RATES:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"target_sample_rate must be one of {VALID_MASTER_REF_SAMPLE_RATES} (got {target_sample_rate!r}).",
                status_code=400,
            )
        eff_sr = int(target_sample_rate)
    else:
        eff_sr = src_sr if src_sr in VALID_MASTER_REF_SAMPLE_RATES else VOXCPM2_OUTPUT_SAMPLE_RATE

    ff_candidate = ffmpeg_bin if ffmpeg_bin is not None else "ffmpeg"
    ff_path = shutil.which(ff_candidate) if str(ff_candidate).strip() else None

    if ff_path:
        with tempfile.TemporaryDirectory(prefix="platodoom_voice_trim_") as td:
            in_p = Path(td) / "source.wav"
            out_p = Path(td) / "trimmed.wav"
            in_p.write_bytes(bytes(raw_wav))
            fade_d = min(0.010, max(0.001, excerpt_dur / 4.0))
            fade_out_st = max(0.0, excerpt_dur - fade_d)
            af = (
                f"atrim=start={eff_start:.6f}:end={clamped_end:.6f},"
                "asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={fade_d:.6f},"
                f"afade=t=out:st={fade_out_st:.6f}:d={fade_d:.6f}"
            )
            proc = subprocess.run(
                [
                    ff_path,
                    "-hide_banner",
                    "-nostats",
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(in_p),
                    "-ac",
                    "1",
                    "-ar",
                    str(eff_sr),
                    "-af",
                    af,
                    "-c:a",
                    "pcm_s16le",
                    str(out_p),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode != 0 or not out_p.is_file():
                raise FilmsError(
                    "WAV_TRIM_FAILED",
                    f"ffmpeg excerpt trim failed (exit {proc.returncode}): {(proc.stderr or '')[-400:]}",
                    status_code=500,
                )
            trimmed_bytes = out_p.read_bytes()
            backend = "ffmpeg"
    else:
        trimmed_bytes = _trim_pcm16_wav_bytes_stdlib(
            bytes(raw_wav),
            start_sec=eff_start,
            end_sec=clamped_end,
            target_sample_rate=eff_sr,
        )
        backend = "stdlib_pcm16"

    out_info = measure_wav_duration_exact(trimmed_bytes, filename="master_ref.wav")
    out_dur = float(out_info["duration_sec"])
    if out_dur < MIN_VOICE_REF_DURATION_SEC - 1e-3 or out_dur > MAX_VOICE_REF_DURATION_SEC + 1e-3:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            f"Produced trimmed WAV duration ({out_dur:.3f}s) fell outside [{MIN_VOICE_REF_DURATION_SEC:.1f}s, {MAX_VOICE_REF_DURATION_SEC:.1f}s].",
            status_code=400,
        )

    return {
        "wav_bytes": trimmed_bytes,
        "duration_sec": out_dur,
        "sample_rate": int(out_info["sample_rate"]),
        "channels": int(out_info["channels"]),
        "sample_count": int(out_info["sample_count"]),
        "trim_start_sec": round(eff_start, 6),
        "trim_end_sec": round(clamped_end, 6),
        "backend": backend,
    }


# ===========================================================================
# Section G — `VoiceStudioGCSStore` Orchestrator (`voice_studio/` + `refs/voices/`)
# ===========================================================================
class VoiceStudioGCSStore:
    """
    No-tunnel `{GCS Single Source of Truth}` orchestrator for Voice Studio sessions,
    raw audio uploads, FIFO jobs (`voice_design`, `voice_synthesize`, `voice_cleanup`,
    `voice_lora_train`), OCC CAS worker claiming & session fencing, stale-worker
    `WORKER_LOST` reconciliation, structured + flat `refs/voices/` library management,
    and strictly scoped media reads.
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

    def _channel_store(self) -> ChannelGCSStore:
        return ChannelGCSStore(gcs_store=self._gcs(), env=self._env)

    def _reconcile_lost_worker_jobs(
        self,
        dead_session_id: str,
        active_job_id: Optional[str] = None,
    ) -> List[str]:
        """
        Inspects `active_job_id` + `voice_studio/inbox/*.json` pointers and transitions
        any `running` job still claimed by `dead_session_id` to `failed` (`WORKER_LOST`)
        via OCC CAS, deleting its stale inbox pointer afterwards.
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

        listed_inbox = gcs.list_objects(VOICE_INBOX_PREFIX, max_results=1000)
        for item in listed_inbox.get("items") or []:
            obj_path = str(item.get("object_path") or item.get("name") or "")
            if obj_path.startswith(VOICE_INBOX_PREFIX) and obj_path.endswith(".json"):
                stem = obj_path[len(VOICE_INBOX_PREFIX) : -len(".json")]
                _add_candidate(stem)

        reconciled: List[str] = []
        now_iso = _utc_now_iso(self._now_fn())

        class _NoChange(Exception):
            pass

        for jid in candidate_ids:
            job_path = f"{VOICE_JOBS_PREFIX}{jid}/job.json"
            inbox_path = f"{VOICE_INBOX_PREFIX}{jid}.json"

            def _reconcile_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
                if not isinstance(curr, dict):
                    raise _NoChange()
                if curr.get("status") == "running" and str(curr.get("claimed_by_session_id") or "") == sid:
                    curr["status"] = "failed"
                    curr["error"] = {
                        "code": "WORKER_LOST",
                        "message": (
                            f"Colab Voice Studio session '{sid}' stopped reporting heartbeats "
                            f"(>{int(SESSION_STALE_AFTER_SEC)}s) while running this job. Boot a new session and retry."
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
        Reads `voice_studio/session/active.json`, computes `45s` staleness,
        reconciles stuck `WORKER_LOST` running jobs when stale, counts waiting
        `voice_studio/inbox/` items, and merges isolated `films_voice_studio`
        Auto-Run + Drive auth status.
        """
        from platodoom.films_colab import (
            get_voice_studio_colab_autorun_status,
            inspect_colab_drive_auth_status,
        )

        eff_env = self._eff_env()
        autorun = get_voice_studio_colab_autorun_status()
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
        active_doc, _gen = gcs.get_json(VOICE_SESSION_ACTIVE_PATH, default=None)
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

            if raw_state in LIVE_VOICE_SESSION_STATES:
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
                effective_state = raw_state if raw_state in TERMINAL_VOICE_SESSION_STATES else "offline"

        inbox_listing = gcs.list_objects(VOICE_INBOX_PREFIX, max_results=1000)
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

    def update_session_heartbeat(
        self,
        session_id: str,
        *,
        state: str,
        gpu_name: Optional[str] = None,
        gpu_vram_gib: Optional[float] = None,
        gpu_tier: Optional[str] = None,
        active_engine: Optional[str] = None,
        active_job_id: Optional[str] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Linearizable OCC CAS update on `voice_studio/session/active.json` with session fencing:
          - `state == "booting"`: new `session_id` claims ownership unconditionally (recording
            `supersedes_session_id` if replacing a prior live session).
          - `state != "booting"`: fails fast with HTTP `409` (`SESSION_SUPERSEDED`) if another
            active `session_id` currently owns `active.json`.
        """
        sid = str(session_id or "").strip()
        if not sid:
            raise FilmsValidationError("MISSING_SESSION_ID", "session_id cannot be empty.", status_code=400)
        norm_state = str(state or "").strip().lower()
        valid_states = LIVE_VOICE_SESSION_STATES + TERMINAL_VOICE_SESSION_STATES
        if norm_state not in valid_states:
            raise FilmsValidationError(
                "INVALID_SESSION_STATE",
                f"Unsupported Voice Studio session state '{state}'. Expected one of {valid_states}.",
                status_code=400,
            )

        gcs = self._gcs()
        gcs.require_bucket()
        now_epoch = float(self._now_fn())
        now_iso = _utc_now_iso(now_epoch)

        def _heartbeat_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            prev = dict(curr) if isinstance(curr, dict) else {}
            prev_sid = str(prev.get("session_id") or "").strip()
            prev_state = str(prev.get("state") or "offline").strip().lower()
            prev_updated = _parse_utc_iso_epoch(prev.get("updated_at")) or _parse_utc_iso_epoch(prev.get("started_at"))
            prev_is_live = (
                bool(prev_sid)
                and prev_state in LIVE_VOICE_SESSION_STATES
                and prev_updated is not None
                and (now_epoch - prev_updated) <= SESSION_STALE_AFTER_SEC
            )

            if norm_state != "booting" and prev_sid and prev_sid != sid and prev_is_live:
                raise FilmsError(
                    "SESSION_SUPERSEDED",
                    f"Voice Studio session '{sid}' was superseded by active session '{prev_sid}'.",
                    status_code=409,
                    details={"session_id": sid, "active_session_id": prev_sid},
                )

            supersedes = prev_sid if (norm_state == "booting" and prev_sid and prev_sid != sid) else prev.get("supersedes_session_id")
            started_at = (
                now_iso
                if (norm_state == "booting" or prev_sid != sid or not prev.get("started_at"))
                else str(prev["started_at"])
            )
            doc: Dict[str, Any] = {
                "schema_version": VOICE_STUDIO_SCHEMA_VERSION,
                "session_id": sid,
                "state": norm_state,
                "gpu_name": gpu_name if gpu_name is not None else prev.get("gpu_name"),
                "gpu_vram_gib": float(gpu_vram_gib) if gpu_vram_gib is not None else prev.get("gpu_vram_gib"),
                "gpu_tier": gpu_tier if gpu_tier is not None else prev.get("gpu_tier"),
                "active_engine": active_engine if active_engine is not None else prev.get("active_engine"),
                "active_job_id": active_job_id,
                "supersedes_session_id": supersedes,
                "details": dict(details) if isinstance(details, Mapping) else prev.get("details") or {},
                "started_at": started_at,
                "updated_at": now_iso,
            }
            return doc

        updated, gen = gcs.cas_update_json(
            VOICE_SESSION_ACTIVE_PATH,
            _heartbeat_mut,
        )
        return {"ok": True, "session": updated, "generation": gen}

    def boot_session(
        self,
        *,
        mode: str = "open_tab",
        idle_timeout_min: int = 30,
        session_soft_limit_sec: int = 28800,
        enable_lora_training: bool = False,
        voxcpm_optimize: bool = True,
        headless: bool = False,
        repo_dir: Optional[Path | str] = None,
        worker_fn: Optional[Callable[..., Any]] = None,
        drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Stages and launches `Voice_Studio_VoxCPM2_Qwen3TTS.ipynb` via isolated `films_colab` helpers."""
        from platodoom.films_colab import launch_voice_studio_on_colab

        return launch_voice_studio_on_colab(
            self._gcs(),
            mode=mode,
            idle_timeout_min=idle_timeout_min,
            session_soft_limit_sec=session_soft_limit_sec,
            enable_lora_training=enable_lora_training,
            voxcpm_optimize=voxcpm_optimize,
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
        """Writes an atomic remote shutdown signal to `voice_studio/session/control.json`."""
        gcs = self._gcs()
        gcs.require_bucket()

        target_sid = str(session_id or "").strip()
        if not target_sid:
            active_doc, _ = gcs.get_json(VOICE_SESSION_ACTIVE_PATH, default=None)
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
            VOICE_SESSION_CONTROL_PATH,
            control_payload,
            cache_control="no-cache, max-age=0",
        )

        autorun_stopped = False
        if stop_autorun:
            from platodoom.films_colab import (
                get_voice_studio_colab_autorun_status,
                stop_voice_studio_colab_autorun,
            )

            cur_ar = get_voice_studio_colab_autorun_status()
            if cur_ar.get("active"):
                stop_voice_studio_colab_autorun(wait_sec=0.0)
                autorun_stopped = True

        return {
            "ok": True,
            "session_id": target_sid,
            "action": "shutdown",
            "control_path": VOICE_SESSION_CONTROL_PATH,
            "requested_at": now_iso,
            "autorun_stopped": autorun_stopped,
        }

    def upload_raw_voice_audio(
        self,
        data: bytes,
        filename: str,
        *,
        purpose: str = "clone_ref",
    ) -> Dict[str, Any]:
        """
        Validates raw uploaded audio (`3.0–30.0s` for `clone_ref`/`lora_clip`, or up to `50 MiB`
        extended audio for `long_raw_for_slicing`) and writes to `voice_studio/uploads/<upload_id>/<file>`.
        """
        eff_purpose = str(purpose or "clone_ref").strip().lower()
        if eff_purpose not in VALID_UPLOAD_PURPOSES:
            raise FilmsValidationError(
                "INVALID_UPLOAD_PURPOSE",
                f"Unsupported upload purpose '{purpose}'. Expected one of {VALID_UPLOAD_PURPOSES}.",
                status_code=400,
            )

        if eff_purpose in ("clone_ref", "lora_clip"):
            info = inspect_voice_audio_payload(
                data,
                filename,
                max_bytes=MAX_VOICE_UPLOAD_BYTES,
                min_duration_sec=MIN_VOICE_REF_DURATION_SEC,
                max_duration_sec=MAX_VOICE_REF_DURATION_SEC,
                tolerance_sec=0.0,
            )
            # Re-verify unrounded WAV duration so boundary violations never slip through rounding
            if bytes(data[:4]) == b"RIFF" and bytes(data[8:12]) == b"WAVE":
                exact = measure_wav_duration_exact(bytes(data), filename=info["filename"])
                exact_dur = float(exact["duration_sec"])
                if exact_dur < MIN_VOICE_REF_DURATION_SEC or exact_dur > MAX_VOICE_REF_DURATION_SEC:
                    raise FilmsValidationError(
                        "INVALID_VOICE_DURATION",
                        (
                            f"Voice sample '{info['filename']}' is {exact_dur:.3f}s; "
                            f"Voice Studio requires {MIN_VOICE_REF_DURATION_SEC:.0f}–{MAX_VOICE_REF_DURATION_SEC:.0f}s."
                        ),
                        status_code=400,
                        details={
                            "duration_sec": exact_dur,
                            "min_sec": MIN_VOICE_REF_DURATION_SEC,
                            "max_sec": MAX_VOICE_REF_DURATION_SEC,
                        },
                    )
                info["duration_sec"] = round(exact_dur, 6)
        else:
            info = inspect_audio_payload(
                data,
                filename,
                max_bytes=MAX_AUDIO_UPLOAD_BYTES,
                allow_extended_formats=True,
            )

        gcs = self._gcs()
        bucket = gcs.require_bucket()
        upload_id = generate_voice_upload_id(self._now_fn())
        clean_name = sanitize_audio_filename(info["filename"])
        object_path = f"{VOICE_UPLOADS_PREFIX}{upload_id}/{clean_name}"

        custom_md = {
            "platodoom_purpose": eff_purpose,
            "platodoom_format": str(info.get("format") or "AUDIO"),
            "platodoom_sample_rate": str(info.get("sample_rate") or ""),
            "platodoom_channels": str(info.get("channels") or ""),
            "platodoom_duration_sec": str(info.get("duration_sec") or ""),
        }
        meta = gcs.put_bytes(
            object_path,
            bytes(data),
            content_type=str(info.get("mime_type") or "audio/wav"),
            custom_metadata=custom_md,
            conflict_policy="replace",
        )
        return {
            "ok": True,
            "upload_id": upload_id,
            "purpose": eff_purpose,
            "gcs_object_path": object_path,
            "gcs_uri": str(meta.get("gcs_uri") or f"gs://{bucket}/{object_path}"),
            "filename": clean_name,
            "format": info.get("format"),
            "mime_type": info.get("mime_type"),
            "size_bytes": int(info.get("size_bytes") or len(data)),
            "sample_rate": info.get("sample_rate"),
            "channels": info.get("channels"),
            "duration_sec": info.get("duration_sec"),
        }

    def create_job(self, payload: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Enforces all Voice Studio contracts fail-fast (zero RTTs on structurally invalid
        payloads), ALWAYS hydrates `refs/voices/<voice_id>/voice_meta.json` when `voice_id`
        is supplied (BUG-03 + EC-01/EC-02), verifies referenced GCS objects exist via
        `head_object()`, and commits topologically:
          1. `voice_studio/jobs/<job_id>/job.json` (`if_generation_match=0`) FIRST
          2. `voice_studio/inbox/<job_id>.json` (`if_generation_match=0`) SECOND
        """
        if not isinstance(payload, Mapping):
            raise FilmsValidationError("INVALID_PAYLOAD", "Job payload must be a JSON object.", status_code=400)

        # Structural fail-fast check BEFORE any GCS roundtrip (0 RTTs on invalid payloads)
        raw_jt = str(payload.get("job_type") or "").strip().lower()
        raw_eng = str(payload.get("engine") or "").strip().lower()
        raw_mode = str(payload.get("synthesis_mode") or payload.get("mode") or "").strip().lower()
        if (
            raw_jt in ("qwen3_sft", "qwen_sft", "sft_12hz")
            or raw_mode in ("qwen3_sft", "qwen_sft", "sft_12hz")
            or (raw_jt in ("voice_lora_train", "lora_train", "fine_tune", "sft") and raw_eng in ("qwen3_tts", "qwen3", "qwen"))
        ):
            raise FilmsValidationError(
                "QWEN_SFT_PROHIBITED",
                (
                    "Upstream Qwen3-TTS SFT (finetuning/sft_12hz.py) is broken upstream (triple-shift causal loss #371/#179, "
                    "missing text_projection #198, hardcoded flash_attention_2 #372) and is strictly prohibited. "
                    "Use VoxCPM2 LoRA ('voice_lora_train' / 'voxcpm2_lora_train') instead."
                ),
                status_code=400,
            )

        if raw_jt in _COMPOUND_JOB_ALIASES:
            resolved_jt, resolved_eng, resolved_mode = _COMPOUND_JOB_ALIASES[raw_jt]
        elif raw_jt in VALID_VOICE_JOB_TYPES:
            resolved_jt = raw_jt
            if resolved_jt == "voice_design":
                resolved_eng = raw_eng or "voxcpm2"
                resolved_mode = "voice_design"
            elif resolved_jt == "voice_synthesize":
                resolved_eng = raw_eng or "voxcpm2"
                if resolved_eng == "voxcpm2":
                    if raw_mode:
                        resolved_mode = raw_mode
                    else:
                        has_prompt = bool(payload.get("prompt_wav_path") or payload.get("prompt_text"))
                        resolved_mode = "ultimate_clone" if has_prompt else "controllable_clone"
                else:
                    resolved_mode = raw_mode or "voice_clone"
            elif resolved_jt == "voice_cleanup":
                resolved_eng = raw_eng or "audio_hygiene"
                resolved_mode = "audio_cleanup"
            elif resolved_jt == "voice_transcribe":
                resolved_eng = raw_eng or "whisper_asr"
                resolved_mode = "transcribe"
            else:
                resolved_eng = raw_eng or "voxcpm2"
                resolved_mode = "lora_train"
        else:
            raise FilmsValidationError(
                "INVALID_JOB_TYPE",
                f"Unsupported job_type '{payload.get('job_type')}'. Expected one of {VALID_VOICE_JOB_TYPES} or supported compound aliases.",
                status_code=400,
            )

        effective_payload: Dict[str, Any] = dict(payload)
        nested_in = effective_payload.get("params") if isinstance(effective_payload.get("params"), Mapping) else {}
        raw_vid = effective_payload.get("voice_id")
        hydrated_meta: Optional[Dict[str, Any]] = None
        if raw_vid is not None and str(raw_vid).strip():
            vid = validate_voice_id(str(raw_vid))
            gcs = self._gcs()
            gcs.require_bucket()
            vpaths = build_structured_voice_paths(vid)
            # BUG-03: ALWAYS hydrate voice_meta.json whenever voice_id is supplied (even if prompt_text/ref_text was passed!)
            meta_doc, _ = gcs.get_json(vpaths["voice_meta"], default=None)
            has_prompt_in = bool(
                effective_payload.get("prompt_text")
                or effective_payload.get("ref_text")
                or nested_in.get("prompt_text")
                or nested_in.get("ref_text")
            )
            has_dur_ref = (
                effective_payload.get("reference_duration_sec") is not None
                or nested_in.get("reference_duration_sec") is not None
            )
            has_dur_prompt = (
                effective_payload.get("prompt_duration_sec") is not None
                or nested_in.get("prompt_duration_sec") is not None
            )
            eff_xvec = (
                effective_payload.get("x_vector_only_mode")
                if "x_vector_only_mode" in effective_payload
                else nested_in.get("x_vector_only_mode")
            )
            eff_use_lora = (
                effective_payload.get("use_lora")
                if "use_lora" in effective_payload
                else nested_in.get("use_lora")
            )
            has_lora_pfx = bool(effective_payload.get("lora_gcs_prefix") or nested_in.get("lora_gcs_prefix"))
            has_src_gcs = bool(effective_payload.get("source_gcs_path") or nested_in.get("source_gcs_path"))

            if isinstance(meta_doc, dict):
                hydrated_meta = meta_doc
                if meta_doc.get("duration_sec") is not None:
                    if not has_dur_ref:
                        effective_payload["reference_duration_sec"] = meta_doc["duration_sec"]
                    if not has_dur_prompt:
                        effective_payload["prompt_duration_sec"] = meta_doc["duration_sec"]

                # Hydrate reference transcript ONLY for transcript-accepting modes when caller omitted it
                accepts_ref_transcript = (
                    (resolved_jt == "voice_synthesize" and resolved_eng == "voxcpm2" and resolved_mode == "ultimate_clone")
                    or (
                        resolved_jt == "voice_synthesize"
                        and resolved_eng == "qwen3_tts"
                        and eff_xvec is not True
                    )
                )
                if accepts_ref_transcript and not has_prompt_in:
                    meta_ref_text = str(meta_doc.get("ref_text") or "").strip()
                    if meta_ref_text:
                        if resolved_eng == "voxcpm2":
                            effective_payload["prompt_text"] = meta_ref_text
                        else:
                            effective_payload["ref_text"] = meta_ref_text

                # Hydrate LoRA prefix strictly when caller requested use_lora=True
                if eff_use_lora is True and not has_lora_pfx:
                    lora_pfx = str(meta_doc.get("lora_gcs_prefix") or "").strip()
                    if meta_doc.get("has_lora") is True and lora_pfx:
                        effective_payload["lora_gcs_prefix"] = lora_pfx
                    else:
                        raise FilmsValidationError(
                            "LORA_NOT_AVAILABLE",
                            f"Voice '{vid}' does not have a trained LoRA adapter in voice_meta.json.",
                            status_code=400,
                            details={"voice_id": vid},
                        )

                if resolved_jt == "voice_transcribe" and not has_src_gcs:
                    effective_payload["source_gcs_path"] = vpaths["master_ref"]
            elif eff_use_lora is True and not has_lora_pfx:
                raise FilmsValidationError(
                    "LORA_NOT_AVAILABLE",
                    f"Voice '{vid}' metadata was not found; cannot enable LoRA.",
                    status_code=400,
                    details={"voice_id": vid},
                )

        validated = validate_voice_studio_job_request(effective_payload)

        gcs = self._gcs()
        gcs.require_bucket()

        # Verify every referenced GCS object exists via head_object()
        refs_to_verify: List[str] = []
        params = validated["params"]
        for key in ("reference_wav_path", "prompt_wav_path", "ref_audio_gcs_path", "voice_clone_prompt_gcs_path", "source_gcs_path"):
            p = params.get(key)
            if isinstance(p, str) and p.strip():
                vp = validate_voice_media_proxy_path(p)
                if vp not in refs_to_verify:
                    refs_to_verify.append(vp)

        if validated["job_type"] == "voice_lora_train":
            ds = params.get("dataset") or {}
            for row in list(ds.get("train_rows") or []) + list(ds.get("val_rows") or []):
                for a_key in ("audio", "ref_audio"):
                    ap = str(row.get(a_key) or "").strip()
                    if ap.startswith(ALLOWED_VOICE_MEDIA_PROXY_PREFIXES):
                        vp = validate_voice_media_proxy_path(ap)
                        if vp not in refs_to_verify:
                            refs_to_verify.append(vp)

        head_meta_by_path: Dict[str, Dict[str, Any]] = {}
        for ref_path in refs_to_verify:
            h_meta = gcs.head_object(ref_path)
            if h_meta is None:
                raise FilmsValidationError(
                    "REFERENCE_NOT_FOUND",
                    f"Referenced GCS object '{ref_path}' does not exist.",
                    status_code=400,
                    details={"gcs_object_path": ref_path},
                )
            head_meta_by_path[ref_path] = h_meta

        # Defense-in-depth transcript sanity guard for flat `refs/voices/<file>` references (no structured voice_id)
        if validated["job_type"] == "voice_synthesize" and params.get("reference_duration_sec") is None:
            flat_ref_key = (
                params.get("reference_wav_path")
                if validated["engine"] == "voxcpm2"
                else params.get("ref_audio_gcs_path")
            )
            if isinstance(flat_ref_key, str) and flat_ref_key in head_meta_by_path:
                md = head_meta_by_path[flat_ref_key].get("metadata")
                if isinstance(md, Mapping) and md.get("duration_sec") not in (None, ""):
                    try:
                        flat_dur = float(md["duration_sec"])
                    except (TypeError, ValueError):
                        flat_dur = 0.0
                    if math.isfinite(flat_dur) and flat_dur >= TRANSCRIPT_SANITY_MIN_DURATION_SEC:
                        if validated["engine"] == "voxcpm2" and validated["synthesis_mode"] == "ultimate_clone":
                            validate_transcript_duration_sanity(str(params.get("prompt_text") or ""), flat_dur)
                        elif validated["engine"] == "qwen3_tts" and not params.get("x_vector_only_mode") and params.get("ref_text"):
                            validate_transcript_duration_sanity(str(params.get("ref_text") or ""), flat_dur)

        now_epoch = float(self._now_fn())
        job_id = generate_voice_job_id(now_epoch)
        now_iso = _utc_now_iso(now_epoch)
        job_object_path = f"{VOICE_JOBS_PREFIX}{job_id}/job.json"
        inbox_object_path = f"{VOICE_INBOX_PREFIX}{job_id}.json"

        job_doc: Dict[str, Any] = {
            "schema_version": VOICE_STUDIO_SCHEMA_VERSION,
            "job_id": job_id,
            "status": "queued",
            "cancel_requested": False,
            "job_type": validated["job_type"],
            "engine": validated["engine"],
            "synthesis_mode": validated["synthesis_mode"],
            "voice_id": validated["voice_id"],
            "target_clip_duration_sec": validated["target_clip_duration_sec"],
            "target_num_frames": validated["target_num_frames"],
            "params": params,
            "warnings": validated["warnings"],
            "claimed_by_session_id": None,
            "progress": {
                "step_current": 0,
                "step_total": 1,
                "elapsed_sec": 0.0,
                "message": f"Queued ({validated['job_type']} / {validated['engine']}) — waiting for live Colab Voice Studio worker.",
            },
            "outputs": [],
            "timings": {},
            "error": None,
            "created_at": now_iso,
            "started_at": None,
            "updated_at": now_iso,
            "finished_at": None,
        }
        if hydrated_meta is not None:
            job_doc["voice_meta_snapshot"] = {
                "voice_id": hydrated_meta.get("voice_id"),
                "display_name": hydrated_meta.get("display_name"),
                "origin": hydrated_meta.get("origin"),
                "duration_sec": hydrated_meta.get("duration_sec"),
                "default_character_ref": hydrated_meta.get("default_character_ref"),
                "has_lora": bool(hydrated_meta.get("has_lora", False)),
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
                "job_type": validated["job_type"],
                "engine": validated["engine"],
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

    def claim_next_job(self, session_id: str) -> Dict[str, Any]:
        """
        Lists `voice_studio/inbox/` in ascending FIFO order, fences against superseded
        sessions in `voice_studio/session/active.json`, and atomically transitions the
        earliest `queued` job to `running` via OCC CAS.
        """
        sid = str(session_id or "").strip()
        if not sid:
            raise FilmsValidationError("MISSING_SESSION_ID", "session_id cannot be empty.", status_code=400)

        gcs = self._gcs()
        gcs.require_bucket()
        now_epoch = float(self._now_fn())
        now_iso = _utc_now_iso(now_epoch)

        active_doc, _ = gcs.get_json(VOICE_SESSION_ACTIVE_PATH, default=None)
        if isinstance(active_doc, dict) and active_doc:
            active_sid = str(active_doc.get("session_id") or "").strip()
            active_state = str(active_doc.get("state") or "offline").strip().lower()
            updated_ep = _parse_utc_iso_epoch(active_doc.get("updated_at")) or _parse_utc_iso_epoch(active_doc.get("started_at"))
            if (
                active_sid
                and active_sid != sid
                and active_state in LIVE_VOICE_SESSION_STATES
                and updated_ep is not None
                and (now_epoch - updated_ep) <= SESSION_STALE_AFTER_SEC
            ):
                raise FilmsError(
                    "SESSION_SUPERSEDED",
                    f"Session '{sid}' cannot claim jobs because active session '{active_sid}' owns Voice Studio.",
                    status_code=409,
                    details={"session_id": sid, "active_session_id": active_sid},
                )

        listed = gcs.list_objects(VOICE_INBOX_PREFIX, max_results=1000)
        inbox_paths = sorted(
            str(it.get("object_path") or it.get("name") or "")
            for it in (listed.get("items") or [])
            if str(it.get("object_path") or it.get("name") or "").startswith(VOICE_INBOX_PREFIX)
            and str(it.get("object_path") or it.get("name") or "").endswith(".json")
        )

        class _SkipJob(Exception):
            def __init__(self, cleanup_inbox: bool = False) -> None:
                super().__init__()
                self.cleanup_inbox = cleanup_inbox

        for inbox_path in inbox_paths:
            jid = inbox_path[len(VOICE_INBOX_PREFIX) : -len(".json")]
            if not _SAFE_JOB_ID_RE.fullmatch(jid):
                continue
            job_path = f"{VOICE_JOBS_PREFIX}{jid}/job.json"

            def _claim_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
                if not isinstance(curr, dict):
                    raise _SkipJob(cleanup_inbox=True)
                status = str(curr.get("status") or "")
                if status in TERMINAL_VOICE_JOB_STATUSES:
                    raise _SkipJob(cleanup_inbox=True)
                if status != "queued":
                    raise _SkipJob(cleanup_inbox=False)
                if curr.get("cancel_requested"):
                    curr["status"] = "cancelled"
                    curr["finished_at"] = now_iso
                    curr["updated_at"] = now_iso
                    return curr
                curr["status"] = "running"
                curr["claimed_by_session_id"] = sid
                curr["started_at"] = now_iso
                curr["updated_at"] = now_iso
                return curr

            try:
                claimed_doc, _gen = gcs.cas_update_json(
                    job_path,
                    _claim_mut,
                )
            except _SkipJob as skip:
                if skip.cleanup_inbox:
                    gcs.delete_object(inbox_path, ignore_missing=True)
                continue

            if claimed_doc.get("status") == "cancelled":
                gcs.delete_object(inbox_path, ignore_missing=True)
                continue

            return {"ok": True, "claimed": True, "job": claimed_doc}

        return {"ok": True, "claimed": False, "job": None}

    def get_job(self, job_id: str) -> Dict[str, Any]:
        jid = validate_voice_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()
        doc, _ = gcs.get_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json", default=None)
        if not isinstance(doc, dict):
            raise FilmsError("JOB_NOT_FOUND", f"Voice Studio job '{jid}' was not found.", status_code=404)
        return {"ok": True, "job": doc}

    def list_jobs(self, *, limit: int = 50) -> Dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int):
            eff_limit = 50
        else:
            eff_limit = max(1, min(200, int(limit)))

        gcs = self._gcs()
        gcs.require_bucket()
        listed = gcs.list_objects(VOICE_JOBS_PREFIX, delimiter="/", max_results=1000)

        job_ids: List[str] = []
        seen: set[str] = set()
        for raw_pfx in listed.get("prefixes") or []:
            pfx = str(raw_pfx or "")
            if pfx.startswith(VOICE_JOBS_PREFIX):
                jid = pfx[len(VOICE_JOBS_PREFIX) :].strip("/")
                if jid and "/" not in jid and _SAFE_JOB_ID_RE.fullmatch(jid) and jid not in seen:
                    seen.add(jid)
                    job_ids.append(jid)

        selected_ids = sorted(job_ids, reverse=True)[:eff_limit]
        jobs: List[Dict[str, Any]] = []

        if selected_ids:
            def _fetch_one(jid: str) -> Optional[Dict[str, Any]]:
                doc, _ = gcs.get_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json", default=None)
                return doc if isinstance(doc, dict) else None

            workers = max(1, min(8, len(selected_ids)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for doc in pool.map(_fetch_one, selected_ids):
                    if doc is not None:
                        jobs.append(doc)

        jobs.sort(key=lambda d: (str(d.get("created_at") or ""), str(d.get("job_id") or "")), reverse=True)
        return {"ok": True, "jobs": jobs, "count": len(jobs), "limit": eff_limit}

    def list_dialogue_takes(
        self,
        *,
        voice_id: Optional[str] = None,
        character_ref: Optional[str] = None,
        q: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        FS-043 §3.2 Persistent Voice Studio Dialogue Takes Library query.
        Bounded single `list_voices()` join + `list_jobs()` scan (zero `head_object()` fan-out),
        returning standardized take records strictly from completed `voice_synthesize` jobs.
        """
        if isinstance(limit, bool) or not isinstance(limit, int):
            eff_limit = 50
        else:
            eff_limit = max(1, min(200, int(limit)))

        filter_vid: Optional[str] = None
        if voice_id is not None and str(voice_id).strip():
            filter_vid = validate_voice_id(str(voice_id))

        filter_char_ref: Optional[str] = None
        if character_ref is not None and str(character_ref).strip():
            cand_ref = str(character_ref).strip()
            if not _SAFE_PEOPLE_REF_RE.fullmatch(cand_ref) or ".." in cand_ref.split("/"):
                raise FilmsValidationError(
                    "INVALID_CHARACTER_REF",
                    f"character_ref must match 'refs/people/<filename>' (got '{character_ref}').",
                    status_code=400,
                )
            filter_char_ref = cand_ref

        query_lower = str(q or "").strip().lower()

        voices_res = self.list_voices()
        voice_by_id: Dict[str, Mapping[str, Any]] = {}
        for v in voices_res.get("voices") or []:
            if isinstance(v, Mapping) and v.get("structured") and str(v.get("voice_id") or "").strip():
                voice_by_id[str(v["voice_id"]).strip()] = v

        job_scan_limit = min(200, max(eff_limit * 3, 100))
        jobs_res = self.list_jobs(limit=job_scan_limit)

        matched_takes: List[Dict[str, Any]] = []
        for job in jobs_res.get("jobs") or []:
            if not isinstance(job, Mapping):
                continue
            if str(job.get("status") or "") != "completed":
                continue
            if str(job.get("job_type") or "") != "voice_synthesize":
                continue

            jid = str(job.get("job_id") or "").strip()
            if not jid:
                continue
            expected_prefix = f"{VOICE_JOBS_PREFIX}{jid}/outputs/"
            j_vid = str(job.get("voice_id") or "").strip() or None
            j_params = job.get("params") if isinstance(job.get("params"), Mapping) else {}
            j_snap = job.get("voice_meta_snapshot") if isinstance(job.get("voice_meta_snapshot"), Mapping) else {}
            v_info = voice_by_id.get(j_vid) if j_vid else None

            v_display = (
                str(v_info.get("display_name") or "").strip()
                if isinstance(v_info, Mapping) and str(v_info.get("display_name") or "").strip()
                else (
                    str(j_snap.get("display_name") or "").strip()
                    if str(j_snap.get("display_name") or "").strip()
                    else j_vid
                )
            )
            v_char_ref = (
                (str(v_info.get("default_character_ref") or "").strip() or None)
                if isinstance(v_info, Mapping)
                else (str(j_snap.get("default_character_ref") or "").strip() or None)
            )

            default_text_raw = j_params.get("text")
            if isinstance(default_text_raw, list):
                default_text = " ".join(str(x).strip() for x in default_text_raw if str(x).strip())
            else:
                default_text = str(default_text_raw or "").strip()

            j_created = str(job.get("created_at") or job.get("finished_at") or "").strip()
            j_engine = str(job.get("engine") or "").strip()
            j_mode = str(job.get("synthesis_mode") or "").strip()

            outputs = job.get("outputs") if isinstance(job.get("outputs"), list) else []
            for pos, out in enumerate(outputs):
                if not isinstance(out, Mapping):
                    continue
                obj_path = str(out.get("gcs_object_path") or "").strip()
                if not obj_path.startswith(expected_prefix) or not obj_path.lower().endswith(".wav"):
                    continue
                raw_idx = out.get("index", pos)
                take_idx = int(raw_idx) if (isinstance(raw_idx, int) and not isinstance(raw_idx, bool) and raw_idx >= 0) else pos
                take_id = f"{jid}:take_{take_idx:02d}"

                spoken_text = str(out.get("ref_text") or default_text or "").strip()
                lang = str(out.get("language") or j_params.get("language") or "Auto").strip() or "Auto"
                audio_metrics = out.get("audio_metrics") if isinstance(out.get("audio_metrics"), Mapping) else {}
                measured_lufs = (
                    out.get("measured_lufs")
                    if out.get("measured_lufs") is not None
                    else audio_metrics.get("measured_lufs")
                )
                measured_tp = (
                    out.get("measured_true_peak_dbfs")
                    if out.get("measured_true_peak_dbfs") is not None
                    else audio_metrics.get("measured_true_peak_dbfs")
                )
                clip_fit = out.get("clip_fit") if isinstance(out.get("clip_fit"), Mapping) else None

                rec: Dict[str, Any] = {
                    "take_id": take_id,
                    "job_id": jid,
                    "take_index": take_idx,
                    "gcs_object_path": obj_path,
                    "preview_url": build_voice_studio_media_url(obj_path, download=False),
                    "download_url": build_voice_studio_media_url(obj_path, download=True),
                    "voice_id": j_vid,
                    "voice_display_name": v_display,
                    "default_character_ref": v_char_ref,
                    "engine": j_engine,
                    "synthesis_mode": j_mode,
                    "spoken_text": spoken_text,
                    "language": lang,
                    "duration_sec": float(out["duration_sec"]) if out.get("duration_sec") is not None else None,
                    "sample_rate": int(out["sample_rate"]) if out.get("sample_rate") is not None else None,
                    "measured_lufs": float(measured_lufs) if measured_lufs is not None else None,
                    "measured_true_peak_dbfs": float(measured_tp) if measured_tp is not None else None,
                    "clip_fit": dict(clip_fit) if clip_fit is not None else None,
                    "created_at": j_created,
                }

                if filter_vid is not None and rec["voice_id"] != filter_vid:
                    continue
                if filter_char_ref is not None and rec["default_character_ref"] != filter_char_ref:
                    continue
                if query_lower:
                    haystack = " ".join(
                        str(rec.get(k) or "")
                        for k in ("spoken_text", "voice_display_name", "voice_id", "take_id")
                    ).lower()
                    if query_lower not in haystack:
                        continue

                matched_takes.append(rec)

        # Deterministic ordering: created_at DESC, job_id DESC, take_index ASC
        matched_takes.sort(key=lambda r: int(r["take_index"]))
        matched_takes.sort(
            key=lambda r: (str(r.get("created_at") or ""), str(r.get("job_id") or "")),
            reverse=True,
        )
        sliced = matched_takes[:eff_limit]
        return {
            "ok": True,
            "takes": sliced,
            "count": len(sliced),
            "total_matched": len(matched_takes),
            "limit": eff_limit,
        }

    def _clear_previous_character_owners(self, owner_voice_id: str, character_ref: str) -> List[str]:
        """
        Atomically clears `default_character_ref` via OCC CAS on every OTHER structured voice
        still claiming `character_ref`. Re-verifies ownership inside the CAS mutator so
        concurrent reassignments to a different character are never clobbered.
        """
        clean_ref = str(character_ref or "").strip()
        if not clean_ref:
            return []

        gcs = self._gcs()
        voices = self.list_voices().get("voices") or []
        cleared: List[str] = []

        class _NoopClear(Exception):
            pass

        for item in voices:
            if not isinstance(item, Mapping) or not item.get("structured"):
                continue
            other_vid = str(item.get("voice_id") or "").strip()
            if not other_vid or other_vid == owner_voice_id:
                continue
            if str(item.get("default_character_ref") or "").strip() != clean_ref:
                continue

            other_paths = build_structured_voice_paths(other_vid)
            now_iso = _utc_now_iso(self._now_fn())

            def _clear_mut(curr: Optional[Dict[str, Any]], _vid: str = other_vid, _now: str = now_iso) -> Dict[str, Any]:
                if not isinstance(curr, dict):
                    raise _NoopClear()
                if str(curr.get("default_character_ref") or "").strip() != clean_ref:
                    raise _NoopClear()
                updated = dict(curr)
                updated["default_character_ref"] = None
                updated["voice_id"] = _vid
                updated["updated_at"] = _now
                return validate_voice_meta(updated, require_timestamps=True)

            try:
                gcs.cas_update_json(other_paths["voice_meta"], _clear_mut)
                cleared.append(other_vid)
            except _NoopClear:
                continue

        return cleared

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """
        OCC CAS cancellation:
          - `queued`: transitions immediately to `cancelled` + deletes `inbox/<job_id>.json`.
          - `running`: sets `cancel_requested=True` for cooperative abort between chunks/steps.
          - `cancelled`: idempotent no-op.
          - `completed`/`failed`: raises HTTP `409` (`JOB_ALREADY_TERMINAL`).
        """
        jid = validate_voice_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()

        job_path = f"{VOICE_JOBS_PREFIX}{jid}/job.json"
        inbox_path = f"{VOICE_INBOX_PREFIX}{jid}.json"
        outcome = {"immediate": False}

        def _cancel_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            if not isinstance(curr, dict):
                raise FilmsError("JOB_NOT_FOUND", f"Voice Studio job '{jid}' was not found.", status_code=404)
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
        Reverse-topologically deletes `voice_studio/inbox/<job_id>.json`, then all outputs
        strictly under `voice_studio/jobs/<job_id>/`, then `job.json` LAST.
        Never touches `refs/voices/` or `voice_studio/uploads/`.
        """
        jid = validate_voice_job_id(job_id)
        gcs = self._gcs()
        gcs.require_bucket()

        job_prefix = f"{VOICE_JOBS_PREFIX}{jid}/"
        job_json_path = f"{job_prefix}job.json"
        inbox_path = f"{VOICE_INBOX_PREFIX}{jid}.json"

        if gcs.head_object(job_json_path) is None:
            raise FilmsError("JOB_NOT_FOUND", f"Voice Studio job '{jid}' was not found.", status_code=404)

        deleted_objects: List[str] = []
        if gcs.delete_object(inbox_path, ignore_missing=True):
            deleted_objects.append(inbox_path)

        listed = gcs.list_objects(job_prefix, max_results=1000)
        obj_paths = [
            str(it.get("object_path") or it.get("name") or "")
            for it in (listed.get("items") or [])
        ]
        scoped_paths = [p for p in obj_paths if p.startswith(job_prefix)]
        non_manifest = sorted(p for p in scoped_paths if p != job_json_path)
        ordered_delete = non_manifest + [job_json_path]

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

    def lock_voice_from_job(
        self,
        job_id: str,
        *,
        voice_id: str,
        display_name: str,
        output_index: int = 0,
        ref_text: Optional[str] = None,
        language: Optional[str] = None,
        default_character_ref: Optional[str] = None,
        pitch_shift_semitones: Optional[float] = None,
        rvc_model_gcs_path: Optional[str] = None,
        raw_upload_gcs_path: Optional[str] = None,
        overwrite: bool = False,
        trim_start_sec: Optional[float] = None,
        trim_end_sec: Optional[float] = None,
        clear_previous_owner: bool = False,
        ffmpeg_bin: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Promotes a winning take from a completed Voice Studio job into canonical
        `refs/voices/<voice_id>/master_ref.wav` (+ optional `raw_upload.<ext>`,
        `qwen_prompt_<size>.pt`, `lora/*`), committing `voice_meta.json` LAST:
          - Untrimmed (`trim_start_sec is None and trim_end_sec is None`): zero-download
            server-side GCS `rewriteTo` copy.
          - Trimmed (`trim_start_sec` or `trim_end_sec` provided): validates `[3.0, 30.0]s`
            excerpt fail-fast, trims via local `ffmpeg` (with 10 ms edge fades), skips
            stale `.pt` copy, and uploads trimmed `master_ref.wav`.
          - Optional `clear_previous_owner=True`: atomically clears prior owner(s) of
            `default_character_ref` after committing the new owner.
        """
        jid = validate_voice_job_id(job_id)
        vpaths = build_structured_voice_paths(voice_id)
        vid = vpaths["voice_id"]

        if isinstance(output_index, bool) or not isinstance(output_index, int) or output_index < 0:
            raise FilmsValidationError(
                "INVALID_OUTPUT_INDEX",
                f"output_index must be a non-negative integer (got {output_index!r}).",
                status_code=400,
            )
        if not isinstance(clear_previous_owner, bool):
            raise FilmsValidationError("INVALID_VOICE_META", "clear_previous_owner must be a boolean.", status_code=400)

        gcs = self._gcs()
        bucket = gcs.require_bucket()
        job_doc, _ = gcs.get_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json", default=None)
        if not isinstance(job_doc, dict):
            raise FilmsError("JOB_NOT_FOUND", f"Voice Studio job '{jid}' was not found.", status_code=404)

        outputs = job_doc.get("outputs") if isinstance(job_doc.get("outputs"), list) else []
        target_out: Optional[Mapping[str, Any]] = None
        for out_item in outputs:
            if isinstance(out_item, Mapping) and out_item.get("index") == output_index:
                target_out = out_item
                break
        if target_out is None and 0 <= output_index < len(outputs) and isinstance(outputs[output_index], Mapping):
            target_out = outputs[output_index]
        if target_out is None:
            raise FilmsError("OUTPUT_NOT_FOUND", f"Output index {output_index} was not found on job '{jid}'.", status_code=404)

        src_path = validate_voice_media_proxy_path(str(target_out.get("gcs_object_path") or ""))
        expected_out_prefix = f"{VOICE_JOBS_PREFIX}{jid}/outputs/"
        if not src_path.startswith(expected_out_prefix):
            raise FilmsError(
                "INVALID_OUTPUT_PATH",
                f"Output object '{src_path}' does not reside under '{expected_out_prefix}'.",
                status_code=400,
            )

        if not overwrite:
            if gcs.head_object(vpaths["master_ref"]) is not None or gcs.head_object(vpaths["voice_meta"]) is not None:
                raise FilmsError(
                    "VOICE_ALREADY_EXISTS",
                    f"Structured voice '{vid}' already exists in refs/voices/{vid}/. Pass overwrite=True to replace.",
                    status_code=409,
                )

        j_params = job_doc.get("params") if isinstance(job_doc.get("params"), Mapping) else {}
        j_type = str(job_doc.get("job_type") or "")
        j_engine = str(job_doc.get("engine") or "")

        if j_type == "voice_design" and j_engine == "voxcpm2":
            origin = "designed_voxcpm2"
        elif j_type == "voice_design" and j_engine == "qwen3_tts":
            origin = "designed_qwen3"
        elif j_type == "voice_lora_train":
            origin = "lora_trained"
        else:
            origin = "cloned_recording"

        eff_ref_text = str(
            ref_text
            if ref_text is not None
            else (
                target_out.get("ref_text")
                or target_out.get("detected_transcript")
                or j_params.get("text")
                or ""
            )
        ).strip()
        eff_language = (
            str(
                language
                if language is not None
                else (
                    target_out.get("language")
                    or target_out.get("detected_language")
                    or j_params.get("language")
                    or "English"
                )
            ).strip()
            or "English"
        )
        eff_design_instruct = str(j_params.get("instruct") or j_params.get("control") or "").strip() if j_type == "voice_design" else ""
        eff_sr = int(target_out.get("sample_rate") or j_params.get("output_sample_rate") or (QWEN_OUTPUT_SAMPLE_RATE if j_engine == "qwen3_tts" else VOXCPM2_OUTPUT_SAMPLE_RATE))
        eff_dur = target_out.get("duration_sec")
        if eff_dur is None:
            src_head = gcs.head_object(src_path)
            if src_head and isinstance(src_head.get("metadata"), Mapping) and src_head["metadata"].get("duration_sec"):
                eff_dur = float(src_head["metadata"]["duration_sec"])

        is_trimmed = (trim_start_sec is not None) or (trim_end_sec is not None)
        trim_result: Optional[Dict[str, Any]] = None
        lock_warnings: List[str] = []

        if is_trimmed:
            raw_src_bytes, _ = gcs.get_bytes(src_path, max_bytes=MAX_UPLOAD_FILE_BYTES)
            trim_result = trim_wav_bytes_excerpt(
                raw_src_bytes,
                trim_start_sec=trim_start_sec,
                trim_end_sec=trim_end_sec,
                target_sample_rate=eff_sr if eff_sr in VALID_MASTER_REF_SAMPLE_RATES else None,
                ffmpeg_bin=ffmpeg_bin,
            )
            eff_dur = float(trim_result["duration_sec"])
            eff_sr = int(trim_result["sample_rate"])
            if ref_text is None and eff_ref_text:
                lock_warnings.append(
                    "Voice audio was trimmed to an excerpt while ref_text was inherited from the untrimmed source; "
                    "verify or run Auto-Transcribe on this locked voice before using transcript-aligned cloning."
                )
        elif eff_dur is None:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"Output '{src_path}' is missing measured 'duration_sec' required to lock voice '{vid}'.",
                status_code=400,
            )

        qwen_prompt_src = None if is_trimmed else (str(target_out.get("qwen_prompt_gcs_path") or "").strip() or None)
        qwen_prompt_size = None if is_trimmed else (str(target_out.get("qwen_prompt_model_size") or "").strip().lower() or None)
        if qwen_prompt_src and not qwen_prompt_size:
            qwen_prompt_size = "0b6" if qwen_prompt_src.lower().endswith("0b6.pt") else "1b7"

        lora_weights_src = str(target_out.get("lora_weights_gcs_path") or "").strip() or None
        lora_config_src = str(target_out.get("lora_config_gcs_path") or "").strip() or None
        has_lora = bool(lora_weights_src and lora_config_src)

        now_iso = _utc_now_iso(self._now_fn())
        validated_meta = validate_voice_meta(
            {
                "voice_id": vid,
                "display_name": display_name,
                "origin": origin,
                "language": eff_language,
                "ref_text": eff_ref_text,
                "design_instruct": eff_design_instruct,
                "duration_sec": float(eff_dur),
                "sample_rate": eff_sr,
                "has_lora": has_lora,
                "lora_gcs_prefix": vpaths["lora_prefix"] if has_lora else None,
                "qwen_prompt_model_size": qwen_prompt_size,
                "default_character_ref": default_character_ref,
                "cleanup_applied": bool(j_type == "voice_cleanup" or target_out.get("cleanup_applied", False)),
                "pitch_shift_semitones": pitch_shift_semitones,
                "rvc_model_gcs_path": rvc_model_gcs_path,
                "created_at": now_iso,
                "updated_at": now_iso,
            },
            require_timestamps=True,
        )

        # Validate optional sidecar paths BEFORE mutating GCS
        eff_raw_src: Optional[str] = None
        if raw_upload_gcs_path is not None and str(raw_upload_gcs_path).strip():
            eff_raw_src = validate_voice_media_proxy_path(str(raw_upload_gcs_path))
            if gcs.head_object(eff_raw_src) is None:
                raise FilmsValidationError("REFERENCE_NOT_FOUND", f"raw_upload_gcs_path '{eff_raw_src}' not found.", status_code=400)

        copy_policy = "replace" if overwrite else "ask"
        if is_trimmed and trim_result is not None:
            copied_master = gcs.put_bytes(
                vpaths["master_ref"],
                trim_result["wav_bytes"],
                content_type="audio/wav",
                custom_metadata={
                    "category": "voices",
                    "format": "WAV",
                    "display_name": validated_meta["display_name"],
                    "origin": validated_meta["origin"],
                    "language": validated_meta["language"],
                    "sample_rate": str(eff_sr),
                    "channels": str(trim_result["channels"]),
                    "duration_sec": str(round(float(eff_dur), 6)),
                },
                conflict_policy="replace",
            )
        else:
            try:
                copied_master = gcs.copy_or_move_object(
                    src_path,
                    vpaths["master_ref"],
                    delete_source=False,
                    conflict_policy=copy_policy,
                )
            except GCSStorageError as exc:
                if not overwrite and exc.status_code in (409, 412):
                    raise FilmsError(
                        "VOICE_ALREADY_EXISTS",
                        f"Structured voice '{vid}' already exists in refs/voices/{vid}/. Pass overwrite=True to replace.",
                        status_code=409,
                    ) from exc
                raise

        copied_sidecars: Dict[str, str] = {}
        if eff_raw_src:
            raw_ext = Path(eff_raw_src).suffix.lower() or ".wav"
            raw_dst = f"{vpaths['folder_prefix']}raw_upload{raw_ext}"
            gcs.copy_or_move_object(eff_raw_src, raw_dst, delete_source=False, conflict_policy="replace")
            copied_sidecars["raw_upload"] = raw_dst

        if qwen_prompt_src and qwen_prompt_size in VALID_QWEN_PROMPT_MODEL_SIZES:
            qp_valid = validate_voice_media_proxy_path(qwen_prompt_src)
            qp_dst = vpaths["qwen_prompt_1b7"] if qwen_prompt_size == "1b7" else vpaths["qwen_prompt_0b6"]
            gcs.copy_or_move_object(qp_valid, qp_dst, delete_source=False, conflict_policy="replace")
            copied_sidecars["qwen_prompt"] = qp_dst

        if has_lora and lora_weights_src and lora_config_src:
            lw_valid = validate_voice_media_proxy_path(lora_weights_src)
            lc_valid = validate_voice_media_proxy_path(lora_config_src)
            gcs.copy_or_move_object(lw_valid, vpaths["lora_weights"], delete_source=False, conflict_policy="replace")
            gcs.copy_or_move_object(lc_valid, vpaths["lora_config"], delete_source=False, conflict_policy="replace")
            copied_sidecars["lora_weights"] = vpaths["lora_weights"]
            copied_sidecars["lora_config"] = vpaths["lora_config"]

        # Commit voice_meta.json LAST so readers never see metadata before master_ref.wav exists
        gcs.put_json(
            vpaths["voice_meta"],
            validated_meta,
            cache_control="no-cache, max-age=0",
        )

        cleared_owners: List[str] = []
        if clear_previous_owner and validated_meta.get("default_character_ref"):
            cleared_owners = self._clear_previous_character_owners(vid, str(validated_meta["default_character_ref"]))

        resp: Dict[str, Any] = {
            "ok": True,
            "voice_id": vid,
            "job_id": jid,
            "output_index": output_index,
            "master_ref_object_path": vpaths["master_ref"],
            "master_ref_gcs_uri": str(copied_master.get("gcs_uri") or f"gs://{bucket}/{vpaths['master_ref']}"),
            "voice_meta_object_path": vpaths["voice_meta"],
            "sidecars": copied_sidecars,
            "voice_meta": validated_meta,
            "trimmed": is_trimmed,
            "warnings": lock_warnings,
            "cleared_previous_owner_voice_ids": cleared_owners,
        }
        if trim_result is not None:
            resp["trim_info"] = {
                "trim_start_sec": trim_result["trim_start_sec"],
                "trim_end_sec": trim_result["trim_end_sec"],
                "duration_sec": trim_result["duration_sec"],
                "backend": trim_result["backend"],
            }
        return resp

    def save_structured_voice(
        self,
        *,
        voice_id: str,
        display_name: str,
        master_wav_bytes: bytes,
        origin: str,
        language: str,
        ref_text: str,
        design_instruct: str = "",
        default_character_ref: Optional[str] = None,
        cleanup_applied: bool = False,
        pitch_shift_semitones: Optional[float] = None,
        rvc_model_gcs_path: Optional[str] = None,
        raw_upload_bytes: Optional[bytes] = None,
        raw_upload_filename: Optional[str] = None,
        overwrite: bool = False,
        clear_previous_owner: bool = False,
    ) -> Dict[str, Any]:
        """
        Directly validates and persists a canonical structured character voice into
        `refs/voices/<voice_id>/{master_ref.wav, [raw_upload.<ext>], voice_meta.json}`
        with `master_ref.wav` written FIRST and `voice_meta.json` LAST.
        """
        if not isinstance(clear_previous_owner, bool):
            raise FilmsValidationError("INVALID_VOICE_META", "clear_previous_owner must be a boolean.", status_code=400)
        vpaths = build_structured_voice_paths(voice_id)
        vid = vpaths["voice_id"]

        exact = measure_wav_duration_exact(bytes(master_wav_bytes), filename="master_ref.wav")
        sr = int(exact["sample_rate"])
        dur = float(exact["duration_sec"])
        now_iso = _utc_now_iso(self._now_fn())

        validated_meta = validate_voice_meta(
            {
                "voice_id": vid,
                "display_name": display_name,
                "origin": origin,
                "language": language,
                "ref_text": ref_text,
                "design_instruct": design_instruct,
                "duration_sec": dur,
                "sample_rate": sr,
                "has_lora": False,
                "lora_gcs_prefix": None,
                "qwen_prompt_model_size": None,
                "default_character_ref": default_character_ref,
                "cleanup_applied": cleanup_applied,
                "pitch_shift_semitones": pitch_shift_semitones,
                "rvc_model_gcs_path": rvc_model_gcs_path,
                "created_at": now_iso,
                "updated_at": now_iso,
            },
            require_timestamps=True,
        )

        gcs = self._gcs()
        bucket = gcs.require_bucket()
        if not overwrite:
            if gcs.head_object(vpaths["master_ref"]) is not None or gcs.head_object(vpaths["voice_meta"]) is not None:
                raise FilmsError(
                    "VOICE_ALREADY_EXISTS",
                    f"Structured voice '{vid}' already exists. Pass overwrite=True to replace.",
                    status_code=409,
                )

        # Write master_ref.wav FIRST (with covering metadata)
        master_put = gcs.put_bytes(
            vpaths["master_ref"],
            bytes(master_wav_bytes),
            content_type="audio/wav",
            custom_metadata={
                "category": "voices",
                "format": "WAV",
                "display_name": validated_meta["display_name"],
                "origin": validated_meta["origin"],
                "language": validated_meta["language"],
                "sample_rate": str(sr),
                "channels": str(exact.get("channels") or 1),
                "duration_sec": str(round(dur, 6)),
            },
            conflict_policy="replace",
        )

        raw_dst: Optional[str] = None
        if raw_upload_bytes is not None:
            raw_clean = sanitize_audio_filename(raw_upload_filename or "raw_upload.wav")
            raw_ext = Path(raw_clean).suffix.lower() or ".wav"
            raw_dst = f"{vpaths['folder_prefix']}raw_upload{raw_ext}"
            gcs.put_bytes(
                raw_dst,
                bytes(raw_upload_bytes),
                content_type="application/octet-stream",
                conflict_policy="replace",
            )

        # Commit voice_meta.json LAST
        gcs.put_json(
            vpaths["voice_meta"],
            validated_meta,
            cache_control="no-cache, max-age=0",
        )

        cleared_owners: List[str] = []
        if clear_previous_owner and validated_meta.get("default_character_ref"):
            cleared_owners = self._clear_previous_character_owners(vid, str(validated_meta["default_character_ref"]))

        return {
            "ok": True,
            "voice_id": vid,
            "master_ref_object_path": vpaths["master_ref"],
            "master_ref_gcs_uri": str(master_put.get("gcs_uri") or f"gs://{bucket}/{vpaths['master_ref']}"),
            "voice_meta_object_path": vpaths["voice_meta"],
            "raw_upload_object_path": raw_dst,
            "voice_meta": validated_meta,
            "cleared_previous_owner_voice_ids": cleared_owners,
            "voice_ref_advisories": evaluate_voice_reference_hygiene(
                validated_meta,
                voice_id=vid,
                rvc_model_gcs_path=validated_meta.get("rvc_model_gcs_path"),
            ),
        }

    def list_voices(self) -> Dict[str, Any]:
        """
        Single `list_objects("refs/voices/")` pass (ZERO `head_object()` calls) returning
        BOTH structured `refs/voices/<voice_id>/master_ref.wav` voices (with hydrated
        `voice_meta.json` + sidecars) AND legacy flat `refs/voices/*.<ext>` voices.
        Attaches non-blocking EC-16 metadata flags (`exceeds_legacy_h3_voice_ref_cap`,
        `valid_for_voice_studio_dialogue`).
        """
        listed = self._channel_store().list_reference_files(
            category="voices",
            include_voices=True,
            include_asset_subfolders=False,
        )
        raw_voices = list((listed.get("categories") or {}).get("voices") or [])
        voices: List[Dict[str, Any]] = []
        for raw_v in raw_voices:
            v = dict(raw_v) if isinstance(raw_v, Mapping) else {}
            dur_val = v.get("duration_sec")
            exceeds_cap = bool(
                dur_val is not None
                and not isinstance(dur_val, bool)
                and isinstance(dur_val, (int, float))
                and math.isfinite(float(dur_val))
                and float(dur_val) > LEGACY_MINIMAX_H3_MAX_VOICE_REF_SEC
            )
            v["exceeds_legacy_h3_voice_ref_cap"] = exceeds_cap
            v["valid_for_voice_studio_dialogue"] = True
            voices.append(v)
        return {
            "ok": True,
            "bucket": listed.get("bucket"),
            "voices": voices,
            "count": len(voices),
            "structured_count": sum(1 for v in voices if v.get("structured") is True),
            "flat_count": sum(1 for v in voices if not v.get("structured")),
        }

    def get_voice(self, voice_id_or_path: str) -> Dict[str, Any]:
        """Resolves a voice by structured `voice_id` slug OR canonical `refs/voices/...` object path."""
        key = str(voice_id_or_path or "").strip()
        if not key:
            raise FilmsValidationError("INVALID_VOICE_ID", "voice_id_or_path cannot be empty.", status_code=400)

        all_voices = self.list_voices()["voices"]
        for item in all_voices:
            if item.get("structured") and str(item.get("voice_id") or "") == key:
                return {"ok": True, "voice": item}
            if str(item.get("object_path") or "") == key:
                return {"ok": True, "voice": item}
            if not item.get("structured") and str(item.get("name") or "") == key:
                return {"ok": True, "voice": item}

        raise FilmsError("VOICE_NOT_FOUND", f"Voice '{key}' was not found under refs/voices/.", status_code=404)

    def update_voice_meta(
        self,
        voice_id: str,
        updates: Mapping[str, Any],
        *,
        clear_previous_owner: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Linearizable OCC CAS update on `refs/voices/<voice_id>/voice_meta.json`
        enforcing full 15-field schema validity, refreshing `updated_at`, invalidating
        stale cached Qwen3 `.pt` prompts whenever `ref_text` changes, and optionally
        enforcing one-to-one `default_character_ref` ownership (`clear_previous_owner=True`).
        """
        if not isinstance(updates, Mapping):
            raise FilmsValidationError("INVALID_VOICE_META", "updates must be a JSON object.", status_code=400)
        vpaths = build_structured_voice_paths(voice_id)
        vid = vpaths["voice_id"]

        clean_updates: Dict[str, Any] = dict(updates)
        raw_clear_in_updates = clean_updates.pop("clear_previous_owner", None)
        if clear_previous_owner is not None:
            if not isinstance(clear_previous_owner, bool):
                raise FilmsValidationError("INVALID_VOICE_META", "clear_previous_owner must be a boolean.", status_code=400)
            eff_clear_prev = clear_previous_owner
        elif raw_clear_in_updates is not None:
            if not isinstance(raw_clear_in_updates, bool):
                raise FilmsValidationError("INVALID_VOICE_META", "clear_previous_owner must be a boolean.", status_code=400)
            eff_clear_prev = raw_clear_in_updates
        else:
            eff_clear_prev = False

        if "voice_id" in clean_updates and str(clean_updates["voice_id"]).strip() != vid:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"Cannot rename immutable voice_id '{vid}' to '{clean_updates['voice_id']}'.",
                status_code=400,
            )

        gcs = self._gcs()
        gcs.require_bucket()
        now_iso = _utc_now_iso(self._now_fn())
        cas_state: Dict[str, Any] = {"ref_text_changed": False}

        def _meta_mut(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            if not isinstance(curr, dict):
                raise FilmsError("VOICE_NOT_FOUND", f"Structured voice '{vid}' metadata was not found.", status_code=404)
            merged = dict(curr)
            for k, v in clean_updates.items():
                if k in ("voice_id", "created_at"):
                    continue
                merged[k] = v

            ref_changed = (
                "ref_text" in clean_updates
                and str(clean_updates.get("ref_text") or "").strip() != str(curr.get("ref_text") or "").strip()
            )
            cas_state["ref_text_changed"] = ref_changed
            if ref_changed:
                merged["qwen_prompt_model_size"] = None

            merged["voice_id"] = vid
            merged["updated_at"] = now_iso
            return validate_voice_meta(merged, require_timestamps=True)

        updated_meta, gen = gcs.cas_update_json(
            vpaths["voice_meta"],
            _meta_mut,
        )

        invalidated_prompts: List[str] = []
        if cas_state["ref_text_changed"]:
            for pt_key in ("qwen_prompt_1b7", "qwen_prompt_0b6"):
                pt_path = vpaths[pt_key]
                if gcs.delete_object(pt_path, ignore_missing=True):
                    invalidated_prompts.append(pt_path)

        cleared_owners: List[str] = []
        if eff_clear_prev and updated_meta.get("default_character_ref"):
            cleared_owners = self._clear_previous_character_owners(vid, str(updated_meta["default_character_ref"]))

        return {
            "ok": True,
            "voice_id": vid,
            "voice_meta": updated_meta,
            "generation": gen,
            "ref_text_changed": bool(cas_state["ref_text_changed"]),
            "invalidated_qwen_prompt_paths": invalidated_prompts,
            "cleared_previous_owner_voice_ids": cleared_owners,
        }

    def delete_voice(self, voice_id_or_path: str) -> Dict[str, Any]:
        """
        Reverse-topologically removes either a structured `refs/voices/<voice_id>/*` folder
        (`voice_meta.json` FIRST, sidecars, `master_ref.wav` LAST) or a legacy flat
        `refs/voices/<filename>.<ext>` object, strictly confined to `refs/voices/`.
        """
        key = str(voice_id_or_path or "").strip()
        if not key:
            raise FilmsValidationError("INVALID_VOICE_ID", "voice_id_or_path cannot be empty.", status_code=400)

        gcs = self._gcs()
        gcs.require_bucket()

        # Case 1: Structured voice slug
        if "/" not in key and _SAFE_VOICE_ID_RE.fullmatch(key):
            vpaths = build_structured_voice_paths(key)
            folder = vpaths["folder_prefix"]
            listed = gcs.list_objects(folder, max_results=1000)
            obj_paths = [
                str(it.get("object_path") or it.get("name") or "")
                for it in (listed.get("items") or [])
                if str(it.get("object_path") or it.get("name") or "").startswith(folder)
            ]
            if not obj_paths:
                raise FilmsError("VOICE_NOT_FOUND", f"Structured voice '{key}' was not found.", status_code=404)

            # Reverse-topological order: voice_meta.json FIRST, sidecars next, master_ref.wav LAST
            ordered: List[str] = []
            if vpaths["voice_meta"] in obj_paths:
                ordered.append(vpaths["voice_meta"])
            for p in sorted(obj_paths):
                if p not in (vpaths["voice_meta"], vpaths["master_ref"]):
                    ordered.append(p)
            if vpaths["master_ref"] in obj_paths:
                ordered.append(vpaths["master_ref"])

            deleted: List[str] = []
            for p in ordered:
                if gcs.delete_object(p, ignore_missing=True):
                    deleted.append(p)
            return {
                "ok": True,
                "structured": True,
                "voice_id": key,
                "deleted_count": len(deleted),
                "deleted_objects": deleted,
            }

        # Case 2: Explicit refs/voices/... path (structured folder master or legacy flat file)
        valid_path = validate_voice_media_proxy_path(key)
        if not valid_path.startswith(VOICE_LIBRARY_PREFIX):
            raise FilmsError(
                "FORBIDDEN_MEDIA_PATH",
                f"delete_voice is strictly confined to '{VOICE_LIBRARY_PREFIX}' (got '{valid_path}').",
                status_code=403,
            )

        parts = valid_path.split("/")
        if len(parts) == 4 and parts[3].lower() == "master_ref.wav" and _SAFE_VOICE_ID_RE.fullmatch(parts[2]):
            return self.delete_voice(parts[2])

        if len(parts) != 3:
            raise FilmsValidationError(
                "INVALID_VOICE_ID",
                f"Expected structured voice_id or flat 'refs/voices/<file>' path (got '{key}').",
                status_code=400,
            )

        if gcs.head_object(valid_path) is None:
            raise FilmsError("VOICE_NOT_FOUND", f"Flat voice '{valid_path}' was not found.", status_code=404)
        gcs.delete_object(valid_path, ignore_missing=True)
        return {
            "ok": True,
            "structured": False,
            "object_path": valid_path,
            "deleted_count": 1,
            "deleted_objects": [valid_path],
        }

    def verify_voice_reference(
        self,
        voice_id_or_path: str,
        *,
        rvc_model_gcs_path: Optional[str] = None,
        clip_index: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Fail-fast GCS existence verifier for Voice Studio `master_ref.wav` & optional RVC model."""
        return verify_voice_studio_reference_on_gcs(
            self._gcs(),
            voice_id_or_path,
            rvc_model_gcs_path=rvc_model_gcs_path,
            clip_index=clip_index,
        )

    def read_media_bytes(self, object_path: str) -> Tuple[bytes, Dict[str, Any]]:
        """
        Strictly scoped media read supporting up to `MAX_UPLOAD_FILE_BYTES` (25 MiB)
        for `voice_studio/` and `refs/voices/` objects only.
        """
        valid_path = validate_voice_media_proxy_path(object_path)
        gcs = self._gcs()
        gcs.require_bucket()
        return gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)
