"""
platodoom/films.py — Localhost Reference Uploader GUI, OAuth 2.0 Loopback + PKCE,
and Google Drive API v3 Category Library (`people`, `scenes`, `assets`).

Pure Python standard-library runtime (zero external frontend CDNs, zero native GUI
toolkit dependencies, zero third-party Python package requirements).
"""

from __future__ import annotations

import atexit
import base64
from collections import OrderedDict
import copy
from datetime import datetime, timezone
import hashlib
import hmac
from http import cookies as http_cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import struct
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

logger = logging.getLogger("platodoom.films")

# ---------------------------------------------------------------------------
# Public Constants
# ---------------------------------------------------------------------------
VALID_REF_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets", "styles")
VALID_VIDEO_CATEGORIES: Tuple[str, ...] = ("videos",)
VALID_VOICE_CATEGORIES: Tuple[str, ...] = ("voices",)
VALID_STUDIO_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets", "styles", "videos", "voices")
DEFAULT_REFS_ROOT_NAME: str = "PLATODOOM_FILMS_REFS"
DRIVE_FILE_SCOPE: str = "https://www.googleapis.com/auth/drive.file"
GOOGLE_AUTH_URI: str = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URI: str = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URI: str = "https://oauth2.googleapis.com/revoke"
DRIVE_API_BASE: str = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_API_BASE: str = "https://www.googleapis.com/upload/drive/v3"

MAX_UPLOAD_FILE_BYTES: int = 25 * 1024 * 1024  # 25 MiB
MAX_VIDEO_UPLOAD_FILE_BYTES: int = 250 * 1024 * 1024  # 250 MiB
MAX_VOICE_UPLOAD_FILE_BYTES: int = 25 * 1024 * 1024  # 25 MiB
MULTIPART_THRESHOLD_BYTES: int = 5 * 1024 * 1024  # 5 MiB
RESUMABLE_CHUNK_BYTES: int = 8 * 1024 * 1024  # 8 MiB (multiple of 256 KiB for Drive resumable API)
STREAM_IO_CHUNK_BYTES: int = 256 * 1024  # 256 KiB streaming buffer
MEDIA_PROXY_CHUNK_BYTES: int = 64 * 1024  # 64 KiB Range pass-through buffer
MAX_CONCURRENT_UPLOADS: int = 3
MAX_TRANSIENT_RETRIES: int = 3
THUMBNAIL_CACHE_MAX_BYTES: int = 64 * 1024 * 1024  # 64 MiB
THUMBNAIL_CACHE_MAX_ITEMS: int = 512
MAX_SINGLE_THUMBNAIL_CACHE_BYTES: int = 8 * 1024 * 1024  # 8 MiB
OAUTH_STATE_TTL_SECONDS: float = 600.0
PROACTIVE_REFRESH_MARGIN_SECONDS: float = 60.0
MAX_JSON_BODY_BYTES: int = 256 * 1024  # 256 KiB
MAX_UPLOAD_BODY_BYTES: int = MAX_UPLOAD_FILE_BYTES + (2 * 1024 * 1024)
MAX_VIDEO_UPLOAD_BODY_BYTES: int = MAX_VIDEO_UPLOAD_FILE_BYTES + (2 * 1024 * 1024)
MAX_VOICE_UPLOAD_BODY_BYTES: int = MAX_VOICE_UPLOAD_FILE_BYTES + (2 * 1024 * 1024)

DEFAULT_GEMINI_MODEL_ID: str = "gemini-3.1-flash-image-preview"
VALID_ORTHO_POSES: Tuple[str, ...] = ("neutral", "apose", "tpose")
DEFAULT_ORTHO_POSE: str = "neutral"

CHARACTER_SWAP_V15_FILENAME: str = "h3_character_swap_v1.5.safetensors"
CHARACTER_SWAP_V15_SHA256: str = "8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f"
CHARACTER_SWAP_V15_SIZE_BYTES: int = 155_110_792
FL2V_TURBO_8STEP_REPO: str = "lightx2v/Minimax-h3-Turbo"
FL2V_TURBO_8STEP_FILENAME: str = "minimax_h3_fl2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"

# Optional build-time non-confidential Desktop OAuth client ID (empty in source control)
PLATODOOM_RELEASE_GOOGLE_CLIENT_ID: str = ""

_SESSION_COOKIE_NAME: str = "platodoom_films_sid"
_CSRF_HEADER_NAME: str = "X-Platodoom-CSRF"
_SUPPORTED_FORMATS_TO_EXTS: Dict[str, Tuple[str, ...]] = {
    "PNG": (".png",),
    "JPEG": (".jpg", ".jpeg"),
    "WEBP": (".webp",),
}
_SUPPORTED_VIDEO_FORMATS_TO_EXTS: Dict[str, Tuple[str, ...]] = {
    "MP4": (".mp4",),
    "MOV": (".mov",),
}
_SUPPORTED_VOICE_FORMATS_TO_EXTS: Dict[str, Tuple[str, ...]] = {
    "WAV": (".wav",),
    "MP3": (".mp3",),
    "M4A": (".m4a",),
    "FLAC": (".flac",),
    "OGG": (".ogg",),
}
_CONFLICT_POLICIES: Tuple[str, ...] = ("unique_suffix", "replace", "ask")
VALID_CONFLICT_POLICIES: Tuple[str, ...] = _CONFLICT_POLICIES
DEFAULT_CONFLICT_POLICY: str = "unique_suffix"

CANONICAL_MODE_ORDER: Tuple[str, ...] = ("default", "swap")

FILMS_MODES_REGISTRY: Dict[str, Dict[str, Any]] = {
    "default": {
        "mode": "default",
        "command": "/films",
        "cli_command": "platodoom films",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "workflow_engine": "Ref2VA Episode Studio (30-Step Realism / 8-Step Ref2V Turbo v1.1)",
        "sampling_profile": {
            "label": "30-step Realism Production (res_multistep, beta, CFG 4.0, 30 steps) or 8-step Ref2V Turbo",
            "sampler": "res_multistep",
            "scheduler": "beta",
            "cfg": 4.0,
            "steps": 30,
        },
        "active_adapter_stack": [
            {"name": "h3-realism-people-t2v-i2v-r2v.safetensors", "strength": 0.75, "optional": False}
        ],
        "required_inputs": [
            "<Picture 1..K> (GCS refs/people, scenes, assets)",
            "<Audio 1..3> (optional GCS refs/voices/)",
        ],
        "sam_verification_required": False,
        "primary_use_case": "Production Ref2VA episode channels (e.g. knightcore) + Reference Library Studio",
    },
    "swap": {
        "mode": "swap",
        "command": "/films swap",
        "cli_command": "platodoom films swap",
        "backing_notebook": "notebooks/MiniMax_H3_Character_Swap.ipynb",
        "notebook_name": "MiniMax_H3_Character_Swap.ipynb",
        "workflow_engine": "Character Swap LoRA V1.5 + H3 Relay 2.0 + SAM 3.1 (Web Studio Shortcut)",
        "sampling_profile": {
            "label": "8-Step FL2V Turbo (er_sde, normal, CFG 1.0, 8 steps) or 30-Step Un-Distilled Hero (res_multistep, beta, CFG 1.0, 30 steps)",
            "sampler": "er_sde",
            "scheduler": "normal",
            "cfg": 1.0,
            "steps": 8,
        },
        "active_adapter_stack": [
            {
                "name": CHARACTER_SWAP_V15_FILENAME,
                "repo_id": "akatz-ai/MiniMax-H3-Character-Swap-LoRA",
                "strength": 1.0,
                "sha256": CHARACTER_SWAP_V15_SHA256,
                "size_bytes": CHARACTER_SWAP_V15_SIZE_BYTES,
            },
            {
                "name": FL2V_TURBO_8STEP_FILENAME,
                "repo_id": FL2V_TURBO_8STEP_REPO,
                "strength": 1.0,
                "optional": True,
            },
        ],
        "required_inputs": [
            "<Video 1> (GCS refs/videos/)",
            "<Picture 1> (GCS refs/people/)",
            "SAM 3.1 Target Person Description (Optional Mask Preview Only dry-run)",
        ],
        "sam_verification_required": False,
        "primary_use_case": "Video-to-Video Character Swap channels with inline media picker, SAM 3.1 masking, and live Colab staging",
    },
}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------
class FilmsError(Exception):
    """Base structured error for the /films subsystem."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = str(code)
        self.message = str(message)
        self.status_code = int(status_code)
        self.details: Dict[str, Any] = dict(details or {})

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "ok": False,
            "error": self.code,
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class FilmsValidationError(FilmsError):
    """Fail-fast validation rejection before network I/O."""


class FilmsAuthError(FilmsError):
    """OAuth 2.0 / token lifecycle error."""


class FilmsDriveError(FilmsError):
    """Google Drive API v3 transport or conflict error."""


# ---------------------------------------------------------------------------
# Config & Path Helpers
# ---------------------------------------------------------------------------
def _mask_secret_preview(secret: Optional[str]) -> str:
    raw = str(secret or "").strip()
    if not raw:
        return "<not set>"
    if len(raw) <= 8:
        return "***"
    return f"{raw[:4]}...{raw[-4:]}"


def _resolve_home_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    eff = env if env is not None else os.environ
    home_raw = eff.get("HOME")
    if home_raw and str(home_raw).strip():
        return Path(str(home_raw).strip()).expanduser().resolve()
    return Path.home().resolve()


def _resolve_plato_home(env: Optional[Mapping[str, str]] = None) -> Path:
    try:
        from platodoom.config import resolve_platodoom_home

        return resolve_platodoom_home(dict(env) if env is not None else None)
    except Exception:
        eff = env if env is not None else os.environ
        raw = eff.get("PLATODOOM_CONFIG_DIR") or eff.get("PLATODOOM_HOME")
        if raw and str(raw).strip():
            return Path(str(raw).strip()).expanduser().resolve()
        return (_resolve_home_dir(env) / ".platodoom").resolve()


def _atomic_write_json_0600(target_path: Path | str, data: Any) -> Path:
    try:
        from platodoom.config import atomic_write_json

        return atomic_write_json(target_path, data, mode=0o600)
    except Exception:
        import tempfile

        resolved = Path(target_path).expanduser().resolve()
        resolved.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(str(resolved.parent), 0o700)
        except OSError:
            pass
        serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=isinstance(data, dict)) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{resolved.name}.",
            suffix=f".{os.getpid()}.{threading.get_ident()}.tmp",
            dir=str(resolved.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(serialized)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(str(tmp_path), str(resolved))
            try:
                os.chmod(str(resolved), 0o600)
            except OSError:
                pass
        except Exception:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            raise
        return resolved


def _load_user_cfg(env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    try:
        from platodoom.config import load_user_config

        return load_user_config(dict(env) if env is not None else None)
    except Exception:
        cfg_path = _resolve_plato_home(env) / "config.json"
        if cfg_path.is_file():
            try:
                loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    return loaded
            except Exception:
                pass
        return {}


def _save_user_cfg(cfg: Dict[str, Any], env: Optional[Mapping[str, str]] = None) -> Path:
    try:
        from platodoom.config import save_user_config

        return save_user_config(cfg, env=dict(env) if env is not None else None)
    except Exception:
        return _atomic_write_json_0600(_resolve_plato_home(env) / "config.json", cfg)


def resolve_films_token_path(env: Optional[Mapping[str, str]] = None) -> Path:
    """Returns `~/.platodoom/films_google_token.json` (respecting `PLATODOOM_HOME`/`PLATODOOM_CONFIG_DIR`)."""
    return _resolve_plato_home(env) / "films_google_token.json"


def resolve_films_folders_cache_path(env: Optional[Mapping[str, str]] = None) -> Path:
    """Returns `~/.platodoom/films_drive_folders.json` (respecting `PLATODOOM_HOME`/`PLATODOOM_CONFIG_DIR`)."""
    return _resolve_plato_home(env) / "films_drive_folders.json"


# ---------------------------------------------------------------------------
# Gemini API Key Management (0o600, Zero Raw Key Exposure)
# ---------------------------------------------------------------------------
def resolve_gemini_api_key(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolves the Gemini API key for local `/films` orthographic person synthesis:
      1. `PLATODOOM_GEMINI_API_KEY` or `GEMINI_API_KEY` environment variable -> source `"env"`
      2. Explicit `config["films"]["gemini_api_key"]` -> source `"config"`
      3. `~/.platodoom/config.json` `films.gemini_api_key` -> source `"config"`
    """
    eff_env = env if env is not None else os.environ
    for env_key in ("PLATODOOM_GEMINI_API_KEY", "GEMINI_API_KEY"):
        val = str(eff_env.get(env_key) or "").strip()
        if val:
            return val, "env"

    if isinstance(config, Mapping):
        films_block = config.get("films")
        if isinstance(films_block, Mapping):
            val = str(films_block.get("gemini_api_key") or "").strip()
            if val:
                return val, "config"

    loaded_cfg = _load_user_cfg(eff_env)
    films_loaded = loaded_cfg.get("films") if isinstance(loaded_cfg.get("films"), Mapping) else {}
    val = str(films_loaded.get("gemini_api_key") or "").strip()
    if val:
        return val, "config"

    return None, None


def get_public_gemini_status(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Returns redacted Gemini key status for `/api/status` without ever exposing the raw key."""
    key, source = resolve_gemini_api_key(config=config, env=env)
    return {
        "configured": bool(key),
        "source": source,
        "masked_preview": _mask_secret_preview(key),
        "model_id": DEFAULT_GEMINI_MODEL_ID,
        "default_pose": DEFAULT_ORTHO_POSE,
    }


def save_gemini_api_key(
    api_key: Optional[str],
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Persists or clears `films.gemini_api_key` inside `~/.platodoom/config.json` with `0o600` permissions."""
    eff_env = env if env is not None else os.environ
    cleaned = str(api_key or "").strip()
    cfg = _load_user_cfg(eff_env)
    films_block = dict(cfg.get("films")) if isinstance(cfg.get("films"), Mapping) else {}
    films_block["gemini_api_key"] = cleaned or None
    cfg["films"] = films_block
    _save_user_cfg(cfg, env=eff_env)
    return {
        "ok": True,
        "gemini": get_public_gemini_status(config=cfg, env=eff_env),
    }


# ---------------------------------------------------------------------------
# Hugging Face Token Management (0o600, Zero Raw Key Exposure in Notebooks)
# ---------------------------------------------------------------------------
def resolve_hf_token(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolves the user's Hugging Face token for authenticated Colab model downloads:
      1. `PLATODOOM_HF_TOKEN`, `HF_TOKEN`, or `HUGGING_FACE_HUB_TOKEN` env var -> source `"env"`
      2. Explicit `config["auth"]["hf_token"]` or `config["films"]["hf_token"]` -> source `"config"`
      3. `~/.platodoom/config.json` `auth.hf_token` (shared with `platodoom auth`) -> source `"config"`
    """
    eff_env = env if env is not None else os.environ
    for env_key in ("PLATODOOM_HF_TOKEN", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        val = str(eff_env.get(env_key) or "").strip()
        if val:
            return val, "env"

    for cfg_obj in (config, _load_user_cfg(eff_env)):
        if not isinstance(cfg_obj, Mapping):
            continue
        auth_block = cfg_obj.get("auth")
        if isinstance(auth_block, Mapping):
            val = str(auth_block.get("hf_token") or "").strip()
            if val:
                return val, "config"
        films_block = cfg_obj.get("films")
        if isinstance(films_block, Mapping):
            val = str(films_block.get("hf_token") or "").strip()
            if val:
                return val, "config"

    return None, None


def get_public_hf_status(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Returns strictly redacted HF token status for `/api/status` without exposing the raw token."""
    tok, source = resolve_hf_token(config=config, env=env)
    return {
        "configured": bool(tok),
        "source": source,
        "masked_preview": _mask_secret_preview(tok),
        "colab_secret_name": "HF_TOKEN",
    }


def save_hf_token(
    hf_token: Optional[str],
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Persists or clears `auth.hf_token` inside `config.json` with `0o600` permissions."""
    eff_env = env if env is not None else os.environ
    cleaned = str(hf_token or "").strip()
    if cleaned and any(ch.isspace() for ch in cleaned):
        raise FilmsValidationError(
            "INVALID_HF_TOKEN",
            "Hugging Face token must not contain spaces or line breaks.",
            status_code=400,
        )
    cfg = _load_user_cfg(eff_env)
    auth_block = dict(cfg.get("auth")) if isinstance(cfg.get("auth"), Mapping) else {}
    auth_block["hf_token"] = cleaned or None
    cfg["auth"] = auth_block
    if isinstance(cfg.get("films"), Mapping) and "hf_token" in cfg["films"]:
        films_block = dict(cfg["films"])
        films_block.pop("hf_token", None)
        cfg["films"] = films_block
    _save_user_cfg(cfg, env=eff_env)
    return {
        "ok": True,
        "hf": get_public_hf_status(config=cfg, env=eff_env),
    }


# ---------------------------------------------------------------------------
# Canonical `/films` Mode Index & < 200 ms Local Dispatch
# ---------------------------------------------------------------------------
def _resolve_runtime_root(
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    if runtime_root is not None and str(runtime_root).strip():
        return Path(str(runtime_root).strip()).expanduser().resolve()
    eff_env = env if env is not None else os.environ
    env_root = str(eff_env.get("PLATODOOM_RUNTIME_ROOT") or "").strip()
    if env_root:
        cand = Path(env_root).expanduser().resolve()
        if cand.is_dir():
            return cand
    return Path(__file__).resolve().parent.parent


def _deep_clone_json_obj(obj: Any) -> Any:
    return json.loads(json.dumps(obj))


def list_films_modes(
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Returns all 5 canonical `/films` modes in deterministic order with resolved local notebook paths."""
    root = _resolve_runtime_root(runtime_root=runtime_root, env=env)
    modes_out: List[Dict[str, Any]] = []
    for key in CANONICAL_MODE_ORDER:
        entry = _deep_clone_json_obj(FILMS_MODES_REGISTRY[key])
        nb_rel = str(entry["backing_notebook"])
        nb_path = (root / nb_rel).resolve()
        entry["notebook_path"] = str(nb_path)
        entry["notebook_exists"] = nb_path.is_file()
        modes_out.append(entry)
    return modes_out


def _read_cached_drive_refs_link(env: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """Reads cached Drive link from local 0o600 folder cache with zero network I/O."""
    cache_path = resolve_films_folders_cache_path(env)
    if not cache_path.is_file():
        return None
    try:
        cache_obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if not isinstance(cache_obj, dict):
            return None
        for entry in cache_obj.values():
            if isinstance(entry, dict) and entry.get("root_web_link"):
                return str(entry["root_web_link"])
    except Exception:
        return None
    return None


def resolve_active_swap_channel_id(
    *,
    requested_channel: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """
    Returns the target Character Swap channel ID for `platodoom films swap` / `/films swap`.
    If `requested_channel` is supplied, validates that it is a Character Swap channel; otherwise
    returns the active channel if its kind is `character_swap`, else `"character-swap"`.
    """
    from platodoom.channels import (
        CHANNEL_KIND_CHARACTER_SWAP,
        CHARACTER_SWAP_CHANNEL_ID,
        get_active_channel_id,
        get_channel_kind,
        validate_channel_id,
    )

    if requested_channel and str(requested_channel).strip():
        cid = validate_channel_id(str(requested_channel).strip())
        if get_channel_kind(cid, env=env) != CHANNEL_KIND_CHARACTER_SWAP:
            raise FilmsValidationError(
                "CHANNEL_KIND_MISMATCH",
                f"Channel '{cid}' is not a Character Swap channel.",
                status_code=400,
            )
        return cid

    if isinstance(config, Mapping):
        films_cfg = config.get("films")
        if isinstance(films_cfg, Mapping):
            act = str(films_cfg.get("active_channel_id") or "").strip().lower()
            ch_map = films_cfg.get("channels")
            if act and isinstance(ch_map, Mapping) and isinstance(ch_map.get(act), Mapping):
                kind = str((ch_map[act] or {}).get("channel_kind") or "").strip().lower()
                if kind == CHANNEL_KIND_CHARACTER_SWAP or act == CHARACTER_SWAP_CHANNEL_ID:
                    return act

    active_cid = get_active_channel_id(env=env)
    if get_channel_kind(active_cid, env=env) == CHANNEL_KIND_CHARACTER_SWAP:
        return active_cid
    return CHARACTER_SWAP_CHANNEL_ID


def resolve_films_mode(
    mode_name: str,
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resolves canonical `/films` modes (`default`, `swap`)."""
    t0 = time.perf_counter()
    norm = str(mode_name or "").strip().lower()
    if norm not in FILMS_MODES_REGISTRY:
        raise FilmsValidationError(
            "INVALID_FILMS_MODE",
            f"Unknown /films mode {mode_name!r}. Valid modes: {', '.join(CANONICAL_MODE_ORDER)}.",
            status_code=400,
            details={"requested_mode": norm, "valid_modes": list(CANONICAL_MODE_ORDER)},
        )
    root = _resolve_runtime_root(runtime_root=runtime_root, env=env)
    entry = _deep_clone_json_obj(FILMS_MODES_REGISTRY[norm])
    nb_path = (root / str(entry["backing_notebook"])).resolve()
    entry["ok"] = True
    entry["notebook_path"] = str(nb_path)
    entry["notebook_exists"] = nb_path.is_file()
    entry["drive_refs_link"] = _read_cached_drive_refs_link(env=env)
    entry["open_target"] = entry["drive_refs_link"] or nb_path.as_uri()
    entry["resolution_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    return entry


def _format_adapter_stack_brief(adapters: Sequence[Mapping[str, Any]]) -> str:
    if not adapters:
        return "none"
    parts: List[str] = []
    for a in adapters:
        name = str(a.get("name") or "")
        strength = a.get("strength")
        parts.append(f"{name}@{strength}" if strength is not None else name)
    return " + ".join(parts)


def format_films_modes_text(modes: Optional[Sequence[Mapping[str, Any]]] = None) -> str:
    """Formats a crisp terminal index table of canonical `/films` studio modes."""
    rows = list(modes) if modes is not None else list_films_modes()
    lines = [
        "PLATODOOM // FILMS Studio Modes:",
        "-" * 104,
        f"{'Mode Command':<18} | {'Backing Notebook':<40} | Workflow Engine",
        "-" * 104,
    ]
    for m in rows:
        cmd = str(m.get("command") or "")
        nb = str(m.get("notebook_name") or m.get("backing_notebook") or "")
        sp = m.get("sampling_profile") if isinstance(m.get("sampling_profile"), Mapping) else {}
        eng = str(m.get("workflow_engine") or "")
        adapters = _format_adapter_stack_brief(m.get("active_adapter_stack") or [])
        lines.append(f"{cmd:<18} | {nb:<40} | {eng}")
        lines.append(f"    Sampling : {sp.get('label', '')}")
        lines.append(f"    Adapters : {adapters}")
    lines.append("-" * 104)
    lines.append("Run `/films` (Studio) or `/films swap` / `platodoom films swap` to open the active Character Swap channel.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Pure-Stdlib Filename Sanitization & Image Magic-Byte / Dimension Inspector
# ---------------------------------------------------------------------------
def sanitize_reference_filename(raw_name: str, expected_ext: Optional[str] = None) -> str:
    """
    Strips directory components and control characters, replaces unsafe filename chars,
    bounds length to 180 chars, and normalizes image extensions.
    """
    text = str(raw_name or "").replace("\x00", "").replace("\\", "/")
    base = os.path.basename(text)
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    base = re.sub(r'[/:*?"<>|]+', "_", base)
    base = base.strip().lstrip(".").strip()
    if not base or base in (".", ".."):
        raise FilmsValidationError("INVALID_FILENAME", "Filename is empty or contains only unsafe characters.")

    stem, ext = os.path.splitext(base)
    stem = stem.strip().strip(".")
    ext_lower = ext.lower()
    if not stem:
        raise FilmsValidationError("INVALID_FILENAME", f"Filename '{raw_name}' has no valid basename.")

    if not ext_lower and expected_ext:
        ext_lower = expected_ext if expected_ext.startswith(".") else f".{expected_ext}"
        ext_lower = ext_lower.lower()
    elif ext_lower in (".png", ".jpg", ".jpeg", ".webp"):
        pass
    else:
        ext_lower = ext_lower

    max_stem_len = max(1, 180 - len(ext_lower))
    if len(stem) > max_stem_len:
        stem = stem[:max_stem_len].rstrip("._ ")
        if not stem:
            stem = "reference"

    return f"{stem}{ext_lower}"


def sanitize_refs_root_name(raw_folder_name: str) -> str:
    """Validates and normalizes the configurable Google Drive Reference Library Root name."""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", "", str(raw_folder_name or "")).strip()
    if not cleaned or cleaned in (".", ".."):
        raise FilmsValidationError("INVALID_FOLDER_NAME", "Reference Library folder name cannot be empty.")
    if "/" in cleaned or "\\" in cleaned:
        raise FilmsValidationError(
            "INVALID_FOLDER_NAME",
            "Reference Library folder name must be a top-level My Drive folder name without '/' or '\\'.",
        )
    if len(cleaned) > 120:
        raise FilmsValidationError("INVALID_FOLDER_NAME", "Reference Library folder name must be <= 120 characters.")
    return cleaned


def _parse_png_header(data: bytes) -> Tuple[int, int, bool]:
    if len(data) < 26 or data[12:16] != b"IHDR":
        raise FilmsValidationError("CORRUPT_IMAGE", "Corrupted or truncated PNG IHDR chunk.")
    width, height, _bit_depth, color_type = struct.unpack(">IIBB", data[16:26])
    if width <= 0 or height <= 0:
        raise FilmsValidationError("CORRUPT_IMAGE", f"Invalid PNG dimensions: {width}x{height}.")
    is_grayscale = color_type in (0, 4)
    return int(width), int(height), is_grayscale


def _parse_jpeg_header(data: bytes) -> Tuple[int, int, bool]:
    size = len(data)
    offset = 2
    sof_markers = frozenset({
        0xC0, 0xC1, 0xC2, 0xC3,
        0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB,
        0xCD, 0xCE, 0xCF,
    })
    standalone_markers = frozenset({0x01, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8})
    while offset + 1 < size:
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < size and data[offset] == 0xFF:
            offset += 1
        if offset >= size:
            break
        marker = data[offset]
        offset += 1
        if marker == 0xD9 or marker == 0xDA:  # EOI or SOS
            break
        if marker in standalone_markers:
            continue
        if offset + 2 > size:
            break
        seg_len = struct.unpack(">H", data[offset : offset + 2])[0]
        if seg_len < 2 or offset + seg_len > size:
            break
        if marker in sof_markers:
            if seg_len < 8:
                raise FilmsValidationError("CORRUPT_IMAGE", "Truncated JPEG SOF frame header.")
            _precision, height, width, num_components = struct.unpack(">BHHB", data[offset + 2 : offset + 8])
            if width <= 0 or height <= 0:
                raise FilmsValidationError("CORRUPT_IMAGE", f"Invalid JPEG dimensions: {width}x{height}.")
            return int(width), int(height), (num_components == 1)
        offset += seg_len
    raise FilmsValidationError("CORRUPT_IMAGE", "Corrupted or truncated JPEG image: missing Start-Of-Frame marker.")


def _parse_webp_header(data: bytes) -> Tuple[int, int, bool]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise FilmsValidationError("CORRUPT_IMAGE", "Corrupted or truncated WebP container.")
    chunk = data[12:16]
    if chunk == b"VP8 ":
        if data[23:26] != b"\x9d\x01\x2a":
            raise FilmsValidationError("CORRUPT_IMAGE", "Invalid WebP VP8 keyframe signature.")
        w_raw, h_raw = struct.unpack("<HH", data[26:30])
        width = w_raw & 0x3FFF
        height = h_raw & 0x3FFF
    elif chunk == b"VP8L":
        if data[20] != 0x2F:
            raise FilmsValidationError("CORRUPT_IMAGE", "Invalid WebP VP8L signature.")
        bits = struct.unpack("<I", data[21:25])[0]
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
    elif chunk == b"VP8X":
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
    else:
        raise FilmsValidationError("CORRUPT_IMAGE", f"Unsupported WebP chunk header: {chunk!r}.")
    if width <= 0 or height <= 0:
        raise FilmsValidationError("CORRUPT_IMAGE", f"Invalid WebP dimensions: {width}x{height}.")
    return int(width), int(height), False


def _detect_rgb_monochrome_optional(data: bytes) -> bool:
    """Optional PIL enrichment to detect grayscale content saved inside RGB PNG/JPEG/WebP."""
    try:
        from PIL import Image  # type: ignore

        with Image.open(io.BytesIO(data)) as img:
            if img.mode in ("1", "L", "LA", "I", "F"):
                return True
            rgb = img.convert("RGB")
            rgb.thumbnail((96, 96))
            raw_rgb = rgb.tobytes()
            num_px = len(raw_rgb) // 3
            if num_px == 0:
                return False
            chroma_sum = sum(
                abs(raw_rgb[i] - raw_rgb[i + 1]) + abs(raw_rgb[i + 1] - raw_rgb[i + 2])
                for i in range(0, num_px * 3, 3)
            )
            return (chroma_sum / num_px) < 2.0
    except Exception:
        return False


def inspect_image_payload(
    data: bytes,
    filename: str = "upload.png",
    *,
    max_bytes: int = MAX_UPLOAD_FILE_BYTES,
) -> Dict[str, Any]:
    """
    Pure-stdlib fail-fast image validation and MiniMax-H3 texture hygiene inspector.
    Accepts strictly verified PNG, JPEG, and WebP payloads <= `max_bytes`.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FilmsValidationError("EMPTY_FILE", "File is empty (0 bytes).")
    raw_bytes = bytes(data)
    size_bytes = len(raw_bytes)
    if size_bytes > int(max_bytes):
        limit_mb = int(max_bytes) / (1024 * 1024)
        raise FilmsValidationError(
            "FILE_TOO_LARGE",
            f"File size ({size_bytes:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
        )

    sanitized_initial = sanitize_reference_filename(filename)
    _, raw_ext = os.path.splitext(sanitized_initial)
    raw_ext_lower = raw_ext.lower()

    # Explicit rejection diagnostics for common unsupported formats
    if raw_ext_lower in (".heic", ".heif") or (
        size_bytes >= 12
        and raw_bytes[4:8] == b"ftyp"
        and raw_bytes[8:12].lower() in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis")
    ):
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "HEIC/HEIF images are not supported by MiniMax-H3. Convert to PNG, JPEG, or WebP.",
        )
    if raw_bytes.startswith(b"%PDF-") or raw_ext_lower == ".pdf":
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "PDF files are not supported. Upload PNG, JPEG, or WebP images.",
        )
    head_text = raw_bytes[:1024].lstrip().lower()
    if raw_ext_lower == ".svg" or head_text.startswith(b"<svg") or (head_text.startswith(b"<?xml") and b"<svg" in head_text):
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "SVG vector files are not supported. Export as PNG, JPEG, or WebP.",
        )
    if raw_bytes[:6] in (b"GIF87a", b"GIF89a") or raw_ext_lower == ".gif":
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "GIF images are not supported. Upload PNG, JPEG, or WebP images.",
        )
    if raw_bytes[:2] == b"BM" or raw_ext_lower == ".bmp":
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "BMP images are not supported. Upload PNG, JPEG, or WebP images.",
        )
    if raw_bytes[:4] in (b"II*\x00", b"MM\x00*") or raw_ext_lower in (".tif", ".tiff"):
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "TIFF images are not supported. Upload PNG, JPEG, or WebP images.",
        )

    # Identify verified magic bytes
    fmt = ""
    mime_type = ""
    canonical_ext = ""
    width = 0
    height = 0
    is_grayscale = False

    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        fmt, mime_type, canonical_ext = "PNG", "image/png", ".png"
        width, height, is_grayscale = _parse_png_header(raw_bytes)
    elif raw_bytes.startswith(b"\xff\xd8\xff"):
        fmt, mime_type, canonical_ext = "JPEG", "image/jpeg", ".jpg"
        width, height, is_grayscale = _parse_jpeg_header(raw_bytes)
    elif size_bytes >= 16 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        fmt, mime_type, canonical_ext = "WEBP", "image/webp", ".webp"
        width, height, is_grayscale = _parse_webp_header(raw_bytes)
    else:
        if raw_ext_lower in (".png", ".jpg", ".jpeg", ".webp"):
            raise FilmsValidationError(
                "MAGIC_BYTE_MISMATCH",
                f"File '{sanitized_initial}' does not contain valid PNG, JPEG, or WebP magic bytes.",
            )
        raise FilmsValidationError(
            "UNSUPPORTED_IMAGE_FORMAT",
            "Unsupported file format. Only valid PNG, JPEG, and WebP images are accepted.",
        )

    # Verify filename extension matches verified magic bytes
    if raw_ext_lower:
        allowed_exts = _SUPPORTED_FORMATS_TO_EXTS[fmt]
        if raw_ext_lower not in allowed_exts:
            raise FilmsValidationError(
                "MAGIC_BYTE_MISMATCH",
                f"File '{sanitized_initial}' has extension '{raw_ext_lower}' but actual payload is {fmt}.",
            )
        final_name = sanitized_initial
    else:
        final_name = sanitize_reference_filename(sanitized_initial, expected_ext=canonical_ext)

    if not is_grayscale and size_bytes <= MAX_SINGLE_THUMBNAIL_CACHE_BYTES:
        is_grayscale = _detect_rgb_monochrome_optional(raw_bytes)

    short_edge = min(width, height)
    short_edge_warning = short_edge < 768
    advisories: List[str] = []
    if short_edge_warning:
        advisories.append(f"Short edge {short_edge}px < 768px (recommended >= 768px for MiniMax-H3)")
    if is_grayscale:
        advisories.append("Monochrome/grayscale image (use retention_analysis in prompt)")

    return {
        "ok": True,
        "filename": final_name,
        "format": fmt,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
        "width": width,
        "height": height,
        "short_edge": short_edge,
        "is_grayscale": bool(is_grayscale),
        "short_edge_warning": bool(short_edge_warning),
        "advisories": advisories,
    }


_HEIF_BRANDS = frozenset({b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis"})
_ISOBMFF_BOX_TYPES = frozenset({b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot"})


def inspect_video_payload(
    data: bytes,
    filename: str = "video.mp4",
    *,
    max_bytes: int = MAX_VIDEO_UPLOAD_FILE_BYTES,
) -> Dict[str, Any]:
    """
    Pure-stdlib fail-fast source performance video validation for `/films` `videos/` staging.
    Accepts strictly verified `.mp4` (ISO-BMFF) and `.mov` (QuickTime) payloads <= `max_bytes`.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FilmsValidationError("EMPTY_FILE", "Video file is empty (0 bytes).")
    raw_bytes = bytes(data)
    size_bytes = len(raw_bytes)
    if size_bytes > int(max_bytes):
        limit_mb = int(max_bytes) / (1024 * 1024)
        raise FilmsValidationError(
            "FILE_TOO_LARGE",
            f"Video file size ({size_bytes:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
        )

    sanitized_initial = sanitize_reference_filename(filename)
    _, raw_ext = os.path.splitext(sanitized_initial)
    raw_ext_lower = raw_ext.lower()

    if raw_ext_lower and raw_ext_lower not in (".mp4", ".mov"):
        raise FilmsValidationError(
            "UNSUPPORTED_VIDEO_FORMAT",
            f"Unsupported video extension '{raw_ext_lower}'. Source performance videos must be .mp4 or .mov.",
        )

    if size_bytes < 12 or raw_bytes[4:8] not in _ISOBMFF_BOX_TYPES:
        raise FilmsValidationError(
            "MAGIC_BYTE_MISMATCH",
            f"File '{sanitized_initial}' does not contain valid MP4/QuickTime container magic bytes.",
        )

    box_type = raw_bytes[4:8]
    major_brand = raw_bytes[8:12].lower() if box_type == b"ftyp" else b""
    if major_brand in _HEIF_BRANDS:
        raise FilmsValidationError(
            "UNSUPPORTED_VIDEO_FORMAT",
            "HEIC/HEIF still images are not valid source performance videos. Upload .mp4 or .mov.",
        )

    if box_type == b"ftyp" and major_brand == b"qt  ":
        fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
    elif box_type != b"ftyp":
        # Legacy QuickTime atoms (`moov`, `mdat`, `wide`, `free`, `skip`, `pnot`)
        if raw_ext_lower == ".mp4":
            fmt, mime_type, canonical_ext = "MP4", "video/mp4", ".mp4"
        else:
            fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
    else:
        # ISO-BMFF `ftyp` container: `.mp4` (or `.mov` if explicitly named `.mov`)
        if raw_ext_lower == ".mov":
            fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
        else:
            fmt, mime_type, canonical_ext = "MP4", "video/mp4", ".mp4"

    if raw_ext_lower:
        if fmt == "MOV" and major_brand == b"qt  " and raw_ext_lower != ".mov":
            raise FilmsValidationError(
                "MAGIC_BYTE_MISMATCH",
                f"File '{sanitized_initial}' has extension '{raw_ext_lower}' but container is QuickTime MOV.",
            )
        final_name = sanitized_initial
    else:
        final_name = sanitize_reference_filename(sanitized_initial, expected_ext=canonical_ext)

    return {
        "ok": True,
        "format": fmt,
        "mime_type": mime_type,
        "filename": final_name,
        "size_bytes": size_bytes,
        "advisories": [],
    }


# ---------------------------------------------------------------------------
# Atomic Local Orthographic Preview Staging Store
# ---------------------------------------------------------------------------
class OrthoPreviewStagingStore:
    """
    Thread-safe manager for atomic temporary workspaces holding generated frontal
    `1024x1024` `#FFFFFF` RGB orthographic PNG previews prior to user approval.
    Guarantees raw input photos are deleted immediately and temp workspaces are purged
    on approval, cancellation, failure, or server shutdown.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: Dict[str, Dict[str, Any]] = {}

    def create_staged_preview(
        self,
        *,
        raw_filename: str,
        front_image_bytes: bytes,
        face_image_bytes: Optional[bytes] = None,
        face_filename: Optional[str] = None,
        pose: str = DEFAULT_ORTHO_POSE,
        extra_instructions: Optional[str] = None,
        api_key: str,
        generator_fn: Optional[Callable[[str, Sequence[str], str], bytes]] = None,
    ) -> Dict[str, Any]:
        # Lazy import keeps platodoom/films.py cold boot <= 500 ms (pure stdlib until /api/ortho/*)
        from platodoom.person_ortho import (
            FatalGeminiAuthOrBillingError,
            TopologyValidationError,
            synthesize_frontal_person_ortho,
        )

        pose_clean = str(pose or DEFAULT_ORTHO_POSE).strip().lower()
        if pose_clean not in VALID_ORTHO_POSES:
            raise FilmsValidationError(
                "INVALID_ORTHO_POSE",
                f"Unsupported pose '{pose}'. Choose one of {', '.join(VALID_ORTHO_POSES)}.",
                status_code=400,
            )

        sanitized_in = sanitize_reference_filename(raw_filename or "person.png")
        stem, _ = os.path.splitext(sanitized_in)
        target_filename = sanitize_reference_filename(f"{stem}.png", expected_ext=".png")

        preview_id = secrets.token_urlsafe(18)
        temp_dir = Path(tempfile.mkdtemp(prefix=f"platodoom_ortho_{preview_id[:8]}_"))
        try:
            os.chmod(str(temp_dir), 0o700)
        except OSError:
            pass

        try:
            result = synthesize_frontal_person_ortho(
                front_image_bytes=front_image_bytes,
                front_filename=sanitized_in,
                face_image_bytes=face_image_bytes,
                face_filename=face_filename,
                pose=pose_clean,
                extra_instructions=extra_instructions,
                api_key=api_key,
                output_dir=str(temp_dir),
                generator_fn=generator_fn,
            )
        except FatalGeminiAuthOrBillingError as exc:
            shutil.rmtree(str(temp_dir), ignore_errors=True)
            raise FilmsError(
                exc.code,
                str(exc),
                status_code=exc.status_code,
                details={"actionable_hint": "Configure or fund your GEMINI_API_KEY, or enable 'Just upload this reference as-is'."},
            ) from exc
        except TopologyValidationError as exc:
            shutil.rmtree(str(temp_dir), ignore_errors=True)
            raise FilmsValidationError(
                "ORTHO_TOPOLOGY_REJECTED",
                str(exc),
                status_code=422,
                details={"reason_code": exc.reason_code},
            ) from exc
        except ValueError as exc:
            shutil.rmtree(str(temp_dir), ignore_errors=True)
            raise FilmsValidationError("ORTHO_INVALID_INPUT", str(exc), status_code=400) from exc
        except Exception as exc:
            shutil.rmtree(str(temp_dir), ignore_errors=True)
            raise FilmsError("ORTHO_GENERATION_FAILED", str(exc), status_code=502) from exc

        output_path = Path(str(result["output_path"]))
        meta = {
            "preview_id": preview_id,
            "preview_url": f"/api/ortho/preview/{preview_id}",
            "temp_dir": str(temp_dir),
            "output_path": str(output_path),
            "target_filename": target_filename,
            "pose": result["pose"],
            "resolution": result["resolution"],
            "color_mode": result["color_mode"],
            "background_hex": result["background_hex"],
            "size_bytes": result["size_bytes"],
            "output_sha256": result["output_sha256"],
            "latency_ms": result["latency_ms"],
            "attempts": result["attempts"],
            "diagnostics": result["diagnostics"],
            "created_at": result["created_at"],
        }
        with self._lock:
            self._items[preview_id] = meta

        return {
            "ok": True,
            "preview_id": preview_id,
            "preview_url": meta["preview_url"],
            "target_filename": target_filename,
            "pose": meta["pose"],
            "resolution": meta["resolution"],
            "color_mode": meta["color_mode"],
            "background_hex": meta["background_hex"],
            "size_bytes": meta["size_bytes"],
            "output_sha256": meta["output_sha256"],
            "latency_ms": meta["latency_ms"],
            "attempts": meta["attempts"],
            "diagnostics": meta["diagnostics"],
        }

    def get_preview_bytes(self, preview_id: str) -> Tuple[bytes, Dict[str, Any]]:
        pid = str(preview_id or "").strip()
        with self._lock:
            meta = self._items.get(pid)
            if meta is None:
                raise FilmsValidationError(
                    "PREVIEW_NOT_FOUND",
                    f"Orthographic preview '{pid}' was not found or has already been consumed/cancelled.",
                    status_code=404,
                )
            out_path = Path(meta["output_path"])
            if not out_path.is_file():
                self._items.pop(pid, None)
                raise FilmsValidationError(
                    "PREVIEW_NOT_FOUND",
                    f"Staged orthographic preview file for '{pid}' is missing.",
                    status_code=404,
                )
            return out_path.read_bytes(), dict(meta)

    def pop_and_cleanup(self, preview_id: str) -> Optional[Tuple[bytes, Dict[str, Any]]]:
        pid = str(preview_id or "").strip()
        with self._lock:
            meta = self._items.pop(pid, None)
        if meta is None:
            return None
        out_path = Path(meta["output_path"])
        data = out_path.read_bytes() if out_path.is_file() else b""
        shutil.rmtree(str(meta["temp_dir"]), ignore_errors=True)
        return (data, meta) if data else None

    def discard(self, preview_id: str) -> bool:
        pid = str(preview_id or "").strip()
        with self._lock:
            meta = self._items.pop(pid, None)
        if meta is None:
            return False
        shutil.rmtree(str(meta["temp_dir"]), ignore_errors=True)
        return True

    def clear_all(self) -> None:
        with self._lock:
            items = list(self._items.values())
            self._items.clear()
        for meta in items:
            shutil.rmtree(str(meta.get("temp_dir") or ""), ignore_errors=True)


# ---------------------------------------------------------------------------
# OAuth 2.0 Loopback + PKCE (S256) & Token Lifecycle
# ---------------------------------------------------------------------------
def generate_pkce_pair() -> Tuple[str, str]:
    """Generates RFC 7636 PKCE (`code_verifier`, `S256 code_challenge`)."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


def _extract_client_from_json_payload(raw_obj: Any) -> Dict[str, Any]:
    if isinstance(raw_obj, str):
        try:
            raw_obj = json.loads(raw_obj)
        except Exception as exc:
            raise FilmsAuthError("INVALID_CLIENT_CONFIG", f"Invalid JSON syntax in OAuth credentials: {exc}") from exc
    if not isinstance(raw_obj, dict):
        raise FilmsAuthError("INVALID_CLIENT_CONFIG", "OAuth credentials must be a JSON object.")

    block: Optional[Dict[str, Any]] = None
    if isinstance(raw_obj.get("installed"), dict):
        block = raw_obj["installed"]
    elif isinstance(raw_obj.get("web"), dict):
        block = raw_obj["web"]
    elif raw_obj.get("client_id"):
        block = raw_obj

    if not isinstance(block, dict):
        raise FilmsAuthError(
            "INVALID_CLIENT_CONFIG",
            "Expected a Google Cloud Desktop OAuth credentials JSON containing an 'installed' object with 'client_id'.",
        )

    client_id = str(block.get("client_id") or "").strip()
    client_secret = str(block.get("client_secret") or "").strip()
    if not client_id:
        raise FilmsAuthError("INVALID_CLIENT_CONFIG", "OAuth client configuration is missing a non-empty 'client_id'.")

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "auth_uri": str(block.get("auth_uri") or "").strip() or None,
        "token_uri": str(block.get("token_uri") or "").strip() or None,
    }


class FilmsAuthManager:
    """
    Manages Google OAuth 2.0 Loopback + PKCE (S256) with strict `drive.file` scope,
    4-tier Desktop OAuth client resolution, atomic `0o600` token persistence,
    proactive 60-second refresh, and `401`/`invalid_grant` purge recovery.
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        http_opener: Optional[Callable[..., Any]] = None,
        *,
        auth_uri: Optional[str] = None,
        token_uri: Optional[str] = None,
        revoke_uri: Optional[str] = None,
        drive_api_base: Optional[str] = None,
    ) -> None:
        self._config_override: Optional[Dict[str, Any]] = dict(config) if isinstance(config, dict) else None
        self.env: Optional[Dict[str, str]] = dict(env) if env is not None else None
        self._http_opener = http_opener or urllib.request.urlopen
        self._lock = threading.RLock()
        self._pending_flows: Dict[str, Dict[str, Any]] = {}
        self._force_select_account: bool = False

        eff_env = self._eff_env()
        self.auth_uri = auth_uri or eff_env.get("PLATODOOM_FILMS_AUTH_URI") or GOOGLE_AUTH_URI
        self.token_uri = token_uri or eff_env.get("PLATODOOM_FILMS_TOKEN_URI") or GOOGLE_TOKEN_URI
        self.revoke_uri = revoke_uri or eff_env.get("PLATODOOM_FILMS_REVOKE_URI") or GOOGLE_REVOKE_URI
        self.drive_api_base = (
            drive_api_base or eff_env.get("PLATODOOM_FILMS_DRIVE_API_BASE") or DRIVE_API_BASE
        ).rstrip("/")

    def _eff_env(self) -> Mapping[str, str]:
        return self.env if self.env is not None else os.environ

    def _expand_user_path(self, raw_path: str) -> Path:
        raw = str(raw_path or "").strip()
        if raw.startswith("~/"):
            return (_resolve_home_dir(self._eff_env()) / raw[2:]).resolve()
        return Path(raw).expanduser().resolve()

    def _read_creds_file(self, path_obj: Path) -> Optional[Dict[str, Any]]:
        if not path_obj.is_file():
            return None
        try:
            raw_obj = json.loads(path_obj.read_text(encoding="utf-8"))
            return _extract_client_from_json_payload(raw_obj)
        except Exception:
            return None

    def resolve_oauth_client_config(self) -> Dict[str, Any]:
        """
        Resolves Desktop OAuth client config in deterministic 4-tier priority order:
          1. Env vars (`PLATODOOM_FILMS_GOOGLE_CLIENT_ID` / `PLATODOOM_GOOGLE_OAUTH_CREDENTIALS`)
          2. User-private `~/.platodoom/config.json` -> `films`
          3. Existing local Desktop OAuth JSON (`~/.mcp-colab/credentials.json` or `auth.google_credentials_path`)
          4. Optional release/community fallback (`PLATODOOM_RELEASE_GOOGLE_CLIENT_ID`)
        """
        eff_env = self._eff_env()

        # Tier 1a: explicit env client_id
        env_cid = str(eff_env.get("PLATODOOM_FILMS_GOOGLE_CLIENT_ID") or "").strip()
        if env_cid:
            return {
                "configured": True,
                "source": "env",
                "client_id": env_cid,
                "client_secret": str(eff_env.get("PLATODOOM_FILMS_GOOGLE_CLIENT_SECRET") or "").strip(),
                "auth_uri": self.auth_uri,
                "token_uri": self.token_uri,
            }

        # Tier 1b: explicit env credentials JSON path
        env_creds_path = str(eff_env.get("PLATODOOM_GOOGLE_OAUTH_CREDENTIALS") or "").strip()
        if env_creds_path:
            parsed = self._read_creds_file(self._expand_user_path(env_creds_path))
            if parsed:
                return {
                    "configured": True,
                    "source": "env_credentials_file",
                    "client_id": parsed["client_id"],
                    "client_secret": parsed["client_secret"],
                    "auth_uri": self.auth_uri if self.auth_uri != GOOGLE_AUTH_URI else (parsed.get("auth_uri") or GOOGLE_AUTH_URI),
                    "token_uri": self.token_uri if self.token_uri != GOOGLE_TOKEN_URI else (parsed.get("token_uri") or GOOGLE_TOKEN_URI),
                }

        # Tier 2: ~/.platodoom/config.json -> films block
        user_cfg = _load_user_cfg(eff_env)
        merged_films: Dict[str, Any] = {}
        if isinstance(self._config_override, dict) and isinstance(self._config_override.get("films"), dict):
            merged_films.update(self._config_override["films"])
        if isinstance(user_cfg.get("films"), dict):
            merged_films.update(user_cfg["films"])

        cfg_cid = str(merged_films.get("oauth_client_id") or "").strip()
        if cfg_cid:
            return {
                "configured": True,
                "source": "user_config",
                "client_id": cfg_cid,
                "client_secret": str(merged_films.get("oauth_client_secret") or "").strip(),
                "auth_uri": self.auth_uri,
                "token_uri": self.token_uri,
            }

        cfg_creds_path = str(merged_films.get("oauth_credentials_path") or "").strip()
        if cfg_creds_path:
            parsed = self._read_creds_file(self._expand_user_path(cfg_creds_path))
            if parsed:
                return {
                    "configured": True,
                    "source": "user_config_credentials_file",
                    "client_id": parsed["client_id"],
                    "client_secret": parsed["client_secret"],
                    "auth_uri": self.auth_uri if self.auth_uri != GOOGLE_AUTH_URI else (parsed.get("auth_uri") or GOOGLE_AUTH_URI),
                    "token_uri": self.token_uri if self.token_uri != GOOGLE_TOKEN_URI else (parsed.get("token_uri") or GOOGLE_TOKEN_URI),
                }

        # Tier 3: ~/.mcp-colab/credentials.json (or config["auth"]["google_credentials_path"])
        auth_block: Dict[str, Any] = {}
        if isinstance(self._config_override, dict) and isinstance(self._config_override.get("auth"), dict):
            auth_block.update(self._config_override["auth"])
        if isinstance(user_cfg.get("auth"), dict):
            auth_block.update(user_cfg["auth"])
        raw_mcp_creds = str(auth_block.get("google_credentials_path") or "~/.mcp-colab/credentials.json").strip()
        parsed_mcp = self._read_creds_file(self._expand_user_path(raw_mcp_creds))
        if parsed_mcp:
            return {
                "configured": True,
                "source": "mcp_colab_credentials",
                "client_id": parsed_mcp["client_id"],
                "client_secret": parsed_mcp["client_secret"],
                "auth_uri": self.auth_uri if self.auth_uri != GOOGLE_AUTH_URI else (parsed_mcp.get("auth_uri") or GOOGLE_AUTH_URI),
                "token_uri": self.token_uri if self.token_uri != GOOGLE_TOKEN_URI else (parsed_mcp.get("token_uri") or GOOGLE_TOKEN_URI),
            }

        # Tier 4: Optional build-time / community release Desktop OAuth client ID
        release_cid = str(eff_env.get("PLATODOOM_RELEASE_GOOGLE_CLIENT_ID") or PLATODOOM_RELEASE_GOOGLE_CLIENT_ID).strip()
        if release_cid:
            return {
                "configured": True,
                "source": "release_default",
                "client_id": release_cid,
                "client_secret": "",
                "auth_uri": self.auth_uri,
                "token_uri": self.token_uri,
            }

        return {
            "configured": False,
            "source": None,
            "client_id": "",
            "client_secret": "",
            "auth_uri": self.auth_uri,
            "token_uri": self.token_uri,
        }

    def save_oauth_client_credentials(self, payload: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Validates and saves Desktop OAuth client credentials atomically to
        `~/.platodoom/config.json` (`0o600`), returning strictly redacted status.
        """
        if not isinstance(payload, Mapping):
            raise FilmsAuthError("INVALID_CLIENT_CONFIG", "Request payload must be a JSON object.")

        if payload.get("credentials_json") is not None:
            extracted = _extract_client_from_json_payload(payload["credentials_json"])
            client_id = extracted["client_id"]
            client_secret = extracted["client_secret"]
        else:
            client_id = str(payload.get("client_id") or "").strip()
            client_secret = str(payload.get("client_secret") or "").strip()
            if not client_id:
                raise FilmsAuthError(
                    "INVALID_CLIENT_CONFIG",
                    "Provide either a Google Cloud Desktop credentials.json or a non-empty Client ID.",
                )

        with self._lock:
            eff_env = self._eff_env()
            cfg = _load_user_cfg(eff_env)
            films_block = cfg.get("films") if isinstance(cfg.get("films"), dict) else {}
            films_block["oauth_client_id"] = client_id
            films_block["oauth_client_secret"] = client_secret or None
            if not films_block.get("refs_root_name"):
                films_block["refs_root_name"] = DEFAULT_REFS_ROOT_NAME
            if not films_block.get("default_conflict_policy"):
                films_block["default_conflict_policy"] = "unique_suffix"
            cfg["films"] = films_block
            _save_user_cfg(cfg, env=eff_env)

        return {
            "ok": True,
            "oauth_client_configured": True,
            "oauth_client_source": "user_config",
            "oauth_client_id_preview": _mask_secret_preview(client_id),
            "auth": self.get_public_auth_status(),
        }

    def _load_token_record(self) -> Optional[Dict[str, Any]]:
        tok_path = resolve_films_token_path(self._eff_env())
        if not tok_path.is_file():
            return None
        try:
            loaded = json.loads(tok_path.read_text(encoding="utf-8"))
            return loaded if isinstance(loaded, dict) else None
        except Exception:
            return None

    def _purge_token_record(self) -> None:
        tok_path = resolve_films_token_path(self._eff_env())
        try:
            if tok_path.exists():
                tok_path.unlink()
        except OSError:
            pass

    def get_signed_in_email(self) -> Optional[str]:
        rec = self._load_token_record()
        if not rec:
            return None
        email = str(rec.get("user_email") or "").strip()
        return email or None

    def get_public_auth_status(self) -> Dict[str, Any]:
        """Returns strictly redacted authentication state (never includes any token or client_secret)."""
        client_cfg = self.resolve_oauth_client_config()
        tok = self._load_token_record()
        authenticated = bool(tok and (tok.get("access_token") or tok.get("refresh_token")))
        expires_at = float(tok.get("expires_at") or 0.0) if tok else 0.0
        return {
            "authenticated": authenticated,
            "user_email": str(tok.get("user_email") or "") if (tok and authenticated) else None,
            "user_name": str(tok.get("user_name") or "") if (tok and authenticated) else None,
            "scope": str(tok.get("scope") or DRIVE_FILE_SCOPE) if (tok and authenticated) else DRIVE_FILE_SCOPE,
            "has_refresh_token": bool(tok and tok.get("refresh_token")),
            "expires_at": expires_at if authenticated else None,
            "oauth_client_configured": bool(client_cfg.get("configured")),
            "oauth_client_source": client_cfg.get("source"),
            "oauth_client_id_preview": _mask_secret_preview(client_cfg.get("client_id")),
            "token_path": str(resolve_films_token_path(self._eff_env())),
        }

    def start_oauth_flow(
        self,
        redirect_uri: str,
        *,
        select_account: bool = False,
        return_ws: Optional[str] = None,
        return_channel: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Starts an RFC 8252 Loopback + PKCE (S256) + CSRF `state` OAuth flow."""
        client_cfg = self.resolve_oauth_client_config()
        if not client_cfg.get("configured"):
            raise FilmsAuthError(
                "OAUTH_CLIENT_MISSING",
                "No Google Desktop OAuth client configured. Open 'Connect Google OAuth Client' to import credentials.json or a Client ID.",
                status_code=400,
            )

        state = secrets.token_urlsafe(32)
        code_verifier, code_challenge = generate_pkce_pair()
        now = time.time()

        with self._lock:
            # Prune stale pending flows
            expired_keys = [
                k for k, v in self._pending_flows.items() if (now - float(v.get("created_at", 0.0))) > OAUTH_STATE_TTL_SECONDS
            ]
            for k in expired_keys:
                self._pending_flows.pop(k, None)
            if len(self._pending_flows) >= 32:
                oldest = sorted(self._pending_flows.items(), key=lambda kv: float(kv[1].get("created_at", 0.0)))[0][0]
                self._pending_flows.pop(oldest, None)

            use_select_account = bool(select_account or self._force_select_account)
            self._pending_flows[state] = {
                "state": state,
                "code_verifier": code_verifier,
                "redirect_uri": str(redirect_uri),
                "created_at": now,
                "select_account": use_select_account,
                "return_ws": str(return_ws or "").strip().lower(),
                "return_channel": str(return_channel or "").strip().lower(),
            }

        prompt_val = "select_account consent" if use_select_account else "consent"
        params = {
            "client_id": client_cfg["client_id"],
            "redirect_uri": str(redirect_uri),
            "response_type": "code",
            "scope": DRIVE_FILE_SCOPE,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",
            "include_granted_scopes": "true",
            "prompt": prompt_val,
        }
        base_auth_uri = str(client_cfg.get("auth_uri") or self.auth_uri)
        sep = "&" if "?" in base_auth_uri else "?"
        auth_url = f"{base_auth_uri}{sep}{urllib.parse.urlencode(params)}"
        return {
            "ok": True,
            "auth_url": auth_url,
            "state": state,
            "scope": DRIVE_FILE_SCOPE,
            "code_challenge_method": "S256",
        }

    def _consume_pending_state(self, state: str) -> Optional[Dict[str, Any]]:
        if not state:
            return None
        with self._lock:
            matched_key: Optional[str] = None
            for k in list(self._pending_flows.keys()):
                if hmac.compare_digest(k, state):
                    matched_key = k
                    break
            if matched_key is None:
                return None
            record = self._pending_flows.pop(matched_key)
        if (time.time() - float(record.get("created_at", 0.0))) > OAUTH_STATE_TTL_SECONDS:
            return None
        return record

    def _http_post_form_json(self, url: str, form_fields: Dict[str, str], *, timeout: float = 20.0) -> Tuple[int, Dict[str, Any]]:
        encoded = urllib.parse.urlencode(form_fields).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            method="POST",
        )
        try:
            with self._http_opener(req, timeout=timeout) as resp:
                status = int(getattr(resp, "status", 200) or 200)
                raw = resp.read().decode("utf-8", errors="replace")
                return status, json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw) if raw.strip() else {}
            except Exception:
                parsed = {"error": f"http_{err.code}", "error_description": raw[:300]}
            return int(err.code), parsed
        except Exception as exc:
            raise FilmsAuthError("TOKEN_EXCHANGE_FAILED", f"Could not reach Google OAuth endpoint: {exc}", status_code=503) from exc

    def _fetch_drive_about_user(self, access_token: str) -> Dict[str, Any]:
        url = f"{self.drive_api_base}/about?fields=user(emailAddress,displayName,photoLink)"
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with self._http_opener(req, timeout=15.0) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                data = json.loads(raw) if raw.strip() else {}
                user = data.get("user") if isinstance(data.get("user"), dict) else {}
                return {
                    "email": str(user.get("emailAddress") or "").strip(),
                    "name": str(user.get("displayName") or "").strip(),
                    "photo_link": str(user.get("photoLink") or "").strip(),
                }
        except Exception:
            return {"email": "", "name": "", "photo_link": ""}

    def complete_oauth_callback(self, query_params: Mapping[str, str]) -> Dict[str, Any]:
        """
        Validates loopback callback `state`, handles user cancellation (`error=access_denied`),
        completes PKCE token exchange, fetches signed-in Drive user profile, and persists token (`0o600`).
        """
        err_param = str(query_params.get("error") or "").strip()
        state_param = str(query_params.get("state") or "").strip()
        if err_param:
            self._consume_pending_state(state_param)
            desc = str(query_params.get("error_description") or "").strip()
            msg = "Google sign-in was cancelled or denied. Click Sign in with Google to try again."
            if desc:
                msg = f"{msg} ({desc})"
            return {
                "ok": False,
                "cancelled": True,
                "error": err_param,
                "message": msg,
                "auth": self.get_public_auth_status(),
            }

        pending = self._consume_pending_state(state_param)
        if not pending:
            raise FilmsAuthError(
                "STATE_MISMATCH",
                "Invalid, mismatched, or expired OAuth state parameter. Restart Sign in with Google.",
                status_code=400,
            )

        code_param = str(query_params.get("code") or "").strip()
        if not code_param:
            raise FilmsAuthError("MISSING_AUTH_CODE", "OAuth callback is missing authorization code.", status_code=400)

        client_cfg = self.resolve_oauth_client_config()
        if not client_cfg.get("configured"):
            raise FilmsAuthError("OAUTH_CLIENT_MISSING", "Google Desktop OAuth client is no longer configured.", status_code=400)

        form_fields: Dict[str, str] = {
            "code": code_param,
            "client_id": client_cfg["client_id"],
            "redirect_uri": str(pending["redirect_uri"]),
            "grant_type": "authorization_code",
            "code_verifier": str(pending["code_verifier"]),
        }
        if client_cfg.get("client_secret"):
            form_fields["client_secret"] = client_cfg["client_secret"]

        token_url = str(client_cfg.get("token_uri") or self.token_uri)
        status, body = self._http_post_form_json(token_url, form_fields)
        if status >= 400 or not body.get("access_token"):
            err_code = str(body.get("error") or f"http_{status}")
            err_desc = str(body.get("error_description") or "Token exchange rejected by Google OAuth.")
            raise FilmsAuthError("TOKEN_EXCHANGE_FAILED", f"{err_code}: {err_desc}", status_code=400)

        access_token = str(body["access_token"])
        expires_in = max(60, int(body.get("expires_in") or 3600))
        refresh_token = str(body.get("refresh_token") or "").strip()
        scope = str(body.get("scope") or DRIVE_FILE_SCOPE)
        user_info = self._fetch_drive_about_user(access_token)

        with self._lock:
            existing = self._load_token_record() or {}
            existing_email = str(existing.get("user_email") or "").strip().lower()
            existing_scopes = set(str(existing.get("scope") or "").split())
            existing_has_write = bool(
                existing_scopes & {"https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"}
            )
            new_email = user_info.get("email", "").strip().lower()
            if not refresh_token and existing.get("refresh_token") and existing_has_write:
                if not new_email or not existing_email or new_email == existing_email:
                    refresh_token = str(existing["refresh_token"])

            now = time.time()
            record: Dict[str, Any] = {
                "version": 1,
                "access_token": access_token,
                "refresh_token": refresh_token or None,
                "token_type": str(body.get("token_type") or "Bearer"),
                "scope": scope,
                "expires_in": expires_in,
                "expires_at": now + expires_in,
                "obtained_at": now,
                "user_email": user_info.get("email") or existing.get("user_email") or "",
                "user_name": user_info.get("name") or existing.get("user_name") or "",
                "oauth_client_id": client_cfg["client_id"],
            }
            tok_path = resolve_films_token_path(self._eff_env())
            _atomic_write_json_0600(tok_path, record)
            try:
                from platodoom.films_colab import _clear_drive_token_failure

                _clear_drive_token_failure(tok_path)
            except Exception:
                pass
            self._force_select_account = False

        return {
            "ok": True,
            "cancelled": False,
            "return_ws": str(pending.get("return_ws") or "").strip().lower(),
            "return_channel": str(pending.get("return_channel") or "").strip().lower(),
            "auth": self.get_public_auth_status(),
        }

    def _refresh_access_token(self, token_data: Dict[str, Any]) -> str:
        refresh_token = str(token_data.get("refresh_token") or "").strip()
        if not refresh_token:
            self._purge_token_record()
            raise FilmsAuthError(
                "AUTH_EXPIRED",
                "Google session expired — click Sign in with Google to reconnect.",
                status_code=401,
            )

        client_cfg = self.resolve_oauth_client_config()
        client_id = str(client_cfg.get("client_id") or token_data.get("oauth_client_id") or "").strip()
        if not client_id:
            self._purge_token_record()
            raise FilmsAuthError(
                "AUTH_EXPIRED",
                "Google session expired and OAuth client is missing — reconnect in Studio.",
                status_code=401,
            )

        form_fields: Dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        }
        if client_cfg.get("client_secret"):
            form_fields["client_secret"] = client_cfg["client_secret"]

        token_url = str(client_cfg.get("token_uri") or self.token_uri)
        status, body = self._http_post_form_json(token_url, form_fields)
        err_code = str(body.get("error") or "").strip().lower()
        if status in (400, 401) or err_code in ("invalid_grant", "unauthorized_client", "invalid_client"):
            self._purge_token_record()
            raise FilmsAuthError(
                "AUTH_EXPIRED",
                "Google session expired — click Sign in with Google to reconnect.",
                status_code=401,
            )
        if status >= 400 or not body.get("access_token"):
            raise FilmsAuthError(
                "TOKEN_REFRESH_FAILED",
                f"Failed to refresh Google access token (HTTP {status}).",
                status_code=503,
            )

        now = time.time()
        expires_in = max(60, int(body.get("expires_in") or 3600))
        updated = dict(token_data)
        updated["access_token"] = str(body["access_token"])
        if body.get("refresh_token"):
            updated["refresh_token"] = str(body["refresh_token"])
        updated["expires_in"] = expires_in
        updated["expires_at"] = now + expires_in
        updated["refreshed_at"] = now
        _atomic_write_json_0600(resolve_films_token_path(self._eff_env()), updated)
        return str(updated["access_token"])

    def get_valid_access_token(self, *, force_refresh: bool = False) -> str:
        """Returns a valid OAuth access token, refreshing proactively within 60 seconds of expiry."""
        with self._lock:
            token_data = self._load_token_record()
            if not token_data:
                raise FilmsAuthError(
                    "AUTH_REQUIRED",
                    "Not signed into Google Drive. Click Sign in with Google.",
                    status_code=401,
                )
            access_token = str(token_data.get("access_token") or "").strip()
            expires_at = float(token_data.get("expires_at") or 0.0)
            if force_refresh or not access_token or (expires_at - time.time()) <= PROACTIVE_REFRESH_MARGIN_SECONDS:
                return self._refresh_access_token(token_data)
            return access_token

    def purge_invalid_session(self) -> None:
        with self._lock:
            self._purge_token_record()

    def sign_out(self, *, revoke_remote: bool = False) -> Dict[str, Any]:
        """Clears local token storage and forces Google account chooser on next sign-in."""
        with self._lock:
            tok = self._load_token_record()
            if revoke_remote and tok:
                raw_tok = str(tok.get("refresh_token") or tok.get("access_token") or "").strip()
                if raw_tok:
                    try:
                        self._http_post_form_json(self.revoke_uri, {"token": raw_tok}, timeout=8.0)
                    except Exception:
                        pass
            self._purge_token_record()
            self._force_select_account = True
        return {
            "ok": True,
            "signed_out": True,
            "auth": self.get_public_auth_status(),
        }


# ---------------------------------------------------------------------------
# Bounded 64 MiB Thumbnail LRU Cache
# ---------------------------------------------------------------------------
class ThumbnailLRUCache:
    """Thread-safe LRU cache capped strictly at `max_bytes` (64 MiB) and `max_items` (512)."""

    def __init__(
        self,
        max_bytes: int = THUMBNAIL_CACHE_MAX_BYTES,
        max_items: int = THUMBNAIL_CACHE_MAX_ITEMS,
    ) -> None:
        self.max_bytes = int(max_bytes)
        self.max_items = int(max_items)
        self._lock = threading.RLock()
        self._entries: "OrderedDict[Tuple[str, str, str], Tuple[bytes, str]]" = OrderedDict()
        self._total_bytes: int = 0

    def get(self, key: Tuple[str, str, str]) -> Optional[Tuple[bytes, str]]:
        with self._lock:
            val = self._entries.get(key)
            if val is None:
                return None
            self._entries.move_to_end(key)
            return val

    def put(self, key: Tuple[str, str, str], data: bytes, mime_type: str) -> None:
        size = len(data)
        if size <= 0 or size > MAX_SINGLE_THUMBNAIL_CACHE_BYTES or size > self.max_bytes:
            return
        with self._lock:
            if key in self._entries:
                old_data, _ = self._entries.pop(key)
                self._total_bytes -= len(old_data)
            while self._entries and (
                self._total_bytes + size > self.max_bytes or len(self._entries) >= self.max_items
            ):
                _, (evicted_data, _) = self._entries.popitem(last=False)
                self._total_bytes -= len(evicted_data)
            self._entries[key] = (data, mime_type)
            self._total_bytes += size

    def invalidate_file(self, file_id: str) -> None:
        with self._lock:
            doomed = [k for k in self._entries if k[1] == file_id]
            for k in doomed:
                old_data, _ = self._entries.pop(k)
                self._total_bytes -= len(old_data)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._total_bytes = 0

    @property
    def total_bytes(self) -> int:
        with self._lock:
            return self._total_bytes

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


# ---------------------------------------------------------------------------
# Google Drive API v3 Reference Library Client
# ---------------------------------------------------------------------------
def _escape_drive_query_literal(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


def _infer_mime_from_bytes(data: bytes, fallback: str = "application/octet-stream") -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data.startswith(b"fLaC"):
        return "audio/flac"
    if data.startswith(b"OggS"):
        return "audio/ogg"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "audio/mp4"
    if data.startswith(b"ID3") or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    return fallback


class FilmsDriveClient:
    """
    Google Drive API v3 client managing app-owned `<RefsRoot>/{people,scenes,assets}` folders,
    multipart/resumable uploads with bounded concurrency (`<= 3`), bounded exponential backoff
    (`<= 3` on 429/5xx), deterministic duplicate-filename handling, move, trash, and LRU thumbnails.
    """

    def __init__(
        self,
        auth_manager: FilmsAuthManager,
        *,
        env: Optional[Mapping[str, str]] = None,
        http_opener: Optional[Callable[..., Any]] = None,
        drive_api_base: Optional[str] = None,
        drive_upload_api_base: Optional[str] = None,
        retry_base_delay: float = 0.25,
    ) -> None:
        self.auth_manager = auth_manager
        self.env: Optional[Dict[str, str]] = dict(env) if env is not None else auth_manager.env
        self._http_opener = http_opener or auth_manager._http_opener
        eff_env = self._eff_env()
        self.drive_api_base = (
            drive_api_base or eff_env.get("PLATODOOM_FILMS_DRIVE_API_BASE") or auth_manager.drive_api_base or DRIVE_API_BASE
        ).rstrip("/")
        self.drive_upload_api_base = (
            drive_upload_api_base or eff_env.get("PLATODOOM_FILMS_DRIVE_UPLOAD_API_BASE") or DRIVE_UPLOAD_API_BASE
        ).rstrip("/")
        self._retry_base_delay = max(0.0, float(retry_base_delay))
        self._folder_lock = threading.RLock()
        self._upload_semaphore = threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS)
        self.thumbnail_cache = ThumbnailLRUCache()

    def _eff_env(self) -> Mapping[str, str]:
        return self.env if self.env is not None else os.environ

    def get_configured_refs_root_name(self) -> str:
        eff_env = self._eff_env()
        env_override = str(eff_env.get("PLATODOOM_REFS_ROOT_NAME") or "").strip()
        if env_override:
            try:
                return sanitize_refs_root_name(env_override)
            except FilmsValidationError:
                pass
        cfg = _load_user_cfg(eff_env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), dict) else {}
        raw = str(films_block.get("refs_root_name") or DEFAULT_REFS_ROOT_NAME).strip()
        try:
            return sanitize_refs_root_name(raw)
        except FilmsValidationError:
            return DEFAULT_REFS_ROOT_NAME

    def set_configured_refs_root_name(self, folder_name: str) -> str:
        clean_name = sanitize_refs_root_name(folder_name)
        eff_env = self._eff_env()
        cfg = _load_user_cfg(eff_env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), dict) else {}
        films_block["refs_root_name"] = clean_name
        cfg["films"] = films_block
        _save_user_cfg(cfg, env=eff_env)
        return clean_name

    def get_default_conflict_policy(self) -> str:
        cfg = _load_user_cfg(self._eff_env())
        films_block = cfg.get("films") if isinstance(cfg.get("films"), dict) else {}
        policy = str(films_block.get("default_conflict_policy") or "unique_suffix").strip().lower()
        return policy if policy in _CONFLICT_POLICIES else "unique_suffix"

    def _load_folders_cache(self) -> Dict[str, Any]:
        p = resolve_films_folders_cache_path(self._eff_env())
        if not p.is_file():
            return {}
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            return loaded if isinstance(loaded, dict) else {}
        except Exception:
            return {}

    def _save_folders_cache(self, data: Dict[str, Any]) -> None:
        _atomic_write_json_0600(resolve_films_folders_cache_path(self._eff_env()), data)

    def get_cached_folders_summary(self, refs_root_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        user_email = self.auth_manager.get_signed_in_email()
        if not user_email:
            return None
        root_name = sanitize_refs_root_name(refs_root_name or self.get_configured_refs_root_name())
        cache = self._load_folders_cache()
        entry = cache.get(f"{user_email}::{root_name}")
        return entry if isinstance(entry, dict) else None

    def _drive_request(
        self,
        method: str,
        url: str,
        *,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: float = 30.0,
        expect_json: bool = True,
    ) -> Tuple[int, Dict[str, str], Any]:
        """
        Executes an authenticated Google Drive API v3 HTTP call with:
          - Single reactive token refresh on HTTP 401 (purging token if refresh fails)
          - Bounded exponential backoff (`<= MAX_TRANSIENT_RETRIES`) strictly on HTTP 429 / 5xx
          - Fail-fast diagnostics on quota exceeded (`403`), not found (`404`), or network error
        """
        refreshed_after_401 = False
        attempt = 0
        while True:
            token = self.auth_manager.get_valid_access_token(force_refresh=refreshed_after_401 and attempt == 0)
            req_headers = {"Authorization": f"Bearer {token}"}
            if headers:
                req_headers.update(headers)
            req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
            try:
                with self._http_opener(req, timeout=timeout) as resp:
                    status = int(getattr(resp, "status", 200) or 200)
                    resp_headers = {k.lower(): v for k, v in getattr(resp, "headers", {}).items()}
                    raw_body = resp.read()
                    if expect_json:
                        parsed = json.loads(raw_body.decode("utf-8", errors="replace")) if raw_body else {}
                        return status, resp_headers, parsed
                    return status, resp_headers, raw_body
            except urllib.error.HTTPError as err:
                status = int(err.code)
                err_raw = err.read().decode("utf-8", errors="replace")
                try:
                    err_json = json.loads(err_raw) if err_raw.strip() else {}
                except Exception:
                    err_json = {}

                if status == 401:
                    if not refreshed_after_401:
                        refreshed_after_401 = True
                        attempt = 0
                        continue
                    self.auth_manager.purge_invalid_session()
                    raise FilmsAuthError(
                        "AUTH_EXPIRED",
                        "Google session expired — click Sign in with Google to reconnect.",
                        status_code=401,
                    ) from err

                if (status == 429 or 500 <= status < 600) and attempt < MAX_TRANSIENT_RETRIES - 1:
                    delay = self._retry_base_delay * (2 ** attempt)
                    if delay > 0:
                        time.sleep(delay)
                    attempt += 1
                    continue

                if status == 429:
                    raise FilmsDriveError(
                        "DRIVE_RATE_LIMITED",
                        "Google Drive API rate limit exceeded after retries. Wait a moment and retry.",
                        status_code=429,
                    ) from err

                err_str = json.dumps(err_json) if err_json else err_raw
                if status == 403 and ("storageQuotaExceeded" in err_str or "quotaExceeded" in err_str):
                    raise FilmsDriveError(
                        "DRIVE_QUOTA_EXCEEDED",
                        "Google Drive storage quota is full. Free up Drive space and retry.",
                        status_code=403,
                    ) from err
                if status == 404:
                    raise FilmsDriveError(
                        "DRIVE_NOT_FOUND",
                        "Requested Google Drive file or folder was not found.",
                        status_code=404,
                    ) from err

                msg = (
                    (err_json.get("error") or {}).get("message")
                    if isinstance(err_json.get("error"), dict)
                    else str(err_json.get("error") or err_raw[:240] or f"HTTP {status}")
                )
                raise FilmsDriveError(
                    "DRIVE_API_ERROR",
                    f"Google Drive API error (HTTP {status}): {msg}",
                    status_code=status if 400 <= status < 600 else 502,
                ) from err
            except FilmsError:
                raise
            except Exception as exc:
                raise FilmsDriveError(
                    "DRIVE_NETWORK_ERROR",
                    f"Network error contacting Google Drive: {exc}",
                    status_code=503,
                ) from exc

    def _resolve_video_cache_dir(self) -> Path:
        cache_dir = _resolve_plato_home(self._eff_env()) / "cache" / "films_videos"
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            os.chmod(str(cache_dir), 0o700)
        except OSError:
            pass
        return cache_dir

    def _safe_video_cache_key(self, file_id: str) -> str:
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(file_id or "").strip())[:120] or "unknown"

    def _save_local_video_cache(
        self,
        file_id: str,
        metadata: Mapping[str, Any],
        thumbnail_jpeg: Optional[bytes] = None,
    ) -> None:
        if not file_id:
            return
        cache_dir = self._resolve_video_cache_dir()
        key = self._safe_video_cache_key(file_id)
        meta_clean = {
            k: metadata.get(k)
            for k in (
                "width",
                "height",
                "duration_sec",
                "fps",
                "has_audio",
                "aspect_ratio",
                "estimated_24fps_frames",
                "estimated_dimensions",
                "estimated_window_count",
                "long_clip_warning",
                "format",
                "modified_time",
            )
            if metadata.get(k) is not None
        }
        try:
            _atomic_write_json_0600(cache_dir / f"{key}.json", meta_clean)
        except Exception:
            pass
        if thumbnail_jpeg and len(thumbnail_jpeg) >= 64:
            thumb_path = cache_dir / f"{key}.jpg"
            try:
                fd, tmp_name = tempfile.mkstemp(prefix=f".{key}.", suffix=".jpg.tmp", dir=str(cache_dir))
                try:
                    os.fchmod(fd, 0o600)
                except OSError:
                    pass
                with os.fdopen(fd, "wb") as fh:
                    fh.write(thumbnail_jpeg)
                os.replace(tmp_name, str(thumb_path))
                try:
                    os.chmod(str(thumb_path), 0o600)
                except OSError:
                    pass
            except Exception:
                pass

    def _load_local_video_meta(self, file_id: str) -> Optional[Dict[str, Any]]:
        if not file_id:
            return None
        key = self._safe_video_cache_key(file_id)
        p = self._resolve_video_cache_dir() / f"{key}.json"
        if not p.is_file():
            return None
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def _load_local_video_thumb(self, file_id: str) -> Optional[bytes]:
        if not file_id:
            return None
        key = self._safe_video_cache_key(file_id)
        p = self._resolve_video_cache_dir() / f"{key}.jpg"
        if not p.is_file():
            return None
        try:
            raw = p.read_bytes()
            return raw if len(raw) >= 64 else None
        except Exception:
            return None

    def _drive_resumable_put_chunk(
        self,
        session_uri: str,
        *,
        chunk: bytes,
        start_byte: int,
        total_bytes: int,
        mime_type: str,
        timeout: float = 120.0,
    ) -> Tuple[int, Dict[str, str], Optional[Dict[str, Any]]]:
        """Uploads a single chunk (`<= 8 MiB`) to a Google Drive resumable session URI, handling HTTP 308 Resume Incomplete."""
        end_byte = start_byte + len(chunk) - 1
        content_range = f"bytes {start_byte}-{end_byte}/{total_bytes}"
        refreshed_after_401 = False
        attempt = 0
        while True:
            token = self.auth_manager.get_valid_access_token(force_refresh=refreshed_after_401 and attempt == 0)
            req_headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": mime_type,
                "Content-Length": str(len(chunk)),
                "Content-Range": content_range,
            }
            req = urllib.request.Request(session_uri, data=chunk, headers=req_headers, method="PUT")
            try:
                with self._http_opener(req, timeout=timeout) as resp:
                    status = int(getattr(resp, "status", 200) or 200)
                    resp_headers = {k.lower(): v for k, v in getattr(resp, "headers", {}).items()}
                    raw_body = resp.read()
                    parsed = json.loads(raw_body.decode("utf-8", errors="replace")) if raw_body.strip() else None
                    return status, resp_headers, parsed
            except urllib.error.HTTPError as err:
                status = int(err.code)
                resp_headers = {k.lower(): v for k, v in getattr(err, "headers", {}).items()}
                if status == 308:
                    try:
                        err.read()
                    except Exception:
                        pass
                    return 308, resp_headers, None
                err_raw = err.read().decode("utf-8", errors="replace")
                if status == 401 and not refreshed_after_401:
                    refreshed_after_401 = True
                    attempt = 0
                    continue
                if (status == 429 or 500 <= status < 600) and attempt < MAX_TRANSIENT_RETRIES - 1:
                    delay = self._retry_base_delay * (2 ** attempt)
                    if delay > 0:
                        time.sleep(delay)
                    attempt += 1
                    continue
                raise FilmsDriveError(
                    "DRIVE_RESUMABLE_CHUNK_ERROR",
                    f"Google Drive resumable chunk upload failed (HTTP {status} on {content_range}): {err_raw[:240]}",
                    status_code=status if 400 <= status < 600 else 502,
                ) from err
            except FilmsError:
                raise
            except Exception as exc:
                raise FilmsDriveError(
                    "DRIVE_NETWORK_ERROR",
                    f"Network error during chunked Drive upload ({content_range}): {exc}",
                    status_code=503,
                ) from exc

    def _verify_folder_id(
        self,
        folder_id: str,
        expected_name: str,
        expected_parent_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if not folder_id:
            return None
        url = f"{self.drive_api_base}/files/{urllib.parse.quote(folder_id, safe='')}?fields=id,name,mimeType,trashed,webViewLink,parents"
        try:
            _, _, meta = self._drive_request("GET", url)
        except FilmsDriveError as exc:
            if exc.code == "DRIVE_NOT_FOUND" or exc.status_code == 404:
                return None
            raise
        if not isinstance(meta, dict):
            return None
        if meta.get("trashed") is True:
            return None
        if meta.get("mimeType") != "application/vnd.google-apps.folder":
            return None
        if str(meta.get("name") or "") != expected_name:
            return None
        if expected_parent_id and expected_parent_id != "root":
            parents = meta.get("parents")
            if isinstance(parents, list) and expected_parent_id not in parents:
                return None
        return {
            "id": str(meta["id"]),
            "name": str(meta.get("name") or expected_name),
            "web_view_link": str(meta.get("webViewLink") or f"https://drive.google.com/drive/folders/{meta['id']}"),
        }

    def _find_or_create_folder(self, name: str, parent_id: str) -> Dict[str, Any]:
        q = (
            f"name = '{_escape_drive_query_literal(name)}' and "
            "mimeType = 'application/vnd.google-apps.folder' and "
            f"'{_escape_drive_query_literal(parent_id)}' in parents and "
            "trashed = false"
        )
        params = urllib.parse.urlencode({"q": q, "fields": "files(id,name,webViewLink)", "pageSize": 5})
        _, _, res = self._drive_request("GET", f"{self.drive_api_base}/files?{params}")
        files = res.get("files") if isinstance(res, dict) else []
        if files:
            first = files[0]
            fid = str(first["id"])
            return {
                "id": fid,
                "name": str(first.get("name") or name),
                "web_view_link": str(first.get("webViewLink") or f"https://drive.google.com/drive/folders/{fid}"),
            }

        payload = json.dumps(
            {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id],
            }
        ).encode("utf-8")
        _, _, created = self._drive_request(
            "POST",
            f"{self.drive_api_base}/files?fields=id,name,webViewLink",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        fid = str(created["id"])
        return {
            "id": fid,
            "name": str(created.get("name") or name),
            "web_view_link": str(created.get("webViewLink") or f"https://drive.google.com/drive/folders/{fid}"),
        }

    def ensure_reference_folders(
        self,
        refs_root_name: Optional[str] = None,
        *,
        include_videos: bool = False,
        include_voices: bool = False,
        include_asset_subfolders: bool = False,
    ) -> Dict[str, Any]:
        """
        Synchronized, idempotent provisioning of `<RefsRoot>/{people,scenes,assets}`
        (plus `<RefsRoot>/videos` when `include_videos=True`, `<RefsRoot>/voices` when
        `include_voices=True`, and `<RefsRoot>/assets/{props,weapons,vehicles}` when
        `include_asset_subfolders=True`) per signed-in Google account. Never creates duplicate
        folders under concurrency and preserves Spec 877's 4-folder invariant (`root + people + scenes + assets`)
        whenever `include_videos=False`, `include_voices=False`, and `include_asset_subfolders=False`.
        """
        asset_sub_names = ("props", "weapons", "vehicles")
        with self._folder_lock:
            root_name = sanitize_refs_root_name(refs_root_name or self.get_configured_refs_root_name())
            # Ensure valid token before accessing/provisioning Drive
            self.auth_manager.get_valid_access_token()
            user_email = self.auth_manager.get_signed_in_email() or "default"
            cache_key = f"{user_email}::{root_name}"
            cache = self._load_folders_cache()
            cached_entry = cache.get(cache_key) if isinstance(cache.get(cache_key), dict) else {}

            # Verify or resolve/create root folder
            root_info = self._verify_folder_id(str(cached_entry.get("root_folder_id") or ""), root_name)
            if root_info is None:
                root_info = self._find_or_create_folder(root_name, "root")
            root_id = root_info["id"]

            cached_cats = cached_entry.get("categories") if isinstance(cached_entry.get("categories"), dict) else {}
            cats_out: Dict[str, Dict[str, str]] = {}
            cats_list: List[str] = list(VALID_REF_CATEGORIES)
            if include_videos:
                cats_list.append("videos")
            if include_voices:
                cats_list.append("voices")
            cats_to_provision: Tuple[str, ...] = tuple(cats_list)
            for cat in cats_to_provision:
                cat_cached_id = ""
                if isinstance(cached_cats.get(cat), dict):
                    cat_cached_id = str(cached_cats[cat].get("id") or "")
                cat_info = self._verify_folder_id(cat_cached_id, cat, expected_parent_id=root_id)
                if cat_info is None:
                    cat_info = self._find_or_create_folder(cat, root_id)
                cats_out[cat] = {
                    "id": cat_info["id"],
                    "name": cat,
                    "web_view_link": cat_info["web_view_link"],
                }

            # Preserve already-provisioned `videos` and `voices` folders in cache without creating them implicitly
            for opt_cat, opt_enabled in (("videos", include_videos), ("voices", include_voices)):
                if not opt_enabled and isinstance(cached_cats.get(opt_cat), dict):
                    opt_cached_id = str(cached_cats[opt_cat].get("id") or "")
                    opt_info = self._verify_folder_id(opt_cached_id, opt_cat, expected_parent_id=root_id)
                    if opt_info is not None:
                        cats_out[opt_cat] = {
                            "id": opt_info["id"],
                            "name": opt_cat,
                            "web_view_link": opt_info["web_view_link"],
                        }

            cached_asset_subs = (
                cached_entry.get("asset_subfolders")
                if isinstance(cached_entry.get("asset_subfolders"), dict)
                else {}
            )
            asset_subs_out: Dict[str, Dict[str, str]] = {}
            assets_id = cats_out["assets"]["id"]
            if include_asset_subfolders:
                for sub_name in asset_sub_names:
                    sub_cached_id = ""
                    if isinstance(cached_asset_subs.get(sub_name), dict):
                        sub_cached_id = str(cached_asset_subs[sub_name].get("id") or "")
                    sub_info = self._verify_folder_id(sub_cached_id, sub_name, expected_parent_id=assets_id)
                    if sub_info is None:
                        sub_info = self._find_or_create_folder(sub_name, assets_id)
                    asset_subs_out[sub_name] = {
                        "id": sub_info["id"],
                        "name": sub_name,
                        "web_view_link": sub_info["web_view_link"],
                    }
            elif cached_asset_subs:
                for sub_name in asset_sub_names:
                    if isinstance(cached_asset_subs.get(sub_name), dict):
                        sub_cached_id = str(cached_asset_subs[sub_name].get("id") or "")
                        sub_info = self._verify_folder_id(sub_cached_id, sub_name, expected_parent_id=assets_id)
                        if sub_info is not None:
                            asset_subs_out[sub_name] = {
                                "id": sub_info["id"],
                                "name": sub_name,
                                "web_view_link": sub_info["web_view_link"],
                            }

            result: Dict[str, Any] = {
                "refs_root_name": root_name,
                "user_email": user_email,
                "root_folder_id": root_id,
                "root_web_link": root_info["web_view_link"],
                "categories": cats_out,
                "verified_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            if asset_subs_out:
                result["asset_subfolders"] = asset_subs_out
            cache[cache_key] = result
            self._save_folders_cache(cache)
            return result

    def ensure_asset_subfolder(
        self,
        subfolder: str,
        *,
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, str]:
        """Idempotently provisions `<RefsRoot>/assets/<subfolder>` for props, weapons, or vehicles."""
        sub = str(subfolder or "").strip().lower()
        if sub not in ("props", "weapons", "vehicles"):
            raise FilmsValidationError(
                "INVALID_ASSET_SUBFOLDER",
                f"Invalid asset subfolder '{subfolder}'. Choose one of: props, weapons, vehicles.",
                status_code=400,
                details={"subfolder": sub, "valid_subfolders": ["props", "weapons", "vehicles"]},
            )
        with self._folder_lock:
            folders = self.ensure_reference_folders(refs_root_name)
            assets_id = folders["categories"]["assets"]["id"]
            existing_subs = folders.get("asset_subfolders") if isinstance(folders.get("asset_subfolders"), dict) else {}
            cached_id = str((existing_subs.get(sub) or {}).get("id") or "") if isinstance(existing_subs.get(sub), dict) else ""
            sub_info = self._verify_folder_id(cached_id, sub, expected_parent_id=assets_id)
            if sub_info is None:
                sub_info = self._find_or_create_folder(sub, assets_id)
            out_entry = {
                "id": sub_info["id"],
                "name": sub,
                "web_view_link": sub_info["web_view_link"],
            }
            cache_key = f"{folders['user_email']}::{folders['refs_root_name']}"
            cache = self._load_folders_cache()
            entry = cache.get(cache_key) if isinstance(cache.get(cache_key), dict) else dict(folders)
            subs_map = dict(entry.get("asset_subfolders") or {})
            subs_map[sub] = out_entry
            entry["asset_subfolders"] = subs_map
            cache[cache_key] = entry
            self._save_folders_cache(cache)
            return out_entry

    def _format_drive_file_item(
        self,
        raw: Mapping[str, Any],
        category: str,
        *,
        asset_subfolder: Optional[str] = None,
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        fid = str(raw.get("id") or "")
        fname = str(raw.get("name") or "")
        mtime = str(raw.get("modifiedTime") or "")
        raw_mime = str(raw.get("mimeType") or "")
        is_video = category == "videos" or raw_mime.startswith("video/")
        is_voice = category == "voices" or ((not is_video) and raw_mime.startswith("audio/"))
        img_meta = raw.get("imageMediaMetadata") if isinstance(raw.get("imageMediaMetadata"), dict) else {}
        vid_meta = raw.get("videoMediaMetadata") if isinstance(raw.get("videoMediaMetadata"), dict) else {}
        width = int(img_meta.get("width") or vid_meta.get("width") or 0) or None
        height = int(img_meta.get("height") or vid_meta.get("height") or 0) or None
        duration_sec: Optional[float] = None
        if vid_meta.get("durationMillis") not in (None, ""):
            try:
                d_ms = float(vid_meta["durationMillis"])
                if d_ms > 0:
                    duration_sec = round(d_ms / 1000.0, 3)
            except (TypeError, ValueError):
                duration_sec = None

        short_edge = min(width, height) if (width and height) else None
        advisories: List[str] = []
        if (not is_video) and (not is_voice) and short_edge is not None and short_edge < 768:
            advisories.append(f"Short edge {short_edge}px < 768px")

        ext_lower = os.path.splitext(fname)[1].lower()
        voice_ext_mime = {
            ".wav": "audio/wav",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".flac": "audio/flac",
            ".ogg": "audio/ogg",
        }
        default_mime = (
            ("video/quicktime" if ext_lower == ".mov" else "video/mp4")
            if is_video
            else (voice_ext_mime.get(ext_lower, "audio/wav") if is_voice else "image/png")
        )
        media_kind = "video" if is_video else ("audio" if is_voice else "image")
        item: Dict[str, Any] = {
            "id": fid,
            "name": fname,
            "category": category,
            "media_kind": media_kind,
            "size_bytes": int(raw.get("size") or 0),
            "mime_type": raw_mime or default_mime,
            "modified_time": mtime,
            "width": width,
            "height": height,
            "short_edge_warning": bool((not is_video) and (not is_voice) and short_edge is not None and short_edge < 768),
            "advisories": advisories,
            "thumbnail_url": (
                None
                if is_voice
                else f"/api/files/{urllib.parse.quote(fid, safe='')}/thumbnail?v={urllib.parse.quote(mtime, safe='')}"
            ),
            "web_view_link": str(raw.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
        }
        root = refs_root_name or DEFAULT_REFS_ROOT_NAME
        if category == "assets":
            sub_to_kind = {"props": "prop", "weapons": "weapon", "vehicles": "vehicle"}
            norm_sub = str(asset_subfolder or "").strip().lower()
            eff_sub = norm_sub if norm_sub in sub_to_kind else "props"
            kind = sub_to_kind[eff_sub]
            stem = os.path.splitext(fname)[0]
            clean_lbl = re.sub(r"[_\-]+", " ", stem)
            clean_lbl = re.sub(r"\s+", " ", clean_lbl).strip() or kind
            item["asset_subfolder"] = eff_sub
            item["kind"] = kind
            item["asset_label"] = clean_lbl
            item["drive_rel_path"] = (
                f"{root}/assets/{norm_sub}/{fname}"
                if norm_sub in sub_to_kind
                else f"{root}/assets/{fname}"
            )
        elif category == "people":
            item["kind"] = "person"
            item["drive_rel_path"] = f"{root}/people/{fname}"
        elif category == "voices" or is_voice:
            stem = os.path.splitext(fname)[0]
            clean_lbl = re.sub(r"[_\-]+", " ", stem)
            clean_lbl = re.sub(r"\s+", " ", clean_lbl).strip() or "voice"
            item["kind"] = "voice"
            item["voice_label"] = clean_lbl
            item["format"] = ext_lower.lstrip(".").upper() or "AUDIO"
            item["media_url"] = f"/api/files/{urllib.parse.quote(fid, safe='')}/media?v={urllib.parse.quote(mtime, safe='')}"
            item["drive_rel_path"] = f"{root}/voices/{fname}"
        elif category == "videos" or is_video:
            local_meta = self._load_local_video_meta(fid) or {}
            eff_w = local_meta.get("width") or width
            eff_h = local_meta.get("height") or height
            eff_dur = local_meta.get("duration_sec") or duration_sec
            item["kind"] = "video"
            item["format"] = str(local_meta.get("format") or (ext_lower.lstrip(".").upper() or "MP4"))
            item["width"] = eff_w
            item["height"] = eff_h
            item["duration_sec"] = eff_dur
            item["fps"] = local_meta.get("fps")
            item["has_audio"] = local_meta.get("has_audio")
            item["media_url"] = f"/api/files/{urllib.parse.quote(fid, safe='')}/media?v={urllib.parse.quote(mtime, safe='')}"
            item["drive_rel_path"] = f"{root}/videos/{fname}"
            if raw.get("thumbnailLink"):
                item["drive_thumbnail_link"] = str(raw["thumbnailLink"])
            try:
                from platodoom.character_swap import compute_video_relay_estimates

                est = compute_video_relay_estimates(width=eff_w, height=eff_h, duration_sec=eff_dur)
                item["aspect_ratio"] = local_meta.get("aspect_ratio") or est["aspect_ratio"]
                item["estimated_24fps_frames"] = local_meta.get("estimated_24fps_frames") or est["estimated_24fps_frames"]
                item["estimated_dimensions"] = local_meta.get("estimated_dimensions") or est["estimated_dimensions"]
                item["estimated_window_count"] = local_meta.get("estimated_window_count") or est["estimated_window_count"]
                item["long_clip_warning"] = bool(local_meta.get("long_clip_warning") or est["long_clip_warning"])
                if est["advisories"]:
                    item["advisories"] = list(dict.fromkeys([*item["advisories"], *est["advisories"]]))
            except Exception:
                pass
        elif category == "scenes":
            item["drive_rel_path"] = f"{root}/scenes/{fname}"
        return item

    def list_category_references(
        self,
        category: Optional[str] = None,
        *,
        refs_root_name: Optional[str] = None,
        include_videos: bool = False,
        include_voices: bool = False,
        include_asset_subfolders: bool = False,
    ) -> Dict[str, Any]:
        """
        Lists Drive references grouped into `people`, `scenes`, `assets` (plus `videos` and/or
        `voices` when requested or already present). Discovers existing `voices/` and
        `assets/{props,weapons,vehicles}` folders read-only without creating new folders unless
        explicitly requested on upload, preserving Spec 877's 4-folder baseline invariant.
        """
        req_cat = str(category or "").strip().lower()
        if req_cat and req_cat != "all" and req_cat not in VALID_STUDIO_CATEGORIES:
            raise FilmsValidationError(
                "INVALID_CATEGORY",
                f"Invalid category '{category}'. Use people, scenes, assets, videos, or voices.",
            )

        need_videos = bool(include_videos or req_cat == "videos")
        want_voices = bool(include_voices or req_cat == "voices")
        folders = self.ensure_reference_folders(
            refs_root_name,
            include_videos=need_videos,
            include_voices=False,
            include_asset_subfolders=bool(include_asset_subfolders),
        )
        # Discover existing `<RefsRoot>/voices/` folder read-only without creating it during GET
        if want_voices and "voices" not in (folders.get("categories") or {}):
            vq = (
                f"name = 'voices' and '{_escape_drive_query_literal(folders['root_folder_id'])}' in parents and "
                "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
            )
            vparams = urllib.parse.urlencode({"q": vq, "fields": "files(id,name,webViewLink)", "pageSize": 5})
            try:
                _, _, vresp = self._drive_request("GET", f"{self.drive_api_base}/files?{vparams}")
                vfiles = vresp.get("files") or []
                if vfiles:
                    vfid = str(vfiles[0].get("id") or "")
                    if vfid:
                        folders["categories"]["voices"] = {
                            "id": vfid,
                            "name": "voices",
                            "web_view_link": str(
                                vfiles[0].get("webViewLink")
                                or f"https://drive.google.com/drive/folders/{vfid}"
                            ),
                        }
            except Exception:
                pass

        has_videos_folder = "videos" in (folders.get("categories") or {})
        has_voices_folder = "voices" in (folders.get("categories") or {})
        active_list: List[str] = list(VALID_REF_CATEGORIES)
        if need_videos or has_videos_folder:
            active_list.append("videos")
        if want_voices or has_voices_folder:
            active_list.append("voices")
        active_cats: Tuple[str, ...] = tuple(active_list)
        target_cats = (req_cat,) if req_cat in VALID_STUDIO_CATEGORIES else active_cats
        parent_to_cat: Dict[str, str] = {
            folders["categories"][c]["id"]: c for c in target_cats if c in folders["categories"]
        }
        parent_to_asset_sub: Dict[str, str] = {}

        # Discover existing props/weapons/vehicles folders under assets/ read-only when listing assets
        if "assets" in target_cats and "assets" in folders["categories"]:
            assets_fid = folders["categories"]["assets"]["id"]
            known_subs = folders.get("asset_subfolders") if isinstance(folders.get("asset_subfolders"), dict) else {}
            for sub_name, sub_meta in known_subs.items():
                if sub_name in ("props", "weapons", "vehicles") and isinstance(sub_meta, dict) and sub_meta.get("id"):
                    parent_to_cat[str(sub_meta["id"])] = "assets"
                    parent_to_asset_sub[str(sub_meta["id"])] = sub_name
            if len(parent_to_asset_sub) < 3:
                sub_q = (
                    f"'{_escape_drive_query_literal(assets_fid)}' in parents and "
                    "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                )
                sub_params = urllib.parse.urlencode({"q": sub_q, "fields": "files(id,name)", "pageSize": 20})
                try:
                    _, _, sub_resp = self._drive_request("GET", f"{self.drive_api_base}/files?{sub_params}")
                    for sf in (sub_resp.get("files") or []):
                        sname = str(sf.get("name") or "").strip().lower()
                        sfid = str(sf.get("id") or "")
                        if sname in ("props", "weapons", "vehicles") and sfid:
                            parent_to_cat[sfid] = "assets"
                            parent_to_asset_sub[sfid] = sname
                except Exception:
                    pass

        grouped: Dict[str, List[Dict[str, Any]]] = {c: [] for c in active_cats}
        asset_subfolders_grouped: Dict[str, List[Dict[str, Any]]] = {
            "props": [],
            "weapons": [],
            "vehicles": [],
        }
        refs_root = str(folders.get("refs_root_name") or DEFAULT_REFS_ROOT_NAME)
        if parent_to_cat:
            parent_clauses = " or ".join(f"'{_escape_drive_query_literal(pid)}' in parents" for pid in parent_to_cat)
            query = (
                f"({parent_clauses}) and trashed = false and "
                "mimeType != 'application/vnd.google-apps.folder'"
            )
            page_token: Optional[str] = None
            for _ in range(10):
                params: Dict[str, Any] = {
                    "q": query,
                    "pageSize": 200,
                    "orderBy": "modifiedTime desc",
                    "fields": "nextPageToken,files(id,name,size,mimeType,modifiedTime,parents,webViewLink,thumbnailLink,imageMediaMetadata(width,height),videoMediaMetadata(width,height,durationMillis))",
                }
                if page_token:
                    params["pageToken"] = page_token
                _, _, resp_data = self._drive_request("GET", f"{self.drive_api_base}/files?{urllib.parse.urlencode(params)}")
                for raw_item in (resp_data.get("files") or []):
                    parents = raw_item.get("parents") or []
                    matched_parent = next((p for p in parents if p in parent_to_cat), None)
                    if matched_parent:
                        matched_cat = parent_to_cat[matched_parent]
                        matched_sub = parent_to_asset_sub.get(matched_parent)
                        formatted = self._format_drive_file_item(
                            raw_item,
                            matched_cat,
                            asset_subfolder=matched_sub,
                            refs_root_name=refs_root,
                        )
                        grouped[matched_cat].append(formatted)
                        if matched_cat == "assets":
                            eff_sub = str(formatted.get("asset_subfolder") or "props")
                            if eff_sub in asset_subfolders_grouped:
                                asset_subfolders_grouped[eff_sub].append(formatted)
                page_token = resp_data.get("nextPageToken")
                if not page_token:
                    break

        counts = {c: len(grouped[c]) for c in active_cats}
        counts["total"] = sum(counts.values())
        return {
            "ok": True,
            "refs_root_name": refs_root,
            "root_folder_id": folders["root_folder_id"],
            "root_web_link": folders["root_web_link"],
            "folders": folders,
            "categories": grouped,
            "asset_subfolders": asset_subfolders_grouped,
            "counts": counts,
        }

    def resolve_upload_collision(
        self,
        category_folder_id: str,
        filename: str,
        conflict_policy: str = "unique_suffix",
    ) -> Dict[str, Any]:
        """Deterministically resolves duplicate filenames inside a single category folder."""
        policy = str(conflict_policy or "unique_suffix").strip().lower()
        if policy not in _CONFLICT_POLICIES:
            raise FilmsValidationError("INVALID_CONFLICT_POLICY", f"Unsupported conflict_policy '{conflict_policy}'.")

        q = (
            f"'{_escape_drive_query_literal(category_folder_id)}' in parents and "
            "trashed = false and mimeType != 'application/vnd.google-apps.folder'"
        )
        params = urllib.parse.urlencode({"q": q, "fields": "files(id,name)", "pageSize": 200})
        _, _, resp_data = self._drive_request("GET", f"{self.drive_api_base}/files?{params}")
        existing_files = resp_data.get("files") or []

        exact_match: Optional[Dict[str, Any]] = None
        existing_names_lower: set[str] = set()
        for item in existing_files:
            iname = str(item.get("name") or "")
            existing_names_lower.add(iname.lower())
            if iname == filename or (exact_match is None and iname.lower() == filename.lower()):
                exact_match = item

        if exact_match is None:
            return {
                "mode": "create",
                "target_name": filename,
                "existing_file_id": None,
                "collision_detected": False,
            }

        existing_id = str(exact_match["id"])
        if policy == "ask":
            raise FilmsDriveError(
                "DUPLICATE_CONFLICT",
                f"A file named '{filename}' already exists in this category.",
                status_code=409,
                details={"filename": filename, "existing_file_id": existing_id},
            )
        if policy == "replace":
            return {
                "mode": "replace",
                "target_name": filename,
                "existing_file_id": existing_id,
                "collision_detected": True,
            }

        # unique_suffix: deterministic <stem>_2.<ext>, <stem>_3.<ext>, ...
        stem, ext = os.path.splitext(filename)
        suffix_num = 2
        while True:
            cand = f"{stem}_{suffix_num}{ext}"
            if cand.lower() not in existing_names_lower:
                return {
                    "mode": "create",
                    "target_name": cand,
                    "existing_file_id": None,
                    "collision_detected": True,
                }
            suffix_num += 1

    def upload_reference_image(
        self,
        *,
        category: str,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
        subfolder: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Validates image magic bytes/dimensions locally, resolves duplicates, and uploads to
        Google Drive using multipart (`<= 5 MiB`) or resumable (`> 5 MiB`) with semaphore `<= 3`.
        Supports optional `subfolder` (`props` | `weapons` | `vehicles`) strictly when `category == "assets"`.
        """
        cat = str(category or "").strip().lower()
        if cat not in VALID_REF_CATEGORIES:
            raise FilmsValidationError("INVALID_CATEGORY", f"Category must be one of {VALID_REF_CATEGORIES}; got {category!r}.")

        sub_norm = str(subfolder or "").strip().lower() or None
        if sub_norm is not None:
            if cat != "assets":
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"Asset subfolder '{sub_norm}' is only valid for category 'assets' (got '{cat}').",
                    status_code=400,
                )
            if sub_norm not in ("props", "weapons", "vehicles"):
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"Invalid asset subfolder '{subfolder}'. Choose one of: props, weapons, vehicles.",
                    status_code=400,
                )

        # Fail fast before acquiring upload slot or making any network call
        inspection = inspect_image_payload(data, filename)
        clean_name = inspection["filename"]
        mime_type = inspection["mime_type"]
        raw_bytes = bytes(data)

        with self._upload_semaphore:
            folders = self.ensure_reference_folders(refs_root_name)
            if cat == "assets" and sub_norm is not None:
                sub_info = self.ensure_asset_subfolder(sub_norm, refs_root_name=refs_root_name)
                cat_folder_id = sub_info["id"]
            else:
                cat_folder_id = folders["categories"][cat]["id"]
            collision = self.resolve_upload_collision(cat_folder_id, clean_name, conflict_policy)
            target_name = collision["target_name"]
            existing_id = collision["existing_file_id"]
            fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink,imageMediaMetadata(width,height)"

            if len(raw_bytes) <= MULTIPART_THRESHOLD_BYTES:
                if collision["mode"] == "replace" and existing_id:
                    transport = "media_patch"
                    url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self._drive_request(
                        "PATCH",
                        url,
                        data=raw_bytes,
                        headers={"Content-Type": mime_type},
                        timeout=60.0,
                    )
                else:
                    transport = "multipart"
                    boundary = f"platodoom_films_{secrets.token_hex(12)}"
                    meta_bytes = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")
                    body = (
                        f"--{boundary}\r\n"
                        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                    ).encode("utf-8") + meta_bytes + (
                        f"\r\n--{boundary}\r\n"
                        f"Content-Type: {mime_type}\r\n\r\n"
                    ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                    url = f"{self.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    _, _, uploaded = self._drive_request(
                        "POST",
                        url,
                        data=body,
                        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                        timeout=60.0,
                    )
            else:
                transport = "resumable"
                if collision["mode"] == "replace" and existing_id:
                    init_method = "PATCH"
                    init_url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps({"name": target_name, "mimeType": mime_type}).encode("utf-8")
                else:
                    init_method = "POST"
                    init_url = f"{self.drive_upload_api_base}/files?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    init_meta = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")

                _, init_headers, _ = self._drive_request(
                    init_method,
                    init_url,
                    data=init_meta,
                    headers={
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(len(raw_bytes)),
                    },
                    timeout=30.0,
                    expect_json=False,
                )
                session_uri = init_headers.get("location")
                if not session_uri:
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_INIT_FAILED",
                        "Google Drive resumable upload initiation did not return a Location session URI.",
                        status_code=502,
                    )
                if session_uri.startswith("/"):
                    parsed_base = urllib.parse.urlsplit(self.drive_upload_api_base)
                    session_uri = f"{parsed_base.scheme}://{parsed_base.netloc}{session_uri}"

                _, _, uploaded = self._drive_request(
                    "PUT",
                    session_uri,
                    data=raw_bytes,
                    headers={
                        "Content-Type": mime_type,
                        "Content-Length": str(len(raw_bytes)),
                    },
                    timeout=180.0,
                    expect_json=True,
                )

            item = self._format_drive_file_item(
                uploaded,
                cat,
                asset_subfolder=sub_norm,
                refs_root_name=folders["refs_root_name"],
            )
            item["width"] = item["width"] or inspection["width"]
            item["height"] = item["height"] or inspection["height"]
            item["size_bytes"] = item["size_bytes"] or inspection["size_bytes"]
            item["short_edge_warning"] = inspection["short_edge_warning"]
            item["is_grayscale"] = inspection["is_grayscale"]
            item["advisories"] = list(inspection["advisories"])
            item["transport"] = transport
            item["conflict_resolution_mode"] = collision["mode"]
            item["collision_detected"] = collision["collision_detected"]

            account_key = self.auth_manager.get_signed_in_email() or "default"
            self.thumbnail_cache.invalidate_file(item["id"])
            self.thumbnail_cache.put((account_key, item["id"], item["modified_time"]), raw_bytes, mime_type)
            return {"ok": True, "file": item, **item}

    def upload_reference_video_from_path(
        self,
        *,
        file_path: Path | str,
        filename: str,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fail-fast local validation (magic bytes + local `ffprobe` + first-frame JPEG thumbnail),
        provisions `<RefsRoot>/videos/`, resolves duplicate filenames, and uploads to Google Drive:
          - `<= 5 MiB`: multipart upload
          - `> 5 MiB`: chunked resumable upload in `8 MiB` chunks (<= 8 MiB RAM per active upload)
        Bounded concurrency (`<= 3`). Never enters the orthographic pipeline.
        """
        from platodoom.character_swap import inspect_video_file_with_ffprobe

        path_obj = Path(file_path)
        inspection = inspect_video_file_with_ffprobe(path_obj, filename, extract_thumbnail=True)
        clean_name = inspection["filename"]
        mime_type = inspection["mime_type"]
        total_bytes = int(inspection["size_bytes"])
        thumb_jpeg: Optional[bytes] = inspection.pop("thumbnail_jpeg", None)

        with self._upload_semaphore:
            folders = self.ensure_reference_folders(refs_root_name, include_videos=True)
            cat_folder_id = folders["categories"]["videos"]["id"]
            collision = self.resolve_upload_collision(cat_folder_id, clean_name, conflict_policy)
            target_name = collision["target_name"]
            existing_id = collision["existing_file_id"]
            fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink,thumbnailLink,videoMediaMetadata(width,height,durationMillis)"

            if total_bytes <= MULTIPART_THRESHOLD_BYTES:
                raw_bytes = path_obj.read_bytes()
                if collision["mode"] == "replace" and existing_id:
                    transport = "media_patch"
                    url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self._drive_request(
                        "PATCH",
                        url,
                        data=raw_bytes,
                        headers={"Content-Type": mime_type},
                        timeout=120.0,
                    )
                else:
                    transport = "multipart"
                    boundary = f"platodoom_films_vid_{secrets.token_hex(12)}"
                    meta_bytes = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")
                    body = (
                        f"--{boundary}\r\n"
                        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                    ).encode("utf-8") + meta_bytes + (
                        f"\r\n--{boundary}\r\n"
                        f"Content-Type: {mime_type}\r\n\r\n"
                    ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                    url = f"{self.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    _, _, uploaded = self._drive_request(
                        "POST",
                        url,
                        data=body,
                        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                        timeout=120.0,
                    )
            else:
                transport = "resumable_chunked"
                if collision["mode"] == "replace" and existing_id:
                    init_method = "PATCH"
                    init_url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps({"name": target_name, "mimeType": mime_type}).encode("utf-8")
                else:
                    init_method = "POST"
                    init_url = f"{self.drive_upload_api_base}/files?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    init_meta = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")

                _, init_headers, _ = self._drive_request(
                    init_method,
                    init_url,
                    data=init_meta,
                    headers={
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(total_bytes),
                    },
                    timeout=30.0,
                    expect_json=False,
                )
                session_uri = init_headers.get("location")
                if not session_uri:
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_INIT_FAILED",
                        "Google Drive resumable upload initiation did not return a Location session URI.",
                        status_code=502,
                    )
                if session_uri.startswith("/"):
                    parsed_base = urllib.parse.urlsplit(self.drive_upload_api_base)
                    session_uri = f"{parsed_base.scheme}://{parsed_base.netloc}{session_uri}"

                uploaded = None
                offset = 0
                with path_obj.open("rb") as fh:
                    while offset < total_bytes:
                        fh.seek(offset)
                        chunk = fh.read(RESUMABLE_CHUNK_BYTES)
                        if not chunk:
                            break
                        st_code, st_headers, parsed = self._drive_resumable_put_chunk(
                            session_uri,
                            chunk=chunk,
                            start_byte=offset,
                            total_bytes=total_bytes,
                            mime_type=mime_type,
                            timeout=180.0,
                        )
                        if st_code in (200, 201) and isinstance(parsed, dict):
                            uploaded = parsed
                            break
                        if st_code == 308:
                            rng = st_headers.get("range") or ""
                            m_rng = re.search(r"bytes=0-(\d+)", rng)
                            if m_rng:
                                offset = int(m_rng.group(1)) + 1
                            else:
                                offset += len(chunk)
                            continue
                        raise FilmsDriveError(
                            "DRIVE_RESUMABLE_FAILED",
                            f"Unexpected HTTP {st_code} during chunked resumable upload.",
                            status_code=502,
                        )
                if not isinstance(uploaded, dict):
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_FAILED",
                        "Google Drive resumable upload completed without returning file metadata.",
                        status_code=502,
                    )

            fid = str(uploaded.get("id") or "")
            mtime = str(uploaded.get("modifiedTime") or "")
            cache_meta = dict(inspection)
            cache_meta["modified_time"] = mtime
            self._save_local_video_cache(fid, cache_meta, thumbnail_jpeg=thumb_jpeg)

            if thumb_jpeg and fid:
                account_key = self.auth_manager.get_signed_in_email() or "default"
                self.thumbnail_cache.invalidate_file(fid)
                self.thumbnail_cache.put((account_key, fid, mtime), thumb_jpeg, "image/jpeg")

            item = self._format_drive_file_item(uploaded, "videos", refs_root_name=folders["refs_root_name"])
            item["size_bytes"] = item["size_bytes"] or total_bytes
            item["transport"] = transport
            item["conflict_resolution_mode"] = collision["mode"]
            item["collision_detected"] = collision["collision_detected"]
            item["format"] = inspection["format"]
            item["width"] = inspection["width"]
            item["height"] = inspection["height"]
            item["duration_sec"] = inspection["duration_sec"]
            item["fps"] = inspection["fps"]
            item["has_audio"] = inspection["has_audio"]
            item["aspect_ratio"] = inspection["aspect_ratio"]
            item["estimated_24fps_frames"] = inspection["estimated_24fps_frames"]
            item["estimated_dimensions"] = inspection["estimated_dimensions"]
            item["estimated_window_count"] = inspection["estimated_window_count"]
            item["long_clip_warning"] = inspection["long_clip_warning"]
            item["advisories"] = list(inspection["advisories"])
            return {"ok": True, "file": item, **item}

    def upload_reference_video(
        self,
        *,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Spools `data` to a `0o600` temp file and delegates to `upload_reference_video_from_path()`
        so every video upload gets uniform magic-byte + `ffprobe` validation, first-frame JPEG
        thumbnail extraction, and `8 MiB` chunked resumable Drive transport.
        """
        if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
            raise FilmsValidationError("EMPTY_FILE", "Video file is empty (0 bytes).")
        suffix = os.path.splitext(filename or "video.mp4")[1].lower()
        if suffix not in (".mp4", ".mov"):
            suffix = ".bin"
        fd, tmp_name = tempfile.mkstemp(prefix="platodoom_vid_", suffix=suffix)
        tmp_path = Path(tmp_name)
        try:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            with os.fdopen(fd, "wb") as fh:
                fh.write(bytes(data))
            return self.upload_reference_video_from_path(
                file_path=tmp_path,
                filename=filename,
                conflict_policy=conflict_policy,
                refs_root_name=refs_root_name,
            )
        finally:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass

    def upload_reference_voice(
        self,
        *,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Validates voice timbre reference audio (`.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`,
        2–15s, <= 25 MiB) locally via `inspect_voice_audio_payload()`, lazily provisions
        `<RefsRoot>/voices/`, resolves duplicates, and uploads to Google Drive with bounded
        concurrency (`<= 3`).
        """
        from platodoom.channels import inspect_voice_audio_payload

        inspection = inspect_voice_audio_payload(data, filename)
        clean_name = inspection["filename"]
        mime_type = inspection["mime_type"]
        raw_bytes = bytes(data)

        with self._upload_semaphore:
            folders = self.ensure_reference_folders(refs_root_name, include_voices=True)
            cat_folder_id = folders["categories"]["voices"]["id"]
            collision = self.resolve_upload_collision(cat_folder_id, clean_name, conflict_policy)
            target_name = collision["target_name"]
            existing_id = collision["existing_file_id"]
            fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink"

            if len(raw_bytes) <= MULTIPART_THRESHOLD_BYTES:
                if collision["mode"] == "replace" and existing_id:
                    transport = "media_patch"
                    url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self._drive_request(
                        "PATCH",
                        url,
                        data=raw_bytes,
                        headers={"Content-Type": mime_type},
                        timeout=90.0,
                    )
                else:
                    transport = "multipart"
                    boundary = f"platodoom_films_voice_{secrets.token_hex(12)}"
                    meta_bytes = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")
                    body = (
                        f"--{boundary}\r\n"
                        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                    ).encode("utf-8") + meta_bytes + (
                        f"\r\n--{boundary}\r\n"
                        f"Content-Type: {mime_type}\r\n\r\n"
                    ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                    url = f"{self.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    _, _, uploaded = self._drive_request(
                        "POST",
                        url,
                        data=body,
                        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                        timeout=90.0,
                    )
            else:
                transport = "resumable"
                if collision["mode"] == "replace" and existing_id:
                    init_method = "PATCH"
                    init_url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps({"name": target_name, "mimeType": mime_type}).encode("utf-8")
                else:
                    init_method = "POST"
                    init_url = f"{self.drive_upload_api_base}/files?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    init_meta = json.dumps(
                        {"name": target_name, "parents": [cat_folder_id], "mimeType": mime_type}
                    ).encode("utf-8")

                _, init_headers, _ = self._drive_request(
                    init_method,
                    init_url,
                    data=init_meta,
                    headers={
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(len(raw_bytes)),
                    },
                    timeout=30.0,
                    expect_json=False,
                )
                session_uri = init_headers.get("location")
                if not session_uri:
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_INIT_FAILED",
                        "Google Drive resumable upload initiation did not return a Location session URI.",
                        status_code=502,
                    )
                if session_uri.startswith("/"):
                    parsed_base = urllib.parse.urlsplit(self.drive_upload_api_base)
                    session_uri = f"{parsed_base.scheme}://{parsed_base.netloc}{session_uri}"

                _, _, uploaded = self._drive_request(
                    "PUT",
                    session_uri,
                    data=raw_bytes,
                    headers={
                        "Content-Type": mime_type,
                        "Content-Length": str(len(raw_bytes)),
                    },
                    timeout=180.0,
                    expect_json=True,
                )

            item = self._format_drive_file_item(uploaded, "voices", refs_root_name=folders["refs_root_name"])
            item["size_bytes"] = item["size_bytes"] or inspection["size_bytes"]
            item["format"] = inspection["format"]
            item["duration_sec"] = inspection.get("duration_sec")
            item["sample_rate"] = inspection.get("sample_rate")
            item["channels"] = inspection.get("channels")
            item["advisories"] = list(inspection.get("advisories") or [])
            item["transport"] = transport
            item["conflict_resolution_mode"] = collision["mode"]
            item["collision_detected"] = collision["collision_detected"]
            return {"ok": True, "file": item, **item}

    def get_file_media_bytes(self, file_id: str, *, fallback_mime: str = "audio/mpeg") -> Tuple[bytes, str]:
        """Proxies raw Drive audio/media bytes for small files."""
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"
        _, resp_headers, raw_data = self._drive_request("GET", url, timeout=45.0, expect_json=False)
        content_type = str(resp_headers.get("content-type") or "").split(";")[0].strip()
        if content_type and content_type != "application/octet-stream":
            return raw_data, content_type
        return raw_data, _infer_mime_from_bytes(raw_data, fallback_mime)

    def stream_file_media_to_handler(
        self,
        file_id: str,
        handler: BaseHTTPRequestHandler,
        *,
        method: str = "GET",
        range_header: Optional[str] = None,
        fallback_mime: str = "video/mp4",
    ) -> None:
        """
        Streamed HTTP `HEAD` + `Range` / `206 Partial Content` pass-through for smooth HTML5
        `<video>` / `<audio>` playback and seeking without buffering large MP4 files into RAM.
        """
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")

        # 1. HEAD: query lightweight Drive metadata only (zero media download)
        if method.upper() == "HEAD":
            meta_url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields=id,name,size,mimeType"
            _, _, meta = self._drive_request("GET", meta_url, timeout=20.0)
            size_val = int(meta.get("size") or 0)
            fname = str(meta.get("name") or "").lower()
            ct = str(meta.get("mimeType") or "").strip()
            if not ct or ct == "application/octet-stream":
                if fname.endswith(".mov"):
                    ct = "video/quicktime"
                elif fname.endswith(".mp4"):
                    ct = "video/mp4"
                elif fname.endswith(".wav"):
                    ct = "audio/wav"
                elif fname.endswith(".mp3"):
                    ct = "audio/mpeg"
                else:
                    ct = fallback_mime
            handler.send_response(200)
            handler.send_header("Content-Type", ct)
            if size_val > 0:
                handler.send_header("Content-Length", str(size_val))
            handler.send_header("Accept-Ranges", "bytes")
            handler.send_header("Cache-Control", "private, max-age=300")
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("X-Frame-Options", "DENY")
            handler.send_header("Referrer-Policy", "no-referrer")
            handler.end_headers()
            return

        # 2. GET: streamed Range / 206 pass-through directly from Drive to client socket
        media_url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"
        refreshed_after_401 = False
        while True:
            token = self.auth_manager.get_valid_access_token(force_refresh=refreshed_after_401)
            req_headers: Dict[str, str] = {"Authorization": f"Bearer {token}"}
            if range_header and str(range_header).strip():
                req_headers["Range"] = str(range_header).strip()
            req = urllib.request.Request(media_url, headers=req_headers, method="GET")
            try:
                with self._http_opener(req, timeout=60.0) as resp:
                    up_status = int(getattr(resp, "status", 200) or 200)
                    up_headers = {k.lower(): v for k, v in getattr(resp, "headers", {}).items()}
                    ct = str(up_headers.get("content-type") or "").split(";")[0].strip()
                    if not ct or ct == "application/octet-stream":
                        ct = fallback_mime
                    handler.send_response(up_status)
                    handler.send_header("Content-Type", ct)
                    if up_headers.get("content-length"):
                        handler.send_header("Content-Length", str(up_headers["content-length"]))
                    if up_headers.get("content-range"):
                        handler.send_header("Content-Range", str(up_headers["content-range"]))
                    handler.send_header("Accept-Ranges", "bytes")
                    handler.send_header("Cache-Control", "private, max-age=300")
                    handler.send_header("X-Content-Type-Options", "nosniff")
                    handler.send_header("X-Frame-Options", "DENY")
                    handler.send_header("Referrer-Policy", "no-referrer")
                    handler.end_headers()
                    try:
                        while True:
                            chunk = resp.read(MEDIA_PROXY_CHUNK_BYTES)
                            if not chunk:
                                break
                            handler.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                        # Browser cancelled mid-range during video scrub/seek — normal behavior
                        pass
                    return
            except urllib.error.HTTPError as err:
                status = int(err.code)
                if status == 401 and not refreshed_after_401:
                    try:
                        err.read()
                    except Exception:
                        pass
                    refreshed_after_401 = True
                    continue
                err_raw = err.read().decode("utf-8", errors="replace")
                if status == 416:
                    up_cr = err.headers.get("Content-Range") if err.headers else None
                    handler.send_response(416)
                    if up_cr:
                        handler.send_header("Content-Range", str(up_cr))
                    handler.send_header("Content-Length", "0")
                    handler.end_headers()
                    return
                if status == 404:
                    raise FilmsDriveError("DRIVE_NOT_FOUND", "Requested Google Drive media file was not found.", status_code=404) from err
                raise FilmsDriveError(
                    "DRIVE_MEDIA_ERROR",
                    f"Google Drive media stream error (HTTP {status}): {err_raw[:200]}",
                    status_code=status if 400 <= status < 600 else 502,
                ) from err
            except FilmsError:
                raise
            except Exception as exc:
                raise FilmsDriveError(
                    "DRIVE_NETWORK_ERROR",
                    f"Network error streaming Google Drive media: {exc}",
                    status_code=503,
                ) from exc

    def get_file_metadata(self, file_id: str) -> Dict[str, Any]:
        """Fetches lightweight Drive metadata for a single file (zero media download)."""
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink,trashed"
        url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields={urllib.parse.quote(fields_q, safe='(),')}"
        _, _, meta = self._drive_request("GET", url, timeout=25.0)
        if not isinstance(meta, dict) or not meta.get("id"):
            raise FilmsDriveError("DRIVE_NOT_FOUND", "Requested Google Drive file was not found.", status_code=404)
        if bool(meta.get("trashed")):
            raise FilmsDriveError("DRIVE_NOT_FOUND", "Requested Google Drive file is in the trash.", status_code=404)
        return meta

    def download_file_to_path(
        self,
        file_id: str,
        dst_path: Path | str,
        *,
        max_bytes: int = MAX_VIDEO_UPLOAD_FILE_BYTES,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        """
        Streams a Google Drive file directly to `dst_path` (0o600) in 256 KiB chunks
        without buffering large MP4s into RAM. Proactively retries once on HTTP 401.
        """
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        target = Path(dst_path).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        media_url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"

        refreshed_after_401 = False
        attempt = 0
        while True:
            token = self.auth_manager.get_valid_access_token(force_refresh=refreshed_after_401)
            req = urllib.request.Request(media_url, headers={"Authorization": f"Bearer {token}"}, method="GET")
            try:
                with self._http_opener(req, timeout=180.0) as resp:
                    up_headers = {k.lower(): v for k, v in getattr(resp, "headers", {}).items()}
                    total_hint = int(up_headers.get("content-length") or 0)
                    if total_hint > max_bytes:
                        raise FilmsValidationError(
                            "FILE_TOO_LARGE",
                            f"Drive video ({total_hint / (1024 * 1024):.1f} MiB) exceeds maximum {max_bytes // (1024 * 1024)} MiB limit.",
                            status_code=413,
                        )
                    written = 0
                    fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    try:
                        try:
                            os.fchmod(fd, 0o600)
                        except OSError:
                            pass
                        with os.fdopen(fd, "wb") as fh:
                            while True:
                                chunk = resp.read(STREAM_IO_CHUNK_BYTES)
                                if not chunk:
                                    break
                                written += len(chunk)
                                if written > max_bytes:
                                    raise FilmsValidationError(
                                        "FILE_TOO_LARGE",
                                        f"Drive video exceeded maximum {max_bytes // (1024 * 1024)} MiB limit during download.",
                                        status_code=413,
                                    )
                                fh.write(chunk)
                                if progress_cb:
                                    progress_cb(written, total_hint)
                    except Exception:
                        try:
                            if target.exists():
                                target.unlink()
                        except OSError:
                            pass
                        raise
                    if written <= 0:
                        try:
                            if target.exists():
                                target.unlink()
                        except OSError:
                            pass
                        raise FilmsValidationError("EMPTY_FILE", "Downloaded Drive video is empty (0 bytes).")
                    return {"path": str(target), "size_bytes": written}
            except urllib.error.HTTPError as err:
                status = int(err.code)
                if status == 401 and not refreshed_after_401:
                    try:
                        err.read()
                    except Exception:
                        pass
                    refreshed_after_401 = True
                    continue
                if status in (429, 500, 502, 503, 504) and attempt < MAX_TRANSIENT_RETRIES:
                    attempt += 1
                    try:
                        err.read()
                    except Exception:
                        pass
                    time.sleep(0.6 * (2 ** (attempt - 1)))
                    continue
                err_raw = err.read().decode("utf-8", errors="replace")
                if status == 404:
                    raise FilmsDriveError("DRIVE_NOT_FOUND", "Google Drive video was not found.", status_code=404) from err
                raise FilmsDriveError(
                    "DRIVE_DOWNLOAD_ERROR",
                    f"Google Drive download failed (HTTP {status}): {err_raw[:200]}",
                    status_code=status if 400 <= status < 600 else 502,
                ) from err
            except FilmsError:
                raise
            except Exception as exc:
                if attempt < MAX_TRANSIENT_RETRIES:
                    attempt += 1
                    time.sleep(0.6 * (2 ** (attempt - 1)))
                    continue
                raise FilmsDriveError(
                    "DRIVE_NETWORK_ERROR",
                    f"Network error downloading Google Drive video: {exc}",
                    status_code=503,
                ) from exc

    def upload_video_to_folder_from_path(
        self,
        *,
        folder_id: str,
        file_path: Path | str,
        filename: str,
        conflict_policy: str = "unique_suffix",
    ) -> Dict[str, Any]:
        """
        Uploads a validated local `.mp4` video directly into an arbitrary Google Drive `folder_id`
        (such as an episode folder, swap job folder, or `videos/` folder) using multipart (`<= 5 MiB`)
        or 8 MiB chunked resumable upload (`> 5 MiB`), strictly non-destructive by default.
        """
        parent_id = str(folder_id or "").strip()
        if not parent_id:
            raise FilmsValidationError("MISSING_PARENT_FOLDER", "Target Google Drive folder_id is required.")
        path_obj = Path(file_path).expanduser().resolve()
        if not path_obj.is_file() or path_obj.stat().st_size <= 0:
            raise FilmsValidationError("EMPTY_FILE", f"Video file '{filename}' is missing or empty.")
        total_bytes = int(path_obj.stat().st_size)
        if total_bytes > MAX_VIDEO_UPLOAD_FILE_BYTES:
            raise FilmsValidationError(
                "FILE_TOO_LARGE",
                f"Video '{filename}' exceeds {MAX_VIDEO_UPLOAD_FILE_BYTES // (1024 * 1024)} MiB maximum.",
                status_code=413,
            )

        mime_type = "video/mp4"
        fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink,thumbnailLink,videoMediaMetadata(width,height,durationMillis)"

        with self._upload_semaphore:
            collision = self.resolve_upload_collision(parent_id, filename, conflict_policy)
            target_name = collision["target_name"]
            existing_id = collision["existing_file_id"]

            if total_bytes <= MULTIPART_THRESHOLD_BYTES:
                raw_bytes = path_obj.read_bytes()
                if collision["mode"] == "replace" and existing_id:
                    url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self._drive_request(
                        "PATCH",
                        url,
                        data=raw_bytes,
                        headers={"Content-Type": mime_type},
                        timeout=120.0,
                    )
                else:
                    boundary = f"platodoom_wm_vid_{secrets.token_hex(12)}"
                    meta_bytes = json.dumps(
                        {"name": target_name, "parents": [parent_id], "mimeType": mime_type}
                    ).encode("utf-8")
                    body = (
                        f"--{boundary}\r\n"
                        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                    ).encode("utf-8") + meta_bytes + (
                        f"\r\n--{boundary}\r\n"
                        f"Content-Type: {mime_type}\r\n\r\n"
                    ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                    url = f"{self.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    _, _, uploaded = self._drive_request(
                        "POST",
                        url,
                        data=body,
                        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                        timeout=120.0,
                    )
            else:
                if collision["mode"] == "replace" and existing_id:
                    init_method = "PATCH"
                    init_url = (
                        f"{self.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps({"name": target_name, "mimeType": mime_type}).encode("utf-8")
                else:
                    init_method = "POST"
                    init_url = f"{self.drive_upload_api_base}/files?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    init_meta = json.dumps(
                        {"name": target_name, "parents": [parent_id], "mimeType": mime_type}
                    ).encode("utf-8")

                _, init_headers, _ = self._drive_request(
                    init_method,
                    init_url,
                    data=init_meta,
                    headers={
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(total_bytes),
                    },
                    timeout=30.0,
                    expect_json=False,
                )
                session_uri = init_headers.get("location")
                if not session_uri:
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_INIT_FAILED",
                        "Google Drive resumable upload initiation did not return a Location session URI.",
                        status_code=502,
                    )
                if session_uri.startswith("/"):
                    parsed_base = urllib.parse.urlsplit(self.drive_upload_api_base)
                    session_uri = f"{parsed_base.scheme}://{parsed_base.netloc}{session_uri}"

                uploaded = None
                offset = 0
                with path_obj.open("rb") as fh:
                    while offset < total_bytes:
                        fh.seek(offset)
                        chunk = fh.read(RESUMABLE_CHUNK_BYTES)
                        if not chunk:
                            break
                        st_code, st_headers, parsed = self._drive_resumable_put_chunk(
                            session_uri,
                            chunk=chunk,
                            start_byte=offset,
                            total_bytes=total_bytes,
                            mime_type=mime_type,
                            timeout=180.0,
                        )
                        if st_code in (200, 201) and isinstance(parsed, dict):
                            uploaded = parsed
                            break
                        if st_code == 308:
                            rng = st_headers.get("range") or ""
                            m_rng = re.search(r"bytes=0-(\d+)", rng)
                            offset = int(m_rng.group(1)) + 1 if m_rng else (offset + len(chunk))
                            continue
                        raise FilmsDriveError(
                            "DRIVE_RESUMABLE_FAILED",
                            f"Unexpected HTTP {st_code} during chunked resumable upload.",
                            status_code=502,
                        )
                if not isinstance(uploaded, dict):
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_FAILED",
                        "Google Drive resumable upload completed without returning file metadata.",
                        status_code=502,
                    )

            fid = str(uploaded.get("id") or "")
            mtime = str(uploaded.get("modifiedTime") or "")
            return {
                "id": fid,
                "name": str(uploaded.get("name") or target_name),
                "size_bytes": int(uploaded.get("size") or total_bytes),
                "mime_type": str(uploaded.get("mimeType") or mime_type),
                "modified_time": mtime,
                "parents": list(uploaded.get("parents") or [parent_id]),
                "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
                "media_url": f"/api/files/{urllib.parse.quote(fid, safe='')}/media?v={urllib.parse.quote(mtime, safe='')}",
            }

    def get_file_thumbnail(self, file_id: str, modified_time: str = "") -> Tuple[bytes, str]:
        """
        Returns localhost-proxied thumbnail bytes from the 64 MiB LRU cache, local first-frame JPEG
        video cache, Drive `thumbnailLink` (for videos — NEVER full `?alt=media`), or Drive `?alt=media`
        (strictly for image files).
        """
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        account_key = self.auth_manager.get_signed_in_email() or "default"
        cache_key = (account_key, fid, str(modified_time or ""))
        cached = self.thumbnail_cache.get(cache_key)
        if cached is not None:
            return cached

        local_vthumb = self._load_local_video_thumb(fid)
        if local_vthumb is not None:
            self.thumbnail_cache.put(cache_key, local_vthumb, "image/jpeg")
            return local_vthumb, "image/jpeg"

        # Probe lightweight Drive metadata first so video thumbnails NEVER pull full `?alt=media`
        is_video = False
        thumb_link = ""
        try:
            meta_url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields=id,name,mimeType,thumbnailLink"
            _, _, meta = self._drive_request("GET", meta_url, timeout=15.0)
            if isinstance(meta, dict):
                m_mime = str(meta.get("mimeType") or "").lower()
                m_name = str(meta.get("name") or "").lower()
                thumb_link = str(meta.get("thumbnailLink") or "").strip()
                if m_mime.startswith("video/") or m_name.endswith((".mp4", ".mov")):
                    is_video = True
        except FilmsError:
            raise
        except Exception:
            is_video = False

        if is_video:
            if thumb_link:
                try:
                    _, resp_headers, raw_thumb = self._drive_request("GET", thumb_link, timeout=20.0, expect_json=False)
                    ct = str(resp_headers.get("content-type") or "").split(";")[0].strip()
                    mime_type = ct if ct.startswith("image/") else _infer_mime_from_bytes(raw_thumb, "image/jpeg")
                    self.thumbnail_cache.put(cache_key, raw_thumb, mime_type)
                    return raw_thumb, mime_type
                except Exception:
                    pass
            placeholder_svg = (
                b'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180" viewBox="0 0 320 180">'
                b'<rect width="320" height="180" fill="#13161f"/>'
                b'<circle cx="160" cy="90" r="28" fill="#1f2433" stroke="#38bdf8" stroke-width="2"/>'
                b'<polygon points="152,76 178,90 152,104" fill="#38bdf8"/>'
                b'</svg>'
            )
            return placeholder_svg, "image/svg+xml"

        url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"
        _, resp_headers, raw_data = self._drive_request("GET", url, timeout=30.0, expect_json=False)
        content_type = str(resp_headers.get("content-type") or "").split(";")[0].strip()
        mime_type = content_type if content_type.startswith("image/") else _infer_mime_from_bytes(raw_data, "image/png")
        self.thumbnail_cache.put(cache_key, raw_data, mime_type)
        return raw_data, mime_type

    def move_reference_category(
        self,
        file_id: str,
        target_category: str,
        *,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
        target_subfolder: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Atomically moves a reference image between `people`, `scenes`, and `assets` (plus optional asset subfolder)."""
        fid = str(file_id or "").strip()
        target_cat = str(target_category or "").strip().lower()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        if target_cat not in VALID_REF_CATEGORIES:
            raise FilmsValidationError("INVALID_CATEGORY", f"Target category must be one of {VALID_REF_CATEGORIES}.")

        sub_norm = str(target_subfolder or "").strip().lower() or None
        if sub_norm is not None:
            if target_cat != "assets":
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"target_subfolder '{sub_norm}' is only valid when moving into category 'assets'.",
                    status_code=400,
                )
            if sub_norm not in ("props", "weapons", "vehicles"):
                raise FilmsValidationError(
                    "INVALID_ASSET_SUBFOLDER",
                    f"Invalid target_subfolder '{target_subfolder}'. Choose one of: props, weapons, vehicles.",
                    status_code=400,
                )

        folders = self.ensure_reference_folders(refs_root_name)
        if target_cat == "assets" and sub_norm is not None:
            target_folder_id = self.ensure_asset_subfolder(sub_norm, refs_root_name=refs_root_name)["id"]
        else:
            target_folder_id = folders["categories"][target_cat]["id"]

        fields_q = "id,name,size,mimeType,modifiedTime,parents,trashed,webViewLink,imageMediaMetadata(width,height)"
        _, _, current = self._drive_request(
            "GET",
            f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields={urllib.parse.quote(fields_q, safe='(),')}",
        )
        if current.get("trashed"):
            raise FilmsDriveError("DRIVE_NOT_FOUND", "Cannot move a trashed file.", status_code=404)

        old_parents = [str(p) for p in (current.get("parents") or []) if str(p)]
        if target_folder_id in old_parents and len(old_parents) == 1:
            item = self._format_drive_file_item(
                current,
                target_cat,
                asset_subfolder=sub_norm,
                refs_root_name=folders["refs_root_name"],
            )
            return {"ok": True, "moved": False, "file": item, **item}

        file_name = str(current.get("name") or "reference.png")
        collision = self.resolve_upload_collision(target_folder_id, file_name, conflict_policy)
        if collision["mode"] == "replace" and collision["existing_file_id"] and collision["existing_file_id"] != fid:
            self.trash_reference_file(collision["existing_file_id"])

        patch_params: Dict[str, str] = {
            "addParents": target_folder_id,
            "fields": fields_q,
        }
        remove_parents = [p for p in old_parents if p != target_folder_id]
        if remove_parents:
            patch_params["removeParents"] = ",".join(remove_parents)

        body_dict: Dict[str, Any] = {}
        if collision["target_name"] != file_name:
            body_dict["name"] = collision["target_name"]

        patch_url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?{urllib.parse.urlencode(patch_params)}"
        _, _, updated = self._drive_request(
            "PATCH",
            patch_url,
            data=json.dumps(body_dict).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        item = self._format_drive_file_item(
            updated,
            target_cat,
            asset_subfolder=sub_norm,
            refs_root_name=folders["refs_root_name"],
        )
        return {
            "ok": True,
            "moved": True,
            "renamed_to": collision["target_name"] if collision["target_name"] != file_name else None,
            "file": item,
            **item,
        }

    def trash_reference_file(self, file_id: str) -> Dict[str, Any]:
        """Moves a reference image to Google Drive Trash and invalidates cached thumbnails."""
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        url = f"{self.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields=id,name,trashed"
        _, _, res = self._drive_request(
            "PATCH",
            url,
            data=json.dumps({"trashed": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.thumbnail_cache.invalidate_file(fid)
        return {
            "ok": True,
            "id": str(res.get("id") or fid),
            "name": str(res.get("name") or ""),
            "trashed": bool(res.get("trashed", True)),
        }


# ---------------------------------------------------------------------------
# Multipart Form-Data Parser (Pure Stdlib, Zero `cgi` Dependency)
# ---------------------------------------------------------------------------
def _parse_multipart_form_data_files(
    content_type: str,
    body: bytes,
) -> Tuple[Dict[str, str], Dict[str, Tuple[str, bytes]]]:
    """Parses `multipart/form-data` extracting text fields and all uploaded files keyed by field name."""
    m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, flags=re.IGNORECASE)
    if not m:
        raise FilmsValidationError("INVALID_MULTIPART", "Missing multipart/form-data boundary.")
    boundary_str = (m.group(1) or m.group(2) or "").strip()
    boundary_bytes = b"--" + boundary_str.encode("latin-1")

    fields: Dict[str, str] = {}
    files: Dict[str, Tuple[str, bytes]] = {}

    parts = body.split(boundary_bytes)
    for part in parts[1:]:
        if part.startswith(b"--"):
            break
        if part.startswith(b"\r\n"):
            part = part[2:]
        elif part.startswith(b"\n"):
            part = part[1:]
        sep_idx = part.find(b"\r\n\r\n")
        sep_len = 4
        if sep_idx == -1:
            sep_idx = part.find(b"\n\n")
            sep_len = 2
        if sep_idx == -1:
            continue
        header_raw = part[:sep_idx].decode("utf-8", errors="replace")
        content = part[sep_idx + sep_len :]
        if content.endswith(b"\r\n"):
            content = content[:-2]
        elif content.endswith(b"\n"):
            content = content[:-1]

        disp_match = re.search(r'Content-Disposition:[^\r\n]*', header_raw, flags=re.IGNORECASE)
        if not disp_match:
            continue
        disp = disp_match.group(0)
        name_m = re.search(r'name="([^"]*)"', disp)
        if not name_m:
            continue
        field_name = name_m.group(1)
        fname_m = re.search(r'filename="([^"]*)"', disp)
        if fname_m:
            files[field_name] = (fname_m.group(1), content)
        else:
            fields[field_name] = content.decode("utf-8", errors="replace")

    return fields, files


def _parse_multipart_form_data(content_type: str, body: bytes) -> Tuple[Dict[str, str], Optional[Tuple[str, bytes]]]:
    """Parses `multipart/form-data` extracting text fields and the primary uploaded `(filename, bytes)`."""
    fields, files = _parse_multipart_form_data_files(content_type, body)
    uploaded_file: Optional[Tuple[str, bytes]] = None
    if "file" in files:
        uploaded_file = files["file"]
    elif files:
        uploaded_file = next(iter(files.values()))
    return fields, uploaded_file


def _stream_upload_to_temp_files(
    rfile: Any,
    content_type: str,
    content_length: int,
    *,
    max_body_bytes: int,
    max_file_bytes: int,
    fallback_filename: str = "upload.bin",
) -> Tuple[Dict[str, str], Dict[str, Tuple[str, Path, int]]]:
    """
    Streams an HTTP upload body directly into `0o600` temporary files in `<= 256 KiB` chunks
    (peak RAM `<= 2 MiB` even for `250 MiB` `.mp4`/`.mov` uploads, strictly inside the `<= 8 MiB` budget).
    Supports both `multipart/form-data` and raw binary bodies.
    Caller is responsible for unlinking all returned temp `Path` objects in a `finally:` block.
    """
    if content_length < 0:
        raise FilmsValidationError("INVALID_CONTENT_LENGTH", "Negative Content-Length header.")
    if content_length > max_body_bytes:
        raise FilmsValidationError(
            "PAYLOAD_TOO_LARGE",
            f"Request payload ({content_length:,} bytes) exceeds maximum limit ({max_body_bytes:,} bytes).",
            status_code=413,
        )

    created_paths: List[Path] = []

    def _new_secure_temp(filename_hint: str) -> Tuple[Any, Path]:
        ext = os.path.splitext(filename_hint or "")[1].lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext or ""):
            ext = ".bin"
        fd, tname = tempfile.mkstemp(prefix="platodoom_up_", suffix=ext)
        tpath = Path(tname)
        created_paths.append(tpath)
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        return os.fdopen(fd, "wb"), tpath

    def _cleanup_all() -> None:
        for p in created_paths:
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass

    try:
        # Raw binary upload (non-multipart)
        if not content_type.lower().startswith("multipart/form-data"):
            if content_length > max_file_bytes:
                raise FilmsValidationError(
                    "FILE_TOO_LARGE",
                    f"Upload size ({content_length:,} bytes) exceeds maximum file limit ({max_file_bytes:,} bytes).",
                    status_code=413,
                )
            fh, tpath = _new_secure_temp(fallback_filename)
            written = 0
            remaining = content_length
            try:
                while remaining > 0:
                    chunk = rfile.read(min(STREAM_IO_CHUNK_BYTES, remaining))
                    if not chunk:
                        break
                    fh.write(chunk)
                    written += len(chunk)
                    remaining -= len(chunk)
            finally:
                fh.close()
            return {}, {"file": (fallback_filename, tpath, written)}

        # Streaming multipart/form-data parser
        m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, flags=re.IGNORECASE)
        if not m:
            raise FilmsValidationError("INVALID_MULTIPART", "Missing multipart/form-data boundary.")
        boundary_str = (m.group(1) or m.group(2) or "").strip()
        first_delim = b"--" + boundary_str.encode("latin-1")
        part_delim = b"\r\n--" + boundary_str.encode("latin-1")
        alt_part_delim = b"\n--" + boundary_str.encode("latin-1")
        keep_tail = len(part_delim) + 8

        fields: Dict[str, str] = {}
        files: Dict[str, Tuple[str, Path, int]] = {}

        remaining = content_length
        buf = bytearray()
        eof = False

        def _fill_buf(min_bytes: int = STREAM_IO_CHUNK_BYTES) -> None:
            nonlocal remaining, eof
            while not eof and len(buf) < min_bytes and remaining > 0:
                chunk = rfile.read(min(STREAM_IO_CHUNK_BYTES, remaining))
                if not chunk:
                    eof = True
                    break
                buf.extend(chunk)
                remaining -= len(chunk)
            if remaining <= 0:
                eof = True

        # Advance past preamble to first boundary
        _fill_buf(STREAM_IO_CHUNK_BYTES)
        idx0 = buf.find(first_delim)
        if idx0 < 0:
            raise FilmsValidationError("INVALID_MULTIPART", "Malformed multipart body: boundary not found.")
        del buf[: idx0 + len(first_delim)]

        while True:
            _fill_buf(4096)
            if buf.startswith(b"--"):
                break
            if buf.startswith(b"\r\n"):
                del buf[:2]
            elif buf.startswith(b"\n"):
                del buf[:1]
            elif not buf and eof:
                break

            # Read part headers (bounded to 64 KiB)
            sep_idx = -1
            sep_len = 0
            while True:
                sep_idx = buf.find(b"\r\n\r\n")
                if sep_idx >= 0:
                    sep_len = 4
                    break
                sep_idx = buf.find(b"\n\n")
                if sep_idx >= 0:
                    sep_len = 2
                    break
                if eof or len(buf) > 65536:
                    break
                _fill_buf(len(buf) + 4096)

            if sep_idx < 0:
                break
            header_raw = bytes(buf[:sep_idx]).decode("utf-8", errors="replace")
            del buf[: sep_idx + sep_len]

            disp_match = re.search(r"Content-Disposition:[^\r\n]*", header_raw, flags=re.IGNORECASE)
            field_name = ""
            file_name: Optional[str] = None
            if disp_match:
                disp = disp_match.group(0)
                nm = re.search(r'name="([^"]*)"', disp)
                if nm:
                    field_name = nm.group(1)
                fm = re.search(r'filename="([^"]*)"', disp)
                if fm:
                    file_name = fm.group(1)

            if file_name is not None:
                fh, tpath = _new_secure_temp(file_name)
                part_size = 0
                try:
                    while True:
                        _fill_buf(STREAM_IO_CHUNK_BYTES)
                        pos = buf.find(part_delim)
                        used_delim_len = len(part_delim)
                        if pos < 0:
                            pos_alt = buf.find(alt_part_delim)
                            if pos_alt >= 0:
                                pos = pos_alt
                                used_delim_len = len(alt_part_delim)
                        if pos >= 0:
                            if pos > 0:
                                part_size += pos
                                if part_size > max_file_bytes:
                                    raise FilmsValidationError(
                                        "FILE_TOO_LARGE",
                                        f"Uploaded file '{file_name}' exceeds maximum limit ({max_file_bytes:,} bytes).",
                                        status_code=413,
                                    )
                                fh.write(buf[:pos])
                            del buf[: pos + used_delim_len]
                            break
                        if eof:
                            if buf:
                                part_size += len(buf)
                                if part_size > max_file_bytes:
                                    raise FilmsValidationError(
                                        "FILE_TOO_LARGE",
                                        f"Uploaded file '{file_name}' exceeds maximum limit ({max_file_bytes:,} bytes).",
                                        status_code=413,
                                    )
                                fh.write(buf)
                                buf.clear()
                            break
                        flush_len = len(buf) - keep_tail
                        if flush_len > 0:
                            part_size += flush_len
                            if part_size > max_file_bytes:
                                raise FilmsValidationError(
                                    "FILE_TOO_LARGE",
                                    f"Uploaded file '{file_name}' exceeds maximum limit ({max_file_bytes:,} bytes).",
                                    status_code=413,
                                )
                            fh.write(buf[:flush_len])
                            del buf[:flush_len]
                finally:
                    fh.close()
                if field_name:
                    files[field_name] = (file_name, tpath, part_size)
                else:
                    files["file"] = (file_name, tpath, part_size)
            else:
                val_chunks = bytearray()
                while True:
                    _fill_buf(8192)
                    pos = buf.find(part_delim)
                    used_delim_len = len(part_delim)
                    if pos < 0:
                        pos_alt = buf.find(alt_part_delim)
                        if pos_alt >= 0:
                            pos = pos_alt
                            used_delim_len = len(alt_part_delim)
                    if pos >= 0:
                        val_chunks.extend(buf[:pos])
                        del buf[: pos + used_delim_len]
                        break
                    if eof:
                        val_chunks.extend(buf)
                        buf.clear()
                        break
                    flush_len = len(buf) - keep_tail
                    if flush_len > 0:
                        val_chunks.extend(buf[:flush_len])
                        del buf[:flush_len]
                        if len(val_chunks) > 65536:
                            raise FilmsValidationError("INVALID_MULTIPART", f"Form field '{field_name}' exceeded 64 KiB.")
                if field_name:
                    fields[field_name] = bytes(val_chunks).decode("utf-8", errors="replace")

        return fields, files
    except Exception:
        _cleanup_all()
        raise


# ---------------------------------------------------------------------------
# Headless / SSH Detection & Non-Blocking Browser Launch
# ---------------------------------------------------------------------------
def is_headless_environment(env: Optional[Mapping[str, str]] = None) -> bool:
    eff = env if env is not None else os.environ
    if str(eff.get("PLATODOOM_HEADLESS") or "").strip().lower() in ("1", "true", "yes"):
        return True
    if eff.get("SSH_CONNECTION") or eff.get("SSH_CLIENT") or eff.get("SSH_TTY"):
        return True
    if sys.platform.startswith("linux") and not eff.get("DISPLAY") and not eff.get("WAYLAND_DISPLAY"):
        return True
    return False


def open_browser_non_blocking(url: str, *, env: Optional[Mapping[str, str]] = None) -> bool:
    """Attempts non-blocking launch of the system default browser; returns False on headless/SSH."""
    if is_headless_environment(env):
        return False

    def _opener() -> None:
        try:
            webbrowser.open(url, new=2)
        except Exception:
            pass

    t = threading.Thread(target=_opener, name="platodoom-films-browser", daemon=True)
    t.start()
    return True


# ---------------------------------------------------------------------------
# Self-Contained Dark Charcoal / Crimson Studio Web GUI (Zero External CDNs)
# ---------------------------------------------------------------------------
def _render_locked_html(port: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PLATODOOM // FILMS — Session Locked</title>
<style>
  :root {{ --bg:#0d0e12; --panel:#161820; --border:#272a36; --text:#f3f4f6; --muted:#9ca3af; --crimson:#dc2626; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; min-height:100vh; display:flex; align-items:center; justify-content:center; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"Inter","Segoe UI",sans-serif; padding:24px; }}
  .card {{ max-width:520px; width:100%; background:var(--panel); border:1px solid var(--border); border-top:3px solid var(--crimson); border-radius:12px; padding:28px; box-shadow:0 20px 50px rgba(0,0,0,.5); }}
  h1 {{ margin:0 0 10px; font-size:20px; letter-spacing:.04em; }}
  p {{ margin:0 0 14px; color:var(--muted); line-height:1.55; font-size:14px; }}
  code {{ background:#0b0c10; border:1px solid var(--border); padding:2px 6px; border-radius:5px; color:#fca5a5; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:13px; }}
</style>
</head>
<body>
  <div class="card">
    <h1>PLATODOOM // FILMS — Session Handshake Required</h1>
    <p>This localhost studio server on <code>127.0.0.1:{int(port)}</code> enforces strict per-session authentication.</p>
    <p>Open the authenticated launch URL printed by <code>/films</code> or <code>platodoom films</code> in your terminal to initialize your secure <code>HttpOnly; SameSite=Strict</code> browser session.</p>
  </div>
</body>
</html>
"""


def _render_studio_html(csrf_token: str, port: int) -> str:
    csrf_json = json.dumps(csrf_token)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23dc2626'/%3E%3Ctext x='16' y='22' text-anchor='middle' font-family='sans-serif' font-weight='800' font-size='18' fill='white'%3EP%3C/text%3E%3C/svg%3E">
<title>PLATODOOM // FILMS — Multi-Channel Ref2VA Studio</title>
<style>
  :root {{
    --bg: #0c0d11;
    --bg-elev: #14161e;
    --bg-card: #1a1d27;
    --bg-hover: #212533;
    --bg-inset: #0e1016;
    --border: #272b38;
    --border-strong: #363c4e;
    --text: #f3f4f6;
    --text-dim: #9ca3af;
    --text-muted: #6b7280;
    --crimson: #dc2626;
    --crimson-bright: #ef4444;
    --crimson-soft: rgba(220, 38, 38, 0.14);
    --green: #22c55e;
    --green-soft: rgba(34, 197, 94, 0.14);
    --amber: #f59e0b;
    --amber-soft: rgba(245, 158, 11, 0.14);
    --blue: #38bdf8;
    --blue-soft: rgba(56, 189, 248, 0.13);
    --violet: #a78bfa;
    --violet-soft: rgba(167, 139, 250, 0.14);
    --orange: #fb923c;
    --orange-soft: rgba(251, 146, 60, 0.14);
    --xenon: #e0f2fe;
    --radius: 10px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: var(--sans); min-height: 100vh; }}
  body {{ display: flex; flex-direction: column; }}

  /* Top Navigation Bar */
  .topbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px;
    padding: 14px 24px; background: var(--bg-elev); border-bottom: 1px solid var(--border);
    position: sticky; top: 0; z-index: 20;
  }}
  .brand {{ display: flex; align-items: center; gap: 12px; }}
  .brand-mark {{
    width: 34px; height: 34px; border-radius: 8px; background: linear-gradient(135deg, #b91c1c, #ef4444);
    display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 16px;
    color: #fff; box-shadow: 0 0 18px rgba(220, 38, 38, 0.35);
  }}
  .brand-title {{ font-weight: 700; font-size: 15px; letter-spacing: 0.06em; display: flex; align-items: center; gap: 8px; }}
  .brand-badge {{
    font-size: 10px; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase;
    padding: 3px 7px; border-radius: 999px; background: var(--crimson-soft); color: #fca5a5;
    border: 1px solid rgba(220, 38, 38, 0.35);
  }}
  .brand-sub {{ font-size: 12px; color: var(--text-dim); margin-top: 2px; }}

  .topbar-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }}
  .root-pill {{
    display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 8px;
    background: var(--bg-card); border: 1px solid var(--border); font-size: 12px;
  }}
  .root-pill label {{ color: var(--text-muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; }}
  .root-pill input {{
    background: #0c0d11; border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 5px; padding: 4px 8px; font-family: var(--mono); font-size: 12px; width: 190px;
  }}
  .root-pill a {{ color: #fca5a5; text-decoration: none; font-weight: 600; font-size: 12px; }}
  .root-pill a:hover {{ text-decoration: underline; }}

  .auth-box {{ display: flex; align-items: center; gap: 8px; }}
  .status-pill {{
    display: inline-flex; align-items: center; gap: 7px; padding: 6px 11px; border-radius: 999px;
    background: var(--bg-card); border: 1px solid var(--border); font-size: 12px; color: var(--text);
  }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--text-muted); flex-shrink: 0; }}
  .dot.online {{ background: var(--green); box-shadow: 0 0 8px rgba(34, 197, 94, 0.65); }}
  .dot.warn {{ background: var(--amber); }}

  /* Buttons */
  button, .btn {{
    font-family: var(--sans); font-size: 12px; font-weight: 600; border-radius: 7px; cursor: pointer;
    padding: 7px 12px; border: 1px solid var(--border-strong); background: var(--bg-card); color: var(--text);
    transition: background 0.14s ease, border-color 0.14s ease, transform 0.08s ease;
    display: inline-flex; align-items: center; gap: 6px;
  }}
  button:hover:not(:disabled) {{ background: var(--bg-hover); border-color: #4b5563; }}
  button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
  .btn-primary {{
    background: var(--crimson); border-color: var(--crimson-bright); color: #fff;
  }}
  .btn-primary:hover:not(:disabled) {{ background: var(--crimson-bright); border-color: #f87171; }}
  .btn-ghost {{ background: transparent; border-color: var(--border); color: var(--text-dim); }}
  .btn-ghost:hover:not(:disabled) {{ color: var(--text); background: var(--bg-card); }}
  .btn-danger {{ background: rgba(220, 38, 38, 0.12); border-color: rgba(220, 38, 38, 0.45); color: #fca5a5; }}
  .btn-danger:hover:not(:disabled) {{ background: var(--crimson); color: #fff; }}
  .btn-sm {{ padding: 4px 8px; font-size: 11px; }}

  /* Banners & OAuth Setup Drawer */
  .container {{ width: 100%; max-width: 1380px; margin: 0 auto; padding: 20px 24px 32px; flex: 1; display: flex; flex-direction: column; gap: 18px; }}
  .banner {{
    display: none; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 16px; border-radius: var(--radius); font-size: 13px; border: 1px solid var(--border);
  }}
  .banner.show {{ display: flex; }}
  .banner.info {{ background: rgba(56, 189, 248, 0.1); border-color: rgba(56, 189, 248, 0.35); color: #bae6fd; }}
  .banner.warn {{ background: var(--amber-soft); border-color: rgba(245, 158, 11, 0.4); color: #fde68a; }}
  .banner.error {{ background: var(--crimson-soft); border-color: rgba(220, 38, 38, 0.45); color: #fecaca; }}
  .banner.success {{ background: var(--green-soft); border-color: rgba(34, 197, 94, 0.4); color: #bbf7d0; }}

  .drawer {{
    display: none; background: var(--bg-elev); border: 1px solid var(--border-strong);
    border-left: 3px solid var(--crimson); border-radius: var(--radius); padding: 18px 20px;
  }}
  .drawer.open {{ display: block; }}
  .drawer h2 {{ margin: 0 0 6px; font-size: 15px; }}
  .drawer p {{ margin: 0 0 14px; font-size: 13px; color: var(--text-dim); line-height: 1.5; }}
  .drawer-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  @media (max-width: 820px) {{ .drawer-grid {{ grid-template-columns: 1fr; }} }}
  .field {{ display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }}
  .field label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim); font-weight: 600; }}
  .field input, .field textarea, select {{
    background: #0c0d11; border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 7px; padding: 8px 10px; font-family: var(--mono); font-size: 12px;
  }}
  .field textarea {{ min-height: 92px; resize: vertical; }}

  /* Main Two-Column Studio Workspace */
  .studio-grid {{ display: grid; grid-template-columns: 420px 1fr; gap: 20px; align-items: start; }}
  @media (max-width: 1024px) {{ .studio-grid {{ grid-template-columns: 1fr; }} }}

  .panel {{
    background: var(--bg-elev); border: 1px solid var(--border); border-radius: var(--radius);
    overflow: hidden;
  }}
  .panel-header {{
    padding: 14px 18px; border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .panel-title {{ font-size: 13px; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; }}
  .panel-body {{ padding: 16px 18px; }}

  /* Category Segmented Control */
  .seg-group {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px;
    background: #0c0d11; padding: 4px; border-radius: 8px; border: 1px solid var(--border);
    margin-bottom: 14px;
  }}
  .seg-btn {{
    justify-content: center; border: 1px solid transparent; background: transparent;
    color: var(--text-dim); padding: 7px 8px; font-size: 12px; text-transform: capitalize;
  }}
  .seg-btn.active, .seg-btn.active:hover {{
    background: var(--crimson); color: #fff; border-color: var(--crimson-bright);
    box-shadow: 0 2px 10px rgba(220, 38, 38, 0.35);
  }}

  /* People Ortho Controls & Preview Modal */
  .ortho-controls {{
    background: var(--bg-card); border: 1px solid var(--border); border-left: 3px solid var(--crimson);
    border-radius: 8px; padding: 11px 12px; margin-bottom: 12px; display: flex; flex-direction: column; gap: 9px;
  }}
  .ortho-toggle-row {{
    display: flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 600; color: var(--text); cursor: pointer;
  }}
  .ortho-toggle-row input[type="checkbox"] {{ width: 15px; height: 15px; accent-color: var(--crimson); cursor: pointer; }}
  .ortho-row {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: var(--text-dim); }}
  .ortho-row select {{ font-family: var(--sans); font-size: 12px; padding: 4px 8px; }}
  .ortho-hint {{ font-size: 11px; color: var(--text-dim); line-height: 1.45; }}
  .ortho-preview-card {{
    display: none; background: var(--bg-elev); border: 1px solid var(--crimson-bright);
    border-radius: var(--radius); padding: 16px 18px;
  }}
  .ortho-preview-card.open {{ display: block; }}
  .ortho-compare {{
    display: grid; grid-template-columns: 180px 1fr; gap: 16px; align-items: start; margin: 12px 0;
  }}
  @media (max-width: 720px) {{ .ortho-compare {{ grid-template-columns: 1fr; }} }}
  .ortho-img-box {{
    background: #fff; border: 1px solid var(--border-strong); border-radius: 8px; overflow: hidden;
    display: flex; align-items: center; justify-content: center; aspect-ratio: 1 / 1;
  }}
  .ortho-img-box img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
  .ortho-diag-grid {{
    display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0 12px; font-family: var(--mono); font-size: 11px;
  }}
  .diag-chip {{
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 6px; padding: 4px 8px; color: var(--text-dim);
  }}
  .modes-strip {{
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
    padding: 10px 14px; background: var(--bg-elev); border: 1px solid var(--border); border-radius: var(--radius);
    font-size: 11px; color: var(--text-dim);
  }}
  .mode-chip {{
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 6px;
    background: var(--bg-card); border: 1px solid var(--border); font-family: var(--mono); font-size: 11px; color: var(--text);
  }}
  .video-thumb-placeholder {{
    width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 6px; background: linear-gradient(135deg, #11131a, #1d141b); color: #fca5a5; font-family: var(--mono); font-size: 12px;
  }}

  /* Dropzone */
  .dropzone {{
    border: 2px dashed var(--border-strong); border-radius: 10px; padding: 26px 16px;
    text-align: center; background: rgba(255, 255, 255, 0.015); cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
  }}
  .dropzone:hover, .dropzone.dragover {{
    border-color: var(--crimson-bright); background: var(--crimson-soft);
  }}
  .dropzone-icon {{ color: var(--crimson-bright); margin-bottom: 8px; }}
  .dropzone-title {{ font-size: 14px; font-weight: 600; margin-bottom: 4px; }}
  .dropzone-sub {{ font-size: 12px; color: var(--text-dim); line-height: 1.45; }}

  .policy-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); font-size: 12px; color: var(--text-dim);
  }}
  .policy-row select {{ font-family: var(--sans); font-size: 12px; padding: 5px 8px; }}

  /* Upload Queue */
  .queue-actions {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 14px 0 10px; }}
  .queue-list {{ display: flex; flex-direction: column; gap: 8px; max-height: 440px; overflow-y: auto; }}
  .q-item {{
    display: grid; grid-template-columns: 48px 1fr; gap: 10px; padding: 9px;
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; align-items: start;
  }}
  .q-thumb {{
    width: 48px; height: 48px; border-radius: 6px; object-fit: cover; background: #0c0d11;
    border: 1px solid var(--border); display: flex; align-items: center; justify-content: center;
    font-size: 10px; color: var(--text-muted);
  }}
  .q-meta {{ min-width: 0; display: flex; flex-direction: column; gap: 5px; }}
  .q-top {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; }}
  .q-name {{ font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .q-sub {{ font-size: 11px; color: var(--text-dim); font-family: var(--mono); }}
  .q-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .q-controls select {{ font-family: var(--sans); font-size: 11px; padding: 3px 6px; }}

  .badge {{
    display: inline-flex; align-items: center; padding: 2px 7px; border-radius: 999px;
    font-size: 10px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
  }}
  .badge-queued {{ background: #272b38; color: #d1d5db; }}
  .badge-uploading {{ background: rgba(56, 189, 248, 0.16); color: #7dd3fc; }}
  .badge-uploaded {{ background: var(--green-soft); color: #86efac; }}
  .badge-failed {{ background: var(--crimson-soft); color: #fca5a5; }}
  .badge-warn {{ background: var(--amber-soft); color: #fcd34d; text-transform: none; font-weight: 600; }}
  .q-err {{ font-size: 11px; color: #fca5a5; line-height: 1.35; }}

  /* Library Tabs & Card Grid */
  .tabs {{ display: flex; align-items: center; gap: 6px; }}
  .tab-btn {{
    padding: 7px 14px; border-radius: 7px; border: 1px solid var(--border);
    background: transparent; color: var(--text-dim); text-transform: capitalize; font-size: 13px;
  }}
  .tab-btn.active, .tab-btn.active:hover {{
    background: var(--crimson-soft); color: #fff; border-color: var(--crimson-bright);
  }}
  .tab-count {{
    background: rgba(255, 255, 255, 0.1); padding: 1px 6px; border-radius: 999px;
    font-size: 11px; font-family: var(--mono);
  }}

  .cards-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 14px;
  }}
  .ref-card {{
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 9px;
    overflow: hidden; display: flex; flex-direction: column;
    transition: border-color 0.15s ease;
  }}
  .ref-card:hover {{ border-color: var(--border-strong); }}
  .ref-thumb-wrap {{
    position: relative; width: 100%; aspect-ratio: 4 / 3; background: #0b0c10;
    overflow: hidden; border-bottom: 1px solid var(--border);
  }}
  .ref-thumb-wrap img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .ref-body {{ padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; flex: 1; }}
  .ref-name {{ font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .ref-info {{ font-size: 11px; color: var(--text-dim); font-family: var(--mono); }}
  .ref-actions {{
    margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; gap: 6px;
  }}
  .ref-actions select {{ font-family: var(--sans); font-size: 11px; padding: 4px 6px; flex: 1; }}

  .empty-state {{
    padding: 46px 20px; text-align: center; color: var(--text-dim); border: 1px dashed var(--border);
    border-radius: 9px; background: rgba(255,255,255,0.01);
  }}
  .empty-state h3 {{ margin: 0 0 6px; font-size: 14px; color: var(--text); }}
  .empty-state p {{ margin: 0; font-size: 12px; line-height: 1.5; }}

  /* Studio Workspace Mode Switcher & Multi-Channel Ref2VA Studio */
  .dot.tally {{ background: var(--crimson-bright); box-shadow: 0 0 8px rgba(239, 68, 68, 0.75); }}
  .btn-success {{ background: #15803d; border-color: var(--green); color: #fff; }}
  .btn-success:hover:not(:disabled) {{ background: #16a34a; border-color: #4ade80; }}
  .btn-amber {{ background: rgba(245, 158, 11, 0.16); border-color: rgba(245, 158, 11, 0.5); color: #fde68a; }}
  .btn-amber:hover:not(:disabled) {{ background: rgba(245, 158, 11, 0.25); border-color: var(--amber); color: #fff; }}
  .btn-blue {{ background: rgba(56, 189, 248, 0.14); border-color: rgba(56, 189, 248, 0.45); color: #bae6fd; }}
  .btn-blue:hover:not(:disabled) {{ background: rgba(56, 189, 248, 0.22); border-color: var(--blue); color: #fff; }}
  .btn-violet {{ background: var(--violet-soft); border-color: rgba(167, 139, 250, 0.45); color: #ddd6fe; }}
  .btn-violet:hover:not(:disabled) {{ background: rgba(167, 139, 250, 0.24); border-color: var(--violet); color: #fff; }}
  .btn-xs {{ padding: 3px 7px; font-size: 10px; border-radius: 5px; }}

  .workspace-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    padding: 8px 12px; background: var(--bg-elev); border: 1px solid var(--border); border-radius: var(--radius);
  }}
  .ws-tabs {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .ws-tab {{
    padding: 8px 14px; border-radius: 7px; border: 1px solid transparent; background: transparent;
    color: var(--text-dim); font-size: 13px; font-weight: 600;
  }}
  .ws-tab.active {{
    background: var(--crimson-soft); color: #fff; border-color: var(--crimson-bright);
    box-shadow: inset 0 0 0 1px rgba(239, 68, 68, 0.18);
  }}
  .ws-pill-tag {{
    font-family: var(--mono); font-size: 10px; font-weight: 700; letter-spacing: 0.04em;
    padding: 2px 6px; border-radius: 4px; background: rgba(34, 197, 94, 0.14); color: #86efac;
    border: 1px solid rgba(34, 197, 94, 0.32);
  }}
  .sticky-profile-badge {{
    display: inline-flex; align-items: center; gap: 10px; padding: 6px 12px;
    border-radius: 8px; background: var(--bg-inset); border: 1px solid var(--border-strong); font-size: 12px;
  }}
  .sticky-profile-badge.profile-hero {{ border-color: rgba(34, 197, 94, 0.45); background: rgba(34, 197, 94, 0.07); }}
  .sticky-profile-badge.profile-flex {{ border-color: rgba(56, 189, 248, 0.45); background: rgba(56, 189, 248, 0.07); }}
  .sticky-profile-badge.profile-turbo {{ border-color: rgba(245, 158, 11, 0.55); background: rgba(245, 158, 11, 0.09); }}
  .sticky-label {{ font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-muted); }}
  .sticky-value {{ font-weight: 700; font-size: 12px; color: var(--text); }}
  .sticky-lora {{ font-family: var(--mono); font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 999px; }}
  .sticky-lora.on {{ background: var(--green-soft); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.35); }}
  .sticky-lora.off {{ background: var(--amber-soft); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.45); }}

  /* Reference Library Asset Subfolder Box & Filter Bar */
  .subfolder-box {{
    display: none; background: var(--bg-card); border: 1px solid rgba(245, 158, 11, 0.45);
    border-left: 3px solid var(--amber); border-radius: 8px; padding: 11px 12px; margin-bottom: 12px;
    flex-direction: column; gap: 9px;
  }}
  .subfolder-box.show {{ display: flex; }}
  .subfolder-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; font-weight: 700; color: #fde68a; }}
  .subfolder-head select {{ font-family: var(--mono); font-size: 11px; padding: 4px 8px; background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text); border-radius: 6px; }}
  .subfolder-pills {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }}
  .sub-pill {{ justify-content: center; font-family: var(--mono); font-size: 11px; padding: 6px 8px; border-radius: 6px; background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text-dim); }}
  .sub-pill.active-weapons {{ background: var(--amber-soft); border-color: var(--amber); color: #fde68a; }}
  .sub-pill.active-props {{ background: var(--violet-soft); border-color: var(--violet); color: #ddd6fe; }}
  .sub-pill.active-vehicles {{ background: var(--orange-soft); border-color: var(--orange); color: #fed7aa; }}
  .ortho-guard-notice {{
    display: flex; align-items: flex-start; gap: 8px; padding: 8px 10px; border-radius: 6px;
    background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.35);
    font-size: 11px; color: #bae6fd; line-height: 1.45;
  }}
  .asset-filter-bar {{
    display: none; flex-wrap: wrap; align-items: center; gap: 6px;
    padding: 8px 10px; margin-bottom: 12px; border-radius: 7px;
    background: var(--bg-inset); border: 1px solid var(--border);
  }}
  .asset-filter-bar.show {{ display: flex; }}
  .kind-badge {{
    font-family: var(--mono); font-size: 9px; font-weight: 800; padding: 2px 6px;
    border-radius: 4px; text-transform: uppercase; letter-spacing: 0.04em;
  }}
  .kind-weapon {{ background: var(--amber-soft); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.48); }}
  .kind-prop {{ background: var(--violet-soft); color: #ddd6fe; border: 1px solid rgba(167, 139, 250, 0.48); }}
  .kind-vehicle {{ background: var(--orange-soft); color: #fed7aa; border: 1px solid rgba(251, 146, 60, 0.48); }}
  .kind-set {{ background: var(--blue-soft); color: #bae6fd; border: 1px solid rgba(56, 189, 248, 0.48); }}
  .ref-sub-badge {{ position: absolute; top: 8px; left: 8px; z-index: 2; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55); }}

  /* Multi-Channel Hero & Switcher Bar */
  .channel-hero {{
    background: linear-gradient(135deg, rgba(220, 38, 38, 0.09) 0%, rgba(20, 22, 30, 0.98) 42%, rgba(56, 189, 248, 0.06) 100%);
    border: 1px solid var(--border-strong); border-left: 3px solid var(--crimson-bright);
    border-radius: var(--radius); padding: 14px 18px; display: flex; flex-direction: column; gap: 11px;
  }}
  .channel-switcher-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    padding-bottom: 11px; border-bottom: 1px solid rgba(255, 255, 255, 0.07);
  }}
  .switcher-left {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; min-width: 0; }}
  .switcher-label {{ font-family: var(--mono); font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-muted); }}
  .channel-select {{
    background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 7px; padding: 6px 10px; font-family: var(--mono); font-size: 12px; font-weight: 600;
    min-width: 240px; max-width: 100%;
  }}
  .channel-select:focus {{ outline: none; border-color: var(--crimson-bright); }}
  .channel-hero-top {{ display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 12px; }}
  .channel-id-block {{ display: flex; flex-direction: column; gap: 4px; flex: 1; min-width: 260px; }}
  .channel-kicker {{ display: inline-flex; align-items: center; gap: 8px; font-family: var(--mono); font-size: 10px; letter-spacing: 0.09em; text-transform: uppercase; color: #fca5a5; }}
  .channel-name {{ font-size: 18px; font-weight: 800; letter-spacing: -0.01em; display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }}
  .channel-slug {{ font-family: var(--mono); font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 5px; background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--xenon); }}
  .version-pill {{ font-family: var(--mono); font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: var(--green-soft); border: 1px solid rgba(34, 197, 94, 0.4); color: #86efac; }}
  .channel-meta-strip {{ display: flex; flex-wrap: wrap; align-items: center; gap: 7px; font-family: var(--mono); font-size: 10.5px; color: var(--text-dim); }}
  .meta-chip {{ display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 5px; background: rgba(12, 13, 17, 0.72); border: 1px solid var(--border); color: var(--text-dim); white-space: nowrap; flex-shrink: 0; }}
  .meta-chip strong {{ color: var(--text); font-weight: 600; }}
  .meta-chip.accent-blue {{ border-color: rgba(56, 189, 248, 0.4); color: #bae6fd; background: rgba(56, 189, 248, 0.08); }}
  .meta-chip.accent-green {{ border-color: rgba(34, 197, 94, 0.35); color: #86efac; background: rgba(34, 197, 94, 0.08); }}
  .meta-chip.accent-amber {{ border-color: rgba(245, 158, 11, 0.42); color: #fde68a; background: rgba(245, 158, 11, 0.09); }}
  .meta-chip.accent-violet {{ border-color: rgba(167, 139, 250, 0.45); color: #ddd6fe; background: rgba(167, 139, 250, 0.1); }}
  .meta-chip.accent-crimson {{ border-color: rgba(239, 68, 68, 0.42); color: #fecaca; background: rgba(220, 38, 38, 0.11); }}

  /* Editable Channel Aesthetic & Vibe + 3 Toggles Drawer */
  .aesthetic-editor-drawer {{
    display: none; background: var(--bg-inset); border: 1px solid var(--border-strong);
    border-left: 3px solid var(--blue); border-radius: 9px; padding: 14px 16px;
    flex-direction: column; gap: 12px;
  }}
  .aesthetic-editor-drawer.open {{ display: flex; }}
  .aesthetic-editor-head {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .aesthetic-editor-title {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #bae6fd; display: flex; align-items: center; gap: 8px; }}
  .aesthetic-title-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
  .aesthetic-title-row label {{ font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); font-weight: 700; white-space: nowrap; }}
  .aesthetic-title-row input {{
    flex: 1; min-width: 220px; background: #090a0e; border: 1px solid var(--border-strong);
    border-radius: 7px; padding: 7px 10px; color: var(--text); font-family: var(--sans); font-size: 12.5px;
  }}
  .aesthetic-textarea {{
    width: 100%; min-height: 92px; resize: vertical; background: #090a0e; border: 1px solid var(--border-strong);
    border-radius: 7px; padding: 10px 12px; color: var(--text); font-family: var(--sans); font-size: 12.5px; line-height: 1.5;
  }}
  .aesthetic-textarea:focus, .aesthetic-title-row input:focus {{ outline: none; border-color: var(--blue); }}
  .toggles-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
  @media (max-width: 900px) {{ .toggles-grid {{ grid-template-columns: 1fr; }} }}
  .toggle-card {{
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; padding: 10px 11px;
    display: flex; flex-direction: column; gap: 6px; min-width: 0;
  }}
  .toggle-card label {{ font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-dim); font-weight: 700; }}
  .toggle-card select {{
    background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 6px; padding: 6px 8px; font-family: var(--sans); font-size: 11.5px; font-weight: 600;
    width: 100%; max-width: 100%; min-width: 0;
  }}
  .toggle-card .toggle-hint {{ font-size: 10.5px; color: var(--text-muted); line-height: 1.38; }}
  .editor-footer {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .editor-sync-hint {{ font-family: var(--mono); font-size: 10.5px; color: var(--text-dim); }}

  .profile-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }}
  @media (max-width: 900px) {{ .profile-grid {{ grid-template-columns: 1fr; }} }}
  .profile-card {{
    text-align: left; flex-direction: column; align-items: flex-start; gap: 5px;
    padding: 10px 12px; border-radius: 8px; background: rgba(14, 16, 22, 0.85); border: 1px solid var(--border);
  }}
  .profile-card:hover {{ background: var(--bg-card); border-color: var(--border-strong); }}
  .profile-card.active {{ background: var(--bg-card); border-color: var(--crimson-bright); box-shadow: 0 0 0 1px rgba(239, 68, 68, 0.35); }}
  .profile-card.active[data-profile="realism_30step"] {{ border-color: var(--green); box-shadow: 0 0 0 1px rgba(34, 197, 94, 0.35); }}
  .profile-card.active[data-profile="turbo_8step"] {{ border-color: var(--amber); box-shadow: 0 0 0 1px rgba(245, 158, 11, 0.45); }}
  .colab-runner-body {{ display: flex; flex-direction: column; gap: 9px; font-size: 12px; }}
  .colab-runner-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
  .colab-runner-msg {{ color: var(--text); line-height: 1.45; font-size: 12px; flex: 1; min-width: 220px; }}
  .colab-runner-msg.err {{ color: #fca5a5; }}
  .colab-runner-msg.ok {{ color: #86efac; }}
  .colab-runner-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
  .colab-status-pill {{
    display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px; border-radius: 999px;
    font-family: var(--mono); font-size: 10px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.05em; border: 1px solid var(--border-strong); background: rgba(14, 16, 22, 0.85); color: var(--text-dim);
  }}
  .colab-status-pill.running, .colab-status-pill.launching, .colab-status-pill.opening, .colab-status-pill.triggering, .colab-status-pill.uploading_fallback {{
    border-color: rgba(56, 189, 248, 0.55); background: rgba(56, 189, 248, 0.14); color: #7dd3fc;
  }}
  .colab-status-pill.completed, .colab-status-pill.opened {{
    border-color: rgba(34, 197, 94, 0.55); background: rgba(34, 197, 94, 0.14); color: #86efac;
  }}
  .colab-status-pill.failed {{
    border-color: rgba(239, 68, 68, 0.65); background: rgba(239, 68, 68, 0.18); color: #fca5a5;
  }}
  .colab-status-pill.stopped, .colab-status-pill.stopping {{
    border-color: rgba(245, 158, 11, 0.55); background: rgba(245, 158, 11, 0.14); color: #fde68a;
  }}
  .colab-output-tail {{
    margin: 0; padding: 8px 10px; border-radius: 6px; background: rgba(9, 10, 14, 0.92);
    border: 1px solid var(--border); font-family: var(--mono); font-size: 10.5px; color: #cbd5e1;
    max-height: 150px; overflow-y: auto; white-space: pre-wrap; word-break: break-word; display: none;
  }}
  .colab-output-tail.show {{ display: block; }}
  .btn-colab {{
    background: rgba(56, 189, 248, 0.14); color: #bae6fd; border: 1px solid rgba(56, 189, 248, 0.45);
  }}
  .btn-colab:hover:not(:disabled) {{ background: rgba(56, 189, 248, 0.24); border-color: #38bdf8; color: #f0f9ff; }}
  .btn-autorun {{
    background: rgba(245, 158, 11, 0.18); color: #fef3c7; border: 1px solid rgba(245, 158, 11, 0.55);
  }}
  .btn-autorun:hover:not(:disabled) {{ background: rgba(245, 158, 11, 0.30); border-color: #f59e0b; color: #fffbeb; }}
  .ep-row {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
    padding: 7px 0; border-bottom: 1px solid var(--border); font-family: var(--mono); font-size: 11px;
  }}
  .ep-row-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .profile-card-head {{ width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .profile-card-title {{ font-size: 12px; font-weight: 700; color: var(--text); }}
  .profile-card-eta {{ font-family: var(--mono); font-size: 10px; color: var(--text-dim); }}
  .profile-card-sub {{ font-size: 11px; color: var(--text-dim); font-weight: 400; line-height: 1.35; }}
  .turbo-guard-note {{
    display: none; align-items: center; justify-content: space-between; gap: 10px;
    padding: 7px 11px; border-radius: 7px; background: var(--amber-soft);
    border: 1px solid rgba(245, 158, 11, 0.4); font-size: 11px; color: #fde68a;
  }}
  .turbo-guard-note.show {{ display: flex; }}

  /* FS-028: Visual Style Bar, Auto-Base Badge, 20/30 Steps, Provenance & Styles Category */
  .provenance-box {{
    display: none; flex-direction: column; gap: 7px; padding: 9px 11px; margin-bottom: 10px;
    border-radius: 8px; background: rgba(139, 92, 246, 0.08); border: 1px solid rgba(167, 139, 250, 0.34);
    font-size: 11.5px;
  }}
  .provenance-box.show {{ display: flex; }}
  .provenance-row {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .provenance-row input[type="text"] {{
    flex: 1; min-width: 150px; padding: 5px 8px; border-radius: 6px;
    border: 1px solid var(--border-strong); background: var(--bg-inset); color: var(--text); font-size: 11.5px;
  }}
  .provenance-pill {{
    display: inline-flex; align-items: center; gap: 4px; padding: 1px 6px; border-radius: 999px;
    font-family: var(--mono); font-size: 9.5px; font-weight: 700; letter-spacing: 0.03em;
    background: rgba(167, 139, 250, 0.16); color: #ddd6fe; border: 1px solid rgba(167, 139, 250, 0.45);
  }}
  .kind-badge.kind-style {{ background: rgba(236, 72, 153, 0.18); color: #fbcfe8; border: 1px solid rgba(244, 114, 182, 0.5); }}
  .ref-pill.style {{ background: rgba(236, 72, 153, 0.14); border-color: rgba(244, 114, 182, 0.5); color: #fbcfe8; }}
  .visual-style-bar {{
    display: flex; flex-direction: column; gap: 10px; padding: 12px 14px; margin-bottom: 14px;
    border-radius: 10px; background: var(--bg-card); border: 1px solid var(--border-strong);
  }}
  .visual-style-bar.stylized-active {{
    border-color: rgba(167, 139, 250, 0.55); background: rgba(139, 92, 246, 0.06);
  }}
  .visual-style-top {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
  .visual-style-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; flex: 1; min-width: 240px; }}
  .visual-style-controls select {{
    padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border-strong);
    background: var(--bg-inset); color: var(--text); font-size: 12px; font-weight: 600;
  }}
  .visual-style-controls input[type="text"] {{
    flex: 1; min-width: 220px; padding: 6px 10px; border-radius: 6px;
    border: 1px solid var(--border-strong); background: var(--bg-inset); color: var(--text); font-size: 12px;
  }}
  .stylized-base-badge {{
    display: none; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
    font-family: var(--mono); font-size: 10.5px; font-weight: 800; letter-spacing: 0.03em;
    background: rgba(167, 139, 250, 0.2); border: 1px solid rgba(196, 181, 253, 0.6); color: #ede9fe;
  }}
  .stylized-base-badge.show {{ display: inline-flex; }}
  .base-steps-group {{
    display: none; align-items: center; gap: 6px; font-size: 11px; font-family: var(--mono);
  }}
  .base-steps-group.show {{ display: inline-flex; }}
  .turbo-stylized-advisory {{
    display: none; align-items: center; justify-content: space-between; gap: 10px;
    padding: 7px 10px; border-radius: 7px; background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(245, 158, 11, 0.45); font-size: 11px; color: #fde68a;
  }}
  .turbo-stylized-advisory.show {{ display: flex; }}
  .style-stale-banner {{
    display: none; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    padding: 8px 11px; border-radius: 7px; background: rgba(220, 38, 38, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.48); font-size: 11px; color: #fecaca;
  }}
  .style-stale-banner.show {{ display: flex; }}
  .prov-toggle-btn {{
    padding: 2px 6px; border-radius: 4px; font-family: var(--mono); font-size: 9.5px; font-weight: 700;
    cursor: pointer; border: 1px solid rgba(148, 163, 184, 0.45); background: rgba(15, 23, 42, 0.72); color: #cbd5e1;
  }}
  .prov-toggle-btn.keep-as-is {{
    border-color: rgba(34, 197, 94, 0.55); background: rgba(34, 197, 94, 0.16); color: #86efac;
  }}
  .prov-toggle-btn.restyle {{
    border-color: rgba(245, 158, 11, 0.5); background: rgba(245, 158, 11, 0.14); color: #fde68a;
  }}
  .attr-fixed-badge {{
    padding: 1px 5px; border-radius: 4px; font-family: var(--mono); font-size: 9px; font-weight: 700;
    background: rgba(236, 72, 153, 0.22); color: #fbcfe8; border: 1px solid rgba(244, 114, 182, 0.45);
  }}
  .sticky-profile-badge.profile-base {{
    border-color: rgba(167, 139, 250, 0.6); background: rgba(139, 92, 246, 0.16);
  }}

  .channel-grid {{ display: grid; grid-template-columns: 432px 1fr; gap: 18px; align-items: start; }}
  @media (max-width: 1120px) {{ .channel-grid {{ grid-template-columns: 1fr; }} }}
  .rail-stack, .stage-stack {{ display: flex; flex-direction: column; gap: 14px; min-width: 0; }}
  .panel-title-wrap {{ display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: nowrap; overflow: hidden; }}
  .channel-grid .panel-title {{ white-space: nowrap; flex-shrink: 0; }}
  .panel-sub-tag {{ font-family: var(--mono); font-size: 10px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

  .pool-toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding: 7px 9px; margin-bottom: 10px; border-radius: 7px;
    background: var(--bg-inset); border: 1px solid var(--border);
  }}
  .pool-toolbar-group {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .rand-metric {{ font-family: var(--mono); font-size: 9.5px; color: #86efac; background: rgba(34, 197, 94, 0.1); border: 1px solid rgba(34, 197, 94, 0.28); padding: 2px 6px; border-radius: 4px; }}
  .inline-err-strip {{
    display: none; padding: 7px 10px; margin-bottom: 8px; border-radius: 6px;
    background: rgba(220, 38, 38, 0.16); border: 1px solid rgba(239, 68, 68, 0.48);
    font-size: 11px; color: #fecaca; line-height: 1.4;
  }}
  .inline-err-strip.show {{ display: block; }}

  .cast-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(114px, 126px)); gap: 9px; }}
  .cast-tile {{
    position: relative; background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px;
    overflow: hidden; display: flex; flex-direction: column; transition: border-color 0.14s ease, opacity 0.14s ease;
  }}
  .cast-tile.selected {{ border-color: var(--crimson-bright); box-shadow: 0 0 0 1px rgba(239, 68, 68, 0.38); }}
  .cast-tile.excluded {{ opacity: 0.52; border-style: dashed; border-color: var(--border-strong); }}
  .cast-tile.excluded .cast-thumb img {{ filter: grayscale(0.82); }}
  .cast-thumb {{ width: 100%; aspect-ratio: 1 / 1; background: #141720; display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden; cursor: pointer; }}
  .cast-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .picture-slot-pill, .subject-slot-pill {{
    position: absolute; top: 5px; left: 5px; font-family: var(--mono); font-size: 9.5px; font-weight: 800;
    padding: 2px 6px; border-radius: 4px; background: var(--crimson); color: #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.45);
  }}
  .cast-tile:not(.selected) .picture-slot-pill, .cast-tile:not(.selected) .subject-slot-pill {{ display: none; }}
  .cast-foot {{ padding: 6px 7px; display: flex; flex-direction: column; gap: 5px; }}
  .cast-name {{ font-size: 10.5px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .cast-dim {{ font-family: var(--mono); font-size: 9.5px; color: var(--text-muted); }}
  .pool-pill-btn {{
    width: 100%; justify-content: center; padding: 3px 6px; font-family: var(--mono); font-size: 9.5px; font-weight: 700;
    border-radius: 4px; letter-spacing: 0.03em;
  }}
  .pool-pill-btn.in-pool {{ background: rgba(34, 197, 94, 0.12); border-color: rgba(34, 197, 94, 0.42); color: #86efac; }}
  .pool-pill-btn.excluded {{ background: rgba(107, 114, 128, 0.15); border-color: var(--border-strong); color: var(--text-muted); }}

  /* Physical Assets Mini-Grid in Channel Rail */
  .asset-mini-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }}
  .asset-tile {{
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; padding: 8px 9px;
    display: flex; flex-direction: column; gap: 5px; min-width: 0; transition: border-color 0.14s ease, opacity 0.14s ease;
  }}
  .asset-tile.bound-weapon {{ border-color: rgba(245, 158, 11, 0.58); background: rgba(245, 158, 11, 0.07); }}
  .asset-tile.bound-prop {{ border-color: rgba(167, 139, 250, 0.58); background: rgba(167, 139, 250, 0.07); }}
  .asset-tile.bound-vehicle {{ border-color: rgba(251, 146, 60, 0.58); background: rgba(251, 146, 60, 0.07); }}
  .asset-tile.excluded {{ opacity: 0.48; border-style: dashed; }}
  .asset-tile-top {{ display: flex; align-items: center; justify-content: space-between; gap: 5px; }}
  .asset-bind-tag {{ font-family: var(--mono); font-size: 8.5px; font-weight: 800; color: #86efac; text-transform: uppercase; letter-spacing: 0.04em; }}
  .asset-fname {{ font-family: var(--mono); font-size: 10.5px; font-weight: 600; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .asset-path {{ font-family: var(--mono); font-size: 9.5px; color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}

  .zero-set-banner {{
    display: none; align-items: flex-start; gap: 8px; padding: 8px 10px; margin-bottom: 10px; border-radius: 7px;
    background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.35);
    font-size: 11px; color: #bae6fd; line-height: 1.4;
  }}
  .zero-set-banner.show {{ display: flex; }}
  .sets-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(176px, 1fr)); gap: 9px; margin-bottom: 10px; }}
  .set-tile {{ position: relative; background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; display: flex; flex-direction: column; transition: opacity 0.14s ease; }}
  .set-tile.selected {{ border-color: var(--blue); box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.38); }}
  .set-tile.excluded {{ opacity: 0.48; border-style: dashed; }}
  .set-tile.excluded .set-thumb img {{ filter: grayscale(0.8); }}
  .set-thumb {{ width: 100%; aspect-ratio: 16 / 9; background: #0a0b0f; position: relative; overflow: hidden; cursor: pointer; }}
  .set-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .set-badge {{
    position: absolute; top: 5px; left: 5px; font-family: var(--mono); font-size: 9.5px; font-weight: 700;
    padding: 2px 6px; border-radius: 4px; background: rgba(12, 13, 17, 0.88); color: var(--xenon);
    border: 1px solid rgba(56, 189, 248, 0.55);
  }}
  .set-tile:not(.selected) .set-badge {{ opacity: 0.65; border-color: var(--border); color: var(--text-dim); }}
  .set-foot {{ padding: 6px 8px; display: flex; flex-direction: column; gap: 5px; }}
  .set-foot-top {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; }}
  .set-name {{ font-size: 10.5px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

  .mini-drop {{
    border: 1.5px dashed var(--border-strong); border-radius: 8px; padding: 9px 12px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    background: rgba(255,255,255,0.015); font-size: 11px; color: var(--text-dim);
  }}
  .music-list {{ display: flex; flex-direction: column; gap: 7px; margin-bottom: 10px; }}
  .music-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 10px; border-radius: 7px; background: var(--bg-card); border: 1px solid var(--border); cursor: pointer;
  }}
  .music-row.active {{ border-color: var(--green); background: rgba(34, 197, 94, 0.08); }}
  .music-left {{ display: flex; align-items: center; gap: 8px; min-width: 0; }}
  .music-radio {{ width: 14px; height: 14px; border-radius: 50%; border: 2px solid var(--border-strong); flex-shrink: 0; display: flex; align-items: center; justify-content: center; }}
  .music-row.active .music-radio {{ border-color: var(--green); }}
  .music-row.active .music-radio::after {{ content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--green); }}
  .music-meta {{ min-width: 0; }}
  .music-name {{ font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .music-sub {{ font-family: var(--mono); font-size: 10px; color: var(--text-dim); }}
  .music-mix-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding: 7px 10px; border-radius: 7px; background: var(--bg-inset); border: 1px solid var(--border);
    font-family: var(--mono); font-size: 10px; color: var(--text-dim); margin-bottom: 9px;
  }}
  .music-mix-bar.external-active {{ border-color: rgba(34, 197, 94, 0.38); background: rgba(34, 197, 94, 0.06); color: #86efac; }}
  .music-mix-bar.native-active {{ border-color: rgba(167, 139, 250, 0.42); background: rgba(167, 139, 250, 0.08); color: #ddd6fe; }}

  /* Voice Timbre References (<Audio 1..3>) */
  .voice-auto-dial-banner {{
    display: none; align-items: flex-start; gap: 8px; padding: 7px 10px; margin-bottom: 9px; border-radius: 7px;
    background: rgba(167, 139, 250, 0.1); border: 1px solid rgba(167, 139, 250, 0.42);
    font-size: 10.5px; color: #ddd6fe; line-height: 1.4;
  }}
  .voice-auto-dial-banner.show {{ display: flex; }}
  .voice-list {{ display: flex; flex-direction: column; gap: 7px; margin-bottom: 10px; }}
  .voice-row {{
    display: flex; flex-direction: column; gap: 6px; padding: 8px 10px; border-radius: 7px;
    background: var(--bg-card); border: 1px solid var(--border); cursor: pointer;
    transition: border-color 0.14s ease, background 0.14s ease;
  }}
  .voice-row.active {{ border-color: rgba(167, 139, 250, 0.7); background: rgba(167, 139, 250, 0.09); }}
  .voice-top-line {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .voice-left {{ display: flex; align-items: center; gap: 8px; min-width: 0; }}
  .voice-slot-pill {{
    font-family: var(--mono); font-size: 9.5px; font-weight: 800; padding: 2px 6px; border-radius: 4px;
    background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text-muted); flex-shrink: 0;
  }}
  .voice-row.active .voice-slot-pill {{ background: rgba(167, 139, 250, 0.22); border-color: rgba(167, 139, 250, 0.65); color: #ede9fe; }}
  .voice-controls-row {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding-top: 5px;
    border-top: 1px dashed rgba(167, 139, 250, 0.25);
  }}
  .voice-select {{
    background: var(--bg-inset); border: 1px solid rgba(167, 139, 250, 0.4); color: var(--text);
    border-radius: 5px; padding: 3px 6px; font-family: var(--mono); font-size: 10px; max-width: 100%;
  }}
  .voice-thumb-placeholder {{
    width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 8px; padding: 10px; background: linear-gradient(145deg, rgba(167, 139, 250, 0.14), rgba(56, 189, 248, 0.08));
    color: #ddd6fe; font-family: var(--mono); font-size: 11px; font-weight: 700; text-align: center;
  }}
  .voice-card-audio {{ width: 100%; height: 30px; margin-top: 2px; }}
  .kind-voice {{ background: rgba(167, 139, 250, 0.22); border: 1px solid rgba(167, 139, 250, 0.55); color: #ede9fe; }}

  .composer-controls {{ display: flex; flex-direction: column; gap: 11px; }}
  .premise-stack {{ display: flex; flex-direction: column; gap: 8px; }}
  .premise-header-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .premise-input {{
    width: 100%; min-height: 68px; resize: vertical; background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 8px; padding: 9px 11px; font-family: var(--sans); font-size: 12.5px; line-height: 1.45;
  }}
  .premise-input:focus {{ outline: none; border-color: var(--crimson-bright); }}

  .seed-bank-drawer {{
    background: var(--bg-inset); border: 1px solid var(--border-strong); border-radius: 8px;
    padding: 10px 12px; display: flex; flex-direction: column; gap: 9px;
  }}
  .seed-bank-drawer.collapsed {{ display: none; }}
  .seed-bank-top {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .seed-filter-pills {{ display: flex; flex-wrap: wrap; gap: 4px; }}
  .filter-pill {{
    padding: 3px 8px; border-radius: 999px; font-family: var(--mono); font-size: 10px; font-weight: 600;
    background: var(--bg-card); border: 1px solid var(--border); color: var(--text-dim); cursor: pointer;
  }}
  .filter-pill.active {{ background: var(--crimson-soft); border-color: var(--crimson-bright); color: #fff; }}
  .seed-form {{
    display: none; flex-direction: column; gap: 7px; padding: 9px 10px; border-radius: 7px;
    background: var(--bg-card); border: 1px solid var(--border-strong);
  }}
  .seed-form.open {{ display: flex; }}
  .seed-form-row {{ display: flex; gap: 7px; flex-wrap: wrap; }}
  .seed-form input, .seed-form select, .seed-form textarea {{
    background: var(--bg); border: 1px solid var(--border-strong); color: var(--text);
    border-radius: 6px; padding: 6px 8px; font-size: 11.5px; font-family: var(--sans);
  }}
  .seed-list {{ display: flex; flex-direction: column; gap: 6px; max-height: 260px; overflow-y: auto; padding-right: 3px; }}
  .seed-item {{
    display: grid; grid-template-columns: 18px 1fr auto; gap: 8px; align-items: start;
    padding: 8px 10px; border-radius: 7px; background: var(--bg-card); border: 1px solid var(--border);
    transition: border-color 0.12s ease, background 0.12s ease;
  }}
  .seed-item.loaded {{ border-color: var(--crimson-bright); border-left: 3px solid var(--crimson-bright); background: rgba(220, 38, 38, 0.08); }}
  .seed-item.disabled {{ opacity: 0.45; }}
  .seed-item input[type="checkbox"] {{ margin-top: 3px; accent-color: var(--green); cursor: pointer; }}
  .seed-content {{ min-width: 0; cursor: pointer; }}
  .seed-meta {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 3px; }}
  .seed-title {{ font-size: 11.5px; font-weight: 700; color: var(--text); }}
  .seed-tag {{
    font-family: var(--mono); font-size: 9px; font-weight: 700; text-transform: uppercase;
    padding: 1px 6px; border-radius: 999px; border: 1px solid var(--border-strong); color: var(--text-dim);
  }}
  .seed-tag.flagship {{ background: var(--amber-soft); border-color: rgba(245, 158, 11, 0.45); color: #fde68a; }}
  .seed-tag.armor {{ background: var(--blue-soft); border-color: rgba(56, 189, 248, 0.4); color: #bae6fd; }}
  .seed-tag.escalation {{ background: var(--crimson-soft); border-color: rgba(239, 68, 68, 0.4); color: #fca5a5; }}
  .seed-tag.stunt {{ background: var(--violet-soft); border-color: rgba(167, 139, 250, 0.45); color: #ddd6fe; }}
  .seed-tag.brawl {{ background: var(--orange-soft); border-color: rgba(251, 146, 60, 0.45); color: #fed7aa; }}
  .seed-tag.bystander {{ background: rgba(148, 163, 184, 0.15); border-color: rgba(148, 163, 184, 0.35); color: #cbd5e1; }}
  .seed-tag.custom {{ background: var(--green-soft); border-color: rgba(34, 197, 94, 0.35); color: #86efac; }}
  .seed-bind-badge {{
    font-family: var(--mono); font-size: 9.5px; padding: 1px 6px; border-radius: 4px;
    background: var(--green-soft); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.35);
  }}
  .seed-bind-badge.optional {{
    background: rgba(156, 163, 175, 0.08); color: var(--text-muted); border-color: var(--border);
  }}
  .seed-text {{ font-size: 11px; color: var(--text-dim); line-height: 1.4; }}
  .seed-actions {{ display: flex; gap: 4px; flex-shrink: 0; }}
  .seed-pin-picker {{
    grid-column: 2 / 4; margin-top: 6px; padding: 7px 9px; border-radius: 6px;
    background: var(--bg-inset); border: 1px solid var(--border-strong);
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11px;
  }}
  .seed-pin-picker select {{
    font-family: var(--mono); font-size: 10.5px; padding: 3px 7px; background: var(--bg-card);
    border: 1px solid var(--border-strong); color: var(--text); border-radius: 5px;
  }}

  .controls-bar {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
  .ctrl-group {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .ctrl-label {{ font-family: var(--mono); font-size: 10px; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-muted); }}
  .seg-inline {{ display: inline-flex; gap: 3px; background: var(--bg-inset); padding: 3px; border-radius: 7px; border: 1px solid var(--border); }}
  .seg-opt {{ padding: 4px 8px; font-size: 11px; font-weight: 600; border-radius: 5px; border: 1px solid transparent; background: transparent; color: var(--text-dim); }}
  .seg-opt.active {{ background: var(--crimson); color: #fff; border-color: var(--crimson-bright); }}
  .seg-opt.active-blue {{ background: var(--blue-soft); color: var(--xenon); border-color: rgba(56, 189, 248, 0.5); }}
  .seg-opt.active-green {{ background: var(--green-soft); color: #86efac; border-color: rgba(34, 197, 94, 0.5); }}
  .backend-select {{ background: var(--bg-inset); border: 1px solid var(--border-strong); color: var(--text); border-radius: 7px; padding: 6px 9px; font-family: var(--mono); font-size: 11px; }}
  .autopilot-toggle {{
    display: inline-flex; align-items: center; gap: 7px; padding: 4px 9px; border-radius: 7px;
    background: var(--bg-inset); border: 1px solid var(--border); font-size: 11px; color: var(--text-dim); cursor: pointer;
  }}
  .autopilot-toggle input {{ accent-color: var(--amber); cursor: pointer; }}
  .autopilot-toggle.on {{ border-color: rgba(245, 158, 11, 0.5); background: var(--amber-soft); color: #fde68a; }}
  .toggle-pill {{
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 9px; border-radius: 7px;
    background: var(--bg-inset); border: 1px solid var(--border); font-size: 11px; color: var(--text-dim); cursor: pointer; font-weight: 600;
  }}
  .toggle-pill input {{ accent-color: var(--crimson-bright); cursor: pointer; margin: 0; }}
  .toggle-pill.on-crimson {{ border-color: rgba(239, 68, 68, 0.55); background: rgba(220, 38, 38, 0.14); color: #fecaca; }}

  .compiler-telemetry {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 12px; border-radius: 7px; background: rgba(56, 189, 248, 0.07);
    border: 1px solid rgba(56, 189, 248, 0.25); font-family: var(--mono); font-size: 11px; color: #bae6fd;
  }}
  .compiler-telemetry.verbatim {{ background: rgba(156, 163, 175, 0.08); border-color: var(--border-strong); color: var(--text-dim); }}
  .compiler-telemetry.error {{ background: rgba(220, 38, 38, 0.14); border-color: rgba(220, 38, 38, 0.45); color: #fecaca; }}
  .term-chips {{ display: flex; flex-wrap: wrap; gap: 4px; }}
  .term-chip {{ padding: 1px 6px; border-radius: 4px; background: rgba(12, 13, 17, 0.7); border: 1px solid rgba(56, 189, 248, 0.3); font-size: 10px; color: var(--xenon); }}

  .arc-strip {{ display: flex; gap: 5px; padding: 10px 15px; background: var(--bg-inset); border-bottom: 1px solid var(--border); overflow-x: auto; }}
  .arc-strip:empty {{ display: none; }}
  .arc-seg {{ min-width: 0; padding: 6px 8px; border-radius: 6px; background: var(--bg-card); border: 1px solid var(--border); display: flex; flex-direction: column; gap: 3px; }}
  .arc-seg-top {{ display: flex; justify-content: space-between; align-items: center; font-family: var(--mono); font-size: 9.5px; color: var(--text-muted); gap: 4px; white-space: nowrap; }}
  .arc-seg-f {{ font-weight: 800; padding: 1px 4px; border-radius: 3px; background: rgba(255,255,255,0.06); color: #fde68a; }}
  .arc-seg-f.ext {{ color: #7dd3fc; }}
  .arc-seg-role {{ font-size: 11px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .arc-seg-cam {{ font-family: var(--mono); font-size: 9px; color: var(--text-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .arc-meter {{ height: 3px; border-radius: 99px; background: var(--border); overflow: hidden; margin-top: 2px; }}
  .arc-meter-fill {{ height: 100%; background: linear-gradient(90deg, var(--crimson), var(--amber)); }}
  .arc-meter-fill.ext {{ background: linear-gradient(90deg, var(--blue), #818cf8); }}
  .full-premise-strip {{
    display: none; padding: 8px 15px; background: rgba(14, 16, 22, 0.68); border-bottom: 1px solid var(--border);
    font-family: var(--mono); font-size: 10px; color: var(--text-dim); line-height: 1.45; word-break: break-word;
  }}
  .full-premise-strip.show {{ display: block; }}
  .full-premise-strip strong {{ color: #86efac; }}

  /* Native 6-Section Ref2VA Clip Cards */
  .clip-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .clip-card {{ background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 9px; overflow: hidden; display: flex; flex-direction: column; }}
  .clip-card-head {{ padding: 8px 12px; background: rgba(12, 13, 17, 0.65); border-bottom: 1px solid var(--border); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 7px; }}
  .clip-head-left {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }}
  .clip-num {{ font-family: var(--mono); font-size: 11px; font-weight: 800; padding: 2px 7px; border-radius: 4px; background: var(--crimson); color: #fff; }}
  .clip-tc {{ font-family: var(--mono); font-size: 10.5px; color: var(--text-dim); }}
  .clip-frames-select {{
    background: var(--bg-inset); border: 1px solid rgba(56, 189, 248, 0.45); color: #bae6fd;
    border-radius: 5px; padding: 2px 6px; font-family: var(--mono); font-size: 10px; font-weight: 700; cursor: pointer;
  }}
  .clip-frames-select.ext {{ border-color: rgba(56, 189, 248, 0.55); color: #bae6fd; }}
  .clip-seed-pill {{ font-family: var(--mono); font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 999px; background: var(--amber-soft); border: 1px solid rgba(245, 158, 11, 0.42); color: #fde68a; }}
  .clip-head-right {{ display: flex; align-items: center; gap: 6px; }}
  .seed-box {{ display: inline-flex; align-items: center; gap: 4px; padding: 3px 7px; border-radius: 6px; background: var(--bg-inset); border: 1px solid var(--border); font-family: var(--mono); font-size: 10px; color: var(--text-dim); }}
  .seed-box input {{ width: 78px; background: transparent; border: none; color: var(--text); font-family: var(--mono); font-size: 10px; }}
  .clip-card-body {{ padding: 11px 12px; display: flex; flex-direction: column; gap: 9px; }}
  .clip-refs-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .ref-pills {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
  .ref-pill {{ display: inline-flex; align-items: center; gap: 5px; padding: 3px 8px; border-radius: 999px; background: var(--bg-inset); border: 1px solid var(--border-strong); font-family: var(--mono); font-size: 10px; color: var(--text); }}
  .ref-pill.person, .ref-pill.subj {{ border-color: rgba(239, 68, 68, 0.5); }}
  .ref-pill.person strong, .ref-pill.subj strong {{ color: #fca5a5; }}
  .ref-pill.weapon {{ border-color: rgba(245, 158, 11, 0.55); }}
  .ref-pill.weapon strong {{ color: #fde68a; }}
  .ref-pill.prop {{ border-color: rgba(167, 139, 250, 0.55); }}
  .ref-pill.prop strong {{ color: #ddd6fe; }}
  .ref-pill.vehicle {{ border-color: rgba(251, 146, 60, 0.55); }}
  .ref-pill.vehicle strong {{ color: #fed7aa; }}
  .ref-pill.set {{ border-color: rgba(56, 189, 248, 0.5); }}
  .ref-pill.set strong {{ color: #7dd3fc; }}
  .ref-pill.voice {{ border-color: rgba(167, 139, 250, 0.65); background: rgba(167, 139, 250, 0.1); }}
  .ref-pill.voice strong {{ color: #ddd6fe; }}
  .ref-pill-rm {{ background: transparent; border: none; color: var(--text-muted); padding: 0 2px; font-size: 11px; line-height: 1; cursor: pointer; }}
  .ref-pill-rm:hover {{ color: #fca5a5; background: transparent; }}
  .clip-attach-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 9px; border-radius: 6px; background: var(--bg-inset); border: 1px solid var(--border-strong); font-size: 11px; }}
  .clip-attach-bar select {{ font-family: var(--mono); font-size: 10.5px; padding: 3px 7px; background: var(--bg-card); border: 1px solid var(--border-strong); color: var(--text); border-radius: 5px; }}
  .guard-chips {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-family: var(--mono); font-size: 10px; }}
  .guard-ok {{ color: #86efac; background: var(--green-soft); border: 1px solid rgba(34, 197, 94, 0.35); padding: 2px 7px; border-radius: 4px; }}
  .guard-warn {{ color: #fde68a; background: var(--amber-soft); border: 1px solid rgba(245, 158, 11, 0.4); padding: 2px 7px; border-radius: 4px; }}
  .guard-err {{ color: #fecaca; background: rgba(220, 38, 38, 0.25); border: 1px solid rgba(239, 68, 68, 0.5); padding: 2px 7px; border-radius: 4px; }}
  .guard-mode {{ color: #bae6fd; background: var(--blue-soft); border: 1px solid rgba(56, 189, 248, 0.35); padding: 2px 7px; border-radius: 4px; }}
  .clip-prompt {{
    width: 100%; min-height: 320px; resize: vertical; padding: 10px 12px;
    background: var(--bg-inset); border: 1px solid var(--border); border-radius: 7px;
    color: var(--text); font-family: var(--mono); font-size: 11px; line-height: 1.48;
  }}
  .clip-prompt:focus {{ outline: none; border-color: var(--crimson-bright); }}
  .clip-card-foot {{ padding: 7px 12px; background: rgba(12, 13, 17, 0.35); border-top: 1px solid var(--border); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; font-family: var(--mono); font-size: 10px; color: var(--text-muted); }}
  .approve-bar {{ padding: 12px 15px; background: rgba(14, 16, 22, 0.92); border-top: 1px solid var(--border-strong); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
  .approve-summary {{ font-size: 12px; color: var(--text-dim); display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
  .approve-summary strong {{ color: var(--text); font-family: var(--mono); font-size: 11.5px; word-break: break-all; }}

  /* + New Channel Modal */
  .modal-backdrop {{
    display: none; position: fixed; inset: 0; background: rgba(7, 8, 12, 0.78); backdrop-filter: blur(5px);
    z-index: 60; align-items: center; justify-content: center; padding: 20px; overflow-y: auto;
  }}
  .modal-backdrop.open {{ display: flex; }}
  .modal-card {{
    width: 100%; max-width: 760px; background: var(--bg-elev); border: 1px solid var(--border-strong);
    border-top: 3px solid var(--crimson-bright); border-radius: 12px; box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65);
    overflow: hidden;
  }}
  .modal-header {{ padding: 15px 20px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; }}
  .modal-header h2 {{ margin: 0; font-size: 15px; font-weight: 700; display: flex; align-items: center; gap: 8px; }}
  .modal-body {{ padding: 18px 20px; display: flex; flex-direction: column; gap: 13px; }}
  .modal-row-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  @media (max-width: 680px) {{ .modal-row-2 {{ grid-template-columns: 1fr; }} }}
  .modal-body .field {{ margin-bottom: 0; }}
  .modal-body .field input, .modal-body .field textarea, .modal-body .field select {{
    font-family: var(--sans); font-size: 12.5px; background: var(--bg-inset);
  }}
  .modal-body .field input.mono {{ font-family: var(--mono); }}
  .slug-status {{ font-family: var(--mono); font-size: 10.5px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .slug-status.valid {{ color: #86efac; }}
  .slug-status.invalid {{ color: #fca5a5; }}
  .drive-path-preview {{
    font-family: var(--mono); font-size: 10.5px; color: var(--text-dim); padding: 7px 10px;
    border-radius: 6px; background: var(--bg-inset); border: 1px solid var(--border); word-break: break-all;
  }}
  .preset-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 3px; }}
  .modal-footer {{ padding: 13px 20px; border-top: 1px solid var(--border); background: rgba(12, 13, 17, 0.5); display: flex; justify-content: flex-end; gap: 8px; }}

  /* Character Swap (Video-to-Video) Studio Workspace */
  .swap-workspace {{ display: none; flex-direction: column; gap: 16px; }}
  .swap-workspace.active {{ display: flex; }}
  .swap-media-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-items: start; }}
  @media (max-width: 980px) {{ .swap-media-grid {{ grid-template-columns: 1fr; }} }}
  .swap-dropzone {{
    border: 1.5px dashed var(--border-strong); border-radius: 9px; padding: 12px 14px;
    background: var(--bg-inset); text-align: center; cursor: pointer; transition: border-color 0.15s, background 0.15s;
    margin-bottom: 10px;
  }}
  .swap-dropzone:hover, .swap-dropzone.dragover {{ border-color: var(--crimson-bright); background: rgba(239, 68, 68, 0.08); }}
  .swap-dropzone-title {{ font-size: 12px; font-weight: 600; color: var(--text); }}
  .swap-dropzone-sub {{ font-size: 10.5px; color: var(--text-muted); font-family: var(--mono); margin-top: 3px; }}
  .swap-upload-status {{ display: none; margin: 0 0 9px; padding: 6px 9px; border-radius: 6px; background: var(--bg-inset); border: 1px solid var(--border); font-family: var(--mono); font-size: 10.5px; color: #bae6fd; }}
  .swap-upload-status.show {{ display: block; }}
  .swap-upload-status.err {{ color: #fca5a5; border-color: rgba(239, 68, 68, 0.45); }}
  .swap-upload-status.ok {{ color: #86efac; border-color: rgba(34, 197, 94, 0.45); }}
  .swap-video-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; max-height: 280px; overflow-y: auto; padding-right: 2px; }}
  .swap-video-tile {{
    border: 1.5px solid var(--border); border-radius: 8px; overflow: hidden; background: var(--bg-inset);
    cursor: pointer; transition: border-color 0.14s, transform 0.1s; display: flex; flex-direction: column;
  }}
  .swap-video-tile:hover {{ border-color: var(--border-strong); }}
  .swap-video-tile.selected {{ border-color: var(--crimson-bright); box-shadow: 0 0 0 1px rgba(239, 68, 68, 0.45); }}
  .swap-video-thumb {{ position: relative; aspect-ratio: 16 / 9; background: #07080c; overflow: hidden; }}
  .swap-video-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .swap-slot-badge {{
    position: absolute; top: 5px; left: 5px; padding: 2px 6px; border-radius: 999px;
    font-family: var(--mono); font-size: 9.5px; font-weight: 700; background: rgba(9, 10, 14, 0.86);
    color: var(--text-dim); border: 1px solid var(--border-strong);
  }}
  .swap-video-tile.selected .swap-slot-badge, .swap-char-tile.selected .swap-slot-badge {{
    background: var(--crimson); color: #fff; border-color: var(--crimson-bright);
  }}
  .swap-dur-badge {{
    position: absolute; bottom: 5px; right: 5px; padding: 1px 5px; border-radius: 4px;
    font-family: var(--mono); font-size: 9.5px; background: rgba(9, 10, 14, 0.85); color: #e2e8f0;
  }}
  .swap-tile-foot {{ padding: 6px 7px; display: flex; flex-direction: column; gap: 3px; }}
  .swap-tile-name {{ font-size: 11px; font-weight: 600; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .swap-tile-meta {{ font-family: var(--mono); font-size: 9.5px; color: var(--text-muted); display: flex; flex-wrap: wrap; gap: 4px; }}
  .swap-preview-box {{
    margin-top: 10px; padding: 10px; border-radius: 8px; background: var(--bg-inset);
    border: 1px solid var(--border-strong); display: none; flex-direction: column; gap: 8px;
  }}
  .swap-preview-box.show {{ display: flex; }}
  .swap-preview-box video {{ width: 100%; max-height: 240px; border-radius: 6px; background: #000; display: block; }}
  .swap-geo-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-family: var(--mono); font-size: 10.5px; color: var(--text-dim); }}
  .swap-advisory-bar {{
    display: none; padding: 8px 10px; border-radius: 7px; background: var(--amber-soft);
    border: 1px solid rgba(245, 158, 11, 0.45); color: #fde68a; font-size: 11.5px;
    align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
  }}
  .swap-advisory-bar.show {{ display: flex; }}
  .swap-char-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 8px; max-height: 280px; overflow-y: auto; padding-right: 2px; }}
  .swap-char-tile {{
    border: 1.5px solid var(--border); border-radius: 8px; overflow: hidden; background: var(--bg-inset);
    cursor: pointer; transition: border-color 0.14s; display: flex; flex-direction: column;
  }}
  .swap-char-tile.selected {{ border-color: var(--crimson-bright); box-shadow: 0 0 0 1px rgba(239, 68, 68, 0.45); }}
  .swap-char-thumb {{ position: relative; aspect-ratio: 1 / 1; background: #07080c; overflow: hidden; }}
  .swap-char-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .swap-gemini-opt {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    margin-bottom: 10px; padding: 7px 10px; border-radius: 7px; background: var(--bg-inset);
    border: 1px solid var(--border); font-size: 11.5px; color: var(--text-dim);
  }}
  .swap-gemini-opt label {{ display: inline-flex; align-items: center; gap: 6px; cursor: pointer; color: var(--text); font-weight: 500; }}
  .swap-ortho-inline {{
    display: none; margin-bottom: 10px; padding: 10px; border-radius: 8px;
    background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.35);
    flex-direction: column; gap: 8px;
  }}
  .swap-ortho-inline.show {{ display: flex; }}
  .swap-ortho-compare {{ display: grid; grid-template-columns: 92px 1fr; gap: 10px; align-items: center; }}
  .swap-ortho-compare img {{ width: 100%; max-height: 150px; object-fit: contain; border-radius: 6px; background: #07080c; border: 1px solid var(--border); }}
  .swap-settings-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
  @media (max-width: 900px) {{ .swap-settings-grid {{ grid-template-columns: 1fr; }} }}
  .swap-field-card {{
    background: var(--bg-inset); border: 1px solid var(--border); border-radius: 8px;
    padding: 9px 10px; display: flex; flex-direction: column; gap: 6px;
  }}
  .swap-field-card label {{ font-size: 11px; font-weight: 600; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.04em; }}
  .swap-field-card input, .swap-field-card select {{
    width: 100%; background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 6px;
    padding: 6px 8px; color: var(--text); font-size: 12px; font-family: var(--mono);
  }}
  .swap-field-row {{ display: flex; gap: 6px; align-items: center; }}
  .swap-advanced-details {{
    margin-top: 10px; border: 1px solid var(--border); border-radius: 8px; background: var(--bg-inset); padding: 8px 10px;
  }}
  .swap-advanced-details summary {{ cursor: pointer; font-size: 11.5px; font-weight: 600; color: var(--text-dim); }}
  .swap-mask-toggle-bar {{
    margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: rgba(56, 189, 248, 0.08);
    border: 1px solid rgba(56, 189, 248, 0.35); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .swap-mask-toggle-bar label {{ display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-size: 12.5px; font-weight: 600; color: var(--text); }}
  .swap-prompt-textarea {{
    width: 100%; min-height: 220px; resize: vertical; padding: 10px 12px; background: var(--bg-inset);
    border: 1px solid var(--border); border-radius: 7px; color: var(--text); font-family: var(--mono);
    font-size: 11px; line-height: 1.48;
  }}
  .swap-job-card {{
    border: 1px solid var(--border-strong); border-radius: 10px; background: var(--bg-inset);
    overflow: hidden; margin-bottom: 12px;
  }}
  .swap-job-head {{
    padding: 10px 12px; border-bottom: 1px solid var(--border); display: flex; flex-wrap: wrap;
    align-items: center; justify-content: space-between; gap: 8px; background: rgba(255, 255, 255, 0.02);
  }}
  .swap-job-pill {{
    display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
    font-family: var(--mono); font-size: 10px; font-weight: 700; text-transform: uppercase;
  }}
  .swap-job-pill.rendered {{ background: var(--green-soft); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.4); }}
  .swap-job-pill.mask_preview_ready {{ background: var(--blue-soft); color: #bae6fd; border: 1px solid rgba(56, 189, 248, 0.45); }}
  .swap-job-pill.failed {{ background: rgba(220, 38, 38, 0.2); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }}
  .swap-job-pill.draft, .swap-job-pill.published {{ background: var(--amber-soft); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.45); }}
  .swap-job-body {{ padding: 12px; display: flex; flex-direction: column; gap: 10px; }}
  .swap-job-media-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; align-items: start; }}
  @media (max-width: 900px) {{ .swap-job-media-row {{ grid-template-columns: 1fr; }} }}
  .swap-job-media-box {{
    background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; padding: 8px;
    display: flex; flex-direction: column; gap: 6px;
  }}
  .swap-job-media-box video {{ width: 100%; max-height: 260px; border-radius: 6px; background: #000; }}
  .swap-job-media-box img.mask-preview-img {{ width: 100%; max-height: 260px; object-fit: contain; border-radius: 6px; background: #050608; border: 1px solid var(--border); }}
  .swap-rerun-bar {{
    padding: 9px 10px; border-radius: 8px; background: var(--bg-card); border: 1px solid var(--border-strong);
    display: flex; flex-direction: column; gap: 8px;
  }}
  .swap-rerun-inputs {{ display: grid; grid-template-columns: 2fr 1fr 0.7fr 0.8fr 0.8fr; gap: 6px; align-items: end; }}
  @media (max-width: 860px) {{ .swap-rerun-inputs {{ grid-template-columns: 1fr 1fr; }} }}
  .swap-rerun-inputs label {{ font-size: 9.5px; color: var(--text-muted); font-family: var(--mono); display: block; margin-bottom: 2px; }}
  .swap-rerun-inputs input, .swap-rerun-inputs select {{
    width: 100%; background: var(--bg-inset); border: 1px solid var(--border-strong); border-radius: 5px;
    padding: 4px 6px; color: var(--text); font-size: 11px; font-family: var(--mono);
  }}
  .kind-chooser {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .kind-opt-btn {{
    text-align: left; padding: 9px 11px; border-radius: 8px; background: var(--bg-inset);
    border: 1.5px solid var(--border); cursor: pointer; display: flex; flex-direction: column; gap: 2px;
  }}
  .kind-opt-btn.active {{ border-color: var(--crimson-bright); background: rgba(239, 68, 68, 0.1); }}
  .kind-opt-btn strong {{ font-size: 12px; color: var(--text); }}
  .kind-opt-btn span {{ font-size: 10.5px; color: var(--text-muted); }}
  .lib-video-box {{ position: relative; width: 100%; height: 100%; background: #07080c; display: flex; flex-direction: column; }}
  .lib-video-box video {{ width: 100%; height: 100%; object-fit: cover; background: #000; display: block; }}

  /* PLATODOOM Watermark Post-Processing Controls & On-Demand Panel */
  .wm-toggle-bar {{
    margin-top: 9px; padding: 9px 12px; border-radius: 8px;
    background: rgba(153, 27, 27, 0.14); border: 1px solid rgba(239, 68, 68, 0.34);
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  }}
  .wm-toggle-bar label {{
    display: inline-flex; align-items: center; gap: 8px; cursor: pointer;
    font-size: 12px; font-weight: 600; color: #fecaca;
  }}
  .wm-ondemand-panel {{
    display: none; border-color: rgba(239, 68, 68, 0.38);
    background: linear-gradient(180deg, rgba(127, 29, 29, 0.12), var(--bg-card));
  }}
  .wm-ondemand-panel.open {{ display: block; }}
  .wm-ondemand-row {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
  }}
  .wm-ondemand-select {{
    flex: 1; min-width: 260px; padding: 8px 10px; border-radius: 7px;
    background: var(--bg-inset); border: 1px solid var(--border-strong);
    color: var(--text); font-family: var(--mono); font-size: 11.5px;
  }}
  .wm-progress-wrap {{
    display: none; margin-top: 10px; padding: 10px 12px; border-radius: 8px;
    background: var(--bg-inset); border: 1px solid var(--border);
  }}
  .wm-progress-wrap.show {{ display: block; }}
  .wm-progress-track {{
    width: 100%; height: 6px; border-radius: 99px; background: rgba(255, 255, 255, 0.08);
    overflow: hidden; margin-top: 7px;
  }}
  .wm-progress-fill {{
    height: 100%; width: 0%; border-radius: 99px;
    background: linear-gradient(90deg, #dc2626, #f87171); transition: width 0.25s ease;
  }}
  .wm-result-box {{
    display: none; margin-top: 12px; padding: 10px 12px; border-radius: 8px;
    background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.32);
  }}
  .wm-result-box.show {{ display: block; }}
  .wm-result-box video {{
    width: 100%; max-width: 640px; max-height: 360px; border-radius: 7px;
    background: #000; margin-top: 8px; display: block;
  }}

  /* Spec 003: Aspect Ratio Toggle, Custom Clip Builder & Feed Curation */
  .ar-toggle-bar {{
    margin-top: 10px; padding: 8px 12px; border-radius: 8px;
    background: var(--bg-inset); border: 1px solid var(--border-strong);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  }}
  .ar-toggle-group {{ display: inline-flex; gap: 4px; background: var(--bg-card); padding: 3px; border-radius: 7px; border: 1px solid var(--border); }}
  .ar-btn {{
    padding: 5px 11px; border-radius: 5px; border: 1px solid transparent; background: transparent;
    color: var(--text-dim); font-size: 11.5px; font-weight: 600; cursor: pointer; font-family: var(--mono);
  }}
  .ar-btn.active {{
    background: rgba(239, 68, 68, 0.16); color: #fecaca; border-color: rgba(239, 68, 68, 0.5);
  }}
  .workspace-mode-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding-bottom: 10px; margin-bottom: 10px; border-bottom: 1px solid var(--border);
  }}
  .ws-mode-group {{ display: inline-flex; gap: 4px; background: var(--bg-inset); padding: 3px; border-radius: 7px; border: 1px solid var(--border-strong); }}
  .ws-mode-btn {{
    padding: 6px 12px; border-radius: 5px; border: 1px solid transparent; background: transparent;
    color: var(--text-dim); font-size: 12px; font-weight: 600; cursor: pointer;
  }}
  .ws-mode-btn.active {{
    background: rgba(56, 189, 248, 0.16); color: #e0f2fe; border-color: rgba(56, 189, 248, 0.45);
  }}
  .custom-clip-card {{
    display: flex; flex-direction: column; gap: 10px;
    padding: 12px; border-radius: 9px; background: var(--bg-inset); border: 1px solid var(--border-strong);
  }}
  .cc-cap-bar {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
  .cc-cap-pill {{
    font-family: var(--mono); font-size: 10.5px; padding: 3px 8px; border-radius: 999px;
    background: var(--bg-card); border: 1px solid var(--border); color: var(--text-dim);
  }}
  .cc-cap-pill.at-cap {{ background: var(--amber-soft); border-color: rgba(245, 158, 11, 0.5); color: #fde68a; }}
  .cc-cap-pill.over-cap {{ background: rgba(220, 38, 38, 0.2); border-color: rgba(239, 68, 68, 0.55); color: #fca5a5; }}
  .cc-slot-strip {{
    display: flex; flex-wrap: wrap; gap: 6px; min-height: 32px; align-items: center;
    padding: 7px 9px; border-radius: 7px; background: var(--bg-card); border: 1px dashed var(--border-strong);
  }}
  .cc-ref-tabs {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
  .cc-ref-picker-grid {{
    display: flex; flex-wrap: wrap; gap: 6px; max-height: 150px; overflow-y: auto;
    padding: 7px; border-radius: 7px; background: var(--bg-card); border: 1px solid var(--border);
  }}
  .cc-ref-chip {{
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 8px; border-radius: 6px;
    border: 1px solid var(--border-strong); background: var(--bg-inset); color: var(--text);
    font-size: 11px; cursor: pointer;
  }}
  .cc-ref-chip:hover:not(:disabled) {{ border-color: var(--xenon); }}
  .cc-ref-chip.selected {{ border-color: rgba(34, 197, 94, 0.6); background: var(--green-soft); color: #dcfce7; }}
  .cc-ref-chip:disabled {{ opacity: 0.42; cursor: not-allowed; }}
  .cc-ref-chip img {{ width: 22px; height: 22px; border-radius: 4px; object-fit: cover; background: #000; }}
  .cc-controls-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }}
  .cc-colab-warn {{
    margin: 0 14px 10px; padding: 9px 12px; border-radius: 7px;
    background: var(--amber-soft); border: 1px solid rgba(245, 158, 11, 0.45);
    color: #fde68a; font-size: 11.5px; font-family: var(--mono);
  }}
  .ep-card-wrap {{
    border: 1px solid var(--border); border-radius: 8px; background: var(--bg-inset);
    padding: 8px 10px; margin-bottom: 8px; display: flex; flex-direction: column; gap: 7px;
  }}
  .ep-card-wrap .ep-row {{ margin: 0; padding: 0; border: none; background: transparent; }}
  .curation-bar {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding-top: 7px; border-top: 1px solid var(--border); font-size: 11px;
  }}
  .curation-left {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; flex: 1; }}
  .curation-vis-btn.visible {{ background: var(--green-soft); border-color: rgba(34, 197, 94, 0.45); color: #86efac; }}
  .curation-vis-btn.hidden {{ background: var(--amber-soft); border-color: rgba(245, 158, 11, 0.45); color: #fde68a; }}
  .curation-tag-input {{
    background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 5px;
    color: var(--text); font-family: var(--mono); font-size: 11px; padding: 3px 7px; min-width: 150px;
  }}
  .curation-tag-chip {{
    display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 999px;
    background: var(--blue-soft); color: #bae6fd; font-family: var(--mono); font-size: 10px;
  }}

  /* Automated Warm FIFO Batch Queue Panel & Controls */
  .btn-batch-queue {{
    background: rgba(168, 85, 247, 0.16); color: #e9d5ff; border: 1px solid rgba(168, 85, 247, 0.5);
  }}
  .btn-batch-queue:hover:not(:disabled) {{
    background: rgba(168, 85, 247, 0.28); border-color: #c084fc; color: #faf5ff;
  }}
  .batch-queue-panel {{
    display: none; margin-bottom: 16px; border-color: rgba(168, 85, 247, 0.45);
  }}
  .batch-queue-panel.show {{ display: block; }}
  .batch-runner-strip {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    padding: 9px 12px; margin-bottom: 12px; border-radius: 8px;
    background: var(--bg-inset); border: 1px solid var(--border-strong); font-size: 12px;
  }}
  .batch-queue-grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-items: start;
  }}
  @media (max-width: 1080px) {{ .batch-queue-grid {{ grid-template-columns: 1fr; }} }}
  .batch-q-col {{
    border: 1px solid var(--border); border-radius: 8px; background: var(--bg-inset); overflow: hidden;
  }}
  .batch-q-head {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 11px; border-bottom: 1px solid var(--border); background: rgba(255, 255, 255, 0.02);
    font-size: 12px; font-weight: 600;
  }}
  .batch-q-body {{
    padding: 8px 10px; max-height: 360px; overflow-y: auto; display: flex; flex-direction: column; gap: 7px;
  }}
  .batch-job-row {{
    padding: 8px 10px; border-radius: 7px; background: var(--bg-card); border: 1px solid var(--border);
    display: flex; flex-direction: column; gap: 5px; font-size: 11.5px;
  }}
  .batch-job-top {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px;
  }}
  .batch-job-meta {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-family: var(--mono); font-size: 10.5px; color: var(--text-dim);
  }}
  .batch-rank-pill {{
    font-family: var(--mono); font-weight: 700; font-size: 10.5px; padding: 1px 6px; border-radius: 4px;
    background: rgba(168, 85, 247, 0.2); color: #e9d5ff; border: 1px solid rgba(168, 85, 247, 0.45);
  }}
  .batch-source-badge {{
    font-family: var(--mono); font-size: 10px; font-weight: 600; padding: 1px 6px; border-radius: 4px; text-transform: uppercase;
  }}
  .batch-source-badge.studio {{ background: rgba(56, 189, 248, 0.16); color: #bae6fd; border: 1px solid rgba(56, 189, 248, 0.4); }}
  .batch-source-badge.website {{ background: rgba(245, 158, 11, 0.18); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.45); }}
  .batch-state-pill {{
    font-family: var(--mono); font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 999px;
    background: rgba(148, 163, 184, 0.15); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.35);
  }}
  .batch-state-pill.queued {{ background: rgba(56, 189, 248, 0.16); color: #bae6fd; border-color: rgba(56, 189, 248, 0.45); }}
  .batch-state-pill.active {{ background: rgba(245, 158, 11, 0.2); color: #fde68a; border-color: rgba(245, 158, 11, 0.5); }}
  .batch-state-pill.completed {{ background: rgba(34, 197, 94, 0.18); color: #86efac; border-color: rgba(34, 197, 94, 0.45); }}
  .batch-state-pill.failed {{ background: rgba(239, 68, 68, 0.2); color: #fca5a5; border-color: rgba(239, 68, 68, 0.5); }}
  .batch-err-line {{
    font-family: var(--mono); font-size: 10.5px; color: #fecaca; background: rgba(220, 38, 38, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.38); border-radius: 5px; padding: 4px 7px; line-height: 1.35;
  }}

  /* Footer */
  .footer {{
    padding: 12px 24px; border-top: 1px solid var(--border); background: var(--bg-elev);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    font-size: 11px; color: var(--text-muted); font-family: var(--mono);
  }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">P</div>
      <div>
        <div class="brand-title">
          PLATODOOM // FILMS
          <span class="brand-badge">Multi-Channel Ref2VA Studio</span>
        </div>
        <div class="brand-sub">Reference Library (people ortho, scenes, assets/{{props,weapons,vehicles}}, voices) &amp; Multi-Channel Episode Engine</div>
      </div>
    </div>

    <div class="topbar-controls">
      <div class="root-pill">
        <label>GCS Bucket</label>
        <span id="gcsBucketDisplay" style="font-family:var(--mono);font-size:11.5px;color:var(--text);">gs://&lt;unset&gt;</span>
        <a id="openDriveLink" href="#" target="_blank" rel="noopener noreferrer" style="display:none;">Open in GCS Console &#8599;</a>
      </div>

      <button id="geminiKeyDrawerBtn" class="btn-ghost" type="button" title="Configure Gemini API Key for local people orthographic synthesis">
        <span class="dot" id="geminiDot"></span>
        <span id="geminiBtnLabel">Gemini Key</span>
      </button>

      <button id="hfKeyDrawerBtn" class="btn-ghost" type="button" title="Configure Hugging Face Read Token for authenticated Colab model downloads (never hardcoded in notebooks)">
        <span class="dot" id="hfDot"></span>
        <span id="hfBtnLabel">HF Key</span>
      </button>

      <div class="auth-box" id="authBox">
        <span class="status-pill" id="authStatusPill">
          <span class="dot" id="authDot"></span>
          <span id="authStatusText">Checking GCS...</span>
        </span>
        <button id="setupClientBtn" class="btn-ghost" type="button">GCS Setup</button>
      </div>
    </div>
  </header>

  <main class="container">
    <div id="alertBanner" class="banner" role="status" aria-live="polite">
      <span id="alertText"></span>
      <button id="alertDismissBtn" class="btn-sm btn-ghost" type="button">Dismiss</button>
    </div>

    <nav class="workspace-bar" aria-label="Studio Workspace Mode">
      <div class="ws-tabs" role="tablist">
        <button id="wsTabRefs" type="button" class="ws-tab active" role="tab" aria-selected="true" data-ws="refs">Reference Library</button>
        <button id="wsTabKnightcore" type="button" class="ws-tab" role="tab" aria-selected="false" data-ws="knightcore">
          <span class="dot tally"></span>
          Channels Studio &middot; <span id="wsActiveChannelSlug">knightcore</span>
          <span id="wsVersionTag" class="ws-pill-tag">5.0.0-aesthetic-profile</span>
        </button>
        <button id="batchQueueTopBtn" type="button" class="btn-sm btn-batch-queue" title="Inspect FIFO Batch Queues, Cancel/Retry jobs, or conditionally launch Warm Colab Batch Notebooks">
          Batch Queue (E: 0 | S: 0)
        </button>
      </div>
      <div id="stickyBadgeTop" class="sticky-profile-badge profile-hero" title="Persisted across restarts in ~/.platodoom/config.json">
        <div>
          <div class="sticky-label">Sticky Render Profile</div>
          <div id="stickyBadgeName" class="sticky-value">30-Step Realism LoRA</div>
        </div>
        <span id="stickyBadgeLora" class="sticky-lora on">Realism LoRA @ 0.75</span>
      </div>
    </nav>

    <section id="batchQueuePanel" class="panel batch-queue-panel" aria-label="Live FIFO Batch Queue and Conditional Colab Launcher">
      <div class="panel-header">
        <div class="panel-title-wrap">
          <span class="panel-title">FIFO Batch Rendering Queues (Warm Google Colab Pro+)</span>
          <span id="batchSummaryChip" class="meta-chip accent-blue">Episodes: 0 waiting &middot; Swaps: 0 waiting</span>
        </div>
        <div class="ctrl-group" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
          <select id="batchQueueTargetSelect" aria-label="Target Batch Queue Filter" style="font-family:var(--mono);font-size:11px;background:var(--bg-card);color:var(--text);border:1px solid var(--border-strong);border-radius:6px;padding:4px 8px;">
            <option value="all" selected>Run Non-Empty (Both)</option>
            <option value="episodes">Episodes Queue Only</option>
            <option value="swap">Character Swap Queue Only</option>
          </select>
          <button id="batchOpenColabBtn" type="button" class="btn-colab btn-sm" title="Inspect queues (&le; 3s) and open ONLY non-empty Batch Notebook(s) in Colab">Open Batch in Colab &#8599;</button>
          <button id="batchConnectDriveColabBtn" type="button" class="btn-xs btn-amber" style="display:none;" title="Connect Google Drive (drive.file) once so Open in Colab loads pre-filled notebooks in 1 click">Connect Google Drive for Colab</button>
          <button id="batchAutorunColabBtn" type="button" class="btn-autorun btn-sm" title="Inspect queues (&le; 3s) and Auto-Run ONLY non-empty Batch Notebook(s) via Selenium">Auto-Run Batch &#9654;</button>
          <button id="batchStopAutorunBtn" type="button" class="btn-danger btn-xs" style="display:none;">Stop Batch</button>
          <button id="batchRefreshBtn" type="button" class="btn-xs">Refresh</button>
          <button id="batchClosePanelBtn" type="button" class="btn-xs btn-ghost">Close</button>
        </div>
      </div>
      <div class="panel-body">
        <div id="batchRunnerStrip" class="batch-runner-strip">
          <div id="batchRunnerMessage" style="color:var(--text-dim);line-height:1.4;">
            Direct Studio runs (<strong>Open in Colab &#8599;</strong> / <strong>Auto-Run &#9654;</strong>) never wait behind batch queues. Click <strong>Open Batch in Colab &#8599;</strong> or <strong>Auto-Run Batch &#9654;</strong> to boot warm Colab workers ONLY for non-empty queues (auto-disconnects via <code>runtime.unassign()</code> upon drain).
          </div>
          <div id="batchRunnerLinks" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;"></div>
        </div>
        <div class="batch-queue-grid">
          <div class="batch-q-col">
            <div class="batch-q-head">
              <span>Episodes &amp; Custom Scenes (<code>queue/episodes/</code>)</span>
              <span id="batchEpisodesCountChip" class="meta-chip">0 queued</span>
            </div>
            <div id="batchEpisodesList" class="batch-q-body">
              <div style="font-size:11.5px;color:var(--text-muted);">No jobs in Episode FIFO queue.</div>
            </div>
          </div>
          <div class="batch-q-col">
            <div class="batch-q-head">
              <span>Character Swaps (<code>queue/swap/</code>)</span>
              <span id="batchSwapCountChip" class="meta-chip">0 queued</span>
            </div>
            <div id="batchSwapList" class="batch-q-body">
              <div style="font-size:11.5px;color:var(--text-muted);">No jobs in Character Swap FIFO queue.</div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section id="geminiKeyDrawer" class="drawer" aria-label="Gemini API Key Configuration">
      <h2>Local Orthographic Person Synthesis — Gemini API Key</h2>
      <p>
        Used strictly locally on <code>127.0.0.1</code> for <strong>people</strong> uploads when
        <em>&ldquo;Just upload this reference as-is&rdquo;</em> is OFF (<code>gemini-3.1-flash-image-preview</code>, single <code>1024&times;1024</code> full-color frontal RGB PNG).
        Saved to <code>config.json</code> with <code>0600</code> permissions — Colab notebooks never require a Gemini key.
      </p>
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;">
        <div class="field" style="flex:1;min-width:260px;margin-bottom:0;">
          <label for="geminiKeyInput">GEMINI_API_KEY (Current: <span id="geminiPreviewText">&lt;not set&gt;</span>)</label>
          <input id="geminiKeyInput" type="password" placeholder="AIza...">
        </div>
        <button id="saveGeminiKeyBtn" class="btn-primary" type="button">Save Gemini Key</button>
        <button id="clearGeminiKeyBtn" class="btn-danger" type="button">Clear Key</button>
        <button id="closeGeminiDrawerBtn" class="btn-ghost" type="button">Close</button>
      </div>
    </section>

    <section id="hfKeyDrawer" class="drawer" aria-label="Hugging Face Token Configuration">
      <h2>Hugging Face Read Token — Authenticated Colab Downloads</h2>
      <p>
        Prevents Hugging Face <code>429 Too Many Requests</code> rate limits when Colab downloads the 21 GB MiniMax-H3 model.
        Create a free <strong>Read-only</strong> token at
        <a href="https://huggingface.co/settings/tokens" target="_blank" rel="noopener noreferrer" style="color:var(--xenon);">huggingface.co/settings/tokens &#8599;</a>.
        Saved locally (<code>0600</code>) in <code>~/.platodoom/config.json</code> (and set as Colab Secret <code>HF_TOKEN</code> for headless runs) —
        <strong>never hardcoded inside any Colab notebook</strong>.
      </p>
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;">
        <div class="field" style="flex:1;min-width:260px;margin-bottom:0;">
          <label for="hfKeyInput">HF_TOKEN (Current: <span id="hfPreviewText">&lt;not set&gt;</span>)</label>
          <input id="hfKeyInput" type="password" placeholder="hf_...">
        </div>
        <button id="saveHfKeyBtn" class="btn-primary" type="button">Save HF Key</button>
        <button id="clearHfKeyBtn" class="btn-danger" type="button">Clear Key</button>
        <button id="closeHfDrawerBtn" class="btn-ghost" type="button">Close</button>
      </div>
    </section>

    <div id="referenceLibraryView">

    <section id="orthoPreviewPanel" class="ortho-preview-card" aria-label="Orthographic Frontal Portrait Preview">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
        <div>
          <strong style="font-size:14px;">Frontal Orthographic Preview (1024&times;1024 #FFFFFF RGB)</strong>
          <div id="orthoPreviewSub" style="font-size:12px;color:var(--text-dim);margin-top:2px;">Inspect before uploading — only the approved orthographic PNG is uploaded to GCS <code>refs/people/</code>.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button id="orthoApproveBtn" class="btn-primary" type="button">Approve &amp; Upload to GCS</button>
          <button id="orthoRetryBtn" class="btn" type="button">Retry</button>
          <button id="orthoCancelBtn" class="btn-ghost" type="button">Cancel</button>
        </div>
      </div>
      <div id="orthoConflictBar" style="display:none;margin-top:10px;padding:10px;border-radius:7px;background:var(--amber-soft);border:1px solid rgba(245,158,11,0.4);align-items:center;justify-content:space-between;gap:10px;">
        <span id="orthoConflictMsg" style="font-size:12px;color:#fde68a;"></span>
        <div style="display:flex;gap:6px;">
          <button id="orthoReplaceBtn" class="btn-sm btn-primary" type="button">Replace Existing</button>
          <button id="orthoKeepBothBtn" class="btn-sm" type="button">Keep Both</button>
        </div>
      </div>
      <div class="ortho-compare">
        <div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:5px;text-transform:uppercase;">Original Input (Local Only)</div>
          <div class="ortho-img-box" style="background:#0b0c10;">
            <img id="orthoInputThumb" alt="Original person input thumbnail">
          </div>
        </div>
        <div>
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:5px;text-transform:uppercase;">Generated Frontal Ortho (Will Upload to GCS refs/people/)</div>
          <div class="ortho-img-box" style="max-width:360px;">
            <img id="orthoResultImg" alt="Generated 1024x1024 frontal orthographic portrait">
          </div>
          <div id="orthoDiagGrid" class="ortho-diag-grid"></div>
        </div>
      </div>
    </section>

    <section id="oauthSetupDrawer" class="drawer" aria-label="Configure Google Cloud Storage Backbone">
      <h2>Google Cloud Storage (GCS) Backbone Setup</h2>
      <p>
        PLATODOOM // FILMS stores all reference media, channel packs, episodes, swap jobs, and public <code>feeds/catalog.json</code> directly in a single GCS bucket
        (GCP Project <code>986841091516</code>). Uses Application Default Credentials (<code>gcloud auth application-default login</code>) or an optional local Service Account JSON (saved <code>0600</code>).
      </p>
      <div id="gcsSetupStatusLine" style="margin-bottom:10px;font-family:var(--mono);font-size:11px;color:var(--text-dim);">Checking GCS configuration...</div>
      <div class="drawer-grid">
        <div>
          <div class="field">
            <label for="gcsBucketInput">GCS Bucket Name</label>
            <input id="gcsBucketInput" type="text" placeholder="e.g. platodoom-films-prod" autocomplete="off">
          </div>
          <div class="field">
            <label for="gcsProjectInput">GCP Project ID</label>
            <input id="gcsProjectInput" type="text" value="986841091516" placeholder="986841091516">
          </div>
          <div class="field">
            <label for="gcsCredsPathInput">Credentials JSON Path (optional — leave blank for ADC)</label>
            <input id="gcsCredsPathInput" type="text" placeholder="/path/to/service-account.json">
          </div>
        </div>
        <div>
          <div class="field">
            <label for="gcsCredsFileInput">Or upload Service Account / ADC JSON</label>
            <input id="gcsCredsFileInput" type="file" accept=".json,application/json">
          </div>
          <div class="field">
            <label for="gcsCredsJsonInput">Or paste Credentials JSON</label>
            <textarea id="gcsCredsJsonInput" placeholder='{{"type":"service_account","project_id":"986841091516",...}}'></textarea>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px;">
            <button id="saveGcsConfigBtn" class="btn-primary" type="button">Save GCS Config</button>
            <button id="initGcsBucketBtn" class="btn-success" type="button">Initialize &amp; Verify Bucket</button>
            <button id="closeDrawerBtn" class="btn-ghost" type="button">Close</button>
          </div>
        </div>
      </div>
    </section>

    <div class="studio-grid">
      <!-- Upload Panel -->
      <section class="panel" aria-label="Reference Image Uploader">
        <div class="panel-header">
          <span class="panel-title">Upload References</span>
          <span id="uploadFormatHint" style="font-size:11px;color:var(--text-dim);font-family:var(--mono);">PNG · JPEG · WebP &le; 25 MiB</span>
        </div>
        <div class="panel-body">
          <div class="seg-group" id="uploadCategoryGroup" role="radiogroup" aria-label="Target Upload Category">
            <button type="button" class="seg-btn active" data-cat="people">People</button>
            <button type="button" class="seg-btn" data-cat="scenes">Scenes</button>
            <button type="button" class="seg-btn" data-cat="assets">Assets</button>
            <button type="button" class="seg-btn" data-cat="styles">Styles</button>
            <button type="button" class="seg-btn" data-cat="videos">Videos</button>
            <button type="button" class="seg-btn" data-cat="voices">Voices</button>
          </div>

          <div id="peopleOrthoControls" class="ortho-controls">
            <label class="ortho-toggle-row" for="uploadAsIsToggle">
              <input id="uploadAsIsToggle" type="checkbox">
              <span>Just upload this reference as-is</span>
            </label>
            <div id="orthoOptionsBox" style="display:flex;flex-direction:column;gap:8px;">
              <div class="ortho-row">
                <label for="orthoPoseSelect">Frontal Standing Pose:</label>
                <select id="orthoPoseSelect">
                  <option value="neutral" selected>Neutral (default — natural acting)</option>
                  <option value="apose">A-Pose (45° arms)</option>
                  <option value="tpose">T-Pose (horizontal arms)</option>
                </select>
              </div>
              <div class="ortho-row">
                <label for="orthoFaceInput">Optional Close-Up Face Photo:</label>
                <input id="orthoFaceInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" style="max-width:190px;font-size:11px;">
              </div>
              <div class="ortho-hint">
                Orthographic pass active: synthesizes 1 full-color <code>1024&times;1024</code> <code>#FFFFFF</code> RGB frontal portrait locally for inline approval before uploading to GCS <code>refs/people/</code>. Raw photo is never uploaded.
              </div>
            </div>
          </div>

          <div id="assetSubfolderGroup" class="subfolder-box" aria-label="Physical Asset Subfolder Selector">
            <div class="subfolder-head">
              <span>Physical Asset Subfolder</span>
              <select id="refAssetSubfolderSelect" aria-label="Asset Subfolder">
                <option value="props" selected>props/</option>
                <option value="weapons">weapons/</option>
                <option value="vehicles">vehicles/</option>
              </select>
            </div>
            <div class="subfolder-pills" id="assetSubfolderPills">
              <button type="button" class="sub-pill active-props" data-sub="props">props/</button>
              <button type="button" class="sub-pill" data-sub="weapons">weapons/</button>
              <button type="button" class="sub-pill" data-sub="vehicles">vehicles/</button>
            </div>
            <div style="font-family:var(--mono);font-size:10.5px;color:var(--text-dim);">
              Target GCS Path: <strong id="assetSubfolderTargetPath" style="color:#fde68a;">refs/assets/props/</strong>
            </div>
            <div class="ortho-guard-notice">
              <span><strong>Direct Object Upload (Ortho Bypass):</strong> Human orthographic portrait synthesis is restricted strictly to <code>people/</code>. Non-people uploads skip ortho directly (API enforces HTTP 400 <code>ORTHO_FORBIDDEN_CATEGORY</code>).</span>
            </div>
          </div>

          <div id="uploadProvenanceBox" class="provenance-box" aria-label="Reference Stylization Provenance">
            <label class="ortho-toggle-row" for="uploadAlreadyStylizedCheck">
              <input id="uploadAlreadyStylizedCheck" type="checkbox">
              <span><strong>Already stylized</strong> (pre-stylized upload &mdash; eligible for <code>fully_preserved</code> when matching target episode style)</span>
            </label>
            <div id="uploadStyleLabelRow" class="provenance-row" style="display:none;">
              <label for="uploadStyleLabelInput" style="font-size:11px;color:var(--text-dim);">Optional Style Label:</label>
              <input id="uploadStyleLabelInput" type="text" maxlength="80" placeholder="e.g. low poly, claymation, anime">
            </div>
          </div>

          <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="Drop reference files or click to select files">
            <div class="dropzone-icon">
              <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                <polyline points="17 8 12 3 7 8"></polyline>
                <line x1="12" y1="3" x2="12" y2="15"></line>
              </svg>
            </div>
            <div class="dropzone-title" id="dropzoneTitle">Drop images here or click to browse</div>
            <div class="dropzone-sub">Drag files into <strong id="dropzoneTargetLabel">people</strong>. Scenes, assets (<code>props/weapons/vehicles</code>), videos, and voice samples (<code>2&ndash;15s</code>) always upload directly without orthographic processing.</div>
            <input id="filePickerInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" multiple style="display:none;">
          </div>

          <div class="policy-row">
            <label for="conflictPolicySelect">If filename already exists:</label>
            <select id="conflictPolicySelect">
              <option value="unique_suffix" selected>Keep Both (Unique Suffix)</option>
              <option value="replace">Replace Existing</option>
              <option value="ask">Ask per File</option>
            </select>
          </div>

          <div class="queue-actions">
            <span id="queueSummary" style="font-size:12px;color:var(--text-dim);">0 files queued</span>
            <div style="display:flex;gap:6px;">
              <button id="clearDoneBtn" class="btn-sm btn-ghost" type="button">Clear Done</button>
              <button id="uploadAllBtn" class="btn-primary btn-sm" type="button" disabled>Upload All</button>
            </div>
          </div>

          <div id="queueList" class="queue-list"></div>
        </div>
      </section>

      <!-- Category Library Panel -->
      <section class="panel" aria-label="GCS Reference Library">
        <div class="panel-header">
          <div class="tabs" id="libraryTabs" role="tablist" aria-label="Reference Categories">
            <button type="button" class="tab-btn active" role="tab" aria-selected="true" data-tab="people">
              People <span class="tab-count" id="count-people">0</span>
            </button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="scenes">
              Scenes <span class="tab-count" id="count-scenes">0</span>
            </button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="assets">
              Assets <span class="tab-count" id="count-assets">0</span>
            </button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="styles">
              Styles <span class="tab-count" id="count-styles">0</span>
            </button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="videos">
              Videos <span class="tab-count" id="count-videos">0</span>
            </button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="voices">
              Voices <span class="tab-count" id="count-voices">0</span>
            </button>
          </div>
          <button id="refreshLibraryBtn" class="btn-sm" type="button">Refresh</button>
        </div>
        <div class="panel-body">
          <div id="assetSubfolderFilterBar" class="asset-filter-bar" role="group" aria-label="Filter Physical Asset Subfolders">
            <button type="button" class="btn-xs btn-amber" data-subfilter="all">All (0)</button>
            <button type="button" class="btn-xs btn-ghost" data-subfilter="props">Props (0)</button>
            <button type="button" class="btn-xs btn-ghost" data-subfilter="weapons">Weapons (0)</button>
            <button type="button" class="btn-xs btn-ghost" data-subfilter="vehicles">Vehicles (0)</button>
          </div>
          <div id="libraryContainer"></div>
        </div>
      </section>
    </div>

    <section id="modesStrip" class="modes-strip" aria-label="Available /films Modes">
      <strong style="color:var(--text);margin-right:4px;">Studio Modes:</strong>
      <span id="modesStripItems">Loading modes...</span>
    </section>
    </div><!-- /#referenceLibraryView -->

    <section id="knightcoreChannelView" style="display:none;flex-direction:column;gap:16px;" aria-label="Multi-Channel Episode Studio">
      <section class="channel-hero" aria-label="Active Channel Identity, Aesthetic Guide & Render Profile">
        <div class="channel-switcher-bar">
          <div class="switcher-left">
            <span class="switcher-label">Active Channel</span>
            <select id="channelSwitcherSelect" class="channel-select" aria-label="Switch Active Channel">
              <option value="knightcore" selected>knightcore — Candid Late-Night Physical Comedy</option>
            </select>
            <button id="openNewChannelModalBtn" type="button" class="btn-primary btn-sm">+ New Channel</button>
          </div>
          <div class="ctrl-group">
            <button id="batchQueueHeroBtn" type="button" class="btn-sm btn-batch-queue" title="Open Live FIFO Batch Queue Panel">Batch Queue (E: 0 | S: 0)</button>
            <button id="wmOnDemandToggleBtn" type="button" class="btn-sm" title="Apply the 3s PLATODOOM CRT watermark on demand to videos stored in GCS">On-Demand Watermark (GCS)</button>
            <button id="kcToggleBibleBtn" type="button" class="btn-blue btn-sm">Edit Aesthetic &amp; Vibe</button>
            <button id="kcSyncBtn" type="button" class="btn-sm">Sync GCS Pack</button>
          </div>
        </div>

        <div class="channel-hero-top">
          <div class="channel-id-block">
            <div class="channel-kicker">
              <span class="dot tally"></span>
              <span id="chHeroKicker">CHANNEL PACK &middot; channels/knightcore/channel.json (GCS)</span>
            </div>
            <div class="channel-name">
              <span id="chHeroTitle">knightcore &mdash; Candid Late-Night Physical Comedy</span>
              <span id="chHeroSlug" class="channel-slug">knightcore</span>
              <span id="chHeroVersion" class="version-pill">5.0.0-aesthetic-profile</span>
            </div>
          </div>
        </div>

        <div id="chHeroMetaStrip" class="channel-meta-strip">
          <span class="meta-chip accent-green"><strong>Dialogue:</strong> OFF (Pure Foley)</span>
          <span class="meta-chip accent-blue"><strong>Music:</strong> External Bed (-13 dB &middot; non_diegetic_music: N/A)</span>
          <span class="meta-chip accent-crimson"><strong>Episode:</strong> Multi-Scenario Montage</span>
          <span class="meta-chip"><strong>Format:</strong> 768&times;1344 (9:16) &middot; 56/73/90/107/124f @ 24fps &middot; 6-Section Ref2VA</span>
        </div>

        <div id="chAestheticEditorDrawer" class="aesthetic-editor-drawer" aria-label="Editable Channel Aesthetic & Vibe Guide">
          <div class="aesthetic-editor-head">
            <span class="aesthetic-editor-title">Channel Aesthetic &amp; Vibe Guide (Editable &middot; Persisted to channel.json)</span>
            <span class="meta-chip accent-blue">LLM Prompt-Refiner Context</span>
          </div>
          <div class="aesthetic-title-row">
            <label for="chDisplayTitleInput">Display Title</label>
            <input id="chDisplayTitleInput" type="text" placeholder="Channel display title">
          </div>
          <div class="aesthetic-title-row" style="flex-wrap:wrap;">
            <label for="chDefaultStylePresetSelect">Default Visual Style</label>
            <select id="chDefaultStylePresetSelect" aria-label="Channel Default Visual Style Preset" style="padding:5px 8px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg-inset);color:var(--text);font-size:12px;">
              <option value="photorealistic" selected>Photorealistic (Default)</option>
              <option value="low_poly_ps2">Low-Poly PS2 3D CG</option>
              <option value="claymation">Claymation Stop-Motion</option>
              <option value="custom">Custom...</option>
            </select>
            <input id="chDefaultStylePromptInput" type="text" placeholder="Optional plain-English default style (blank = Photorealistic Realism LoRA)" style="flex:1;min-width:200px;">
          </div>
          <textarea
            id="chAestheticVibeInput"
            class="aesthetic-textarea"
            aria-label="Channel Aesthetic and Vibe Guide"
            placeholder="Describe this channel's camera energy, environments, lighting motivation, and tone for the LLM Prompt-Refiner Node..."
          ></textarea>
          <div class="toggles-grid">
            <div class="toggle-card">
              <label for="chDialogueModeToggle">Dialogue Mode</label>
              <select id="chDialogueModeToggle">
                <option value="non_verbal_only" selected>Dialogue OFF (non_verbal_only)</option>
                <option value="dialogue_allowed">Dialogue ON (dialogue_allowed)</option>
              </select>
              <div class="toggle-hint">OFF enforces pure physical Foley &amp; zero <code>&lt;d&gt;</code> tags. ON permits native MiniMax-H3 <code>&lt;d&gt;[English] ...&lt;/d&gt;</code> lines.</div>
            </div>
            <div class="toggle-card">
              <label for="chMusicModeToggle">Music Mode</label>
              <select id="chMusicModeToggle">
                <option value="external_bed_only" selected>External Bed (external_bed_only)</option>
                <option value="native_music_allowed">Native Music (native_music_allowed)</option>
              </select>
              <div class="toggle-hint">External Bed locks <code>non_diegetic_music: N/A</code> for clean 48 kHz stitch mixing. Native allows score cues.</div>
            </div>
            <div class="toggle-card">
              <label for="chEpisodeModeToggle">Episode Mode</label>
              <select id="chEpisodeModeToggle">
                <option value="custom_clip_builder">Custom Clip Builder (1&ndash;24 Clips)</option>
                <option value="multi_scenario_montage" selected>Multi-Scenario Montage</option>
                <option value="continuous_narrative">Continuous Narrative</option>
              </select>
              <div class="toggle-hint">Custom Builder authors 1&ndash;24 independent clips directly. Montage draws 1 distinct seed per clip. Continuous builds around one shared premise.</div>
            </div>
          </div>
          <div class="editor-footer">
            <span id="chSettingsPathHint" class="editor-sync-hint">POST /api/channels/knightcore/settings &rarr; ~/.platodoom/config.json + GCS channel.json</span>
            <button id="chSaveSettingsBtn" type="button" class="btn-success btn-sm">Save Channel Settings &amp; Guide</button>
          </div>
        </div>

        <div id="kcProfileGrid" class="profile-grid" role="radiogroup" aria-label="Sticky Render Profile">
          <button type="button" class="profile-card active" data-profile="realism_30step">
            <div class="profile-card-head">
              <span class="profile-card-title">30-Step Realism LoRA (Production)</span>
              <span class="profile-card-eta">~10-12m/clip &middot; Default</span>
            </div>
            <div class="profile-card-sub">Runs <code>MiniMax_H3_Episode_Engine.ipynb</code> &middot; Realism LoRA @ 0.75 (<code>res_multistep/beta</code>, <code>r34l1sm</code> ON). Hero quality for all selected &lt;Picture 1..K&gt; refs.</div>
          </button>

          <button type="button" class="profile-card" data-profile="turbo_8step">
            <div class="profile-card-head">
              <span class="profile-card-title">8-Step Turbo LoRA (Fast Draft)</span>
              <span class="profile-card-eta">~45s/clip &middot; Realism OFF</span>
            </div>
            <div class="profile-card-sub">Runs <code>MiniMax_H3_Prompt_Lab_Turbo8.ipynb</code> &middot; Turbo v1.1 LoRA (<code>euler/simple</code>, shift 6.0/3.0). Locks Realism LoRA OFF and strips <code>r34l1sm</code>.</div>
          </button>
        </div>

        <div id="kcTurboGuardNote" class="turbo-guard-note">
          <span><strong>Turbo Guard Active:</strong> Using <code>MiniMax_H3_Prompt_Lab_Turbo8.ipynb</code> (8-Step Turbo v1.1 LoRA). Realism LoRA is locked <strong>OFF</strong> and <code>r34l1sm</code> is automatically stripped from prompts.</span>
          <span style="font-family:var(--mono);font-weight:700;">TURBO_8STEP &middot; REALISM OFF</span>
        </div>

        <div id="kcAspectRatioBar" class="ar-toggle-bar" aria-label="Video Aspect Ratio Preset">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <span class="ctrl-label" style="margin:0;">Aspect Ratio</span>
            <div id="kcAspectRatioGroup" class="ar-toggle-group" role="radiogroup" aria-label="Aspect Ratio">
              <button type="button" class="ar-btn active" data-ar="9:16">9:16 Vertical (768&times;1344 &middot; Default)</button>
              <button type="button" class="ar-btn" data-ar="16:9">16:9 Landscape (1344&times;768)</button>
            </div>
          </div>
          <span id="kcAspectResBadge" class="meta-chip accent-blue">Prod: 768&times;1344 &middot; Turbo Draft: 544&times;960</span>
        </div>

        <div id="swapProfileGrid" class="profile-grid" role="radiogroup" aria-label="Character Swap Render Profile" style="display:none;">
          <button type="button" class="profile-card active" data-swap-profile="swap_turbo_8step">
            <div class="profile-card-head">
              <span class="profile-card-title">8-Step FL2V Turbo (Relay 2.0 + SAM 3.1)</span>
              <span class="profile-card-eta">~1-2m/win &middot; Default</span>
            </div>
            <div class="profile-card-sub">Runs <code>MiniMax_H3_Character_Swap.ipynb</code> &middot; <code>h3_character_swap_v1.5</code> @ 1.0 + <code>lightx2v/Minimax-h3-Turbo</code> FL2V Turbo @ 1.0 (<code>er_sde/normal</code>, CFG 1.0, <code>r34l1sm</code> OFF).</div>
          </button>

          <button type="button" class="profile-card" data-swap-profile="swap_hero_30step">
            <div class="profile-card-head">
              <span class="profile-card-title">30-Step Un-Distilled Hero (Relay 2.0 + SAM 3.1)</span>
              <span class="profile-card-eta">~7-9m/win &middot; Zero Turbo</span>
            </div>
            <div class="profile-card-sub">Runs <code>MiniMax_H3_Character_Swap.ipynb</code> &middot; <code>h3_character_swap_v1.5</code> @ 1.0 ONLY (<code>res_multistep/beta</code>, CFG 1.0, 30 steps). Zero FL2V Turbo download/adapter, identical SAM 3.1 + Relay 2.0 masking.</div>
          </button>
        </div>
      </section>

      <section id="wmOnDemandPanel" class="panel wm-ondemand-panel" aria-label="On-Demand PLATODOOM Watermark for GCS Videos">
        <div class="panel-header">
          <div class="panel-title-wrap">
            <span class="panel-title">On-Demand PLATODOOM Watermark (GCS)</span>
            <span class="panel-sub-tag">Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown &middot; Non-Destructive &lt;stem&gt;_watermarked.mp4</span>
          </div>
          <div class="ctrl-group">
            <button id="wmRefreshVideosBtn" type="button" class="btn-xs">Refresh GCS Videos</button>
            <button id="wmClosePanelBtn" type="button" class="btn-xs btn-ghost">Close</button>
          </div>
        </div>
        <div class="panel-body">
          <div class="wm-ondemand-row">
            <select id="wmDriveVideoSelect" class="wm-ondemand-select" aria-label="Select GCS Video to Watermark">
              <option value="">Loading GCS videos...</option>
            </select>
            <button id="wmApplyNowBtn" type="button" class="btn-primary btn-sm" disabled>Apply 3s CRT Watermark</button>
          </div>
          <div id="wmDriveVideoHint" style="margin-top:7px;font-family:var(--mono);font-size:10.5px;color:var(--text-dim);">
            Streams the selected GCS video locally, applies the 3.0s centered PLATODOOM Y-axis CRT glitch &amp; shutdown + subtle CRT audio, saves <code>&lt;name&gt;_watermarked.mp4</code> in GCS (original stays untouched), and refreshes the web feed package.
          </div>
          <div id="wmProgressWrap" class="wm-progress-wrap">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-family:var(--mono);font-size:11px;">
              <span id="wmProgressMsg">Preparing...</span>
              <strong id="wmProgressPct" style="color:#fca5a5;">0%</strong>
            </div>
            <div class="wm-progress-track">
              <div id="wmProgressFill" class="wm-progress-fill"></div>
            </div>
          </div>
          <div id="wmResultBox" class="wm-result-box">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-family:var(--mono);font-size:11px;">
              <strong id="wmResultTitle" style="color:#86efac;">Watermarked MP4 Ready</strong>
              <a id="wmResultDriveLink" href="#" target="_blank" rel="noopener noreferrer" style="color:#93c5fd;">Open in GCS &#8599;</a>
            </div>
            <video id="wmResultVideo" controls playsinline preload="metadata"></video>
          </div>
        </div>
      </section>

      <div id="ref2vaWorkspaceBody">
      <section id="kcVisualStyleBar" class="visual-style-bar" aria-label="Whole-Episode Visual Style & Base Model Routing">
        <div class="visual-style-top">
          <div class="visual-style-controls">
            <span class="ctrl-label" style="margin:0;">Episode Visual Style</span>
            <select id="kcVisualStylePresetSelect" aria-label="Episode Visual Style Starter Preset">
              <option value="photorealistic" selected>Photorealistic (Default)</option>
              <option value="low_poly_ps2">Low-Poly PS2 3D CG</option>
              <option value="claymation">Claymation Stop-Motion</option>
              <option value="custom">Custom...</option>
            </select>
            <input
              id="kcVisualStylePromptInput"
              type="text"
              aria-label="Freeform Visual Style Description"
              placeholder="Optional plain-English visual style (blank = Photorealistic Realism LoRA)..."
            >
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span id="kcStylizedBaseBadge" class="stylized-base-badge">Base Model &middot; Zero Realism LoRA &middot; Stylized</span>
            <div id="kcBaseStepsGroup" class="base-steps-group" role="radiogroup" aria-label="Base Model Render Steps">
              <span class="ctrl-label" style="margin:0;">Base Steps</span>
              <div class="seg-inline">
                <button type="button" class="seg-opt" data-bsteps="20">20 steps (~6m)</button>
                <button type="button" class="seg-opt active-blue" data-bsteps="30">30 steps (Default)</button>
              </div>
            </div>
          </div>
        </div>
        <div id="kcTurboStylizedAdvisory" class="turbo-stylized-advisory">
          <span><strong>Stylized 8-Step Turbo Draft Advisory:</strong> Realism LoRA is OFF and <code>r34l1sm</code> is stripped. 8-Step Turbo smooths fine stylized edges/textures compared to <strong>20&ndash;30 Step Base Model (Zero Realism LoRA)</strong>.</span>
          <button id="kcSwitchToBaseFromTurboBtn" type="button" class="btn-xs btn-blue">Switch to Base 30-Step</button>
        </div>
        <div id="kcStyleStaleBanner" class="style-stale-banner">
          <span id="kcStyleStaleText"><strong>Visual Style Changed Mid-Draft:</strong> One or more compiled clips were authored under a different visual style. Re-roll stale clips or reset the draft before publishing so all clips share one uniform style.</span>
          <button id="kcClearStaleDraftBtn" type="button" class="btn-xs btn-danger">Reset Stale Draft</button>
        </div>
      </section>
      <div class="channel-grid">
        <aside class="rail-stack" aria-label="Active Channel Assets">
          <section class="panel">
            <div class="panel-header" style="flex-wrap:nowrap;">
              <div class="panel-title-wrap">
                <span class="panel-title">1. Cast / People</span>
                <span class="panel-sub-tag">&lt;Picture 1..K&gt; &middot; people/</span>
              </div>
              <span id="kcCastCountBadge" class="meta-chip"><strong>0</strong> selected</span>
            </div>
            <div class="panel-body">
              <div class="pool-toolbar">
                <div class="pool-toolbar-group">
                  <span class="ctrl-label">Draw</span>
                  <div id="kcKnightCountGroup" class="seg-inline" role="radiogroup" aria-label="Target Cast Count">
                    <button type="button" class="seg-opt" data-kcount="1">1</button>
                    <button type="button" class="seg-opt active" data-kcount="2">2</button>
                    <button type="button" class="seg-opt" data-kcount="3">3</button>
                    <button type="button" class="seg-opt" data-kcount="4">4</button>
                    <button type="button" class="seg-opt" data-kcount="6">6</button>
                  </div>
                  <button id="kcRandomizeKnightsBtn" type="button" class="btn-amber btn-xs">&#127922; Randomize Cast</button>
                </div>
                <span id="kcKnightRandMetric" class="rand-metric">&lt; 10 ms &middot; 0 tok</span>
              </div>
              <div id="kcEmptyPoolWarn" class="inline-err-strip">
                <strong>HTTP 400 Fail-Fast:</strong> Zero cast members are marked <strong>In Pool</strong>. Enable at least 1 person below or upload a portrait in <code>people/</code>.
              </div>
              <div id="kcCastGrid" class="cast-grid"></div>
              <div style="margin-top:9px;font-size:10.5px;color:var(--text-dim);line-height:1.4;">
                Click a portrait to bind <code>&lt;Picture 1..K&gt;</code> for this episode; toggle <strong>In Pool / Excluded</strong> to control zero-token random draws.
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-header" style="flex-wrap:nowrap;">
              <div class="panel-title-wrap">
                <span class="panel-title">2. Physical Assets</span>
                <span class="panel-sub-tag">assets/{{props,weapons,vehicles}}</span>
              </div>
              <span id="kcAssetsCountBadge" class="meta-chip accent-amber"><strong>0</strong> assets</span>
            </div>
            <div class="panel-body">
              <div class="pool-toolbar">
                <div id="kcAssetsFilterBar" class="pool-toolbar-group">
                  <button type="button" class="btn-xs btn-amber" data-kasset="all">All (0)</button>
                  <button type="button" class="btn-xs btn-ghost" data-kasset="weapons">Weapons (0)</button>
                  <button type="button" class="btn-xs btn-ghost" data-kasset="props">Props (0)</button>
                  <button type="button" class="btn-xs btn-ghost" data-kasset="vehicles">Vehicles (0)</button>
                </div>
              </div>
              <div id="kcAssetsGrid" class="asset-mini-grid"></div>
              <div style="margin-top:9px;font-size:10.5px;color:var(--text-dim);line-height:1.4;">
                Uploaded <code>weapons/</code>, <code>props/</code>, and <code>vehicles/</code> bind automatically to matching seeds (or pin per seed) as <code>fully_preserved</code> entities.
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-header" style="flex-wrap:nowrap;">
              <div class="panel-title-wrap">
                <span class="panel-title">3. Optional Sets</span>
                <span id="kcSetsSubTag" class="panel-sub-tag">0..M &middot; channels/knightcore/sets/</span>
              </div>
              <span id="kcSetsCountBadge" class="meta-chip accent-blue"><strong>0</strong> sets &middot; Prompt-Only</span>
            </div>
            <div class="panel-body">
              <div class="pool-toolbar">
                <div class="pool-toolbar-group">
                  <button id="kcRandomizeSetBtn" type="button" class="btn-blue btn-xs">&#127922; Randomize Set</button>
                  <button id="kcClearSetsBtn" type="button" class="btn-ghost btn-xs">Clear / No Set</button>
                </div>
                <span id="kcSetRandMetric" class="rand-metric">&lt; 10 ms &middot; 0 tok</span>
              </div>
              <div id="kcZeroSetBanner" class="zero-set-banner show">
                <div><strong>Prompt-Only Location Active (0 Sets):</strong> Episode compiles, publishes &amp; renders from <code>&lt;Picture 1..K&gt;</code> cast &amp; physical assets alone while prompts describe the environment.</div>
              </div>
              <div id="kcSetsGrid" class="sets-grid"></div>
              <div class="mini-drop">
                <span>Upload optional set image (PNG / JPEG / WebP &le; 25 MiB)</span>
                <button id="kcUploadSetBtn" type="button" class="btn-sm">+ Upload Set</button>
                <input id="kcSetFileInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" multiple style="display:none;">
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-header" style="flex-wrap:nowrap;">
              <div class="panel-title-wrap">
                <span class="panel-title">3b. Style References</span>
                <span class="panel-sub-tag">refs/styles/ &middot; attribute_transfer</span>
              </div>
              <span id="kcStylesCountBadge" class="meta-chip"><strong>0</strong> selected</span>
            </div>
            <div class="panel-body">
              <div id="kcStylesGrid" class="sets-grid"></div>
              <div style="margin-top:8px;font-size:10.5px;color:var(--text-dim);line-height:1.4;">
                Optional visual treatment exemplars from <code>refs/styles/</code>. Each attached Style Reference counts toward MiniMax-H3&rsquo;s <code>1..9</code> visual cap, binds via fixed <code>attribute_transfer</code>, and auto-enables Base Zero-LoRA mode.
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-header" style="flex-wrap:nowrap;">
              <div class="panel-title-wrap">
                <span class="panel-title">4. Voice References</span>
                <span class="panel-sub-tag">&lt;Audio 1..3&gt; &middot; voices/</span>
              </div>
              <span id="kcVoiceCountBadge" class="meta-chip accent-violet"><strong>0</strong>/3 selected</span>
            </div>
            <div class="panel-body">
              <div id="kcVoiceAutoDialBanner" class="voice-auto-dial-banner">
                <div><strong>Auto-Dialogue Active:</strong> Selecting a voice reference automatically enables spoken <code>&lt;d&gt;</code> dialogue for this episode without overwriting your channel&rsquo;s saved default.</div>
              </div>
              <div id="kcVoiceList" class="voice-list"></div>
              <audio id="kcVoiceAudioPreview" controls style="display:none;width:100%;height:34px;margin-bottom:9px;"></audio>
              <div class="mini-drop">
                <span>Upload voice sample (2&ndash;15s &middot; .wav/.mp3/.m4a/.flac/.ogg)</span>
                <button id="kcUploadVoiceBtn" type="button" class="btn-sm">+ Upload Voice</button>
                <input id="kcVoiceFileInput" type="file" accept=".wav,.mp3,.m4a,.flac,.ogg,audio/wav,audio/mpeg,audio/mp4,audio/flac,audio/ogg" style="display:none;">
              </div>
              <div id="kcVoiceUploadStatus" style="display:none;margin-top:7px;font-family:var(--mono);font-size:10.5px;color:var(--text-dim);"></div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">5. Music Bed</span>
                <span id="kcMusicSubTag" class="panel-sub-tag">channels/knightcore/music/</span>
              </div>
              <span class="meta-chip accent-green">48 kHz Norm</span>
            </div>
            <div class="panel-body">
              <div id="kcMusicModeBar" class="music-mix-bar external-active">
                <span><strong>External Bed Active</strong> (-13 dB &middot; <code>non_diegetic_music: N/A</code>)</span>
                <span>Cut Xfade: <strong>0.15s</strong> &middot; Fade: <strong>1.2s</strong></span>
              </div>
              <div id="kcMusicList" class="music-list"></div>
              <audio id="kcAudioPreview" controls style="display:none;width:100%;height:34px;margin-bottom:9px;"></audio>
              <div class="mini-drop">
                <span>Upload track (.mp3 / .wav &le; 50 MiB)</span>
                <button id="kcUploadMusicBtn" type="button" class="btn-sm">+ Upload Audio</button>
                <input id="kcMusicFileInput" type="file" accept=".mp3,.wav,audio/mpeg,audio/wav" style="display:none;">
              </div>
            </div>
          </section>
        </aside>

        <div class="stage-stack">
          <section class="panel" aria-label="Episode Prompt Compiler & Channel Seed Bank">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">Episode Composer &amp; Channel Seed Bank</span>
                <span id="kcModePill" class="meta-chip accent-crimson">Multi-Scenario Montage &middot; 6 Clips</span>
              </div>
              <label id="kcAutopilotLabel" class="autopilot-toggle" for="kcAutopilotCheck">
                <input id="kcAutopilotCheck" type="checkbox">
                <span>Auto-Pilot</span>
              </label>
            </div>
            <div class="panel-body composer-controls">
              <div class="workspace-mode-bar" aria-label="Episode Composer Mode">
                <div id="kcBuilderModeGroup" class="ws-mode-group" role="tablist">
                  <button id="kcBuilderModeCustomBtn" type="button" class="ws-mode-btn" role="tab" aria-selected="false" data-bmode="custom">Custom Clip Builder (1&ndash;24 Clips)</button>
                  <button id="kcBuilderModeMontageBtn" type="button" class="ws-mode-btn active" role="tab" aria-selected="true" data-bmode="montage">Seed Bank Montage</button>
                </div>
                <span id="kcBuilderModeHint" style="font-size:11px;color:var(--text-dim);font-family:var(--mono);">Choose independent single-clip authoring or Seed Bank montage</span>
              </div>

              <div id="kcCustomClipComposer" class="custom-clip-card" style="display:none;" aria-label="Single-Clip Custom Builder">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                  <strong style="font-size:12.5px;">Author Independent Clip (1&ndash;9 Visuals, 0&ndash;3 Voices &le; 15s, &le; 12 Total)</strong>
                  <div id="ccCapBar" class="cc-cap-bar">
                    <span id="ccVisualCapPill" class="cc-cap-pill">Visual: 0 / 9</span>
                    <span id="ccVoiceCapPill" class="cc-cap-pill">Voices: 0 / 3 &middot; 0.0s / 15.0s</span>
                    <span id="ccTotalCapPill" class="cc-cap-pill">Total: 0 / 12</span>
                  </div>
                </div>

                <div id="ccSelectedSlotsStrip" class="cc-slot-strip">
                  <span style="font-size:11px;color:var(--text-muted);">Click GCS references below to assign <code>&lt;Subject 1..K&gt;</code> and optional <code>&lt;Voice 1..3&gt;</code> for this clip.</span>
                </div>

                <div class="cc-ref-tabs" id="ccRefPickerTabs" role="tablist">
                  <button type="button" class="btn-xs btn-blue" data-cctab="people">People</button>
                  <button type="button" class="btn-xs btn-ghost" data-cctab="assets">Assets</button>
                  <button type="button" class="btn-xs btn-ghost" data-cctab="sets">Sets</button>
                  <button type="button" class="btn-xs btn-ghost" data-cctab="styles">Styles</button>
                  <button type="button" class="btn-xs btn-ghost" data-cctab="voices">Voices</button>
                  <button id="ccClearRefsBtn" type="button" class="btn-xs btn-ghost" style="margin-left:auto;">Clear Clip Refs</button>
                </div>

                <div id="ccRefPickerGrid" class="cc-ref-picker-grid"></div>

                <div>
                  <label for="ccSituationInput" class="ctrl-label" style="display:block;margin-bottom:5px;">Clip Situation (Plain English for THIS clip only)</label>
                  <textarea
                    id="ccSituationInput"
                    class="premise-input"
                    rows="3"
                    placeholder="Describe what happens in this clip alone (e.g., <Subject 1> accidentally drops <Subject 2> into a neon puddle outside a 24-hour diner)..."
                  ></textarea>
                </div>

                <div class="cc-controls-row">
                  <div class="ctrl-group">
                    <label for="ccFramesSelect" class="ctrl-label" style="margin:0;">Frames</label>
                    <select id="ccFramesSelect" class="backend-select" aria-label="Custom Clip Frames">
                      <option value="56">56f (2.33s)</option>
                      <option value="73">73f (3.04s)</option>
                      <option value="90">90f (3.75s)</option>
                      <option value="107">107f (4.46s)</option>
                      <option value="124" selected>124f (5.00s)</option>
                    </select>
                    <label for="ccCameraStyleSelect" class="ctrl-label" style="margin:0;">Camera</label>
                    <select id="ccCameraStyleSelect" class="backend-select" aria-label="Custom Clip Camera Style">
                      <option value="" selected>Auto</option>
                    </select>
                    <label class="toggle-pill" for="ccVerbatimCheck" title="Skip LLM compilation and wrap your exact situation into the 6-section Ref2VA envelope">
                      <input id="ccVerbatimCheck" type="checkbox">
                      <span>Verbatim (Skip LLM)</span>
                    </label>
                  </div>
                  <button id="ccCompileAddBtn" type="button" class="btn-primary" disabled>Compile &amp; Add Clip</button>
                </div>
                <div id="ccTelemetryLine" style="font-family:var(--mono);font-size:11px;color:var(--text-dim);">Ready &middot; Local Headless agy (or Verbatim) &middot; Clips are independent with zero cross-clip carry-over.</div>
              </div>

              <div id="kcMontageComposerWrap" style="display:flex;flex-direction:column;gap:12px;">
              <div class="premise-stack">
                <div class="premise-header-row">
                  <span id="kcPremiseLabel" class="ctrl-label">Multi-Scenario Auto-Draw (Leave Blank for N Distinct Seeds, or Uncheck for Continuous Narrative)</span>
                  <div class="ctrl-group">
                    <button id="kcRandomSeedBtn" type="button" class="btn-amber btn-sm">&#127922; Random Seed</button>
                    <button id="kcToggleSeedBankBtn" type="button" class="btn-sm">Show Seed Bank (18/18)</button>
                    <span id="kcSeedRandMetric" class="rand-metric">&lt; 10 ms &middot; 0 tok</span>
                  </div>
                </div>
                <textarea
                  id="kcPremiseInput"
                  class="premise-input"
                  placeholder="Enter a direct 1-line comedic or narrative seed (setting -> Subject 1 does X to Subject 2), or leave blank in Multi-Scenario mode to draw N distinct channel seeds..."
                  aria-label="Active Freeform Episode Seed"
                ></textarea>
              </div>

              <div id="kcEmptySeedBankWarn" class="inline-err-strip">
                <strong>HTTP 400 Fail-Fast:</strong> Zero seeds are enabled in this channel's Seed Bank. Enable or add a seed below, or type a custom premise above.
              </div>

              <div id="kcSeedBankDrawer" class="seed-bank-drawer collapsed">
                <div class="seed-bank-top">
                  <div id="kcSeedFilters" class="seed-filter-pills">
                    <button type="button" class="filter-pill active" data-filter="all">All</button>
                    <button type="button" class="filter-pill" data-filter="flagship">Flagship</button>
                    <button type="button" class="filter-pill" data-filter="escalation">Escalation</button>
                    <button type="button" class="filter-pill" data-filter="armor">Impact</button>
                    <button type="button" class="filter-pill" data-filter="stunt">Stunts</button>
                    <button type="button" class="filter-pill" data-filter="brawl">Brawls</button>
                    <button type="button" class="filter-pill" data-filter="custom">Custom</button>
                  </div>
                  <div class="ctrl-group">
                    <button id="kcResetSeedsBtn" type="button" class="btn-xs btn-ghost" title="Restore default channel seeds">Reset Defaults</button>
                    <button id="kcOpenAddSeedBtn" type="button" class="btn-xs btn-blue">+ Add Seed</button>
                  </div>
                </div>

                <div id="kcSeedForm" class="seed-form">
                  <div class="seed-form-row">
                    <input id="kcSeedTitleInput" type="text" placeholder="Short title (e.g. Poker Table Rocket Launcher)" style="flex:1;min-width:160px;">
                    <select id="kcSeedTagSelect" aria-label="Seed Category Tag">
                      <option value="flagship">Flagship</option>
                      <option value="escalation">Escalation</option>
                      <option value="armor">Impact</option>
                      <option value="stunt">Stunts</option>
                      <option value="brawl">Brawls</option>
                      <option value="custom" selected>Custom</option>
                    </select>
                  </div>
                  <textarea id="kcSeedTextInput" rows="2" placeholder="Direct 1-line premise: Location -> Subject 1 does X to Subject 2..."></textarea>
                  <div style="display:flex;justify-content:flex-end;gap:6px;">
                    <button id="kcCancelSeedFormBtn" type="button" class="btn-xs btn-ghost">Cancel</button>
                    <button id="kcSaveSeedFormBtn" type="button" class="btn-xs btn-primary">Save Seed</button>
                  </div>
                </div>

                <div id="kcSeedList" class="seed-list"></div>
              </div>

              <div class="controls-bar">
                <div class="ctrl-group">
                  <span class="ctrl-label">Clips</span>
                  <div id="kcClipCountGroup" class="seg-inline" role="radiogroup" aria-label="Clip Count">
                    <button type="button" class="seg-opt" data-clips="3">3</button>
                    <button type="button" class="seg-opt" data-clips="4">4</button>
                    <button type="button" class="seg-opt" data-clips="5">5</button>
                    <button type="button" class="seg-opt active" data-clips="6">6 &middot; Default</button>
                    <button type="button" class="seg-opt" data-clips="7">7</button>
                    <button type="button" class="seg-opt" data-clips="8">8</button>
                  </div>
                  <label id="kcMultiScenarioLabel" class="toggle-pill on-crimson" for="kcMultiScenarioCheck">
                    <input id="kcMultiScenarioCheck" type="checkbox" checked>
                    <span>Multi-Scenario (1 Seed/Clip)</span>
                  </label>
                  <label id="kcWatermarkLabel" class="toggle-pill on-crimson" for="kcWatermarkCheck" title="Apply centered 3.0s PLATODOOM Y-axis CRT glitch watermark + full-frame CRT shutdown to final rendered episodes">
                    <input id="kcWatermarkCheck" type="checkbox" checked>
                    <span>PLATODOOM Watermark (3s CRT)</span>
                  </label>
                  <div class="seg-inline" role="radiogroup" aria-label="Prompt-Refiner Mode">
                    <button id="kcL2OnBtn" type="button" class="seg-opt active-blue">Prompt-Refiner ON</button>
                    <button id="kcL2OffBtn" type="button" class="seg-opt">Verbatim</button>
                  </div>
                  <select id="kcBackendSelect" class="backend-select" aria-label="Compiler Backend">
                    <option value="agy-local" selected>Local Headless agy (Default)</option>
                    <option value="qwen3.8-27b">qwen3.8-27b (Warm Colab Only)</option>
                  </select>
                </div>
                <button id="kcGenerateBtn" type="button" class="btn-primary">Generate 6-Clip Montage</button>
              </div>

              <div id="kcCompilerTelemetry" class="compiler-telemetry">
                <div><strong>Ready</strong> &middot; Local Headless agy (Plain Ref2VA Prompt Compiler &middot; 0 word/shot caps)</div>
                <div id="kcTermChips" class="term-chips"></div>
              </div>
              </div><!-- /#kcMontageComposerWrap -->
            </div>
          </section>

          <section class="panel" aria-label="Interactive Clip-List Review">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">Clip-List Review (Native 6-Section Ref2VA)</span>
                <span id="kcDraftEpisodeId" class="panel-sub-tag">No draft compiled yet</span>
              </div>
              <span id="kcDraftHealthBadge" class="meta-chip accent-blue">6-Section Ref2VA &middot; 100% Bijection &middot; 0 Ghost Refs</span>
            </div>
            <div id="kcColabWallClockWarn" class="cc-colab-warn" style="display:none;"></div>
            <div id="kcArcStrip" class="arc-strip"></div>
            <div id="kcFullPremiseStrip" class="full-premise-strip"></div>
            <div id="kcClipList" class="panel-body clip-list">
              <div class="empty-state">
                <h3>Compile or Author a 1&ndash;24 Clip Ref2VA Episode</h3>
                <p>Use <strong>Custom Clip Builder</strong> to author 1&ndash;24 independent clips directly, or <strong>Seed Bank Montage</strong> to generate a multi-clip montage from GCS <code>refs/</code>.</p>
              </div>
            </div>
            <div class="approve-bar">
              <div class="approve-summary">
                <strong id="kcApprovePath">channels/knightcore/episodes/&lt;episode_id&gt;/episode.json</strong>
                <span id="kcApproveMeta">Profile: realism_30step (Realism LoRA @ 0.75)</span>
              </div>
              <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
                <button id="kcResetDraftBtn" type="button" class="btn-ghost">Reset Draft</button>
                <button id="kcPublishBtn" type="button" class="btn-success" disabled>Publish to GCS</button>
                <button id="kcAddToBatchBtn" type="button" class="btn-batch-queue" disabled title="Publish &amp; append this episode to gs://&lt;bucket&gt;/queue/episodes/ (FIFO)">Add to Batch Queue</button>
                <button id="kcOpenColabTabBtn" type="button" class="btn-colab" disabled>Publish &amp; Open in Colab &#8599;</button>
                <button id="kcAutorunColabBtn" type="button" class="btn-autorun" disabled>Publish &amp; Auto-Run &#9654;</button>
              </div>
            </div>
          </section>

          <section id="kcColabRunPanel" class="panel" aria-label="Google Colab Render Runner">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">Google Colab Render Runner</span>
                <span id="kcColabNotebookTag" class="panel-sub-tag">MiniMax_H3_Episode_Engine.ipynb</span>
              </div>
              <span id="kcColabStateBadge" class="colab-status-pill">IDLE</span>
            </div>
            <div class="panel-body colab-runner-body">
              <div class="colab-runner-row">
                <div id="kcColabStatusMessage" class="colab-runner-msg">Ready. Select a LoRA profile above and click <strong>Open in Colab &#8599;</strong> or <strong>Auto-Run &#9654;</strong> on your compiled draft or any published episode below.</div>
                <div class="colab-runner-actions">
                  <button id="kcConnectDriveColabBtn" type="button" class="btn-xs btn-amber" style="display:none;" title="One-time Google Drive sign-in (drive.file) so Publish &amp; Open in Colab opens your pre-filled notebook in 1 click">Connect Google Drive for Colab</button>
                  <a id="kcColabDownloadLink" href="#" class="btn-xs btn-blue" style="display:none;text-decoration:none;" download>Download .ipynb &#8595;</a>
                  <a id="kcColabUrlLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-colab" style="display:none;text-decoration:none;">Open Colab &#8599;</a>
                  <a id="kcColabDriveLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-ghost" style="display:none;text-decoration:none;">GCS Folder &#8599;</a>
                  <button id="kcStopColabAutorunBtn" type="button" class="btn-xs btn-danger" style="display:none;">Stop Auto-Run</button>
                </div>
              </div>
              <pre id="kcColabOutputTail" class="colab-output-tail"></pre>
            </div>
          </section>

          <section class="panel" aria-label="Published Channel Episodes">
            <div class="panel-header">
              <span class="panel-title">Recent GCS Episodes &amp; Feed Curation</span>
              <span id="kcEpisodesSubTag" class="panel-sub-tag">Open Colab, Auto-Run, Watermark, Toggle Visibility, Edit Tags, or Delete</span>
            </div>
            <div id="kcEpisodesList" class="panel-body" style="font-size:12px;color:var(--text-dim);">No published episodes yet.</div>
          </section>
        </div>
      </div>
      </div><!-- /#ref2vaWorkspaceBody -->

      <div id="characterSwapWorkspaceBody" class="swap-workspace" aria-label="Video-to-Video Character Swap Studio">
        <div class="swap-media-grid">
          <section class="panel" aria-label="Source Performance Video">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">1. Source Performance Video</span>
                <span class="panel-sub-tag">&lt;Video 1&gt; &middot; shared videos/ &middot; strictly 1 clip</span>
              </div>
              <span id="swapVideoCountBadge" class="meta-chip"><strong>0</strong> videos</span>
            </div>
            <div class="panel-body">
              <div id="swapVideoDropzone" class="swap-dropzone" tabindex="0" role="button" aria-label="Upload source video">
                <div class="swap-dropzone-title">+ Upload Source Video (.mp4 / .mov &le; 250 MiB)</div>
                <div class="swap-dropzone-sub">Local ffprobe validation + first-frame thumbnail &middot; Synced with Reference Library &rarr; Videos</div>
              </div>
              <input id="swapVideoFileInput" type="file" accept=".mp4,.mov,video/mp4,video/quicktime" style="display:none;">
              <div id="swapVideoUploadStatus" class="swap-upload-status"></div>
              <div id="swapVideoGrid" class="swap-video-grid"></div>
              <div id="swapVideoPreviewWrap" class="swap-preview-box">
                <video id="swapVideoPlayer" controls playsinline preload="metadata"></video>
                <div id="swapVideoGeometryNote" class="swap-geo-bar"></div>
                <div id="swapLongClipWarn" class="swap-advisory-bar">
                  <span id="swapLongClipWarnText">Long clip advisory: clips &gt; 30s span multiple H3 Relay windows.</span>
                  <button id="swapWarnSlice5sBtn" type="button" class="btn-xs btn-amber">Use 5s Test Slice</button>
                </div>
              </div>
            </div>
          </section>

          <section class="panel" aria-label="Character Reference Image">
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">2. Character Reference</span>
                <span class="panel-sub-tag">&lt;Picture 1&gt; &middot; shared people/ &middot; strictly 1 character</span>
              </div>
              <span id="swapCharCountBadge" class="meta-chip accent-blue"><strong>0</strong> people</span>
            </div>
            <div class="panel-body">
              <div class="swap-gemini-opt">
                <label for="swapCharGeminiCheck">
                  <input id="swapCharGeminiCheck" type="checkbox">
                  Run Gemini portrait cleanup first
                </label>
                <div style="display:flex;align-items:center;gap:6px;">
                  <span style="font-family:var(--mono);font-size:10px;color:var(--text-muted);">Default: upload as-is</span>
                  <select id="swapCharOrthoPose" style="display:none;font-family:var(--mono);font-size:10.5px;background:var(--bg-card);color:var(--text);border:1px solid var(--border-strong);border-radius:5px;padding:2px 6px;">
                    <option value="neutral" selected>Neutral</option>
                    <option value="apose">A-Pose</option>
                    <option value="tpose">T-Pose</option>
                  </select>
                </div>
              </div>
              <div id="swapCharDropzone" class="swap-dropzone" tabindex="0" role="button" aria-label="Upload character reference image">
                <div class="swap-dropzone-title">+ Upload Character Portrait or Sheet (PNG / JPEG / WebP &le; 25 MiB)</div>
                <div id="swapCharDropzoneSub" class="swap-dropzone-sub">Uploads as-is to shared people/ (check Gemini cleanup above for messy photos)</div>
              </div>
              <input id="swapCharFileInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" style="display:none;">
              <div id="swapCharUploadStatus" class="swap-upload-status"></div>
              <div id="swapOrthoInlineBox" class="swap-ortho-inline">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                  <strong style="font-size:12px;color:#bae6fd;">Gemini Portrait Cleanup Preview</strong>
                  <span id="swapOrthoInlineDiag" style="font-family:var(--mono);font-size:10px;color:var(--text-dim);"></span>
                </div>
                <div class="swap-ortho-compare">
                  <img id="swapOrthoOrigImg" alt="Original portrait">
                  <img id="swapOrthoCleanImg" alt="Cleaned orthographic portrait">
                </div>
                <div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end;">
                  <button id="swapOrthoCancelBtn" type="button" class="btn-xs btn-ghost">Cancel</button>
                  <button id="swapOrthoRetryBtn" type="button" class="btn-xs">Regenerate</button>
                  <button id="swapOrthoApproveBtn" type="button" class="btn-xs btn-success">Approve &amp; Bind &lt;Picture 1&gt;</button>
                </div>
              </div>
              <div id="swapCharGrid" class="swap-char-grid"></div>
              <div id="swapCharBoundInfo" class="swap-geo-bar" style="margin-top:9px;"></div>
            </div>
          </section>
        </div>

        <section class="panel" aria-label="Character Swap Prompt and Refiner">
          <div class="panel-header">
            <div class="panel-title-wrap">
              <span class="panel-title">3. Swap Prompt &amp; Character Swap Refiner</span>
              <span id="swapPromptSubTag" class="panel-sub-tag">True Replace (Direct 1&ndash;2 Sentences &middot; ref_image_size=max) &middot; Zero r34l1sm</span>
            </div>
            <div class="ctrl-group">
              <div class="seg-inline" role="radiogroup" aria-label="Swap Fidelity Mode">
                <button id="swapStyleTrueBtn" type="button" class="seg-opt active-green" title="Native Character Swap V1.5 direct 1-2 sentence prompt + ref_image_size=max">True Replace</button>
                <button id="swapStyleMeldBtn" type="button" class="seg-opt" title="6-section [video editing + reference generation] prompt + ref_image_size=match">Meld</button>
              </div>
              <div class="seg-inline" role="radiogroup" aria-label="Character Swap Prompt Mode">
                <button id="swapRefinerOnBtn" type="button" class="seg-opt active-blue">Prompt-Refiner ON</button>
                <button id="swapRefinerOffBtn" type="button" class="seg-opt">Verbatim</button>
              </div>
              <select id="swapBackendSelect" class="backend-select" aria-label="Character Swap Compiler Backend">
                <option value="agy-local" selected>agy-local (Local · Default)</option>
                <option value="qwen3.8-27b">qwen3.8-27b (Warm Colab Only)</option>
              </select>
            </div>
          </div>
          <div class="panel-body" style="display:flex;flex-direction:column;gap:10px;">
            <div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px;flex-wrap:wrap;">
                <span class="ctrl-label">Swap Instruction (Starter / Verbatim Input)</span>
                <button id="swapCompileBtn" type="button" class="btn-primary btn-sm">Compile Swap Prompt (True Replace)</button>
              </div>
              <textarea id="swapInstructionInput" rows="3" style="width:100%;padding:9px 11px;background:var(--bg-inset);border:1px solid var(--border);border-radius:7px;color:var(--text);font-family:var(--sans);font-size:12.5px;" placeholder="Replace the selected person in &lt;Video 1&gt; with the character in &lt;Picture 1&gt;..."></textarea>
            </div>
            <div id="swapCompilerTelemetry" class="compiler-telemetry"></div>
            <div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px;flex-wrap:wrap;">
                <span class="ctrl-label">Editable Final Prompt Sent to Colab (Live Tag &amp; Safety Checks)</span>
                <div id="swapPromptGuardChips" class="guard-chips"></div>
              </div>
              <textarea id="swapCompiledPromptInput" class="swap-prompt-textarea" aria-label="Editable Compiled Character Swap Prompt"></textarea>
            </div>
          </div>
        </section>

        <section class="panel" aria-label="SAM 3.1 Masking, Trim, Resolution and Execution">
          <div class="panel-header">
            <div class="panel-title-wrap">
              <span class="panel-title">4. SAM 3.1 Masking, Slice &amp; Execution Controls</span>
              <span class="panel-sub-tag">Native SAM 3.1 + H3 Relay 2.0 (Strict Upstream As-Is &middot; Source Audio Preserved)</span>
            </div>
            <span id="swapExecModeBadge" class="meta-chip accent-green">Full Character Swap (Hands-Free)</span>
          </div>
          <div class="panel-body">
            <div class="swap-settings-grid">
              <div class="swap-field-card">
                <label for="swapSamTargetInput">Target Person Description (SAM 3.1)</label>
                <input id="swapSamTargetInput" type="text" value="person" placeholder='e.g. "person" or "woman in the red jacket on the left"'>
              </div>
              <div class="swap-field-card">
                <label for="swapSamSelectionSelect">Mask Selection Rule</label>
                <div class="swap-field-row">
                  <select id="swapSamSelectionSelect">
                    <option value="largest" selected>largest (default)</option>
                    <option value="index">index (explicit target #)</option>
                  </select>
                  <input id="swapSamIndexInput" type="number" min="0" max="32" value="0" style="width:74px;display:none;" aria-label="SAM Mask Selection Index">
                </div>
              </div>
              <div class="swap-field-card">
                <label for="swapSamExpansionInput">Mask Expansion (0&ndash;160 px)</label>
                <input id="swapSamExpansionInput" type="number" min="0" max="160" value="64">
              </div>

              <div class="swap-field-card">
                <label>Slice / Trim (0 = Full Video)</label>
                <div class="swap-field-row">
                  <input id="swapStartSecInput" type="number" min="0" step="0.5" value="0" title="Start Time (seconds)" placeholder="Start (s)">
                  <input id="swapDurationSecInput" type="number" min="0" step="0.5" value="0" title="Duration (0 = full video)" placeholder="Dur (0=Full)">
                  <button id="swapSlice5sBtn" type="button" class="btn-xs btn-amber" title="Test a cheap 5-second slice">Test 5s</button>
                  <button id="swapSliceFullBtn" type="button" class="btn-xs btn-ghost" title="Swap full video">Full</button>
                </div>
              </div>
              <div class="swap-field-card">
                <label for="swapResolutionCapSelect">Resolution Cap (32px-aligned, AR preserved)</label>
                <select id="swapResolutionCapSelect">
                  <option value="768" selected>768p (&le; 1.0 MP &middot; Production Default)</option>
                  <option value="480">480p (&le; 0.5 MP &middot; Fast Preview)</option>
                </select>
              </div>
              <div class="swap-field-card">
                <label for="swapSeedInput">Seed</label>
                <div class="swap-field-row">
                  <input id="swapSeedInput" type="number" min="0" max="2147483647" value="42">
                  <button id="swapRandomSeedBtn" type="button" class="btn-xs">&#127922; Random</button>
                </div>
              </div>
            </div>

            <details class="swap-advanced-details">
              <summary>Advanced SAM 3.1 Options (Detection / Tracking Thresholds &amp; Empty-Frame Recovery)</summary>
              <div class="swap-settings-grid" style="margin-top:9px;">
                <div class="swap-field-card">
                  <label for="swapSamDetectInput">Detection Threshold (default 0.35)</label>
                  <input id="swapSamDetectInput" type="number" min="0.05" max="0.95" step="0.05" value="0.35">
                </div>
                <div class="swap-field-card">
                  <label for="swapSamTrackInput">Tracking Threshold (default 0.50)</label>
                  <input id="swapSamTrackInput" type="number" min="0.05" max="0.95" step="0.05" value="0.50">
                </div>
                <div class="swap-field-card" style="justify-content:center;">
                  <label style="display:inline-flex;align-items:center;gap:7px;cursor:pointer;text-transform:none;font-size:12px;color:var(--text);">
                    <input id="swapSamRecoverCheck" type="checkbox" checked style="width:auto;">
                    Recover Empty Frames (H3RelayRecoverMasks)
                  </label>
                </div>
              </div>
            </details>

            <div class="swap-mask-toggle-bar">
              <label for="swapMaskPreviewOnlyCheck">
                <input id="swapMaskPreviewOnlyCheck" type="checkbox">
                Mask Preview Only (Skip 44 GB Diffusion Download &mdash; Inspect SAM 3.1 Mask First)
              </label>
              <span style="font-family:var(--mono);font-size:10.5px;color:#bae6fd;">Unchecked = Full Character Swap + SAM Preview straight through</span>
            </div>
            <div class="wm-toggle-bar">
              <label for="swapWatermarkCheck">
                <input id="swapWatermarkCheck" type="checkbox" checked>
                PLATODOOM Watermark (Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown)
              </label>
              <span id="swapWatermarkHint" style="font-family:var(--mono);font-size:10.5px;color:#fca5a5;">ON &middot; Applied automatically on Full Swap export</span>
            </div>
          </div>

          <div id="swapApproveBar" class="approve-bar">
            <div class="approve-summary">
              <strong id="swapApprovePath">channels/character-swap/jobs/&lt;job_id&gt;/swap_job.json</strong>
              <span id="swapApproveMeta">Bind &lt;Video 1&gt; and &lt;Picture 1&gt; above to publish or launch Colab.</span>
            </div>
            <div class="ctrl-group">
              <button id="swapPublishBtn" type="button" class="btn-sm" disabled>Publish to GCS</button>
              <button id="swapAddToBatchBtn" type="button" class="btn-batch-queue btn-sm" disabled title="Publish &amp; append this swap job to gs://&lt;bucket&gt;/queue/swap/ (FIFO)">Add to Batch Queue</button>
              <button id="swapOpenColabBtn" type="button" class="btn-colab btn-sm" disabled>Publish &amp; Open in Colab &#8599;</button>
              <button id="swapAutorunColabBtn" type="button" class="btn-autorun btn-sm" disabled>Publish &amp; Auto-Run &#9654;</button>
            </div>
          </div>
        </section>

        <section id="swapColabRunPanel" class="panel" aria-label="Character Swap Google Colab Runner">
          <div class="panel-header">
            <div class="panel-title-wrap">
              <span class="panel-title">Google Colab Character Swap Runner</span>
              <span id="swapColabNotebookTag" class="panel-sub-tag">MiniMax_H3_Character_Swap.ipynb (GCS Direct Staging)</span>
            </div>
            <span id="swapColabStateBadge" class="colab-status-pill">IDLE</span>
          </div>
          <div class="panel-body colab-runner-body">
            <div class="colab-runner-row">
              <div id="swapColabStatusMessage" class="colab-runner-msg">Ready. Bind &lt;Video 1&gt; + &lt;Picture 1&gt; and click <strong>Publish &amp; Open in Colab &#8599;</strong> or <strong>Publish &amp; Auto-Run &#9654;</strong>.</div>
              <div class="colab-runner-actions">
                <button id="swapConnectDriveColabBtn" type="button" class="btn-xs btn-amber" style="display:none;" title="One-time Google Drive sign-in (drive.file) so Publish &amp; Open in Colab opens your pre-filled notebook in 1 click">Connect Google Drive for Colab</button>
                <a id="swapColabDownloadLink" href="#" class="btn-xs btn-blue" style="display:none;text-decoration:none;" download>Download .ipynb &#8595;</a>
                <a id="swapColabUrlLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-colab" style="display:none;text-decoration:none;">Open Colab &#8599;</a>
                <a id="swapColabDriveLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-ghost" style="display:none;text-decoration:none;">GCS Job Folder &#8599;</a>
                <button id="swapStopColabAutorunBtn" type="button" class="btn-xs btn-danger" style="display:none;">Stop Auto-Run</button>
              </div>
            </div>
            <pre id="swapColabOutputTail" class="colab-output-tail"></pre>
          </div>
        </section>

        <section class="panel" aria-label="Recent Character Swap Jobs">
          <div class="panel-header">
            <div class="panel-title-wrap">
              <span class="panel-title">Recent Swap Jobs &amp; In-App Review</span>
              <span id="swapJobsSubTag" class="panel-sub-tag">Built-in Video Player (HTTP 206) &middot; SAM Mask Preview &middot; Re-Run SAM &middot; Reload &amp; Tweak</span>
            </div>
            <button id="swapRefreshJobsBtn" type="button" class="btn-xs">Refresh Jobs</button>
          </div>
          <div id="swapJobsList" class="panel-body" style="font-size:12px;color:var(--text-dim);">No Character Swap jobs yet.</div>
        </section>
      </div><!-- /#characterSwapWorkspaceBody -->
    </section>
  </main>

  <div id="newChannelModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="newChannelModalHeading">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="newChannelModalHeading"><span class="dot tally"></span> Create New Channel</h2>
        <button id="kcCloseNewChannelModalBtn" type="button" class="btn-xs btn-ghost" aria-label="Close Create New Channel Modal">&times;</button>
      </div>
      <div class="modal-body">
        <div class="field">
          <label>Channel Kind</label>
          <div id="newChannelKindChooser" class="kind-chooser" role="radiogroup" aria-label="Channel Kind">
            <button type="button" class="kind-opt-btn active" data-kind="ref2va">
              <strong>Ref2VA Episode Channel</strong>
              <span>1&ndash;24 clip Custom Builder or Seed Bank Montage, 9:16 default, 30-Step Realism / 8-Step Ref2V Turbo</span>
            </button>
            <button type="button" class="kind-opt-btn" data-kind="character_swap">
              <strong>Character Swap (Video-to-Video)</strong>
              <span>1 source video + 1 character, Character Swap LoRA V1.5 + H3 Relay 2.0 + SAM 3.1</span>
            </button>
          </div>
        </div>
        <div class="modal-row-2">
          <div class="field">
            <label for="newChannelIdInput">Channel Slug (channel_id)</label>
            <input id="newChannelIdInput" class="mono" type="text" placeholder="e.g. midnight-noir or dance-swaps" autocomplete="off">
            <div id="newChannelIdHint" class="slug-status invalid">
              <span>Enter 2&ndash;40 lowercase letters, digits, hyphens, or underscores</span>
            </div>
          </div>
          <div class="field">
            <label for="newChannelTitleInput">Display Title</label>
            <input id="newChannelTitleInput" type="text" placeholder="e.g. Midnight Noir or Dance Character Swaps">
          </div>
        </div>
        <div class="drive-path-preview">
          GCS Channel Pack Path: <strong id="newChannelDrivePathPreview" style="color:#bae6fd;">channels/&lt;slug&gt;/channel.json</strong>
        </div>

        <div id="newChannelRef2vaFields" style="display:flex;flex-direction:column;gap:12px;">
          <div class="field">
            <label for="newChannelStylePresetSelect">Optional Default Visual Style</label>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <select id="newChannelStylePresetSelect" style="padding:6px 8px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg-inset);color:var(--text);font-size:12px;">
                <option value="photorealistic" selected>Photorealistic (Default)</option>
                <option value="low_poly_ps2">Low-Poly PS2 3D CG</option>
                <option value="claymation">Claymation Stop-Motion</option>
                <option value="custom">Custom...</option>
              </select>
              <input id="newChannelStylePromptInput" type="text" placeholder="Optional plain-English default style (blank = Photorealistic)" style="flex:1;min-width:180px;">
            </div>
          </div>
          <div class="field">
            <label for="newChannelVibeInput">Channel Aesthetic &amp; Vibe Starter Guide</label>
            <textarea id="newChannelVibeInput" rows="4" placeholder="Describe camera feel, lighting, locations, and tone for this channel's LLM Prompt-Refiner..."></textarea>
            <div class="preset-row" id="newChannelPresets">
              <button type="button" class="btn-xs btn-ghost" data-preset="slapstick">Preset: Candid 2000s Slapstick</button>
              <button type="button" class="btn-xs btn-violet" data-preset="noir">Preset: Neo-Noir Dialogue</button>
              <button type="button" class="btn-xs btn-ghost" data-preset="product">Preset: Clean Tabletop Product</button>
            </div>
          </div>
          <div class="toggles-grid">
            <div class="toggle-card">
              <label for="newChannelDialogueSelect">Dialogue Mode</label>
              <select id="newChannelDialogueSelect">
                <option value="non_verbal_only" selected>OFF (Pure Foley)</option>
                <option value="dialogue_allowed">ON (Dialogue &lt;d&gt;)</option>
              </select>
            </div>
            <div class="toggle-card">
              <label for="newChannelMusicSelect">Music Mode</label>
              <select id="newChannelMusicSelect">
                <option value="external_bed_only" selected>External Bed (N/A)</option>
                <option value="native_music_allowed">Native Music ON</option>
              </select>
            </div>
            <div class="toggle-card">
              <label for="newChannelEpisodeModeSelect">Episode Mode</label>
              <select id="newChannelEpisodeModeSelect">
                <option value="multi_scenario_montage" selected>Multi-Scenario Montage</option>
                <option value="continuous_narrative">Continuous Narrative</option>
              </select>
            </div>
          </div>
        </div>

        <div id="newChannelSwapFields" style="display:none;flex-direction:column;gap:12px;">
          <div class="modal-row-2">
            <div class="field">
              <label for="newChannelSwapProfileSelect">Default Sticky Swap Profile</label>
              <select id="newChannelSwapProfileSelect">
                <option value="swap_turbo_8step" selected>8-Step FL2V Turbo (Relay 2.0 + SAM 3.1) · Default</option>
                <option value="swap_hero_30step">30-Step Un-Distilled Hero (Relay 2.0 + SAM 3.1)</option>
              </select>
            </div>
            <div class="field">
              <label for="newChannelSwapTargetInput">Default SAM 3.1 Target Description</label>
              <input id="newChannelSwapTargetInput" type="text" value="person" placeholder="person">
            </div>
          </div>
          <div class="modal-row-2">
            <div class="field">
              <label for="newChannelSwapResSelect">Default Resolution Cap</label>
              <select id="newChannelSwapResSelect">
                <option value="768" selected>768p (&le; 1.0 MP · Production Default)</option>
                <option value="480">480p (&le; 0.5 MP · Fast Preview)</option>
              </select>
            </div>
            <div class="field">
              <label for="newChannelSwapStyleSelect">Default Swap Mode</label>
              <select id="newChannelSwapStyleSelect">
                <option value="true_replace" selected>True Replace (Direct &middot; ref_image_size=max &middot; Default)</option>
                <option value="meld">Meld (6-Section Blended &middot; ref_image_size=match)</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="newChannelSwapRefinerSelect">Default Prompt-Refiner Mode</label>
            <select id="newChannelSwapRefinerSelect">
              <option value="refined" selected>Prompt-Refiner ON (Default)</option>
              <option value="verbatim">Verbatim (Pass-Through)</option>
            </select>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button id="kcCancelNewChannelBtn" type="button" class="btn-ghost">Cancel</button>
        <button id="newChannelSubmitBtn" type="button" class="btn-primary" disabled>Create Channel Pack</button>
      </div>
    </div>
  </div>

  <footer class="footer">
    <span>127.0.0.1:{int(port)} &middot; Loopback Isolated &middot; Storage: Google Cloud Storage (GCS) &middot; PLATODOOM // FILMS Studio</span>
    <div style="display:flex;align-items:center;gap:12px;">
      <span>GCS Bucket: <strong id="footerRootName" style="color:var(--text-dim);">gs://&lt;unset&gt;</strong>/refs/{{people,scenes,assets/{{props,weapons,vehicles}},videos,voices}}</span>
      <button id="stopServerBtn" class="btn-sm btn-ghost" type="button">Stop Server</button>
    </div>
  </footer>

<script>
(() => {{
  const CSRF_TOKEN = {csrf_json};
  const MAX_BYTES = {MAX_UPLOAD_FILE_BYTES};
  const MAX_VIDEO_BYTES = {MAX_VIDEO_UPLOAD_FILE_BYTES};
  const MAX_VOICE_BYTES = {MAX_VOICE_UPLOAD_FILE_BYTES};
  const MAX_CONCURRENCY = {MAX_CONCURRENT_UPLOADS};
  const CATEGORIES = ["people", "scenes", "assets", "styles", "videos", "voices"];
  const IMAGE_CATEGORIES = ["people", "scenes", "assets", "styles"];
  const VOICE_EXTS = [".wav", ".mp3", ".m4a", ".flac", ".ogg"];
  const ASSET_SUBFOLDERS = ["props", "weapons", "vehicles"];
  const ASSET_SUBFOLDER_TO_KIND = {{ props: "prop", weapons: "weapon", vehicles: "vehicle" }};

  const state = {{
    status: null,
    activeUploadCategory: "people",
    activeUploadSubfolder: "props",
    activeLibraryTab: "people",
    activeLibraryAssetSubfolder: "all",
    library: {{ people: [], scenes: [], assets: [], styles: [], videos: [], voices: [] }},
    assetSubfolders: {{ props: [], weapons: [], vehicles: [] }},
    counts: {{ people: 0, scenes: 0, assets: 0, styles: 0, videos: 0, voices: 0, total: 0 }},
    queue: [],
    uploading: false,
    pendingTrashId: null,
    nextQueueId: 1,
    activeOrtho: null,
  }};

  const $ = (id) => document.getElementById(id);

  function fmtBytes(n) {{
    if (!Number.isFinite(n) || n < 0) return "0 B";
    if (n < 1024) return `${{n}} B`;
    if (n < 1024 * 1024) return `${{(n / 1024).toFixed(1)}} KiB`;
    return `${{(n / (1024 * 1024)).toFixed(2)}} MiB`;
  }}

  function fmtDate(iso) {{
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString(undefined, {{ month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }});
  }}

  function showAlert(msg, kind = "info") {{
    const banner = $("alertBanner");
    $("alertText").textContent = msg;
    banner.className = `banner show ${{kind}}`;
  }}

  function clearAlert() {{
    $("alertBanner").className = "banner";
  }}

  async function apiFetch(path, opts = {{}}) {{
    const method = (opts.method || "GET").toUpperCase();
    const headers = Object.assign({{}}, opts.headers || {{}});
    if (method !== "GET" && method !== "HEAD") {{
      headers["{_CSRF_HEADER_NAME}"] = CSRF_TOKEN;
    }}
    const resp = await fetch(path, {{
      credentials: "same-origin",
      ...opts,
      method,
      headers,
    }});
    let payload = null;
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("application/json")) {{
      payload = await resp.json();
    }}
    if (!resp.ok) {{
      const err = new Error((payload && payload.message) || `Request failed (HTTP ${{resp.status}})`);
      err.status = resp.status;
      err.code = (payload && payload.code) || `HTTP_${{resp.status}}`;
      err.payload = payload;
      throw err;
    }}
    return payload;
  }}

  function isGcsReady() {{
    return Boolean(state.status && state.status.gcs_ready);
  }}

  function activeGcsBucketPrefix() {{
    const b = state.status && state.status.gcs_bucket;
    return b ? `gs://${{b}}` : "gs://<unset>";
  }}

  function updateAuthUI() {{
    const st = state.status;
    if (!st) return;
    const gcs = st.gcs_status || {{}};
    const bucket = st.gcs_bucket || gcs.bucket || "";
    const project = st.gcs_project_id || gcs.project_id || "986841091516";
    const bucketLbl = bucket ? `gs://${{bucket}}` : "gs://<unset>";
    if ($("gcsBucketDisplay")) $("gcsBucketDisplay").textContent = bucketLbl;
    if ($("footerRootName")) $("footerRootName").textContent = bucketLbl;
    if ($("gcsBucketInput") && document.activeElement !== $("gcsBucketInput")) {{
      $("gcsBucketInput").value = bucket;
    }}
    if ($("gcsProjectInput") && document.activeElement !== $("gcsProjectInput")) {{
      $("gcsProjectInput").value = project;
    }}
    if ($("gcsCredsPathInput") && document.activeElement !== $("gcsCredsPathInput") && gcs.credentials_path) {{
      $("gcsCredsPathInput").value = gcs.credentials_path;
    }}

    const driveLink = $("openDriveLink");
    if (driveLink) {{
      const consoleUrl = st.gcs_console_url || st.root_web_link || "";
      if (consoleUrl && st.gcs_ready) {{
        driveLink.href = consoleUrl;
        driveLink.style.display = "inline";
      }} else {{
        driveLink.style.display = "none";
      }}
    }}

    const dot = $("authDot");
    const statusText = $("authStatusText");
    const setupBtn = $("setupClientBtn");
    const drawer = $("oauthSetupDrawer");
    const gcsLine = $("gcsSetupStatusLine");

    if (st.gcs_ready) {{
      dot.className = "dot online";
      statusText.textContent = `GCS Connected · ${{bucketLbl}}`;
      if (setupBtn) setupBtn.textContent = "GCS Setup";
      if (drawer) drawer.classList.remove("open");
      if (gcsLine) {{
        const corsTag = st.cors_configured ? "CORS OK" : "CORS pending";
        gcsLine.textContent = `Connected: ${{bucketLbl}} (Project ${{project}} · Auth: ${{gcs.auth_source || "ADC"}} · ${{corsTag}})`;
      }}
    }} else {{
      dot.className = "dot warn";
      statusText.textContent = bucket ? "GCS Auth / Bucket Check Needed" : "GCS Setup Required";
      if (setupBtn) setupBtn.textContent = "Configure GCS";
      if (drawer) drawer.classList.add("open");
      if (gcsLine) {{
        gcsLine.textContent = gcs.message || "Enter your GCS bucket name (Project 986841091516) and click Save GCS Config or Initialize & Verify Bucket.";
      }}
    }}
    const driveAuth = st.colab_drive_auth || {{}};
    const needsDriveConnect = driveAuth && driveAuth.ready === false;
    for (const btnId of ["kcConnectDriveColabBtn", "swapConnectDriveColabBtn", "batchConnectDriveColabBtn"]) {{
      const b = $(btnId);
      if (b) {{
        b.style.display = needsDriveConnect ? "inline-flex" : "none";
        if (driveAuth.reason) b.title = `One-time Google Drive sign-in for 1-click Colab opening (${{driveAuth.reason}})`;
      }}
    }}
    updateUploadButtonState();
  }}

  function updateGeminiAndModesUI() {{
    const st = state.status || {{}};
    const gem = st.gemini || {{}};
    const gemDot = $("geminiDot");
    const gemLbl = $("geminiBtnLabel");
    const gemPrev = $("geminiPreviewText");
    if (gem.configured) {{
      gemDot.className = "dot online";
      gemLbl.textContent = `Gemini (${{gem.source || "ok"}})`;
      gemPrev.textContent = `${{gem.masked_preview || "***"}} (${{gem.source || "config"}})`;
    }} else {{
      gemDot.className = "dot warn";
      gemLbl.textContent = "Gemini Key (unset)";
      gemPrev.textContent = "<not set>";
    }}

    const hf = st.hf || {{}};
    const hfDot = $("hfDot");
    const hfLbl = $("hfBtnLabel");
    const hfPrev = $("hfPreviewText");
    if (hfDot && hfLbl && hfPrev) {{
      if (hf.configured) {{
        hfDot.className = "dot online";
        hfLbl.textContent = `HF Key (${{hf.source || "ok"}})`;
        hfPrev.textContent = `${{hf.masked_preview || "***"}} (${{hf.source || "config"}})`;
      }} else {{
        hfDot.className = "dot warn";
        hfLbl.textContent = "HF Key (unset)";
        hfPrev.textContent = "<not set>";
      }}
    }}

    const strip = $("modesStripItems");
    strip.textContent = "";
    const modes = st.modes || [];
    for (const m of modes) {{
      const chip = document.createElement("span");
      chip.className = "mode-chip";
      const sp = m.sampling_profile || {{}};
      const samTag = m.sam_verification_required ? " · SAM Gate" : "";
      chip.textContent = `${{m.command}} (${{sp.steps || "-"}}s${{samTag}})`;
      chip.title = `${{m.backing_notebook}} — ${{m.primary_use_case || ""}}`;
      strip.appendChild(chip);
    }}
  }}

  async function loadStatus() {{
    try {{
      const st = await apiFetch("/api/status");
      state.status = st;
      updateAuthUI();
      updateGeminiAndModesUI();
      if (st.gcs_ready) {{
        await loadLibrary();
      }} else {{
        renderLibrary();
      }}
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }}

  function normalizeAssetSubfolder(raw) {{
    const s = String(raw || "").trim().toLowerCase();
    return ASSET_SUBFOLDERS.includes(s) ? s : "props";
  }}

  function deriveAssetSubfolders(assetsList, serverMap) {{
    const out = {{ props: [], weapons: [], vehicles: [] }};
    if (serverMap && typeof serverMap === "object") {{
      for (const sub of ASSET_SUBFOLDERS) {{
        if (Array.isArray(serverMap[sub])) out[sub] = serverMap[sub].slice();
      }}
      if (out.props.length || out.weapons.length || out.vehicles.length || !(assetsList || []).length) {{
        return out;
      }}
    }}
    for (const item of (assetsList || [])) {{
      const sub = normalizeAssetSubfolder(item.asset_subfolder || (item.kind === "weapon" ? "weapons" : (item.kind === "vehicle" ? "vehicles" : "props")));
      out[sub].push(item);
    }}
    return out;
  }}

  function renderAssetSubfolderFilterBar() {{
    const bar = $("assetSubfolderFilterBar");
    if (!bar) return;
    const authed = isGcsReady();
    const show = authed && state.activeLibraryTab === "assets";
    bar.classList.toggle("show", show);
    const total = (state.library.assets || []).length;
    const counts = {{
      all: total,
      props: (state.assetSubfolders.props || []).length,
      weapons: (state.assetSubfolders.weapons || []).length,
      vehicles: (state.assetSubfolders.vehicles || []).length,
    }};
    const labels = {{ all: "All", props: "Props", weapons: "Weapons", vehicles: "Vehicles" }};
    bar.querySelectorAll("button[data-subfilter]").forEach((btn) => {{
      const key = btn.dataset.subfilter || "all";
      btn.textContent = `${{labels[key] || key}} (${{counts[key] ?? 0}})`;
      const active = state.activeLibraryAssetSubfolder === key;
      btn.className = active ? "btn-xs btn-amber" : "btn-xs btn-ghost";
    }});
  }}

  async function loadLibrary() {{
    if (!isGcsReady()) {{
      renderLibrary();
      return;
    }}
    try {{
      const data = await apiFetch("/api/files?include_videos=1&include_voices=1&include_asset_subfolders=1");
      state.library = Object.assign({{ people: [], scenes: [], assets: [], styles: [], videos: [], voices: [] }}, data.categories || {{}});
      state.assetSubfolders = deriveAssetSubfolders(state.library.assets, data.asset_subfolders);
      state.counts = Object.assign({{ people: 0, scenes: 0, assets: 0, styles: 0, videos: 0, voices: 0, total: 0 }}, data.counts || {{}});
      if ((data.gcs_console_url || data.root_web_link) && state.status) {{
        const linkUrl = data.gcs_console_url || data.root_web_link;
        state.status.root_web_link = linkUrl;
        if ($("openDriveLink")) {{
          $("openDriveLink").href = linkUrl;
          $("openDriveLink").style.display = "inline";
        }}
      }}
      for (const cat of CATEGORIES) {{
        const el = $(`count-${{cat}}`);
        if (el) el.textContent = String(state.counts[cat] || 0);
      }}
      renderLibrary();
    }} catch (err) {{
      if (err.status === 401 || err.code === "GCS_AUTH_REQUIRED" || err.code === "GCS_NOT_CONFIGURED") {{
        showAlert(err.message || "GCS credentials or bucket setup required.", "warn");
        await loadStatus();
      }} else {{
        showAlert(err.message, "error");
      }}
    }}
  }}

  function renderLibrary() {{
    const container = $("libraryContainer");
    container.textContent = "";
    const authed = isGcsReady();
    const rootName = `${{activeGcsBucketPrefix()}}/refs`;
    renderAssetSubfolderFilterBar();

    if (!authed) {{
      const box = document.createElement("div");
      box.className = "empty-state";
      const h3 = document.createElement("h3");
      h3.textContent = "Configure Google Cloud Storage (GCS) to browse your Reference Library";
      const p = document.createElement("p");
      p.textContent = `Enter your GCS bucket name (Project 986841091516) in the GCS Setup drawer above and click Save GCS Config or Initialize & Verify Bucket to provision refs/people, refs/scenes, refs/assets/{{props,weapons,vehicles}}, refs/videos, and refs/voices.`;
      box.appendChild(h3);
      box.appendChild(p);
      container.appendChild(box);
      return;
    }}

    let items = state.library[state.activeLibraryTab] || [];
    if (state.activeLibraryTab === "assets" && state.activeLibraryAssetSubfolder !== "all") {{
      items = items.filter((it) => normalizeAssetSubfolder(it.asset_subfolder || (it.kind === "weapon" ? "weapons" : (it.kind === "vehicle" ? "vehicles" : "props"))) === state.activeLibraryAssetSubfolder);
    }}
    if (!items.length) {{
      const box = document.createElement("div");
      box.className = "empty-state";
      const h3 = document.createElement("h3");
      const subSuffix = state.activeLibraryTab === "assets" && state.activeLibraryAssetSubfolder !== "all"
        ? `/${{state.activeLibraryAssetSubfolder}}`
        : "";
      h3.textContent = `No files in ${{state.activeLibraryTab}}${{subSuffix}} yet`;
      const p = document.createElement("p");
      if (state.activeLibraryTab === "voices") {{
        p.textContent = `Drag .wav, .mp3, .m4a, .flac, or .ogg voice samples (2–15s, ≤ 25 MiB) into the uploader on the left to add them to ${{rootName}}/voices.`;
      }} else if (state.activeLibraryTab === "videos") {{
        p.textContent = `Drag .mp4 or .mov source performance videos into the uploader on the left to add them to ${{rootName}}/videos.`;
      }} else {{
        p.textContent = `Drag PNG, JPEG, or WebP images into the uploader on the left to add them to ${{rootName}}/${{state.activeLibraryTab}}${{subSuffix}}.`;
      }}
      box.appendChild(h3);
      box.appendChild(p);
      container.appendChild(box);
      return;
    }}

    const grid = document.createElement("div");
    grid.className = "cards-grid";

    for (const item of items) {{
      const card = document.createElement("article");
      card.className = "ref-card";
      const isVoiceItem = item.category === "voices" || item.media_kind === "audio";
      const isVideoItem = item.category === "videos" || item.media_kind === "video";
      const itemSub = item.category === "assets"
        ? normalizeAssetSubfolder(item.asset_subfolder || (item.kind === "weapon" ? "weapons" : (item.kind === "vehicle" ? "vehicles" : "props")))
        : null;
      const itemKind = item.category === "assets"
        ? (item.kind || ASSET_SUBFOLDER_TO_KIND[itemSub] || "prop")
        : (item.category === "styles" ? "style" : (isVoiceItem ? "voice" : null));

      const thumbWrap = document.createElement("div");
      thumbWrap.className = "ref-thumb-wrap";
      if (itemKind) {{
        const kb = document.createElement("span");
        kb.className = `kind-badge kind-${{itemKind}} ref-sub-badge`;
        kb.textContent = itemKind.toUpperCase();
        thumbWrap.appendChild(kb);
      }}
      if (isVideoItem) {{
        const vbox = document.createElement("div");
        vbox.className = "lib-video-box";
        if (item.media_url) {{
          const vidEl = document.createElement("video");
          vidEl.controls = true;
          vidEl.playsInline = true;
          vidEl.preload = "metadata";
          if (item.thumbnail_url) vidEl.poster = item.thumbnail_url;
          vidEl.src = item.media_url;
          vbox.appendChild(vidEl);
        }} else if (item.thumbnail_url) {{
          const img = document.createElement("img");
          img.src = item.thumbnail_url;
          img.alt = item.name;
          img.loading = "lazy";
          vbox.appendChild(img);
        }} else {{
          const ph = document.createElement("div");
          ph.className = "video-thumb-placeholder";
          const extLbl = (item.name.split(".").pop() || "VIDEO").toUpperCase();
          ph.textContent = `SOURCE VIDEO (${{extLbl}})`;
          vbox.appendChild(ph);
        }}
        thumbWrap.appendChild(vbox);
      }} else if (isVoiceItem) {{
        const ph = document.createElement("div");
        ph.className = "voice-thumb-placeholder";
        const extLbl = (item.format || item.name.split(".").pop() || "AUDIO").toUpperCase();
        const titleDiv = document.createElement("div");
        titleDiv.textContent = `VOICE SAMPLE (${{extLbl}})`;
        ph.appendChild(titleDiv);
        if (item.media_url) {{
          const audioEl = document.createElement("audio");
          audioEl.className = "voice-card-audio";
          audioEl.controls = true;
          audioEl.preload = "none";
          audioEl.src = item.media_url;
          ph.appendChild(audioEl);
        }}
        thumbWrap.appendChild(ph);
      }} else {{
        const img = document.createElement("img");
        img.src = item.thumbnail_url;
        img.alt = item.name;
        img.loading = "lazy";
        thumbWrap.appendChild(img);
      }}
      card.appendChild(thumbWrap);

      const body = document.createElement("div");
      body.className = "ref-body";

      const nameEl = document.createElement("div");
      nameEl.className = "ref-name";
      nameEl.title = item.name;
      nameEl.textContent = item.name;
      body.appendChild(nameEl);

      const dimStr = item.width && item.height ? `${{item.width}}x${{item.height}} · ` : "";
      const durStr = (isVoiceItem || isVideoItem) && Number.isFinite(Number(item.duration_sec)) ? `${{Number(item.duration_sec).toFixed(1)}}s · ` : "";
      const vidExtra = isVideoItem
        ? `${{item.has_audio === false ? "Silent" : (item.has_audio === true ? "Has Audio" : "")}}${{(item.estimated_window_count || item.estimated_windows) ? ` · ${{item.estimated_window_count || item.estimated_windows}}w` : ""}}`
        : "";
      const lblStr = item.asset_label
        ? ` · label: ${{item.asset_label}}`
        : (isVoiceItem ? ` · @${{String(item.name || "").replace(/\\.[^.]+$/, "")}}` : (vidExtra ? ` · ${{vidExtra}}` : ""));
      const infoEl = document.createElement("div");
      infoEl.className = "ref-info";
      infoEl.textContent = `${{dimStr}}${{durStr}}${{fmtBytes(item.size_bytes)}}${{lblStr}} · ${{fmtDate(item.modified_time)}}`;
      body.appendChild(infoEl);

      if ((item.category === "people" || item.category === "assets") && (item.already_stylized || item.provenance === "stylized")) {{
        const pb = document.createElement("span");
        pb.className = "provenance-pill";
        pb.textContent = item.style_label ? `STYLIZED · ${{item.style_label}}` : "STYLIZED";
        body.appendChild(pb);
      }}

      if (item.advisories && item.advisories.length) {{
        for (const adv of item.advisories) {{
          const b = document.createElement("span");
          b.className = "badge badge-warn";
          b.textContent = adv;
          body.appendChild(b);
        }}
      }}

      const actions = document.createElement("div");
      actions.className = "ref-actions";

      if (!isVideoItem && !isVoiceItem) {{
        const moveSel = document.createElement("select");
        moveSel.setAttribute("aria-label", `Move ${{item.name}} to category`);
        const curKey = item.category === "assets" ? `assets:${{itemSub}}` : item.category;
        const moveTargets = [
          {{ key: "people", cat: "people", sub: null, label: "people" }},
          {{ key: "scenes", cat: "scenes", sub: null, label: "scenes" }},
          {{ key: "styles", cat: "styles", sub: null, label: "styles" }},
          {{ key: "assets:props", cat: "assets", sub: "props", label: "assets/props" }},
          {{ key: "assets:weapons", cat: "assets", sub: "weapons", label: "assets/weapons" }},
          {{ key: "assets:vehicles", cat: "assets", sub: "vehicles", label: "assets/vehicles" }},
        ];
        for (const mt of moveTargets) {{
          const opt = document.createElement("option");
          opt.value = mt.key;
          opt.textContent = mt.key === curKey ? `In ${{mt.label}}` : `Move -> ${{mt.label}}`;
          if (mt.key === curKey) opt.selected = true;
          moveSel.appendChild(opt);
        }}
        moveSel.addEventListener("change", async () => {{
          const selectedKey = moveSel.value;
          if (selectedKey === curKey) return;
          const [targetCat, targetSub] = selectedKey.split(":");
          moveSel.disabled = true;
          try {{
            const reqBody = {{
              target_category: targetCat,
              conflict_policy: $("conflictPolicySelect").value,
            }};
            if (targetCat === "assets" && targetSub) {{
              reqBody.target_subfolder = targetSub;
            }}
            await apiFetch(`/api/files/${{encodeURIComponent(item.id)}}/move`, {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify(reqBody),
            }});
            showAlert(`Moved "${{item.name}}" to ${{targetSub ? `${{targetCat}}/${{targetSub}}` : targetCat}}.`, "success");
            await loadLibrary();
          }} catch (err) {{
            showAlert(err.message, "error");
            moveSel.value = curKey;
            moveSel.disabled = false;
          }}
        }});
        actions.appendChild(moveSel);
      }} else {{
        const linkEl = document.createElement("a");
        linkEl.href = item.web_view_link;
        linkEl.target = "_blank";
        linkEl.rel = "noopener noreferrer";
        linkEl.className = "btn btn-sm btn-ghost";
        linkEl.textContent = "GCS ↗";
        actions.appendChild(linkEl);
      }}

      if (state.pendingTrashId === item.id) {{
        const yesBtn = document.createElement("button");
        yesBtn.type = "button";
        yesBtn.className = "btn-sm btn-danger";
        yesBtn.textContent = "Confirm";
        yesBtn.addEventListener("click", async () => {{
          yesBtn.disabled = true;
          try {{
            await apiFetch(`/api/files/${{encodeURIComponent(item.id)}}`, {{ method: "DELETE" }});
            state.pendingTrashId = null;
            showAlert(`Deleted "${{item.name}}" from GCS.`, "info");
            await loadLibrary();
          }} catch (err) {{
            showAlert(err.message, "error");
            yesBtn.disabled = false;
          }}
        }});
        const noBtn = document.createElement("button");
        noBtn.type = "button";
        noBtn.className = "btn-sm btn-ghost";
        noBtn.textContent = "Cancel";
        noBtn.addEventListener("click", () => {{
          state.pendingTrashId = null;
          renderLibrary();
        }});
        actions.appendChild(yesBtn);
        actions.appendChild(noBtn);
      }} else {{
        const trashBtn = document.createElement("button");
        trashBtn.type = "button";
        trashBtn.className = "btn-sm btn-danger";
        trashBtn.textContent = "Delete";
        trashBtn.addEventListener("click", () => {{
          state.pendingTrashId = item.id;
          renderLibrary();
        }});
        actions.appendChild(trashBtn);
      }}

      body.appendChild(actions);
      card.appendChild(body);
      grid.appendChild(card);
    }}

    container.appendChild(grid);
  }}

  function setActiveAssetSubfolder(sub) {{
    const norm = normalizeAssetSubfolder(sub);
    state.activeUploadSubfolder = norm;
    const sel = $("refAssetSubfolderSelect");
    if (sel) sel.value = norm;
    document.querySelectorAll("#assetSubfolderPills .sub-pill").forEach((btn) => {{
      const s = btn.dataset.sub;
      btn.className = `sub-pill ${{s === norm ? `active-${{norm}}` : ""}}`.trim();
    }});
    const pathEl = $("assetSubfolderTargetPath");
    if (pathEl) pathEl.textContent = `${{activeGcsBucketPrefix()}}/refs/assets/${{norm}}/`;
    if (state.activeUploadCategory === "assets") {{
      $("dropzoneTargetLabel").textContent = `assets/${{norm}}`;
      const kindWord = ASSET_SUBFOLDER_TO_KIND[norm] || "asset";
      $("dropzoneTitle").textContent = `Drop ${{kindWord}} reference images here or click to browse`;
    }}
  }}

  function updateUploadProvenanceVisibility() {{
    const box = $("uploadProvenanceBox");
    if (!box) return;
    const cat = state.activeUploadCategory;
    const asIsOn = Boolean($("uploadAsIsToggle") && $("uploadAsIsToggle").checked);
    const show = (cat === "people" && asIsOn) || cat === "assets";
    box.classList.toggle("show", show);
    const row = $("uploadStyleLabelRow");
    const chk = $("uploadAlreadyStylizedCheck");
    if (row && chk) {{
      row.style.display = show && chk.checked ? "flex" : "none";
    }}
  }}

  function setActiveCategory(cat, syncLibrary = true) {{
    state.activeUploadCategory = cat;
    const isPeople = cat === "people";
    const isAssets = cat === "assets";
    const isStyles = cat === "styles";
    const isVideo = cat === "videos";
    const isVoice = cat === "voices";
    $("dropzoneTargetLabel").textContent = isAssets ? `assets/${{state.activeUploadSubfolder}}` : cat;
    document.querySelectorAll("#uploadCategoryGroup .seg-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.dataset.cat === cat);
    }});
    $("peopleOrthoControls").style.display = isPeople ? "flex" : "none";
    const subGroup = $("assetSubfolderGroup");
    if (subGroup) subGroup.classList.toggle("show", isAssets);
    if (isAssets) setActiveAssetSubfolder(state.activeUploadSubfolder);
    updateUploadProvenanceVisibility();
    $("uploadFormatHint").textContent = isVideo
      ? "MP4 · MOV ≤ 250 MiB"
      : (isVoice ? "WAV · MP3 · M4A · FLAC · OGG · 2–15s ≤ 25 MiB" : "PNG · JPEG · WebP ≤ 25 MiB");
    if (isVideo) {{
      $("dropzoneTitle").textContent = "Drop source performance videos (.mp4 / .mov) here or click to browse";
    }} else if (isVoice) {{
      $("dropzoneTitle").textContent = "Drop voice samples (2–15s .wav / .mp3 / .m4a / .flac / .ogg) here or click to browse";
    }} else if (isStyles) {{
      $("dropzoneTitle").textContent = "Drop Style Reference images (refs/styles/) here or click to browse";
    }} else if (isAssets) {{
      const kindWord = ASSET_SUBFOLDER_TO_KIND[state.activeUploadSubfolder] || "asset";
      $("dropzoneTitle").textContent = `Drop ${{kindWord}} reference images here or click to browse`;
    }} else {{
      $("dropzoneTitle").textContent = "Drop images here or click to browse";
    }}
    $("filePickerInput").setAttribute(
      "accept",
      isVideo
        ? ".mp4,.mov,video/mp4,video/quicktime"
        : (isVoice
          ? ".wav,.mp3,.m4a,.flac,.ogg,audio/wav,audio/mpeg,audio/mp4,audio/flac,audio/ogg"
          : ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp")
    );
    if (syncLibrary) {{
      setActiveLibraryTab(cat);
    }}
  }}

  function setActiveLibraryTab(cat) {{
    state.activeLibraryTab = cat;
    document.querySelectorAll("#libraryTabs .tab-btn").forEach((btn) => {{
      const isAct = btn.dataset.tab === cat;
      btn.classList.toggle("active", isAct);
      btn.setAttribute("aria-selected", isAct ? "true" : "false");
    }});
    renderLibrary();
  }}

  function renderOrthoPreviewPanel() {{
    const panel = $("orthoPreviewPanel");
    const ao = state.activeOrtho;
    if (!ao) {{
      panel.classList.remove("open");
      $("orthoConflictBar").style.display = "none";
      return;
    }}
    panel.classList.add("open");
    $("orthoInputThumb").src = ao.queueItem.previewUrl || "";
    $("orthoResultImg").src = `${{ao.preview_url}}?t=${{Date.now()}}`;
    $("orthoPreviewSub").textContent = `Target: people/${{ao.target_filename}} · Pose: ${{ao.pose}} · Inspect before uploading to Drive.`;
    const dg = $("orthoDiagGrid");
    dg.textContent = "";
    const diag = ao.diagnostics || {{}};
    const chips = [
      `Resolution: ${{(ao.resolution || [1024, 1024]).join("x")}} ${{ao.color_mode || "RGB"}}`,
      `Pose: ${{ao.pose}}`,
      `Latency: ${{(ao.latency_ms / 1000).toFixed(2)}}s (${{ao.attempts}} attempt${{ao.attempts === 1 ? "" : "s"}})`,
      `Chroma: ${{diag.fg_chroma_diff ?? "-"}} (${{diag.is_full_color ? "Full Color" : "Low Color"}})`,
      `Sharpness (lap_std): ${{diag.lap_std ?? "-"}}`,
    ];
    for (const txt of chips) {{
      const sp = document.createElement("span");
      sp.className = "diag-chip";
      sp.textContent = txt;
      dg.appendChild(sp);
    }}
    if (ao.conflictMessage) {{
      $("orthoConflictMsg").textContent = ao.conflictMessage;
      $("orthoConflictBar").style.display = "flex";
    }} else {{
      $("orthoConflictBar").style.display = "none";
    }}
  }}

  async function runOrthoPreviewForItem(q, replacePreviewId = null) {{
    q.status = "uploading";
    q.error = null;
    q.conflict = false;
    renderQueue();
    try {{
      const pose = $("orthoPoseSelect").value || "neutral";
      const faceInput = $("orthoFaceInput");
      const faceFile = faceInput && faceInput.files && faceInput.files[0] ? faceInput.files[0] : null;
      const fd = new FormData();
      fd.append("category", "people");
      fd.append("pose", pose);
      if (replacePreviewId) fd.append("replace_preview_id", replacePreviewId);
      fd.append("file", q.file, q.name);
      if (faceFile) fd.append("face_file", faceFile, faceFile.name);

      const res = await apiFetch("/api/ortho/preview", {{
        method: "POST",
        body: fd,
      }});
      q.status = "queued";
      state.activeOrtho = Object.assign({{ queueItem: q, conflictMessage: null }}, res);
      renderOrthoPreviewPanel();
      renderQueue();
      showAlert(`Frontal orthographic portrait ready (${{res.resolution.join("x")}}, ${{res.pose}}). Review and click Approve & Upload to Drive.`, "info");
    }} catch (err) {{
      q.status = "failed";
      q.error = err.message;
      showAlert(err.message, "error");
      if (err.code === "GEMINI_KEY_MISSING" || err.status === 401 || err.status === 402 || err.status === 403) {{
        $("geminiKeyDrawer").classList.add("open");
      }}
      renderQueue();
    }}
  }}

  async function approveActiveOrtho(overridePolicy = null) {{
    const ao = state.activeOrtho;
    if (!ao) return;
    const policy = overridePolicy || $("conflictPolicySelect").value;
    $("orthoApproveBtn").disabled = true;
    try {{
      const res = await apiFetch("/api/ortho/approve", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ preview_id: ao.preview_id, conflict_policy: policy }}),
      }});
      ao.queueItem.status = "uploaded";
      if (res.file && res.file.name) ao.queueItem.name = res.file.name;
      state.activeOrtho = null;
      renderOrthoPreviewPanel();
      renderQueue();
      showAlert(`Approved & uploaded frontal orthographic PNG to Drive people/${{res.name || ao.target_filename}}.`, "success");
      await loadLibrary();
    }} catch (err) {{
      if (err.code === "DUPLICATE_CONFLICT" || err.status === 409) {{
        ao.conflictMessage = err.message;
        renderOrthoPreviewPanel();
      }} else {{
        showAlert(err.message, "error");
      }}
    }} finally {{
      $("orthoApproveBtn").disabled = false;
    }}
  }}

  async function cancelActiveOrtho() {{
    const ao = state.activeOrtho;
    if (!ao) return;
    try {{
      await apiFetch("/api/ortho/cancel", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ preview_id: ao.preview_id }}),
      }});
    }} catch (_err) {{}}
    state.activeOrtho = null;
    renderOrthoPreviewPanel();
    showAlert("Cancelled orthographic preview — zero files written to GCS.", "info");
  }}

  function addFilesToQueue(fileList) {{
    const files = Array.from(fileList || []);
    for (const file of files) {{
      const cat = state.activeUploadCategory;
      const isVid = cat === "videos";
      const isVoice = cat === "voices";
      const item = {{
        id: state.nextQueueId++,
        file,
        name: file.name,
        size: file.size,
        category: cat,
        subfolder: cat === "assets" ? state.activeUploadSubfolder : null,
        status: "queued",
        error: null,
        conflict: false,
        width: null,
        height: null,
        durationSec: null,
        advisories: [],
        previewUrl: null,
      }};

      const lower = file.name.toLowerCase();
      if (file.size === 0) {{
        item.status = "failed";
        item.error = "File is empty (0 bytes).";
      }} else if (isVid) {{
        if (file.size > MAX_VIDEO_BYTES) {{
          item.status = "failed";
          item.error = `Video exceeds 250 MiB limit (${{fmtBytes(file.size)}}).`;
        }} else if (!lower.endsWith(".mp4") && !lower.endsWith(".mov")) {{
          item.status = "failed";
          item.error = "Source videos must be .mp4 or .mov.";
        }}
      }} else if (isVoice) {{
        if (file.size > MAX_VOICE_BYTES) {{
          item.status = "failed";
          item.error = `Voice sample exceeds 25 MiB limit (${{fmtBytes(file.size)}}).`;
        }} else if (!VOICE_EXTS.some((ext) => lower.endsWith(ext))) {{
          item.status = "failed";
          item.error = "Voice samples must be .wav, .mp3, .m4a, .flac, or .ogg.";
        }} else {{
          const audioUrl = URL.createObjectURL(file);
          const audioProbe = new Audio();
          audioProbe.preload = "metadata";
          audioProbe.onloadedmetadata = () => {{
            const dur = Number(audioProbe.duration);
            URL.revokeObjectURL(audioUrl);
            if (Number.isFinite(dur) && dur > 0) {{
              item.durationSec = dur;
              if (dur < 1.75 || dur > 15.25) {{
                item.status = "failed";
                item.error = `Voice sample must be 2–15 seconds for MiniMax-H3 (detected ${{dur.toFixed(2)}}s).`;
              }}
            }}
            renderQueue();
          }};
          audioProbe.onerror = () => {{
            URL.revokeObjectURL(audioUrl);
            renderQueue();
          }};
          audioProbe.src = audioUrl;
        }}
      }} else if (file.size > MAX_BYTES) {{
        item.status = "failed";
        item.error = `File exceeds 25 MiB limit (${{fmtBytes(file.size)}}).`;
      }} else if (lower.endsWith(".heic") || lower.endsWith(".heif")) {{
        item.status = "failed";
        item.error = "HEIC/HEIF not supported. Export as PNG, JPEG, or WebP.";
      }} else if (lower.endsWith(".svg") || lower.endsWith(".pdf")) {{
        item.status = "failed";
        item.error = "Unsupported format. Upload PNG, JPEG, or WebP images.";
      }} else {{
        item.previewUrl = URL.createObjectURL(file);
        const probe = new Image();
        probe.onload = () => {{
          item.width = probe.naturalWidth;
          item.height = probe.naturalHeight;
          const shortEdge = Math.min(item.width, item.height);
          if (shortEdge > 0 && shortEdge < 768) {{
            item.advisories = [`Short edge ${{shortEdge}}px < 768px`];
          }}
          renderQueue();
        }};
        probe.onerror = () => {{
          renderQueue();
        }};
        probe.src = item.previewUrl;
      }}

      state.queue.push(item);
    }}
    renderQueue();
  }}

  function updateUploadButtonState() {{
    const authed = isGcsReady();
    const pendingCount = state.queue.filter((q) => q.status === "queued").length;
    $("queueSummary").textContent = `${{state.queue.length}} file${{state.queue.length === 1 ? "" : "s"}} (${{pendingCount}} ready)`;
    const btn = $("uploadAllBtn");
    btn.disabled = !authed || state.uploading || pendingCount === 0;
    btn.textContent = state.uploading ? "Uploading..." : (pendingCount > 0 ? `Upload All (${{pendingCount}})` : "Upload All");
  }}

  function renderQueue() {{
    const list = $("queueList");
    list.textContent = "";
    for (const q of state.queue) {{
      const row = document.createElement("div");
      row.className = "q-item";

      if (q.previewUrl && q.category !== "voices" && q.category !== "videos") {{
        const img = document.createElement("img");
        img.className = "q-thumb";
        img.src = q.previewUrl;
        img.alt = q.name;
        row.appendChild(img);
      }} else {{
        const ph = document.createElement("div");
        ph.className = "q-thumb";
        ph.textContent = q.category === "voices" ? "AUD" : (q.category === "videos" ? "VID" : "IMG");
        row.appendChild(ph);
      }}

      const meta = document.createElement("div");
      meta.className = "q-meta";

      const top = document.createElement("div");
      top.className = "q-top";
      const nameEl = document.createElement("div");
      nameEl.className = "q-name";
      nameEl.title = q.name;
      nameEl.textContent = q.name;
      const badge = document.createElement("span");
      badge.className = `badge badge-${{q.status === "conflict" ? "failed" : q.status}}`;
      badge.textContent = q.status;
      top.appendChild(nameEl);
      top.appendChild(badge);
      meta.appendChild(top);

      const dim = q.width && q.height ? `${{q.width}}x${{q.height}} · ` : "";
      const dur = Number.isFinite(Number(q.durationSec)) && q.durationSec > 0 ? `${{Number(q.durationSec).toFixed(1)}}s · ` : "";
      const sub = document.createElement("div");
      sub.className = "q-sub";
      sub.textContent = `${{dim}}${{dur}}${{fmtBytes(q.size)}}`;
      meta.appendChild(sub);

      if (q.advisories && q.advisories.length) {{
        for (const adv of q.advisories) {{
          const wb = document.createElement("span");
          wb.className = "badge badge-warn";
          wb.textContent = adv;
          meta.appendChild(wb);
        }}
      }}

      if (q.error) {{
        const errEl = document.createElement("div");
        errEl.className = "q-err";
        errEl.textContent = q.error;
        meta.appendChild(errEl);
      }}

      const controls = document.createElement("div");
      controls.className = "q-controls";

      const catSel = document.createElement("select");
      catSel.disabled = q.status === "uploading" || q.status === "uploaded";
      for (const cat of CATEGORIES) {{
        const opt = document.createElement("option");
        opt.value = cat;
        opt.textContent = cat;
        if (cat === q.category) opt.selected = true;
        catSel.appendChild(opt);
      }}
      catSel.addEventListener("change", () => {{
        q.category = catSel.value;
        q.subfolder = q.category === "assets" ? (q.subfolder || state.activeUploadSubfolder || "props") : null;
        renderQueue();
      }});
      controls.appendChild(catSel);

      if (q.category === "assets") {{
        const subSel = document.createElement("select");
        subSel.disabled = q.status === "uploading" || q.status === "uploaded";
        subSel.setAttribute("aria-label", `Subfolder for ${{q.name}}`);
        for (const sub of ASSET_SUBFOLDERS) {{
          const opt = document.createElement("option");
          opt.value = sub;
          opt.textContent = `${{sub}}/`;
          if (sub === normalizeAssetSubfolder(q.subfolder || state.activeUploadSubfolder)) opt.selected = true;
          subSel.appendChild(opt);
        }}
        subSel.addEventListener("change", () => {{ q.subfolder = subSel.value; }});
        controls.appendChild(subSel);
      }}

      if (q.conflict) {{
        const repBtn = document.createElement("button");
        repBtn.type = "button";
        repBtn.className = "btn-sm btn-primary";
        repBtn.textContent = "Replace Existing";
        repBtn.addEventListener("click", () => uploadSingleItem(q, "replace"));
        const keepBtn = document.createElement("button");
        keepBtn.type = "button";
        keepBtn.className = "btn-sm";
        keepBtn.textContent = "Keep Both";
        keepBtn.addEventListener("click", () => uploadSingleItem(q, "unique_suffix"));
        controls.appendChild(repBtn);
        controls.appendChild(keepBtn);
      }} else if (q.status === "failed") {{
        const retryBtn = document.createElement("button");
        retryBtn.type = "button";
        retryBtn.className = "btn-sm";
        retryBtn.textContent = "Retry";
        retryBtn.addEventListener("click", () => uploadSingleItem(q));
        controls.appendChild(retryBtn);
      }}

      if (q.status !== "uploading") {{
        const remBtn = document.createElement("button");
        remBtn.type = "button";
        remBtn.className = "btn-sm btn-ghost";
        remBtn.textContent = "Remove";
        remBtn.addEventListener("click", () => {{
          if (q.previewUrl) URL.revokeObjectURL(q.previewUrl);
          state.queue = state.queue.filter((x) => x.id !== q.id);
          renderQueue();
        }});
        controls.appendChild(remBtn);
      }}

      meta.appendChild(controls);
      row.appendChild(meta);
      list.appendChild(row);
    }}
    updateUploadButtonState();
  }}

  async function uploadSingleItem(q, overridePolicy = null) {{
    const uploadAsIs = Boolean($("uploadAsIsToggle") && $("uploadAsIsToggle").checked);
    if (q.category === "people" && !uploadAsIs) {{
      await runOrthoPreviewForItem(q);
      return;
    }}
    const policy = overridePolicy || $("conflictPolicySelect").value;
    q.status = "uploading";
    q.error = null;
    q.conflict = false;
    renderQueue();
    try {{
      const reqHeaders = {{
        "Content-Type": "application/octet-stream",
        "X-Platodoom-Category": q.category,
        "X-Platodoom-Filename": encodeURIComponent(q.name),
        "X-Platodoom-Conflict-Policy": policy,
      }};
      if (q.category === "people") {{
        reqHeaders["X-Platodoom-Upload-As-Is"] = uploadAsIs ? "true" : "false";
      }}
      if (q.category === "assets") {{
        reqHeaders["X-Platodoom-Subfolder"] = normalizeAssetSubfolder(q.subfolder || state.activeUploadSubfolder);
      }}
      if ((q.category === "people" && uploadAsIs) || q.category === "assets") {{
        const alreadyStylized = Boolean($("uploadAlreadyStylizedCheck") && $("uploadAlreadyStylizedCheck").checked);
        const styleLbl = ($("uploadStyleLabelInput") ? $("uploadStyleLabelInput").value : "").trim();
        reqHeaders["X-Platodoom-Provenance"] = alreadyStylized ? "stylized" : "raw_photo";
        reqHeaders["X-Platodoom-Already-Stylized"] = alreadyStylized ? "true" : "false";
        if (alreadyStylized && styleLbl) {{
          reqHeaders["X-Platodoom-Style-Label"] = encodeURIComponent(styleLbl);
        }}
      }}
      const payload = await apiFetch("/api/files/upload", {{
        method: "POST",
        headers: reqHeaders,
        body: q.file,
      }});
      q.status = "uploaded";
      if (payload.file && payload.file.name) {{
        q.name = payload.file.name;
      }}
      if (payload.file && payload.file.advisories) {{
        q.advisories = payload.file.advisories;
      }}
      renderQueue();
      await loadLibrary();
    }} catch (err) {{
      if (err.code === "DUPLICATE_CONFLICT" || err.status === 409) {{
        q.status = "conflict";
        q.conflict = true;
        q.error = err.message;
      }} else {{
        q.status = "failed";
        q.error = err.message;
      }}
      if (err.status === 401) {{
        showAlert(err.message, "warn");
        await loadStatus();
      }}
      renderQueue();
    }}
  }}

  async function uploadAllQueued() {{
    const pending = state.queue.filter((q) => q.status === "queued");
    if (!pending.length || state.uploading) return;
    state.uploading = true;
    updateUploadButtonState();
    let idx = 0;
    async function worker() {{
      while (idx < pending.length) {{
        const current = pending[idx++];
        await uploadSingleItem(current);
      }}
    }}
    const workers = [];
    for (let i = 0; i < Math.min(MAX_CONCURRENCY, pending.length); i++) {{
      workers.push(worker());
    }}
    await Promise.all(workers);
    state.uploading = false;
    updateUploadButtonState();
  }}

  async function beginGoogleSignIn(selectAccount = false) {{
    clearAlert();
    try {{
      const activeWs = (typeof state !== "undefined" && state.workspace) || "channels";
      const activeCh = (typeof kcState !== "undefined" && kcState.channelId) || "";
      const res = await apiFetch("/api/auth/start", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          select_account: Boolean(selectAccount),
          return_ws: activeWs,
          return_channel: activeCh,
        }}),
      }});
      if (res && res.auth_url) {{
        window.location.assign(res.auth_url);
      }}
    }} catch (err) {{
      showAlert(err.message, "error");
      if (err.code === "OAUTH_CLIENT_MISSING") {{
        $("oauthSetupDrawer").classList.add("open");
      }}
    }}
  }}

  // Event Bindings
  $("alertDismissBtn").addEventListener("click", clearAlert);
  $("geminiKeyDrawerBtn").addEventListener("click", () => $("geminiKeyDrawer").classList.toggle("open"));
  $("closeGeminiDrawerBtn").addEventListener("click", () => $("geminiKeyDrawer").classList.remove("open"));
  $("saveGeminiKeyBtn").addEventListener("click", async () => {{
    const key = $("geminiKeyInput").value.trim();
    if (!key) {{
      showAlert("Enter a valid GEMINI_API_KEY before saving.", "warn");
      return;
    }}
    try {{
      await apiFetch("/api/config/gemini-key", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ gemini_api_key: key }}),
      }});
      $("geminiKeyInput").value = "";
      $("geminiKeyDrawer").classList.remove("open");
      showAlert("Gemini API key saved (0600) for local orthographic people synthesis.", "success");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});
  $("clearGeminiKeyBtn").addEventListener("click", async () => {{
    try {{
      await apiFetch("/api/config/gemini-key", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ gemini_api_key: "" }}),
      }});
      $("geminiKeyInput").value = "";
      showAlert("Cleared saved Gemini API key from local config.", "info");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});
  if ($("hfKeyDrawerBtn")) {{
    $("hfKeyDrawerBtn").addEventListener("click", () => $("hfKeyDrawer").classList.toggle("open"));
  }}
  if ($("closeHfDrawerBtn")) {{
    $("closeHfDrawerBtn").addEventListener("click", () => $("hfKeyDrawer").classList.remove("open"));
  }}
  if ($("saveHfKeyBtn")) {{
    $("saveHfKeyBtn").addEventListener("click", async () => {{
      const tok = $("hfKeyInput").value.trim();
      if (!tok) {{
        showAlert("Enter a valid Hugging Face read token (hf_...) before saving.", "warn");
        return;
      }}
      const btn = $("saveHfKeyBtn");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try {{
        const res = await apiFetch("/api/config/hf-token", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ hf_token: tok }}),
        }});
        $("hfKeyInput").value = "";
        $("hfKeyDrawer").classList.remove("open");
        showAlert("Hugging Face token saved locally (0600) in ~/.platodoom/config.json. Set HF_TOKEN in Colab Secrets for headless runs.", "success");
        await loadStatus();
      }} catch (err) {{
        showAlert(err.message, "error");
      }} finally {{
        btn.disabled = false;
        btn.textContent = "Save HF Key";
      }}
    }});
  }}
  if ($("clearHfKeyBtn")) {{
    $("clearHfKeyBtn").addEventListener("click", async () => {{
      try {{
        const res = await apiFetch("/api/config/hf-token", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ hf_token: "" }}),
        }});
        $("hfKeyInput").value = "";
        if (res && (res.gcs_sync_error || res.drive_sync_error)) {{
          showAlert(`Cleared local Hugging Face token, but GCS removal failed: ${{res.gcs_sync_error || res.drive_sync_error}}`, "warn");
        }} else {{
          showAlert("Cleared saved Hugging Face token locally and from GCS .secrets/.", "info");
        }}
        await loadStatus();
      }} catch (err) {{
        showAlert(err.message, "error");
      }}
    }});
  }}
  $("uploadAsIsToggle").addEventListener("change", () => {{
    $("orthoOptionsBox").style.opacity = $("uploadAsIsToggle").checked ? "0.45" : "1";
    updateUploadProvenanceVisibility();
  }});
  if ($("uploadAlreadyStylizedCheck")) {{
    $("uploadAlreadyStylizedCheck").addEventListener("change", () => updateUploadProvenanceVisibility());
  }}
  $("orthoApproveBtn").addEventListener("click", () => approveActiveOrtho());
  $("orthoReplaceBtn").addEventListener("click", () => approveActiveOrtho("replace"));
  $("orthoKeepBothBtn").addEventListener("click", () => approveActiveOrtho("unique_suffix"));
  $("orthoRetryBtn").addEventListener("click", () => {{
    if (state.activeOrtho) {{
      runOrthoPreviewForItem(state.activeOrtho.queueItem, state.activeOrtho.preview_id);
    }}
  }});
  $("orthoCancelBtn").addEventListener("click", cancelActiveOrtho);
  if ($("setupClientBtn")) $("setupClientBtn").addEventListener("click", () => $("oauthSetupDrawer").classList.toggle("open"));
  if ($("closeDrawerBtn")) $("closeDrawerBtn").addEventListener("click", () => $("oauthSetupDrawer").classList.remove("open"));
  if ($("gcsCredsFileInput")) {{
    $("gcsCredsFileInput").addEventListener("change", async (ev) => {{
      const f = ev.target.files && ev.target.files[0];
      if (!f) return;
      if ($("gcsCredsJsonInput")) $("gcsCredsJsonInput").value = await f.text();
    }});
  }}

  function buildGcsConfigPayload() {{
    const payload = {{
      gcs_bucket: ($("gcsBucketInput") ? $("gcsBucketInput").value.trim() : ""),
      gcs_project_id: ($("gcsProjectInput") ? $("gcsProjectInput").value.trim() : "") || "986841091516",
    }};
    const rawJson = $("gcsCredsJsonInput") ? $("gcsCredsJsonInput").value.trim() : "";
    const rawPath = $("gcsCredsPathInput") ? $("gcsCredsPathInput").value.trim() : "";
    if (rawJson) {{
      payload.gcs_credentials_json = rawJson;
    }} else if ($("gcsCredsPathInput")) {{
      payload.gcs_credentials_path = rawPath;
    }}
    return payload;
  }}

  if ($("saveGcsConfigBtn")) {{
    $("saveGcsConfigBtn").addEventListener("click", async () => {{
      const payload = buildGcsConfigPayload();
      if (!payload.gcs_bucket) {{
        showAlert("Enter a GCS bucket name (e.g. platodoom-films-prod) before saving.", "warn");
        return;
      }}
      const btn = $("saveGcsConfigBtn");
      btn.disabled = true;
      btn.textContent = "Saving...";
      try {{
        const res = await apiFetch("/api/config/gcs", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify(payload),
        }});
        if ($("gcsCredsJsonInput")) $("gcsCredsJsonInput").value = "";
        if (res && res.gcs_ready) {{
          $("oauthSetupDrawer").classList.remove("open");
          showAlert(`Connected to gs://${{payload.gcs_bucket}} (Project ${{payload.gcs_project_id}}).`, "success");
        }} else {{
          showAlert((res && res.gcs_status && res.gcs_status.message) || "GCS config saved. Run Initialize & Verify Bucket or configure ADC.", "warn");
        }}
        await loadStatus();
      }} catch (err) {{
        showAlert(err.message, "error");
      }} finally {{
        btn.disabled = false;
        btn.textContent = "Save GCS Config";
      }}
    }});
  }}

  if ($("initGcsBucketBtn")) {{
    $("initGcsBucketBtn").addEventListener("click", async () => {{
      const payload = buildGcsConfigPayload();
      if (!payload.gcs_bucket) {{
        showAlert("Enter a GCS bucket name before initializing.", "warn");
        return;
      }}
      const btn = $("initGcsBucketBtn");
      btn.disabled = true;
      btn.textContent = "Initializing...";
      try {{
        const res = await apiFetch("/api/gcs/init", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify(payload),
        }});
        if ($("gcsCredsJsonInput")) $("gcsCredsJsonInput").value = "";
        $("oauthSetupDrawer").classList.remove("open");
        showAlert(`Initialized GCS backbone gs://${{res.bucket || payload.gcs_bucket}} (CORS + catalog ready).`, "success");
        await loadStatus();
      }} catch (err) {{
        showAlert(err.message, "error");
      }} finally {{
        btn.disabled = false;
        btn.textContent = "Initialize & Verify Bucket";
      }}
    }});
  }}

  document.querySelectorAll("#uploadCategoryGroup .seg-btn").forEach((btn) => {{
    btn.addEventListener("click", () => setActiveCategory(btn.dataset.cat, true));
  }});

  if ($("refAssetSubfolderSelect")) {{
    $("refAssetSubfolderSelect").addEventListener("change", () => {{
      setActiveAssetSubfolder($("refAssetSubfolderSelect").value);
    }});
  }}
  document.querySelectorAll("#assetSubfolderPills .sub-pill").forEach((btn) => {{
    btn.addEventListener("click", () => setActiveAssetSubfolder(btn.dataset.sub));
  }});
  document.querySelectorAll("#assetSubfolderFilterBar button[data-subfilter]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      state.activeLibraryAssetSubfolder = btn.dataset.subfilter || "all";
      renderLibrary();
    }});
  }});

  document.querySelectorAll("#libraryTabs .tab-btn").forEach((btn) => {{
    btn.addEventListener("click", () => setActiveLibraryTab(btn.dataset.tab));
  }});

  const dropzone = $("dropzone");
  const picker = $("filePickerInput");
  dropzone.addEventListener("click", () => picker.click());
  dropzone.addEventListener("keydown", (ev) => {{
    if (ev.key === "Enter" || ev.key === " ") {{ ev.preventDefault(); picker.click(); }}
  }});
  picker.addEventListener("change", (ev) => {{
    addFilesToQueue(ev.target.files);
    picker.value = "";
  }});
  dropzone.addEventListener("dragover", (ev) => {{
    ev.preventDefault();
    dropzone.classList.add("dragover");
  }});
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (ev) => {{
    ev.preventDefault();
    dropzone.classList.remove("dragover");
    addFilesToQueue(ev.dataTransfer.files);
  }});

  $("uploadAllBtn").addEventListener("click", uploadAllQueued);
  $("clearDoneBtn").addEventListener("click", () => {{
    state.queue = state.queue.filter((q) => {{
      if (q.status === "uploaded") {{
        if (q.previewUrl) URL.revokeObjectURL(q.previewUrl);
        return false;
      }}
      return true;
    }});
    renderQueue();
  }});
  $("refreshLibraryBtn").addEventListener("click", () => loadLibrary());
  $("stopServerBtn").addEventListener("click", async () => {{
    try {{
      await apiFetch("/api/server/stop", {{ method: "POST" }});
      showAlert("Local /films server stopped cleanly. You may close this browser tab.", "info");
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  // -------------------------------------------------------------------------
  // Multi-Channel Ref2VA Episode Studio Controller (Spec 886)
  // -------------------------------------------------------------------------
  const CHANNEL_SLUG_RE = /^[a-z0-9][a-z0-9_-]{{1,39}}$/;
  const DIALOGUE_TAG_RE = /<\\s*\\/?\\s*d\\b[^>]*>/i;
  const REALISM_TOKEN_RE = /\\br34l1sm\\b/i;
  const REF2VA_HEADERS = [
    "subject_definitions:",
    "summary:",
    "retention_analysis:",
    "detailed_description:",
    "overall_soundscape:",
    "non_diegetic_music:",
  ];

  const NEW_CHANNEL_PRESETS = {{
    slapstick: {{
      vibe: "Candid 2000s / late-night found-footage physical comedy (handheld camcorder, bystander smartphone, fixed corner security CCTV, or action-cam feel) set in gritty everyday modern environments. Performers stay deadpan while executing absurd physical escalations. Treat <Picture 1..K> as exact visual ground truth with zero armor overrides, stable framing on the primary payoff, and zero camera-drop endings.",
      dialogue: "non_verbal_only",
      music: "external_bed_only",
      episodeMode: "multi_scenario_montage",
    }},
    noir: {{
      vibe: "Rain-slicked late-night 1990s 35mm neo-noir thriller dialogues in neon-lit diners and sodium-vapor alleyways. Measured slow push-ins and over-the-shoulder two-shots with deep shadows, wet practical reflections, natural conversational delivery, and moody jazz-noir score.",
      dialogue: "dialogue_allowed",
      music: "native_music_allowed",
      episodeMode: "continuous_narrative",
    }},
    product: {{
      vibe: "Crisp macro and medium tabletop commercial photography in clean modern studio lighting with tactile material fidelity, controlled camera slides, exact physical object geometry from <Picture 1..K>, and clean modern ambient sound design.",
      dialogue: "non_verbal_only",
      music: "native_music_allowed",
      episodeMode: "multi_scenario_montage",
    }},
  }};

  const KC_PROFILES = {{
    realism_30step: {{
      name: "30-Step Realism LoRA",
      shortLabel: "30-Step Realism",
      lora: "Realism LoRA @ 0.75",
      loraOn: true,
      isBaseZeroLora: false,
      steps: 30,
      workflowMode: "final_30step_realism",
      badgeCls: "profile-hero",
      notebookName: "MiniMax_H3_Episode_Engine.ipynb",
      summary: "realism_30step (Realism LoRA @ 0.75 · MiniMax_H3_Episode_Engine.ipynb)",
    }},
    base_30step: {{
      name: "30-Step Base Model (Zero LoRA)",
      shortLabel: "30-Step Base",
      lora: "Realism OFF (Base Zero-LoRA)",
      loraOn: false,
      isBaseZeroLora: true,
      steps: 30,
      workflowMode: "final_base_zero_lora",
      badgeCls: "profile-base",
      notebookName: "MiniMax_H3_Episode_Engine.ipynb",
      summary: "base_30step (30-Step Base Model · Zero Realism LoRA · MiniMax_H3_Episode_Engine.ipynb)",
    }},
    base_20step: {{
      name: "20-Step Base Model (Zero LoRA)",
      shortLabel: "20-Step Base",
      lora: "Realism OFF (Base Zero-LoRA)",
      loraOn: false,
      isBaseZeroLora: true,
      steps: 20,
      workflowMode: "final_base_zero_lora",
      badgeCls: "profile-base",
      notebookName: "MiniMax_H3_Episode_Engine.ipynb",
      summary: "base_20step (20-Step Base Model · Zero Realism LoRA · MiniMax_H3_Episode_Engine.ipynb)",
    }},
    turbo_8step: {{
      name: "8-Step Turbo LoRA",
      shortLabel: "8-Step Turbo",
      lora: "Realism OFF (Turbo v1.1)",
      loraOn: false,
      isBaseZeroLora: false,
      steps: 8,
      workflowMode: "draft_turbo_8step",
      badgeCls: "profile-turbo",
      notebookName: "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
      summary: "turbo_8step (8-Step Turbo v1.1 · MiniMax_H3_Prompt_Lab_Turbo8.ipynb)",
    }},
  }};

  const KC_PROFILE_ALIASES = {{
    final_20step_realism: "realism_30step",
    pika_flex_6step_realism: "realism_30step",
    turbo_4step: "turbo_8step",
    draft_turbo_4step: "turbo_8step",
    draft_turbo_8step: "turbo_8step",
    base_stylized: "base_30step",
    stylized_base: "base_30step",
    base_zero_lora: "base_30step",
    final_base_zero_lora: "base_30step",
    base_20: "base_20step",
    base_30: "base_30step",
  }};

  const KC_VISUAL_STYLE_PRESETS = {{
    photorealistic: {{
      id: "photorealistic",
      label: "Photorealistic (Default)",
      is_stylized: false,
      prompt: "",
      short_tags: ["photorealistic", "live-action", "live action", "realism", "default"],
    }},
    low_poly_ps2: {{
      id: "low_poly_ps2",
      label: "Low-Poly PS2 3D CG",
      is_stylized: true,
      prompt: "Early-2000s PlayStation 2 low-poly 3D CG video game cutscene with visibly faceted low-polygon character and prop meshes, crisp flat and Gouraud vertex shading, low-resolution pixelated bitmap textures, bold arcade color contrast, and snappy game-engine animation cadence.",
      short_tags: ["low poly", "low-poly", "lowpoly", "ps2", "ps1", "retro 3d", "early 2000s 3d", "playstation 2", "playstation"],
    }},
    claymation: {{
      id: "claymation",
      label: "Claymation Stop-Motion",
      is_stylized: true,
      prompt: "Handcrafted stop-motion claymation animation built from matte plasticine modeling clay with tactile thumbprint textures, miniature physical diorama sets, soft tabletop studio lighting, and stepped 12fps stop-motion frame cadence.",
      short_tags: ["claymation", "stop-motion", "stop motion", "plasticine", "clay"],
    }},
  }};

  function normalizeBaseStepsJS(raw) {{
    return Number(raw) === 20 ? 20 : 30;
  }}

  function cleanStyleWsJS(raw) {{
    return String(raw || "").trim().replace(/\\s+/g, " ");
  }}

  function computeStyleSignatureJS(preset, isStylized, prompt) {{
    if (preset === "style_ref" && isStylized) return "style_ref|1|style_ref";
    const p = isStylized ? cleanStyleWsJS(prompt).toLowerCase() : "";
    return `${{preset}}|${{isStylized ? 1 : 0}}|${{p}}`;
  }}

  function hasActiveStyleReferenceJS() {{
    if (Array.isArray(kcState.selectedStyleIds) && kcState.selectedStyleIds.length > 0) return true;
    if (kcState.customClip && Array.isArray(kcState.customClip.visualRefs)) {{
      if (kcState.customClip.visualRefs.some((r) => r && String(r.kind || "").toLowerCase() === "style")) return true;
    }}
    if (kcState.draft && Array.isArray(kcState.draft.clips)) {{
      for (const c of kcState.draft.clips) {{
        if (c && Array.isArray(c.references) && c.references.some((r) => r && String(r.kind || "").toLowerCase() === "style")) {{
          return true;
        }}
      }}
    }}
    return false;
  }}

  function getEpisodeVisualStyleInputJS() {{
    const preset = String(kcState.visualStylePreset || "photorealistic").trim().toLowerCase();
    const prompt = cleanStyleWsJS(kcState.visualStylePrompt || "");
    if (preset === "photorealistic" && !prompt) {{
      return {{ preset: "photorealistic", explicit_photorealistic: true }};
    }}
    if (preset === "low_poly_ps2" || preset === "claymation") {{
      const pdef = KC_VISUAL_STYLE_PRESETS[preset];
      return {{ preset, prompt: prompt || pdef.prompt }};
    }}
    if (prompt) {{
      return {{ preset: "custom", prompt }};
    }}
    return {{ preset: "photorealistic", explicit_photorealistic: true }};
  }}

  function getActiveEpisodeVisualStyleJS() {{
    const preset = String(kcState.visualStylePreset || "photorealistic").trim().toLowerCase();
    const prompt = cleanStyleWsJS(kcState.visualStylePrompt || "");
    if (preset === "low_poly_ps2" || preset === "claymation") {{
      const pdef = KC_VISUAL_STYLE_PRESETS[preset];
      const effPrompt = prompt || pdef.prompt;
      return {{
        preset,
        label: pdef.label,
        prompt: effPrompt,
        is_stylized: true,
        triggered_by_style_ref: false,
        signature: computeStyleSignatureJS(preset, true, effPrompt),
      }};
    }}
    if (prompt) {{
      const shortLbl = prompt.length <= 44 ? prompt : `${{prompt.slice(0, 41).replace(/[ ,;:-]+$/, "")}}...`;
      return {{
        preset: "custom",
        label: shortLbl,
        prompt,
        is_stylized: true,
        triggered_by_style_ref: false,
        signature: computeStyleSignatureJS("custom", true, prompt),
      }};
    }}
    if (hasActiveStyleReferenceJS()) {{
      const refPrompt = "Visual rendering treatment, color palette, shading, and texture style transferred directly from the attached Style Reference image.";
      return {{
        preset: "style_ref",
        label: "Style Reference Transfer",
        prompt: refPrompt,
        is_stylized: true,
        triggered_by_style_ref: true,
        signature: computeStyleSignatureJS("style_ref", true, refPrompt),
      }};
    }}
    return {{
      preset: "photorealistic",
      label: "Photorealistic (Default)",
      prompt: "",
      is_stylized: false,
      triggered_by_style_ref: false,
      signature: computeStyleSignatureJS("photorealistic", false, ""),
    }};
  }}

  function styleLabelMatchesVisualStyleJS(styleLabel, vs) {{
    const lbl = cleanStyleWsJS(styleLabel).toLowerCase();
    if (!lbl || !vs || !vs.is_stylized) return false;
    const preset = String(vs.preset || "").toLowerCase();
    const targetHay = `${{vs.label || ""}} ${{vs.prompt || ""}} ${{preset}}`.toLowerCase();
    if (lbl === preset || targetHay.includes(lbl)) return true;
    const pdef = KC_VISUAL_STYLE_PRESETS[preset];
    if (pdef && Array.isArray(pdef.short_tags)) {{
      if (pdef.short_tags.some((t) => lbl.includes(t) || t.includes(lbl))) return true;
    }}
    const stop = new Set(["the", "a", "an", "in", "of", "and", "or", "with", "style", "visual", "look", "mode"]);
    const lblToks = (lbl.match(/[a-z0-9]+/g) || []).filter((t) => t.length >= 2 && !stop.has(t));
    const targetToks = new Set((targetHay.match(/[a-z0-9]+/g) || []).filter((t) => t.length >= 2 && !stop.has(t)));
    if (!lblToks.length) return false;
    const overlap = lblToks.filter((t) => targetToks.has(t)).length;
    if (lblToks.length === 1) return overlap === 1;
    return overlap >= 2 || (overlap / lblToks.length) >= 0.5;
  }}

  function resolveEffectiveClipProvenanceJS(ref, vs) {{
    const r = ref || {{}};
    const styleLabel = cleanStyleWsJS(r.style_label || "");
    const rawProv = String(r.provenance || (r.already_stylized ? "stylized" : "raw_photo")).toLowerCase() === "stylized" ? "stylized" : "raw_photo";
    const overrideRaw = r.provenance_override || (kcState.castProvenanceOverrides && r.id ? kcState.castProvenanceOverrides[r.id] : null);
    const override = overrideRaw ? String(overrideRaw).toLowerCase() : null;
    if (!vs || !vs.is_stylized) {{
      return {{ effective_provenance: rawProv, keep_as_is: false, auto_matched: false, style_label: styleLabel, mismatched: false }};
    }}
    if (override === "stylized" || override === "keep_as_is") {{
      return {{ effective_provenance: "stylized", keep_as_is: true, auto_matched: false, style_label: styleLabel, mismatched: false }};
    }}
    if (override === "raw_photo" || override === "restyle") {{
      return {{ effective_provenance: "raw_photo", keep_as_is: false, auto_matched: false, style_label: styleLabel, mismatched: false }};
    }}
    if (rawProv === "stylized" && styleLabel && styleLabelMatchesVisualStyleJS(styleLabel, vs)) {{
      return {{ effective_provenance: "stylized", keep_as_is: true, auto_matched: true, style_label: styleLabel, mismatched: false }};
    }}
    return {{
      effective_provenance: "raw_photo",
      keep_as_is: false,
      auto_matched: false,
      style_label: styleLabel,
      mismatched: rawProv === "stylized",
    }};
  }}

  function normalizeKcProfileId(rawId) {{
    const key = String(rawId || "").trim().toLowerCase();
    if (KC_PROFILES[key]) return key;
    if (KC_PROFILE_ALIASES[key]) return KC_PROFILE_ALIASES[key];
    return "realism_30step";
  }}

  const KC_FRAME_LADDER = [
    {{ frames: 56, sec: 2.33, label: "56f (2.33s)", ext: false }},
    {{ frames: 73, sec: 3.04, label: "73f (3.04s)", ext: false }},
    {{ frames: 90, sec: 3.75, label: "90f (3.75s)", ext: true }},
    {{ frames: 107, sec: 4.46, label: "107f (4.46s)", ext: true }},
    {{ frames: 124, sec: 5.00, label: "124f (5.00s)", ext: true }},
  ];

  function kcDurationForFrames(frames) {{
    const f = Number(frames || 124);
    if (f === 124) return 5.0;
    return Number((f / 24.0).toFixed(2));
  }}

  const VOICE_LANGUAGES = [
    "English",
    "Spanish",
    "French",
    "German",
    "Japanese",
    "Mandarin",
    "Korean",
    "Italian",
    "Portuguese",
  ];

  const SWAP_PROFILES = {{
    swap_turbo_8step: {{
      name: "8-Step Swap Turbo · Relay+SAM",
      shortLabel: "8-Step Swap Turbo",
      lora: "Swap V1.5 + FL2V Turbo",
      loraOn: true,
      badgeCls: "profile-turbo",
      notebookName: "MiniMax_H3_Character_Swap.ipynb",
      summary: "swap_turbo_8step (Swap V1.5 @ 1.0 + FL2V Turbo8 @ 1.0 · Relay 2.0 + SAM 3.1)",
    }},
    swap_hero_30step: {{
      name: "30-Step Swap Hero · Relay+SAM",
      shortLabel: "30-Step Swap Hero",
      lora: "Swap V1.5 Only (Zero Turbo)",
      loraOn: true,
      badgeCls: "profile-hero",
      notebookName: "MiniMax_H3_Character_Swap.ipynb",
      summary: "swap_hero_30step (Swap V1.5 @ 1.0 ONLY · 30 steps · Relay 2.0 + SAM 3.1)",
    }},
  }};

  const DEFAULT_SWAP_INSTRUCTION = "Replace the selected person in <Video 1> with the character in <Picture 1>. Keep the reference character's face, hair and clothing. Follow the source performance's pose, gaze, expression and movement. Preserve the scene and the other people.";

  function normalizeSwapProfileId(rawId) {{
    const key = String(rawId || "").trim().toLowerCase();
    if (SWAP_PROFILES[key]) return key;
    return "swap_turbo_8step";
  }}

  const KC_ASPECT_PRESETS = {{
    "9:16": {{ aspect_ratio: "9:16", width: 768, height: 1344, draft_width: 544, draft_height: 960, label: "9:16 Vertical" }},
    "16:9": {{ aspect_ratio: "16:9", width: 1344, height: 768, draft_width: 960, draft_height: 544, label: "16:9 Landscape" }},
  }};

  function normalizeAspectRatioJS(raw) {{
    return String(raw || "").trim() === "16:9" ? "16:9" : "9:16";
  }}

  const kcState = {{
    activeWorkspace: "refs",
    loaded: false,
    channelId: "knightcore",
    channelKind: "ref2va",
    newChannelKind: "ref2va",
    channels: [
      {{
        channel_id: "knightcore",
        channel_kind: "ref2va",
        display_title: "knightcore — Candid Late-Night Physical Comedy",
        dialogue_mode: "non_verbal_only",
        music_mode: "external_bed_only",
        episode_mode: "multi_scenario_montage",
        aspect_ratio: "9:16",
      }},
      {{
        channel_id: "character-swap",
        channel_kind: "character_swap",
        display_title: "character-swap — Video-to-Video Character Swap (LoRA V1.5)",
      }},
    ],
    channelManifest: null,
    displayTitle: "knightcore — Candid Late-Night Physical Comedy",
    aestheticVibe: "",
    styleBibleVersion: "5.0.0-aesthetic-profile",
    dialogueMode: "non_verbal_only",
    musicMode: "external_bed_only",
    episodeMode: "multi_scenario_montage",
    aspectRatio: "9:16",
    builderMode: "montage",
    customClip: {{
      visualRefs: [],
      voiceRefs: [],
      pickerTab: "people",
      frames: 124,
      cameraStyleId: "",
      verbatim: false,
      compiling: false,
    }},
    profileId: "realism_30step",
    clipCount: 6,
    multiScenario: true,
    level2Enabled: true,
    backend: "agy-local",
    autopilot: false,
    people: [],
    assets: [],
    assetSubfolders: {{ props: [], weapons: [], vehicles: [] }},
    assetsFilter: "all",
    sets: [],
    styles: [],
    voices: [],
    music: [],
    episodes: [],
    selectedSubjectIds: [],
    selectedItemIds: [],
    selectedSetIds: [],
    selectedStyleIds: [],
    selectedVoices: [],
    excludedSubjectIds: [],
    excludedSetIds: [],
    excludedItemIds: [],
    channelDefaultVisualStyle: null,
    visualStylePreset: "photorealistic",
    visualStylePrompt: "",
    baseSteps: 30,
    castProvenanceOverrides: {{}},
    targetKnightCount: 2,
    seedBank: [],
    seedAutoAssetBindingMap: {{}},
    activeSeedId: null,
    lastRandomSeedId: null,
    seedFilter: "all",
    editingSeedId: null,
    pinningSeedId: null,
    seedDrawerOpen: false,
    selectedMusicId: null,
    draft: null,
    attachingClipIndex: null,
    attachingVoiceClipIndex: null,
    compiling: false,
    colabLaunching: false,
    colabStatus: null,
    colabPollTimer: null,
    watermarkEnabled: true,
    newChannelSlugTouched: false,
  }};

  const wmState = {{
    open: false,
    videos: [],
    loading: false,
    activeJobId: null,
    pollTimer: null,
  }};

  const swapState = {{
    profileId: "swap_turbo_8step",
    videos: [],
    people: [],
    jobs: [],
    selectedVideoId: null,
    selectedCharacterId: null,
    swapStyle: "true_replace",
    promptMode: "refined",
    backend: "agy-local",
    instruction: DEFAULT_SWAP_INSTRUCTION,
    compiledPrompt: "",
    samTarget: "person",
    samSelectionRule: "largest",
    samSelectionIndex: 0,
    samExpansionPx: 64,
    samDetectThreshold: 0.35,
    samTrackThreshold: 0.50,
    samRecoverEmpty: true,
    startSec: 0,
    durationSec: 0,
    resolutionCap: "768",
    seed: 42,
    maskPreviewOnly: false,
    watermarkEnabled: true,
    channelColabUrl: null,
    compiling: false,
    launching: false,
    activeOrtho: null,
    lastJobId: "",
  }};

  function hasAnyBoundVoice() {{
    if ((kcState.selectedVoices || []).length > 0) return true;
    if (kcState.draft && Array.isArray(kcState.draft.clips)) {{
      return kcState.draft.clips.some((c) => Array.isArray(c && c.voice_references) && c.voice_references.length > 0);
    }}
    return false;
  }}

  function effectiveKcDialogueMode(clip = null) {{
    if (clip && Array.isArray(clip.voice_references) && clip.voice_references.length > 0) {{
      return "dialogue_allowed";
    }}
    if (hasAnyBoundVoice()) return "dialogue_allowed";
    return kcState.dialogueMode || (kcState.draft && kcState.draft.dialogue_mode) || "non_verbal_only";
  }}

  function chApi(suffix = "") {{
    return `/api/channels/${{encodeURIComponent(kcState.channelId || "knightcore")}}${{suffix}}`;
  }}

  function setStudioWorkspace(mode) {{
    kcState.activeWorkspace = mode === "knightcore" || mode === "channels" ? "knightcore" : "refs";
    const isKc = kcState.activeWorkspace === "knightcore";
    $("referenceLibraryView").style.display = isKc ? "none" : "block";
    $("knightcoreChannelView").style.display = isKc ? "flex" : "none";
    $("wsTabRefs").classList.toggle("active", !isKc);
    $("wsTabRefs").setAttribute("aria-selected", String(!isKc));
    $("wsTabKnightcore").classList.toggle("active", isKc);
    $("wsTabKnightcore").setAttribute("aria-selected", String(isKc));
    if (isKc) {{
      loadKnightcoreChannel(kcState.channelId);
    }}
  }}

  function syncChannelKindWorkspaceUI() {{
    const isSwap = kcState.channelKind === "character_swap";
    if ($("ref2vaWorkspaceBody")) $("ref2vaWorkspaceBody").style.display = isSwap ? "none" : "block";
    if ($("characterSwapWorkspaceBody")) $("characterSwapWorkspaceBody").classList.toggle("active", isSwap);
    if ($("kcToggleBibleBtn")) $("kcToggleBibleBtn").style.display = isSwap ? "none" : "inline-flex";
    if ($("chAestheticEditorDrawer")) {{
      if (isSwap) $("chAestheticEditorDrawer").classList.remove("open");
      $("chAestheticEditorDrawer").style.display = isSwap ? "none" : "";
    }}
    if ($("kcProfileGrid")) $("kcProfileGrid").style.display = isSwap ? "none" : "grid";
    if ($("kcTurboGuardNote")) {{
      if (isSwap) $("kcTurboGuardNote").classList.remove("show");
      $("kcTurboGuardNote").style.display = isSwap ? "none" : "";
    }}
    if ($("kcAspectRatioBar")) $("kcAspectRatioBar").style.display = isSwap ? "none" : "flex";
    if ($("swapProfileGrid")) $("swapProfileGrid").style.display = isSwap ? "grid" : "none";
  }}

  function renderChannelSwitcher() {{
    const sel = $("channelSwitcherSelect");
    if (!sel) return;
    const list = Array.isArray(kcState.channels) && kcState.channels.length
      ? kcState.channels.slice()
      : [{{ channel_id: kcState.channelId || "knightcore", channel_kind: kcState.channelKind || "ref2va", display_title: kcState.displayTitle || kcState.channelId }}];
    if (!list.some((c) => c.channel_id === kcState.channelId)) {{
      list.push({{ channel_id: kcState.channelId, channel_kind: kcState.channelKind || "ref2va", display_title: kcState.displayTitle || kcState.channelId }});
    }}
    sel.textContent = "";
    for (const ch of list) {{
      const opt = document.createElement("option");
      opt.value = ch.channel_id;
      const kind = String(ch.channel_kind || (ch.channel_id === "character-swap" ? "character_swap" : "ref2va")).toLowerCase();
      const kindTag = kind === "character_swap" ? "[Character Swap]" : "[Ref2VA]";
      const dt = ch.display_title || ch.channel_id;
      const baseLbl = dt.toLowerCase().startsWith(String(ch.channel_id || "").toLowerCase())
        ? dt
        : `${{ch.channel_id}} — ${{dt}}`;
      opt.textContent = `${{kindTag}} ${{baseLbl}}`;
      if (ch.channel_id === kcState.channelId) opt.selected = true;
      sel.appendChild(opt);
    }}
  }}

  function renderChannelIdentityAndSettings() {{
    const cid = kcState.channelId || "knightcore";
    const isSwap = kcState.channelKind === "character_swap";
    const title = kcState.displayTitle || cid;
    const ver = isSwap ? "Character Swap · V1.5" : (kcState.styleBibleVersion || "5.0.0-aesthetic-profile");
    if ($("wsActiveChannelSlug")) $("wsActiveChannelSlug").textContent = cid;
    if ($("wsVersionTag")) $("wsVersionTag").textContent = ver;
    if ($("chHeroKicker")) {{
      $("chHeroKicker").textContent = isSwap
        ? `CHARACTER SWAP CHANNEL · channels/${{cid}}/channel.json (GCS)`
        : `CHANNEL PACK · channels/${{cid}}/channel.json (GCS)`;
    }}
    if ($("chHeroTitle")) $("chHeroTitle").textContent = title;
    if ($("chHeroSlug")) $("chHeroSlug").textContent = cid;
    if ($("chHeroVersion")) $("chHeroVersion").textContent = isSwap ? "V1.5 · Relay 2.0 + SAM 3.1" : ver;
    if ($("chSettingsPathHint")) $("chSettingsPathHint").textContent = `POST /api/channels/${{cid}}/settings → ~/.platodoom/config.json + GCS channel.json`;
    if ($("kcSetsSubTag")) $("kcSetsSubTag").textContent = `0..M · channels/${{cid}}/sets/`;
    if ($("kcMusicSubTag")) $("kcMusicSubTag").textContent = `channels/${{cid}}/music/`;

    if (!isSwap) {{
      if ($("chDisplayTitleInput")) $("chDisplayTitleInput").value = title;
      if ($("chAestheticVibeInput")) $("chAestheticVibeInput").value = kcState.aestheticVibe || "";
      if ($("chDialogueModeToggle")) $("chDialogueModeToggle").value = kcState.dialogueMode;
      if ($("chMusicModeToggle")) $("chMusicModeToggle").value = kcState.musicMode;
      if ($("chEpisodeModeToggle")) $("chEpisodeModeToggle").value = kcState.episodeMode;
      const defVs = kcState.channelDefaultVisualStyle;
      if ($("chDefaultStylePresetSelect")) {{
        const defPreset = (defVs && defVs.is_stylized) ? (defVs.preset === "low_poly_ps2" || defVs.preset === "claymation" ? defVs.preset : "custom") : "photorealistic";
        $("chDefaultStylePresetSelect").value = defPreset;
      }}
      if ($("chDefaultStylePromptInput")) {{
        $("chDefaultStylePromptInput").value = (defVs && defVs.is_stylized && defVs.prompt) ? defVs.prompt : "";
      }}
    }}

    const strip = $("chHeroMetaStrip");
    if (strip) {{
      strip.textContent = "";
      const addChip = (cls, strongTxt, restTxt) => {{
        const sp = document.createElement("span");
        sp.className = `meta-chip ${{cls}}`.trim();
        const st = document.createElement("strong");
        st.textContent = strongTxt;
        sp.appendChild(st);
        sp.appendChild(document.createTextNode(` ${{restTxt}}`));
        strip.appendChild(sp);
      }};
      if (isSwap) {{
        addChip("accent-crimson", "Adapter:", "Character Swap LoRA V1.5 (SHA-256 Verified · Zero r34l1sm)");
        addChip("accent-blue", "Engine:", "H3 Relay 2.0 + Native SAM 3.1");
        addChip("accent-green", "Cardinality:", "Strictly 1 Source Video + 1 Character");
        addChip("", "Notebook:", "MiniMax_H3_Character_Swap.ipynb (Single Warm-VM Runner)");
      }} else {{
        const dialOn = kcState.dialogueMode === "dialogue_allowed";
        const nativeMusic = kcState.musicMode === "native_music_allowed";
        const isCustom = kcState.builderMode === "custom" || kcState.episodeMode === "custom_clip_builder";
        const isMontage = kcState.episodeMode === "multi_scenario_montage";
        const ar = normalizeAspectRatioJS(kcState.aspectRatio);
        const arp = KC_ASPECT_PRESETS[ar];
        addChip(
          dialOn ? "accent-violet" : "accent-green",
          "Dialogue:",
          dialOn ? "ON (<d> Tags Allowed)" : "OFF (Pure Foley)"
        );
        addChip(
          nativeMusic ? "accent-violet" : "accent-blue",
          "Music:",
          nativeMusic ? "Native Model Music Allowed" : "External Bed (-13 dB · non_diegetic_music: N/A)"
        );
        addChip(
          isCustom ? "accent-blue" : (isMontage ? "accent-crimson" : "accent-amber"),
          "Episode:",
          isCustom ? "Custom Clip Builder (1–24 Clips)" : (isMontage ? "Multi-Scenario Montage" : "Continuous Narrative")
        );
        addChip("", "Format:", `${{arp.width}}×${{arp.height}} (${{ar}}) · 56/73/90/107/124f @ 24fps · 6-Section Ref2VA`);
        const effVs = getActiveEpisodeVisualStyleJS();
        if (effVs.is_stylized) {{
          addChip("accent-blue", "Visual Style:", `${{effVs.label}} (Base Zero-LoRA)`);
        }}
      }}
    }}

    const musicBar = $("kcMusicModeBar");
    if (musicBar && !isSwap) {{
      if (kcState.musicMode === "native_music_allowed") {{
        musicBar.className = "music-mix-bar native-active";
        musicBar.innerHTML = `<span><strong>Native Model Music ON</strong> (External bed optional)</span><span>Cut Xfade: <strong>0.15s</strong></span>`;
      }} else {{
        musicBar.className = "music-mix-bar external-active";
        musicBar.innerHTML = `<span><strong>External Bed Active</strong> (-13 dB &middot; <code>non_diegetic_music: N/A</code>)</span><span>Cut Xfade: <strong>0.15s</strong> &middot; Fade: <strong>1.2s</strong></span>`;
      }}
    }}
  }}

  function syncDraftPromptsForProfile(pid) {{
    if (!kcState.draft || !Array.isArray(kcState.draft.clips)) return;
    const p = KC_PROFILES[pid] || KC_PROFILES.realism_30step;
    if (kcState.draft.render_profile && typeof kcState.draft.render_profile === "object") {{
      kcState.draft.render_profile.profile_id = pid;
      kcState.draft.render_profile.workflow_mode = p.workflowMode || (p.loraOn ? "final_30step_realism" : "draft_turbo_8step");
      kcState.draft.render_profile.use_realism_lora = p.loraOn;
      kcState.draft.render_profile.realism_lora_strength = p.loraOn ? 0.75 : 0.0;
      kcState.draft.render_profile.realism_trigger_token = p.loraOn ? "r34l1sm" : "";
      kcState.draft.render_profile.steps = Number(p.steps || 30);
      kcState.draft.render_profile.notebook_name = p.notebookName;
    }}
    for (const clip of kcState.draft.clips) {{
      if (!clip || typeof clip.prompt !== "string") continue;
      const hasVoice = Array.isArray(clip.voice_references) && clip.voice_references.length > 0;
      const refPrefix = hasVoice ? "[reference generation + audio reference]" : "[reference generation]";
      if (!p.loraOn) {{
        clip.prompt = clip.prompt.replace(/\\br34l1sm\\b[\\.,:]*[ \\t]*/gi, "").trim();
      }} else if (!/\\br34l1sm\\b/i.test(clip.prompt)) {{
        const sections = parseRef2vaSections(clip.prompt);
        if (sections && typeof sections.summary === "string") {{
          let sumBody = sections.summary.trim();
          const bracketMatch = sumBody.match(/^(\\[reference generation[^\\]]*\\])\\s*(.*)$/is);
          if (bracketMatch) {{
            sumBody = `${{bracketMatch[1]}} r34l1sm ${{bracketMatch[2]}}`.trim();
          }} else {{
            sumBody = `${{refPrefix}} r34l1sm ${{sumBody}}`.trim();
          }}
          clip.prompt = [
            `subject_definitions:\\n${{sections.subject_definitions}}`,
            `summary:\\n${{sumBody}}`,
            `retention_analysis:\\n${{sections.retention_analysis}}`,
            `detailed_description:\\n${{sections.detailed_description}}`,
            `overall_soundscape:\\n${{sections.overall_soundscape}}`,
            `non_diegetic_music:\\n${{sections.non_diegetic_music}}`,
          ].join("\\n\\n");
        }} else {{
          clip.prompt = `${{refPrefix}} r34l1sm ${{clip.prompt}}`;
        }}
      }}
    }}
  }}

  function applyKcAspectRatioUI(rawAr, updateDraftSpec = false) {{
    const ar = normalizeAspectRatioJS(rawAr);
    kcState.aspectRatio = ar;
    const arp = KC_ASPECT_PRESETS[ar];
    document.querySelectorAll("#kcAspectRatioGroup .ar-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.dataset.ar === ar);
    }});
    if ($("kcAspectResBadge")) {{
      $("kcAspectResBadge").textContent = `Prod: ${{arp.width}}×${{arp.height}} · Turbo Draft: ${{arp.draft_width}}×${{arp.draft_height}}`;
    }}
    if (updateDraftSpec && kcState.draft && typeof kcState.draft === "object") {{
      kcState.draft.video_spec = Object.assign({{}}, kcState.draft.video_spec || {{}}, {{
        aspect_ratio: ar,
        width: arp.width,
        height: arp.height,
        draft_width: arp.draft_width,
        draft_height: arp.draft_height,
        fps: 24,
      }});
    }}
    renderChannelIdentityAndSettings();
    updateKcApproveBar();
    if (kcState.draft) renderKcDraft();
  }}

  function setKcBuilderMode(mode, opts = {{}}) {{
    const nextMode = mode === "custom" ? "custom" : "montage";
    if (nextMode !== kcState.builderMode && !opts.skipConfirm && kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length > 0) {{
      const ok = window.confirm(`Switch to ${{nextMode === "custom" ? "Custom Clip Builder" : "Seed Bank Montage"}}? Your current draft has ${{kcState.draft.clips.length}} clip(s) — keep them or cancel to stay.`);
      if (!ok) return;
    }}
    kcState.builderMode = nextMode;
    const isCustom = nextMode === "custom";
    if ($("kcBuilderModeCustomBtn")) {{
      $("kcBuilderModeCustomBtn").classList.toggle("active", isCustom);
      $("kcBuilderModeCustomBtn").setAttribute("aria-selected", String(isCustom));
    }}
    if ($("kcBuilderModeMontageBtn")) {{
      $("kcBuilderModeMontageBtn").classList.toggle("active", !isCustom);
      $("kcBuilderModeMontageBtn").setAttribute("aria-selected", String(!isCustom));
    }}
    if ($("kcCustomClipComposer")) $("kcCustomClipComposer").style.display = isCustom ? "flex" : "none";
    if ($("kcMontageComposerWrap")) $("kcMontageComposerWrap").style.display = isCustom ? "none" : "flex";
    if ($("kcModePill")) {{
      if (isCustom) {{
        const cnt = (kcState.draft && Array.isArray(kcState.draft.clips)) ? kcState.draft.clips.length : 0;
        $("kcModePill").className = "meta-chip accent-blue";
        $("kcModePill").textContent = `Custom Clip Builder · ${{cnt}}/24 Clips`;
      }}
    }}
    renderChannelIdentityAndSettings();
    updateKcComposerButtons();
    if (isCustom) renderCustomClipComposer();
  }}

  function getCustomClipCounts() {{
    const cc = kcState.customClip;
    const visualCount = (cc.visualRefs || []).length;
    const voiceCount = (cc.voiceRefs || []).length;
    const voiceDurationSec = (cc.voiceRefs || []).reduce((acc, v) => acc + Math.max(0, Number(v.duration_sec || 0)), 0);
    const totalCount = visualCount + voiceCount;
    return {{
      visualCount,
      voiceCount,
      voiceDurationSec,
      totalCount,
      visualFull: visualCount >= 9,
      voiceFull: voiceCount >= 3 || voiceDurationSec >= 15.0,
      totalFull: totalCount >= 12,
    }};
  }}

  function renderCustomClipComposer() {{
    const cc = kcState.customClip;
    const counts = getCustomClipCounts();
    const vPill = $("ccVisualCapPill");
    const aPill = $("ccVoiceCapPill");
    const tPill = $("ccTotalCapPill");
    if (vPill) {{
      vPill.textContent = `Visual: ${{counts.visualCount}} / 9`;
      vPill.className = `cc-cap-pill ${{counts.visualCount > 9 ? "over-cap" : (counts.visualCount === 9 ? "at-cap" : "")}}`.trim();
    }}
    if (aPill) {{
      aPill.textContent = `Voices: ${{counts.voiceCount}} / 3 · ${{counts.voiceDurationSec.toFixed(1)}}s / 15.0s`;
      aPill.className = `cc-cap-pill ${{(counts.voiceCount > 3 || counts.voiceDurationSec > 15.25) ? "over-cap" : (counts.voiceFull ? "at-cap" : "")}}`.trim();
    }}
    if (tPill) {{
      tPill.textContent = `Total: ${{counts.totalCount}} / 12`;
      tPill.className = `cc-cap-pill ${{counts.totalCount > 12 ? "over-cap" : (counts.totalCount === 12 ? "at-cap" : "")}}`.trim();
    }}

    const strip = $("ccSelectedSlotsStrip");
    const effStyle = getActiveEpisodeVisualStyleJS();
    if (strip) {{
      strip.textContent = "";
      if (!cc.visualRefs.length && !cc.voiceRefs.length) {{
        const hint = document.createElement("span");
        hint.style.cssText = "font-size:11px;color:var(--text-muted);";
        hint.textContent = "Click GCS references below to assign <Subject 1..K> (1–9 visuals, including Style Refs) and optional <Voice 1..3> for this clip.";
        strip.appendChild(hint);
      }} else {{
        cc.visualRefs.forEach((vr, idx) => {{
          const kind = String(vr.kind || "person").toLowerCase();
          const pill = document.createElement("span");
          pill.className = `ref-pill ${{kind}}`;
          const st = document.createElement("strong");
          st.textContent = `<Subject ${{idx + 1}}>`;
          pill.appendChild(st);
          pill.appendChild(document.createTextNode(` ${{vr.name || vr.label || ""}}`));
          if (kind === "style") {{
            const attrBadge = document.createElement("span");
            attrBadge.className = "attr-fixed-badge";
            attrBadge.textContent = "attribute_transfer";
            attrBadge.title = "Fixed official MiniMax-H3 retention marker for Style References (no Strong/Loose toggle).";
            pill.appendChild(attrBadge);
          }} else if (effStyle.is_stylized && (kind === "person" || kind === "prop" || kind === "weapon" || kind === "vehicle")) {{
            const prov = resolveEffectiveClipProvenanceJS(vr, effStyle);
            const pBtn = document.createElement("button");
            pBtn.type = "button";
            pBtn.className = `prov-toggle-btn ${{prov.keep_as_is ? "keep" : "restyle"}}`;
            pBtn.textContent = prov.keep_as_is ? "Keep as-is" : "Restyle";
            pBtn.title = prov.keep_as_is
              ? `Already in target style (${{prov.style_label || effStyle.label}}) -> keep as-is (fully_preserved). Click to override to Restyle.`
              : (prov.mismatched
                ? `Uploaded as "${{prov.style_label || "stylized"}}" (mismatches "${{effStyle.label}}") -> defaulting to Restyle. Click to override to Keep as-is.`
                : `Raw photo -> restyle into "${{effStyle.label}}" (partially_preserved / identity-only). Click to override to Keep as-is.`);
            pBtn.addEventListener("click", (ev) => {{
              ev.stopPropagation();
              vr.provenance_override = prov.keep_as_is ? "raw_photo" : "stylized";
              renderCustomClipComposer();
            }});
            pill.appendChild(pBtn);
          }}
          const rm = document.createElement("button");
          rm.type = "button";
          rm.className = "ref-pill-rm";
          rm.textContent = "×";
          rm.title = "Remove visual reference";
          rm.addEventListener("click", () => {{
            cc.visualRefs = cc.visualRefs.filter((_, j) => j !== idx);
            syncVisualStyleAndAutoProfileUI({{ skipComposerRender: true }});
            renderCustomClipComposer();
          }});
          pill.appendChild(rm);
          strip.appendChild(pill);
        }});
        cc.voiceRefs.forEach((ar, idx) => {{
          const pill = document.createElement("span");
          pill.className = "ref-pill voice";
          const st = document.createElement("strong");
          st.textContent = `<Voice ${{idx + 1}}>`;
          pill.appendChild(st);
          const durStr = ar.duration_sec ? ` (${{Number(ar.duration_sec).toFixed(1)}}s)` : "";
          pill.appendChild(document.createTextNode(` ${{ar.name || ar.voice_label || ""}}${{durStr}}`));
          const rm = document.createElement("button");
          rm.type = "button";
          rm.className = "ref-pill-rm";
          rm.textContent = "×";
          rm.title = "Remove voice reference";
          rm.addEventListener("click", () => {{
            cc.voiceRefs = cc.voiceRefs.filter((_, j) => j !== idx);
            renderCustomClipComposer();
          }});
          pill.appendChild(rm);
          strip.appendChild(pill);
        }});
      }}
    }}

    // Sync camera style dropdown from channel manifest
    const camSel = $("ccCameraStyleSelect");
    if (camSel) {{
      const prevCam = cc.cameraStyleId || "";
      const styles = (kcState.channelManifest && Array.isArray(kcState.channelManifest.camera_styles))
        ? kcState.channelManifest.camera_styles
        : [];
      camSel.textContent = "";
      const autoOpt = document.createElement("option");
      autoOpt.value = "";
      autoOpt.textContent = "Auto";
      camSel.appendChild(autoOpt);
      for (const st of styles) {{
        const sid = typeof st === "string" ? st : (st.id || st.name || "");
        const slbl = typeof st === "string" ? st : (st.label || st.name || st.id || "");
        if (!sid) continue;
        const opt = document.createElement("option");
        opt.value = sid;
        opt.textContent = slbl;
        if (sid === prevCam) opt.selected = true;
        camSel.appendChild(opt);
      }}
    }}

    // Render picker tabs & chips
    document.querySelectorAll("#ccRefPickerTabs button[data-cctab]").forEach((btn) => {{
      const active = (btn.dataset.cctab || "people") === cc.pickerTab;
      btn.className = active ? "btn-xs btn-blue" : "btn-xs btn-ghost";
    }});

    const grid = $("ccRefPickerGrid");
    if (grid) {{
      grid.textContent = "";
      const tab = cc.pickerTab || "people";
      let items = [];
      if (tab === "people") items = (kcState.people || []).map((x) => Object.assign({{}}, x, {{ _ccKind: "person", _ccCat: "people" }}));
      else if (tab === "assets") items = (kcState.assets || []).map((x) => Object.assign({{}}, x, {{ _ccKind: x.kind || "prop", _ccCat: "assets" }}));
      else if (tab === "sets") items = (kcState.sets || []).map((x) => Object.assign({{}}, x, {{ _ccKind: "set", _ccCat: "sets" }}));
      else if (tab === "styles") items = (kcState.styles || []).map((x) => Object.assign({{}}, x, {{ _ccKind: "style", _ccCat: "styles" }}));
      else if (tab === "voices") items = (kcState.voices || []).map((x) => Object.assign({{}}, x, {{ _ccKind: "voice", _ccCat: "voices" }}));

      if (!items.length) {{
        const empty = document.createElement("span");
        empty.style.cssText = "font-size:11px;color:var(--text-muted);padding:4px;";
        empty.textContent = `No GCS ${{tab}} available yet. Upload in Reference Library or channel rail.`;
        grid.appendChild(empty);
      }} else {{
        const selVisIds = new Set(cc.visualRefs.map((x) => x.id));
        const selVoiceIds = new Set(cc.voiceRefs.map((x) => x.id));
        for (const it of items) {{
          const isVoice = tab === "voices";
          const already = isVoice ? selVoiceIds.has(it.id) : selVisIds.has(it.id);
          const itemDur = Math.max(0, Number(it.duration_sec || 0));
          const voiceWouldExceedDur = isVoice && !already && (counts.voiceDurationSec + itemDur > 15.25);
          const disabled = already
            ? false
            : (isVoice
              ? (counts.voiceFull || counts.totalFull || voiceWouldExceedDur)
              : (counts.visualFull || counts.totalFull));
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = `cc-ref-chip ${{already ? "selected" : ""}}`.trim();
          chip.disabled = disabled;
          if (disabled && voiceWouldExceedDur) {{
            chip.title = `Adding this voice (${{itemDur.toFixed(1)}}s) exceeds the 15.0s total voice budget.`;
          }} else if (disabled) {{
            chip.title = isVoice ? "Voice or combined 12-reference cap reached." : "Visual (9) or combined (12) reference cap reached.";
          }}
          if (!isVoice && it.thumbnail_url) {{
            const img = document.createElement("img");
            img.src = it.thumbnail_url;
            img.alt = it.name || "";
            chip.appendChild(img);
          }}
          const lblSpan = document.createElement("span");
          const durSuffix = isVoice && itemDur > 0 ? ` · ${{itemDur.toFixed(1)}}s` : "";
          lblSpan.textContent = `${{already ? "✓ " : "+ "}}${{it.name || it.label || it.id}}${{durSuffix}}`;
          chip.appendChild(lblSpan);
          chip.addEventListener("click", () => {{
            if (isVoice) {{
              if (already) {{
                cc.voiceRefs = cc.voiceRefs.filter((x) => x.id !== it.id);
              }} else {{
                cc.voiceRefs = cc.voiceRefs.concat([{{
                  id: it.id,
                  name: it.name,
                  object_path: it.object_path || "",
                  gcs_uri: it.gcs_uri || "",
                  generation: it.generation || "",
                  drive_file_id: it.id,
                  drive_name: it.name,
                  drive_rel_path: it.object_path || it.drive_rel_path || "",
                  voice_label: it.voice_label || String(it.name || "voice").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " "),
                  duration_sec: it.duration_sec || null,
                  language: "English",
                  target_role: "narrator",
                }}]);
              }}
            }} else {{
              if (already) {{
                cc.visualRefs = cc.visualRefs.filter((x) => x.id !== it.id);
              }} else {{
                cc.visualRefs = cc.visualRefs.concat([{{
                  id: it.id,
                  name: it.name,
                  label: it.asset_label || it.label || String(it.name || "").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " "),
                  kind: it._ccKind || "person",
                  category: it._ccCat || "people",
                  asset_subfolder: it.asset_subfolder || null,
                  provenance: it.provenance || (it.already_stylized ? "stylized" : "raw_photo"),
                  already_stylized: Boolean(it.already_stylized || it.provenance === "stylized"),
                  style_label: it.style_label || "",
                  provenance_override: null,
                  object_path: it.object_path || "",
                  gcs_uri: it.gcs_uri || "",
                  generation: it.generation || "",
                  drive_file_id: it.id,
                  drive_name: it.name,
                  drive_rel_path: it.object_path || it.drive_rel_path || "",
                  size_bytes: it.size_bytes || 0,
                }}]);
              }}
              syncVisualStyleAndAutoProfileUI({{ skipComposerRender: true }});
            }}
            renderCustomClipComposer();
          }});
          grid.appendChild(chip);
        }}
      }}
    }}

    const sitText = ($("ccSituationInput") ? $("ccSituationInput").value : "").trim();
    const curDraftLen = (kcState.draft && Array.isArray(kcState.draft.clips)) ? kcState.draft.clips.length : 0;
    const addBtn = $("ccCompileAddBtn");
    if (addBtn) {{
      const atMaxClips = curDraftLen >= 24;
      addBtn.disabled = cc.compiling || counts.visualCount < 1 || !sitText || atMaxClips;
      addBtn.textContent = cc.compiling
        ? "Compiling Clip..."
        : (atMaxClips ? "Max 24 Clips Reached" : (cc.verbatim ? `Add Verbatim Clip #${{curDraftLen + 1}}` : `Compile & Add Clip #${{curDraftLen + 1}}`));
    }}
  }}

  function reindexKcDraftClips() {{
    if (!kcState.draft || !Array.isArray(kcState.draft.clips)) return;
    kcState.draft.clips.forEach((clip, idx) => {{
      clip.clip_index = idx + 1;
      clip.clip_id = `clip_${{String(idx + 1).padStart(2, "0")}}`;
    }});
    kcState.draft.clip_count = kcState.draft.clips.length;
    if ($("kcModePill") && kcState.builderMode === "custom") {{
      $("kcModePill").textContent = `Custom Clip Builder · ${{kcState.draft.clips.length}}/24 Clips`;
    }}
  }}

  function moveKcDraftClip(idx, delta) {{
    if (!kcState.draft || !Array.isArray(kcState.draft.clips)) return;
    const target = idx + delta;
    if (target < 0 || target >= kcState.draft.clips.length) return;
    const arr = kcState.draft.clips;
    const tmp = arr[idx];
    arr[idx] = arr[target];
    arr[target] = tmp;
    reindexKcDraftClips();
    renderKcDraft();
  }}

  function syncKcDraftAssetsAndMusic() {{
    if (!kcState.draft || !Array.isArray(kcState.draft.clips)) return;
    const mObj = (kcState.music || []).find((m) => m.id === kcState.selectedMusicId) || null;
    const musicPayload = mObj ? {{
      id: mObj.id,
      name: mObj.name,
      object_path: mObj.object_path || "",
      gcs_uri: mObj.gcs_uri || "",
      generation: mObj.generation || "",
      drive_file_id: mObj.id,
      drive_name: mObj.name,
      drive_rel_path: mObj.object_path || mObj.drive_rel_path || "",
    }} : null;
    if (!kcState.draft.assets || typeof kcState.draft.assets !== "object") {{
      kcState.draft.assets = {{ subjects: [], items: [], sets: [], styles: [], voices: [], music: musicPayload }};
    }} else {{
      kcState.draft.assets.music = musicPayload;
      if (!Array.isArray(kcState.draft.assets.styles)) kcState.draft.assets.styles = [];
    }}
    if (kcState.draft.episode_mode === "custom_clip_builder") {{
      const seenSubj = new Set();
      const seenItem = new Set();
      const seenSet = new Set();
      const seenStyle = new Set();
      const seenVoice = new Set();
      const subjects = [];
      const items = [];
      const sets = [];
      const styles = [];
      const voices = [];
      for (const clip of kcState.draft.clips) {{
        for (const r of (clip && Array.isArray(clip.references) ? clip.references : [])) {{
          const key = r.object_path || r.id || r.name;
          if (!key) continue;
          const k = String(r.kind || "person").toLowerCase();
          if (k === "person") {{
            if (!seenSubj.has(key)) {{ seenSubj.add(key); subjects.push(r); }}
          }} else if (k === "set") {{
            if (!seenSet.has(key)) {{ seenSet.add(key); sets.push(r); }}
          }} else if (k === "style") {{
            if (!seenStyle.has(key)) {{ seenStyle.add(key); styles.push(r); }}
          }} else {{
            if (!seenItem.has(key)) {{ seenItem.add(key); items.push(r); }}
          }}
        }}
        for (const vr of (clip && Array.isArray(clip.voice_references) ? clip.voice_references : [])) {{
          const vkey = vr.object_path || vr.id || vr.name;
          if (!vkey || seenVoice.has(vkey)) continue;
          seenVoice.add(vkey);
          voices.push(vr);
        }}
      }}
      kcState.draft.assets.subjects = subjects;
      kcState.draft.assets.items = items;
      kcState.draft.assets.sets = sets;
      kcState.draft.assets.styles = styles;
      kcState.draft.assets.voices = voices;
    }}
  }}

  function removeKcDraftClip(idx) {{
    if (!kcState.draft || !Array.isArray(kcState.draft.clips)) return;
    kcState.draft.clips.splice(idx, 1);
    if (!kcState.draft.clips.length) {{
      kcState.draft = null;
    }} else {{
      reindexKcDraftClips();
      syncKcDraftAssetsAndMusic();
    }}
    renderKcDraft();
    if (kcState.builderMode === "custom") renderCustomClipComposer();
  }}

  async function compileAndAddCustomClip() {{
    const cc = kcState.customClip;
    const counts = getCustomClipCounts();
    const sitText = ($("ccSituationInput") ? $("ccSituationInput").value : "").trim();
    if (counts.visualCount < 1) {{
      showAlert("Select at least 1 visual reference before compiling a clip.", "error");
      return;
    }}
    if (!sitText) {{
      showAlert("Describe the clip situation in plain English before compiling.", "error");
      return;
    }}
    const existingClips = (kcState.draft && Array.isArray(kcState.draft.clips)) ? kcState.draft.clips : [];
    if (existingClips.length >= 24) {{
      showAlert("Maximum 24 clips per episode reached.", "error");
      return;
    }}
    const nextIdx = existingClips.length + 1;
    const tel = $("ccTelemetryLine");
    cc.compiling = true;
    renderCustomClipComposer();
    if (tel) {{
      tel.textContent = cc.verbatim
        ? `Building Verbatim Clip #${{nextIdx}}...`
        : `Compiling Clip #${{nextIdx}} via Local Headless agy (${{counts.visualCount}} visual, ${{counts.voiceCount}} voice)...`;
    }}
    try {{
      const effStylePayload = getEpisodeVisualStyleInputJS();
      const curProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      const res = await apiFetch(chApi("/clips/compile"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          visual_references: cc.visualRefs,
          voice_references: cc.voiceRefs,
          situation: sitText,
          verbatim: Boolean(cc.verbatim),
          num_frames: Number(cc.frames || 124),
          camera_style_id: cc.cameraStyleId || null,
          aspect_ratio: normalizeAspectRatioJS(kcState.aspectRatio),
          visual_style: effStylePayload,
          render_profile: kcState.profileId,
          steps: curProf.isBaseZeroLora ? kcState.baseSteps : undefined,
          dialogue_mode: cc.voiceRefs.length > 0 ? "dialogue_allowed" : kcState.dialogueMode,
          music_mode: kcState.musicMode,
          clip_index: nextIdx,
          compiler_backend: kcState.backend || "agy-local",
        }}),
      }});
      const compiledClip = res && res.clip;
      if (!compiledClip) throw new Error("Server returned no compiled clip.");
      const ar = normalizeAspectRatioJS(kcState.aspectRatio);
      const arp = KC_ASPECT_PRESETS[ar];
      const serverRp = (res && res.render_profile && typeof res.render_profile === "object") ? res.render_profile : null;
      if (serverRp && serverRp.profile_id) {{
        kcState.profileId = normalizeKcProfileId(serverRp.profile_id);
        if (serverRp.steps === 20 || serverRp.steps === 30) kcState.baseSteps = Number(serverRp.steps);
      }}
      const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      const resolvedVs = (res && res.visual_style && typeof res.visual_style === "object") ? res.visual_style : getActiveEpisodeVisualStyleJS();
      const resolvedRefSize = (res && res.ref_image_size) || (resolvedVs && resolvedVs.is_stylized ? "max" : "match");
      if (!kcState.draft || !Array.isArray(kcState.draft.clips)) {{
        const ts = new Date().toISOString().replace(/[-:TZ.]/g, "").slice(0, 14);
        const mObj = (kcState.music || []).find((m) => m.id === kcState.selectedMusicId) || null;
        kcState.draft = {{
          episode_id: `ep_${{ts}}`,
          channel_id: kcState.channelId || "knightcore",
          episode_mode: "custom_clip_builder",
          dialogue_mode: cc.voiceRefs.length > 0 ? "dialogue_allowed" : kcState.dialogueMode,
          music_mode: kcState.musicMode,
          visual_style: resolvedVs,
          ref_image_size: resolvedRefSize,
          watermark_enabled: Boolean(kcState.watermarkEnabled),
          post_processing: {{ watermark: {{ enabled: Boolean(kcState.watermarkEnabled), duration_sec: 3.0 }} }},
          render_profile: serverRp || {{
            profile_id: kcState.profileId,
            workflow_mode: p.workflowMode || (p.loraOn ? "final_30step_realism" : "draft_turbo_8step"),
            use_realism_lora: p.loraOn,
            realism_lora_strength: p.loraOn ? 0.75 : 0.0,
            realism_trigger_token: p.loraOn ? "r34l1sm" : "",
            steps: Number(p.steps || 30),
            shift_video: 12.0,
            shift_audio: 3.0,
            notebook_name: p.notebookName,
          }},
          video_spec: {{
            aspect_ratio: ar,
            width: arp.width,
            height: arp.height,
            draft_width: arp.draft_width,
            draft_height: arp.draft_height,
            fps: 24,
          }},
          assets: {{
            subjects: [],
            items: [],
            sets: [],
            styles: [],
            voices: [],
            music: mObj ? {{
              id: mObj.id,
              name: mObj.name,
              object_path: mObj.object_path || "",
              gcs_uri: mObj.gcs_uri || "",
              generation: mObj.generation || "",
              drive_file_id: mObj.id,
              drive_name: mObj.name,
              drive_rel_path: mObj.object_path || mObj.drive_rel_path || "",
            }} : null,
          }},
          clips: [],
          clip_count: 0,
        }};
      }} else {{
        kcState.draft.episode_mode = "custom_clip_builder";
        kcState.draft.visual_style = resolvedVs;
        if (serverRp) kcState.draft.render_profile = serverRp;
        if (resolvedRefSize === "max") kcState.draft.ref_image_size = "max";
        if (cc.voiceRefs.length > 0) kcState.draft.dialogue_mode = "dialogue_allowed";
      }}
      kcState.draft.clips.push(compiledClip);
      reindexKcDraftClips();
      syncKcDraftAssetsAndMusic();
      // Reset single-clip composer cleanly — ZERO cross-clip carry-over!
      cc.visualRefs = [];
      cc.voiceRefs = [];
      if ($("ccSituationInput")) $("ccSituationInput").value = "";
      syncVisualStyleAndAutoProfileUI({{ skipComposerRender: true }});
      if (tel) {{
        const ct = res.compiler_telemetry || {{}};
        const ms = Number(res.latency_ms ?? res.compile_ms ?? ct.latency_ms ?? 0);
        const isVerb = Boolean(res.verbatim ?? ct.verbatim ?? cc.verbatim);
        const bName = res.compiler_backend || ct.backend || "agy-local";
        const modeTxt = isVerb ? `Verbatim (${{ms.toFixed(0)}} ms)` : `${{bName}} (${{(ms / 1000).toFixed(1)}}s)`;
        tel.textContent = `Added Clip #${{kcState.draft.clips.length}} via ${{modeTxt}} · Composer reset cleanly for next independent clip.`;
      }}
      renderKcDraft();
      renderCustomClipComposer();
      showAlert(`Added Clip #${{kcState.draft.clips.length}} to custom episode draft.`, "success");
    }} catch (err) {{
      if (tel) tel.textContent = `Error (${{err.code || "COMPILE_ERROR"}}): ${{err.message}}`;
      showAlert(err.message || "Failed to compile custom clip.", "error");
    }} finally {{
      cc.compiling = false;
      renderCustomClipComposer();
    }}
  }}

  function syncVisualStyleAndAutoProfileUI(opts = {{}}) {{
    const eff = getActiveEpisodeVisualStyleJS();
    if ($("kcVisualStyleBar")) {{
      $("kcVisualStyleBar").classList.toggle("stylized-active", eff.is_stylized);
    }}
    if ($("kcVisualStylePresetSelect")) {{
      const pVal = kcState.visualStylePreset || "photorealistic";
      if ($("kcVisualStylePresetSelect").value !== pVal) {{
        $("kcVisualStylePresetSelect").value = pVal;
      }}
    }}
    const curPid = normalizeKcProfileId(kcState.profileId);
    let nextPid = curPid;
    if (eff.is_stylized) {{
      if (opts.forceBase || curPid === "realism_30step" || curPid === "base_20step" || curPid === "base_30step") {{
        nextPid = normalizeBaseStepsJS(kcState.baseSteps) === 20 ? "base_20step" : "base_30step";
      }}
    }} else {{
      if (curPid === "base_20step" || curPid === "base_30step") {{
        nextPid = "realism_30step";
      }}
    }}
    kcState.profileId = nextPid;
    renderChannelIdentityAndSettings();
    applyKcProfileUI(nextPid);
    if (!opts.skipComposerRender && kcState.builderMode === "custom") {{
      renderCustomClipComposer();
    }}
    if (!opts.skipRailRender) {{
      renderKcCast();
      renderKcAssets();
    }}
  }}

  function applyKcProfileUI(profileId) {{
    const pid = normalizeKcProfileId(profileId);
    kcState.profileId = pid;
    const p = KC_PROFILES[pid];
    const effStyle = getActiveEpisodeVisualStyleJS();
    const isBase = Boolean(p.isBaseZeroLora);
    const isTurbo = pid === "turbo_8step";

    document.querySelectorAll("#kcProfileGrid .profile-card").forEach((c) => {{
      const cardProf = c.dataset.profile;
      const isActiveCard = cardProf === pid || (isBase && cardProf === "realism_30step");
      c.classList.toggle("active", isActiveCard);
      if (cardProf === "realism_30step") {{
        const titleEl = c.querySelector(".profile-card-title");
        const etaEl = c.querySelector(".profile-card-eta");
        const subEl = c.querySelector(".profile-card-sub");
        if (isBase) {{
          if (titleEl) titleEl.textContent = `${{p.steps}}-Step Base Model · Zero Realism LoRA (Stylized)`;
          if (etaEl) etaEl.textContent = p.steps === 20 ? "~6-8m/clip · Stylized" : "~10-12m/clip · Stylized";
          if (subEl) subEl.innerHTML = `Runs <code>MiniMax_H3_Episode_Engine.ipynb</code> &middot; Pure Base Model (<code>res_multistep/beta</code>, shift 12.0/3.0, <strong>0</strong> Realism LoRA, <code>r34l1sm</code> OFF).`;
        }} else {{
          if (titleEl) titleEl.textContent = "30-Step Realism LoRA (Production)";
          if (etaEl) etaEl.textContent = "~10-12m/clip · Default";
          if (subEl) subEl.innerHTML = `Runs <code>MiniMax_H3_Episode_Engine.ipynb</code> &middot; Realism LoRA @ 0.75 (<code>res_multistep/beta</code>, <code>r34l1sm</code> ON). Hero quality for all selected &lt;Picture 1..K&gt; refs.`;
        }}
      }}
    }});

    const badge = $("stickyBadgeTop");
    badge.className = `sticky-profile-badge ${{p.badgeCls}}`;
    $("stickyBadgeName").textContent = p.name;
    const loraEl = $("stickyBadgeLora");
    loraEl.textContent = p.lora;
    loraEl.className = `sticky-lora ${{p.loraOn ? "on" : "off"}}`;
    $("kcTurboGuardNote").classList.toggle("show", isTurbo);

    if ($("kcStylizedBaseBadge")) {{
      $("kcStylizedBaseBadge").classList.toggle("show", effStyle.is_stylized && isBase);
      $("kcStylizedBaseBadge").textContent = effStyle.triggered_by_style_ref
        ? `Base Model · Zero Realism LoRA · Style Ref (${{p.steps}} steps)`
        : `Base Model · Zero Realism LoRA · ${{effStyle.label}} (${{p.steps}} steps)`;
    }}
    if ($("kcBaseStepsGroup")) {{
      $("kcBaseStepsGroup").classList.toggle("show", effStyle.is_stylized && isBase);
      $("kcBaseStepsGroup").querySelectorAll("button[data-bsteps]").forEach((btn) => {{
        const bVal = Number(btn.dataset.bsteps || 30);
        btn.classList.toggle("active-blue", bVal === normalizeBaseStepsJS(kcState.baseSteps));
      }});
    }}
    if ($("kcTurboStylizedAdvisory")) {{
      $("kcTurboStylizedAdvisory").classList.toggle("show", effStyle.is_stylized && isTurbo);
    }}
    if ($("kcSwitchToBaseFromTurboBtn")) {{
      $("kcSwitchToBaseFromTurboBtn").textContent = `Switch to Base ${{normalizeBaseStepsJS(kcState.baseSteps)}}-Step`;
    }}
    if ($("kcStyleStaleBanner")) {{
      const staleCount = (kcState.draft && Array.isArray(kcState.draft.clips))
        ? kcState.draft.clips.filter((c) => c && c.style_signature && c.style_signature !== effStyle.signature).length
        : 0;
      $("kcStyleStaleBanner").classList.toggle("show", staleCount > 0);
      if ($("kcStyleStaleText") && staleCount > 0) {{
        $("kcStyleStaleText").innerHTML = `<strong>Visual Style Changed Mid-Draft:</strong> ${{staleCount}} compiled clip(s) were authored under a different visual style than <code>${{effStyle.label}}</code>. Re-roll stale clips or reset the draft so all clips share one uniform style.`;
      }}
    }}

    if ($("kcColabNotebookTag") && (!kcState.colabStatus || !kcState.colabStatus.active)) {{
      $("kcColabNotebookTag").textContent = p.notebookName;
    }}
    syncDraftPromptsForProfile(pid);
    updateKcApproveBar();
    renderKcEpisodes();
    if (kcState.draft) renderKcDraft();
  }}

  function applySwapProfileUI(profileId) {{
    const pid = normalizeSwapProfileId(profileId);
    swapState.profileId = pid;
    const p = SWAP_PROFILES[pid] || SWAP_PROFILES.swap_turbo_8step;
    document.querySelectorAll("#swapProfileGrid .profile-card").forEach((c) => {{
      c.classList.toggle("active", c.dataset.swapProfile === pid);
    }});
    const badge = $("stickyBadgeTop");
    if (badge) badge.className = `sticky-profile-badge ${{p.badgeCls}}`;
    if ($("stickyBadgeName")) $("stickyBadgeName").textContent = p.name;
    const loraEl = $("stickyBadgeLora");
    if (loraEl) {{
      loraEl.textContent = p.lora;
      loraEl.className = `sticky-lora ${{pid === "swap_hero_30step" ? "on" : "off"}}`;
    }}
    if ($("swapColabNotebookTag") && (!kcState.colabStatus || !kcState.colabStatus.active)) {{
      $("swapColabNotebookTag").textContent = `${{p.notebookName}} (Single Live Warm-VM Notebook)`;
    }}
    if (typeof updateSwapGeometryAndAdvisory === "function") updateSwapGeometryAndAdvisory();
    if (typeof updateSwapApproveBar === "function") updateSwapApproveBar();
  }}

  function renderKcKnightCountBtns() {{
    document.querySelectorAll("#kcKnightCountGroup .seg-opt").forEach((btn) => {{
      btn.classList.toggle("active", Number(btn.dataset.kcount) === kcState.targetKnightCount);
    }});
  }}

  function updateKcComposerButtons() {{
    document.querySelectorAll("#kcClipCountGroup .seg-opt").forEach((btn) => {{
      btn.classList.toggle("active", Number(btn.dataset.clips) === kcState.clipCount);
    }});
    $("kcL2OnBtn").classList.toggle("active-blue", kcState.level2Enabled);
    $("kcL2OffBtn").classList.toggle("active", !kcState.level2Enabled);
    $("kcBackendSelect").disabled = !kcState.level2Enabled;
    $("kcAutopilotCheck").checked = kcState.autopilot;
    $("kcAutopilotLabel").classList.toggle("on", kcState.autopilot);
    const multiCb = $("kcMultiScenarioCheck");
    const multiLbl = $("kcMultiScenarioLabel");
    const modePill = $("kcModePill");
    if (multiCb) multiCb.checked = kcState.multiScenario;
    if (multiLbl) multiLbl.classList.toggle("on-crimson", kcState.multiScenario);
    if ($("chEpisodeModeToggle")) {{
      $("chEpisodeModeToggle").value = kcState.builderMode === "custom"
        ? "custom_clip_builder"
        : (kcState.multiScenario ? "multi_scenario_montage" : "continuous_narrative");
    }}
    if (modePill) {{
      if (kcState.builderMode === "custom") {{
        const cnt = (kcState.draft && Array.isArray(kcState.draft.clips)) ? kcState.draft.clips.length : 0;
        modePill.className = "meta-chip accent-blue";
        modePill.textContent = `Custom Clip Builder · ${{cnt}}/24 Clips`;
      }} else if (kcState.multiScenario) {{
        modePill.className = "meta-chip accent-crimson";
        modePill.textContent = `Multi-Scenario Montage · ${{kcState.clipCount}} Clips`;
      }} else {{
        modePill.className = "meta-chip accent-amber";
        modePill.textContent = `Continuous Narrative · ${{kcState.clipCount}} Clips`;
      }}
    }}
    if ($("kcPremiseLabel")) {{
      $("kcPremiseLabel").textContent = kcState.multiScenario
        ? "Multi-Scenario Auto-Draw (Leave Blank for N Distinct Seeds, or Uncheck for Continuous Narrative)"
        : "Continuous Narrative Premise (All Clips Build Sequentially on One Shared Premise)";
    }}
    $("kcGenerateBtn").textContent = kcState.compiling
      ? "Compiling..."
      : (kcState.level2Enabled
        ? (kcState.multiScenario ? `Generate ${{kcState.clipCount}}-Clip Montage` : `Generate ${{kcState.clipCount}}-Clip Episode`)
        : `Load ${{kcState.clipCount}} Verbatim Clip Cards`);
    $("kcGenerateBtn").disabled = kcState.compiling;
  }}

  function updateKcApproveBar() {{
    const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    const cid = kcState.channelId || "knightcore";
    const epId = (kcState.draft && kcState.draft.episode_id) || "<episode_id>";
    $("kcApprovePath").textContent = `${{activeGcsBucketPrefix()}}/channels/${{cid}}/episodes/${{epId}}/episode.json`;
    const musicObj = kcState.music.find((m) => m.id === kcState.selectedMusicId);
    const musicLbl = musicObj ? musicObj.name : (kcState.musicMode === "native_music_allowed" ? "Native Music" : "No External Bed");
    const clipsN = (kcState.draft && Array.isArray(kcState.draft.clips)) ? kcState.draft.clips.length : kcState.clipCount;
    const ar = normalizeAspectRatioJS((kcState.draft && kcState.draft.video_spec && kcState.draft.video_spec.aspect_ratio) || kcState.aspectRatio);
    const arp = KC_ASPECT_PRESETS[ar];
    const totalVisualRefs = (kcState.selectedSubjectIds || []).length + (kcState.selectedItemIds || []).length + (kcState.selectedSetIds || []).length + (kcState.selectedStyleIds || []).length;
    const totalVoiceRefs = (kcState.selectedVoices || []).length;
    const totalMixedRefs = totalVisualRefs + totalVoiceRefs;
    const effStyle = getActiveEpisodeVisualStyleJS();
    const styleLbl = effStyle.is_stylized ? ` · Style: ${{effStyle.label}}` : "";
    let refsLbl = kcState.builderMode === "custom"
      ? `Format: ${{ar}} (${{arp.width}}×${{arp.height}})`
      : (totalVisualRefs > 9 ? `Refs: ${{totalVisualRefs}}/9 img (OVER LIMIT)` : `Refs: ${{totalVisualRefs}}/9 img`);
    if (kcState.builderMode !== "custom" && totalVoiceRefs > 0) {{
      refsLbl = totalMixedRefs > 12 || totalVoiceRefs > 3
        ? `Refs: ${{totalVisualRefs}} img + ${{totalVoiceRefs}} voice (${{totalMixedRefs}}/12 OVER LIMIT)`
        : `Refs: ${{totalVisualRefs}} img + ${{totalVoiceRefs}} voice (${{totalMixedRefs}}/12)`;
    }}
    const effDial = effectiveKcDialogueMode();
    const dialLbl = effDial === "dialogue_allowed"
      ? (kcState.dialogueMode === "non_verbal_only" ? "Dialogue ON (Auto via Voice)" : "Dialogue ON")
      : "Dialogue OFF";
    const musModeLbl = kcState.musicMode === "native_music_allowed" ? "Native Music" : "External Bed";
    let durSummary = `~${{(clipsN * 3.5).toFixed(1)}}s est.`;
    if (kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length) {{
      const totalSec = kcState.draft.clips.reduce(
        (acc, c) => acc + Number(c.duration_sec || kcDurationForFrames(c.num_frames)),
        0
      );
      durSummary = `${{totalSec.toFixed(1)}}s`;
    }}
    const wmLbl = kcState.watermarkEnabled ? "Watermark: ON (3s CRT)" : "Watermark: OFF";
    $("kcApproveMeta").textContent = `Profile: ${{p.summary}}${{styleLbl}} · ${{ar}} · ${{refsLbl}} · ${{clipsN}} clip(s) (${{durSummary}}) · ${{dialLbl}} · ${{musModeLbl}} (${{musicLbl}}) · ${{wmLbl}}`;
    const hasClips = Boolean(kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length >= 1);
    const actionDisabled = !hasClips || kcState.compiling || kcState.colabLaunching;
    $("kcPublishBtn").disabled = actionDisabled;
    if ($("kcAddToBatchBtn")) {{
      $("kcAddToBatchBtn").disabled = actionDisabled;
    }}
    if ($("kcOpenColabTabBtn")) {{
      $("kcOpenColabTabBtn").disabled = actionDisabled;
      if (!kcState.colabLaunching) $("kcOpenColabTabBtn").textContent = `Publish & Open in Colab (${{p.shortLabel}}) ↗`;
    }}
    if ($("kcAutorunColabBtn")) {{
      $("kcAutorunColabBtn").disabled = actionDisabled;
      if (!kcState.colabLaunching) $("kcAutorunColabBtn").textContent = `Publish & Auto-Run (${{p.shortLabel}}) ▶`;
    }}
  }}

  async function persistKcPoolState() {{
    try {{
      await apiFetch(chApi("/pool"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          excluded_subject_ids: kcState.excludedSubjectIds,
          excluded_set_ids: kcState.excludedSetIds,
          excluded_item_ids: kcState.excludedItemIds,
          target_knight_count: kcState.targetKnightCount,
        }}),
      }});
    }} catch (err) {{
      showAlert(err.message || "Failed to persist pool preferences.", "error");
    }}
  }}

  function resolveSeedAssetBinding(seed) {{
    if (!seed) return {{ status: "none", assets: [] }};
    const allAssets = Array.isArray(kcState.assets) ? kcState.assets : [];
    const excl = new Set(kcState.excludedItemIds || []);
    const avail = allAssets.filter((a) => !excl.has(a.id));

    const pinned = Array.isArray(seed.pinned_assets) ? seed.pinned_assets : [];
    if (pinned.length) {{
      const matched = [];
      for (const token of pinned) {{
        const tok = String(token || "").trim().toLowerCase();
        if (!tok) continue;
        const found = avail.find((a) =>
          String(a.id || "").toLowerCase() === tok ||
          String(a.name || "").toLowerCase() === tok ||
          String(a.drive_rel_path || "").toLowerCase().endsWith(tok)
        );
        if (found && !matched.some((m) => m.id === found.id)) matched.push(found);
      }}
      if (matched.length) {{
        return {{ status: "pinned", assets: matched }};
      }}
    }}

    const mapObj = kcState.seedAutoAssetBindingMap || {{}};
    const spec = mapObj[seed.id];
    if (spec && typeof spec === "object") {{
      const sub = normalizeAssetSubfolder(spec.subfolder || "props");
      const kws = Array.isArray(spec.keywords) ? spec.keywords : [];
      const found = avail.find((a) => {{
        const aSub = normalizeAssetSubfolder(a.asset_subfolder || (a.kind === "weapon" ? "weapons" : (a.kind === "vehicle" ? "vehicles" : "props")));
        if (aSub !== sub) return false;
        const hay = `${{a.name || ""}} ${{a.asset_label || ""}}`.toLowerCase();
        return kws.some((kw) => hay.includes(String(kw || "").toLowerCase()));
      }});
      if (found) {{
        return {{ status: "auto", assets: [found] }};
      }}
      return {{
        status: "optional",
        assets: [],
        expectedSubfolder: sub,
        expectedLabel: spec.default_label || (kws[0] || "asset"),
      }};
    }}
    return {{ status: "none", assets: [] }};
  }}

  function getActiveSeedObject() {{
    const seeds = Array.isArray(kcState.seedBank) ? kcState.seedBank : [];
    if (kcState.activeSeedId) {{
      const s = seeds.find((x) => x.id === kcState.activeSeedId);
      if (s) return s;
    }}
    return seeds.find((x) => x.enabled !== false) || seeds[0] || null;
  }}

  function renderKcCast() {{
    const grid = $("kcCastGrid");
    grid.textContent = "";
    const validIds = new Set(kcState.people.map((p) => p.id));
    kcState.selectedSubjectIds = kcState.selectedSubjectIds.filter((id) => validIds.has(id));
    const exclSet = new Set(kcState.excludedSubjectIds);
    const eligible = kcState.people.filter((p) => !exclSet.has(p.id));
    if (!kcState.selectedSubjectIds.length && eligible.length) {{
      kcState.selectedSubjectIds = [eligible[0].id];
    }}
    $("kcCastCountBadge").innerHTML = `<strong>${{kcState.selectedSubjectIds.length}}</strong> selected &middot; <strong>${{eligible.length}}</strong>/${{kcState.people.length}} pool`;
    $("kcEmptyPoolWarn").classList.toggle("show", kcState.people.length > 0 && eligible.length === 0);

    if (!kcState.people.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11px;color:var(--text-dim);";
      empty.textContent = "No cast portraits in people/ yet. Upload people references in the Reference Library tab.";
      grid.appendChild(empty);
      return;
    }}
    for (const item of kcState.people) {{
      const selIdx = kcState.selectedSubjectIds.indexOf(item.id);
      const isExcluded = exclSet.has(item.id);
      const tile = document.createElement("div");
      tile.className = `cast-tile ${{selIdx >= 0 ? "selected" : ""}} ${{isExcluded ? "excluded" : ""}}`;

      const thumb = document.createElement("div");
      thumb.className = "cast-thumb";
      thumb.addEventListener("click", () => {{
        const pos = kcState.selectedSubjectIds.indexOf(item.id);
        if (pos >= 0) kcState.selectedSubjectIds.splice(pos, 1);
        else kcState.selectedSubjectIds.push(item.id);
        renderKcCast();
        renderKcSets();
        renderKcVoices();
        updateKcApproveBar();
      }});
      const pill = document.createElement("span");
      pill.className = "picture-slot-pill";
      pill.textContent = selIdx >= 0 ? `<Picture ${{selIdx + 1}}>` : "";
      thumb.appendChild(pill);
      if (item.thumbnail_url) {{
        const img = document.createElement("img");
        img.src = item.thumbnail_url;
        img.alt = item.name;
        img.loading = "lazy";
        thumb.appendChild(img);
      }}
      const foot = document.createElement("div");
      foot.className = "cast-foot";
      const nm = document.createElement("div");
      nm.className = "cast-name";
      nm.textContent = item.name;
      nm.title = item.name;

      const poolBtn = document.createElement("button");
      poolBtn.type = "button";
      poolBtn.className = `pool-pill-btn ${{isExcluded ? "excluded" : "in-pool"}}`;
      poolBtn.textContent = isExcluded ? "○ EXCLUDED" : "● IN POOL";
      poolBtn.title = isExcluded ? "Click to include cast member in random pool" : "Click to exclude cast member from random pool";
      poolBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        const exPos = kcState.excludedSubjectIds.indexOf(item.id);
        if (exPos >= 0) {{
          kcState.excludedSubjectIds.splice(exPos, 1);
        }} else {{
          kcState.excludedSubjectIds.push(item.id);
          const sPos = kcState.selectedSubjectIds.indexOf(item.id);
          if (sPos >= 0) kcState.selectedSubjectIds.splice(sPos, 1);
        }}
        renderKcCast();
        renderKcSets();
        renderKcVoices();
        persistKcPoolState();
      }});

      foot.appendChild(nm);
      const effStyleCast = getActiveEpisodeVisualStyleJS();
      if (effStyleCast.is_stylized) {{
        const prov = resolveEffectiveClipProvenanceJS(item, effStyleCast);
        const pBtn = document.createElement("button");
        pBtn.type = "button";
        pBtn.className = `prov-toggle-btn ${{prov.keep_as_is ? "keep" : "restyle"}}`;
        pBtn.style.width = "100%";
        pBtn.textContent = prov.keep_as_is ? "Keep as-is" : "Restyle";
        pBtn.title = prov.keep_as_is
          ? `Already in target style (${{prov.style_label || effStyleCast.label}}) -> keep as-is. Click to override to Restyle.`
          : `Raw photo -> restyle into "${{effStyleCast.label}}". Click to override to Keep as-is.`;
        pBtn.addEventListener("click", (ev) => {{
          ev.stopPropagation();
          kcState.castProvenanceOverrides[item.id] = prov.keep_as_is ? "raw_photo" : "stylized";
          renderKcCast();
        }});
        foot.appendChild(pBtn);
      }}
      foot.appendChild(poolBtn);
      tile.appendChild(thumb);
      tile.appendChild(foot);
      grid.appendChild(tile);
    }}
  }}

  function renderKcAssets() {{
    const grid = $("kcAssetsGrid");
    if (!grid) return;
    grid.textContent = "";
    const allAssets = Array.isArray(kcState.assets) ? kcState.assets : [];
    const bySub = deriveAssetSubfolders(allAssets, kcState.assetSubfolders);
    const excl = new Set(kcState.excludedItemIds || []);

    const activeBinding = resolveSeedAssetBinding(getActiveSeedObject());
    const boundIds = new Map();
    for (const a of (activeBinding.assets || [])) {{
      boundIds.set(a.id, activeBinding.status === "pinned" ? "PINNED" : "AUTO-BOUND");
    }}

    const badge = $("kcAssetsCountBadge");
    if (badge) {{
      if (boundIds.size > 0) {{
        badge.innerHTML = `<strong>${{boundIds.size}}</strong> ${{activeBinding.status === "pinned" ? "pinned" : "auto-bound"}}`;
      }} else {{
        badge.innerHTML = `<strong>${{allAssets.length}}</strong> assets`;
      }}
    }}

    const filterBar = $("kcAssetsFilterBar");
    if (filterBar) {{
      const counts = {{
        all: allAssets.length,
        weapons: bySub.weapons.length,
        props: bySub.props.length,
        vehicles: bySub.vehicles.length,
      }};
      const labels = {{ all: "All", weapons: "Weapons", props: "Props", vehicles: "Vehicles" }};
      filterBar.querySelectorAll("button[data-kasset]").forEach((btn) => {{
        const key = btn.dataset.kasset || "all";
        btn.textContent = `${{labels[key] || key}} (${{counts[key] ?? 0}})`;
        btn.className = kcState.assetsFilter === key ? "btn-xs btn-amber" : "btn-xs btn-ghost";
      }});
    }}

    const visible = kcState.assetsFilter === "all"
      ? allAssets
      : allAssets.filter((a) => normalizeAssetSubfolder(a.asset_subfolder || (a.kind === "weapon" ? "weapons" : (a.kind === "vehicle" ? "vehicles" : "props"))) === kcState.assetsFilter);

    if (!visible.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11px;color:var(--text-dim);";
      empty.textContent = allAssets.length
        ? `No assets in assets/${{kcState.assetsFilter}}/.`
        : "No physical assets uploaded yet. Upload weapons, props, or vehicles in the Reference Library Assets tab.";
      grid.appendChild(empty);
      return;
    }}

    for (const item of visible) {{
      const sub = normalizeAssetSubfolder(item.asset_subfolder || (item.kind === "weapon" ? "weapons" : (item.kind === "vehicle" ? "vehicles" : "props")));
      const kind = item.kind || ASSET_SUBFOLDER_TO_KIND[sub] || "prop";
      const isSelected = (kcState.selectedItemIds || []).includes(item.id);
      const bindLabel = isSelected ? "SELECTED" : (boundIds.get(item.id) || "");
      const isExcluded = excl.has(item.id);

      const tile = document.createElement("div");
      tile.className = `asset-tile ${{bindLabel ? `bound-${{kind}}` : ""}} ${{isExcluded ? "excluded" : ""}}`.trim();

      const top = document.createElement("div");
      top.className = "asset-tile-top";
      const kb = document.createElement("span");
      kb.className = `kind-badge kind-${{kind}}`;
      kb.textContent = kind.toUpperCase();
      top.appendChild(kb);
      if (bindLabel) {{
        const bt = document.createElement("span");
        bt.className = "asset-bind-tag";
        bt.textContent = bindLabel;
        top.appendChild(bt);
      }}

      const fn = document.createElement("div");
      fn.className = "asset-fname";
      fn.textContent = item.name;
      fn.title = `Click to toggle reference selection, or @${{String(item.name || "").replace(/\\.[^.]+$/, "")}} in prompt`;

      const fp = document.createElement("div");
      fp.className = "asset-path";
      fp.textContent = `assets/${{sub}}/ · @${{String(item.name || "").replace(/\\.[^.]+$/, "")}}`;

      const poolBtn = document.createElement("button");
      poolBtn.type = "button";
      poolBtn.className = `pool-pill-btn ${{isSelected ? "in-pool" : "excluded"}}`;
      poolBtn.textContent = isSelected ? "● SELECTED REF" : "○ OPTIONAL (CLICK / @TAG)";
      poolBtn.addEventListener("click", () => {{
        if (!Array.isArray(kcState.selectedItemIds)) kcState.selectedItemIds = [];
        const selPos = kcState.selectedItemIds.indexOf(item.id);
        if (selPos >= 0) kcState.selectedItemIds.splice(selPos, 1);
        else kcState.selectedItemIds.push(item.id);
        renderKcAssets();
        renderKcSets();
        renderKcSeeds();
        updateKcApproveBar();
      }});

      tile.appendChild(top);
      tile.appendChild(fn);
      tile.appendChild(fp);
      const effStyleAsset = getActiveEpisodeVisualStyleJS();
      if (effStyleAsset.is_stylized) {{
        const prov = resolveEffectiveClipProvenanceJS(item, effStyleAsset);
        const pBtn = document.createElement("button");
        pBtn.type = "button";
        pBtn.className = `prov-toggle-btn ${{prov.keep_as_is ? "keep" : "restyle"}}`;
        pBtn.style.width = "100%";
        pBtn.textContent = prov.keep_as_is ? "Keep as-is" : "Restyle";
        pBtn.title = prov.keep_as_is
          ? `Already in target style (${{prov.style_label || effStyleAsset.label}}) -> keep as-is. Click to override to Restyle.`
          : `Raw photo -> restyle into "${{effStyleAsset.label}}". Click to override to Keep as-is.`;
        pBtn.addEventListener("click", (ev) => {{
          ev.stopPropagation();
          kcState.castProvenanceOverrides[item.id] = prov.keep_as_is ? "raw_photo" : "stylized";
          renderKcAssets();
        }});
        tile.appendChild(pBtn);
      }}
      tile.appendChild(poolBtn);
      grid.appendChild(tile);
    }}
  }}

  function renderKcSets() {{
    const grid = $("kcSetsGrid");
    grid.textContent = "";
    const validIds = new Set(kcState.sets.map((s) => s.id));
    kcState.selectedSetIds = kcState.selectedSetIds.filter((id) => validIds.has(id));
    const exclSet = new Set(kcState.excludedSetIds);
    const eligibleCount = kcState.sets.filter((s) => !exclSet.has(s.id)).length;
    const activeCount = kcState.selectedSetIds.length;
    $("kcZeroSetBanner").classList.toggle("show", activeCount === 0);
    $("kcSetsCountBadge").innerHTML = activeCount === 0
      ? `<strong>0</strong> sets &middot; Prompt-Only`
      : `<strong>${{activeCount}}</strong> active &middot; <strong>${{eligibleCount}}</strong>/${{kcState.sets.length}} pool`;

    if (!kcState.sets.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11px;color:var(--text-dim);margin-bottom:4px;";
      empty.textContent = "No optional sets uploaded for this channel yet (0 sets is fully supported).";
      grid.appendChild(empty);
      updateKcApproveBar();
      return;
    }}
    const baseSlot = kcState.selectedSubjectIds.length + (kcState.selectedItemIds || []).length;
    kcState.sets.forEach((item) => {{
      const selIdx = kcState.selectedSetIds.indexOf(item.id);
      const isExcluded = exclSet.has(item.id);
      const tile = document.createElement("div");
      tile.className = `set-tile ${{selIdx >= 0 ? "selected" : ""}} ${{isExcluded ? "excluded" : ""}}`;
      const thumb = document.createElement("div");
      thumb.className = "set-thumb";
      thumb.addEventListener("click", () => {{
        const pos = kcState.selectedSetIds.indexOf(item.id);
        if (pos >= 0) kcState.selectedSetIds.splice(pos, 1);
        else kcState.selectedSetIds.push(item.id);
        renderKcSets();
        updateKcApproveBar();
      }});
      if (item.thumbnail_url) {{
        const img = document.createElement("img");
        img.src = item.thumbnail_url;
        img.alt = item.name;
        img.loading = "lazy";
        thumb.appendChild(img);
      }}
      const badge = document.createElement("span");
      badge.className = "set-badge";
      badge.textContent = selIdx >= 0 ? `<Picture ${{baseSlot + selIdx + 1}}> · SET ${{selIdx + 1}}` : "OPTIONAL";
      thumb.appendChild(badge);

      const foot = document.createElement("div");
      foot.className = "set-foot";
      const top = document.createElement("div");
      top.className = "set-foot-top";
      const nm = document.createElement("span");
      nm.className = "set-name";
      nm.textContent = item.name;
      nm.title = item.name;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn-xs btn-ghost";
      del.textContent = "×";
      del.title = "Trash set image";
      del.addEventListener("click", async (ev) => {{
        ev.stopPropagation();
        try {{
          await apiFetch(chApi(`/assets/${{encodeURIComponent(item.id)}}`), {{ method: "DELETE" }});
          showAlert(`Removed set "${{item.name}}".`, "info");
          await loadKnightcoreChannel(kcState.channelId);
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});
      top.appendChild(nm);
      top.appendChild(del);

      const poolBtn = document.createElement("button");
      poolBtn.type = "button";
      poolBtn.className = `pool-pill-btn ${{isExcluded ? "excluded" : "in-pool"}}`;
      poolBtn.textContent = isExcluded ? "○ EXCLUDED" : "● IN POOL";
      poolBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        const exPos = kcState.excludedSetIds.indexOf(item.id);
        if (exPos >= 0) {{
          kcState.excludedSetIds.splice(exPos, 1);
        }} else {{
          kcState.excludedSetIds.push(item.id);
          const sPos = kcState.selectedSetIds.indexOf(item.id);
          if (sPos >= 0) kcState.selectedSetIds.splice(sPos, 1);
        }}
        renderKcSets();
        persistKcPoolState();
      }});

      foot.appendChild(top);
      foot.appendChild(poolBtn);
      tile.appendChild(thumb);
      tile.appendChild(foot);
      grid.appendChild(tile);
    }});
    updateKcApproveBar();
  }}

  function renderKcStyles() {{
    const grid = $("kcStylesGrid");
    if (!grid) return;
    grid.textContent = "";
    const styles = Array.isArray(kcState.styles) ? kcState.styles : [];
    const validIds = new Set(styles.map((s) => s.id));
    kcState.selectedStyleIds = (kcState.selectedStyleIds || []).filter((id) => validIds.has(id));
    const activeCount = kcState.selectedStyleIds.length;
    if ($("kcStylesCountBadge")) {{
      $("kcStylesCountBadge").innerHTML = activeCount > 0
        ? `<strong>${{activeCount}}</strong> selected &middot; attribute_transfer`
        : `<strong>0</strong> selected &middot; ${{styles.length}} total`;
    }}
    if (!styles.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11px;color:var(--text-dim);margin-bottom:4px;";
      empty.textContent = "No style references in refs/styles/ yet. Upload exemplars in Reference Library -> Styles.";
      grid.appendChild(empty);
      return;
    }}
    const baseSlot = (kcState.selectedSubjectIds || []).length + (kcState.selectedItemIds || []).length + (kcState.selectedSetIds || []).length;
    styles.forEach((item) => {{
      const selIdx = kcState.selectedStyleIds.indexOf(item.id);
      const tile = document.createElement("div");
      tile.className = `set-tile ${{selIdx >= 0 ? "selected" : ""}}`;
      const thumb = document.createElement("div");
      thumb.className = "set-thumb";
      thumb.addEventListener("click", () => {{
        const pos = kcState.selectedStyleIds.indexOf(item.id);
        if (pos >= 0) kcState.selectedStyleIds.splice(pos, 1);
        else kcState.selectedStyleIds.push(item.id);
        renderKcStyles();
        syncVisualStyleAndAutoProfileUI({{ skipRailRender: true }});
        updateKcApproveBar();
      }});
      if (item.thumbnail_url) {{
        const img = document.createElement("img");
        img.src = item.thumbnail_url;
        img.alt = item.name;
        img.loading = "lazy";
        thumb.appendChild(img);
      }}
      const badge = document.createElement("span");
      badge.className = "set-badge";
      badge.textContent = selIdx >= 0 ? `<Picture ${{baseSlot + selIdx + 1}}> · STYLE` : "STYLE REF";
      thumb.appendChild(badge);

      const foot = document.createElement("div");
      foot.className = "set-foot";
      const top = document.createElement("div");
      top.className = "set-foot-top";
      const nm = document.createElement("span");
      nm.className = "set-name";
      nm.textContent = item.name;
      nm.title = `${{item.name}} (fixed attribute_transfer)`;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn-xs btn-ghost";
      del.textContent = "×";
      del.title = "Delete style reference from GCS refs/styles/";
      del.addEventListener("click", async (ev) => {{
        ev.stopPropagation();
        try {{
          await apiFetch(`/api/files/${{encodeURIComponent(item.id)}}`, {{ method: "DELETE" }});
          kcState.selectedStyleIds = kcState.selectedStyleIds.filter((id) => id !== item.id);
          showAlert(`Removed style reference "${{item.name}}".`, "info");
          await loadKnightcoreChannel(kcState.channelId);
          loadLibrary();
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});
      top.appendChild(nm);
      top.appendChild(del);

      const attrTag = document.createElement("span");
      attrTag.className = "attr-fixed-badge";
      attrTag.textContent = selIdx >= 0 ? "● attribute_transfer" : "○ optional style ref";
      foot.appendChild(top);
      foot.appendChild(attrTag);

      tile.appendChild(thumb);
      tile.appendChild(foot);
      grid.appendChild(tile);
    }});
  }}

  function renderKcVoices() {{
    const list = $("kcVoiceList");
    if (!list) return;
    list.textContent = "";
    const audioEl = $("kcVoiceAudioPreview");
    const validVoiceIds = new Set((kcState.voices || []).map((v) => v.id));
    kcState.selectedVoices = (kcState.selectedVoices || []).filter((sv) => sv && validVoiceIds.has(sv.id)).slice(0, 3);

    const selectedSubjects = (kcState.selectedSubjectIds || []).map((sid, idx) => {{
      const p = (kcState.people || []).find((x) => x.id === sid);
      return p ? {{ slot: idx + 1, id: p.id, name: p.name }} : null;
    }}).filter(Boolean);
    const selectedSubjectIdSet = new Set(selectedSubjects.map((s) => s.id));

    // Reconcile stale subject bindings cleanly if cast selection changed
    kcState.selectedVoices.forEach((sv, idx) => {{
      if (sv.targetRole === "subject" && sv.targetSubjectId && !selectedSubjectIdSet.has(sv.targetSubjectId)) {{
        if (selectedSubjects[idx]) {{
          sv.targetSubjectId = selectedSubjects[idx].id;
        }} else {{
          sv.targetRole = "narrator";
          sv.targetSubjectId = null;
        }}
      }}
    }});

    const badge = $("kcVoiceCountBadge");
    if (badge) {{
      badge.innerHTML = `<strong>${{kcState.selectedVoices.length}}</strong>/3 selected &middot; <strong>${{(kcState.voices || []).length}}</strong> total`;
    }}
    const autoBanner = $("kcVoiceAutoDialBanner");
    if (autoBanner) {{
      autoBanner.classList.toggle("show", kcState.selectedVoices.length > 0 && kcState.dialogueMode === "non_verbal_only");
    }}

    if (!(kcState.voices || []).length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "font-size:11px;color:var(--text-dim);margin-bottom:4px;";
      empty.textContent = "No voice samples in voices/ yet. Upload a 2–15s clean spoken clip below or in Reference Library -> Voices.";
      list.appendChild(empty);
      updateKcApproveBar();
      return;
    }}

    for (const voice of kcState.voices) {{
      const selIdx = kcState.selectedVoices.findIndex((sv) => sv.id === voice.id);
      const isSelected = selIdx >= 0;
      const selEntry = isSelected ? kcState.selectedVoices[selIdx] : null;
      const row = document.createElement("div");
      row.className = `voice-row ${{isSelected ? "active" : ""}}`;
      row.addEventListener("click", () => {{
        const pos = kcState.selectedVoices.findIndex((sv) => sv.id === voice.id);
        if (pos >= 0) {{
          kcState.selectedVoices.splice(pos, 1);
        }} else {{
          if (kcState.selectedVoices.length >= 3) {{
            showAlert("MiniMax-H3 supports at most 3 voice references (<Audio 1..3>) per clip. Deselect a voice first.", "warn");
            return;
          }}
          const usedSubjIds = new Set(kcState.selectedVoices.map((sv) => sv.targetSubjectId).filter(Boolean));
          const nextFreeSubj = selectedSubjects.find((s) => !usedSubjIds.has(s.id)) || null;
          kcState.selectedVoices.push({{
            id: voice.id,
            targetRole: nextFreeSubj ? "subject" : "narrator",
            targetSubjectId: nextFreeSubj ? nextFreeSubj.id : null,
            language: "English",
          }});
        }}
        renderKcVoices();
        updateKcApproveBar();
      }});

      const topLine = document.createElement("div");
      topLine.className = "voice-top-line";

      const left = document.createElement("div");
      left.className = "voice-left";
      const slotPill = document.createElement("span");
      slotPill.className = "voice-slot-pill";
      slotPill.textContent = isSelected ? `<Audio ${{selIdx + 1}}>` : "VOICE";

      const meta = document.createElement("div");
      meta.className = "music-meta";
      const nm = document.createElement("div");
      nm.className = "music-name";
      nm.textContent = voice.name;
      nm.title = `Click to bind/unbind, or mention @${{String(voice.name || "").replace(/\\.[^.]+$/, "")}} in a seed`;
      const durPart = Number.isFinite(Number(voice.duration_sec)) ? `${{Number(voice.duration_sec).toFixed(1)}}s · ` : "";
      const sub = document.createElement("div");
      sub.className = "music-sub";
      sub.textContent = `${{voice.format || "AUDIO"}} · ${{durPart}}${{fmtBytes(voice.size_bytes || 0)}} · @${{String(voice.name || "").replace(/\\.[^.]+$/, "")}}`;
      meta.appendChild(nm);
      meta.appendChild(sub);
      left.appendChild(slotPill);
      left.appendChild(meta);

      const actions = document.createElement("div");
      actions.style.cssText = "display:flex;gap:5px;flex-shrink:0;";
      const playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "btn-xs";
      playBtn.textContent = "▶ Play";
      playBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        if (voice.media_url && audioEl) {{
          audioEl.src = voice.media_url;
          audioEl.style.display = "block";
          audioEl.play().catch(() => {{}});
        }}
      }});
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-xs btn-ghost";
      delBtn.textContent = "×";
      delBtn.title = "Trash voice reference from Drive voices/";
      delBtn.addEventListener("click", async (ev) => {{
        ev.stopPropagation();
        try {{
          await apiFetch(`/api/files/${{encodeURIComponent(voice.id)}}`, {{ method: "DELETE" }});
          kcState.selectedVoices = kcState.selectedVoices.filter((sv) => sv.id !== voice.id);
          showAlert(`Removed voice reference "${{voice.name}}".`, "info");
          await loadKnightcoreChannel(kcState.channelId);
          loadLibrary();
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});
      actions.appendChild(playBtn);
      actions.appendChild(delBtn);

      topLine.appendChild(left);
      topLine.appendChild(actions);
      row.appendChild(topLine);

      if (isSelected && selEntry) {{
        const ctrlRow = document.createElement("div");
        ctrlRow.className = "voice-controls-row";
        ctrlRow.addEventListener("click", (ev) => ev.stopPropagation());

        const targetSel = document.createElement("select");
        targetSel.className = "voice-select";
        targetSel.setAttribute("aria-label", `Speaker target for ${{voice.name}}`);
        for (const s of selectedSubjects) {{
          const opt = document.createElement("option");
          opt.value = `subject:${{s.id}}`;
          opt.textContent = `Person ${{s.slot}} (<Subject ${{s.slot}}>) · ${{s.name}}`;
          if (selEntry.targetRole === "subject" && selEntry.targetSubjectId === s.id) opt.selected = true;
          targetSel.appendChild(opt);
        }}
        const narrOpt = document.createElement("option");
        narrOpt.value = "narrator";
        narrOpt.textContent = "Off-Screen Narrator (Voiceover)";
        if (selEntry.targetRole !== "subject" || !selEntry.targetSubjectId) narrOpt.selected = true;
        targetSel.appendChild(narrOpt);
        targetSel.addEventListener("change", () => {{
          if (targetSel.value.startsWith("subject:")) {{
            selEntry.targetRole = "subject";
            selEntry.targetSubjectId = targetSel.value.slice("subject:".length);
          }} else {{
            selEntry.targetRole = "narrator";
            selEntry.targetSubjectId = null;
          }}
        }});

        const langSel = document.createElement("select");
        langSel.className = "voice-select";
        langSel.setAttribute("aria-label", `Spoken language for ${{voice.name}}`);
        for (const lang of VOICE_LANGUAGES) {{
          const opt = document.createElement("option");
          opt.value = lang;
          opt.textContent = lang;
          if ((selEntry.language || "English") === lang) opt.selected = true;
          langSel.appendChild(opt);
        }}
        langSel.addEventListener("change", () => {{
          selEntry.language = langSel.value || "English";
        }});

        ctrlRow.appendChild(targetSel);
        ctrlRow.appendChild(langSel);
        row.appendChild(ctrlRow);
      }}

      list.appendChild(row);
    }}
    updateKcApproveBar();
  }}

  async function mutateKcSeedBank(payload) {{
    const res = await apiFetch(chApi("/seeds"), {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify(payload),
    }});
    if (res && Array.isArray(res.seed_bank)) {{
      kcState.seedBank = res.seed_bank;
      renderKcSeeds();
      renderKcAssets();
    }}
    return res;
  }}

  function renderKcSeeds() {{
    const list = $("kcSeedList");
    list.textContent = "";
    const seeds = Array.isArray(kcState.seedBank) ? kcState.seedBank : [];
    const enabledCount = seeds.filter((s) => s.enabled !== false).length;
    $("kcToggleSeedBankBtn").textContent = `${{kcState.seedDrawerOpen ? "Hide" : "Show"}} Seed Bank (${{enabledCount}}/${{seeds.length}})`;
    $("kcEmptySeedBankWarn").classList.toggle("show", seeds.length > 0 && enabledCount === 0);

    const visible = seeds.filter((s) => kcState.seedFilter === "all" || (s.tag || "custom") === kcState.seedFilter);
    if (!visible.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "font-size:11px;color:var(--text-dim);padding:6px 4px;";
      empty.textContent = seeds.length
        ? "No seeds in this filter category."
        : "This channel's Seed Bank is empty. Click + Add Seed (or Reset Defaults on knightcore).";
      list.appendChild(empty);
      return;
    }}

    visible.forEach((s) => {{
      const isEnabled = s.enabled !== false;
      const row = document.createElement("div");
      row.className = `seed-item ${{s.id === kcState.activeSeedId ? "loaded" : ""}} ${{isEnabled ? "" : "disabled"}}`;

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = isEnabled;
      cb.title = "Enable or disable seed for random draws";
      cb.addEventListener("change", async () => {{
        const nextVal = cb.checked;
        s.enabled = nextVal;
        renderKcSeeds();
        try {{
          await mutateKcSeedBank({{ action: "toggle", id: s.id, enabled: nextVal }});
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});

      const content = document.createElement("div");
      content.className = "seed-content";
      content.addEventListener("click", () => {{
        kcState.activeSeedId = s.id;
        $("kcPremiseInput").value = s.text;
        renderKcSeeds();
        renderKcAssets();
      }});

      const meta = document.createElement("div");
      meta.className = "seed-meta";
      const title = document.createElement("span");
      title.className = "seed-title";
      title.textContent = s.title || s.id;
      const tag = document.createElement("span");
      const tagKey = (s.tag || "custom").toLowerCase();
      tag.className = `seed-tag ${{tagKey}}`;
      tag.textContent = tagKey;
      meta.appendChild(title);
      meta.appendChild(tag);

      const binding = resolveSeedAssetBinding(s);
      if (binding.status === "pinned" || binding.status === "auto") {{
        const firstA = binding.assets[0];
        const sub = normalizeAssetSubfolder(firstA.asset_subfolder || (firstA.kind === "weapon" ? "weapons" : (firstA.kind === "vehicle" ? "vehicles" : "props")));
        const bEl = document.createElement("span");
        bEl.className = "seed-bind-badge";
        bEl.textContent = `${{binding.status === "pinned" ? "Pinned" : "Bound"}}: ${{sub}}/${{firstA.name}}`;
        meta.appendChild(bEl);
      }} else if (binding.status === "optional") {{
        const bEl = document.createElement("span");
        bEl.className = "seed-bind-badge optional";
        bEl.textContent = `Optional ref: ${{binding.expectedSubfolder}}/${{binding.expectedLabel}} (none uploaded)`;
        meta.appendChild(bEl);
      }}

      const txt = document.createElement("div");
      txt.className = "seed-text";
      txt.textContent = s.text;
      content.appendChild(meta);
      content.appendChild(txt);

      const actions = document.createElement("div");
      actions.className = "seed-actions";
      const pinBtn = document.createElement("button");
      pinBtn.type = "button";
      pinBtn.className = `btn-xs ${{kcState.pinningSeedId === s.id ? "btn-amber" : "btn-ghost"}}`;
      pinBtn.textContent = "Pin Asset";
      pinBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        kcState.pinningSeedId = kcState.pinningSeedId === s.id ? null : s.id;
        renderKcSeeds();
      }});
      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn-xs btn-ghost";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        kcState.editingSeedId = s.id;
        $("kcSeedTitleInput").value = s.title || "";
        $("kcSeedTagSelect").value = s.tag || "custom";
        $("kcSeedTextInput").value = s.text || "";
        $("kcSeedForm").classList.add("open");
      }});
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-xs btn-ghost";
      delBtn.textContent = "×";
      delBtn.title = "Delete seed";
      delBtn.addEventListener("click", async (ev) => {{
        ev.stopPropagation();
        try {{
          await mutateKcSeedBank({{ action: "delete", id: s.id }});
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});
      actions.appendChild(pinBtn);
      actions.appendChild(editBtn);
      actions.appendChild(delBtn);

      row.appendChild(cb);
      row.appendChild(content);
      row.appendChild(actions);

      if (kcState.pinningSeedId === s.id) {{
        const picker = document.createElement("div");
        picker.className = "seed-pin-picker";
        const pinnedList = Array.isArray(s.pinned_assets) ? s.pinned_assets : [];
        for (const pTok of pinnedList) {{
          const found = (kcState.assets || []).find((a) => a.id === pTok || a.name === pTok);
          const chip = document.createElement("span");
          chip.className = "seed-bind-badge";
          chip.textContent = found ? found.name : pTok;
          const unpinBtn = document.createElement("button");
          unpinBtn.type = "button";
          unpinBtn.className = "ref-pill-rm";
          unpinBtn.textContent = " ×";
          unpinBtn.addEventListener("click", async (ev) => {{
            ev.stopPropagation();
            try {{
              await mutateKcSeedBank({{ action: "unpin_asset", id: s.id, asset_id: pTok }});
            }} catch (err) {{
              showAlert(err.message, "error");
            }}
          }});
          chip.appendChild(unpinBtn);
          picker.appendChild(chip);
        }}

        if ((kcState.assets || []).length) {{
          const sel = document.createElement("select");
          for (const a of kcState.assets) {{
            const sub = normalizeAssetSubfolder(a.asset_subfolder || "props");
            const opt = document.createElement("option");
            opt.value = a.id;
            opt.textContent = `${{sub}}/${{a.name}}`;
            sel.appendChild(opt);
          }}
          const addPinBtn = document.createElement("button");
          addPinBtn.type = "button";
          addPinBtn.className = "btn-xs btn-amber";
          addPinBtn.textContent = "Pin";
          addPinBtn.addEventListener("click", async (ev) => {{
            ev.stopPropagation();
            try {{
              await mutateKcSeedBank({{ action: "pin_asset", id: s.id, asset_id: sel.value }});
            }} catch (err) {{
              showAlert(err.message, "error");
            }}
          }});
          picker.appendChild(sel);
          picker.appendChild(addPinBtn);
        }} else {{
          const msg = document.createElement("span");
          msg.style.color = "var(--text-muted)";
          msg.textContent = "Upload physical assets under Reference Library -> Assets to pin them here.";
          picker.appendChild(msg);
        }}
        row.appendChild(picker);
      }}

      list.appendChild(row);
    }});
  }}

  function renderKcMusic() {{
    const list = $("kcMusicList");
    list.textContent = "";
    const audioEl = $("kcAudioPreview");
    const validIds = new Set(kcState.music.map((m) => m.id));
    if (kcState.selectedMusicId && !validIds.has(kcState.selectedMusicId)) {{
      kcState.selectedMusicId = null;
    }}
    for (const track of kcState.music) {{
      const row = document.createElement("div");
      row.className = `music-row ${{kcState.selectedMusicId === track.id ? "active" : ""}}`;
      row.addEventListener("click", () => {{
        kcState.selectedMusicId = track.id;
        renderKcMusic();
        updateKcApproveBar();
      }});
      const left = document.createElement("div");
      left.className = "music-left";
      const radio = document.createElement("span");
      radio.className = "music-radio";
      const meta = document.createElement("div");
      meta.className = "music-meta";
      const nm = document.createElement("div");
      nm.className = "music-name";
      nm.textContent = track.name;
      const sub = document.createElement("div");
      sub.className = "music-sub";
      sub.textContent = `${{track.format || "AUDIO"}} · ${{fmtBytes(track.size_bytes || 0)}} · Auto 48kHz Stereo`;
      meta.appendChild(nm);
      meta.appendChild(sub);
      left.appendChild(radio);
      left.appendChild(meta);

      const actions = document.createElement("div");
      actions.style.cssText = "display:flex;gap:5px;";
      const playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "btn-xs";
      playBtn.textContent = "▶ Play";
      playBtn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        if (track.media_url) {{
          audioEl.src = track.media_url;
          audioEl.style.display = "block";
          audioEl.play().catch(() => {{}});
        }}
      }});
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-xs btn-ghost";
      delBtn.textContent = "×";
      delBtn.addEventListener("click", async (ev) => {{
        ev.stopPropagation();
        try {{
          await apiFetch(chApi(`/assets/${{encodeURIComponent(track.id)}}`), {{ method: "DELETE" }});
          showAlert(`Removed music track "${{track.name}}".`, "info");
          await loadKnightcoreChannel(kcState.channelId);
        }} catch (err) {{
          showAlert(err.message, "error");
        }}
      }});
      actions.appendChild(playBtn);
      actions.appendChild(delBtn);
      row.appendChild(left);
      row.appendChild(actions);
      list.appendChild(row);
    }}

    const noneRow = document.createElement("div");
    noneRow.className = `music-row ${{kcState.selectedMusicId === null ? "active" : ""}}`;
    noneRow.addEventListener("click", () => {{
      kcState.selectedMusicId = null;
      renderKcMusic();
      updateKcApproveBar();
    }});
    const noneSub = kcState.musicMode === "native_music_allowed"
      ? "Native model score enabled · 0.15s cut crossfade"
      : "Pure diegetic Foley & ambience · 0.15s cut crossfade";
    noneRow.innerHTML = `<div class="music-left"><span class="music-radio"></span><div class="music-meta"><div class="music-name" style="color:var(--text-dim);">No External Music Bed</div><div class="music-sub">${{noneSub}}</div></div></div>`;
    list.appendChild(noneRow);
    updateKcApproveBar();
  }}

  function renderKcColabRunner(status) {{
    const s = status && typeof status === "object" ? status : {{}};
    kcState.colabStatus = s;
    const state = String(s.state || "idle").toLowerCase();
    const badge = $("kcColabStateBadge");
    const msgEl = $("kcColabStatusMessage");
    const nbTag = $("kcColabNotebookTag");
    const urlLink = $("kcColabUrlLink");
    const driveLink = $("kcColabDriveLink");
    const stopBtn = $("kcStopColabAutorunBtn");
    const tailEl = $("kcColabOutputTail");

    const activeProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    if (nbTag) {{
      nbTag.textContent = s.notebook_name || activeProf.notebookName;
    }}
    if (badge) {{
      const cellSuffix = s.cell_total > 0 && (state === "running" || state === "completed")
        ? ` · CELL ${{s.cell_current || 0}}/${{s.cell_total}}`
        : "";
      badge.className = `colab-status-pill ${{state}}`;
      badge.textContent = `${{state.replace(/_/g, " ").toUpperCase()}}${{cellSuffix}}`;
    }}
    if (msgEl) {{
      const txt = s.error || s.message || "Ready. Click Open in Colab or Auto-Run on your draft or any episode below.";
      msgEl.className = `colab-runner-msg ${{state === "failed" ? "err" : (state === "completed" || state === "opened" ? "ok" : "")}}`.trim();
      msgEl.textContent = txt;
    }}
    const dlLink = $("kcColabDownloadLink");
    if (dlLink) {{
      if (s.download_url) {{
        dlLink.href = s.download_url;
        dlLink.style.display = "inline-flex";
      }} else {{
        dlLink.style.display = "none";
      }}
    }}
    if (urlLink) {{
      if (s.colab_url) {{
        urlLink.href = s.colab_url;
        urlLink.style.display = "inline-flex";
      }} else {{
        urlLink.style.display = "none";
      }}
    }}
    if (driveLink) {{
      const folderUrl = s.episode_folder_link || s.gcs_console_url || "";
      if (folderUrl) {{
        driveLink.href = folderUrl;
        driveLink.style.display = "inline-flex";
      }} else {{
        driveLink.style.display = "none";
      }}
    }}
    if (stopBtn) {{
      stopBtn.style.display = s.active ? "inline-flex" : "none";
      stopBtn.disabled = state === "stopping";
    }}
    if (tailEl) {{
      const out = String(s.output_tail || "").trim();
      if (out) {{
        tailEl.textContent = out;
        tailEl.classList.add("show");
        tailEl.scrollTop = tailEl.scrollHeight;
      }} else {{
        tailEl.textContent = "";
        tailEl.classList.remove("show");
      }}
    }}
    // Mirror live Colab runner state into Character Swap runner panel too
    if ($("swapColabStateBadge")) {{
      const cellSuffix = s.cell_total > 0 && (state === "running" || state === "completed")
        ? ` · CELL ${{s.cell_current || 0}}/${{s.cell_total}}`
        : "";
      $("swapColabStateBadge").className = `colab-status-pill ${{state}}`;
      $("swapColabStateBadge").textContent = `${{state.replace(/_/g, " ").toUpperCase()}}${{cellSuffix}}`;
    }}
    if ($("swapColabStatusMessage")) {{
      const txt = s.error || s.message || "Ready. Bind <Video 1> + <Picture 1> and click Publish & Open in Colab or Auto-Run.";
      $("swapColabStatusMessage").className = `colab-runner-msg ${{state === "failed" ? "err" : (state === "completed" || state === "opened" ? "ok" : "")}}`.trim();
      $("swapColabStatusMessage").textContent = txt;
    }}
    if ($("swapColabDownloadLink")) {{
      if (s.download_url) {{
        $("swapColabDownloadLink").href = s.download_url;
        $("swapColabDownloadLink").style.display = "inline-flex";
      }} else {{
        $("swapColabDownloadLink").style.display = "none";
      }}
    }}
    if ($("swapColabUrlLink")) {{
      const liveUrl = s.colab_url || swapState.channelColabUrl || "";
      if (liveUrl) {{
        $("swapColabUrlLink").href = liveUrl;
        $("swapColabUrlLink").style.display = "inline-flex";
      }} else {{
        $("swapColabUrlLink").style.display = "none";
      }}
    }}
    if ($("swapColabDriveLink")) {{
      const jlink = s.job_folder_link || s.episode_folder_link || "";
      if (jlink) {{
        $("swapColabDriveLink").href = jlink;
        $("swapColabDriveLink").style.display = "inline-flex";
      }} else {{
        $("swapColabDriveLink").style.display = "none";
      }}
    }}
    if ($("swapStopColabAutorunBtn")) {{
      $("swapStopColabAutorunBtn").style.display = s.active ? "inline-flex" : "none";
      $("swapStopColabAutorunBtn").disabled = state === "stopping";
    }}
    if ($("swapColabOutputTail")) {{
      const out = String(s.output_tail || "").trim();
      if (out) {{
        $("swapColabOutputTail").textContent = out;
        $("swapColabOutputTail").classList.add("show");
        $("swapColabOutputTail").scrollTop = $("swapColabOutputTail").scrollHeight;
      }} else {{
        $("swapColabOutputTail").textContent = "";
        $("swapColabOutputTail").classList.remove("show");
      }}
    }}
  }}

  function stopKcColabPolling() {{
    if (kcState.colabPollTimer) {{
      clearTimeout(kcState.colabPollTimer);
      kcState.colabPollTimer = null;
    }}
  }}

  async function pollKcColabStatus() {{
    stopKcColabPolling();
    try {{
      const res = await apiFetch(chApi("/colab/status"));
      const st = res && res.autorun ? res.autorun : null;
      if (st) {{
        const prevActive = Boolean(kcState.colabStatus && kcState.colabStatus.active);
        renderKcColabRunner(st);
        if (st.active) {{
          kcState.colabPollTimer = setTimeout(pollKcColabStatus, 2500);
        }} else if (prevActive && st.state === "completed") {{
          showAlert(st.message || "Colab render completed!", "success");
          await loadKnightcoreChannel(kcState.channelId);
        }} else if (prevActive && st.state === "failed") {{
          showAlert(st.error || st.message || "Colab Auto-Run failed.", "error");
        }}
      }}
    }} catch (_e) {{
      // Keep polling briefly if a transient request hiccup happened while active
      if (kcState.colabStatus && kcState.colabStatus.active) {{
        kcState.colabPollTimer = setTimeout(pollKcColabStatus, 4000);
      }}
    }}
  }}

  async function stopKcColabAutorun() {{
    const btn = $("kcStopColabAutorunBtn");
    if (btn) btn.disabled = true;
    try {{
      const res = await apiFetch(chApi("/colab/stop"), {{ method: "POST" }});
      if (res && res.autorun) renderKcColabRunner(res.autorun);
      showAlert("Stopping Colab Auto-Run session...", "info");
      pollKcColabStatus();
    }} catch (err) {{
      showAlert(err.message || "Failed to stop Colab Auto-Run.", "error");
    }}
  }}

  async function launchKcColabRun(mode, opts = {{}}) {{
    const effMode = mode === "autorun" ? "autorun" : "open_tab";
    const fromDraft = Boolean(opts.fromDraft);
    const epId = opts.episodeId || (fromDraft && kcState.draft ? kcState.draft.episode_id : "");
    const btnEl = opts.buttonEl || null;
    const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;

    if (fromDraft && !kcState.draft) {{
      showAlert("Compile a draft episode before launching Google Colab.", "error");
      return;
    }}
    if (!fromDraft && !epId) {{
      showAlert("Missing episode ID for Colab launch.", "error");
      return;
    }}

    // Open blank tab synchronously inside user click gesture so browser popup blockers never kill it
    let preopenedTab = null;
    if (effMode === "open_tab") {{
      preopenedTab = window.open("about:blank", "_blank");
      if (preopenedTab && preopenedTab.document) {{
        try {{
          preopenedTab.document.title = `Staging ${{p.notebookName}}...`;
          preopenedTab.document.body.style.cssText = "margin:0;padding:36px;background:#090a0e;color:#e2e8f0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;";
          preopenedTab.document.body.textContent = `Staging ${{p.notebookName}} (${{p.name}}) for ${{epId || "episode"}} via GCS...`;
        }} catch (_e) {{}}
      }}
    }}

    const origBtnText = btnEl ? btnEl.textContent : "";
    kcState.colabLaunching = true;
    updateKcApproveBar();
    if (btnEl) {{
      btnEl.disabled = true;
      btnEl.textContent = effMode === "autorun" ? "Starting Auto-Run..." : "Staging Notebook...";
    }}

    const runPanel = $("kcColabRunPanel");
    renderKcColabRunner({{
      active: effMode === "autorun",
      state: "launching",
      notebook_name: p.notebookName,
      episode_id: epId,
      message: fromDraft
        ? `Publishing episode.json to GCS and staging ${{p.notebookName}} (${{p.name}})...`
        : `Staging ${{p.notebookName}} (${{p.name}}) for ${{epId}} via GCS...`,
    }});
    if (runPanel && typeof runPanel.scrollIntoView === "function") {{
      runPanel.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
    }}

    try {{
      const payload = {{
        mode: effMode,
        render_profile: kcState.profileId,
        steps: p.isBaseZeroLora ? normalizeBaseStepsJS(kcState.baseSteps) : undefined,
        publish_first: fromDraft,
      }};
      if (fromDraft) {{
        syncDraftPromptsForProfile(kcState.profileId);
        syncKcDraftAssetsAndMusic();
        kcState.draft.watermark_enabled = Boolean(kcState.watermarkEnabled);
        kcState.draft.post_processing = {{
          watermark: {{ enabled: Boolean(kcState.watermarkEnabled), duration_sec: 3.0 }},
        }};
        payload.episode = kcState.draft;
      }} else {{
        payload.episode_id = epId;
      }}
      const res = await apiFetch(chApi("/colab/launch"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(payload),
      }});

      if (res && res.autorun) {{
        const runnerPayload = Object.assign({{}}, res.autorun);
        if (!runnerPayload.download_url && (res.download_url || (res.staged && res.staged.download_url))) {{
          runnerPayload.download_url = res.download_url || res.staged.download_url;
        }}
        renderKcColabRunner(runnerPayload);
      }}

      if (effMode === "open_tab") {{
        const colabUrl = (res && res.colab_url) || (res && res.staged && res.staged.colab_url) || "";
        if (colabUrl) {{
          if (preopenedTab && !preopenedTab.closed) {{
            preopenedTab.location.href = colabUrl;
          }} else {{
            window.open(colabUrl, "_blank", "noopener,noreferrer");
          }}
        }} else if (preopenedTab && !preopenedTab.closed) {{
          preopenedTab.close();
        }}
        showAlert(
          `Synced ${{res.notebook_name || p.notebookName}} (${{p.name}}) for ${{res.episode_id || epId}} to Google Drive and opened in Colab!`,
          "success"
        );
      }} else {{
        showAlert(`Started Colab Auto-Run with ${{res.notebook_name || p.notebookName}} (${{p.name}}) for ${{res.episode_id || epId}}.`, "success");
        pollKcColabStatus();
      }}

      if (fromDraft) {{
        await loadKnightcoreChannel(kcState.channelId);
      }}
    }} catch (err) {{
      if (preopenedTab && !preopenedTab.closed) {{
        preopenedTab.close();
      }}
      const errMsg = (err && err.message) ? err.message : "Failed to launch Google Colab run.";
      const errDetails = (err && err.payload && err.payload.details) || {{}};
      if (err && err.code === "DRIVE_AUTH_REQUIRED") {{
        for (const btnId of ["kcConnectDriveColabBtn", "swapConnectDriveColabBtn", "batchConnectDriveColabBtn"]) {{
          if ($(btnId)) $(btnId).style.display = "inline-flex";
        }}
      }}
      renderKcColabRunner({{
        active: false,
        state: "failed",
        notebook_name: errDetails.notebook_name || p.notebookName,
        episode_id: errDetails.episode_id || epId,
        download_url: errDetails.download_url || "",
        episode_folder_link: errDetails.episode_folder_link || "",
        error: errMsg,
        message: `Launch failed: ${{errMsg}}`,
      }});
      showAlert(errMsg, "error");
      if (fromDraft && errDetails.published) {{
        await loadKnightcoreChannel(kcState.channelId);
      }}
    }} finally {{
      kcState.colabLaunching = false;
      if (btnEl) {{
        btnEl.disabled = false;
        btnEl.textContent = origBtnText;
      }}
      updateKcApproveBar();
    }}
  }}

  function buildFeedCurationBar(opts) {{
    const cid = opts.channelId || kcState.channelId || "knightcore";
    const vid = opts.videoId || "";
    const vkind = opts.videoKind || "scene";
    let isHidden = Boolean(opts.hidden);
    let curTags = Array.isArray(opts.tags) ? opts.tags.slice() : [];

    const bar = document.createElement("div");
    bar.className = "curation-bar";

    const left = document.createElement("div");
    left.className = "curation-left";

    const visBtn = document.createElement("button");
    visBtn.type = "button";
    const syncVisBtn = () => {{
      visBtn.className = `btn-xs curation-vis-btn ${{isHidden ? "hidden" : "visible"}}`;
      visBtn.textContent = isHidden ? "Hidden (Feed OFF)" : "Visible (Feed ON)";
      visBtn.title = "Toggle public catalog visibility in feeds/catalog.json";
    }};
    syncVisBtn();
    visBtn.addEventListener("click", async () => {{
      visBtn.disabled = true;
      try {{
        const nextHidden = !isHidden;
        const res = await apiFetch(`/api/channels/${{encodeURIComponent(cid)}}/videos/${{encodeURIComponent(vid)}}/visibility`, {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ hidden: nextHidden, video_kind: vkind }}),
        }});
        isHidden = Boolean(res && res.hidden !== undefined ? res.hidden : nextHidden);
        syncVisBtn();
        showAlert(`${{vid}} is now ${{isHidden ? "Hidden from" : "Visible in"}} public catalog.`, "success");
        if (typeof opts.onMutated === "function") opts.onMutated({{ hidden: isHidden, tags: curTags }});
      }} catch (err) {{
        showAlert(err.message || "Failed to update visibility.", "error");
      }} finally {{
        visBtn.disabled = false;
      }}
    }});
    left.appendChild(visBtn);

    const chipsWrap = document.createElement("span");
    chipsWrap.style.cssText = "display:inline-flex;flex-wrap:wrap;gap:4px;align-items:center;";
    const renderTagChips = () => {{
      chipsWrap.textContent = "";
      for (const t of curTags) {{
        const ch = document.createElement("span");
        ch.className = "curation-tag-chip";
        ch.textContent = `#${{t}}`;
        chipsWrap.appendChild(ch);
      }}
    }};
    renderTagChips();
    left.appendChild(chipsWrap);

    const tagIn = document.createElement("input");
    tagIn.type = "text";
    tagIn.className = "curation-tag-input";
    tagIn.placeholder = "tags (comma-separated)";
    tagIn.value = curTags.join(", ");
    tagIn.setAttribute("aria-label", `Tags for ${{vid}}`);
    left.appendChild(tagIn);

    const saveTagsBtn = document.createElement("button");
    saveTagsBtn.type = "button";
    saveTagsBtn.className = "btn-xs btn-blue";
    saveTagsBtn.textContent = "Save Tags";
    saveTagsBtn.addEventListener("click", async () => {{
      saveTagsBtn.disabled = true;
      const parsed = tagIn.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      try {{
        const res = await apiFetch(`/api/channels/${{encodeURIComponent(cid)}}/videos/${{encodeURIComponent(vid)}}/tags`, {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ tags: parsed, video_kind: vkind }}),
        }});
        curTags = Array.isArray(res && res.tags) ? res.tags : parsed;
        tagIn.value = curTags.join(", ");
        renderTagChips();
        showAlert(`Saved ${{curTags.length}} tag(s) for ${{vid}} in GCS catalog.`, "success");
        if (typeof opts.onMutated === "function") opts.onMutated({{ hidden: isHidden, tags: curTags }});
      }} catch (err) {{
        showAlert(err.message || "Failed to save tags.", "error");
      }} finally {{
        saveTagsBtn.disabled = false;
      }}
    }});
    left.appendChild(saveTagsBtn);

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn-xs btn-danger";
    delBtn.textContent = "Delete Video";
    delBtn.title = "Permanently delete this video from GCS and remove it from feeds/catalog.json";
    delBtn.addEventListener("click", async () => {{
      if (!window.confirm(`Permanently delete "${{vid}}" and remove it from feeds/catalog.json?`)) return;
      delBtn.disabled = true;
      try {{
        await apiFetch(`/api/channels/${{encodeURIComponent(cid)}}/videos/${{encodeURIComponent(vid)}}?video_kind=${{encodeURIComponent(vkind)}}`, {{
          method: "DELETE",
        }});
        showAlert(`Deleted "${{vid}}" from GCS and feed catalog.`, "info");
        await loadKnightcoreChannel(cid);
      }} catch (err) {{
        showAlert(err.message || "Failed to delete video.", "error");
        delBtn.disabled = false;
      }}
    }});

    bar.appendChild(left);
    bar.appendChild(delBtn);
    return bar;
  }}

  function renderKcEpisodes() {{
    const el = $("kcEpisodesList");
    const cid = kcState.channelId || "knightcore";
    const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    if (!kcState.episodes.length) {{
      el.textContent = `No published ${{cid}} episodes in GCS yet.`;
      return;
    }}
    el.textContent = "";
    for (const ep of kcState.episodes.slice(0, 12)) {{
      const wrap = document.createElement("div");
      wrap.className = "ep-card-wrap";

      const row = document.createElement("div");
      row.className = "ep-row";

      const info = document.createElement("span");
      const strong = document.createElement("strong");
      strong.textContent = ep.episode_id || "episode";
      info.appendChild(strong);
      const clipsCount = ep.rendered_clip_count || 0;
      const masterLbl = ep.has_master ? "READY" : "pending";
      const arSuffix = ep.aspect_ratio ? ` · ${{ep.aspect_ratio}}` : "";
      const webSuffix = ep.has_web_video ? " · Web MP4 OK" : "";
      info.appendChild(document.createTextNode(` · clips: ${{clipsCount}} · master: ${{masterLbl}}${{arSuffix}}${{webSuffix}}`));
      row.appendChild(info);

      const actions = document.createElement("div");
      actions.className = "ep-row-actions";

      const openColabBtn = document.createElement("button");
      openColabBtn.type = "button";
      openColabBtn.className = "btn-xs btn-colab";
      openColabBtn.textContent = `Open in Colab (${{p.name}}) ↗`;
      openColabBtn.title = `Stage ${{p.notebookName}} for ${{ep.episode_id}} and open in a new Colab tab`;
      openColabBtn.addEventListener("click", () => {{
        launchKcColabRun("open_tab", {{ episodeId: ep.episode_id, fromDraft: false, buttonEl: openColabBtn }});
      }});
      actions.appendChild(openColabBtn);

      const autoRunBtn = document.createElement("button");
      autoRunBtn.type = "button";
      autoRunBtn.className = "btn-xs btn-autorun";
      autoRunBtn.textContent = "Auto-Run ▶";
      autoRunBtn.title = `Launch automated Colab run for ${{ep.episode_id}} with ${{p.notebookName}}`;
      autoRunBtn.addEventListener("click", () => {{
        launchKcColabRun("autorun", {{ episodeId: ep.episode_id, fromDraft: false, buttonEl: autoRunBtn }});
      }});
      actions.appendChild(autoRunBtn);

      const qEpBtn = document.createElement("button");
      qEpBtn.type = "button";
      qEpBtn.className = "btn-xs btn-batch-queue";
      qEpBtn.textContent = "+ Queue";
      qEpBtn.title = `Add published episode ${{ep.episode_id}} to FIFO Batch Queue`;
      qEpBtn.addEventListener("click", () => {{
        enqueueKcEpisodeToBatch({{ episodeId: ep.episode_id, fromDraft: false, buttonEl: qEpBtn }});
      }});
      actions.appendChild(qEpBtn);

      if (ep.notebook_download_url) {{
        const dlA = document.createElement("a");
        dlA.href = ep.notebook_download_url;
        dlA.download = ep.notebook_name || p.notebookName;
        dlA.className = "btn-xs btn-blue";
        dlA.style.textDecoration = "none";
        dlA.textContent = ".ipynb ↓";
        actions.appendChild(dlA);
      }}

      if (ep.has_master && (ep.master_object_path || ep.master_file_id)) {{
        const wmBtn = document.createElement("button");
        wmBtn.type = "button";
        wmBtn.className = "btn-xs";
        wmBtn.textContent = ep.has_watermarked_master ? "Re-Watermark 3s" : "Watermark 3s";
        wmBtn.title = `Apply 3s PLATODOOM CRT watermark on demand to ${{ep.master_name || "master MP4"}} (saves non-destructive _watermarked.mp4 in GCS)`;
        wmBtn.addEventListener("click", () => {{
          triggerQuickOnDemandWatermark({{
            file_id: ep.master_file_id || ep.master_object_path,
            object_path: ep.master_object_path || "",
            name: ep.master_name || `master_${{ep.episode_id}}.mp4`,
            channel_id: cid,
            channel_title: kcState.displayTitle || cid,
            video_id: ep.episode_id,
            video_kind: "scene",
            source_kind: "episode",
          }});
        }});
        actions.appendChild(wmBtn);
      }}

      if (ep.watermarked_web_view_link) {{
        const wa = document.createElement("a");
        wa.href = ep.watermarked_web_view_link;
        wa.target = "_blank";
        wa.rel = "noopener noreferrer";
        wa.textContent = "Watermarked ↗";
        wa.style.cssText = "color:#86efac;margin-left:4px;";
        actions.appendChild(wa);
      }}

      if (ep.gcs_console_url || ep.web_view_link) {{
        const a = document.createElement("a");
        a.href = ep.gcs_console_url || ep.web_view_link;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = "GCS ↗";
        a.style.cssText = "color:#fca5a5;margin-left:4px;";
        actions.appendChild(a);
      }}

      row.appendChild(actions);
      wrap.appendChild(row);

      if (ep.has_master || ep.has_web_video || ep.video_meta) {{
        wrap.appendChild(buildFeedCurationBar({{
          channelId: cid,
          videoId: ep.episode_id,
          videoKind: "scene",
          hidden: Boolean(ep.hidden),
          tags: Array.isArray(ep.tags) ? ep.tags : [],
          hasVideo: Boolean(ep.has_master || ep.has_web_video),
          onMutated: (patch) => {{
            ep.hidden = patch.hidden;
            ep.tags = patch.tags;
          }},
        }}));
      }}

      el.appendChild(wrap);
    }}
  }}

  function parseRef2vaSections(promptText) {{
    const txt = String(promptText || "");
    const found = [];
    for (const h of REF2VA_HEADERS) {{
      const re = new RegExp(`(^|\\\\n)\\\\s*${{h.replace(":", "\\\\:")}}`, "g");
      const m = re.exec(txt);
      if (!m) return null;
      const start = m.index + (m[1] ? m[1].length : 0);
      found.push({{ header: h, start, bodyStart: start + m[0].length - (m[1] ? m[1].length : 0) }});
    }}
    for (let i = 1; i < found.length; i++) {{
      if (found[i].start <= found[i - 1].start) return null;
    }}
    const sections = {{}};
    for (let i = 0; i < found.length; i++) {{
      const end = i + 1 < found.length ? found[i + 1].start : txt.length;
      const key = found[i].header.slice(0, -1);
      sections[key] = txt.slice(found[i].bodyStart, end).trim();
    }}
    return sections;
  }}

  function checkRef2vaTechnicalGuards(clip) {{
    const promptText = String((clip && clip.prompt) || "");
    const refs = Array.isArray(clip && clip.references) ? clip.references : [];
    const vrefs = Array.isArray(clip && clip.voice_references) ? clip.voice_references : [];
    const K = refs.length;
    const M = vrefs.length;
    const isStructured = /^subject_definitions:/i.test(promptText.trim());
    const sections = isStructured ? parseRef2vaSections(promptText) : null;
    const headersOk = !isStructured || Boolean(sections && Object.values(sections).every((v) => v.length > 0));

    let outOfRange = 0;
    const checkRange = (re, maxN) => {{
      let m;
      while ((m = re.exec(promptText)) !== null) {{
        const idx = parseInt(m[1], 10);
        if (!Number.isFinite(idx) || idx < 1 || idx > maxN) outOfRange++;
      }}
    }};
    checkRange(/<Picture\\s+(\\d+)>/g, K);
    checkRange(/<Subject\\s+(\\d+)>/g, K);

    let audioOutOfRange = 0;
    let am;
    const audioRe = /<Audio\\s+(\\d+)>/g;
    while ((am = audioRe.exec(promptText)) !== null) {{
      const idx = parseInt(am[1], 10);
      if (!Number.isFinite(idx) || idx < 1 || idx > M) audioOutOfRange++;
    }}

    let ghostCount = 0;
    const sdText = sections ? sections.subject_definitions : promptText;
    const sumText = sections ? sections.summary : promptText;
    const retText = sections ? sections.retention_analysis : promptText;
    const bodyText = sections ? `${{sections.summary}}\\n${{sections.detailed_description}}` : promptText;
    for (let slot = 1; slot <= K; slot++) {{
      const boundInDefs = sdText.includes(`<Picture ${{slot}}>`) && (!sections || sdText.includes(`<Subject ${{slot}}>`));
      const citedInBody = bodyText.includes(`<Subject ${{slot}}>`) || bodyText.includes(`<Picture ${{slot}}>`);
      if (!boundInDefs || !citedInBody) ghostCount++;
    }}

    let audioGhostCount = 0;
    for (let aslot = 1; aslot <= M; aslot++) {{
      const tok = `<Audio ${{aslot}}>`;
      const inDefs = sdText.includes(tok);
      const inRet = !sections || retText.includes(tok);
      const inBody = bodyText.includes(tok);
      if (!inDefs || !inRet || !inBody) audioGhostCount++;
    }}

    const audioPrefixMissing = M >= 1 && Boolean(sections) && !/audio\\s+reference/i.test(sumText);
    const audioRetentionError = Boolean(sections) && (
      (M >= 1 && /<Audio\\s+\\d+>[^\\n]*\\bfully_copy\\b/i.test(retText)) ||
      /\\(S[1-9]\\d*\\)/i.test(retText)
    );

    const effDialMode = effectiveKcDialogueMode(clip);
    const dialogueViolation = effDialMode === "non_verbal_only" && DIALOGUE_TAG_RE.test(promptText);
    const curProfile = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    const isRealismOff = !curProfile.loraOn;
    const turboViolation = isRealismOff && REALISM_TOKEN_RE.test(promptText);
    const refsValid = K >= 1 && K <= 9 && (K + M) <= 12 && ghostCount === 0 && outOfRange === 0;
    const voicesValid = M <= 3 && (K + M) <= 12 && audioGhostCount === 0 && audioOutOfRange === 0 && !audioPrefixMissing && !audioRetentionError;
    return {{
      headersOk,
      refCount: K,
      voiceCount: M,
      ghostCount,
      outOfRange,
      audioGhostCount,
      audioOutOfRange,
      audioPrefixMissing,
      audioRetentionError,
      refsValid,
      voicesValid,
      dialogueViolation,
      turboViolation,
      allOk: headersOk && refsValid && voicesValid && !dialogueViolation && !turboViolation,
    }};
  }}

  function updateClipGuardChips(guardsEl, clip) {{
    if (!guardsEl) return;
    guardsEl.textContent = "";
    const g = checkRef2vaTechnicalGuards(clip);

    const refChip = document.createElement("span");
    refChip.className = g.refsValid ? "guard-ok" : "guard-err";
    if (g.outOfRange > 0) {{
      refChip.textContent = `Refs ${{g.refCount}} / 9 · ${{g.outOfRange}} Out-of-Range`;
    }} else if (g.refCount + g.voiceCount > 12) {{
      refChip.textContent = `Mixed Refs ${{g.refCount + g.voiceCount}} / 12 OVER LIMIT`;
    }} else {{
      refChip.textContent = `Refs ${{g.refCount}} / 9 · ${{g.ghostCount}} Ghost`;
    }}
    guardsEl.appendChild(refChip);

    if (g.voiceCount > 0 || g.audioOutOfRange > 0) {{
      const vChip = document.createElement("span");
      vChip.className = g.voicesValid ? "guard-ok" : "guard-err";
      if (g.audioOutOfRange > 0) {{
        vChip.textContent = `Voices ${{g.voiceCount}}/3 · ${{g.audioOutOfRange}} Out-of-Range`;
      }} else if (g.audioRetentionError) {{
        vChip.textContent = `Voices ${{g.voiceCount}}/3 · Retention Syntax Error`;
      }} else if (g.audioPrefixMissing) {{
        vChip.textContent = `Voices ${{g.voiceCount}}/3 · Missing [audio reference]`;
      }} else {{
        vChip.textContent = `Voices ${{g.voiceCount}}/3 · ${{g.audioGhostCount}} Ghost`;
      }}
      guardsEl.appendChild(vChip);
    }}

    if (!g.headersOk) {{
      const hdrChip = document.createElement("span");
      hdrChip.className = "guard-err";
      hdrChip.textContent = "6 Ref2VA Headers Required";
      guardsEl.appendChild(hdrChip);
    }}

    const modeChip = document.createElement("span");
    const dialOn = effectiveKcDialogueMode(clip) === "dialogue_allowed";
    const nativeMusic = kcState.musicMode === "native_music_allowed";
    if (g.dialogueViolation) {{
      modeChip.className = "guard-err";
      modeChip.textContent = "Dialogue <d> Violation (OFF)";
    }} else {{
      modeChip.className = "guard-mode";
      const dialText = dialOn
        ? (kcState.dialogueMode === "non_verbal_only" && g.voiceCount > 0 ? "Dialogue ON (Voice)" : "Dialogue ON")
        : "Dialogue OFF";
      modeChip.textContent = `${{dialText}} · ${{nativeMusic ? "Native Music" : "External Bed"}}`;
    }}
    guardsEl.appendChild(modeChip);

    if (g.turboViolation) {{
      const turboChip = document.createElement("span");
      turboChip.className = "guard-err";
      const curP = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      turboChip.textContent = curP.isBaseZeroLora ? "Zero-LoRA Guard: Remove r34l1sm" : "Turbo Guard: Remove r34l1sm";
      guardsEl.appendChild(turboChip);
    }}
  }}

  function recompactClipReferencesAndPrompt(clip) {{
    if (!clip || !Array.isArray(clip.references)) return;
    const oldSlotById = new Map();
    const oldSlotToId = new Map();
    clip.references.forEach((r, idx) => {{
      const oldSlot = Number(r.picture_slot || (idx + 1));
      if (r.drive_file_id) {{
        oldSlotById.set(r.drive_file_id, oldSlot);
        oldSlotToId.set(oldSlot, r.drive_file_id);
      }}
    }});
    const rank = (k) => (k === "person" ? 0 : (k === "set" ? 2 : (k === "style" ? 3 : 1)));
    clip.references.sort((a, b) => rank(a.kind) - rank(b.kind));
    const newSlotById = new Map();
    const newSlotByOldSlot = new Map();
    const oldSlotByNewSlot = new Map();
    clip.references.forEach((r, idx) => {{
      const newSlot = idx + 1;
      const prev = r.drive_file_id ? oldSlotById.get(r.drive_file_id) : Number(r.picture_slot || 0);
      if (r.drive_file_id) {{
        newSlotById.set(r.drive_file_id, newSlot);
      }}
      if (prev) {{
        newSlotByOldSlot.set(prev, newSlot);
        oldSlotByNewSlot.set(newSlot, prev);
      }}
      r.picture_slot = newSlot;
    }});

    const vrefs = Array.isArray(clip.voice_references) ? clip.voice_references : [];
    const personSlotSet = new Set(
      clip.references.filter((r) => (r.kind || "person") === "person").map((r) => r.picture_slot)
    );
    vrefs.forEach((v, idx) => {{
      v.audio_slot = idx + 1;
      v.speaker_tag = `S${{idx + 1}}`;
      v.language = v.language || "English";
      if (v.target_role === "subject") {{
        let resolvedSlot = null;
        if (v.target_subject_id && newSlotById.has(v.target_subject_id)) {{
          resolvedSlot = newSlotById.get(v.target_subject_id);
        }} else if (v.target_subject_slot && newSlotByOldSlot.has(Number(v.target_subject_slot))) {{
          resolvedSlot = newSlotByOldSlot.get(Number(v.target_subject_slot));
        }} else if (v.target_subject_slot && personSlotSet.has(Number(v.target_subject_slot))) {{
          resolvedSlot = Number(v.target_subject_slot);
        }}
        if (resolvedSlot && personSlotSet.has(resolvedSlot)) {{
          v.target_subject_slot = resolvedSlot;
        }} else {{
          v.target_role = "narrator";
          v.target_subject_slot = null;
          v.target_subject_id = null;
        }}
      }} else {{
        v.target_role = "narrator";
        v.target_subject_slot = null;
      }}
    }});

    const sections = parseRef2vaSections(clip.prompt || "");
    if (!sections) return;
    // Preserve existing LLM-authored definitions and retention explanations for surviving refs
    const prevSdBySlot = new Map();
    const prevRetBySlot = new Map();
    for (const ln of String(sections.subject_definitions || "").split(/\\r?\\n/)) {{
      const trimmed = ln.trim();
      const m = trimmed.match(/^<Subject\\s+(\\d+)>/i);
      if (m) prevSdBySlot.set(parseInt(m[1], 10), trimmed);
    }}
    for (const ln of String(sections.retention_analysis || "").split(/\\r?\\n/)) {{
      const trimmed = ln.trim();
      const m = trimmed.match(/^<Subject\\s+(\\d+)>/i);
      if (m) prevRetBySlot.set(parseInt(m[1], 10), trimmed);
    }}
    const effStyle = getActiveEpisodeVisualStyleJS();
    const sdLines = [];
    const retLines = [];
    clip.references.forEach((r, idx) => {{
      const slot = idx + 1;
      const oldSlot = oldSlotByNewSlot.get(slot);
      const k = String(r.kind || "prop").toLowerCase();
      if (oldSlot && prevSdBySlot.has(oldSlot)) {{
        const remappedSd = prevSdBySlot.get(oldSlot)
          .replace(new RegExp(`<Subject\\\\s+${{oldSlot}}>`, "gi"), `<Subject ${{slot}}>`)
          .replace(new RegExp(`<Picture\\\\s+${{oldSlot}}>`, "gi"), `<Picture ${{slot}}>`);
        sdLines.push(remappedSd);
      }} else if (k === "person") {{
        sdLines.push(`<Subject ${{slot}}> is the person in <Picture ${{slot}}>.`);
      }} else if (k === "set") {{
        sdLines.push(`<Subject ${{slot}}> is the environment in <Picture ${{slot}}>.`);
      }} else if (k === "style") {{
        const lbl = r.asset_label || r.label || String(r.drive_name || "visual style").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
        sdLines.push(`<Subject ${{slot}}> is the visual style reference (${{lbl}}) in <Picture ${{slot}}>.`);
      }} else {{
        const lbl = r.asset_label || r.label || String(r.drive_name || "object").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
        sdLines.push(`<Subject ${{slot}}> is the ${{k}} (${{lbl}}) in <Picture ${{slot}}>.`);
      }}

      if (oldSlot && prevRetBySlot.has(oldSlot)) {{
        const remappedRet = prevRetBySlot.get(oldSlot)
          .replace(new RegExp(`<Subject\\\\s+${{oldSlot}}>`, "gi"), `<Subject ${{slot}}>`)
          .replace(new RegExp(`<Picture\\\\s+${{oldSlot}}>`, "gi"), `<Picture ${{slot}}>`);
        retLines.push(remappedRet);
      }} else if (k === "style") {{
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): attribute_transfer - its rendering style, color palette, shading, and surface texture govern the entire scene while its literal composition is not copied.`);
      }} else if (k === "set") {{
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): partially_preserved - its architectural layout and spatial staging anchor the setting while rendering and lighting adapt to the target visual style.`);
      }} else if (effStyle.is_stylized && !resolveEffectiveClipProvenanceJS(r, effStyle).keep_as_is) {{
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): partially_preserved - its core identity, silhouette, and recognizable design are preserved while its surface materials and shading are restyled into the target visual style.`);
      }} else {{
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): fully_preserved - its appearance, clothing, and recognizable silhouette are preserved consistently across the shot.`);
      }}
    }});
    vrefs.forEach((v, idx) => {{
      const aslot = idx + 1;
      const stag = v.speaker_tag || `S${{aslot}}`;
      const lang = v.language || "English";
      if (v.target_role === "subject" && v.target_subject_slot) {{
        sdLines.push(`<Audio ${{aslot}}> is the voice-timbre reference for <Subject ${{v.target_subject_slot}}> (${{stag}}), containing a spoken ${{lang}} vocal layer.`);
        retLines.push(`<Audio ${{aslot}}>: reference - its vocal timbre and delivery guide the spoken dialogue of <Subject ${{v.target_subject_slot}}> without copying the original signal.`);
      }} else {{
        sdLines.push(`<Audio ${{aslot}}> is the voice-timbre reference for the off-screen narrator (${{stag}}), containing a spoken ${{lang}} vocal layer.`);
        retLines.push(`<Audio ${{aslot}}>: reference - its vocal timbre and delivery guide the off-screen narrator voiceover without copying the original signal.`);
      }}
    }});

    // Keep summary [reference generation] / [reference generation + audio reference] prefix synced
    let summaryText = String(sections.summary || "").trim();
    const expectedPrefix = vrefs.length > 0 ? "[reference generation + audio reference]" : "[reference generation]";
    if (/^\\[reference generation[^\\]]*\\]/i.test(summaryText)) {{
      summaryText = summaryText.replace(/^\\[reference generation[^\\]]*\\]/i, expectedPrefix);
    }} else {{
      summaryText = `${{expectedPrefix}} ${{summaryText}}`.trim();
    }}

    // Ensure every attached <Audio j> is cited in detailed_description or summary so zero ghost audio refs exist
    let detailText = String(sections.detailed_description || "").trim();
    const combinedBody = `${{summaryText}}\\n${{detailText}}`;
    const missingAudioNotes = [];
    vrefs.forEach((v, idx) => {{
      const aslot = idx + 1;
      const stag = v.speaker_tag || `S${{aslot}}`;
      const lang = v.language || "English";
      const tok = `<Audio ${{aslot}}>`;
      if (!combinedBody.includes(tok)) {{
        if (v.target_role === "subject" && v.target_subject_slot) {{
          missingAudioNotes.push(`<Subject ${{v.target_subject_slot}}> (${{stag}}), using the voice timbre referenced from ${{tok}}, speaks in ${{lang}}: <d>[${{lang}}] Speak clearly in character here.</d>`);
        }} else {{
          missingAudioNotes.push(`The off-screen narrator (${{stag}}), using the voice timbre referenced from ${{tok}}, speaks in an off-screen voiceover: <d>[${{lang}}] Narrate the moment clearly here.</d>`);
        }}
      }}
    }});
    if (missingAudioNotes.length) {{
      detailText = `${{detailText}}\\n${{missingAudioNotes.join(" ")}}`.trim();
    }}

    clip.prompt = [
      `subject_definitions:\\n${{sdLines.join("\\n")}}`,
      `summary:\\n${{summaryText}}`,
      `retention_analysis:\\n${{retLines.join("\\n")}}`,
      `detailed_description:\\n${{detailText}}`,
      `overall_soundscape:\\n${{sections.overall_soundscape}}`,
      `non_diegetic_music:\\n${{sections.non_diegetic_music}}`,
    ].join("\\n\\n");
  }}

  function renderKcDraft() {{
    const strip = $("kcArcStrip");
    const premStrip = $("kcFullPremiseStrip");
    const list = $("kcClipList");
    strip.textContent = "";
    list.textContent = "";
    if (premStrip) {{
      premStrip.textContent = "";
      premStrip.classList.remove("show");
    }}
    const draft = kcState.draft;
    const warnBanner = $("kcColabWallClockWarn");
    if (!draft || !Array.isArray(draft.clips) || !draft.clips.length) {{
      if (warnBanner) warnBanner.style.display = "none";
      $("kcDraftEpisodeId").textContent = "No draft compiled yet";
      $("kcDraftHealthBadge").className = "meta-chip accent-blue";
      $("kcDraftHealthBadge").textContent = "6-Section Ref2VA · 100% Bijection · 0 Ghost Refs";
      list.innerHTML = `<div class="empty-state"><h3>Compile or Author a 1&ndash;24 Clip Ref2VA Episode</h3><p>Use <strong>Custom Clip Builder</strong> to author 1&ndash;24 independent clips directly, or <strong>Seed Bank Montage</strong> to generate a multi-clip montage from GCS <code>refs/</code>.</p></div>`;
      updateKcApproveBar();
      return;
    }}

    if (warnBanner) {{
      if (draft.clips.length > 8) {{
        const estTurboMin = Math.max(1, Math.round(draft.clips.length * 0.85));
        const estHeroMin = Math.round(draft.clips.length * 11);
        warnBanner.textContent = `Colab Runtime Advisory (${{draft.clips.length}} clips): Est. ~${{estTurboMin}}m in 8-Step Turbo or ~${{estHeroMin}}m in 30-Step Hero. Resume checkpoints in GCS are enabled automatically per clip.`;
        warnBanner.style.display = "block";
      }} else {{
        warnBanner.style.display = "none";
      }}
    }}

    const draftAr = normalizeAspectRatioJS((draft.video_spec && draft.video_spec.aspect_ratio) || kcState.aspectRatio);
    const draftArp = KC_ASPECT_PRESETS[draftAr];
    const draftW = (draft.video_spec && Number(draft.video_spec.width)) || draftArp.width;
    const draftH = (draft.video_spec && Number(draft.video_spec.height)) || draftArp.height;
    const draftTurboW = (draft.video_spec && Number(draft.video_spec.draft_width)) || draftArp.draft_width;
    const draftTurboH = (draft.video_spec && Number(draft.video_spec.draft_height)) || draftArp.draft_height;

    let totalSec = 0;
    let allClipsHealthy = true;
    const activeProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    const isRealismOn = Boolean(activeProf.loraOn);
    const isBaseZeroLora = Boolean(activeProf.isBaseZeroLora);
    const effStyleForDraft = getActiveEpisodeVisualStyleJS();
    draft.clips.forEach((c) => {{
      const cf = Number(c.num_frames || 124);
      const cd = Number(c.duration_sec || kcDurationForFrames(cf));
      c.num_frames = cf;
      c.duration_sec = cd;
      if (effectiveKcDialogueMode(c) === "non_verbal_only") {{
        c.spoken_dialogue = "";
        c.spoken_word_count = 0;
      }}
      totalSec += cd;
      if (!checkRef2vaTechnicalGuards(c).allOk) allClipsHealthy = false;
    }});
    $("kcDraftEpisodeId").textContent = draft.episode_id || "draft";
    $("kcDraftHealthBadge").className = allClipsHealthy ? "meta-chip accent-green" : "meta-chip accent-amber";
    $("kcDraftHealthBadge").textContent = allClipsHealthy
      ? `6 Headers OK · 100% Bijection · 0 Ghost Refs · ${{totalSec.toFixed(1)}}s`
      : `Review Ref2VA Technical Guards · ${{draft.clip_count}} clips (${{totalSec.toFixed(1)}}s)`;

    if (premStrip && draft.premise) {{
      const lbl = document.createElement("strong");
      lbl.textContent = `Active Premise (${{draft.premise.length}} chars): `;
      premStrip.appendChild(lbl);
      premStrip.appendChild(document.createTextNode(draft.premise));
      premStrip.classList.add("show");
    }}

    let cursorSec = 0;
    draft.clips.forEach((clip, clipArrIdx) => {{
      const cFrames = Number(clip.num_frames || 124);
      const cDur = Number(clip.duration_sec || kcDurationForFrames(cFrames));
      const startSec = cursorSec;
      const endSec = startSec + cDur;
      cursorSec = endSec;
      const isExt = cFrames >= 90;
      const clipNumStr = String(clip.clip_index || (clipArrIdx + 1)).padStart(2, "0");

      const seg = document.createElement("div");
      seg.className = "arc-seg";
      seg.style.flex = `${{cFrames}} 1 0`;
      seg.style.minWidth = "0";
      const segTop = document.createElement("div");
      segTop.className = "arc-seg-top";
      const segLbl = document.createElement("span");
      segLbl.textContent = `C${{clipNumStr}} · ${{cDur.toFixed(1)}}s`;
      const segF = document.createElement("span");
      segF.className = `arc-seg-f ${{isExt ? "ext" : ""}}`;
      segF.textContent = `${{cFrames}}f`;
      segTop.appendChild(segLbl);
      segTop.appendChild(segF);

      const segRole = document.createElement("div");
      segRole.className = "arc-seg-role";
      segRole.textContent = clip.seed_id || clip.beat_role || (`Clip ${{clip.clip_index}}`);
      const segSub = document.createElement("div");
      segSub.className = "arc-seg-cam";
      const vCnt = (clip.voice_references || []).length;
      segSub.textContent = vCnt > 0
        ? `${{(clip.references || []).length}} img · ${{vCnt}} voice · Ref2VA`
        : `${{(clip.references || []).length}} ref(s) · 6-Section Ref2VA`;
      const segMeter = document.createElement("div");
      segMeter.className = "arc-meter";
      const segFill = document.createElement("div");
      segFill.className = `arc-meter-fill ${{isExt ? "ext" : ""}}`;
      segFill.style.width = "100%";
      segMeter.appendChild(segFill);

      seg.appendChild(segTop);
      seg.appendChild(segRole);
      seg.appendChild(segSub);
      seg.appendChild(segMeter);
      strip.appendChild(seg);

      const card = document.createElement("article");
      card.className = "clip-card";

      const head = document.createElement("div");
      head.className = "clip-card-head";
      const headLeft = document.createElement("div");
      headLeft.className = "clip-head-left";
      const numSpan = document.createElement("span");
      numSpan.className = "clip-num";
      numSpan.textContent = `CLIP ${{clipNumStr}}`;
      const tcSpan = document.createElement("span");
      tcSpan.className = "clip-tc";
      tcSpan.textContent = `${{startSec.toFixed(2)}}s → ${{endSec.toFixed(2)}}s`;

      const frameSel = document.createElement("select");
      frameSel.className = `clip-frames-select ${{isExt ? "ext" : ""}}`;
      frameSel.setAttribute("aria-label", `Clip ${{clip.clip_index}} Frame Count`);
      KC_FRAME_LADDER.forEach((opt) => {{
        const o = document.createElement("option");
        o.value = String(opt.frames);
        o.textContent = opt.label;
        if (opt.frames === cFrames) o.selected = true;
        frameSel.appendChild(o);
      }});
      frameSel.addEventListener("change", () => {{
        const nf = Number(frameSel.value);
        clip.num_frames = nf;
        clip.duration_sec = kcDurationForFrames(nf);
        renderKcDraft();
      }});

      const seedPill = document.createElement("span");
      seedPill.className = "clip-seed-pill";
      seedPill.textContent = clip.seed_id || clip.beat_role || `clip_${{clip.clip_index}}`;

      headLeft.appendChild(numSpan);
      headLeft.appendChild(tcSpan);
      headLeft.appendChild(frameSel);
      headLeft.appendChild(seedPill);
      if (clip.style_signature && effStyleForDraft.signature && clip.style_signature !== effStyleForDraft.signature) {{
        const stalePill = document.createElement("span");
        stalePill.className = "guard-err";
        stalePill.textContent = "STALE STYLE · Re-Roll";
        stalePill.title = "Compiled under a different episode visual style. Click Re-Roll Clip to match the active style.";
        headLeft.appendChild(stalePill);
      }}

      const headRight = document.createElement("div");
      headRight.className = "clip-head-right";
      const seedLbl = document.createElement("label");
      seedLbl.className = "seed-box";
      seedLbl.textContent = "SEED ";
      const seedInput = document.createElement("input");
      seedInput.type = "text";
      seedInput.value = String(clip.seed || 1);
      seedInput.addEventListener("change", () => {{
        const parsed = parseInt(seedInput.value, 10);
        if (Number.isFinite(parsed) && parsed > 0) clip.seed = parsed;
      }});
      seedLbl.appendChild(seedInput);

      const moveUpBtn = document.createElement("button");
      moveUpBtn.type = "button";
      moveUpBtn.className = "btn-xs btn-ghost";
      moveUpBtn.textContent = "↑";
      moveUpBtn.title = "Move clip up";
      moveUpBtn.disabled = clipArrIdx === 0;
      moveUpBtn.addEventListener("click", () => moveKcDraftClip(clipArrIdx, -1));

      const moveDownBtn = document.createElement("button");
      moveDownBtn.type = "button";
      moveDownBtn.className = "btn-xs btn-ghost";
      moveDownBtn.textContent = "↓";
      moveDownBtn.title = "Move clip down";
      moveDownBtn.disabled = clipArrIdx >= draft.clips.length - 1;
      moveDownBtn.addEventListener("click", () => moveKcDraftClip(clipArrIdx, 1));

      const removeClipBtn = document.createElement("button");
      removeClipBtn.type = "button";
      removeClipBtn.className = "btn-xs btn-danger";
      removeClipBtn.textContent = "Remove";
      removeClipBtn.title = "Remove clip and renumber remaining clips 1..N";
      removeClipBtn.addEventListener("click", () => removeKcDraftClip(clipArrIdx));

      const rerollBtn = document.createElement("button");
      rerollBtn.type = "button";
      rerollBtn.className = "btn-sm";
      rerollBtn.textContent = `Re-Roll Clip ${{clip.clip_index}}`;
      rerollBtn.addEventListener("click", () => rerollKcClip(clip.clip_index, rerollBtn));
      headRight.appendChild(seedLbl);
      headRight.appendChild(moveUpBtn);
      headRight.appendChild(moveDownBtn);
      headRight.appendChild(removeClipBtn);
      headRight.appendChild(rerollBtn);
      head.appendChild(headLeft);
      head.appendChild(headRight);

      const body = document.createElement("div");
      body.className = "clip-card-body";
      const refsRow = document.createElement("div");
      refsRow.className = "clip-refs-row";
      const pills = document.createElement("div");
      pills.className = "ref-pills";
      (clip.references || []).forEach((r, refIdx) => {{
        const slotNum = r.picture_slot || (refIdx + 1);
        const kind = r.kind || "person";
        const rp = document.createElement("span");
        rp.className = `ref-pill ${{kind}}`;
        const slotStrong = document.createElement("strong");
        slotStrong.textContent = `<Picture ${{slotNum}}>`;
        rp.appendChild(slotStrong);
        rp.appendChild(document.createTextNode(` <Subject ${{slotNum}}> ${{r.drive_name || r.label || ""}}`));
        if (kind === "weapon" || kind === "prop" || kind === "vehicle") {{
          const rmBtn = document.createElement("button");
          rmBtn.type = "button";
          rmBtn.className = "ref-pill-rm";
          rmBtn.title = "Detach physical asset and re-compact 1..K slots";
          rmBtn.textContent = "×";
          rmBtn.addEventListener("click", () => {{
            clip.references = (clip.references || []).filter((_, j) => j !== refIdx);
            recompactClipReferencesAndPrompt(clip);
            renderKcDraft();
          }});
          rp.appendChild(rmBtn);
        }}
        pills.appendChild(rp);
      }});

      (clip.voice_references || []).forEach((vr, vIdx) => {{
        const aslot = vr.audio_slot || (vIdx + 1);
        const stag = vr.speaker_tag || `S${{aslot}}`;
        const targetText = vr.target_role === "subject" && vr.target_subject_slot
          ? `<Subject ${{vr.target_subject_slot}}>`
          : "Narrator";
        const vp = document.createElement("span");
        vp.className = "ref-pill voice";
        const vStrong = document.createElement("strong");
        vStrong.textContent = `<Audio ${{aslot}}>`;
        vp.appendChild(vStrong);
        vp.appendChild(document.createTextNode(` → ${{targetText}} (${{stag}}) ${{vr.drive_name || vr.voice_label || ""}}`));
        const rmVBtn = document.createElement("button");
        rmVBtn.type = "button";
        rmVBtn.className = "ref-pill-rm";
        rmVBtn.title = "Detach voice reference from this clip and re-compact <Audio 1..M>";
        rmVBtn.textContent = "×";
        rmVBtn.addEventListener("click", () => {{
          clip.voice_references = (clip.voice_references || []).filter((_, j) => j !== vIdx);
          recompactClipReferencesAndPrompt(clip);
          renderKcDraft();
        }});
        vp.appendChild(rmVBtn);
        pills.appendChild(vp);
      }});

      const attachBtn = document.createElement("button");
      attachBtn.type = "button";
      attachBtn.className = "btn-xs btn-ghost";
      attachBtn.textContent = "+ Attach Asset";
      attachBtn.addEventListener("click", () => {{
        kcState.attachingVoiceClipIndex = null;
        kcState.attachingClipIndex = kcState.attachingClipIndex === clip.clip_index ? null : clip.clip_index;
        renderKcDraft();
      }});
      pills.appendChild(attachBtn);

      const attachVoiceBtn = document.createElement("button");
      attachVoiceBtn.type = "button";
      attachVoiceBtn.className = "btn-xs btn-violet";
      attachVoiceBtn.textContent = "+ Attach Voice";
      attachVoiceBtn.addEventListener("click", () => {{
        kcState.attachingClipIndex = null;
        kcState.attachingVoiceClipIndex = kcState.attachingVoiceClipIndex === clip.clip_index ? null : clip.clip_index;
        renderKcDraft();
      }});
      pills.appendChild(attachVoiceBtn);

      const guards = document.createElement("div");
      guards.className = "guard-chips";
      updateClipGuardChips(guards, clip);

      refsRow.appendChild(pills);
      refsRow.appendChild(guards);
      body.appendChild(refsRow);

      if (kcState.attachingClipIndex === clip.clip_index) {{
        const bar = document.createElement("div");
        bar.className = "clip-attach-bar";
        const existingIds = new Set((clip.references || []).map((r) => r.drive_file_id));
        const candidates = (kcState.assets || []).filter((a) => !existingIds.has(a.id));
        if (candidates.length && (clip.references || []).length < 9) {{
          const sel = document.createElement("select");
          for (const a of candidates) {{
            const sub = normalizeAssetSubfolder(a.asset_subfolder || "props");
            const opt = document.createElement("option");
            opt.value = a.id;
            opt.textContent = `${{sub}}/${{a.name}} (${{a.kind || ASSET_SUBFOLDER_TO_KIND[sub]}})`;
            sel.appendChild(opt);
          }}
          const confirmAttach = document.createElement("button");
          confirmAttach.type = "button";
          confirmAttach.className = "btn-xs btn-amber";
          confirmAttach.textContent = "Attach & Re-Compact";
          confirmAttach.addEventListener("click", () => {{
            const chosen = candidates.find((a) => a.id === sel.value);
            if (!chosen) return;
            const sub = normalizeAssetSubfolder(chosen.asset_subfolder || "props");
            const kind = chosen.kind || ASSET_SUBFOLDER_TO_KIND[sub] || "prop";
            const lbl = chosen.asset_label || String(chosen.name || "").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
            clip.references = (clip.references || []).slice();
            clip.references.push({{
              picture_slot: clip.references.length + 1,
              kind,
              label: lbl,
              asset_label: lbl,
              asset_subfolder: sub,
              drive_file_id: chosen.id,
              drive_name: chosen.name,
              category: "assets",
              drive_rel_path: chosen.drive_rel_path || `${{(state.status && state.status.refs_root_name) || "{DEFAULT_REFS_ROOT_NAME}"}}/assets/${{sub}}/${{chosen.name}}`,
            }});
            recompactClipReferencesAndPrompt(clip);
            kcState.attachingClipIndex = null;
            renderKcDraft();
          }});
          bar.appendChild(sel);
          bar.appendChild(confirmAttach);
        }} else {{
          const msg = document.createElement("span");
          msg.style.color = "var(--text-muted)";
          msg.textContent = (clip.references || []).length >= 9
            ? "Max 9 references reached for this clip."
            : "No unattached physical assets available. Upload assets in Reference Library -> Assets.";
          bar.appendChild(msg);
        }}
        body.appendChild(bar);
      }}

      if (kcState.attachingVoiceClipIndex === clip.clip_index) {{
        const vbar = document.createElement("div");
        vbar.className = "clip-attach-bar";
        const existingVIds = new Set((clip.voice_references || []).map((vr) => vr.drive_file_id));
        const vCandidates = (kcState.voices || []).filter((v) => !existingVIds.has(v.id));
        const currVLen = (clip.voice_references || []).length;
        const currTotal = (clip.references || []).length + currVLen;
        if (vCandidates.length && currVLen < 3 && currTotal < 12) {{
          const vSel = document.createElement("select");
          for (const v of vCandidates) {{
            const opt = document.createElement("option");
            opt.value = v.id;
            opt.textContent = `${{v.name}} (${{v.format || "AUDIO"}})`;
            vSel.appendChild(opt);
          }}
          const targetSel = document.createElement("select");
          const personRefs = (clip.references || []).filter((r) => (r.kind || "person") === "person");
          for (const pr of personRefs) {{
            const opt = document.createElement("option");
            opt.value = `subject:${{pr.picture_slot}}:${{pr.drive_file_id || ""}}`;
            opt.textContent = `<Subject ${{pr.picture_slot}}> · ${{pr.drive_name || "person"}}`;
            targetSel.appendChild(opt);
          }}
          const narrOpt = document.createElement("option");
          narrOpt.value = "narrator";
          narrOpt.textContent = "Off-Screen Narrator";
          targetSel.appendChild(narrOpt);

          const langSel = document.createElement("select");
          for (const lang of VOICE_LANGUAGES) {{
            const opt = document.createElement("option");
            opt.value = lang;
            opt.textContent = lang;
            if (lang === "English") opt.selected = true;
            langSel.appendChild(opt);
          }}

          const confirmVBtn = document.createElement("button");
          confirmVBtn.type = "button";
          confirmVBtn.className = "btn-xs btn-violet";
          confirmVBtn.textContent = "Attach Voice & Re-Compact";
          confirmVBtn.addEventListener("click", () => {{
            const chosen = vCandidates.find((v) => v.id === vSel.value);
            if (!chosen) return;
            const tVal = targetSel.value || "narrator";
            let tRole = "narrator";
            let tSlot = null;
            let tSubjId = null;
            if (tVal.startsWith("subject:")) {{
              const parts = tVal.split(":");
              tRole = "subject";
              tSlot = parseInt(parts[1], 10) || 1;
              tSubjId = parts.slice(2).join(":") || null;
            }}
            const cleanLbl = chosen.voice_label || String(chosen.name || "voice").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
            clip.voice_references = (clip.voice_references || []).slice();
            clip.voice_references.push({{
              audio_slot: clip.voice_references.length + 1,
              speaker_tag: `S${{clip.voice_references.length + 1}}`,
              kind: "voice",
              category: "voices",
              voice_label: cleanLbl,
              target_role: tRole,
              target_subject_slot: tSlot,
              target_subject_id: tSubjId,
              language: langSel.value || "English",
              drive_file_id: chosen.id,
              drive_name: chosen.name,
              drive_rel_path: chosen.drive_rel_path || `${{(state.status && state.status.refs_root_name) || "{DEFAULT_REFS_ROOT_NAME}"}}/voices/${{chosen.name}}`,
              duration_sec: chosen.duration_sec || null,
            }});
            if (kcState.draft) {{
              kcState.draft.dialogue_mode = "dialogue_allowed";
            }}
            recompactClipReferencesAndPrompt(clip);
            kcState.attachingVoiceClipIndex = null;
            renderKcDraft();
          }});
          vbar.appendChild(vSel);
          vbar.appendChild(targetSel);
          vbar.appendChild(langSel);
          vbar.appendChild(confirmVBtn);
        }} else {{
          const msg = document.createElement("span");
          msg.style.color = "var(--text-muted)";
          if (currVLen >= 3) {{
            msg.textContent = "Max 3 voice references (<Audio 1..3>) reached for this clip.";
          }} else if (currTotal >= 12) {{
            msg.textContent = "Max 12 combined visual + audio references reached for this clip.";
          }} else {{
            msg.textContent = "No unattached voice samples available. Upload voices in panel 4 or Reference Library -> Voices.";
          }}
          vbar.appendChild(msg);
        }}
        body.appendChild(vbar);
      }}

      const promptArea = document.createElement("textarea");
      promptArea.className = "clip-prompt";
      promptArea.value = clip.prompt || "";
      promptArea.setAttribute("aria-label", `Clip ${{clip.clip_index}} 6-Section Ref2VA Prompt`);
      promptArea.addEventListener("input", () => {{
        clip.prompt = promptArea.value;
        updateClipGuardChips(guards, clip);
      }});
      body.appendChild(promptArea);

      const foot = document.createElement("div");
      foot.className = "clip-card-foot";
      const specSpan = document.createElement("span");
      const effDims = isBaseZeroLora
        ? `${{draftW}}×${{draftH}} Base ${{activeProf.steps}}-Step (Zero LoRA)`
        : (isRealismOn ? `${{draftW}}×${{draftH}} Realism 30-Step` : `${{draftTurboW}}×${{draftTurboH}} Turbo (Prod ${{draftW}}×${{draftH}})`);
      specSpan.textContent = `${{effDims}} ${{draftAr}} · ${{cFrames}}f @ 24fps · r34l1sm ${{isRealismOn ? "ON" : "OFF"}} · Technical Guards Only`;
      const termsSpan = document.createElement("span");
      termsSpan.textContent = clip.compiler_backend
        ? `Compiler: ${{clip.compiler_backend}}`
        : "Compiler: Local Headless agy";
      foot.appendChild(specSpan);
      foot.appendChild(termsSpan);

      card.appendChild(head);
      card.appendChild(body);
      card.appendChild(foot);
      list.appendChild(card);
    }});
    updateKcApproveBar();
  }}

  async function loadChannelList() {{
    try {{
      const data = await apiFetch("/api/channels");
      if (data && Array.isArray(data.channels) && data.channels.length) {{
        kcState.channels = data.channels;
      }}
      if (data && data.active_channel_id) {{
        kcState.channelId = data.active_channel_id;
      }}
      renderChannelSwitcher();
    }} catch (_err) {{
      renderChannelSwitcher();
    }}
  }}

  async function loadKnightcoreChannel(targetChannelId = null, opts = {{}}) {{
    const cid = targetChannelId || kcState.channelId || "knightcore";
    kcState.channelId = cid;
    if (opts.clearDraft) {{
      kcState.draft = null;
      kcState.activeSeedId = null;
      kcState.pinningSeedId = null;
      kcState.attachingClipIndex = null;
      kcState.attachingVoiceClipIndex = null;
      if ($("kcPremiseInput")) $("kcPremiseInput").value = "";
    }}
    try {{
      if (opts.setActive) {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ set_active: true }}),
        }}).catch(() => {{}});
      }}
      const data = await apiFetch(chApi(""));
      kcState.loaded = true;
      if (data.channel_id) kcState.channelId = data.channel_id;
      if (Array.isArray(data.channels) && data.channels.length) {{
        kcState.channels = data.channels;
      }}
      const manifest = data.channel_manifest || {{}};
      const prefs = data.preferences || {{}};
      kcState.channelManifest = manifest;
      kcState.channelKind = String(data.channel_kind || manifest.channel_kind || prefs.channel_kind || (kcState.channelId === "character-swap" ? "character_swap" : "ref2va")).toLowerCase();
      kcState.displayTitle = manifest.display_title || prefs.display_title || kcState.channelId;
      syncChannelKindWorkspaceUI();

      if (kcState.channelKind === "character_swap") {{
        swapState.videos = Array.isArray(data.videos) ? data.videos : [];
        swapState.people = Array.isArray(data.people) ? data.people : [];
        swapState.jobs = Array.isArray(data.swap_jobs) ? data.swap_jobs : [];
        swapState.channelColabUrl = data.channel_colab_url || null;
        if (opts.clearDraft) {{
          swapState.selectedVideoId = null;
          swapState.selectedCharacterId = null;
          swapState.compiledPrompt = "";
          swapState.instruction = data.default_swap_instruction || DEFAULT_SWAP_INSTRUCTION;
          swapState.lastJobId = "";
          swapState.activeOrtho = null;
        }}
        swapState.samTarget = prefs.default_sam_target || manifest.default_sam_target || swapState.samTarget || "person";
        const rawCap = String(prefs.default_resolution_cap || manifest.default_resolution_cap || swapState.resolutionCap || "768").replace(/p$/i, "");
        swapState.resolutionCap = rawCap === "480" ? "480" : "768";
        const rawStyle = String(prefs.default_swap_style || manifest.default_swap_style || swapState.swapStyle || "true_replace").trim().toLowerCase();
        swapState.swapStyle = rawStyle === "meld" ? "meld" : "true_replace";
        const rawRefinerMode = prefs.default_prompt_refiner_mode || manifest.default_prompt_refiner_mode;
        if (rawRefinerMode) {{
          swapState.promptMode = rawRefinerMode === "verbatim" ? "verbatim" : "refined";
        }} else if (typeof prefs.default_prompt_refiner === "boolean") {{
          swapState.promptMode = prefs.default_prompt_refiner ? "refined" : "verbatim";
        }} else if (typeof manifest.default_prompt_refiner === "boolean") {{
          swapState.promptMode = manifest.default_prompt_refiner ? "refined" : "verbatim";
        }}
        swapState.backend = prefs.compiler_backend || prefs.default_compiler_backend || manifest.default_compiler_backend || swapState.backend || "agy-local";
        swapState.samExpansionPx = Number(prefs.default_sam_expansion_px ?? prefs.default_mask_expansion_px ?? manifest.default_mask_expansion_px ?? swapState.samExpansionPx ?? 64);
        const swapWmRaw = (prefs.watermark_enabled !== undefined)
          ? prefs.watermark_enabled
          : ((manifest.post_processing && manifest.post_processing.watermark && manifest.post_processing.watermark.enabled !== undefined)
            ? manifest.post_processing.watermark.enabled
            : (manifest.watermark_enabled !== undefined ? manifest.watermark_enabled : true));
        swapState.watermarkEnabled = Boolean(swapWmRaw);

        const caps = (data.compiler_capabilities && data.compiler_capabilities.backends) || {{}};
        if ($("swapBackendSelect")) {{
          $("swapBackendSelect").value = swapState.backend;
          const qOpt = $("swapBackendSelect").querySelector('option[value="qwen3.8-27b"]');
          if (qOpt && caps["qwen3.8-27b"]) qOpt.textContent = caps["qwen3.8-27b"].label;
          const aOpt = $("swapBackendSelect").querySelector('option[value="agy-local"]');
          if (aOpt && caps["agy-local"]) aOpt.textContent = caps["agy-local"].label;
        }}
        const rp = data.sticky_render_profile || manifest.sticky_render_profile || {{}};
        renderChannelSwitcher();
        renderChannelIdentityAndSettings();
        applySwapProfileUI(rp.profile_id || prefs.render_profile || "swap_turbo_8step");
        if (typeof renderSwapWorkspace === "function") renderSwapWorkspace();
        pollKcColabStatus();
        return;
      }}

      kcState.aestheticVibe = manifest.aesthetic_vibe || (manifest.style_bible && manifest.style_bible.aesthetic_vibe) || prefs.aesthetic_vibe || "";
      kcState.styleBibleVersion = (manifest.style_bible && manifest.style_bible.version) || "5.0.0-aesthetic-profile";
      kcState.dialogueMode = manifest.dialogue_mode || prefs.dialogue_mode || "non_verbal_only";
      kcState.musicMode = manifest.music_mode || prefs.music_mode || "external_bed_only";
      kcState.episodeMode = manifest.episode_mode || prefs.episode_mode || "multi_scenario_montage";
      kcState.multiScenario = kcState.episodeMode === "multi_scenario_montage";
      kcState.aspectRatio = normalizeAspectRatioJS(data.aspect_ratio || manifest.aspect_ratio || prefs.aspect_ratio || "9:16");
      if (kcState.episodeMode === "custom_clip_builder") {{
        kcState.builderMode = "custom";
      }}

      kcState.people = data.people || [];
      kcState.assets = Array.isArray(data.assets) ? data.assets : [];
      kcState.assetSubfolders = deriveAssetSubfolders(kcState.assets, data.asset_subfolders);
      kcState.sets = data.sets || [];
      kcState.styles = Array.isArray(data.styles) ? data.styles : [];
      kcState.voices = Array.isArray(data.voices) ? data.voices : [];
      kcState.music = data.music || [];
      kcState.episodes = data.episodes || [];
      kcState.seedAutoAssetBindingMap = data.seed_auto_asset_binding_map || {{}};

      const rawDefVs = manifest.default_visual_style || prefs.default_visual_style || null;
      kcState.channelDefaultVisualStyle = (rawDefVs && typeof rawDefVs === "object" && rawDefVs.is_stylized) ? rawDefVs : null;
      const rp = data.sticky_render_profile || manifest.sticky_render_profile || {{}};
      kcState.baseSteps = normalizeBaseStepsJS(manifest.base_steps || prefs.base_steps || (rp && rp.steps) || 30);
      if (!kcState.draft || opts.clearDraft) {{
        if (kcState.channelDefaultVisualStyle && kcState.channelDefaultVisualStyle.is_stylized) {{
          const dp = kcState.channelDefaultVisualStyle.preset;
          kcState.visualStylePreset = (dp === "low_poly_ps2" || dp === "claymation") ? dp : "custom";
          kcState.visualStylePrompt = kcState.channelDefaultVisualStyle.prompt || "";
        }} else {{
          kcState.visualStylePreset = "photorealistic";
          kcState.visualStylePrompt = "";
        }}
        if ($("kcVisualStylePresetSelect")) $("kcVisualStylePresetSelect").value = kcState.visualStylePreset;
        if ($("kcVisualStylePromptInput")) $("kcVisualStylePromptInput").value = kcState.visualStylePrompt;
      }}

      kcState.clipCount = Number(prefs.default_clip_count || manifest.default_clip_count || 6);
      kcState.autopilot = Boolean(prefs.autopilot);
      const kcWmRaw = (prefs.watermark_enabled !== undefined)
        ? prefs.watermark_enabled
        : ((manifest.post_processing && manifest.post_processing.watermark && manifest.post_processing.watermark.enabled !== undefined)
          ? manifest.post_processing.watermark.enabled
          : (manifest.watermark_enabled !== undefined ? manifest.watermark_enabled : true));
      kcState.watermarkEnabled = Boolean(kcWmRaw);
      if ($("kcWatermarkCheck")) $("kcWatermarkCheck").checked = kcState.watermarkEnabled;
      if ($("kcWatermarkLabel")) $("kcWatermarkLabel").classList.toggle("on-crimson", kcState.watermarkEnabled);
      kcState.backend = prefs.compiler_backend || "agy-local";
      kcState.targetKnightCount = Math.max(1, Math.min(9, Number(prefs.target_knight_count || 2)));
      kcState.excludedSubjectIds = Array.isArray(prefs.excluded_subject_ids) ? prefs.excluded_subject_ids.slice() : [];
      kcState.excludedSetIds = Array.isArray(prefs.excluded_set_ids) ? prefs.excluded_set_ids.slice() : [];
      kcState.excludedItemIds = Array.isArray(prefs.excluded_item_ids) ? prefs.excluded_item_ids.slice() : [];
      kcState.lastRandomSeedId = prefs.last_random_seed_id || null;
      kcState.seedBank = Array.isArray(data.seed_bank)
        ? data.seed_bank
        : (Array.isArray(manifest.seed_bank)
          ? manifest.seed_bank
          : (Array.isArray(prefs.seed_bank) ? prefs.seed_bank : []));
      $("kcBackendSelect").value = kcState.backend;

      const caps = (data.compiler_capabilities && data.compiler_capabilities.backends) || {{}};
      const agyOpt = $("kcBackendSelect").querySelector('option[value="agy-local"]');
      if (agyOpt && caps["agy-local"]) {{
        agyOpt.textContent = caps["agy-local"].label;
      }}
      const qwenOpt = $("kcBackendSelect").querySelector('option[value="qwen3.8-27b"]');
      if (qwenOpt && caps["qwen3.8-27b"]) {{
        qwenOpt.textContent = caps["qwen3.8-27b"].label;
      }}
      kcState.profileId = normalizeKcProfileId(rp.profile_id || prefs.render_profile || "realism_30step");
      renderChannelSwitcher();
      renderChannelIdentityAndSettings();
      applyKcAspectRatioUI(kcState.aspectRatio, false);
      setKcBuilderMode(kcState.builderMode, {{ skipConfirm: true }});
      renderKcKnightCountBtns();
      updateKcComposerButtons();
      renderKcSeeds();
      renderKcCast();
      renderKcAssets();
      renderKcSets();
      renderKcStyles();
      renderKcVoices();
      renderKcMusic();
      syncVisualStyleAndAutoProfileUI({{ skipRailRender: true }});
      renderKcEpisodes();
      renderKcDraft();
      renderCustomClipComposer();
      pollKcColabStatus();
    }} catch (err) {{
      showAlert(err.message || `Failed to load channel pack "${{cid}}".`, "error");
    }}
  }}

  async function saveChannelSettings() {{
    const btn = $("chSaveSettingsBtn");
    const display_title = ($("chDisplayTitleInput") ? $("chDisplayTitleInput").value.trim() : "") || kcState.displayTitle;
    const aesthetic_vibe = $("chAestheticVibeInput") ? $("chAestheticVibeInput").value.trim() : "";
    const dialogue_mode = $("chDialogueModeToggle") ? $("chDialogueModeToggle").value : kcState.dialogueMode;
    const music_mode = $("chMusicModeToggle") ? $("chMusicModeToggle").value : kcState.musicMode;
    const episode_mode = $("chEpisodeModeToggle") ? $("chEpisodeModeToggle").value : kcState.episodeMode;
    const defStylePreset = $("chDefaultStylePresetSelect") ? $("chDefaultStylePresetSelect").value : "photorealistic";
    const defStylePrompt = $("chDefaultStylePromptInput") ? $("chDefaultStylePromptInput").value.trim() : "";
    let default_visual_style = null;
    if (defStylePreset === "low_poly_ps2" || defStylePreset === "claymation") {{
      default_visual_style = {{ preset: defStylePreset, prompt: defStylePrompt || KC_VISUAL_STYLE_PRESETS[defStylePreset].prompt }};
    }} else if (defStylePrompt) {{
      default_visual_style = {{ preset: "custom", prompt: defStylePrompt }};
    }}
    if (btn) {{ btn.disabled = true; btn.textContent = "Saving..."; }}
    try {{
      const res = await apiFetch(chApi("/settings"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          display_title,
          aesthetic_vibe,
          dialogue_mode,
          music_mode,
          episode_mode,
          aspect_ratio: kcState.aspectRatio,
          default_visual_style,
          base_steps: normalizeBaseStepsJS(kcState.baseSteps),
        }}),
      }});
      kcState.displayTitle = display_title;
      kcState.aestheticVibe = aesthetic_vibe;
      kcState.dialogueMode = dialogue_mode;
      kcState.musicMode = music_mode;
      kcState.episodeMode = episode_mode;
      kcState.multiScenario = episode_mode === "multi_scenario_montage";
      const savedDefVs = (res && res.channel_manifest && res.channel_manifest.default_visual_style) || null;
      kcState.channelDefaultVisualStyle = (savedDefVs && savedDefVs.is_stylized) ? savedDefVs : null;
      if (kcState.draft) {{
        kcState.draft.dialogue_mode = dialogue_mode;
        kcState.draft.music_mode = music_mode;
        kcState.draft.episode_mode = episode_mode;
      }}
      if (res && res.channel_manifest) kcState.channelManifest = res.channel_manifest;
      const idx = kcState.channels.findIndex((c) => c.channel_id === kcState.channelId);
      if (idx >= 0) {{
        kcState.channels[idx] = Object.assign({{}}, kcState.channels[idx], {{
          display_title,
          dialogue_mode,
          music_mode,
          episode_mode,
        }});
      }}
      renderChannelSwitcher();
      renderChannelIdentityAndSettings();
      updateKcComposerButtons();
      renderKcMusic();
      renderKcDraft();
      showAlert(`Saved settings & Aesthetic Guide for "${{kcState.channelId}}".`, "success");
    }} catch (err) {{
      showAlert(err.message || "Failed to save channel settings.", "error");
    }} finally {{
      if (btn) {{ btn.disabled = false; btn.textContent = "Save Channel Settings & Guide"; }}
    }}
  }}

  function slugifyChannelTitle(raw) {{
    return String(raw || "")
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "-")
      .replace(/^[^a-z0-9]+/, "")
      .replace(/-+$/g, "")
      .slice(0, 40);
  }}

  function setNewChannelKind(kind) {{
    const norm = kind === "character_swap" ? "character_swap" : "ref2va";
    kcState.newChannelKind = norm;
    document.querySelectorAll("#newChannelKindChooser .kind-opt-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.dataset.kind === norm);
    }});
    if ($("newChannelRef2vaFields")) $("newChannelRef2vaFields").style.display = norm === "ref2va" ? "flex" : "none";
    if ($("newChannelSwapFields")) $("newChannelSwapFields").style.display = norm === "character_swap" ? "flex" : "none";
    validateNewChannelSlug();
  }}

  function validateNewChannelSlug() {{
    const raw = ($("newChannelIdInput") ? $("newChannelIdInput").value : "").trim().toLowerCase();
    const ok = CHANNEL_SLUG_RE.test(raw);
    const hint = $("newChannelIdHint");
    const pathEl = $("newChannelDrivePathPreview");
    const submitBtn = $("newChannelSubmitBtn");
    if (pathEl) {{
      pathEl.textContent = kcState.newChannelKind === "character_swap"
        ? `channels/${{raw || "<slug>"}}/channel.json (+ jobs/)`
        : `channels/${{raw || "<slug>"}}/channel.json`;
    }}
    if (hint) {{
      hint.className = `slug-status ${{ok ? "valid" : "invalid"}}`;
      hint.textContent = ok
        ? "✓ Valid slug (^[a-z0-9][a-z0-9_-]{{1,39}}$)"
        : "✗ Use 2–40 lowercase letters, digits, hyphens, or underscores; start with a–z or 0–9";
    }}
    if (submitBtn) submitBtn.disabled = !ok;
    return ok;
  }}

  function openNewChannelModal() {{
    kcState.newChannelSlugTouched = false;
    $("newChannelIdInput").value = "";
    $("newChannelTitleInput").value = "";
    $("newChannelVibeInput").value = "";
    $("newChannelDialogueSelect").value = "non_verbal_only";
    $("newChannelMusicSelect").value = "external_bed_only";
    $("newChannelEpisodeModeSelect").value = "multi_scenario_montage";
    if ($("newChannelStylePresetSelect")) $("newChannelStylePresetSelect").value = "photorealistic";
    if ($("newChannelStylePromptInput")) $("newChannelStylePromptInput").value = "";
    if ($("newChannelSwapProfileSelect")) $("newChannelSwapProfileSelect").value = "swap_turbo_8step";
    if ($("newChannelSwapTargetInput")) $("newChannelSwapTargetInput").value = "person";
    if ($("newChannelSwapResSelect")) $("newChannelSwapResSelect").value = "768";
    if ($("newChannelSwapStyleSelect")) $("newChannelSwapStyleSelect").value = "true_replace";
    if ($("newChannelSwapRefinerSelect")) $("newChannelSwapRefinerSelect").value = "refined";
    setNewChannelKind(kcState.channelKind === "character_swap" ? "character_swap" : "ref2va");
    $("newChannelModal").classList.add("open");
    $("newChannelIdInput").focus();
  }}

  function closeNewChannelModal() {{
    $("newChannelModal").classList.remove("open");
  }}

  async function submitNewChannel() {{
    if (!validateNewChannelSlug()) return;
    const channel_id = $("newChannelIdInput").value.trim().toLowerCase();
    const display_title = $("newChannelTitleInput").value.trim() || channel_id;
    const channel_kind = kcState.newChannelKind || "ref2va";
    const btn = $("newChannelSubmitBtn");
    btn.disabled = true;
    btn.textContent = "Creating...";
    try {{
      let reqPayload;
      if (channel_kind === "character_swap") {{
        const refMode = $("newChannelSwapRefinerSelect") ? $("newChannelSwapRefinerSelect").value : "refined";
        reqPayload = {{
          channel_id,
          channel_kind: "character_swap",
          display_title,
          render_profile: $("newChannelSwapProfileSelect") ? $("newChannelSwapProfileSelect").value : "swap_turbo_8step",
          default_sam_target: ($("newChannelSwapTargetInput") ? $("newChannelSwapTargetInput").value.trim() : "") || "person",
          default_resolution_cap: $("newChannelSwapResSelect") ? $("newChannelSwapResSelect").value : "768",
          default_swap_style: $("newChannelSwapStyleSelect") ? $("newChannelSwapStyleSelect").value : "true_replace",
          default_prompt_refiner: refMode !== "verbatim",
          default_prompt_refiner_mode: refMode,
        }};
      }} else {{
        const ncStylePreset = $("newChannelStylePresetSelect") ? $("newChannelStylePresetSelect").value : "photorealistic";
        const ncStylePrompt = $("newChannelStylePromptInput") ? $("newChannelStylePromptInput").value.trim() : "";
        let ncDefaultStyle = null;
        if (ncStylePreset === "low_poly_ps2" || ncStylePreset === "claymation") {{
          ncDefaultStyle = {{ preset: ncStylePreset, prompt: ncStylePrompt || KC_VISUAL_STYLE_PRESETS[ncStylePreset].prompt }};
        }} else if (ncStylePrompt) {{
          ncDefaultStyle = {{ preset: "custom", prompt: ncStylePrompt }};
        }}
        reqPayload = {{
          channel_id,
          channel_kind: "ref2va",
          display_title,
          aesthetic_vibe: $("newChannelVibeInput").value.trim(),
          dialogue_mode: $("newChannelDialogueSelect").value,
          music_mode: $("newChannelMusicSelect").value,
          episode_mode: $("newChannelEpisodeModeSelect").value,
          default_visual_style: ncDefaultStyle,
        }};
      }}
      const res = await apiFetch("/api/channels", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(reqPayload),
      }});
      const newCid = (res && res.channel_id) || channel_id;
      if (!kcState.channels.some((c) => c.channel_id === newCid)) {{
        kcState.channels.push({{
          channel_id: newCid,
          channel_kind,
          display_title,
        }});
      }}
      closeNewChannelModal();
      showAlert(`Created ${{channel_kind === "character_swap" ? "Character Swap" : "Ref2VA"}} channel "${{newCid}}" (PLATODOOM_FILMS/channels/${{newCid}}/channel.json).`, "success");
      await loadKnightcoreChannel(newCid, {{ clearDraft: true }});
    }} catch (err) {{
      showAlert(err.message || "Failed to create channel.", "error");
      validateNewChannelSlug();
    }} finally {{
      btn.textContent = "Create Channel Pack";
    }}
  }}

  function buildKcSelectedAssets() {{
    const subjects = kcState.selectedSubjectIds.map((id, i) => {{
      const p = kcState.people.find((x) => x.id === id);
      return p ? {{
        label: `Subject ${{i + 1}}`,
        id: p.id,
        name: p.name,
        provenance: p.provenance || (p.already_stylized ? "stylized" : "raw_photo"),
        already_stylized: Boolean(p.already_stylized || p.provenance === "stylized"),
        style_label: p.style_label || "",
        provenance_override: (kcState.castProvenanceOverrides && kcState.castProvenanceOverrides[p.id]) || null,
        object_path: p.object_path || "",
        gcs_uri: p.gcs_uri || "",
        generation: p.generation || "",
        drive_file_id: p.id,
        drive_name: p.name,
        drive_rel_path: p.object_path || p.drive_rel_path,
        size_bytes: p.size_bytes || 0,
      }} : null;
    }}).filter(Boolean);
    const exclItems = new Set(kcState.excludedItemIds || []);
    const selectedItemsSet = new Set(kcState.selectedItemIds || []);
    const items = (kcState.assets || [])
      .filter((a) => !exclItems.has(a.id))
      .map((a, i) => {{
        const sub = normalizeAssetSubfolder(a.asset_subfolder || (a.kind === "weapon" ? "weapons" : (a.kind === "vehicle" ? "vehicles" : "props")));
        const kind = a.kind || ASSET_SUBFOLDER_TO_KIND[sub] || "prop";
        const lbl = a.asset_label || String(a.name || "").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
        return {{
          item_id: `item_${{i + 1}}`,
          id: a.id,
          name: a.name,
          label: lbl,
          asset_label: lbl,
          kind,
          asset_subfolder: sub,
          category: "assets",
          provenance: a.provenance || (a.already_stylized ? "stylized" : "raw_photo"),
          already_stylized: Boolean(a.already_stylized || a.provenance === "stylized"),
          style_label: a.style_label || "",
          provenance_override: (kcState.castProvenanceOverrides && kcState.castProvenanceOverrides[a.id]) || null,
          object_path: a.object_path || "",
          gcs_uri: a.gcs_uri || "",
          generation: a.generation || "",
          drive_file_id: a.id,
          drive_name: a.name,
          drive_rel_path: a.object_path || a.drive_rel_path,
          size_bytes: a.size_bytes || 0,
          selected: selectedItemsSet.has(a.id),
        }};
      }});
    const sets = kcState.selectedSetIds.map((id, i) => {{
      const s = kcState.sets.find((x) => x.id === id);
      return s ? {{
        set_id: `set_${{i + 1}}`,
        id: s.id,
        name: s.name,
        label: `Set ${{i + 1}}`,
        object_path: s.object_path || "",
        gcs_uri: s.gcs_uri || "",
        generation: s.generation || "",
        drive_file_id: s.id,
        drive_name: s.name,
        drive_rel_path: s.object_path || s.drive_rel_path,
        size_bytes: s.size_bytes || 0,
      }} : null;
    }}).filter(Boolean);
    const styles = (kcState.selectedStyleIds || []).map((id, i) => {{
      const st = (kcState.styles || []).find((x) => x.id === id);
      return st ? {{
        style_id: `style_${{i + 1}}`,
        id: st.id,
        name: st.name,
        label: st.asset_label || String(st.name || "Style Reference").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " "),
        kind: "style",
        category: "styles",
        object_path: st.object_path || "",
        gcs_uri: st.gcs_uri || "",
        generation: st.generation || "",
        drive_file_id: st.id,
        drive_name: st.name,
        drive_rel_path: st.object_path || st.drive_rel_path,
        size_bytes: st.size_bytes || 0,
      }} : null;
    }}).filter(Boolean);
    const voices = [];
    const seenVoiceIds = new Set();
    (kcState.selectedVoices || []).slice(0, 3).forEach((sv, idx) => {{
      const v = (kcState.voices || []).find((x) => x.id === sv.id);
      if (!v || seenVoiceIds.has(v.id)) return;
      seenVoiceIds.add(v.id);
      const subjIdx = sv.targetRole === "subject" && sv.targetSubjectId
        ? (kcState.selectedSubjectIds || []).indexOf(sv.targetSubjectId)
        : -1;
      const targetRole = subjIdx >= 0 ? "subject" : "narrator";
      voices.push({{
        audio_slot: idx + 1,
        speaker_tag: `S${{idx + 1}}`,
        id: v.id,
        name: v.name,
        kind: "voice",
        category: "voices",
        voice_label: v.voice_label || String(v.name || "voice").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " "),
        target_role: targetRole,
        target_subject_slot: subjIdx >= 0 ? (subjIdx + 1) : null,
        target_subject_id: subjIdx >= 0 ? sv.targetSubjectId : null,
        language: sv.language || "English",
        object_path: v.object_path || "",
        gcs_uri: v.gcs_uri || "",
        generation: v.generation || "",
        drive_file_id: v.id,
        drive_name: v.name,
        drive_rel_path: v.object_path || v.drive_rel_path,
        size_bytes: v.size_bytes || 0,
        duration_sec: v.duration_sec || null,
        selected: true,
      }});
    }});
    for (const v of (kcState.voices || [])) {{
      if (seenVoiceIds.has(v.id)) continue;
      seenVoiceIds.add(v.id);
      voices.push({{
        id: v.id,
        name: v.name,
        kind: "voice",
        category: "voices",
        voice_label: v.voice_label || String(v.name || "voice").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " "),
        target_role: "narrator",
        target_subject_slot: null,
        language: "English",
        object_path: v.object_path || "",
        gcs_uri: v.gcs_uri || "",
        generation: v.generation || "",
        drive_file_id: v.id,
        drive_name: v.name,
        drive_rel_path: v.object_path || v.drive_rel_path,
        size_bytes: v.size_bytes || 0,
        duration_sec: v.duration_sec || null,
        selected: false,
      }});
    }}
    const m = kcState.music.find((x) => x.id === kcState.selectedMusicId);
    const music = m ? {{
      id: m.id,
      name: m.name,
      object_path: m.object_path || "",
      gcs_uri: m.gcs_uri || "",
      generation: m.generation || "",
      drive_file_id: m.id,
      drive_name: m.name,
      drive_rel_path: m.object_path || m.drive_rel_path,
      size_bytes: m.size_bytes || 0,
    }} : null;
    return {{ subjects, items, sets, styles, voices, music }};
  }}

  async function compileKcEpisode() {{
    const {{ subjects, items, sets, styles, voices, music }} = buildKcSelectedAssets();
    const selectedVoiceCount = voices.filter((v) => v.selected).length;
    if (!subjects.length && !styles.length) {{
      showAlert("Select or randomize at least one cast portrait from people/ (<Picture 1..K>) before compiling.", "error");
      return;
    }}
    kcState.compiling = true;
    updateKcComposerButtons();
    const tel = $("kcCompilerTelemetry");
    tel.className = "compiler-telemetry";
    const voiceSummary = selectedVoiceCount > 0 ? `, ${{selectedVoiceCount}} voice(s)` : "";
    const styleSummary = styles.length > 0 ? `, ${{styles.length}} style ref(s)` : "";
    tel.innerHTML = kcState.level2Enabled
      ? `<div><strong>Compiling ${{kcState.clipCount}} Ref2VA clips via ${{kcState.backend}}</strong> &middot; channel: ${{kcState.channelId}} &middot; ${{subjects.length}} cast, ${{items.length}} asset(s), ${{sets.length}} set(s)${{styleSummary}}${{voiceSummary}}...</div>`
      : `<div><strong>Building ${{kcState.clipCount}} verbatim 6-section Ref2VA clip cards...</strong></div>`;
    try {{
      const curProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      const res = await apiFetch(chApi("/compile"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          clip_count: kcState.clipCount,
          multi_scenario: kcState.multiScenario,
          episode_mode: kcState.episodeMode,
          aspect_ratio: kcState.aspectRatio,
          visual_style: getEpisodeVisualStyleInputJS(),
          premise: $("kcPremiseInput").value.trim(),
          level2_enabled: kcState.level2Enabled,
          backend: kcState.backend,
          render_profile: kcState.profileId,
          steps: curProf.isBaseZeroLora ? normalizeBaseStepsJS(kcState.baseSteps) : undefined,
          autopilot: kcState.autopilot,
          subjects,
          items,
          sets,
          styles,
          voices,
          music,
        }}),
      }});
      kcState.draft = res.draft;
      if (res && res.draft && res.draft.render_profile && res.draft.render_profile.profile_id) {{
        kcState.profileId = normalizeKcProfileId(res.draft.render_profile.profile_id);
        if (res.draft.render_profile.steps === 20 || res.draft.render_profile.steps === 30) {{
          kcState.baseSteps = Number(res.draft.render_profile.steps);
        }}
      }}
      kcState.attachingClipIndex = null;
      kcState.attachingVoiceClipIndex = null;
      syncVisualStyleAndAutoProfileUI({{ skipRailRender: true }});
      renderKcDraft();
      const ct = (res.draft && res.draft.compiler_telemetry) || {{}};
      tel.textContent = "";
      if (!ct.level2_enabled) {{
        tel.className = "compiler-telemetry verbatim";
        const d = document.createElement("div");
        d.innerHTML = `<strong>Verbatim Mode (Prompt-Refiner OFF)</strong> &middot; 0 LLM calls &middot; ${{Number(ct.latency_ms || 0).toFixed(1)}} ms`;
        tel.appendChild(d);
      }} else {{
        tel.className = "compiler-telemetry";
        const d = document.createElement("div");
        const b = document.createElement("strong");
        b.textContent = `Compiled via ${{ct.backend || kcState.backend}}`;
        d.appendChild(b);
        d.appendChild(document.createTextNode(` · ${{(Number(ct.latency_ms || 0) / 1000).toFixed(1)}}s · Local Headless agy (0 word/shot caps)`));
        tel.appendChild(d);
      }}
      if (res.published_episode && res.published_episode.ok) {{
        showAlert(`Auto-Pilot published ${{res.published_episode.gcs_uri || res.published_episode.object_path || res.published_episode.drive_rel_path}} to GCS!`, "success");
        await loadKnightcoreChannel(kcState.channelId);
      }}
    }} catch (err) {{
      tel.className = "compiler-telemetry error";
      tel.textContent = "";
      const errDiv = document.createElement("div");
      const errCode = document.createElement("strong");
      errCode.textContent = `${{err.code || "COMPILE_ERROR"}}: `;
      errDiv.appendChild(errCode);
      errDiv.appendChild(document.createTextNode(err.message || "Compilation failed."));
      tel.appendChild(errDiv);
      const offerVerbatim = err.code === "AGY_UNAVAILABLE" || err.code === "AGY_TIMEOUT";
      if (offerVerbatim) {{
        const qv = document.createElement("button");
        qv.id = "kcQuickVerbatimBtn";
        qv.type = "button";
        qv.className = "btn-xs";
        qv.textContent = "Switch to Verbatim";
        qv.addEventListener("click", () => {{
          kcState.level2Enabled = false;
          updateKcComposerButtons();
        }});
        tel.appendChild(qv);
      }}
      showAlert(err.message, "error");
    }} finally {{
      kcState.compiling = false;
      updateKcComposerButtons();
      updateKcApproveBar();
    }}
  }}

  async function rerollKcClip(clipIndex, btnEl) {{
    if (!kcState.draft) return;
    if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = "Re-Rolling..."; }}
    const targetClip = (kcState.draft.clips || [])[clipIndex - 1];
    try {{
      const curProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      const res = await apiFetch(chApi("/reroll-clip"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          draft: kcState.draft,
          clip_index: clipIndex,
          num_frames: targetClip ? targetClip.num_frames : undefined,
          visual_style: getEpisodeVisualStyleInputJS(),
          render_profile: kcState.profileId,
          steps: curProf.isBaseZeroLora ? normalizeBaseStepsJS(kcState.baseSteps) : undefined,
          level2_enabled: kcState.level2Enabled,
          backend: kcState.backend,
        }}),
      }});
      kcState.draft = res.draft;
      syncVisualStyleAndAutoProfileUI({{ skipRailRender: true }});
      renderKcDraft();
      showAlert(`Re-rolled Clip ${{clipIndex}} in ${{(Number(res.latency_ms || 0) / 1000).toFixed(1)}}s (all sibling clips preserved).`, "success");
    }} catch (err) {{
      showAlert(err.message, "error");
    }} finally {{
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = `Re-Roll Clip ${{clipIndex}}`; }}
    }}
  }}

  // Multi-Channel Event Listeners
  $("wsTabRefs").addEventListener("click", () => setStudioWorkspace("refs"));
  $("wsTabKnightcore").addEventListener("click", () => setStudioWorkspace("knightcore"));
  $("kcToggleBibleBtn").addEventListener("click", () => $("chAestheticEditorDrawer").classList.toggle("open"));
  $("kcSyncBtn").addEventListener("click", () => loadKnightcoreChannel(kcState.channelId));

  if ($("channelSwitcherSelect")) {{
    $("channelSwitcherSelect").addEventListener("change", () => {{
      const nextCid = $("channelSwitcherSelect").value;
      if (nextCid && nextCid !== kcState.channelId) {{
        loadKnightcoreChannel(nextCid, {{ clearDraft: true, setActive: true }});
      }}
    }});
  }}
  if ($("openNewChannelModalBtn")) {{
    $("openNewChannelModalBtn").addEventListener("click", openNewChannelModal);
  }}
  if ($("kcCloseNewChannelModalBtn")) {{
    $("kcCloseNewChannelModalBtn").addEventListener("click", closeNewChannelModal);
  }}
  if ($("kcCancelNewChannelBtn")) {{
    $("kcCancelNewChannelBtn").addEventListener("click", closeNewChannelModal);
  }}
  if ($("newChannelModal")) {{
    $("newChannelModal").addEventListener("click", (ev) => {{
      if (ev.target === $("newChannelModal")) closeNewChannelModal();
    }});
  }}
  document.addEventListener("keydown", (ev) => {{
    if (ev.key === "Escape" && $("newChannelModal") && $("newChannelModal").classList.contains("open")) {{
      closeNewChannelModal();
    }}
  }});
  if ($("newChannelIdInput")) {{
    $("newChannelIdInput").addEventListener("input", () => {{
      kcState.newChannelSlugTouched = true;
      validateNewChannelSlug();
    }});
  }}
  if ($("newChannelTitleInput")) {{
    $("newChannelTitleInput").addEventListener("input", () => {{
      if (!kcState.newChannelSlugTouched) {{
        $("newChannelIdInput").value = slugifyChannelTitle($("newChannelTitleInput").value);
        validateNewChannelSlug();
      }}
    }});
  }}
  document.querySelectorAll("#newChannelPresets button[data-preset]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      const key = btn.dataset.preset;
      const preset = NEW_CHANNEL_PRESETS[key];
      if (!preset) return;
      $("newChannelVibeInput").value = preset.vibe;
      $("newChannelDialogueSelect").value = preset.dialogue;
      $("newChannelMusicSelect").value = preset.music;
      $("newChannelEpisodeModeSelect").value = preset.episodeMode;
      document.querySelectorAll("#newChannelPresets button[data-preset]").forEach((b) => {{
        b.className = b === btn ? "btn-xs btn-violet" : "btn-xs btn-ghost";
      }});
    }});
  }});
  if ($("newChannelSubmitBtn")) {{
    $("newChannelSubmitBtn").addEventListener("click", submitNewChannel);
  }}

  if ($("chSaveSettingsBtn")) {{
    $("chSaveSettingsBtn").addEventListener("click", saveChannelSettings);
  }}
  if ($("chDialogueModeToggle")) {{
    $("chDialogueModeToggle").addEventListener("change", () => {{
      kcState.dialogueMode = $("chDialogueModeToggle").value;
      if (kcState.draft) kcState.draft.dialogue_mode = kcState.dialogueMode;
      renderChannelIdentityAndSettings();
      updateKcApproveBar();
      if (kcState.draft) renderKcDraft();
    }});
  }}
  if ($("chMusicModeToggle")) {{
    $("chMusicModeToggle").addEventListener("change", () => {{
      kcState.musicMode = $("chMusicModeToggle").value;
      if (kcState.draft) kcState.draft.music_mode = kcState.musicMode;
      renderChannelIdentityAndSettings();
      renderKcMusic();
      updateKcApproveBar();
      if (kcState.draft) renderKcDraft();
    }});
  }}
  if ($("chEpisodeModeToggle")) {{
    $("chEpisodeModeToggle").addEventListener("change", () => {{
      kcState.episodeMode = $("chEpisodeModeToggle").value;
      kcState.multiScenario = kcState.episodeMode === "multi_scenario_montage";
      if (kcState.episodeMode === "custom_clip_builder") {{
        setKcBuilderMode("custom", {{ skipConfirm: true }});
      }} else {{
        setKcBuilderMode("montage", {{ skipConfirm: true }});
      }}
      if (kcState.draft) kcState.draft.episode_mode = kcState.episodeMode;
      renderChannelIdentityAndSettings();
      updateKcComposerButtons();
    }});
  }}

  // Spec 003: Aspect Ratio Toggle & Custom Clip Builder Event Listeners
  document.querySelectorAll("#kcAspectRatioGroup .ar-btn").forEach((btn) => {{
    btn.addEventListener("click", async () => {{
      const nextAr = normalizeAspectRatioJS(btn.dataset.ar);
      applyKcAspectRatioUI(nextAr, true);
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ aspect_ratio: nextAr }}),
        }});
      }} catch (err) {{
        showAlert(err.message || "Failed to save aspect ratio.", "error");
      }}
    }});
  }});

  if ($("kcBuilderModeCustomBtn")) {{
    $("kcBuilderModeCustomBtn").addEventListener("click", () => setKcBuilderMode("custom"));
  }}
  if ($("kcBuilderModeMontageBtn")) {{
    $("kcBuilderModeMontageBtn").addEventListener("click", () => setKcBuilderMode("montage"));
  }}
  document.querySelectorAll("#ccRefPickerTabs button[data-cctab]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      kcState.customClip.pickerTab = btn.dataset.cctab || "people";
      renderCustomClipComposer();
    }});
  }});
  if ($("ccClearRefsBtn")) {{
    $("ccClearRefsBtn").addEventListener("click", () => {{
      kcState.customClip.visualRefs = [];
      kcState.customClip.voiceRefs = [];
      syncVisualStyleAndAutoProfileUI({{ skipComposerRender: true }});
      renderCustomClipComposer();
    }});
  }}
  if ($("ccSituationInput")) {{
    $("ccSituationInput").addEventListener("input", () => renderCustomClipComposer());
  }}
  if ($("ccFramesSelect")) {{
    $("ccFramesSelect").addEventListener("change", () => {{
      kcState.customClip.frames = Number($("ccFramesSelect").value || 124);
    }});
  }}
  if ($("ccCameraStyleSelect")) {{
    $("ccCameraStyleSelect").addEventListener("change", () => {{
      kcState.customClip.cameraStyleId = $("ccCameraStyleSelect").value || "";
    }});
  }}
  if ($("ccVerbatimCheck")) {{
    $("ccVerbatimCheck").addEventListener("change", () => {{
      kcState.customClip.verbatim = Boolean($("ccVerbatimCheck").checked);
      renderCustomClipComposer();
    }});
  }}
  if ($("ccCompileAddBtn")) {{
    $("ccCompileAddBtn").addEventListener("click", compileAndAddCustomClip);
  }}

  document.querySelectorAll("#kcAssetsFilterBar button[data-kasset]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      kcState.assetsFilter = btn.dataset.kasset || "all";
      renderKcAssets();
    }});
  }});

  document.querySelectorAll("#kcKnightCountGroup .seg-opt").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      kcState.targetKnightCount = Math.max(1, Math.min(9, Number(btn.dataset.kcount || 2)));
      renderKcKnightCountBtns();
      persistKcPoolState();
    }});
  }});

  $("kcRandomizeKnightsBtn").addEventListener("click", () => {{
    const t0 = performance.now();
    const exclSet = new Set(kcState.excludedSubjectIds);
    const eligible = kcState.people.filter((p) => !exclSet.has(p.id));
    if (!eligible.length) {{
      $("kcEmptyPoolWarn").classList.add("show");
      showAlert("HTTP 400: Zero eligible cast portraits in people/ pool. Enable at least 1 person or upload a portrait before randomizing.", "error");
      return;
    }}
    const pool = eligible.slice();
    for (let i = pool.length - 1; i > 0; i--) {{
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = pool[i];
      pool[i] = pool[j];
      pool[j] = tmp;
    }}
    const k = Math.max(1, Math.min(kcState.targetKnightCount, pool.length, 9));
    kcState.selectedSubjectIds = pool.slice(0, k).map((p) => p.id);
    const dt = Math.max(0.1, performance.now() - t0).toFixed(1);
    $("kcKnightRandMetric").textContent = `${{dt}} ms · 0 tok`;
    renderKcCast();
    renderKcSets();
    renderKcVoices();
    updateKcApproveBar();
  }});

  $("kcRandomizeSetBtn").addEventListener("click", () => {{
    const t0 = performance.now();
    const exclSet = new Set(kcState.excludedSetIds);
    const eligible = kcState.sets.filter((s) => !exclSet.has(s.id));
    if (!eligible.length) {{
      kcState.selectedSetIds = [];
      showAlert("No optional sets marked In Pool — staying in 0-Set (Prompt-Only Location) mode.", "info");
    }} else {{
      const pick = eligible[Math.floor(Math.random() * eligible.length)];
      kcState.selectedSetIds = [pick.id];
    }}
    const dt = Math.max(0.1, performance.now() - t0).toFixed(1);
    $("kcSetRandMetric").textContent = `${{dt}} ms · 0 tok`;
    renderKcSets();
    updateKcApproveBar();
  }});

  $("kcClearSetsBtn").addEventListener("click", () => {{
    kcState.selectedSetIds = [];
    renderKcSets();
    updateKcApproveBar();
    showAlert("Cleared optional sets — running in 0-Set (Prompt-Only Location) mode.", "info");
  }});

  $("kcRandomSeedBtn").addEventListener("click", () => {{
    const t0 = performance.now();
    const enabled = (kcState.seedBank || []).filter((s) => s.enabled !== false && String(s.text || "").trim());
    if (!enabled.length) {{
      $("kcEmptySeedBankWarn").classList.add("show");
      showAlert("HTTP 400: Seed Bank has 0 enabled seeds. Enable or add a seed, or type a custom premise.", "error");
      return;
    }}
    const candidates = enabled.length >= 2
      ? enabled.filter((s) => s.id !== kcState.lastRandomSeedId)
      : enabled;
    const pool = candidates.length ? candidates : enabled;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    kcState.activeSeedId = pick.id;
    kcState.lastRandomSeedId = pick.id;
    $("kcPremiseInput").value = pick.text;
    const dt = Math.max(0.1, performance.now() - t0).toFixed(1);
    $("kcSeedRandMetric").textContent = `${{dt}} ms · 0 tok`;
    renderKcSeeds();
    renderKcAssets();
    apiFetch(chApi("/settings"), {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ last_random_seed_id: pick.id }}),
    }}).catch(() => {{}});
  }});

  $("kcToggleSeedBankBtn").addEventListener("click", () => {{
    kcState.seedDrawerOpen = !kcState.seedDrawerOpen;
    $("kcSeedBankDrawer").classList.toggle("collapsed", !kcState.seedDrawerOpen);
    renderKcSeeds();
  }});

  document.querySelectorAll("#kcSeedFilters .filter-pill").forEach((pill) => {{
    pill.addEventListener("click", () => {{
      kcState.seedFilter = pill.dataset.filter || "all";
      document.querySelectorAll("#kcSeedFilters .filter-pill").forEach((p) => {{
        p.classList.toggle("active", (p.dataset.filter || "all") === kcState.seedFilter);
      }});
      renderKcSeeds();
    }});
  }});

  $("kcOpenAddSeedBtn").addEventListener("click", () => {{
    kcState.editingSeedId = null;
    $("kcSeedTitleInput").value = "";
    $("kcSeedTagSelect").value = "custom";
    $("kcSeedTextInput").value = "";
    $("kcSeedForm").classList.add("open");
  }});

  $("kcCancelSeedFormBtn").addEventListener("click", () => {{
    kcState.editingSeedId = null;
    $("kcSeedForm").classList.remove("open");
  }});

  $("kcSaveSeedFormBtn").addEventListener("click", async () => {{
    const text = $("kcSeedTextInput").value.trim();
    if (!text) {{
      showAlert("Enter non-empty seed text before saving.", "warn");
      return;
    }}
    const title = $("kcSeedTitleInput").value.trim();
    const tag = $("kcSeedTagSelect").value || "custom";
    try {{
      if (kcState.editingSeedId) {{
        await mutateKcSeedBank({{ action: "update", id: kcState.editingSeedId, title, tag, text }});
      }} else {{
        const res = await mutateKcSeedBank({{ action: "add", title, tag, text }});
        if (res && Array.isArray(res.seed_bank) && res.seed_bank.length) {{
          kcState.activeSeedId = res.seed_bank[0].id;
          $("kcPremiseInput").value = res.seed_bank[0].text;
          renderKcSeeds();
          renderKcAssets();
        }}
      }}
      kcState.editingSeedId = null;
      $("kcSeedForm").classList.remove("open");
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  $("kcResetSeedsBtn").addEventListener("click", async () => {{
    try {{
      const res = await mutateKcSeedBank({{ action: "reset_defaults" }});
      const count = (res && Array.isArray(res.seed_bank)) ? res.seed_bank.length : 0;
      showAlert(`Restored ${{count}} default seeds for "${{kcState.channelId}}".`, "info");
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  // FS-028: Whole-Episode Visual Style, Base 20/30 Steps & Channel Default Style Listeners
  if ($("kcVisualStylePresetSelect")) {{
    $("kcVisualStylePresetSelect").addEventListener("change", () => {{
      const nextPreset = $("kcVisualStylePresetSelect").value || "photorealistic";
      kcState.visualStylePreset = nextPreset;
      if (nextPreset === "low_poly_ps2" || nextPreset === "claymation") {{
        kcState.visualStylePrompt = KC_VISUAL_STYLE_PRESETS[nextPreset].prompt;
        if ($("kcVisualStylePromptInput")) $("kcVisualStylePromptInput").value = kcState.visualStylePrompt;
      }} else if (nextPreset === "photorealistic") {{
        kcState.visualStylePrompt = "";
        if ($("kcVisualStylePromptInput")) $("kcVisualStylePromptInput").value = "";
      }} else if (nextPreset === "custom") {{
        if ($("kcVisualStylePromptInput")) $("kcVisualStylePromptInput").focus();
      }}
      syncVisualStyleAndAutoProfileUI();
    }});
  }}
  if ($("kcVisualStylePromptInput")) {{
    $("kcVisualStylePromptInput").addEventListener("input", () => {{
      const val = $("kcVisualStylePromptInput").value;
      kcState.visualStylePrompt = val;
      if (val.trim() && kcState.visualStylePreset === "photorealistic") {{
        kcState.visualStylePreset = "custom";
        if ($("kcVisualStylePresetSelect")) $("kcVisualStylePresetSelect").value = "custom";
      }} else if (!val.trim() && kcState.visualStylePreset === "custom") {{
        kcState.visualStylePreset = "photorealistic";
        if ($("kcVisualStylePresetSelect")) $("kcVisualStylePresetSelect").value = "photorealistic";
      }}
      syncVisualStyleAndAutoProfileUI();
    }});
  }}
  document.querySelectorAll("#kcBaseStepsGroup button[data-bsteps]").forEach((btn) => {{
    btn.addEventListener("click", async () => {{
      const nextSteps = normalizeBaseStepsJS(btn.dataset.bsteps);
      kcState.baseSteps = nextSteps;
      const nextPid = nextSteps === 20 ? "base_20step" : "base_30step";
      kcState.profileId = nextPid;
      syncVisualStyleAndAutoProfileUI({{ forceBase: true, skipRailRender: true }});
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ profile_id: nextPid, steps: nextSteps, base_steps: nextSteps, strict: false }}),
        }});
      }} catch (err) {{
        showAlert(err.message || "Failed to persist Base step count.", "error");
      }}
    }});
  }});
  if ($("kcSwitchToBaseFromTurboBtn")) {{
    $("kcSwitchToBaseFromTurboBtn").addEventListener("click", async () => {{
      const nextSteps = normalizeBaseStepsJS(kcState.baseSteps);
      const nextPid = nextSteps === 20 ? "base_20step" : "base_30step";
      kcState.profileId = nextPid;
      syncVisualStyleAndAutoProfileUI({{ forceBase: true, skipRailRender: true }});
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ profile_id: nextPid, steps: nextSteps, base_steps: nextSteps, strict: false }}),
        }});
      }} catch (_e) {{}}
    }});
  }}
  if ($("kcClearStaleDraftBtn")) {{
    $("kcClearStaleDraftBtn").addEventListener("click", () => {{
      kcState.draft = null;
      kcState.attachingClipIndex = null;
      kcState.attachingVoiceClipIndex = null;
      syncVisualStyleAndAutoProfileUI({{ skipRailRender: true }});
      renderKcDraft();
    }});
  }}
  if ($("chDefaultStylePresetSelect")) {{
    $("chDefaultStylePresetSelect").addEventListener("change", () => {{
      const p = $("chDefaultStylePresetSelect").value || "photorealistic";
      if ($("chDefaultStylePromptInput")) {{
        if (p === "low_poly_ps2" || p === "claymation") {{
          $("chDefaultStylePromptInput").value = KC_VISUAL_STYLE_PRESETS[p].prompt;
        }} else if (p === "photorealistic") {{
          $("chDefaultStylePromptInput").value = "";
        }} else {{
          $("chDefaultStylePromptInput").focus();
        }}
      }}
    }});
  }}
  if ($("newChannelStylePresetSelect")) {{
    $("newChannelStylePresetSelect").addEventListener("change", () => {{
      const p = $("newChannelStylePresetSelect").value || "photorealistic";
      if ($("newChannelStylePromptInput")) {{
        if (p === "low_poly_ps2" || p === "claymation") {{
          $("newChannelStylePromptInput").value = KC_VISUAL_STYLE_PRESETS[p].prompt;
        }} else if (p === "photorealistic") {{
          $("newChannelStylePromptInput").value = "";
        }} else {{
          $("newChannelStylePromptInput").focus();
        }}
      }}
    }});
  }}

  document.querySelectorAll("#kcProfileGrid .profile-card").forEach((card) => {{
    card.addEventListener("click", async () => {{
      let pid = card.dataset.profile;
      const effStyle = getActiveEpisodeVisualStyleJS();
      if (pid === "realism_30step" && effStyle.is_stylized) {{
        pid = normalizeBaseStepsJS(kcState.baseSteps) === 20 ? "base_20step" : "base_30step";
      }}
      applyKcProfileUI(pid);
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{
            profile_id: pid,
            steps: (KC_PROFILES[pid] && KC_PROFILES[pid].isBaseZeroLora) ? normalizeBaseStepsJS(kcState.baseSteps) : undefined,
            strict: false,
          }}),
        }});
        if (kcState.draft) {{
          const r = await apiFetch(chApi(""));
          if (r && r.sticky_render_profile) kcState.draft.render_profile = r.sticky_render_profile;
        }}
      }} catch (err) {{
        showAlert(err.message, "error");
      }}
    }});
  }});

  document.querySelectorAll("#kcClipCountGroup .seg-opt").forEach((btn) => {{
    btn.addEventListener("click", async () => {{
      kcState.clipCount = Number(btn.dataset.clips || 6);
      updateKcComposerButtons();
      updateKcApproveBar();
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ default_clip_count: kcState.clipCount }}),
        }});
      }} catch (_e) {{}}
    }});
  }});

  if ($("kcMultiScenarioCheck")) {{
    $("kcMultiScenarioCheck").addEventListener("change", () => {{
      kcState.multiScenario = $("kcMultiScenarioCheck").checked;
      kcState.episodeMode = kcState.multiScenario ? "multi_scenario_montage" : "continuous_narrative";
      renderChannelIdentityAndSettings();
      updateKcComposerButtons();
    }});
  }}

  $("kcL2OnBtn").addEventListener("click", () => {{
    kcState.level2Enabled = true;
    updateKcComposerButtons();
  }});
  $("kcL2OffBtn").addEventListener("click", () => {{
    kcState.level2Enabled = false;
    updateKcComposerButtons();
    const tel = $("kcCompilerTelemetry");
    tel.className = "compiler-telemetry verbatim";
    tel.innerHTML = `<div><strong>Verbatim Mode (Prompt-Refiner OFF)</strong> &middot; 0 LLM calls &middot; Direct 6-section Ref2VA clip authoring</div>`;
  }});
  $("kcBackendSelect").addEventListener("change", async () => {{
    kcState.backend = $("kcBackendSelect").value;
    try {{
      await apiFetch(chApi("/settings"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ compiler_backend: kcState.backend }}),
      }});
    }} catch (_e) {{}}
  }});
  $("kcAutopilotCheck").addEventListener("change", async () => {{
    kcState.autopilot = $("kcAutopilotCheck").checked;
    updateKcComposerButtons();
    try {{
      await apiFetch(chApi("/settings"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ autopilot: kcState.autopilot }}),
      }});
    }} catch (_e) {{}}
  }});
  if ($("kcWatermarkCheck")) {{
    $("kcWatermarkCheck").addEventListener("change", async () => {{
      kcState.watermarkEnabled = Boolean($("kcWatermarkCheck").checked);
      if ($("kcWatermarkLabel")) $("kcWatermarkLabel").classList.toggle("on-crimson", kcState.watermarkEnabled);
      if (kcState.draft) {{
        kcState.draft.watermark_enabled = kcState.watermarkEnabled;
        kcState.draft.post_processing = {{
          watermark: {{ enabled: kcState.watermarkEnabled, duration_sec: 3.0 }},
        }};
      }}
      updateKcApproveBar();
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ watermark_enabled: kcState.watermarkEnabled }}),
        }});
      }} catch (_e) {{}}
    }});
  }}
  if ($("swapWatermarkCheck")) {{
    $("swapWatermarkCheck").addEventListener("change", async () => {{
      swapState.watermarkEnabled = Boolean($("swapWatermarkCheck").checked);
      if ($("swapWatermarkHint")) {{
        $("swapWatermarkHint").textContent = swapState.watermarkEnabled
          ? "ON · Applied automatically on Full Swap export"
          : "OFF · Raw swapped MP4 exported without watermark";
      }}
      updateSwapApproveBar();
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ watermark_enabled: swapState.watermarkEnabled }}),
        }});
      }} catch (_e) {{}}
    }});
  }}

  function renderWmDriveVideoSelect(preferredFileId = null) {{
    const sel = $("wmDriveVideoSelect");
    const applyBtn = $("wmApplyNowBtn");
    const hint = $("wmDriveVideoHint");
    if (!sel) return;
    const prevVal = preferredFileId || sel.value || "";
    sel.textContent = "";
    const videos = Array.isArray(wmState.videos) ? wmState.videos : [];
    if (!videos.length) {{
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = wmState.loading
        ? "Loading GCS videos..."
        : "No videos found in GCS (render an episode/swap or upload to refs/videos/)";
      sel.appendChild(opt);
      if (applyBtn) applyBtn.disabled = true;
      return;
    }}
    for (const v of videos) {{
      const opt = document.createElement("option");
      opt.value = v.file_id;
      const sizeTxt = v.size_bytes ? ` · ${{fmtBytes(v.size_bytes)}}` : "";
      const tag = v.already_watermarked
        ? " [Already Watermarked]"
        : (v.has_watermarked_sibling ? " [Has _watermarked sibling]" : "");
      opt.textContent = `${{v.label || v.name}}${{sizeTxt}}${{tag}}`;
      sel.appendChild(opt);
    }}
    if (prevVal && videos.some((v) => v.file_id === prevVal)) {{
      sel.value = prevVal;
    }} else {{
      const firstClean = videos.find((v) => !v.already_watermarked);
      sel.value = firstClean ? firstClean.file_id : videos[0].file_id;
    }}
    updateWmSelectedVideoUI();
  }}

  function updateWmSelectedVideoUI() {{
    const sel = $("wmDriveVideoSelect");
    const applyBtn = $("wmApplyNowBtn");
    const hint = $("wmDriveVideoHint");
    if (!sel || !applyBtn) return;
    const chosen = (wmState.videos || []).find((v) => v.file_id === sel.value) || null;
    const busy = Boolean(wmState.activeJobId);
    if (!chosen) {{
      applyBtn.disabled = true;
      return;
    }}
    if (chosen.already_watermarked) {{
      applyBtn.disabled = true;
      applyBtn.textContent = "Already Watermarked";
      if (hint) {{
        hint.textContent = `"${{chosen.name}}" already has the PLATODOOM CRT watermark applied. Pick an unwatermarked source video to avoid double-watermarking.`;
      }}
    }} else {{
      applyBtn.disabled = busy;
      applyBtn.textContent = busy ? "Processing..." : "Apply 3s CRT Watermark";
      if (hint) {{
        const stem = String(chosen.name || "video").replace(/\\.[^.]+$/, "");
        hint.textContent = `Non-destructive: streams "${{chosen.name}}" from GCS, applies the 3.0s centered PLATODOOM Y-axis CRT glitch + full-frame CRT shutdown + subtle audio, saves "${{stem}}_watermarked.mp4" in GCS, and refreshes the web feed package.`;
      }}
    }}
  }}

  async function loadWmDriveVideos(preferredFileId = null) {{
    wmState.loading = true;
    renderWmDriveVideoSelect(preferredFileId);
    try {{
      const data = await apiFetch(`/api/watermark/videos?channel_id=${{encodeURIComponent(kcState.channelId || "knightcore")}}`);
      wmState.videos = Array.isArray(data && data.videos) ? data.videos : [];
    }} catch (err) {{
      wmState.videos = [];
      showAlert(err.message || "Failed to list GCS videos for watermarking.", "error");
    }} finally {{
      wmState.loading = false;
      renderWmDriveVideoSelect(preferredFileId);
    }}
  }}

  function setWmOnDemandOpen(open, preferredFileId = null) {{
    wmState.open = Boolean(open);
    const panel = $("wmOnDemandPanel");
    const btn = $("wmOnDemandToggleBtn");
    if (panel) panel.classList.toggle("open", wmState.open);
    if (btn) btn.classList.toggle("btn-primary", wmState.open);
    if (wmState.open) {{
      loadWmDriveVideos(preferredFileId);
      if (panel && typeof panel.scrollIntoView === "function") {{
        panel.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
      }}
    }}
  }}

  function renderWmJobState(job) {{
    if (!job) return;
    const pWrap = $("wmProgressWrap");
    const pMsg = $("wmProgressMsg");
    const pPct = $("wmProgressPct");
    const pFill = $("wmProgressFill");
    const rBox = $("wmResultBox");
    const rTitle = $("wmResultTitle");
    const rLink = $("wmResultDriveLink");
    const rVid = $("wmResultVideo");

    if (pWrap) pWrap.classList.add("show");
    if (pMsg) pMsg.textContent = job.message || job.stage || "";
    const pct = Math.max(0, Math.min(100, Number(job.progress_pct || 0)));
    if (pPct) pPct.textContent = job.state === "failed" ? "FAILED" : `${{pct}}%`;
    if (pFill) pFill.style.width = `${{pct}}%`;

    if (job.state === "completed" && job.output) {{
      wmState.activeJobId = null;
      if (rBox) rBox.classList.add("show");
      if (rTitle) rTitle.textContent = `Saved ${{job.output.name}} (${{job.output.width}}×${{job.output.height}} · ${{job.output.duration_sec}}s · ${{fmtBytes(job.output.size_bytes || 0)}})`;
      if (rLink) rLink.href = job.output.web_view_link || "#";
      if (rVid && job.output.media_url) {{
        rVid.src = job.output.media_url;
      }}
      updateWmSelectedVideoUI();
    }} else if (job.state === "failed") {{
      wmState.activeJobId = null;
      if (rBox) rBox.classList.remove("show");
      updateWmSelectedVideoUI();
    }}
  }}

  async function pollWmJobStatus(jobId) {{
    if (wmState.pollTimer) {{
      clearTimeout(wmState.pollTimer);
      wmState.pollTimer = null;
    }}
    if (!jobId) return;
    try {{
      const res = await apiFetch(`/api/watermark/jobs/${{encodeURIComponent(jobId)}}`);
      const job = res && res.job;
      if (!job) return;
      renderWmJobState(job);
      if (job.active) {{
        wmState.pollTimer = setTimeout(() => pollWmJobStatus(jobId), 1200);
      }} else if (job.state === "completed") {{
        showAlert(`Watermarked video "${{job.output && job.output.name}}" saved to GCS!`, "success");
        await loadWmDriveVideos();
        if (kcState.loaded) await loadKnightcoreChannel(kcState.channelId);
      }} else if (job.state === "failed") {{
        showAlert(job.error || "On-demand watermark failed.", "error");
      }}
    }} catch (_err) {{
      if (wmState.activeJobId === jobId) {{
        wmState.pollTimer = setTimeout(() => pollWmJobStatus(jobId), 2500);
      }}
    }}
  }}

  async function startOnDemandWatermark(targetOverride = null) {{
    const sel = $("wmDriveVideoSelect");
    const chosen = targetOverride || ((wmState.videos || []).find((v) => v.file_id === (sel && sel.value)) || null);
    if (!chosen || (!chosen.object_path && !chosen.file_id)) {{
      showAlert("Select a GCS video first.", "error");
      return;
    }}
    if ($("wmResultBox")) $("wmResultBox").classList.remove("show");
    try {{
      const res = await apiFetch("/api/watermark/apply", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          file_id: chosen.file_id || "",
          object_path: chosen.object_path || "",
          filename: chosen.name || "",
          source_kind: chosen.source_kind || "gcs",
          channel_id: chosen.channel_id || null,
          channel_title: chosen.channel_title || null,
          video_id: chosen.video_id || null,
          video_kind: chosen.video_kind || null,
        }}),
      }});
      const job = res && res.job;
      if (job && job.job_id) {{
        wmState.activeJobId = job.job_id;
        renderWmJobState(job);
        updateWmSelectedVideoUI();
        pollWmJobStatus(job.job_id);
      }}
    }} catch (err) {{
      showAlert(err.message || "Could not start on-demand watermark job.", "error");
    }}
  }}

  function triggerQuickOnDemandWatermark(videoObj) {{
    setWmOnDemandOpen(true, videoObj && videoObj.file_id ? videoObj.file_id : null);
    startOnDemandWatermark(videoObj);
  }}

  if ($("wmOnDemandToggleBtn")) {{
    $("wmOnDemandToggleBtn").addEventListener("click", () => setWmOnDemandOpen(!wmState.open));
  }}
  if ($("wmClosePanelBtn")) {{
    $("wmClosePanelBtn").addEventListener("click", () => setWmOnDemandOpen(false));
  }}
  if ($("wmRefreshVideosBtn")) {{
    $("wmRefreshVideosBtn").addEventListener("click", () => loadWmDriveVideos());
  }}
  if ($("wmDriveVideoSelect")) {{
    $("wmDriveVideoSelect").addEventListener("change", updateWmSelectedVideoUI);
  }}
  if ($("wmApplyNowBtn")) {{
    $("wmApplyNowBtn").addEventListener("click", () => startOnDemandWatermark(null));
  }}
  $("kcGenerateBtn").addEventListener("click", compileKcEpisode);
  $("kcResetDraftBtn").addEventListener("click", () => {{
    kcState.draft = null;
    kcState.attachingClipIndex = null;
    kcState.attachingVoiceClipIndex = null;
    renderKcDraft();
  }});
  $("kcPublishBtn").addEventListener("click", async () => {{
    if (!kcState.draft) return;
    $("kcPublishBtn").disabled = true;
    try {{
      syncDraftPromptsForProfile(kcState.profileId);
      syncKcDraftAssetsAndMusic();
      kcState.draft.watermark_enabled = Boolean(kcState.watermarkEnabled);
      kcState.draft.post_processing = {{
        watermark: {{ enabled: Boolean(kcState.watermarkEnabled), duration_sec: 3.0 }},
      }};
      const res = await apiFetch(chApi("/episodes/publish"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ episode: kcState.draft }}),
      }});
      const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      showAlert(`Published ${{res.gcs_uri || res.object_path || res.drive_rel_path}} (${{res.verified_assets_count}} GCS assets verified). Ready for ${{p.notebookName}}!`, "success");
      await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      showAlert(err.message, "error");
    }} finally {{
      updateKcApproveBar();
    }}
  }});
  if ($("kcOpenColabTabBtn")) {{
    $("kcOpenColabTabBtn").addEventListener("click", () => {{
      launchKcColabRun("open_tab", {{ fromDraft: true, buttonEl: $("kcOpenColabTabBtn") }});
    }});
  }}
  if ($("kcAutorunColabBtn")) {{
    $("kcAutorunColabBtn").addEventListener("click", () => {{
      launchKcColabRun("autorun", {{ fromDraft: true, buttonEl: $("kcAutorunColabBtn") }});
    }});
  }}
  if ($("kcStopColabAutorunBtn")) {{
    $("kcStopColabAutorunBtn").addEventListener("click", stopKcColabAutorun);
  }}

  $("kcUploadSetBtn").addEventListener("click", () => $("kcSetFileInput").click());
  $("kcSetFileInput").addEventListener("change", async (ev) => {{
    const files = Array.from(ev.target.files || []);
    ev.target.value = "";
    for (const f of files) {{
      try {{
        const fd = new FormData();
        fd.append("file", f, f.name);
        await apiFetch(chApi("/sets/upload"), {{ method: "POST", body: fd }});
        showAlert(`Uploaded set "${{f.name}}" to ${{kcState.channelId}}/sets/.`, "success");
      }} catch (err) {{
        showAlert(err.message, "error");
      }}
    }}
    await loadKnightcoreChannel(kcState.channelId);
  }});

  if ($("kcUploadVoiceBtn") && $("kcVoiceFileInput")) {{
    $("kcUploadVoiceBtn").addEventListener("click", () => $("kcVoiceFileInput").click());
    $("kcVoiceFileInput").addEventListener("change", async (ev) => {{
      const f = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (!f) return;
      const btn = $("kcUploadVoiceBtn");
      const statusEl = $("kcVoiceUploadStatus");
      btn.disabled = true;
      btn.textContent = "Uploading...";
      if (statusEl) {{
        statusEl.style.display = "block";
        statusEl.style.color = "#bae6fd";
        statusEl.textContent = `Uploading "${{f.name}}" to Drive voices/...`;
      }}
      try {{
        const fd = new FormData();
        fd.append("file", f, f.name);
        const uploaded = await apiFetch(chApi("/voices/upload"), {{ method: "POST", body: fd }});
        const uploadedId = (uploaded && uploaded.file && uploaded.file.id) || (uploaded && uploaded.id) || null;
        let autoSelected = false;
        if (uploadedId && !(kcState.selectedVoices || []).some((sv) => sv.id === uploadedId) && (kcState.selectedVoices || []).length < 3) {{
          const usedSubjIds = new Set((kcState.selectedVoices || []).map((sv) => sv.targetSubjectId).filter(Boolean));
          const nextFreeSubjId = (kcState.selectedSubjectIds || []).find((sid) => !usedSubjIds.has(sid)) || null;
          kcState.selectedVoices = (kcState.selectedVoices || []).slice();
          kcState.selectedVoices.push({{
            id: uploadedId,
            targetRole: nextFreeSubjId ? "subject" : "narrator",
            targetSubjectId: nextFreeSubjId,
            language: "English",
          }});
          autoSelected = true;
        }}
        const durVal = uploaded && uploaded.duration_sec != null ? Number(uploaded.duration_sec) : NaN;
        const durTxt = Number.isFinite(durVal) ? ` (${{durVal.toFixed(1)}}s)` : "";
        if (statusEl) {{
          statusEl.style.color = "#86efac";
          statusEl.textContent = autoSelected
            ? `Uploaded & selected "${{f.name}}"${{durTxt}} as voice reference.`
            : `Uploaded "${{f.name}}"${{durTxt}} to voices/ (3/3 voice slots already selected).`;
        }}
        showAlert(`Uploaded voice reference "${{f.name}}"${{durTxt}} to voices/.`, "success");
        await loadKnightcoreChannel(kcState.channelId);
        loadLibrary();
      }} catch (err) {{
        if (statusEl) {{
          statusEl.style.color = "#fca5a5";
          statusEl.textContent = `Upload failed: ${{err.message}}`;
        }}
        showAlert(err.message, "error");
      }} finally {{
        btn.disabled = false;
        btn.textContent = "+ Upload Voice";
      }}
    }});
  }}

  $("kcUploadMusicBtn").addEventListener("click", () => $("kcMusicFileInput").click());
  $("kcMusicFileInput").addEventListener("change", async (ev) => {{
    const f = ev.target.files && ev.target.files[0];
    ev.target.value = "";
    if (!f) return;
    try {{
      const fd = new FormData();
      fd.append("file", f, f.name);
      await apiFetch(chApi("/music/upload"), {{ method: "POST", body: fd }});
      showAlert(`Uploaded music track "${{f.name}}" to ${{kcState.channelId}}/music/.`, "success");
      await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  // -------------------------------------------------------------------------
  // Video-to-Video Character Swap LoRA V1.5 Controller (H3 Relay 2.0 + SAM 3.1)
  // -------------------------------------------------------------------------
  function computeH3CanvasJS(rawW, rawH, cap = "768") {{
    const w = Math.max(1, Number(rawW || 1344));
    const h = Math.max(1, Number(rawH || 736));
    const normCap = String(cap || "768").replace(/p$/i, "");
    const maxPixels = normCap === "480" ? 500000 : 1000000;
    const minSide = 256;
    const scale = Math.sqrt(maxPixels / (w * h));
    const tw = Math.max(minSide, Math.round((w * scale) / 32) * 32);
    const th = Math.max(minSide, Math.round((h * scale) / 32) * 32);
    return {{ width: tw, height: th }};
  }}

  function estimateRelayWindowsJS(durSec) {{
    const d = Number(durSec || 0);
    if (!Number.isFinite(d) || d <= 0) return 0;
    const totalF = Math.max(1, Math.round(d * 24));
    if (totalF <= 124) return 1;
    const stride = 124 - 18; // 106 new frames per continuation window
    return 1 + Math.ceil((totalF - 124) / stride);
  }}

  function getSelectedSwapVideo() {{
    return (swapState.videos || []).find((v) => v.id === swapState.selectedVideoId) || null;
  }}

  function getSelectedSwapCharacter() {{
    return (swapState.people || []).find((p) => p.id === swapState.selectedCharacterId) || null;
  }}

  function updateSwapGeometryAndAdvisory() {{
    const vid = getSelectedSwapVideo();
    const geoEl = $("swapVideoGeometryNote");
    const warnEl = $("swapLongClipWarn");
    const warnTxt = $("swapLongClipWarnText");
    if (!vid || !geoEl) {{
      if (warnEl) warnEl.classList.remove("show");
      return;
    }}
    const totalDur = Number(vid.duration_sec || 0);
    const startSec = Math.max(0, Number(swapState.startSec || 0));
    const durInput = Math.max(0, Number(swapState.durationSec || 0));
    const effDur = durInput > 0
      ? Math.min(durInput, Math.max(0, totalDur - startSec))
      : Math.max(0, totalDur - startSec);
    const canvas = computeH3CanvasJS(vid.width || 1344, vid.height || 736, swapState.resolutionCap);
    const windows = estimateRelayWindowsJS(effDur || totalDur);
    const isHero = swapState.profileId === "swap_hero_30step";
    const etaLo = isHero ? windows * 7 : windows * 1;
    const etaHi = isHero ? windows * 9 : windows * 2;
    const audioStr = vid.has_audio === false ? "Silent (auto-padded)" : "Has Audio (preserved)";
    const sliceStr = durInput > 0
      ? `Slice: ${{startSec.toFixed(1)}}s → ${{(startSec + effDur).toFixed(1)}}s (${{effDur.toFixed(1)}}s)`
      : (startSec > 0 ? `Trim from ${{startSec.toFixed(1)}}s (${{effDur.toFixed(1)}}s)` : `Full clip (${{totalDur.toFixed(1)}}s)`);
    geoEl.textContent = `Output: ${{canvas.width}}×${{canvas.height}} @ 24fps (${{swapState.resolutionCap}}) · ${{sliceStr}} · ${{windows}} Relay window${{windows === 1 ? "" : "s"}} · ${{audioStr}} · Est. ~${{etaLo}}–${{etaHi}}m on A100`;

    if (warnEl && warnTxt) {{
      if (effDur > 30.0) {{
        warnTxt.textContent = `Long clip advisory (${{effDur.toFixed(1)}}s, ~${{windows}} windows, est. ~${{etaLo}}–${{etaHi}} min in ${{isHero ? "30-Step Hero" : "8-Step Turbo"}} mode). Consider testing a cheap 5s slice first!`;
        warnEl.classList.add("show");
      }} else {{
        warnEl.classList.remove("show");
      }}
    }}
  }}

  function renderSwapVideos() {{
    const grid = $("swapVideoGrid");
    if (!grid) return;
    grid.textContent = "";
    const videos = Array.isArray(swapState.videos) ? swapState.videos : [];
    const validIds = new Set(videos.map((v) => v.id));
    if (swapState.selectedVideoId && !validIds.has(swapState.selectedVideoId)) {{
      swapState.selectedVideoId = null;
    }}
    if ($("swapVideoCountBadge")) {{
      $("swapVideoCountBadge").innerHTML = `<strong>${{videos.length}}</strong> video${{videos.length === 1 ? "" : "s"}}`;
    }}
    if (!videos.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11.5px;color:var(--text-dim);padding:6px 2px;";
      empty.textContent = "No source videos in Drive videos/ yet. Drop an .mp4 or .mov above to upload directly.";
      grid.appendChild(empty);
    }} else {{
      for (const v of videos) {{
        const isSel = v.id === swapState.selectedVideoId;
        const tile = document.createElement("div");
        tile.className = `swap-video-tile ${{isSel ? "selected" : ""}}`;
        tile.addEventListener("click", () => {{
          swapState.selectedVideoId = isSel ? null : v.id;
          renderSwapVideos();
          updateSwapApproveBar();
        }});

        const thumb = document.createElement("div");
        thumb.className = "swap-video-thumb";
        if (v.thumbnail_url) {{
          const img = document.createElement("img");
          img.src = v.thumbnail_url;
          img.alt = v.name;
          img.loading = "lazy";
          thumb.appendChild(img);
        }}
        const slot = document.createElement("span");
        slot.className = "swap-slot-badge";
        slot.textContent = isSel ? "<Video 1>" : "VIDEO";
        thumb.appendChild(slot);
        if (Number.isFinite(Number(v.duration_sec)) && Number(v.duration_sec) > 0) {{
          const db = document.createElement("span");
          db.className = "swap-dur-badge";
          db.textContent = `${{Number(v.duration_sec).toFixed(1)}}s`;
          thumb.appendChild(db);
        }}

        const foot = document.createElement("div");
        foot.className = "swap-tile-foot";
        const nm = document.createElement("div");
        nm.className = "swap-tile-name";
        nm.textContent = v.name;
        nm.title = v.name;
        const meta = document.createElement("div");
        meta.className = "swap-tile-meta";
        const parts = [];
        if (v.width && v.height) parts.push(`${{v.width}}×${{v.height}}`);
        if (v.has_audio === false) parts.push("Silent");
        else if (v.has_audio === true) parts.push("Audio");
        const wEst = v.estimated_window_count || v.estimated_windows || estimateRelayWindowsJS(v.duration_sec || 0);
        if (wEst) parts.push(`${{wEst}}w`);
        meta.textContent = parts.join(" · ") || fmtBytes(v.size_bytes || 0);
        foot.appendChild(nm);
        foot.appendChild(meta);
        tile.appendChild(thumb);
        tile.appendChild(foot);
        grid.appendChild(tile);
      }}
    }}

    const selVid = getSelectedSwapVideo();
    const wrap = $("swapVideoPreviewWrap");
    const player = $("swapVideoPlayer");
    if (selVid && wrap && player) {{
      wrap.classList.add("show");
      const nextSrc = selVid.media_url || "";
      if (player.dataset.boundSrc !== nextSrc) {{
        player.dataset.boundSrc = nextSrc;
        if (selVid.thumbnail_url) player.poster = selVid.thumbnail_url;
        player.src = nextSrc;
      }}
      updateSwapGeometryAndAdvisory();
    }} else if (wrap && player) {{
      wrap.classList.remove("show");
      if (player.dataset.boundSrc) {{
        player.pause();
        player.removeAttribute("src");
        player.dataset.boundSrc = "";
      }}
      if ($("swapLongClipWarn")) $("swapLongClipWarn").classList.remove("show");
    }}
  }}

  function renderSwapCharacters() {{
    const grid = $("swapCharGrid");
    if (!grid) return;
    grid.textContent = "";
    const people = Array.isArray(swapState.people) ? swapState.people : [];
    const validIds = new Set(people.map((p) => p.id));
    if (swapState.selectedCharacterId && !validIds.has(swapState.selectedCharacterId)) {{
      swapState.selectedCharacterId = null;
    }}
    if ($("swapCharCountBadge")) {{
      $("swapCharCountBadge").innerHTML = `<strong>${{people.length}}</strong> character${{people.length === 1 ? "" : "s"}}`;
    }}
    if (!people.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "grid-column:1/-1;font-size:11.5px;color:var(--text-dim);padding:6px 2px;";
      empty.textContent = "No portraits in Drive people/ yet. Upload a character portrait or sheet above.";
      grid.appendChild(empty);
    }} else {{
      for (const p of people) {{
        const isSel = p.id === swapState.selectedCharacterId;
        const tile = document.createElement("div");
        tile.className = `swap-char-tile ${{isSel ? "selected" : ""}}`;
        tile.addEventListener("click", () => {{
          swapState.selectedCharacterId = isSel ? null : p.id;
          renderSwapCharacters();
          updateSwapApproveBar();
        }});
        const thumb = document.createElement("div");
        thumb.className = "swap-char-thumb";
        if (p.thumbnail_url) {{
          const img = document.createElement("img");
          img.src = p.thumbnail_url;
          img.alt = p.name;
          img.loading = "lazy";
          thumb.appendChild(img);
        }}
        const slot = document.createElement("span");
        slot.className = "swap-slot-badge";
        slot.textContent = isSel ? "<Picture 1>" : "CHAR";
        thumb.appendChild(slot);

        const foot = document.createElement("div");
        foot.className = "swap-tile-foot";
        const nm = document.createElement("div");
        nm.className = "swap-tile-name";
        nm.textContent = p.name;
        nm.title = p.name;
        const meta = document.createElement("div");
        meta.className = "swap-tile-meta";
        const lowRes = p.width && p.height && Math.min(Number(p.width), Number(p.height)) < 768;
        meta.textContent = (p.width && p.height ? `${{p.width}}×${{p.height}}` : fmtBytes(p.size_bytes || 0)) + (lowRes ? " · ⚠ <768px" : "");
        foot.appendChild(nm);
        foot.appendChild(meta);
        tile.appendChild(thumb);
        tile.appendChild(foot);
        grid.appendChild(tile);
      }}
    }}

    const boundEl = $("swapCharBoundInfo");
    const selChar = getSelectedSwapCharacter();
    if (boundEl) {{
      if (selChar) {{
        const lowRes = selChar.width && selChar.height && Math.min(Number(selChar.width), Number(selChar.height)) < 768;
        boundEl.textContent = `Bound <Picture 1>: ${{selChar.name}}${{selChar.width && selChar.height ? ` (${{selChar.width}}×${{selChar.height}})` : ""}}${{lowRes ? " · Non-blocking advisory: short edge < 768px" : ""}}`;
      }} else {{
        boundEl.textContent = "Click one portrait above to bind <Picture 1> (strictly 1 character per swap job).";
      }}
    }}
  }}

  function renderSwapOrthoInline() {{
    const box = $("swapOrthoInlineBox");
    if (!box) return;
    const ao = swapState.activeOrtho;
    if (!ao) {{
      box.classList.remove("show");
      return;
    }}
    box.classList.add("show");
    if ($("swapOrthoOrigImg")) $("swapOrthoOrigImg").src = ao.origUrl || "";
    if ($("swapOrthoCleanImg")) $("swapOrthoCleanImg").src = `${{ao.preview_url}}?t=${{Date.now()}}`;
    if ($("swapOrthoInlineDiag")) {{
      $("swapOrthoInlineDiag").textContent = `${{(ao.resolution || [1024, 1024]).join("x")}} · ${{ao.pose || "neutral"}} · ${{(Number(ao.latency_ms || 0) / 1000).toFixed(1)}}s`;
    }}
  }}

  async function uploadSwapVideoFile(file) {{
    if (!file) return;
    const st = $("swapVideoUploadStatus");
    const lower = String(file.name || "").toLowerCase();
    if (!lower.endsWith(".mp4") && !lower.endsWith(".mov")) {{
      if (st) {{ st.className = "swap-upload-status show err"; st.textContent = "Only .mp4 and .mov source videos are supported."; }}
      showAlert("Only .mp4 and .mov source videos are supported.", "error");
      return;
    }}
    if (file.size <= 0 || file.size > MAX_VIDEO_BYTES) {{
      const msg = file.size <= 0 ? "Video file is empty (0 bytes)." : `Video (${{fmtBytes(file.size)}}) exceeds 250 MiB limit.`;
      if (st) {{ st.className = "swap-upload-status show err"; st.textContent = msg; }}
      showAlert(msg, "error");
      return;
    }}
    if (st) {{
      st.className = "swap-upload-status show";
      st.textContent = `Validating via local ffprobe & streaming "${{file.name}}" (${{fmtBytes(file.size)}}) to Drive videos/...`;
    }}
    try {{
      const fd = new FormData();
      fd.append("category", "videos");
      fd.append("conflict_policy", $("conflictPolicySelect") ? $("conflictPolicySelect").value : "unique_suffix");
      fd.append("file", file, file.name);
      const res = await apiFetch("/api/files/upload", {{ method: "POST", body: fd }});
      const fid = (res && res.file && res.file.id) || (res && res.id) || null;
      if (fid) swapState.selectedVideoId = fid;
      if (st) {{
        const durVal = (res && res.duration_sec) || (res && res.file && res.file.duration_sec);
        const dur = durVal ? `(${{Number(durVal).toFixed(1)}}s)` : "";
        st.className = "swap-upload-status show ok";
        st.textContent = `Uploaded & bound <Video 1>: "${{(res.file && res.file.name) || file.name}}" ${{dur}}`;
      }}
      showAlert(`Uploaded source video "${{file.name}}" to shared Drive videos/.`, "success");
      await loadKnightcoreChannel(kcState.channelId);
      loadLibrary();
    }} catch (err) {{
      if (st) {{ st.className = "swap-upload-status show err"; st.textContent = `Upload failed: ${{err.message}}`; }}
      showAlert(err.message, "error");
    }}
  }}

  async function runSwapInlineOrthoPreview(file, replacePreviewId = null) {{
    const st = $("swapCharUploadStatus");
    if (st) {{
      st.className = "swap-upload-status show";
      st.textContent = `Running Gemini portrait cleanup on "${{file.name}}"...`;
    }}
    try {{
      const pose = ($("swapCharOrthoPose") && $("swapCharOrthoPose").value) || "neutral";
      const fd = new FormData();
      fd.append("category", "people");
      fd.append("pose", pose);
      if (replacePreviewId) fd.append("replace_preview_id", replacePreviewId);
      fd.append("file", file, file.name);
      const res = await apiFetch("/api/ortho/preview", {{ method: "POST", body: fd }});
      const origUrl = swapState.activeOrtho && swapState.activeOrtho.origUrl ? swapState.activeOrtho.origUrl : URL.createObjectURL(file);
      swapState.activeOrtho = Object.assign({{ file, origUrl }}, res);
      renderSwapOrthoInline();
      if (st) {{ st.className = "swap-upload-status show ok"; st.textContent = "Gemini cleanup ready — review and click Approve & Bind <Picture 1>."; }}
    }} catch (err) {{
      if (st) {{ st.className = "swap-upload-status show err"; st.textContent = err.message; }}
      showAlert(err.message, "error");
      if (err.code === "GEMINI_KEY_MISSING") {{
        $("geminiKeyDrawer").classList.add("open");
      }}
    }}
  }}

  async function uploadSwapCharacterFile(file) {{
    if (!file) return;
    const st = $("swapCharUploadStatus");
    const useGemini = Boolean($("swapCharGeminiCheck") && $("swapCharGeminiCheck").checked);
    if (useGemini) {{
      await runSwapInlineOrthoPreview(file, swapState.activeOrtho ? swapState.activeOrtho.preview_id : null);
      return;
    }}
    if (st) {{
      st.className = "swap-upload-status show";
      st.textContent = `Uploading "${{file.name}}" as-is to shared Drive people/...`;
    }}
    try {{
      const fd = new FormData();
      fd.append("category", "people");
      fd.append("as_is", "true");
      fd.append("conflict_policy", $("conflictPolicySelect") ? $("conflictPolicySelect").value : "unique_suffix");
      fd.append("file", file, file.name);
      const res = await apiFetch("/api/files/upload", {{ method: "POST", body: fd }});
      const fid = (res && res.file && res.file.id) || (res && res.id) || null;
      if (fid) swapState.selectedCharacterId = fid;
      if (st) {{
        st.className = "swap-upload-status show ok";
        st.textContent = `Uploaded as-is & bound <Picture 1>: "${{(res.file && res.file.name) || file.name}}"`;
      }}
      showAlert(`Uploaded character reference "${{file.name}}" as-is to shared Drive people/.`, "success");
      await loadKnightcoreChannel(kcState.channelId);
      loadLibrary();
    }} catch (err) {{
      if (st) {{ st.className = "swap-upload-status show err"; st.textContent = `Upload failed: ${{err.message}}`; }}
      showAlert(err.message, "error");
    }}
  }}

  function updateSwapPromptModeUI() {{
    const isRefiner = swapState.promptMode !== "verbatim";
    const isTrueReplace = swapState.swapStyle !== "meld";
    if ($("swapStyleTrueBtn")) $("swapStyleTrueBtn").classList.toggle("active-green", isTrueReplace);
    if ($("swapStyleMeldBtn")) $("swapStyleMeldBtn").classList.toggle("active-blue", !isTrueReplace);
    if ($("swapPromptSubTag")) {{
      $("swapPromptSubTag").textContent = isTrueReplace
        ? "True Replace (Direct 1–2 Sentences · ref_image_size=max) · Zero r34l1sm"
        : "Meld (Akatz 6-Section [video editing + reference generation] · ref_image_size=match) · Zero r34l1sm";
    }}
    if ($("swapRefinerOnBtn")) $("swapRefinerOnBtn").classList.toggle("active-blue", isRefiner);
    if ($("swapRefinerOffBtn")) $("swapRefinerOffBtn").classList.toggle("active", !isRefiner);
    if ($("swapBackendSelect")) $("swapBackendSelect").disabled = !isRefiner;
    if ($("swapCompileBtn")) {{
      $("swapCompileBtn").disabled = swapState.compiling;
      $("swapCompileBtn").textContent = swapState.compiling
        ? "Compiling..."
        : (!isRefiner
          ? "Apply Verbatim Prompt (< 10 ms)"
          : (isTrueReplace ? "Compile Swap Prompt (True Replace)" : "Compile 6-Section Prompt (Meld)"));
    }}
  }}

  function updateSwapPromptGuardChips() {{
    const chips = $("swapPromptGuardChips");
    if (!chips) return;
    const txt = ($("swapCompiledPromptInput") ? $("swapCompiledPromptInput").value : swapState.compiledPrompt) || "";
    const isTrueReplace = swapState.swapStyle !== "meld";
    const hasV1 = txt.includes("<Video 1>");
    const hasP1 = txt.includes("<Picture 1>");
    const hasTag = /\\[video editing \\+ reference generation\\]/i.test(txt);
    const hasPartial = /<Video 1>\\s*:\\s*partially_preserved/i.test(txt);
    const hasRealism = /\\br34l1sm\\b/i.test(txt);

    chips.textContent = "";
    const add = (cls, label) => {{
      const sp = document.createElement("span");
      sp.className = cls;
      sp.textContent = label;
      chips.appendChild(sp);
    }};
    add(hasV1 ? "guard-ok" : "guard-warn", hasV1 ? "<Video 1> ✓" : "Missing <Video 1>");
    add(hasP1 ? "guard-ok" : "guard-warn", hasP1 ? "<Picture 1> ✓" : "Missing <Picture 1>");
    add(isTrueReplace ? "guard-ok" : "guard-mode", isTrueReplace ? "True Replace (ref=max)" : "Meld (ref=match)");
    if (swapState.promptMode === "verbatim") {{
      add("guard-mode", "Verbatim Pass-Through");
    }} else if (!isTrueReplace) {{
      add(hasTag ? "guard-ok" : "guard-warn", hasTag ? "[video editing + ref gen] ✓" : "6-Section Tag Pending");
      add(hasPartial ? "guard-ok" : "guard-warn", hasPartial ? "partially_preserved ✓" : "Check retention_analysis");
    }}
    add(hasRealism ? "guard-err" : "guard-ok", hasRealism ? "FORBIDDEN r34l1sm!" : "r34l1sm OFF ✓");
  }}

  async function compileSwapPrompt() {{
    const instr = ($("swapInstructionInput") ? $("swapInstructionInput").value.trim() : "") || DEFAULT_SWAP_INSTRUCTION;
    const isTrueReplace = swapState.swapStyle !== "meld";
    swapState.instruction = instr;
    swapState.compiling = true;
    updateSwapPromptModeUI();
    const tel = $("swapCompilerTelemetry");
    if (tel) {{
      tel.className = "compiler-telemetry";
      tel.textContent = swapState.promptMode === "verbatim"
        ? "Validating verbatim prompt..."
        : `Refining ${{isTrueReplace ? "True Replace" : "Meld (6-Section)"}} prompt via ${{swapState.backend}}...`;
    }}
    try {{
      const res = await apiFetch(chApi("/swap/compile"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          swap_style: swapState.swapStyle === "meld" ? "meld" : "true_replace",
          prompt_mode: swapState.promptMode,
          prompt_refiner_enabled: swapState.promptMode !== "verbatim",
          backend: swapState.backend,
          instruction: instr,
          source_video: getSelectedSwapVideo(),
          character_image: getSelectedSwapCharacter(),
          sam_target: swapState.samTarget || "person",
        }}),
      }});
      swapState.compiledPrompt = res.compiled_prompt || instr;
      if ($("swapCompiledPromptInput")) $("swapCompiledPromptInput").value = swapState.compiledPrompt;
      updateSwapPromptGuardChips();
      updateSwapApproveBar();
      if (tel) {{
        const ms = Number(res.latency_ms || 0);
        const latTxt = ms < 1000 ? `${{ms.toFixed(1)}} ms` : `${{(ms / 1000).toFixed(2)}}s`;
        const effStyle = (res.swap_style || swapState.swapStyle) === "meld" ? "meld" : "true_replace";
        const effRefSize = res.ref_image_size || (effStyle === "meld" ? "match" : "max");
        tel.className = swapState.promptMode === "verbatim" ? "compiler-telemetry verbatim" : "compiler-telemetry";
        tel.textContent = swapState.promptMode === "verbatim"
          ? `Verbatim Mode · ${{effStyle === "true_replace" ? "True Replace" : "Meld"}} (ref_image_size=${{effRefSize}}) · ${{latTxt}} · 0 LLM calls`
          : (effStyle === "true_replace"
            ? `Compiled True Replace prompt (ref_image_size=${{effRefSize}}) via ${{res.backend || swapState.backend}} in ${{latTxt}}`
            : `Compiled 6-section Meld prompt (ref_image_size=${{effRefSize}}) via ${{res.backend || swapState.backend}} in ${{latTxt}}`);
      }}
    }} catch (err) {{
      if (tel) {{
        tel.className = "compiler-telemetry error";
        tel.textContent = "";
        const msg = document.createElement("span");
        msg.textContent = `${{err.code || "REFINER_ERROR"}}: ${{err.message}} `;
        tel.appendChild(msg);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-xs";
        btn.textContent = "Switch to Verbatim";
        btn.addEventListener("click", () => {{
          swapState.promptMode = "verbatim";
          updateSwapPromptModeUI();
          compileSwapPrompt();
        }});
        tel.appendChild(btn);
      }}
      showAlert(err.message, "error");
    }} finally {{
      swapState.compiling = false;
      updateSwapPromptModeUI();
    }}
  }}

  function updateSwapApproveBar() {{
    const vid = getSelectedSwapVideo();
    const chr = getSelectedSwapCharacter();
    const cid = kcState.channelId || "character-swap";
    const p = SWAP_PROFILES[swapState.profileId] || SWAP_PROFILES.swap_turbo_8step;
    const isMaskOnly = Boolean(swapState.maskPreviewOnly);
    const isTrueReplace = swapState.swapStyle !== "meld";
    if ($("swapExecModeBadge")) {{
      $("swapExecModeBadge").className = isMaskOnly ? "meta-chip accent-blue" : "meta-chip accent-green";
      $("swapExecModeBadge").textContent = isMaskOnly ? "Mask Preview Only (Skips 44 GB Diffusion)" : "Full Character Swap (Hands-Free)";
    }}
    if ($("swapApprovePath")) {{
      $("swapApprovePath").textContent = `${{activeGcsBucketPrefix()}}/channels/${{cid}}/jobs/${{swapState.lastJobId || "<new_job_id>"}}/swap_job.json`;
    }}
    const ready = Boolean(vid && chr) && !swapState.launching;
    if ($("swapApproveMeta")) {{
      if (!vid || !chr) {{
        $("swapApproveMeta").textContent = `Missing required input: ${{!vid ? "<Video 1>" : ""}}${{(!vid && !chr) ? " and " : ""}}${{!chr ? "<Picture 1>" : ""}}. Bind 1 video + 1 character above.`;
      }} else {{
        const modeLbl = isMaskOnly ? "Mask Preview Only (SAM 3.1)" : p.shortLabel;
        const styleLbl = isTrueReplace ? "True Replace (ref=max)" : "Meld (ref=match)";
        const wmLbl = isMaskOnly ? "Watermark: skipped (mask preview)" : (swapState.watermarkEnabled ? "Watermark: ON (3s CRT)" : "Watermark: OFF");
        $("swapApproveMeta").textContent = `${{modeLbl}} · ${{styleLbl}} · <Video 1>: ${{vid.name}} + <Picture 1>: ${{chr.name}} · SAM: "${{swapState.samTarget}}" (${{swapState.samSelectionRule}}, +${{swapState.samExpansionPx}}px) · ${{swapState.resolutionCap}} · ${{wmLbl}}`;
      }}
    }}
    if ($("swapPublishBtn")) $("swapPublishBtn").disabled = !ready;
    if ($("swapAddToBatchBtn")) $("swapAddToBatchBtn").disabled = !ready;
    if ($("swapOpenColabBtn")) {{
      $("swapOpenColabBtn").disabled = !ready;
      if (!swapState.launching) {{
        $("swapOpenColabBtn").textContent = isMaskOnly ? "Mask Preview & Open Colab ↗" : `Publish & Open in Colab (${{p.shortLabel}}) ↗`;
      }}
    }}
    if ($("swapAutorunColabBtn")) {{
      $("swapAutorunColabBtn").disabled = !ready;
      if (!swapState.launching) {{
        $("swapAutorunColabBtn").textContent = isMaskOnly ? "Mask Preview & Auto-Run ▶" : `Publish & Auto-Run (${{p.shortLabel}}) ▶`;
      }}
    }}
  }}

  function buildSwapJobPayload() {{
    const vid = getSelectedSwapVideo();
    const chr = getSelectedSwapCharacter();
    if (!vid || !chr) {{
      throw new Error("Bind both 1 Source Video (<Video 1>) and 1 Character Reference (<Picture 1>) first.");
    }}
    const finalPrompt = ($("swapCompiledPromptInput") && $("swapCompiledPromptInput").value.trim())
      || ($("swapInstructionInput") && $("swapInstructionInput").value.trim())
      || DEFAULT_SWAP_INSTRUCTION;
    const rawInstr = ($("swapInstructionInput") && $("swapInstructionInput").value.trim()) || DEFAULT_SWAP_INSTRUCTION;
    const refsRoot = (state.status && state.status.refs_root_name) || "{DEFAULT_REFS_ROOT_NAME}";
    const effSwapStyle = swapState.swapStyle === "meld" ? "meld" : "true_replace";
    return {{
      channel_id: kcState.channelId || "character-swap",
      render_profile: swapState.profileId,
      execution_mode: swapState.maskPreviewOnly ? "mask_preview_only" : "full_swap",
      swap_style: effSwapStyle,
      ref_image_size: effSwapStyle === "meld" ? "match" : "max",
      source_video: {{
        id: vid.id,
        name: vid.name,
        object_path: vid.object_path || `refs/videos/${{vid.name}}`,
        gcs_uri: vid.gcs_uri || "",
        generation: vid.generation || "",
        drive_file_id: vid.id,
        drive_name: vid.name,
        drive_rel_path: vid.object_path || vid.drive_rel_path || `refs/videos/${{vid.name}}`,
        duration_sec: vid.duration_sec || 0,
        width: vid.width || 0,
        height: vid.height || 0,
        fps: vid.fps || 24,
        has_audio: vid.has_audio !== false,
        size_bytes: vid.size_bytes || 0,
      }},
      character_image: {{
        id: chr.id,
        name: chr.name,
        object_path: chr.object_path || `refs/people/${{chr.name}}`,
        gcs_uri: chr.gcs_uri || "",
        generation: chr.generation || "",
        drive_file_id: chr.id,
        drive_name: chr.name,
        drive_rel_path: chr.object_path || chr.drive_rel_path || `refs/people/${{chr.name}}`,
        width: chr.width || 0,
        height: chr.height || 0,
        size_bytes: chr.size_bytes || 0,
      }},
      prompt_mode: swapState.promptMode === "verbatim" ? "verbatim" : "refined",
      compiler_backend: swapState.promptMode === "verbatim" ? "verbatim" : (swapState.backend || "agy-local"),
      raw_instruction: rawInstr,
      prompt: finalPrompt,
      sam_config: {{
        target_description: swapState.samTarget || "person",
        selection: swapState.samSelectionRule || "largest",
        index: Number(swapState.samSelectionIndex || 0),
        expansion_px: Number(swapState.samExpansionPx ?? 64),
        detect_threshold: Number(swapState.samDetectThreshold ?? 0.35),
        track_threshold: Number(swapState.samTrackThreshold ?? 0.50),
        recover_empty_frames: Boolean(swapState.samRecoverEmpty),
      }},
      trim_config: {{
        start_sec: Number(swapState.startSec || 0),
        duration_sec: Number(swapState.durationSec || 0),
      }},
      resolution_cap: String(swapState.resolutionCap || "768").replace(/p$/i, ""),
      seed: Number(swapState.seed || 42),
      watermark_enabled: Boolean(swapState.watermarkEnabled),
      post_processing: {{
        watermark: {{ enabled: Boolean(swapState.watermarkEnabled), duration_sec: 3.0 }},
      }},
    }};
  }}

  async function publishSwapJobOnly() {{
    let jobPayload;
    try {{
      jobPayload = buildSwapJobPayload();
    }} catch (err) {{
      showAlert(err.message, "error");
      return;
    }}
    swapState.launching = true;
    updateSwapApproveBar();
    try {{
      const res = await apiFetch(chApi("/swap/jobs"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ job: jobPayload }}),
      }});
      swapState.lastJobId = res.job_id || "";
      showAlert(`Published swap job "${{res.job_id}}" to ${{res.gcs_uri || res.object_path || res.drive_rel_path}} (${{res.verified_assets_count}} GCS assets verified).`, "success");
      await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      showAlert(err.message, "error");
    }} finally {{
      swapState.launching = false;
      updateSwapApproveBar();
    }}
  }}

  async function launchSwapColab(mode, opts = {{}}) {{
    const effMode = mode === "autorun" ? "autorun" : "open_tab";
    const endpoint = opts.endpoint || chApi("/colab/launch");
    const btnEl = opts.buttonEl || null;
    const p = SWAP_PROFILES[swapState.profileId] || SWAP_PROFILES.swap_turbo_8step;

    let bodyObj;
    if (opts.customBody) {{
      bodyObj = Object.assign({{ mode: effMode }}, opts.customBody);
    }} else if (opts.jobId) {{
      bodyObj = {{
        mode: effMode,
        job_id: opts.jobId,
        render_profile: swapState.profileId,
        publish_first: false,
      }};
    }} else {{
      try {{
        // Auto-compile prompt if Prompt-Refiner ON and compiled textarea is empty
        if (swapState.promptMode !== "verbatim" && (!$("swapCompiledPromptInput") || !$("swapCompiledPromptInput").value.trim())) {{
          await compileSwapPrompt();
        }}
        const jobPayload = buildSwapJobPayload();
        bodyObj = {{
          mode: effMode,
          job: jobPayload,
          render_profile: swapState.profileId,
          publish_first: true,
        }};
      }} catch (err) {{
        showAlert(err.message, "error");
        return;
      }}
    }}

    let preopenedTab = null;
    if (effMode === "open_tab") {{
      preopenedTab = window.open("about:blank", "_blank");
      if (preopenedTab && preopenedTab.document) {{
        try {{
          preopenedTab.document.title = `Staging ${{p.notebookName}}...`;
          preopenedTab.document.body.style.cssText = "margin:0;padding:36px;background:#090a0e;color:#e2e8f0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;";
          preopenedTab.document.body.textContent = `Staging ${{p.notebookName}} via GCS...`;
        }} catch (_e) {{}}
      }}
    }}

    const origTxt = btnEl ? btnEl.textContent : "";
    swapState.launching = true;
    updateSwapApproveBar();
    if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = effMode === "autorun" ? "Starting..." : "Staging..."; }}

    try {{
      const res = await apiFetch(endpoint, {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(bodyObj),
      }});
      if (res && res.job_id) swapState.lastJobId = res.job_id;
      if (res && res.autorun) {{
        const runnerPayload = Object.assign({{}}, res.autorun);
        if (!runnerPayload.download_url && (res.download_url || (res.staged && res.staged.download_url))) {{
          runnerPayload.download_url = res.download_url || res.staged.download_url;
        }}
        renderKcColabRunner(runnerPayload);
      }}
      if (effMode === "open_tab") {{
        const url = (res && res.colab_url) || (res && res.staged && res.staged.colab_url) || "";
        if (url) {{
          swapState.channelColabUrl = url;
          if (preopenedTab && !preopenedTab.closed) preopenedTab.location.href = url;
          else window.open(url, "_blank", "noopener,noreferrer");
        }} else if (preopenedTab && !preopenedTab.closed) {{
          preopenedTab.close();
        }}
        showAlert(`Synced ${{p.notebookName}} for job "${{res.job_id || ""}}" to Google Drive and opened in Colab!`, "success");
      }} else {{
        showAlert(`Started Colab Auto-Run on ${{p.notebookName}} for job "${{res.job_id || ""}}".`, "success");
        pollKcColabStatus();
      }}
      await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      if (preopenedTab && !preopenedTab.closed) preopenedTab.close();
      const errMsg = (err && err.message) ? err.message : "Failed to launch Character Swap on Colab.";
      const errDetails = (err && err.payload && err.payload.details) || {{}};
      if (err && err.code === "DRIVE_AUTH_REQUIRED") {{
        for (const btnId of ["kcConnectDriveColabBtn", "swapConnectDriveColabBtn", "batchConnectDriveColabBtn"]) {{
          if ($(btnId)) $(btnId).style.display = "inline-flex";
        }}
      }}
      renderKcColabRunner({{
        active: false,
        state: "failed",
        notebook_name: errDetails.notebook_name || p.notebookName,
        episode_id: errDetails.job_id || "",
        job_id: errDetails.job_id || "",
        download_url: errDetails.download_url || "",
        job_folder_link: errDetails.job_folder_link || "",
        error: errMsg,
        message: `Launch failed: ${{errMsg}}`,
      }});
      showAlert(errMsg, "error");
      if (errDetails.published) {{
        await loadKnightcoreChannel(kcState.channelId);
      }}
    }} finally {{
      swapState.launching = false;
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = origTxt; }}
      updateSwapApproveBar();
    }}
  }}

  function reloadSwapJobIntoComposer(job, freshSeed = false) {{
    const m = (job && (job.job_manifest || job.manifest)) || {{}};
    const sv = m.source_video || {{}};
    const ci = m.character_image || {{}};
    if (sv.drive_file_id) swapState.selectedVideoId = sv.drive_file_id;
    if (ci.drive_file_id) swapState.selectedCharacterId = ci.drive_file_id;
    const loadedStyle = String(m.swap_style || "").trim().toLowerCase();
    if (loadedStyle === "true_replace" || loadedStyle === "meld") {{
      swapState.swapStyle = loadedStyle;
    }} else if (String(m.ref_image_size || "").trim().toLowerCase() === "max") {{
      swapState.swapStyle = "true_replace";
    }} else {{
      swapState.swapStyle = "meld";
    }}
    swapState.promptMode = m.prompt_mode === "verbatim" ? "verbatim" : "refined";
    if (m.compiler_backend && m.compiler_backend !== "verbatim") swapState.backend = m.compiler_backend;
    swapState.instruction = m.raw_instruction || (typeof m.prompt === "string" ? m.prompt : "") || DEFAULT_SWAP_INSTRUCTION;
    swapState.compiledPrompt = typeof m.prompt === "string" ? m.prompt : "";
    const sam = m.sam_config || m.sam || {{}};
    swapState.samTarget = sam.target_description || "person";
    swapState.samSelectionRule = (sam.selection || sam.selection_rule) === "index" ? "index" : "largest";
    swapState.samSelectionIndex = Number(sam.index ?? sam.selection_index ?? 0);
    swapState.samExpansionPx = Number(sam.expansion_px ?? sam.mask_expansion_px ?? 64);
    swapState.samDetectThreshold = Number(sam.detect_threshold ?? 0.35);
    swapState.samTrackThreshold = Number(sam.track_threshold ?? 0.50);
    swapState.samRecoverEmpty = sam.recover_empty_frames !== false;
    const trim = m.trim_config || m.trim || {{}};
    swapState.startSec = Number(trim.start_sec || 0);
    swapState.durationSec = Number(trim.duration_sec || 0);
    const rawCap = String(m.resolution_cap || "768").replace(/p$/i, "");
    swapState.resolutionCap = rawCap === "480" ? "480" : "768";
    swapState.seed = freshSeed ? Math.floor(Math.random() * 2147483640) + 1 : Number(m.seed || 42);
    swapState.maskPreviewOnly = m.execution_mode === "mask_preview_only";
    const jobWmRaw = (m.post_processing && m.post_processing.watermark && m.post_processing.watermark.enabled !== undefined)
      ? m.post_processing.watermark.enabled
      : (m.watermark_enabled !== undefined ? m.watermark_enabled : true);
    swapState.watermarkEnabled = Boolean(jobWmRaw);
    swapState.lastJobId = "";
    if (m.render_profile && m.render_profile.profile_id) {{
      applySwapProfileUI(m.render_profile.profile_id);
    }}
    renderSwapWorkspace();
    showAlert(`Loaded settings from "${{job.job_id}}" into composer${{freshSeed ? " with a fresh random seed" : ""}}. Ready to tweak & run a new job!`, "info");
    window.scrollTo({{ top: 0, behavior: "smooth" }});
  }}

  function renderSwapJobs() {{
    const list = $("swapJobsList");
    if (!list) return;
    const jobs = Array.isArray(swapState.jobs) ? swapState.jobs : [];
    if (!jobs.length) {{
      list.textContent = `No Character Swap jobs in channels/${{kcState.channelId || "character-swap"}}/jobs/ (GCS) yet.`;
      return;
    }}
    list.textContent = "";
    for (const job of jobs.slice(0, 15)) {{
      const card = document.createElement("article");
      card.className = "swap-job-card";
      const m = job.job_manifest || job.manifest || {{}};
      const receipt = job.run_receipt || {{}};
      const samCfg = m.sam_config || m.sam || {{}};
      const status = String(job.status || "published");
      const statusLabels = {{
        rendered: "Rendered",
        mask_preview_ready: "Mask Preview Ready",
        failed: "Failed",
        published: "Draft / Published",
        draft: "Draft / Published",
      }};

      const head = document.createElement("div");
      head.className = "swap-job-head";
      const left = document.createElement("div");
      left.style.cssText = "display:flex;align-items:center;gap:8px;flex-wrap:wrap;";
      const jidStrong = document.createElement("strong");
      jidStrong.style.fontFamily = "var(--mono)";
      jidStrong.textContent = job.job_id || "swap_job";
      const pill = document.createElement("span");
      pill.className = `swap-job-pill ${{status}}`;
      pill.textContent = job.status_label || statusLabels[status] || status;
      const profChip = document.createElement("span");
      profChip.className = "meta-chip";
      const rp = m.render_profile || {{}};
      profChip.textContent = rp.short_label || rp.profile_id || "swap_turbo_8step";
      const rawJobStyle = String(m.swap_style || receipt.swap_style || "").trim().toLowerCase();
      const rawJobRefSize = String(m.ref_image_size || receipt.ref_image_size || "").trim().toLowerCase();
      const jobIsTrueReplace = rawJobStyle === "true_replace" || (!rawJobStyle && rawJobRefSize === "max");
      const styleChip = document.createElement("span");
      styleChip.className = jobIsTrueReplace ? "meta-chip accent-green" : "meta-chip accent-blue";
      styleChip.textContent = jobIsTrueReplace ? "True Replace · ref=max" : "Meld · ref=match";
      left.appendChild(jidStrong);
      left.appendChild(pill);
      left.appendChild(profChip);
      left.appendChild(styleChip);

      const right = document.createElement("div");
      right.style.cssText = "display:flex;align-items:center;gap:6px;flex-wrap:wrap;";
      const reloadBtn = document.createElement("button");
      reloadBtn.type = "button";
      reloadBtn.className = "btn-xs";
      reloadBtn.textContent = "Reload & Tweak";
      reloadBtn.addEventListener("click", () => reloadSwapJobIntoComposer(job, false));
      const reloadSeedBtn = document.createElement("button");
      reloadSeedBtn.type = "button";
      reloadSeedBtn.className = "btn-xs btn-ghost";
      reloadSeedBtn.textContent = "Reload (New Seed)";
      reloadSeedBtn.addEventListener("click", () => reloadSwapJobIntoComposer(job, true));
      right.appendChild(reloadBtn);
      right.appendChild(reloadSeedBtn);
      if (job.has_video && (job.video_object_path || job.video_file_id)) {{
        if (job.watermark_applied) {{
          const wmDoneChip = document.createElement("span");
          wmDoneChip.className = "meta-chip accent-green";
          wmDoneChip.textContent = "CRT Watermarked";
          right.appendChild(wmDoneChip);
        }} else {{
          const wmJobBtn = document.createElement("button");
          wmJobBtn.type = "button";
          wmJobBtn.className = "btn-xs";
          wmJobBtn.textContent = job.has_watermarked_video ? "Re-Watermark 3s" : "Watermark 3s";
          wmJobBtn.title = `Apply 3s PLATODOOM CRT watermark on demand to ${{job.video_name || "swap MP4"}} (saves non-destructive _watermarked.mp4 in GCS)`;
          wmJobBtn.addEventListener("click", () => {{
            triggerQuickOnDemandWatermark({{
              file_id: job.video_file_id || job.video_object_path,
              object_path: job.video_object_path || "",
              name: job.video_name || `swap_${{job.job_id}}.mp4`,
              channel_id: kcState.channelId || "character-swap",
              channel_title: kcState.displayTitle || (kcState.channelId || "character-swap"),
              video_id: job.job_id,
              video_kind: "swap",
              source_kind: "swap_job",
            }});
          }});
          right.appendChild(wmJobBtn);
        }}
      }}
      if (job.watermarked_web_view_link) {{
        const wa = document.createElement("a");
        wa.href = job.watermarked_web_view_link;
        wa.target = "_blank";
        wa.rel = "noopener noreferrer";
        wa.className = "btn-xs btn-ghost";
        wa.style.cssText = "text-decoration:none;color:#86efac;";
        wa.textContent = "Watermarked ↗";
        right.appendChild(wa);
      }}
      if (job.gcs_console_url || job.web_view_link) {{
        const da = document.createElement("a");
        da.href = job.gcs_console_url || job.web_view_link;
        da.target = "_blank";
        da.rel = "noopener noreferrer";
        da.className = "btn-xs btn-ghost";
        da.style.textDecoration = "none";
        da.textContent = "GCS Folder ↗";
        right.appendChild(da);
      }}
      const openJobColabBtn = document.createElement("button");
      openJobColabBtn.type = "button";
      openJobColabBtn.className = "btn-xs btn-colab";
      openJobColabBtn.textContent = "Colab ↗";
      openJobColabBtn.title = `Sync ${{job.notebook_name || "MiniMax_H3_Character_Swap.ipynb"}} for ${{job.job_id}} to Google Drive and open in Colab`;
      openJobColabBtn.addEventListener("click", () => {{
        launchSwapColab("open_tab", {{ jobId: job.job_id, buttonEl: openJobColabBtn }});
      }});
      right.appendChild(openJobColabBtn);
      head.appendChild(left);
      head.appendChild(right);
      card.appendChild(head);

      const body = document.createElement("div");
      body.className = "swap-job-body";

      const metaLine = document.createElement("div");
      metaLine.className = "swap-geo-bar";
      const svName = (m.source_video && m.source_video.drive_name) || "-";
      const ciName = (m.character_image && m.character_image.drive_name) || "-";
      const selRule = samCfg.selection || samCfg.selection_rule || "largest";
      const expPx = samCfg.expansion_px ?? samCfg.mask_expansion_px ?? 64;
      metaLine.textContent = `<Video 1>: ${{svName}} · <Picture 1>: ${{ciName}} · SAM: "${{samCfg.target_description || "person"}}" (${{selRule}}, +${{expPx}}px) · ${{m.resolution_cap || "768"}}p · Seed ${{m.seed ?? "-"}}`;
      body.appendChild(metaLine);

      // Native SAM error / failure box
      const samErr = receipt.sam_error || receipt.error || null;
      if (status === "failed" || samErr) {{
        const errBox = document.createElement("div");
        errBox.style.cssText = "padding:8px 10px;border-radius:7px;background:rgba(220,38,38,0.16);border:1px solid rgba(239,68,68,0.5);color:#fecaca;font-family:var(--mono);font-size:11px;white-space:pre-wrap;";
        errBox.textContent = `Colab / Native SAM Error: ${{samErr || "Job failed — inspect GCS run_receipt.json or adjust SAM parameters below."}}`;
        body.appendChild(errBox);
      }}

      // Built-in media review row (Rendered MP4 + SAM Mask Preview PNG)
      const vidMediaUrl = job.video_media_url || job.output_video_media_url || null;
      const vidDriveLink = job.video_web_view_link || job.output_video_web_view_link || null;
      if (vidMediaUrl || job.mask_preview_url) {{
        const mediaRow = document.createElement("div");
        mediaRow.className = "swap-job-media-row";

        if (vidMediaUrl) {{
          const vbox = document.createElement("div");
          vbox.className = "swap-job-media-box";
          const lbl = document.createElement("div");
          lbl.style.cssText = "display:flex;justify-content:space-between;align-items:center;font-family:var(--mono);font-size:10.5px;color:var(--text-dim);";
          lbl.innerHTML = `<span>Swapped Output (HTTP 206 Seekable)</span>`;
          if (vidDriveLink) {{
            const vl = document.createElement("a");
            vl.href = vidDriveLink;
            vl.target = "_blank";
            vl.rel = "noopener noreferrer";
            vl.textContent = "GCS MP4 ↗";
            vl.style.color = "#93c5fd";
            lbl.appendChild(vl);
          }}
          const vid = document.createElement("video");
          vid.controls = true;
          vid.playsInline = true;
          vid.preload = "metadata";
          if (job.poster_url) vid.poster = job.poster_url;
          vid.src = vidMediaUrl;
          vbox.appendChild(lbl);
          vbox.appendChild(vid);
          mediaRow.appendChild(vbox);
        }}

        if (job.mask_preview_url) {{
          const mbox = document.createElement("div");
          mbox.className = "swap-job-media-box";
          const mlbl = document.createElement("div");
          mlbl.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;font-family:var(--mono);font-size:10.5px;color:var(--text-dim);";
          const cov = receipt.sam_coverage || {{}};
          const minP = cov.min_coverage_pct ?? cov.min_pct;
          const avgP = cov.avg_coverage_pct ?? cov.avg_pct;
          const maxP = cov.max_coverage_pct ?? cov.max_pct;
          const recCnt = Array.isArray(cov.recovered_frames) ? cov.recovered_frames.length : Number(cov.recovered_frames || 0);
          const covText = (avgP != null)
            ? `SAM Mask Preview · min ${{minP}}% / avg ${{avgP}}% / max ${{maxP}}%${{recCnt ? ` · recovered ${{recCnt}}f` : ""}}`
            : "SAM 3.1 Mask Overlay Preview";
          mlbl.textContent = covText;
          mbox.appendChild(mlbl);
          if (cov.coverage_warning) {{
            const wb = document.createElement("span");
            wb.className = "badge badge-warn";
            wb.textContent = `Coverage Advisory: ${{cov.coverage_warning}}`;
            mbox.appendChild(wb);
          }}
          if (job.mask_preview_is_video) {{
            const mvid = document.createElement("video");
            mvid.controls = true;
            mvid.playsInline = true;
            mvid.preload = "metadata";
            mvid.src = job.mask_preview_media_url || job.mask_preview_url;
            mbox.appendChild(mvid);
          }} else {{
            const img = document.createElement("img");
            img.className = "mask-preview-img";
            img.src = job.mask_preview_url;
            img.alt = `SAM 3.1 mask preview for ${{job.job_id}}`;
            img.loading = "lazy";
            mbox.appendChild(img);
          }}
          mediaRow.appendChild(mbox);
        }}
        body.appendChild(mediaRow);
      }}

      if (job.has_video || job.has_web_video || job.video_meta) {{
        body.appendChild(buildFeedCurationBar({{
          channelId: kcState.channelId || "character-swap",
          videoId: job.job_id,
          videoKind: "swap",
          hidden: Boolean(job.hidden),
          tags: Array.isArray(job.tags) ? job.tags : [],
          hasVideo: Boolean(job.has_video || job.has_web_video),
          onMutated: (patch) => {{
            job.hidden = patch.hidden;
            job.tags = patch.tags;
          }},
        }}));
      }}

      // Inline Re-Run SAM & Proceed to Full Swap controls (in-place job update!)
      const rerunBar = document.createElement("div");
      rerunBar.className = "swap-rerun-bar";
      const rInputs = document.createElement("div");
      rInputs.className = "swap-rerun-inputs";

      const fTarget = document.createElement("div");
      fTarget.innerHTML = `<label>SAM Target</label>`;
      const tIn = document.createElement("input");
      tIn.type = "text";
      tIn.value = samCfg.target_description || "person";
      fTarget.appendChild(tIn);

      const fRule = document.createElement("div");
      fRule.innerHTML = `<label>Selection</label>`;
      const rSel = document.createElement("select");
      rSel.innerHTML = `<option value="largest">largest</option><option value="index">index</option>`;
      rSel.value = selRule === "index" ? "index" : "largest";
      fRule.appendChild(rSel);

      const fIdx = document.createElement("div");
      fIdx.innerHTML = `<label>Index</label>`;
      const iIn = document.createElement("input");
      iIn.type = "number";
      iIn.min = "0";
      iIn.max = "32";
      iIn.value = String(samCfg.index ?? samCfg.selection_index ?? 0);
      fIdx.appendChild(iIn);

      const fExp = document.createElement("div");
      fExp.innerHTML = `<label>Expand (px)</label>`;
      const eIn = document.createElement("input");
      eIn.type = "number";
      eIn.min = "0";
      eIn.max = "160";
      eIn.value = String(expPx);
      fExp.appendChild(eIn);

      const fDet = document.createElement("div");
      fDet.innerHTML = `<label>Detect Thr</label>`;
      const dIn = document.createElement("input");
      dIn.type = "number";
      dIn.min = "0.05";
      dIn.max = "0.95";
      dIn.step = "0.05";
      dIn.value = String(samCfg.detect_threshold ?? 0.35);
      fDet.appendChild(dIn);

      rInputs.appendChild(fTarget);
      rInputs.appendChild(fRule);
      rInputs.appendChild(fIdx);
      rInputs.appendChild(fExp);
      rInputs.appendChild(fDet);
      rerunBar.appendChild(rInputs);

      const btnRow = document.createElement("div");
      btnRow.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;";
      const samBtns = document.createElement("div");
      samBtns.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;";
      const readSamPatch = () => ({{
        sam_config: {{
          target_description: tIn.value.trim() || "person",
          selection: rSel.value || "largest",
          index: Number(iIn.value || 0),
          expansion_px: Number(eIn.value ?? 64),
          detect_threshold: Number(dIn.value ?? 0.35),
        }},
      }});
      const rerunOpen = document.createElement("button");
      rerunOpen.type = "button";
      rerunOpen.className = "btn-xs btn-blue";
      rerunOpen.textContent = "Re-Run SAM (Open ↗)";
      rerunOpen.addEventListener("click", () => launchSwapColab("open_tab", {{
        endpoint: chApi(`/swap/jobs/${{encodeURIComponent(job.job_id)}}/rerun-sam`),
        customBody: readSamPatch(),
        buttonEl: rerunOpen,
      }}));
      const rerunAuto = document.createElement("button");
      rerunAuto.type = "button";
      rerunAuto.className = "btn-xs";
      rerunAuto.textContent = "Re-Run SAM (Auto-Run ▶)";
      rerunAuto.addEventListener("click", () => launchSwapColab("autorun", {{
        endpoint: chApi(`/swap/jobs/${{encodeURIComponent(job.job_id)}}/rerun-sam`),
        customBody: readSamPatch(),
        buttonEl: rerunAuto,
      }}));
      samBtns.appendChild(rerunOpen);
      samBtns.appendChild(rerunAuto);

      const fullBtns = document.createElement("div");
      fullBtns.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;";
      const actProf = SWAP_PROFILES[swapState.profileId] || SWAP_PROFILES.swap_turbo_8step;
      const procOpen = document.createElement("button");
      procOpen.type = "button";
      procOpen.className = "btn-xs btn-colab";
      procOpen.textContent = `Proceed to Full Swap (${{actProf.shortLabel}}) ↗`;
      const proceedStyle = (m.swap_style === "true_replace" || m.swap_style === "meld") ? m.swap_style : swapState.swapStyle;
      procOpen.addEventListener("click", () => launchSwapColab("open_tab", {{
        endpoint: chApi(`/swap/jobs/${{encodeURIComponent(job.job_id)}}/proceed-full-swap`),
        customBody: Object.assign({{ render_profile: swapState.profileId, swap_style: proceedStyle }}, readSamPatch()),
        buttonEl: procOpen,
      }}));
      const procAuto = document.createElement("button");
      procAuto.type = "button";
      procAuto.className = "btn-xs btn-autorun";
      procAuto.textContent = "Proceed Full Swap (Auto-Run ▶)";
      procAuto.addEventListener("click", () => launchSwapColab("autorun", {{
        endpoint: chApi(`/swap/jobs/${{encodeURIComponent(job.job_id)}}/proceed-full-swap`),
        customBody: Object.assign({{ render_profile: swapState.profileId, swap_style: proceedStyle }}, readSamPatch()),
        buttonEl: procAuto,
      }}));
      fullBtns.appendChild(procOpen);
      fullBtns.appendChild(procAuto);

      btnRow.appendChild(samBtns);
      btnRow.appendChild(fullBtns);
      rerunBar.appendChild(btnRow);
      body.appendChild(rerunBar);

      card.appendChild(body);
      list.appendChild(card);
    }}
  }}

  function renderSwapWorkspace() {{
    if ($("swapInstructionInput") && !$("swapInstructionInput").value.trim()) {{
      $("swapInstructionInput").value = swapState.instruction || DEFAULT_SWAP_INSTRUCTION;
    }} else if ($("swapInstructionInput")) {{
      $("swapInstructionInput").value = swapState.instruction || DEFAULT_SWAP_INSTRUCTION;
    }}
    if ($("swapCompiledPromptInput")) $("swapCompiledPromptInput").value = swapState.compiledPrompt || "";
    if ($("swapSamTargetInput")) $("swapSamTargetInput").value = swapState.samTarget || "person";
    if ($("swapSamSelectionSelect")) $("swapSamSelectionSelect").value = swapState.samSelectionRule || "largest";
    if ($("swapSamIndexInput")) {{
      $("swapSamIndexInput").value = String(swapState.samSelectionIndex ?? 0);
      $("swapSamIndexInput").style.display = swapState.samSelectionRule === "index" ? "block" : "none";
    }}
    if ($("swapSamExpansionInput")) $("swapSamExpansionInput").value = String(swapState.samExpansionPx ?? 64);
    if ($("swapSamDetectInput")) $("swapSamDetectInput").value = String(swapState.samDetectThreshold ?? 0.35);
    if ($("swapSamTrackInput")) $("swapSamTrackInput").value = String(swapState.samTrackThreshold ?? 0.50);
    if ($("swapSamRecoverCheck")) $("swapSamRecoverCheck").checked = Boolean(swapState.samRecoverEmpty);
    if ($("swapStartSecInput")) $("swapStartSecInput").value = String(swapState.startSec ?? 0);
    if ($("swapDurationSecInput")) $("swapDurationSecInput").value = String(swapState.durationSec ?? 0);
    if ($("swapResolutionCapSelect")) $("swapResolutionCapSelect").value = swapState.resolutionCap || "768";
    if ($("swapSeedInput")) $("swapSeedInput").value = String(swapState.seed ?? 42);
    if ($("swapMaskPreviewOnlyCheck")) $("swapMaskPreviewOnlyCheck").checked = Boolean(swapState.maskPreviewOnly);
    if ($("swapWatermarkCheck")) $("swapWatermarkCheck").checked = Boolean(swapState.watermarkEnabled);
    if ($("swapWatermarkHint")) {{
      $("swapWatermarkHint").textContent = swapState.watermarkEnabled
        ? "ON · Applied automatically on Full Swap export"
        : "OFF · Raw swapped MP4 exported without watermark";
    }}
    updateSwapPromptModeUI();
    updateSwapPromptGuardChips();
    renderSwapVideos();
    renderSwapCharacters();
    renderSwapOrthoInline();
    renderSwapJobs();
    updateSwapApproveBar();
  }}

  // Event Listeners — New Channel Kind Chooser & Character Swap Controls
  document.querySelectorAll("#newChannelKindChooser .kind-opt-btn").forEach((btn) => {{
    btn.addEventListener("click", () => setNewChannelKind(btn.dataset.kind));
  }});

  document.querySelectorAll("#swapProfileGrid .profile-card").forEach((card) => {{
    card.addEventListener("click", async () => {{
      const pid = card.dataset.swapProfile;
      applySwapProfileUI(pid);
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ profile_id: pid }}),
        }});
      }} catch (err) {{
        showAlert(err.message, "error");
      }}
    }});
  }});

  if ($("swapVideoDropzone") && $("swapVideoFileInput")) {{
    const dz = $("swapVideoDropzone");
    const inp = $("swapVideoFileInput");
    dz.addEventListener("click", () => inp.click());
    dz.addEventListener("keydown", (ev) => {{ if (ev.key === "Enter" || ev.key === " ") {{ ev.preventDefault(); inp.click(); }} }});
    dz.addEventListener("dragover", (ev) => {{ ev.preventDefault(); dz.classList.add("dragover"); }});
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (ev) => {{
      ev.preventDefault();
      dz.classList.remove("dragover");
      const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
      if (f) uploadSwapVideoFile(f);
    }});
    inp.addEventListener("change", (ev) => {{
      const f = ev.target.files && ev.target.files[0];
      inp.value = "";
      if (f) uploadSwapVideoFile(f);
    }});
  }}

  if ($("swapCharGeminiCheck")) {{
    $("swapCharGeminiCheck").addEventListener("change", () => {{
      const on = $("swapCharGeminiCheck").checked;
      if ($("swapCharOrthoPose")) $("swapCharOrthoPose").style.display = on ? "inline-block" : "none";
      if ($("swapCharDropzoneSub")) {{
        $("swapCharDropzoneSub").textContent = on
          ? "Gemini cleanup ON: generates a frontal orthographic preview to approve before saving to people/"
          : "Uploads as-is to shared people/ (check Gemini cleanup above for messy photos)";
      }}
    }});
  }}

  if ($("swapCharDropzone") && $("swapCharFileInput")) {{
    const dz = $("swapCharDropzone");
    const inp = $("swapCharFileInput");
    dz.addEventListener("click", () => inp.click());
    dz.addEventListener("keydown", (ev) => {{ if (ev.key === "Enter" || ev.key === " ") {{ ev.preventDefault(); inp.click(); }} }});
    dz.addEventListener("dragover", (ev) => {{ ev.preventDefault(); dz.classList.add("dragover"); }});
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (ev) => {{
      ev.preventDefault();
      dz.classList.remove("dragover");
      const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
      if (f) uploadSwapCharacterFile(f);
    }});
    inp.addEventListener("change", (ev) => {{
      const f = ev.target.files && ev.target.files[0];
      inp.value = "";
      if (f) uploadSwapCharacterFile(f);
    }});
  }}

  if ($("swapOrthoApproveBtn")) {{
    $("swapOrthoApproveBtn").addEventListener("click", async () => {{
      const ao = swapState.activeOrtho;
      if (!ao) return;
      $("swapOrthoApproveBtn").disabled = true;
      try {{
        const res = await apiFetch("/api/ortho/approve", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{
            preview_id: ao.preview_id,
            conflict_policy: $("conflictPolicySelect") ? $("conflictPolicySelect").value : "unique_suffix",
          }}),
        }});
        const fid = (res && res.file && res.file.id) || (res && res.id) || null;
        if (fid) swapState.selectedCharacterId = fid;
        swapState.activeOrtho = null;
        renderSwapOrthoInline();
        showAlert(`Approved & bound <Picture 1>: people/${{(res.file && res.file.name) || ao.target_filename}}.`, "success");
        await loadKnightcoreChannel(kcState.channelId);
        loadLibrary();
      }} catch (err) {{
        showAlert(err.message, "error");
      }} finally {{
        $("swapOrthoApproveBtn").disabled = false;
      }}
    }});
  }}
  if ($("swapOrthoRetryBtn")) {{
    $("swapOrthoRetryBtn").addEventListener("click", () => {{
      if (swapState.activeOrtho && swapState.activeOrtho.file) {{
        runSwapInlineOrthoPreview(swapState.activeOrtho.file, swapState.activeOrtho.preview_id);
      }}
    }});
  }}
  if ($("swapOrthoCancelBtn")) {{
    $("swapOrthoCancelBtn").addEventListener("click", async () => {{
      const ao = swapState.activeOrtho;
      if (!ao) return;
      try {{
        await apiFetch("/api/ortho/cancel", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ preview_id: ao.preview_id }}),
        }});
      }} catch (_e) {{}}
      swapState.activeOrtho = null;
      renderSwapOrthoInline();
      showAlert("Cancelled Gemini cleanup preview.", "info");
    }});
  }}

  const persistSwapStyleChoice = async (styleVal) => {{
    swapState.swapStyle = styleVal === "meld" ? "meld" : "true_replace";
    updateSwapPromptModeUI();
    updateSwapPromptGuardChips();
    updateSwapApproveBar();
    try {{
      await apiFetch(chApi("/settings"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ default_swap_style: swapState.swapStyle }}),
      }});
    }} catch (_e) {{}}
  }};
  if ($("swapStyleTrueBtn")) {{
    $("swapStyleTrueBtn").addEventListener("click", () => persistSwapStyleChoice("true_replace"));
  }}
  if ($("swapStyleMeldBtn")) {{
    $("swapStyleMeldBtn").addEventListener("click", () => persistSwapStyleChoice("meld"));
  }}
  if ($("swapRefinerOnBtn")) {{
    $("swapRefinerOnBtn").addEventListener("click", () => {{
      swapState.promptMode = "refined";
      updateSwapPromptModeUI();
      updateSwapPromptGuardChips();
    }});
  }}
  if ($("swapRefinerOffBtn")) {{
    $("swapRefinerOffBtn").addEventListener("click", () => {{
      swapState.promptMode = "verbatim";
      updateSwapPromptModeUI();
      updateSwapPromptGuardChips();
      compileSwapPrompt();
    }});
  }}
  if ($("swapBackendSelect")) {{
    $("swapBackendSelect").addEventListener("change", () => {{
      swapState.backend = $("swapBackendSelect").value;
    }});
  }}
  if ($("swapInstructionInput")) {{
    $("swapInstructionInput").addEventListener("input", () => {{
      swapState.instruction = $("swapInstructionInput").value;
    }});
  }}
  if ($("swapCompiledPromptInput")) {{
    $("swapCompiledPromptInput").addEventListener("input", () => {{
      swapState.compiledPrompt = $("swapCompiledPromptInput").value;
      updateSwapPromptGuardChips();
    }});
  }}
  if ($("swapCompileBtn")) $("swapCompileBtn").addEventListener("click", compileSwapPrompt);

  if ($("swapSamTargetInput")) {{
    $("swapSamTargetInput").addEventListener("input", () => {{
      swapState.samTarget = $("swapSamTargetInput").value;
      updateSwapApproveBar();
    }});
  }}
  if ($("swapSamSelectionSelect")) {{
    $("swapSamSelectionSelect").addEventListener("change", () => {{
      swapState.samSelectionRule = $("swapSamSelectionSelect").value;
      if ($("swapSamIndexInput")) $("swapSamIndexInput").style.display = swapState.samSelectionRule === "index" ? "block" : "none";
      updateSwapApproveBar();
    }});
  }}
  if ($("swapSamIndexInput")) {{
    $("swapSamIndexInput").addEventListener("input", () => {{
      swapState.samSelectionIndex = Number($("swapSamIndexInput").value || 0);
    }});
  }}
  if ($("swapSamExpansionInput")) {{
    $("swapSamExpansionInput").addEventListener("input", () => {{
      swapState.samExpansionPx = Number($("swapSamExpansionInput").value ?? 64);
      updateSwapApproveBar();
    }});
  }}
  if ($("swapSamDetectInput")) {{
    $("swapSamDetectInput").addEventListener("input", () => {{
      swapState.samDetectThreshold = Number($("swapSamDetectInput").value ?? 0.35);
    }});
  }}
  if ($("swapSamTrackInput")) {{
    $("swapSamTrackInput").addEventListener("input", () => {{
      swapState.samTrackThreshold = Number($("swapSamTrackInput").value ?? 0.50);
    }});
  }}
  if ($("swapSamRecoverCheck")) {{
    $("swapSamRecoverCheck").addEventListener("change", () => {{
      swapState.samRecoverEmpty = $("swapSamRecoverCheck").checked;
    }});
  }}
  const applySlice5s = () => {{
    swapState.durationSec = 5.0;
    if ($("swapDurationSecInput")) $("swapDurationSecInput").value = "5";
    updateSwapGeometryAndAdvisory();
    updateSwapApproveBar();
  }};
  if ($("swapSlice5sBtn")) $("swapSlice5sBtn").addEventListener("click", applySlice5s);
  if ($("swapWarnSlice5sBtn")) $("swapWarnSlice5sBtn").addEventListener("click", applySlice5s);
  if ($("swapSliceFullBtn")) {{
    $("swapSliceFullBtn").addEventListener("click", () => {{
      swapState.startSec = 0;
      swapState.durationSec = 0;
      if ($("swapStartSecInput")) $("swapStartSecInput").value = "0";
      if ($("swapDurationSecInput")) $("swapDurationSecInput").value = "0";
      updateSwapGeometryAndAdvisory();
      updateSwapApproveBar();
    }});
  }}
  if ($("swapStartSecInput")) {{
    $("swapStartSecInput").addEventListener("input", () => {{
      swapState.startSec = Math.max(0, Number($("swapStartSecInput").value || 0));
      updateSwapGeometryAndAdvisory();
    }});
  }}
  if ($("swapDurationSecInput")) {{
    $("swapDurationSecInput").addEventListener("input", () => {{
      swapState.durationSec = Math.max(0, Number($("swapDurationSecInput").value || 0));
      updateSwapGeometryAndAdvisory();
    }});
  }}
  if ($("swapResolutionCapSelect")) {{
    $("swapResolutionCapSelect").addEventListener("change", () => {{
      swapState.resolutionCap = $("swapResolutionCapSelect").value || "768";
      updateSwapGeometryAndAdvisory();
      updateSwapApproveBar();
    }});
  }}
  if ($("swapSeedInput")) {{
    $("swapSeedInput").addEventListener("input", () => {{
      swapState.seed = Math.max(0, Number($("swapSeedInput").value || 42));
    }});
  }}
  if ($("swapRandomSeedBtn")) {{
    $("swapRandomSeedBtn").addEventListener("click", () => {{
      swapState.seed = Math.floor(Math.random() * 2147483640) + 1;
      if ($("swapSeedInput")) $("swapSeedInput").value = String(swapState.seed);
    }});
  }}
  if ($("swapMaskPreviewOnlyCheck")) {{
    $("swapMaskPreviewOnlyCheck").addEventListener("change", () => {{
      swapState.maskPreviewOnly = $("swapMaskPreviewOnlyCheck").checked;
      updateSwapApproveBar();
    }});
  }}
  if ($("swapPublishBtn")) $("swapPublishBtn").addEventListener("click", publishSwapJobOnly);
  if ($("swapOpenColabBtn")) {{
    $("swapOpenColabBtn").addEventListener("click", () => launchSwapColab("open_tab", {{ buttonEl: $("swapOpenColabBtn") }}));
  }}
  if ($("swapAutorunColabBtn")) {{
    $("swapAutorunColabBtn").addEventListener("click", () => launchSwapColab("autorun", {{ buttonEl: $("swapAutorunColabBtn") }}));
  }}
  if ($("swapStopColabAutorunBtn")) $("swapStopColabAutorunBtn").addEventListener("click", stopKcColabAutorun);
  if ($("swapRefreshJobsBtn")) $("swapRefreshJobsBtn").addEventListener("click", () => loadKnightcoreChannel(kcState.channelId));

  // -------------------------------------------------------------------------
  // Automated Warm FIFO Batch Queue Controls & Live Status Panel (Spec 004 §5)
  // -------------------------------------------------------------------------
  const batchUiState = {{
    open: false,
    loading: false,
    launching: false,
    pollTimer: null,
    data: null,
  }};

  function updateBatchQueueHeaderBadges(demandObj) {{
    const epD = (demandObj && demandObj.episodes) || {{}};
    const swD = (demandObj && demandObj.swap) || {{}};
    const epCount = Number(epD.eligible_gpu_count || 0) + Number(epD.active_leased_count || 0) + Number(epD.pending_compile_count || 0);
    const swCount = Number(swD.eligible_gpu_count || 0) + Number(swD.active_leased_count || 0) + Number(swD.pending_compile_count || 0);
    const labelTxt = `Batch Queue (E: ${{epCount}} | S: ${{swCount}})`;
    if ($("batchQueueTopBtn")) $("batchQueueTopBtn").textContent = labelTxt;
    if ($("batchQueueHeroBtn")) $("batchQueueHeroBtn").textContent = labelTxt;
    if ($("batchSummaryChip")) {{
      const pendTotal = Number(epD.pending_compile_count || 0) + Number(swD.pending_compile_count || 0);
      const pendPart = pendTotal > 0 ? ` · ${{pendTotal}} compiling` : "";
      $("batchSummaryChip").textContent = `Episodes: ${{Number(epD.eligible_gpu_count || 0)}} queued (${{Number(epD.active_leased_count || 0)}} active) · Swaps: ${{Number(swD.eligible_gpu_count || 0)}} queued (${{Number(swD.active_leased_count || 0)}} active)${{pendPart}}`;
    }}
    if ($("batchEpisodesCountChip")) {{
      $("batchEpisodesCountChip").textContent = `${{Number(epD.eligible_gpu_count || 0)}} waiting · ${{Number(epD.active_leased_count || 0)}} active`;
    }}
    if ($("batchSwapCountChip")) {{
      $("batchSwapCountChip").textContent = `${{Number(swD.eligible_gpu_count || 0)}} waiting · ${{Number(swD.active_leased_count || 0)}} active`;
    }}
  }}

  function formatBatchJobStateLabel(job) {{
    const st = String(job.state || "QUEUED").toUpperCase();
    const prog = job.progress || {{}};
    if (st === "RENDERING") {{
      if (prog.label) return String(prog.label);
      const curC = Number(prog.clip_current || prog.current_clip || prog.completed_clips || 0);
      const totC = Number(prog.clip_total || prog.total_clips || job.clip_count || 0);
      if (totC > 0 && curC > 0) return `RENDERING clip ${{curC}}/${{totC}}`;
      if (prog.detail) return `RENDERING · ${{prog.detail}}`;
    }}
    return st;
  }}

  function batchStatePillClass(stateStr) {{
    const st = String(stateStr || "").toUpperCase();
    if (st === "QUEUED" || st === "PENDING_COMPILE") return "batch-state-pill queued";
    if (st === "CLAIMED" || st === "RENDERING" || st === "POST_PROCESSING") return "batch-state-pill active";
    if (st === "COMPLETED") return "batch-state-pill completed";
    if (st === "FAILED" || st === "CANCELLED") return "batch-state-pill failed";
    return "batch-state-pill";
  }}

  function renderSingleBatchQueueColumn(containerEl, jobs, queueKind) {{
    if (!containerEl) return;
    containerEl.textContent = "";
    if (!Array.isArray(jobs) || !jobs.length) {{
      const empty = document.createElement("div");
      empty.style.cssText = "font-size:11.5px;color:var(--text-muted);padding:4px 2px;";
      empty.textContent = queueKind === "swap"
        ? "No Character Swap jobs in FIFO queue."
        : "No Episode / Custom Scene jobs in FIFO queue.";
      containerEl.appendChild(empty);
      return;
    }}

    let fifoRank = 0;
    for (const job of jobs) {{
      const st = String(job.state || "QUEUED").toUpperCase();
      const isTerminal = st === "COMPLETED" || st === "FAILED" || st === "CANCELLED";
      if (!isTerminal) fifoRank += 1;

      const row = document.createElement("div");
      row.className = "batch-job-row";

      const top = document.createElement("div");
      top.className = "batch-job-top";

      const leftWrap = document.createElement("div");
      leftWrap.style.cssText = "display:flex;flex-wrap:wrap;align-items:center;gap:6px;";

      const rankSpan = document.createElement("span");
      rankSpan.className = "batch-rank-pill";
      rankSpan.textContent = isTerminal ? "—" : `#${{fifoRank}}`;
      leftWrap.appendChild(rankSpan);

      const srcStr = String(job.source || "studio").toLowerCase() === "website" ? "website" : "studio";
      const srcBadge = document.createElement("span");
      srcBadge.className = `batch-source-badge ${{srcStr}}`;
      srcBadge.textContent = srcStr === "website" ? "Website" : "Studio";
      leftWrap.appendChild(srcBadge);

      const titleStrong = document.createElement("strong");
      titleStrong.style.fontFamily = "var(--mono)";
      titleStrong.textContent = job.target_id || job.batch_job_id || "job";
      leftWrap.appendChild(titleStrong);

      const statePill = document.createElement("span");
      statePill.className = batchStatePillClass(st);
      statePill.textContent = formatBatchJobStateLabel(job);
      leftWrap.appendChild(statePill);

      top.appendChild(leftWrap);

      const actWrap = document.createElement("div");
      actWrap.style.cssText = "display:flex;gap:5px;align-items:center;";
      const bjId = String(job.batch_job_id || "");

      if (bjId && (st === "PENDING_COMPILE" || st === "QUEUED" || st === "CLAIMED" || st === "RENDERING")) {{
        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "btn-xs btn-danger";
        cancelBtn.textContent = "Cancel";
        cancelBtn.addEventListener("click", async () => {{
          cancelBtn.disabled = true;
          try {{
            const res = await apiFetch(`/api/batch/jobs/${{encodeURIComponent(bjId)}}/cancel`, {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ queue_kind: queueKind }}),
            }});
            if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
            showAlert(`Cancelled batch job "${{bjId}}".`, "info");
            await refreshBatchQueue(true);
          }} catch (err) {{
            showAlert(err.message || "Failed to cancel batch job.", "error");
            cancelBtn.disabled = false;
          }}
        }});
        actWrap.appendChild(cancelBtn);
      }}

      if (bjId && (st === "FAILED" || st === "CANCELLED")) {{
        const retryBtn = document.createElement("button");
        retryBtn.type = "button";
        retryBtn.className = "btn-xs btn-blue";
        retryBtn.textContent = "Retry";
        retryBtn.addEventListener("click", async () => {{
          retryBtn.disabled = true;
          try {{
            const res = await apiFetch(`/api/batch/jobs/${{encodeURIComponent(bjId)}}/retry`, {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ queue_kind: queueKind }}),
            }});
            if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
            showAlert(`Re-queued batch job "${{bjId}}" to tail of FIFO queue.`, "success");
            await refreshBatchQueue(true);
          }} catch (err) {{
            showAlert(err.message || "Failed to retry batch job.", "error");
            retryBtn.disabled = false;
          }}
        }});
        actWrap.appendChild(retryBtn);
      }}

      top.appendChild(actWrap);
      row.appendChild(top);

      const meta = document.createElement("div");
      meta.className = "batch-job-meta";
      const chLbl = job.channel_id || "knightcore";
      const arLbl = job.aspect_ratio || "9:16";
      const profLbl = job.render_profile_id || job.render_profile || "";
      const clipsN = Number(job.clip_count || 1);
      const qTime = job.queued_at || job.created_at || "";
      meta.textContent = `channel: ${{chLbl}} · ${{arLbl}}${{profLbl ? " · " + profLbl : ""}}${{queueKind === "episodes" ? " · " + clipsN + " clip(s)" : ""}}${{qTime ? " · queued: " + qTime : ""}}`;
      row.appendChild(meta);

      const errObj = job.error || job.last_error;
      if (errObj && (st === "FAILED" || errObj.message)) {{
        const errDiv = document.createElement("div");
        errDiv.className = "batch-err-line";
        const eCode = errObj.code ? `[${{errObj.code}}] ` : "";
        errDiv.textContent = `${{eCode}}${{errObj.message || String(errObj)}}`;
        row.appendChild(errDiv);
      }}

      containerEl.appendChild(row);
    }}
  }}

  function renderBatchRunnerStrip(batchAutorun) {{
    const msgEl = $("batchRunnerMessage");
    const linksEl = $("batchRunnerLinks");
    const stopBtn = $("batchStopAutorunBtn");
    if (!batchAutorun || !msgEl || !linksEl) return;

    const isActive = Boolean(batchAutorun.active);
    if (stopBtn) stopBtn.style.display = isActive ? "inline-flex" : "none";
    if (batchAutorun.message) {{
      msgEl.textContent = batchAutorun.message;
      msgEl.style.color = batchAutorun.state === "failed"
        ? "#fca5a5"
        : (batchAutorun.noop ? "#fde68a" : (isActive ? "#bae6fd" : "var(--text-dim)"));
    }}

    linksEl.textContent = "";
    const workers = batchAutorun.workers || {{}};
    for (const qk of ["episodes", "swap"]) {{
      const w = workers[qk];
      if (!w) continue;
      if (w.download_url) {{
        const dlA = document.createElement("a");
        dlA.href = w.download_url;
        dlA.download = w.notebook_name || `${{qk}}_batch.ipynb`;
        dlA.className = "btn-xs btn-blue";
        dlA.style.textDecoration = "none";
        dlA.textContent = `${{qk === "swap" ? "Swap" : "Episode"}} Batch .ipynb ↓`;
        linksEl.appendChild(dlA);
      }}
      if (w.colab_url && (w.active || w.state === "opened")) {{
        const cA = document.createElement("a");
        cA.href = w.colab_url;
        cA.target = "_blank";
        cA.rel = "noopener noreferrer";
        cA.className = "btn-xs btn-colab";
        cA.style.textDecoration = "none";
        cA.textContent = `Colab (${{qk}}) ↗`;
        linksEl.appendChild(cA);
      }}
    }}
  }}

  function scheduleNextBatchPoll() {{
    if (batchUiState.pollTimer) {{
      clearTimeout(batchUiState.pollTimer);
      batchUiState.pollTimer = null;
    }}
    const activeWorker = Boolean(batchUiState.data && batchUiState.data.batch_autorun && batchUiState.data.batch_autorun.active);
    if (batchUiState.open || activeWorker) {{
      batchUiState.pollTimer = setTimeout(() => refreshBatchQueue(true), activeWorker ? 3500 : 6000);
    }}
  }}

  async function refreshBatchQueue(silent = false) {{
    if (batchUiState.loading) return;
    batchUiState.loading = true;
    try {{
      const res = await apiFetch("/api/batch/queue");
      batchUiState.data = res;
      if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
      if (res && res.batch_autorun) renderBatchRunnerStrip(res.batch_autorun);
      renderSingleBatchQueueColumn($("batchEpisodesList"), (res && res.episodes) || [], "episodes");
      renderSingleBatchQueueColumn($("batchSwapList"), (res && res.swap) || [], "swap");
    }} catch (err) {{
      if (!silent) showAlert(err.message || "Failed to load FIFO batch queues.", "error");
    }} finally {{
      batchUiState.loading = false;
      scheduleNextBatchPoll();
    }}
  }}

  function toggleBatchQueuePanel(forceOpen = null) {{
    const panel = $("batchQueuePanel");
    if (!panel) return;
    const nextOpen = forceOpen === null ? !batchUiState.open : Boolean(forceOpen);
    batchUiState.open = nextOpen;
    panel.classList.toggle("show", nextOpen);
    if (nextOpen) {{
      refreshBatchQueue(true);
      if (typeof panel.scrollIntoView === "function") {{
        panel.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
      }}
    }} else {{
      scheduleNextBatchPoll();
    }}
  }}

  async function enqueueKcEpisodeToBatch(opts = {{}}) {{
    const fromDraft = opts.fromDraft !== false;
    const epId = opts.episodeId || "";
    const btnEl = opts.buttonEl || $("kcAddToBatchBtn");
    if (fromDraft && !kcState.draft) {{
      showAlert("Compile or author at least 1 clip before adding to the Batch Queue.", "error");
      return;
    }}
    const origTxt = btnEl ? btnEl.textContent : "";
    if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = "Queueing..."; }}
    try {{
      const curProf = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      const payload = {{
        render_profile: kcState.profileId,
        steps: curProf.isBaseZeroLora ? normalizeBaseStepsJS(kcState.baseSteps) : undefined,
      }};
      if (fromDraft) {{
        syncDraftPromptsForProfile(kcState.profileId);
        syncKcDraftAssetsAndMusic();
        kcState.draft.watermark_enabled = Boolean(kcState.watermarkEnabled);
        kcState.draft.post_processing = {{
          watermark: {{ enabled: Boolean(kcState.watermarkEnabled), duration_sec: 3.0 }},
        }};
        payload.episode = kcState.draft;
      }} else {{
        payload.episode_id = epId;
      }}
      const res = await apiFetch(chApi("/batch/enqueue"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(payload),
      }});
      if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
      showAlert(`Added episode to FIFO Batch Queue (${{res.batch_job_id || "queued"}}). Direct Colab runs remain instant!`, "success");
      toggleBatchQueuePanel(true);
      if (fromDraft) await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      showAlert(err.message || "Failed to add episode to Batch Queue.", "error");
    }} finally {{
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = origTxt; }}
      updateKcApproveBar();
    }}
  }}

  async function enqueueSwapJobToBatch(opts = {{}}) {{
    const btnEl = opts.buttonEl || $("swapAddToBatchBtn");
    const origTxt = btnEl ? btnEl.textContent : "";
    swapState.launching = true;
    updateSwapApproveBar();
    if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = "Queueing..."; }}
    try {{
      if (swapState.promptMode !== "verbatim" && (!$("swapCompiledPromptInput") || !$("swapCompiledPromptInput").value.trim())) {{
        await compileSwapPrompt();
      }}
      const jobPayload = buildSwapJobPayload();
      const res = await apiFetch(chApi("/batch/enqueue"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ job: jobPayload, render_profile: swapState.profileId }}),
      }});
      if (res && res.job && res.job.target_id) swapState.lastJobId = res.job.target_id;
      if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
      showAlert(`Added Character Swap job to FIFO Batch Queue (${{res.batch_job_id || "queued"}}).`, "success");
      toggleBatchQueuePanel(true);
      await loadKnightcoreChannel(kcState.channelId);
    }} catch (err) {{
      showAlert(err.message || "Failed to add Character Swap job to Batch Queue.", "error");
    }} finally {{
      swapState.launching = false;
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = origTxt; }}
      updateSwapApproveBar();
    }}
  }}

  async function launchBatchColabFromStudio(mode) {{
    if (batchUiState.launching) return;
    const effMode = mode === "open_tab" ? "open_tab" : "autorun";
    const qTarget = ($("batchQueueTargetSelect") && $("batchQueueTargetSelect").value) || "all";
    const btnEl = effMode === "open_tab" ? $("batchOpenColabBtn") : $("batchAutorunColabBtn");
    const origTxt = btnEl ? btnEl.textContent : "";

    let preopenedTab = null;
    if (effMode === "open_tab") {{
      preopenedTab = window.open("about:blank", "_blank");
      if (preopenedTab && preopenedTab.document) {{
        try {{
          preopenedTab.document.title = "Checking FIFO Batch Queues...";
          preopenedTab.document.body.style.cssText = "margin:0;padding:36px;background:#090a0e;color:#e2e8f0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;";
          preopenedTab.document.body.textContent = "Inspecting GCS FIFO Batch Queues (<= 3s pre-check)...";
        }} catch (_e) {{}}
      }}
    }}

    batchUiState.launching = true;
    if (btnEl) {{ btnEl.disabled = true; btnEl.textContent = "Checking Queues..."; }}

    try {{
      const res = await apiFetch("/api/batch/launch", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ mode: effMode, queue_kind: qTarget }}),
      }});

      if (res && res.demand) updateBatchQueueHeaderBadges(res.demand);
      if (res && res.batch_autorun) renderBatchRunnerStrip(res.batch_autorun);

      if (res && res.noop) {{
        if (preopenedTab && !preopenedTab.closed) preopenedTab.close();
        showAlert(res.message || "Both batch queues are empty — no Colab GPU launched", "info");
        await refreshBatchQueue(true);
        return;
      }}

      if (effMode === "open_tab") {{
        const stagedArr = Array.isArray(res && res.staged) ? res.staged : [];
        const firstUrl = (stagedArr[0] && stagedArr[0].colab_url) || (res && res.colab_url) || "";
        if (firstUrl) {{
          if (preopenedTab && !preopenedTab.closed) preopenedTab.location.href = firstUrl;
          else window.open(firstUrl, "_blank", "noopener,noreferrer");
        }} else if (preopenedTab && !preopenedTab.closed) {{
          preopenedTab.close();
        }}
        if (stagedArr.length > 1 && stagedArr[1] && stagedArr[1].colab_url) {{
          window.open(stagedArr[1].colab_url, "_blank", "noopener,noreferrer");
        }}
        showAlert(res.message || "Staged warm FIFO Batch Notebook(s) and opened Google Colab!", "success");
      }} else {{
        showAlert(res.message || "Started Google Colab FIFO Batch Auto-Run!", "success");
      }}
      await refreshBatchQueue(true);
    }} catch (err) {{
      if (preopenedTab && !preopenedTab.closed) preopenedTab.close();
      if (err && err.code === "DRIVE_AUTH_REQUIRED") {{
        for (const btnId of ["kcConnectDriveColabBtn", "swapConnectDriveColabBtn", "batchConnectDriveColabBtn"]) {{
          if ($(btnId)) $(btnId).style.display = "inline-flex";
        }}
      }}
      showAlert(err.message || "Failed to launch FIFO Batch on Google Colab.", "error");
    }} finally {{
      batchUiState.launching = false;
      if (btnEl) {{ btnEl.disabled = false; btnEl.textContent = origTxt; }}
    }}
  }}

  if ($("batchQueueTopBtn")) $("batchQueueTopBtn").addEventListener("click", () => toggleBatchQueuePanel());
  if ($("batchQueueHeroBtn")) $("batchQueueHeroBtn").addEventListener("click", () => toggleBatchQueuePanel());
  if ($("batchClosePanelBtn")) $("batchClosePanelBtn").addEventListener("click", () => toggleBatchQueuePanel(false));
  if ($("batchRefreshBtn")) $("batchRefreshBtn").addEventListener("click", () => refreshBatchQueue(false));
  if ($("batchOpenColabBtn")) $("batchOpenColabBtn").addEventListener("click", () => launchBatchColabFromStudio("open_tab"));
  if ($("batchAutorunColabBtn")) $("batchAutorunColabBtn").addEventListener("click", () => launchBatchColabFromStudio("autorun"));
  for (const btnId of ["kcConnectDriveColabBtn", "swapConnectDriveColabBtn", "batchConnectDriveColabBtn"]) {{
    if ($(btnId)) $(btnId).addEventListener("click", () => beginGoogleSignIn(false));
  }}
  if ($("batchStopAutorunBtn")) {{
    $("batchStopAutorunBtn").addEventListener("click", async () => {{
      $("batchStopAutorunBtn").disabled = true;
      try {{
        const res = await apiFetch("/api/batch/stop", {{ method: "POST" }});
        if (res && res.batch_autorun) renderBatchRunnerStrip(res.batch_autorun);
        showAlert("Stopping active Batch Colab Auto-Run session(s)...", "info");
        await refreshBatchQueue(true);
      }} catch (err) {{
        showAlert(err.message || "Failed to stop Batch Auto-Run.", "error");
      }} finally {{
        $("batchStopAutorunBtn").disabled = false;
      }}
    }});
  }}
  if ($("kcAddToBatchBtn")) {{
    $("kcAddToBatchBtn").addEventListener("click", () => enqueueKcEpisodeToBatch({{ fromDraft: true, buttonEl: $("kcAddToBatchBtn") }}));
  }}
  if ($("swapAddToBatchBtn")) {{
    $("swapAddToBatchBtn").addEventListener("click", () => enqueueSwapJobToBatch({{ buttonEl: $("swapAddToBatchBtn") }}));
  }}
  refreshBatchQueue(true);

  // Inspect post-OAuth query notices & optional workspace/channel deep link
  const qs = new URLSearchParams(window.location.search);
  if (qs.get("auth_notice") === "connected") {{
    showAlert("Google Drive connected! Publish & Open in Colab will now open your pre-filled notebook in 1 click.", "success");
    window.history.replaceState({{}}, "", "/");
  }} else if (qs.get("auth_notice") === "cancelled") {{
    showAlert("Google sign-in was cancelled or denied. Click Sign in with Google to try again.", "warn");
    window.history.replaceState({{}}, "", "/");
  }} else if (qs.get("auth_notice") === "error") {{
    showAlert(qs.get("auth_message") || "Google sign-in failed. Please try again.", "error");
    window.history.replaceState({{}}, "", "/");
  }}

  loadStatus();
  loadChannelList().then(() => {{
    const wsParam = qs.get("ws");
    const channelParam = (qs.get("channel") || "").trim().toLowerCase();
    if (channelParam) {{
      kcState.channelId = channelParam;
      const foundCh = (kcState.channels || []).find((c) => c.channel_id === channelParam);
      if (foundCh && foundCh.channel_kind) kcState.channelKind = foundCh.channel_kind;
    }}
    if (wsParam === "channels" || wsParam === "knightcore" || channelParam) {{
      setStudioWorkspace("knightcore");
      return;
    }}
    apiFetch(chApi("")).then((ch) => {{
      if (ch && ch.channel_id) kcState.channelId = ch.channel_id;
      if (ch && ch.channel_kind) kcState.channelKind = ch.channel_kind;
      syncChannelKindWorkspaceUI();
      if (ch && ch.channel_manifest) {{
        kcState.displayTitle = ch.channel_manifest.display_title || kcState.displayTitle;
        kcState.styleBibleVersion = (ch.channel_manifest.style_bible && ch.channel_manifest.style_bible.version) || "5.0.0-aesthetic-profile";
        renderChannelIdentityAndSettings();
      }}
      if (ch && ch.sticky_render_profile && ch.sticky_render_profile.profile_id) {{
        if (kcState.channelKind === "character_swap") {{
          applySwapProfileUI(ch.sticky_render_profile.profile_id);
        }} else {{
          applyKcProfileUI(ch.sticky_render_profile.profile_id);
        }}
      }}
    }}).catch(() => {{}});
  }});
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Localhost Multi-Threaded Server & Request Handler (`FilmsLocalServer`)
# ---------------------------------------------------------------------------
class _QuietThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            logger.debug("Ignoring client socket disconnect from %s: %s", client_address, exc)
            return
        super().handle_error(request, client_address)


class WatermarkJobManager:
    """
    Bounded asynchronous manager (max 2 concurrent jobs) for on-demand PLATODOOM 3.0s CRT
    watermark post-processing on Google Cloud Storage (GCS) videos:
      1. Fail-fast preflight (local deps, logo asset, GCS head_object, size, double-watermark guard)
      2. Delegates bounded streaming + CRT render + non-destructive `<stem>_watermarked.mp4` upload
         + `{Web Delivery Packaging}` refresh (`web_*`, non-black `poster_*`, `video_meta.json`,
         `feeds/catalog.json`) to `platodoom.watermark.apply_watermark_on_gcs_object`
      3. Guarantees temp cleanup and active slot release on completion, error, or cancellation.
    """

    MAX_CONCURRENT_JOBS: int = 2
    MAX_HISTORY: int = 40

    def __init__(self, server: "FilmsLocalServer") -> None:
        self._server = server
        self._lock = threading.Lock()
        self._jobs: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._active_count: int = 0
        self._cancel_events: Dict[str, threading.Event] = {}

    def _snapshot(self, job: Mapping[str, Any]) -> Dict[str, Any]:
        return json.loads(json.dumps(dict(job)))

    def list_jobs(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [self._snapshot(j) for j in reversed(list(self._jobs.values()))]

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(str(job_id or "").strip())
            return self._snapshot(job) if job else None

    def cancel_all(self) -> None:
        with self._lock:
            for ev in self._cancel_events.values():
                ev.set()

    def _update(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.update(fields)
            job["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def start_job(
        self,
        *,
        object_path: Optional[str] = None,
        file_id: Optional[str] = None,
        filename: Optional[str] = None,
        conflict_policy: str = "unique_suffix",
        source_kind: str = "gcs",
        channel_id: Optional[str] = None,
        channel_title: Optional[str] = None,
        video_id: Optional[str] = None,
        video_kind: Optional[str] = None,
        force: bool = False,
    ) -> Dict[str, Any]:
        from platodoom.gcs_storage import decode_object_id, validate_gcs_object_path
        from platodoom.watermark import (
            DEFAULT_WATERMARK_DURATION_SEC,
            WatermarkError,
            build_watermarked_sibling_filename,
            check_watermark_runtime_dependencies,
            is_watermarked_filename,
            resolve_logo_asset_path,
        )

        raw_target = str(object_path or "").strip()
        if not raw_target and file_id:
            raw_target = decode_object_id(str(file_id).strip())
        if not raw_target:
            raise FilmsValidationError("INVALID_FILE_ID", "Select a GCS video (object_path) to watermark.")
        resolved_obj_path = validate_gcs_object_path(raw_target)

        # Synchronous fail-fast dependency & logo checks before spawning background thread
        try:
            check_watermark_runtime_dependencies()
            resolve_logo_asset_path(env=self._server.env)
        except WatermarkError as exc:
            raise FilmsError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        gcs = self._server._get_gcs_store()
        meta = gcs.head_object(resolved_obj_path)
        if not meta:
            raise FilmsError(
                "GCS_NOT_FOUND",
                f"GCS video '{resolved_obj_path}' was not found in bucket '{gcs.bucket}'.",
                status_code=404,
            )

        eff_name = str(meta.get("name") or Path(resolved_obj_path).name or filename or "video.mp4").strip()
        size_bytes = int(meta.get("size_bytes") or meta.get("size") or 0)
        if size_bytes > MAX_VIDEO_UPLOAD_FILE_BYTES:
            raise FilmsValidationError(
                "FILE_TOO_LARGE",
                f"GCS video '{eff_name}' ({size_bytes / (1024 * 1024):.1f} MiB) exceeds {MAX_VIDEO_UPLOAD_FILE_BYTES // (1024 * 1024)} MiB maximum.",
                status_code=413,
            )
        ext_lower = os.path.splitext(eff_name)[1].lower()
        mime_lower = str(meta.get("content_type") or meta.get("mime_type") or "").lower()
        if ext_lower not in (".mp4", ".mov") and not mime_lower.startswith("video/"):
            raise FilmsValidationError(
                "UNSUPPORTED_VIDEO_TYPE",
                f"File '{eff_name}' is not a supported .mp4 or .mov video.",
                status_code=400,
            )
        custom_md = meta.get("metadata") if isinstance(meta.get("metadata"), Mapping) else {}
        already_marked = is_watermarked_filename(eff_name) or str(custom_md.get("watermark_marker") or "") == "platodoom_watermark_v1"
        if already_marked and not force:
            raise FilmsValidationError(
                "WATERMARK_ALREADY_APPLIED",
                f"'{eff_name}' is already watermarked. Select the original unwatermarked video instead.",
                status_code=409,
            )

        # Infer channel_id / video_id / video_kind from canonical path when omitted
        eff_cid = str(channel_id or "").strip() or None
        eff_vid = str(video_id or "").strip() or None
        eff_vkind = str(video_kind or "").strip().lower() or None
        m_ep = re.fullmatch(r"channels/([^/]+)/episodes/([^/]+)/[^/]+", resolved_obj_path)
        m_sw = re.fullmatch(r"channels/([^/]+)/jobs/([^/]+)/[^/]+", resolved_obj_path)
        if m_ep:
            eff_cid = eff_cid or m_ep.group(1)
            eff_vid = eff_vid or m_ep.group(2)
            eff_vkind = eff_vkind or "scene"
        elif m_sw:
            eff_cid = eff_cid or m_sw.group(1)
            eff_vid = eff_vid or m_sw.group(2)
            eff_vkind = eff_vkind or "swap"

        target_name = build_watermarked_sibling_filename(eff_name)
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        cancel_ev = threading.Event()

        with self._lock:
            if self._active_count >= self.MAX_CONCURRENT_JOBS:
                raise FilmsError(
                    "WATERMARK_BUSY",
                    f"Maximum {self.MAX_CONCURRENT_JOBS} concurrent local watermark jobs are already running. Wait for one to finish.",
                    status_code=429,
                )
            self._active_count += 1
            job_id = f"wm_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"
            self._cancel_events[job_id] = cancel_ev
            job_obj: Dict[str, Any] = {
                "job_id": job_id,
                "active": True,
                "state": "queued",
                "stage": "queued",
                "progress_pct": 5,
                "message": f"Starting 3s CRT watermark for {eff_name}...",
                "source_object_path": resolved_obj_path,
                "source_file_id": str(meta.get("id") or resolved_obj_path),
                "source_name": eff_name,
                "source_kind": str(source_kind or eff_vkind or "gcs"),
                "source_size_bytes": size_bytes,
                "channel_id": eff_cid,
                "video_id": eff_vid,
                "video_kind": eff_vkind,
                "target_name": target_name,
                "duration_sec": DEFAULT_WATERMARK_DURATION_SEC,
                "output": None,
                "error": None,
                "error_code": None,
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            self._jobs[job_id] = job_obj
            while len(self._jobs) > self.MAX_HISTORY:
                old_jid, _ = self._jobs.popitem(last=False)
                self._cancel_events.pop(old_jid, None)
            snap = self._snapshot(job_obj)

        t = threading.Thread(
            target=self._run_job,
            kwargs={
                "job_id": job_id,
                "object_path": resolved_obj_path,
                "source_name": eff_name,
                "conflict_policy": str(conflict_policy or "unique_suffix"),
                "channel_id": eff_cid,
                "channel_title": channel_title,
                "video_id": eff_vid,
                "video_kind": eff_vkind,
                "cancel_event": cancel_ev,
            },
            name=f"platodoom-wm-{job_id}",
            daemon=True,
        )
        t.start()
        return snap

    def _run_job(
        self,
        *,
        job_id: str,
        object_path: str,
        source_name: str,
        conflict_policy: str,
        channel_id: Optional[str],
        channel_title: Optional[str],
        video_id: Optional[str],
        video_kind: Optional[str],
        cancel_event: threading.Event,
    ) -> None:
        from platodoom.gcs_storage import GCSStorageError, encode_object_id
        from platodoom.watermark import WatermarkError, apply_watermark_on_gcs_object

        try:
            self._update(
                job_id,
                state="running",
                stage="downloading",
                progress_pct=15,
                message=f"Streaming {source_name} from GCS...",
            )

            def _wm_prog(stage_key: str, msg: str) -> None:
                pct_map = {
                    "downloading": 22,
                    "probing": 40,
                    "rendering": 58,
                    "encoding": 72,
                    "uploading": 85,
                    "packaging": 94,
                }
                self._update(
                    job_id,
                    stage=str(stage_key or "processing"),
                    progress_pct=pct_map.get(str(stage_key or ""), 60),
                    message=str(msg or f"Processing {source_name}..."),
                )

            gcs = self._server._get_gcs_store()
            wm_res = apply_watermark_on_gcs_object(
                gcs,
                source_object_path=object_path,
                conflict_policy=conflict_policy,
                channel_id=channel_id,
                channel_title=channel_title,
                video_id=video_id,
                video_kind=video_kind,
                progress_cb=_wm_prog,
                cancel_event=cancel_event,
            )
            out_obj_path = str(wm_res.get("output_object_path") or "")
            out_id = str(wm_res.get("output_id") or encode_object_id(out_obj_path))
            out_gen = str(wm_res.get("generation") or "")
            enc_id = urllib.parse.quote(out_id, safe="")
            media_url = f"/api/files/{enc_id}/media?v={urllib.parse.quote(out_gen, safe='')}"
            console_url = self._server._get_channel_store().gcs_console_object_url(out_obj_path)
            out_payload = {
                "file_id": out_id,
                "object_path": out_obj_path,
                "gcs_uri": wm_res.get("output_gcs_uri"),
                "name": wm_res.get("output_name") or Path(out_obj_path).name,
                "size_bytes": int(wm_res.get("size_bytes") or 0),
                "media_url": media_url,
                "web_view_link": console_url,
                "width": wm_res.get("width"),
                "height": wm_res.get("height"),
                "fps": wm_res.get("fps"),
                "duration_sec": wm_res.get("duration_sec"),
                "watermark_window_sec": wm_res.get("watermark_window_sec"),
                "elapsed_sec": wm_res.get("elapsed_sec"),
                "web_package": wm_res.get("web_package"),
            }
            self._update(
                job_id,
                active=False,
                state="completed",
                stage="completed",
                progress_pct=100,
                message=(
                    f"Saved {out_payload['name']} to GCS"
                    f" ({out_payload['duration_sec']}s, processed in {out_payload['elapsed_sec']}s)."
                ),
                output=out_payload,
                error=None,
                error_code=None,
            )
        except (WatermarkError, GCSStorageError, FilmsError) as exc:
            self._update(
                job_id,
                active=False,
                state="failed",
                stage="failed",
                message=f"Watermark failed: {exc.message}",
                error=exc.message,
                error_code=exc.code,
            )
        except Exception as exc:
            logger.exception("Unexpected error in WatermarkJobManager job %s", job_id)
            self._update(
                job_id,
                active=False,
                state="failed",
                stage="failed",
                message=f"Watermark failed: {exc}",
                error=str(exc),
                error_code="WATERMARK_UNEXPECTED_ERROR",
            )
        finally:
            with self._lock:
                self._cancel_events.pop(job_id, None)
                self._active_count = max(0, self._active_count - 1)


class FilmsLocalServer:
    """
    Loopback-only (`127.0.0.1`) multi-threaded HTTP server backed by GCS Single Source of Truth:
      - Strict `Host` & `Origin` validation (`HTTP 403` on cross-origin)
      - 256-bit bootstrap token -> `HttpOnly; SameSite=Strict` session cookie + CSRF header
      - Zero eager cloud SDK imports at server boot (`<= 500 ms` cold boot)
      - Zero Google Drive runtime API calls; HTTP `206 Partial Content` GCS streaming
      - Clean `<= 1.0 s` socket teardown
    """

    def __init__(
        self,
        *,
        port: int = 0,
        config: Optional[Dict[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        auth_manager: Optional[FilmsAuthManager] = None,
        drive_client: Optional[FilmsDriveClient] = None,
        gcs_store: Optional[Any] = None,
        ortho_generator_fn: Optional[Callable[[str, Sequence[str], str], bytes]] = None,
        agy_runner_fn: Optional[Callable[..., Any]] = None,
        qwen_client_fn: Optional[Callable[..., Any]] = None,
        colab_worker_fn: Optional[Callable[..., None]] = None,
        batch_worker_fn: Optional[Callable[..., Any]] = None,
        drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    ) -> None:
        self.env: Optional[Dict[str, str]] = dict(env) if env is not None else None
        self._config_override: Optional[Dict[str, Any]] = dict(config) if isinstance(config, Mapping) else None
        self.auth_manager = auth_manager or FilmsAuthManager(config=config, env=self.env)
        self.drive_client = drive_client  # Lazy/None at runtime — GCS is Single Source of Truth; Drive API used only for .ipynb launcher shells
        self.thumbnail_cache = ThumbnailLRUCache()
        self.ortho_store = OrthoPreviewStagingStore()
        self.watermark_jobs = WatermarkJobManager(self)
        self._ortho_generator_fn = ortho_generator_fn
        self._agy_runner_fn = agy_runner_fn
        self._qwen_client_fn = qwen_client_fn
        self._colab_worker_fn = colab_worker_fn
        self._batch_worker_fn = batch_worker_fn
        self._drive_sync_fn = drive_sync_fn
        self._gcs_store: Any = gcs_store
        self._channel_store: Any = None
        self._upload_semaphore = threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS)

        self.bootstrap_token: str = secrets.token_urlsafe(32)
        self.session_cookie_token: str = secrets.token_urlsafe(32)
        self.csrf_token: str = secrets.token_urlsafe(32)
        self.stop_requested = threading.Event()
        self._shutdown_lock = threading.Lock()
        self._running = False

        handler_cls = self._build_handler_class()
        try:
            self.httpd = _QuietThreadingHTTPServer(("127.0.0.1", int(port)), handler_cls)
        except OSError as exc:
            raise FilmsError(
                "PORT_IN_USE",
                f"Could not bind 127.0.0.1:{port} ({exc}). Choose another --port or omit --port for an automatic port.",
                status_code=500,
            ) from exc

        self.host, self.port = self.httpd.server_address[:2]
        self.base_url = f"http://127.0.0.1:{self.port}/"
        self.launch_url = f"http://127.0.0.1:{self.port}/launch?token={self.bootstrap_token}"
        self.callback_url = f"http://127.0.0.1:{self.port}/auth/callback"
        self._thread = threading.Thread(target=self._serve_loop, name=f"platodoom-films-{self.port}", daemon=True)

    @property
    def is_running(self) -> bool:
        return self._running and self._thread.is_alive()

    def start(self) -> None:
        self._running = True
        self._thread.start()

    def _serve_loop(self) -> None:
        try:
            self.httpd.serve_forever(poll_interval=0.1)
        finally:
            self._running = False

    def stop(self) -> None:
        with self._shutdown_lock:
            self.stop_requested.set()
            try:
                self.watermark_jobs.cancel_all()
            except Exception:
                pass
            try:
                from platodoom.films_colab import stop_episode_colab_autorun

                stop_episode_colab_autorun(wait_sec=0.5)
            except Exception:
                pass
            try:
                self.ortho_store.clear_all()
            except Exception:
                pass
            if self._running:
                try:
                    self.httpd.shutdown()
                except Exception:
                    pass
                self._running = False
            try:
                self.httpd.server_close()
            except Exception:
                pass
            if self._thread.is_alive() and threading.current_thread() is not self._thread:
                self._thread.join(timeout=0.8)

    def _get_gcs_store(self) -> Any:
        if self._gcs_store is None:
            from platodoom.gcs_storage import FilmsGCSStore

            cfg_storage = (
                self._config_override.get("storage")
                if isinstance(self._config_override, Mapping) and isinstance(self._config_override.get("storage"), Mapping)
                else {}
            )
            self._gcs_store = FilmsGCSStore(
                bucket=cfg_storage.get("gcs_bucket"),
                project_id=cfg_storage.get("gcs_project_id"),
                credentials_path=cfg_storage.get("gcs_credentials_path"),
                env=self.env,
            )
        return self._gcs_store

    def _reset_gcs_clients(self) -> None:
        self._gcs_store = None
        self._channel_store = None
        self.thumbnail_cache.clear()

    def _get_channel_store(self) -> Any:
        if self._channel_store is None:
            from platodoom.channels import ChannelGCSStore

            self._channel_store = ChannelGCSStore(
                self._get_gcs_store(),
                thumbnail_cache=self.thumbnail_cache,
                env=self.env,
            )
        return self._channel_store

    def _get_default_conflict_policy(self) -> str:
        cfg = _load_user_cfg(env=self.env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        pol = str(films_block.get("default_conflict_policy") or DEFAULT_CONFLICT_POLICY).strip().lower()
        return pol if pol in VALID_CONFLICT_POLICIES else DEFAULT_CONFLICT_POLICY

    def _get_gcs_status(self, *, probe_remote: bool = False) -> Dict[str, Any]:
        try:
            gcs = self._get_gcs_store()
            st = dict(gcs.get_status(probe_remote=probe_remote))
            st.setdefault("bucket", getattr(gcs, "bucket", None))
            st.setdefault("project_id", getattr(gcs, "project_id", "986841091516"))
            st.setdefault("configured", bool(getattr(gcs, "configured", False)))
            st.setdefault("ready", bool(st.get("configured")))
            st.setdefault("cors_configured", False)
            return st
        except Exception as exc:
            return {
                "configured": False,
                "ready": False,
                "bucket": None,
                "project_id": "986841091516",
                "auth_source": None,
                "cors_configured": False,
                "error_code": getattr(exc, "code", "GCS_UNREACHABLE"),
                "message": str(getattr(exc, "message", exc)),
            }

    def _save_gcs_config(self, body: Mapping[str, Any]) -> Dict[str, Any]:
        from platodoom.gcs_storage import DEFAULT_GCP_PROJECT_ID

        bucket_raw = str(body.get("gcs_bucket") or body.get("bucket") or "").strip()
        if bucket_raw.startswith("gs://"):
            bucket_raw = bucket_raw[5:].split("/", 1)[0].strip()
        if bucket_raw and not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]", bucket_raw):
            raise FilmsValidationError(
                "INVALID_GCS_BUCKET",
                f"Invalid GCS bucket name '{bucket_raw}'. Use lowercase letters, digits, hyphens, dots, or underscores.",
                status_code=400,
            )

        project_raw = str(body.get("gcs_project_id") or body.get("project_id") or DEFAULT_GCP_PROJECT_ID).strip() or DEFAULT_GCP_PROJECT_ID
        creds_path_raw = body.get("gcs_credentials_path")
        creds_json_raw = body.get("gcs_credentials_json")
        saved_creds_path: Optional[str] = None

        if creds_json_raw is not None and str(creds_json_raw).strip():
            try:
                parsed_creds = json.loads(str(creds_json_raw)) if isinstance(creds_json_raw, str) else dict(creds_json_raw)
                if not isinstance(parsed_creds, dict):
                    raise ValueError("Credentials JSON must be an object.")
            except Exception as exc:
                raise FilmsValidationError(
                    "INVALID_GCS_CREDENTIALS",
                    f"GCS credentials JSON is invalid: {exc}",
                    status_code=400,
                ) from exc
            creds_dest = _resolve_plato_home(self.env) / "gcs_credentials.json"
            _atomic_write_json_0600(creds_dest, parsed_creds)
            saved_creds_path = str(creds_dest)
        elif creds_path_raw is not None:
            cp_str = str(creds_path_raw).strip()
            if cp_str:
                expanded = Path(cp_str).expanduser().resolve()
                if not expanded.is_file():
                    raise FilmsValidationError(
                        "INVALID_GCS_CREDENTIALS",
                        f"GCS credentials file not found: {expanded}",
                        status_code=400,
                    )
                saved_creds_path = str(expanded)
            else:
                saved_creds_path = None

        cfg = _load_user_cfg(env=self.env)
        storage_block = dict(cfg.get("storage")) if isinstance(cfg.get("storage"), Mapping) else {}
        if "gcs_bucket" in body or "bucket" in body:
            storage_block["gcs_bucket"] = bucket_raw or None
        storage_block["gcs_project_id"] = project_raw
        if creds_json_raw is not None or "gcs_credentials_path" in body:
            storage_block["gcs_credentials_path"] = saved_creds_path
        cfg["storage"] = storage_block
        _save_user_cfg(cfg, env=self.env)
        if isinstance(self._config_override, dict):
            self._config_override["storage"] = dict(storage_block)

        self._reset_gcs_clients()
        probe_remote = bool(body.get("probe_remote", True))
        gcs_status = self._get_gcs_status(probe_remote=probe_remote)
        return {
            "ok": True,
            "storage": {
                "gcs_bucket": storage_block.get("gcs_bucket"),
                "gcs_project_id": storage_block.get("gcs_project_id"),
                "gcs_credentials_path": storage_block.get("gcs_credentials_path"),
            },
            "gcs_configured": bool(gcs_status.get("configured")),
            "gcs_ready": bool(gcs_status.get("ready")),
            "gcs_status": gcs_status,
        }

    def _upload_reference_to_gcs(
        self,
        *,
        category: str,
        filename: str,
        temp_path: Path,
        file_size: int,
        conflict_policy: str,
        subfolder: Optional[str] = None,
        as_is_raw: Any = None,
        provenance_raw: Any = None,
        already_stylized_raw: Any = None,
        style_label_raw: Any = None,
    ) -> Dict[str, Any]:
        from platodoom.channels import (
            ASSET_SUBFOLDER_TO_KIND,
            VALID_ASSET_SUBFOLDERS,
            clean_asset_label,
            clean_voice_label,
            inspect_voice_audio_payload,
        )
        from platodoom.gcs_storage import encode_object_id
        from platodoom.visual_styles import normalize_reference_provenance

        cat = str(category or "").strip().lower()
        if cat not in ("people", "scenes", "assets", "styles", "videos", "voices"):
            raise FilmsValidationError(
                "INVALID_CATEGORY",
                f"Unsupported reference category '{cat}'. Expected one of: people, scenes, assets, styles, videos, voices.",
                status_code=400,
            )
        pol = str(conflict_policy or self._get_default_conflict_policy()).strip().lower()
        if pol not in VALID_CONFLICT_POLICIES:
            pol = DEFAULT_CONFLICT_POLICY

        gcs = self._get_gcs_store()
        bucket = gcs.require_bucket()
        custom_md: Dict[str, str] = {"category": cat}
        extra_item_fields: Dict[str, Any] = {}
        thumb_bytes_to_cache: Optional[Tuple[bytes, str]] = None

        with self._upload_semaphore:
            if cat == "videos":
                if file_size > MAX_VIDEO_UPLOAD_FILE_BYTES:
                    raise FilmsValidationError(
                        "FILE_TOO_LARGE",
                        f"Video size ({file_size:,} bytes) exceeds {MAX_VIDEO_UPLOAD_FILE_BYTES // (1024 * 1024)} MiB limit.",
                        status_code=413,
                    )
                from platodoom.character_swap import inspect_video_file_with_ffprobe

                vmeta = inspect_video_file_with_ffprobe(
                    temp_path,
                    filename=filename,
                    extract_thumbnail=True,
                )
                clean_name = str(vmeta["filename"])
                mime_type = str(vmeta["mime_type"])
                obj_path = f"refs/videos/{clean_name}"
                for k in ("width", "height", "duration_sec", "fps", "aspect_ratio"):
                    if vmeta.get(k) is not None:
                        custom_md[k] = str(vmeta[k])
                if vmeta.get("has_audio") is not None:
                    custom_md["has_audio"] = "true" if vmeta["has_audio"] else "false"
                if vmeta.get("thumbnail_jpeg"):
                    thumb_bytes_to_cache = (bytes(vmeta["thumbnail_jpeg"]), "image/jpeg")
                extra_item_fields.update(
                    {
                        "media_kind": "video",
                        "kind": "video",
                        "width": vmeta.get("width"),
                        "height": vmeta.get("height"),
                        "duration_sec": vmeta.get("duration_sec"),
                        "fps": vmeta.get("fps"),
                        "has_audio": vmeta.get("has_audio"),
                        "aspect_ratio": vmeta.get("aspect_ratio"),
                        "estimated_24fps_frames": vmeta.get("estimated_24fps_frames"),
                        "estimated_dimensions": vmeta.get("estimated_dimensions"),
                        "estimated_window_count": vmeta.get("estimated_window_count"),
                        "long_clip_warning": bool(vmeta.get("long_clip_warning")),
                        "advisories": list(vmeta.get("advisories") or []),
                    }
                )
                uploaded = gcs.put_file_streaming(
                    obj_path,
                    temp_path,
                    content_type=mime_type,
                    conflict_policy=pol,
                    custom_metadata=custom_md,
                )
            elif cat == "voices":
                if file_size > MAX_VOICE_UPLOAD_FILE_BYTES:
                    raise FilmsValidationError(
                        "FILE_TOO_LARGE",
                        f"Voice audio size ({file_size:,} bytes) exceeds 25 MiB limit.",
                        status_code=413,
                    )
                raw_audio = temp_path.read_bytes()
                ameta = inspect_voice_audio_payload(raw_audio, filename)
                clean_name = str(ameta["filename"])
                mime_type = str(ameta["mime_type"])
                obj_path = f"refs/voices/{clean_name}"
                for k in ("format", "sample_rate", "channels", "duration_sec"):
                    if ameta.get(k) is not None:
                        custom_md[k] = str(ameta[k])
                extra_item_fields.update(
                    {
                        "media_kind": "audio",
                        "kind": "voice",
                        "voice_label": clean_voice_label({"name": clean_name}),
                        "format": ameta["format"],
                        "sample_rate": ameta.get("sample_rate"),
                        "channels": ameta.get("channels"),
                        "duration_sec": ameta.get("duration_sec"),
                    }
                )
                uploaded = gcs.put_file_streaming(
                    obj_path,
                    temp_path,
                    content_type=mime_type,
                    conflict_policy=pol,
                    custom_metadata=custom_md,
                )
            else:
                if file_size > MAX_UPLOAD_FILE_BYTES:
                    raise FilmsValidationError(
                        "FILE_TOO_LARGE",
                        f"Image size ({file_size:,} bytes) exceeds 25 MiB limit.",
                        status_code=413,
                    )
                if cat == "people" and as_is_raw is not None and str(as_is_raw).strip().lower() in ("false", "0", "no"):
                    raise FilmsValidationError(
                        "ORTHO_APPROVAL_REQUIRED",
                        "Raw people upload blocked when 'Just upload this reference as-is' is OFF. "
                        "Use /api/ortho/preview and /api/ortho/approve, or enable 'Just upload this reference as-is'.",
                        status_code=400,
                    )
                raw_img = temp_path.read_bytes()
                imeta = inspect_image_payload(raw_img, filename)
                clean_name = str(imeta["filename"])
                mime_type = str(imeta["mime_type"])
                custom_md["width"] = str(imeta["width"])
                custom_md["height"] = str(imeta["height"])
                thumb_bytes_to_cache = (raw_img, mime_type)

                if cat == "assets":
                    sub = str(subfolder or "props").strip().lower()
                    if sub not in VALID_ASSET_SUBFOLDERS:
                        sub = "props"
                    obj_path = f"refs/assets/{sub}/{clean_name}"
                    custom_md["asset_subfolder"] = sub
                    akind = ASSET_SUBFOLDER_TO_KIND.get(sub, "prop")
                    prov, slbl = normalize_reference_provenance(
                        provenance_raw,
                        already_stylized=already_stylized_raw,
                        style_label=style_label_raw,
                    )
                    custom_md["provenance"] = prov
                    if slbl:
                        custom_md["style_label"] = slbl
                    extra_item_fields.update(
                        {
                            "asset_subfolder": sub,
                            "kind": akind,
                            "asset_label": clean_asset_label({"name": clean_name}, fallback_kind=akind),
                            "provenance": prov,
                            "already_stylized": prov == "stylized",
                            "style_label": slbl,
                        }
                    )
                elif cat == "styles":
                    obj_path = f"refs/styles/{clean_name}"
                    extra_item_fields["kind"] = "style"
                elif cat == "people":
                    obj_path = f"refs/people/{clean_name}"
                    prov, slbl = normalize_reference_provenance(
                        provenance_raw,
                        already_stylized=already_stylized_raw,
                        style_label=style_label_raw,
                    )
                    custom_md["provenance"] = prov
                    if slbl:
                        custom_md["style_label"] = slbl
                    extra_item_fields.update(
                        {
                            "kind": "person",
                            "provenance": prov,
                            "already_stylized": prov == "stylized",
                            "style_label": slbl,
                        }
                    )
                else:
                    obj_path = f"refs/{cat}/{clean_name}"
                    extra_item_fields["kind"] = "scene"

                extra_item_fields.update(
                    {
                        "media_kind": "image",
                        "width": imeta["width"],
                        "height": imeta["height"],
                        "short_edge_warning": imeta["short_edge_warning"],
                        "advisories": list(imeta["advisories"]),
                    }
                )
                uploaded = gcs.put_file_streaming(
                    obj_path,
                    temp_path,
                    content_type=mime_type,
                    conflict_policy=pol,
                    custom_metadata=custom_md,
                )

        final_path = str(uploaded.get("object_path") or obj_path)
        enc_id = str(uploaded.get("id") or encode_object_id(final_path))
        gen = str(uploaded.get("generation") or "")
        final_name = str(uploaded.get("name") or Path(final_path).name)
        ch_store = self._get_channel_store()
        item: Dict[str, Any] = {
            "id": enc_id,
            "object_path": final_path,
            "gcs_uri": str(uploaded.get("gcs_uri") or f"gs://{bucket}/{final_path}"),
            "generation": gen,
            "name": final_name,
            "category": cat,
            "size_bytes": int(uploaded.get("size_bytes") or uploaded.get("size") or file_size),
            "mime_type": str(uploaded.get("mime_type") or uploaded.get("content_type") or mime_type),
            "modified_time": str(uploaded.get("modified_time") or uploaded.get("updated_at") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
            "web_view_link": str(uploaded.get("console_url") or ch_store.gcs_console_object_url(final_path) or ""),
            "console_url": str(uploaded.get("console_url") or ch_store.gcs_console_object_url(final_path) or ""),
            "drive_rel_path": final_path,
            "conflict_resolution_mode": str(uploaded.get("mode") or pol),
            "collision_detected": str(uploaded.get("mode") or "") == "unique_suffix" and final_name != clean_name,
            **extra_item_fields,
        }
        if item.get("media_kind") in ("image", "video"):
            item["thumbnail_url"] = f"/api/files/{urllib.parse.quote(enc_id, safe='')}/thumbnail?v={urllib.parse.quote(gen, safe='')}"
        if item.get("media_kind") in ("video", "audio"):
            item["media_url"] = f"/api/files/{urllib.parse.quote(enc_id, safe='')}/media?v={urllib.parse.quote(gen, safe='')}"

        self.thumbnail_cache.invalidate_file(final_path)
        self.thumbnail_cache.invalidate_file(enc_id)
        if thumb_bytes_to_cache is not None:
            self.thumbnail_cache.put((bucket, final_path, gen), thumb_bytes_to_cache[0], thumb_bytes_to_cache[1])

        return {"ok": True, "file": item, **item}

    def _get_gcs_thumbnail(self, encoded_id: str, *, version_hint: str = "") -> Tuple[bytes, str]:
        from platodoom.gcs_storage import decode_object_id, extract_non_black_poster_jpeg

        gcs = self._get_gcs_store()
        bucket = gcs.require_bucket()
        obj_path = decode_object_id(encoded_id)

        if version_hint:
            cached = self.thumbnail_cache.get((bucket, obj_path, str(version_hint)))
            if cached is not None:
                return cached

        meta = gcs.head_object(obj_path)
        if not meta:
            raise FilmsError("GCS_NOT_FOUND", f"Object '{obj_path}' not found in GCS.", status_code=404)
        gen = str(meta.get("generation") or version_hint or "")
        cached = self.thumbnail_cache.get((bucket, obj_path, gen))
        if cached is not None:
            return cached

        mime = str(meta.get("content_type") or meta.get("mime_type") or "").lower()
        name_low = obj_path.lower()
        if mime.startswith("video/") or name_low.endswith((".mp4", ".mov")):
            tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_thumb_"))
            try:
                os.chmod(str(tmp_dir), 0o700)
                vid_tmp = tmp_dir / Path(obj_path).name
                jpg_tmp = tmp_dir / "thumb.jpg"
                gcs.download_to_path(obj_path, vid_tmp)
                dur = 5.0
                try:
                    raw_d = (meta.get("metadata") or {}).get("duration_sec")
                    if raw_d:
                        dur = float(raw_d)
                except Exception:
                    dur = 5.0
                extract_non_black_poster_jpeg(vid_tmp, jpg_tmp, duration_sec=dur, watermarked=False)
                raw_jpg = jpg_tmp.read_bytes()
                self.thumbnail_cache.put((bucket, obj_path, gen), raw_jpg, "image/jpeg")
                return raw_jpg, "image/jpeg"
            finally:
                shutil.rmtree(str(tmp_dir), ignore_errors=True)

        raw_data, _ = gcs.get_bytes(obj_path)
        eff_mime = mime if mime.startswith("image/") else _infer_mime_from_bytes(raw_data, "image/png")
        self.thumbnail_cache.put((bucket, obj_path, gen), raw_data, eff_mime)
        return raw_data, eff_mime

    def _stream_gcs_media_to_handler(
        self,
        encoded_id: str,
        handler: BaseHTTPRequestHandler,
        *,
        method: str = "GET",
        range_header: Optional[str] = None,
        if_range: Optional[str] = None,
    ) -> None:
        from platodoom.gcs_storage import GCSStorageError, decode_object_id

        gcs = self._get_gcs_store()
        obj_path = decode_object_id(encoded_id)
        try:
            opened = gcs.open_range_stream(obj_path, range_header=range_header, if_range=if_range)
        except GCSStorageError as exc:
            if exc.status_code == 416:
                cr = str((exc.details or {}).get("content_range") or "bytes */*")
                body = json.dumps({**exc.to_payload(), "code": exc.code}).encode("utf-8")
                handler.send_response(416)
                handler.send_header("Content-Type", "application/json; charset=utf-8")
                handler.send_header("Content-Length", str(len(body)))
                handler.send_header("Content-Range", cr)
                handler.send_header("Accept-Ranges", "bytes")
                handler.send_header("X-Content-Type-Options", "nosniff")
                handler.send_header("Cache-Control", "no-store")
                handler.end_headers()
                if method != "HEAD":
                    handler.wfile.write(body)
                return
            raise
        close_fn = opened.get("close")
        try:
            status_code = int(opened.get("status_code") or 200)
            resp_headers = dict(opened.get("headers") or {})
            handler.send_response(status_code)
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("X-Frame-Options", "DENY")
            handler.send_header("Referrer-Policy", "no-referrer")
            if "Accept-Ranges" not in resp_headers and "accept-ranges" not in {k.lower() for k in resp_headers}:
                handler.send_header("Accept-Ranges", "bytes")
            if "Cache-Control" not in resp_headers and "cache-control" not in {k.lower() for k in resp_headers}:
                handler.send_header("Cache-Control", "private, max-age=60")
            for k, v in resp_headers.items():
                handler.send_header(str(k), str(v))
            handler.end_headers()
            if method != "HEAD":
                stream_iter = opened.get("stream")
                if stream_iter is not None:
                    for chunk in stream_iter:
                        if chunk:
                            try:
                                handler.wfile.write(chunk)
                            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                                break
        finally:
            if callable(close_fn):
                try:
                    close_fn()
                except Exception:
                    pass

    def _move_gcs_reference(
        self,
        encoded_id: str,
        target_category: str,
        *,
        conflict_policy: str,
        target_subfolder: Optional[str] = None,
    ) -> Dict[str, Any]:
        from platodoom.channels import VALID_ASSET_SUBFOLDERS
        from platodoom.gcs_storage import decode_object_id

        src_path = decode_object_id(encoded_id)
        cat = str(target_category or "").strip().lower()
        if cat not in ("people", "scenes", "assets", "styles", "videos", "voices"):
            raise FilmsValidationError("INVALID_CATEGORY", f"Invalid target category '{cat}'.", status_code=400)
        fname = Path(src_path).name
        if cat == "assets":
            sub = str(target_subfolder or "props").strip().lower()
            if sub not in VALID_ASSET_SUBFOLDERS:
                sub = "props"
            dst_path = f"refs/assets/{sub}/{fname}"
        else:
            dst_path = f"refs/{cat}/{fname}"
        moved = self._get_gcs_store().copy_or_move_object(
            src_path,
            dst_path,
            delete_source=True,
            conflict_policy=conflict_policy,
        )
        self.thumbnail_cache.invalidate_file(src_path)
        self.thumbnail_cache.invalidate_file(encoded_id)
        return {"ok": True, "moved": True, "file": moved, **moved}

    def _delete_gcs_reference(self, encoded_id: str) -> Dict[str, Any]:
        from platodoom.gcs_storage import decode_object_id

        obj_path = decode_object_id(encoded_id)
        deleted = self._get_gcs_store().delete_object(obj_path, ignore_missing=True)
        self.thumbnail_cache.invalidate_file(obj_path)
        self.thumbnail_cache.invalidate_file(encoded_id)
        return {"ok": True, "deleted": bool(deleted), "object_path": obj_path, "id": encoded_id}

    def build_launch_url(
        self,
        *,
        workspace: Optional[str] = None,
        channel_id: Optional[str] = None,
    ) -> str:
        params: List[Tuple[str, str]] = [("token", self.bootstrap_token)]
        if workspace:
            ws = str(workspace).strip().lower()
            if ws in ("channels", "knightcore", "library"):
                params.append(("ws", ws))
        if channel_id:
            params.append(("channel", str(channel_id).strip().lower()))
        return f"http://127.0.0.1:{self.port}/launch?{urllib.parse.urlencode(params)}"

    def get_status_payload(
        self,
        *,
        reused: bool = False,
        browser_opened: bool = False,
        workspace: Optional[str] = None,
        channel_id: Optional[str] = None,
        probe_gcs: bool = False,
    ) -> Dict[str, Any]:
        headless = is_headless_environment(self.env)
        launch_url = self.build_launch_url(workspace=workspace, channel_id=channel_id)
        gcs_status = self._get_gcs_status(probe_remote=probe_gcs)
        gcs_bucket = gcs_status.get("bucket")
        gcs_project_id = str(gcs_status.get("project_id") or "986841091516")
        gcs_console_url = (
            f"https://console.cloud.google.com/storage/browser/{urllib.parse.quote(str(gcs_bucket), safe='')}?project={urllib.parse.quote(gcs_project_id, safe='')}"
            if gcs_bucket
            else None
        )
        try:
            ch_list = [c["channel_id"] for c in self._get_channel_store().list_channels(env=self.env).get("channels") or []]
        except Exception:
            ch_list = ["knightcore", "character-swap"]
        try:
            from platodoom.episode_compiler import get_compiler_capabilities

            compiler_caps = get_compiler_capabilities(env=self.env)
        except Exception:
            compiler_caps = {"default_backend": "agy-local", "backends": {"agy-local": {"available": False, "label": "Local Headless agy"}}}

        gem_st = get_public_gemini_status(config=self._config_override, env=self.env)
        hf_st = get_public_hf_status(config=self._config_override, env=self.env)
        try:
            from platodoom.films_colab import inspect_colab_drive_auth_status

            colab_drive_auth = inspect_colab_drive_auth_status(config=self._config_override, env=self.env)
        except Exception:
            colab_drive_auth = {"ready": False, "reason": "Unable to inspect Google Drive auth status"}
        payload: Dict[str, Any] = {
            "ok": True,
            "running": self.is_running,
            "reused": bool(reused),
            "host": "127.0.0.1",
            "port": int(self.port),
            "base_url": self.base_url,
            "launch_url": launch_url,
            "browser_opened": bool(browser_opened),
            "headless": bool(headless),
            "ssh_forwarding_hint": f"ssh -L {int(self.port)}:127.0.0.1:{int(self.port)} <user@host>",
            "storage_backend": "gcs",
            "gcs_configured": bool(gcs_status.get("configured")),
            "gcs_ready": bool(gcs_status.get("ready")),
            "gcs_bucket": gcs_bucket,
            "gcs_project_id": gcs_project_id,
            "gcs_console_url": gcs_console_url,
            "cors_configured": bool(gcs_status.get("cors_configured", False)),
            "gcs_status": gcs_status,
            "colab_drive_auth": colab_drive_auth,
            "compiler_capabilities": compiler_caps,
            "gemini_configured": bool(gem_st.get("configured")),
            "hf_token_configured": bool(hf_st.get("configured")),
            "gemini": gem_st,
            "hf": hf_st,
            "modes": list_films_modes(env=self.env),
            "channels": ch_list,
            "episode_engine_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
            "character_swap_notebook": "notebooks/MiniMax_H3_Character_Swap.ipynb",
            "episode_batch_notebook": "notebooks/MiniMax_H3_Episode_Batch.ipynb",
            "character_swap_batch_notebook": "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb",
            "root_web_link": gcs_console_url,
            "default_conflict_policy": self._get_default_conflict_policy(),
        }
        if workspace:
            payload["workspace"] = str(workspace).strip().lower()
        if channel_id:
            payload["target_channel_id"] = str(channel_id).strip().lower()
        return payload

    def _is_allowed_host(self, host_header: Optional[str]) -> bool:
        if not host_header:
            return False
        h = host_header.strip().lower()
        return h in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def _is_allowed_origin(self, origin_header: Optional[str]) -> bool:
        if not origin_header:
            return True
        o = origin_header.strip().lower().rstrip("/")
        return o in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}")

    def _has_valid_session_cookie(self, cookie_header: Optional[str]) -> bool:
        if not cookie_header:
            return False
        jar = http_cookies.SimpleCookie()
        try:
            jar.load(cookie_header)
        except Exception:
            return False
        morsel = jar.get(_SESSION_COOKIE_NAME)
        if morsel is None:
            return False
        return hmac.compare_digest(str(morsel.value), self.session_cookie_token)

    def _has_valid_csrf(self, header_value: Optional[str]) -> bool:
        if not header_value:
            return False
        return hmac.compare_digest(str(header_value).strip(), self.csrf_token)

    def _build_handler_class(self) -> type[BaseHTTPRequestHandler]:
        owner = self

        class FilmsRequestHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                logger.debug("films-http: " + format, *args)

            def _send_bytes(
                self,
                status: int,
                body: bytes,
                *,
                content_type: str,
                extra_headers: Optional[Dict[str, str]] = None,
            ) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                if extra_headers:
                    for k, v in extra_headers.items():
                        self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self._send_bytes(
                    status,
                    body,
                    content_type="application/json; charset=utf-8",
                    extra_headers={"Cache-Control": "no-store"},
                )

            def _send_html(self, status: int, html: str, extra_headers: Optional[Dict[str, str]] = None) -> None:
                headers = {
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": (
                        "default-src 'self' 'unsafe-inline' blob: data:; "
                        "connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; frame-ancestors 'none'"
                    ),
                }
                if extra_headers:
                    headers.update(extra_headers)
                self._send_bytes(status, html.encode("utf-8"), content_type="text/html; charset=utf-8", extra_headers=headers)

            def _send_redirect(self, location: str, *, set_cookie: bool = False) -> None:
                self.send_response(302)
                self.send_header("Location", location)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", "0")
                if set_cookie:
                    self.send_header(
                        "Set-Cookie",
                        f"{_SESSION_COOKIE_NAME}={owner.session_cookie_token}; HttpOnly; SameSite=Strict; Path=/",
                    )
                self.end_headers()

            def _read_bounded_body(self, max_len: int) -> bytes:
                cl_raw = self.headers.get("Content-Length")
                if cl_raw is None:
                    return b""
                try:
                    cl = int(cl_raw)
                except ValueError as exc:
                    raise FilmsValidationError("INVALID_CONTENT_LENGTH", "Malformed Content-Length header.") from exc
                if cl < 0:
                    raise FilmsValidationError("INVALID_CONTENT_LENGTH", "Negative Content-Length header.")
                if cl > max_len:
                    raise FilmsValidationError(
                        "PAYLOAD_TOO_LARGE",
                        f"Request payload ({cl:,} bytes) exceeds maximum limit ({max_len:,} bytes).",
                        status_code=413,
                    )
                if cl == 0:
                    return b""
                return self.rfile.read(cl)

            def _read_json_body(self) -> Dict[str, Any]:
                raw = self._read_bounded_body(MAX_JSON_BODY_BYTES)
                if not raw.strip():
                    return {}
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except Exception as exc:
                    raise FilmsValidationError("INVALID_JSON", f"Invalid JSON request body: {exc}") from exc
                if not isinstance(parsed, dict):
                    raise FilmsValidationError("INVALID_JSON", "JSON request body must be an object.")
                return parsed

            def _guard_host(self) -> bool:
                if not owner._is_allowed_host(self.headers.get("Host")):
                    self._send_json(
                        403,
                        {"ok": False, "code": "FORBIDDEN_HOST", "message": "Host header must match 127.0.0.1 or localhost."},
                    )
                    return False
                return True

            def _guard_api(self, *, require_csrf: bool) -> bool:
                if not self._guard_host():
                    return False
                if not owner._is_allowed_origin(self.headers.get("Origin")):
                    self._send_json(
                        403,
                        {"ok": False, "code": "FORBIDDEN_ORIGIN", "message": "Cross-origin requests are forbidden."},
                    )
                    return False
                sec_fetch_site = str(self.headers.get("Sec-Fetch-Site") or "").strip().lower()
                if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
                    self._send_json(
                        403,
                        {"ok": False, "code": "FORBIDDEN_CROSS_SITE", "message": "Cross-site requests are forbidden."},
                    )
                    return False
                if not owner._has_valid_session_cookie(self.headers.get("Cookie")):
                    self._send_json(
                        403,
                        {"ok": False, "code": "SESSION_REQUIRED", "message": "Valid localhost studio session cookie is required."},
                    )
                    return False
                if require_csrf and not owner._has_valid_csrf(self.headers.get(_CSRF_HEADER_NAME)):
                    self._send_json(
                        403,
                        {"ok": False, "code": "CSRF_MISMATCH", "message": "Missing or invalid X-Platodoom-CSRF header."},
                    )
                    return False
                return True

            def _dispatch(self, method: str) -> None:
                parsed_url = urllib.parse.urlsplit(self.path)
                route = parsed_url.path
                query_multi = urllib.parse.parse_qs(parsed_url.query, keep_blank_values=True)
                query = {k: (v[0] if v else "") for k, v in query_multi.items()}

                try:
                    # 1. Bootstrap Launch Handshake
                    if method == "GET" and route == "/launch":
                        if not self._guard_host():
                            return
                        tok = query.get("token", "")
                        if not tok or not hmac.compare_digest(tok, owner.bootstrap_token):
                            self._send_json(
                                403,
                                {"ok": False, "code": "INVALID_BOOTSTRAP_TOKEN", "message": "Invalid or missing launch token."},
                            )
                            return
                        redir_params: List[Tuple[str, str]] = []
                        ws_q = str(query.get("ws") or "").strip().lower()
                        if ws_q in ("channels", "knightcore", "library"):
                            redir_params.append(("ws", ws_q))
                        ch_q = str(query.get("channel") or "").strip().lower()
                        if ch_q:
                            try:
                                from platodoom.channels import validate_channel_id

                                redir_params.append(("channel", validate_channel_id(ch_q)))
                            except Exception:
                                pass
                        redir_target = f"/?{urllib.parse.urlencode(redir_params)}" if redir_params else "/"
                        self._send_redirect(redir_target, set_cookie=True)
                        return

                    # 2. OAuth 2.0 RFC 8252 Loopback Callback
                    if method == "GET" and route == "/auth/callback":
                        if not self._guard_host():
                            return
                        res = owner.auth_manager.complete_oauth_callback(query)
                        cb_params: List[Tuple[str, str]] = [
                            ("auth_notice", "cancelled" if res.get("cancelled") else "connected")
                        ]
                        ret_ws = str(res.get("return_ws") or "").strip().lower()
                        ret_ch = str(res.get("return_channel") or "").strip().lower()
                        if ret_ws in ("channels", "knightcore", "library"):
                            cb_params.append(("ws", ret_ws))
                        if ret_ch:
                            try:
                                from platodoom.channels import validate_channel_id

                                cb_params.append(("channel", validate_channel_id(ret_ch)))
                            except Exception:
                                pass
                        cb_target = f"/?{urllib.parse.urlencode(cb_params)}"
                        if res.get("cancelled"):
                            self._send_redirect(cb_target, set_cookie=owner._has_valid_session_cookie(self.headers.get("Cookie")))
                            return
                        self._send_redirect(cb_target, set_cookie=True)
                        return

                    # 3. Studio Root Page
                    if method == "GET" and route in ("/", "/index.html"):
                        if not self._guard_host():
                            return
                        if not owner._has_valid_session_cookie(self.headers.get("Cookie")):
                            self._send_html(200, _render_locked_html(owner.port))
                            return
                        self._send_html(200, _render_studio_html(owner.csrf_token, owner.port))
                        return

                    if method == "GET" and route == "/favicon.ico":
                        self._send_bytes(204, b"", content_type="image/x-icon")
                        return

                    # 4. Authenticated Localhost API Routes
                    if route.startswith("/api/"):
                        require_csrf = method not in ("GET", "HEAD")
                        if not self._guard_api(require_csrf=require_csrf):
                            return

                        if method == "GET" and route == "/api/status":
                            probe_gcs = str(query.get("probe") or "").strip().lower() in ("1", "true", "yes")
                            self._send_json(200, owner.get_status_payload(probe_gcs=probe_gcs))
                            return

                        if method == "POST" and route == "/api/config/gcs":
                            body = self._read_json_body()
                            res = owner._save_gcs_config(body)
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/gcs/init":
                            body = self._read_json_body()
                            if any(k in body for k in ("gcs_bucket", "bucket", "gcs_project_id", "project_id", "gcs_credentials_path", "gcs_credentials_json")):
                                owner._save_gcs_config({**body, "probe_remote": False})
                            logo_path: Optional[Path] = None
                            try:
                                from platodoom.watermark import resolve_logo_asset_path

                                logo_path = resolve_logo_asset_path(env=owner.env)
                            except Exception:
                                logo_path = None
                            gcs = owner._get_gcs_store()
                            init_res = gcs.initialize_bucket_backbone(
                                logo_local_path=logo_path,
                                configure_cors=bool(body.get("configure_cors", True)),
                            )
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    **init_res,
                                    "gcs_status": owner._get_gcs_status(probe_remote=True),
                                },
                            )
                            return

                        if method == "GET" and route == "/api/feeds/catalog":
                            catalog = owner._get_channel_store().read_catalog()
                            ch_filter = str(query.get("channel_id") or "").strip().lower()
                            inc_hidden = str(query.get("include_hidden") or "1").strip().lower() not in ("0", "false", "no")
                            entries = list(catalog.get("entries") or [])
                            if ch_filter:
                                entries = [e for e in entries if isinstance(e, Mapping) and str(e.get("channel_id") or "").lower() == ch_filter]
                            if not inc_hidden:
                                entries = [e for e in entries if isinstance(e, Mapping) and not bool(e.get("hidden", False))]
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "schema_version": catalog.get("schema_version", 1),
                                    "updated_at": catalog.get("updated_at"),
                                    "channels": catalog.get("channels") or {},
                                    "entries": entries,
                                    "count": len(entries),
                                },
                            )
                            return

                        if method == "GET" and route == "/api/modes":
                            self._send_json(200, {"ok": True, "modes": list_films_modes(env=owner.env)})
                            return

                        if method == "POST" and route == "/api/config/gemini-key":
                            body = self._read_json_body()
                            raw_key = body.get("gemini_api_key")
                            if isinstance(owner.auth_manager._config_override, dict):
                                fb = owner.auth_manager._config_override.get("films")
                                if isinstance(fb, dict):
                                    fb["gemini_api_key"] = str(raw_key or "").strip() or None
                            res = save_gemini_api_key(
                                None if raw_key is None else str(raw_key),
                                env=owner.env,
                            )
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/config/hf-token":
                            body = self._read_json_body()
                            raw_tok = body.get("hf_token")
                            cleaned_tok = str(raw_tok or "").strip()
                            res = save_hf_token(
                                None if raw_tok is None else cleaned_tok,
                                env=owner.env,
                            )
                            if isinstance(owner._config_override, dict):
                                ab = owner._config_override.setdefault("auth", {})
                                if isinstance(ab, dict):
                                    ab["hf_token"] = cleaned_tok or None
                                fb = owner._config_override.get("films")
                                if isinstance(fb, dict) and "hf_token" in fb:
                                    fb.pop("hf_token", None)
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/ortho/preview":
                            ctype = str(self.headers.get("Content-Type") or "")
                            raw_body = self._read_bounded_body(MAX_UPLOAD_BODY_BYTES * 2)
                            face_bytes: Optional[bytes] = None
                            face_name: Optional[str] = None
                            if ctype.lower().startswith("multipart/form-data"):
                                fields, files = _parse_multipart_form_data_files(ctype, raw_body)
                                primary_file = files.get("file") or files.get("front_file")
                                if primary_file is None:
                                    raise FilmsValidationError("MISSING_FILE", "No person image file provided for orthographic preview.")
                                filename, file_bytes = primary_file
                                if "face_file" in files:
                                    face_name, face_bytes = files["face_file"]
                                category = str(fields.get("category") or "people").strip().lower()
                                pose = str(fields.get("pose") or DEFAULT_ORTHO_POSE).strip().lower()
                                extra_instructions = fields.get("extra_instructions") or None
                                replace_preview_id = fields.get("replace_preview_id") or None
                            else:
                                category = str(self.headers.get("X-Platodoom-Category") or query.get("category") or "people").strip().lower()
                                raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "person.png")
                                filename = urllib.parse.unquote(raw_fname)
                                pose = str(self.headers.get("X-Platodoom-Pose") or query.get("pose") or DEFAULT_ORTHO_POSE).strip().lower()
                                extra_instructions = self.headers.get("X-Platodoom-Extra-Instructions") or query.get("extra_instructions") or None
                                replace_preview_id = self.headers.get("X-Platodoom-Replace-Preview-Id") or query.get("replace_preview_id") or None
                                file_bytes = raw_body

                            if category != "people":
                                raise FilmsValidationError(
                                    "ORTHO_FORBIDDEN_CATEGORY",
                                    f"Orthographic preprocessing is restricted exclusively to the 'people' category; category '{category}' must upload directly.",
                                    status_code=400,
                                )

                            gemini_key, _key_src = resolve_gemini_api_key(
                                config=owner.auth_manager._config_override,
                                env=owner.env,
                            )
                            if not gemini_key:
                                raise FilmsError(
                                    "GEMINI_KEY_MISSING",
                                    "Gemini API key is not configured for local orthographic person synthesis. "
                                    "Enter a valid GEMINI_API_KEY in the /films Gemini Key bar or enable 'Just upload this reference as-is'.",
                                    status_code=400,
                                )

                            # Validate input image magic bytes locally before calling Gemini
                            inspect_image_payload(file_bytes, filename)
                            if face_bytes:
                                inspect_image_payload(face_bytes, face_name or "face.png")

                            if replace_preview_id:
                                owner.ortho_store.discard(replace_preview_id)

                            res = owner.ortho_store.create_staged_preview(
                                raw_filename=filename,
                                front_image_bytes=file_bytes,
                                face_image_bytes=face_bytes,
                                face_filename=face_name,
                                pose=pose,
                                extra_instructions=extra_instructions,
                                api_key=gemini_key,
                                generator_fn=owner._ortho_generator_fn,
                            )
                            self._send_json(200, res)
                            return

                        ortho_prev_m = re.fullmatch(r"/api/ortho/preview/([^/]+)", route)
                        if method == "GET" and ortho_prev_m:
                            pid = urllib.parse.unquote(ortho_prev_m.group(1))
                            png_bytes, _meta = owner.ortho_store.get_preview_bytes(pid)
                            self._send_bytes(
                                200,
                                png_bytes,
                                content_type="image/png",
                                extra_headers={"Cache-Control": "no-store"},
                            )
                            return

                        if method == "POST" and route == "/api/ortho/approve":
                            body = self._read_json_body()
                            pid = str(body.get("preview_id") or "").strip()
                            if not pid:
                                raise FilmsValidationError("MISSING_PREVIEW_ID", "preview_id is required to approve an orthographic preview.")
                            conflict_policy = str(
                                body.get("conflict_policy") or owner._get_default_conflict_policy()
                            )
                            png_bytes, meta = owner.ortho_store.get_preview_bytes(pid)
                            override_fname = str(body.get("filename") or "").strip()
                            target_filename = (
                                sanitize_reference_filename(override_fname, expected_ext=".png")
                                if override_fname
                                else str(meta["target_filename"])
                            )
                            if not target_filename.lower().endswith(".png"):
                                target_filename = f"{os.path.splitext(target_filename)[0]}.png"
                            # Upload ONLY the generated 1024x1024 frontal PNG to GCS `refs/people/`.
                            # If conflict_policy=="ask" raises 409 DUPLICATE_CONFLICT, staged preview stays intact!
                            fd, tmp_name = tempfile.mkstemp(prefix="platodoom_ortho_up_", suffix=".png")
                            tmp_p = Path(tmp_name)
                            try:
                                os.fchmod(fd, 0o600)
                                with os.fdopen(fd, "wb") as fh:
                                    fh.write(png_bytes)
                                    fh.flush()
                                upload_res = owner._upload_reference_to_gcs(
                                    category="people",
                                    filename=target_filename,
                                    temp_path=tmp_p,
                                    file_size=len(png_bytes),
                                    conflict_policy=conflict_policy,
                                    as_is_raw="true",
                                )
                            finally:
                                try:
                                    tmp_p.unlink(missing_ok=True)
                                except OSError:
                                    pass
                            owner.ortho_store.discard(pid)
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "approved": True,
                                    "preview_id": pid,
                                    "ortho_normalized": True,
                                    "pose": meta["pose"],
                                    **upload_res,
                                },
                            )
                            return

                        if method == "POST" and route == "/api/ortho/cancel":
                            body = self._read_json_body()
                            pid = str(body.get("preview_id") or "").strip()
                            discarded = owner.ortho_store.discard(pid) if pid else False
                            self._send_json(200, {"ok": True, "cancelled": True, "discarded": bool(discarded), "preview_id": pid})
                            return

                        if method == "POST" and route == "/api/oauth/client":
                            body = self._read_json_body()
                            res = owner.auth_manager.save_oauth_client_credentials(body)
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/auth/start":
                            body = self._read_json_body()
                            res = owner.auth_manager.start_oauth_flow(
                                owner.callback_url,
                                select_account=bool(body.get("select_account", False)),
                                return_ws=body.get("return_ws"),
                                return_channel=body.get("return_channel"),
                            )
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/auth/signout":
                            body = self._read_json_body()
                            owner.thumbnail_cache.clear()
                            res = owner.auth_manager.sign_out(revoke_remote=bool(body.get("revoke_remote", False)))
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/config/refs-root":
                            raise FilmsError(
                                "GCS_STORAGE_ACTIVE",
                                "Google Drive refs-root configuration is retired. PLATODOOM // FILMS uses GCS Single Source of Truth (`POST /api/config/gcs`).",
                                status_code=410,
                            )

                        if method == "GET" and route == "/api/files":
                            cat_q = query.get("category") or None
                            inc_vids = str(query.get("include_videos") or "").strip().lower() in ("1", "true", "yes")
                            inc_voices = str(query.get("include_voices") or "").strip().lower() in ("1", "true", "yes")
                            inc_subs = str(query.get("include_asset_subfolders") or "1").strip().lower() not in ("0", "false", "no")
                            res = owner._get_channel_store().list_reference_files(
                                category=cat_q,
                                include_videos=inc_vids,
                                include_voices=inc_voices,
                                include_asset_subfolders=inc_subs,
                            )
                            self._send_json(200, res)
                            return

                        if method == "POST" and route in ("/api/files/upload", "/api/references/upload"):
                            ctype = str(self.headers.get("Content-Type") or "")
                            hdr_cat = str(self.headers.get("X-Platodoom-Category") or query.get("category") or "").strip().lower()
                            cl_raw = self.headers.get("Content-Length")
                            try:
                                content_len = int(cl_raw) if cl_raw is not None else 0
                            except ValueError as exc:
                                raise FilmsValidationError("INVALID_CONTENT_LENGTH", "Malformed Content-Length header.") from exc

                            if hdr_cat == "videos" or ctype.lower().startswith("multipart/form-data"):
                                max_body = MAX_VIDEO_UPLOAD_BODY_BYTES
                                max_file = MAX_VIDEO_UPLOAD_FILE_BYTES
                            elif hdr_cat == "voices":
                                max_body = MAX_VOICE_UPLOAD_BODY_BYTES
                                max_file = MAX_VOICE_UPLOAD_FILE_BYTES
                            else:
                                max_body = MAX_UPLOAD_BODY_BYTES
                                max_file = MAX_UPLOAD_FILE_BYTES

                            raw_hdr_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "upload.bin")
                            fallback_fname = urllib.parse.unquote(raw_hdr_fname)
                            fields, streamed_files = _stream_upload_to_temp_files(
                                self.rfile,
                                ctype,
                                content_len,
                                max_body_bytes=max_body,
                                max_file_bytes=max_file,
                                fallback_filename=fallback_fname,
                            )
                            try:
                                uploaded_entry = streamed_files.get("file") or (next(iter(streamed_files.values())) if streamed_files else None)
                                if uploaded_entry is None:
                                    raise FilmsValidationError("MISSING_FILE", "No file part provided in upload.")
                                filename, temp_path, file_size = uploaded_entry

                                if ctype.lower().startswith("multipart/form-data"):
                                    category = str(fields.get("category") or hdr_cat or "people").strip().lower()
                                    conflict_policy = fields.get("conflict_policy") or owner._get_default_conflict_policy()
                                    as_is_raw = fields.get("as_is") or fields.get("upload_as_is")
                                    subfolder_raw = (
                                        fields.get("subfolder")
                                        or fields.get("asset_subfolder")
                                        or self.headers.get("X-Platodoom-Subfolder")
                                        or query.get("subfolder")
                                    )
                                    provenance_raw = fields.get("provenance") or self.headers.get("X-Platodoom-Provenance") or query.get("provenance")
                                    already_stylized_raw = (
                                        fields.get("already_stylized")
                                        or self.headers.get("X-Platodoom-Already-Stylized")
                                        or query.get("already_stylized")
                                    )
                                    raw_slbl_hdr = fields.get("style_label") or self.headers.get("X-Platodoom-Style-Label") or query.get("style_label") or ""
                                    style_label_raw = urllib.parse.unquote(str(raw_slbl_hdr))
                                else:
                                    category = str(hdr_cat or "people").strip().lower()
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner._get_default_conflict_policy()
                                    )
                                    as_is_raw = self.headers.get("X-Platodoom-Upload-As-Is") or query.get("as_is")
                                    subfolder_raw = self.headers.get("X-Platodoom-Subfolder") or query.get("subfolder")
                                    provenance_raw = self.headers.get("X-Platodoom-Provenance") or query.get("provenance")
                                    already_stylized_raw = self.headers.get("X-Platodoom-Already-Stylized") or query.get("already_stylized")
                                    raw_slbl_hdr = self.headers.get("X-Platodoom-Style-Label") or query.get("style_label") or ""
                                    style_label_raw = urllib.parse.unquote(str(raw_slbl_hdr))

                                res = owner._upload_reference_to_gcs(
                                    category=category,
                                    filename=filename,
                                    temp_path=temp_path,
                                    file_size=file_size,
                                    conflict_policy=conflict_policy,
                                    subfolder=subfolder_raw,
                                    as_is_raw=as_is_raw,
                                    provenance_raw=provenance_raw,
                                    already_stylized_raw=already_stylized_raw,
                                    style_label_raw=style_label_raw,
                                )
                            finally:
                                for _fn, tp, _sz in streamed_files.values():
                                    try:
                                        if tp.exists():
                                            tp.unlink()
                                    except OSError:
                                        pass
                            self._send_json(200, res)
                            return

                        thumb_m = re.fullmatch(r"/api/files/([^/]+)/thumbnail", route)
                        if method == "GET" and thumb_m:
                            fid = urllib.parse.unquote(thumb_m.group(1))
                            raw_img, mime = owner._get_gcs_thumbnail(fid, version_hint=query.get("v", ""))
                            self._send_bytes(
                                200,
                                raw_img,
                                content_type=mime,
                                extra_headers={"Cache-Control": "private, max-age=300"},
                            )
                            return

                        media_m = re.fullmatch(r"/api/files/([^/]+)/media", route)
                        if method in ("GET", "HEAD") and media_m:
                            fid = urllib.parse.unquote(media_m.group(1))
                            owner._stream_gcs_media_to_handler(
                                fid,
                                self,
                                method=method,
                                range_header=self.headers.get("Range"),
                                if_range=self.headers.get("If-Range"),
                            )
                            return

                        move_m = re.fullmatch(r"/api/files/([^/]+)/move", route)
                        if method == "POST" and move_m:
                            fid = urllib.parse.unquote(move_m.group(1))
                            body = self._read_json_body()
                            res = owner._move_gcs_reference(
                                fid,
                                str(body.get("target_category") or ""),
                                conflict_policy=str(body.get("conflict_policy") or owner._get_default_conflict_policy()),
                                target_subfolder=body.get("target_subfolder") or body.get("subfolder"),
                            )
                            self._send_json(200, res)
                            return

                        del_m = re.fullmatch(r"/api/files/([^/]+)(?:/trash)?", route)
                        if (method == "DELETE" or (method == "POST" and route.endswith("/trash"))) and del_m:
                            fid = urllib.parse.unquote(del_m.group(1))
                            res = owner._delete_gcs_reference(fid)
                            self._send_json(200, res)
                            return

                        # 5. Multi-Channel Pack, Compiler & Episode Handoff APIs (Lazy-Imported)
                        if method == "GET" and route == "/api/channels":
                            listing = owner._get_channel_store().list_channels(env=owner.env)
                            self._send_json(200, listing)
                            return

                        if method == "POST" and route == "/api/channels":
                            body = self._read_json_body()
                            created = owner._get_channel_store().create_channel(body, env=owner.env)
                            self._send_json(200, created)
                            return

                        ch_route_m = re.fullmatch(r"/api/channels/([^/]+)(?:/(.*))?", route)
                        if ch_route_m:
                            from platodoom.channels import (
                                CHANNEL_KIND_CHARACTER_SWAP,
                                CHANNEL_KIND_REF2VA,
                                MAX_AUDIO_UPLOAD_BODY_BYTES,
                                SEED_AUTO_ASSET_BINDING_MAP,
                                apply_seed_bank_action,
                                build_default_channel_manifest,
                                draw_random_seed,
                                get_active_channel_id,
                                get_channel_kind,
                                get_channel_preferences,
                                list_render_profiles,
                                randomize_pool_subset,
                                save_channel_preferences,
                                set_active_channel_id,
                                validate_channel_id,
                            )

                            cid = validate_channel_id(urllib.parse.unquote(ch_route_m.group(1)))
                            subpath = (ch_route_m.group(2) or "").strip("/")
                            ch_kind = get_channel_kind(cid, env=owner.env)

                            if method == "GET" and subpath == "":
                                from platodoom.episode_compiler import get_compiler_capabilities

                                set_active_channel_id(cid, env=owner.env)
                                caps = get_compiler_capabilities(env=owner.env)
                                gcs_st = owner._get_gcs_status(probe_remote=False)
                                gcs_ready = bool(gcs_st.get("ready"))
                                if gcs_ready:
                                    store = owner._get_channel_store()
                                    payload = store.list_channel_assets(cid, env=owner.env)
                                    payload["authenticated"] = True
                                    payload["gcs_ready"] = True
                                    payload["gcs_status"] = gcs_st
                                    payload["compiler_capabilities"] = caps
                                    self._send_json(200, payload)
                                else:
                                    prefs = get_channel_preferences(cid, env=owner.env)
                                    default_manifest = build_default_channel_manifest(cid, env=owner.env)
                                    listing = owner._get_channel_store().list_channels(env=owner.env)
                                    if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                        from platodoom.character_swap import (
                                            CHARACTER_SWAP_NOTEBOOK_NAME,
                                            DEFAULT_SWAP_INSTRUCTION,
                                            list_character_swap_render_profiles,
                                        )

                                        self._send_json(
                                            200,
                                            {
                                                "ok": True,
                                                "authenticated": False,
                                                "gcs_ready": False,
                                                "gcs_status": gcs_st,
                                                "channel_id": cid,
                                                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                                                "active_channel_id": listing["active_channel_id"],
                                                "channels": listing["channels"],
                                                "channel_manifest": default_manifest,
                                                "sticky_render_profile": prefs["sticky_render_profile"],
                                                "render_profiles": list_character_swap_render_profiles(),
                                                "preferences": prefs,
                                                "default_swap_instruction": DEFAULT_SWAP_INSTRUCTION,
                                                "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                                                "channel_colab_url": None,
                                                "videos": [],
                                                "people": [],
                                                "swap_jobs": [],
                                                "compiler_capabilities": caps,
                                            },
                                        )
                                    else:
                                        from platodoom.visual_styles import list_visual_style_presets

                                        self._send_json(
                                            200,
                                            {
                                                "ok": True,
                                                "authenticated": False,
                                                "gcs_ready": False,
                                                "gcs_status": gcs_st,
                                                "channel_id": cid,
                                                "channel_kind": CHANNEL_KIND_REF2VA,
                                                "active_channel_id": listing["active_channel_id"],
                                                "channels": listing["channels"],
                                                "channel_manifest": default_manifest,
                                                "seed_bank": prefs["seed_bank"],
                                                "aspect_ratio": prefs.get("aspect_ratio", "9:16"),
                                                "sticky_render_profile": prefs["sticky_render_profile"],
                                                "render_profiles": list_render_profiles(channel_kind=CHANNEL_KIND_REF2VA),
                                                "visual_style_presets": list_visual_style_presets(),
                                                "preferences": prefs,
                                                "people": [],
                                                "assets": [],
                                                "styles": [],
                                                "asset_subfolders": {"props": [], "weapons": [], "vehicles": []},
                                                "seed_auto_asset_binding_map": dict(SEED_AUTO_ASSET_BINDING_MAP),
                                                "sets": [],
                                                "voices": [],
                                                "music": [],
                                                "episodes": [],
                                                "compiler_capabilities": caps,
                                            },
                                        )
                                return

                            if method == "POST" and subpath == "seeds":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Seed banks are only supported on Ref2VA Episode channels (channel '{cid}' is a Character Swap channel).",
                                        status_code=400,
                                    )
                                body = self._read_json_body()
                                action = str(body.get("action") or "").strip().lower()
                                gcs_ready = bool(owner._get_gcs_status(probe_remote=False).get("ready"))
                                ch_manifest = None
                                if gcs_ready:
                                    store = owner._get_channel_store()
                                    ch_bundle = store.read_or_init_channel_manifest(cid, env=owner.env)
                                    ch_manifest = dict(ch_bundle["manifest"])
                                    current_seeds = (
                                        ch_manifest["seed_bank"]
                                        if isinstance(ch_manifest.get("seed_bank"), list)
                                        else get_channel_preferences(cid, env=owner.env)["seed_bank"]
                                    )
                                else:
                                    current_seeds = get_channel_preferences(cid, env=owner.env)["seed_bank"]

                                updated_seeds = apply_seed_bank_action(current_seeds, action, body)
                                save_channel_preferences(
                                    {"seed_bank": updated_seeds},
                                    channel_id=cid,
                                    env=owner.env,
                                )
                                gcs_synced = False
                                if gcs_ready and ch_manifest is not None:
                                    ch_manifest["seed_bank"] = updated_seeds
                                    owner._get_channel_store().write_channel_manifest(cid, ch_manifest)
                                    gcs_synced = True
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "seed_bank": updated_seeds,
                                        "gcs_synced": gcs_synced,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "seeds/random":
                                t0_rand = time.perf_counter()
                                body = self._read_json_body()
                                prefs = get_channel_preferences(cid, env=owner.env)
                                active_bank = (
                                    body["seed_bank"]
                                    if isinstance(body.get("seed_bank"), list)
                                    else prefs["seed_bank"]
                                )
                                last_id = (
                                    body.get("last_seed_id")
                                    if "last_seed_id" in body
                                    else prefs.get("last_random_seed_id")
                                )
                                drawn = draw_random_seed(active_bank, last_seed_id=last_id)
                                save_channel_preferences(
                                    {"last_random_seed_id": drawn["seed"]["id"]},
                                    channel_id=cid,
                                    env=owner.env,
                                )
                                latency_ms = round((time.perf_counter() - t0_rand) * 1000.0, 3)
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "seed": drawn["seed"],
                                        "enabled_count": drawn["enabled_count"],
                                        "latency_ms": latency_ms,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "pool":
                                body = self._read_json_body()
                                pool_patch: Dict[str, Any] = {}
                                for key in ("excluded_subject_ids", "excluded_set_ids", "excluded_item_ids", "target_knight_count"):
                                    if key in body:
                                        pool_patch[key] = body[key]
                                prefs = save_channel_preferences(
                                    pool_patch,
                                    channel_id=cid,
                                    env=owner.env,
                                )
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "preferences": prefs,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "randomize":
                                t0_rand = time.perf_counter()
                                body = self._read_json_body()
                                kind = str(body.get("kind") or "knight").strip().lower()
                                if kind not in ("knight", "set"):
                                    raise FilmsValidationError(
                                        "INVALID_POOL_CONFIG",
                                        f"Unsupported randomize kind '{kind}'. Use 'knight' or 'set'.",
                                        status_code=400,
                                    )
                                prefs = get_channel_preferences(cid, env=owner.env)
                                if isinstance(body.get("items"), list):
                                    items_pool = list(body["items"])
                                elif owner._get_gcs_status(probe_remote=False).get("ready"):
                                    store = owner._get_channel_store()
                                    if kind == "knight":
                                        people_res = store.list_reference_files(category="people")
                                        items_pool = list((people_res.get("categories") or {}).get("people") or [])
                                    else:
                                        items_pool = list(
                                            store.list_channel_assets(cid, env=owner.env).get("sets") or []
                                        )
                                else:
                                    items_pool = []

                                excluded_ids = (
                                    body["excluded_ids"]
                                    if ("excluded_ids" in body and body["excluded_ids"] is not None)
                                    else (
                                        prefs["excluded_subject_ids"]
                                        if kind == "knight"
                                        else prefs["excluded_set_ids"]
                                    )
                                )
                                req_count = (
                                    body["count"]
                                    if ("count" in body and body["count"] is not None)
                                    else (prefs["target_knight_count"] if kind == "knight" else 1)
                                )
                                excl_set = {str(x).strip() for x in (excluded_ids or []) if str(x).strip()}
                                eligible_count = sum(
                                    1
                                    for it in items_pool
                                    if isinstance(it, Mapping)
                                    and str(it.get("id") or it.get("drive_file_id") or "").strip() not in excl_set
                                )
                                selected = randomize_pool_subset(
                                    items_pool,
                                    excluded_ids=excluded_ids,
                                    count=req_count,
                                    kind=kind,
                                    allow_empty=(kind == "set"),
                                )
                                selected_ids = [
                                    str(it.get("id") or it.get("drive_file_id") or "")
                                    for it in selected
                                ]
                                latency_ms = round((time.perf_counter() - t0_rand) * 1000.0, 3)
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "kind": kind,
                                        "selected": selected,
                                        "selected_ids": selected_ids,
                                        "eligible_count": eligible_count,
                                        "latency_ms": latency_ms,
                                    },
                                )
                                return

                            if method == "POST" and subpath in ("profile", "settings"):
                                body = self._read_json_body()
                                prefs = save_channel_preferences(body, channel_id=cid, env=owner.env)
                                gcs_synced = False
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if owner._get_gcs_status(probe_remote=False).get("ready"):
                                    store = owner._get_channel_store()
                                    ch_bundle = store.read_or_init_channel_manifest(cid, env=owner.env)
                                    ch_manifest = dict(ch_bundle["manifest"])
                                    srp = prefs["sticky_render_profile"]
                                    ch_manifest["channel_kind"] = ch_kind
                                    ch_manifest["display_title"] = prefs["display_title"]
                                    if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                        ch_manifest["sticky_render_profile"] = dict(srp)
                                        ch_manifest["default_swap_style"] = prefs.get("default_swap_style", "true_replace")
                                        ch_manifest["default_sam_target"] = prefs.get("default_sam_target", "person")
                                        ch_manifest["default_resolution_cap"] = prefs.get("default_resolution_cap", "768")
                                        ch_manifest["default_prompt_refiner"] = bool(prefs.get("default_prompt_refiner", True))
                                        ch_manifest["default_prompt_refiner_mode"] = (
                                            "refined" if prefs.get("default_prompt_refiner", True) else "verbatim"
                                        )
                                        ch_manifest["default_compiler_backend"] = prefs.get("compiler_backend", "agy-local")
                                        ch_manifest["default_mask_expansion_px"] = int(prefs.get("default_sam_expansion_px", 64))
                                    else:
                                        ch_manifest["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                                        ch_manifest["default_visual_style"] = prefs.get("default_visual_style")
                                        ch_manifest["base_steps"] = prefs.get("base_steps", 30)
                                        ch_manifest["dialogue_mode"] = prefs["dialogue_mode"]
                                        ch_manifest["music_mode"] = prefs["music_mode"]
                                        ch_manifest["episode_mode"] = prefs["episode_mode"]
                                        ch_manifest["aspect_ratio"] = prefs.get("aspect_ratio", "9:16")
                                        ch_manifest["width"] = prefs.get("width", 768)
                                        ch_manifest["height"] = prefs.get("height", 1344)
                                        ch_manifest["draft_width"] = prefs.get("draft_width", 544)
                                        ch_manifest["draft_height"] = prefs.get("draft_height", 960)
                                        sb = dict(ch_manifest.get("style_bible") or {})
                                        sb["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                                        sb["dialogue_mode"] = prefs["dialogue_mode"]
                                        sb["music_mode"] = prefs["music_mode"]
                                        sb["episode_mode"] = prefs["episode_mode"]
                                        sb["aspect_ratio"] = prefs.get("aspect_ratio", "9:16")
                                        sb["resolution"] = f"{prefs.get('width', 768)}x{prefs.get('height', 1344)}"
                                        sb["draft_resolution"] = f"{prefs.get('draft_width', 544)}x{prefs.get('draft_height', 960)}"
                                        ch_manifest["style_bible"] = sb
                                        ch_manifest["sticky_render_profile"] = {
                                            "profile_id": srp["profile_id"],
                                            "workflow_mode": srp["workflow_mode"],
                                            "use_realism_lora": srp["use_realism_lora"],
                                            "realism_lora_strength": srp["realism_lora_strength"],
                                            "realism_trigger_token": srp.get("realism_trigger_token", ""),
                                            "steps": srp.get("steps", 30),
                                        }
                                        ch_manifest["default_clip_count"] = prefs["default_clip_count"]
                                    from platodoom.watermark import normalize_watermark_config

                                    wm_cfg = normalize_watermark_config(prefs.get("watermark_enabled", True))
                                    ch_manifest["watermark_enabled"] = wm_cfg["enabled"]
                                    ch_manifest["post_processing"] = {"watermark": wm_cfg}
                                    store.write_channel_manifest(cid, ch_manifest)
                                    gcs_synced = True
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "channel_kind": ch_kind,
                                        "active_channel_id": get_active_channel_id(env=owner.env),
                                        "channel_manifest": ch_manifest,
                                        "aspect_ratio": prefs.get("aspect_ratio", "9:16"),
                                        "sticky_render_profile": prefs["sticky_render_profile"],
                                        "preferences": prefs,
                                        "gcs_synced": gcs_synced,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "clips/compile":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Custom Clip Builder is only supported on Ref2VA Episode channels (channel '{cid}' is a Character Swap channel).",
                                        status_code=400,
                                    )
                                from platodoom.episode_compiler import compile_single_custom_clip

                                body = dict(self._read_json_body())
                                prefs_curr = get_channel_preferences(cid, env=owner.env)
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if owner._get_gcs_status(probe_remote=False).get("ready"):
                                    try:
                                        ch_manifest = owner._get_channel_store().read_or_init_channel_manifest(
                                            cid, env=owner.env
                                        )["manifest"]
                                    except Exception:
                                        pass
                                res = compile_single_custom_clip(
                                    channel_id=cid,
                                    visual_references=body.get("visual_references") or body.get("references") or [],
                                    voice_references=body.get("voice_references") or [],
                                    situation=str(body.get("situation") or ""),
                                    raw_prompt=str(body.get("raw_prompt") or body.get("prompt") or ""),
                                    verbatim=bool(body.get("verbatim", False)),
                                    num_frames=int(body.get("num_frames") or 124),
                                    camera_style_id=body.get("camera_style_id"),
                                    camera_styles_bank=ch_manifest.get("camera_styles"),
                                    render_profile=body.get("render_profile") if body.get("render_profile") is not None else prefs_curr.get("sticky_render_profile"),
                                    visual_style=body.get("visual_style"),
                                    aspect_ratio=body.get("aspect_ratio") or prefs_curr.get("aspect_ratio"),
                                    steps=body.get("steps"),
                                    ref_image_size=body.get("ref_image_size"),
                                    dialogue_mode=str(body.get("dialogue_mode") or prefs_curr.get("dialogue_mode") or "non_verbal_only"),
                                    music_mode=str(body.get("music_mode") or prefs_curr.get("music_mode") or "external_bed_only"),
                                    aesthetic_vibe=body.get("aesthetic_vibe") or ch_manifest.get("aesthetics_markdown") or ch_manifest.get("aesthetic_vibe"),
                                    clip_index=int(body.get("clip_index") or 1),
                                    seed=body.get("seed"),
                                    compiler_backend=str(body.get("compiler_backend") or body.get("backend") or prefs_curr.get("compiler_backend") or "agy-local"),
                                    timeout_sec=float(body.get("timeout_sec") or 55.0),
                                    env=owner.env,
                                    agy_runner_fn=owner._agy_runner_fn,
                                    qwen_client_fn=owner._qwen_client_fn,
                                    channel_manifest=ch_manifest,
                                )
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "sets/upload":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Sets are only supported on Ref2VA Episode channels (channel '{cid}' is a Character Swap channel).",
                                        status_code=400,
                                    )
                                ctype = str(self.headers.get("Content-Type") or "")
                                raw_body = self._read_bounded_body(MAX_UPLOAD_BODY_BYTES)
                                if ctype.lower().startswith("multipart/form-data"):
                                    fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                    if uploaded is None:
                                        raise FilmsValidationError("MISSING_FILE", "No set image file provided.")
                                    filename, file_bytes = uploaded
                                    conflict_policy = fields.get("conflict_policy") or owner._get_default_conflict_policy()
                                else:
                                    raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "set.png")
                                    filename = urllib.parse.unquote(raw_fname)
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner._get_default_conflict_policy()
                                    )
                                    file_bytes = raw_body
                                res = owner._get_channel_store().upload_channel_set_image(
                                    cid,
                                    filename,
                                    file_bytes,
                                    conflict_policy=conflict_policy,
                                )
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "voices/upload":
                                ctype = str(self.headers.get("Content-Type") or "")
                                raw_body = self._read_bounded_body(MAX_VOICE_UPLOAD_BODY_BYTES)
                                if ctype.lower().startswith("multipart/form-data"):
                                    fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                    if uploaded is None:
                                        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "No voice audio file provided.")
                                    filename, file_bytes = uploaded
                                    conflict_policy = fields.get("conflict_policy") or owner._get_default_conflict_policy()
                                else:
                                    raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "voice.wav")
                                    filename = urllib.parse.unquote(raw_fname)
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner._get_default_conflict_policy()
                                    )
                                    file_bytes = raw_body
                                fd, tmp_name = tempfile.mkstemp(prefix="platodoom_voice_up_", suffix=".audio")
                                tmp_p = Path(tmp_name)
                                try:
                                    os.fchmod(fd, 0o600)
                                    with os.fdopen(fd, "wb") as fh:
                                        fh.write(file_bytes)
                                        fh.flush()
                                    res = owner._upload_reference_to_gcs(
                                        category="voices",
                                        filename=filename,
                                        temp_path=tmp_p,
                                        file_size=len(file_bytes),
                                        conflict_policy=conflict_policy,
                                    )
                                finally:
                                    try:
                                        tmp_p.unlink(missing_ok=True)
                                    except OSError:
                                        pass
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "music/upload":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Music beds are only supported on Ref2VA Episode channels (channel '{cid}' is a Character Swap channel).",
                                        status_code=400,
                                    )
                                ctype = str(self.headers.get("Content-Type") or "")
                                raw_body = self._read_bounded_body(MAX_AUDIO_UPLOAD_BODY_BYTES)
                                if ctype.lower().startswith("multipart/form-data"):
                                    fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                    if uploaded is None:
                                        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "No audio file provided.")
                                    filename, file_bytes = uploaded
                                    conflict_policy = fields.get("conflict_policy") or owner._get_default_conflict_policy()
                                else:
                                    raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "track.mp3")
                                    filename = urllib.parse.unquote(raw_fname)
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner._get_default_conflict_policy()
                                    )
                                    file_bytes = raw_body
                                res = owner._get_channel_store().upload_channel_music_track(
                                    cid,
                                    filename,
                                    file_bytes,
                                    conflict_policy=conflict_policy,
                                )
                                self._send_json(200, res)
                                return

                            ch_media_m = re.fullmatch(r"assets/([^/]+)/media", subpath)
                            if method in ("GET", "HEAD") and ch_media_m:
                                fid = urllib.parse.unquote(ch_media_m.group(1))
                                owner._stream_gcs_media_to_handler(
                                    fid,
                                    self,
                                    method=method,
                                    range_header=self.headers.get("Range"),
                                    if_range=self.headers.get("If-Range"),
                                )
                                return

                            ch_nb_dl_m = re.fullmatch(r"notebooks/([^/]+)/([^/]+)", subpath)
                            if method == "GET" and ch_nb_dl_m:
                                from platodoom.films_colab import resolve_staged_local_notebook_path

                                target_id = urllib.parse.unquote(ch_nb_dl_m.group(1))
                                nb_name = urllib.parse.unquote(ch_nb_dl_m.group(2))
                                if not nb_name.endswith(".ipynb") or "/" in nb_name or "\\" in nb_name or ".." in nb_name:
                                    raise FilmsValidationError("INVALID_NOTEBOOK_NAME", "Invalid notebook filename.", status_code=400)
                                local_p = resolve_staged_local_notebook_path(cid, target_id, nb_name, env=owner.env)
                                raw_nb_bytes: Optional[bytes] = None
                                if local_p.is_file():
                                    raw_nb_bytes = local_p.read_bytes()
                                else:
                                    gcs_nb_candidates = (
                                        (f"channels/{cid}/{nb_name}", f"channels/{cid}/jobs/{target_id}/{nb_name}")
                                        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP
                                        else (f"channels/{cid}/episodes/{target_id}/{nb_name}",)
                                    )
                                    gcs_client = owner._get_gcs_store()
                                    for gcs_cand in gcs_nb_candidates:
                                        try:
                                            fetched_bytes = gcs_client.get_bytes(gcs_cand)
                                            if fetched_bytes:
                                                raw_nb_bytes = fetched_bytes
                                                break
                                        except Exception:
                                            continue
                                if not raw_nb_bytes:
                                    raise FilmsError(
                                        "NOTEBOOK_NOT_FOUND",
                                        f"Staged notebook '{nb_name}' not found locally or in GCS. Stage/launch first.",
                                        status_code=404,
                                    )
                                safe_dl_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(nb_name).name)
                                self._send_bytes(
                                    200,
                                    raw_nb_bytes,
                                    content_type="application/x-ipynb+json",
                                    extra_headers={
                                        "Cache-Control": "no-store",
                                        "Content-Disposition": f'attachment; filename="{safe_dl_name}"',
                                    },
                                )
                                return

                            ch_vid_vis_m = re.fullmatch(r"videos/([^/]+)/visibility", subpath)
                            if method == "POST" and ch_vid_vis_m:
                                from platodoom.gcs_storage import curate_catalog_video

                                vid = urllib.parse.unquote(ch_vid_vis_m.group(1))
                                body = self._read_json_body()
                                vkind = str(body.get("video_kind") or ("swap" if ch_kind == CHANNEL_KIND_CHARACTER_SWAP else "scene")).strip().lower()
                                if "hidden" not in body:
                                    raise FilmsValidationError("MISSING_HIDDEN_FLAG", "Boolean 'hidden' field is required.", status_code=400)
                                res = curate_catalog_video(
                                    owner._get_gcs_store(),
                                    channel_id=cid,
                                    video_id=vid,
                                    video_kind=vkind,
                                    action="set_visibility",
                                    hidden=bool(body.get("hidden")),
                                )
                                self._send_json(200, res)
                                return

                            ch_vid_tags_m = re.fullmatch(r"videos/([^/]+)/tags", subpath)
                            if method == "POST" and ch_vid_tags_m:
                                from platodoom.gcs_storage import curate_catalog_video

                                vid = urllib.parse.unquote(ch_vid_tags_m.group(1))
                                body = self._read_json_body()
                                vkind = str(body.get("video_kind") or ("swap" if ch_kind == CHANNEL_KIND_CHARACTER_SWAP else "scene")).strip().lower()
                                raw_tags = body.get("tags")
                                if not isinstance(raw_tags, list):
                                    raise FilmsValidationError("INVALID_TAGS", "'tags' must be a list of strings.", status_code=400)
                                res = curate_catalog_video(
                                    owner._get_gcs_store(),
                                    channel_id=cid,
                                    video_id=vid,
                                    video_kind=vkind,
                                    action="set_tags",
                                    tags=[str(t) for t in raw_tags],
                                )
                                self._send_json(200, res)
                                return

                            ch_vid_del_m = re.fullmatch(r"videos/([^/]+)", subpath)
                            if method == "DELETE" and ch_vid_del_m:
                                from platodoom.gcs_storage import curate_catalog_video

                                vid = urllib.parse.unquote(ch_vid_del_m.group(1))
                                vkind = str(query.get("video_kind") or ("swap" if ch_kind == CHANNEL_KIND_CHARACTER_SWAP else "scene")).strip().lower()
                                res = curate_catalog_video(
                                    owner._get_gcs_store(),
                                    channel_id=cid,
                                    video_id=vid,
                                    video_kind=vkind,
                                    action="delete",
                                )
                                self._send_json(200, res)
                                return

                            ch_del_m = re.fullmatch(r"assets/([^/]+)(?:/trash)?", subpath)
                            if (method == "DELETE" or (method == "POST" and subpath.endswith("/trash"))) and ch_del_m:
                                fid = urllib.parse.unquote(ch_del_m.group(1))
                                res = owner._get_channel_store().delete_channel_asset(fid)
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "compile":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Ref2VA episode compiler is forbidden on Character Swap channel '{cid}'. Use /api/channels/{cid}/swap/compile.",
                                        status_code=400,
                                    )
                                from platodoom.episode_compiler import compile_episode_prompts

                                body = dict(self._read_json_body())
                                body["channel_id"] = cid
                                gcs_ready = bool(owner._get_gcs_status(probe_remote=False).get("ready"))
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if gcs_ready:
                                    store = owner._get_channel_store()
                                    try:
                                        ch_manifest = store.read_or_init_channel_manifest(
                                            cid, env=owner.env
                                        )["manifest"]
                                    except Exception:
                                        pass
                                    if "items" not in body and "assets" not in body:
                                        try:
                                            prefs_curr = get_channel_preferences(cid, env=owner.env)
                                            excl_items = set(prefs_curr.get("excluded_item_ids") or [])
                                            alist = store.list_reference_files(
                                                category="assets",
                                                include_asset_subfolders=True,
                                            )
                                            raw_assets = list((alist.get("categories") or {}).get("assets") or [])
                                            body["items"] = [
                                                {**a, "selected": False}
                                                for a in raw_assets
                                                if isinstance(a, dict) and str(a.get("id") or "") not in excl_items
                                            ]
                                        except Exception:
                                            pass
                                    if "voices" not in body and not (
                                        isinstance(body.get("assets"), Mapping)
                                        and "voices" in (body.get("assets") or {})
                                    ):
                                        try:
                                            vlist = store.list_reference_files(
                                                category="voices",
                                                include_voices=True,
                                            )
                                            raw_voices = list((vlist.get("categories") or {}).get("voices") or [])
                                            body["voices"] = [
                                                {**v, "selected": False}
                                                for v in raw_voices
                                                if isinstance(v, dict)
                                            ]
                                        except Exception:
                                            pass
                                if bool(body.get("random_seed")) and not str(body.get("premise") or "").strip():
                                    prefs = get_channel_preferences(cid, env=owner.env)
                                    active_bank = (
                                        ch_manifest["seed_bank"]
                                        if isinstance(ch_manifest.get("seed_bank"), list)
                                        else prefs["seed_bank"]
                                    )
                                    drawn = draw_random_seed(
                                        active_bank,
                                        last_seed_id=prefs.get("last_random_seed_id"),
                                    )
                                    body["premise"] = drawn["seed"]["text"]
                                    save_channel_preferences(
                                        {"last_random_seed_id": drawn["seed"]["id"]},
                                        channel_id=cid,
                                        env=owner.env,
                                    )
                                draft = compile_episode_prompts(
                                    body,
                                    channel_manifest=ch_manifest,
                                    env=owner.env,
                                    agy_runner_fn=owner._agy_runner_fn,
                                    qwen_client_fn=owner._qwen_client_fn,
                                )
                                published = None
                                autopilot = bool(body.get("autopilot", False))
                                if autopilot:
                                    published = owner._get_channel_store().publish_episode_manifest(cid, draft)
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "draft": draft,
                                        "autopilot": autopilot,
                                        "published_episode": published,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "reroll-clip":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Ref2VA clip reroll is not supported on Character Swap channel '{cid}'.",
                                        status_code=400,
                                    )
                                from platodoom.episode_compiler import reroll_single_clip

                                body = dict(self._read_json_body())
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if owner._get_gcs_status(probe_remote=False).get("ready"):
                                    store = owner._get_channel_store()
                                    try:
                                        ch_manifest = store.read_or_init_channel_manifest(
                                            cid, env=owner.env
                                        )["manifest"]
                                    except Exception:
                                        pass
                                    draft_assets = (
                                        (body.get("draft") or body.get("episode") or {}).get("assets")
                                        if isinstance(body.get("draft") or body.get("episode"), Mapping)
                                        else {}
                                    )
                                    has_draft_items = bool(
                                        isinstance(draft_assets, Mapping) and (draft_assets.get("items") or [])
                                    )
                                    if "items" not in body and "assets" not in body and not has_draft_items:
                                        try:
                                            prefs_curr = get_channel_preferences(cid, env=owner.env)
                                            excl_items = set(prefs_curr.get("excluded_item_ids") or [])
                                            alist = store.list_reference_files(category="assets")
                                            raw_assets = list((alist.get("categories") or {}).get("assets") or [])
                                            body["items"] = [
                                                {**a, "selected": False}
                                                for a in raw_assets
                                                if isinstance(a, dict) and str(a.get("id") or "") not in excl_items
                                            ]
                                        except Exception:
                                            pass
                                    has_draft_voices = bool(
                                        isinstance(draft_assets, Mapping) and (draft_assets.get("voices") or [])
                                    )
                                    if "voices" not in body and not has_draft_voices:
                                        try:
                                            vlist = store.list_reference_files(
                                                category="voices",
                                                include_voices=True,
                                            )
                                            raw_voices = list((vlist.get("categories") or {}).get("voices") or [])
                                            body["voices"] = [
                                                {**v, "selected": False}
                                                for v in raw_voices
                                                if isinstance(v, dict)
                                            ]
                                        except Exception:
                                            pass
                                res = reroll_single_clip(
                                    body,
                                    channel_manifest=ch_manifest,
                                    env=owner.env,
                                    agy_runner_fn=owner._agy_runner_fn,
                                    qwen_client_fn=owner._qwen_client_fn,
                                )
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "episodes/publish":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Ref2VA episode publish is forbidden on Character Swap channel '{cid}'. Use /api/channels/{cid}/swap/jobs.",
                                        status_code=400,
                                    )
                                body = self._read_json_body()
                                manifest_obj = body.get("episode") or body.get("draft") or body.get("manifest") or body
                                res = owner._get_channel_store().publish_episode_manifest(cid, manifest_obj)
                                self._send_json(200, res)
                                return

                            if method == "GET" and subpath == "episodes":
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Ref2VA episodes listing is not supported on Character Swap channel '{cid}'. Use /api/channels/{cid}/swap/jobs.",
                                        status_code=400,
                                    )
                                episodes = owner._get_channel_store().list_episodes(cid)
                                self._send_json(
                                    200,
                                    {"ok": True, "channel_id": cid, "episodes": episodes},
                                )
                                return

                            # 5b. Character Swap (Video-to-Video) Channel Endpoints
                            if method == "POST" and subpath == "swap/compile":
                                if ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Character Swap prompt compilation requires a Character Swap channel (channel '{cid}' is '{ch_kind}').",
                                        status_code=400,
                                    )
                                from platodoom.character_swap import compile_character_swap_prompt

                                body = dict(self._read_json_body())
                                body["channel_id"] = cid
                                compiled = compile_character_swap_prompt(
                                    body,
                                    env=owner.env,
                                    agy_runner_fn=owner._agy_runner_fn,
                                    qwen_client_fn=owner._qwen_client_fn,
                                )
                                self._send_json(200, compiled)
                                return

                            if method == "GET" and subpath == "swap/jobs":
                                if ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Character Swap jobs listing requires a Character Swap channel (channel '{cid}' is '{ch_kind}').",
                                        status_code=400,
                                    )
                                jobs = owner._get_channel_store().list_swap_jobs(cid)
                                self._send_json(
                                    200,
                                    {"ok": True, "channel_id": cid, "swap_jobs": jobs},
                                )
                                return

                            if method == "POST" and subpath == "swap/jobs":
                                if ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Character Swap job publishing requires a Character Swap channel (channel '{cid}' is '{ch_kind}').",
                                        status_code=400,
                                    )
                                body = dict(self._read_json_body())
                                job_obj = body.get("job") if isinstance(body.get("job"), Mapping) else body
                                res = owner._get_channel_store().publish_swap_job_manifest(cid, job_obj)
                                self._send_json(200, res)
                                return

                            swap_rerun_m = re.fullmatch(r"swap/jobs/([^/]+)/rerun-sam", subpath)
                            if method == "POST" and swap_rerun_m:
                                if ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Re-Run SAM requires a Character Swap channel (channel '{cid}' is '{ch_kind}').",
                                        status_code=400,
                                    )
                                from platodoom.character_swap import normalize_sam_config
                                from platodoom.films_colab import launch_swap_on_colab

                                jid = urllib.parse.unquote(swap_rerun_m.group(1))
                                body = dict(self._read_json_body())
                                store = owner._get_channel_store()
                                existing_job, _jfid, _jlink = store.read_swap_job_manifest(cid, jid)
                                merged_job = copy.deepcopy(existing_job)
                                merged_sam = dict(merged_job.get("sam_config") or {})
                                raw_sam_override = (
                                    body.get("sam_config")
                                    if isinstance(body.get("sam_config"), Mapping)
                                    else (body.get("sam") if isinstance(body.get("sam"), Mapping) else {})
                                )
                                for canonical_k, alias_k in (
                                    ("target_description", "target_description"),
                                    ("selection", "selection_rule"),
                                    ("index", "selection_index"),
                                    ("expansion_px", "mask_expansion_px"),
                                    ("detect_threshold", "detect_threshold"),
                                    ("track_threshold", "track_threshold"),
                                    ("recover_empty_frames", "recover_empty_frames"),
                                ):
                                    if canonical_k in raw_sam_override:
                                        merged_sam[canonical_k] = raw_sam_override[canonical_k]
                                    elif alias_k in raw_sam_override:
                                        merged_sam[canonical_k] = raw_sam_override[alias_k]
                                    elif canonical_k in body:
                                        merged_sam[canonical_k] = body[canonical_k]
                                    elif alias_k in body:
                                        merged_sam[canonical_k] = body[alias_k]
                                merged_job["sam_config"] = normalize_sam_config(merged_sam)
                                merged_job["execution_mode"] = "mask_preview_only"
                                merged_job["job_id"] = jid
                                merged_job["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                                pub_res = store.publish_swap_job_manifest(cid, merged_job)
                                launch_res = launch_swap_on_colab(
                                    store,
                                    cid,
                                    mode=str(body.get("mode") or "open_tab"),
                                    job_id=jid,
                                    render_profile=body.get("render_profile") or body.get("profile_id") or merged_job.get("render_profile"),
                                    precision=str(body.get("precision") or "auto"),
                                    hero_steps_override=int(body.get("hero_steps_override") or 0),
                                    publish_first=False,
                                    headless=bool(body.get("headless", False)),
                                    config=owner._config_override,
                                    env=owner.env,
                                    worker_fn=owner._colab_worker_fn,
                                    drive_sync_fn=owner._drive_sync_fn,
                                )
                                launch_res["job"] = pub_res["job"]
                                launch_res["updated_in_place"] = True
                                self._send_json(200, launch_res)
                                return

                            swap_proceed_m = re.fullmatch(r"swap/jobs/([^/]+)/proceed-full-swap", subpath)
                            if method == "POST" and swap_proceed_m:
                                if ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                                    raise FilmsValidationError(
                                        "CHANNEL_KIND_MISMATCH",
                                        f"Proceed to Full Swap requires a Character Swap channel (channel '{cid}' is '{ch_kind}').",
                                        status_code=400,
                                    )
                                from platodoom.character_swap import (
                                    DEFAULT_SWAP_STYLE,
                                    normalize_ref_image_size,
                                    normalize_sam_config,
                                    normalize_swap_style,
                                    ref_image_size_for_swap_style,
                                    resolve_character_swap_profile,
                                )
                                from platodoom.films_colab import launch_swap_on_colab

                                jid = urllib.parse.unquote(swap_proceed_m.group(1))
                                body = dict(self._read_json_body())
                                store = owner._get_channel_store()
                                existing_job, _jfid, _jlink = store.read_swap_job_manifest(cid, jid)
                                merged_job = copy.deepcopy(existing_job)
                                raw_sam_override = (
                                    body.get("sam_config")
                                    if isinstance(body.get("sam_config"), Mapping)
                                    else (body.get("sam") if isinstance(body.get("sam"), Mapping) else None)
                                )
                                if isinstance(raw_sam_override, Mapping):
                                    merged_sam = dict(merged_job.get("sam_config") or {})
                                    for canonical_k, alias_k in (
                                        ("target_description", "target_description"),
                                        ("selection", "selection_rule"),
                                        ("index", "selection_index"),
                                        ("expansion_px", "mask_expansion_px"),
                                        ("detect_threshold", "detect_threshold"),
                                        ("track_threshold", "track_threshold"),
                                        ("recover_empty_frames", "recover_empty_frames"),
                                    ):
                                        if canonical_k in raw_sam_override:
                                            merged_sam[canonical_k] = raw_sam_override[canonical_k]
                                        elif alias_k in raw_sam_override:
                                            merged_sam[canonical_k] = raw_sam_override[alias_k]
                                    merged_job["sam_config"] = normalize_sam_config(merged_sam)
                                if body.get("render_profile") or body.get("profile_id"):
                                    merged_job["render_profile"] = resolve_character_swap_profile(
                                        body.get("render_profile") or body.get("profile_id"),
                                        strict=True,
                                    )
                                if body.get("swap_style"):
                                    merged_job["swap_style"] = normalize_swap_style(
                                        body["swap_style"],
                                        default=DEFAULT_SWAP_STYLE,
                                        strict=True,
                                    )
                                    if not body.get("ref_image_size"):
                                        merged_job["ref_image_size"] = ref_image_size_for_swap_style(merged_job["swap_style"])
                                if body.get("ref_image_size"):
                                    merged_job["ref_image_size"] = normalize_ref_image_size(
                                        body["ref_image_size"],
                                        swap_style=str(merged_job.get("swap_style") or DEFAULT_SWAP_STYLE),
                                        strict=True,
                                    )
                                if isinstance(body.get("prompt"), str) and body["prompt"].strip():
                                    merged_job["prompt"] = body["prompt"].strip()
                                elif body.get("prompt_text"):
                                    merged_job["prompt"] = str(body["prompt_text"]).strip()
                                if body.get("resolution_cap"):
                                    merged_job["resolution_cap"] = str(body["resolution_cap"])
                                if body.get("seed") is not None:
                                    merged_job["seed"] = int(body["seed"])
                                merged_job["execution_mode"] = "full_swap"
                                merged_job["job_id"] = jid
                                merged_job["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                                pub_res = store.publish_swap_job_manifest(cid, merged_job)
                                launch_res = launch_swap_on_colab(
                                    store,
                                    cid,
                                    mode=str(body.get("mode") or "open_tab"),
                                    job_id=jid,
                                    render_profile=merged_job.get("render_profile"),
                                    precision=str(body.get("precision") or "auto"),
                                    hero_steps_override=int(body.get("hero_steps_override") or 0),
                                    publish_first=False,
                                    headless=bool(body.get("headless", False)),
                                    config=owner._config_override,
                                    env=owner.env,
                                    worker_fn=owner._colab_worker_fn,
                                    drive_sync_fn=owner._drive_sync_fn,
                                )
                                launch_res["job"] = pub_res["job"]
                                launch_res["updated_in_place"] = True
                                self._send_json(200, launch_res)
                                return

                            if method == "POST" and subpath == "colab/launch":
                                body = dict(self._read_json_body())
                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    from platodoom.films_colab import launch_swap_on_colab

                                    res = launch_swap_on_colab(
                                        owner._get_channel_store(),
                                        cid,
                                        mode=str(body.get("mode") or "open_tab"),
                                        job_id=body.get("job_id"),
                                        manifest=body.get("job") or body.get("manifest") or body.get("draft"),
                                        render_profile=body.get("render_profile") or body.get("profile_id"),
                                        precision=str(body.get("precision") or "auto"),
                                        hero_steps_override=int(body.get("hero_steps_override") or 0),
                                        publish_first=bool(body.get("publish_first", True)),
                                        headless=bool(body.get("headless", False)),
                                        config=owner._config_override,
                                        env=owner.env,
                                        worker_fn=owner._colab_worker_fn,
                                        drive_sync_fn=owner._drive_sync_fn,
                                    )
                                else:
                                    from platodoom.films_colab import launch_episode_on_colab

                                    req_rp_launch = body.get("render_profile") or body.get("profile_id")
                                    if body.get("steps") is not None:
                                        if isinstance(req_rp_launch, Mapping):
                                            req_rp_launch = {**dict(req_rp_launch), "steps": body.get("steps")}
                                        elif isinstance(req_rp_launch, str) and req_rp_launch.strip():
                                            req_rp_launch = {"profile_id": req_rp_launch.strip(), "steps": body.get("steps")}
                                    res = launch_episode_on_colab(
                                        owner._get_channel_store(),
                                        cid,
                                        mode=str(body.get("mode") or "open_tab"),
                                        episode_id=body.get("episode_id"),
                                        manifest=body.get("episode") or body.get("draft"),
                                        render_profile=req_rp_launch,
                                        reroll_clip=int(body.get("reroll_clip") or 0),
                                        publish_first=bool(body.get("publish_first", True)),
                                        headless=bool(body.get("headless", False)),
                                        config=owner._config_override,
                                        env=owner.env,
                                        worker_fn=owner._colab_worker_fn,
                                        drive_sync_fn=owner._drive_sync_fn,
                                    )
                                self._send_json(200, res)
                                return

                            if method == "GET" and subpath == "colab/status":
                                from platodoom.films_colab import get_episode_colab_autorun_status

                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "autorun": get_episode_colab_autorun_status(),
                                    },
                                )
                                return

                            if method == "POST" and subpath == "colab/stop":
                                from platodoom.films_colab import stop_episode_colab_autorun

                                st = stop_episode_colab_autorun(wait_sec=1.0)
                                self._send_json(
                                    200,
                                    {"ok": True, "channel_id": cid, "autorun": st},
                                )
                                return

                            if method == "POST" and subpath == "batch/enqueue":
                                from platodoom.batch_queue import (
                                    enqueue_studio_episode_job,
                                    enqueue_studio_swap_job,
                                    inspect_queues_demand,
                                )

                                body = dict(self._read_json_body())
                                store = owner._get_channel_store()
                                gcs = store._gcs()
                                gcs_bucket = gcs.require_bucket()

                                if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                                    raw_job = body.get("job") or body.get("manifest") or body.get("draft")
                                    if isinstance(raw_job, Mapping) and raw_job:
                                        job_manifest = copy.deepcopy(dict(raw_job))
                                    elif body.get("job_id"):
                                        loaded_job, _, _ = store.read_swap_job_manifest(cid, str(body["job_id"]).strip())
                                        job_manifest = copy.deepcopy(dict(loaded_job))
                                    else:
                                        job_manifest = copy.deepcopy(body)
                                    job_manifest["channel_id"] = cid
                                    if body.get("render_profile") or body.get("profile_id"):
                                        from platodoom.character_swap import resolve_character_swap_profile

                                        job_manifest["render_profile"] = resolve_character_swap_profile(
                                            body.get("render_profile") or body.get("profile_id"),
                                            strict=True,
                                        )
                                    enq = enqueue_studio_swap_job(store, cid, job_manifest, source="studio")
                                else:
                                    raw_ep = body.get("episode") or body.get("draft") or body.get("manifest")
                                    if isinstance(raw_ep, Mapping) and raw_ep:
                                        ep_manifest = copy.deepcopy(dict(raw_ep))
                                    elif body.get("episode_id"):
                                        ep_id_req = str(body["episode_id"]).strip()
                                        ep_obj_path = f"channels/{cid}/episodes/{ep_id_req}/episode.json"
                                        loaded_ep, _ = gcs.get_json(ep_obj_path, default=None)
                                        if not isinstance(loaded_ep, Mapping):
                                            raise FilmsError(
                                                "EPISODE_NOT_FOUND",
                                                f"Episode '{ep_id_req}' was not found in GCS at gs://{gcs_bucket}/{ep_obj_path}.",
                                                status_code=404,
                                            )
                                        ep_manifest = copy.deepcopy(dict(loaded_ep))
                                    else:
                                        ep_manifest = copy.deepcopy(body)
                                    ep_manifest["channel_id"] = cid
                                    if body.get("render_profile") or body.get("profile_id"):
                                        from platodoom.channels import resolve_render_profile
                                        from platodoom.films_colab import _align_manifest_for_target_profile

                                        raw_req_rp = body.get("render_profile") or body.get("profile_id")
                                        if isinstance(raw_req_rp, Mapping):
                                            req_prof = resolve_render_profile(
                                                profile_id=raw_req_rp.get("profile_id") or raw_req_rp.get("render_profile_id"),
                                                workflow_mode=raw_req_rp.get("workflow_mode"),
                                                use_realism_lora=raw_req_rp.get("use_realism_lora"),
                                                realism_lora_strength=raw_req_rp.get("realism_lora_strength"),
                                                steps=body.get("steps") if body.get("steps") is not None else raw_req_rp.get("steps"),
                                                channel_kind=CHANNEL_KIND_REF2VA,
                                                strict=True,
                                            )
                                        else:
                                            req_prof = resolve_render_profile(
                                                str(raw_req_rp),
                                                steps=body.get("steps"),
                                                channel_kind=CHANNEL_KIND_REF2VA,
                                                strict=True,
                                            )
                                        ep_manifest = _align_manifest_for_target_profile(ep_manifest, req_prof)
                                    enq = enqueue_studio_episode_job(store, cid, ep_manifest, source="studio")

                                demand = inspect_queues_demand(gcs)
                                resp_payload = dict(enq)
                                resp_payload["demand"] = demand
                                self._send_json(200, resp_payload)
                                return

                        if method == "GET" and route == "/api/watermark/videos":
                            from platodoom.watermark import is_watermarked_filename

                            gcs_ready = bool(owner._get_gcs_status(probe_remote=False).get("ready"))
                            if not gcs_ready:
                                self._send_json(200, {"ok": True, "authenticated": False, "gcs_ready": False, "videos": [], "jobs": owner.watermark_jobs.list_jobs()})
                                return

                            req_cid = str(query_multi.get("channel_id", [""])[0] or "").strip().lower()
                            store = owner._get_channel_store()
                            listing = store.list_channels(env=owner.env)
                            active_cid = req_cid or str(listing.get("active_channel_id") or "knightcore")
                            ch_entries = list(listing.get("channels") or [])
                            ordered_chs = sorted(
                                ch_entries,
                                key=lambda c: (0 if str(c.get("channel_id") or "") == active_cid else 1, str(c.get("channel_id") or "")),
                            )

                            items_out: List[Dict[str, Any]] = []
                            seen_paths: set[str] = set()

                            for ch in ordered_chs[:8]:
                                cid_i = str(ch.get("channel_id") or "").strip()
                                ctitle_i = str(ch.get("display_title") or cid_i)
                                ckind_i = str(ch.get("channel_kind") or "ref2va").strip().lower()
                                if not cid_i:
                                    continue
                                if ckind_i == "character_swap":
                                    try:
                                        sjobs = store.list_swap_jobs(cid_i)
                                    except Exception:
                                        sjobs = []
                                    for j in sjobs:
                                        v_obj = str(j.get("video_object_path") or "").strip()
                                        if v_obj and v_obj not in seen_paths:
                                            seen_paths.add(v_obj)
                                            vname = str(j.get("video_name") or f"swap_{j.get('job_id', 'job')}.mp4")
                                            items_out.append(
                                                {
                                                    "file_id": str(j.get("video_file_id") or v_obj),
                                                    "object_path": v_obj,
                                                    "gcs_uri": j.get("video_gcs_uri"),
                                                    "name": vname,
                                                    "label": f"[{cid_i} · Swap] {vname}",
                                                    "source_kind": "swap_job",
                                                    "channel_id": cid_i,
                                                    "channel_title": ctitle_i,
                                                    "video_id": j.get("job_id"),
                                                    "video_kind": "swap",
                                                    "size_bytes": int(j.get("video_size_bytes") or 0),
                                                    "media_url": j.get("video_media_url"),
                                                    "web_view_link": j.get("video_web_view_link"),
                                                    "already_watermarked": bool(j.get("watermark_applied") or is_watermarked_filename(vname)),
                                                    "has_watermarked_sibling": bool(j.get("has_watermarked_video")),
                                                    "watermarked_name": j.get("watermarked_name"),
                                                    "watermarked_media_url": j.get("watermarked_media_url"),
                                                    "watermarked_web_view_link": j.get("watermarked_web_view_link"),
                                                }
                                            )
                                else:
                                    try:
                                        eps = store.list_episodes(cid_i)
                                    except Exception:
                                        eps = []
                                    for ep in eps:
                                        m_obj = str(ep.get("master_object_path") or "").strip()
                                        if m_obj and m_obj not in seen_paths:
                                            seen_paths.add(m_obj)
                                            mname = str(ep.get("master_name") or f"master_{ep.get('episode_id', 'ep')}.mp4")
                                            items_out.append(
                                                {
                                                    "file_id": str(ep.get("master_file_id") or m_obj),
                                                    "object_path": m_obj,
                                                    "gcs_uri": ep.get("master_gcs_uri"),
                                                    "name": mname,
                                                    "label": f"[{cid_i} · Episode] {mname}",
                                                    "source_kind": "episode",
                                                    "channel_id": cid_i,
                                                    "channel_title": ctitle_i,
                                                    "video_id": ep.get("episode_id"),
                                                    "video_kind": "scene",
                                                    "size_bytes": int(ep.get("master_size_bytes") or 0),
                                                    "media_url": ep.get("master_media_url"),
                                                    "web_view_link": ep.get("master_web_view_link"),
                                                    "already_watermarked": bool(ep.get("watermarked") or is_watermarked_filename(mname)),
                                                    "has_watermarked_sibling": bool(ep.get("has_watermarked_master")),
                                                    "watermarked_name": ep.get("watermarked_name"),
                                                    "watermarked_media_url": ep.get("watermarked_media_url"),
                                                    "watermarked_web_view_link": ep.get("watermarked_web_view_link"),
                                                }
                                            )

                            try:
                                lib_v = store.list_reference_files(category="videos", include_videos=True)
                                v_list = list((lib_v.get("categories") or {}).get("videos") or [])
                            except Exception:
                                v_list = []
                            for lv in v_list:
                                obj_l = str(lv.get("object_path") or "").strip()
                                if not obj_l or obj_l in seen_paths:
                                    continue
                                seen_paths.add(obj_l)
                                lname = str(lv.get("name") or "video.mp4")
                                items_out.append(
                                    {
                                        "file_id": str(lv.get("id") or obj_l),
                                        "object_path": obj_l,
                                        "gcs_uri": lv.get("gcs_uri"),
                                        "name": lname,
                                        "label": f"[GCS refs/videos/] {lname}",
                                        "source_kind": "library",
                                        "channel_id": None,
                                        "channel_title": None,
                                        "video_id": None,
                                        "video_kind": None,
                                        "size_bytes": int(lv.get("size_bytes") or 0),
                                        "duration_sec": lv.get("duration_sec"),
                                        "width": lv.get("width"),
                                        "height": lv.get("height"),
                                        "media_url": lv.get("media_url"),
                                        "web_view_link": lv.get("web_view_link"),
                                        "already_watermarked": bool(is_watermarked_filename(lname)),
                                        "has_watermarked_sibling": False,
                                        "watermarked_name": None,
                                        "watermarked_media_url": None,
                                        "watermarked_web_view_link": None,
                                    }
                                )

                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "authenticated": True,
                                    "gcs_ready": True,
                                    "videos": items_out,
                                    "jobs": owner.watermark_jobs.list_jobs(),
                                },
                            )
                            return

                        if method == "POST" and route == "/api/watermark/apply":
                            gcs_st = owner._get_gcs_status(probe_remote=False)
                            if not gcs_st.get("ready"):
                                raise FilmsError(
                                    str(gcs_st.get("error_code") or "GCS_NOT_CONFIGURED"),
                                    str(gcs_st.get("message") or "Configure GCS bucket & credentials before applying watermark post-processing."),
                                    status_code=400,
                                )
                            body = self._read_json_body()
                            job = owner.watermark_jobs.start_job(
                                object_path=str(body.get("object_path") or "").strip() or None,
                                file_id=str(body.get("file_id") or "").strip() or None,
                                filename=str(body.get("filename") or "").strip() or None,
                                conflict_policy=str(body.get("conflict_policy") or owner._get_default_conflict_policy()),
                                source_kind=str(body.get("source_kind") or "gcs").strip(),
                                channel_id=str(body.get("channel_id") or "").strip() or None,
                                channel_title=str(body.get("channel_title") or "").strip() or None,
                                video_id=str(body.get("video_id") or "").strip() or None,
                                video_kind=str(body.get("video_kind") or "").strip() or None,
                                force=bool(body.get("force", False)),
                            )
                            self._send_json(202, {"ok": True, "job": job})
                            return

                        if method == "GET" and route == "/api/watermark/jobs":
                            self._send_json(200, {"ok": True, "jobs": owner.watermark_jobs.list_jobs()})
                            return

                        wm_job_m = re.fullmatch(r"/api/watermark/jobs/([^/]+)", route)
                        if method == "GET" and wm_job_m:
                            jid = urllib.parse.unquote(wm_job_m.group(1))
                            job = owner.watermark_jobs.get_job(jid)
                            if not job:
                                self._send_json(404, {"ok": False, "code": "WATERMARK_JOB_NOT_FOUND", "message": f"Watermark job '{jid}' not found."})
                                return
                            self._send_json(200, {"ok": True, "job": job})
                            return

                        # ------------------------------------------------------------------
                        # 6. Automated Warm FIFO Batch Queue Endpoints (Spec 004 §5)
                        # ------------------------------------------------------------------
                        if method == "GET" and route in ("/api/batch/queue", "/api/batch/status"):
                            from platodoom.films_colab import get_batch_colab_autorun_status

                            gcs_ready = bool(owner._get_gcs_status(probe_remote=False).get("ready"))
                            batch_autorun = get_batch_colab_autorun_status()
                            if not gcs_ready:
                                empty_counts = {
                                    "pending_compile_count": 0,
                                    "queued_count": 0,
                                    "stale_reclaimable_count": 0,
                                    "active_leased_count": 0,
                                    "failed_count": 0,
                                    "completed_count": 0,
                                    "cancelled_count": 0,
                                    "eligible_gpu_count": 0,
                                    "required_profiles": [],
                                }
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "gcs_ready": False,
                                        "episodes": [],
                                        "swap": [],
                                        "counts": {
                                            "episodes": dict(empty_counts),
                                            "swap": dict(empty_counts),
                                        },
                                        "demand": {
                                            "ok": True,
                                            "elapsed_ms": 0.0,
                                            "episodes": dict(empty_counts),
                                            "swap": dict(empty_counts),
                                            "any_pending_compile": False,
                                            "any_gpu_demand": False,
                                        },
                                        "batch_autorun": batch_autorun,
                                    },
                                )
                                return

                            from platodoom.batch_queue import inspect_queues_demand, list_batch_queue_jobs

                            qkind_param = str(query_multi.get("queue_kind", [""])[0] or "").strip().lower() or None
                            inc_comp_raw = str(query_multi.get("include_completed", ["true"])[0] or "true").strip().lower()
                            inc_completed = inc_comp_raw not in ("0", "false", "no")
                            try:
                                limit_int = max(1, min(500, int(query_multi.get("limit", ["200"])[0] or 200)))
                            except (TypeError, ValueError):
                                limit_int = 200

                            gcs = owner._get_gcs_store()
                            demand = inspect_queues_demand(gcs)
                            listing = list_batch_queue_jobs(
                                gcs,
                                queue_kind=qkind_param,
                                include_completed=inc_completed,
                                limit=limit_int,
                            )
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "gcs_ready": True,
                                    "episodes": list(listing.get("episodes") or []),
                                    "swap": list(listing.get("swap") or []),
                                    "counts": listing.get("counts")
                                    or {
                                        "episodes": demand.get("episodes") or {},
                                        "swap": demand.get("swap") or {},
                                    },
                                    "demand": demand,
                                    "batch_autorun": batch_autorun,
                                },
                            )
                            return

                        if method == "POST" and route == "/api/batch/enqueue":
                            from platodoom.batch_queue import (
                                enqueue_studio_episode_job,
                                enqueue_studio_swap_job,
                                inspect_queues_demand,
                            )
                            from platodoom.channels import (
                                CHANNEL_KIND_CHARACTER_SWAP,
                                get_channel_kind,
                                validate_channel_id,
                            )

                            body = dict(self._read_json_body())
                            cid_req = validate_channel_id(str(body.get("channel_id") or "knightcore"))
                            ch_kind_req = get_channel_kind(cid_req, env=owner.env)
                            store = owner._get_channel_store()
                            if ch_kind_req == CHANNEL_KIND_CHARACTER_SWAP or str(body.get("queue_kind") or "").lower() == "swap":
                                manifest_obj = body.get("job") or body.get("manifest") or body.get("draft") or body
                                enq = enqueue_studio_swap_job(store, cid_req, manifest_obj, source="studio")
                            else:
                                manifest_obj = body.get("episode") or body.get("draft") or body.get("manifest") or body
                                if isinstance(manifest_obj, Mapping) and (body.get("render_profile") or body.get("profile_id")):
                                    from platodoom.channels import CHANNEL_KIND_REF2VA, resolve_render_profile
                                    from platodoom.films_colab import _align_manifest_for_target_profile

                                    raw_req_rp = body.get("render_profile") or body.get("profile_id")
                                    if isinstance(raw_req_rp, Mapping):
                                        req_prof = resolve_render_profile(
                                            profile_id=raw_req_rp.get("profile_id") or raw_req_rp.get("render_profile_id"),
                                            workflow_mode=raw_req_rp.get("workflow_mode"),
                                            use_realism_lora=raw_req_rp.get("use_realism_lora"),
                                            realism_lora_strength=raw_req_rp.get("realism_lora_strength"),
                                            steps=body.get("steps") if body.get("steps") is not None else raw_req_rp.get("steps"),
                                            channel_kind=CHANNEL_KIND_REF2VA,
                                            strict=True,
                                        )
                                    else:
                                        req_prof = resolve_render_profile(
                                            str(raw_req_rp),
                                            steps=body.get("steps"),
                                            channel_kind=CHANNEL_KIND_REF2VA,
                                            strict=True,
                                        )
                                    manifest_obj = _align_manifest_for_target_profile(manifest_obj, req_prof)
                                enq = enqueue_studio_episode_job(store, cid_req, manifest_obj, source="studio")
                            resp_payload = dict(enq)
                            resp_payload["demand"] = inspect_queues_demand(store._gcs())
                            self._send_json(200, resp_payload)
                            return

                        batch_job_act_m = re.fullmatch(r"/api/batch/jobs/([^/]+)/(cancel|retry)", route)
                        if method == "POST" and batch_job_act_m:
                            from platodoom.batch_queue import (
                                cancel_batch_job,
                                inspect_queues_demand,
                                retry_batch_job,
                            )

                            bj_id = urllib.parse.unquote(batch_job_act_m.group(1)).strip()
                            act_name = batch_job_act_m.group(2)
                            body = dict(self._read_json_body()) if int(self.headers.get("Content-Length") or 0) > 0 else {}
                            qkind_hint = (
                                str(body.get("queue_kind") or query_multi.get("queue_kind", [""])[0] or "").strip().lower()
                                or None
                            )
                            gcs = owner._get_gcs_store()
                            if act_name == "cancel":
                                res = cancel_batch_job(gcs, bj_id, queue_kind=qkind_hint)
                            else:
                                res = retry_batch_job(gcs, bj_id, queue_kind=qkind_hint)
                            out = dict(res)
                            out["demand"] = inspect_queues_demand(gcs)
                            self._send_json(200, out)
                            return

                        if method == "POST" and route == "/api/batch/launch":
                            from platodoom.films_colab import launch_conditional_batch_on_colab

                            body = dict(self._read_json_body()) if int(self.headers.get("Content-Length") or 0) > 0 else {}
                            launch_res = launch_conditional_batch_on_colab(
                                owner._get_channel_store(),
                                mode=str(body.get("mode") or "autorun"),
                                queue_filter=str(body.get("queue_kind") or body.get("queue_filter") or "all"),
                                headless=bool(body.get("headless", False)),
                                config=owner._config_override,
                                env=owner.env,
                                worker_fn=owner._batch_worker_fn,
                                drive_sync_fn=owner._drive_sync_fn,
                            )
                            self._send_json(200, launch_res)
                            return

                        if method == "POST" and route == "/api/batch/stop":
                            from platodoom.films_colab import stop_batch_colab_autorun

                            body = dict(self._read_json_body()) if int(self.headers.get("Content-Length") or 0) > 0 else {}
                            qkind_stop = str(body.get("queue_kind") or "").strip().lower() or None
                            stopped = stop_batch_colab_autorun(queue_kind=qkind_stop, wait_sec=1.0)
                            self._send_json(200, {"ok": True, "batch_autorun": stopped})
                            return

                        batch_nb_dl_m = re.fullmatch(r"/api/batch/notebooks/(episodes|swap)/([^/]+)/([^/]+)", route)
                        if method == "GET" and batch_nb_dl_m:
                            from platodoom.films_colab import resolve_staged_batch_notebook_path

                            qk_dl = batch_nb_dl_m.group(1)
                            wid_dl = urllib.parse.unquote(batch_nb_dl_m.group(2))
                            nb_dl = urllib.parse.unquote(batch_nb_dl_m.group(3))
                            if not nb_dl.endswith(".ipynb") or "/" in nb_dl or "\\" in nb_dl or ".." in nb_dl:
                                raise FilmsValidationError("INVALID_NOTEBOOK_NAME", "Invalid batch notebook filename.", status_code=400)
                            local_p = resolve_staged_batch_notebook_path(qk_dl, wid_dl, nb_dl, env=owner.env)
                            raw_nb_bytes: Optional[bytes] = None
                            if local_p.is_file():
                                raw_nb_bytes = local_p.read_bytes()
                            else:
                                try:
                                    fetched_batch_bytes = owner._get_gcs_store().get_bytes(f"queue/{qk_dl}/staged/{wid_dl}/{nb_dl}")
                                    if fetched_batch_bytes:
                                        raw_nb_bytes = fetched_batch_bytes
                                except Exception:
                                    pass
                            if not raw_nb_bytes:
                                raise FilmsError(
                                    "NOTEBOOK_NOT_FOUND",
                                    f"Staged batch notebook '{nb_dl}' not found locally or in GCS. Click 'Open Batch in Colab' first.",
                                    status_code=404,
                                )
                            safe_dl_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(nb_dl).name)
                            self._send_bytes(
                                200,
                                raw_nb_bytes,
                                content_type="application/x-ipynb+json",
                                extra_headers={
                                    "Cache-Control": "no-store",
                                    "Content-Disposition": f'attachment; filename="{safe_dl_name}"',
                                },
                            )
                            return

                        if method == "POST" and route == "/api/server/stop":
                            self._send_json(200, {"ok": True, "stopping": True})
                            threading.Thread(target=owner.stop, name="platodoom-films-stop", daemon=True).start()
                            return

                        self._send_json(404, {"ok": False, "code": "NOT_FOUND", "message": f"Unknown API endpoint: {route}"})
                        return

                    self._send_json(404, {"ok": False, "code": "NOT_FOUND", "message": f"Not found: {route}"})
                except FilmsError as exc:
                    self._send_json(exc.status_code, exc.to_payload())
                except Exception as exc:
                    if hasattr(exc, "to_payload") and hasattr(exc, "status_code"):
                        try:
                            err_body = dict(exc.to_payload())
                            err_body.setdefault("code", err_body.get("error_code") or err_body.get("error") or getattr(exc, "code", "ERROR"))
                            self._send_json(int(getattr(exc, "status_code", 500)), err_body)
                            return
                        except Exception:
                            pass
                    logger.exception("Unhandled /films request error on %s %s", method, route)
                    self._send_json(
                        500,
                        {"ok": False, "code": "INTERNAL_ERROR", "message": f"Unexpected server error: {exc}"},
                    )

            def do_GET(self) -> None:
                self._dispatch("GET")

            def do_HEAD(self) -> None:
                self._dispatch("HEAD")

            def do_POST(self) -> None:
                self._dispatch("POST")

            def do_PUT(self) -> None:
                self._dispatch("PUT")

            def do_PATCH(self) -> None:
                self._dispatch("PATCH")

            def do_DELETE(self) -> None:
                self._dispatch("DELETE")

        return FilmsRequestHandler


# ---------------------------------------------------------------------------
# Singleton Per-Process Server Lifecycle & CLI / REPL Entrypoints
# ---------------------------------------------------------------------------
_SERVER_LOCK = threading.RLock()
_ACTIVE_SERVER: Optional[FilmsLocalServer] = None
_ACTIVE_FILMS_LLM_LEASE: Optional[Dict[str, Any]] = None


def acquire_films_llm_lease(
    endpoint_url: str,
    *,
    model_alias: str = "qwen3.8-27b",
    gpu_tier: Optional[str] = None,
    role: str = "borrower",
    session_slug: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Acquires a live `consumer_type='films'` lease on `endpoint_url` so concurrent `platodoom --model X`
    sessions cannot silently evict `/films`'s warm LLM (e.g., `qwen3.8-27b`), while keeping `/films stop`
    isolated from terminating sibling CLI GPUs.
    """
    global _ACTIVE_FILMS_LLM_LEASE
    from platodoom.leases import acquire_lease

    clean_slug = str(session_slug or f"films-{os.getpid()}").strip()
    res = acquire_lease(
        endpoint_url,
        session_slug=clean_slug,
        role=role,
        consumer_type="films",
        consumer_pid=os.getpid(),
        model_alias=model_alias,
        gpu_tier=gpu_tier,
        env=env,
    )
    if res.get("ok"):
        with _SERVER_LOCK:
            _ACTIVE_FILMS_LLM_LEASE = {
                "endpoint_url": str(res.get("endpoint_url") or endpoint_url),
                "session_slug": clean_slug,
                "model_alias": model_alias,
                "role": role,
                "env": dict(env) if env is not None else None,
            }
    return res


def heartbeat_films_llm_lease(
    endpoint_url: Optional[str] = None,
    *,
    model_alias: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Refreshes the active `/films` warm-LLM lease heartbeat."""
    from platodoom.leases import heartbeat_lease

    with _SERVER_LOCK:
        lease_ctx = dict(_ACTIVE_FILMS_LLM_LEASE) if isinstance(_ACTIVE_FILMS_LLM_LEASE, dict) else None
    target_url = str(endpoint_url or (lease_ctx or {}).get("endpoint_url") or "").strip()
    if not target_url:
        return {"ok": True, "updated": False}
    slug = str((lease_ctx or {}).get("session_slug") or f"films-{os.getpid()}")
    eff_env = env if env is not None else (lease_ctx or {}).get("env")
    return heartbeat_lease(
        target_url,
        session_slug=slug,
        model_alias=model_alias or (lease_ctx or {}).get("model_alias"),
        consumer_pid=os.getpid(),
        env=eff_env,
    )


def release_films_llm_lease(
    endpoint_url: Optional[str] = None,
    *,
    session_slug: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Releases ONLY `/films`'s warm-LLM lease; never terminates any sibling CLI GPU daemon."""
    global _ACTIVE_FILMS_LLM_LEASE
    from platodoom.leases import release_lease

    with _SERVER_LOCK:
        lease_ctx = dict(_ACTIVE_FILMS_LLM_LEASE) if isinstance(_ACTIVE_FILMS_LLM_LEASE, dict) else None
        if endpoint_url is None or (lease_ctx and lease_ctx.get("endpoint_url") == endpoint_url):
            _ACTIVE_FILMS_LLM_LEASE = None

    target_url = str(endpoint_url or (lease_ctx or {}).get("endpoint_url") or "").strip()
    if not target_url:
        return {"ok": True, "released": False, "remaining_leases": []}
    slug = str(session_slug or (lease_ctx or {}).get("session_slug") or f"films-{os.getpid()}")
    eff_env = env if env is not None else (lease_ctx or {}).get("env")
    return release_lease(target_url, session_slug=slug, env=eff_env)


def ensure_films_server(
    *,
    port: int = 0,
    open_browser: bool = True,
    config: Optional[Dict[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    workspace: Optional[str] = None,
    channel_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Idempotently starts (or reuses) the per-process loopback `/films` GUI server
    on `127.0.0.1:<port>` and optionally launches the system browser directly onto
    the requested workspace/channel (e.g. `workspace="channels", channel_id="character-swap"`).
    """
    global _ACTIVE_SERVER
    with _SERVER_LOCK:
        if _ACTIVE_SERVER is not None and _ACTIVE_SERVER.is_running:
            if port == 0 or int(port) == int(_ACTIVE_SERVER.port):
                target_url = _ACTIVE_SERVER.build_launch_url(workspace=workspace, channel_id=channel_id)
                opened = open_browser_non_blocking(target_url, env=env) if open_browser else False
                return _ACTIVE_SERVER.get_status_payload(
                    reused=True,
                    browser_opened=opened,
                    workspace=workspace,
                    channel_id=channel_id,
                )
            # Explicit different port requested: cleanly replace running server
            _ACTIVE_SERVER.stop()
            _ACTIVE_SERVER = None

        srv = FilmsLocalServer(port=port, config=config, env=env)
        srv.start()
        _ACTIVE_SERVER = srv
        target_url = srv.build_launch_url(workspace=workspace, channel_id=channel_id)
        opened = open_browser_non_blocking(target_url, env=env) if open_browser else False
        return srv.get_status_payload(
            reused=False,
            browser_opened=opened,
            workspace=workspace,
            channel_id=channel_id,
        )


def get_films_status(
    *,
    config: Optional[Dict[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Returns live `/films` server status and GCS Single Source of Truth configuration."""
    with _SERVER_LOCK:
        if _ACTIVE_SERVER is not None and _ACTIVE_SERVER.is_running:
            return _ACTIVE_SERVER.get_status_payload(reused=True, browser_opened=False)

    gcs_status: Dict[str, Any]
    try:
        from platodoom.gcs_storage import FilmsGCSStore

        cfg_storage = (
            config.get("storage")
            if isinstance(config, Mapping) and isinstance(config.get("storage"), Mapping)
            else {}
        )
        gcs = FilmsGCSStore(
            bucket=cfg_storage.get("gcs_bucket"),
            project_id=cfg_storage.get("gcs_project_id"),
            credentials_path=cfg_storage.get("gcs_credentials_path"),
            env=env,
        )
        gcs_status = dict(gcs.get_status(probe_remote=False))
    except Exception as exc:
        gcs_status = {
            "configured": False,
            "ready": False,
            "bucket": None,
            "project_id": "986841091516",
            "auth_source": None,
            "cors_configured": False,
            "error_code": getattr(exc, "code", "GCS_NOT_CONFIGURED"),
            "message": str(exc),
        }
    gcs_bucket = gcs_status.get("bucket")
    gcs_project_id = str(gcs_status.get("project_id") or "986841091516")
    gcs_console_url = (
        f"https://console.cloud.google.com/storage/browser/{urllib.parse.quote(str(gcs_bucket), safe='')}?project={urllib.parse.quote(gcs_project_id, safe='')}"
        if gcs_bucket
        else None
    )
    gem_st = get_public_gemini_status(config=config, env=env)
    hf_st = get_public_hf_status(config=config, env=env)
    return {
        "ok": True,
        "running": False,
        "reused": False,
        "host": "127.0.0.1",
        "port": None,
        "base_url": None,
        "launch_url": None,
        "browser_opened": False,
        "headless": is_headless_environment(env),
        "ssh_forwarding_hint": None,
        "storage_backend": "gcs",
        "gcs_configured": bool(gcs_status.get("configured")),
        "gcs_ready": bool(gcs_status.get("ready")),
        "gcs_bucket": gcs_bucket,
        "gcs_project_id": gcs_project_id,
        "gcs_console_url": gcs_console_url,
        "cors_configured": bool(gcs_status.get("cors_configured", False)),
        "gcs_status": gcs_status,
        "gemini_configured": bool(gem_st.get("configured")),
        "hf_token_configured": bool(hf_st.get("configured")),
        "gemini": gem_st,
        "hf": hf_st,
        "modes": list_films_modes(env=env),
        "root_web_link": gcs_console_url,
        "default_conflict_policy": DEFAULT_CONFLICT_POLICY,
    }


def stop_films_server() -> Dict[str, Any]:
    """Gracefully shuts down and closes the active loopback `/films` server (`<= 1.0 s`) and releases any `/films` LLM lease without touching sibling GPUs."""
    global _ACTIVE_SERVER
    lease_released = False
    try:
        rel = release_films_llm_lease()
        lease_released = bool(rel.get("released", False))
    except Exception:
        lease_released = False
    with _SERVER_LOCK:
        srv = _ACTIVE_SERVER
        _ACTIVE_SERVER = None
    if srv is None:
        return {
            "ok": True,
            "stopped": False,
            "was_running": False,
            "lease_released": lease_released,
            "message": "/films server was not running.",
        }
    was_running = srv.is_running
    port = srv.port
    srv.stop()
    return {
        "ok": True,
        "stopped": True,
        "was_running": bool(was_running),
        "lease_released": lease_released,
        "port": int(port),
        "message": f"Stopped /films localhost studio server on 127.0.0.1:{int(port)}.",
    }


atexit.register(stop_films_server)


def format_films_status_text(status: Mapping[str, Any]) -> str:
    """Formats a crisp terminal summary of `/films` server & GCS Single Source of Truth state."""
    running = bool(status.get("running"))
    gcs_bucket = status.get("gcs_bucket")
    gcs_project = str(status.get("gcs_project_id") or "986841091516")
    gcs_ready = bool(status.get("gcs_ready"))
    gcs_line = (
        f"Connected -> gs://{gcs_bucket} (project {gcs_project})"
        if gcs_ready and gcs_bucket
        else (
            f"Configured gs://{gcs_bucket} (project {gcs_project}) — credentials/probe required"
            if gcs_bucket
            else f"Not configured (run `platodoom films init-gcs --bucket <name> --project {gcs_project}` or configure in GUI)"
        )
    )
    lines = ["PLATODOOM // FILMS Studio (GCS Single Source of Truth):"]
    if running:
        state_lbl = "Running (reused)" if status.get("reused") else "Running"
        lines.append(f"  Server      : {state_lbl} on 127.0.0.1:{status.get('port')}")
        lines.append(f"  Studio URL  : {status.get('launch_url')}")
        if status.get("target_channel_id"):
            lines.append(f"  Channel     : {status.get('target_channel_id')} (Character Swap V1.5 Studio)")
        if status.get("headless") or not status.get("browser_opened"):
            if status.get("ssh_forwarding_hint"):
                lines.append(f"  SSH Forward : {status.get('ssh_forwarding_hint')}")
    else:
        lines.append("  Server      : Stopped (run `/films` or `platodoom films` to launch)")
    lines.append(f"  GCS Backbone: {gcs_line}")
    gemini = status.get("gemini") if isinstance(status.get("gemini"), Mapping) else {}
    if gemini:
        gem_line = (
            f"Configured ({gemini.get('source') or 'config'}, {gemini.get('masked_preview') or '***'})"
            if gemini.get("configured")
            else "Not configured (set GEMINI_API_KEY or use 'Just upload this reference as-is')"
        )
        lines.append(f"  Gemini Ortho: {gem_line}")
    return "\n".join(lines)


def run_films_cli(
    argv: Optional[List[str]] = None,
    *,
    port: int = 0,
    no_open: bool = False,
    as_json: bool = False,
    config: Optional[Dict[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """
    Top-level CLI entrypoint:
      - `platodoom films [open|swap|status|stop|modes] [--channel <cid>] [--port <n>] [--no-open] [--json]`
      - `platodoom films init-gcs [--bucket <name>] [--project <id>] [--credentials <path>] [--no-cors] [--json]`
      - `platodoom films migrate-gcs [--bucket <name>] [--project <id>] [--dry-run] [--skip-web-backfill] [--receipt-out <path>] [--json]`
    """
    tokens = list(argv or [])
    action = "open"
    requested_channel: Optional[str] = None
    unexpected_swap_arg: Optional[str] = None
    eff_port = int(port or 0)
    eff_no_open = bool(no_open)
    eff_json = bool(as_json)
    gcs_bucket_arg: Optional[str] = None
    gcs_project_arg: Optional[str] = None
    gcs_creds_arg: Optional[str] = None
    configure_cors_flag: bool = True
    dry_run_flag: bool = False
    skip_web_backfill_flag: bool = False
    receipt_out_arg: Optional[str] = None

    idx = 0
    while idx < len(tokens):
        tok = str(tokens[idx]).strip()
        low = tok.lower()
        if low in ("open", "status", "stop", "init-gcs", "migrate-gcs"):
            action = low
        elif low in ("modes", "list"):
            action = "modes"
        elif low == "swap":
            action = "swap"
        elif low == "--channel" and idx + 1 < len(tokens):
            requested_channel = str(tokens[idx + 1]).strip()
            idx += 1
        elif low.startswith("--channel="):
            requested_channel = tok.split("=", 1)[1].strip()
        elif low == "--bucket" and idx + 1 < len(tokens):
            gcs_bucket_arg = str(tokens[idx + 1]).strip()
            idx += 1
        elif low.startswith("--bucket="):
            gcs_bucket_arg = tok.split("=", 1)[1].strip()
        elif low in ("--project", "--project-id") and idx + 1 < len(tokens):
            gcs_project_arg = str(tokens[idx + 1]).strip()
            idx += 1
        elif low.startswith("--project="):
            gcs_project_arg = tok.split("=", 1)[1].strip()
        elif low.startswith("--project-id="):
            gcs_project_arg = tok.split("=", 1)[1].strip()
        elif low == "--credentials" and idx + 1 < len(tokens):
            gcs_creds_arg = str(tokens[idx + 1]).strip()
            idx += 1
        elif low.startswith("--credentials="):
            gcs_creds_arg = tok.split("=", 1)[1].strip()
        elif low == "--receipt-out" and idx + 1 < len(tokens):
            receipt_out_arg = str(tokens[idx + 1]).strip()
            idx += 1
        elif low.startswith("--receipt-out="):
            receipt_out_arg = tok.split("=", 1)[1].strip()
        elif low == "--no-cors":
            configure_cors_flag = False
        elif low == "--dry-run":
            dry_run_flag = True
        elif low == "--skip-web-backfill":
            skip_web_backfill_flag = True
        elif low == "--no-open":
            eff_no_open = True
        elif low == "--open":
            eff_no_open = False
        elif low == "--json":
            eff_json = True
        elif low == "--port" and idx + 1 < len(tokens):
            eff_port = int(tokens[idx + 1])
            idx += 1
        elif low.startswith("--port="):
            eff_port = int(tok.split("=", 1)[1])
        elif action == "swap" and not tok.startswith("-"):
            unexpected_swap_arg = tok
        idx += 1

    if action == "init-gcs":
        try:
            from platodoom.gcs_storage import DEFAULT_GCP_PROJECT_ID, FilmsGCSStore

            cfg = _load_user_cfg(env=env)
            storage_block = dict(cfg.get("storage")) if isinstance(cfg.get("storage"), Mapping) else {}
            if gcs_bucket_arg:
                clean_b = gcs_bucket_arg[5:].split("/", 1)[0].strip() if gcs_bucket_arg.startswith("gs://") else gcs_bucket_arg
                storage_block["gcs_bucket"] = clean_b
            if gcs_project_arg:
                storage_block["gcs_project_id"] = gcs_project_arg
            elif not storage_block.get("gcs_project_id"):
                storage_block["gcs_project_id"] = DEFAULT_GCP_PROJECT_ID
            if gcs_creds_arg:
                storage_block["gcs_credentials_path"] = str(Path(gcs_creds_arg).expanduser().resolve())
            if gcs_bucket_arg or gcs_project_arg or gcs_creds_arg:
                cfg["storage"] = storage_block
                _save_user_cfg(cfg, env=env)

            logo_p: Optional[Path] = None
            try:
                from platodoom.watermark import resolve_logo_asset_path

                logo_p = resolve_logo_asset_path(env=env)
            except Exception:
                logo_p = None

            gcs = FilmsGCSStore(
                bucket=storage_block.get("gcs_bucket"),
                project_id=storage_block.get("gcs_project_id"),
                credentials_path=storage_block.get("gcs_credentials_path"),
                env=env,
            )
            init_res = gcs.initialize_bucket_backbone(
                logo_local_path=logo_p,
                configure_cors=configure_cors_flag,
            )
            out_res = {"ok": True, **init_res}
            if eff_json:
                print(json.dumps(out_res, indent=2))
            else:
                print(f"[platodoom films init-gcs] Ready: gs://{gcs.bucket} (project {gcs.project_id})")
                print(f"  CORS configured : {bool(init_res.get('cors_configured', configure_cors_flag))}")
                print(f"  Logo synced     : {init_res.get('logo_status') or init_res.get('logo_synced', True)}")
                print(f"  Catalog ready   : {init_res.get('catalog_status') or init_res.get('catalog_initialized', True)}")
            return 0
        except Exception as exc:
            err_payload = exc.to_payload() if hasattr(exc, "to_payload") else {"ok": False, "code": "GCS_INIT_FAILED", "message": str(exc)}
            if eff_json:
                print(json.dumps(err_payload, indent=2))
            else:
                print(f"[platodoom films init-gcs error] {err_payload.get('message', exc)}", file=sys.stderr)
            return 1

    if action == "migrate-gcs":
        try:
            from scripts.migrate_drive_to_gcs import run_drive_to_gcs_migration

            receipt = run_drive_to_gcs_migration(
                bucket=gcs_bucket_arg,
                project_id=gcs_project_arg,
                dry_run=dry_run_flag,
                skip_web_backfill=skip_web_backfill_flag,
                receipt_path=Path(receipt_out_arg).expanduser().resolve() if receipt_out_arg else None,
                env=env,
            )
            if eff_json:
                print(json.dumps(receipt, indent=2))
            else:
                mode_lbl = "DRY-RUN" if dry_run_flag else "COMPLETE"
                print(f"[platodoom films migrate-gcs] {mode_lbl} -> gs://{receipt.get('bucket')} (project {receipt.get('project_id')})")
                print(f"  Migrated objects     : {receipt.get('migrated_objects', 0)}")
                print(f"  Skipped identical    : {receipt.get('skipped_identical_objects', 0)}")
                print(f"  Rewritten manifests  : {receipt.get('rewritten_manifests', 0)}")
                print(f"  Backfilled web pkgs  : {receipt.get('backfilled_web_packages', 0)}")
                print(f"  Unresolvable refs    : {len(receipt.get('unresolvable_references') or [])}")
                print(f"  Errors               : {len(receipt.get('errors') or [])}")
                if receipt.get("receipt_path"):
                    print(f"  Receipt              : {receipt['receipt_path']}")
            return 0 if bool(receipt.get("ok")) else 1
        except Exception as exc:
            err_payload = exc.to_payload() if hasattr(exc, "to_payload") else {"ok": False, "code": "MIGRATION_FAILED", "message": str(exc)}
            if eff_json:
                print(json.dumps(err_payload, indent=2))
            else:
                print(f"[platodoom films migrate-gcs error] {err_payload.get('message', exc)}", file=sys.stderr)
            return 1

    if action == "modes":
        modes = list_films_modes(env=env)
        if eff_json:
            print(json.dumps({"ok": True, "modes": modes}, indent=2))
        else:
            print(format_films_modes_text(modes))
        return 0

    if action == "status":
        st = get_films_status(config=config, env=env)
        if eff_json:
            print(json.dumps(st, indent=2))
        else:
            print(format_films_status_text(st))
        return 0

    if action == "stop":
        res = stop_films_server()
        if eff_json:
            print(json.dumps(res, indent=2))
        else:
            print(res["message"])
        return 0

    target_workspace: Optional[str] = None
    target_channel: Optional[str] = None
    if action == "swap":
        if unexpected_swap_arg:
            err = FilmsValidationError(
                "RETIRED_SWAP_MODE",
                (
                    f"Legacy `/films swap {unexpected_swap_arg}` submodes have been retired. "
                    "Run `platodoom films swap` (or `/films swap`) to launch the Character Swap channel directly in the Studio UI."
                ),
                status_code=400,
                details={"retired_arg": unexpected_swap_arg},
            )
            if eff_json:
                print(json.dumps(err.to_payload(), indent=2))
            else:
                print(f"[platodoom films error] {err.message}", file=sys.stderr)
            return 1
        try:
            target_channel = resolve_active_swap_channel_id(
                requested_channel=requested_channel,
                config=config,
                env=env,
            )
        except FilmsError as exc:
            if eff_json:
                print(json.dumps(exc.to_payload(), indent=2))
            else:
                print(f"[platodoom films error] {exc.message}", file=sys.stderr)
            return 1
        target_workspace = "channels"

    try:
        st = ensure_films_server(
            port=eff_port,
            open_browser=not eff_no_open,
            config=config,
            env=env,
            workspace=target_workspace,
            channel_id=target_channel,
        )
    except FilmsError as exc:
        if eff_json:
            print(json.dumps(exc.to_payload(), indent=2))
        else:
            print(f"[platodoom films error] {exc.message}", file=sys.stderr)
        return 1

    if eff_json:
        print(json.dumps(st, indent=2))
    else:
        print(format_films_status_text(st))

    # Return immediately in scripted/JSON/detached invocation so `platodoom films --no-open --json`
    # finishes cleanly within <= 500ms without hanging.
    eff_env = env if env is not None else os.environ
    detach_flag = str(eff_env.get("PLATODOOM_FILMS_DETACH") or "").strip().lower() in ("1", "true", "yes")
    if eff_json or detach_flag or (eff_no_open and not sys.stdin.isatty()):
        return 0

    print("\nServing PLATODOOM // FILMS on loopback. Press Ctrl+C (or click Stop Server in GUI) to exit.")
    stop_evt = threading.Event()

    def _sig_handler(_signum: int, _frame: Any) -> None:
        stop_evt.set()

    prev_sigint = None
    prev_sigterm = None
    if threading.current_thread() is threading.main_thread():
        try:
            prev_sigint = signal.signal(signal.SIGINT, _sig_handler)
            prev_sigterm = signal.signal(signal.SIGTERM, _sig_handler)
        except Exception:
            pass

    try:
        while not stop_evt.is_set():
            with _SERVER_LOCK:
                srv = _ACTIVE_SERVER
            if srv is None or not srv.is_running or srv.stop_requested.is_set():
                break
            stop_evt.wait(timeout=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        if threading.current_thread() is threading.main_thread():
            try:
                if prev_sigint is not None:
                    signal.signal(signal.SIGINT, prev_sigint)
                if prev_sigterm is not None:
                    signal.signal(signal.SIGTERM, prev_sigterm)
            except Exception:
                pass
        stop_films_server()

    return 0
