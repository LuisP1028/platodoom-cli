"""
5-Level Hierarchical Configuration Store, Session Slug Partitioning, and Mode-Aware Atomic Persistence for platodoom.
Document ID: platodoom_config_857_v1
Authoring Agent: storage-implementer
Governing Standards: refined_specification_857 (FR-1.2, FR-1.3, FR-2.1.2, FR-5.4, AC-1, AC-3, AC-4) & RULE[user_global]
"""

from __future__ import annotations

import copy
import json
import logging
import os
import re
import secrets
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

logger = logging.getLogger("platodoom.config")

DEFAULT_GCP_PROJECT_ID: str = "986841091516"

VALID_COLAB_LAUNCH_MODES: Tuple[str, ...] = ("ask", "manual", "background")


def normalize_colab_launch_mode(
    raw: Any,
    *,
    default: str = "ask",
    allow_none: bool = False,
) -> Optional[str]:
    """Normalizes colab.launch_mode into {'ask', 'manual', 'background'} and fails fast on unknown values."""
    if raw is None:
        return None if allow_none else default
    cleaned = str(raw).strip().lower()
    if not cleaned:
        return None if allow_none else default
    if cleaned in ("ask", "prompt", "interactive"):
        return "ask"
    if cleaned in ("manual", "browser", "manual-colab", "manual_colab"):
        return "manual"
    if cleaned in ("background", "headless", "selenium", "auto", "background-colab", "background_colab"):
        return "background"
    raise ValueError(
        f"Invalid colab launch mode {raw!r}. Valid values: ask, manual, background."
    )


DEFAULT_USER_CONFIG_SCHEMA: Dict[str, Any] = {
    "version": 1,
    "default_model": "qwen3.8-27b",
    "default_gpu": "auto",
    "default_engine": "auto",
    "default_stack": None,
    "default_access": "confirm-writes",
    "default_backend": "colab",
    "colab": {
        "launch_mode": "ask",
        "max_concurrent_sessions": 1,
        "subscription_tier": "pro_plus",
        "keepalive_interval_sec": 20,
    },
    "storage": {
        "cache_backend": "hf_hub",
        "gcs_bucket": None,
        "gcs_project_id": DEFAULT_GCP_PROJECT_ID,
        "gcs_credentials_path": None,
        "gcs_models_prefix": "models/",
        "gdrive_models_dir": "/content/drive/MyDrive/platodoom_models",
    },
    "response_cache": {
        "enabled": True,
        "ttl_seconds": 604800,
        "cache_nondeterministic": False,
    },
    "vision": {
        "default_detail_tier": "medium",
        "active_image_budget": 4,
        "max_images_per_turn": 6,
        "max_request_image_b64_bytes": 2097152,
        "max_input_file_bytes": 52428800,
        "attachment_cache_ttl_sec": 86400,
    },
    "auth": {
        "hf_token_env": "PLATODOOM_HF_TOKEN",
        "hf_token": None,
        "ngrok_authtoken": None,
        "tunnel_provider": "ngrok",
        "google_token_path": "~/.mcp-colab/token.json",
        "google_credentials_path": "~/.mcp-colab/credentials.json",
    },
    "onboarding": {
        "completed": False,
        "skipped": False,
    },
    "films": {
        "refs_root_name": "PLATODOOM_FILMS_REFS",
        "default_conflict_policy": "unique_suffix",
        "oauth_client_id": None,
        "oauth_client_secret": None,
        "oauth_credentials_path": None,
        "gemini_api_key": None,
        "active_channel_id": "knightcore",
        "channels": {
            "knightcore": {
                "channel_kind": "ref2va",
                "display_title": "knightcore — Candid Late-Night Physical Comedy",
                "aesthetic_vibe": None,
                "aspect_ratio": "9:16",
                "dialogue_mode": "non_verbal_only",
                "music_mode": "external_bed_only",
                "episode_mode": "multi_scenario_montage",
                "render_profile": "realism_30step",
                "default_visual_style": None,
                "base_steps": 30,
                "compiler_backend": "auto",
                "default_clip_count": 6,
                "watermark_enabled": True,
                "autopilot": False,
                "target_knight_count": 2,
                "excluded_subject_ids": [],
                "excluded_set_ids": [],
                "excluded_item_ids": [],
                "last_random_seed_id": None,
                "seed_bank": None,
            },
            "character-swap": {
                "channel_kind": "character_swap",
                "display_title": "character-swap — Video-to-Video Character Swap (V1.5)",
                "render_profile": "swap_turbo_8step",
                "compiler_backend": "auto",
                "default_swap_style": "true_replace",
                "default_prompt_refiner": True,
                "default_sam_target": "person",
                "default_sam_selection": "largest",
                "default_sam_index": 0,
                "default_sam_expansion_px": 64,
                "default_sam_detect_threshold": 0.35,
                "default_sam_track_threshold": 0.50,
                "default_sam_recover_empty_frames": True,
                "default_resolution_cap": "768",
                "watermark_enabled": True,
            },
        },
    },
    "llm_providers": {
        "default_provider": "auto",
        "lane2_cli_concurrency": 2,
        "lane1_api_concurrency": 4,
        "capability_cache_ttl_sec": 300,
        "providers": {
            "hf_router": {
                "base_url": "https://router.huggingface.co/v1",
                "model_id": "Qwen/Qwen4-35B-A3B",
                "default_thinking": "high",
            },
            "anthropic": {
                "base_url": "https://api.anthropic.com/v1/messages",
                "api_key": None,
                "model_id": None,
                "default_thinking": "default",
            },
            "gemini": {
                "base_url": "https://generativelanguage.googleapis.com/v1beta/models",
                "model_id": "gemini-2.5-flash",
                "default_thinking": "default",
            },
            "openai_compat": {
                "preset": None,
                "base_url": None,
                "api_key": None,
                "model_id": None,
                "default_thinking": "default",
                "manual_wire_protocol": None,
            },
        },
    },
    "models": {
        "custom": {},
    },
    "batch": {
        "lease_ttl_sec": 900,
        "stale_lease_sec": 900,
        "heartbeat_interval_sec": 60,
        "max_transient_retries": 2,
        "session_soft_limit_sec": 36000,
        "nvme_min_free_gb": 15.0,
        "gemini_compiler_model": "gemini-2.5-flash",
        "archive_completed_after_hours": 48,
        "archive_retention_days": 30,
        "cron_headless": True,
        "cron_lock_path": "~/.platodoom/locks/batch_orchestrator.lock",
        "cron_log_dir": "~/.platodoom/logs/batch_runs",
    },
    "rsi": {
        "home": None,
        "mycastle_repo": None,
        "skills_repo": None,
    },
    "security": {
        "extra_denylist_globs": [],
        "redact_env_secrets": True,
    },
}

DEFAULT_PROJECT_CONFIG_TEMPLATE: Dict[str, Any] = {
    "model": "qwen3.8-27b",
    "gpu": "auto",
    "stack": None,
    "access": "confirm-writes",
    "workspace_roots": ["."],
    "skill_paths": [".platodoom/skills", ".agents/skills"],
    "mcp_config_paths": [".platodoom/mcp.json"],
}

_FORBIDDEN_PROJECT_SECRET_KEYS = {
    "auth",
    "bearer_token",
    "auth_token",
    "api_key",
    "tunnel_token",
    "hf_token",
    "ngrok_authtoken",
    "ngrok_token",
    "secret",
    "password",
    "credentials",
    "google_token_path",
    "google_credentials_path",
    "client_secret",
    "oauth_client_secret",
    "access_token",
    "refresh_token",
    "films_google_token_path",
    "gemini_api_key",
    "anthropic_api_key",
    "openai_api_key",
    "openrouter_api_key",
    "xai_api_key",
    "custom_api_key",
    "llm_api_key",
    "provider_api_key",
    "x_api_key",
    "x-api-key",
    "x-goog-api-key",
    "gcs_credentials_path",
    "gcs_service_account_json",
    "gcs_access_token",
    "private_key",
}


def _strip_forbidden_secret_keys_recursive(
    obj: Any,
    *,
    source_label: str = "",
    log_warnings: bool = False,
) -> Any:
    """Recursively strips any key in `_FORBIDDEN_PROJECT_SECRET_KEYS` at arbitrary nesting depth."""
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            key_str = str(k)
            if key_str.lower() in _FORBIDDEN_PROJECT_SECRET_KEYS:
                if log_warnings:
                    logger.warning("Ignoring secret key '%s' in project config %s", key_str, source_label)
                continue
            cleaned[k] = _strip_forbidden_secret_keys_recursive(
                v,
                source_label=source_label,
                log_warnings=log_warnings,
            )
        return cleaned
    if isinstance(obj, list):
        return [
            _strip_forbidden_secret_keys_recursive(
                item,
                source_label=source_label,
                log_warnings=log_warnings,
            )
            for item in obj
        ]
    return obj


def _dict_contains_secret_keys(obj: Any) -> bool:
    """Returns True iff any arbitrarily nested mapping contains a populated secret key."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_lower = str(k).lower()
            if key_lower in _FORBIDDEN_PROJECT_SECRET_KEYS:
                if isinstance(v, (dict, list)):
                    if _dict_contains_secret_keys(v):
                        return True
                elif isinstance(v, str):
                    if v.strip():
                        return True
                elif v:
                    return True
            elif isinstance(v, (dict, list)):
                if _dict_contains_secret_keys(v):
                    return True
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)) and _dict_contains_secret_keys(item):
                return True
    return False


def resolve_channel_compiler_backend(
    channel_cfg: Optional[Mapping[str, Any]],
    *,
    default: str = "auto",
) -> str:
    """Reads `compiler_backend`, gracefully falling back to legacy `default_compiler_backend`."""
    if isinstance(channel_cfg, Mapping):
        for key in ("compiler_backend", "default_compiler_backend"):
            raw = channel_cfg.get(key)
            if raw is not None and str(raw).strip():
                return str(raw).strip()
    return str(default or "auto").strip() or "auto"


def atomic_write_json(
    target_path: Path | str,
    data: Any,
    mode: Optional[int] = None,
) -> Path:
    """
    Write JSON payload atomically via same-directory temp file, fchmod, fsync, and os.replace.
    Automatically enforces 0o600 permissions for config.json, session.json, messages.json,
    and token-bearing endpoint registries (FR-4.1, FR-5.4).
    """
    resolved_target = Path(target_path).expanduser().resolve()
    resolved_target.parent.mkdir(parents=True, exist_ok=True)
    if (
        resolved_target.parent.name in (".platodoom", "sessions", "cache", "responses")
        or resolved_target.parent.parent.name in ("sessions", "responses", "cache")
    ):
        try:
            os.chmod(str(resolved_target.parent), 0o700)
        except OSError:
            pass
    serialized = json.dumps(
        data,
        indent=2,
        ensure_ascii=False,
        sort_keys=isinstance(data, dict),
    ) + "\n"
    if mode is not None:
        effective_mode = int(mode)
    elif (
        resolved_target.name
        in (
            "config.json",
            "endpoint.json",
            "colab_endpoint.json",
            "colab_qwen_endpoint.json",
            "session.json",
            "messages.json",
            "transcript.jsonl",
            "audit.jsonl",
            "films_google_token.json",
            "films_drive_folders.json",
            "gcs_credentials.json",
        )
        or _dict_contains_secret_keys(data)
    ):
        effective_mode = 0o600
    else:
        effective_mode = 0o644

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{resolved_target.name}.",
        suffix=f".{os.getpid()}.{threading.get_ident()}.tmp",
        dir=str(resolved_target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, effective_mode)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(resolved_target))
        try:
            os.chmod(str(resolved_target), effective_mode)
        except OSError:
            pass
        if hasattr(os, "O_RDONLY"):
            dir_fd: Optional[int] = None
            try:
                dir_fd = os.open(str(resolved_target.parent), os.O_RDONLY)
                os.fsync(dir_fd)
            except OSError:
                pass
            finally:
                if dir_fd is not None:
                    try:
                        os.close(dir_fd)
                    except OSError:
                        pass
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return resolved_target


def _deep_merge_dicts(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge_dicts(merged[k], v)
        else:
            merged[k] = copy.deepcopy(v)
    return merged


def resolve_platodoom_home(env: Optional[Mapping[str, str]] = None) -> Path:
    """Resolves the active platodoom home directory (~/.platodoom or PLATODOOM_CONFIG_DIR / PLATODOOM_HOME)."""
    eff_env = env if env is not None else os.environ
    custom_dir = eff_env.get("PLATODOOM_CONFIG_DIR") or eff_env.get("PLATODOOM_HOME")
    if custom_dir and str(custom_dir).strip():
        return Path(str(custom_dir).strip()).expanduser().resolve()
    return (Path.home() / ".platodoom").resolve()


def resolve_user_platodoom_home(env: Optional[Mapping[str, str]] = None) -> Path:
    """Resolves the user-global PlatoDoom home (~/.platodoom), never collapsing to workspace-local .platodoom."""
    eff_env = env if env is not None else os.environ

    explicit_cfg = str(eff_env.get("PLATODOOM_CONFIG_DIR") or "").strip()
    if explicit_cfg:
        return Path(explicit_cfg).expanduser().resolve()

    explicit_home = str(eff_env.get("PLATODOOM_HOME") or "").strip()
    is_workspace_default = str(eff_env.get("PLATODOOM_HOME_IS_WORKSPACE") or "").strip() == "1"
    workspace_home_raw = str(eff_env.get("PLATODOOM_WORKSPACE_HOME") or "").strip()

    if explicit_home:
        home_path = Path(explicit_home).expanduser().resolve()
        workspace_matches = False
        if is_workspace_default:
            if not workspace_home_raw:
                workspace_matches = True
            else:
                try:
                    workspace_matches = home_path == Path(workspace_home_raw).expanduser().resolve()
                except OSError:
                    workspace_matches = True
        if not workspace_matches:
            return home_path

    user_home_override = str(eff_env.get("PLATODOOM_USER_HOME") or "").strip()
    if user_home_override:
        return Path(user_home_override).expanduser().resolve()

    return (Path.home() / ".platodoom").resolve()


def resolve_skills_root_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """
    Resolves PlatoDoom's standalone skills directory (~/.platodoom/skills/ by default).

    Honors explicit PLATODOOM_SKILLS_DIR, explicit PLATODOOM_CONFIG_DIR, or non-workspace
    PLATODOOM_HOME/PLATODOOM_USER_HOME, and NEVER falls back to repo-local .platodoom/skills/
    or foreign ~/.gemini/ directories.
    """
    eff_env = env if env is not None else os.environ
    explicit_skills = str(eff_env.get("PLATODOOM_SKILLS_DIR") or "").strip()
    if explicit_skills:
        return Path(explicit_skills).expanduser().resolve()
    return resolve_user_platodoom_home(env=eff_env) / "skills"


def resolve_user_config_path(env: Optional[Mapping[str, str]] = None) -> Path:
    """Resolves ~/.platodoom/config.json dynamically without hardcoded user paths."""
    return resolve_platodoom_home(env=env) / "config.json"


def resolve_sessions_root_dir(env: Optional[Dict[str, str]] = None) -> Path:
    """Resolves ~/.platodoom/sessions/ directory and enforces 0o700 permissions when created."""
    home_dir = resolve_platodoom_home(env=env)
    sessions_dir = home_dir / "sessions"
    try:
        home_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(home_dir), 0o700)
        sessions_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(sessions_dir), 0o700)
    except OSError:
        pass
    return sessions_dir


def resolve_session_state_dir(
    session_or_dir_slug: str,
    env: Optional[Dict[str, str]] = None,
) -> Path:
    """Resolves ~/.platodoom/sessions/<session_or_dir_slug>/ for isolated session or swarm state."""
    cleaned_slug = str(session_or_dir_slug or "").strip()
    if not cleaned_slug:
        raise ValueError("session_or_dir_slug must be non-empty.")
    return resolve_platodoom_home(env=env) / "sessions" / cleaned_slug


def resolve_response_cache_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """Resolves ~/.platodoom/cache/responses/ on user local disk and enforces 0o700 permissions (Spec 867)."""
    eff_env = dict(env) if env is not None else None
    home_dir = resolve_platodoom_home(env=eff_env)
    cache_root = home_dir / "cache"
    responses_dir = cache_root / "responses"
    try:
        home_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(home_dir), 0o700)
        cache_root.mkdir(parents=True, exist_ok=True)
        os.chmod(str(cache_root), 0o700)
        responses_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(responses_dir), 0o700)
    except OSError:
        pass
    return responses_dir


def resolve_vision_cache_dir(
    session_slug: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Resolves ~/.platodoom/cache/vision[/<session_slug>]/ and enforces 0o700 permissions (FS-025)."""
    eff_env = dict(env) if env is not None else None
    home_dir = resolve_platodoom_home(env=eff_env)
    cache_root = home_dir / "cache"
    vision_root = cache_root / "vision"
    target = vision_root
    if session_slug is not None and str(session_slug).strip():
        safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "_", str(session_slug).strip()).strip("._") or "default"
        target = vision_root / safe_slug
    try:
        for d in (home_dir, cache_root, vision_root, target):
            d.mkdir(parents=True, exist_ok=True)
            os.chmod(str(d), 0o700)
    except OSError:
        pass
    return target


def create_interactive_session_slug(session_id: Optional[str] = None) -> str:
    """Returns f'platodoom-chat-{session_id or secrets.token_hex(4)}' (FR-2.1.2)."""
    if session_id is not None and str(session_id).strip():
        cleaned = str(session_id).strip()
        if cleaned.startswith("platodoom-chat-"):
            return cleaned
        return f"platodoom-chat-{cleaned}"
    return f"platodoom-chat-{secrets.token_hex(4)}"


def parse_storage_uri(storage_uri: Optional[str]) -> Dict[str, Optional[str]]:
    """
    Parses a storage URI ('gs://<bucket>[/<prefix>]', 'gdrive://...', '/content/drive/...', 'hf://...', or bare bucket name)
    into normalized storage configuration fields.
    """
    if not storage_uri or not str(storage_uri).strip():
        return {}
    raw = str(storage_uri).strip()
    if raw.startswith("gs://"):
        without_scheme = raw[len("gs://") :].strip("/")
        if not without_scheme:
            return {"backend": "gcs", "cache_backend": "gcs", "gcs_bucket": None}
        parts = without_scheme.split("/", 1)
        bucket = parts[0].strip()
        prefix = (parts[1].strip("/") + "/") if len(parts) > 1 and parts[1].strip("/") else "models/"
        return {
            "backend": "gcs",
            "cache_backend": "gcs",
            "gcs_bucket": bucket,
            "gcs_models_prefix": prefix,
            "storage_uri": raw,
        }
    if raw.startswith("gdrive://"):
        gdrive_path = raw[len("gdrive://") :].strip()
        if not gdrive_path.startswith("/"):
            gdrive_path = f"/content/drive/MyDrive/{gdrive_path}"
        return {
            "backend": "gdrive",
            "cache_backend": "gdrive",
            "gdrive_models_dir": gdrive_path,
            "storage_uri": raw,
        }
    if raw.startswith("/content/drive/") or "MyDrive" in raw:
        return {
            "backend": "gdrive",
            "cache_backend": "gdrive",
            "gdrive_models_dir": raw,
            "storage_uri": raw,
        }
    if raw.startswith("hf://") or raw == "hf_hub":
        repo_id = raw[len("hf://") :].strip("/") if raw.startswith("hf://") else None
        return {
            "backend": "hf_hub",
            "cache_backend": "hf_hub",
            "hf_repo_id": repo_id,
            "storage_uri": raw,
        }
    if re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]", raw):
        return {
            "backend": "gcs",
            "cache_backend": "gcs",
            "gcs_bucket": raw,
            "gcs_models_prefix": "models/",
            "storage_uri": f"gs://{raw}/models/",
        }
    return {"storage_uri": raw}


def load_user_config(
    config_path: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Loads ~/.platodoom/config.json merged over DEFAULT_USER_CONFIG_SCHEMA."""
    target = (
        Path(config_path).expanduser().resolve()
        if config_path is not None
        else resolve_user_config_path(env=env)
    )
    base = copy.deepcopy(DEFAULT_USER_CONFIG_SCHEMA)
    if not target.is_file():
        return base
    try:
        loaded = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            merged = _deep_merge_dicts(base, loaded)
            if isinstance(merged.get("batch"), dict):
                merged["batch"].pop("compile_timeout_sec", None)
            if isinstance(merged.get("storage"), dict) and not str(merged["storage"].get("gcs_project_id") or "").strip():
                merged["storage"]["gcs_project_id"] = DEFAULT_GCP_PROJECT_ID
            return merged
    except Exception as exc:
        logger.warning("Failed to parse user config at %s: %s", target, exc)
    return base


def save_user_config(
    config_data: Dict[str, Any],
    config_path: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Path:
    """Writes ~/.platodoom/config.json atomically with 0o600 permissions."""
    target = (
        Path(config_path).expanduser().resolve()
        if config_path is not None
        else resolve_user_config_path(env=env)
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(target.parent), 0o700)
    except OSError:
        pass
    merged = _deep_merge_dicts(DEFAULT_USER_CONFIG_SCHEMA, config_data or {})
    if isinstance(merged.get("batch"), dict):
        merged["batch"].pop("compile_timeout_sec", None)
    atomic_write_json(target, merged, mode=0o600)
    return target


def _coerce_config_value(raw_value: Any) -> Any:
    if not isinstance(raw_value, str):
        return raw_value
    stripped = raw_value.strip()
    lower = stripped.lower()
    if lower in ("null", "none"):
        return None
    if lower == "true":
        return True
    if lower == "false":
        return False
    if (stripped.startswith("{") and stripped.endswith("}")) or (
        stripped.startswith("[") and stripped.endswith("]")
    ):
        try:
            return json.loads(stripped)
        except Exception:
            pass
    if re.fullmatch(r"-?\d+", stripped):
        try:
            return int(stripped)
        except ValueError:
            pass
    if re.fullmatch(r"-?\d+\.\d+", stripped):
        try:
            return float(stripped)
        except ValueError:
            pass
    return raw_value


_CONFIG_KEY_ALIASES: Dict[str, str] = {
    "model": "default_model",
    "gpu": "default_gpu",
    "stack": "default_stack",
    "stack_preset": "default_stack",
    "access": "default_access",
    "backend": "default_backend",
    "gcs_bucket": "storage.gcs_bucket",
    "gcs_project_id": "storage.gcs_project_id",
    "gcs_project": "storage.gcs_project_id",
    "gcs_credentials_path": "storage.gcs_credentials_path",
    "gcs_credentials": "storage.gcs_credentials_path",
    "cache_backend": "storage.cache_backend",
    "launch_mode": "colab.launch_mode",
    "colab_launch_mode": "colab.launch_mode",
    "colab_launch": "colab.launch_mode",
    "max_concurrent_sessions": "colab.max_concurrent_sessions",
    "lease_ttl_sec": "batch.lease_ttl_sec",
    "stale_lease_sec": "batch.stale_lease_sec",
    "heartbeat_interval_sec": "batch.heartbeat_interval_sec",
    "session_soft_limit_sec": "batch.session_soft_limit_sec",
    "gemini_compiler_model": "batch.gemini_compiler_model",
}


def set_user_config_value(
    key_path: str,
    value: Any,
    config_path: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Updates dotted key paths in ~/.platodoom/config.json atomically with 0o600 permissions."""
    cleaned_key = str(key_path or "").strip()
    if not cleaned_key:
        raise ValueError("key_path must be a non-empty string.")

    current = load_user_config(config_path=config_path, env=env)
    coerced = _coerce_config_value(value)

    if cleaned_key in ("storage_uri", "storage.storage_uri") and isinstance(coerced, str):
        parsed_uri = parse_storage_uri(coerced)
        current.setdefault("storage", {}).update(parsed_uri)
        save_user_config(current, config_path=config_path, env=env)
        return current

    canonical_key = _CONFIG_KEY_ALIASES.get(cleaned_key, cleaned_key)
    if canonical_key == "colab.launch_mode":
        coerced = normalize_colab_launch_mode(coerced)
    parts = [p.strip() for p in canonical_key.split(".") if p.strip()]
    node: Dict[str, Any] = current
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            node[part] = {}
        node = node[part]
    node[parts[-1]] = coerced

    save_user_config(current, config_path=config_path, env=env)
    return current


def get_user_config_value(
    key_path: Optional[str] = None,
    config_path: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Any:
    """Reads full user config or a specific dotted key path from ~/.platodoom/config.json."""
    cfg = load_user_config(config_path=config_path, env=env)
    if key_path is None or not str(key_path).strip():
        return cfg
    cleaned_key = str(key_path).strip()
    canonical_key = _CONFIG_KEY_ALIASES.get(cleaned_key, cleaned_key)
    parts = [p.strip() for p in canonical_key.split(".") if p.strip()]
    curr: Any = cfg
    for part in parts:
        if isinstance(curr, dict) and part in curr:
            curr = curr[part]
        else:
            return None
    return curr


def _find_project_config_file(cwd: Optional[Path | str] = None) -> Optional[Path]:
    start_dir = Path(cwd).expanduser().resolve() if cwd is not None else Path.cwd().resolve()
    if start_dir.is_file():
        start_dir = start_dir.parent

    curr = start_dir
    while True:
        cand = curr / ".platodoom.json"
        if cand.is_file():
            return cand
        if (curr / ".git").exists() or curr.parent == curr:
            break
        curr = curr.parent
    return None


def load_project_config(cwd: Optional[Path | str] = None) -> Dict[str, Any]:
    """Loads <workspace_root>/.platodoom.json while stripping any forbidden secret/credential keys."""
    cfg_file = _find_project_config_file(cwd=cwd)
    if cfg_file is None:
        return {}
    try:
        raw = json.loads(cfg_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        sanitized = _strip_forbidden_secret_keys_recursive(
            raw,
            source_label=str(cfg_file),
            log_warnings=True,
        )
        sanitized["_project_config_path"] = str(cfg_file)
        return sanitized
    except Exception as exc:
        logger.warning("Failed to parse project config at %s: %s", cfg_file, exc)
        return {}


def init_project_config(
    workspace_dir: Path | str,
    overrides: Optional[Dict[str, Any]] = None,
) -> Path:
    """Writes git-safe <workspace_root>/.platodoom.json with 0o644 permissions, stripping any secret/token keys."""
    root = Path(workspace_dir).expanduser().resolve()
    if root.is_file():
        root = root.parent
    root.mkdir(parents=True, exist_ok=True)
    target = root / ".platodoom.json"

    payload = copy.deepcopy(DEFAULT_PROJECT_CONFIG_TEMPLATE)
    if overrides and isinstance(overrides, dict):
        cleaned_overrides = _strip_forbidden_secret_keys_recursive(
            {k: v for k, v in overrides.items() if not str(k).startswith("_")},
            source_label=str(target),
            log_warnings=False,
        )
        for k, v in cleaned_overrides.items():
            payload[k] = v

    atomic_write_json(target, payload, mode=0o644)
    return target


def resolve_platodoom_config(
    cli_overrides: Optional[Dict[str, Any]] = None,
    cwd: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Resolves 5-level priority hierarchy (FR-1.3):
    1. cli_overrides
    2. env vars (PLATODOOM_MODEL, PLATODOOM_GPU, PLATODOOM_STORAGE_URI, PLATODOOM_GCS_BUCKET,
       PLATODOOM_GCS_PROJECT, PLATODOOM_BACKEND, PLATODOOM_ACCESS, PLATODOOM_HF_TOKEN / HF_TOKEN,
       PLATODOOM_ENDPOINT_URL / SANDCASTLE_VLLM_URL, PLATODOOM_TUNNEL_TOKEN / SANDCASTLE_VLLM_API_KEY)
    3. <workspace_root>/.platodoom.json
    4. ~/.platodoom/config.json
    5. DEFAULT_USER_CONFIG_SCHEMA (open-source HF Hub defaults, gcs_bucket=None).
    Also parses storage_uri='gs://<bucket>/<prefix>' into storage.gcs_bucket and storage.gcs_models_prefix.
    """
    eff_env = env if env is not None else os.environ

    # Level 5 & Level 4: Built-in defaults + ~/.platodoom/config.json
    resolved = load_user_config(env=eff_env)

    # Level 3: Project configuration file (<workspace_root>/.platodoom.json)
    proj_cfg = load_project_config(cwd=cwd)
    if proj_cfg:
        if proj_cfg.get("model"):
            resolved["default_model"] = str(proj_cfg["model"])
        if proj_cfg.get("default_model"):
            resolved["default_model"] = str(proj_cfg["default_model"])
        if proj_cfg.get("gpu"):
            resolved["default_gpu"] = str(proj_cfg["gpu"])
        if proj_cfg.get("default_gpu"):
            resolved["default_gpu"] = str(proj_cfg["default_gpu"])
        if proj_cfg.get("engine"):
            resolved["default_engine"] = str(proj_cfg["engine"])
        if proj_cfg.get("default_engine"):
            resolved["default_engine"] = str(proj_cfg["default_engine"])
        if proj_cfg.get("gguf_repo") or proj_cfg.get("gguf_repo_id"):
            resolved["gguf_repo_id"] = str(proj_cfg.get("gguf_repo_id") or proj_cfg.get("gguf_repo")).strip() or None
        if proj_cfg.get("gguf_file"):
            resolved["gguf_file"] = str(proj_cfg["gguf_file"]).strip() or None
        if proj_cfg.get("max_model_len") is not None:
            try:
                resolved["max_model_len"] = int(proj_cfg["max_model_len"])
            except (TypeError, ValueError):
                pass
        if proj_cfg.get("stack") is not None:
            resolved["default_stack"] = str(proj_cfg["stack"]).strip() or None
        if proj_cfg.get("default_stack") is not None:
            resolved["default_stack"] = str(proj_cfg["default_stack"]).strip() or None
        if proj_cfg.get("access"):
            resolved["default_access"] = str(proj_cfg["access"])
        if proj_cfg.get("default_access"):
            resolved["default_access"] = str(proj_cfg["default_access"])
        if proj_cfg.get("backend"):
            resolved["default_backend"] = str(proj_cfg["backend"])
        if isinstance(proj_cfg.get("workspace_roots"), list):
            resolved["workspace_roots"] = list(proj_cfg["workspace_roots"])
        if isinstance(proj_cfg.get("skill_paths"), list):
            resolved["skill_paths"] = list(proj_cfg["skill_paths"])
        if isinstance(proj_cfg.get("mcp_config_paths"), list):
            resolved["mcp_config_paths"] = list(proj_cfg["mcp_config_paths"])
        if isinstance(proj_cfg.get("storage"), dict):
            resolved["storage"] = _deep_merge_dicts(resolved.get("storage", {}), proj_cfg["storage"])
        if isinstance(proj_cfg.get("models"), dict):
            resolved["models"] = _deep_merge_dicts(resolved.get("models", {}), proj_cfg["models"])
        if isinstance(proj_cfg.get("batch"), dict):
            resolved["batch"] = _deep_merge_dicts(resolved.get("batch", {}), proj_cfg["batch"])
            resolved["batch"].pop("compile_timeout_sec", None)
        if isinstance(proj_cfg.get("vision"), dict):
            resolved["vision"] = _deep_merge_dicts(resolved.get("vision", {}), proj_cfg["vision"])
        proj_colab = proj_cfg.get("colab") if isinstance(proj_cfg.get("colab"), dict) else {}
        proj_launch_mode = (
            proj_colab.get("launch_mode")
            if proj_colab.get("launch_mode") is not None
            else (
                proj_cfg.get("colab_launch_mode")
                if proj_cfg.get("colab_launch_mode") is not None
                else proj_cfg.get("launch_mode")
            )
        )
        if proj_launch_mode is not None and str(proj_launch_mode).strip():
            resolved.setdefault("colab", {})["launch_mode"] = normalize_colab_launch_mode(proj_launch_mode)
        if proj_cfg.get("_project_config_path"):
            resolved["project_config_path"] = proj_cfg["_project_config_path"]

    # Level 2: Environment variables
    env_model = eff_env.get("PLATODOOM_MODEL")
    if env_model and str(env_model).strip():
        resolved["default_model"] = str(env_model).strip()

    env_gpu = eff_env.get("PLATODOOM_GPU")
    if env_gpu and str(env_gpu).strip():
        resolved["default_gpu"] = str(env_gpu).strip()

    env_engine = eff_env.get("PLATODOOM_ENGINE")
    if env_engine and str(env_engine).strip():
        resolved["default_engine"] = str(env_engine).strip()

    env_gguf_repo = eff_env.get("PLATODOOM_GGUF_REPO")
    if env_gguf_repo and str(env_gguf_repo).strip():
        resolved["gguf_repo_id"] = str(env_gguf_repo).strip()

    env_gguf_file = eff_env.get("PLATODOOM_GGUF_FILE")
    if env_gguf_file and str(env_gguf_file).strip():
        resolved["gguf_file"] = str(env_gguf_file).strip()

    env_max_model_len = eff_env.get("PLATODOOM_MAX_MODEL_LEN")
    if env_max_model_len is not None and str(env_max_model_len).strip():
        try:
            parsed_mml = int(str(env_max_model_len).strip())
            if parsed_mml > 0:
                resolved["max_model_len"] = parsed_mml
        except ValueError as exc:
            raise ValueError(
                f"Invalid PLATODOOM_MAX_MODEL_LEN='{env_max_model_len}': must be a positive integer."
            ) from exc

    env_gdrive_dir = eff_env.get("PLATODOOM_GDRIVE_MODELS_DIR")
    if env_gdrive_dir and str(env_gdrive_dir).strip():
        resolved.setdefault("storage", {})["gdrive_models_dir"] = str(env_gdrive_dir).strip()

    env_stack = eff_env.get("PLATODOOM_STACK")
    if env_stack and str(env_stack).strip():
        resolved["default_stack"] = str(env_stack).strip()

    env_access = eff_env.get("PLATODOOM_ACCESS")
    if env_access and str(env_access).strip():
        acc_val = str(env_access).strip().lower()
        resolved["default_access"] = "full-access" if acc_val in ("yolo", "--yolo") else acc_val

    env_backend = eff_env.get("PLATODOOM_BACKEND")
    if env_backend and str(env_backend).strip():
        resolved["default_backend"] = str(env_backend).strip()

    env_storage_uri = eff_env.get("PLATODOOM_STORAGE_URI")
    if env_storage_uri and str(env_storage_uri).strip():
        resolved["storage"].update(parse_storage_uri(env_storage_uri))

    env_gcs_bucket = eff_env.get("PLATODOOM_GCS_BUCKET") or eff_env.get("GCS_BUCKET_NAME")
    if env_gcs_bucket and str(env_gcs_bucket).strip():
        resolved["storage"]["gcs_bucket"] = str(env_gcs_bucket).strip()
        if resolved["storage"].get("cache_backend") == "hf_hub":
            resolved["storage"]["cache_backend"] = "gcs"

    env_gcs_project = eff_env.get("PLATODOOM_GCS_PROJECT") or eff_env.get("GCP_PROJECT_ID")
    if env_gcs_project and str(env_gcs_project).strip():
        resolved["storage"]["gcs_project_id"] = str(env_gcs_project).strip()
    elif not str(resolved.get("storage", {}).get("gcs_project_id") or "").strip():
        resolved["storage"]["gcs_project_id"] = DEFAULT_GCP_PROJECT_ID

    env_gcs_creds = eff_env.get("PLATODOOM_GCS_CREDENTIALS") or eff_env.get("GOOGLE_APPLICATION_CREDENTIALS")
    if env_gcs_creds and str(env_gcs_creds).strip():
        resolved["storage"]["gcs_credentials_path"] = str(env_gcs_creds).strip()

    env_max_sessions = eff_env.get("PLATODOOM_MAX_CONCURRENT_SESSIONS")
    if env_max_sessions and str(env_max_sessions).strip().isdigit():
        resolved["colab"]["max_concurrent_sessions"] = int(str(env_max_sessions).strip())

    env_colab_launch = eff_env.get("PLATODOOM_COLAB_LAUNCH_MODE") or eff_env.get("PLATODOOM_COLAB_LAUNCH")
    if env_colab_launch and str(env_colab_launch).strip():
        resolved.setdefault("colab", {})["launch_mode"] = normalize_colab_launch_mode(env_colab_launch)

    vision_cfg = resolved.setdefault("vision", copy.deepcopy(DEFAULT_USER_CONFIG_SCHEMA["vision"]))
    env_vis_detail = eff_env.get("PLATODOOM_VISION_DETAIL")
    if env_vis_detail and str(env_vis_detail).strip().lower() in ("low", "medium", "high"):
        vision_cfg["default_detail_tier"] = str(env_vis_detail).strip().lower()
    for env_key, vfield in (
        ("PLATODOOM_VISION_ACTIVE_BUDGET", "active_image_budget"),
        ("PLATODOOM_VISION_MAX_IMAGES_PER_TURN", "max_images_per_turn"),
        ("PLATODOOM_VISION_MAX_REQUEST_B64_BYTES", "max_request_image_b64_bytes"),
        ("PLATODOOM_VISION_CACHE_TTL_SEC", "attachment_cache_ttl_sec"),
    ):
        raw_vval = eff_env.get(env_key)
        if raw_vval is not None and str(raw_vval).strip().isdigit() and int(str(raw_vval).strip()) > 0:
            vision_cfg[vfield] = int(str(raw_vval).strip())

    batch_cfg = resolved.setdefault("batch", {})
    for env_key, batch_field, cast_fn in (
        ("PLATODOOM_BATCH_LEASE_TTL_SEC", "lease_ttl_sec", int),
        ("PLATODOOM_BATCH_STALE_LEASE_SEC", "stale_lease_sec", int),
        ("PLATODOOM_BATCH_HEARTBEAT_INTERVAL_SEC", "heartbeat_interval_sec", int),
        ("PLATODOOM_BATCH_MAX_TRANSIENT_RETRIES", "max_transient_retries", int),
        ("PLATODOOM_BATCH_SESSION_SOFT_LIMIT_SEC", "session_soft_limit_sec", int),
        ("PLATODOOM_BATCH_NVME_MIN_FREE_GB", "nvme_min_free_gb", float),
        ("PLATODOOM_BATCH_ARCHIVE_AFTER_HOURS", "archive_completed_after_hours", float),
    ):
        raw_bval = eff_env.get(env_key)
        if raw_bval is not None and str(raw_bval).strip() != "":
            try:
                batch_cfg[batch_field] = cast_fn(str(raw_bval).strip())
            except ValueError:
                pass
    if "PLATODOOM_BATCH_LEASE_TTL_SEC" in eff_env and "PLATODOOM_BATCH_STALE_LEASE_SEC" not in eff_env:
        batch_cfg["stale_lease_sec"] = batch_cfg["lease_ttl_sec"]
    elif "PLATODOOM_BATCH_STALE_LEASE_SEC" in eff_env and "PLATODOOM_BATCH_LEASE_TTL_SEC" not in eff_env:
        batch_cfg["lease_ttl_sec"] = batch_cfg["stale_lease_sec"]

    env_gemini_comp_model = eff_env.get("PLATODOOM_GEMINI_COMPILER_MODEL")
    if env_gemini_comp_model and str(env_gemini_comp_model).strip():
        batch_cfg["gemini_compiler_model"] = str(env_gemini_comp_model).strip()

    env_cron_headless = eff_env.get("PLATODOOM_BATCH_CRON_HEADLESS")
    if env_cron_headless is not None and str(env_cron_headless).strip().lower() in ("true", "false", "1", "0", "yes", "no"):
        batch_cfg["cron_headless"] = str(env_cron_headless).strip().lower() in ("true", "1", "yes")

    env_cron_lock = eff_env.get("PLATODOOM_BATCH_CRON_LOCK_PATH")
    if env_cron_lock and str(env_cron_lock).strip():
        batch_cfg["cron_lock_path"] = str(env_cron_lock).strip()

    env_cron_log_dir = eff_env.get("PLATODOOM_BATCH_CRON_LOG_DIR")
    if env_cron_log_dir and str(env_cron_log_dir).strip():
        batch_cfg["cron_log_dir"] = str(env_cron_log_dir).strip()

    hf_token_env_name = str(resolved.get("auth", {}).get("hf_token_env") or "PLATODOOM_HF_TOKEN")
    saved_hf_token = str(resolved.get("auth", {}).get("hf_token") or "").strip() or None
    hf_token = (
        eff_env.get(hf_token_env_name)
        or eff_env.get("PLATODOOM_HF_TOKEN")
        or eff_env.get("HF_TOKEN")
        or eff_env.get("HUGGING_FACE_HUB_TOKEN")
        or saved_hf_token
    )
    resolved["auth"]["hf_token"] = str(hf_token).strip() if hf_token and str(hf_token).strip() else None

    saved_ngrok_token = str(resolved.get("auth", {}).get("ngrok_authtoken") or "").strip() or None
    ngrok_token = eff_env.get("NGROK_AUTHTOKEN") or saved_ngrok_token
    resolved["auth"]["ngrok_authtoken"] = str(ngrok_token).strip() if ngrok_token and str(ngrok_token).strip() else None

    endpoint_url = (
        eff_env.get("PLATODOOM_ENDPOINT_URL")
        or eff_env.get("SANDCASTLE_VLLM_URL")
        or eff_env.get("VLLM_API_BASE")
    )
    if endpoint_url and str(endpoint_url).strip():
        resolved["endpoint_url"] = str(endpoint_url).strip()

    tunnel_token = (
        eff_env.get("PLATODOOM_TUNNEL_TOKEN")
        or eff_env.get("SANDCASTLE_VLLM_API_KEY")
        or eff_env.get("VLLM_API_KEY")
    )
    if tunnel_token and str(tunnel_token).strip():
        resolved["bearer_token"] = str(tunnel_token).strip()

    # Level 1: Explicit CLI / programmatic overrides
    if cli_overrides and isinstance(cli_overrides, dict):
        for k, v in cli_overrides.items():
            if v is None:
                continue
            if k in ("model", "default_model"):
                resolved["default_model"] = str(v).strip()
            elif k in ("gpu", "default_gpu", "gpu_tier"):
                resolved["default_gpu"] = str(v).strip()
            elif k in ("engine", "default_engine", "engine_preference"):
                resolved["default_engine"] = str(v).strip()
            elif k in ("gguf_repo", "gguf_repo_id"):
                resolved["gguf_repo_id"] = str(v).strip() or None
            elif k == "gguf_file":
                resolved["gguf_file"] = str(v).strip() or None
            elif k == "max_model_len":
                parsed_mml = int(v)
                if parsed_mml <= 0:
                    raise ValueError(f"Invalid max_model_len={v}: must be a positive integer.")
                resolved["max_model_len"] = parsed_mml
            elif k == "gdrive_models_dir":
                resolved.setdefault("storage", {})["gdrive_models_dir"] = str(v).strip()
            elif k in ("stack", "default_stack", "stack_preset"):
                resolved["default_stack"] = str(v).strip() or None
            elif k in ("access", "access_mode", "default_access"):
                acc = str(v).strip().lower()
                resolved["default_access"] = "full-access" if acc in ("yolo", "--yolo") else acc
            elif k == "yolo" and bool(v):
                resolved["default_access"] = "full-access"
            elif k in ("backend", "default_backend"):
                resolved["default_backend"] = str(v).strip()
            elif k in ("colab_launch_mode", "colab_launch", "launch_mode"):
                resolved.setdefault("colab", {})["launch_mode"] = normalize_colab_launch_mode(v)
            elif k == "storage_uri":
                resolved["storage"].update(parse_storage_uri(str(v)))
            elif k == "gcs_bucket":
                resolved["storage"]["gcs_bucket"] = str(v).strip()
                resolved["storage"]["cache_backend"] = "gcs"
            elif k in ("gcs_project_id", "gcs_project"):
                resolved["storage"]["gcs_project_id"] = str(v).strip()
            elif k in ("gcs_credentials_path", "gcs_credentials"):
                resolved["storage"]["gcs_credentials_path"] = str(v).strip()
            elif k in ("endpoint", "endpoint_url"):
                resolved["endpoint_url"] = str(v).strip()
            elif k in ("bearer_token", "tunnel_token", "api_key"):
                resolved["bearer_token"] = str(v).strip()
            elif isinstance(v, dict) and isinstance(resolved.get(k), dict):
                resolved[k] = _deep_merge_dicts(resolved[k], v)
            else:
                resolved[k] = v

    # Normalize hardware tier & serving engine preference via SSOT catalog
    from platodoom.catalog import normalize_engine_preference, normalize_hardware_tier

    resolved["default_gpu"] = normalize_hardware_tier(resolved.get("default_gpu"), allow_auto=True)
    resolved["default_engine"] = normalize_engine_preference(resolved.get("default_engine") or "auto")
    resolved.setdefault("colab", {})["launch_mode"] = normalize_colab_launch_mode(
        resolved.get("colab", {}).get("launch_mode"),
        default="ask",
    )
    resolved.setdefault("gguf_repo_id", None)
    resolved.setdefault("gguf_file", None)
    resolved.setdefault("max_model_len", None)

    # Convenience top-level aliases
    resolved["model"] = resolved["default_model"]
    resolved["gpu"] = resolved["default_gpu"]
    resolved["engine"] = resolved["default_engine"]
    resolved["engine_preference"] = resolved["default_engine"]
    resolved["colab_launch_mode"] = resolved["colab"]["launch_mode"]
    resolved["stack"] = resolved.get("default_stack")
    resolved["access"] = resolved["default_access"]
    resolved["backend"] = resolved["default_backend"]
    resolved["user_config_path"] = str(resolve_user_config_path(env=eff_env))
    resolved["platodoom_home"] = str(resolve_platodoom_home(env=eff_env))
    return resolved
