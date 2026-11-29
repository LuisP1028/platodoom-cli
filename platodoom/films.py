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
VALID_REF_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets")
VALID_VIDEO_CATEGORIES: Tuple[str, ...] = ("videos",)
VALID_STUDIO_CATEGORIES: Tuple[str, ...] = ("people", "scenes", "assets", "videos")
DEFAULT_REFS_ROOT_NAME: str = "PLATODOOM_FILMS_REFS"
DRIVE_FILE_SCOPE: str = "https://www.googleapis.com/auth/drive.file"
GOOGLE_AUTH_URI: str = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URI: str = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URI: str = "https://oauth2.googleapis.com/revoke"
DRIVE_API_BASE: str = "https://www.googleapis.com/drive/v3"
DRIVE_UPLOAD_API_BASE: str = "https://www.googleapis.com/upload/drive/v3"

MAX_UPLOAD_FILE_BYTES: int = 25 * 1024 * 1024  # 25 MiB
MAX_VIDEO_UPLOAD_FILE_BYTES: int = 250 * 1024 * 1024  # 250 MiB
MULTIPART_THRESHOLD_BYTES: int = 5 * 1024 * 1024  # 5 MiB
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

DEFAULT_GEMINI_MODEL_ID: str = "gemini-3.1-flash-image-preview"
VALID_ORTHO_POSES: Tuple[str, ...] = ("neutral", "apose", "tpose")
DEFAULT_ORTHO_POSE: str = "neutral"

CHARACTER_SWAP_V15_FILENAME: str = "h3_character_swap_v1.5.safetensors"
CHARACTER_SWAP_V15_SHA256: str = "8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f"
CHARACTER_SWAP_V15_SIZE_BYTES: int = 155_110_792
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
_CONFLICT_POLICIES: Tuple[str, ...] = ("unique_suffix", "replace", "ask")

VALID_SWAP_MODES: Tuple[str, ...] = ("fast", "final", "sam-fast", "sam-final")
CANONICAL_MODE_ORDER: Tuple[str, ...] = ("default", "fast", "final", "sam-fast", "sam-final")

FILMS_MODES_REGISTRY: Dict[str, Dict[str, Any]] = {
    "default": {
        "mode": "default",
        "command": "/films",
        "cli_command": "platodoom films",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "workflow_engine": "Pure Native Ref2VA + Localhost Uploader GUI",
        "sampling_profile": {
            "label": "30-step Realism Production (res_multistep, beta, CFG 4.0, 30 steps)",
            "sampler": "res_multistep",
            "scheduler": "beta",
            "cfg": 4.0,
            "steps": 30,
        },
        "active_adapter_stack": [
            {"name": "h3_realism_v1.0.safetensors", "strength": 0.75, "optional": False}
        ],
        "required_inputs": ["<Picture 1..N> (Drive people/scenes/assets)"],
        "sam_verification_required": False,
        "primary_use_case": "Production Ref2VA episode rendering with Realism LoRA + local Drive reference uploader",
    },
    "fast": {
        "mode": "fast",
        "command": "/films swap fast",
        "cli_command": "platodoom films swap fast",
        "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "workflow_engine": "Pure Native ComfyUI (zero custom nodes)",
        "sampling_profile": {
            "label": "8-step Turbo (er_sde, normal, CFG 1.0, 8 steps)",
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
                "repo_id": "Comfy-Org/MiniMax-H3",
                "strength": 1.0,
            },
        ],
        "required_inputs": ["<Video 1> (Drive videos/)", "<Picture 1> (Drive people/ frontal ortho)"],
        "sam_verification_required": False,
        "primary_use_case": "Rapid 5-10s single-shot character swap iteration",
    },
    "final": {
        "mode": "final",
        "command": "/films swap final",
        "cli_command": "platodoom films swap final",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "workflow_engine": "Pure Native ComfyUI (zero custom nodes)",
        "sampling_profile": {
            "label": "20-step Un-Distilled (res_multistep, beta, CFG 1.0, 20 steps)",
            "sampler": "res_multistep",
            "scheduler": "beta",
            "cfg": 1.0,
            "steps": 20,
        },
        "active_adapter_stack": [
            {
                "name": CHARACTER_SWAP_V15_FILENAME,
                "repo_id": "akatz-ai/MiniMax-H3-Character-Swap-LoRA",
                "strength": 1.0,
                "sha256": CHARACTER_SWAP_V15_SHA256,
                "size_bytes": CHARACTER_SWAP_V15_SIZE_BYTES,
            },
        ],
        "required_inputs": ["<Video 1> (Drive videos/)", "<Picture 1> (Drive people/ frontal ortho)"],
        "sam_verification_required": False,
        "primary_use_case": "Hero-quality single-shot character swap (zero Turbo adapters)",
    },
    "sam-fast": {
        "mode": "sam-fast",
        "command": "/films swap sam-fast",
        "cli_command": "platodoom films swap sam-fast",
        "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "workflow_engine": "H3 Relay 2.0 + SAM Masking",
        "sampling_profile": {
            "label": "8-step Turbo (er_sde, normal, CFG 1.0, 8 steps)",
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
                "repo_id": "Comfy-Org/MiniMax-H3",
                "strength": 1.0,
            },
        ],
        "required_inputs": [
            "<Video 1> (Drive videos/)",
            "<Picture 1> (Drive people/ frontal ortho)",
            "SAM Target Description/Points (Verified)",
        ],
        "sam_verification_required": True,
        "primary_use_case": "Fast iteration on crowded scenes or clips longer than 15s",
    },
    "sam-final": {
        "mode": "sam-final",
        "command": "/films swap sam-final",
        "cli_command": "platodoom films swap sam-final",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "workflow_engine": "H3 Relay 2.0 + SAM Masking",
        "sampling_profile": {
            "label": "20-step Un-Distilled (res_multistep, beta, CFG 1.0, 20 steps)",
            "sampler": "res_multistep",
            "scheduler": "beta",
            "cfg": 1.0,
            "steps": 20,
        },
        "active_adapter_stack": [
            {
                "name": CHARACTER_SWAP_V15_FILENAME,
                "repo_id": "akatz-ai/MiniMax-H3-Character-Swap-LoRA",
                "strength": 1.0,
                "sha256": CHARACTER_SWAP_V15_SHA256,
                "size_bytes": CHARACTER_SWAP_V15_SIZE_BYTES,
            },
        ],
        "required_inputs": [
            "<Video 1> (Drive videos/)",
            "<Picture 1> (Drive people/ frontal ortho)",
            "SAM Target Description/Points (Verified)",
        ],
        "sam_verification_required": True,
        "primary_use_case": "Hero-quality swaps on crowded scenes or clips longer than 15s (zero Turbo adapters)",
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


def resolve_films_swap_mode(
    mode_name: str,
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Deterministically resolves `/films swap <mode>` in < 200 ms (zero blocking network I/O).
    Fails fast with `FilmsValidationError("INVALID_FILMS_MODE")` on empty or unknown mode names.
    """
    t0 = time.perf_counter()
    norm = str(mode_name or "").strip().lower()
    if not norm or norm not in VALID_SWAP_MODES:
        valid_str = ", ".join(VALID_SWAP_MODES)
        raise FilmsValidationError(
            "INVALID_FILMS_MODE",
            f"Unknown /films swap mode {mode_name!r}. Valid swap modes: {valid_str}.",
            status_code=400,
            details={"requested_mode": norm, "valid_modes": list(VALID_SWAP_MODES)},
        )

    root = _resolve_runtime_root(runtime_root=runtime_root, env=env)
    entry = _deep_clone_json_obj(FILMS_MODES_REGISTRY[norm])
    nb_path = (root / str(entry["backing_notebook"])).resolve()
    drive_refs_link = _read_cached_drive_refs_link(env=env)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    entry["ok"] = True
    entry["notebook_path"] = str(nb_path)
    entry["notebook_exists"] = nb_path.is_file()
    entry["drive_refs_link"] = drive_refs_link
    entry["open_target"] = drive_refs_link or nb_path.as_uri()
    entry["resolution_ms"] = elapsed_ms
    return entry


def resolve_films_mode(
    mode_name: str,
    *,
    runtime_root: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resolves any canonical `/films` mode (`default`, `fast`, `final`, `sam-fast`, `sam-final`)."""
    norm = str(mode_name or "").strip().lower()
    if norm == "default":
        t0 = time.perf_counter()
        root = _resolve_runtime_root(runtime_root=runtime_root, env=env)
        entry = _deep_clone_json_obj(FILMS_MODES_REGISTRY["default"])
        nb_path = (root / str(entry["backing_notebook"])).resolve()
        entry["ok"] = True
        entry["notebook_path"] = str(nb_path)
        entry["notebook_exists"] = nb_path.is_file()
        entry["drive_refs_link"] = _read_cached_drive_refs_link(env=env)
        entry["open_target"] = entry["drive_refs_link"] or nb_path.as_uri()
        entry["resolution_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        return entry
    return resolve_films_swap_mode(norm, runtime_root=runtime_root, env=env)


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
    """Formats a crisp terminal index table of all 5 canonical `/films` studio modes."""
    rows = list(modes) if modes is not None else list_films_modes()
    lines = [
        "PLATODOOM // FILMS Studio Modes:",
        "-" * 104,
        f"{'Mode Command':<22} | {'Backing Notebook':<42} | {'Steps':<7} | {'SAM Gate':<8} | Workflow Engine",
        "-" * 104,
    ]
    for m in rows:
        cmd = str(m.get("command") or "")
        nb = str(m.get("notebook_name") or m.get("backing_notebook") or "")
        sp = m.get("sampling_profile") if isinstance(m.get("sampling_profile"), Mapping) else {}
        steps = str(sp.get("steps") or "-")
        sam = "REQUIRED" if m.get("sam_verification_required") else "no"
        eng = str(m.get("workflow_engine") or "")
        adapters = _format_adapter_stack_brief(m.get("active_adapter_stack") or [])
        lines.append(f"{cmd:<22} | {nb:<42} | {steps:<7} | {sam:<8} | {eng}")
        lines.append(f"    Sampling : {sp.get('label', '')}")
        lines.append(f"    Adapters : {adapters}")
    lines.append("-" * 104)
    lines.append("Run `/films swap <fast|final|sam-fast|sam-final>` or `platodoom films swap <mode>` to dispatch.")
    return "\n".join(lines)


def format_films_swap_dispatch_text(resolved: Mapping[str, Any]) -> str:
    """Formats the resolved `/films swap <mode>` dispatch summary."""
    sp = resolved.get("sampling_profile") if isinstance(resolved.get("sampling_profile"), Mapping) else {}
    adapters = _format_adapter_stack_brief(resolved.get("active_adapter_stack") or [])
    req_inputs = ", ".join(str(x) for x in (resolved.get("required_inputs") or []))
    sam_str = "MANDATORY (inspect 4-6 frame overlay & confirm before diffusion)" if resolved.get("sam_verification_required") else "Not required (single-shot native)"
    lines = [
        f"PLATODOOM // FILMS Character Swap Dispatch ({resolved.get('command')}):",
        f"  Mode             : {resolved.get('mode')}",
        f"  Backing Notebook : {resolved.get('backing_notebook')} ({'found' if resolved.get('notebook_exists') else 'missing'})",
        f"  Local Path       : {resolved.get('notebook_path')}",
        f"  Workflow Engine  : {resolved.get('workflow_engine')}",
        f"  Sampling Profile : {sp.get('label')}",
        f"  Adapter Stack    : {adapters}",
        f"  SAM Gate         : {sam_str}",
        f"  Required Inputs  : {req_inputs}",
    ]
    if resolved.get("drive_refs_link"):
        lines.append(f"  Drive Refs Link  : {resolved.get('drive_refs_link')}")
    if resolved.get("browser_opened"):
        lines.append("  Browser Launch   : Opened in default browser for concurrent Colab GPU session")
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

    def start_oauth_flow(self, redirect_uri: str, *, select_account: bool = False) -> Dict[str, Any]:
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
            new_email = user_info.get("email", "").strip().lower()
            if not refresh_token and existing.get("refresh_token"):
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
            _atomic_write_json_0600(resolve_films_token_path(self._eff_env()), record)
            self._force_select_account = False

        return {
            "ok": True,
            "cancelled": False,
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
        include_asset_subfolders: bool = False,
    ) -> Dict[str, Any]:
        """
        Synchronized, idempotent provisioning of `<RefsRoot>/{people,scenes,assets}`
        (plus `<RefsRoot>/videos` when `include_videos=True` and `<RefsRoot>/assets/{props,weapons,vehicles}`
        when `include_asset_subfolders=True`) per signed-in Google account. Never creates duplicate
        folders under concurrency and preserves Spec 877's 4-folder invariant (`root + people + scenes + assets`)
        whenever `include_videos=False` and `include_asset_subfolders=False`.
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
            cats_to_provision: Tuple[str, ...] = (
                VALID_STUDIO_CATEGORIES if include_videos else VALID_REF_CATEGORIES
            )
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

            # Preserve already-provisioned `videos` folder in cache without creating a 5th folder implicitly
            if not include_videos and isinstance(cached_cats.get("videos"), dict):
                vid_cached_id = str(cached_cats["videos"].get("id") or "")
                vid_info = self._verify_folder_id(vid_cached_id, "videos", expected_parent_id=root_id)
                if vid_info is not None:
                    cats_out["videos"] = {
                        "id": vid_info["id"],
                        "name": "videos",
                        "web_view_link": vid_info["web_view_link"],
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
        is_video = category == "videos" or str(raw.get("mimeType") or "").startswith("video/")
        img_meta = raw.get("imageMediaMetadata") if isinstance(raw.get("imageMediaMetadata"), dict) else {}
        width = int(img_meta.get("width") or 0) or None
        height = int(img_meta.get("height") or 0) or None
        short_edge = min(width, height) if (width and height) else None
        advisories: List[str] = []
        if not is_video and short_edge is not None and short_edge < 768:
            advisories.append(f"Short edge {short_edge}px < 768px")
        item: Dict[str, Any] = {
            "id": fid,
            "name": fname,
            "category": category,
            "media_kind": "video" if is_video else "image",
            "size_bytes": int(raw.get("size") or 0),
            "mime_type": str(raw.get("mimeType") or ("video/mp4" if is_video else "image/png")),
            "modified_time": mtime,
            "width": width,
            "height": height,
            "short_edge_warning": bool((not is_video) and short_edge is not None and short_edge < 768),
            "advisories": advisories,
            "thumbnail_url": (
                None
                if is_video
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
        elif category in ("scenes", "videos"):
            item["drive_rel_path"] = f"{root}/{category}/{fname}"
        return item

    def list_category_references(
        self,
        category: Optional[str] = None,
        *,
        refs_root_name: Optional[str] = None,
        include_videos: bool = False,
        include_asset_subfolders: bool = False,
    ) -> Dict[str, Any]:
        """
        Lists Drive references grouped into `people`, `scenes`, `assets` (and `videos` when requested or present).
        Discovers existing `assets/{props,weapons,vehicles}` subfolders without creating new folders unless
        `include_asset_subfolders=True`, preserving Spec 877's 4-folder baseline invariant.
        """
        req_cat = str(category or "").strip().lower()
        if req_cat and req_cat != "all" and req_cat not in VALID_STUDIO_CATEGORIES:
            raise FilmsValidationError(
                "INVALID_CATEGORY",
                f"Invalid category '{category}'. Use people, scenes, assets, or videos.",
            )

        need_videos = bool(include_videos or req_cat == "videos")
        folders = self.ensure_reference_folders(
            refs_root_name,
            include_videos=need_videos,
            include_asset_subfolders=bool(include_asset_subfolders),
        )
        has_videos_folder = "videos" in (folders.get("categories") or {})
        active_cats: Tuple[str, ...] = (
            VALID_STUDIO_CATEGORIES if (need_videos or has_videos_folder) else VALID_REF_CATEGORIES
        )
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

        parent_clauses = " or ".join(f"'{_escape_drive_query_literal(pid)}' in parents" for pid in parent_to_cat)
        query = (
            f"({parent_clauses}) and trashed = false and "
            "mimeType != 'application/vnd.google-apps.folder'"
        )

        grouped: Dict[str, List[Dict[str, Any]]] = {c: [] for c in active_cats}
        asset_subfolders_grouped: Dict[str, List[Dict[str, Any]]] = {
            "props": [],
            "weapons": [],
            "vehicles": [],
        }
        refs_root = str(folders.get("refs_root_name") or DEFAULT_REFS_ROOT_NAME)
        page_token: Optional[str] = None
        for _ in range(10):
            params: Dict[str, Any] = {
                "q": query,
                "pageSize": 200,
                "orderBy": "modifiedTime desc",
                "fields": "nextPageToken,files(id,name,size,mimeType,modifiedTime,parents,webViewLink,imageMediaMetadata(width,height))",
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

    def upload_reference_video(
        self,
        *,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        refs_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Validates source performance video magic bytes (`.mp4`/`.mov`) locally, provisions
        `<RefsRoot>/videos/` on demand, resolves duplicates, and uploads to Google Drive
        with bounded concurrency (`<= 3`). Never enters the orthographic pipeline.
        """
        inspection = inspect_video_payload(data, filename)
        clean_name = inspection["filename"]
        mime_type = inspection["mime_type"]
        raw_bytes = bytes(data)

        with self._upload_semaphore:
            folders = self.ensure_reference_folders(refs_root_name, include_videos=True)
            cat_folder_id = folders["categories"]["videos"]["id"]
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
                    timeout=300.0,
                    expect_json=True,
                )

            item = self._format_drive_file_item(uploaded, "videos", refs_root_name=folders["refs_root_name"])
            item["size_bytes"] = item["size_bytes"] or inspection["size_bytes"]
            item["transport"] = transport
            item["conflict_resolution_mode"] = collision["mode"]
            item["collision_detected"] = collision["collision_detected"]
            item["format"] = inspection["format"]
            return {"ok": True, "file": item, **item}

    def get_file_thumbnail(self, file_id: str, modified_time: str = "") -> Tuple[bytes, str]:
        """Returns localhost-proxied thumbnail bytes from the 64 MiB LRU cache or Drive API."""
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        account_key = self.auth_manager.get_signed_in_email() or "default"
        cache_key = (account_key, fid, str(modified_time or ""))
        cached = self.thumbnail_cache.get(cache_key)
        if cached is not None:
            return cached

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
        <div class="brand-sub">Reference Library (people ortho, scenes, assets/{{props,weapons,vehicles}}) &amp; Multi-Channel Episode Engine</div>
      </div>
    </div>

    <div class="topbar-controls">
      <div class="root-pill">
        <label for="refsRootInput">Drive Folder</label>
        <input id="refsRootInput" type="text" value="{DEFAULT_REFS_ROOT_NAME}" aria-label="Google Drive Reference Library Folder Name">
        <button id="saveRootBtn" class="btn-sm" type="button">Save</button>
        <a id="openDriveLink" href="#" target="_blank" rel="noopener noreferrer" style="display:none;">Open in Drive &#8599;</a>
      </div>

      <button id="geminiKeyDrawerBtn" class="btn-ghost" type="button" title="Configure Gemini API Key for local people orthographic synthesis">
        <span class="dot" id="geminiDot"></span>
        <span id="geminiBtnLabel">Gemini Key</span>
      </button>

      <div class="auth-box" id="authBox">
        <span class="status-pill" id="authStatusPill">
          <span class="dot" id="authDot"></span>
          <span id="authStatusText">Checking auth...</span>
        </span>
        <button id="signInBtn" class="btn-primary" type="button" style="display:none;">Sign in with Google</button>
        <button id="setupClientBtn" class="btn-ghost" type="button">OAuth Client</button>
        <button id="switchAccountBtn" class="btn-ghost" type="button" style="display:none;">Switch Account</button>
        <button id="signOutBtn" class="btn-ghost" type="button" style="display:none;">Sign Out</button>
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
      </div>
      <div id="stickyBadgeTop" class="sticky-profile-badge profile-hero" title="Persisted across restarts in ~/.platodoom/config.json">
        <div>
          <div class="sticky-label">Sticky Render Profile</div>
          <div id="stickyBadgeName" class="sticky-value">30-Step Realism LoRA</div>
        </div>
        <span id="stickyBadgeLora" class="sticky-lora on">Realism LoRA @ 0.75</span>
      </div>
    </nav>

    <div id="referenceLibraryView">

    <section id="geminiKeyDrawer" class="drawer" aria-label="Gemini API Key Configuration">
      <h2>Local Orthographic Person Synthesis — Gemini API Key</h2>
      <p>
        Used strictly locally on <code>127.0.0.1</code> for <strong>people</strong> uploads when
        <em>&ldquo;Just upload this reference as-is&rdquo;</em> is OFF (<code>gemini-3.1-flash-image-preview</code>, single <code>1024&times;1024</code> full-color frontal RGB PNG).
        Saved to <code>~/.platodoom/config.json</code> with <code>0600</code> permissions — Colab notebooks never require a Gemini key.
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

    <section id="orthoPreviewPanel" class="ortho-preview-card" aria-label="Orthographic Frontal Portrait Preview">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
        <div>
          <strong style="font-size:14px;">Frontal Orthographic Preview (1024&times;1024 #FFFFFF RGB)</strong>
          <div id="orthoPreviewSub" style="font-size:12px;color:var(--text-dim);margin-top:2px;">Inspect before uploading — only the approved orthographic PNG is uploaded to Drive people/.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button id="orthoApproveBtn" class="btn-primary" type="button">Approve &amp; Upload to Drive</button>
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
          <div style="font-size:11px;color:var(--text-muted);margin-bottom:5px;text-transform:uppercase;">Generated Frontal Ortho (Will Upload to Drive people/)</div>
          <div class="ortho-img-box" style="max-width:360px;">
            <img id="orthoResultImg" alt="Generated 1024x1024 frontal orthographic portrait">
          </div>
          <div id="orthoDiagGrid" class="ortho-diag-grid"></div>
        </div>
      </div>
    </section>

    <section id="oauthSetupDrawer" class="drawer" aria-label="Connect Google OAuth Client">
      <h2>Connect Google OAuth Client (Desktop App)</h2>
      <p>
        Import a Google Cloud <strong>Desktop (<code>installed</code>)</strong> OAuth <code>credentials.json</code> file or enter your Client ID &amp; Client Secret below.
        Credentials are saved strictly to <code>~/.platodoom/config.json</code> with <code>0600</code> permissions and request only the non-sensitive <code>drive.file</code> scope.
      </p>
      <div class="drawer-grid">
        <div>
          <div class="field">
            <label for="credsFileInput">Upload credentials.json</label>
            <input id="credsFileInput" type="file" accept=".json,application/json">
          </div>
          <div class="field">
            <label for="credsJsonText">Or paste credentials.json contents</label>
            <textarea id="credsJsonText" placeholder='{{"installed":{{"client_id":"...","client_secret":"..."}}}}'></textarea>
          </div>
          <button id="importJsonBtn" class="btn-primary" type="button">Save credentials.json</button>
        </div>
        <div>
          <div class="field">
            <label for="manualClientId">Client ID</label>
            <input id="manualClientId" type="text" placeholder="1234567890-xxxx.apps.googleusercontent.com">
          </div>
          <div class="field">
            <label for="manualClientSecret">Client Secret (optional for PKCE Desktop)</label>
            <input id="manualClientSecret" type="password" placeholder="GOCSPX-...">
          </div>
          <div style="display:flex;gap:8px;margin-top:8px;">
            <button id="saveManualClientBtn" class="btn-primary" type="button">Save Client ID</button>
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
            <button type="button" class="seg-btn" data-cat="videos">Videos</button>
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
                Orthographic pass active: synthesizes 1 full-color <code>1024&times;1024</code> <code>#FFFFFF</code> RGB frontal portrait locally for inline approval before uploading to Drive <code>people/</code>. Raw photo is never uploaded.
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
              Target Drive Path: <strong id="assetSubfolderTargetPath" style="color:#fde68a;">{DEFAULT_REFS_ROOT_NAME}/assets/props/</strong>
            </div>
            <div class="ortho-guard-notice">
              <span><strong>Direct Object Upload (Ortho Bypass):</strong> Human orthographic portrait synthesis is restricted strictly to <code>people/</code>. Non-people uploads skip ortho directly (API enforces HTTP 400 <code>ORTHO_FORBIDDEN_CATEGORY</code>).</span>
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
            <div class="dropzone-sub">Drag files into <strong id="dropzoneTargetLabel">people</strong>. Scenes, assets (<code>props/weapons/vehicles</code>), and source videos always upload directly without orthographic processing.</div>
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
      <section class="panel" aria-label="Google Drive Reference Library">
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
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="videos">
              Videos <span class="tab-count" id="count-videos">0</span>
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
            <button id="kcToggleBibleBtn" type="button" class="btn-blue btn-sm">Edit Aesthetic &amp; Vibe</button>
            <button id="kcSyncBtn" type="button" class="btn-sm">Sync Drive Pack</button>
          </div>
        </div>

        <div class="channel-hero-top">
          <div class="channel-id-block">
            <div class="channel-kicker">
              <span class="dot tally"></span>
              <span id="chHeroKicker">CHANNEL PACK &middot; PLATODOOM_FILMS/channels/knightcore/channel.json</span>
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
          <span class="meta-chip"><strong>Format:</strong> 1344&times;768 &middot; 56/73/90/107/124f @ 24fps &middot; 6-Section Ref2VA</span>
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
                <option value="multi_scenario_montage" selected>Multi-Scenario Montage</option>
                <option value="continuous_narrative">Continuous Narrative</option>
              </select>
              <div class="toggle-hint">Montage draws 1 distinct seed per clip. Continuous builds all clips around one shared premise.</div>
            </div>
          </div>
          <div class="editor-footer">
            <span id="chSettingsPathHint" class="editor-sync-hint">POST /api/channels/knightcore/settings &rarr; ~/.platodoom/config.json + Drive channel.json</span>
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
            <div class="panel-header">
              <div class="panel-title-wrap">
                <span class="panel-title">4. Music Bed</span>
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
                  <div class="seg-inline" role="radiogroup" aria-label="Prompt-Refiner Mode">
                    <button id="kcL2OnBtn" type="button" class="seg-opt active-blue">Prompt-Refiner ON</button>
                    <button id="kcL2OffBtn" type="button" class="seg-opt">Verbatim</button>
                  </div>
                  <select id="kcBackendSelect" class="backend-select" aria-label="Compiler Backend">
                    <option value="agy-local" selected>agy + craft-lookup (Local &middot; Default)</option>
                    <option value="qwen3.8-27b">qwen3.8-27b (Warm Colab Only)</option>
                  </select>
                </div>
                <button id="kcGenerateBtn" type="button" class="btn-primary">Generate 6-Clip Montage</button>
              </div>

              <div id="kcCompilerTelemetry" class="compiler-telemetry">
                <div><strong>Ready</strong> &middot; LLM Prompt-Refiner Node (<code>agy-local</code> + <code>craft-lookup</code> MCP &middot; 0 raw text dumps &middot; 0 word/shot caps)</div>
                <div id="kcTermChips" class="term-chips"></div>
              </div>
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
            <div id="kcArcStrip" class="arc-strip"></div>
            <div id="kcFullPremiseStrip" class="full-premise-strip"></div>
            <div id="kcClipList" class="panel-body clip-list">
              <div class="empty-state">
                <h3>Compile or Author a 3&ndash;8 Clip Ref2VA Episode</h3>
                <p>Select cast portraits from <code>people/</code> (<code>&lt;Picture 1..K&gt;</code>), upload optional <code>assets/{{props,weapons,vehicles}}</code> or <code>sets/</code>, then click <strong>Generate</strong> to build native 6-section MiniMax-H3 <code>Ref2VA</code> clips.</p>
              </div>
            </div>
            <div class="approve-bar">
              <div class="approve-summary">
                <strong id="kcApprovePath">PLATODOOM_FILMS/channels/knightcore/episodes/&lt;episode_id&gt;/episode.json</strong>
                <span id="kcApproveMeta">Profile: realism_30step (Realism LoRA @ 0.75)</span>
              </div>
              <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
                <button id="kcResetDraftBtn" type="button" class="btn-ghost">Reset Draft</button>
                <button id="kcPublishBtn" type="button" class="btn-success" disabled>Publish to Drive</button>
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
                  <a id="kcColabUrlLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-colab" style="display:none;text-decoration:none;">Open Staged Notebook &#8599;</a>
                  <a id="kcColabDriveLink" href="#" target="_blank" rel="noopener noreferrer" class="btn-xs btn-ghost" style="display:none;text-decoration:none;">Episode Folder &#8599;</a>
                  <button id="kcStopColabAutorunBtn" type="button" class="btn-xs btn-danger" style="display:none;">Stop Auto-Run</button>
                </div>
              </div>
              <pre id="kcColabOutputTail" class="colab-output-tail"></pre>
            </div>
          </section>

          <section class="panel" aria-label="Published Channel Episodes">
            <div class="panel-header">
              <span class="panel-title">Recent Drive Episodes</span>
              <span id="kcEpisodesSubTag" class="panel-sub-tag">Click Open in Colab or Auto-Run on any episode</span>
            </div>
            <div id="kcEpisodesList" class="panel-body" style="font-size:12px;color:var(--text-dim);">No published episodes yet.</div>
          </section>
        </div>
      </div>
    </section>
  </main>

  <div id="newChannelModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="newChannelModalHeading">
    <div class="modal-card">
      <div class="modal-header">
        <h2 id="newChannelModalHeading"><span class="dot tally"></span> Create New Channel</h2>
        <button id="kcCloseNewChannelModalBtn" type="button" class="btn-xs btn-ghost" aria-label="Close Create New Channel Modal">&times;</button>
      </div>
      <div class="modal-body">
        <div class="modal-row-2">
          <div class="field">
            <label for="newChannelIdInput">Channel Slug (channel_id)</label>
            <input id="newChannelIdInput" class="mono" type="text" placeholder="e.g. midnight-noir" autocomplete="off">
            <div id="newChannelIdHint" class="slug-status invalid">
              <span>Enter 2&ndash;40 lowercase letters, digits, hyphens, or underscores</span>
            </div>
          </div>
          <div class="field">
            <label for="newChannelTitleInput">Display Title</label>
            <input id="newChannelTitleInput" type="text" placeholder="e.g. Midnight Noir — Rainy 35mm Detective Dialogues">
          </div>
        </div>
        <div class="drive-path-preview">
          Google Drive Pack Path: <strong id="newChannelDrivePathPreview" style="color:#bae6fd;">PLATODOOM_FILMS/channels/&lt;slug&gt;/channel.json</strong>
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
      <div class="modal-footer">
        <button id="kcCancelNewChannelBtn" type="button" class="btn-ghost">Cancel</button>
        <button id="newChannelSubmitBtn" type="button" class="btn-primary" disabled>Create Channel Pack</button>
      </div>
    </div>
  </div>

  <footer class="footer">
    <span>127.0.0.1:{int(port)} &middot; Loopback Isolated &middot; Scope: drive.file &middot; Spec 886 Multi-Channel Ref2VA Studio</span>
    <div style="display:flex;align-items:center;gap:12px;">
      <span>Notebook target: <strong id="footerRootName" style="color:var(--text-dim);">{DEFAULT_REFS_ROOT_NAME}</strong>/{{people,scenes,assets/{{props,weapons,vehicles}},videos}}</span>
      <button id="stopServerBtn" class="btn-sm btn-ghost" type="button">Stop Server</button>
    </div>
  </footer>

<script>
(() => {{
  const CSRF_TOKEN = {csrf_json};
  const MAX_BYTES = {MAX_UPLOAD_FILE_BYTES};
  const MAX_VIDEO_BYTES = {MAX_VIDEO_UPLOAD_FILE_BYTES};
  const MAX_CONCURRENCY = {MAX_CONCURRENT_UPLOADS};
  const CATEGORIES = ["people", "scenes", "assets", "videos"];
  const IMAGE_CATEGORIES = ["people", "scenes", "assets"];
  const ASSET_SUBFOLDERS = ["props", "weapons", "vehicles"];
  const ASSET_SUBFOLDER_TO_KIND = {{ props: "prop", weapons: "weapon", vehicles: "vehicle" }};

  const state = {{
    status: null,
    activeUploadCategory: "people",
    activeUploadSubfolder: "props",
    activeLibraryTab: "people",
    activeLibraryAssetSubfolder: "all",
    library: {{ people: [], scenes: [], assets: [], videos: [] }},
    assetSubfolders: {{ props: [], weapons: [], vehicles: [] }},
    counts: {{ people: 0, scenes: 0, assets: 0, videos: 0, total: 0 }},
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

  function updateAuthUI() {{
    const st = state.status;
    if (!st) return;
    const auth = st.auth || {{}};
    const rootName = st.refs_root_name || "{DEFAULT_REFS_ROOT_NAME}";
    $("refsRootInput").value = rootName;
    $("footerRootName").textContent = rootName;

    const driveLink = $("openDriveLink");
    if (st.root_web_link && auth.authenticated) {{
      driveLink.href = st.root_web_link;
      driveLink.style.display = "inline";
    }} else {{
      driveLink.style.display = "none";
    }}

    const dot = $("authDot");
    const statusText = $("authStatusText");
    const signInBtn = $("signInBtn");
    const switchBtn = $("switchAccountBtn");
    const signOutBtn = $("signOutBtn");
    const setupBtn = $("setupClientBtn");
    const drawer = $("oauthSetupDrawer");

    if (auth.authenticated) {{
      dot.className = "dot online";
      statusText.textContent = auth.user_email || "Signed in to Google Drive";
      signInBtn.style.display = "none";
      switchBtn.style.display = "inline-flex";
      signOutBtn.style.display = "inline-flex";
      setupBtn.textContent = "OAuth Client";
      drawer.classList.remove("open");
    }} else if (auth.oauth_client_configured) {{
      dot.className = "dot warn";
      statusText.textContent = "Not signed in";
      signInBtn.style.display = "inline-flex";
      switchBtn.style.display = "none";
      signOutBtn.style.display = "none";
      setupBtn.textContent = "OAuth Client";
    }} else {{
      dot.className = "dot warn";
      statusText.textContent = "OAuth client setup required";
      signInBtn.style.display = "none";
      switchBtn.style.display = "none";
      signOutBtn.style.display = "none";
      setupBtn.textContent = "Connect Google OAuth Client";
      drawer.classList.add("open");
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
      if (st.auth && st.auth.authenticated) {{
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
    const authed = Boolean(state.status && state.status.auth && state.status.auth.authenticated);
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
    if (!state.status || !state.status.auth || !state.status.auth.authenticated) {{
      renderLibrary();
      return;
    }}
    try {{
      const data = await apiFetch("/api/files?include_videos=1&include_asset_subfolders=1");
      state.library = Object.assign({{ people: [], scenes: [], assets: [], videos: [] }}, data.categories || {{}});
      state.assetSubfolders = deriveAssetSubfolders(state.library.assets, data.asset_subfolders);
      state.counts = Object.assign({{ people: 0, scenes: 0, assets: 0, videos: 0, total: 0 }}, data.counts || {{}});
      if (data.root_web_link && state.status) {{
        state.status.root_web_link = data.root_web_link;
        $("openDriveLink").href = data.root_web_link;
        $("openDriveLink").style.display = "inline";
      }}
      for (const cat of CATEGORIES) {{
        const el = $(`count-${{cat}}`);
        if (el) el.textContent = String(state.counts[cat] || 0);
      }}
      renderLibrary();
    }} catch (err) {{
      if (err.status === 401) {{
        showAlert(err.message || "Google session expired — click Sign in with Google to reconnect.", "warn");
        await loadStatus();
      }} else {{
        showAlert(err.message, "error");
      }}
    }}
  }}

  function renderLibrary() {{
    const container = $("libraryContainer");
    container.textContent = "";
    const authed = Boolean(state.status && state.status.auth && state.status.auth.authenticated);
    const rootName = (state.status && state.status.refs_root_name) || "{DEFAULT_REFS_ROOT_NAME}";
    renderAssetSubfolderFilterBar();

    if (!authed) {{
      const box = document.createElement("div");
      box.className = "empty-state";
      const h3 = document.createElement("h3");
      h3.textContent = "Sign in with Google to browse your Reference Library";
      const p = document.createElement("p");
      p.textContent = `Once connected, /films automatically provisions ${{rootName}}/people, ${{rootName}}/scenes, and ${{rootName}}/assets (plus props/, weapons/, vehicles/ on demand) in Google Drive using the non-sensitive drive.file scope.`;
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
      p.textContent = `Drag PNG, JPEG, or WebP images into the uploader on the left to add them to ${{rootName}}/${{state.activeLibraryTab}}${{subSuffix}}.`;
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
      const itemSub = item.category === "assets"
        ? normalizeAssetSubfolder(item.asset_subfolder || (item.kind === "weapon" ? "weapons" : (item.kind === "vehicle" ? "vehicles" : "props")))
        : null;
      const itemKind = item.category === "assets"
        ? (item.kind || ASSET_SUBFOLDER_TO_KIND[itemSub] || "prop")
        : null;

      const thumbWrap = document.createElement("div");
      thumbWrap.className = "ref-thumb-wrap";
      if (itemKind) {{
        const kb = document.createElement("span");
        kb.className = `kind-badge kind-${{itemKind}} ref-sub-badge`;
        kb.textContent = itemKind.toUpperCase();
        thumbWrap.appendChild(kb);
      }}
      if (item.category === "videos" || item.media_kind === "video") {{
        const ph = document.createElement("div");
        ph.className = "video-thumb-placeholder";
        const extLbl = (item.name.split(".").pop() || "VIDEO").toUpperCase();
        ph.textContent = `SOURCE VIDEO (${{extLbl}})`;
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
      const lblStr = item.asset_label ? ` · label: ${{item.asset_label}}` : "";
      const infoEl = document.createElement("div");
      infoEl.className = "ref-info";
      infoEl.textContent = `${{dimStr}}${{fmtBytes(item.size_bytes)}}${{lblStr}} · ${{fmtDate(item.modified_time)}}`;
      body.appendChild(infoEl);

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

      if (item.category !== "videos") {{
        const moveSel = document.createElement("select");
        moveSel.setAttribute("aria-label", `Move ${{item.name}} to category`);
        const curKey = item.category === "assets" ? `assets:${{itemSub}}` : item.category;
        const moveTargets = [
          {{ key: "people", cat: "people", sub: null, label: "people" }},
          {{ key: "scenes", cat: "scenes", sub: null, label: "scenes" }},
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
        linkEl.textContent = "Drive";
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
            showAlert(`Moved "${{item.name}}" to Google Drive Trash.`, "info");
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
        trashBtn.textContent = "Trash";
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
    const rootName = (state.status && state.status.refs_root_name) || "{DEFAULT_REFS_ROOT_NAME}";
    const pathEl = $("assetSubfolderTargetPath");
    if (pathEl) pathEl.textContent = `${{rootName}}/assets/${{norm}}/`;
    if (state.activeUploadCategory === "assets") {{
      $("dropzoneTargetLabel").textContent = `assets/${{norm}}`;
      const kindWord = ASSET_SUBFOLDER_TO_KIND[norm] || "asset";
      $("dropzoneTitle").textContent = `Drop ${{kindWord}} reference images here or click to browse`;
    }}
  }}

  function setActiveCategory(cat, syncLibrary = true) {{
    state.activeUploadCategory = cat;
    const isPeople = cat === "people";
    const isAssets = cat === "assets";
    const isVideo = cat === "videos";
    $("dropzoneTargetLabel").textContent = isAssets ? `assets/${{state.activeUploadSubfolder}}` : cat;
    document.querySelectorAll("#uploadCategoryGroup .seg-btn").forEach((btn) => {{
      btn.classList.toggle("active", btn.dataset.cat === cat);
    }});
    $("peopleOrthoControls").style.display = isPeople ? "flex" : "none";
    const subGroup = $("assetSubfolderGroup");
    if (subGroup) subGroup.classList.toggle("show", isAssets);
    if (isAssets) setActiveAssetSubfolder(state.activeUploadSubfolder);
    $("uploadFormatHint").textContent = isVideo
      ? "MP4 · MOV ≤ 250 MiB"
      : "PNG · JPEG · WebP ≤ 25 MiB";
    if (isVideo) {{
      $("dropzoneTitle").textContent = "Drop source performance videos (.mp4 / .mov) here or click to browse";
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
        : ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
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
    showAlert("Cancelled orthographic preview — zero files written to Google Drive.", "info");
  }}

  function addFilesToQueue(fileList) {{
    const files = Array.from(fileList || []);
    for (const file of files) {{
      const cat = state.activeUploadCategory;
      const isVid = cat === "videos";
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
    const authed = Boolean(state.status && state.status.auth && state.status.auth.authenticated);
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

      if (q.previewUrl) {{
        const img = document.createElement("img");
        img.className = "q-thumb";
        img.src = q.previewUrl;
        img.alt = q.name;
        row.appendChild(img);
      }} else {{
        const ph = document.createElement("div");
        ph.className = "q-thumb";
        ph.textContent = "IMG";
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
      const sub = document.createElement("div");
      sub.className = "q-sub";
      sub.textContent = `${{dim}}${{fmtBytes(q.size)}}`;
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
      const res = await apiFetch("/api/auth/start", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ select_account: Boolean(selectAccount) }}),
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
  $("uploadAsIsToggle").addEventListener("change", () => {{
    $("orthoOptionsBox").style.opacity = $("uploadAsIsToggle").checked ? "0.45" : "1";
  }});
  $("orthoApproveBtn").addEventListener("click", () => approveActiveOrtho());
  $("orthoReplaceBtn").addEventListener("click", () => approveActiveOrtho("replace"));
  $("orthoKeepBothBtn").addEventListener("click", () => approveActiveOrtho("unique_suffix"));
  $("orthoRetryBtn").addEventListener("click", () => {{
    if (state.activeOrtho) {{
      runOrthoPreviewForItem(state.activeOrtho.queueItem, state.activeOrtho.preview_id);
    }}
  }});
  $("orthoCancelBtn").addEventListener("click", cancelActiveOrtho);
  $("setupClientBtn").addEventListener("click", () => $("oauthSetupDrawer").classList.toggle("open"));
  $("closeDrawerBtn").addEventListener("click", () => $("oauthSetupDrawer").classList.remove("open"));
  $("signInBtn").addEventListener("click", () => beginGoogleSignIn(false));
  $("switchAccountBtn").addEventListener("click", async () => {{
    try {{
      await apiFetch("/api/auth/signout", {{ method: "POST" }});
      await beginGoogleSignIn(true);
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});
  $("signOutBtn").addEventListener("click", async () => {{
    try {{
      await apiFetch("/api/auth/signout", {{ method: "POST" }});
      state.library = {{ people: [], scenes: [], assets: [], videos: [] }};
      state.counts = {{ people: 0, scenes: 0, assets: 0, videos: 0, total: 0 }};
      for (const cat of CATEGORIES) {{
        const el = $(`count-${{cat}}`);
        if (el) el.textContent = "0";
      }}
      showAlert("Signed out of Google Drive.", "info");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  $("credsFileInput").addEventListener("change", async (ev) => {{
    const f = ev.target.files && ev.target.files[0];
    if (!f) return;
    $("credsJsonText").value = await f.text();
  }});

  $("importJsonBtn").addEventListener("click", async () => {{
    const raw = $("credsJsonText").value.trim();
    if (!raw) {{
      showAlert("Select or paste a Google Cloud Desktop credentials.json first.", "warn");
      return;
    }}
    try {{
      await apiFetch("/api/oauth/client", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ credentials_json: raw }}),
      }});
      $("credsJsonText").value = "";
      $("oauthSetupDrawer").classList.remove("open");
      showAlert("Desktop OAuth client saved (0600). Click Sign in with Google to connect Drive.", "success");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  $("saveManualClientBtn").addEventListener("click", async () => {{
    const client_id = $("manualClientId").value.trim();
    const client_secret = $("manualClientSecret").value.trim();
    if (!client_id) {{
      showAlert("Enter a non-empty Google Desktop OAuth Client ID.", "warn");
      return;
    }}
    try {{
      await apiFetch("/api/oauth/client", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ client_id, client_secret }}),
      }});
      $("manualClientSecret").value = "";
      $("oauthSetupDrawer").classList.remove("open");
      showAlert("Desktop OAuth client saved (0600). Click Sign in with Google to connect Drive.", "success");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

  $("saveRootBtn").addEventListener("click", async () => {{
    const folderName = $("refsRootInput").value.trim();
    try {{
      await apiFetch("/api/config/refs-root", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ refs_root_name: folderName }}),
      }});
      showAlert(`Updated Reference Library Root to "${{folderName}}".`, "success");
      await loadStatus();
    }} catch (err) {{
      showAlert(err.message, "error");
    }}
  }});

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
      badgeCls: "profile-hero",
      notebookName: "MiniMax_H3_Episode_Engine.ipynb",
      summary: "realism_30step (Realism LoRA @ 0.75 · MiniMax_H3_Episode_Engine.ipynb)",
    }},
    turbo_8step: {{
      name: "8-Step Turbo LoRA",
      shortLabel: "8-Step Turbo",
      lora: "Realism OFF (Turbo v1.1)",
      loraOn: false,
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
  }};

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

  const kcState = {{
    activeWorkspace: "refs",
    loaded: false,
    channelId: "knightcore",
    channels: [
      {{
        channel_id: "knightcore",
        display_title: "knightcore — Candid Late-Night Physical Comedy",
        dialogue_mode: "non_verbal_only",
        music_mode: "external_bed_only",
        episode_mode: "multi_scenario_montage",
      }},
    ],
    channelManifest: null,
    displayTitle: "knightcore — Candid Late-Night Physical Comedy",
    aestheticVibe: "",
    styleBibleVersion: "5.0.0-aesthetic-profile",
    dialogueMode: "non_verbal_only",
    musicMode: "external_bed_only",
    episodeMode: "multi_scenario_montage",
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
    music: [],
    episodes: [],
    selectedSubjectIds: [],
    selectedItemIds: [],
    selectedSetIds: [],
    excludedSubjectIds: [],
    excludedSetIds: [],
    excludedItemIds: [],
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
    compiling: false,
    colabLaunching: false,
    colabStatus: null,
    colabPollTimer: null,
    newChannelSlugTouched: false,
  }};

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

  function renderChannelSwitcher() {{
    const sel = $("channelSwitcherSelect");
    if (!sel) return;
    const list = Array.isArray(kcState.channels) && kcState.channels.length
      ? kcState.channels.slice()
      : [{{ channel_id: kcState.channelId || "knightcore", display_title: kcState.displayTitle || kcState.channelId }}];
    if (!list.some((c) => c.channel_id === kcState.channelId)) {{
      list.push({{ channel_id: kcState.channelId, display_title: kcState.displayTitle || kcState.channelId }});
    }}
    sel.textContent = "";
    for (const ch of list) {{
      const opt = document.createElement("option");
      opt.value = ch.channel_id;
      const dt = ch.display_title || ch.channel_id;
      opt.textContent = dt.toLowerCase().startsWith(String(ch.channel_id || "").toLowerCase())
        ? dt
        : `${{ch.channel_id}} — ${{dt}}`;
      if (ch.channel_id === kcState.channelId) opt.selected = true;
      sel.appendChild(opt);
    }}
  }}

  function renderChannelIdentityAndSettings() {{
    const cid = kcState.channelId || "knightcore";
    const title = kcState.displayTitle || cid;
    const ver = kcState.styleBibleVersion || "5.0.0-aesthetic-profile";
    if ($("wsActiveChannelSlug")) $("wsActiveChannelSlug").textContent = cid;
    if ($("wsVersionTag")) $("wsVersionTag").textContent = ver;
    if ($("chHeroKicker")) $("chHeroKicker").textContent = `CHANNEL PACK · PLATODOOM_FILMS/channels/${{cid}}/channel.json`;
    if ($("chHeroTitle")) $("chHeroTitle").textContent = title;
    if ($("chHeroSlug")) $("chHeroSlug").textContent = cid;
    if ($("chHeroVersion")) $("chHeroVersion").textContent = ver;
    if ($("chSettingsPathHint")) $("chSettingsPathHint").textContent = `POST /api/channels/${{cid}}/settings → ~/.platodoom/config.json + Drive channel.json`;
    if ($("kcSetsSubTag")) $("kcSetsSubTag").textContent = `0..M · channels/${{cid}}/sets/`;
    if ($("kcMusicSubTag")) $("kcMusicSubTag").textContent = `channels/${{cid}}/music/`;

    if ($("chDisplayTitleInput")) $("chDisplayTitleInput").value = title;
    if ($("chAestheticVibeInput")) $("chAestheticVibeInput").value = kcState.aestheticVibe || "";
    if ($("chDialogueModeToggle")) $("chDialogueModeToggle").value = kcState.dialogueMode;
    if ($("chMusicModeToggle")) $("chMusicModeToggle").value = kcState.musicMode;
    if ($("chEpisodeModeToggle")) $("chEpisodeModeToggle").value = kcState.episodeMode;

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
      const dialOn = kcState.dialogueMode === "dialogue_allowed";
      const nativeMusic = kcState.musicMode === "native_music_allowed";
      const isMontage = kcState.episodeMode === "multi_scenario_montage";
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
        isMontage ? "accent-crimson" : "accent-amber",
        "Episode:",
        isMontage ? "Multi-Scenario Montage" : "Continuous Narrative"
      );
      addChip("", "Format:", "1344×768 · 56/73/90/107/124f @ 24fps · 6-Section Ref2VA");
    }}

    const musicBar = $("kcMusicModeBar");
    if (musicBar) {{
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
      kcState.draft.render_profile.use_realism_lora = p.loraOn;
      kcState.draft.render_profile.notebook_name = p.notebookName;
    }}
    for (const clip of kcState.draft.clips) {{
      if (!clip || typeof clip.prompt !== "string") continue;
      if (!p.loraOn) {{
        clip.prompt = clip.prompt.replace(/\\br34l1sm\\b[\\.,:\\s]*/gi, "").trim();
      }} else if (!/\\br34l1sm\\b/i.test(clip.prompt)) {{
        if (/^detailed_description:\\s*$/im.test(clip.prompt)) {{
          clip.prompt = clip.prompt.replace(/(^detailed_description:\\s*\\n)/im, "$1[reference generation] r34l1sm ");
        }} else {{
          clip.prompt = `[reference generation] r34l1sm ${{clip.prompt}}`;
        }}
      }}
    }}
  }}

  function applyKcProfileUI(profileId) {{
    const pid = normalizeKcProfileId(profileId);
    kcState.profileId = pid;
    const p = KC_PROFILES[pid];
    document.querySelectorAll("#kcProfileGrid .profile-card").forEach((c) => {{
      c.classList.toggle("active", c.dataset.profile === pid);
    }});
    const badge = $("stickyBadgeTop");
    badge.className = `sticky-profile-badge ${{p.badgeCls}}`;
    $("stickyBadgeName").textContent = p.name;
    const loraEl = $("stickyBadgeLora");
    loraEl.textContent = p.lora;
    loraEl.className = `sticky-lora ${{p.loraOn ? "on" : "off"}}`;
    $("kcTurboGuardNote").classList.toggle("show", !p.loraOn);
    if ($("kcColabNotebookTag") && (!kcState.colabStatus || !kcState.colabStatus.active)) {{
      $("kcColabNotebookTag").textContent = p.notebookName;
    }}
    syncDraftPromptsForProfile(pid);
    updateKcApproveBar();
    renderKcEpisodes();
    if (kcState.draft) renderKcDraft();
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
      $("chEpisodeModeToggle").value = kcState.multiScenario ? "multi_scenario_montage" : "continuous_narrative";
    }}
    if (modePill) {{
      if (kcState.multiScenario) {{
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
    $("kcApprovePath").textContent = `PLATODOOM_FILMS/channels/${{cid}}/episodes/${{epId}}/episode.json`;
    const musicObj = kcState.music.find((m) => m.id === kcState.selectedMusicId);
    const musicLbl = musicObj ? musicObj.name : (kcState.musicMode === "native_music_allowed" ? "Native Music" : "No External Bed");
    const clipsN = kcState.draft ? kcState.draft.clip_count : kcState.clipCount;
    const totalRefs = (kcState.selectedSubjectIds || []).length + (kcState.selectedItemIds || []).length + (kcState.selectedSetIds || []).length;
    const refsLbl = totalRefs > 9 ? `Refs: ${{totalRefs}}/9 (OVER LIMIT)` : `Refs: ${{totalRefs}}/9`;
    const dialLbl = kcState.dialogueMode === "dialogue_allowed" ? "Dialogue ON" : "Dialogue OFF";
    const musModeLbl = kcState.musicMode === "native_music_allowed" ? "Native Music" : "External Bed";
    let durSummary = `~${{(clipsN * 3.5).toFixed(1)}}s est.`;
    if (kcState.draft && Array.isArray(kcState.draft.clips) && kcState.draft.clips.length) {{
      const totalSec = kcState.draft.clips.reduce(
        (acc, c) => acc + Number(c.duration_sec || kcDurationForFrames(c.num_frames)),
        0
      );
      durSummary = `${{totalSec.toFixed(1)}}s`;
    }}
    $("kcApproveMeta").textContent = `Profile: ${{p.summary}} · ${{refsLbl}} · ${{clipsN}} clips (${{durSummary}}) · ${{dialLbl}} · ${{musModeLbl}} (${{musicLbl}})`;
    const actionDisabled = !kcState.draft || kcState.compiling || kcState.colabLaunching;
    $("kcPublishBtn").disabled = actionDisabled;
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
        persistKcPoolState();
      }});

      foot.appendChild(nm);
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
    if (urlLink) {{
      if (s.colab_url) {{
        urlLink.href = s.colab_url;
        urlLink.style.display = "inline-flex";
      }} else {{
        urlLink.style.display = "none";
      }}
    }}
    if (driveLink) {{
      if (s.episode_folder_link) {{
        driveLink.href = s.episode_folder_link;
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
          preopenedTab.document.body.textContent = `Staging ${{p.notebookName}} (${{p.name}}) for ${{epId || "episode"}} on Google Drive...`;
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
        ? `Publishing episode.json and staging ${{p.notebookName}} (${{p.name}}) on Google Drive...`
        : `Staging ${{p.notebookName}} (${{p.name}}) for ${{epId}} on Google Drive...`,
    }});
    if (runPanel && typeof runPanel.scrollIntoView === "function") {{
      runPanel.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
    }}

    try {{
      const payload = {{
        mode: effMode,
        render_profile: kcState.profileId,
        publish_first: fromDraft,
      }};
      if (fromDraft) {{
        syncDraftPromptsForProfile(kcState.profileId);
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
        renderKcColabRunner(res.autorun);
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
        showAlert(`Opened ${{res.notebook_name || p.notebookName}} (${{p.name}}) for ${{res.episode_id || epId}} in Colab!`, "success");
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
      renderKcColabRunner({{
        active: false,
        state: "failed",
        notebook_name: p.notebookName,
        episode_id: epId,
        error: errMsg,
        message: `Launch failed: ${{errMsg}}`,
      }});
      showAlert(errMsg, "error");
    }} finally {{
      kcState.colabLaunching = false;
      if (btnEl) {{
        btnEl.disabled = false;
        btnEl.textContent = origBtnText;
      }}
      updateKcApproveBar();
    }}
  }}

  function renderKcEpisodes() {{
    const el = $("kcEpisodesList");
    const cid = kcState.channelId || "knightcore";
    const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
    if (!kcState.episodes.length) {{
      el.textContent = `No published ${{cid}} episodes on Drive yet.`;
      return;
    }}
    el.textContent = "";
    for (const ep of kcState.episodes.slice(0, 8)) {{
      const row = document.createElement("div");
      row.className = "ep-row";

      const info = document.createElement("span");
      const strong = document.createElement("strong");
      strong.textContent = ep.episode_id || "episode";
      info.appendChild(strong);
      const clipsCount = ep.rendered_clip_count || 0;
      const masterLbl = ep.has_master ? "READY" : "pending";
      info.appendChild(document.createTextNode(` · clips: ${{clipsCount}} · master: ${{masterLbl}}`));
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

      if (ep.web_view_link) {{
        const a = document.createElement("a");
        a.href = ep.web_view_link;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = "Drive ↗";
        a.style.cssText = "color:#fca5a5;margin-left:4px;";
        actions.appendChild(a);
      }}

      row.appendChild(actions);
      el.appendChild(row);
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
    const K = refs.length;
    const isStructured = /^subject_definitions:/i.test(promptText.trim());
    const sections = isStructured ? parseRef2vaSections(promptText) : null;
    const headersOk = !isStructured || Boolean(sections && Object.values(sections).every((v) => v.length > 0));

    let outOfRange = 0;
    const checkRange = (re) => {{
      let m;
      while ((m = re.exec(promptText)) !== null) {{
        const idx = parseInt(m[1], 10);
        if (!Number.isFinite(idx) || idx < 1 || idx > K) outOfRange++;
      }}
    }};
    checkRange(/<Picture\\s+(\\d+)>/g);
    checkRange(/<Subject\\s+(\\d+)>/g);

    let ghostCount = 0;
    const sdText = sections ? sections.subject_definitions : promptText;
    const bodyText = sections ? `${{sections.summary}}\\n${{sections.detailed_description}}` : promptText;
    for (let slot = 1; slot <= K; slot++) {{
      const boundInDefs = sdText.includes(`<Picture ${{slot}}>`) && (!sections || sdText.includes(`<Subject ${{slot}}>`));
      const citedInBody = bodyText.includes(`<Subject ${{slot}}>`) || bodyText.includes(`<Picture ${{slot}}>`);
      if (!boundInDefs || !citedInBody) ghostCount++;
    }}

    const dialMode = kcState.dialogueMode || (kcState.draft && kcState.draft.dialogue_mode) || "non_verbal_only";
    const dialogueViolation = dialMode === "non_verbal_only" && DIALOGUE_TAG_RE.test(promptText);
    const isTurbo = kcState.profileId === "turbo_8step";
    const turboViolation = isTurbo && REALISM_TOKEN_RE.test(promptText);
    const refsValid = K >= 1 && K <= 9 && ghostCount === 0 && outOfRange === 0;
    return {{
      headersOk,
      refCount: K,
      ghostCount,
      outOfRange,
      refsValid,
      dialogueViolation,
      turboViolation,
      allOk: headersOk && refsValid && !dialogueViolation && !turboViolation,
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
    }} else {{
      refChip.textContent = `Refs ${{g.refCount}} / 9 · ${{g.ghostCount}} Ghost`;
    }}
    guardsEl.appendChild(refChip);

    if (!g.headersOk) {{
      const hdrChip = document.createElement("span");
      hdrChip.className = "guard-err";
      hdrChip.textContent = "6 Ref2VA Headers Required";
      guardsEl.appendChild(hdrChip);
    }}

    const modeChip = document.createElement("span");
    const dialOn = kcState.dialogueMode === "dialogue_allowed";
    const nativeMusic = kcState.musicMode === "native_music_allowed";
    if (g.dialogueViolation) {{
      modeChip.className = "guard-err";
      modeChip.textContent = "Dialogue <d> Violation (OFF)";
    }} else {{
      modeChip.className = "guard-mode";
      modeChip.textContent = `${{dialOn ? "Dialogue ON" : "Dialogue OFF"}} · ${{nativeMusic ? "Native Music" : "External Bed"}}`;
    }}
    guardsEl.appendChild(modeChip);

    if (g.turboViolation) {{
      const turboChip = document.createElement("span");
      turboChip.className = "guard-err";
      turboChip.textContent = "Turbo Guard: Remove r34l1sm";
      guardsEl.appendChild(turboChip);
    }}
  }}

  function recompactClipReferencesAndPrompt(clip) {{
    if (!clip || !Array.isArray(clip.references)) return;
    const rank = (k) => (k === "person" ? 0 : (k === "set" ? 2 : 1));
    clip.references.sort((a, b) => rank(a.kind) - rank(b.kind));
    clip.references.forEach((r, idx) => {{
      r.picture_slot = idx + 1;
    }});
    const sections = parseRef2vaSections(clip.prompt || "");
    if (!sections) return;
    const sdLines = [];
    const retLines = [];
    clip.references.forEach((r, idx) => {{
      const slot = idx + 1;
      const k = r.kind || "prop";
      if (k === "person") {{
        sdLines.push(`<Subject ${{slot}}> is the person in <Picture ${{slot}}>.`);
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): fully_preserved.`);
      }} else if (k === "set") {{
        sdLines.push(`<Subject ${{slot}}> is the environment in <Picture ${{slot}}>.`);
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): partially_preserved.`);
      }} else {{
        const lbl = r.asset_label || r.label || String(r.drive_name || "object").replace(/\\.[^.]+$/, "").replace(/[_-]+/g, " ");
        sdLines.push(`<Subject ${{slot}}> is the ${{k}} (${{lbl}}) in <Picture ${{slot}}>.`);
        retLines.push(`<Subject ${{slot}}> (appears in [Shot 1]): fully_preserved.`);
      }}
    }});
    clip.prompt = [
      `subject_definitions:\\n${{sdLines.join("\\n")}}`,
      `summary:\\n${{sections.summary}}`,
      `retention_analysis:\\n${{retLines.join("\\n")}}`,
      `detailed_description:\\n${{sections.detailed_description}}`,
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
    if (!draft || !Array.isArray(draft.clips) || !draft.clips.length) {{
      $("kcDraftEpisodeId").textContent = "No draft compiled yet";
      $("kcDraftHealthBadge").className = "meta-chip accent-blue";
      $("kcDraftHealthBadge").textContent = "6-Section Ref2VA · 100% Bijection · 0 Ghost Refs";
      list.innerHTML = `<div class="empty-state"><h3>Compile or Author a 3&ndash;8 Clip Ref2VA Episode</h3><p>Select cast portraits from <code>people/</code> (<code>&lt;Picture 1..K&gt;</code>), upload optional <code>assets/{{props,weapons,vehicles}}</code> or <code>sets/</code>, then click <strong>Generate</strong> to build native 6-section MiniMax-H3 <code>Ref2VA</code> clips.</p></div>`;
      updateKcApproveBar();
      return;
    }}

    let totalSec = 0;
    let allClipsHealthy = true;
    const isRealismOn = kcState.profileId !== "turbo_8step";
    draft.clips.forEach((c) => {{
      const cf = Number(c.num_frames || 124);
      const cd = Number(c.duration_sec || kcDurationForFrames(cf));
      c.num_frames = cf;
      c.duration_sec = cd;
      if (kcState.dialogueMode === "non_verbal_only") {{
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
    draft.clips.forEach((clip) => {{
      const cFrames = Number(clip.num_frames || 124);
      const cDur = Number(clip.duration_sec || kcDurationForFrames(cFrames));
      const startSec = cursorSec;
      const endSec = startSec + cDur;
      cursorSec = endSec;
      const isExt = cFrames >= 90;

      const seg = document.createElement("div");
      seg.className = "arc-seg";
      seg.style.flex = `${{cFrames}} 1 0`;
      seg.style.minWidth = "0";
      const segTop = document.createElement("div");
      segTop.className = "arc-seg-top";
      const segLbl = document.createElement("span");
      segLbl.textContent = `C0${{clip.clip_index}} · ${{cDur.toFixed(1)}}s`;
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
      segSub.textContent = `${{(clip.references || []).length}} ref(s) · 6-Section Ref2VA`;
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
      numSpan.textContent = `CLIP 0${{clip.clip_index}}`;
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

      const rerollBtn = document.createElement("button");
      rerollBtn.type = "button";
      rerollBtn.className = "btn-sm";
      rerollBtn.textContent = `Re-Roll Clip ${{clip.clip_index}}`;
      rerollBtn.addEventListener("click", () => rerollKcClip(clip.clip_index, rerollBtn));
      headRight.appendChild(seedLbl);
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

      const attachBtn = document.createElement("button");
      attachBtn.type = "button";
      attachBtn.className = "btn-xs btn-ghost";
      attachBtn.textContent = "+ Attach Asset";
      attachBtn.addEventListener("click", () => {{
        kcState.attachingClipIndex = kcState.attachingClipIndex === clip.clip_index ? null : clip.clip_index;
        renderKcDraft();
      }});
      pills.appendChild(attachBtn);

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
      specSpan.textContent = `1344×768 16:9 · ${{cFrames}}f @ 24fps · r34l1sm ${{isRealismOn ? "ON" : "OFF"}} · Technical Guards Only`;
      const termsSpan = document.createElement("span");
      termsSpan.textContent = (clip.craft_lookup_terms && clip.craft_lookup_terms.length)
        ? `craft-lookup metadata: ${{clip.craft_lookup_terms.join(" · ")}}`
        : "craft-lookup metadata: none (optional)";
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
      kcState.displayTitle = manifest.display_title || prefs.display_title || kcState.channelId;
      kcState.aestheticVibe = manifest.aesthetic_vibe || (manifest.style_bible && manifest.style_bible.aesthetic_vibe) || prefs.aesthetic_vibe || "";
      kcState.styleBibleVersion = (manifest.style_bible && manifest.style_bible.version) || "5.0.0-aesthetic-profile";
      kcState.dialogueMode = manifest.dialogue_mode || prefs.dialogue_mode || "non_verbal_only";
      kcState.musicMode = manifest.music_mode || prefs.music_mode || "external_bed_only";
      kcState.episodeMode = manifest.episode_mode || prefs.episode_mode || "multi_scenario_montage";
      kcState.multiScenario = kcState.episodeMode === "multi_scenario_montage";

      kcState.people = data.people || [];
      kcState.assets = Array.isArray(data.assets) ? data.assets : [];
      kcState.assetSubfolders = deriveAssetSubfolders(kcState.assets, data.asset_subfolders);
      kcState.sets = data.sets || [];
      kcState.music = data.music || [];
      kcState.episodes = data.episodes || [];
      kcState.seedAutoAssetBindingMap = data.seed_auto_asset_binding_map || {{}};

      kcState.clipCount = Number(prefs.default_clip_count || manifest.default_clip_count || 6);
      kcState.autopilot = Boolean(prefs.autopilot);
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
      const qwenOpt = $("kcBackendSelect").querySelector('option[value="qwen3.8-27b"]');
      if (qwenOpt && caps["qwen3.8-27b"]) {{
        qwenOpt.textContent = caps["qwen3.8-27b"].label;
      }}
      const rp = data.sticky_render_profile || manifest.sticky_render_profile || {{}};
      renderChannelSwitcher();
      renderChannelIdentityAndSettings();
      applyKcProfileUI(rp.profile_id || prefs.render_profile || "realism_30step");
      renderKcKnightCountBtns();
      updateKcComposerButtons();
      renderKcSeeds();
      renderKcCast();
      renderKcAssets();
      renderKcSets();
      renderKcMusic();
      renderKcEpisodes();
      renderKcDraft();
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
        }}),
      }});
      kcState.displayTitle = display_title;
      kcState.aestheticVibe = aesthetic_vibe;
      kcState.dialogueMode = dialogue_mode;
      kcState.musicMode = music_mode;
      kcState.episodeMode = episode_mode;
      kcState.multiScenario = episode_mode === "multi_scenario_montage";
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

  function validateNewChannelSlug() {{
    const raw = ($("newChannelIdInput") ? $("newChannelIdInput").value : "").trim().toLowerCase();
    const ok = CHANNEL_SLUG_RE.test(raw);
    const hint = $("newChannelIdHint");
    const pathEl = $("newChannelDrivePathPreview");
    const submitBtn = $("newChannelSubmitBtn");
    if (pathEl) {{
      pathEl.textContent = `PLATODOOM_FILMS/channels/${{raw || "<slug>"}}/channel.json`;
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
    validateNewChannelSlug();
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
    const aesthetic_vibe = $("newChannelVibeInput").value.trim();
    const dialogue_mode = $("newChannelDialogueSelect").value;
    const music_mode = $("newChannelMusicSelect").value;
    const episode_mode = $("newChannelEpisodeModeSelect").value;
    const btn = $("newChannelSubmitBtn");
    btn.disabled = true;
    btn.textContent = "Creating...";
    try {{
      const res = await apiFetch("/api/channels", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          channel_id,
          display_title,
          aesthetic_vibe,
          dialogue_mode,
          music_mode,
          episode_mode,
        }}),
      }});
      const newCid = (res && res.channel_id) || channel_id;
      if (!kcState.channels.some((c) => c.channel_id === newCid)) {{
        kcState.channels.push({{
          channel_id: newCid,
          display_title,
          dialogue_mode,
          music_mode,
          episode_mode,
        }});
      }}
      closeNewChannelModal();
      showAlert(`Created channel pack "${{newCid}}" (PLATODOOM_FILMS/channels/${{newCid}}/channel.json).`, "success");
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
      return p ? {{ label: `Subject ${{i + 1}}`, drive_file_id: p.id, drive_name: p.name, drive_rel_path: p.drive_rel_path, size_bytes: p.size_bytes || 0 }} : null;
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
          label: lbl,
          asset_label: lbl,
          kind,
          asset_subfolder: sub,
          category: "assets",
          drive_file_id: a.id,
          drive_name: a.name,
          drive_rel_path: a.drive_rel_path,
          size_bytes: a.size_bytes || 0,
          selected: selectedItemsSet.has(a.id),
        }};
      }});
    const sets = kcState.selectedSetIds.map((id, i) => {{
      const s = kcState.sets.find((x) => x.id === id);
      return s ? {{ set_id: `set_${{i + 1}}`, label: `Set ${{i + 1}}`, drive_file_id: s.id, drive_name: s.name, drive_rel_path: s.drive_rel_path, size_bytes: s.size_bytes || 0 }} : null;
    }}).filter(Boolean);
    const m = kcState.music.find((x) => x.id === kcState.selectedMusicId);
    const music = m ? {{ drive_file_id: m.id, drive_name: m.name, drive_rel_path: m.drive_rel_path, size_bytes: m.size_bytes || 0 }} : null;
    return {{ subjects, items, sets, music }};
  }}

  async function compileKcEpisode() {{
    const {{ subjects, items, sets, music }} = buildKcSelectedAssets();
    if (!subjects.length) {{
      showAlert("Select or randomize at least one cast portrait from people/ (<Picture 1..K>) before compiling.", "error");
      return;
    }}
    kcState.compiling = true;
    updateKcComposerButtons();
    const tel = $("kcCompilerTelemetry");
    tel.className = "compiler-telemetry";
    tel.innerHTML = kcState.level2Enabled
      ? `<div><strong>Compiling ${{kcState.clipCount}} Ref2VA clips via ${{kcState.backend}}</strong> &middot; channel: ${{kcState.channelId}} &middot; ${{subjects.length}} cast, ${{items.length}} asset(s), ${{sets.length}} set(s)...</div>`
      : `<div><strong>Building ${{kcState.clipCount}} verbatim 6-section Ref2VA clip cards...</strong></div>`;
    try {{
      const res = await apiFetch(chApi("/compile"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          clip_count: kcState.clipCount,
          multi_scenario: kcState.multiScenario,
          episode_mode: kcState.episodeMode,
          premise: $("kcPremiseInput").value.trim(),
          level2_enabled: kcState.level2Enabled,
          backend: kcState.backend,
          render_profile: kcState.profileId,
          autopilot: kcState.autopilot,
          subjects,
          items,
          sets,
          music,
        }}),
      }});
      kcState.draft = res.draft;
      kcState.attachingClipIndex = null;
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
        d.appendChild(document.createTextNode(` · ${{(Number(ct.latency_ms || 0) / 1000).toFixed(1)}}s · LLM Prompt-Refiner Node (0 raw text dumps · 0 word/shot caps)`));
        const chips = document.createElement("div");
        chips.className = "term-chips";
        for (const t of (ct.craft_lookup_terms || [])) {{
          const c = document.createElement("span");
          c.className = "term-chip";
          c.textContent = String(t);
          chips.appendChild(c);
        }}
        tel.appendChild(d);
        tel.appendChild(chips);
      }}
      if (res.published_episode && res.published_episode.ok) {{
        showAlert(`Auto-Pilot published ${{res.published_episode.drive_rel_path}} to Google Drive!`, "success");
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
      const offerVerbatim = err.code === "CRAFT_LOOKUP_UNAVAILABLE" || err.code === "AGY_UNAVAILABLE" || err.code === "AGY_TIMEOUT";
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
      const res = await apiFetch(chApi("/reroll-clip"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          draft: kcState.draft,
          clip_index: clipIndex,
          num_frames: targetClip ? targetClip.num_frames : undefined,
          level2_enabled: kcState.level2Enabled,
          backend: kcState.backend,
        }}),
      }});
      kcState.draft = res.draft;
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
      if (kcState.draft) kcState.draft.episode_mode = kcState.episodeMode;
      renderChannelIdentityAndSettings();
      updateKcComposerButtons();
    }});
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

  document.querySelectorAll("#kcProfileGrid .profile-card").forEach((card) => {{
    card.addEventListener("click", async () => {{
      const pid = card.dataset.profile;
      applyKcProfileUI(pid);
      try {{
        await apiFetch(chApi("/settings"), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ profile_id: pid, strict: false }}),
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
  $("kcGenerateBtn").addEventListener("click", compileKcEpisode);
  $("kcResetDraftBtn").addEventListener("click", () => {{
    kcState.draft = null;
    kcState.attachingClipIndex = null;
    renderKcDraft();
  }});
  $("kcPublishBtn").addEventListener("click", async () => {{
    if (!kcState.draft) return;
    $("kcPublishBtn").disabled = true;
    try {{
      syncDraftPromptsForProfile(kcState.profileId);
      const res = await apiFetch(chApi("/episodes/publish"), {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ episode: kcState.draft }}),
      }});
      const p = KC_PROFILES[kcState.profileId] || KC_PROFILES.realism_30step;
      showAlert(`Published ${{res.drive_rel_path}} (${{res.verified_assets_count}} Drive assets verified). Ready for ${{p.notebookName}}!`, "success");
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

  // Inspect post-OAuth query notices & optional workspace deep link
  const qs = new URLSearchParams(window.location.search);
  if (qs.get("auth_notice") === "connected") {{
    showAlert("Connected to Google Drive successfully.", "success");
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
    if (wsParam === "channels" || wsParam === "knightcore") {{
      setStudioWorkspace("knightcore");
      return;
    }}
    apiFetch(chApi("")).then((ch) => {{
      if (ch && ch.channel_id) kcState.channelId = ch.channel_id;
      if (ch && ch.channel_manifest) {{
        kcState.displayTitle = ch.channel_manifest.display_title || kcState.displayTitle;
        kcState.styleBibleVersion = (ch.channel_manifest.style_bible && ch.channel_manifest.style_bible.version) || "5.0.0-aesthetic-profile";
        renderChannelIdentityAndSettings();
      }}
      if (ch && ch.sticky_render_profile && ch.sticky_render_profile.profile_id) {{
        applyKcProfileUI(ch.sticky_render_profile.profile_id);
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


class FilmsLocalServer:
    """
    Loopback-only (`127.0.0.1`) multi-threaded HTTP server enforcing:
      - Strict `Host` & `Origin` validation (`HTTP 403` on cross-origin)
      - 256-bit bootstrap token -> `HttpOnly; SameSite=Strict` session cookie + CSRF header
      - Zero wildcard CORS, zero OAuth secret leakage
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
        ortho_generator_fn: Optional[Callable[[str, Sequence[str], str], bytes]] = None,
        agy_runner_fn: Optional[Callable[..., Any]] = None,
        qwen_client_fn: Optional[Callable[..., Any]] = None,
        colab_worker_fn: Optional[Callable[..., None]] = None,
    ) -> None:
        self.env: Optional[Dict[str, str]] = dict(env) if env is not None else None
        self.auth_manager = auth_manager or FilmsAuthManager(config=config, env=self.env)
        self.drive_client = drive_client or FilmsDriveClient(self.auth_manager, env=self.env)
        self.ortho_store = OrthoPreviewStagingStore()
        self._ortho_generator_fn = ortho_generator_fn
        self._agy_runner_fn = agy_runner_fn
        self._qwen_client_fn = qwen_client_fn
        self._colab_worker_fn = colab_worker_fn
        self._channel_store: Any = None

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

    def _get_channel_store(self) -> Any:
        if self._channel_store is None:
            from platodoom.channels import ChannelDriveStore

            self._channel_store = ChannelDriveStore(self.drive_client)
        return self._channel_store

    def get_status_payload(self, *, reused: bool = False, browser_opened: bool = False) -> Dict[str, Any]:
        refs_root_name = self.drive_client.get_configured_refs_root_name()
        cached_folders = self.drive_client.get_cached_folders_summary(refs_root_name)
        headless = is_headless_environment(self.env)
        return {
            "ok": True,
            "running": self.is_running,
            "reused": bool(reused),
            "host": "127.0.0.1",
            "port": int(self.port),
            "base_url": self.base_url,
            "launch_url": self.launch_url,
            "browser_opened": bool(browser_opened),
            "headless": bool(headless),
            "ssh_forwarding_hint": f"ssh -L {int(self.port)}:127.0.0.1:{int(self.port)} <user@host>",
            "auth": self.auth_manager.get_public_auth_status(),
            "gemini": get_public_gemini_status(config=self.auth_manager._config_override, env=self.env),
            "modes": list_films_modes(env=self.env),
            "channels": ["knightcore"],
            "episode_engine_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
            "refs_root_name": refs_root_name,
            "root_web_link": (cached_folders or {}).get("root_web_link"),
            "default_conflict_policy": self.drive_client.get_default_conflict_policy(),
        }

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
                        self._send_redirect("/", set_cookie=True)
                        return

                    # 2. OAuth 2.0 RFC 8252 Loopback Callback
                    if method == "GET" and route == "/auth/callback":
                        if not self._guard_host():
                            return
                        res = owner.auth_manager.complete_oauth_callback(query)
                        if res.get("cancelled"):
                            self._send_redirect("/?auth_notice=cancelled", set_cookie=owner._has_valid_session_cookie(self.headers.get("Cookie")))
                            return
                        # Ensure folders are ready immediately post-consent (<= 5 HTTPS roundtrips total)
                        try:
                            owner.drive_client.ensure_reference_folders()
                        except Exception:
                            pass
                        self._send_redirect("/?auth_notice=connected", set_cookie=True)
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
                            self._send_json(200, owner.get_status_payload())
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
                                body.get("conflict_policy") or owner.drive_client.get_default_conflict_policy()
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
                            # Upload ONLY the generated 1024x1024 frontal PNG to Drive `people/`.
                            # If conflict_policy=="ask" raises 409 DUPLICATE_CONFLICT, staged preview stays intact!
                            upload_res = owner.drive_client.upload_reference_image(
                                category="people",
                                filename=target_filename,
                                data=png_bytes,
                                conflict_policy=conflict_policy,
                            )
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
                            )
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/auth/signout":
                            body = self._read_json_body()
                            owner.drive_client.thumbnail_cache.clear()
                            res = owner.auth_manager.sign_out(revoke_remote=bool(body.get("revoke_remote", False)))
                            self._send_json(200, res)
                            return

                        if method == "POST" and route == "/api/config/refs-root":
                            body = self._read_json_body()
                            new_name = owner.drive_client.set_configured_refs_root_name(
                                str(body.get("refs_root_name") or "")
                            )
                            folders = None
                            if owner.auth_manager.get_public_auth_status().get("authenticated"):
                                folders = owner.drive_client.ensure_reference_folders(new_name)
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "refs_root_name": new_name,
                                    "root_web_link": (folders or {}).get("root_web_link"),
                                },
                            )
                            return

                        if method == "GET" and route == "/api/files":
                            cat_q = query.get("category") or None
                            inc_vids = str(query.get("include_videos") or "").strip().lower() in ("1", "true", "yes")
                            inc_subs = str(query.get("include_asset_subfolders") or "").strip().lower() in ("1", "true", "yes")
                            res = owner.drive_client.list_category_references(
                                category=cat_q,
                                include_videos=inc_vids,
                                include_asset_subfolders=inc_subs,
                            )
                            self._send_json(200, res)
                            return

                        if method == "POST" and route in ("/api/files/upload", "/api/references/upload"):
                            ctype = str(self.headers.get("Content-Type") or "")
                            hdr_cat = str(self.headers.get("X-Platodoom-Category") or query.get("category") or "").strip().lower()
                            max_body = (
                                MAX_VIDEO_UPLOAD_BODY_BYTES
                                if (hdr_cat == "videos" or ctype.lower().startswith("multipart/form-data"))
                                else MAX_UPLOAD_BODY_BYTES
                            )
                            raw_body = self._read_bounded_body(max_body)
                            as_is_raw: Optional[str] = None
                            subfolder_raw: Optional[str] = None
                            if ctype.lower().startswith("multipart/form-data"):
                                fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                if uploaded is None:
                                    raise FilmsValidationError("MISSING_FILE", "No file part provided in multipart upload.")
                                filename, file_bytes = uploaded
                                category = str(fields.get("category") or "people").strip().lower()
                                conflict_policy = fields.get("conflict_policy") or owner.drive_client.get_default_conflict_policy()
                                as_is_raw = fields.get("as_is") or fields.get("upload_as_is")
                                subfolder_raw = (
                                    fields.get("subfolder")
                                    or fields.get("asset_subfolder")
                                    or self.headers.get("X-Platodoom-Subfolder")
                                    or query.get("subfolder")
                                )
                            else:
                                category = str(self.headers.get("X-Platodoom-Category") or query.get("category") or "people").strip().lower()
                                raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "upload.png")
                                filename = urllib.parse.unquote(raw_fname)
                                conflict_policy = str(
                                    self.headers.get("X-Platodoom-Conflict-Policy")
                                    or query.get("conflict_policy")
                                    or owner.drive_client.get_default_conflict_policy()
                                )
                                as_is_raw = self.headers.get("X-Platodoom-Upload-As-Is") or query.get("as_is")
                                subfolder_raw = self.headers.get("X-Platodoom-Subfolder") or query.get("subfolder")
                                file_bytes = raw_body

                            if category == "videos":
                                res = owner.drive_client.upload_reference_video(
                                    filename=filename,
                                    data=file_bytes,
                                    conflict_policy=conflict_policy,
                                )
                            else:
                                if category == "people" and as_is_raw is not None and str(as_is_raw).strip().lower() in ("false", "0", "no"):
                                    raise FilmsValidationError(
                                        "ORTHO_APPROVAL_REQUIRED",
                                        "Raw people upload blocked when 'Just upload this reference as-is' is OFF. "
                                        "Use /api/ortho/preview and /api/ortho/approve, or enable 'Just upload this reference as-is'.",
                                        status_code=400,
                                    )
                                res = owner.drive_client.upload_reference_image(
                                    category=category,
                                    filename=filename,
                                    data=file_bytes,
                                    conflict_policy=conflict_policy,
                                    subfolder=subfolder_raw,
                                )
                            self._send_json(200, res)
                            return

                        thumb_m = re.fullmatch(r"/api/files/([^/]+)/thumbnail", route)
                        if method == "GET" and thumb_m:
                            fid = urllib.parse.unquote(thumb_m.group(1))
                            raw_img, mime = owner.drive_client.get_file_thumbnail(fid, modified_time=query.get("v", ""))
                            self._send_bytes(
                                200,
                                raw_img,
                                content_type=mime,
                                extra_headers={"Cache-Control": "private, max-age=300"},
                            )
                            return

                        move_m = re.fullmatch(r"/api/files/([^/]+)/move", route)
                        if method == "POST" and move_m:
                            fid = urllib.parse.unquote(move_m.group(1))
                            body = self._read_json_body()
                            res = owner.drive_client.move_reference_category(
                                fid,
                                str(body.get("target_category") or ""),
                                conflict_policy=str(body.get("conflict_policy") or owner.drive_client.get_default_conflict_policy()),
                                target_subfolder=body.get("target_subfolder") or body.get("subfolder"),
                            )
                            self._send_json(200, res)
                            return

                        del_m = re.fullmatch(r"/api/files/([^/]+)(?:/trash)?", route)
                        if (method == "DELETE" or (method == "POST" and route.endswith("/trash"))) and del_m:
                            fid = urllib.parse.unquote(del_m.group(1))
                            res = owner.drive_client.trash_reference_file(fid)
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
                                MAX_AUDIO_UPLOAD_BODY_BYTES,
                                SEED_AUTO_ASSET_BINDING_MAP,
                                apply_seed_bank_action,
                                build_default_channel_manifest,
                                draw_random_seed,
                                get_active_channel_id,
                                get_channel_preferences,
                                list_render_profiles,
                                randomize_pool_subset,
                                save_channel_preferences,
                                set_active_channel_id,
                                validate_channel_id,
                            )

                            cid = validate_channel_id(urllib.parse.unquote(ch_route_m.group(1)))
                            subpath = (ch_route_m.group(2) or "").strip("/")

                            if method == "GET" and subpath == "":
                                from platodoom.episode_compiler import get_compiler_capabilities

                                set_active_channel_id(cid, env=owner.env)
                                caps = get_compiler_capabilities(env=owner.env)
                                authed = bool(owner.auth_manager.get_public_auth_status().get("authenticated"))
                                if authed:
                                    store = owner._get_channel_store()
                                    payload = store.list_channel_assets(cid, env=owner.env)
                                    payload["authenticated"] = True
                                    payload["compiler_capabilities"] = caps
                                    self._send_json(200, payload)
                                else:
                                    prefs = get_channel_preferences(cid, env=owner.env)
                                    default_manifest = build_default_channel_manifest(cid, env=owner.env)
                                    listing = owner._get_channel_store().list_channels(env=owner.env)
                                    self._send_json(
                                        200,
                                        {
                                            "ok": True,
                                            "authenticated": False,
                                            "channel_id": cid,
                                            "active_channel_id": listing["active_channel_id"],
                                            "channels": listing["channels"],
                                            "channel_manifest": default_manifest,
                                            "seed_bank": prefs["seed_bank"],
                                            "sticky_render_profile": prefs["sticky_render_profile"],
                                            "render_profiles": list_render_profiles(),
                                            "preferences": prefs,
                                            "people": [],
                                            "assets": [],
                                            "asset_subfolders": {"props": [], "weapons": [], "vehicles": []},
                                            "seed_auto_asset_binding_map": dict(SEED_AUTO_ASSET_BINDING_MAP),
                                            "sets": [],
                                            "music": [],
                                            "episodes": [],
                                            "compiler_capabilities": caps,
                                        },
                                    )
                                return

                            if method == "POST" and subpath == "seeds":
                                body = self._read_json_body()
                                action = str(body.get("action") or "").strip().lower()
                                authed = bool(owner.auth_manager.get_public_auth_status().get("authenticated"))
                                ch_manifest = None
                                if authed:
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
                                drive_synced = False
                                if authed and ch_manifest is not None:
                                    ch_manifest["seed_bank"] = updated_seeds
                                    owner._get_channel_store().write_channel_manifest(cid, ch_manifest)
                                    drive_synced = True
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "seed_bank": updated_seeds,
                                        "drive_synced": drive_synced,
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
                                elif owner.auth_manager.get_public_auth_status().get("authenticated"):
                                    if kind == "knight":
                                        people_res = owner.drive_client.list_category_references(category="people")
                                        items_pool = list((people_res.get("categories") or {}).get("people") or [])
                                    else:
                                        items_pool = list(
                                            owner._get_channel_store()
                                            .list_channel_assets(cid, env=owner.env)
                                            .get("sets")
                                            or []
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
                                drive_synced = False
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if owner.auth_manager.get_public_auth_status().get("authenticated"):
                                    store = owner._get_channel_store()
                                    ch_bundle = store.read_or_init_channel_manifest(cid, env=owner.env)
                                    ch_manifest = dict(ch_bundle["manifest"])
                                    srp = prefs["sticky_render_profile"]
                                    ch_manifest["display_title"] = prefs["display_title"]
                                    ch_manifest["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                                    ch_manifest["dialogue_mode"] = prefs["dialogue_mode"]
                                    ch_manifest["music_mode"] = prefs["music_mode"]
                                    ch_manifest["episode_mode"] = prefs["episode_mode"]
                                    sb = dict(ch_manifest.get("style_bible") or {})
                                    sb["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                                    sb["dialogue_mode"] = prefs["dialogue_mode"]
                                    sb["music_mode"] = prefs["music_mode"]
                                    sb["episode_mode"] = prefs["episode_mode"]
                                    ch_manifest["style_bible"] = sb
                                    ch_manifest["sticky_render_profile"] = {
                                        "profile_id": srp["profile_id"],
                                        "workflow_mode": srp["workflow_mode"],
                                        "use_realism_lora": srp["use_realism_lora"],
                                        "realism_lora_strength": srp["realism_lora_strength"],
                                        "realism_trigger_token": srp.get("realism_trigger_token", ""),
                                    }
                                    ch_manifest["default_clip_count"] = prefs["default_clip_count"]
                                    store.write_channel_manifest(cid, ch_manifest)
                                    drive_synced = True
                                self._send_json(
                                    200,
                                    {
                                        "ok": True,
                                        "channel_id": cid,
                                        "active_channel_id": get_active_channel_id(env=owner.env),
                                        "channel_manifest": ch_manifest,
                                        "sticky_render_profile": prefs["sticky_render_profile"],
                                        "preferences": prefs,
                                        "drive_synced": drive_synced,
                                    },
                                )
                                return

                            if method == "POST" and subpath == "sets/upload":
                                ctype = str(self.headers.get("Content-Type") or "")
                                raw_body = self._read_bounded_body(MAX_UPLOAD_BODY_BYTES)
                                if ctype.lower().startswith("multipart/form-data"):
                                    fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                    if uploaded is None:
                                        raise FilmsValidationError("MISSING_FILE", "No set image file provided.")
                                    filename, file_bytes = uploaded
                                    conflict_policy = fields.get("conflict_policy") or owner.drive_client.get_default_conflict_policy()
                                else:
                                    raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "set.png")
                                    filename = urllib.parse.unquote(raw_fname)
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner.drive_client.get_default_conflict_policy()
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

                            if method == "POST" and subpath == "music/upload":
                                ctype = str(self.headers.get("Content-Type") or "")
                                raw_body = self._read_bounded_body(MAX_AUDIO_UPLOAD_BODY_BYTES)
                                if ctype.lower().startswith("multipart/form-data"):
                                    fields, uploaded = _parse_multipart_form_data(ctype, raw_body)
                                    if uploaded is None:
                                        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "No audio file provided.")
                                    filename, file_bytes = uploaded
                                    conflict_policy = fields.get("conflict_policy") or owner.drive_client.get_default_conflict_policy()
                                else:
                                    raw_fname = str(self.headers.get("X-Platodoom-Filename") or query.get("filename") or "track.mp3")
                                    filename = urllib.parse.unquote(raw_fname)
                                    conflict_policy = str(
                                        self.headers.get("X-Platodoom-Conflict-Policy")
                                        or query.get("conflict_policy")
                                        or owner.drive_client.get_default_conflict_policy()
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
                            if method == "GET" and ch_media_m:
                                fid = urllib.parse.unquote(ch_media_m.group(1))
                                raw_media, mime = owner._get_channel_store().get_media_bytes(fid)
                                self._send_bytes(
                                    200,
                                    raw_media,
                                    content_type=mime,
                                    extra_headers={"Cache-Control": "private, max-age=300"},
                                )
                                return

                            ch_del_m = re.fullmatch(r"assets/([^/]+)(?:/trash)?", subpath)
                            if (method == "DELETE" or (method == "POST" and subpath.endswith("/trash"))) and ch_del_m:
                                fid = urllib.parse.unquote(ch_del_m.group(1))
                                res = owner._get_channel_store().delete_channel_asset(fid)
                                self._send_json(200, res)
                                return

                            if method == "POST" and subpath == "compile":
                                from platodoom.episode_compiler import compile_episode_prompts

                                body = dict(self._read_json_body())
                                body["channel_id"] = cid
                                authed = bool(owner.auth_manager.get_public_auth_status().get("authenticated"))
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if authed:
                                    try:
                                        ch_manifest = owner._get_channel_store().read_or_init_channel_manifest(
                                            cid, env=owner.env
                                        )["manifest"]
                                    except Exception:
                                        pass
                                    if "items" not in body and "assets" not in body:
                                        try:
                                            prefs_curr = get_channel_preferences(cid, env=owner.env)
                                            excl_items = set(prefs_curr.get("excluded_item_ids") or [])
                                            alist = owner.drive_client.list_category_references(
                                                category="assets",
                                                include_asset_subfolders=True,
                                            )
                                            raw_assets = list((alist.get("categories") or {}).get("assets") or [])
                                            sub_map = alist.get("asset_subfolders") if isinstance(alist.get("asset_subfolders"), dict) else {}
                                            seen_aids = {str(a.get("id") or "") for a in raw_assets if isinstance(a, dict)}
                                            for sub_list in sub_map.values():
                                                for a in (sub_list or []):
                                                    aid = str(a.get("id") or "") if isinstance(a, dict) else ""
                                                    if aid and aid not in seen_aids:
                                                        seen_aids.add(aid)
                                                        raw_assets.append(a)
                                            # Catalog items default to selected=False so they only attach when explicitly @mentioned or pinned
                                            body["items"] = [
                                                {**a, "selected": False}
                                                for a in raw_assets
                                                if isinstance(a, dict) and str(a.get("id") or "") not in excl_items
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
                                from platodoom.episode_compiler import reroll_single_clip

                                body = dict(self._read_json_body())
                                ch_manifest = build_default_channel_manifest(cid, env=owner.env)
                                if owner.auth_manager.get_public_auth_status().get("authenticated"):
                                    try:
                                        ch_manifest = owner._get_channel_store().read_or_init_channel_manifest(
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
                                            alist = owner.drive_client.list_category_references(category="assets")
                                            raw_assets = list((alist.get("categories") or {}).get("assets") or [])
                                            body["items"] = [
                                                {**a, "selected": False}
                                                for a in raw_assets
                                                if isinstance(a, dict) and str(a.get("id") or "") not in excl_items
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
                                body = self._read_json_body()
                                manifest_obj = body.get("episode") or body.get("draft") or body
                                res = owner._get_channel_store().publish_episode_manifest(cid, manifest_obj)
                                self._send_json(200, res)
                                return

                            if method == "GET" and subpath == "episodes":
                                episodes = owner._get_channel_store().list_episodes(cid)
                                self._send_json(
                                    200,
                                    {"ok": True, "channel_id": cid, "episodes": episodes},
                                )
                                return

                            if method == "POST" and subpath == "colab/launch":
                                from platodoom.films_colab import launch_episode_on_colab

                                body = dict(self._read_json_body())
                                res = launch_episode_on_colab(
                                    owner._get_channel_store(),
                                    cid,
                                    mode=str(body.get("mode") or "open_tab"),
                                    episode_id=body.get("episode_id"),
                                    manifest=body.get("episode") or body.get("draft"),
                                    render_profile=body.get("render_profile") or body.get("profile_id"),
                                    reroll_clip=int(body.get("reroll_clip") or 0),
                                    publish_first=bool(body.get("publish_first", True)),
                                    headless=bool(body.get("headless", False)),
                                    env=owner.env,
                                    worker_fn=owner._colab_worker_fn,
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

                        if method == "POST" and route == "/api/server/stop":
                            self._send_json(200, {"ok": True, "stopping": True})
                            threading.Thread(target=owner.stop, name="platodoom-films-stop", daemon=True).start()
                            return

                        self._send_json(404, {"ok": False, "code": "NOT_FOUND", "message": f"Unknown API endpoint: {route}"})
                        return

                    self._send_json(404, {"ok": False, "code": "NOT_FOUND", "message": f"Not found: {route}"})
                except FilmsError as exc:
                    if route == "/auth/callback":
                        self._send_json(exc.status_code, exc.to_payload())
                    else:
                        self._send_json(exc.status_code, exc.to_payload())
                except Exception as exc:
                    logger.exception("Unhandled /films request error on %s %s", method, route)
                    self._send_json(
                        500,
                        {"ok": False, "code": "INTERNAL_ERROR", "message": f"Unexpected server error: {exc}"},
                    )

            def do_GET(self) -> None:
                self._dispatch("GET")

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
) -> Dict[str, Any]:
    """
    Idempotently starts (or reuses) the per-process loopback `/films` GUI server
    on `127.0.0.1:<port>` and optionally launches the system browser.
    """
    global _ACTIVE_SERVER
    with _SERVER_LOCK:
        if _ACTIVE_SERVER is not None and _ACTIVE_SERVER.is_running:
            if port == 0 or int(port) == int(_ACTIVE_SERVER.port):
                opened = open_browser_non_blocking(_ACTIVE_SERVER.launch_url, env=env) if open_browser else False
                return _ACTIVE_SERVER.get_status_payload(reused=True, browser_opened=opened)
            # Explicit different port requested: cleanly replace running server
            _ACTIVE_SERVER.stop()
            _ACTIVE_SERVER = None

        srv = FilmsLocalServer(port=port, config=config, env=env)
        srv.start()
        _ACTIVE_SERVER = srv
        opened = open_browser_non_blocking(srv.launch_url, env=env) if open_browser else False
        return srv.get_status_payload(reused=False, browser_opened=opened)


def get_films_status(
    *,
    config: Optional[Dict[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Returns live `/films` server status, redacted Google Auth state, and Drive folder info."""
    with _SERVER_LOCK:
        if _ACTIVE_SERVER is not None and _ACTIVE_SERVER.is_running:
            return _ACTIVE_SERVER.get_status_payload(reused=True, browser_opened=False)

    auth_mgr = FilmsAuthManager(config=config, env=env)
    drive_cli = FilmsDriveClient(auth_mgr, env=env)
    refs_root_name = drive_cli.get_configured_refs_root_name()
    cached = drive_cli.get_cached_folders_summary(refs_root_name)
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
        "auth": auth_mgr.get_public_auth_status(),
        "gemini": get_public_gemini_status(config=config, env=env),
        "modes": list_films_modes(env=env),
        "refs_root_name": refs_root_name,
        "root_web_link": (cached or {}).get("root_web_link"),
        "default_conflict_policy": drive_cli.get_default_conflict_policy(),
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
    """Formats a crisp terminal summary of `/films` server & Google Auth state."""
    auth = status.get("auth") if isinstance(status.get("auth"), Mapping) else {}
    running = bool(status.get("running"))
    auth_line = (
        f"Signed in as {auth.get('user_email') or 'Google Drive user'}"
        if auth.get("authenticated")
        else (
            "Not signed in (click Sign in with Google in GUI)"
            if auth.get("oauth_client_configured")
            else "OAuth client setup required (guided drawer in GUI)"
        )
    )
    lines = ["PLATODOOM // FILMS Reference Studio:"]
    if running:
        state_lbl = "Running (reused)" if status.get("reused") else "Running"
        lines.append(f"  Server      : {state_lbl} on 127.0.0.1:{status.get('port')}")
        lines.append(f"  Studio URL  : {status.get('launch_url')}")
        if status.get("headless") or not status.get("browser_opened"):
            if status.get("ssh_forwarding_hint"):
                lines.append(f"  SSH Forward : {status.get('ssh_forwarding_hint')}")
    else:
        lines.append("  Server      : Stopped (run `/films` or `platodoom films` to launch)")
    lines.append(f"  Google Auth : {auth_line}")
    gemini = status.get("gemini") if isinstance(status.get("gemini"), Mapping) else {}
    if gemini:
        gem_line = (
            f"Configured ({gemini.get('source') or 'config'}, {gemini.get('masked_preview') or '***'})"
            if gemini.get("configured")
            else "Not configured (set GEMINI_API_KEY or use 'Just upload this reference as-is')"
        )
        lines.append(f"  Gemini Ortho: {gem_line}")
    root_desc = str(status.get("refs_root_name") or DEFAULT_REFS_ROOT_NAME)
    if status.get("root_web_link"):
        root_desc = f"{root_desc} ({status.get('root_web_link')})"
    lines.append(f"  Drive Refs  : {root_desc} [people / scenes / assets / videos]")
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
    Top-level `platodoom films [open|status|stop|modes|swap <mode>] [--port <n>] [--no-open] [--json]` entrypoint.
    """
    tokens = list(argv or [])
    action = "open"
    swap_mode_arg: Optional[str] = None
    eff_port = int(port or 0)
    eff_no_open = bool(no_open)
    eff_json = bool(as_json)

    idx = 0
    while idx < len(tokens):
        tok = str(tokens[idx]).strip()
        low = tok.lower()
        if low in ("open", "status", "stop"):
            action = low
        elif low in ("modes", "list"):
            action = "modes"
        elif low == "swap":
            action = "swap"
            if idx + 1 < len(tokens) and not str(tokens[idx + 1]).strip().startswith("-"):
                swap_mode_arg = str(tokens[idx + 1]).strip()
                idx += 1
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
        elif action == "swap" and swap_mode_arg is None and not tok.startswith("-"):
            swap_mode_arg = tok
        idx += 1

    if action == "modes":
        modes = list_films_modes(env=env)
        if eff_json:
            print(json.dumps({"ok": True, "modes": modes}, indent=2))
        else:
            print(format_films_modes_text(modes))
        return 0

    if action == "swap":
        try:
            resolved = resolve_films_swap_mode(swap_mode_arg or "", env=env)
        except FilmsError as exc:
            if eff_json:
                print(json.dumps(exc.to_payload(), indent=2))
            else:
                print(f"[platodoom films error] {exc.message}", file=sys.stderr)
            return 1
        opened = (
            open_browser_non_blocking(str(resolved["open_target"]), env=env)
            if not eff_no_open
            else False
        )
        resolved["browser_opened"] = bool(opened)
        if eff_json:
            print(json.dumps(resolved, indent=2))
        else:
            print(format_films_swap_dispatch_text(resolved))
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

    try:
        st = ensure_films_server(port=eff_port, open_browser=not eff_no_open, config=config, env=env)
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
