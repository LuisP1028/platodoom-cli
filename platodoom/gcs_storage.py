"""
Unified Google Cloud Storage (GCS) Backbone, Optimistic Concurrency Control (OCC),
Seekable Byte-Range Streaming, and Web-Delivery Media Packaging for PLATODOOM // FILMS.

Design invariants:
- Pure-stdlib module import (`<= 500 ms` localhost server cold-boot budget; zero eager imports
  of `google.*`, `PIL`, `numpy`, `platodoom.films`, or `platodoom.channels`).
- Strong single-object linearizability + multi-object topological commit ordering +
  `ifGenerationMatch` Compare-And-Swap (`MAX_CAS_RETRIES = 5`) for `video_meta.json`
  and `feeds/catalog.json`.
- Bounded `<= 16 MiB` steady-state RAM streaming via `0o700` temp dirs / `0o600` temp files
  with deterministic cleanup in `try/finally` and `atexit`.
- Explicit fail-fast `GCSStorageError` diagnostics — zero silent fallback to Google Drive.
"""

from __future__ import annotations

import atexit
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
from datetime import datetime, timezone
import hashlib
import json
import logging
import math
import mimetypes
import os
from pathlib import Path
import random
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence, Set, Tuple, Union
import urllib.error
import urllib.parse
import urllib.request

from platodoom.config import (
    DEFAULT_GCP_PROJECT_ID,
    load_user_config,
    resolve_platodoom_config,
    resolve_platodoom_home,
)

logger = logging.getLogger("platodoom.gcs_storage")

CANONICAL_GCS_PREFIXES: Tuple[str, ...] = (
    "studio_assets/",
    "refs/",
    "channels/",
    "feeds/",
    "queue/",
    "submissions/",
    "platodoomsocial/",
    "image_studio/",
    "voice_studio/",
)
SOCIAL_NAMESPACE_PREFIX: str = "platodoomsocial"
SOCIAL_QUEUE_PREFIX: str = "platodoomsocial/queue/"
CATALOG_OBJECT_PATH: str = "feeds/catalog.json"
STUDIO_LOGO_OBJECT_PATH: str = "studio_assets/platodoom_logo.png"

MAX_CAS_RETRIES: int = 5
MAX_CONCURRENT_UPLOADS: int = 3
MAX_UNIQUE_SUFFIX_ATTEMPTS: int = 12
MAX_TRANSIENT_HTTP_RETRIES: int = 3

MAX_VIDEO_CREATOR_LEN: int = 80
MAX_VIDEO_TITLE_LEN: int = 140
MAX_VIDEO_DESCRIPTION_LEN: int = 1000
DEFAULT_DISPLAY_CREATOR: str = "Anonymous"
DEFAULT_DISPLAY_DESCRIPTION: str = "No description available"

STREAM_CHUNK_BYTES: int = 256 * 1024
RESUMABLE_CHUNK_BYTES: int = 8 * 1024 * 1024
MULTIPART_THRESHOLD_BYTES: int = 5 * 1024 * 1024
MEDIA_RANGE_CHUNK_BYTES: int = 64 * 1024
MAX_IN_MEMORY_READ_BYTES: int = 16 * 1024 * 1024

GCS_JSON_API_BASE: str = "https://storage.googleapis.com/storage/v1"
GCS_UPLOAD_API_BASE: str = "https://storage.googleapis.com/upload/storage/v1"
GCS_PUBLIC_HOST: str = "https://storage.googleapis.com"
GOOGLE_OAUTH_TOKEN_URI: str = "https://oauth2.googleapis.com/token"
GCE_METADATA_TOKEN_URI: str = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
)
DEFAULT_GCS_SCOPES: Tuple[str, ...] = ("https://www.googleapis.com/auth/devstorage.read_write",)

_BUCKET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]$")
_SAFE_TAG_RE = re.compile(r"[^a-z0-9_.:+-]+")
_RANGE_HEADER_RE = re.compile(r"^\s*bytes=(\d*)-(\d*)\s*$", flags=re.IGNORECASE)
_SINGLE_LINE_WS_CTRL_RE = re.compile(r"[\r\n\t]+")
_CTRL_CHARS_SINGLE_LINE_RE = re.compile(r"[\x00-\x1f\x7f]+")
_CTRL_CHARS_MULTILINE_RE = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]+")
_TECHNICAL_VIDEO_ID_RE = re.compile(r"^(?:ep|swap|job|clip|ps)_[0-9a-z_-]+$", re.IGNORECASE)
SOCIAL_EPISODE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,79}$")
SOCIAL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SOCIAL_EPISODE_PREFIX_RE = re.compile(r"^platodoomsocial/(\d{4}-\d{2}-\d{2})/([a-z0-9][a-z0-9_-]{3,79})$")
_PROMPT_TEMPLATE_TOKEN_RE = re.compile(r"<(?:Video|Picture|Subject|Audio)\s+\d+>", re.IGNORECASE)
_SEED_BANK_PREFIX_RE = re.compile(r"(?:^\[\d+\]\s+[a-z0-9_-]+:|\bkc-seed-\d+)", re.IGNORECASE)
_DEFAULT_SWAP_PROMPT_RE = re.compile(r"^replace\s+the\s+selected\s+person\s+in\b", re.IGNORECASE)
_WIPE_DELETABLE_PATH_RE = re.compile(r"^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+$")
_SAFE_CHANNEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_MISSING_SENTINEL = object()

_ACTIVE_TEMP_PATHS: Set[str] = set()
_ACTIVE_TEMP_LOCK = threading.Lock()
_TOKEN_CACHE_LOCK = threading.RLock()
_TOKEN_CACHE: Dict[str, Tuple[str, float, str]] = {}


def _register_temp_path(path_obj: Path) -> None:
    with _ACTIVE_TEMP_LOCK:
        _ACTIVE_TEMP_PATHS.add(str(path_obj))


def _cleanup_temp_path(path_obj: Optional[Path]) -> None:
    if path_obj is None:
        return
    p_str = str(path_obj)
    with _ACTIVE_TEMP_LOCK:
        _ACTIVE_TEMP_PATHS.discard(p_str)
    try:
        if path_obj.is_dir():
            shutil.rmtree(p_str, ignore_errors=True)
        elif path_obj.exists():
            path_obj.unlink()
    except OSError:
        pass


@atexit.register
def _atexit_purge_temp_paths() -> None:
    with _ACTIVE_TEMP_LOCK:
        pending = list(_ACTIVE_TEMP_PATHS)
        _ACTIVE_TEMP_PATHS.clear()
    for p_str in pending:
        try:
            p = Path(p_str)
            if p.is_dir():
                shutil.rmtree(p_str, ignore_errors=True)
            elif p.exists():
                p.unlink()
        except OSError:
            pass


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fsync_parent_dir(path_obj: Path) -> None:
    """Flushes the parent directory entry after `os.replace` for POSIX crash durability."""
    if not hasattr(os, "O_RDONLY"):
        return
    dir_fd: Optional[int] = None
    try:
        dir_fd = os.open(str(path_obj.parent), os.O_RDONLY)
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        if dir_fd is not None:
            try:
                os.close(dir_fd)
            except OSError:
                pass


class GCSStorageError(RuntimeError):
    """Structured fail-fast storage error with HTTP status and machine-readable error code."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code: str = str(code)
        self.message: str = str(message)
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


def _normalize_bucket_name(raw_bucket: Optional[str]) -> Optional[str]:
    if raw_bucket is None:
        return None
    cleaned = str(raw_bucket).strip()
    if not cleaned:
        return None
    if cleaned.startswith("gs://"):
        cleaned = cleaned[len("gs://") :].split("/", 1)[0].strip()
    cleaned = cleaned.strip("/")
    if not cleaned:
        return None
    if not _BUCKET_NAME_RE.fullmatch(cleaned):
        raise GCSStorageError(
            "GCS_NOT_CONFIGURED",
            f"Invalid GCS bucket name '{raw_bucket}'. Bucket names must be lowercase letters, digits, '.', '_', or '-'.",
            status_code=400,
            details={"bucket": raw_bucket},
        )
    return cleaned


def validate_gcs_object_path(
    object_path: str,
    *,
    allowed_prefixes: Sequence[str] = CANONICAL_GCS_PREFIXES,
) -> str:
    """
    Validates a canonical GCS object key against path traversal, control bytes,
    backslashes, leading slashes, and non-canonical top-level namespaces.
    """
    raw = str(object_path or "")
    if not raw or not raw.strip():
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            "GCS object path must be a non-empty string.",
            status_code=400,
        )
    if "\x00" in raw or "\\" in raw or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS object path contains forbidden control or backslash characters: {raw!r}",
            status_code=400,
        )
    cleaned = raw.strip()
    if cleaned.startswith("/") or cleaned.endswith("/"):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS object path must not start or end with '/': '{cleaned}'.",
            status_code=400,
        )
    segments = cleaned.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS object path contains empty or traversal segments: '{cleaned}'.",
            status_code=400,
        )
    if allowed_prefixes and not any(cleaned.startswith(pfx) for pfx in allowed_prefixes):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS object path '{cleaned}' must reside under one of {list(allowed_prefixes)}.",
            status_code=400,
            details={"object_path": cleaned, "allowed_prefixes": list(allowed_prefixes)},
        )
    return cleaned


def _validate_gcs_prefix(
    prefix: str,
    *,
    allowed_prefixes: Sequence[str] = CANONICAL_GCS_PREFIXES,
) -> str:
    raw = str(prefix or "").strip()
    if not raw:
        return ""
    if "\x00" in raw or "\\" in raw or raw.startswith("/") or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"Invalid GCS listing prefix: {raw!r}",
            status_code=400,
        )
    trimmed = raw.rstrip("/")
    if any(seg in ("", ".", "..") for seg in trimmed.split("/")):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS prefix contains invalid segments: '{raw}'.",
            status_code=400,
        )
    normalized_check = f"{trimmed}/"
    if allowed_prefixes and not any(
        normalized_check.startswith(pfx) or pfx.startswith(normalized_check) for pfx in allowed_prefixes
    ):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"GCS prefix '{raw}' is outside canonical namespaces {list(allowed_prefixes)}.",
            status_code=400,
        )
    return raw


def build_gcs_uri(bucket: str, object_path: str) -> str:
    """Builds a canonical `gs://<bucket>/<object_path>` URI after validating both components."""
    norm_bucket = _normalize_bucket_name(bucket)
    if not norm_bucket:
        raise GCSStorageError("GCS_NOT_CONFIGURED", "GCS bucket name is required to build a gs:// URI.", status_code=400)
    norm_path = validate_gcs_object_path(object_path)
    return f"gs://{norm_bucket}/{norm_path}"


def parse_gcs_uri(uri: str) -> Tuple[str, str]:
    """Parses `gs://<bucket>/<object_path>` into `(bucket, validated_object_path)`."""
    raw = str(uri or "").strip()
    if not raw.startswith("gs://"):
        raise GCSStorageError(
            "INVALID_GCS_URI",
            f"Expected a 'gs://<bucket>/<object_path>' URI; got '{raw}'.",
            status_code=400,
        )
    remainder = raw[len("gs://") :]
    if "/" not in remainder:
        raise GCSStorageError(
            "INVALID_GCS_URI",
            f"GCS URI '{raw}' is missing an object path.",
            status_code=400,
        )
    bucket_part, path_part = remainder.split("/", 1)
    norm_bucket = _normalize_bucket_name(bucket_part)
    if not norm_bucket:
        raise GCSStorageError("INVALID_GCS_URI", f"GCS URI '{raw}' has an invalid bucket name.", status_code=400)
    norm_path = validate_gcs_object_path(path_part)
    return norm_bucket, norm_path


def encode_object_id(object_path: str) -> str:
    """Encodes a validated GCS object path as a single-segment URL-safe route identifier."""
    valid = validate_gcs_object_path(object_path)
    return urllib.parse.quote(valid, safe="")


def decode_object_id(encoded_id: str) -> str:
    """
    Decodes a route `<id>` back into a validated canonical GCS object path.
    Gracefully handles raw paths, single-encoded `%2F` paths, and double-encoded `%252F` paths.
    """
    raw = str(encoded_id or "").strip()
    if not raw:
        raise GCSStorageError("INVALID_OBJECT_PATH", "Empty object identifier.", status_code=400)
    candidate = raw
    for _ in range(2):
        if "/" not in candidate and "%2f" in candidate.lower():
            candidate = urllib.parse.unquote(candidate)
        elif "%" in candidate:
            unquoted = urllib.parse.unquote(candidate)
            if unquoted != candidate:
                candidate = unquoted
                continue
            break
        else:
            break
    return validate_gcs_object_path(candidate)


def _expand_path(raw_path: str, env: Mapping[str, str]) -> Path:
    txt = str(raw_path or "").strip()
    if txt.startswith("~/"):
        home_override = env.get("HOME")
        if home_override:
            return (Path(home_override) / txt[2:]).resolve()
    return Path(txt).expanduser().resolve()


def _discover_credential_source(
    *,
    explicit_credentials_path: Optional[str],
    cfg_credentials_path: Optional[str],
    env: Mapping[str, str],
) -> Tuple[Optional[str], Optional[str]]:
    """
    Inspects available non-interactive credential sources without making network calls.
    Returns `(auth_source, resolved_credentials_path)`.
    """
    if str(env.get("PLATODOOM_GCS_ACCESS_TOKEN") or "").strip():
        return "env_access_token", None

    runtime_token_file = Path(str(env.get("PLATODOOM_COLAB_RUNTIME_FILE") or "/tmp/.platodoom_colab_runtime.json"))
    if runtime_token_file.is_file():
        try:
            rt_data = json.loads(runtime_token_file.read_text(encoding="utf-8"))
            if isinstance(rt_data, dict) and (
                rt_data.get("gcs_access_token") or rt_data.get("access_token") or rt_data.get("gcs_service_account_json")
            ):
                return "colab_runtime_token", str(runtime_token_file)
        except Exception:
            pass

    if str(env.get("PLATODOOM_GCS_SA_JSON") or env.get("GCP_SA_JSON") or "").strip():
        return "env_service_account_json", None

    path_candidates: List[Tuple[str, str]] = []
    if explicit_credentials_path and str(explicit_credentials_path).strip():
        path_candidates.append(("explicit_credentials_file", str(explicit_credentials_path).strip()))
    if str(env.get("PLATODOOM_GCS_CREDENTIALS") or "").strip():
        path_candidates.append(("env_platodoom_credentials", str(env["PLATODOOM_GCS_CREDENTIALS"]).strip()))
    if str(env.get("GOOGLE_APPLICATION_CREDENTIALS") or "").strip():
        path_candidates.append(("env_google_application_credentials", str(env["GOOGLE_APPLICATION_CREDENTIALS"]).strip()))
    if cfg_credentials_path and str(cfg_credentials_path).strip():
        path_candidates.append(("user_config_credentials_file", str(cfg_credentials_path).strip()))

    plato_home = resolve_platodoom_home(env=dict(env))
    default_plato_creds = plato_home / "gcs_credentials.json"
    path_candidates.append(("platodoom_gcs_credentials_file", str(default_plato_creds)))

    gcloud_adc = _expand_path("~/.config/gcloud/application_default_credentials.json", env)
    path_candidates.append(("gcloud_adc_file", str(gcloud_adc)))

    for source_name, raw_p in path_candidates:
        resolved_p = _expand_path(raw_p, env)
        if resolved_p.is_file():
            return source_name, str(resolved_p)

    if shutil.which("gcloud"):
        return "gcloud_cli", None

    return None, None


def resolve_gcs_runtime_config(
    *,
    env: Optional[Mapping[str, str]] = None,
    bucket_override: Optional[str] = None,
    project_override: Optional[str] = None,
    credentials_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolves effective GCS bucket, project ID (default `986841091516`), and credential source
    across overrides, environment variables, and `~/.platodoom/config.json`.
    """
    eff_env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
    resolved_cfg = resolve_platodoom_config(env=eff_env)
    storage_cfg = resolved_cfg.get("storage") if isinstance(resolved_cfg.get("storage"), Mapping) else {}

    raw_bucket = (
        bucket_override
        or eff_env.get("PLATODOOM_GCS_BUCKET")
        or eff_env.get("GCS_BUCKET_NAME")
        or storage_cfg.get("gcs_bucket")
    )
    bucket = _normalize_bucket_name(str(raw_bucket)) if raw_bucket and str(raw_bucket).strip() else None

    raw_project = (
        project_override
        or eff_env.get("PLATODOOM_GCS_PROJECT")
        or eff_env.get("GCP_PROJECT_ID")
        or storage_cfg.get("gcs_project_id")
        or DEFAULT_GCP_PROJECT_ID
    )
    project_id = str(raw_project).strip() or DEFAULT_GCP_PROJECT_ID

    cfg_creds = str(storage_cfg.get("gcs_credentials_path") or "").strip() or None
    auth_source, resolved_creds_path = _discover_credential_source(
        explicit_credentials_path=credentials_override,
        cfg_credentials_path=cfg_creds,
        env=eff_env,
    )

    return {
        "bucket": bucket,
        "project_id": project_id,
        "credentials_path": resolved_creds_path or credentials_override or cfg_creds,
        "configured": bool(bucket),
        "auth_source": auth_source,
    }


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _sign_rs256_jwt(unsigned_token: bytes, private_key_pem: str) -> bytes:
    """
    Signs an RS256 JWT assertion using `cryptography` when installed or `openssl dgst -sha256`
    on a `0o600` ephemeral key file (zero third-party package dependency).
    """
    try:
        from cryptography.hazmat.primitives import hashes, serialization  # type: ignore
        from cryptography.hazmat.primitives.asymmetric import padding  # type: ignore

        priv_key = serialization.load_pem_private_key(private_key_pem.encode("utf-8"), password=None)
        return priv_key.sign(unsigned_token, padding.PKCS1v15(), hashes.SHA256())  # type: ignore[union-attr]
    except ImportError:
        pass

    openssl_bin = shutil.which("openssl")
    if not openssl_bin:
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            "Service-account JWT signing requires either 'openssl' on PATH or Python 'cryptography'/'google-auth'.",
            status_code=401,
        )

    fd, key_tmp_str = tempfile.mkstemp(prefix=".platodoom_sa_key_", suffix=".pem")
    key_tmp = Path(key_tmp_str)
    _register_temp_path(key_tmp)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(private_key_pem)
            fh.flush()
        res = subprocess.run(
            [openssl_bin, "dgst", "-sha256", "-sign", str(key_tmp)],
            input=unsigned_token,
            capture_output=True,
            timeout=8,
            check=True,
        )
        return res.stdout
    except Exception as exc:
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            f"Failed to sign service-account JWT assertion: {exc}",
            status_code=401,
        ) from exc
    finally:
        _cleanup_temp_path(key_tmp)


def _exchange_service_account_json(
    sa_info: Mapping[str, Any],
    *,
    scopes: Sequence[str],
    http_opener: Callable[..., Any],
) -> Tuple[str, int]:
    client_email = str(sa_info.get("client_email") or "").strip()
    private_key = str(sa_info.get("private_key") or "").strip()
    token_uri = str(sa_info.get("token_uri") or GOOGLE_OAUTH_TOKEN_URI).strip()
    if not client_email or "BEGIN" not in private_key:
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            "Invalid service-account JSON: missing 'client_email' or PEM 'private_key'.",
            status_code=401,
        )

    now = int(time.time())
    exp = now + 3600
    header = _b64url_encode(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    claims = _b64url_encode(
        json.dumps(
            {
                "iss": client_email,
                "scope": " ".join(scopes),
                "aud": token_uri,
                "iat": now,
                "exp": exp,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    unsigned = f"{header}.{claims}".encode("ascii")
    sig = _b64url_encode(_sign_rs256_jwt(unsigned, private_key))
    assertion = f"{header}.{claims}.{sig}"

    body = urllib.parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": assertion,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        token_uri,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with http_opener(req, timeout=15.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")[:300]
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            f"Service-account token exchange failed (HTTP {err.code}): {detail}",
            status_code=401,
        ) from err
    except Exception as exc:
        raise GCSStorageError(
            "GCS_UNREACHABLE",
            f"Network error contacting Google OAuth token endpoint: {exc}",
            status_code=503,
        ) from exc

    token = str(payload.get("access_token") or "").strip()
    expires_in = int(payload.get("expires_in") or 3599)
    if not token:
        raise GCSStorageError("GCS_AUTH_REQUIRED", "OAuth token response omitted access_token.", status_code=401)
    return token, expires_in


def _exchange_authorized_user_json(
    user_info: Mapping[str, Any],
    *,
    http_opener: Callable[..., Any],
) -> Tuple[str, int]:
    client_id = str(user_info.get("client_id") or "").strip()
    client_secret = str(user_info.get("client_secret") or "").strip()
    refresh_token = str(user_info.get("refresh_token") or "").strip()
    token_uri = str(user_info.get("token_uri") or GOOGLE_OAUTH_TOKEN_URI).strip()
    if not (client_id and client_secret and refresh_token):
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            "Authorized-user credentials JSON is missing client_id, client_secret, or refresh_token.",
            status_code=401,
        )
    body = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    headers: Dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
    quota_proj = str(user_info.get("quota_project_id") or "").strip()
    if quota_proj:
        headers["x-goog-user-project"] = quota_proj
    req = urllib.request.Request(token_uri, data=body, headers=headers, method="POST")
    try:
        with http_opener(req, timeout=15.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")[:300]
        raise GCSStorageError(
            "GCS_AUTH_REQUIRED",
            f"Authorized-user token refresh failed (HTTP {err.code}): {detail}",
            status_code=401,
        ) from err
    except Exception as exc:
        raise GCSStorageError(
            "GCS_UNREACHABLE",
            f"Network error refreshing GCP credentials: {exc}",
            status_code=503,
        ) from exc

    token = str(payload.get("access_token") or "").strip()
    expires_in = int(payload.get("expires_in") or 3599)
    if not token:
        raise GCSStorageError("GCS_AUTH_REQUIRED", "Token refresh response omitted access_token.", status_code=401)
    return token, expires_in


def _mint_from_json_payload(
    cred_obj: Mapping[str, Any],
    *,
    scopes: Sequence[str],
    http_opener: Callable[..., Any],
) -> Tuple[str, int]:
    cred_type = str(cred_obj.get("type") or "").strip().lower()
    if cred_type == "service_account" or ("client_email" in cred_obj and "private_key" in cred_obj):
        return _exchange_service_account_json(cred_obj, scopes=scopes, http_opener=http_opener)
    if cred_type == "authorized_user" or "refresh_token" in cred_obj:
        return _exchange_authorized_user_json(cred_obj, http_opener=http_opener)
    if cred_obj.get("access_token"):
        return str(cred_obj["access_token"]).strip(), int(cred_obj.get("expires_in") or 1800)
    raise GCSStorageError(
        "GCS_AUTH_REQUIRED",
        f"Unsupported GCP credentials JSON type '{cred_type or 'unknown'}'. Expected service_account or authorized_user.",
        status_code=401,
    )


def mint_scoped_gcs_access_token(
    *,
    env: Optional[Mapping[str, str]] = None,
    scopes: Sequence[str] = DEFAULT_GCS_SCOPES,
    credentials_path: Optional[str] = None,
    force_refresh: bool = False,
    http_opener: Optional[Callable[..., Any]] = None,
) -> Tuple[str, int]:
    """
    Mints or retrieves a scoped GCS OAuth2 bearer token (`devstorage.read_write` default)
    without interactive browser popups. Supports explicit env tokens, Colab runtime files,
    `0o600` service-account / authorized-user JSONs, local ADC, `google.auth`, and non-interactive `gcloud`.
    """
    eff_env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
    opener = http_opener or urllib.request.urlopen

    direct_token = str(eff_env.get("PLATODOOM_GCS_ACCESS_TOKEN") or "").strip()
    if direct_token:
        ttl = int(eff_env.get("PLATODOOM_GCS_TOKEN_TTL_SEC") or 3600)
        return direct_token, ttl

    runtime_file = Path(str(eff_env.get("PLATODOOM_COLAB_RUNTIME_FILE") or "/tmp/.platodoom_colab_runtime.json"))
    if runtime_file.is_file():
        try:
            rt_obj = json.loads(runtime_file.read_text(encoding="utf-8"))
            if isinstance(rt_obj, dict):
                rt_tok = str(rt_obj.get("gcs_access_token") or rt_obj.get("access_token") or "").strip()
                exp_at = float(rt_obj.get("expires_at") or (time.time() + 1800))
                if rt_tok and exp_at > time.time() + 30:
                    return rt_tok, max(60, int(exp_at - time.time()))
                if rt_obj.get("gcs_service_account_json"):
                    sa_raw = rt_obj["gcs_service_account_json"]
                    sa_dict = json.loads(sa_raw) if isinstance(sa_raw, str) else sa_raw
                    if isinstance(sa_dict, Mapping):
                        return _mint_from_json_payload(sa_dict, scopes=scopes, http_opener=opener)
        except GCSStorageError:
            raise
        except Exception:
            pass

    inline_sa = str(eff_env.get("PLATODOOM_GCS_SA_JSON") or eff_env.get("GCP_SA_JSON") or "").strip()
    if inline_sa:
        cache_key = f"inline::{hashlib.sha256(inline_sa.encode('utf-8')).hexdigest()[:16]}::{' '.join(scopes)}"
        with _TOKEN_CACHE_LOCK:
            cached = _TOKEN_CACHE.get(cache_key)
            if not force_refresh and cached and cached[1] > time.time() + 90:
                return cached[0], int(cached[1] - time.time())
        try:
            sa_obj = json.loads(inline_sa)
        except Exception as exc:
            raise GCSStorageError(
                "GCS_AUTH_REQUIRED",
                f"PLATODOOM_GCS_SA_JSON / GCP_SA_JSON is not valid JSON: {exc}",
                status_code=401,
            ) from exc
        tok, ttl = _mint_from_json_payload(sa_obj, scopes=scopes, http_opener=opener)
        with _TOKEN_CACHE_LOCK:
            _TOKEN_CACHE[cache_key] = (tok, time.time() + ttl, "env_service_account_json")
        return tok, ttl

    rt_cfg = resolve_gcs_runtime_config(env=eff_env, credentials_override=credentials_path)
    resolved_creds = rt_cfg.get("credentials_path")
    if resolved_creds:
        cred_path = _expand_path(str(resolved_creds), eff_env)
        if cred_path.is_file():
            cache_key = f"file::{cred_path}::{cred_path.stat().st_mtime_ns}::{' '.join(scopes)}"
            with _TOKEN_CACHE_LOCK:
                cached = _TOKEN_CACHE.get(cache_key)
                if not force_refresh and cached and cached[1] > time.time() + 90:
                    return cached[0], int(cached[1] - time.time())
            try:
                cred_json = json.loads(cred_path.read_text(encoding="utf-8"))
            except Exception as exc:
                raise GCSStorageError(
                    "GCS_AUTH_REQUIRED",
                    f"Credentials file '{cred_path}' could not be parsed as JSON: {exc}",
                    status_code=401,
                ) from exc
            if not isinstance(cred_json, Mapping):
                raise GCSStorageError(
                    "GCS_AUTH_REQUIRED",
                    f"Credentials file '{cred_path}' must contain a JSON object.",
                    status_code=401,
                )
            tok, ttl = _mint_from_json_payload(cred_json, scopes=scopes, http_opener=opener)
            with _TOKEN_CACHE_LOCK:
                _TOKEN_CACHE[cache_key] = (tok, time.time() + ttl, str(cred_path))
            return tok, ttl

    # Try google.auth.default() when installed (e.g., Colab / Cloud VM / Workload Identity)
    try:
        import google.auth  # type: ignore
        import google.auth.transport.requests  # type: ignore

        creds, _ = google.auth.default(scopes=list(scopes))
        creds.refresh(google.auth.transport.requests.Request())
        if getattr(creds, "token", None):
            expiry = getattr(creds, "expiry", None)
            ttl = 3000
            if expiry is not None:
                ttl = max(60, int(expiry.replace(tzinfo=timezone.utc).timestamp() - time.time()))
            return str(creds.token), ttl
    except ImportError:
        pass
    except Exception:
        pass

    # Non-interactive gcloud CLI fallback (`CLOUDSDK_CORE_DISABLE_PROMPTS=1`)
    gcloud_bin = shutil.which("gcloud")
    if gcloud_bin and eff_env.get("PLATODOOM_DISABLE_GCLOUD_FALLBACK") != "1":
        cache_key = f"gcloud::{eff_env.get('CLOUDSDK_ACTIVE_CONFIG_NAME', 'default')}"
        with _TOKEN_CACHE_LOCK:
            cached = _TOKEN_CACHE.get(cache_key)
            if not force_refresh and cached and cached[1] > time.time() + 90:
                return cached[0], int(cached[1] - time.time())
        sub_env = dict(eff_env)
        sub_env["CLOUDSDK_CORE_DISABLE_PROMPTS"] = "1"
        for subcmd in (
            [gcloud_bin, "auth", "application-default", "print-access-token", "--quiet"],
            [gcloud_bin, "auth", "print-access-token", "--quiet"],
        ):
            try:
                proc = subprocess.run(
                    subcmd,
                    env=sub_env,
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                    check=True,
                )
                tok = (proc.stdout or "").strip()
                if tok and " " not in tok and len(tok) >= 20:
                    with _TOKEN_CACHE_LOCK:
                        _TOKEN_CACHE[cache_key] = (tok, time.time() + 2700, "gcloud_cli")
                    return tok, 2700
            except Exception:
                continue

    # GCE / Cloud Run / Colab VM metadata server probe (fast timeout)
    if eff_env.get("PLATODOOM_ENABLE_METADATA_AUTH") == "1" or os.path.exists("/content"):
        try:
            mreq = urllib.request.Request(
                GCE_METADATA_TOKEN_URI,
                headers={"Metadata-Flavor": "Google"},
                method="GET",
            )
            with opener(mreq, timeout=1.2) as mresp:
                mpayload = json.loads(mresp.read().decode("utf-8"))
                mtok = str(mpayload.get("access_token") or "").strip()
                mttl = int(mpayload.get("expires_in") or 1800)
                if mtok:
                    return mtok, mttl
        except Exception:
            pass

    raise GCSStorageError(
        "GCS_AUTH_REQUIRED",
        "No valid Google Cloud Storage credentials found. Configure `~/.platodoom/gcs_credentials.json` "
        "(0o600 service-account JSON), set `GOOGLE_APPLICATION_CREDENTIALS` / `PLATODOOM_GCS_CREDENTIALS`, "
        "or run `gcloud auth application-default login`.",
        status_code=401,
    )


def _guess_content_type(object_path: str, explicit: Optional[str] = None) -> str:
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    ext = os.path.splitext(object_path)[1].lower()
    known = {
        ".json": "application/json",
        ".ipynb": "application/ipynb+json",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".webm": "video/webm",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".flac": "audio/flac",
        ".ogg": "audio/ogg",
    }
    if ext in known:
        return known[ext]
    guessed, _ = mimetypes.guess_type(object_path)
    return guessed or "application/octet-stream"


def _split_stem_and_ext(object_path: str) -> Tuple[str, str, str]:
    parent = os.path.dirname(object_path)
    base = os.path.basename(object_path)
    stem, ext = os.path.splitext(base)
    return parent, stem or "asset", ext


class FilmsGCSStore:
    """
    Unified GCS JSON API v1 client enforcing canonical bucket prefixes, optimistic concurrency
    control (`ifGenerationMatch`), bounded `<= 16 MiB` streaming transfers, and HTTP `206`
    seekable byte-range media reads.
    """

    def __init__(
        self,
        *,
        bucket: Optional[str] = None,
        project_id: Optional[str] = None,
        credentials_path: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None,
        http_opener: Optional[Callable[..., Any]] = None,
        api_base: Optional[str] = None,
        upload_api_base: Optional[str] = None,
    ) -> None:
        self._env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
        rt = resolve_gcs_runtime_config(
            env=self._env,
            bucket_override=bucket,
            project_override=project_id,
            credentials_override=credentials_path,
        )
        self.bucket: Optional[str] = rt["bucket"]
        self.project_id: str = rt["project_id"]
        self.credentials_path: Optional[str] = rt["credentials_path"]
        self.auth_source: Optional[str] = rt["auth_source"]

        self._http_opener: Callable[..., Any] = http_opener or urllib.request.urlopen
        self.api_base: str = (
            api_base or self._env.get("PLATODOOM_GCS_API_BASE") or GCS_JSON_API_BASE
        ).rstrip("/")
        self.upload_api_base: str = (
            upload_api_base or self._env.get("PLATODOOM_GCS_UPLOAD_API_BASE") or GCS_UPLOAD_API_BASE
        ).rstrip("/")
        self._upload_semaphore = threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS)
        self._prefix_locks_guard = threading.Lock()
        self._prefix_locks: Dict[str, threading.RLock] = {}

    @property
    def configured(self) -> bool:
        return bool(self.bucket)

    def require_bucket(self) -> str:
        if not self.bucket:
            raise GCSStorageError(
                "GCS_NOT_CONFIGURED",
                "GCS bucket is not configured. Set `storage.gcs_bucket` via `platodoom films init-gcs --bucket <name>` "
                "or set `PLATODOOM_GCS_BUCKET`.",
                status_code=400,
                details={"project_id": self.project_id},
            )
        return self.bucket

    def _get_prefix_lock(self, prefix_key: str) -> threading.RLock:
        with self._prefix_locks_guard:
            lk = self._prefix_locks.get(prefix_key)
            if lk is None:
                lk = threading.RLock()
                self._prefix_locks[prefix_key] = lk
            return lk

    def _get_token(self, *, force_refresh: bool = False) -> str:
        tok, _ = mint_scoped_gcs_access_token(
            env=self._env,
            credentials_path=self.credentials_path,
            force_refresh=force_refresh,
            http_opener=self._http_opener,
        )
        return tok

    def _format_object_meta(
        self,
        raw: Mapping[str, Any],
        *,
        fallback_path: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        bucket_name = str(raw.get("bucket") or self.require_bucket())
        obj_path = validate_gcs_object_path(str(raw.get("name") or fallback_path or ""))
        size_val = int(raw.get("size") or 0)
        ctype = _guess_content_type(obj_path, str(raw.get("contentType") or "") or None)
        gen = str(raw.get("generation") or "1")
        etag = str(raw.get("etag") or f'"{gen}"').strip()
        updated = str(raw.get("updated") or raw.get("timeCreated") or _utc_now_iso())
        created = str(raw.get("timeCreated") or updated)
        raw_meta = raw.get("metadata")
        custom_meta = (
            {str(k): str(v) for k, v in raw_meta.items() if v is not None}
            if isinstance(raw_meta, Mapping)
            else {}
        )
        quoted_path = urllib.parse.quote(obj_path, safe="/")
        item: Dict[str, Any] = {
            "id": encode_object_id(obj_path),
            "object_path": obj_path,
            "name": os.path.basename(obj_path),
            "bucket": bucket_name,
            "gcs_uri": f"gs://{bucket_name}/{obj_path}",
            "size": size_val,
            "size_bytes": size_val,
            "content_type": ctype,
            "mime_type": ctype,
            "generation": gen,
            "etag": etag,
            "md5_hash": str(raw["md5Hash"]) if raw.get("md5Hash") else None,
            "crc32c": str(raw["crc32c"]) if raw.get("crc32c") else None,
            "updated_at": updated,
            "modified_time": updated,
            "created_at": created,
            "metadata": custom_meta,
            "public_url": f"{GCS_PUBLIC_HOST}/{bucket_name}/{quoted_path}",
            "console_url": (
                f"https://console.cloud.google.com/storage/browser/_details/{bucket_name}/{quoted_path}"
                f"?project={urllib.parse.quote(self.project_id, safe='')}"
            ),
        }
        if mode:
            item["mode"] = mode
        return item

    def _gcs_request(
        self,
        method: str,
        url: str,
        *,
        data: Optional[bytes] = None,
        headers: Optional[Mapping[str, str]] = None,
        timeout: float = 30.0,
        expect_json: bool = True,
        allow_404: bool = False,
        allow_308: bool = False,
    ) -> Tuple[int, Dict[str, str], Any]:
        refreshed_401 = False
        attempt = 0
        while True:
            token = self._get_token(force_refresh=refreshed_401 and attempt == 0)
            req_headers: Dict[str, str] = {"Authorization": f"Bearer {token}"}
            if self.project_id:
                req_headers.setdefault("x-goog-project-id", self.project_id)
            if headers:
                req_headers.update(headers)

            req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
            try:
                with self._http_opener(req, timeout=timeout) as resp:
                    status = int(getattr(resp, "status", 200) or 200)
                    resp_headers = {str(k).lower(): str(v) for k, v in getattr(resp, "headers", {}).items()}
                    raw_body = resp.read()
                    if expect_json:
                        parsed = json.loads(raw_body.decode("utf-8", errors="replace")) if raw_body.strip() else {}
                        return status, resp_headers, parsed
                    return status, resp_headers, raw_body
            except urllib.error.HTTPError as err:
                status = int(err.code)
                resp_headers = {str(k).lower(): str(v) for k, v in getattr(err, "headers", {}).items()}
                try:
                    err_bytes = err.read() if hasattr(err, "read") else b""
                finally:
                    try:
                        err.close()
                    except Exception:
                        pass

                if allow_308 and status == 308:
                    return 308, resp_headers, None
                if allow_404 and status == 404:
                    return 404, resp_headers, None

                if status == 401 and not refreshed_401:
                    refreshed_401 = True
                    attempt = 0
                    continue

                if (status == 429 or 500 <= status < 600) and attempt < MAX_TRANSIENT_HTTP_RETRIES - 1:
                    time.sleep(0.15 * (2 ** attempt) + random.uniform(0.0, 0.05))
                    attempt += 1
                    continue

                err_text = err_bytes.decode("utf-8", errors="replace")
                err_msg = err_text[:300]
                try:
                    parsed_err = json.loads(err_text)
                    if isinstance(parsed_err, Mapping):
                        inner = parsed_err.get("error")
                        if isinstance(inner, Mapping) and inner.get("message"):
                            err_msg = str(inner["message"])
                        elif isinstance(inner, str):
                            err_msg = inner
                except Exception:
                    pass

                if status == 401:
                    raise GCSStorageError(
                        "GCS_AUTH_REQUIRED",
                        f"GCS authentication rejected (HTTP 401): {err_msg}",
                        status_code=401,
                    ) from err
                if status == 403:
                    raise GCSStorageError(
                        "GCS_FORBIDDEN",
                        f"GCS permission denied on bucket '{self.bucket}' (HTTP 403): {err_msg}",
                        status_code=403,
                        details={"bucket": self.bucket, "project_id": self.project_id},
                    ) from err
                if status == 404:
                    raise GCSStorageError(
                        "GCS_NOT_FOUND",
                        f"GCS resource not found (HTTP 404): {err_msg}",
                        status_code=404,
                    ) from err
                if status == 412:
                    raise GCSStorageError(
                        "PRECONDITION_FAILED",
                        f"GCS generation precondition failed (HTTP 412): {err_msg}",
                        status_code=412,
                    ) from err
                if status == 416:
                    raise GCSStorageError(
                        "GCS_RANGE_NOT_SATISFIABLE",
                        f"Requested byte range is not satisfiable (HTTP 416): {err_msg}",
                        status_code=416,
                    ) from err
                raise GCSStorageError(
                    "GCS_API_ERROR",
                    f"GCS API error (HTTP {status}): {err_msg}",
                    status_code=status if 400 <= status < 600 else 502,
                ) from err
            except GCSStorageError:
                raise
            except Exception as exc:
                if attempt < MAX_TRANSIENT_HTTP_RETRIES - 1:
                    time.sleep(0.15 * (2 ** attempt))
                    attempt += 1
                    continue
                raise GCSStorageError(
                    "GCS_UNREACHABLE",
                    f"Network error contacting Google Cloud Storage: {exc}",
                    status_code=503,
                ) from exc

    def _check_cors_rules(self, cors_list: Any) -> bool:
        if not isinstance(cors_list, list) or not cors_list:
            return False
        for rule in cors_list:
            if not isinstance(rule, Mapping):
                continue
            methods = {str(m).upper() for m in (rule.get("method") or [])}
            exposed = {str(h).lower() for h in (rule.get("responseHeader") or [])}
            if {"GET", "HEAD"}.issubset(methods) and {"content-range", "accept-ranges"}.issubset(exposed):
                return True
        return False

    def get_status(self, *, probe_remote: bool = False) -> Dict[str, Any]:
        """Returns structured GCS readiness & authentication status without falling back to Drive."""
        rt = resolve_gcs_runtime_config(
            env=self._env,
            bucket_override=self.bucket,
            project_override=self.project_id,
            credentials_override=self.credentials_path,
        )
        auth_source = rt.get("auth_source")
        if not self.bucket:
            return {
                "configured": False,
                "ready": False,
                "bucket": None,
                "project_id": self.project_id,
                "auth_source": auth_source,
                "cors_configured": False,
                "error_code": "GCS_NOT_CONFIGURED",
                "message": "GCS bucket is not configured. Set storage.gcs_bucket or run `platodoom films init-gcs`.",
            }

        if not probe_remote:
            if auth_source is None:
                return {
                    "configured": True,
                    "ready": False,
                    "bucket": self.bucket,
                    "project_id": self.project_id,
                    "auth_source": None,
                    "cors_configured": False,
                    "error_code": "GCS_AUTH_REQUIRED",
                    "message": "GCS credentials are not configured.",
                }
            return {
                "configured": True,
                "ready": True,
                "bucket": self.bucket,
                "project_id": self.project_id,
                "auth_source": auth_source,
                "cors_configured": False,
                "error_code": None,
                "message": f"GCS configured for gs://{self.bucket}",
            }

        try:
            url = f"{self.api_base}/b/{urllib.parse.quote(self.bucket, safe='')}"
            _, _, bucket_meta = self._gcs_request("GET", url, timeout=12.0)
            cors_ok = self._check_cors_rules(bucket_meta.get("cors") if isinstance(bucket_meta, Mapping) else None)
            return {
                "configured": True,
                "ready": True,
                "bucket": self.bucket,
                "project_id": self.project_id,
                "auth_source": auth_source or "verified",
                "cors_configured": cors_ok,
                "error_code": None,
                "message": f"GCS bucket gs://{self.bucket} verified.",
            }
        except GCSStorageError as exc:
            return {
                "configured": True,
                "ready": False,
                "bucket": self.bucket,
                "project_id": self.project_id,
                "auth_source": auth_source,
                "cors_configured": False,
                "error_code": exc.code,
                "message": exc.message,
            }

    def ensure_public_read_iam(self) -> Dict[str, Any]:
        """
        Ensures `allUsers` holds `roles/storage.objectViewer` on the bucket IAM policy so
        `{Public TikTok-Style Website}` viewers stream `feeds/catalog.json`, `web_*.mp4`,
        `poster_*.jpg`, and `refs/` directly from `https://storage.googleapis.com/<bucket>/`
        with zero dependency on the SSH Server Mac's home internet upload bandwidth.
        """
        bucket = self.require_bucket()
        b_enc = urllib.parse.quote(bucket, safe="")
        b_url = f"{self.api_base}/b/{b_enc}"
        iam_url = f"{b_url}/iam?optionsRequestedPolicyVersion=3"

        _, _, policy_raw = self._gcs_request("GET", iam_url, timeout=15.0)
        policy: Dict[str, Any] = copy.deepcopy(dict(policy_raw)) if isinstance(policy_raw, Mapping) else {}
        bindings = list(policy.get("bindings") or [])

        for b in bindings:
            if (
                isinstance(b, Mapping)
                and str(b.get("role") or "") in ("roles/storage.objectViewer", "roles/storage.legacyObjectReader")
                and not b.get("condition")
                and "allUsers" in (b.get("members") or [])
            ):
                return {
                    "ok": True,
                    "configured": True,
                    "already_public": True,
                    "bucket": bucket,
                    "role": str(b.get("role")),
                }

        # Clear bucket-level publicAccessPrevention=="enforced" if set before applying IAM policy
        try:
            _, _, b_meta = self._gcs_request("GET", b_url, timeout=12.0)
            iam_cfg = (b_meta.get("iamConfiguration") if isinstance(b_meta, Mapping) else None) or {}
            if isinstance(iam_cfg, Mapping) and str(iam_cfg.get("publicAccessPrevention") or "").lower() == "enforced":
                patch_pap = json.dumps(
                    {"iamConfiguration": {"publicAccessPrevention": "inherited"}}
                ).encode("utf-8")
                self._gcs_request(
                    "PATCH",
                    b_url,
                    data=patch_pap,
                    headers={"Content-Type": "application/json"},
                    timeout=15.0,
                )
        except GCSStorageError:
            pass

        updated_bindings: List[Dict[str, Any]] = []
        attached = False
        for b in bindings:
            if not isinstance(b, Mapping):
                continue
            b_copy = copy.deepcopy(dict(b))
            if b_copy.get("role") == "roles/storage.objectViewer" and not b_copy.get("condition") and not attached:
                members = list(b_copy.get("members") or [])
                if "allUsers" not in members:
                    members.append("allUsers")
                b_copy["members"] = members
                attached = True
            updated_bindings.append(b_copy)

        if not attached:
            updated_bindings.append(
                {
                    "role": "roles/storage.objectViewer",
                    "members": ["allUsers"],
                }
            )

        put_payload: Dict[str, Any] = {
            **policy,
            "bindings": updated_bindings,
        }
        put_payload.setdefault("version", int(policy.get("version") or 1))
        _, _, saved_policy = self._gcs_request(
            "PUT",
            f"{b_url}/iam",
            data=json.dumps(put_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            timeout=15.0,
        )
        saved_bindings = (saved_policy.get("bindings") if isinstance(saved_policy, Mapping) else None) or updated_bindings
        verified = any(
            isinstance(b, Mapping)
            and str(b.get("role") or "") == "roles/storage.objectViewer"
            and "allUsers" in (b.get("members") or [])
            for b in saved_bindings
        )
        return {
            "ok": verified,
            "configured": verified,
            "already_public": False,
            "bucket": bucket,
            "role": "roles/storage.objectViewer",
        }

    def verify_bucket_is_private(self, bucket: Optional[str] = None) -> Dict[str, Any]:
        """
        Verifies via GCS bucket IAM policy (`GET /b/<bucket>/iam?optionsRequestedPolicyVersion=3`)
        that the target bucket contains ZERO `allUsers` or `allAuthenticatedUsers` bindings.
        Fails fast with `403 PUBLIC_BACKUP_BUCKET_FORBIDDEN` if any public principal is present.
        """
        target_bucket = str(bucket or "").strip() or self.require_bucket()
        if target_bucket.startswith("gs://"):
            target_bucket = target_bucket[len("gs://") :].split("/", 1)[0].strip()
        b_enc = urllib.parse.quote(target_bucket, safe="")
        iam_url = f"{self.api_base}/b/{b_enc}/iam?optionsRequestedPolicyVersion=3"
        _, _, policy_raw = self._gcs_request("GET", iam_url, timeout=15.0)
        policy = dict(policy_raw) if isinstance(policy_raw, Mapping) else {}
        bindings = list(policy.get("bindings") or [])
        for b in bindings:
            if not isinstance(b, Mapping):
                continue
            for member in b.get("members") or ():
                m_clean = str(member or "").strip()
                if m_clean.lower() in ("allusers", "allauthenticatedusers"):
                    raise GCSStorageError(
                        "PUBLIC_BACKUP_BUCKET_FORBIDDEN",
                        f"Refusing private auth backup upload to public GCS bucket '{target_bucket}' (IAM contains '{m_clean}').",
                        status_code=403,
                        details={"bucket": target_bucket, "public_member": m_clean, "role": str(b.get("role") or "")},
                    )
        return {
            "ok": True,
            "bucket": target_bucket,
            "private": True,
            "binding_count": len(bindings),
        }

    def upload_private_backup_file(
        self,
        object_path: str,
        source_path: Path,
        *,
        content_type: str = "application/x-sqlite3",
    ) -> Dict[str, Any]:
        """
        Uploads a private SQLite backup snapshot strictly under `backups/` ONLY AFTER verifying
        via bucket IAM that ZERO `allUsers` or `allAuthenticatedUsers` bindings exist.
        """
        self.verify_bucket_is_private()
        src = Path(source_path).expanduser().resolve()
        if not src.is_file():
            raise GCSStorageError(
                "SOURCE_FILE_MISSING",
                f"Local backup source file does not exist: {src}",
                status_code=400,
            )
        valid_path = validate_gcs_object_path(object_path, allowed_prefixes=("backups/",))
        bucket = self.require_bucket()
        with self._upload_semaphore:
            raw_uploaded = self._upload_resumable_file(
                valid_path,
                src,
                content_type=str(content_type or "application/x-sqlite3"),
                if_generation_match=None,
            )
            return {
                "object_path": valid_path,
                "gcs_uri": f"gs://{bucket}/{valid_path}",
                "bucket": bucket,
                "generation": str(raw_uploaded.get("generation") or ""),
                "size": int(raw_uploaded.get("size") or src.stat().st_size),
                "content_type": str(raw_uploaded.get("contentType") or content_type or "application/x-sqlite3"),
                "mode": "replace",
            }

    def initialize_bucket_backbone(
        self,
        *,
        logo_local_path: Optional[Path] = None,
        configure_cors: bool = True,
        ensure_public_read: bool = False,
    ) -> Dict[str, Any]:
        """
        Verifies bucket existence & access in `project_id`, configures browser CORS for HTML5 byte-range
        media streaming, optionally binds public-read IAM (`allUsers` `objectViewer`), ensures
        `studio_assets/platodoom_logo.png` is uploaded, and initializes an empty `feeds/catalog.json`
        (`ifGenerationMatch=0`) if absent.
        """
        bucket = self.require_bucket()
        b_url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}"
        status, _, b_meta = self._gcs_request("GET", b_url, allow_404=True, timeout=15.0)
        created_bucket = False
        if status == 404:
            create_url = f"{self.api_base}/b?project={urllib.parse.quote(self.project_id, safe='')}"
            create_body = json.dumps(
                {
                    "name": bucket,
                    "location": "US",
                    "storageClass": "STANDARD",
                    "iamConfiguration": {"uniformBucketLevelAccess": {"enabled": True}},
                }
            ).encode("utf-8")
            _, _, b_meta = self._gcs_request(
                "POST",
                create_url,
                data=create_body,
                headers={"Content-Type": "application/json"},
                timeout=20.0,
            )
            created_bucket = True

        cors_configured = self._check_cors_rules(b_meta.get("cors") if isinstance(b_meta, Mapping) else None)
        if configure_cors and not cors_configured:
            cors_rule = [
                {
                    "origin": ["*"],
                    "method": ["GET", "HEAD", "OPTIONS"],
                    "responseHeader": [
                        "Content-Type",
                        "Content-Length",
                        "Content-Range",
                        "Accept-Ranges",
                        "ETag",
                        "Cache-Control",
                        "Range",
                        "If-Range",
                    ],
                    "maxAgeSeconds": 3600,
                }
            ]
            patch_body = json.dumps({"cors": cors_rule}).encode("utf-8")
            _, _, patched = self._gcs_request(
                "PATCH",
                b_url,
                data=patch_body,
                headers={"Content-Type": "application/json"},
                timeout=15.0,
            )
            cors_configured = self._check_cors_rules(patched.get("cors") if isinstance(patched, Mapping) else cors_rule)

        logo_synced = False
        resolved_logo: Optional[Path] = None
        if logo_local_path is not None and Path(logo_local_path).is_file():
            resolved_logo = Path(logo_local_path).resolve()
        else:
            default_logo = Path(__file__).resolve().parent / "assets" / "platodoom_logo.png"
            if default_logo.is_file():
                resolved_logo = default_logo
        if resolved_logo is not None:
            logo_bytes = resolved_logo.read_bytes()
            local_md5_b64 = base64.b64encode(hashlib.md5(logo_bytes).digest()).decode("ascii")
            remote_logo = self.head_object(STUDIO_LOGO_OBJECT_PATH)
            if remote_logo is None or remote_logo.get("size") != len(logo_bytes) or (
                remote_logo.get("md5_hash") and remote_logo.get("md5_hash") != local_md5_b64
            ):
                self.put_bytes(
                    STUDIO_LOGO_OBJECT_PATH,
                    logo_bytes,
                    content_type="image/png",
                    conflict_policy="replace",
                )
                logo_synced = True

        catalog_created = False
        existing_cat = self.head_object(CATALOG_OBJECT_PATH)
        if existing_cat is None:
            empty_catalog = {
                "schema_version": 1,
                "updated_at": _utc_now_iso(),
                "channels": {},
                "entries": [],
            }
            try:
                self.put_json(CATALOG_OBJECT_PATH, empty_catalog, if_generation_match=0)
                catalog_created = True
            except GCSStorageError as exc:
                if exc.status_code != 412:
                    raise

        public_read_iam: Optional[Dict[str, Any]] = None
        if ensure_public_read:
            public_read_iam = self.ensure_public_read_iam()

        result: Dict[str, Any] = {
            "ok": True,
            "bucket": bucket,
            "gcs_uri": f"gs://{bucket}/",
            "project_id": self.project_id,
            "created_bucket": created_bucket,
            "cors_configured": cors_configured,
            "logo_synced": logo_synced,
            "logo_object_path": STUDIO_LOGO_OBJECT_PATH,
            "catalog_object_path": CATALOG_OBJECT_PATH,
            "catalog_initialized": catalog_created or (existing_cat is not None),
        }
        if public_read_iam is not None:
            result["public_read_configured"] = bool(public_read_iam.get("configured"))
            result["public_read_iam"] = public_read_iam
        return result

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        """Fetches GCS object metadata (`generation`, `size`, `md5_hash`, `crc32c`, `etag`), or `None` on 404."""
        bucket = self.require_bucket()
        valid_path = validate_gcs_object_path(object_path)
        encoded = urllib.parse.quote(valid_path, safe="")
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}"
        status, _, meta = self._gcs_request("GET", url, allow_404=True, timeout=15.0)
        if status == 404 or not isinstance(meta, Mapping):
            return None
        return self._format_object_meta(meta, fallback_path=valid_path)

    def list_objects(
        self,
        prefix: str,
        *,
        delimiter: Optional[str] = None,
        max_results: int = 1000,
    ) -> Dict[str, Any]:
        """Lists objects and virtual directory prefixes under `prefix` with strong global consistency."""
        bucket = self.require_bucket()
        clean_prefix = _validate_gcs_prefix(prefix)
        items_out: List[Dict[str, Any]] = []
        prefixes_out: List[str] = []
        page_token: Optional[str] = None
        remaining = max(1, int(max_results))

        while remaining > 0:
            query: Dict[str, Any] = {
                "prefix": clean_prefix,
                "maxResults": min(1000, remaining),
            }
            if delimiter:
                query["delimiter"] = delimiter
            if page_token:
                query["pageToken"] = page_token
            url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o?{urllib.parse.urlencode(query)}"
            _, _, resp = self._gcs_request("GET", url, timeout=20.0)
            raw_items = resp.get("items") if isinstance(resp, Mapping) else []
            raw_prefixes = resp.get("prefixes") if isinstance(resp, Mapping) else []
            for pfx in raw_prefixes or []:
                pfx_str = str(pfx)
                if pfx_str and pfx_str not in prefixes_out:
                    prefixes_out.append(pfx_str)
            for raw_item in raw_items or []:
                if not isinstance(raw_item, Mapping):
                    continue
                name_str = str(raw_item.get("name") or "")
                if not name_str or name_str.endswith("/"):
                    continue
                items_out.append(self._format_object_meta(raw_item, fallback_path=name_str))
                remaining -= 1
                if remaining <= 0:
                    break
            next_tok = str(resp.get("nextPageToken") or "").strip() if isinstance(resp, Mapping) else ""
            if not next_tok or remaining <= 0:
                break
            page_token = next_tok

        return {"items": items_out, "prefixes": prefixes_out}

    def get_bytes(
        self,
        object_path: str,
        *,
        max_bytes: Optional[int] = None,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """Reads an object's bytes and metadata, enforcing `max_bytes` (`<= 16 MiB` default cap)."""
        meta = self.head_object(object_path)
        if meta is None:
            raise GCSStorageError(
                "GCS_NOT_FOUND",
                f"GCS object 'gs://{self.bucket}/{object_path}' was not found.",
                status_code=404,
                details={"object_path": object_path},
            )
        eff_cap = int(max_bytes) if max_bytes is not None else MAX_IN_MEMORY_READ_BYTES
        if meta["size"] > eff_cap:
            raise GCSStorageError(
                "OBJECT_TOO_LARGE_FOR_MEMORY",
                f"GCS object '{meta['object_path']}' ({meta['size']} B) exceeds in-memory read limit ({eff_cap} B); "
                "use download_to_path or open_range_stream.",
                status_code=413,
                details={"object_path": meta["object_path"], "size": meta["size"], "max_bytes": eff_cap},
            )
        bucket = self.require_bucket()
        encoded = urllib.parse.quote(meta["object_path"], safe="")
        gen_q = ""
        if meta.get("generation"):
            gen_q = f"&generation={urllib.parse.quote(str(meta['generation']), safe='')}"
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}?alt=media{gen_q}"
        _, _, raw_bytes = self._gcs_request(
            "GET",
            url,
            headers={"Cache-Control": "no-cache, no-store"},
            expect_json=False,
            timeout=30.0,
        )
        return bytes(raw_bytes), meta

    def get_json(
        self,
        object_path: str,
        *,
        default: Any = _MISSING_SENTINEL,
    ) -> Tuple[Dict[str, Any], str]:
        """
        Reads and parses a JSON document from GCS along with its `generation` string.
        Attempts a single-RTT direct `GET ?alt=media` read first (using the `x-goog-generation`
        header returned by GCS JSON API v1), falling back to `head_object()` only if the
        header is absent (e.g., minimal local fake servers).
        When absent (`404`): raises `GCS_NOT_FOUND` unless `default` is supplied, in which case
        returns `(copy.deepcopy(default), "0")`.
        """
        bucket = self.require_bucket()
        valid_path = validate_gcs_object_path(object_path)
        encoded = urllib.parse.quote(valid_path, safe="")
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}?alt=media"
        status, resp_headers, raw_body = self._gcs_request(
            "GET",
            url,
            headers={"Cache-Control": "no-cache, no-store"},
            expect_json=False,
            allow_404=True,
            timeout=30.0,
        )
        if status == 404:
            if default is not _MISSING_SENTINEL:
                return copy.deepcopy(default), "0"
            raise GCSStorageError(
                "GCS_NOT_FOUND",
                f"GCS object 'gs://{bucket}/{valid_path}' was not found.",
                status_code=404,
                details={"object_path": valid_path},
            )

        raw_bytes = bytes(raw_body)
        if len(raw_bytes) > MAX_IN_MEMORY_READ_BYTES:
            raise GCSStorageError(
                "OBJECT_TOO_LARGE_FOR_MEMORY",
                f"GCS object '{valid_path}' ({len(raw_bytes)} B) exceeds in-memory read limit ({MAX_IN_MEMORY_READ_BYTES} B).",
                status_code=413,
                details={"object_path": valid_path, "size": len(raw_bytes), "max_bytes": MAX_IN_MEMORY_READ_BYTES},
            )

        generation = str(resp_headers.get("x-goog-generation") or "").strip()
        if not generation:
            # Linearizability safeguard: never pair a body read with a later `head_object()` generation
            # (which causes a TOCTOU race under concurrent CAS writers). Fall back to generation-pinned
            # `get_bytes()` (`head_object` -> `GET ?alt=media&generation=G`) on servers omitting
            # `x-goog-generation` from media responses.
            try:
                raw_bytes, meta = self.get_bytes(valid_path, max_bytes=MAX_IN_MEMORY_READ_BYTES)
            except GCSStorageError as exc:
                if exc.status_code == 404 and default is not _MISSING_SENTINEL:
                    return copy.deepcopy(default), "0"
                raise
            generation = str(meta["generation"])

        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise GCSStorageError(
                "INVALID_JSON_OBJECT",
                f"GCS object '{object_path}' does not contain valid UTF-8 JSON: {exc}",
                status_code=502,
            ) from exc
        if not isinstance(parsed, dict):
            raise GCSStorageError(
                "INVALID_JSON_OBJECT",
                f"GCS JSON object '{object_path}' must contain a top-level JSON object.",
                status_code=502,
            )
        return parsed, generation

    def download_to_path(
        self,
        object_path: str,
        dest_path: Path,
        *,
        chunk_bytes: int = STREAM_CHUNK_BYTES,
    ) -> Dict[str, Any]:
        """Streams a GCS object in bounded `<= 16 MiB` memory to a `0o600` temp file and commits via `os.replace`."""
        bucket = self.require_bucket()
        valid_path = validate_gcs_object_path(object_path)
        meta = self.head_object(valid_path)
        if meta is None:
            raise GCSStorageError(
                "GCS_NOT_FOUND",
                f"GCS object 'gs://{bucket}/{valid_path}' was not found.",
                status_code=404,
                details={"object_path": valid_path},
            )

        resolved_dest = Path(dest_path).expanduser().resolve()
        resolved_dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{resolved_dest.name}.",
            suffix=f".{os.getpid()}.{threading.get_ident()}.part",
            dir=str(resolved_dest.parent),
        )
        tmp_path = Path(tmp_name)
        _register_temp_path(tmp_path)

        encoded = urllib.parse.quote(valid_path, safe="")
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}?alt=media"
        eff_chunk = max(16 * 1024, min(4 * 1024 * 1024, int(chunk_bytes)))

        try:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            token = self._get_token()
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}, method="GET")
            bytes_written = 0
            with os.fdopen(fd, "wb") as out_fh:
                with self._http_opener(req, timeout=120.0) as resp:
                    while True:
                        buf = resp.read(eff_chunk)
                        if not buf:
                            break
                        out_fh.write(buf)
                        bytes_written += len(buf)
                out_fh.flush()
                os.fsync(out_fh.fileno())
            if meta["size"] > 0 and bytes_written != meta["size"]:
                raise GCSStorageError(
                    "INCOMPLETE_DOWNLOAD",
                    f"Downloaded {bytes_written} B for '{valid_path}', expected {meta['size']} B.",
                    status_code=502,
                )
            os.replace(str(tmp_path), str(resolved_dest))
            _fsync_parent_dir(resolved_dest)
            with _ACTIVE_TEMP_LOCK:
                _ACTIVE_TEMP_PATHS.discard(str(tmp_path))
            return meta
        except urllib.error.HTTPError as err:
            _cleanup_temp_path(tmp_path)
            if err.code == 404:
                raise GCSStorageError("GCS_NOT_FOUND", f"GCS object '{valid_path}' not found.", status_code=404) from err
            raise GCSStorageError(
                "GCS_API_ERROR",
                f"Failed streaming '{valid_path}' from GCS (HTTP {err.code}).",
                status_code=int(err.code),
            ) from err
        except GCSStorageError:
            _cleanup_temp_path(tmp_path)
            raise
        except Exception as exc:
            _cleanup_temp_path(tmp_path)
            raise GCSStorageError(
                "GCS_UNREACHABLE",
                f"Error streaming '{valid_path}' to disk: {exc}",
                status_code=503,
            ) from exc

    def open_range_stream(
        self,
        object_path: str,
        *,
        range_header: Optional[str] = None,
        if_range: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Opens a bounded `64 KiB`-chunked HTTP `200` or `206 Partial Content` byte stream from GCS.
        Honors RFC 9110 `Range` (`bytes=start-end`, `bytes=start-`, `bytes=-suffix`), `If-Range`
        (preventing torn reads across object replacements), and `416 Range Not Satisfiable`.
        """
        bucket = self.require_bucket()
        valid_path = validate_gcs_object_path(object_path)
        meta = self.head_object(valid_path)
        if meta is None:
            raise GCSStorageError(
                "GCS_NOT_FOUND",
                f"GCS media object '{valid_path}' was not found.",
                status_code=404,
                details={"object_path": valid_path},
            )

        total_size = int(meta["size"])
        etag = meta["etag"]
        gen = meta["generation"]
        use_range = bool(range_header and str(range_header).strip())

        if use_range and if_range and str(if_range).strip():
            cond = str(if_range).strip()
            if cond not in (etag, etag.strip('"'), f'"{etag.strip(chr(34))}"', gen, f'"{gen}"'):
                use_range = False

        start_byte = 0
        end_byte = max(0, total_size - 1)
        status_code = 200

        if use_range:
            raw_rng = str(range_header).strip()
            m = _RANGE_HEADER_RE.match(raw_rng)
            if not m or total_size == 0:
                raise GCSStorageError(
                    "GCS_RANGE_NOT_SATISFIABLE",
                    f"Invalid or unsatisfiable Range header '{raw_rng}' for {total_size}-byte object.",
                    status_code=416,
                    details={"content_range": f"bytes */{total_size}", "size": total_size},
                )
            s_part, e_part = m.group(1), m.group(2)
            if not s_part and not e_part:
                raise GCSStorageError(
                    "GCS_RANGE_NOT_SATISFIABLE",
                    f"Empty byte range '{raw_rng}'.",
                    status_code=416,
                    details={"content_range": f"bytes */{total_size}", "size": total_size},
                )
            if not s_part:
                suffix_len = int(e_part)
                if suffix_len <= 0:
                    raise GCSStorageError(
                        "GCS_RANGE_NOT_SATISFIABLE",
                        f"Zero-length suffix range '{raw_rng}'.",
                        status_code=416,
                        details={"content_range": f"bytes */{total_size}", "size": total_size},
                    )
                start_byte = max(0, total_size - suffix_len)
                end_byte = total_size - 1
            else:
                start_byte = int(s_part)
                end_byte = int(e_part) if e_part else (total_size - 1)
                if start_byte >= total_size or start_byte > end_byte:
                    raise GCSStorageError(
                        "GCS_RANGE_NOT_SATISFIABLE",
                        f"Range {start_byte}-{end_byte} exceeds object size {total_size}.",
                        status_code=416,
                        details={"content_range": f"bytes */{total_size}", "size": total_size},
                    )
                end_byte = min(end_byte, total_size - 1)
            status_code = 206

        content_length = (end_byte - start_byte + 1) if total_size > 0 else 0
        encoded = urllib.parse.quote(valid_path, safe="")
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}?alt=media"
        token = self._get_token()
        req_headers: Dict[str, str] = {"Authorization": f"Bearer {token}"}
        if status_code == 206 and total_size > 0:
            req_headers["Range"] = f"bytes={start_byte}-{end_byte}"

        req = urllib.request.Request(url, headers=req_headers, method="GET")
        try:
            resp = self._http_opener(req, timeout=60.0)
        except urllib.error.HTTPError as err:
            if err.code == 416:
                raise GCSStorageError(
                    "GCS_RANGE_NOT_SATISFIABLE",
                    f"GCS rejected Range {start_byte}-{end_byte}/{total_size}.",
                    status_code=416,
                    details={"content_range": f"bytes */{total_size}", "size": total_size},
                ) from err
            if err.code == 404:
                raise GCSStorageError("GCS_NOT_FOUND", f"GCS object '{valid_path}' not found.", status_code=404) from err
            raise GCSStorageError(
                "GCS_API_ERROR",
                f"GCS media stream failed (HTTP {err.code}).",
                status_code=int(err.code),
            ) from err
        except Exception as exc:
            raise GCSStorageError("GCS_UNREACHABLE", f"GCS media stream connection error: {exc}", status_code=503) from exc

        closed = threading.Event()

        def _close() -> None:
            if not closed.is_set():
                closed.set()
                try:
                    resp.close()
                except Exception:
                    pass

        def _iter_chunks() -> Iterator[bytes]:
            remaining = content_length
            try:
                while remaining > 0 and not closed.is_set():
                    to_read = min(MEDIA_RANGE_CHUNK_BYTES, remaining)
                    chunk = resp.read(to_read)
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk
            finally:
                _close()

        out_headers: Dict[str, str] = {
            "Content-Type": meta["content_type"],
            "Content-Length": str(content_length),
            "Accept-Ranges": "bytes",
            "ETag": etag if etag.startswith('"') else f'"{etag}"',
            "X-Gcs-Generation": gen,
            "Cache-Control": "private, max-age=60",
        }
        if status_code == 206:
            out_headers["Content-Range"] = f"bytes {start_byte}-{end_byte}/{total_size}"

        return {
            "status_code": status_code,
            "headers": out_headers,
            "stream": _iter_chunks(),
            "close": _close,
            "meta": meta,
        }

    def _upload_multipart_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str,
        if_generation_match: Optional[Union[int, str]] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
        cache_control: Optional[str] = None,
    ) -> Dict[str, Any]:
        bucket = self.require_bucket()
        boundary = f"platodoom_gcs_{secrets.token_hex(12)}"
        meta_obj: Dict[str, Any] = {
            "name": object_path,
            "contentType": content_type,
        }
        if cache_control:
            meta_obj["cacheControl"] = str(cache_control)
        if custom_metadata:
            meta_obj["metadata"] = {str(k): str(v) for k, v in custom_metadata.items() if v is not None}
        meta_bytes = json.dumps(meta_obj, ensure_ascii=False).encode("utf-8")
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8")
            + meta_bytes
            + f"\r\n--{boundary}\r\nContent-Type: {content_type}\r\n\r\n".encode("utf-8")
            + data
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )

        params: Dict[str, str] = {"uploadType": "multipart", "name": object_path}
        if if_generation_match is not None:
            params["ifGenerationMatch"] = str(if_generation_match)
        url = f"{self.upload_api_base}/b/{urllib.parse.quote(bucket, safe='')}/o?{urllib.parse.urlencode(params)}"
        _, _, uploaded = self._gcs_request(
            "POST",
            url,
            data=body,
            headers={"Content-Type": f"multipart/related; boundary={boundary}"},
            timeout=60.0,
        )
        return dict(uploaded) if isinstance(uploaded, Mapping) else {"name": object_path, "size": len(data)}

    def _upload_resumable_file(
        self,
        object_path: str,
        source_path: Path,
        *,
        content_type: str,
        if_generation_match: Optional[Union[int, str]] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        bucket = self.require_bucket()
        total_bytes = int(source_path.stat().st_size)
        if total_bytes <= MULTIPART_THRESHOLD_BYTES:
            return self._upload_multipart_bytes(
                object_path,
                source_path.read_bytes(),
                content_type=content_type,
                if_generation_match=if_generation_match,
                custom_metadata=custom_metadata,
            )

        meta_obj: Dict[str, Any] = {"name": object_path, "contentType": content_type}
        if custom_metadata:
            meta_obj["metadata"] = {str(k): str(v) for k, v in custom_metadata.items() if v is not None}

        params: Dict[str, str] = {"uploadType": "resumable", "name": object_path}
        if if_generation_match is not None:
            params["ifGenerationMatch"] = str(if_generation_match)
        init_url = f"{self.upload_api_base}/b/{urllib.parse.quote(bucket, safe='')}/o?{urllib.parse.urlencode(params)}"
        _, init_headers, _ = self._gcs_request(
            "POST",
            init_url,
            data=json.dumps(meta_obj).encode("utf-8"),
            headers={
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": content_type,
                "X-Upload-Content-Length": str(total_bytes),
            },
            expect_json=False,
            timeout=30.0,
        )
        session_uri = init_headers.get("location")
        if not session_uri:
            raise GCSStorageError(
                "GCS_API_ERROR",
                f"GCS resumable upload initiation for '{object_path}' omitted Location header.",
                status_code=502,
            )

        offset = 0
        final_meta: Optional[Dict[str, Any]] = None
        with open(source_path, "rb") as fh:
            while offset < total_bytes:
                chunk = fh.read(RESUMABLE_CHUNK_BYTES)
                if not chunk:
                    break
                end_byte = offset + len(chunk) - 1
                status, _, body_bytes = self._gcs_request(
                    "PUT",
                    session_uri,
                    data=chunk,
                    headers={
                        "Content-Type": content_type,
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {offset}-{end_byte}/{total_bytes}",
                    },
                    expect_json=False,
                    allow_308=True,
                    timeout=180.0,
                )
                offset += len(chunk)
                if status in (200, 201) and body_bytes:
                    try:
                        parsed = json.loads(body_bytes.decode("utf-8", errors="replace"))
                        if isinstance(parsed, Mapping):
                            final_meta = dict(parsed)
                    except Exception:
                        pass

        if final_meta is None:
            probed = self.head_object(object_path)
            if probed is None:
                raise GCSStorageError(
                    "GCS_API_ERROR",
                    f"Resumable upload of '{object_path}' completed without object confirmation.",
                    status_code=502,
                )
            return probed
        return final_meta

    def _resolve_conflict_write(
        self,
        object_path: str,
        writer_fn: Callable[[str, Optional[Union[int, str]]], Dict[str, Any]],
        *,
        conflict_policy: str,
        if_generation_match: Optional[Union[int, str]],
    ) -> Dict[str, Any]:
        valid_path = validate_gcs_object_path(object_path)
        policy = str(conflict_policy or "replace").strip().lower()
        if policy not in ("replace", "unique_suffix", "ask", "skip"):
            raise GCSStorageError(
                "INVALID_CONFLICT_POLICY",
                f"Unsupported conflict_policy '{conflict_policy}'. Expected replace, unique_suffix, ask, or skip.",
                status_code=400,
            )

        if if_generation_match is not None:
            raw_uploaded = writer_fn(valid_path, if_generation_match)
            mode = "create" if str(if_generation_match) == "0" else "replace"
            return self._format_object_meta(raw_uploaded, fallback_path=valid_path, mode=mode)

        parent, stem, ext = _split_stem_and_ext(valid_path)
        lock = self._get_prefix_lock(parent or "root")
        with lock:
            if policy == "replace":
                existed = self.head_object(valid_path) is not None
                raw_uploaded = writer_fn(valid_path, None)
                return self._format_object_meta(
                    raw_uploaded,
                    fallback_path=valid_path,
                    mode="replace" if existed else "create",
                )

            if policy == "skip":
                existing = self.head_object(valid_path)
                if existing is not None:
                    existing["mode"] = "skip"
                    return existing
                try:
                    raw_uploaded = writer_fn(valid_path, 0)
                    return self._format_object_meta(raw_uploaded, fallback_path=valid_path, mode="create")
                except GCSStorageError as exc:
                    if exc.status_code == 412:
                        existing_after = self.head_object(valid_path)
                        if existing_after is not None:
                            existing_after["mode"] = "skip"
                            return existing_after
                    raise

            if policy == "ask":
                try:
                    raw_uploaded = writer_fn(valid_path, 0)
                    return self._format_object_meta(raw_uploaded, fallback_path=valid_path, mode="create")
                except GCSStorageError as exc:
                    if exc.status_code == 412:
                        raise GCSStorageError(
                            "DUPLICATE_CONFLICT",
                            f"Object '{os.path.basename(valid_path)}' already exists at '{valid_path}'.",
                            status_code=409,
                            details={"object_path": valid_path, "name": os.path.basename(valid_path)},
                        ) from exc
                    raise

            # policy == "unique_suffix"
            for idx in range(0, MAX_UNIQUE_SUFFIX_ATTEMPTS):
                candidate = (
                    valid_path
                    if idx == 0
                    else (f"{parent}/{stem}_{idx + 1}{ext}" if parent else f"{stem}_{idx + 1}{ext}")
                )
                try:
                    raw_uploaded = writer_fn(candidate, 0)
                    return self._format_object_meta(
                        raw_uploaded,
                        fallback_path=candidate,
                        mode="create" if idx == 0 else "unique_suffix",
                    )
                except GCSStorageError as exc:
                    if exc.status_code == 412:
                        continue
                    raise

            fallback_candidate = (
                f"{parent}/{stem}_{secrets.token_hex(3)}{ext}"
                if parent
                else f"{stem}_{secrets.token_hex(3)}{ext}"
            )
            raw_uploaded = writer_fn(fallback_candidate, 0)
            return self._format_object_meta(raw_uploaded, fallback_path=fallback_candidate, mode="unique_suffix")

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "",
        if_generation_match: Optional[Union[int, str]] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
        cache_control: Optional[str] = None,
        conflict_policy: str = "replace",
    ) -> Dict[str, Any]:
        """Atomically uploads in-memory bytes with optional `ifGenerationMatch` or `conflict_policy`."""
        valid_path = validate_gcs_object_path(object_path)
        eff_ctype = _guess_content_type(valid_path, content_type)
        payload_bytes = bytes(data)

        with self._upload_semaphore:
            return self._resolve_conflict_write(
                valid_path,
                lambda target, gen_match: self._upload_multipart_bytes(
                    target,
                    payload_bytes,
                    content_type=eff_ctype,
                    if_generation_match=gen_match,
                    custom_metadata=custom_metadata,
                    cache_control=cache_control,
                ),
                conflict_policy=conflict_policy,
                if_generation_match=if_generation_match,
            )

    def put_file_streaming(
        self,
        object_path: str,
        source_path: Path,
        *,
        content_type: str = "",
        conflict_policy: str = "unique_suffix",
        if_generation_match: Optional[Union[int, str]] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Streams a local file to GCS using multipart (`<= 5 MiB`) or `8 MiB` resumable chunks (`> 5 MiB`),
        keeping steady-state memory `<= 16 MiB` and enforcing `conflict_policy` (`unique_suffix`, `ask`, `replace`).
        """
        src = Path(source_path).expanduser().resolve()
        if not src.is_file():
            raise GCSStorageError(
                "SOURCE_FILE_MISSING",
                f"Local upload source file does not exist: {src}",
                status_code=400,
            )
        valid_path = validate_gcs_object_path(object_path)
        eff_ctype = _guess_content_type(valid_path, content_type)

        with self._upload_semaphore:
            return self._resolve_conflict_write(
                valid_path,
                lambda target, gen_match: self._upload_resumable_file(
                    target,
                    src,
                    content_type=eff_ctype,
                    if_generation_match=gen_match,
                    custom_metadata=custom_metadata,
                ),
                conflict_policy=conflict_policy,
                if_generation_match=if_generation_match,
            )

    def put_json(
        self,
        object_path: str,
        payload: Mapping[str, Any],
        *,
        if_generation_match: Optional[Union[int, str]] = None,
        custom_metadata: Optional[Mapping[str, str]] = None,
        cache_control: Optional[str] = "no-cache, max-age=0",
    ) -> Dict[str, Any]:
        """Serializes and uploads a UTF-8 JSON object with optional `ifGenerationMatch` precondition, inline `custom_metadata`, and no-cache edge-bypass defaults."""
        if not isinstance(payload, Mapping):
            raise GCSStorageError("INVALID_JSON_PAYLOAD", "JSON payload must be a mapping.", status_code=400)
        serialized = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        return self.put_bytes(
            object_path,
            serialized,
            content_type="application/json",
            if_generation_match=if_generation_match,
            custom_metadata=custom_metadata,
            cache_control=cache_control,
            conflict_policy="replace",
        )

    def cas_update_json(
        self,
        object_path: str,
        mutator_fn: Callable[[Optional[Dict[str, Any]]], Dict[str, Any]],
        *,
        max_retries: int = MAX_CAS_RETRIES,
        custom_metadata: Optional[Union[Mapping[str, str], Callable[[Dict[str, Any]], Mapping[str, str]]]] = None,
        metadata_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, str]]] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """
        Optimistic Concurrency Control (OCC) Compare-And-Swap loop using GCS `generation` +
        `ifGenerationMatch` (`0` when absent). Retries up to `max_retries` (`5` -> `6` total attempts)
        with truncated exponential backoff + jitter on HTTP `412`, raising `CATALOG_CONCURRENCY_CONFLICT` (`409`)
        if contention persists. Supports atomic covering-index `custom_metadata` / `metadata_fn`.
        """
        valid_path = validate_gcs_object_path(object_path)
        eff_retries = max(0, int(max_retries))

        for attempt in range(eff_retries + 1):
            try:
                current_doc, generation = self.get_json(valid_path, default=None)
            except GCSStorageError as exc:
                if exc.status_code == 404:
                    current_doc, generation = None, "0"
                else:
                    raise

            working_copy = copy.deepcopy(current_doc) if isinstance(current_doc, dict) else None
            next_doc = mutator_fn(working_copy)
            if not isinstance(next_doc, dict):
                raise GCSStorageError(
                    "INVALID_JSON_PAYLOAD",
                    f"CAS mutator for '{valid_path}' must return a dict.",
                    status_code=500,
                )

            resolved_meta: Optional[Mapping[str, str]] = None
            if metadata_fn is not None:
                resolved_meta = metadata_fn(next_doc)
            elif callable(custom_metadata):
                resolved_meta = custom_metadata(next_doc)
            elif isinstance(custom_metadata, Mapping):
                resolved_meta = custom_metadata

            try:
                written_meta = self.put_json(
                    valid_path,
                    next_doc,
                    if_generation_match=generation,
                    custom_metadata=resolved_meta,
                )
                return next_doc, str(written_meta["generation"])
            except GCSStorageError as exc:
                if exc.status_code == 412:
                    if attempt < eff_retries:
                        delay = min(1.6, 0.1 * (2 ** attempt)) + random.uniform(0.0, 0.05)
                        time.sleep(delay)
                        continue
                    raise GCSStorageError(
                        "CATALOG_CONCURRENCY_CONFLICT",
                        f"Concurrent update conflict on '{valid_path}' exceeded {eff_retries + 1} CAS attempts.",
                        status_code=409,
                        details={"object_path": valid_path, "attempts": eff_retries + 1},
                    ) from exc
                raise

        raise GCSStorageError(
            "CATALOG_CONCURRENCY_CONFLICT",
            f"CAS loop exhausted for '{valid_path}'.",
            status_code=409,
        )

    def delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool:
        """Deletes a GCS object; returns `True` if deleted, `False` if absent when `ignore_missing=True`."""
        bucket = self.require_bucket()
        valid_path = validate_gcs_object_path(object_path)
        encoded = urllib.parse.quote(valid_path, safe="")
        url = f"{self.api_base}/b/{urllib.parse.quote(bucket, safe='')}/o/{encoded}"
        status, _, _ = self._gcs_request("DELETE", url, expect_json=False, allow_404=ignore_missing, timeout=20.0)
        return status != 404

    def copy_or_move_object(
        self,
        src_path: str,
        dst_path: str,
        *,
        delete_source: bool = False,
        conflict_policy: str = "unique_suffix",
    ) -> Dict[str, Any]:
        """Server-side GCS `rewriteTo` copy (plus source delete when `delete_source=True`) with conflict resolution."""
        bucket = self.require_bucket()
        valid_src = validate_gcs_object_path(src_path)
        valid_dst = validate_gcs_object_path(dst_path)

        if valid_src == valid_dst:
            existing = self.head_object(valid_src)
            if existing is None:
                raise GCSStorageError("GCS_NOT_FOUND", f"Source object '{valid_src}' not found.", status_code=404)
            existing["mode"] = "noop"
            return existing

        def _rewrite_once(target_dst: str, gen_match: Optional[Union[int, str]]) -> Dict[str, Any]:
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
                url = f"{self.api_base}/b/{b_enc}/o/{src_enc}/rewriteTo/b/{b_enc}/o/{dst_enc}{qs}"
                _, _, resp = self._gcs_request("POST", url, data=b"", timeout=60.0)
                if isinstance(resp, Mapping) and resp.get("done") is True:
                    res_obj = resp.get("resource")
                    return dict(res_obj) if isinstance(res_obj, Mapping) else {"name": target_dst}
                next_rt = str(resp.get("rewriteToken") or "").strip() if isinstance(resp, Mapping) else ""
                if not next_rt:
                    raise GCSStorageError("GCS_API_ERROR", "GCS rewrite response omitted rewriteToken.", status_code=502)
                rewrite_token = next_rt

        copied_meta = self._resolve_conflict_write(
            valid_dst,
            _rewrite_once,
            conflict_policy=conflict_policy,
            if_generation_match=None,
        )
        if delete_source and copied_meta["object_path"] != valid_src:
            self.delete_object(valid_src, ignore_missing=True)
        return copied_meta


# ---------------------------------------------------------------------------
# Web-Delivery Media Packaging (`web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, `feeds/catalog.json`)
# ---------------------------------------------------------------------------
def _probe_local_video_media(video_path: Path) -> Dict[str, Any]:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise GCSStorageError(
            "MEDIA_TOOLS_MISSING",
            "ffprobe binary is required on PATH for web video packaging.",
            status_code=503,
        )
    p = Path(video_path).expanduser().resolve()
    if not p.is_file() or p.stat().st_size <= 0:
        raise GCSStorageError("INVALID_MEDIA_FILE", f"Video file is missing or empty: {p}", status_code=400)

    try:
        res = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration,size:stream=codec_type,codec_name,pix_fmt,width,height,avg_frame_rate,r_frame_rate",
                "-of",
                "json",
                str(p),
            ],
            capture_output=True,
            text=True,
            timeout=20.0,
            check=True,
        )
        parsed = json.loads(res.stdout or "{}")
    except Exception as exc:
        raise GCSStorageError("CORRUPT_MEDIA_FILE", f"ffprobe failed on '{p.name}': {exc}", status_code=400) from exc

    streams = parsed.get("streams") if isinstance(parsed.get("streams"), list) else []
    fmt = parsed.get("format") if isinstance(parsed.get("format"), Mapping) else {}
    v_stream = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"), None)
    if not v_stream:
        raise GCSStorageError("INVALID_MEDIA_FILE", f"'{p.name}' has no video stream.", status_code=400)

    width = int(v_stream.get("width") or 0)
    height = int(v_stream.get("height") or 0)
    dur = float(fmt.get("duration") or v_stream.get("duration") or 0.0)
    fps = 24.0
    for rate_key in ("avg_frame_rate", "r_frame_rate"):
        raw_r = str(v_stream.get(rate_key) or "").strip()
        if raw_r and raw_r not in ("0/0", "N/A"):
            try:
                if "/" in raw_r:
                    n_s, d_s = raw_r.split("/", 1)
                    d_f = float(d_s)
                    if d_f > 0:
                        val = float(n_s) / d_f
                        if 1.0 <= val <= 120.5:
                            fps = round(val, 3)
                            break
                else:
                    val = float(raw_r)
                    if 1.0 <= val <= 120.5:
                        fps = round(val, 3)
                        break
            except Exception:
                pass

    return {
        "width": width,
        "height": height,
        "duration_sec": round(max(0.05, dur), 3),
        "fps": int(round(fps)) if abs(fps - round(fps)) < 0.08 else fps,
        "has_audio": a_stream is not None,
        "pix_fmt": str(v_stream.get("pix_fmt") or ""),
        "video_codec": str(v_stream.get("codec_name") or ""),
        "audio_codec": str(a_stream.get("codec_name") or "") if a_stream else None,
        "size_bytes": int(p.stat().st_size),
    }


def _compute_aspect_ratio_str(width: int, height: int, explicit: Optional[str] = None) -> str:
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    if width <= 0 or height <= 0:
        return "9:16"
    ratio = float(width) / float(height)
    for target, label in ((9 / 16, "9:16"), (16 / 9, "16:9"), (1.0, "1:1"), (4 / 3, "4:3"), (3 / 4, "3:4")):
        if abs(ratio - target) <= 0.045:
            return label
    g = math.gcd(width, height) or 1
    rw, rh = width // g, height // g
    if rw <= 32 and rh <= 32:
        return f"{rw}:{rh}"
    return f"{ratio:.2f}:1"


def _probe_frame_mean_luma(video_path: Path, timestamp_sec: float, ffmpeg_bin: str) -> float:
    """Samples a 64x64 grayscale frame via FFmpeg pipe to compute exact mean luma in [0, 255] without PIL."""
    seek = max(0.0, float(timestamp_sec))
    try:
        res = subprocess.run(
            [
                ffmpeg_bin,
                "-v",
                "error",
                "-ss",
                f"{seek:.4f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=64:64,format=gray",
                "-f",
                "rawvideo",
                "pipe:1",
            ],
            capture_output=True,
            timeout=12.0,
            check=False,
        )
        raw = res.stdout or b""
        if not raw:
            return -1.0
        return float(sum(raw)) / float(len(raw))
    except Exception:
        return -1.0


def extract_non_black_poster_jpeg(
    video_path: Path,
    dest_jpg_path: Path,
    *,
    duration_sec: float,
    watermarked: bool = False,
    max_bytes: int = 150 * 1024,
) -> Dict[str, Any]:
    """
    Extracts a representative non-black JPEG poster frame strictly prior to the 3.0s CRT
    shutdown collapse (`duration_sec - 3.2s` window when `duration_sec > 3.5s`), preserving
    native aspect ratio and stepping JPEG compression so size `<= 150 KiB`.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise GCSStorageError("MEDIA_TOOLS_MISSING", "ffmpeg binary is required on PATH.", status_code=503)

    src = Path(video_path).expanduser().resolve()
    dst = Path(dest_jpg_path).expanduser().resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    dur = max(0.1, float(duration_sec))

    if dur > 3.5:
        safe_end = max(0.25, dur - 3.2)
        candidates = [
            round(min(1.0, safe_end * 0.35), 4),
            round(safe_end * 0.55, 4),
            round(safe_end * 0.20, 4),
            0.15,
        ]
    elif watermarked:
        # Short watermarked clip (< 3.5s): CRT shutdown occupies the final 10% of clip duration
        safe_end = max(0.08, dur * 0.55)
        candidates = [
            round(dur * 0.22, 4),
            round(safe_end, 4),
            0.05,
        ]
    else:
        candidates = [
            round(max(0.05, dur * 0.30), 4),
            round(max(0.05, dur * 0.50), 4),
            round(max(0.02, dur * 0.12), 4),
            0.0,
        ]

    best_ts = candidates[0]
    best_luma = -1.0
    for ts in candidates:
        luma = _probe_frame_mean_luma(src, ts, ffmpeg_bin)
        if luma > best_luma:
            best_luma = luma
            best_ts = ts
        if luma >= 12.0:
            best_ts = ts
            best_luma = luma
            break

    tmp_jpg = dst.parent / f".{dst.name}.{os.getpid()}.{threading.get_ident()}.part.jpg"
    _register_temp_path(tmp_jpg)
    try:
        # Step FFmpeg mjpeg quality (4 ~ q82, 7 ~ q72, 12 ~ q60, plus gentle max-edge cap if still > 150 KiB)
        encode_attempts = [
            (4, "scale='min(1080,iw)':-2"),
            (8, "scale='min(960,iw)':-2"),
            (13, "scale='min(768,iw)':-2"),
            (18, "scale='min(640,iw)':-2"),
        ]
        encoded_ok = False
        for qv, scale_vf in encode_attempts:
            for seek_ts in (best_ts, 0.0):
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{max(0.0, seek_ts):.4f}",
                    "-i",
                    str(src),
                    "-frames:v",
                    "1",
                    "-vf",
                    f"{scale_vf},setsar=1",
                    "-q:v",
                    str(qv),
                    str(tmp_jpg),
                ]
                subprocess.run(cmd, capture_output=True, timeout=15.0, check=False)
                if tmp_jpg.is_file() and tmp_jpg.stat().st_size > 128:
                    encoded_ok = True
                    break
            if encoded_ok and tmp_jpg.stat().st_size <= max_bytes:
                break

        if not encoded_ok or not tmp_jpg.is_file():
            raise GCSStorageError(
                "POSTER_EXTRACTION_FAILED",
                f"Failed to extract poster JPEG from '{src.name}'.",
                status_code=500,
            )
        try:
            os.chmod(str(tmp_jpg), 0o600)
        except OSError:
            pass
        os.replace(str(tmp_jpg), str(dst))
        _fsync_parent_dir(dst)
        with _ACTIVE_TEMP_LOCK:
            _ACTIVE_TEMP_PATHS.discard(str(tmp_jpg))
        return {
            "path": str(dst),
            "size_bytes": int(dst.stat().st_size),
            "sampled_at_sec": best_ts,
            "mean_luma": round(max(0.0, best_luma), 2),
        }
    finally:
        _cleanup_temp_path(tmp_jpg)


def _has_mp4_faststart(mp4_path: Path) -> bool:
    """Verifies ISO BMFF top-level `moov` atom appears strictly before `mdat` atom."""
    try:
        total = mp4_path.stat().st_size
        offset = 0
        moov_pos: Optional[int] = None
        mdat_pos: Optional[int] = None
        with open(mp4_path, "rb") as fh:
            while offset + 8 <= total:
                fh.seek(offset)
                hdr = fh.read(16)
                if len(hdr) < 8:
                    break
                size32 = int.from_bytes(hdr[:4], "big")
                box_type = hdr[4:8]
                if size32 == 1:
                    if len(hdr) < 16:
                        break
                    box_size = int.from_bytes(hdr[8:16], "big")
                elif size32 == 0:
                    box_size = total - offset
                else:
                    box_size = size32
                if box_type == b"moov" and moov_pos is None:
                    moov_pos = offset
                elif box_type == b"mdat" and mdat_pos is None:
                    mdat_pos = offset
                if moov_pos is not None and mdat_pos is not None:
                    break
                if box_size < 8:
                    break
                offset += box_size
        return moov_pos is not None and (mdat_pos is None or moov_pos < mdat_pos)
    except Exception:
        return False


def transcode_web_faststart_mp4(
    source_mp4_path: Path,
    dest_web_mp4_path: Path,
    *,
    duration_sec: float,
    has_audio: bool,
    master_size_bytes: int,
) -> Dict[str, Any]:
    """
    Transcodes an archival MP4 into a compact faststart H.264 (`yuv420p`) + 48 kHz stereo AAC
    web playback copy (`<= 25%` of archival master size for masters `>= 512 KiB`, synthesizing
    a clean silent AAC track when `has_audio == False`).
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise GCSStorageError("MEDIA_TOOLS_MISSING", "ffmpeg binary is required on PATH.", status_code=503)

    src = Path(source_mp4_path).expanduser().resolve()
    dst = Path(dest_web_mp4_path).expanduser().resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    dur = max(0.25, float(duration_sec))
    master_bytes = max(1, int(master_size_bytes or src.stat().st_size))
    master_kbps = (master_bytes * 8.0) / (dur * 1000.0)
    initial_v_maxrate_kbps = int(min(1500.0, max(160.0, math.floor(master_kbps * 0.19))))
    audio_kbps = 96 if initial_v_maxrate_kbps >= 320 else 64

    tmp_mp4 = dst.parent / f".{dst.name}.{os.getpid()}.{threading.get_ident()}.part.mp4"
    _register_temp_path(tmp_mp4)

    def _run_encode(*, crf_val: int, v_maxrate_kbps: int, a_kbps: int, downscale_max_edge: Optional[int] = None) -> None:
        vf_parts = ["pad=ceil(iw/2)*2:ceil(ih/2)*2"]
        if downscale_max_edge is not None:
            vf_parts.insert(
                0,
                f"scale='if(gt(iw,ih),min({downscale_max_edge},iw),-2)':'if(gt(iw,ih),-2,min({downscale_max_edge},ih))'",
            )
        vf_parts.extend(["setsar=1", "format=yuv420p"])
        vf_str = ",".join(vf_parts)

        cmd: List[str] = [ffmpeg_bin, "-y", "-v", "error", "-i", str(src)]
        if not has_audio:
            cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"])

        cmd.extend(["-vf", vf_str, "-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "0:a:0"])
        else:
            cmd.extend(["-map", "1:a:0", "-shortest"])

        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                str(crf_val),
                "-maxrate",
                f"{max(80, v_maxrate_kbps)}k",
                "-bufsize",
                f"{max(160, v_maxrate_kbps * 2)}k",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                f"{a_kbps}k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                str(tmp_mp4),
            ]
        )
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=180.0, check=True)
        except subprocess.CalledProcessError as exc:
            stderr_tail = (exc.stderr or "").strip()[-600:]
            raise GCSStorageError(
                "WEB_TRANSCODE_FAILED",
                f"FFmpeg web proxy transcode failed: {stderr_tail or exc}",
                status_code=500,
            ) from exc

    try:
        _run_encode(crf_val=26, v_maxrate_kbps=initial_v_maxrate_kbps, a_kbps=audio_kbps)
        budget_bytes = int(master_bytes * 0.25)
        if master_bytes >= 512 * 1024 and tmp_mp4.stat().st_size > budget_bytes:
            total_target_kbps = max(110.0, ((budget_bytes * 0.88) * 8.0) / (dur * 1000.0))
            tight_a_kbps = 48 if total_target_kbps < 240 else 64
            tight_v_kbps = max(64, int(math.floor(total_target_kbps - tight_a_kbps)))
            _run_encode(
                crf_val=30,
                v_maxrate_kbps=tight_v_kbps,
                a_kbps=tight_a_kbps,
                downscale_max_edge=720 if tight_v_kbps < 280 else 960,
            )

        probe = _probe_local_video_media(tmp_mp4)
        if not probe["has_audio"] or probe["pix_fmt"] != "yuv420p":
            raise GCSStorageError(
                "WEB_TRANSCODE_INVALID",
                f"Web proxy validation failed (has_audio={probe['has_audio']}, pix_fmt={probe['pix_fmt']}).",
                status_code=500,
            )
        faststart_ok = _has_mp4_faststart(tmp_mp4)
        try:
            os.chmod(str(tmp_mp4), 0o600)
        except OSError:
            pass
        os.replace(str(tmp_mp4), str(dst))
        _fsync_parent_dir(dst)
        with _ACTIVE_TEMP_LOCK:
            _ACTIVE_TEMP_PATHS.discard(str(tmp_mp4))
        return {
            "path": str(dst),
            "size_bytes": probe["size_bytes"],
            "width": probe["width"],
            "height": probe["height"],
            "duration_sec": probe["duration_sec"],
            "fps": probe["fps"],
            "has_audio": probe["has_audio"],
            "faststart": faststart_ok,
        }
    finally:
        _cleanup_temp_path(tmp_mp4)


def normalize_video_metadata_field(
    field_name: str,
    raw_value: Any,
    *,
    max_len: int,
    allow_newlines: bool = False,
    strict: bool = True,
) -> str:
    """
    Canonical UTF-8 normalizer and fail-fast bounds validator for human video metadata fields
    (`creator`, `title`, `description`). Returns `""` when omitted or whitespace-only so storage
    always distinguishes absence from literal display fallbacks (`Anonymous` / `No description available`).
    """
    if raw_value is None:
        return ""
    if not isinstance(raw_value, str):
        if strict:
            raise GCSStorageError(
                "INVALID_VIDEO_METADATA",
                f"Field '{field_name}' must be a string.",
                status_code=400,
                details={"field": field_name},
            )
        text = str(raw_value)
    else:
        text = raw_value

    if allow_newlines:
        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
        cleaned = _CTRL_CHARS_MULTILINE_RE.sub("", cleaned).strip()
    else:
        cleaned = _SINGLE_LINE_WS_CTRL_RE.sub(" ", text)
        cleaned = _CTRL_CHARS_SINGLE_LINE_RE.sub("", cleaned).strip()

    if len(cleaned) > max_len:
        if strict:
            raise GCSStorageError(
                "INVALID_VIDEO_METADATA",
                f"Field '{field_name}' exceeds maximum length of {max_len} characters (got {len(cleaned)}).",
                status_code=400,
                details={
                    "field": field_name,
                    "max_length": max_len,
                    "actual_length": len(cleaned),
                },
            )
        return cleaned[:max_len].strip()
    return cleaned


def normalize_video_metadata(
    payload: Optional[Mapping[str, Any]] = None,
    *,
    creator: Any = _MISSING_SENTINEL,
    title: Any = _MISSING_SENTINEL,
    description: Any = _MISSING_SENTINEL,
    strict: bool = True,
) -> Dict[str, str]:
    """
    Normalizes and validates the canonical human video metadata triple (`creator`, `title`, `description`).
    Explicit keyword arguments override keys in `payload`. Omitted/blank fields normalize to `""`.
    """
    src = payload if isinstance(payload, Mapping) else {}
    raw_creator = src.get("creator") if creator is _MISSING_SENTINEL else creator
    raw_title = src.get("title") if title is _MISSING_SENTINEL else title
    raw_description = src.get("description") if description is _MISSING_SENTINEL else description
    return {
        "creator": normalize_video_metadata_field(
            "creator",
            raw_creator,
            max_len=MAX_VIDEO_CREATOR_LEN,
            allow_newlines=False,
            strict=strict,
        ),
        "title": normalize_video_metadata_field(
            "title",
            raw_title,
            max_len=MAX_VIDEO_TITLE_LEN,
            allow_newlines=False,
            strict=strict,
        ),
        "description": normalize_video_metadata_field(
            "description",
            raw_description,
            max_len=MAX_VIDEO_DESCRIPTION_LEN,
            allow_newlines=True,
            strict=strict,
        ),
    }


_CREATOR_USER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CREATOR_HANDLE_RE = re.compile(r"^[a-z0-9_]{3,24}$")


def normalize_creator_user_id(raw: Any) -> Optional[str]:
    """Normalizes an optional verified creator UUID/ID (`<= 64` safe chars) or returns `None`."""
    if raw is None:
        return None
    cleaned = str(raw).strip()
    if not cleaned:
        return None
    if not _CREATOR_USER_ID_RE.fullmatch(cleaned):
        return None
    return cleaned


def normalize_creator_handle(raw: Any) -> str:
    """Normalizes an optional verified canonical lowercase `@handle` (`^[a-z0-9_]{3,24}$`) or `""`."""
    if raw is None:
        return ""
    cleaned = str(raw).strip().lstrip("@").lower()
    if not cleaned or not _CREATOR_HANDLE_RE.fullmatch(cleaned):
        return ""
    return cleaned


def is_technical_or_prompt_title(title: Any, *, video_id: str = "") -> bool:
    """
    Returns True if `title` is blank or matches a legacy technical video ID, prompt template token,
    seed-bank prefix, or default swap prompt string that must never surface as a human title.
    """
    cleaned = str(title or "").strip()
    if not cleaned:
        return True
    vid = str(video_id or "").strip()
    if vid and cleaned.lower() == vid.lower():
        return True
    if _TECHNICAL_VIDEO_ID_RE.fullmatch(cleaned):
        return True
    if _PROMPT_TEMPLATE_TOKEN_RE.search(cleaned):
        return True
    if _SEED_BANK_PREFIX_RE.search(cleaned):
        return True
    if _DEFAULT_SWAP_PROMPT_RE.search(cleaned):
        return True
    return False


def _normalize_tags(tags: Sequence[Any], *, max_tags: int = 24, max_len: int = 32) -> List[str]:
    out: List[str] = []
    seen: Set[str] = set()
    for raw in tags or ():
        txt = _SAFE_TAG_RE.sub("-", str(raw or "").strip().lower()).strip("-_.")
        if not txt:
            continue
        txt = txt[:max_len].rstrip("-_.")
        if txt and txt not in seen:
            seen.add(txt)
            out.append(txt)
        if len(out) >= max_tags:
            break
    return out


def generate_social_episode_id(*, created_dt: Optional[datetime] = None) -> Tuple[str, str, str]:
    """
    Generates a collision-resistant, URL-safe Platodoom Social episode identifier anchored to
    creation UTC date and timestamp: `(episode_id, utc_date, utc_iso_time)`.
    """
    dt = created_dt.astimezone(timezone.utc) if created_dt is not None else datetime.now(timezone.utc)
    utc_date = dt.strftime("%Y-%m-%d")
    utc_iso_time = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    episode_id = f"ps_{dt.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"
    return episode_id, utc_date, utc_iso_time


def build_social_episode_prefix(episode_id: str, utc_date: str) -> str:
    """
    Builds and validates the canonical `platodoomsocial/<YYYY-MM-DD>/<episode_id>` storage prefix.
    """
    clean_date = str(utc_date or "").strip()
    clean_ep = str(episode_id or "").strip().lower()
    if not SOCIAL_DATE_RE.fullmatch(clean_date):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"Invalid social UTC date '{utc_date}'; expected YYYY-MM-DD.",
            status_code=400,
        )
    if not SOCIAL_EPISODE_ID_RE.fullmatch(clean_ep):
        raise GCSStorageError(
            "INVALID_OBJECT_PATH",
            f"Invalid social episode_id '{episode_id}'.",
            status_code=400,
        )
    prefix = f"{SOCIAL_NAMESPACE_PREFIX}/{clean_date}/{clean_ep}"
    validate_gcs_object_path(f"{prefix}/metadata.json")
    return prefix


def build_social_metadata_doc(
    *,
    episode_id: str,
    channel_id: str,
    video_kind: str,
    creator: Optional[str],
    title: Optional[str],
    description: Optional[str],
    time_iso: str,
    date_str: str,
    render_profile: str,
    gcs_prefix: str,
    source: str = "platodoomsocial",
    status: str = "queued",
    creator_user_id: Optional[str] = None,
    creator_handle: Optional[str] = None,
    extra_fields: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Builds a strict FS-035 `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` payload."""
    clean_prefix = str(gcs_prefix or "").strip().strip("/")
    validate_gcs_object_path(f"{clean_prefix}/metadata.json")
    kind_norm = str(video_kind or "scene").strip().lower()
    if kind_norm not in ("scene", "swap"):
        raise GCSStorageError("INVALID_VIDEO_KIND", f"Invalid video_kind '{video_kind}'.", status_code=400)
    clean_time = str(time_iso or _utc_now_iso()).strip()
    clean_date = str(date_str or clean_time[:10]).strip()
    doc: Dict[str, Any] = {
        "schema_version": 1,
        "episode_id": str(episode_id).strip(),
        "channel_id": str(channel_id).strip().lower(),
        "video_kind": kind_norm,
        "creator": normalize_video_metadata_field(
            "creator", creator, max_len=MAX_VIDEO_CREATOR_LEN, allow_newlines=False, strict=False
        ),
        "creator_user_id": normalize_creator_user_id(creator_user_id),
        "creator_handle": normalize_creator_handle(creator_handle),
        "title": normalize_video_metadata_field(
            "title", title, max_len=MAX_VIDEO_TITLE_LEN, allow_newlines=False, strict=False
        ),
        "description": normalize_video_metadata_field(
            "description", description, max_len=MAX_VIDEO_DESCRIPTION_LEN, allow_newlines=True, strict=False
        ),
        "time": clean_time,
        "date": clean_date,
        "render_profile": str(render_profile or "").strip(),
        "source": str(source or "platodoomsocial").strip() or "platodoomsocial",
        "gcs_prefix": clean_prefix,
        "status": str(status or "queued").strip().lower(),
        "updated_at": _utc_now_iso(),
    }
    if isinstance(extra_fields, Mapping):
        for k, v in extra_fields.items():
            if k not in ("schema_version", "episode_id", "date", "time", "source", "gcs_prefix"):
                doc[str(k)] = copy.deepcopy(v)
    return doc


def write_social_metadata_json(
    gcs: FilmsGCSStore,
    *,
    gcs_output_prefix: str,
    updates: Mapping[str, Any],
) -> Tuple[Dict[str, Any], str]:
    """
    Atomically creates or CAS-updates `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json`,
    preserving immutable submission-time anchors (`schema_version`, `episode_id`, `date`, `time`,
    `source="platodoomsocial"`, `gcs_prefix`) and verified attribution (`creator_user_id`,
    `creator_handle`) across compilation, rendering, and curation updates.
    """
    clean_prefix = _validate_gcs_prefix(str(gcs_output_prefix or "").strip()).rstrip("/")
    meta_obj_path = validate_gcs_object_path(f"{clean_prefix}/metadata.json")
    now_iso = _utc_now_iso()
    m = SOCIAL_EPISODE_PREFIX_RE.fullmatch(clean_prefix)
    parsed_date = m.group(1) if m else ""
    parsed_ep = m.group(2) if m else ""

    def _mutate(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        prev_dict = copy.deepcopy(prev) if isinstance(prev, dict) else {}
        ep_id = str(prev_dict.get("episode_id") or updates.get("episode_id") or parsed_ep).strip()
        date_val = str(prev_dict.get("date") or updates.get("date") or parsed_date or now_iso[:10]).strip()
        time_val = str(prev_dict.get("time") or updates.get("time") or now_iso).strip()
        cid_val = str(updates.get("channel_id") or prev_dict.get("channel_id") or "").strip().lower()
        kind_val = str(updates.get("video_kind") or prev_dict.get("video_kind") or "scene").strip().lower()
        if kind_val not in ("scene", "swap"):
            kind_val = "scene"
        rp_val = str(updates.get("render_profile") or "").strip() or str(prev_dict.get("render_profile") or "").strip()

        raw_creator = updates["creator"] if "creator" in updates else prev_dict.get("creator")
        raw_creator_uid = updates["creator_user_id"] if "creator_user_id" in updates else prev_dict.get("creator_user_id")
        raw_creator_handle = updates["creator_handle"] if "creator_handle" in updates else prev_dict.get("creator_handle")
        raw_title = updates["title"] if "title" in updates else prev_dict.get("title")
        raw_desc = updates["description"] if "description" in updates else prev_dict.get("description")

        merged = dict(prev_dict)
        for k, v in updates.items():
            if k in (
                "schema_version",
                "episode_id",
                "date",
                "time",
                "source",
                "gcs_prefix",
                "creator",
                "creator_user_id",
                "creator_handle",
                "title",
                "description",
                "render_profile",
                "channel_id",
                "video_kind",
            ):
                continue
            merged[str(k)] = copy.deepcopy(v)

        merged["schema_version"] = 1
        merged["episode_id"] = ep_id
        merged["channel_id"] = cid_val
        merged["video_kind"] = kind_val
        merged["creator"] = normalize_video_metadata_field(
            "creator", raw_creator, max_len=MAX_VIDEO_CREATOR_LEN, allow_newlines=False, strict=False
        )
        merged["creator_user_id"] = normalize_creator_user_id(raw_creator_uid)
        merged["creator_handle"] = normalize_creator_handle(raw_creator_handle)
        merged["title"] = normalize_video_metadata_field(
            "title", raw_title, max_len=MAX_VIDEO_TITLE_LEN, allow_newlines=False, strict=False
        )
        merged["description"] = normalize_video_metadata_field(
            "description", raw_desc, max_len=MAX_VIDEO_DESCRIPTION_LEN, allow_newlines=True, strict=False
        )
        merged["time"] = time_val
        merged["date"] = date_val
        merged["render_profile"] = rp_val
        merged["source"] = str(prev_dict.get("source") or updates.get("source") or "platodoomsocial").strip() or "platodoomsocial"
        merged["gcs_prefix"] = clean_prefix
        merged["status"] = str(updates.get("status") or prev_dict.get("status") or "queued").strip().lower()
        merged["updated_at"] = str(updates.get("updated_at") or now_iso)
        return merged

    return gcs.cas_update_json(meta_obj_path, _mutate)


def _video_prefix_for_kind(channel_id: str, video_id: str, video_kind: str) -> str:
    cid = str(channel_id or "").strip().lower()
    vid = str(video_id or "").strip()
    kind = str(video_kind or "scene").strip().lower()
    if not cid or not vid:
        raise GCSStorageError("INVALID_VIDEO_TARGET", "channel_id and video_id must be non-empty.", status_code=400)
    folder = "jobs" if kind == "swap" else "episodes"
    prefix = f"channels/{cid}/{folder}/{vid}"
    validate_gcs_object_path(f"{prefix}/video_meta.json")
    return prefix


def _resolve_video_storage_prefix(
    gcs: FilmsGCSStore,
    *,
    channel_id: str,
    video_id: str,
    video_kind: str,
) -> str:
    """
    Resolves the authoritative GCS folder prefix for `(channel_id, video_id, video_kind)` by
    checking `feeds/catalog.json` (`gcs_prefix` -> parent of `meta_path` -> parent of `web_video_path`)
    so `platodoomsocial/<YYYY-MM-DD>/<episode_id>` videos curate seamlessly alongside `channels/`.
    """
    cid = str(channel_id or "").strip().lower()
    vid = str(video_id or "").strip()
    kind_norm = str(video_kind or "scene").strip().lower()
    try:
        catalog, _ = gcs.get_json(CATALOG_OBJECT_PATH, default={})
        entries = catalog.get("entries") if isinstance(catalog, Mapping) else None
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, Mapping):
                    continue
                if (
                    str(entry.get("channel_id") or "").strip().lower() == cid
                    and str(entry.get("video_id") or "").strip() == vid
                    and str(entry.get("video_kind") or "scene").strip().lower() == kind_norm
                ):
                    candidate = str(entry.get("gcs_prefix") or "").strip().rstrip("/")
                    if not candidate:
                        for key in ("meta_path", "web_video_path", "master_video_path"):
                            raw_p = str(entry.get(key) or "").strip()
                            if "/" in raw_p:
                                candidate = raw_p.rsplit("/", 1)[0].rstrip("/")
                                break
                    if candidate:
                        clean = _validate_gcs_prefix(candidate).rstrip("/")
                        validate_gcs_object_path(f"{clean}/video_meta.json")
                        return clean
    except GCSStorageError:
        pass
    except Exception:
        pass
    return _video_prefix_for_kind(cid, vid, kind_norm)


def _build_catalog_entry_from_meta(meta: Mapping[str, Any], *, meta_path: str) -> Dict[str, Any]:
    return {
        "video_id": str(meta["video_id"]),
        "channel_id": str(meta["channel_id"]),
        "channel_title": str(meta.get("channel_title") or meta["channel_id"]),
        "video_kind": str(meta.get("video_kind") or "scene"),
        "source": str(meta.get("source") or "studio"),
        "aspect_ratio": str(meta.get("aspect_ratio") or "9:16"),
        "width": int(meta.get("width") or 768),
        "height": int(meta.get("height") or 1344),
        "duration_sec": float(meta.get("duration_sec") or 0.0),
        "fps": meta.get("fps") or 24,
        "watermarked": bool(meta.get("watermarked", False)),
        "creator": normalize_video_metadata_field(
            "creator",
            meta.get("creator"),
            max_len=MAX_VIDEO_CREATOR_LEN,
            allow_newlines=False,
            strict=False,
        ),
        "creator_user_id": normalize_creator_user_id(meta.get("creator_user_id")),
        "creator_handle": normalize_creator_handle(meta.get("creator_handle")),
        "title": normalize_video_metadata_field(
            "title",
            meta.get("title"),
            max_len=MAX_VIDEO_TITLE_LEN,
            allow_newlines=False,
            strict=False,
        ),
        "description": normalize_video_metadata_field(
            "description",
            meta.get("description"),
            max_len=MAX_VIDEO_DESCRIPTION_LEN,
            allow_newlines=True,
            strict=False,
        ),
        "tags": list(meta.get("tags") or []),
        "hidden": bool(meta.get("hidden", False)),
        "created_at": str(meta.get("created_at") or _utc_now_iso()),
        "updated_at": str(meta.get("updated_at") or meta.get("created_at") or _utc_now_iso()),
        "web_video_path": str(meta["web_video_path"]),
        "poster_path": str(meta["poster_path"]),
        "master_video_path": str(meta["master_video_path"]),
        "watermarked_video_path": meta.get("watermarked_video_path"),
        "meta_path": meta_path,
        "gcs_prefix": str(meta.get("gcs_prefix") or meta_path.rsplit("/", 1)[0]),
    }


def _recompute_catalog_channels(
    entries: Sequence[Mapping[str, Any]],
    existing_channels: Optional[Mapping[str, Any]] = None,
    *,
    preserve_empty_channels: bool = False,
) -> Dict[str, Dict[str, Any]]:
    channels_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(existing_channels, Mapping):
        for cid, info in existing_channels.items():
            if isinstance(info, Mapping):
                clean_cid = str(cid).strip()
                if not clean_cid:
                    continue
                # Strictly emit clean channel summary keys only (clearing any stale video-specific poster refs)
                channels_map[clean_cid] = {
                    "channel_id": clean_cid,
                    "display_title": str(info.get("display_title") or clean_cid),
                    "video_count": 0,
                    "total_video_count": 0,
                }

    for entry in entries:
        cid = str(entry.get("channel_id") or "").strip()
        if not cid:
            continue
        ch_rec = channels_map.setdefault(
            cid,
            {
                "channel_id": cid,
                "display_title": str(entry.get("channel_title") or cid),
                "video_count": 0,
                "total_video_count": 0,
            },
        )
        if entry.get("channel_title"):
            ch_rec["display_title"] = str(entry["channel_title"])
        ch_rec["total_video_count"] = int(ch_rec.get("total_video_count", 0)) + 1
        if not bool(entry.get("hidden", False)):
            ch_rec["video_count"] = int(ch_rec.get("video_count", 0)) + 1

    if preserve_empty_channels:
        return {cid: val for cid, val in sorted(channels_map.items())}
    return {cid: val for cid, val in sorted(channels_map.items()) if val["total_video_count"] > 0}


def _sort_catalog_entries(entries: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    # Deterministic sort: created_at DESC, video_id ASC.
    by_id = sorted((dict(e) for e in entries), key=lambda x: str(x.get("video_id") or ""))
    return sorted(by_id, key=lambda x: str(x.get("created_at") or ""), reverse=True)


def _project_meta_into_catalog(
    gcs: FilmsGCSStore,
    meta_snapshot: Mapping[str, Any],
    *,
    meta_path: str,
) -> Tuple[Dict[str, Any], str]:
    target_entry = _build_catalog_entry_from_meta(meta_snapshot, meta_path=meta_path)
    target_key = (target_entry["channel_id"], target_entry["video_id"], target_entry["video_kind"])

    def _mutate_catalog(existing: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        base = existing if isinstance(existing, dict) else {}
        prev_entries = base.get("entries") if isinstance(base.get("entries"), list) else []
        kept: List[Dict[str, Any]] = []
        for raw_e in prev_entries:
            if not isinstance(raw_e, Mapping):
                continue
            ekey = (
                str(raw_e.get("channel_id") or ""),
                str(raw_e.get("video_id") or ""),
                str(raw_e.get("video_kind") or "scene"),
            )
            if ekey != target_key:
                kept.append(dict(raw_e))
        kept.append(dict(target_entry))
        sorted_entries = _sort_catalog_entries(kept)
        channels_summary = _recompute_catalog_channels(
            sorted_entries,
            base.get("channels") if isinstance(base.get("channels"), Mapping) else None,
            preserve_empty_channels=True,
        )
        return {
            "schema_version": 1,
            "updated_at": _utc_now_iso(),
            "channels": channels_summary,
            "entries": sorted_entries,
        }

    _, cat_gen = gcs.cas_update_json(CATALOG_OBJECT_PATH, _mutate_catalog)
    return target_entry, cat_gen


def package_rendered_video_for_web(
    gcs: FilmsGCSStore,
    *,
    local_master_or_active_mp4: Path,
    channel_id: str,
    channel_title: str,
    video_id: str,
    video_kind: str,
    master_object_path: str,
    watermarked_object_path: Optional[str] = None,
    watermarked: bool = False,
    source: str = "studio",
    creator: Optional[str] = None,
    creator_user_id: Optional[str] = None,
    creator_handle: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    auto_tags: Sequence[str] = (),
    custom_tags: Sequence[str] = (),
    aspect_ratio: Optional[str] = None,
    created_at: Optional[str] = None,
    gcs_output_prefix: Optional[str] = None,
    render_profile: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Produces `web_<video_id>.mp4` and non-black `poster_<video_id>.jpg` inside an ephemeral
    `0o700` temp directory, uploads both to GCS, commits `video_meta.json` via CAS (preserving
    prior `hidden` state, operator `custom_tags`, and operator-edited `creator`/`title`/`description`),
    and projects into `feeds/catalog.json` via CAS without injecting technical auto-tags.
    """
    bucket = gcs.require_bucket()
    kind_norm = str(video_kind or "scene").strip().lower()
    if kind_norm not in ("scene", "swap"):
        raise GCSStorageError(
            "INVALID_VIDEO_KIND",
            f"Unsupported video_kind '{video_kind}'; expected 'scene' or 'swap'.",
            status_code=400,
        )

    # Pre-validate caller-supplied human metadata strictly BEFORE any media transcode/upload
    clean_creator: Optional[str] = (
        normalize_video_metadata_field(
            "creator", creator, max_len=MAX_VIDEO_CREATOR_LEN, allow_newlines=False, strict=True
        )
        if creator is not None
        else None
    )
    clean_creator_uid: Optional[str] = (
        normalize_creator_user_id(creator_user_id) if creator_user_id is not None else None
    )
    clean_creator_handle: Optional[str] = (
        normalize_creator_handle(creator_handle) if creator_handle is not None else None
    )
    clean_title: Optional[str] = (
        normalize_video_metadata_field(
            "title", title, max_len=MAX_VIDEO_TITLE_LEN, allow_newlines=False, strict=True
        )
        if title is not None
        else None
    )
    clean_description: Optional[str] = (
        normalize_video_metadata_field(
            "description", description, max_len=MAX_VIDEO_DESCRIPTION_LEN, allow_newlines=True, strict=True
        )
        if description is not None
        else None
    )
    _ = auto_tags  # Retained in signature for backward compatibility; technical auto-tags are never injected.

    valid_master_path = validate_gcs_object_path(master_object_path)
    valid_wm_path = validate_gcs_object_path(watermarked_object_path) if watermarked_object_path else None
    if gcs_output_prefix is not None and str(gcs_output_prefix).strip():
        prefix = _validate_gcs_prefix(str(gcs_output_prefix).strip()).rstrip("/")
        validate_gcs_object_path(f"{prefix}/video_meta.json")
    else:
        prefix = _video_prefix_for_kind(channel_id, video_id, kind_norm)
    web_object_path = f"{prefix}/web_{video_id}.mp4"
    poster_object_path = f"{prefix}/poster_{video_id}.jpg"
    meta_object_path = f"{prefix}/video_meta.json"

    src_mp4 = Path(local_master_or_active_mp4).expanduser().resolve()
    probe = _probe_local_video_media(src_mp4)
    eff_aspect = _compute_aspect_ratio_str(probe["width"], probe["height"], explicit=aspect_ratio)

    tmp_dir = Path(tempfile.mkdtemp(prefix=f"platodoom_webpkg_{video_id}_"))
    _register_temp_path(tmp_dir)
    try:
        try:
            os.chmod(str(tmp_dir), 0o700)
        except OSError:
            pass
        local_web = tmp_dir / f"web_{video_id}.mp4"
        local_poster = tmp_dir / f"poster_{video_id}.jpg"

        web_info = transcode_web_faststart_mp4(
            src_mp4,
            local_web,
            duration_sec=probe["duration_sec"],
            has_audio=probe["has_audio"],
            master_size_bytes=probe["size_bytes"],
        )
        poster_info = extract_non_black_poster_jpeg(
            src_mp4,
            local_poster,
            duration_sec=probe["duration_sec"],
            watermarked=watermarked,
        )

        # Topological Commit Step 2: Upload web_<id>.mp4 and poster_<id>.jpg BEFORE metadata/catalog
        web_uploaded = gcs.put_file_streaming(
            web_object_path,
            local_web,
            content_type="video/mp4",
            conflict_policy="replace",
        )
        poster_uploaded = gcs.put_file_streaming(
            poster_object_path,
            local_poster,
            content_type="image/jpeg",
            conflict_policy="replace",
        )

        base_auto_tags: List[str] = []
        explicit_custom = _normalize_tags(custom_tags)
        now_iso = _utc_now_iso()

        # Topological Commit Step 3: Authority CAS on video_meta.json
        def _mutate_meta(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            prev_dict = prev if isinstance(prev, dict) else {}
            preserved_hidden = bool(prev_dict.get("hidden", False))
            preserved_created = str(created_at or prev_dict.get("created_at") or now_iso)
            prev_custom = _normalize_tags(prev_dict.get("custom_tags") or [])
            merged_custom = _normalize_tags([*prev_custom, *explicit_custom])

            prev_creator = normalize_video_metadata_field(
                "creator", prev_dict.get("creator"), max_len=MAX_VIDEO_CREATOR_LEN, strict=False
            )
            prev_creator_uid = normalize_creator_user_id(prev_dict.get("creator_user_id"))
            prev_creator_handle = normalize_creator_handle(prev_dict.get("creator_handle"))
            prev_title = normalize_video_metadata_field(
                "title", prev_dict.get("title"), max_len=MAX_VIDEO_TITLE_LEN, strict=False
            )
            if is_technical_or_prompt_title(prev_title, video_id=str(video_id)):
                prev_title = ""
            prev_description = normalize_video_metadata_field(
                "description",
                prev_dict.get("description"),
                max_len=MAX_VIDEO_DESCRIPTION_LEN,
                allow_newlines=True,
                strict=False,
            )

            eff_creator = prev_creator if (clean_creator is None or clean_creator == "") else clean_creator
            eff_creator_uid = clean_creator_uid if clean_creator_uid is not None else prev_creator_uid
            eff_creator_handle = (
                clean_creator_handle
                if (clean_creator_handle is not None and clean_creator_handle != "")
                else prev_creator_handle
            )
            eff_title = prev_title if (clean_title is None or clean_title == "") else clean_title
            eff_description = (
                prev_description if (clean_description is None or clean_description == "") else clean_description
            )

            return {
                "schema_version": 1,
                "video_id": str(video_id),
                "channel_id": str(channel_id).strip().lower(),
                "channel_title": str(channel_title or prev_dict.get("channel_title") or channel_id),
                "video_kind": kind_norm,
                "source": str(source or prev_dict.get("source") or "studio"),
                "aspect_ratio": eff_aspect,
                "width": probe["width"],
                "height": probe["height"],
                "duration_sec": probe["duration_sec"],
                "fps": probe["fps"],
                "watermarked": bool(watermarked),
                "creator": eff_creator,
                "creator_user_id": eff_creator_uid,
                "creator_handle": eff_creator_handle,
                "title": eff_title,
                "description": eff_description,
                "auto_tags": base_auto_tags,
                "custom_tags": merged_custom,
                "tags": merged_custom,
                "hidden": preserved_hidden,
                "created_at": preserved_created,
                "updated_at": now_iso,
                "master_video_path": valid_master_path,
                "watermarked_video_path": valid_wm_path,
                "web_video_path": web_object_path,
                "poster_path": poster_object_path,
                "gcs_prefix": prefix,
            }

        winning_meta, meta_gen = gcs.cas_update_json(meta_object_path, _mutate_meta)

        social_metadata_path: Optional[str] = None
        if prefix.startswith(f"{SOCIAL_NAMESPACE_PREFIX}/"):
            social_updates: Dict[str, Any] = {
                "episode_id": str(video_id),
                "channel_id": str(channel_id).strip().lower(),
                "video_kind": kind_norm,
                "creator": winning_meta["creator"],
                "creator_user_id": winning_meta.get("creator_user_id"),
                "creator_handle": winning_meta.get("creator_handle", ""),
                "title": winning_meta["title"],
                "description": winning_meta["description"],
                "time": winning_meta["created_at"],
                "source": "platodoomsocial",
                "gcs_prefix": prefix,
                "status": "completed",
                "updated_at": now_iso,
                "master_video_path": valid_master_path,
                "watermarked_video_path": valid_wm_path,
                "web_video_path": web_object_path,
                "poster_path": poster_object_path,
                "video_meta_path": meta_object_path,
                "watermarked": bool(watermarked),
                "aspect_ratio": eff_aspect,
                "width": probe["width"],
                "height": probe["height"],
                "fps": probe["fps"],
                "duration_sec": probe["duration_sec"],
            }
            if render_profile is not None and str(render_profile).strip():
                social_updates["render_profile"] = str(render_profile).strip()
            write_social_metadata_json(gcs, gcs_output_prefix=prefix, updates=social_updates)
            social_metadata_path = f"{prefix}/metadata.json"

        # Topological Commit Step 4: Project winning video_meta.json snapshot into feeds/catalog.json via CAS
        catalog_entry, cat_gen = _project_meta_into_catalog(gcs, winning_meta, meta_path=meta_object_path)

        return {
            "ok": True,
            "video_id": str(video_id),
            "channel_id": str(channel_id).strip().lower(),
            "video_kind": kind_norm,
            "gcs_prefix": prefix,
            "metadata_path": social_metadata_path,
            "master_video_path": valid_master_path,
            "watermarked_video_path": valid_wm_path,
            "web_video_path": web_object_path,
            "web_gcs_uri": f"gs://{bucket}/{web_object_path}",
            "web_size_bytes": int(web_uploaded["size"]),
            "web_faststart": bool(web_info["faststart"]),
            "poster_path": poster_object_path,
            "poster_gcs_uri": f"gs://{bucket}/{poster_object_path}",
            "poster_size_bytes": int(poster_uploaded["size"]),
            "poster_mean_luma": poster_info["mean_luma"],
            "meta_path": meta_object_path,
            "meta_generation": meta_gen,
            "video_meta": winning_meta,
            "catalog_generation": cat_gen,
            "catalog_entry": catalog_entry,
        }
    finally:
        _cleanup_temp_path(tmp_dir)


class _SkipMissingManifest(Exception):
    """Internal control-flow sentinel to skip optional manifest sync without creating orphans."""


def curate_catalog_video(
    gcs: FilmsGCSStore,
    *,
    channel_id: str,
    video_id: str,
    video_kind: str,
    action: str,
    hidden: Optional[bool] = None,
    tags: Optional[Sequence[str]] = None,
    creator: Any = _MISSING_SENTINEL,
    creator_user_id: Any = _MISSING_SENTINEL,
    creator_handle: Any = _MISSING_SENTINEL,
    title: Any = _MISSING_SENTINEL,
    description: Any = _MISSING_SENTINEL,
) -> Dict[str, Any]:
    """
    Studio feed curation operations preventing cross-document write skew and dangling pointers:
      - `set_visibility`: Single-writer CAS on `video_meta.json`, then CAS projection to `feeds/catalog.json`.
      - `set_tags`: Sanitizes tags (`<= 24` tags x `32` chars), CAS on `video_meta.json`, then CAS projection.
      - `set_metadata`: Strict bounds validation (creator<=80, title<=140, description<=1000),
        authoritative CAS on `video_meta.json` (HTTP 404 if absent), then parallel CAS projection
        to `feeds/catalog.json` and conditional manifest sync (`episode.json` / `swap_job.json`)
        with 0 media downloads and <= 3 GCS JSON updates.
      - `delete`: Reverse-topological delete (`feeds/catalog.json` CAS removal -> `video_meta.json` delete ->
        episode/job media & manifest delete).
    """
    gcs.require_bucket()
    cid = str(channel_id or "").strip().lower()
    vid = str(video_id or "").strip()
    kind_norm = str(video_kind or "scene").strip().lower()
    act = str(action or "").strip().lower()
    if kind_norm not in ("scene", "swap"):
        raise GCSStorageError("INVALID_VIDEO_KIND", f"Invalid video_kind '{video_kind}'.", status_code=400)
    if act not in ("set_visibility", "set_tags", "set_metadata", "delete"):
        raise GCSStorageError(
            "INVALID_CURATION_ACTION",
            f"Unsupported curation action '{action}'. Expected set_visibility, set_tags, set_metadata, or delete.",
            status_code=400,
        )

    prefix = _resolve_video_storage_prefix(gcs, channel_id=cid, video_id=vid, video_kind=kind_norm)
    meta_object_path = f"{prefix}/video_meta.json"

    if act == "set_metadata":
        updates: Dict[str, Any] = {}
        if creator is not _MISSING_SENTINEL:
            updates["creator"] = normalize_video_metadata_field(
                "creator", creator, max_len=MAX_VIDEO_CREATOR_LEN, allow_newlines=False, strict=True
            )
        if creator_user_id is not _MISSING_SENTINEL:
            updates["creator_user_id"] = normalize_creator_user_id(creator_user_id)
        if creator_handle is not _MISSING_SENTINEL:
            updates["creator_handle"] = normalize_creator_handle(creator_handle)
        if title is not _MISSING_SENTINEL:
            updates["title"] = normalize_video_metadata_field(
                "title", title, max_len=MAX_VIDEO_TITLE_LEN, allow_newlines=False, strict=True
            )
        if description is not _MISSING_SENTINEL:
            updates["description"] = normalize_video_metadata_field(
                "description", description, max_len=MAX_VIDEO_DESCRIPTION_LEN, allow_newlines=True, strict=True
            )
        if not updates:
            raise GCSStorageError(
                "MISSING_METADATA_FIELDS",
                "At least one of 'creator', 'title', or 'description' is required for set_metadata.",
                status_code=400,
            )

        now_iso = _utc_now_iso()

        def _mutate_existing_human_meta(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            if not isinstance(prev, dict):
                raise GCSStorageError(
                    "GCS_NOT_FOUND",
                    f"Video metadata '{meta_object_path}' does not exist.",
                    status_code=404,
                    details={"channel_id": cid, "video_id": vid, "video_kind": kind_norm},
                )
            updated = copy.deepcopy(prev)
            # Ensure canonical string fields & preserved verified attribution exist cleanly
            updated["creator"] = normalize_video_metadata_field(
                "creator", updated.get("creator"), max_len=MAX_VIDEO_CREATOR_LEN, strict=False
            )
            updated["creator_user_id"] = normalize_creator_user_id(updated.get("creator_user_id"))
            updated["creator_handle"] = normalize_creator_handle(updated.get("creator_handle"))
            updated["title"] = normalize_video_metadata_field(
                "title", updated.get("title"), max_len=MAX_VIDEO_TITLE_LEN, strict=False
            )
            updated["description"] = normalize_video_metadata_field(
                "description",
                updated.get("description"),
                max_len=MAX_VIDEO_DESCRIPTION_LEN,
                allow_newlines=True,
                strict=False,
            )
            for k, v in updates.items():
                updated[k] = v
            updated["updated_at"] = now_iso
            return updated

        # Roundtrip 1 (Authoritative CAS): video_meta.json
        winning_meta, _ = gcs.cas_update_json(meta_object_path, _mutate_existing_human_meta)

        manifest_object_path = f"{prefix}/swap_job.json" if kind_norm == "swap" else f"{prefix}/episode.json"

        def _sync_manifest_if_present() -> bool:
            def _mutate_manifest(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
                if not isinstance(prev, dict):
                    raise _SkipMissingManifest()
                m_updated = copy.deepcopy(prev)
                m_updated["creator"] = winning_meta["creator"]
                m_updated["creator_user_id"] = winning_meta.get("creator_user_id")
                m_updated["creator_handle"] = winning_meta.get("creator_handle", "")
                m_updated["title"] = winning_meta["title"]
                m_updated["description"] = winning_meta["description"]
                if kind_norm == "swap" or "updated_at" in m_updated:
                    m_updated["updated_at"] = now_iso
                return m_updated

            try:
                gcs.cas_update_json(manifest_object_path, _mutate_manifest)
                return True
            except _SkipMissingManifest:
                return False

        # Roundtrips 2 & 3 (Parallel Fan-Out): mandatory catalog projection + optional manifest sync
        # (+ metadata.json sync strictly for platodoomsocial/ clips, keeping <=3 writes for legacy channels/)
        is_social_prefix = prefix.startswith(f"{SOCIAL_NAMESPACE_PREFIX}/")

        def _sync_social_metadata_if_needed() -> bool:
            if not is_social_prefix:
                return False
            write_social_metadata_json(
                gcs,
                gcs_output_prefix=prefix,
                updates={
                    "episode_id": vid,
                    "channel_id": cid,
                    "video_kind": kind_norm,
                    "creator": winning_meta["creator"],
                    "creator_user_id": winning_meta.get("creator_user_id"),
                    "creator_handle": winning_meta.get("creator_handle", ""),
                    "title": winning_meta["title"],
                    "description": winning_meta["description"],
                    "updated_at": now_iso,
                },
            )
            return True

        with ThreadPoolExecutor(max_workers=3 if is_social_prefix else 2) as pool:
            cat_future = pool.submit(_project_meta_into_catalog, gcs, winning_meta, meta_path=meta_object_path)
            manifest_future = pool.submit(_sync_manifest_if_present)
            social_meta_future = pool.submit(_sync_social_metadata_if_needed) if is_social_prefix else None
            projected_entry, cat_gen = cat_future.result()
            manifest_synced = manifest_future.result()
            if social_meta_future is not None:
                social_meta_future.result()

        return {
            "ok": True,
            "action": "set_metadata",
            "channel_id": cid,
            "video_id": vid,
            "video_kind": kind_norm,
            "creator": winning_meta["creator"],
            "creator_user_id": winning_meta.get("creator_user_id"),
            "creator_handle": winning_meta.get("creator_handle", ""),
            "title": winning_meta["title"],
            "description": winning_meta["description"],
            "hidden": bool(winning_meta.get("hidden", False)),
            "tags": list(winning_meta.get("tags") or []),
            "manifest_synced": bool(manifest_synced),
            "video_meta": winning_meta,
            "catalog_entry": projected_entry,
            "catalog_generation": cat_gen,
            "deleted_objects": [],
        }

    if act in ("set_visibility", "set_tags"):
        if act == "set_visibility" and hidden is None:
            raise GCSStorageError("MISSING_HIDDEN_FLAG", "'hidden' boolean is required for set_visibility.", status_code=400)
        if act == "set_tags" and tags is None:
            raise GCSStorageError("MISSING_TAGS", "'tags' list is required for set_tags.", status_code=400)

        norm_tags = _normalize_tags(tags or [])

        def _mutate_existing_meta(prev: Optional[Dict[str, Any]]) -> Dict[str, Any]:
            if not isinstance(prev, dict):
                raise GCSStorageError(
                    "GCS_NOT_FOUND",
                    f"Video metadata '{meta_object_path}' does not exist.",
                    status_code=404,
                    details={"channel_id": cid, "video_id": vid, "video_kind": kind_norm},
                )
            updated = copy.deepcopy(prev)
            if act == "set_visibility":
                updated["hidden"] = bool(hidden)
            else:
                updated["custom_tags"] = norm_tags
                updated["tags"] = norm_tags
            updated["updated_at"] = _utc_now_iso()
            return updated

        winning_meta, _ = gcs.cas_update_json(meta_object_path, _mutate_existing_meta)
        projected_entry, cat_gen = _project_meta_into_catalog(gcs, winning_meta, meta_path=meta_object_path)
        return {
            "ok": True,
            "action": act,
            "channel_id": cid,
            "video_id": vid,
            "video_kind": kind_norm,
            "hidden": bool(winning_meta["hidden"]),
            "tags": list(winning_meta.get("tags") or []),
            "video_meta": winning_meta,
            "catalog_entry": projected_entry,
            "catalog_generation": cat_gen,
            "deleted_objects": [],
        }

    # Reverse-topological Delete:
    # Step 1: Remove from feeds/catalog.json FIRST so viewers never see a broken media link
    target_key = (cid, vid, kind_norm)

    def _remove_from_catalog(existing: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        base = existing if isinstance(existing, dict) else {}
        prev_entries = base.get("entries") if isinstance(base.get("entries"), list) else []
        kept = [
            dict(e)
            for e in prev_entries
            if isinstance(e, Mapping)
            and (
                str(e.get("channel_id") or ""),
                str(e.get("video_id") or ""),
                str(e.get("video_kind") or "scene"),
            )
            != target_key
        ]
        sorted_entries = _sort_catalog_entries(kept)
        channels_summary = _recompute_catalog_channels(
            sorted_entries,
            base.get("channels") if isinstance(base.get("channels"), Mapping) else None,
            preserve_empty_channels=True,
        )
        return {
            "schema_version": 1,
            "updated_at": _utc_now_iso(),
            "channels": channels_summary,
            "entries": sorted_entries,
        }

    _, cat_gen = gcs.cas_update_json(CATALOG_OBJECT_PATH, _remove_from_catalog)

    # Step 2: Delete video_meta.json
    deleted_objects: List[str] = []
    if gcs.delete_object(meta_object_path, ignore_missing=True):
        deleted_objects.append(meta_object_path)

    # Step 3: Delete all remaining episode/job artifacts under channels/<cid>/{episodes|jobs}/<vid>/
    listed = gcs.list_objects(f"{prefix}/", max_results=500)
    for item in listed.get("items") or []:
        obj_p = str(item.get("object_path") or "")
        if obj_p and obj_p != meta_object_path:
            if gcs.delete_object(obj_p, ignore_missing=True):
                deleted_objects.append(obj_p)

    return {
        "ok": True,
        "action": "delete",
        "channel_id": cid,
        "video_id": vid,
        "video_kind": kind_norm,
        "hidden": None,
        "tags": [],
        "video_meta": None,
        "catalog_entry": None,
        "catalog_generation": cat_gen,
        "deleted_objects": deleted_objects,
    }


def _is_safe_wipe_target(object_path: str) -> bool:
    """
    Strict path allowlist guard for `wipe_all_generated_videos()`.
    Permits ONLY objects strictly inside `channels/<channel_id>/episodes/...` or
    `channels/<channel_id>/jobs/...` and forbids all protected prefixes and channel assets.
    """
    p = str(object_path or "")
    if not p or "\x00" in p or "\\" in p or ".." in p.split("/"):
        return False
    protected_prefixes = ("refs/", "studio_assets/", "feeds/", "queue/", "submissions/", "image_studio/", "voice_studio/")
    if p.startswith(protected_prefixes):
        return False
    return bool(_WIPE_DELETABLE_PATH_RE.fullmatch(p))


def _audit_preserved_counts(gcs: FilmsGCSStore, channel_ids: Sequence[str]) -> Dict[str, int]:
    """Counts non-generated studio objects that MUST remain 100% untouched by video wipe."""
    counts: Dict[str, int] = {}
    counts["refs/"] = len((gcs.list_objects("refs/", max_results=100000).get("items") or []))
    counts["studio_assets/"] = len((gcs.list_objects("studio_assets/", max_results=100000).get("items") or []))
    counts["image_studio/"] = len((gcs.list_objects("image_studio/", max_results=100000).get("items") or []))
    counts["voice_studio/"] = len((gcs.list_objects("voice_studio/", max_results=100000).get("items") or []))
    for cid in sorted(set(str(c).strip() for c in channel_ids if str(c).strip())):
        ch_prefix = f"channels/{cid}/"
        direct = gcs.list_objects(ch_prefix, delimiter="/", max_results=1000)
        direct_items = direct.get("items") or []
        has_channel_json = 0
        root_ipynb_count = 0
        for item in direct_items:
            obj_p = str(item.get("object_path") or "")
            if obj_p == f"{ch_prefix}channel.json":
                has_channel_json = 1
            elif obj_p.startswith(ch_prefix) and "/" not in obj_p[len(ch_prefix) :] and obj_p.endswith(".ipynb"):
                root_ipynb_count += 1
        counts[f"channels/{cid}/channel.json"] = has_channel_json
        counts[f"channels/{cid}/sets/"] = len(
            (gcs.list_objects(f"{ch_prefix}sets/", max_results=100000).get("items") or [])
        )
        counts[f"channels/{cid}/music/"] = len(
            (gcs.list_objects(f"{ch_prefix}music/", max_results=100000).get("items") or [])
        )
        counts[f"channels/{cid}/*.ipynb"] = root_ipynb_count
    return counts


def wipe_all_generated_videos(
    gcs: FilmsGCSStore,
    *,
    confirm_wipe: bool = False,
    max_delete_workers: int = 8,
) -> Dict[str, Any]:
    """
    Operator-safe, idempotent, reverse-topological full generated video wipe across `{GCS Single Source of Truth}`.
    Defaults to dry-run (`confirm_wipe=False`, 0 GCS mutations).
    When `confirm_wipe=True`:
      1. Discovers active channels & audits preserved prefixes (`refs/`, `studio_assets/`, `channel.json`,
         `sets/`, `music/`, root `*.ipynb`).
      2. Enforces strict allowlist validation (`^channels/<cid>/(?:episodes|jobs)/.+$`) on every deletion target.
      3. Atomically resets `feeds/catalog.json` FIRST via CAS (`entries: []`, active channels at `video_count: 0`,
         zero stale poster refs) so public viewers never encounter dangling pointers.
      4. Deletes validated objects under `channels/*/episodes/` and `channels/*/jobs/` concurrently & idempotently.
      5. Re-audits preserved prefixes and confirms pre-wipe == post-wipe counts.
    """
    t0 = time.perf_counter()
    bucket = gcs.require_bucket()

    # Step 1: Discover active channels (merging channels/ prefixes and feeds/catalog.json)
    listed_channels = gcs.list_objects("channels/", delimiter="/", max_results=1000)
    discovered_ids: Set[str] = set()
    for raw_pfx in listed_channels.get("prefixes") or []:
        pfx_str = str(raw_pfx or "")
        if pfx_str.startswith("channels/"):
            rem = pfx_str[len("channels/") :].strip("/")
            if rem and "/" not in rem and _SAFE_CHANNEL_ID_RE.fullmatch(rem):
                discovered_ids.add(rem)
    # Also scan items in case a fake GCS store doesn't populate `prefixes` on delimiter="/"
    for item in listed_channels.get("items") or []:
        obj_p = str(item.get("object_path") or "")
        if obj_p.startswith("channels/"):
            parts = obj_p[len("channels/") :].split("/", 1)
            if parts and _SAFE_CHANNEL_ID_RE.fullmatch(parts[0]):
                discovered_ids.add(parts[0])

    current_catalog, current_cat_gen = gcs.get_json(CATALOG_OBJECT_PATH, default={})
    current_entries = (
        current_catalog.get("entries")
        if isinstance(current_catalog, Mapping) and isinstance(current_catalog.get("entries"), list)
        else []
    )
    existing_cat_channels = (
        current_catalog.get("channels")
        if isinstance(current_catalog, Mapping) and isinstance(current_catalog.get("channels"), Mapping)
        else {}
    )
    for raw_cid in existing_cat_channels.keys():
        clean_cid = str(raw_cid or "").strip().lower()
        if clean_cid and _SAFE_CHANNEL_ID_RE.fullmatch(clean_cid):
            discovered_ids.add(clean_cid)

    sorted_channel_ids = sorted(discovered_ids)
    reset_channels: Dict[str, Dict[str, Any]] = {}
    for cid in sorted_channel_ids:
        display_title = ""
        try:
            ch_doc, _ = gcs.get_json(f"channels/{cid}/channel.json", default=None)
            if isinstance(ch_doc, Mapping):
                display_title = str(ch_doc.get("display_title") or ch_doc.get("title") or "").strip()
        except GCSStorageError:
            display_title = ""
        if not display_title and isinstance(existing_cat_channels.get(cid), Mapping):
            display_title = str(existing_cat_channels[cid].get("display_title") or "").strip()
        reset_channels[cid] = {
            "channel_id": cid,
            "display_title": display_title or cid,
            "video_count": 0,
            "total_video_count": 0,
        }

    # Step 2: Enumerate candidate deletion targets and enforce strict safety allowlist BEFORE any mutation
    deletable_paths: List[str] = []
    seen_targets: Set[str] = set()
    counts_by_prefix: Dict[str, int] = {}

    for cid in sorted_channel_ids:
        for sub in ("episodes", "jobs"):
            target_pfx = f"channels/{cid}/{sub}/"
            listed = gcs.list_objects(target_pfx, max_results=100000)
            pfx_count = 0
            for item in listed.get("items") or []:
                obj_p = str(item.get("object_path") or "")
                if not obj_p:
                    continue
                if not _is_safe_wipe_target(obj_p):
                    raise GCSStorageError(
                        "WIPE_SAFETY_VIOLATION",
                        f"Refusing wipe: object path '{obj_p}' failed strict generated-video allowlist check.",
                        status_code=500,
                        details={"object_path": obj_p, "prefix": target_pfx},
                    )
                if obj_p not in seen_targets:
                    seen_targets.add(obj_p)
                    deletable_paths.append(obj_p)
                    pfx_count += 1
            if pfx_count > 0:
                counts_by_prefix[target_pfx] = pfx_count

    # Audit preserved non-generated objects BEFORE any mutation
    preserved_before = _audit_preserved_counts(gcs, sorted_channel_ids)

    if not confirm_wipe:
        return {
            "ok": True,
            "dry_run": True,
            "bucket": bucket,
            "channels_discovered": sorted_channel_ids,
            "catalog_reset": False,
            "catalog_generation": str(current_cat_gen),
            "catalog_entries_before": len(current_entries),
            "catalog_entries_after": len(current_entries),
            "would_delete_count": len(deletable_paths),
            "deleted_count": 0,
            "deleted_by_prefix": counts_by_prefix,
            "preserved_counts_before": preserved_before,
            "preserved_counts_after": copy.deepcopy(preserved_before),
            "preserved_intact": True,
            "elapsed_sec": round(time.perf_counter() - t0, 3),
        }

    # Step 3 (Reverse-Topological Phase A): Atomic CAS reset of feeds/catalog.json FIRST
    _, cat_gen = gcs.cas_update_json(
        CATALOG_OBJECT_PATH,
        lambda _prev: {
            "schema_version": 1,
            "updated_at": _utc_now_iso(),
            "channels": copy.deepcopy(reset_channels),
            "entries": [],
        },
    )

    # Step 4 (Reverse-Topological Phase B): Bounded concurrent idempotent deletion of validated objects
    deleted_count = 0
    deleted_by_prefix: Dict[str, int] = {}
    failed_deletes: List[Dict[str, str]] = []

    if deletable_paths:
        workers = min(max(1, int(max_delete_workers)), 16)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {
                pool.submit(gcs.delete_object, obj_p, ignore_missing=True): obj_p for obj_p in deletable_paths
            }
            for fut in as_completed(future_map):
                obj_p = future_map[fut]
                try:
                    did_delete = bool(fut.result())
                    if did_delete:
                        deleted_count += 1
                        parts = obj_p.split("/")
                        if len(parts) >= 3:
                            pfx_key = f"{parts[0]}/{parts[1]}/{parts[2]}/"
                            deleted_by_prefix[pfx_key] = deleted_by_prefix.get(pfx_key, 0) + 1
                except Exception as exc:
                    failed_deletes.append({"object_path": obj_p, "error": str(exc)})

    if failed_deletes:
        raise GCSStorageError(
            "WIPE_DELETE_FAILED",
            f"Wipe failed to delete {len(failed_deletes)} object(s); catalog was reset first so re-running wipe will finish safely.",
            status_code=502,
            details={
                "deleted_count": deleted_count,
                "failed_count": len(failed_deletes),
                "failed_objects": failed_deletes[:20],
            },
        )

    # Step 5: Post-wipe preservation verification
    preserved_after = _audit_preserved_counts(gcs, sorted_channel_ids)
    preserved_intact = preserved_before == preserved_after

    return {
        "ok": True,
        "dry_run": False,
        "bucket": bucket,
        "channels_discovered": sorted_channel_ids,
        "catalog_reset": True,
        "catalog_generation": str(cat_gen),
        "catalog_entries_before": len(current_entries),
        "catalog_entries_after": 0,
        "would_delete_count": len(deletable_paths),
        "deleted_count": deleted_count,
        "deleted_by_prefix": deleted_by_prefix,
        "preserved_counts_before": preserved_before,
        "preserved_counts_after": preserved_after,
        "preserved_intact": preserved_intact,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
