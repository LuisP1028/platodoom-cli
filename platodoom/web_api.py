"""
platodoom/web_api.py — Standalone SSH Server Mac Public HTTP Backend API for Spec 005
(`{Public TikTok-Style Website}`).

Architectural & Operational Invariants:
  - ZERO coupling to `platodoom/films.py` localhost Studio HTTP server (`_QuietThreadingHTTPServer`):
    runs its own independent `ThreadingHTTPServer` and converges solely via `{GCS Single Source of Truth}`
    (`gs://<bucket>/`) and shared domain modules (`gcs_storage`, `channels`, `person_ortho`,
    `character_swap`, `batch_queue`, `gemini_compiler`).
  - Strict credentialed HTTPS CORS allowlist (`https://world.platodoom.com`, `https://*.github.io`,
    `PLATODOOM_WEB_API_CORS_ORIGINS`, plus `http://localhost:*` / `http://127.0.0.1:*` local dev origins);
    rejects non-localhost HTTP, wildcard `*`, and disallowed cross-origin preflights/requests fail-fast
    (`HTTP 403`) with zero `Access-Control-Allow-Origin` / `Access-Control-Allow-Credentials` headers.
  - Strict loopback-only binding (`127.0.0.1`, `::1`, or `localhost`) behind Cloudflare Tunnel paired with
    authoritative `CF-Connecting-IP` extraction (loopback peer only; never trusting `X-Forwarded-For`)
    and IPv6 `/64` rate-limit key normalization.
  - Pure-stdlib streaming `multipart/form-data` & binary upload parser (`<= 1 MiB` chunk buffer,
    `<= 16 MiB` steady-state RAM, `0o600` isolated temp files, guaranteed `try/finally` + `atexit` cleanup).
  - Bounded `WebOrthoPreviewStore` (`TTL = 1200s`, `max_items = 64`) so abandoned browser tabs never
    leak `/tmp` disk on the SSH Server Mac, and unapproved ortho previews NEVER touch `refs/people/`.
  - Authoritative server-side `ffprobe` `<= 15.0s` (`+0.05s` container rounding tolerance) duration gate
    on all Character Swap video uploads and submissions, pure native MiniMax-H3 audio (`1..9` visual
    refs, `0` video voice refs, fail-fast `HTTP 400 RETIRED_VOICE_MODE`), per-clip `realism_lora_active`,
    and single-owner async `HTTP 202 Accepted` compilation (`PENDING_COMPILE -> QUEUED`) with startup
    orphan reconciliation, per-job non-blocking `fcntl.flock`, and crash-safe atomic SQLite quota refunds.
"""

from __future__ import annotations

import argparse
import atexit
import collections
from concurrent.futures import Future, ThreadPoolExecutor, wait as futures_wait
import copy
from datetime import datetime, timezone
import getpass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.parse

from platodoom.batch_queue import (
    BatchQueueError,
    JobCancelledError,
    SOCIAL_QUEUE_NAMESPACE,
    SOCIAL_QUEUE_PREFIX,
    VALID_QUEUE_KINDS,
    _list_and_partition_summaries,
    enqueue_website_submission_job,
    fail_or_requeue_batch_job,
    job_object_path,
    list_batch_queue_jobs,
    normalize_queue_kind,
    resolve_batch_job_location,
    transition_compiled_job_to_queued,
    validate_batch_job_id,
)
from platodoom.config import resolve_platodoom_home
from platodoom.gcs_storage import (
    CATALOG_OBJECT_PATH,
    GCS_PUBLIC_HOST,
    FilmsGCSStore,
    GCSStorageError,
    build_social_episode_prefix,
    encode_object_id,
    generate_social_episode_id,
    normalize_creator_handle,
    normalize_creator_user_id,
    normalize_video_metadata,
    resolve_gcs_runtime_config,
    write_social_metadata_json,
)
from platodoom.gemini_compiler import (
    WEBSITE_SWAP_MAX_DURATION_SEC,
    WebsiteCompilerSpec,
    _acquire_nonblocking_compile_lock,
    _bridge_raw_submissions_to_pending_queue,
    _release_compile_lock,
    compile_website_custom_scene_submission,
    compile_website_swap_submission,
    resolve_compiler_gemini_api_key,
    resolve_website_compiler_spec,
)
from platodoom.llm_providers import (
    CancellationToken,
    DEFAULT_LANE1_API_CONCURRENCY,
    LLMProviderError,
    collect_configured_secrets,
    scrub_secrets_text,
)
from platodoom.person_ortho import FatalGeminiAuthOrBillingError
from platodoom.social_auth import (
    ACTIVE_JOB_STATUSES,
    AuthQuotaConfig,
    GOOGLE_JWKS_URL,
    MAX_AVATAR_UPLOAD_BYTES,
    QuotaReservation,
    SESSION_TTL_SEC,
    SocialAuthConfigError,
    SocialAuthError,
    SocialAuthStore,
    _UNSET as _AUTH_UNSET,
)

logger = logging.getLogger("platodoom.web_api")

DEFAULT_WEB_API_HOST: str = "127.0.0.1"
DEFAULT_WEB_API_PORT: int = 8787
DEFAULT_PRODUCTION_WEB_ORIGIN: str = "https://world.platodoom.com"
DEFAULT_API_PUBLIC_HOSTNAME: str = "api.platodoom.com"
DEFAULT_ALLOWED_CORS_ORIGINS: Tuple[str, ...] = (
    DEFAULT_PRODUCTION_WEB_ORIGIN,
    "https://*.github.io",
)
ALLOWED_CORS_METHODS: str = "GET, POST, PATCH, DELETE, OPTIONS"
ALLOWED_CORS_HEADERS: str = "Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request"
SESSION_COOKIE_NAME: str = "pd_session"
SESSION_COOKIE_PATH: str = "/api/web/"
MAX_ORTHO_IMAGE_UPLOAD_BYTES: int = 25 * 1024 * 1024  # 25 MiB
MAX_VIDEO_UPLOAD_FILE_BYTES: int = 250 * 1024 * 1024  # 250 MiB
MULTIPART_OVERHEAD_ALLOWANCE_BYTES: int = 2 * 1024 * 1024  # 2 MiB
STREAM_UPLOAD_CHUNK_BYTES: int = 1024 * 1024  # 1 MiB (strictly <= 16 MiB RAM budget)
MAX_JSON_BODY_BYTES: int = 2 * 1024 * 1024  # 2 MiB
MAX_MULTIPART_HEADER_BYTES: int = 32 * 1024
MAX_FORM_FIELD_BYTES: int = 32 * 1024

WEBSITE_MAX_VIDEO_DURATION_SEC: float = float(WEBSITE_SWAP_MAX_DURATION_SEC)  # 15.0s
WEBSITE_VIDEO_DURATION_TOLERANCE_SEC: float = 0.05  # Matches gemini_compiler 15.05s gate (<= 0.1s tol)
DEFAULT_ORTHO_PREVIEW_TTL_SEC: float = 1200.0
DEFAULT_ORTHO_PREVIEW_MAX_ITEMS: int = 64
DEFAULT_WEB_COMPILE_MAX_WORKERS: int = DEFAULT_LANE1_API_CONCURRENCY  # 4 (safe on 8.0 GiB Server Mac)
DEFAULT_WEB_COMPILE_WATCHDOG_SEC: float = 30.0

_PROVIDER_OR_SERVER_ERROR_CODES = frozenset(
    {
        "PROVIDER_AUTH_ERROR",
        "HF_MODEL_GATED_ACCESS_DENIED",
        "THINKING_PARAM_REJECTED_BY_PROVIDER",
        "UNSUPPORTED_THINKING_EFFORT",
        "HF_ROUTER_MODEL_UNROUTABLE",
        "HF_ROUTER_PROVIDER_UNAVAILABLE",
        "COMPLETION_TRUNCATED_LENGTH",
        "NO_LLM_COMPILER_CONFIGURED",
        "PROVIDER_TRANSPORT_ERROR",
        "PROVIDER_IN_BODY_ERROR",
        "GEMINI_COMPILE_FAILED",
        "GEMINI_AUTH_FAILED",
        "GEMINI_PERMISSION_DENIED",
        "GEMINI_BILLING_OR_QUOTA_EXCEEDED",
        "GEMINI_KEY_MISSING",
        "AGY_MALFORMED_OUTPUT",
        "WARM_QWEN_UNAVAILABLE",
        "COMPILE_UNEXPECTED_ERROR",
    }
)

_GITHUB_PAGES_ORIGIN_RE = re.compile(r"^https://[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?\.github\.io$")
_LOCAL_DEV_ORIGIN_RE = re.compile(r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?$")
_LOCAL_DEV_ORIGIN_RULE_RE = re.compile(r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::(?:\*|\d{1,5}))?$")
_EXPLICIT_ORIGIN_RE = re.compile(r"^https://[a-z0-9.-]+(?::\d{1,5})?$")
_PREVIEW_ID_RE = re.compile(r"^ortho_[a-f0-9]{16,40}$")
_SECRET_REDACT_RE = re.compile(r"(AIza[0-9A-Za-z_-]{20,}|ya29\.[0-9A-Za-z._-]+)")


_POSE_ALIAS_MAP: Dict[str, str] = {
    "": "neutral",
    "neutral": "neutral",
    "standing_neutral": "neutral",
    "standing": "neutral",
    "front": "neutral",
    "frontal": "neutral",
    "apose": "apose",
    "a-pose": "apose",
    "a_pose": "apose",
    "tpose": "tpose",
    "t-pose": "tpose",
    "t_pose": "tpose",
}


def _normalize_ortho_pose(raw_pose: Optional[str]) -> str:
    key = str(raw_pose or "").strip().lower()
    return _POSE_ALIAS_MAP.get(key, key or "neutral")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _redact_secrets(text: str, extra_secrets: Sequence[str] = ()) -> str:
    return scrub_secrets_text(str(text or ""), extra_secrets=extra_secrets)


class WebApiError(RuntimeError):
    """Structured fail-fast HTTP error for the public website backend API."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        clean_msg = _redact_secrets(message)
        super().__init__(clean_msg)
        self.code: str = str(code or "WEB_API_ERROR")
        self.message: str = clean_msg
        self.status_code: int = int(status_code)
        self.details: Dict[str, Any] = dict(details or {})

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "ok": False,
            "error": self.code,
            "error_code": self.code,
            "code": self.code,
            "status_code": self.status_code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class WebApiValidationError(WebApiError):
    """Client input or invariant validation failure (4xx)."""


# ---------------------------------------------------------------------------
# Authoritative Client IP Extraction, Loopback Guard & Strict HTTPS CORS
# ---------------------------------------------------------------------------
def _parse_canonical_ip(
    raw_ip: Optional[str],
) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """
    Parses a single raw IPv4 or IPv6 address into a canonical `ipaddress` object,
    unwrapping IPv4-mapped IPv6 (`::ffff:a.b.c.d`) to `IPv4Address`.
    Rejects comma-chained values, CIDR suffixes, zone IDs, brackets, or internal whitespace.
    """
    if raw_ip is None:
        return None
    text = str(raw_ip).strip()
    if not text:
        return None
    if any(ch in text for ch in (",", "/", "%", "[", "]")) or any(ch.isspace() for ch in text):
        return None
    try:
        addr = ipaddress.ip_address(text)
    except ValueError:
        return None
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped
    return addr


def is_loopback_host(host: Optional[str]) -> bool:
    """
    Returns True iff `host` is a strict loopback bind/peer target (`localhost`, `127.0.0.0/8`,
    `::1`, `[::1]`, or IPv4-mapped `::ffff:127.x.x.x`). Rejects `0.0.0.0`, `::`, LAN/WAN IPs,
    empty strings, and non-localhost hostnames.
    """
    s = str(host or "").strip().lower()
    if not s:
        return False
    if s == "localhost":
        return True
    if s.startswith("[") and s.endswith("]") and len(s) > 2:
        s = s[1:-1]
    addr = _parse_canonical_ip(s)
    return bool(addr is not None and addr.is_loopback)


def _extract_single_header(
    headers: Optional[Mapping[str, Any]],
    header_name: str,
) -> Optional[str]:
    """
    Case-insensitively extracts `header_name` from `http.client.HTTPMessage` or any Python
    `Mapping`. Returns the stripped value strictly when exactly 1 occurrence exists and is
    non-empty; returns `None` if absent, empty, or duplicated (blocks duplicate-header smuggling).
    """
    if headers is None:
        return None
    target = str(header_name or "").strip().lower()
    if not target:
        return None

    get_all = getattr(headers, "get_all", None)
    raw_matches: List[str] = []
    if callable(get_all):
        for v in get_all(header_name) or ():
            raw_matches.append(str(v))
    elif isinstance(headers, Mapping):
        for k, v in headers.items():
            if str(k).strip().lower() == target:
                if isinstance(v, (list, tuple)):
                    for item in v:
                        raw_matches.append(str(item))
                else:
                    raw_matches.append(str(v))
    else:
        return None

    if len(raw_matches) != 1:
        return None
    cleaned = raw_matches[0].strip()
    return cleaned if cleaned else None


def extract_client_ip(
    remote_addr: Optional[str],
    headers: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Resolves the authoritative client IP behind Cloudflare Tunnel.
    Trusts a single valid `CF-Connecting-IP` header STRICTLY when the direct peer socket
    is loopback (`127.0.0.1`, `::1`, or `::ffff:127.0.0.1`). NEVER reads `X-Forwarded-For`.
    """
    peer = _parse_canonical_ip(remote_addr)
    if peer is None:
        raise ValueError(f"Invalid peer IP address: {remote_addr!r}")
    if peer.is_loopback and headers is not None:
        raw_cf = _extract_single_header(headers, "CF-Connecting-IP")
        if raw_cf is not None:
            cf_ip = _parse_canonical_ip(raw_cf)
            if cf_ip is not None:
                return str(cf_ip)
    return str(peer)


def normalize_ip_key(ip_str: str) -> str:
    """
    Normalizes an IP address into a deterministic rate-limit bucket key:
      - IPv4 (including unwrapped `::ffff:a.b.c.d`): canonical dotted-quad (`a.b.c.d`)
      - IPv6: canonical RFC 5952 `/64` prefix (`2001:db8:abcd:12::/64`)
    """
    addr = _parse_canonical_ip(ip_str)
    if addr is None:
        raise ValueError(f"Invalid IP address for key normalization: {ip_str!r}")
    if isinstance(addr, ipaddress.IPv4Address):
        return str(addr)
    return str(ipaddress.IPv6Network((addr, 64), strict=False))


def resolve_client_ip_key(
    remote_addr: Optional[str],
    headers: Optional[Mapping[str, Any]] = None,
) -> str:
    """Composes authoritative `CF-Connecting-IP` extraction with IPv6 `/64` normalization."""
    return normalize_ip_key(extract_client_ip(remote_addr, headers))


def _normalize_origin_token(raw_origin: str) -> str:
    cleaned = str(raw_origin or "").strip().rstrip("/")
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return ""
    parsed = urllib.parse.urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc:
        return ""
    if parsed.path or parsed.query or parsed.fragment or "@" in parsed.netloc:
        return ""
    return f"{scheme}://{parsed.netloc.lower()}"


def parse_cookie_value(cookie_header: Optional[str], name: str = SESSION_COOKIE_NAME) -> Optional[str]:
    """Safely extracts an opaque cookie value without failing on malformed sibling cookies."""
    if not cookie_header or not isinstance(cookie_header, str):
        return None
    target = str(name or "").strip()
    if not target:
        return None
    for part in cookie_header.split(";"):
        chunk = part.strip()
        if not chunk or "=" not in chunk:
            continue
        k, v = chunk.split("=", 1)
        if k.strip() != target:
            continue
        val = v.strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            val = val[1:-1]
        return val if val else None
    return None


def build_session_set_cookie_header(
    token: Optional[str],
    *,
    secure: bool,
    max_age: int = SESSION_TTL_SEC,
) -> str:
    """
    Constructs a strict host-only `pd_session` Set-Cookie header (NEVER emits `Domain=`).
    Includes `Secure` whenever HTTPS is active; clears cookie via `Max-Age=0` when token is None/empty.
    """
    raw_val = str(token or "").strip()
    eff_max_age = max(0, int(max_age)) if raw_val else 0
    parts = [
        f"{SESSION_COOKIE_NAME}={raw_val}",
        "HttpOnly",
    ]
    if secure:
        parts.append("Secure")
    parts.extend(
        [
            "SameSite=Lax",
            f"Path={SESSION_COOKIE_PATH}",
            f"Max-Age={eff_max_age}",
        ]
    )
    return "; ".join(parts)


def _parse_int_env(eff_env: Mapping[str, str], key: str, default: int, *, min_value: int = 0) -> int:
    raw = str(eff_env.get(key) or "").strip()
    if not raw:
        return int(default)
    try:
        val = int(raw)
    except ValueError as exc:
        raise WebApiValidationError("INVALID_ENV_INT", f"Invalid integer value for {key}: {raw!r}", status_code=400) from exc
    if val < min_value:
        raise WebApiValidationError("INVALID_ENV_INT", f"{key} must be >= {min_value} (got {val}).", status_code=400)
    return val


def resolve_web_api_config(
    env: Optional[Mapping[str, str]] = None,
    host: Optional[str] = None,
    port: Optional[int] = None,
    bucket: Optional[str] = None,
    allowed_origins: Optional[Sequence[str]] = None,
    auth_db_path: Optional[str | Path] = None,
    google_client_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolves runtime configuration for the SSH Server Mac public Web API from explicit
    overrides, environment variables, and `~/.platodoom/config.json`.
    Enforces strict loopback-only binding and strict HTTPS CORS rules fail-fast.
    """
    eff_env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
    resolved_host = str(host or eff_env.get("PLATODOOM_WEB_API_HOST") or DEFAULT_WEB_API_HOST).strip() or DEFAULT_WEB_API_HOST
    if not is_loopback_host(resolved_host):
        raise WebApiValidationError(
            "NON_LOOPBACK_BIND_HOST",
            f"Web API must bind strictly to a loopback host (127.0.0.1, ::1, or localhost) behind Cloudflare Tunnel; got '{resolved_host}'.",
            status_code=400,
        )

    if port is not None:
        resolved_port = int(port)
    else:
        raw_port = str(eff_env.get("PLATODOOM_WEB_API_PORT") or "").strip()
        resolved_port = int(raw_port) if raw_port else DEFAULT_WEB_API_PORT
    if resolved_port < 0 or resolved_port > 65535:
        raise WebApiValidationError("INVALID_PORT", f"Invalid Web API port: {resolved_port}", status_code=400)

    gcs_cfg = resolve_gcs_runtime_config(env=eff_env)
    resolved_bucket = str(bucket or eff_env.get("PLATODOOM_GCS_BUCKET") or gcs_cfg.get("bucket") or "").strip() or None
    if resolved_bucket and resolved_bucket.startswith("gs://"):
        resolved_bucket = resolved_bucket[len("gs://") :].split("/", 1)[0].strip() or None

    origins_out: List[str] = []
    raw_origins: Sequence[str]
    if allowed_origins is not None:
        raw_origins = list(allowed_origins)
    else:
        csv_origins = str(eff_env.get("PLATODOOM_WEB_API_CORS_ORIGINS") or "").strip()
        if csv_origins:
            raw_origins = [tok.strip() for tok in csv_origins.split(",") if tok.strip()]
        else:
            pub_origin = str(eff_env.get("PLATODOOM_PUBLIC_WEB_ORIGIN") or "").strip() or DEFAULT_PRODUCTION_WEB_ORIGIN
            raw_origins = [pub_origin, "https://*.github.io"]

    for item in raw_origins:
        tok = str(item or "").strip().rstrip("/")
        if not tok:
            continue
        tok_lower = tok.lower()
        if tok_lower == "*":
            raise WebApiValidationError(
                "INVALID_CORS_ORIGIN",
                "Wildcard '*' CORS origin is forbidden when credentialed CORS is enabled.",
                status_code=400,
            )
        if tok_lower == "https://*.github.io":
            if "https://*.github.io" not in origins_out:
                origins_out.append("https://*.github.io")
            continue
        if _LOCAL_DEV_ORIGIN_RULE_RE.fullmatch(tok_lower):
            if tok_lower not in origins_out:
                origins_out.append(tok_lower)
            continue
        norm = _normalize_origin_token(tok)
        if not norm:
            raise WebApiValidationError(
                "INVALID_CORS_ORIGIN",
                f"Invalid CORS origin rule '{tok}'. Expected an explicit https:// origin or https://*.github.io.",
                status_code=400,
            )
        if norm.startswith("http://"):
            raise WebApiValidationError(
                "INSECURE_CORS_ORIGIN",
                f"Non-localhost HTTP CORS origin '{tok}' is forbidden; use https://.",
                status_code=400,
            )
        if not _EXPLICIT_ORIGIN_RE.fullmatch(norm):
            raise WebApiValidationError(
                "INVALID_CORS_ORIGIN",
                f"Invalid HTTPS CORS origin rule '{tok}'.",
                status_code=400,
            )
        if norm not in origins_out:
            origins_out.append(norm)

    raw_auth_db = str(auth_db_path or eff_env.get("PLATODOOM_AUTH_DB_PATH") or "").strip()
    resolved_auth_db = (
        Path(raw_auth_db).expanduser().resolve()
        if raw_auth_db
        else (resolve_platodoom_home(eff_env) / "social_auth.db").resolve()
    )
    raw_avatars_dir = str(eff_env.get("PLATODOOM_AVATARS_DIR") or "").strip()
    resolved_avatars_dir = (
        Path(raw_avatars_dir).expanduser().resolve()
        if raw_avatars_dir
        else (resolved_auth_db.parent / "avatars").resolve()
    )
    resolved_google_cid = str(
        google_client_id if google_client_id is not None else (eff_env.get("PLATODOOM_GOOGLE_CLIENT_ID") or "")
    ).strip()

    return {
        "host": resolved_host,
        "port": resolved_port,
        "bucket": resolved_bucket,
        "project_id": str(gcs_cfg.get("project_id") or "986841091516"),
        "credentials_path": gcs_cfg.get("credentials_path"),
        "gcs_public_host": str(eff_env.get("PLATODOOM_GCS_PUBLIC_HOST") or GCS_PUBLIC_HOST).rstrip("/"),
        "allowed_origins": origins_out,
        "max_image_bytes": MAX_ORTHO_IMAGE_UPLOAD_BYTES,
        "max_video_bytes": MAX_VIDEO_UPLOAD_FILE_BYTES,
        "max_video_duration_sec": WEBSITE_MAX_VIDEO_DURATION_SEC,
        "video_duration_tolerance_sec": WEBSITE_VIDEO_DURATION_TOLERANCE_SEC,
        "ortho_ttl_sec": DEFAULT_ORTHO_PREVIEW_TTL_SEC,
        "ortho_max_items": DEFAULT_ORTHO_PREVIEW_MAX_ITEMS,
        "compile_max_workers": min(8, _parse_int_env(eff_env, "PLATODOOM_WEB_COMPILE_WORKERS", DEFAULT_WEB_COMPILE_MAX_WORKERS, min_value=1)),
        "compile_watchdog_sec": max(
            1.0,
            float(str(eff_env.get("PLATODOOM_WEB_COMPILE_WATCHDOG_SEC") or DEFAULT_WEB_COMPILE_WATCHDOG_SEC)),
        ),
        "compiler_backend": str(eff_env.get("PLATODOOM_WEB_COMPILER_BACKEND") or "").strip() or None,
        "compiler_preset": str(eff_env.get("PLATODOOM_WEB_COMPILER_PRESET") or "").strip() or None,
        "compiler_base_url": str(eff_env.get("PLATODOOM_WEB_COMPILER_BASE_URL") or "").strip() or None,
        "compiler_model": str(eff_env.get("PLATODOOM_WEB_COMPILER_MODEL") or "").strip() or None,
        "compiler_thinking": str(eff_env.get("PLATODOOM_WEB_COMPILER_THINKING") or "").strip() or None,
        "auth_db_path": str(resolved_auth_db),
        "avatars_dir": str(resolved_avatars_dir),
        "google_client_id": resolved_google_cid,
        "anon_render_limit": _parse_int_env(eff_env, "PLATODOOM_ANON_RENDER_LIMIT", 1, min_value=1),
        "anon_render_window_sec": _parse_int_env(eff_env, "PLATODOOM_ANON_RENDER_WINDOW_SEC", 86400, min_value=0),
        "anon_ortho_limit": _parse_int_env(eff_env, "PLATODOOM_ANON_ORTHO_LIMIT", 5, min_value=1),
        "native_register_limit": _parse_int_env(eff_env, "PLATODOOM_NATIVE_REGISTER_LIMIT", 3, min_value=1),
        "login_fail_limit": _parse_int_env(eff_env, "PLATODOOM_LOGIN_FAIL_LIMIT", 10, min_value=1),
        "google_auth_limit": _parse_int_env(eff_env, "PLATODOOM_GOOGLE_AUTH_LIMIT", 20, min_value=1),
        "user_render_limit": _parse_int_env(eff_env, "PLATODOOM_USER_RENDER_LIMIT", 10, min_value=1),
        "user_max_active_jobs": _parse_int_env(eff_env, "PLATODOOM_USER_MAX_ACTIVE_JOBS", 2, min_value=1),
        "profile_update_limit": _parse_int_env(eff_env, "PLATODOOM_PROFILE_UPDATE_LIMIT", 10, min_value=1),
    }


def is_origin_allowed(
    origin: Optional[str],
    allowed_origins: Sequence[str] = DEFAULT_ALLOWED_CORS_ORIGINS,
) -> bool:
    """
    Strictly validates a browser `Origin` header against configured HTTPS production origin(s)
    (`https://world.platodoom.com`, `https://*.github.io`, or explicit configured `https://` origins)
    plus loopback development origins. Never permits `*` or non-localhost `http://` origins.
    """
    if origin is None:
        return False
    norm = _normalize_origin_token(origin)
    if not norm:
        return False

    if _LOCAL_DEV_ORIGIN_RE.fullmatch(norm):
        return True

    for rule in allowed_origins or ():
        clean_rule = str(rule or "").strip().rstrip("/").lower()
        if not clean_rule or clean_rule == "*":
            continue
        if clean_rule == "https://*.github.io":
            if _GITHUB_PAGES_ORIGIN_RE.fullmatch(norm):
                return True
            continue
        norm_rule = _normalize_origin_token(clean_rule)
        if norm_rule and _EXPLICIT_ORIGIN_RE.fullmatch(norm_rule) and norm == norm_rule:
            return True

    return False


# ---------------------------------------------------------------------------
# Public GCS URL Enrichment (Direct Browser Streaming from GCS)
# ---------------------------------------------------------------------------
def build_public_gcs_url(
    bucket: Optional[str],
    object_path: Optional[str],
    *,
    gcs_public_host: str = GCS_PUBLIC_HOST,
) -> Optional[str]:
    clean_bucket = str(bucket or "").strip().strip("/")
    clean_path = str(object_path or "").strip().lstrip("/")
    if not clean_bucket or not clean_path:
        return None
    quoted_path = urllib.parse.quote(clean_path, safe="/")
    return f"{gcs_public_host.rstrip('/')}/{urllib.parse.quote(clean_bucket, safe='')}/{quoted_path}"


def enrich_public_gcs_item(
    item: Mapping[str, Any],
    bucket: Optional[str],
    *,
    gcs_public_host: str = GCS_PUBLIC_HOST,
) -> Dict[str, Any]:
    """
    Attaches direct `https://storage.googleapis.com/<bucket>/<object_path>` URLs so GitHub Pages
    renders thumbnails, audio previews, and `<video>` previews straight from GCS without routing
    media bytes through the SSH Server Mac tunnel.
    """
    out = copy.deepcopy(dict(item))
    obj_path = str(out.get("object_path") or out.get("drive_rel_path") or "").strip()
    media_kind = str(out.get("media_kind") or "").strip().lower()
    cat = str(out.get("category") or "").strip().lower()
    if not media_kind:
        if cat == "videos" or obj_path.lower().endswith((".mp4", ".mov")):
            media_kind = "video"
        elif cat in ("voices", "music") or obj_path.lower().endswith((".mp3", ".wav", ".m4a", ".ogg")):
            media_kind = "audio"
        else:
            media_kind = "image"
        out["media_kind"] = media_kind

    public_url = build_public_gcs_url(bucket, obj_path, gcs_public_host=gcs_public_host)
    out["public_url"] = public_url
    if media_kind == "image":
        out["public_thumbnail_url"] = public_url
    elif media_kind in ("video", "audio"):
        out["public_media_url"] = public_url
        if out.get("poster_path"):
            out["public_thumbnail_url"] = build_public_gcs_url(
                bucket,
                str(out["poster_path"]),
                gcs_public_host=gcs_public_host,
            )
        else:
            out.setdefault("public_thumbnail_url", None)

    out.setdefault("default_target_description", str(out.get("default_target_description") or ""))
    return out


# ---------------------------------------------------------------------------
# Streaming Multipart & Binary Upload Parser (<= 16 MiB RAM, 0o600 Temp File)
# ---------------------------------------------------------------------------
class _BoundedStreamReader:
    """Reads strictly at most `content_length` bytes from an HTTP socket stream."""

    def __init__(self, rfile: Any, content_length: int) -> None:
        self._rfile = rfile
        self.remaining: int = max(0, int(content_length))

    def read_chunk(self, max_len: int = STREAM_UPLOAD_CHUNK_BYTES) -> bytes:
        if self.remaining <= 0:
            return b""
        to_read = min(max(1, int(max_len)), self.remaining)
        data = self._rfile.read(to_read)
        if not data:
            self.remaining = 0
            return b""
        self.remaining -= len(data)
        return data

    def drain_small_tail(self, limit: int = 8192) -> None:
        drained = 0
        while self.remaining > 0 and drained < limit:
            chunk = self.read_chunk(min(4096, limit - drained))
            if not chunk:
                break
            drained += len(chunk)


def _extract_multipart_boundary(content_type: str) -> bytes:
    parts = [seg.strip() for seg in str(content_type or "").split(";")]
    if not parts or parts[0].lower() != "multipart/form-data":
        raise WebApiValidationError(
            "UNSUPPORTED_CONTENT_TYPE",
            f"Expected multipart/form-data upload; got '{content_type}'.",
            status_code=400,
        )
    for param in parts[1:]:
        if "=" not in param:
            continue
        k, v = param.split("=", 1)
        if k.strip().lower() == "boundary":
            val = v.strip()
            if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                val = val[1:-1]
            if 1 <= len(val) <= 200:
                return val.encode("latin-1", errors="strict")
    raise WebApiValidationError(
        "MALFORMED_MULTIPART",
        "multipart/form-data Content-Type header is missing a valid boundary parameter.",
        status_code=400,
    )


def _parse_part_headers(raw_header_bytes: bytes) -> Tuple[Optional[str], Optional[str], str]:
    text = raw_header_bytes.decode("utf-8", errors="replace")
    field_name: Optional[str] = None
    filename: Optional[str] = None
    part_ctype = "application/octet-stream"

    for line in text.split("\r\n"):
        if ":" not in line:
            continue
        h_name, h_val = line.split(":", 1)
        h_key = h_name.strip().lower()
        h_val = h_val.strip()
        if h_key == "content-type":
            part_ctype = h_val.split(";", 1)[0].strip().lower() or part_ctype
        elif h_key == "content-disposition":
            segments = [s.strip() for s in h_val.split(";")]
            for seg in segments[1:]:
                if "=" not in seg:
                    continue
                pk, pv = seg.split("=", 1)
                pk_low = pk.strip().lower()
                pv_clean = pv.strip()
                if len(pv_clean) >= 2 and pv_clean[0] == '"' and pv_clean[-1] == '"':
                    pv_clean = pv_clean[1:-1]
                if pk_low == "name":
                    field_name = pv_clean
                elif pk_low == "filename":
                    # Strip any client path prefix (e.g. C:\fakepath\clip.mp4 or ../clip.mp4)
                    norm_fn = pv_clean.replace("\\", "/")
                    filename = os.path.basename(norm_fn) or "upload.bin"
                elif pk_low == "filename*" and filename is None:
                    if "''" in pv_clean:
                        _, encoded_fn = pv_clean.split("''", 1)
                        decoded_fn = urllib.parse.unquote(encoded_fn)
                        filename = os.path.basename(decoded_fn.replace("\\", "/")) or "upload.bin"

    return field_name, filename, part_ctype


def _safe_temp_suffix(filename: str) -> str:
    ext = Path(str(filename or "")).suffix.lower()
    if re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        return ext
    return ".bin"


def _create_0600_temp_file(prefix: str, suffix: str) -> Tuple[int, Path]:
    fd, raw_path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
    path_obj = Path(raw_path)
    try:
        os.fchmod(fd, 0o600)
    except OSError:
        try:
            os.chmod(raw_path, 0o600)
        except OSError:
            pass
    return fd, path_obj


def stream_multipart_file_to_temp(
    rfile: Any,
    content_type: str,
    content_length: int,
    *,
    max_bytes: int,
    chunk_size: int = STREAM_UPLOAD_CHUNK_BYTES,
    expected_file_fields: Optional[Sequence[str]] = None,
    fallback_filename: str = "upload.bin",
) -> Tuple[Path, str, Dict[str, str], int]:
    """
    Incrementally parses `multipart/form-data` (or raw binary upload stream) in bounded `<= 1 MiB`
    chunks (`<= 16 MiB` steady-state RAM) directly into an isolated `0o600` temp file on disk.

    Returns `(temp_path, original_filename, form_fields, file_size_bytes)`.
    Unlinks any partial temp file automatically if parsing or size validation fails;
    caller MUST unlink `temp_path` in a `finally` block once processed.
    """
    if content_length is None or int(content_length) <= 0:
        raise WebApiValidationError(
            "EMPTY_UPLOAD_BODY",
            "Upload request body is empty or missing Content-Length.",
            status_code=400,
        )
    total_len = int(content_length)
    eff_max = int(max_bytes)
    eff_chunk = max(4096, min(int(chunk_size), 4 * 1024 * 1024))
    if total_len > eff_max + MULTIPART_OVERHEAD_ALLOWANCE_BYTES:
        limit_mb = eff_max / (1024 * 1024)
        raise WebApiValidationError(
            "FILE_TOO_LARGE",
            f"Upload payload ({total_len:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
            status_code=413,
            details={"content_length": total_len, "max_bytes": eff_max},
        )

    ctype_main = str(content_type or "").split(";", 1)[0].strip().lower()
    reader = _BoundedStreamReader(rfile, total_len)

    # Support direct binary stream uploads (`image/*`, `video/*`, `application/octet-stream`)
    if ctype_main != "multipart/form-data":
        if total_len > eff_max:
            limit_mb = eff_max / (1024 * 1024)
            raise WebApiValidationError(
                "FILE_TOO_LARGE",
                f"Upload file ({total_len:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
                status_code=413,
                details={"size_bytes": total_len, "max_bytes": eff_max},
            )
        clean_fallback = os.path.basename(str(fallback_filename or "upload.bin").replace("\\", "/")) or "upload.bin"
        fd, temp_path = _create_0600_temp_file("platodoom_web_raw_", _safe_temp_suffix(clean_fallback))
        written = 0
        try:
            with os.fdopen(fd, "wb") as handle:
                while reader.remaining > 0:
                    chunk = reader.read_chunk(eff_chunk)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > eff_max:
                        raise WebApiValidationError(
                            "FILE_TOO_LARGE",
                            f"Upload file exceeds the {eff_max // (1024 * 1024)} MiB limit.",
                            status_code=413,
                        )
                    handle.write(chunk)
            if written <= 0:
                raise WebApiValidationError("EMPTY_FILE", "Uploaded file is empty (0 bytes).", status_code=400)
            return temp_path, clean_fallback, {}, written
        except Exception:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    boundary_bytes = _extract_multipart_boundary(content_type)
    first_delim = b"--" + boundary_bytes
    part_delim = b"\r\n--" + boundary_bytes
    keep_tail = len(part_delim) + 4
    allowed_names = {str(x).strip() for x in expected_file_fields} if expected_file_fields else None

    buf = bytearray()
    temp_path: Optional[Path] = None
    captured_filename: str = ""
    captured_size: int = 0
    fields: Dict[str, str] = {}

    try:
        # Locate opening `--<boundary>`
        while True:
            pos = buf.find(first_delim)
            if pos != -1 and len(buf) >= pos + len(first_delim) + 2:
                if pos > MAX_MULTIPART_HEADER_BYTES:
                    raise WebApiValidationError(
                        "MALFORMED_MULTIPART",
                        "Multipart preamble exceeded maximum header size.",
                        status_code=400,
                    )
                after = bytes(buf[pos + len(first_delim) : pos + len(first_delim) + 2])
                if after == b"--":
                    raise WebApiValidationError("EMPTY_MULTIPART", "Multipart payload contained zero parts.", status_code=400)
                if after == b"\r\n":
                    del buf[: pos + len(first_delim) + 2]
                    break
                if after.startswith(b"\n"):
                    del buf[: pos + len(first_delim) + 1]
                    break
            elif pos == -1 and len(buf) > MAX_MULTIPART_HEADER_BYTES:
                raise WebApiValidationError(
                    "MALFORMED_MULTIPART",
                    "Multipart preamble exceeded maximum header size.",
                    status_code=400,
                )
            chunk = reader.read_chunk(min(eff_chunk, 65536))
            if not chunk:
                raise WebApiValidationError(
                    "MALFORMED_MULTIPART",
                    "Multipart opening boundary was not found in request body.",
                    status_code=400,
                )
            buf.extend(chunk)

        done_all_parts = False
        while not done_all_parts:
            # Read part headers up to `\r\n\r\n`
            while True:
                hdr_end = buf.find(b"\r\n\r\n")
                if hdr_end != -1:
                    break
                if len(buf) > MAX_MULTIPART_HEADER_BYTES:
                    raise WebApiValidationError(
                        "MALFORMED_MULTIPART",
                        "Multipart part headers exceeded 32 KiB limit.",
                        status_code=400,
                    )
                chunk = reader.read_chunk(min(eff_chunk, 65536))
                if not chunk:
                    raise WebApiValidationError(
                        "TRUNCATED_MULTIPART_UPLOAD",
                        "Multipart upload ended abruptly while reading part headers.",
                        status_code=400,
                    )
                buf.extend(chunk)

            raw_headers = bytes(buf[:hdr_end])
            del buf[: hdr_end + 4]
            field_name, part_filename, _part_ctype = _parse_part_headers(raw_headers)

            wants_this_file = (
                part_filename is not None
                and temp_path is None
                and (allowed_names is None or (field_name or "") in allowed_names)
            )

            if wants_this_file:
                assert part_filename is not None
                fd, cand_path = _create_0600_temp_file("platodoom_web_mp_", _safe_temp_suffix(part_filename))
                temp_path = cand_path
                captured_filename = part_filename
                written = 0
                with os.fdopen(fd, "wb") as handle:
                    while True:
                        idx = buf.find(part_delim)
                        if idx != -1 and (len(buf) >= idx + len(part_delim) + 2 or reader.remaining == 0):
                            if idx > 0:
                                written += idx
                                if written > eff_max:
                                    limit_mb = eff_max / (1024 * 1024)
                                    raise WebApiValidationError(
                                        "FILE_TOO_LARGE",
                                        f"File '{part_filename}' exceeds the {limit_mb:.0f} MiB upload limit.",
                                        status_code=413,
                                        details={"max_bytes": eff_max},
                                    )
                                handle.write(buf[:idx])
                            suffix2 = bytes(buf[idx + len(part_delim) : idx + len(part_delim) + 2])
                            if suffix2 == b"--":
                                del buf[: idx + len(part_delim) + 2]
                                done_all_parts = True
                                break
                            if suffix2 == b"\r\n":
                                del buf[: idx + len(part_delim) + 2]
                                break
                            if suffix2.startswith(b"\n"):
                                del buf[: idx + len(part_delim) + 1]
                                break

                        if len(buf) > keep_tail:
                            flush_n = len(buf) - keep_tail
                            written += flush_n
                            if written > eff_max:
                                limit_mb = eff_max / (1024 * 1024)
                                raise WebApiValidationError(
                                    "FILE_TOO_LARGE",
                                    f"File '{part_filename}' exceeds the {limit_mb:.0f} MiB upload limit.",
                                    status_code=413,
                                    details={"max_bytes": eff_max},
                                )
                            handle.write(buf[:flush_n])
                            del buf[:flush_n]

                        chunk = reader.read_chunk(eff_chunk)
                        if not chunk:
                            raise WebApiValidationError(
                                "TRUNCATED_MULTIPART_UPLOAD",
                                "Multipart file upload stream truncated before closing boundary.",
                                status_code=400,
                            )
                        buf.extend(chunk)
                captured_size = written
            else:
                # Text field or non-selected part
                is_text_field = part_filename is None and bool(field_name)
                field_buf = bytearray()
                while True:
                    idx = buf.find(part_delim)
                    if idx != -1 and (len(buf) >= idx + len(part_delim) + 2 or reader.remaining == 0):
                        if is_text_field and idx > 0:
                            rem_cap = max(0, MAX_FORM_FIELD_BYTES - len(field_buf))
                            if rem_cap > 0:
                                field_buf.extend(buf[: min(idx, rem_cap)])
                        suffix2 = bytes(buf[idx + len(part_delim) : idx + len(part_delim) + 2])
                        if suffix2 == b"--":
                            del buf[: idx + len(part_delim) + 2]
                            done_all_parts = True
                            break
                        if suffix2 == b"\r\n":
                            del buf[: idx + len(part_delim) + 2]
                            break
                        if suffix2.startswith(b"\n"):
                            del buf[: idx + len(part_delim) + 1]
                            break

                    if len(buf) > keep_tail:
                        flush_n = len(buf) - keep_tail
                        if is_text_field:
                            rem_cap = max(0, MAX_FORM_FIELD_BYTES - len(field_buf))
                            if rem_cap > 0:
                                field_buf.extend(buf[: min(flush_n, rem_cap)])
                        del buf[:flush_n]

                    chunk = reader.read_chunk(eff_chunk)
                    if not chunk:
                        raise WebApiValidationError(
                            "TRUNCATED_MULTIPART_UPLOAD",
                            "Multipart form field truncated before closing boundary.",
                            status_code=400,
                        )
                    buf.extend(chunk)

                if is_text_field and field_name:
                    fields[field_name] = field_buf.decode("utf-8", errors="replace").strip()

        reader.drain_small_tail()

        if temp_path is None:
            expected_hint = f" (expected field in {sorted(allowed_names)})" if allowed_names else ""
            raise WebApiValidationError(
                "MISSING_UPLOAD_FILE",
                f"No file field was included in multipart upload{expected_hint}.",
                status_code=400,
            )
        if captured_size <= 0:
            raise WebApiValidationError(
                "EMPTY_FILE",
                f"Uploaded file '{captured_filename}' is empty (0 bytes).",
                status_code=400,
            )
        return temp_path, captured_filename, fields, captured_size
    except Exception:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


# ---------------------------------------------------------------------------
# Staged Selfie Ortho Preview Store (Bounded TTL & Slot Eviction)
# ---------------------------------------------------------------------------
class WebOrthoPreviewStore:
    """
    Stages normalized `1024x1024` `#FFFFFF` RGB PNG ortho portraits inside an isolated `0o700`
    temporary root directory until the visitor clicks **Approve & Use** or **Retry**.
    Nothing touches `gs://<bucket>/refs/people/` until explicit approval.
    """

    def __init__(
        self,
        *,
        ttl_sec: float = DEFAULT_ORTHO_PREVIEW_TTL_SEC,
        max_items: int = DEFAULT_ORTHO_PREVIEW_MAX_ITEMS,
        root_dir: Optional[Path] = None,
    ) -> None:
        self.ttl_sec: float = max(30.0, float(ttl_sec))
        self.max_items: int = max(4, int(max_items))
        self._lock = threading.RLock()
        self._entries: "collections.OrderedDict[str, Dict[str, Any]]" = collections.OrderedDict()
        if root_dir is not None:
            self._root_dir = Path(root_dir).expanduser().resolve()
            self._root_dir.mkdir(parents=True, exist_ok=True)
            self._owns_root = False
        else:
            self._root_dir = Path(tempfile.mkdtemp(prefix="platodoom_web_ortho_stage_"))
            self._owns_root = True
        try:
            os.chmod(str(self._root_dir), 0o700)
        except OSError:
            pass
        atexit.register(self.close)

    @property
    def root_dir(self) -> Path:
        return self._root_dir

    def _validate_preview_id(self, preview_id: str) -> str:
        clean = str(preview_id or "").strip().lower()
        if not _PREVIEW_ID_RE.fullmatch(clean):
            raise WebApiValidationError(
                "INVALID_PREVIEW_ID",
                f"Invalid ortho preview_id '{preview_id}'.",
                status_code=400,
            )
        return clean

    def _remove_entry_unlocked(self, preview_id: str) -> bool:
        entry = self._entries.pop(preview_id, None)
        if entry is None:
            return False
        stage_dir = entry.get("stage_dir")
        if stage_dir:
            shutil.rmtree(str(stage_dir), ignore_errors=True)
        return True

    def sweep_expired(self, now_monotonic: Optional[float] = None) -> int:
        now_m = float(now_monotonic) if now_monotonic is not None else time.monotonic()
        evicted = 0
        with self._lock:
            expired_ids = [
                pid
                for pid, info in self._entries.items()
                if (now_m - float(info.get("created_monotonic") or 0.0)) > self.ttl_sec
            ]
            for pid in expired_ids:
                if self._remove_entry_unlocked(pid):
                    evicted += 1
            while len(self._entries) > self.max_items:
                oldest_pid = next(iter(self._entries))
                if self._remove_entry_unlocked(oldest_pid):
                    evicted += 1
        return evicted

    def create_preview(
        self,
        *,
        raw_filename: str,
        front_image_bytes: bytes,
        pose: str = "standing_neutral",
        api_key: Optional[str] = None,
        generator_fn: Optional[Callable[..., bytes]] = None,
        env: Optional[Mapping[str, str]] = None,
        config: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        from platodoom.films import FilmsValidationError, inspect_image_payload, sanitize_reference_filename
        from platodoom.person_ortho import (
            FatalGeminiAuthOrBillingError,
            TopologyValidationError,
            synthesize_frontal_person_ortho,
            validate_input_image_bytes,
        )

        self.sweep_expired()
        try:
            inspect_image_payload(front_image_bytes, raw_filename or "selfie.png", max_bytes=MAX_ORTHO_IMAGE_UPLOAD_BYTES)
            validate_input_image_bytes(front_image_bytes, filename=raw_filename or "selfie.png", label="front_image")
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc
        except ValueError as exc:
            raise WebApiValidationError("INVALID_SELFIE_IMAGE", str(exc), status_code=400) from exc

        resolved_key = str(api_key or "").strip()
        if not resolved_key and generator_fn is None:
            resolved_key, _ = resolve_compiler_gemini_api_key(config=config, env=env)
        if not resolved_key and generator_fn is None:
            raise WebApiError(
                "GEMINI_NOT_CONFIGURED",
                "Gemini API key is not configured on the SSH Server Mac.",
                status_code=503,
            )

        preview_id = f"ortho_{secrets.token_hex(12)}"
        stage_dir = self._root_dir / preview_id
        stage_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(str(stage_dir), 0o700)
        except OSError:
            pass

        clean_in = sanitize_reference_filename(raw_filename or "selfie.png")
        stem = Path(clean_in).stem
        if not stem.lower().endswith("_ortho"):
            stem = f"{stem}_ortho"
        target_filename = sanitize_reference_filename(f"{stem}.png", expected_ext=".png")

        norm_pose = _normalize_ortho_pose(pose)
        try:
            synth_res = synthesize_frontal_person_ortho(
                front_image_bytes=front_image_bytes,
                front_filename=clean_in,
                pose=norm_pose,
                api_key=resolved_key if generator_fn is None else None,
                output_dir=str(stage_dir),
                max_attempts=3,
                generator_fn=generator_fn,
            )
        except FatalGeminiAuthOrBillingError as exc:
            shutil.rmtree(str(stage_dir), ignore_errors=True)
            raise WebApiError(
                "GEMINI_AUTH_OR_BILLING_ERROR",
                f"Gemini API authentication or quota error: {exc}",
                status_code=502,
            ) from exc
        except TopologyValidationError as exc:
            shutil.rmtree(str(stage_dir), ignore_errors=True)
            raise WebApiValidationError(
                "ORTHO_TOPOLOGY_REJECTED",
                "Could not isolate a clean single full-body character from that photo. Please retry or try a clearer, unobstructed photo.",
                status_code=422,
                details={"reason_code": getattr(exc, "reason_code", "TOPOLOGY_FAILED"), "diagnostic": str(exc)},
            ) from exc
        except ValueError as exc:
            shutil.rmtree(str(stage_dir), ignore_errors=True)
            raise WebApiValidationError("INVALID_ORTHO_REQUEST", str(exc), status_code=400) from exc
        except Exception as exc:
            shutil.rmtree(str(stage_dir), ignore_errors=True)
            raise WebApiError(
                "ORTHO_SYNTHESIS_FAILED",
                f"Gemini frontal-ortho generation failed: {exc}",
                status_code=502,
            ) from exc

        out_path = Path(str(synth_res["output_path"]))
        if not out_path.is_file():
            shutil.rmtree(str(stage_dir), ignore_errors=True)
            raise WebApiError("ORTHO_OUTPUT_MISSING", "Ortho synthesis completed without staged PNG output.", status_code=500)

        try:
            os.chmod(str(out_path), 0o600)
        except OSError:
            pass

        now_mono = time.monotonic()
        meta: Dict[str, Any] = {
            "preview_id": preview_id,
            "preview_url": f"/api/web/ortho/preview/{preview_id}",
            "target_filename": target_filename,
            "output_path": out_path,
            "stage_dir": stage_dir,
            "pose": str(synth_res.get("pose") or pose or "standing_neutral"),
            "resolution": list(synth_res.get("resolution") or [1024, 1024]),
            "size_bytes": int(synth_res.get("size_bytes") or out_path.stat().st_size),
            "output_sha256": str(synth_res.get("output_sha256") or ""),
            "latency_ms": int(round(float(synth_res.get("latency_ms") or 0))),
            "attempts": int(synth_res.get("attempts") or 1),
            "created_at": _utc_now_iso(),
            "created_monotonic": now_mono,
        }
        with self._lock:
            self._entries[preview_id] = meta
            self._entries.move_to_end(preview_id)
            while len(self._entries) > self.max_items:
                oldest_pid = next(iter(self._entries))
                if oldest_pid == preview_id:
                    break
                self._remove_entry_unlocked(oldest_pid)

        return {
            "ok": True,
            "preview_id": preview_id,
            "preview_url": meta["preview_url"],
            "target_filename": target_filename,
            "pose": meta["pose"],
            "resolution": meta["resolution"],
            "size_bytes": meta["size_bytes"],
            "latency_ms": meta["latency_ms"],
            "attempts": meta["attempts"],
        }

    def get_preview_bytes(self, preview_id: str) -> Tuple[bytes, Dict[str, Any]]:
        pid = self._validate_preview_id(preview_id)
        self.sweep_expired()
        with self._lock:
            entry = self._entries.get(pid)
            if entry is None:
                raise WebApiValidationError(
                    "PREVIEW_NOT_FOUND",
                    "Selfie preview has expired or was already finalized. Please upload your photo again.",
                    status_code=404,
                )
            out_path = Path(entry["output_path"])
            if not out_path.is_file():
                self._remove_entry_unlocked(pid)
                raise WebApiValidationError(
                    "PREVIEW_NOT_FOUND",
                    "Staged selfie preview file is no longer available.",
                    status_code=404,
                )
            data = out_path.read_bytes()
            meta_copy = {k: v for k, v in entry.items() if k not in ("output_path", "stage_dir", "created_monotonic")}
            meta_copy["output_path"] = str(out_path)
            return data, meta_copy

    def pop_preview(self, preview_id: str) -> Optional[Tuple[bytes, Dict[str, Any]]]:
        pid = self._validate_preview_id(preview_id)
        self.sweep_expired()
        with self._lock:
            entry = self._entries.get(pid)
            if entry is None:
                return None
            out_path = Path(entry["output_path"])
            data = out_path.read_bytes() if out_path.is_file() else b""
            meta_copy = {k: v for k, v in entry.items() if k not in ("output_path", "stage_dir", "created_monotonic")}
            self._remove_entry_unlocked(pid)
            if not data:
                return None
            return data, meta_copy

    def discard_preview(self, preview_id: str) -> bool:
        pid = self._validate_preview_id(preview_id)
        with self._lock:
            return self._remove_entry_unlocked(pid)

    def close(self) -> None:
        with self._lock:
            pids = list(self._entries.keys())
            for pid in pids:
                self._remove_entry_unlocked(pid)
        if self._owns_root:
            shutil.rmtree(str(self._root_dir), ignore_errors=True)


# ---------------------------------------------------------------------------
# Core Website Backend Domain Service
# ---------------------------------------------------------------------------
class WebApiService:
    """
    Coordinates health checks, channel/library listings with public GCS URLs, immediate selfie
    ortho preview/approve/cancel, authoritative `<= 15.0s` `ffprobe` swap video uploads,
    single-owner async `HTTP 202` Custom Scene & Character Swap compilation + startup orphan
    reconciliation, crash-safe SQLite quota refunds, and FIFO job status.
    """

    def __init__(
        self,
        *,
        gcs_store: Optional[FilmsGCSStore] = None,
        channel_store: Optional[Any] = None,
        ortho_store: Optional[WebOrthoPreviewStore] = None,
        auth_store: Optional[SocialAuthStore] = None,
        config: Optional[Mapping[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        ortho_generator_fn: Optional[Callable[..., bytes]] = None,
        genai_client_fn: Optional[Callable[..., Any]] = None,
        transport_fn: Optional[Callable[..., Any]] = None,
        subprocess_fn: Optional[Callable[..., Any]] = None,
        orchestrator_trigger_fn: Optional[Callable[..., Dict[str, Any]]] = None,
        jwks_fetcher_fn: Optional[Callable[..., Any]] = None,
        compile_max_workers: Optional[int] = None,
        lock_dir: Optional[Path | str] = None,
        reconcile_on_startup: bool = False,
        watchdog_interval_sec: Optional[float] = None,
    ) -> None:
        self._env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
        self._runtime_cfg = resolve_web_api_config(
            env=self._env,
            bucket=(config.get("bucket") if isinstance(config, Mapping) else None),
            allowed_origins=(config.get("allowed_origins") if isinstance(config, Mapping) else None),
            auth_db_path=(config.get("auth_db_path") if isinstance(config, Mapping) else None),
            google_client_id=(config.get("google_client_id") if isinstance(config, Mapping) else None),
        )
        if isinstance(config, Mapping):
            for k, v in config.items():
                if v is not None:
                    self._runtime_cfg[str(k)] = v
            if config.get("auth_db_path") and not config.get("avatars_dir") and not self._env.get("PLATODOOM_AVATARS_DIR"):
                self._runtime_cfg["avatars_dir"] = str((Path(str(config["auth_db_path"])).expanduser().resolve().parent / "avatars"))

        if gcs_store is not None:
            self.gcs: FilmsGCSStore = gcs_store
        else:
            self.gcs = FilmsGCSStore(
                bucket=self._runtime_cfg.get("bucket"),
                project_id=str(self._runtime_cfg.get("project_id") or "986841091516"),
                credentials_path=self._runtime_cfg.get("credentials_path"),
                env=self._env,
            )

        if channel_store is not None:
            self._channel_store: Optional[Any] = channel_store
        else:
            self._channel_store = None

        self.ortho_store: WebOrthoPreviewStore = ortho_store or WebOrthoPreviewStore(
            ttl_sec=float(self._runtime_cfg.get("ortho_ttl_sec") or DEFAULT_ORTHO_PREVIEW_TTL_SEC),
            max_items=int(self._runtime_cfg.get("ortho_max_items") or DEFAULT_ORTHO_PREVIEW_MAX_ITEMS),
        )
        if auth_store is not None:
            self.auth_store: SocialAuthStore = auth_store
        else:
            quota_cfg = AuthQuotaConfig(
                anon_render_limit=int(self._runtime_cfg.get("anon_render_limit") or 1),
                anon_render_window_sec=int(self._runtime_cfg.get("anon_render_window_sec", 86400)),
                anon_ortho_limit=int(self._runtime_cfg.get("anon_ortho_limit") or 5),
                native_register_limit=int(self._runtime_cfg.get("native_register_limit") or 3),
                login_fail_limit=int(self._runtime_cfg.get("login_fail_limit") or 10),
                google_auth_limit=int(self._runtime_cfg.get("google_auth_limit") or 20),
                user_render_limit=int(self._runtime_cfg.get("user_render_limit") or 10),
                user_max_active_jobs=int(self._runtime_cfg.get("user_max_active_jobs") or 2),
                profile_update_limit=int(self._runtime_cfg.get("profile_update_limit") or 10),
            )
            eff_jwks_url = str(
                self._runtime_cfg.get("google_jwks_url")
                or self._env.get("PLATODOOM_GOOGLE_JWKS_URL")
                or GOOGLE_JWKS_URL
            ).strip()
            self.auth_store = SocialAuthStore(
                db_path=self._runtime_cfg["auth_db_path"],
                avatars_dir=self._runtime_cfg["avatars_dir"],
                google_client_id=str(self._runtime_cfg.get("google_client_id") or "").strip(),
                quota_config=quota_cfg,
                jwks_url=eff_jwks_url,
                jwks_fetcher_fn=jwks_fetcher_fn,
                env=self._env,
            )
        self._ortho_generator_fn = ortho_generator_fn
        self._genai_client_fn = genai_client_fn
        self._transport_fn = transport_fn
        self._subprocess_fn = subprocess_fn
        self._orchestrator_trigger_fn = orchestrator_trigger_fn

        eff_workers = max(
            1,
            min(
                8,
                int(
                    compile_max_workers
                    if compile_max_workers is not None
                    else (self._runtime_cfg.get("compile_max_workers") or DEFAULT_WEB_COMPILE_MAX_WORKERS)
                ),
            ),
        )
        self._compile_max_workers: int = eff_workers
        self._compile_executor: ThreadPoolExecutor = ThreadPoolExecutor(
            max_workers=eff_workers,
            thread_name_prefix="web-compile",
        )
        self._compile_lock_dir: Path = (
            Path(lock_dir).expanduser().resolve()
            if lock_dir is not None
            else (resolve_platodoom_home(self._env) / "locks").resolve()
        )
        self._compile_state_lock: threading.Lock = threading.Lock()
        self._active_compile_futures: Dict[str, Future] = {}
        self._active_cancel_tokens: Dict[str, CancellationToken] = {}
        self._pending_quota_reservations: Dict[str, QuotaReservation] = {}
        self._refunded_job_ids: set[str] = set()
        self._shutdown_event: threading.Event = threading.Event()
        self._watchdog_interval_sec: float = max(
            0.5,
            float(
                watchdog_interval_sec
                if watchdog_interval_sec is not None
                else (self._runtime_cfg.get("compile_watchdog_sec") or DEFAULT_WEB_COMPILE_WATCHDOG_SEC)
            ),
        )
        self._watchdog_thread: Optional[threading.Thread] = None
        self._workers_started: bool = False
        self._closed: bool = False

        if reconcile_on_startup:
            self.start_background_compile_workers()

    def _compiler_config_for_resolution(self) -> Dict[str, Any]:
        cfg: Dict[str, Any] = {"web_api": self._runtime_cfg}
        for passthrough in ("llm_providers", "films", "auth", "batch"):
            if isinstance(self._runtime_cfg.get(passthrough), Mapping):
                cfg[passthrough] = self._runtime_cfg[passthrough]
        if self._runtime_cfg.get("compiler_backend"):
            cfg["compiler_backend"] = self._runtime_cfg["compiler_backend"]
        return cfg

    def _resolve_compiler_spec(self) -> WebsiteCompilerSpec:
        return resolve_website_compiler_spec(
            config=self._compiler_config_for_resolution(),
            env=self._env,
            genai_client_fn=self._genai_client_fn,
        )

    def _assert_compiler_ready(self) -> WebsiteCompilerSpec:
        spec = self._resolve_compiler_spec()
        if not spec.configured:
            raise WebApiError(
                spec.missing_code or "GEMINI_API_KEY_MISSING",
                spec.missing_message or "Website LLM compiler credentials are not configured on the SSH Server Mac.",
                status_code=503,
            )
        return spec

    def _known_secrets(self) -> Tuple[str, ...]:
        extra: List[str] = []
        for key_name in ("PLATODOOM_GEMINI_API_KEY", "GEMINI_API_KEY"):
            val = str(self._env.get(key_name) or "").strip()
            if len(val) >= 4 and val not in extra:
                extra.append(val)
        try:
            resolved_k, _ = resolve_compiler_gemini_api_key(config=self._compiler_config_for_resolution(), env=self._env)
            if resolved_k and len(resolved_k) >= 4 and resolved_k not in extra:
                extra.append(resolved_k)
        except Exception:
            pass
        return collect_configured_secrets(
            config=self._compiler_config_for_resolution(),
            env=self._env,
            extra_secrets=extra,
        )

    def start_background_compile_workers(self) -> None:
        """
        Idempotently starts single-owner startup orphan reconciliation (`PENDING_COMPILE`)
        and the lightweight periodic watchdog thread inside `web_api.py`.
        """
        with self._compile_state_lock:
            if self._closed or self._workers_started or not self.bucket:
                return
            self._workers_started = True

            def _watchdog_loop() -> None:
                try:
                    self.reconcile_pending_compile_jobs(wait=False)
                except Exception as exc:
                    logger.warning(
                        "Non-fatal startup PENDING_COMPILE orphan reconciliation error: %s",
                        _redact_secrets(str(exc), self._known_secrets()),
                    )
                while not self._shutdown_event.wait(self._watchdog_interval_sec):
                    if self._closed:
                        break
                    try:
                        self.reconcile_pending_compile_jobs(wait=False)
                    except Exception as exc:
                        logger.warning(
                            "Non-fatal periodic PENDING_COMPILE watchdog error: %s",
                            _redact_secrets(str(exc), self._known_secrets()),
                        )

            self._watchdog_thread = threading.Thread(
                target=_watchdog_loop,
                name="web-compile-watchdog",
                daemon=True,
            )
            self._watchdog_thread.start()

    def wait_for_pending_compiles(self, timeout_sec: float = 30.0) -> bool:
        """Waits up to `timeout_sec` for all currently dispatched background compile futures to finish."""
        deadline = time.monotonic() + max(0.1, float(timeout_sec))
        while True:
            with self._compile_state_lock:
                futs = list(self._active_compile_futures.values())
            if not futs:
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                return False
            futures_wait(futs, timeout=min(0.25, remaining))

    def close(self, timeout_sec: float = 5.0) -> None:
        """
        Gracefully shuts down background compile workers (aborting active LLM sockets via
        `CancellationToken` while leaving interrupted GCS jobs in `PENDING_COMPILE` for
        startup recovery on next boot), joins watchdog thread, and closes local stores.
        """
        with self._compile_state_lock:
            if self._closed:
                return
            self._closed = True
            self._shutdown_event.set()
            tokens = list(self._active_cancel_tokens.values())
            watchdog = self._watchdog_thread

        for tok in tokens:
            try:
                tok.cancel("web_api_shutdown")
            except Exception:
                pass

        if watchdog is not None and watchdog.is_alive() and watchdog is not threading.current_thread():
            try:
                watchdog.join(timeout=min(2.0, max(0.2, float(timeout_sec))))
            except Exception:
                pass

        try:
            self._compile_executor.shutdown(wait=True, cancel_futures=True)
        except TypeError:
            self._compile_executor.shutdown(wait=True)
        except Exception:
            pass

        try:
            self.ortho_store.close()
        except Exception:
            pass
        try:
            self.auth_store.close()
        except Exception:
            pass

    def _dispatch_ondemand_orchestrator(self, queue_kind: str) -> Dict[str, Any]:
        """Non-blocking <= 2s wake-up of the Server Mac single-notebook orchestrator."""
        try:
            if self._orchestrator_trigger_fn is not None:
                return dict(self._orchestrator_trigger_fn(queue_kind=queue_kind))
            disabled = str(self._env.get("PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR") or "").strip().lower()
            if disabled in ("1", "true", "yes", "on"):
                return {"ok": True, "triggered": False, "reason": "disabled_by_env", "queue_kind": queue_kind}
            from platodoom.batch_orchestrator import trigger_ondemand_orchestrator

            return dict(trigger_ondemand_orchestrator(queue_kind=queue_kind, env=self._env))
        except Exception as exc:
            msg = _redact_secrets(str(exc), self._known_secrets())
            logger.warning("Non-fatal on-demand orchestrator wake-up error (%s): %s", queue_kind, msg)
            return {"ok": False, "triggered": False, "reason": "trigger_error", "error": msg, "queue_kind": queue_kind}

    @property
    def bucket(self) -> Optional[str]:
        return getattr(self.gcs, "bucket", None) or self._runtime_cfg.get("bucket")

    @property
    def gcs_public_host(self) -> str:
        return str(self._runtime_cfg.get("gcs_public_host") or GCS_PUBLIC_HOST).rstrip("/")

    @property
    def max_image_bytes(self) -> int:
        return int(self._runtime_cfg.get("max_image_bytes") or MAX_ORTHO_IMAGE_UPLOAD_BYTES)

    @property
    def max_video_bytes(self) -> int:
        return int(self._runtime_cfg.get("max_video_bytes") or MAX_VIDEO_UPLOAD_FILE_BYTES)

    @property
    def max_video_duration_sec(self) -> float:
        return float(self._runtime_cfg.get("max_video_duration_sec") or WEBSITE_MAX_VIDEO_DURATION_SEC)

    @property
    def video_duration_tolerance_sec(self) -> float:
        return float(self._runtime_cfg.get("video_duration_tolerance_sec") or WEBSITE_VIDEO_DURATION_TOLERANCE_SEC)

    def _ch_store(self) -> Any:
        if self._channel_store is None:
            from platodoom.channels import ChannelGCSStore

            self._channel_store = ChannelGCSStore(gcs_store=self.gcs, env=self._env)
        return self._channel_store

    def get_health(self) -> Dict[str, Any]:
        bucket = self.bucket
        gcs_configured = bool(bucket and getattr(self.gcs, "configured", bool(bucket)))
        gcs_reachable = False
        if gcs_configured:
            try:
                # Lightweight head probe on catalog (404 still proves GCS auth/network works)
                self.gcs.head_object(CATALOG_OBJECT_PATH)
                gcs_reachable = True
            except Exception:
                gcs_reachable = False

        key, _key_src = resolve_compiler_gemini_api_key(config=self._compiler_config_for_resolution(), env=self._env)
        compiler_spec = self._resolve_compiler_spec()
        gemini_configured = bool(key) or (self._genai_client_fn is not None) or (self._ortho_generator_fn is not None)
        compiler_configured = bool(compiler_spec.configured) or gemini_configured
        ffprobe_available = bool(shutil.which("ffprobe"))
        ready = bool(gcs_configured and gcs_reachable and compiler_configured)
        auth_enabled = bool(getattr(self, "auth_store", None))
        google_auth_enabled = bool(auth_enabled and self.auth_store.google_auth_enabled)
        with self._compile_state_lock:
            pending_compile_active = len(self._active_compile_futures)

        return {
            "ok": True,
            "status": "ready" if ready else "degraded",
            "bucket": bucket,
            "gcs_public_host": self.gcs_public_host,
            "gcs_configured": gcs_configured,
            "gcs_reachable": gcs_reachable,
            "gemini_configured": gemini_configured,
            "compiler_configured": compiler_configured,
            "compiler_backend": compiler_spec.provider_id,
            "compiler_model": compiler_spec.model_id,
            "pending_compile_active": pending_compile_active,
            "ffprobe_available": ffprobe_available,
            "auth_enabled": auth_enabled,
            "google_auth_enabled": google_auth_enabled,
            "anon_render_limit": int(self.auth_store.quota_config.anon_render_limit),
            "anon_render_window_sec": int(self.auth_store.quota_config.anon_render_window_sec),
            "max_swap_video_sec": self.max_video_duration_sec,
            "max_image_upload_bytes": self.max_image_bytes,
            "max_video_upload_bytes": self.max_video_bytes,
            "timestamp": _utc_now_iso(),
        }

    # -----------------------------------------------------------------------
    # FS-039 Part 2: Accounts, Sessions, Profiles, Avatars & Owner Jobs
    # -----------------------------------------------------------------------
    def register_user(
        self,
        payload: Mapping[str, Any],
        *,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        raw_token, user = self.auth_store.register_native(
            username=payload.get("username"),  # type: ignore[arg-type]
            password=payload.get("password"),  # type: ignore[arg-type]
            display_name=payload.get("display_name"),
            ip_key=ip_key,
            user_agent=user_agent,
        )
        return raw_token, {"ok": True, "user": user}

    def login_user(
        self,
        payload: Mapping[str, Any],
        *,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        raw_token, user = self.auth_store.login_native(
            username=payload.get("username"),  # type: ignore[arg-type]
            password=payload.get("password"),  # type: ignore[arg-type]
            ip_key=ip_key,
            user_agent=user_agent,
        )
        return raw_token, {"ok": True, "user": user}

    def auth_google(
        self,
        payload: Mapping[str, Any],
        *,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[Optional[str], Dict[str, Any]]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        res = self.auth_store.authenticate_google(
            id_token=payload.get("id_token"),  # type: ignore[arg-type]
            ip_key=ip_key,
            user_agent=user_agent,
        )
        if res.get("status") == "authenticated":
            return str(res["raw_token"]), {
                "ok": True,
                "status": "authenticated",
                "user": res["user"],
            }
        return None, {
            "ok": True,
            "status": "needs_username",
            "pending_token": res["pending_token"],
            "suggested_username": res["suggested_username"],
            "suggested_display_name": res["suggested_display_name"],
        }

    def complete_google_signup(
        self,
        payload: Mapping[str, Any],
        *,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        raw_token, user = self.auth_store.complete_google_signup(
            pending_token=payload.get("pending_token"),  # type: ignore[arg-type]
            username=payload.get("username"),  # type: ignore[arg-type]
            display_name=payload.get("display_name"),
            ip_key=ip_key,
            user_agent=user_agent,
        )
        return raw_token, {"ok": True, "user": user}

    def get_auth_me(
        self,
        *,
        user: Optional[Mapping[str, Any]],
        ip_key: str,
    ) -> Dict[str, Any]:
        uid = str(user["user_id"]) if isinstance(user, Mapping) and user.get("user_id") else None
        quota = self.auth_store.get_quota_summary(user_id=uid, ip_key=ip_key)
        return {
            "ok": True,
            "authenticated": bool(uid),
            "user": dict(user) if uid and isinstance(user, Mapping) else None,
            "quota": quota,
        }

    def logout_user(self, raw_token: Optional[str]) -> Dict[str, Any]:
        self.auth_store.logout_session(raw_token)
        return {"ok": True}

    def logout_all_user_sessions(self, user: Mapping[str, Any]) -> Dict[str, Any]:
        revoked = self.auth_store.logout_all_sessions(str(user["user_id"]))
        return {"ok": True, "revoked_count": revoked}

    def link_google_account(
        self,
        user: Mapping[str, Any],
        payload: Mapping[str, Any],
        *,
        ip_key: str,
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        providers = self.auth_store.link_google_identity(
            user_id=str(user["user_id"]),
            id_token=payload.get("id_token"),  # type: ignore[arg-type]
            ip_key=ip_key,
        )
        return {"ok": True, "providers": providers}

    def link_password_account(
        self,
        user: Mapping[str, Any],
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        providers = self.auth_store.link_password_identity(
            user_id=str(user["user_id"]),
            password=payload.get("password"),  # type: ignore[arg-type]
        )
        return {"ok": True, "providers": providers}

    def update_user_profile(
        self,
        user: Mapping[str, Any],
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)
        if "username" in payload or "username_lower" in payload:
            raise WebApiValidationError(
                "VALIDATION_ERROR",
                "Username (@handle) is immutable and cannot be changed.",
                status_code=400,
            )
        updated = self.auth_store.update_profile(
            user_id=str(user["user_id"]),
            display_name=payload["display_name"] if "display_name" in payload else _AUTH_UNSET,
            bio=payload["bio"] if "bio" in payload else _AUTH_UNSET,
        )
        return {"ok": True, "user": updated}

    def upload_user_avatar(
        self,
        user: Mapping[str, Any],
        *,
        temp_path: Path,
        file_size: int,
    ) -> Dict[str, Any]:
        actual_size = int(temp_path.stat().st_size) if temp_path.is_file() else int(file_size or 0)
        if actual_size <= 0:
            raise WebApiValidationError("INVALID_IMAGE", "Uploaded avatar file is empty.", status_code=400)
        if actual_size > MAX_AVATAR_UPLOAD_BYTES:
            raise WebApiValidationError(
                "PAYLOAD_TOO_LARGE",
                f"Avatar upload ({actual_size:,} bytes) exceeds the 5 MiB limit.",
                status_code=413,
            )
        raw_bytes = temp_path.read_bytes()
        res = self.auth_store.update_avatar(
            user_id=str(user["user_id"]),
            raw_image_bytes=raw_bytes,
        )
        return {
            "ok": True,
            "avatar_url": res["avatar_url"],
            "user": res["user"],
        }

    def get_avatar_bytes(self, avatar_id: str) -> Tuple[bytes, str]:
        return self.auth_store.get_avatar_bytes(avatar_id)

    def get_public_user_profile(self, handle: str) -> Dict[str, Any]:
        profile = self.auth_store.get_public_user(handle)
        return {"ok": True, "profile": profile}

    def _reconcile_user_active_jobs(self, user_id: str) -> None:
        """
        Reconciles active SQLite `user_jobs` rows against live GCS queue/archive state OUTSIDE
        any SQLite lock so renders completed asynchronously by Colab immediately free active slots.
        """
        active_rows = self.auth_store.list_user_jobs(user_id, limit=10, active_only=True)
        for row in active_rows:
            jid = str(row.get("batch_job_id") or "")
            if not jid or jid.startswith("res_"):
                continue
            try:
                live = self.get_job_status(jid, queue_kind=str(row.get("job_kind") or "episodes"))
                live_state = str(live.get("state") or "").strip().upper()
                if live_state and live_state != str(row.get("status") or "").strip().upper():
                    self.auth_store.update_user_job_status(jid, status=live_state)
            except WebApiError as exc:
                if exc.status_code == 404:
                    continue
            except Exception:
                continue

    def get_user_jobs(self, user: Mapping[str, Any], *, limit: int = 20) -> Dict[str, Any]:
        eff_limit = max(1, min(50, int(limit or 20)))
        rows = self.auth_store.list_user_jobs(str(user["user_id"]), limit=eff_limit, active_only=False)
        out_jobs: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            jid = str(item.get("batch_job_id") or "")
            cur_status = str(item.get("status") or "").strip().upper()
            if jid and cur_status in ACTIVE_JOB_STATUSES:
                try:
                    live = self.get_job_status(jid, queue_kind=str(item.get("job_kind") or "episodes"))
                    live_state = str(live.get("state") or cur_status).strip().upper()
                    if live_state != cur_status:
                        self.auth_store.update_user_job_status(jid, status=live_state)
                    item["status"] = live_state
                    item["status_label"] = live.get("status_label")
                    item["queue_position"] = live.get("queue_position")
                    item["progress"] = live.get("progress")
                    if live.get("outputs") is not None:
                        item["outputs"] = live.get("outputs")
                    if live.get("error") is not None:
                        item["error"] = live.get("error")
                except Exception:
                    pass
            out_jobs.append(item)
        return {"ok": True, "jobs": out_jobs}

    def list_channels(self) -> Dict[str, Any]:
        ch_store = self._ch_store()
        with ThreadPoolExecutor(max_workers=2) as pool:
            listing_fut = pool.submit(ch_store.list_channels, env=self._env)
            catalog_fut = pool.submit(ch_store.read_catalog)
            listing = listing_fut.result()
            catalog = catalog_fut.result()
        cat_channels = catalog.get("channels") if isinstance(catalog.get("channels"), Mapping) else {}
        entries = catalog.get("entries") if isinstance(catalog.get("entries"), list) else []

        # Pick newest visible poster per channel
        latest_poster_by_ch: Dict[str, Tuple[str, str]] = {}
        visible_counts: Dict[str, int] = {}
        total_counts: Dict[str, int] = {}
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            cid = str(entry.get("channel_id") or "").strip().lower()
            if not cid:
                continue
            total_counts[cid] = total_counts.get(cid, 0) + 1
            if bool(entry.get("hidden", False)):
                continue
            visible_counts[cid] = visible_counts.get(cid, 0) + 1
            poster_path = str(entry.get("poster_path") or "").strip()
            created_at = str(entry.get("created_at") or entry.get("updated_at") or "")
            if poster_path:
                prev = latest_poster_by_ch.get(cid)
                if prev is None or created_at >= prev[0]:
                    latest_poster_by_ch[cid] = (created_at, poster_path)

        bucket = self.bucket
        enriched_channels: List[Dict[str, Any]] = []
        for ch in listing.get("channels") or []:
            if not isinstance(ch, Mapping):
                continue
            cid = str(ch.get("channel_id") or "").strip().lower()
            cat_info = cat_channels.get(cid) if isinstance(cat_channels.get(cid), Mapping) else {}
            poster_tuple = latest_poster_by_ch.get(cid)
            poster_path = poster_tuple[1] if poster_tuple else None
            out_ch = copy.deepcopy(dict(ch))
            out_ch["video_count"] = int(cat_info.get("video_count") if cat_info.get("video_count") is not None else visible_counts.get(cid, 0))
            out_ch["total_video_count"] = int(
                cat_info.get("total_video_count") if cat_info.get("total_video_count") is not None else total_counts.get(cid, 0)
            )
            out_ch["aspect_ratio"] = str(out_ch.get("aspect_ratio") or "9:16")
            out_ch["poster_path"] = poster_path
            out_ch["public_poster_url"] = build_public_gcs_url(bucket, poster_path, gcs_public_host=self.gcs_public_host)
            enriched_channels.append(out_ch)

        return {
            "ok": True,
            "bucket": bucket,
            "gcs_public_host": self.gcs_public_host,
            "active_channel_id": str(listing.get("active_channel_id") or "knightcore"),
            "channels": enriched_channels,
        }

    def get_library(self, channel_id: Optional[str] = None) -> Dict[str, Any]:
        from platodoom.channels import (
            CANONICAL_CLIP_NUM_FRAMES,
            CHARACTER_SWAP_CHANNEL_ID,
            KNIGHTCORE_CHANNEL_ID,
            get_channel_kind,
            merge_channel_sets_and_shared_scenes,
            validate_channel_id,
        )
        from platodoom.visual_styles import list_visual_style_presets

        ch_store = self._ch_store()
        bucket = self.gcs.require_bucket()
        cid = validate_channel_id(str(channel_id or KNIGHTCORE_CHANNEL_ID))
        ch_kind = get_channel_kind(cid, env=self._env)
        want_channel_media = cid != CHARACTER_SWAP_CHANNEL_ID and ch_kind != "character_swap"

        # Execute O(1) prefix listings concurrently (refs/ + channel sets/ + channel music/),
        # avoiding O(N_episodes) episode/manifest downloads in `list_channel_assets()`.
        with ThreadPoolExecutor(max_workers=2) as pool:
            refs_fut = pool.submit(
                ch_store.list_reference_files,
                include_videos=True,
                include_voices=False,
                include_asset_subfolders=True,
            )
            ch_media_fut = (
                pool.submit(ch_store.list_channel_sets_and_music, cid)
                if want_channel_media
                else None
            )
            refs = refs_fut.result()
            ch_media = ch_media_fut.result() if ch_media_fut is not None else {"sets": [], "music": []}

        categories = refs.get("categories") or {}
        subfolders = refs.get("asset_subfolders") or {}

        people = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (categories.get("people") or [])
        ]
        props = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (subfolders.get("props") or [])
        ]
        weapons = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (subfolders.get("weapons") or [])
        ]
        vehicles = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (subfolders.get("vehicles") or [])
        ]
        all_assets = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (categories.get("assets") or [])
        ]
        styles_out: List[Dict[str, Any]] = []
        for it in (categories.get("styles") or []):
            enriched_style = enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            enriched_style["kind"] = "style"
            enriched_style["category"] = "styles"
            enriched_style["locked_retention_mode"] = "attribute_transfer"
            styles_out.append(enriched_style)
        # FS-050 §3.4: 100% pure native MiniMax-H3 video audio (zero video voice references offered)
        voices: List[Dict[str, Any]] = []

        max_vid_dur = self.max_video_duration_sec + self.video_duration_tolerance_sec
        videos: List[Dict[str, Any]] = []
        for raw_vid in categories.get("videos") or []:
            if not isinstance(raw_vid, Mapping):
                continue
            dur = raw_vid.get("duration_sec")
            if dur is not None:
                try:
                    if float(dur) > max_vid_dur:
                        continue
                except (TypeError, ValueError):
                    pass
            vid_copy = copy.deepcopy(dict(raw_vid))
            videos.append(enrich_public_gcs_item(vid_copy, bucket, gcs_public_host=self.gcs_public_host))

        merged_sets = merge_channel_sets_and_shared_scenes(
            ch_media.get("sets") or [],
            categories.get("scenes") or [],
        )
        sets_out = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in merged_sets
        ]
        music_out = [
            enrich_public_gcs_item(it, bucket, gcs_public_host=self.gcs_public_host)
            for it in (ch_media.get("music") or [])
        ]

        return {
            "ok": True,
            "bucket": bucket,
            "gcs_public_host": self.gcs_public_host,
            "channel_id": cid,
            "channel_kind": ch_kind,
            "people": people,
            "assets": {
                "props": props,
                "weapons": weapons,
                "vehicles": vehicles,
            },
            "all_assets": all_assets,
            "sets": sets_out,
            "styles": styles_out,
            "voices": voices,
            "music": music_out,
            "videos": videos,
            "visual_style_presets": list_visual_style_presets(),
            "render_profiles": {
                "scene": [
                    {
                        "id": "realism_30step",
                        "label": "30-Step Realism",
                        "steps": 30,
                        "uses_realism_lora": True,
                        "allows_stylized": False,
                    },
                    {
                        "id": "base_30step",
                        "label": "30-Step Base (Non-Realism)",
                        "steps": 30,
                        "uses_realism_lora": False,
                        "allows_stylized": True,
                    },
                    {
                        "id": "turbo_8step",
                        "label": "8-Step Turbo",
                        "steps": 8,
                        "uses_realism_lora": False,
                        "allows_stylized": True,
                    },
                ],
                "swap": [
                    {"id": "swap_hero_30step", "label": "30-Step Hero", "steps": 30},
                    {"id": "swap_turbo_8step", "label": "8-Step Turbo", "steps": 8},
                ],
            },
            "frame_options": list(CANONICAL_CLIP_NUM_FRAMES),
            "frame_roles": [
                {"id": "reference", "label": "Reference"},
                {"id": "start_frame", "label": "Start Frame"},
                {"id": "middle_frame", "label": "Middle Frame"},
                {"id": "end_frame", "label": "End Frame"},
            ],
            "retention_modes": [
                {"id": "auto", "label": "Auto"},
                {"id": "fully_preserved", "label": "Full"},
                {"id": "partially_preserved", "label": "Partial"},
                {"id": "attribute_transfer", "label": "Transfer"},
                {"id": "weak_reference", "label": "Weak"},
            ],
        }

    def create_ortho_preview(
        self,
        *,
        temp_path: Path,
        filename: str,
        pose: str = "standing_neutral",
        user: Optional[Mapping[str, Any]] = None,
        ip_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        file_size = int(temp_path.stat().st_size) if temp_path.is_file() else 0
        if file_size <= 0:
            raise WebApiValidationError("EMPTY_FILE", "Uploaded selfie image is empty (0 bytes).", status_code=400)
        if file_size > self.max_image_bytes:
            raise WebApiValidationError(
                "FILE_TOO_LARGE",
                f"Selfie image ({file_size:,} bytes) exceeds the 25 MiB limit.",
                status_code=413,
            )
        image_bytes = temp_path.read_bytes()

        reservation: Optional[QuotaReservation] = None
        if user is None:
            eff_ip = str(ip_key or DEFAULT_WEB_API_HOST)
            reservation = self.auth_store.reserve_anon_ortho_quota(eff_ip)

        try:
            return self.ortho_store.create_preview(
                raw_filename=filename,
                front_image_bytes=image_bytes,
                pose=pose,
                generator_fn=self._ortho_generator_fn,
                env=self._env,
            )
        except BaseException as exc:
            status = int(getattr(exc, "status_code", 500) or 500)
            if reservation is not None and (status >= 500 or not isinstance(exc, WebApiValidationError)):
                try:
                    self.auth_store.refund_rate_limit(reservation)
                except Exception:
                    pass
            raise

    def get_ortho_preview(self, preview_id: str) -> Tuple[bytes, Dict[str, Any]]:
        return self.ortho_store.get_preview_bytes(preview_id)

    def approve_ortho_preview(self, preview_id: str, filename: Optional[str] = None) -> Dict[str, Any]:
        from platodoom.films import sanitize_reference_filename

        bucket = self.gcs.require_bucket()
        png_bytes, meta = self.ortho_store.get_preview_bytes(preview_id)
        desired_name = str(filename or meta.get("target_filename") or "selfie_ortho.png").strip()
        clean_name = sanitize_reference_filename(desired_name, expected_ext=".png")
        target_object_path = f"refs/people/{clean_name}"

        fd, tmp_out = _create_0600_temp_file("platodoom_ortho_approve_", ".png")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(png_bytes)
            uploaded = self.gcs.put_file_streaming(
                target_object_path,
                tmp_out,
                content_type="image/png",
                conflict_policy="unique_suffix",
                custom_metadata={
                    "category": "people",
                    "width": "1024",
                    "height": "1024",
                    "ortho_normalized": "true",
                    "source": "website",
                },
            )
        finally:
            try:
                tmp_out.unlink(missing_ok=True)
            except OSError:
                pass

        # Discard staged preview ONLY after durable GCS upload succeeds
        self.ortho_store.discard_preview(preview_id)

        obj_path = str(uploaded.get("object_path") or target_object_path)
        final_name = str(uploaded.get("name") or Path(obj_path).name)
        item = enrich_public_gcs_item(
            {
                "id": str(uploaded.get("id") or encode_object_id(obj_path)),
                "object_path": obj_path,
                "gcs_uri": str(uploaded.get("gcs_uri") or f"gs://{bucket}/{obj_path}"),
                "generation": str(uploaded.get("generation") or ""),
                "name": final_name,
                "category": "people",
                "kind": "person",
                "media_kind": "image",
                "mime_type": "image/png",
                "size_bytes": int(uploaded.get("size_bytes") or len(png_bytes)),
                "width": 1024,
                "height": 1024,
                "ortho_normalized": True,
                "modified_time": str(uploaded.get("modified_time") or _utc_now_iso()),
            },
            bucket,
            gcs_public_host=self.gcs_public_host,
        )
        return {
            "ok": True,
            "approved": True,
            "preview_id": preview_id,
            "item": item,
        }

    def cancel_ortho_preview(self, preview_id: str) -> Dict[str, Any]:
        discarded = self.ortho_store.discard_preview(preview_id)
        return {
            "ok": True,
            "cancelled": True,
            "preview_id": str(preview_id or "").strip(),
            "discarded": discarded,
        }

    def upload_swap_video(
        self,
        *,
        temp_path: Path,
        filename: str,
        file_size: int,
        default_target_description: str = "",
    ) -> Dict[str, Any]:
        from platodoom.character_swap import inspect_video_file_with_ffprobe
        from platodoom.films import FilmsError, FilmsValidationError, sanitize_reference_filename

        bucket = self.gcs.require_bucket()
        if file_size <= 0 or not temp_path.is_file():
            raise WebApiValidationError("EMPTY_FILE", "Uploaded video file is empty (0 bytes).", status_code=400)
        if file_size > self.max_video_bytes:
            raise WebApiValidationError(
                "FILE_TOO_LARGE",
                f"Video file ({file_size:,} bytes) exceeds the {self.max_video_bytes // (1024 * 1024)} MiB upload limit.",
                status_code=413,
            )

        clean_name = sanitize_reference_filename(filename or "swap_clip.mp4")
        try:
            probed = inspect_video_file_with_ffprobe(
                temp_path,
                filename=clean_name,
                max_bytes=self.max_video_bytes,
                extract_thumbnail=False,
            )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc
        except FilmsError as exc:
            raise WebApiError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        dur_sec = float(probed["duration_sec"])
        hard_limit = self.max_video_duration_sec + self.video_duration_tolerance_sec
        if dur_sec > hard_limit:
            raise WebApiValidationError(
                "SWAP_DURATION_EXCEEDED",
                f"Videos must be {self.max_video_duration_sec:.0f} seconds or shorter — this clip is {dur_sec:.1f}s.",
                status_code=400,
                details={
                    "duration_sec": dur_sec,
                    "max_duration_sec": self.max_video_duration_sec,
                },
            )

        target_object_path = f"refs/videos/{probed['filename']}"
        custom_md: Dict[str, str] = {
            "category": "videos",
            "width": str(probed["width"]),
            "height": str(probed["height"]),
            "duration_sec": f"{dur_sec:.3f}",
            "fps": f"{float(probed['fps']):.3f}",
            "aspect_ratio": str(probed["aspect_ratio"]),
            "has_audio": "true" if probed["has_audio"] else "false",
            "source": "website",
        }
        clean_desc = str(default_target_description or "").strip()[:240]
        if clean_desc:
            custom_md["default_target_description"] = clean_desc

        uploaded = self.gcs.put_file_streaming(
            target_object_path,
            temp_path,
            content_type=str(probed["mime_type"]),
            conflict_policy="unique_suffix",
            custom_metadata=custom_md,
        )
        obj_path = str(uploaded.get("object_path") or target_object_path)
        final_name = str(uploaded.get("name") or Path(obj_path).name)

        item = enrich_public_gcs_item(
            {
                "id": str(uploaded.get("id") or encode_object_id(obj_path)),
                "object_path": obj_path,
                "gcs_uri": str(uploaded.get("gcs_uri") or f"gs://{bucket}/{obj_path}"),
                "generation": str(uploaded.get("generation") or ""),
                "name": final_name,
                "category": "videos",
                "kind": "video",
                "media_kind": "video",
                "mime_type": str(probed["mime_type"]),
                "size_bytes": int(uploaded.get("size_bytes") or file_size),
                "width": int(probed["width"]),
                "height": int(probed["height"]),
                "duration_sec": dur_sec,
                "fps": float(probed["fps"]),
                "has_audio": bool(probed["has_audio"]),
                "aspect_ratio": str(probed["aspect_ratio"]),
                "default_target_description": clean_desc,
                "modified_time": str(uploaded.get("modified_time") or _utc_now_iso()),
            },
            bucket,
            gcs_public_host=self.gcs_public_host,
        )
        return {
            "ok": True,
            "item": item,
        }

    def _normalize_scene_submission_payload(self, payload: Mapping[str, Any]) -> Tuple[str, Dict[str, Any]]:
        from platodoom.channels import (
            CANONICAL_CLIP_NUM_FRAMES,
            CHARACTER_SWAP_CHANNEL_ID,
            CLIP_NUM_FRAMES,
            KNIGHTCORE_CHANNEL_ID,
            assert_pure_native_video_audio,
            clip_duration_for_frames,
            compute_visual_slot_layout,
            get_channel_kind,
            resolve_aspect_ratio_dimensions,
            resolve_clip_realism_lora_active,
            resolve_effective_render_profile_for_style,
            resolve_render_profile,
            validate_channel_id,
            validate_clip_frame_roles,
            validate_clip_num_frames,
            validate_clip_reference_caps,
            validate_dialogue_mode,
        )
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import normalize_visual_retention_mode, resolve_visual_style

        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)

        # First gate (FS-050 §3.4 / EC-14): pure native MiniMax-H3 audio ONLY — fail fast 400 RETIRED_VOICE_MODE
        raw_scenario_texts = tuple(
            str(payload.get(k) or "")
            for k in ("scenario", "custom_scenario", "situation", "premise")
            if payload.get(k)
        )
        try:
            assert_pure_native_video_audio(
                voice_mode=payload.get("voice_mode"),
                voice_swap=payload.get("voice_swap"),
                voice_references=payload.get("voice_references"),
                voice_refs=payload.get("voice_refs"),
                voices=payload.get("voices"),
                dialogue_track=payload.get("dialogue_track"),
                prompt_texts=raw_scenario_texts,
                clip_index=1,
            )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc
        raw_dtrack = payload.get("dialogue_track")
        if isinstance(raw_dtrack, Mapping) and (
            bool(raw_dtrack.get("locked"))
            or str(raw_dtrack.get("object_path") or "").strip()
            or str(raw_dtrack.get("assembled_wav_path") or "").strip()
        ):
            raise WebApiValidationError(
                "RETIRED_VOICE_MODE",
                "precision_override / locked dialogue_track is retired for video pipelines (FS-050 §3.4). Use pure native MiniMax-H3 audio.",
                status_code=400,
                details={"field": "dialogue_track"},
            )

        # Public + Create strictly forbids multi-clip arrays and chaining (HTTP 400 PUBLIC_CHAINING_NOT_SUPPORTED).
        # Legacy scalar `clip_count` is ignored and locked to 1 for Spec 005 backward compatibility.
        if bool(payload.get("chain_from_previous")):
            raise WebApiValidationError(
                "PUBLIC_CHAINING_NOT_SUPPORTED",
                "Clip chaining is only available in local platodoom films Studio; public + Create generates a single native clip (<= 15s).",
                status_code=400,
            )
        raw_clips_arr = payload.get("clips")
        if isinstance(raw_clips_arr, list) and (
            len(raw_clips_arr) > 1
            or any(isinstance(c, Mapping) and bool(c.get("chain_from_previous")) for c in raw_clips_arr)
        ):
            raise WebApiValidationError(
                "PUBLIC_CHAINING_NOT_SUPPORTED",
                "Multi-clip or chained episodes are not supported on public + Create; submit a single native clip (<= 15s).",
                status_code=400,
            )

        try:
            cid = validate_channel_id(str(payload.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
            ch_kind = get_channel_kind(cid, env=self._env)
            if cid == CHARACTER_SWAP_CHANNEL_ID or ch_kind == "character_swap":
                raise WebApiValidationError(
                    "INVALID_SCENE_CHANNEL",
                    f"Channel '{cid}' is a Character Swap channel; select a Ref2VA scene channel for Custom Scene.",
                    status_code=400,
                )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        # Accept `visual_refs` / `visual_references` / `references` or split category arrays (including `styles`)
        raw_visuals = (
            payload.get("visual_refs")
            if payload.get("visual_refs") is not None
            else (
                payload.get("visual_references")
                if payload.get("visual_references") is not None
                else payload.get("references")
            )
        )
        visual_refs: List[Dict[str, Any]] = []
        if isinstance(raw_visuals, list):
            for entry in raw_visuals:
                if isinstance(entry, Mapping):
                    d = copy.deepcopy(dict(entry))
                    obj_p = str(d.get("object_path") or "").strip()
                    if str(d.get("kind") or "").strip().lower() == "style" or str(d.get("category") or "").strip().lower() == "styles" or obj_p.startswith("refs/styles/"):
                        d["kind"] = "style"
                        d["category"] = "styles"
                    visual_refs.append(d)
        else:
            for key, kind_val, cat_val in (
                ("people", "person", "people"),
                ("subjects", "person", "people"),
                ("assets", "prop", "assets"),
                ("items", "prop", "assets"),
                ("sets", "set", "sets"),
                ("styles", "style", "styles"),
            ):
                arr = payload.get(key)
                if isinstance(arr, list):
                    for entry in arr:
                        if isinstance(entry, Mapping):
                            d = copy.deepcopy(dict(entry))
                            d.setdefault("kind", kind_val)
                            d.setdefault("category", cat_val)
                            visual_refs.append(d)

        # Enforce FS-030 per-ref visual retention rules & lock style refs to attribute_transfer
        for vref in visual_refs:
            obj_p = str(vref.get("object_path") or "").strip()
            is_style_ref = (
                str(vref.get("kind") or "").strip().lower() == "style"
                or str(vref.get("category") or "").strip().lower() == "styles"
                or obj_p.startswith("refs/styles/")
            )
            raw_ret = vref.get("retention_mode") if "retention_mode" in vref else vref.get("retention_override")
            if is_style_ref:
                vref["kind"] = "style"
                vref["category"] = "styles"
                if raw_ret is not None and str(raw_ret).strip().lower() not in ("", "auto", "attribute_transfer", "transfer"):
                    raise WebApiValidationError(
                        "INVALID_RETENTION_MODE",
                        f"Style reference '{vref.get('label') or obj_p}' is locked to 'attribute_transfer' and cannot use '{raw_ret}'.",
                        status_code=400,
                        details={"retention_mode": raw_ret, "allowed": ["attribute_transfer"]},
                    )
                vref["retention_mode"] = "attribute_transfer"
                vref.pop("retention_override", None)
            elif raw_ret is not None and str(raw_ret).strip() != "":
                try:
                    norm_ret = normalize_visual_retention_mode(raw_ret, allow_auto=True)
                except ValueError as exc:
                    raise WebApiValidationError(
                        "INVALID_RETENTION_MODE",
                        str(exc),
                        status_code=400,
                        details={"retention_mode": raw_ret},
                    ) from exc
                vref["retention_mode"] = norm_ret
                vref.pop("retention_override", None)

        try:
            validate_clip_reference_caps(visual_refs, ())
            num_frames = validate_clip_num_frames(
                payload.get("num_frames"),
                allowed_frames=CANONICAL_CLIP_NUM_FRAMES,
                default=CLIP_NUM_FRAMES,
                allow_default_if_none=True,
            )
            visual_refs = validate_clip_frame_roles(
                visual_refs,
                visible_duration_sec=clip_duration_for_frames(num_frames),
                num_frames=num_frames,
                chain_from_previous=False,
                clip_index=1,
            )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        layout = compute_visual_slot_layout(visual_refs)
        style_slots: List[int] = list(layout["style_subject_slots"])

        # Resolve Visual Style (FS-028) & 3-Way Render Profile with deterministic stylized Realism lock-out
        try:
            eff_visual_style = resolve_visual_style(
                episode_style=payload.get("visual_style"),
                has_style_reference=bool(style_slots),
                style_ref_slots=style_slots,
            )
        except Exception as exc:
            raise WebApiValidationError("INVALID_VISUAL_STYLE", str(exc), status_code=400) from exc

        raw_rp = payload.get("render_profile") if payload.get("render_profile") is not None else payload.get("render_profile_id")
        if isinstance(raw_rp, Mapping):
            req_rp_str = str(raw_rp.get("profile_id") or "").strip()
        else:
            req_rp_str = str(raw_rp or "").strip()

        if req_rp_str.lower() in ("base_zero_lora", "non_realism", "base_non_realism", "30_step_base", "30-step-base"):
            req_rp_str = "base_30step"

        try:
            if req_rp_str:
                parsed_req_rp = resolve_render_profile(req_rp_str, strict=True, channel_kind="ref2va")
                if eff_visual_style.get("is_stylized") and parsed_req_rp.get("profile_id") == "realism_30step":
                    raise WebApiValidationError(
                        "STYLIZED_REALISM_CONFLICT",
                        "30-Step Realism cannot be combined with a stylized Visual Style or Style Reference. Choose 'base_30step' (30-Step Base / Non-Realism) or 'turbo_8step' (8-Step Turbo).",
                        status_code=400,
                        details={
                            "render_profile": "realism_30step",
                            "visual_style": eff_visual_style.get("preset") or eff_visual_style.get("label"),
                        },
                    )
            eff_rp_id_req = req_rp_str or ("base_30step" if eff_visual_style.get("is_stylized") else "realism_30step")
            resolved_rp = resolve_effective_render_profile_for_style(
                eff_rp_id_req,
                visual_style=eff_visual_style,
                channel_id=cid,
                env=self._env,
                strict=True,
            )
            raw_aspect = payload.get("aspect_ratio") or "9:16"
            aspect_info = resolve_aspect_ratio_dimensions(raw_aspect, render_profile=resolved_rp, strict=True)
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        # Validate Pure Native Dialogue Mode (zero voice-ref auto-lock)
        raw_dialogue = payload.get("dialogue_mode")
        if isinstance(raw_dialogue, bool):
            raw_dialogue = "dialogue_allowed" if raw_dialogue else "non_verbal_only"
        elif isinstance(raw_dialogue, str):
            low_d = raw_dialogue.strip().lower()
            if low_d in ("on", "true", "yes", "1"):
                raw_dialogue = "dialogue_allowed"
            elif low_d in ("off", "false", "no", "0"):
                raw_dialogue = "non_verbal_only"
        try:
            eff_dialogue_mode = validate_dialogue_mode(
                raw_dialogue if (raw_dialogue is not None and str(raw_dialogue).strip() != "") else "non_verbal_only",
                field_label="dialogue_mode",
                default="non_verbal_only",
            )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        # Per-clip Realism LoRA resolution (FS-050 EC-17): OFF on talking clips while preserving episode render_profile
        realism_lora_active = resolve_clip_realism_lora_active(
            resolved_rp,
            visual_style=eff_visual_style,
            dialogue_mode=eff_dialogue_mode,
        )

        raw_music = payload.get("music_ref") if payload.get("music_ref") is not None else payload.get("music")
        music_obj = copy.deepcopy(dict(raw_music)) if isinstance(raw_music, Mapping) else None

        try:
            human_meta = normalize_video_metadata(payload, strict=True)
        except GCSStorageError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=400, details=exc.details) from exc

        scenario = str(
            payload.get("scenario")
            or payload.get("custom_scenario")
            or payload.get("situation")
            or payload.get("premise")
            or ""
        ).strip()[:4000]

        normalized: Dict[str, Any] = {
            "channel_id": cid,
            "aspect_ratio": aspect_info["aspect_ratio"],
            "clip_count": 1,
            "num_frames": num_frames,
            "visual_style": eff_visual_style,
            "render_profile": str(resolved_rp["profile_id"]),
            "realism_lora_active": realism_lora_active,
            "dialogue_mode": eff_dialogue_mode,
            "voice_mode": "native",
            "visual_references": visual_refs,
            "voice_references": [],
            "music": music_obj,
            "scenario": scenario,
            "creator": human_meta["creator"],
            "title": human_meta["title"],
            "description": human_meta["description"],
            "source": "platodoomsocial",
        }
        if payload.get("rng_seed") is not None:
            normalized["rng_seed"] = int(payload["rng_seed"])
        if payload.get("seed") is not None:
            normalized["seed"] = int(payload["seed"])
        return cid, normalized

    def _build_pending_compile_response(
        self,
        *,
        job_doc: Mapping[str, Any],
        queue_kind: str,
        episode_id: str,
        utc_date: str,
        gcs_output_prefix: str,
        metadata_path: str,
        creator_handle: str,
        creator_user_id: Optional[str],
        quota_remaining: Optional[int],
    ) -> Dict[str, Any]:
        """
        Pure zero-GCS-I/O builder returning the deterministic `HTTP 202 Accepted` snapshot
        directly from `enq["job"]` (prevents redundant GCS reads and worker-race state drift).
        """
        jid = str(job_doc.get("batch_job_id") or "")
        progress = copy.deepcopy(
            job_doc.get("progress")
            if isinstance(job_doc.get("progress"), Mapping)
            else {"percent": 0, "stage": "pending_compile", "label": "Preparing Prompt"}
        )
        clean_job = {
            "batch_job_id": jid,
            "queue_kind": queue_kind,
            "queue_namespace": str(job_doc.get("queue_namespace") or SOCIAL_QUEUE_NAMESPACE),
            "state": "PENDING_COMPILE",
            "source": str(job_doc.get("source") or "platodoomsocial"),
            "channel_id": str(job_doc.get("channel_id") or ""),
            "channel_title": str(job_doc.get("channel_title") or ""),
            "aspect_ratio": str(job_doc.get("aspect_ratio") or "9:16"),
            "render_profile_id": str(job_doc.get("render_profile_id") or ""),
            "target_id": str(job_doc.get("target_id") or episode_id or ""),
            "gcs_output_prefix": gcs_output_prefix,
            "metadata_object_path": metadata_path,
            "episode_date": utc_date,
            "created_at": job_doc.get("created_at"),
            "queued_at": None,
            "updated_at": job_doc.get("updated_at") or job_doc.get("created_at"),
            "completed_at": None,
            "progress": progress,
        }
        return {
            "ok": True,
            "http_status": 202,
            "batch_job_id": jid,
            "queue_kind": queue_kind,
            "state": "PENDING_COMPILE",
            "status_label": self._human_status_label("PENDING_COMPILE", None),
            "queue_position": None,
            "queued_ahead": 0,
            "episode_id": episode_id,
            "date": utc_date,
            "gcs_prefix": gcs_output_prefix,
            "metadata_path": metadata_path,
            "creator_handle": creator_handle,
            "creator_user_id": creator_user_id,
            "quota_remaining": quota_remaining,
            "progress": progress,
            "outputs": None,
            "error": None,
            "job": clean_job,
        }

    def _reconstruct_quota_reservation_from_db(self, batch_job_id: str) -> Tuple[Optional[str], Optional[QuotaReservation]]:
        """
        Reads private 0o600 `social_auth.db` (`user_jobs` + `rate_limits`) to inspect the job's
        status and reconstruct exact `QuotaReservation` coordinates after a process crash/restart
        (zero visitor IP data ever written to public GCS).
        """
        with self.auth_store._read_conn() as conn:
            row = conn.execute(
                "SELECT batch_job_id, user_id, ip_key, status FROM user_jobs WHERE batch_job_id = ?",
                (batch_job_id,),
            ).fetchone()
            if row is None:
                return None, None
            cur_status = str(row["status"] or "").strip().upper()
            uid = row["user_id"]
            ip_k = str(row["ip_key"] or "").strip()
            if uid:
                bucket_key = f"user_render:{uid}"
                scope = "user"
                limit = int(self.auth_store.quota_config.user_render_limit)
                win_sec = int(self.auth_store.quota_config.user_render_window_sec)
            elif ip_k:
                bucket_key = f"anon_render:{ip_k}"
                scope = "anonymous"
                limit = int(self.auth_store.quota_config.anon_render_limit)
                win_sec = int(self.auth_store.quota_config.anon_render_window_sec)
            else:
                return cur_status, None

            rl_row = conn.execute(
                "SELECT bucket_key, count, window_start_epoch, window_sec FROM rate_limits WHERE bucket_key = ?",
                (bucket_key,),
            ).fetchone()
            if rl_row is None or int(rl_row["count"] or 0) <= 0:
                return cur_status, None
            cnt = int(rl_row["count"])
            res = QuotaReservation(
                scope=scope,
                bucket_key=bucket_key,
                window_start_epoch=int(rl_row["window_start_epoch"]),
                count=cnt,
                limit=limit,
                remaining=max(0, limit - cnt),
                window_sec=int(rl_row["window_sec"] or win_sec),
                provisional_job_id=None,
            )
            return cur_status, res

    def _refund_quota_for_failed_job_once(self, batch_job_id: str) -> bool:
        """
        At-most-once atomic SQLite `BEGIN IMMEDIATE` quota refund for failed background compiles
        (supports both in-memory reservations and crash-recovered jobs from private `social_auth.db`).
        """
        jid = str(batch_job_id or "").strip()
        if not jid:
            return False
        with self._compile_state_lock:
            if jid in self._refunded_job_ids:
                return False
            in_mem_res = self._pending_quota_reservations.pop(jid, None)
            now_iso = _utc_now_iso()
            refunded = False
            try:
                with self.auth_store._write_tx() as conn:
                    row = conn.execute(
                        "SELECT batch_job_id, user_id, ip_key, status FROM user_jobs WHERE batch_job_id = ?",
                        (jid,),
                    ).fetchone()
                    if row is not None and str(row["status"] or "").strip().upper() in ("FAILED", "CANCELLED"):
                        self._refunded_job_ids.add(jid)
                        return False

                    if row is not None:
                        conn.execute(
                            "UPDATE user_jobs SET status = 'FAILED', updated_at = ? WHERE batch_job_id = ?",
                            (now_iso, jid),
                        )

                    bucket_key = ""
                    window_start_epoch: Optional[int] = None
                    if in_mem_res is not None:
                        bucket_key = str(in_mem_res.bucket_key or "")
                        window_start_epoch = int(in_mem_res.window_start_epoch)
                    elif row is not None:
                        uid = row["user_id"]
                        ip_k = str(row["ip_key"] or "").strip()
                        if uid:
                            bucket_key = f"user_render:{uid}"
                        elif ip_k:
                            bucket_key = f"anon_render:{ip_k}"
                        if bucket_key:
                            rl_row = conn.execute(
                                "SELECT window_start_epoch, count FROM rate_limits WHERE bucket_key = ?",
                                (bucket_key,),
                            ).fetchone()
                            if rl_row is not None and int(rl_row["count"] or 0) > 0:
                                window_start_epoch = int(rl_row["window_start_epoch"])

                    if bucket_key and window_start_epoch is not None:
                        cur = conn.execute(
                            """
                            UPDATE rate_limits
                            SET count = count - 1, updated_at = ?
                            WHERE bucket_key = ? AND window_start_epoch = ? AND count > 0
                            """,
                            (now_iso, bucket_key, window_start_epoch),
                        )
                        refunded = int(cur.rowcount or 0) > 0
            except Exception as exc:
                logger.warning("Failed atomic SQLite quota refund for %s: %s", jid, exc)
                return False

            self._refunded_job_ids.add(jid)
            return refunded

    def _dispatch_background_compile(
        self,
        *,
        batch_job_id: str,
        queue_kind: str,
        job_path: str,
    ) -> Optional[Future]:
        jid = str(batch_job_id or "").strip()
        if not jid:
            return None
        with self._compile_state_lock:
            if self._closed or self._shutdown_event.is_set():
                return None
            existing = self._active_compile_futures.get(jid)
            if existing is not None and not existing.done():
                return None
            token = CancellationToken()
            self._active_cancel_tokens[jid] = token
            try:
                fut = self._compile_executor.submit(
                    self._compile_pending_job_worker,
                    jid,
                    str(queue_kind),
                    str(job_path),
                    token,
                )
            except RuntimeError:
                self._active_cancel_tokens.pop(jid, None)
                return None
            self._active_compile_futures[jid] = fut

        def _cleanup_future(done_fut: Future, target_jid: str = jid) -> None:
            with self._compile_state_lock:
                if self._active_compile_futures.get(target_jid) is done_fut:
                    self._active_compile_futures.pop(target_jid, None)
                self._active_cancel_tokens.pop(target_jid, None)

        fut.add_done_callback(_cleanup_future)
        return fut

    def _compile_pending_job_worker(
        self,
        batch_job_id: str,
        queue_kind: str,
        job_path: str,
        cancel_token: CancellationToken,
    ) -> Dict[str, Any]:
        """
        Single-owner background compile worker executed inside `WebApiService._compile_executor`:
          - Acquires per-job non-blocking POSIX `fcntl.flock` (`0` duplicate compiles across
            submissions, startup orphan reconciliation, watchdog ticks, and overlapping restarts).
          - Compiles with ZERO arbitrary wall-clock timeout via `gemini_compiler.py` ->
            `llm_providers.py` (`CancellationToken` aborts cleanly on server shutdown leaving the
            job in `PENDING_COMPILE` for next startup recovery).
          - On success: CAS `PENDING_COMPILE -> QUEUED`, update SQLite & `metadata.json`, and
            invoke `trigger_ondemand_orchestrator(queue_kind)`.
          - On fatal provider/server errors: scrub ALL configured secrets, mark GCS `FAILED`,
            update `metadata.json` (`"failed"`), and atomically refund visitor SQLite quota once.
        """
        from platodoom.films import FilmsError, FilmsValidationError

        if self._shutdown_event.is_set():
            return {"batch_job_id": batch_job_id, "status": "shutdown_deferred"}

        lock_fd = _acquire_nonblocking_compile_lock(self._compile_lock_dir, batch_job_id)
        if lock_fd is None:
            return {"batch_job_id": batch_job_id, "status": "skipped_locked"}

        known_secrets = self._known_secrets()
        ch_store = self._ch_store()
        gcs_output_prefix = ""

        def _sync_meta_status(status_val: str, extra: Optional[Mapping[str, Any]] = None) -> None:
            if gcs_output_prefix.startswith("platodoomsocial/"):
                updates: Dict[str, Any] = {"status": status_val}
                if extra:
                    updates.update(dict(extra))
                try:
                    write_social_metadata_json(
                        self.gcs,
                        gcs_output_prefix=gcs_output_prefix,
                        updates=updates,
                    )
                except Exception:
                    pass

        try:
            # Always read live GCS object (bypassing any cache) after acquiring flock
            doc, _ = self.gcs.get_json(job_path, default=None)
            if not isinstance(doc, Mapping):
                return {"batch_job_id": batch_job_id, "status": "missing"}
            cur_state = str(doc.get("state") or "").upper()
            if cur_state != "PENDING_COMPILE" or doc.get("cancel_requested"):
                with self._compile_state_lock:
                    self._pending_quota_reservations.pop(batch_job_id, None)
                return {"batch_job_id": batch_job_id, "status": f"skipped_{cur_state.lower()}"}

            if self._shutdown_event.is_set():
                return {"batch_job_id": batch_job_id, "status": "shutdown_deferred"}

            sub_payload = doc.get("submission_payload")
            if not isinstance(sub_payload, Mapping) and doc.get("submission_object_path"):
                loaded_sub, _ = self.gcs.get_json(str(doc["submission_object_path"]), default=None)
                if isinstance(loaded_sub, Mapping):
                    sub_payload = loaded_sub

            gcs_output_prefix = str(
                doc.get("gcs_output_prefix")
                or (sub_payload.get("gcs_output_prefix") if isinstance(sub_payload, Mapping) else "")
                or ""
            ).strip().strip("/")

            if not isinstance(sub_payload, Mapping):
                fail_or_requeue_batch_job(
                    self.gcs,
                    job_path,
                    lease_token=None,
                    error_code="MISSING_SUBMISSION_PAYLOAD",
                    message=f"PENDING_COMPILE job '{batch_job_id}' has no submission_payload or submission_object_path.",
                    stage="compiling",
                    retryable=False,
                )
                _sync_meta_status("failed")
                self._refund_quota_for_failed_job_once(batch_job_id)
                return {"batch_job_id": batch_job_id, "status": "failed", "error_code": "MISSING_SUBMISSION_PAYLOAD"}

            eff_qkind = "swap" if str(doc.get("queue_kind") or queue_kind).lower() == "swap" else "episodes"
            eff_cid = str(doc.get("channel_id") or sub_payload.get("channel_id") or ("character-swap" if eff_qkind == "swap" else "knightcore"))
            comp_cfg = self._compiler_config_for_resolution()

            if eff_qkind == "episodes":
                compiled_manifest = compile_website_custom_scene_submission(
                    ch_store,
                    sub_payload,
                    channel_id=eff_cid,
                    timeout_sec=None,
                    cancel_token=cancel_token,
                    config=comp_cfg,
                    env=self._env,
                    transport_fn=self._transport_fn,
                    subprocess_fn=self._subprocess_fn,
                    genai_client_fn=self._genai_client_fn,
                )
            else:
                compiled_manifest = compile_website_swap_submission(
                    ch_store,
                    sub_payload,
                    channel_id=eff_cid,
                    timeout_sec=None,
                    cancel_token=cancel_token,
                    config=comp_cfg,
                    env=self._env,
                    transport_fn=self._transport_fn,
                    subprocess_fn=self._subprocess_fn,
                    genai_client_fn=self._genai_client_fn,
                )

            transition_compiled_job_to_queued(
                ch_store,
                batch_job_id,
                queue_kind=eff_qkind,
                compiled_manifest=compiled_manifest,
                job_object_path_override=job_path,
            )
            with self._compile_state_lock:
                self._pending_quota_reservations.pop(batch_job_id, None)
            try:
                self.auth_store.update_user_job_status(batch_job_id, status="QUEUED")
            except Exception:
                pass
            compiled_rp_id = str(
                (compiled_manifest.get("render_profile") or {}).get("profile_id")
                or sub_payload.get("render_profile")
                or ""
            )
            _sync_meta_status("queued", extra={"render_profile": compiled_rp_id} if compiled_rp_id else None)
            self._dispatch_ondemand_orchestrator(eff_qkind)
            return {"batch_job_id": batch_job_id, "status": "queued"}

        except JobCancelledError:
            with self._compile_state_lock:
                self._pending_quota_reservations.pop(batch_job_id, None)
            try:
                self.auth_store.update_user_job_status(batch_job_id, status="CANCELLED")
            except Exception:
                pass
            return {"batch_job_id": batch_job_id, "status": "cancelled"}

        except FilmsValidationError as exc:
            redacted_msg = _redact_secrets(exc.message, known_secrets)
            try:
                fail_or_requeue_batch_job(
                    self.gcs,
                    job_path,
                    lease_token=None,
                    error_code=str(getattr(exc, "code", None) or "INVALID_SUBMISSION"),
                    message=redacted_msg,
                    stage="compiling",
                    retryable=False,
                )
            except Exception:
                pass
            _sync_meta_status("failed")
            with self._compile_state_lock:
                self._pending_quota_reservations.pop(batch_job_id, None)
            try:
                self.auth_store.update_user_job_status(batch_job_id, status="FAILED")
            except Exception:
                pass
            return {"batch_job_id": batch_job_id, "status": "failed", "error_code": exc.code}

        except (FatalGeminiAuthOrBillingError, LLMProviderError, FilmsError) as exc:
            err_code = str(getattr(exc, "code", None) or "COMPILE_FAILED")
            status_code = int(getattr(exc, "status_code", 502) or 502)
            # Clean server shutdown cancellation: leave GCS PENDING_COMPILE + 0 quota refund for next startup recovery
            if self._shutdown_event.is_set() and (err_code == "LLM_CANCELLED" or cancel_token.is_cancelled()):
                return {"batch_job_id": batch_job_id, "status": "shutdown_deferred"}

            redacted_msg = _redact_secrets(str(exc), known_secrets)
            is_provider_or_server_fault = (
                isinstance(exc, (FatalGeminiAuthOrBillingError, LLMProviderError))
                or err_code in _PROVIDER_OR_SERVER_ERROR_CODES
                or status_code in (401, 402, 403)
                or status_code >= 500
            )
            try:
                fail_or_requeue_batch_job(
                    self.gcs,
                    job_path,
                    lease_token=None,
                    error_code=err_code,
                    message=redacted_msg,
                    stage="compiling",
                    retryable=False,
                )
            except Exception:
                pass
            _sync_meta_status("failed")
            if is_provider_or_server_fault:
                self._refund_quota_for_failed_job_once(batch_job_id)
            else:
                with self._compile_state_lock:
                    self._pending_quota_reservations.pop(batch_job_id, None)
                try:
                    self.auth_store.update_user_job_status(batch_job_id, status="FAILED")
                except Exception:
                    pass
            logger.warning("Background compile failed for %s (%s): %s", batch_job_id, err_code, redacted_msg)
            return {"batch_job_id": batch_job_id, "status": "failed", "error_code": err_code}

        except Exception as exc:
            if self._shutdown_event.is_set() and cancel_token.is_cancelled():
                return {"batch_job_id": batch_job_id, "status": "shutdown_deferred"}
            redacted_msg = _redact_secrets(str(exc), known_secrets)
            try:
                fail_or_requeue_batch_job(
                    self.gcs,
                    job_path,
                    lease_token=None,
                    error_code="COMPILE_UNEXPECTED_ERROR",
                    message=redacted_msg,
                    stage="compiling",
                    retryable=False,
                )
            except Exception:
                pass
            _sync_meta_status("failed")
            self._refund_quota_for_failed_job_once(batch_job_id)
            logger.warning("Unexpected background compile error for %s: %s", batch_job_id, redacted_msg)
            return {"batch_job_id": batch_job_id, "status": "failed", "error_code": "COMPILE_UNEXPECTED_ERROR"}

        finally:
            _release_compile_lock(lock_fd)

    def reconcile_pending_compile_jobs(
        self,
        *,
        queue_scope: str = "all",
        wait: bool = False,
        timeout_sec: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Startup & watchdog orphan reconciler: discovers any `PENDING_COMPILE` jobs stranded in
        GCS after a crash/restart (plus raw `submissions/` bridges) and dispatches each onto
        `self._compile_executor` guarded by in-process dedup + per-job non-blocking `fcntl.flock`.
        """
        if self._shutdown_event.is_set() or self._closed or not self.bucket:
            return {
                "ok": True,
                "bridged_count": 0,
                "discovered_pending_count": 0,
                "dispatched_job_ids": [],
                "skipped_active_count": 0,
            }

        bridged = _bridge_raw_submissions_to_pending_queue(self.gcs)
        part = _list_and_partition_summaries(self.gcs, queue_scope=queue_scope)
        pending: List[Dict[str, Any]] = []
        for qkind in VALID_QUEUE_KINDS:
            for summary in part[qkind]:
                if summary["state"] == "PENDING_COMPILE":
                    pending.append(summary)

        pending.sort(key=lambda s: (str(s.get("created_at") or ""), str(s.get("batch_job_id") or "")))

        dispatched_ids: List[str] = []
        skipped_active = 0
        tracked_futures: List[Future] = []

        for cand in pending:
            jid = str(cand["batch_job_id"])
            qkind = str(cand["queue_kind"])
            obj_path = str(cand["object_path"])
            fut = self._dispatch_background_compile(
                batch_job_id=jid,
                queue_kind=qkind,
                job_path=obj_path,
            )
            if fut is not None:
                dispatched_ids.append(jid)
                tracked_futures.append(fut)
            else:
                skipped_active += 1
                with self._compile_state_lock:
                    existing = self._active_compile_futures.get(jid)
                if existing is not None:
                    tracked_futures.append(existing)

        if wait and tracked_futures:
            futures_wait(tracked_futures, timeout=timeout_sec)

        return {
            "ok": True,
            "bridged_count": bridged,
            "discovered_pending_count": len(pending),
            "dispatched_job_ids": dispatched_ids,
            "skipped_active_count": skipped_active,
        }

    def submit_custom_scene(
        self,
        payload: Mapping[str, Any],
        *,
        user: Optional[Mapping[str, Any]] = None,
        ip_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.gcs.require_bucket()
        cid, normalized_sub = self._normalize_scene_submission_payload(payload)

        # Upfront < 1ms compiler credential/provider availability gate (0 SQLite/GCS writes if unconfigured)
        self._assert_compiler_ready()

        # FS-039 §6.1 Anti-Impersonation Attribution Override (client-supplied creator is NEVER trusted on web)
        if isinstance(user, Mapping) and user.get("user_id"):
            eff_uid: Optional[str] = str(user["user_id"])
            eff_handle: str = str(user.get("username_lower") or "").strip().lower()
            eff_creator: str = str(user.get("username") or "").strip()
        else:
            eff_uid = None
            eff_handle = ""
            eff_creator = ""

        normalized_sub["creator"] = eff_creator
        normalized_sub["creator_user_id"] = eff_uid
        normalized_sub["creator_handle"] = eff_handle

        eff_ip = str(ip_key or DEFAULT_WEB_API_HOST)
        if eff_uid is not None:
            q_snap = self.auth_store.get_quota_summary(user_id=eff_uid, ip_key=eff_ip)
            if int(q_snap.get("active_jobs", 0)) >= int(q_snap.get("max_active_jobs", 2)):
                self._reconcile_user_active_jobs(eff_uid)

        # Atomic SQLite BEGIN IMMEDIATE quota check-and-increment + provisional active-job reservation
        reservation = self.auth_store.reserve_render_quota(
            user_id=eff_uid,
            ip_key=eff_ip,
            job_kind="episodes",
            channel_id=cid,
            title=normalized_sub["title"],
            creator_handle=eff_handle,
        )

        # Anchor collision-resistant episode_id and creation UTC date once (midnight-rollover safe)
        episode_id, utc_date, utc_iso = generate_social_episode_id()
        gcs_output_prefix = build_social_episode_prefix(episode_id, utc_date)
        metadata_path = f"{gcs_output_prefix}/metadata.json"

        normalized_sub["episode_id"] = episode_id
        normalized_sub["target_id"] = episode_id
        normalized_sub["date"] = utc_date
        normalized_sub["created_at"] = utc_iso
        normalized_sub["gcs_output_prefix"] = gcs_output_prefix
        normalized_sub["metadata_object_path"] = metadata_path

        # Stage metadata.json + durable PENDING_COMPILE job (auto-refund quota on any pre-enqueue error)
        try:
            write_social_metadata_json(
                self.gcs,
                gcs_output_prefix=gcs_output_prefix,
                updates={
                    "episode_id": episode_id,
                    "channel_id": cid,
                    "video_kind": "scene",
                    "creator": normalized_sub["creator"],
                    "creator_user_id": eff_uid,
                    "creator_handle": eff_handle,
                    "title": normalized_sub["title"],
                    "description": normalized_sub["description"],
                    "time": utc_iso,
                    "date": utc_date,
                    "render_profile": normalized_sub["render_profile"],
                    "source": "platodoomsocial",
                    "gcs_prefix": gcs_output_prefix,
                    "status": "pending_compile",
                    "updated_at": utc_iso,
                },
            )

            submission_id = str(payload.get("submission_id") or "").strip() or None
            enq = enqueue_website_submission_job(
                self.gcs,
                queue_kind="episodes",
                channel_id=cid,
                submission_payload=normalized_sub,
                submission_id=submission_id,
                queue_namespace=SOCIAL_QUEUE_NAMESPACE,
                source="platodoomsocial",
                gcs_output_prefix=gcs_output_prefix,
                metadata_object_path=metadata_path,
                episode_date=utc_date,
            )
        except BaseException:
            try:
                self.auth_store.refund_render_quota(reservation)
            except Exception:
                pass
            raise

        batch_job_id = str(enq["batch_job_id"])
        job_path = str(enq["object_path"])

        self.auth_store.finalize_reserved_job(
            reservation,
            batch_job_id=batch_job_id,
            episode_id=episode_id,
            gcs_output_prefix=gcs_output_prefix,
            status="PENDING_COMPILE",
            user_id=eff_uid,
            creator_handle=eff_handle,
            ip_key=eff_ip,
            job_kind="episodes",
            channel_id=cid,
            title=normalized_sub["title"],
        )

        post_res = QuotaReservation(
            scope=reservation.scope,
            bucket_key=reservation.bucket_key,
            window_start_epoch=reservation.window_start_epoch,
            count=reservation.count,
            limit=reservation.limit,
            remaining=reservation.remaining,
            window_sec=reservation.window_sec,
            provisional_job_id=None,
        )
        with self._compile_state_lock:
            self._pending_quota_reservations[batch_job_id] = post_res

        # Build deterministic HTTP 202 snapshot BEFORE background worker dispatch (0 extra GCS calls, 0 race)
        response_payload = self._build_pending_compile_response(
            job_doc=enq["job"],
            queue_kind="episodes",
            episode_id=episode_id,
            utc_date=utc_date,
            gcs_output_prefix=gcs_output_prefix,
            metadata_path=metadata_path,
            creator_handle=eff_handle,
            creator_user_id=eff_uid,
            quota_remaining=reservation.remaining,
        )
        self._dispatch_background_compile(
            batch_job_id=batch_job_id,
            queue_kind="episodes",
            job_path=job_path,
        )
        return response_payload

    def _normalize_swap_submission_payload(self, payload: Mapping[str, Any]) -> Dict[str, Any]:
        from platodoom.channels import assert_pure_native_video_audio
        from platodoom.character_swap import resolve_character_swap_profile
        from platodoom.films import FilmsValidationError

        if not isinstance(payload, Mapping):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "Request body must be a JSON object.", status_code=400)

        # Pure native audio gate: fail fast 400 RETIRED_VOICE_MODE on retired voice fields or <Audio N>
        raw_swap_texts = tuple(
            str(payload.get(k) or "")
            for k in ("instruction", "raw_instruction", "target_description", "sam_target")
            if payload.get(k)
        )
        try:
            assert_pure_native_video_audio(
                voice_mode=payload.get("voice_mode"),
                voice_swap=payload.get("voice_swap"),
                voice_references=payload.get("voice_references"),
                voice_refs=payload.get("voice_refs"),
                voices=payload.get("voices"),
                dialogue_track=payload.get("dialogue_track"),
                prompt_texts=raw_swap_texts,
            )
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        # Hard single-character invariant: reject multi-character arrays
        for multi_key in ("characters", "character_images", "extra_pictures", "visual_refs", "visual_references", "references"):
            val = payload.get(multi_key)
            if isinstance(val, list) and len(val) != 1:
                raise WebApiValidationError(
                    "SINGLE_CHARACTER_PASS_ONLY",
                    "Character Swap accepts strictly 1 character reference at a time.",
                    status_code=400,
                )

        raw_char = payload.get("character_image")
        if raw_char is None and isinstance(payload.get("characters"), list) and len(payload["characters"]) == 1:
            raw_char = payload["characters"][0]
        if not isinstance(raw_char, Mapping) or not (raw_char.get("object_path") or raw_char.get("gcs_uri") or raw_char.get("id")):
            raise WebApiValidationError(
                "MISSING_CHARACTER_IMAGE",
                "Select or upload exactly 1 reference character before submitting Character Swap.",
                status_code=400,
            )

        if isinstance(payload.get("videos"), list) and len(payload["videos"]) != 1:
            raise WebApiValidationError(
                "SINGLE_VIDEO_ONLY",
                "Character Swap accepts strictly 1 source video.",
                status_code=400,
            )
        raw_video = payload.get("source_video")
        if raw_video is None and isinstance(payload.get("videos"), list) and len(payload["videos"]) == 1:
            raw_video = payload["videos"][0]
        if not isinstance(raw_video, Mapping) or not (raw_video.get("object_path") or raw_video.get("gcs_uri") or raw_video.get("id")):
            raise WebApiValidationError(
                "MISSING_SOURCE_VIDEO",
                "Select or upload a source video (15 seconds or shorter) before submitting Character Swap.",
                status_code=400,
            )

        raw_sam = payload.get("sam_config") if isinstance(payload.get("sam_config"), Mapping) else {}
        target_desc = str(
            payload.get("target_description")
            or payload.get("sam_target")
            or raw_sam.get("target_description")
            or ""
        ).strip()[:500]
        if not target_desc:
            raise WebApiValidationError(
                "MISSING_SAM_TARGET_DESCRIPTION",
                "Please specify which character in the video should be swapped (e.g. 'person in red jacket on the left').",
                status_code=400,
            )

        video_copy = copy.deepcopy(dict(raw_video))
        dur_raw = video_copy.get("duration_sec")
        if dur_raw is not None and str(dur_raw).strip() != "":
            try:
                dur_f = float(dur_raw)
            except (TypeError, ValueError) as exc:
                raise WebApiValidationError("INVALID_VIDEO_DURATION", f"Invalid duration_sec: {dur_raw!r}", status_code=400) from exc
            if dur_f > self.max_video_duration_sec + self.video_duration_tolerance_sec:
                raise WebApiValidationError(
                    "SWAP_DURATION_EXCEEDED",
                    f"Videos must be {self.max_video_duration_sec:.0f} seconds or shorter — this clip is {dur_f:.1f}s.",
                    status_code=400,
                    details={"duration_sec": dur_f, "max_duration_sec": self.max_video_duration_sec},
                )

        # Validate optional render_profile (swap_hero_30step default or swap_turbo_8step; zero r34l1sm)
        raw_rp = payload.get("render_profile") if payload.get("render_profile") is not None else payload.get("render_profile_id")
        if isinstance(raw_rp, Mapping):
            req_swap_rp = str(raw_rp.get("profile_id") or "").strip()
        else:
            req_swap_rp = str(raw_rp or "").strip()
        try:
            resolved_swap_rp = resolve_character_swap_profile(req_swap_rp or "swap_hero_30step", strict=True)
        except FilmsValidationError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=exc.status_code, details=exc.details) from exc

        try:
            human_meta = normalize_video_metadata(payload, strict=True)
        except GCSStorageError as exc:
            raise WebApiValidationError(exc.code, exc.message, status_code=400, details=exc.details) from exc

        normalized: Dict[str, Any] = {
            "channel_id": "character-swap",
            "character_image": copy.deepcopy(dict(raw_char)),
            "source_video": video_copy,
            "target_description": target_desc,
            "swap_style": "meld",
            "execution_mode": "full_swap",
            "render_profile": str(resolved_swap_rp["profile_id"]),
            "creator": human_meta["creator"],
            "title": human_meta["title"],
            "description": human_meta["description"],
            "source": "platodoomsocial",
        }
        if payload.get("instruction"):
            normalized["instruction"] = str(payload["instruction"]).strip()[:2000]
        if payload.get("seed") is not None:
            normalized["seed"] = int(payload["seed"])
        return normalized

    def submit_character_swap(
        self,
        payload: Mapping[str, Any],
        *,
        user: Optional[Mapping[str, Any]] = None,
        ip_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        self.gcs.require_bucket()
        normalized_sub = self._normalize_swap_submission_payload(payload)

        # Upfront < 1ms compiler credential/provider availability gate (0 SQLite/GCS writes if unconfigured)
        self._assert_compiler_ready()

        # FS-039 §6.1 Anti-Impersonation Attribution Override
        if isinstance(user, Mapping) and user.get("user_id"):
            eff_uid: Optional[str] = str(user["user_id"])
            eff_handle: str = str(user.get("username_lower") or "").strip().lower()
            eff_creator: str = str(user.get("username") or "").strip()
        else:
            eff_uid = None
            eff_handle = ""
            eff_creator = ""

        normalized_sub["creator"] = eff_creator
        normalized_sub["creator_user_id"] = eff_uid
        normalized_sub["creator_handle"] = eff_handle

        eff_ip = str(ip_key or DEFAULT_WEB_API_HOST)
        if eff_uid is not None:
            q_snap = self.auth_store.get_quota_summary(user_id=eff_uid, ip_key=eff_ip)
            if int(q_snap.get("active_jobs", 0)) >= int(q_snap.get("max_active_jobs", 2)):
                self._reconcile_user_active_jobs(eff_uid)

        reservation = self.auth_store.reserve_render_quota(
            user_id=eff_uid,
            ip_key=eff_ip,
            job_kind="swap",
            channel_id="character-swap",
            title=normalized_sub["title"],
            creator_handle=eff_handle,
        )

        episode_id, utc_date, utc_iso = generate_social_episode_id()
        gcs_output_prefix = build_social_episode_prefix(episode_id, utc_date)
        metadata_path = f"{gcs_output_prefix}/metadata.json"

        normalized_sub["job_id"] = episode_id
        normalized_sub["episode_id"] = episode_id
        normalized_sub["target_id"] = episode_id
        normalized_sub["date"] = utc_date
        normalized_sub["created_at"] = utc_iso
        normalized_sub["gcs_output_prefix"] = gcs_output_prefix
        normalized_sub["metadata_object_path"] = metadata_path

        try:
            write_social_metadata_json(
                self.gcs,
                gcs_output_prefix=gcs_output_prefix,
                updates={
                    "episode_id": episode_id,
                    "channel_id": "character-swap",
                    "video_kind": "swap",
                    "creator": normalized_sub["creator"],
                    "creator_user_id": eff_uid,
                    "creator_handle": eff_handle,
                    "title": normalized_sub["title"],
                    "description": normalized_sub["description"],
                    "time": utc_iso,
                    "date": utc_date,
                    "render_profile": normalized_sub["render_profile"],
                    "source": "platodoomsocial",
                    "gcs_prefix": gcs_output_prefix,
                    "status": "pending_compile",
                    "updated_at": utc_iso,
                },
            )

            submission_id = str(payload.get("submission_id") or "").strip() or None
            enq = enqueue_website_submission_job(
                self.gcs,
                queue_kind="swap",
                channel_id="character-swap",
                submission_payload=normalized_sub,
                submission_id=submission_id,
                queue_namespace=SOCIAL_QUEUE_NAMESPACE,
                source="platodoomsocial",
                gcs_output_prefix=gcs_output_prefix,
                metadata_object_path=metadata_path,
                episode_date=utc_date,
            )
        except BaseException:
            try:
                self.auth_store.refund_render_quota(reservation)
            except Exception:
                pass
            raise

        batch_job_id = str(enq["batch_job_id"])
        job_path = str(enq["object_path"])

        self.auth_store.finalize_reserved_job(
            reservation,
            batch_job_id=batch_job_id,
            episode_id=episode_id,
            gcs_output_prefix=gcs_output_prefix,
            status="PENDING_COMPILE",
            user_id=eff_uid,
            creator_handle=eff_handle,
            ip_key=eff_ip,
            job_kind="swap",
            channel_id="character-swap",
            title=normalized_sub["title"],
        )

        post_res = QuotaReservation(
            scope=reservation.scope,
            bucket_key=reservation.bucket_key,
            window_start_epoch=reservation.window_start_epoch,
            count=reservation.count,
            limit=reservation.limit,
            remaining=reservation.remaining,
            window_sec=reservation.window_sec,
            provisional_job_id=None,
        )
        with self._compile_state_lock:
            self._pending_quota_reservations[batch_job_id] = post_res

        response_payload = self._build_pending_compile_response(
            job_doc=enq["job"],
            queue_kind="swap",
            episode_id=episode_id,
            utc_date=utc_date,
            gcs_output_prefix=gcs_output_prefix,
            metadata_path=metadata_path,
            creator_handle=eff_handle,
            creator_user_id=eff_uid,
            quota_remaining=reservation.remaining,
        )
        self._dispatch_background_compile(
            batch_job_id=batch_job_id,
            queue_kind="swap",
            job_path=job_path,
        )
        return response_payload

    def _find_archived_job(self, jid: str, queue_kind: Optional[str] = None) -> Optional[Tuple[str, Dict[str, Any]]]:
        candidates = (
            [normalize_queue_kind(queue_kind)]
            if queue_kind
            else (["swap", "episodes"] if jid.startswith("bjs_") else ["episodes", "swap"])
        )
        suffix = f"/{jid}.json"
        # Probe platodoomsocial/queue/archive/ first
        social_listed = self.gcs.list_objects(f"{SOCIAL_QUEUE_PREFIX}archive/", max_results=300)
        for meta in social_listed.get("items") or []:
            opath = str(meta.get("object_path") or "")
            if opath.endswith(suffix):
                doc, _ = self.gcs.get_json(opath, default=None)
                if isinstance(doc, dict):
                    found_qk = str(doc.get("queue_kind") or ("swap" if jid.startswith("bjs_") else "episodes"))
                    if queue_kind is None or found_qk == candidates[0]:
                        return found_qk, doc
        for qk in candidates:
            listed = self.gcs.list_objects(f"queue/{qk}/archive/", max_results=300)
            for meta in listed.get("items") or []:
                opath = str(meta.get("object_path") or "")
                if opath.endswith(suffix):
                    doc, _ = self.gcs.get_json(opath, default=None)
                    if isinstance(doc, dict):
                        return qk, doc
        return None

    @staticmethod
    def _human_status_label(state: str, queue_position: Optional[int]) -> str:
        st = str(state or "").upper()
        if st == "PENDING_COMPILE":
            return "Preparing Prompt"
        if st == "QUEUED":
            if queue_position and queue_position >= 1:
                return f"Queued — #{queue_position} in line"
            return "Queued"
        if st == "CLAIMED":
            return "Booting Renderer"
        if st in ("RENDERING", "POST_PROCESSING"):
            return "Rendering"
        if st == "COMPLETED":
            return "Live in Feed!"
        if st == "FAILED":
            return "Failed"
        if st == "CANCELLED":
            return "Cancelled"
        return st or "Unknown"

    def get_job_status(self, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]:
        bucket = self.gcs.require_bucket()
        jid = validate_batch_job_id(batch_job_id)

        job_doc: Optional[Dict[str, Any]] = None
        qkind: str = "episodes"
        queue_position: Optional[int] = None

        try:
            qkind, obj_path = resolve_batch_job_location(self.gcs, jid, queue_kind=queue_kind)
            queue_snapshot = list_batch_queue_jobs(
                self.gcs,
                queue_kind=qkind,
                include_completed=True,
                limit=500,
            )
            for candidate in queue_snapshot.get(qkind) or []:
                if isinstance(candidate, Mapping) and str(candidate.get("batch_job_id") or "") == jid:
                    job_doc = copy.deepcopy(dict(candidate))
                    raw_pos = candidate.get("fifo_position")
                    queue_position = int(raw_pos) if isinstance(raw_pos, int) and raw_pos >= 1 else None
                    break
            if job_doc is None:
                fetched, _ = self.gcs.get_json(obj_path, default=None)
                if isinstance(fetched, dict):
                    job_doc = fetched
        except BatchQueueError as exc:
            if exc.status_code == 404:
                archived = self._find_archived_job(jid, queue_kind=queue_kind)
                if archived is not None:
                    qkind, job_doc = archived
                else:
                    raise
            else:
                raise

        if job_doc is None:
            raise WebApiValidationError("BATCH_JOB_NOT_FOUND", f"Batch job '{jid}' was not found.", status_code=404)

        state = str(job_doc.get("state") or "UNKNOWN").upper()
        queued_ahead = max(0, int(queue_position) - 1) if queue_position is not None else 0
        status_label = self._human_status_label(state, queue_position)

        raw_outputs = job_doc.get("outputs")
        outputs_out: Optional[Dict[str, Any]] = None
        if isinstance(raw_outputs, Mapping):
            outputs_out = copy.deepcopy(dict(raw_outputs))
            vid_id = str(
                outputs_out.get("video_id")
                or outputs_out.get("episode_id")
                or outputs_out.get("job_id")
                or job_doc.get("target_id")
                or ""
            ).strip()
            ch_id = str(outputs_out.get("channel_id") or job_doc.get("channel_id") or "").strip()
            web_v_path = str(outputs_out.get("web_video_path") or "").strip() or None
            poster_p = str(outputs_out.get("poster_path") or "").strip() or None
            outputs_out["video_id"] = vid_id or None
            outputs_out["channel_id"] = ch_id or None
            outputs_out["web_video_path"] = web_v_path
            outputs_out["poster_path"] = poster_p
            outputs_out["public_web_video_url"] = build_public_gcs_url(
                bucket,
                web_v_path,
                gcs_public_host=self.gcs_public_host,
            )
            outputs_out["public_poster_url"] = build_public_gcs_url(
                bucket,
                poster_p,
                gcs_public_host=self.gcs_public_host,
            )

        raw_err = job_doc.get("error")
        err_out: Optional[Dict[str, Any]] = copy.deepcopy(dict(raw_err)) if isinstance(raw_err, Mapping) else None

        # Omit raw submission_payload internals only if bloated, while keeping clean summary
        clean_job = {
            "batch_job_id": jid,
            "queue_kind": qkind,
            "queue_namespace": str(job_doc.get("queue_namespace") or "studio"),
            "state": state,
            "source": str(job_doc.get("source") or "platodoomsocial"),
            "channel_id": str(job_doc.get("channel_id") or ""),
            "channel_title": str(job_doc.get("channel_title") or ""),
            "aspect_ratio": str(job_doc.get("aspect_ratio") or "9:16"),
            "render_profile_id": str(job_doc.get("render_profile_id") or ""),
            "target_id": str(job_doc.get("target_id") or ""),
            "gcs_output_prefix": job_doc.get("gcs_output_prefix"),
            "metadata_object_path": job_doc.get("metadata_object_path"),
            "episode_date": job_doc.get("episode_date"),
            "created_at": job_doc.get("created_at"),
            "queued_at": job_doc.get("queued_at"),
            "updated_at": job_doc.get("updated_at"),
            "completed_at": job_doc.get("completed_at"),
            "progress": copy.deepcopy(job_doc.get("progress") or {}),
        }

        return {
            "ok": True,
            "batch_job_id": jid,
            "queue_kind": qkind,
            "state": state,
            "status_label": status_label,
            "queue_position": queue_position,
            "queued_ahead": queued_ahead,
            "episode_id": clean_job["target_id"] or None,
            "date": clean_job["episode_date"],
            "gcs_prefix": clean_job["gcs_output_prefix"],
            "metadata_path": clean_job["metadata_object_path"],
            "progress": clean_job["progress"],
            "outputs": outputs_out,
            "error": err_out,
            "job": clean_job,
        }


# ---------------------------------------------------------------------------
# Standalone ThreadingHTTPServer & CORS-Protected HTTP Request Handler
# ---------------------------------------------------------------------------
class WebApiHTTPServer(ThreadingHTTPServer):
    """Independent multi-threaded HTTP server for the public website API (zero coupling to `platodoom/films.py`)."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        service: WebApiService,
        *,
        allowed_origins: Sequence[str] = DEFAULT_ALLOWED_CORS_ORIGINS,
        quiet: bool = False,
        auto_reconcile: bool = True,
    ) -> None:
        bind_host = str(server_address[0] if server_address else "").strip()
        if not is_loopback_host(bind_host):
            raise WebApiValidationError(
                "NON_LOOPBACK_BIND_HOST",
                f"Web API must bind strictly to a loopback host (127.0.0.1, ::1, or localhost) behind Cloudflare Tunnel; got '{bind_host}'.",
                status_code=400,
            )
        self.service: WebApiService = service
        self.allowed_origins: Tuple[str, ...] = tuple(allowed_origins)
        self.quiet: bool = bool(quiet)
        super().__init__(server_address, WebApiHTTPHandler)
        disable_rec = str(self.service._env.get("PLATODOOM_DISABLE_COMPILE_RECONCILIATION") or "").strip().lower()
        if auto_reconcile and disable_rec not in ("1", "true", "yes", "on") and self.service.bucket:
            self.service.start_background_compile_workers()

    def server_close(self) -> None:
        try:
            self.service.close()
        except Exception:
            pass
        super().server_close()


class WebApiHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self) -> None:
        super().setup()
        try:
            self.connection.settimeout(60.0)
        except Exception:
            pass

    def log_message(self, fmt: str, *args: Any) -> None:
        srv = getattr(self, "server", None)
        if getattr(srv, "quiet", False):
            return
        logger.info("%s - %s", self.address_string(), fmt % args)

    def _origin_header(self) -> Optional[str]:
        raw = self.headers.get("Origin")
        if raw is None:
            return None
        stripped = raw.strip()
        return stripped if stripped else ""

    def _get_client_ip(self) -> str:
        peer = self.client_address[0] if getattr(self, "client_address", None) else DEFAULT_WEB_API_HOST
        return extract_client_ip(peer, self.headers)

    def _get_client_ip_key(self) -> str:
        return normalize_ip_key(self._get_client_ip())

    def _parse_session_cookie(self) -> Optional[str]:
        return parse_cookie_value(self.headers.get("Cookie"), SESSION_COOKIE_NAME)

    def _is_https_request(self) -> bool:
        xfp = str(self.headers.get("X-Forwarded-Proto") or "").strip().lower()
        if xfp == "https":
            return True
        cf_vis = str(self.headers.get("CF-Visitor") or "").strip()
        if cf_vis:
            try:
                vis_doc = json.loads(cf_vis)
                if isinstance(vis_doc, Mapping) and str(vis_doc.get("scheme") or "").strip().lower() == "https":
                    return True
            except Exception:
                pass
        origin = str(self.headers.get("Origin") or "").strip().lower()
        if origin.startswith("https://"):
            return True
        raw_host = str(self.headers.get("Host") or "").strip()
        if raw_host:
            host_only = raw_host
            if host_only.startswith("[") and "]" in host_only:
                host_only = host_only[1 : host_only.index("]")]
            elif ":" in host_only:
                host_only = host_only.split(":", 1)[0]
            if host_only and not is_loopback_host(host_only):
                return True
        return False

    def _build_session_cookie(self, token: Optional[str], *, max_age: int = SESSION_TTL_SEC) -> str:
        return build_session_set_cookie_header(token, secure=self._is_https_request(), max_age=max_age)

    def _resolve_session_user(self, raw_token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not raw_token:
            return None
        svc: WebApiService = self.server.service  # type: ignore[attr-defined]
        return svc.auth_store.get_session_user(raw_token)

    def _require_session_user(self, raw_token: Optional[str]) -> Dict[str, Any]:
        user = self._resolve_session_user(raw_token)
        if user is None:
            raise WebApiError("AUTH_REQUIRED", "Authentication is required.", status_code=401)
        return user

    def _enforce_csrf_for_mutation(
        self,
        *,
        validated_origin: Optional[str],
        raw_session_token: Optional[str],
        mode: str,
        allow_empty_logout: bool = False,
    ) -> None:
        # Rule A: Every cookie-bearing mutation MUST carry a valid allowlisted Origin header
        if raw_session_token is not None and validated_origin is None:
            raise WebApiValidationError(
                "CSRF_ORIGIN_REQUIRED",
                "Missing Origin header on authenticated mutating request.",
                status_code=403,
            )
        # Rule B: Non-simple request gate preventing cross-site HTML <form> submissions
        has_custom_hdr = bool(str(self.headers.get("X-Platodoom-Request") or "").strip())
        if mode == "json":
            media_type = str(self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                if allow_empty_logout and has_custom_hdr:
                    return
                raise WebApiValidationError(
                    "CSRF_CONTENT_TYPE_REQUIRED",
                    "JSON endpoints require Content-Type: application/json.",
                    status_code=403,
                )
        elif mode == "multipart_auth":
            if raw_session_token is not None and not has_custom_hdr:
                raise WebApiValidationError(
                    "CSRF_HEADER_REQUIRED",
                    "Authenticated multipart uploads require the X-Platodoom-Request header.",
                    status_code=403,
                )
        elif mode == "multipart_optional":
            if raw_session_token is not None and not has_custom_hdr:
                raise WebApiValidationError(
                    "CSRF_HEADER_REQUIRED",
                    "Authenticated multipart uploads require the X-Platodoom-Request header.",
                    status_code=403,
                )

    def _verify_cors_origin(self) -> Optional[str]:
        """
        Returns normalized `Origin` if allowed, `None` if no `Origin` header was sent,
        or raises `403 ORIGIN_NOT_ALLOWED` if a disallowed `Origin` header is present.
        """
        origin = self._origin_header()
        if origin is None:
            return None
        allowed_list = getattr(self.server, "allowed_origins", DEFAULT_ALLOWED_CORS_ORIGINS)
        if not is_origin_allowed(origin, allowed_list):
            raise WebApiValidationError(
                "ORIGIN_NOT_ALLOWED",
                f"Origin '{origin}' is not permitted by CORS policy.",
                status_code=403,
            )
        return _normalize_origin_token(origin)

    def _write_cors_and_security_headers(self, validated_origin: Optional[str]) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Vary", "Origin")
        if validated_origin and validated_origin != "*":
            self.send_header("Access-Control-Allow-Origin", validated_origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Access-Control-Allow-Methods", ALLOWED_CORS_METHODS)
            self.send_header("Access-Control-Allow-Headers", ALLOWED_CORS_HEADERS)
            self.send_header("Access-Control-Max-Age", "3600")

    def _send_json(
        self,
        status_code: int,
        payload: Mapping[str, Any],
        *,
        validated_origin: Optional[str] = None,
        cache_control: str = "no-store",
        set_cookie: Optional[str] = None,
        extra_headers: Optional[Sequence[Tuple[str, str]]] = None,
    ) -> None:
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(int(status_code))
        self._write_cors_and_security_headers(validated_origin)
        if set_cookie:
            self.send_header("Set-Cookie", set_cookie)
        for hk, hv in extra_headers or ():
            self.send_header(str(hk), str(hv))
        self.send_header("Content-Type", "application/json; charset=UTF-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(
        self,
        status_code: int,
        data: bytes,
        *,
        content_type: str,
        validated_origin: Optional[str] = None,
        cache_control: str = "no-store",
    ) -> None:
        self.send_response(int(status_code))
        self._write_cors_and_security_headers(validated_origin)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self, *, allow_empty: bool = False) -> Dict[str, Any]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None or not str(raw_len).strip():
            if allow_empty:
                return {}
            raise WebApiValidationError("EMPTY_JSON_BODY", "Missing Content-Length header on JSON request.", status_code=400)
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise WebApiValidationError("INVALID_CONTENT_LENGTH", f"Invalid Content-Length: {raw_len!r}", status_code=400) from exc
        if length <= 0:
            return {}
        if length > MAX_JSON_BODY_BYTES:
            raise WebApiValidationError("PAYLOAD_TOO_LARGE", "JSON request body exceeds 2 MiB limit.", status_code=413)
        raw_bytes = self.rfile.read(length)
        if allow_empty and not raw_bytes.strip():
            return {}
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise WebApiValidationError("INVALID_JSON", f"Malformed UTF-8 JSON body: {exc}", status_code=400) from exc
        if not isinstance(parsed, dict):
            raise WebApiValidationError("INVALID_JSON_PAYLOAD", "JSON body must be an object.", status_code=400)
        return parsed

    @staticmethod
    def _retry_after_headers(status_code: int, details: Optional[Mapping[str, Any]]) -> List[Tuple[str, str]]:
        if int(status_code) == 429 and isinstance(details, Mapping):
            raw_ra = details.get("retry_after_sec")
            if raw_ra is not None:
                try:
                    ra_int = int(raw_ra)
                    if ra_int > 0:
                        return [("Retry-After", str(ra_int))]
                except (TypeError, ValueError):
                    pass
        return []

    def _handle_exception(self, exc: BaseException, validated_origin: Optional[str]) -> None:
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, socket.timeout)):
            self.close_connection = True
            return
        if isinstance(exc, SocialAuthError):
            extra_hdrs = self._retry_after_headers(exc.status_code, exc.details)
            self._send_json(
                exc.status_code,
                exc.to_payload(),
                validated_origin=validated_origin,
                extra_headers=extra_hdrs,
            )
            return
        if isinstance(exc, WebApiError):
            if exc.status_code in (413, 400) and "MULTIPART" in exc.code or exc.status_code == 413:
                self.close_connection = True
            extra_hdrs = self._retry_after_headers(exc.status_code, exc.details)
            self._send_json(
                exc.status_code,
                exc.to_payload(),
                validated_origin=validated_origin,
                extra_headers=extra_hdrs,
            )
            return
        if isinstance(exc, (GCSStorageError, BatchQueueError)):
            self._send_json(exc.status_code, exc.to_payload(), validated_origin=validated_origin)
            return
        status = int(getattr(exc, "status_code", 500) or 500)
        code = str(getattr(exc, "code", "") or ("BAD_REQUEST" if 400 <= status < 500 else "INTERNAL_SERVER_ERROR"))
        msg = _redact_secrets(str(getattr(exc, "message", "") or str(exc) or "Internal server error."))
        details = getattr(exc, "details", None)
        err_payload: Dict[str, Any] = {
            "ok": False,
            "error": code,
            "error_code": code,
            "code": code,
            "status_code": status,
            "message": msg,
        }
        if isinstance(details, Mapping) and details:
            err_payload["details"] = dict(details)
        extra_hdrs = self._retry_after_headers(status, details if isinstance(details, Mapping) else None)
        self._send_json(status, err_payload, validated_origin=validated_origin, extra_headers=extra_hdrs)

    def do_OPTIONS(self) -> None:
        validated_origin: Optional[str] = None
        try:
            validated_origin = self._verify_cors_origin()
            self.send_response(204)
            self._write_cors_and_security_headers(validated_origin)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except BaseException as exc:
            self._handle_exception(exc, None)

    def do_GET(self) -> None:
        validated_origin: Optional[str] = None
        try:
            validated_origin = self._verify_cors_origin()
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path.rstrip("/") or "/"
            query = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
            svc: WebApiService = self.server.service  # type: ignore[attr-defined]

            if route == "/api/web/health":
                self._send_json(200, svc.get_health(), validated_origin=validated_origin)
                return

            if route == "/api/web/auth/me":
                raw_tok = self._parse_session_cookie()
                user = self._resolve_session_user(raw_tok)
                ip_key = self._get_client_ip_key()
                self._send_json(
                    200,
                    svc.get_auth_me(user=user, ip_key=ip_key),
                    validated_origin=validated_origin,
                )
                return

            if route == "/api/web/profile/jobs":
                raw_tok = self._parse_session_cookie()
                user = self._require_session_user(raw_tok)
                raw_lim = (query.get("limit") or ["20"])[0]
                try:
                    lim = int(raw_lim)
                except ValueError:
                    lim = 20
                self._send_json(
                    200,
                    svc.get_user_jobs(user, limit=lim),
                    validated_origin=validated_origin,
                )
                return

            if route.startswith("/api/web/users/"):
                handle = urllib.parse.unquote(route[len("/api/web/users/") :])
                self._send_json(
                    200,
                    svc.get_public_user_profile(handle),
                    validated_origin=validated_origin,
                )
                return

            if route.startswith("/api/web/avatars/"):
                avatar_seg = urllib.parse.unquote(route[len("/api/web/avatars/") :])
                img_bytes, ctype = svc.get_avatar_bytes(avatar_seg)
                self._send_bytes(
                    200,
                    img_bytes,
                    content_type=ctype,
                    validated_origin=validated_origin,
                    cache_control="public, max-age=86400, immutable",
                )
                return

            if route == "/api/web/channels":
                self._send_json(200, svc.list_channels(), validated_origin=validated_origin)
                return

            if route == "/api/web/library":
                cid_vals = query.get("channel_id") or query.get("channel") or []
                cid = cid_vals[0] if cid_vals else None
                self._send_json(200, svc.get_library(channel_id=cid), validated_origin=validated_origin)
                return

            if route.startswith("/api/web/ortho/preview/"):
                preview_id = urllib.parse.unquote(route[len("/api/web/ortho/preview/") :])
                png_bytes, _meta = svc.get_ortho_preview(preview_id)
                self._send_bytes(
                    200,
                    png_bytes,
                    content_type="image/png",
                    validated_origin=validated_origin,
                    cache_control="no-store",
                )
                return

            if route.startswith("/api/web/jobs/"):
                job_id = urllib.parse.unquote(route[len("/api/web/jobs/") :])
                qk_vals = query.get("queue_kind") or []
                qk = qk_vals[0] if qk_vals else None
                self._send_json(200, svc.get_job_status(job_id, queue_kind=qk), validated_origin=validated_origin)
                return

            raise WebApiValidationError("ROUTE_NOT_FOUND", f"Unknown GET endpoint '{route}'.", status_code=404)
        except BaseException as exc:
            self._handle_exception(exc, validated_origin)

    def do_PATCH(self) -> None:
        validated_origin: Optional[str] = None
        try:
            validated_origin = self._verify_cors_origin()
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path.rstrip("/") or "/"
            svc: WebApiService = self.server.service  # type: ignore[attr-defined]
            raw_tok = self._parse_session_cookie()

            if route == "/api/web/profile":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="json",
                )
                user = self._require_session_user(raw_tok)
                body = self._read_json_body()
                res = svc.update_user_profile(user, body)
                self._send_json(200, res, validated_origin=validated_origin)
                return

            self._enforce_csrf_for_mutation(
                validated_origin=validated_origin,
                raw_session_token=raw_tok,
                mode="json",
            )
            raise WebApiValidationError("ROUTE_NOT_FOUND", f"Unknown PATCH endpoint '{route}'.", status_code=404)
        except BaseException as exc:
            self._handle_exception(exc, validated_origin)

    def do_DELETE(self) -> None:
        validated_origin: Optional[str] = None
        try:
            validated_origin = self._verify_cors_origin()
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path.rstrip("/") or "/"
            raw_tok = self._parse_session_cookie()
            self._enforce_csrf_for_mutation(
                validated_origin=validated_origin,
                raw_session_token=raw_tok,
                mode="delete",
            )
            raise WebApiValidationError("ROUTE_NOT_FOUND", f"Unknown DELETE endpoint '{route}'.", status_code=404)
        except BaseException as exc:
            self._handle_exception(exc, validated_origin)

    def do_POST(self) -> None:
        validated_origin: Optional[str] = None
        try:
            validated_origin = self._verify_cors_origin()
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path.rstrip("/") or "/"
            query = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)
            svc: WebApiService = self.server.service  # type: ignore[attr-defined]
            raw_tok = self._parse_session_cookie()
            ip_key = self._get_client_ip_key()
            user_agent = str(self.headers.get("User-Agent") or "")

            if route == "/api/web/auth/register":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                new_tok, res = svc.register_user(body, ip_key=ip_key, user_agent=user_agent)
                self._send_json(
                    201,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=self._build_session_cookie(new_tok),
                )
                return

            if route == "/api/web/auth/login":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                new_tok, res = svc.login_user(body, ip_key=ip_key, user_agent=user_agent)
                self._send_json(
                    200,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=self._build_session_cookie(new_tok),
                )
                return

            if route == "/api/web/auth/google":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                new_tok, res = svc.auth_google(body, ip_key=ip_key, user_agent=user_agent)
                self._send_json(
                    200,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=(self._build_session_cookie(new_tok) if new_tok else None),
                )
                return

            if route == "/api/web/auth/google/complete":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                new_tok, res = svc.complete_google_signup(body, ip_key=ip_key, user_agent=user_agent)
                self._send_json(
                    201,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=self._build_session_cookie(new_tok),
                )
                return

            if route == "/api/web/auth/logout":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="json",
                    allow_empty_logout=True,
                )
                _ = self._read_json_body(allow_empty=True)
                res = svc.logout_user(raw_tok)
                self._send_json(
                    200,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=self._build_session_cookie(None, max_age=0),
                )
                return

            if route == "/api/web/auth/logout-all":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="json",
                    allow_empty_logout=True,
                )
                user = self._require_session_user(raw_tok)
                _ = self._read_json_body(allow_empty=True)
                res = svc.logout_all_user_sessions(user)
                self._send_json(
                    200,
                    res,
                    validated_origin=validated_origin,
                    set_cookie=self._build_session_cookie(None, max_age=0),
                )
                return

            if route == "/api/web/auth/link/google":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                user = self._require_session_user(raw_tok)
                body = self._read_json_body()
                res = svc.link_google_account(user, body, ip_key=ip_key)
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/auth/link/password":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                user = self._require_session_user(raw_tok)
                body = self._read_json_body()
                res = svc.link_password_account(user, body)
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/profile/avatar":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="multipart_auth",
                )
                user = self._require_session_user(raw_tok)
                raw_cl = int(self.headers.get("Content-Length") or 0)
                ctype = str(self.headers.get("Content-Type") or "")
                hdr_fn = self.headers.get("X-Upload-Filename") or "avatar.png"
                try:
                    temp_path, _orig_name, _form_fields, fsize = stream_multipart_file_to_temp(
                        self.rfile,
                        ctype,
                        raw_cl,
                        max_bytes=MAX_AVATAR_UPLOAD_BYTES,
                        expected_file_fields=("avatar", "image", "file"),
                        fallback_filename=str(hdr_fn),
                    )
                except WebApiError as exc:
                    if exc.status_code == 413:
                        raise WebApiValidationError(
                            "PAYLOAD_TOO_LARGE",
                            exc.message,
                            status_code=413,
                            details=exc.details,
                        ) from exc
                    raise
                try:
                    res = svc.upload_user_avatar(user, temp_path=temp_path, file_size=fsize)
                finally:
                    try:
                        temp_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/ortho/preview":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="multipart_optional",
                )
                user = self._resolve_session_user(raw_tok)
                raw_cl = int(self.headers.get("Content-Length") or 0)
                ctype = str(self.headers.get("Content-Type") or "")
                hdr_fn = (
                    self.headers.get("X-Upload-Filename")
                    or (query.get("filename") or [None])[0]
                    or "selfie.png"
                )
                temp_path, orig_name, form_fields, _fsize = stream_multipart_file_to_temp(
                    self.rfile,
                    ctype,
                    raw_cl,
                    max_bytes=svc.max_image_bytes,
                    expected_file_fields=("front_image", "image", "selfie", "file"),
                    fallback_filename=str(hdr_fn),
                )
                try:
                    pose = str(form_fields.get("pose") or (query.get("pose") or ["standing_neutral"])[0] or "standing_neutral")
                    res = svc.create_ortho_preview(
                        temp_path=temp_path,
                        filename=orig_name,
                        pose=pose,
                        user=user,
                        ip_key=ip_key,
                    )
                finally:
                    try:
                        temp_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/ortho/approve":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                preview_id = str(body.get("preview_id") or "").strip()
                if not preview_id:
                    raise WebApiValidationError("MISSING_PREVIEW_ID", "preview_id is required.", status_code=400)
                custom_fn = str(body.get("filename") or "").strip() or None
                res = svc.approve_ortho_preview(preview_id, filename=custom_fn)
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/ortho/cancel":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                body = self._read_json_body()
                preview_id = str(body.get("preview_id") or "").strip()
                if not preview_id:
                    raise WebApiValidationError("MISSING_PREVIEW_ID", "preview_id is required.", status_code=400)
                res = svc.cancel_ortho_preview(preview_id)
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route == "/api/web/upload/video":
                self._enforce_csrf_for_mutation(
                    validated_origin=validated_origin,
                    raw_session_token=raw_tok,
                    mode="multipart_optional",
                )
                raw_cl = int(self.headers.get("Content-Length") or 0)
                ctype = str(self.headers.get("Content-Type") or "")
                hdr_fn = (
                    self.headers.get("X-Upload-Filename")
                    or (query.get("filename") or [None])[0]
                    or "swap_clip.mp4"
                )
                temp_path, orig_name, form_fields, fsize = stream_multipart_file_to_temp(
                    self.rfile,
                    ctype,
                    raw_cl,
                    max_bytes=svc.max_video_bytes,
                    expected_file_fields=("video", "source_video", "file"),
                    fallback_filename=str(hdr_fn),
                )
                try:
                    default_desc = str(form_fields.get("default_target_description") or "")
                    res = svc.upload_swap_video(
                        temp_path=temp_path,
                        filename=orig_name,
                        file_size=fsize,
                        default_target_description=default_desc,
                    )
                finally:
                    try:
                        temp_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                self._send_json(200, res, validated_origin=validated_origin)
                return

            if route in ("/api/web/submit/scene", "/api/submissions/scene"):
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                user = self._resolve_session_user(raw_tok)
                body = self._read_json_body()
                res = svc.submit_custom_scene(body, user=user, ip_key=ip_key)
                http_status = int(res.pop("http_status", 200))
                self._send_json(http_status, res, validated_origin=validated_origin)
                return

            if route == "/api/web/submit/swap":
                self._enforce_csrf_for_mutation(validated_origin=validated_origin, raw_session_token=raw_tok, mode="json")
                user = self._resolve_session_user(raw_tok)
                body = self._read_json_body()
                res = svc.submit_character_swap(body, user=user, ip_key=ip_key)
                http_status = int(res.pop("http_status", 200))
                self._send_json(http_status, res, validated_origin=validated_origin)
                return

            raise WebApiValidationError("ROUTE_NOT_FOUND", f"Unknown POST endpoint '{route}'.", status_code=404)
        except BaseException as exc:
            self._handle_exception(exc, validated_origin)


def create_web_api_server(
    *,
    host: Optional[str] = None,
    port: Optional[int] = None,
    bucket: Optional[str] = None,
    allowed_origins: Optional[Sequence[str]] = None,
    service: Optional[WebApiService] = None,
    env: Optional[Mapping[str, str]] = None,
    quiet: bool = False,
) -> WebApiHTTPServer:
    cfg = resolve_web_api_config(
        env=env,
        host=host,
        port=port,
        bucket=bucket,
        allowed_origins=allowed_origins,
    )
    eff_service = service or WebApiService(config=cfg, env=env)
    return WebApiHTTPServer(
        (cfg["host"], int(cfg["port"])),
        eff_service,
        allowed_origins=cfg["allowed_origins"],
        quiet=quiet,
    )


def build_web_api_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="platodoom web-api",
        description="Standalone SSH Server Mac HTTP Backend API for PLATODOOM WORLD (loopback-only behind Cloudflare Tunnel).",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help=f"Loopback bind address only (127.0.0.1, ::1, or localhost; default: {DEFAULT_WEB_API_HOST})",
    )
    parser.add_argument("--port", type=int, default=None, help=f"Bind TCP port (default: {DEFAULT_WEB_API_PORT})")
    parser.add_argument("--bucket", type=str, default=None, help="Override GCS bucket name")
    parser.add_argument(
        "--auth-db",
        dest="auth_db_path",
        type=str,
        default=None,
        help="Path to private SQLite WAL social auth database (default: ~/.platodoom/social_auth.db)",
    )
    parser.add_argument(
        "--google-client-id",
        dest="google_client_id",
        type=str,
        default=None,
        help="Public Google OAuth 2.0 Web Client ID for RS256 ID token verification",
    )
    parser.add_argument(
        "--reset-password",
        dest="reset_password_username",
        type=str,
        default=None,
        help="Operator-only recovery: reset password for <username> (reads PLATODOOM_RESET_PASSWORD or prompts) and revoke active sessions",
    )
    parser.add_argument(
        "--backup-auth-db",
        action="store_true",
        help="Create a consistent online SQLite .backup() snapshot in ~/.platodoom/backups/ and exit",
    )
    parser.add_argument(
        "--backup-gcs-bucket",
        dest="backup_gcs_bucket",
        type=str,
        default=None,
        help="Optional PRIVATE GCS bucket target for --backup-auth-db (refuses public allUsers/allAuthenticatedUsers buckets)",
    )
    parser.add_argument(
        "--cors-origin",
        dest="cors_origins",
        action="append",
        default=None,
        help=(
            "Allowed HTTPS CORS origin for PLATODOOM WORLD "
            f"(repeatable; defaults to {DEFAULT_PRODUCTION_WEB_ORIGIN}, https://*.github.io, plus localhost dev)"
        ),
    )
    parser.add_argument(
        "--init-bucket",
        action="store_true",
        help="Initialize GCS bucket CORS, catalog, logo, and public-read IAM before serving",
    )
    parser.add_argument(
        "--seed-starters",
        action="store_true",
        help="Seed starter reference characters and <=15s videos into GCS before serving",
    )
    parser.add_argument("--check", action="store_true", help="Run health check, print JSON diagnostics, and exit")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON startup/check output")
    parser.add_argument("--quiet", action="store_true", help="Suppress per-request access logs")
    return parser


def run_web_api_cli(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_web_api_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
    )

    cfg = resolve_web_api_config(
        host=args.host,
        port=args.port,
        bucket=args.bucket,
        allowed_origins=args.cors_origins,
        auth_db_path=args.auth_db_path,
        google_client_id=args.google_client_id,
    )
    service = WebApiService(config=cfg)

    if args.reset_password_username:
        new_pw = str(os.environ.get("PLATODOOM_RESET_PASSWORD") or "")
        if not new_pw:
            new_pw = getpass.getpass(f"New password for @{args.reset_password_username.lstrip('@')}: ")
        reset_res = service.auth_store.admin_reset_password(args.reset_password_username, new_pw)
        if args.json:
            print(json.dumps(reset_res, indent=2))
        else:
            print(
                f"[web-api] Password reset for @{reset_res['username_lower']} "
                f"(revoked {reset_res['revoked_sessions']} active session(s))."
            )
        return 0

    if args.backup_auth_db or args.backup_gcs_bucket:
        bk_gcs_store: Optional[FilmsGCSStore] = None
        if args.backup_gcs_bucket:
            bk_gcs_store = FilmsGCSStore(
                bucket=str(args.backup_gcs_bucket).strip(),
                project_id=str(cfg.get("project_id") or "986841091516"),
                credentials_path=cfg.get("credentials_path"),
            )
        bk_res = service.auth_store.backup_database(gcs_backup_store=bk_gcs_store)
        if args.json:
            print(json.dumps(bk_res, indent=2))
        else:
            print(
                f"[web-api] Auth DB online backup saved: {bk_res['backup_path']} "
                f"({bk_res['size_bytes']} bytes, integrity={bk_res['integrity_check']})"
            )
        return 0

    if args.init_bucket:
        init_res = service.gcs.initialize_bucket_backbone(configure_cors=True, ensure_public_read=True)
        if not args.json:
            print(f"[web-api] Initialized GCS bucket gs://{init_res['bucket']} (cors={init_res['cors_configured']})")

    if args.seed_starters:
        from server.seed_starter_assets import seed_starter_gcs_assets

        seed_res = seed_starter_gcs_assets(service.gcs)
        if not args.json:
            print(
                f"[web-api] Starter GCS assets ready: {len(seed_res['people'])} people, {len(seed_res['videos'])} videos"
            )

    if args.check:
        health = service.get_health()
        print(json.dumps(health, indent=2))
        return 0 if health.get("status") == "ready" else 1

    server = WebApiHTTPServer(
        (cfg["host"], int(cfg["port"])),
        service,
        allowed_origins=cfg["allowed_origins"],
        quiet=bool(args.quiet),
    )
    bound_host, bound_port = server.server_address[:2]
    startup_info = {
        "ok": True,
        "listen_url": f"http://{bound_host}:{bound_port}",
        "health_url": f"http://{bound_host}:{bound_port}/api/web/health",
        "bucket": service.bucket,
        "allowed_origins": list(cfg["allowed_origins"]),
    }
    if args.json:
        print(json.dumps(startup_info), flush=True)
    else:
        print(
            f"[platodoom web-api] Listening on {startup_info['listen_url']} "
            f"(bucket={service.bucket or 'UNCONFIGURED'}, cors={cfg['allowed_origins']})",
            flush=True,
        )

    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(run_web_api_cli())
