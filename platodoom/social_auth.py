"""
platodoom/social_auth.py — Private SQLite 3 WAL Account, Session, Quota, Google JWKS RS256,
Avatar Sanitization & Online Backup Store for PLATODOOM WORLD (FS-039 Part 2).

Hard Security & Architectural Invariants:
  - Strictly acyclic leaf module (zero imports from web_api, gcs_storage, batch_queue,
    gemini_compiler, or channels).
  - Storage Perimeter Isolation: refuses paths inside `web/` or public cloud-sync directories;
    enforces `0700` parent directories and `0600` files (`.db`, `-wal`, `-shm`, `.webp`, backups).
  - Concurrency Discipline: short-lived per-operation connections (`check_same_thread=True`,
    `isolation_level=None`, `timeout=5.0`) setting `PRAGMA busy_timeout=5000` FIRST, followed by
    `journal_mode=WAL`, `synchronous=NORMAL`, `foreign_keys=ON`, `temp_store=MEMORY`.
  - Zero network I/O or `scrypt` CPU work held inside any SQLite lock; atomic check-then-act
    operations execute inside `BEGIN IMMEDIATE` transactions (`<= 10 ms` hold time).
  - Fail-Fast Verification: Google RS256 ID tokens are cryptographically verified locally
    against cached Google JWKS (`PyJWT` + `cryptography`); startup fails fast if
    `PLATODOOM_GOOGLE_CLIENT_ID` is configured without RSA JWT verification dependencies.
"""

from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import tempfile
import threading
import time
from typing import Any, Callable, Dict, FrozenSet, Iterator, List, Mapping, Optional, Sequence, Tuple
import urllib.error
import urllib.request
import uuid

from platodoom.config import resolve_platodoom_home

SCHEMA_VERSION: int = 1

DEFAULT_SCRYPT_N: int = 32768
MIN_SCRYPT_N: int = 16384
MAX_SCRYPT_N: int = 262144
DEFAULT_SCRYPT_R: int = 8
DEFAULT_SCRYPT_P: int = 1
DEFAULT_SCRYPT_DKLEN: int = 32
SCRYPT_MAXMEM: int = 64 * 1024 * 1024  # 64 MiB (32 MiB needed for N=32768, r=8)

SESSION_TTL_SEC: int = 30 * 24 * 3600  # 2,592,000 s (30 days)
SESSION_LAST_SEEN_THROTTLE_SEC: int = 3600  # 1 hour
PENDING_GOOGLE_TTL_SEC: int = 600  # 10 minutes
PROVISIONAL_JOB_STALE_SEC: int = 120  # 2 minutes crash safety net

MAX_AVATAR_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MiB
AVATAR_MAX_DIMENSION: int = 256
AVATAR_ID_RE = re.compile(r"^av_[a-f0-9]{32}$")

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,24}$")
_ALNUM_RE = re.compile(r"[A-Za-z0-9]")
_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_BIO_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

RESERVED_USERNAMES: FrozenSet[str] = frozenset(
    {
        "anonymous",
        "admin",
        "administrator",
        "root",
        "system",
        "support",
        "help",
        "platodoom",
        "platodoomworld",
        "world",
        "social",
        "official",
        "staff",
        "mod",
        "moderator",
        "api",
        "auth",
        "login",
        "logout",
        "signup",
        "register",
        "profile",
        "settings",
        "channels",
        "feed",
        "create",
        "null",
        "undefined",
        "me",
        "guest",
    }
)

ACTIVE_JOB_STATUSES: Tuple[str, ...] = (
    "PENDING_COMPILE",
    "QUEUED",
    "CLAIMED",
    "RENDERING",
    "POST_PROCESSING",
)

GOOGLE_JWKS_URL: str = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_VALID_ISSUERS: Tuple[str, ...] = ("accounts.google.com", "https://accounts.google.com")
MIN_JWKS_TTL_SEC: int = 300
MAX_JWKS_TTL_SEC: int = 21600
DEFAULT_JWKS_TTL_SEC: int = 3600
DEFAULT_JWKS_REFRESH_COOLDOWN_SEC: float = 30.0
GOOGLE_CLOCK_SKEW_SEC: int = 60

FORBIDDEN_STORAGE_DIR_NAMES: FrozenSet[str] = frozenset(
    {
        "web",
        "public_html",
        "www",
        "gh-pages",
        "dropbox",
        "google drive",
        "onedrive",
        "mobile documents",
    }
)

_REPO_ROOT = Path(__file__).resolve().parent.parent
_UNSET = object()

# Static pre-formatted dummy salt/dk (zero import-time scrypt cost; prevents timing enumeration)
_DUMMY_SALT_B64 = base64.b64encode(b"platodoom_dummy_").decode("ascii")
_DUMMY_DK_B64 = base64.b64encode(b"\x00" * DEFAULT_SCRYPT_DKLEN).decode("ascii")

_MAX_AGE_RE = re.compile(r"(?:^|,|\s)max-age\s*=\s*(\d+)", re.IGNORECASE)
_SVG_OR_HTML_SNIFF_RE = re.compile(rb"^\s*(?:<\?xml\b|<!doctype\b|<svg\b|<html\b|<script\b|<head\b|<body\b)", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Exceptions & Data Structures
# ---------------------------------------------------------------------------
class SocialAuthError(RuntimeError):
    """Structured fail-fast error with HTTP status code and JSON wire payload."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(str(message or code))
        self.code: str = str(code or "SOCIAL_AUTH_ERROR")
        self.message: str = str(message or code)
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


class SocialAuthConfigError(SocialAuthError):
    """Fatal startup, storage perimeter, permission, or dependency misconfiguration."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(code, message, status_code=status_code, details=details)


@dataclass(frozen=True)
class AuthQuotaConfig:
    anon_render_limit: int = 1
    anon_render_window_sec: int = 86400  # 0 = lifetime cap
    anon_ortho_limit: int = 5
    anon_ortho_window_sec: int = 86400
    native_register_limit: int = 3
    native_register_window_sec: int = 86400
    login_fail_limit: int = 10
    login_fail_window_sec: int = 900
    google_auth_limit: int = 20
    google_auth_window_sec: int = 900
    user_render_limit: int = 10
    user_render_window_sec: int = 86400
    user_max_active_jobs: int = 2
    profile_update_limit: int = 10
    profile_update_window_sec: int = 900


@dataclass(frozen=True)
class QuotaReservation:
    scope: str  # "anonymous" | "user" | "anon_ortho"
    bucket_key: str
    window_start_epoch: int
    count: int
    limit: int
    remaining: int
    window_sec: int
    provisional_job_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Time, Perimeter & Permission Helpers
# ---------------------------------------------------------------------------
def _epoch_to_iso(ts: float) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso_to_epoch(iso_str: str) -> float:
    raw = str(iso_str or "").strip()
    if not raw:
        return 0.0
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        return datetime.fromisoformat(raw).timestamp()
    except ValueError:
        return 0.0


def validate_private_storage_path(path: Path | str, *, label: str = "storage") -> Path:
    """
    Resolves `path` and fails fast if it falls inside `<repo_root>/web` or any forbidden
    public/cloud-sync directory segment.
    """
    raw_path = Path(path).expanduser()
    resolved = raw_path.resolve()

    web_root = (_REPO_ROOT / "web").resolve()
    try:
        if resolved == web_root or resolved.is_relative_to(web_root):
            raise SocialAuthConfigError(
                "INSECURE_STORAGE_PATH",
                f"Private {label} path '{resolved}' MUST NOT reside inside the public web/ directory.",
            )
    except AttributeError:
        if str(resolved).startswith(str(web_root) + os.sep) or resolved == web_root:
            raise SocialAuthConfigError(
                "INSECURE_STORAGE_PATH",
                f"Private {label} path '{resolved}' MUST NOT reside inside the public web/ directory.",
            )

    for candidate in (raw_path, resolved):
        for seg in candidate.parts:
            seg_low = str(seg).strip().lower()
            if seg_low in FORBIDDEN_STORAGE_DIR_NAMES:
                raise SocialAuthConfigError(
                    "INSECURE_STORAGE_PATH",
                    f"Private {label} path '{resolved}' falls under forbidden public/sync directory '{seg}'.",
                )
    return resolved


def ensure_private_dir_and_file_perms(
    parent_dir: Path,
    file_paths: Sequence[Path] = (),
) -> None:
    """
    Creates `parent_dir`, applies `0o700`, verifies zero group/other bits; for every existing
    file in `file_paths`, applies `0o600` and verifies zero group/other bits.
    """
    try:
        parent_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(parent_dir), 0o700)
        dir_mode = stat.S_IMODE(parent_dir.stat().st_mode)
    except OSError as exc:
        raise SocialAuthConfigError(
            "INSECURE_FILE_PERMISSIONS",
            f"Unable to secure private directory '{parent_dir}' to 0700: {exc}",
        ) from exc

    if (dir_mode & 0o077) != 0:
        raise SocialAuthConfigError(
            "INSECURE_FILE_PERMISSIONS",
            f"Private directory '{parent_dir}' has unsafe permissions {oct(dir_mode)}; expected 0700.",
        )

    for fp in file_paths:
        if not fp.exists():
            continue
        try:
            os.chmod(str(fp), 0o600)
            f_mode = stat.S_IMODE(fp.stat().st_mode)
        except OSError as exc:
            raise SocialAuthConfigError(
                "INSECURE_FILE_PERMISSIONS",
                f"Unable to secure private file '{fp}' to 0600: {exc}",
            ) from exc
        if (f_mode & 0o077) != 0:
            raise SocialAuthConfigError(
                "INSECURE_FILE_PERMISSIONS",
                f"Private file '{fp}' has unsafe permissions {oct(f_mode)}; expected 0600.",
            )


# ---------------------------------------------------------------------------
# Input Validation & Cryptography Helpers
# ---------------------------------------------------------------------------
def validate_username(raw: Any) -> Tuple[str, str]:
    """
    Validates `@username` per FS-039 §4.1:
      - string, no leading/trailing whitespace
      - `^[A-Za-z0-9_]{3,24}$` with at least one alphanumeric char
      - not in `RESERVED_USERNAMES` (case-insensitive)
    Returns `(username, username_lower)`.
    """
    if not isinstance(raw, str):
        raise SocialAuthError(
            "INVALID_USERNAME",
            "Username must be 3-24 characters using letters, numbers, or underscores.",
            status_code=400,
        )
    if raw != raw.strip() or not raw:
        raise SocialAuthError(
            "INVALID_USERNAME",
            "Username must not have leading or trailing whitespace.",
            status_code=400,
        )
    lowered = raw.lower()
    if lowered in RESERVED_USERNAMES:
        raise SocialAuthError(
            "RESERVED_USERNAME",
            f"Username '@{lowered}' is reserved and cannot be registered.",
            status_code=400,
        )
    if not USERNAME_RE.fullmatch(raw) or not _ALNUM_RE.search(raw):
        raise SocialAuthError(
            "INVALID_USERNAME",
            "Username must be 3-24 characters (letters, numbers, underscore) with at least one letter or number.",
            status_code=400,
        )
    return raw, lowered


def validate_password(raw: Any) -> str:
    """Enforces 8..128 character password length strictly BEFORE any scrypt hashing."""
    if not isinstance(raw, str):
        raise SocialAuthError(
            "WEAK_PASSWORD",
            "Password must be between 8 and 128 characters.",
            status_code=400,
        )
    if len(raw) < 8 or len(raw) > 128:
        raise SocialAuthError(
            "WEAK_PASSWORD",
            "Password must be between 8 and 128 characters.",
            status_code=400,
        )
    return raw


def validate_display_name(
    raw: Any,
    *,
    fallback: Optional[str] = None,
    required: bool = False,
) -> str:
    if raw is None:
        cleaned = ""
    elif isinstance(raw, str):
        cleaned = _CTRL_CHARS_RE.sub("", raw).strip()
    else:
        raise SocialAuthError("VALIDATION_ERROR", "display_name must be a string.", status_code=400)
    if not cleaned:
        if required:
            raise SocialAuthError("VALIDATION_ERROR", "display_name cannot be empty.", status_code=400)
        return str(fallback or "").strip()[:60]
    if len(cleaned) > 60:
        raise SocialAuthError("VALIDATION_ERROR", "display_name must be 60 characters or fewer.", status_code=400)
    return cleaned


def validate_bio(raw: Any) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise SocialAuthError("VALIDATION_ERROR", "bio must be a string.", status_code=400)
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _BIO_CTRL_CHARS_RE.sub("", normalized).strip()
    if len(cleaned) > 280:
        raise SocialAuthError("VALIDATION_ERROR", "bio must be 280 characters or fewer.", status_code=400)
    return cleaned


def _validate_scrypt_n(n: int) -> int:
    n_int = int(n)
    if n_int < MIN_SCRYPT_N or n_int > MAX_SCRYPT_N or (n_int & (n_int - 1)) != 0:
        raise SocialAuthConfigError(
            "INVALID_SCRYPT_PARAMS",
            f"scrypt work factor n={n!r} must be a power of 2 in [{MIN_SCRYPT_N}, {MAX_SCRYPT_N}].",
        )
    return n_int


def hash_password(
    password: str,
    *,
    n: int = DEFAULT_SCRYPT_N,
    r: int = DEFAULT_SCRYPT_R,
    p: int = DEFAULT_SCRYPT_P,
    dklen: int = DEFAULT_SCRYPT_DKLEN,
) -> str:
    """Hashes `password` via stdlib `hashlib.scrypt` with a 16-byte CSPRNG salt."""
    if not hasattr(hashlib, "scrypt"):
        raise SocialAuthConfigError(
            "SCRYPT_UNAVAILABLE",
            "Python hashlib.scrypt is unavailable in this runtime.",
        )
    n_val = _validate_scrypt_n(n)
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n_val,
        r=int(r),
        p=int(p),
        maxmem=max(SCRYPT_MAXMEM, 256 * n_val * int(r)),
        dklen=int(dklen),
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    dk_b64 = base64.b64encode(dk).decode("ascii")
    return f"scrypt${n_val}${int(r)}${int(p)}${salt_b64}${dk_b64}"


def verify_password(password: str, encoded_hash: str) -> bool:
    """Constant-time verification of a versioned `scrypt$n$r$p$<b64salt>$<b64dk>` password hash."""
    if not isinstance(password, str) or not isinstance(encoded_hash, str):
        return False
    if len(password) > 128 or not encoded_hash:
        return False
    parts = encoded_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        n_val = int(parts[1])
        r_val = int(parts[2])
        p_val = int(parts[3])
        if n_val < MIN_SCRYPT_N or n_val > MAX_SCRYPT_N or (n_val & (n_val - 1)) != 0:
            return False
        if not (1 <= r_val <= 16) or not (1 <= p_val <= 4):
            return False
        salt = base64.b64decode(parts[4].encode("ascii"), validate=True)
        expected_dk = base64.b64decode(parts[5].encode("ascii"), validate=True)
        if len(salt) < 8 or len(expected_dk) < 16:
            return False
        computed = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n_val,
            r=r_val,
            p=p_val,
            maxmem=max(SCRYPT_MAXMEM, 256 * n_val * r_val),
            dklen=len(expected_dk),
        )
    except Exception:
        return False
    return hmac.compare_digest(computed, expected_dk)


def run_dummy_password_verify(password: str, *, n: int = DEFAULT_SCRYPT_N) -> None:
    """Runs an equal-cost scrypt verification to prevent login username enumeration via timing (E7)."""
    n_val = _validate_scrypt_n(n)
    safe_pw = password[:128] if isinstance(password, str) else "dummy"
    dummy_encoded = f"scrypt${n_val}${DEFAULT_SCRYPT_R}${DEFAULT_SCRYPT_P}${_DUMMY_SALT_B64}${_DUMMY_DK_B64}"
    verify_password(safe_pw, dummy_encoded)


def generate_opaque_token() -> Tuple[str, str]:
    """Generates a 256-bit CSPRNG base64url token and its lowercase hex SHA-256 digest."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_opaque_token(raw)


def hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(str(raw_token).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Cryptographic RS256 Google ID Token & JWKS Verifier
# ---------------------------------------------------------------------------
def ensure_rs256_jwt_backend_available() -> Tuple[Any, Any]:
    """
    Fail-fast check that PyJWT + cryptography RSA backend are installed and functional.
    Raises `SocialAuthConfigError("GOOGLE_JWT_DEPENDENCY_MISSING")` if absent.
    """
    try:
        import jwt  # type: ignore[import-not-found]
        from jwt.algorithms import RSAAlgorithm  # type: ignore[import-not-found]
        import cryptography  # type: ignore[import-not-found]  # noqa: F401
    except Exception as exc:
        raise SocialAuthConfigError(
            "GOOGLE_JWT_DEPENDENCY_MISSING",
            "PyJWT and cryptography are required when PLATODOOM_GOOGLE_CLIENT_ID is configured.",
        ) from exc

    if not callable(getattr(RSAAlgorithm, "from_jwk", None)):
        raise SocialAuthConfigError(
            "GOOGLE_JWT_DEPENDENCY_MISSING",
            "Installed PyJWT build does not expose RSAAlgorithm.from_jwk (install PyJWT[crypto]).",
        )
    return jwt, RSAAlgorithm


def _parse_jwks_cache_ttl(headers: Mapping[str, Any]) -> int:
    cc = ""
    for k, v in (headers or {}).items():
        if str(k).strip().lower() == "cache-control":
            cc = str(v or "")
            break
    m = _MAX_AGE_RE.search(cc)
    if not m:
        return DEFAULT_JWKS_TTL_SEC
    try:
        val = int(m.group(1))
    except ValueError:
        return DEFAULT_JWKS_TTL_SEC
    return max(MIN_JWKS_TTL_SEC, min(MAX_JWKS_TTL_SEC, val))


def _default_jwks_fetcher(url: str) -> Tuple[Dict[str, Any], Dict[str, str]]:
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "platodoom-world-auth/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        raw = resp.read(256 * 1024)
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("JWKS response was not a JSON object")
    return parsed, hdrs


class GoogleIdTokenVerifier:
    """
    Local cryptographic RS256 Google ID Token verifier using cached Google JWKS.
    Never decodes unverified payloads and never falls back to skipping signature checks.
    """

    def __init__(
        self,
        client_id: str,
        *,
        jwks_url: str = GOOGLE_JWKS_URL,
        jwks_fetcher_fn: Optional[Callable[[str], Tuple[Dict[str, Any], Mapping[str, Any]]]] = None,
        clock_fn: Callable[[], float] = time.time,
        mono_fn: Callable[[], float] = time.monotonic,
        refresh_cooldown_sec: float = DEFAULT_JWKS_REFRESH_COOLDOWN_SEC,
    ) -> None:
        self.client_id: str = str(client_id or "").strip()
        self.jwks_url: str = str(jwks_url or GOOGLE_JWKS_URL).strip()
        self._fetcher = jwks_fetcher_fn or _default_jwks_fetcher
        self._clock_fn = clock_fn
        self._mono_fn = mono_fn
        self._refresh_cooldown_sec: float = max(0.0, float(refresh_cooldown_sec))

        self._lock = threading.Lock()
        self._keys_by_kid: Dict[str, Any] = {}
        self._cache_expires_mono: float = 0.0
        self._last_forced_refresh_mono: float = -1e9
        self._jwt_mod: Any = None
        self._rsa_alg: Any = None

        if self.client_id:
            self._jwt_mod, self._rsa_alg = ensure_rs256_jwt_backend_available()

    @property
    def configured(self) -> bool:
        return bool(self.client_id)

    def _refresh_jwks_locked(self, *, now_mono: float, forced: bool) -> None:
        try:
            jwks_doc, resp_headers = self._fetcher(self.jwks_url)
        except Exception as exc:
            raise SocialAuthError(
                "INVALID_GOOGLE_TOKEN",
                f"Failed to fetch Google JWKS signing keys: {exc}",
                status_code=401,
            ) from exc

        raw_keys = jwks_doc.get("keys") if isinstance(jwks_doc, Mapping) else None
        if not isinstance(raw_keys, list) or not raw_keys:
            raise SocialAuthError(
                "INVALID_GOOGLE_TOKEN",
                "Google JWKS document contained no signing keys.",
                status_code=401,
            )

        parsed_keys: Dict[str, Any] = {}
        for item in raw_keys:
            if not isinstance(item, Mapping):
                continue
            kid = str(item.get("kid") or "").strip()
            kty = str(item.get("kty") or "").strip().upper()
            if not kid or kty != "RSA":
                continue
            try:
                parsed_keys[kid] = self._rsa_alg.from_jwk(json.dumps(dict(item)))
            except Exception:
                continue

        if not parsed_keys:
            raise SocialAuthError(
                "INVALID_GOOGLE_TOKEN",
                "Google JWKS document contained no usable RSA keys.",
                status_code=401,
            )

        ttl_sec = _parse_jwks_cache_ttl(resp_headers or {})
        self._keys_by_kid = parsed_keys
        self._cache_expires_mono = now_mono + float(ttl_sec)
        if forced:
            self._last_forced_refresh_mono = now_mono

    def _get_signing_key(self, kid: str) -> Any:
        with self._lock:
            now_mono = float(self._mono_fn())
            if not self._keys_by_kid or now_mono >= self._cache_expires_mono:
                self._refresh_jwks_locked(now_mono=now_mono, forced=False)
            key = self._keys_by_kid.get(kid)
            if key is not None:
                return key

            # Bounded single forced refresh on unseen `kid` (handles Google key rotation without amplification)
            if (now_mono - self._last_forced_refresh_mono) >= self._refresh_cooldown_sec:
                self._refresh_jwks_locked(now_mono=now_mono, forced=True)
                key = self._keys_by_kid.get(kid)
                if key is not None:
                    return key

        raise SocialAuthError(
            "INVALID_GOOGLE_TOKEN",
            "Google ID token signing key could not be verified.",
            status_code=401,
        )

    def verify_id_token(self, id_token: str) -> Dict[str, Any]:
        if not self.client_id:
            raise SocialAuthError(
                "GOOGLE_AUTH_UNCONFIGURED",
                "Sign in with Google is not configured on this server.",
                status_code=400,
            )
        if self._jwt_mod is None or self._rsa_alg is None:
            self._jwt_mod, self._rsa_alg = ensure_rs256_jwt_backend_available()

        if not isinstance(id_token, str):
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Invalid Google ID token.", status_code=401)
        token = id_token.strip()
        if not token or token.count(".") != 2 or len(token) > 16384:
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Malformed Google ID token.", status_code=401)

        try:
            header = self._jwt_mod.get_unverified_header(token)
        except Exception as exc:
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Invalid Google ID token header.", status_code=401) from exc

        alg = str(header.get("alg") or "").strip()
        kid = str(header.get("kid") or "").strip()
        if alg != "RS256" or not kid:
            raise SocialAuthError(
                "INVALID_GOOGLE_TOKEN",
                "Google ID token must use RS256 with a valid key ID.",
                status_code=401,
            )

        public_key = self._get_signing_key(kid)

        try:
            claims = self._jwt_mod.decode(
                token,
                key=public_key,
                algorithms=["RS256"],
                audience=self.client_id,
                options={
                    "verify_signature": True,
                    "verify_aud": True,
                    "verify_iss": False,
                    "verify_exp": False,
                    "verify_iat": False,
                    "verify_nbf": False,
                    "require": ["sub", "aud", "iss", "exp", "iat"],
                },
            )
        except Exception as exc:
            raise SocialAuthError(
                "INVALID_GOOGLE_TOKEN",
                "Google ID token cryptographic verification failed.",
                status_code=401,
            ) from exc

        if not isinstance(claims, Mapping):
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Invalid Google ID token claims.", status_code=401)

        iss = str(claims.get("iss") or "").strip()
        if iss not in GOOGLE_VALID_ISSUERS:
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token issuer is invalid.", status_code=401)

        now = float(self._clock_fn())
        try:
            exp = float(claims["exp"])
            iat = float(claims["iat"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token timestamps are invalid.", status_code=401) from exc

        if exp <= (now - GOOGLE_CLOCK_SKEW_SEC):
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token has expired.", status_code=401)
        if iat > (now + GOOGLE_CLOCK_SKEW_SEC):
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token issued-at time is in the future.", status_code=401)
        if "nbf" in claims and claims["nbf"] is not None:
            try:
                if float(claims["nbf"]) > (now + GOOGLE_CLOCK_SKEW_SEC):
                    raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token is not yet valid.", status_code=401)
            except (TypeError, ValueError) as exc:
                raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Invalid Google ID token nbf claim.", status_code=401) from exc

        sub = str(claims.get("sub") or "").strip()
        if not sub or len(sub) > 255:
            raise SocialAuthError("INVALID_GOOGLE_TOKEN", "Google ID token missing subject identifier.", status_code=401)

        email_raw = claims.get("email")
        email = str(email_raw).strip() if isinstance(email_raw, str) and email_raw.strip() else None
        return {
            "sub": sub,
            "email": email,
            "email_verified": bool(claims.get("email_verified", False)),
            "name": str(claims.get("name") or "").strip(),
            "picture": str(claims.get("picture") or "").strip(),
        }


# ---------------------------------------------------------------------------
# Pillow Avatar Sanitization & Private Storage
# ---------------------------------------------------------------------------
def sanitize_and_store_avatar(
    raw_bytes: bytes,
    *,
    avatars_dir: Path,
    max_bytes: int = MAX_AVATAR_UPLOAD_BYTES,
    max_dim: int = AVATAR_MAX_DIMENSION,
) -> Tuple[str, Path]:
    """
    Validates & sanitizes an avatar upload:
      - Rejects empty (`400 INVALID_IMAGE`), oversized (`413 PAYLOAD_TOO_LARGE`), SVG/HTML/XML (`400 INVALID_IMAGE`).
      - Accepts strictly Pillow-verified JPEG, PNG, or WEBP rasters.
      - Applies EXIF orientation, reconstructs fresh RGB/RGBA pixel buffer (0 EXIF/GPS/XMP/ICC),
        center-square crops & resizes to `<= max_dim x max_dim`, re-encodes as WebP (`quality=85`),
        and writes atomically with `0o600` permissions to `avatars_dir / f"{avatar_id}.webp"`.
    """
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise SocialAuthError("INVALID_IMAGE", "Uploaded avatar must be binary image data.", status_code=400)
    data = bytes(raw_bytes)
    if len(data) == 0:
        raise SocialAuthError("INVALID_IMAGE", "Uploaded avatar file is empty.", status_code=400)
    if len(data) > int(max_bytes):
        raise SocialAuthError(
            "PAYLOAD_TOO_LARGE",
            f"Avatar upload ({len(data):,} bytes) exceeds the {int(max_bytes) // (1024 * 1024)} MiB limit.",
            status_code=413,
        )
    if _SVG_OR_HTML_SNIFF_RE.search(data[:512]):
        raise SocialAuthError(
            "INVALID_IMAGE",
            "SVG and HTML files are not permitted; upload a JPEG, PNG, or WebP image.",
            status_code=400,
        )

    try:
        from PIL import Image, ImageOps  # type: ignore[import-not-found]
    except Exception as exc:
        raise SocialAuthConfigError(
            "PILLOW_UNAVAILABLE",
            f"Pillow is required for avatar sanitization: {exc}",
        ) from exc

    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = str(getattr(img, "format", "") or "").upper()
            if fmt not in ("JPEG", "PNG", "WEBP"):
                raise SocialAuthError(
                    "INVALID_IMAGE",
                    "Only JPEG, PNG, and WebP images are supported for avatars.",
                    status_code=400,
                )
            img.load()
            transposed = ImageOps.exif_transpose(img)
            has_alpha = transposed.mode in ("RGBA", "LA") or (
                transposed.mode == "P" and "transparency" in transposed.info
            )
            target_mode = "RGBA" if has_alpha else "RGB"
            converted = transposed.convert(target_mode)
            w, h = converted.size
            if w <= 0 or h <= 0:
                raise SocialAuthError("INVALID_IMAGE", "Invalid image dimensions.", status_code=400)

            # Rebuild clean pixel buffer so ZERO EXIF / GPS / XMP / ICC / comment chunks survive
            clean_img = Image.frombytes(target_mode, (w, h), converted.tobytes())
    except SocialAuthError:
        raise
    except Exception as exc:
        raise SocialAuthError(
            "INVALID_IMAGE",
            f"Uploaded file is not a valid JPEG, PNG, or WebP image: {exc}",
            status_code=400,
        ) from exc

    # Center-square crop
    w, h = clean_img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    cropped = clean_img.crop((left, top, left + side, top + side))

    if side > int(max_dim):
        resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", getattr(Image, "ANTIALIAS", 1))
        cropped = cropped.resize((int(max_dim), int(max_dim)), resample=resampling)

    out_buf = io.BytesIO()
    try:
        cropped.save(out_buf, format="WEBP", quality=85, method=4)
    except Exception as exc:
        raise SocialAuthError("INVALID_IMAGE", f"Failed to encode sanitized WebP avatar: {exc}", status_code=400) from exc
    webp_bytes = out_buf.getvalue()

    resolved_dir = validate_private_storage_path(avatars_dir, label="avatars")
    ensure_private_dir_and_file_perms(resolved_dir)

    avatar_id = f"av_{secrets.token_hex(16)}"
    final_path = resolved_dir / f"{avatar_id}.webp"

    fd, tmp_name = tempfile.mkstemp(prefix=".av_tmp_", suffix=".webp", dir=str(resolved_dir))
    tmp_path = Path(tmp_name)
    try:
        os.chmod(str(tmp_path), 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(webp_bytes)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(str(tmp_path), 0o600)
        os.replace(str(tmp_path), str(final_path))
        ensure_private_dir_and_file_perms(resolved_dir, (final_path,))
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return avatar_id, final_path


def read_stored_avatar(avatar_id_or_filename: str, *, avatars_dir: Path) -> Tuple[bytes, str]:
    """Safely serves a stored avatar strictly matching `^av_[a-f0-9]{32}$` (zero path traversal)."""
    raw = str(avatar_id_or_filename or "").strip()
    if raw.endswith(".webp"):
        raw = raw[:-5]
    if not AVATAR_ID_RE.fullmatch(raw):
        raise SocialAuthError("AVATAR_NOT_FOUND", "Avatar not found.", status_code=404)
    target = (Path(avatars_dir).resolve() / f"{raw}.webp").resolve()
    base = Path(avatars_dir).resolve()
    if target.parent != base or not target.is_file():
        raise SocialAuthError("AVATAR_NOT_FOUND", "Avatar not found.", status_code=404)
    return target.read_bytes(), "image/webp"


# ---------------------------------------------------------------------------
# Suggested Username Derivation Helper
# ---------------------------------------------------------------------------
def _derive_base_username(name: str, email: Optional[str]) -> str:
    candidates: List[str] = []
    if name:
        candidates.append(name)
    if email and "@" in email:
        candidates.append(email.split("@", 1)[0])
    for cand in candidates:
        cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", cand.strip().lower())
        cleaned = re.sub(r"_+", "_", cleaned).strip("_")
        if len(cleaned) > 18:
            cleaned = cleaned[:18].rstrip("_")
        if len(cleaned) >= 3 and _ALNUM_RE.search(cleaned) and cleaned not in RESERVED_USERNAMES:
            return cleaned
    return "creator"


# ---------------------------------------------------------------------------
# SocialAuthStore — Thread-Safe SQLite 3 WAL Persistence Engine
# ---------------------------------------------------------------------------
_DDL_STATEMENTS: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS schema_meta (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        schema_version INTEGER NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        username TEXT NOT NULL,
        username_lower TEXT NOT NULL UNIQUE,
        display_name TEXT NOT NULL,
        bio TEXT NOT NULL DEFAULT '',
        avatar_url TEXT NOT NULL DEFAULT '',
        is_disabled INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_identities (
        identity_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        provider TEXT NOT NULL CHECK (provider IN ('password', 'google')),
        provider_subject TEXT NOT NULL,
        password_hash TEXT NULL,
        email_private TEXT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(provider, provider_subject)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_auth_identities_user_id ON auth_identities(user_id)",
    """
    CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        revoked_at TEXT NULL,
        user_agent TEXT NOT NULL DEFAULT '',
        ip_key TEXT NOT NULL DEFAULT ''
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at)",
    """
    CREATE TABLE IF NOT EXISTS pending_google_signups (
        pending_token_hash TEXT PRIMARY KEY,
        google_sub TEXT NOT NULL,
        email_private TEXT NULL,
        suggested_display_name TEXT NOT NULL DEFAULT '',
        suggested_username TEXT NOT NULL DEFAULT '',
        picture_url TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        consumed_at TEXT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_pending_google_signups_expires_at ON pending_google_signups(expires_at)",
    """
    CREATE TABLE IF NOT EXISTS rate_limits (
        bucket_key TEXT PRIMARY KEY,
        count INTEGER NOT NULL,
        window_start_epoch INTEGER NOT NULL,
        window_sec INTEGER NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_rate_limits_updated_at ON rate_limits(updated_at)",
    """
    CREATE TABLE IF NOT EXISTS user_jobs (
        batch_job_id TEXT PRIMARY KEY,
        episode_id TEXT NOT NULL DEFAULT '',
        user_id TEXT NULL REFERENCES users(user_id) ON DELETE SET NULL,
        creator_handle TEXT NOT NULL DEFAULT '',
        ip_key TEXT NOT NULL DEFAULT '',
        job_kind TEXT NOT NULL CHECK (job_kind IN ('episodes', 'swap')),
        channel_id TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL,
        gcs_output_prefix TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_user_jobs_user_created ON user_jobs(user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_user_jobs_ip_created ON user_jobs(ip_key, created_at DESC)",
)


class SocialAuthStore:
    """
    Thread-safe private SQLite 3 WAL account, session, quota, avatar & backup store.
    Opens short-lived per-operation connections (`check_same_thread=True`, `isolation_level=None`)
    so `ThreadingHTTPServer` threads never share a SQLite connection or leak file descriptors.
    """

    def __init__(
        self,
        *,
        db_path: Optional[Path | str] = None,
        avatars_dir: Optional[Path | str] = None,
        google_client_id: str = "",
        quota_config: Optional[AuthQuotaConfig] = None,
        scrypt_n: int = DEFAULT_SCRYPT_N,
        jwks_url: str = GOOGLE_JWKS_URL,
        jwks_fetcher_fn: Optional[Callable[[str], Tuple[Dict[str, Any], Mapping[str, Any]]]] = None,
        clock_fn: Callable[[], float] = time.time,
        mono_fn: Callable[[], float] = time.monotonic,
        env: Optional[Mapping[str, str]] = None,
    ) -> None:
        raw_db = Path(db_path) if db_path is not None else (resolve_platodoom_home(env) / "social_auth.db")
        self.db_path: Path = validate_private_storage_path(raw_db, label="auth database")

        raw_avatars = Path(avatars_dir) if avatars_dir is not None else (self.db_path.parent / "avatars")
        self.avatars_dir: Path = validate_private_storage_path(raw_avatars, label="avatars")

        self.scrypt_n: int = _validate_scrypt_n(scrypt_n)
        self.quota_config: AuthQuotaConfig = quota_config or AuthQuotaConfig()
        self._clock_fn: Callable[[], float] = clock_fn
        self._mono_fn: Callable[[], float] = mono_fn
        self.google_client_id: str = str(google_client_id or "").strip()

        # Fail fast at startup if PLATODOOM_GOOGLE_CLIENT_ID is set without PyJWT + cryptography
        self.google_verifier = GoogleIdTokenVerifier(
            self.google_client_id,
            jwks_url=jwks_url,
            jwks_fetcher_fn=jwks_fetcher_fn,
            clock_fn=clock_fn,
            mono_fn=mono_fn,
        )

        # Secure private directories and pre-create 0600 DB file before SQLite opens it
        ensure_private_dir_and_file_perms(self.db_path.parent)
        ensure_private_dir_and_file_perms(self.avatars_dir)
        if not self.db_path.exists():
            fd = os.open(str(self.db_path), os.O_CREAT | os.O_RDWR, 0o600)
            os.close(fd)
        self._enforce_db_file_perms()

        self._init_schema()
        self._enforce_db_file_perms()

    @property
    def google_auth_enabled(self) -> bool:
        return self.google_verifier.configured

    def close(self) -> None:
        """Idempotent shutdown hook (short-lived per-op connections hold no persistent FDs)."""
        return None

    def _db_companion_paths(self) -> Tuple[Path, Path, Path]:
        return (
            self.db_path,
            Path(f"{self.db_path}-wal"),
            Path(f"{self.db_path}-shm"),
        )

    def _enforce_db_file_perms(self) -> None:
        ensure_private_dir_and_file_perms(self.db_path.parent, self._db_companion_paths())

    def _open_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=5.0,
            isolation_level=None,
            check_same_thread=True,
        )
        conn.row_factory = sqlite3.Row
        # CRITICAL ORDER: set busy_timeout FIRST so concurrent WAL setups never fail immediately
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA temp_store = MEMORY")
        return conn

    @contextmanager
    def _read_conn(self) -> Iterator[sqlite3.Connection]:
        conn = self._open_conn()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _write_tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._open_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            if conn.in_transaction:
                conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        now_iso = _epoch_to_iso(self._clock_fn())
        with self._write_tx() as conn:
            for stmt in _DDL_STATEMENTS:
                conn.execute(stmt)
            row = conn.execute("SELECT schema_version FROM schema_meta WHERE id = 1").fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO schema_meta (id, schema_version, updated_at) VALUES (1, ?, ?)",
                    (SCHEMA_VERSION, now_iso),
                )
            else:
                ver = int(row["schema_version"])
                if ver > SCHEMA_VERSION:
                    raise SocialAuthConfigError(
                        "UNSUPPORTED_AUTH_DB_SCHEMA",
                        f"Database schema_version={ver} is newer than supported version {SCHEMA_VERSION}.",
                    )

    # -----------------------------------------------------------------------
    # Internal DTO & Rate-Limit Primitives (Called Inside Open Connection)
    # -----------------------------------------------------------------------
    @staticmethod
    def _fetch_providers(conn: sqlite3.Connection, user_id: str) -> List[str]:
        rows = conn.execute(
            "SELECT provider FROM auth_identities WHERE user_id = ? ORDER BY created_at ASC, provider ASC",
            (user_id,),
        ).fetchall()
        out: List[str] = []
        for r in rows:
            p = str(r["provider"])
            if p not in out:
                out.append(p)
        return out

    def _build_private_user(self, conn: sqlite3.Connection, user_row: sqlite3.Row) -> Dict[str, Any]:
        uid = str(user_row["user_id"])
        return {
            "user_id": uid,
            "username": str(user_row["username"]),
            "username_lower": str(user_row["username_lower"]),
            "display_name": str(user_row["display_name"]),
            "bio": str(user_row["bio"]),
            "avatar_url": str(user_row["avatar_url"]),
            "providers": self._fetch_providers(conn, uid),
            "created_at": str(user_row["created_at"]),
        }

    @staticmethod
    def _build_public_user(user_row: sqlite3.Row) -> Dict[str, Any]:
        # Strict 7-key PublicUser DTO: ZERO private fields (no providers, email, hash, sub, ip_key, is_disabled)
        return {
            "user_id": str(user_row["user_id"]),
            "username": str(user_row["username"]),
            "username_lower": str(user_row["username_lower"]),
            "display_name": str(user_row["display_name"]),
            "bio": str(user_row["bio"]),
            "avatar_url": str(user_row["avatar_url"]),
            "created_at": str(user_row["created_at"]),
        }

    @staticmethod
    def _build_user_job_summary(row: sqlite3.Row) -> Dict[str, Any]:
        # Strictly omits ip_key
        return {
            "batch_job_id": str(row["batch_job_id"]),
            "episode_id": str(row["episode_id"]),
            "job_kind": str(row["job_kind"]),
            "channel_id": str(row["channel_id"]),
            "title": str(row["title"]),
            "status": str(row["status"]),
            "creator_handle": str(row["creator_handle"]),
            "gcs_output_prefix": str(row["gcs_output_prefix"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }

    def _create_session_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        user_id: str,
        ip_key: str,
        user_agent: str,
        now_ts: float,
    ) -> str:
        raw_token, token_hash = generate_opaque_token()
        now_iso = _epoch_to_iso(now_ts)
        exp_iso = _epoch_to_iso(now_ts + SESSION_TTL_SEC)
        ua_clean = _CTRL_CHARS_RE.sub("", str(user_agent or "")).strip()[:256]
        conn.execute(
            """
            INSERT INTO sessions (
                token_hash, user_id, created_at, last_seen_at, expires_at, revoked_at, user_agent, ip_key
            ) VALUES (?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (token_hash, user_id, now_iso, now_iso, exp_iso, ua_clean, str(ip_key or "")[:64]),
        )
        # Opportunistic bounded pruning of expired sessions
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso,))
        return raw_token

    @staticmethod
    def _read_rate_limit_state(
        conn: sqlite3.Connection,
        *,
        bucket_key: str,
        window_sec: int,
        now_epoch: int,
    ) -> Tuple[int, int, int]:
        """Returns `(effective_count, effective_window_start, retry_after_sec_if_blocked)`."""
        row = conn.execute(
            "SELECT count, window_start_epoch, window_sec FROM rate_limits WHERE bucket_key = ?",
            (bucket_key,),
        ).fetchone()
        if row is None:
            return 0, now_epoch, 0
        stored_count = max(0, int(row["count"]))
        stored_start = int(row["window_start_epoch"])
        if window_sec > 0 and (now_epoch - stored_start) >= window_sec:
            return 0, now_epoch, 0
        retry_after = max(1, (stored_start + window_sec) - now_epoch) if window_sec > 0 else 0
        return stored_count, stored_start, retry_after

    def _check_and_increment_limit_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        scope: str,
        bucket_key: str,
        limit: int,
        window_sec: int,
        now_epoch: int,
        now_iso: str,
        error_code: str,
        error_message: str,
    ) -> QuotaReservation:
        eff_count, eff_start, retry_after = self._read_rate_limit_state(
            conn,
            bucket_key=bucket_key,
            window_sec=window_sec,
            now_epoch=now_epoch,
        )
        if eff_count >= int(limit):
            raise SocialAuthError(
                error_code,
                error_message,
                status_code=429,
                details={
                    "scope": scope,
                    "limit": int(limit),
                    "count": eff_count,
                    "window_sec": int(window_sec),
                    "retry_after_sec": int(retry_after),
                },
            )
        new_count = eff_count + 1
        conn.execute(
            """
            INSERT INTO rate_limits (bucket_key, count, window_start_epoch, window_sec, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(bucket_key) DO UPDATE SET
                count = excluded.count,
                window_start_epoch = excluded.window_start_epoch,
                window_sec = excluded.window_sec,
                updated_at = excluded.updated_at
            """,
            (bucket_key, new_count, eff_start, int(window_sec), now_iso),
        )
        return QuotaReservation(
            scope=scope,
            bucket_key=bucket_key,
            window_start_epoch=eff_start,
            count=new_count,
            limit=int(limit),
            remaining=max(0, int(limit) - new_count),
            window_sec=int(window_sec),
        )

    def _increment_counter_unbounded_in_tx(
        self,
        conn: sqlite3.Connection,
        *,
        bucket_key: str,
        window_sec: int,
        now_epoch: int,
        now_iso: str,
    ) -> int:
        eff_count, eff_start, _ = self._read_rate_limit_state(
            conn,
            bucket_key=bucket_key,
            window_sec=window_sec,
            now_epoch=now_epoch,
        )
        new_count = eff_count + 1
        conn.execute(
            """
            INSERT INTO rate_limits (bucket_key, count, window_start_epoch, window_sec, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(bucket_key) DO UPDATE SET
                count = excluded.count,
                window_start_epoch = excluded.window_start_epoch,
                window_sec = excluded.window_sec,
                updated_at = excluded.updated_at
            """,
            (bucket_key, new_count, eff_start, int(window_sec), now_iso),
        )
        return new_count

    def _count_active_jobs(self, conn: sqlite3.Connection, user_id: str, now_ts: float) -> int:
        stale_cutoff_iso = _epoch_to_iso(now_ts - PROVISIONAL_JOB_STALE_SEC)
        placeholders = ",".join("?" for _ in ACTIVE_JOB_STATUSES)
        row = conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM user_jobs
            WHERE user_id = ?
              AND status IN ({placeholders})
              AND NOT (batch_job_id LIKE 'res_%' AND created_at < ?)
            """,
            (user_id, *ACTIVE_JOB_STATUSES, stale_cutoff_iso),
        ).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def _prune_stale_provisional_jobs_in_tx(self, conn: sqlite3.Connection, now_ts: float) -> None:
        stale_cutoff_iso = _epoch_to_iso(now_ts - PROVISIONAL_JOB_STALE_SEC)
        conn.execute(
            "DELETE FROM user_jobs WHERE batch_job_id LIKE 'res_%' AND created_at < ?",
            (stale_cutoff_iso,),
        )

    # -----------------------------------------------------------------------
    # Native Registration & Login
    # -----------------------------------------------------------------------
    def register_native(
        self,
        *,
        username: str,
        password: str,
        display_name: Optional[str] = None,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        clean_user, username_lower = validate_username(username)
        clean_pw = validate_password(password)
        clean_display = validate_display_name(display_name, fallback=clean_user, required=False)

        cfg = self.quota_config
        reg_bucket = f"native_register:{ip_key}"
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)

        # Read-only fast pre-check before spending scrypt CPU
        with self._read_conn() as conn:
            eff_count, _, retry_after = self._read_rate_limit_state(
                conn,
                bucket_key=reg_bucket,
                window_sec=cfg.native_register_window_sec,
                now_epoch=now_epoch,
            )
            if eff_count >= cfg.native_register_limit:
                raise SocialAuthError(
                    "REGISTRATION_RATE_LIMITED",
                    "Too many account registrations from this network. Please try again later.",
                    status_code=429,
                    details={
                        "limit": cfg.native_register_limit,
                        "window_sec": cfg.native_register_window_sec,
                        "retry_after_sec": retry_after,
                    },
                )

        # Execute scrypt strictly OUTSIDE any SQLite transaction
        pw_hash = hash_password(clean_pw, n=self.scrypt_n)

        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        user_id = str(uuid.uuid4())
        identity_id = str(uuid.uuid4())

        with self._write_tx() as conn:
            self._check_and_increment_limit_in_tx(
                conn,
                scope="native_register",
                bucket_key=reg_bucket,
                limit=cfg.native_register_limit,
                window_sec=cfg.native_register_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="REGISTRATION_RATE_LIMITED",
                error_message="Too many account registrations from this network. Please try again later.",
            )
            try:
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, username, username_lower, display_name, bio, avatar_url,
                        is_disabled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, '', '', 0, ?, ?)
                    """,
                    (user_id, clean_user, username_lower, clean_display, now_iso, now_iso),
                )
            except sqlite3.IntegrityError as exc:
                raise SocialAuthError(
                    "USERNAME_TAKEN",
                    f"Username '@{username_lower}' is already taken.",
                    status_code=409,
                ) from exc

            conn.execute(
                """
                INSERT INTO auth_identities (
                    identity_id, user_id, provider, provider_subject, password_hash,
                    email_private, created_at, updated_at
                ) VALUES (?, ?, 'password', ?, ?, NULL, ?, ?)
                """,
                (identity_id, user_id, username_lower, pw_hash, now_iso, now_iso),
            )
            raw_token = self._create_session_in_tx(
                conn,
                user_id=user_id,
                ip_key=ip_key,
                user_agent=user_agent,
                now_ts=now_ts,
            )
            user_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            assert user_row is not None
            private_user = self._build_private_user(conn, user_row)

        return raw_token, private_user

    def login_native(
        self,
        *,
        username: str,
        password: str,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        raw_user = str(username or "").strip() if isinstance(username, str) else ""
        raw_pw = password if isinstance(password, str) else ""
        username_lower = raw_user.lower()

        cfg = self.quota_config
        ip_bucket = f"login_fail_ip:{ip_key}"
        user_bucket = f"login_fail_user:{username_lower or '_'}"

        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)

        # Read-only throttle pre-check + lookup (zero locks during scrypt)
        with self._read_conn() as conn:
            ip_cnt, _, ip_retry = self._read_rate_limit_state(
                conn, bucket_key=ip_bucket, window_sec=cfg.login_fail_window_sec, now_epoch=now_epoch
            )
            u_cnt, _, u_retry = self._read_rate_limit_state(
                conn, bucket_key=user_bucket, window_sec=cfg.login_fail_window_sec, now_epoch=now_epoch
            )
            if ip_cnt >= cfg.login_fail_limit or u_cnt >= cfg.login_fail_limit:
                retry_after = max(ip_retry if ip_cnt >= cfg.login_fail_limit else 0, u_retry if u_cnt >= cfg.login_fail_limit else 0)
                raise SocialAuthError(
                    "LOGIN_RATE_LIMITED",
                    "Too many failed login attempts. Please wait before trying again.",
                    status_code=429,
                    details={
                        "limit": cfg.login_fail_limit,
                        "window_sec": cfg.login_fail_window_sec,
                        "retry_after_sec": max(1, retry_after),
                    },
                )

            row = conn.execute(
                """
                SELECT u.*, ai.password_hash
                FROM users u
                LEFT JOIN auth_identities ai
                    ON ai.user_id = u.user_id AND ai.provider = 'password'
                WHERE u.username_lower = ?
                """,
                (username_lower,),
            ).fetchone()

        # Constant-work scrypt verification strictly OUTSIDE SQLite lock (closes E7 timing side-channel)
        pw_valid = False
        if row is not None and row["password_hash"] and 1 <= len(raw_pw) <= 128:
            pw_valid = verify_password(raw_pw, str(row["password_hash"]))
        else:
            run_dummy_password_verify(raw_pw or "dummy_password", n=self.scrypt_n)

        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)

        if not pw_valid or row is None:
            with self._write_tx() as conn:
                self._increment_counter_unbounded_in_tx(
                    conn,
                    bucket_key=ip_bucket,
                    window_sec=cfg.login_fail_window_sec,
                    now_epoch=now_epoch,
                    now_iso=now_iso,
                )
                self._increment_counter_unbounded_in_tx(
                    conn,
                    bucket_key=user_bucket,
                    window_sec=cfg.login_fail_window_sec,
                    now_epoch=now_epoch,
                    now_iso=now_iso,
                )
            raise SocialAuthError(
                "INVALID_CREDENTIALS",
                "Invalid username or password.",
                status_code=401,
            )

        if int(row["is_disabled"]) != 0:
            raise SocialAuthError(
                "ACCOUNT_DISABLED",
                "This account has been disabled.",
                status_code=403,
            )

        uid = str(row["user_id"])
        with self._write_tx() as conn:
            # Re-verify user state atomically when issuing session
            fresh_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
            if fresh_row is None or int(fresh_row["is_disabled"]) != 0:
                raise SocialAuthError("ACCOUNT_DISABLED", "This account has been disabled.", status_code=403)
            raw_token = self._create_session_in_tx(
                conn,
                user_id=uid,
                ip_key=ip_key,
                user_agent=user_agent,
                now_ts=now_ts,
            )
            private_user = self._build_private_user(conn, fresh_row)

        return raw_token, private_user

    # -----------------------------------------------------------------------
    # Google ID Token Authentication & Account Linking
    # -----------------------------------------------------------------------
    def authenticate_google(
        self,
        *,
        id_token: str,
        ip_key: str,
        user_agent: str = "",
    ) -> Dict[str, Any]:
        if not self.google_verifier.configured:
            raise SocialAuthError(
                "GOOGLE_AUTH_UNCONFIGURED",
                "Sign in with Google is not configured on this server.",
                status_code=400,
            )

        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        g_bucket = f"google_auth:{ip_key}"

        with self._write_tx() as conn:
            self._check_and_increment_limit_in_tx(
                conn,
                scope="google_auth",
                bucket_key=g_bucket,
                limit=cfg.google_auth_limit,
                window_sec=cfg.google_auth_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="RATE_LIMITED",
                error_message="Too many Google authentication attempts. Please try again later.",
            )

        # Cryptographic RS256 + JWKS verification strictly OUTSIDE any SQLite lock
        claims = self.google_verifier.verify_id_token(id_token)
        google_sub = claims["sub"]

        now_ts = float(self._clock_fn())
        now_iso = _epoch_to_iso(now_ts)

        with self._write_tx() as conn:
            conn.execute("DELETE FROM pending_google_signups WHERE expires_at <= ?", (now_iso,))
            existing = conn.execute(
                """
                SELECT u.*
                FROM auth_identities ai
                JOIN users u ON u.user_id = ai.user_id
                WHERE ai.provider = 'google' AND ai.provider_subject = ?
                """,
                (google_sub,),
            ).fetchone()

            if existing is not None:
                if int(existing["is_disabled"]) != 0:
                    raise SocialAuthError("ACCOUNT_DISABLED", "This account has been disabled.", status_code=403)
                # Refresh private email silently if Google reports one, still keyed strictly by `sub`
                if claims.get("email"):
                    conn.execute(
                        "UPDATE auth_identities SET email_private = ?, updated_at = ? WHERE provider = 'google' AND provider_subject = ?",
                        (claims["email"], now_iso, google_sub),
                    )
                raw_token = self._create_session_in_tx(
                    conn,
                    user_id=str(existing["user_id"]),
                    ip_key=ip_key,
                    user_agent=user_agent,
                    now_ts=now_ts,
                )
                return {
                    "status": "authenticated",
                    "raw_token": raw_token,
                    "user": self._build_private_user(conn, existing),
                }

            # First-time Google `sub`: generate collision-free suggested @username + 10-min pending token
            base_u = _derive_base_username(claims.get("name") or "", claims.get("email"))
            suggested = base_u
            if (
                suggested in RESERVED_USERNAMES
                or conn.execute("SELECT 1 FROM users WHERE username_lower = ?", (suggested,)).fetchone() is not None
            ):
                found = False
                for idx in range(1, 50):
                    cand = f"{base_u[:20]}_{idx}"
                    if (
                        cand not in RESERVED_USERNAMES
                        and conn.execute("SELECT 1 FROM users WHERE username_lower = ?", (cand,)).fetchone() is None
                    ):
                        suggested = cand
                        found = True
                        break
                if not found:
                    suggested = f"{base_u[:17]}_{secrets.token_hex(3)}"

            suggested_display = validate_display_name(claims.get("name"), fallback=suggested, required=False)
            raw_pending, pending_hash = generate_opaque_token()
            exp_iso = _epoch_to_iso(now_ts + PENDING_GOOGLE_TTL_SEC)

            conn.execute(
                """
                INSERT INTO pending_google_signups (
                    pending_token_hash, google_sub, email_private, suggested_display_name,
                    suggested_username, picture_url, created_at, expires_at, consumed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (
                    pending_hash,
                    google_sub,
                    claims.get("email"),
                    suggested_display,
                    suggested,
                    str(claims.get("picture") or "")[:512],
                    now_iso,
                    exp_iso,
                ),
            )

        return {
            "status": "needs_username",
            "pending_token": raw_pending,
            "suggested_username": suggested,
            "suggested_display_name": suggested_display,
        }

    def complete_google_signup(
        self,
        *,
        pending_token: str,
        username: str,
        display_name: Optional[str] = None,
        ip_key: str,
        user_agent: str = "",
    ) -> Tuple[str, Dict[str, Any]]:
        if not isinstance(pending_token, str) or not pending_token.strip():
            raise SocialAuthError(
                "PENDING_TOKEN_INVALID_OR_EXPIRED",
                "Google sign-up token is missing, invalid, or expired.",
                status_code=401,
            )

        clean_user, username_lower = validate_username(username)
        explicit_display = (
            validate_display_name(display_name, fallback=clean_user, required=False)
            if display_name is not None and str(display_name).strip() != ""
            else None
        )

        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        pending_hash = hash_opaque_token(pending_token.strip())
        g_bucket = f"google_auth:{ip_key}"

        with self._write_tx() as conn:
            self._check_and_increment_limit_in_tx(
                conn,
                scope="google_auth",
                bucket_key=g_bucket,
                limit=cfg.google_auth_limit,
                window_sec=cfg.google_auth_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="RATE_LIMITED",
                error_message="Too many Google authentication attempts. Please try again later.",
            )

            p_row = conn.execute(
                "SELECT * FROM pending_google_signups WHERE pending_token_hash = ?",
                (pending_hash,),
            ).fetchone()
            if (
                p_row is None
                or p_row["consumed_at"] is not None
                or _iso_to_epoch(str(p_row["expires_at"])) <= now_ts
            ):
                raise SocialAuthError(
                    "PENDING_TOKEN_INVALID_OR_EXPIRED",
                    "Google sign-up session expired or was already used. Please sign in with Google again.",
                    status_code=401,
                )

            google_sub = str(p_row["google_sub"])
            if (
                conn.execute(
                    "SELECT 1 FROM auth_identities WHERE provider = 'google' AND provider_subject = ?",
                    (google_sub,),
                ).fetchone()
                is not None
            ):
                raise SocialAuthError(
                    "IDENTITY_ALREADY_LINKED",
                    "This Google account is already registered.",
                    status_code=409,
                )

            # Check username collision WITHOUT consuming pending token so user can retry another handle
            if conn.execute("SELECT 1 FROM users WHERE username_lower = ?", (username_lower,)).fetchone() is not None:
                raise SocialAuthError(
                    "USERNAME_TAKEN",
                    f"Username '@{username_lower}' is already taken.",
                    status_code=409,
                )

            final_display = explicit_display or str(p_row["suggested_display_name"] or "").strip() or clean_user
            final_display = validate_display_name(final_display, fallback=clean_user, required=False)

            user_id = str(uuid.uuid4())
            identity_id = str(uuid.uuid4())
            try:
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, username, username_lower, display_name, bio, avatar_url,
                        is_disabled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, '', '', 0, ?, ?)
                    """,
                    (user_id, clean_user, username_lower, final_display, now_iso, now_iso),
                )
            except sqlite3.IntegrityError as exc:
                raise SocialAuthError(
                    "USERNAME_TAKEN",
                    f"Username '@{username_lower}' is already taken.",
                    status_code=409,
                ) from exc

            conn.execute(
                """
                INSERT INTO auth_identities (
                    identity_id, user_id, provider, provider_subject, password_hash,
                    email_private, created_at, updated_at
                ) VALUES (?, ?, 'google', ?, NULL, ?, ?, ?)
                """,
                (identity_id, user_id, google_sub, p_row["email_private"], now_iso, now_iso),
            )
            conn.execute(
                "UPDATE pending_google_signups SET consumed_at = ? WHERE pending_token_hash = ?",
                (now_iso, pending_hash),
            )
            raw_token = self._create_session_in_tx(
                conn,
                user_id=user_id,
                ip_key=ip_key,
                user_agent=user_agent,
                now_ts=now_ts,
            )
            user_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            assert user_row is not None
            private_user = self._build_private_user(conn, user_row)

        return raw_token, private_user

    def link_google_identity(
        self,
        *,
        user_id: str,
        id_token: str,
        ip_key: str,
    ) -> List[str]:
        if not self.google_verifier.configured:
            raise SocialAuthError(
                "GOOGLE_AUTH_UNCONFIGURED",
                "Sign in with Google is not configured on this server.",
                status_code=400,
            )

        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        with self._write_tx() as conn:
            self._check_and_increment_limit_in_tx(
                conn,
                scope="google_auth",
                bucket_key=f"google_auth:{ip_key}",
                limit=cfg.google_auth_limit,
                window_sec=cfg.google_auth_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="RATE_LIMITED",
                error_message="Too many Google authentication attempts. Please try again later.",
            )

        # Verify RS256 token strictly OUTSIDE SQLite lock
        claims = self.google_verifier.verify_id_token(id_token)
        google_sub = claims["sub"]
        now_iso = _epoch_to_iso(self._clock_fn())

        with self._write_tx() as conn:
            if (
                conn.execute(
                    "SELECT 1 FROM auth_identities WHERE user_id = ? AND provider = 'google'",
                    (user_id,),
                ).fetchone()
                is not None
            ):
                raise SocialAuthError(
                    "IDENTITY_ALREADY_LINKED",
                    "A Google account is already linked to this profile.",
                    status_code=409,
                )
            existing_sub = conn.execute(
                "SELECT user_id FROM auth_identities WHERE provider = 'google' AND provider_subject = ?",
                (google_sub,),
            ).fetchone()
            if existing_sub is not None:
                raise SocialAuthError(
                    "IDENTITY_ALREADY_LINKED",
                    "This Google account is already linked to another user.",
                    status_code=409,
                )

            conn.execute(
                """
                INSERT INTO auth_identities (
                    identity_id, user_id, provider, provider_subject, password_hash,
                    email_private, created_at, updated_at
                ) VALUES (?, ?, 'google', ?, NULL, ?, ?, ?)
                """,
                (str(uuid.uuid4()), user_id, google_sub, claims.get("email"), now_iso, now_iso),
            )
            return self._fetch_providers(conn, user_id)

    def link_password_identity(
        self,
        *,
        user_id: str,
        password: str,
    ) -> List[str]:
        clean_pw = validate_password(password)
        # Hash strictly OUTSIDE SQLite lock
        pw_hash = hash_password(clean_pw, n=self.scrypt_n)
        now_iso = _epoch_to_iso(self._clock_fn())

        with self._write_tx() as conn:
            user_row = conn.execute("SELECT username_lower FROM users WHERE user_id = ?", (user_id,)).fetchone()
            if user_row is None:
                raise SocialAuthError("USER_NOT_FOUND", "User account not found.", status_code=404)
            if (
                conn.execute(
                    "SELECT 1 FROM auth_identities WHERE user_id = ? AND provider = 'password'",
                    (user_id,),
                ).fetchone()
                is not None
            ):
                raise SocialAuthError(
                    "PASSWORD_ALREADY_SET",
                    "Password login is already configured for this account.",
                    status_code=409,
                )
            conn.execute(
                """
                INSERT INTO auth_identities (
                    identity_id, user_id, provider, provider_subject, password_hash,
                    email_private, created_at, updated_at
                ) VALUES (?, ?, 'password', ?, ?, NULL, ?, ?)
                """,
                (str(uuid.uuid4()), user_id, str(user_row["username_lower"]), pw_hash, now_iso, now_iso),
            )
            return self._fetch_providers(conn, user_id)

    # -----------------------------------------------------------------------
    # Session Resolution & Revocation
    # -----------------------------------------------------------------------
    def get_session_user(self, raw_token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not isinstance(raw_token, str) or not raw_token.strip():
            return None
        token_hash = hash_opaque_token(raw_token.strip())
        now_ts = float(self._clock_fn())
        now_iso = _epoch_to_iso(now_ts)

        needs_touch = False
        with self._read_conn() as conn:
            row = conn.execute(
                """
                SELECT s.token_hash, s.last_seen_at, s.expires_at, s.revoked_at,
                       u.user_id, u.username, u.username_lower, u.display_name,
                       u.bio, u.avatar_url, u.is_disabled, u.created_at
                FROM sessions s
                JOIN users u ON u.user_id = s.user_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            if row["revoked_at"] is not None:
                return None
            if _iso_to_epoch(str(row["expires_at"])) <= now_ts:
                return None
            if int(row["is_disabled"]) != 0:
                return None

            last_seen_ts = _iso_to_epoch(str(row["last_seen_at"]))
            if (now_ts - last_seen_ts) > SESSION_LAST_SEEN_THROTTLE_SEC:
                needs_touch = True
            private_user = self._build_private_user(conn, row)

        if needs_touch:
            try:
                with self._write_tx() as conn:
                    conn.execute(
                        "UPDATE sessions SET last_seen_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                        (now_iso, token_hash),
                    )
            except sqlite3.Error:
                pass

        return private_user

    def logout_session(self, raw_token: Optional[str]) -> bool:
        if not isinstance(raw_token, str) or not raw_token.strip():
            return False
        token_hash = hash_opaque_token(raw_token.strip())
        now_iso = _epoch_to_iso(self._clock_fn())
        with self._write_tx() as conn:
            cur = conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                (now_iso, token_hash),
            )
            return int(cur.rowcount or 0) > 0

    def logout_all_sessions(self, user_id: str) -> int:
        now_iso = _epoch_to_iso(self._clock_fn())
        with self._write_tx() as conn:
            cur = conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (now_iso, user_id),
            )
            return int(cur.rowcount or 0)

    # -----------------------------------------------------------------------
    # Profile Editing, Avatar Upload & Public Profile Read
    # -----------------------------------------------------------------------
    def update_profile(
        self,
        *,
        user_id: str,
        display_name: Any = _UNSET,
        bio: Any = _UNSET,
    ) -> Dict[str, Any]:
        if display_name is _UNSET and bio is _UNSET:
            raise SocialAuthError(
                "VALIDATION_ERROR",
                "At least one of 'display_name' or 'bio' must be provided.",
                status_code=400,
            )

        clean_display: Optional[str] = None
        clean_bio: Optional[str] = None
        if display_name is not _UNSET:
            clean_display = validate_display_name(display_name, required=True)
        if bio is not _UNSET:
            clean_bio = validate_bio(bio)

        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)

        with self._write_tx() as conn:
            self._check_and_increment_limit_in_tx(
                conn,
                scope="profile_update",
                bucket_key=f"profile_update:{user_id}",
                limit=cfg.profile_update_limit,
                window_sec=cfg.profile_update_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="RATE_LIMITED",
                error_message="Too many profile updates. Please wait a few minutes.",
            )
            row = conn.execute("SELECT * FROM users WHERE user_id = ? AND is_disabled = 0", (user_id,)).fetchone()
            if row is None:
                raise SocialAuthError("USER_NOT_FOUND", "User account not found.", status_code=404)

            next_display = clean_display if clean_display is not None else str(row["display_name"])
            next_bio = clean_bio if clean_bio is not None else str(row["bio"])
            conn.execute(
                "UPDATE users SET display_name = ?, bio = ?, updated_at = ? WHERE user_id = ?",
                (next_display, next_bio, now_iso, user_id),
            )
            updated = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            assert updated is not None
            return self._build_private_user(conn, updated)

    def update_avatar(
        self,
        *,
        user_id: str,
        raw_image_bytes: bytes,
    ) -> Dict[str, Any]:
        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        p_bucket = f"profile_update:{user_id}"

        # Read-only rate-limit check BEFORE image decode
        with self._read_conn() as conn:
            cnt, _, retry_after = self._read_rate_limit_state(
                conn, bucket_key=p_bucket, window_sec=cfg.profile_update_window_sec, now_epoch=now_epoch
            )
            if cnt >= cfg.profile_update_limit:
                raise SocialAuthError(
                    "RATE_LIMITED",
                    "Too many profile updates. Please wait a few minutes.",
                    status_code=429,
                    details={
                        "limit": cfg.profile_update_limit,
                        "window_sec": cfg.profile_update_window_sec,
                        "retry_after_sec": retry_after,
                    },
                )

        # Pillow decode, EXIF-strip, crop, resize, WebP re-encode strictly OUTSIDE SQLite lock
        avatar_id, new_avatar_path = sanitize_and_store_avatar(
            raw_image_bytes,
            avatars_dir=self.avatars_dir,
            max_bytes=MAX_AVATAR_UPLOAD_BYTES,
            max_dim=AVATAR_MAX_DIMENSION,
        )
        new_avatar_url = f"/api/web/avatars/{avatar_id}.webp"

        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        old_avatar_url = ""

        try:
            with self._write_tx() as conn:
                self._check_and_increment_limit_in_tx(
                    conn,
                    scope="profile_update",
                    bucket_key=p_bucket,
                    limit=cfg.profile_update_limit,
                    window_sec=cfg.profile_update_window_sec,
                    now_epoch=now_epoch,
                    now_iso=now_iso,
                    error_code="RATE_LIMITED",
                    error_message="Too many profile updates. Please wait a few minutes.",
                )
                row = conn.execute("SELECT avatar_url FROM users WHERE user_id = ? AND is_disabled = 0", (user_id,)).fetchone()
                if row is None:
                    raise SocialAuthError("USER_NOT_FOUND", "User account not found.", status_code=404)
                old_avatar_url = str(row["avatar_url"] or "")
                conn.execute(
                    "UPDATE users SET avatar_url = ?, updated_at = ? WHERE user_id = ?",
                    (new_avatar_url, now_iso, user_id),
                )
                updated = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
                assert updated is not None
                private_user = self._build_private_user(conn, updated)
        except BaseException:
            try:
                new_avatar_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

        # Best-effort cleanup of replaced local avatar file
        if old_avatar_url.startswith("/api/web/avatars/"):
            old_name = old_avatar_url[len("/api/web/avatars/") :]
            old_stem = old_name[:-5] if old_name.endswith(".webp") else old_name
            if old_stem != avatar_id and AVATAR_ID_RE.fullmatch(old_stem):
                try:
                    (self.avatars_dir / f"{old_stem}.webp").unlink(missing_ok=True)
                except OSError:
                    pass

        return {"avatar_url": new_avatar_url, "user": private_user}

    def get_avatar_bytes(self, avatar_id_or_filename: str) -> Tuple[bytes, str]:
        return read_stored_avatar(avatar_id_or_filename, avatars_dir=self.avatars_dir)

    def get_public_user(self, handle: str) -> Dict[str, Any]:
        cleaned = str(handle or "").strip().lstrip("@").lower()
        if not cleaned or not USERNAME_RE.fullmatch(cleaned):
            raise SocialAuthError("USER_NOT_FOUND", f"Creator '@{cleaned}' not found.", status_code=404)
        with self._read_conn() as conn:
            row = conn.execute(
                """
                SELECT user_id, username, username_lower, display_name, bio, avatar_url, created_at
                FROM users
                WHERE username_lower = ? AND is_disabled = 0
                """,
                (cleaned,),
            ).fetchone()
            if row is None:
                raise SocialAuthError("USER_NOT_FOUND", f"Creator '@{cleaned}' not found.", status_code=404)
            return self._build_public_user(row)

    # -----------------------------------------------------------------------
    # Quotas, Atomic Reservation/Rollback & User Jobs Index
    # -----------------------------------------------------------------------
    def get_quota_summary(self, *, user_id: Optional[str], ip_key: str) -> Dict[str, Any]:
        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)

        with self._read_conn() as conn:
            if user_id:
                cnt, _, _ = self._read_rate_limit_state(
                    conn,
                    bucket_key=f"user_render:{user_id}",
                    window_sec=cfg.user_render_window_sec,
                    now_epoch=now_epoch,
                )
                active_jobs = self._count_active_jobs(conn, user_id, now_ts)
                return {
                    "scope": "user",
                    "remaining": max(0, cfg.user_render_limit - cnt),
                    "limit": cfg.user_render_limit,
                    "window_sec": cfg.user_render_window_sec,
                    "active_jobs": active_jobs,
                    "max_active_jobs": cfg.user_max_active_jobs,
                }

            cnt, _, _ = self._read_rate_limit_state(
                conn,
                bucket_key=f"anon_render:{ip_key}",
                window_sec=cfg.anon_render_window_sec,
                now_epoch=now_epoch,
            )
            return {
                "scope": "anonymous",
                "remaining": max(0, cfg.anon_render_limit - cnt),
                "limit": cfg.anon_render_limit,
                "window_sec": cfg.anon_render_window_sec,
                "active_jobs": 0,
                "max_active_jobs": cfg.anon_render_limit,
            }

    def reserve_render_quota(
        self,
        *,
        user_id: Optional[str],
        ip_key: str,
        job_kind: str,
        channel_id: str,
        title: str,
        creator_handle: str,
    ) -> QuotaReservation:
        cfg = self.quota_config
        qkind = "swap" if str(job_kind).strip().lower() == "swap" else "episodes"
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        provisional_id = f"res_{secrets.token_hex(12)}"

        with self._write_tx() as conn:
            self._prune_stale_provisional_jobs_in_tx(conn, now_ts)

            if user_id:
                active_cnt = self._count_active_jobs(conn, user_id, now_ts)
                if active_cnt >= cfg.user_max_active_jobs:
                    raise SocialAuthError(
                        "USER_ACTIVE_JOB_LIMIT",
                        f"You already have {active_cnt} active render jobs (maximum {cfg.user_max_active_jobs} at once). Wait for one to finish before submitting another.",
                        status_code=429,
                        details={
                            "scope": "user",
                            "active_jobs": active_cnt,
                            "max_active_jobs": cfg.user_max_active_jobs,
                            "retry_after_sec": 30,
                        },
                    )
                res = self._check_and_increment_limit_in_tx(
                    conn,
                    scope="user",
                    bucket_key=f"user_render:{user_id}",
                    limit=cfg.user_render_limit,
                    window_sec=cfg.user_render_window_sec,
                    now_epoch=now_epoch,
                    now_iso=now_iso,
                    error_code="USER_QUOTA_EXCEEDED",
                    error_message=f"Daily render limit reached ({cfg.user_render_limit} renders per 24h). Please try again later.",
                )
            else:
                res = self._check_and_increment_limit_in_tx(
                    conn,
                    scope="anonymous",
                    bucket_key=f"anon_render:{ip_key}",
                    limit=cfg.anon_render_limit,
                    window_sec=cfg.anon_render_window_sec,
                    now_epoch=now_epoch,
                    now_iso=now_iso,
                    error_code="ANONYMOUS_QUOTA_EXCEEDED",
                    error_message="Guest render limit reached. Sign up or continue with Google for @handle credit and higher limits.",
                )

            conn.execute(
                """
                INSERT INTO user_jobs (
                    batch_job_id, episode_id, user_id, creator_handle, ip_key,
                    job_kind, channel_id, title, status, gcs_output_prefix, created_at, updated_at
                ) VALUES (?, '', ?, ?, ?, ?, ?, ?, 'PENDING_COMPILE', '', ?, ?)
                """,
                (
                    provisional_id,
                    user_id,
                    str(creator_handle or ""),
                    str(ip_key or ""),
                    qkind,
                    str(channel_id or "").strip().lower(),
                    str(title or "")[:140],
                    now_iso,
                    now_iso,
                ),
            )

        return QuotaReservation(
            scope=res.scope,
            bucket_key=res.bucket_key,
            window_start_epoch=res.window_start_epoch,
            count=res.count,
            limit=res.limit,
            remaining=res.remaining,
            window_sec=res.window_sec,
            provisional_job_id=provisional_id,
        )

    def refund_rate_limit(self, reservation: QuotaReservation) -> bool:
        now_iso = _epoch_to_iso(self._clock_fn())
        with self._write_tx() as conn:
            cur = conn.execute(
                """
                UPDATE rate_limits
                SET count = count - 1, updated_at = ?
                WHERE bucket_key = ? AND window_start_epoch = ? AND count > 0
                """,
                (now_iso, reservation.bucket_key, reservation.window_start_epoch),
            )
            refunded = int(cur.rowcount or 0) > 0
            if reservation.provisional_job_id:
                conn.execute(
                    "DELETE FROM user_jobs WHERE batch_job_id = ?",
                    (reservation.provisional_job_id,),
                )
            return refunded

    refund_render_quota = refund_rate_limit

    def finalize_reserved_job(
        self,
        reservation: QuotaReservation,
        *,
        batch_job_id: str,
        episode_id: str,
        gcs_output_prefix: str,
        status: str = "PENDING_COMPILE",
        user_id: Optional[str] = None,
        creator_handle: str = "",
        ip_key: str = "",
        job_kind: str = "episodes",
        channel_id: str = "",
        title: str = "",
    ) -> None:
        now_iso = _epoch_to_iso(self._clock_fn())
        qkind = "swap" if str(job_kind).strip().lower() == "swap" else "episodes"
        eff_status = str(status or "PENDING_COMPILE").strip().upper()

        with self._write_tx() as conn:
            prov_row = None
            if reservation.provisional_job_id:
                prov_row = conn.execute(
                    "SELECT * FROM user_jobs WHERE batch_job_id = ?",
                    (reservation.provisional_job_id,),
                ).fetchone()
                conn.execute("DELETE FROM user_jobs WHERE batch_job_id = ?", (reservation.provisional_job_id,))

            eff_uid = user_id if user_id is not None else (prov_row["user_id"] if prov_row is not None else None)
            eff_handle = creator_handle or (str(prov_row["creator_handle"]) if prov_row is not None else "")
            eff_ip = ip_key or (str(prov_row["ip_key"]) if prov_row is not None else "")
            eff_kind = str(prov_row["job_kind"]) if prov_row is not None else qkind
            eff_cid = channel_id or (str(prov_row["channel_id"]) if prov_row is not None else "")
            eff_title = title or (str(prov_row["title"]) if prov_row is not None else "")
            eff_created = str(prov_row["created_at"]) if prov_row is not None else now_iso

            conn.execute(
                """
                INSERT INTO user_jobs (
                    batch_job_id, episode_id, user_id, creator_handle, ip_key,
                    job_kind, channel_id, title, status, gcs_output_prefix, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(batch_job_id) DO UPDATE SET
                    episode_id = excluded.episode_id,
                    status = excluded.status,
                    gcs_output_prefix = excluded.gcs_output_prefix,
                    updated_at = excluded.updated_at
                """,
                (
                    str(batch_job_id),
                    str(episode_id or ""),
                    eff_uid,
                    eff_handle,
                    eff_ip,
                    eff_kind,
                    eff_cid,
                    eff_title[:140],
                    eff_status,
                    str(gcs_output_prefix or ""),
                    eff_created,
                    now_iso,
                ),
            )

    def update_user_job_status(self, batch_job_id: str, *, status: str) -> bool:
        now_iso = _epoch_to_iso(self._clock_fn())
        with self._write_tx() as conn:
            cur = conn.execute(
                "UPDATE user_jobs SET status = ?, updated_at = ? WHERE batch_job_id = ?",
                (str(status or "").strip().upper(), now_iso, str(batch_job_id)),
            )
            return int(cur.rowcount or 0) > 0

    def list_user_jobs(
        self,
        user_id: str,
        *,
        limit: int = 20,
        active_only: bool = False,
    ) -> List[Dict[str, Any]]:
        eff_limit = max(1, min(50, int(limit or 20)))
        now_ts = float(self._clock_fn())
        stale_cutoff_iso = _epoch_to_iso(now_ts - PROVISIONAL_JOB_STALE_SEC)

        with self._read_conn() as conn:
            if active_only:
                placeholders = ",".join("?" for _ in ACTIVE_JOB_STATUSES)
                rows = conn.execute(
                    f"""
                    SELECT * FROM user_jobs
                    WHERE user_id = ?
                      AND status IN ({placeholders})
                      AND NOT (batch_job_id LIKE 'res_%' AND created_at < ?)
                    ORDER BY created_at DESC, batch_job_id DESC
                    LIMIT ?
                    """,
                    (user_id, *ACTIVE_JOB_STATUSES, stale_cutoff_iso, eff_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM user_jobs
                    WHERE user_id = ?
                      AND batch_job_id NOT LIKE 'res_%'
                    ORDER BY created_at DESC, batch_job_id DESC
                    LIMIT ?
                    """,
                    (user_id, eff_limit),
                ).fetchall()
            return [self._build_user_job_summary(r) for r in rows]

    def reserve_anon_ortho_quota(self, ip_key: str) -> QuotaReservation:
        cfg = self.quota_config
        now_ts = float(self._clock_fn())
        now_epoch = int(now_ts)
        now_iso = _epoch_to_iso(now_ts)
        with self._write_tx() as conn:
            return self._check_and_increment_limit_in_tx(
                conn,
                scope="anon_ortho",
                bucket_key=f"anon_ortho:{ip_key}",
                limit=cfg.anon_ortho_limit,
                window_sec=cfg.anon_ortho_window_sec,
                now_epoch=now_epoch,
                now_iso=now_iso,
                error_code="RATE_LIMITED",
                error_message="Guest selfie preview limit reached. Sign in to continue creating characters.",
            )

    # -----------------------------------------------------------------------
    # Operator Recovery & Online SQLite Backup
    # -----------------------------------------------------------------------
    def admin_reset_password(self, username: str, new_password: str) -> Dict[str, Any]:
        cleaned_handle = str(username or "").strip().lstrip("@").lower()
        if not cleaned_handle:
            raise SocialAuthError("INVALID_USERNAME", "Username is required.", status_code=400)
        clean_pw = validate_password(new_password)
        # Hash password strictly OUTSIDE SQLite lock
        pw_hash = hash_password(clean_pw, n=self.scrypt_n)
        now_iso = _epoch_to_iso(self._clock_fn())

        with self._write_tx() as conn:
            user_row = conn.execute(
                "SELECT user_id, username, username_lower FROM users WHERE username_lower = ?",
                (cleaned_handle,),
            ).fetchone()
            if user_row is None:
                raise SocialAuthError("USER_NOT_FOUND", f"User '@{cleaned_handle}' not found.", status_code=404)

            uid = str(user_row["user_id"])
            existing_pw = conn.execute(
                "SELECT identity_id FROM auth_identities WHERE user_id = ? AND provider = 'password'",
                (uid,),
            ).fetchone()
            if existing_pw is not None:
                conn.execute(
                    "UPDATE auth_identities SET password_hash = ?, updated_at = ? WHERE identity_id = ?",
                    (pw_hash, now_iso, str(existing_pw["identity_id"])),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO auth_identities (
                        identity_id, user_id, provider, provider_subject, password_hash,
                        email_private, created_at, updated_at
                    ) VALUES (?, ?, 'password', ?, ?, NULL, ?, ?)
                    """,
                    (str(uuid.uuid4()), uid, cleaned_handle, pw_hash, now_iso, now_iso),
                )

            revoked_cur = conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (now_iso, uid),
            )
            revoked_count = int(revoked_cur.rowcount or 0)

        return {
            "ok": True,
            "user_id": uid,
            "username": str(user_row["username"]),
            "username_lower": cleaned_handle,
            "revoked_sessions": revoked_count,
            "updated_at": now_iso,
        }

    def backup_database(
        self,
        *,
        backup_dir: Optional[Path | str] = None,
        keep_last: int = 10,
        gcs_backup_store: Optional[Any] = None,
        backup_object_prefix: str = "backups/social_auth",
    ) -> Dict[str, Any]:
        """
        Creates a consistent point-in-time snapshot via SQLite's online `.backup()` API
        (safe while active requests write to WAL), verifies `PRAGMA integrity_check == 'ok'`,
        enforces `0600` permissions, rotates old local snapshots, and optionally uploads to a
        private GCS bucket ONLY AFTER `verify_bucket_is_private()` confirms zero public IAM.
        """
        # Fail fast BEFORE doing any upload if a GCS target bucket is public!
        gcs_iam_check: Optional[Dict[str, Any]] = None
        if gcs_backup_store is not None:
            verify_fn = getattr(gcs_backup_store, "verify_bucket_is_private", None)
            if not callable(verify_fn):
                raise SocialAuthConfigError(
                    "BACKUP_STORE_UNVERIFIABLE",
                    "GCS backup store must implement verify_bucket_is_private().",
                )
            gcs_iam_check = verify_fn()

        raw_bk_dir = Path(backup_dir) if backup_dir is not None else (self.db_path.parent / "backups")
        resolved_bk_dir = validate_private_storage_path(raw_bk_dir, label="auth backups")
        ensure_private_dir_and_file_perms(resolved_bk_dir)

        ts_slug = datetime.fromtimestamp(float(self._clock_fn()), tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        final_name = f"social_auth_{ts_slug}_{secrets.token_hex(3)}.db"
        final_path = resolved_bk_dir / final_name

        fd, tmp_name = tempfile.mkstemp(prefix=".social_auth_bk_", suffix=".db", dir=str(resolved_bk_dir))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            os.chmod(str(tmp_path), 0o600)
            src_conn = self._open_conn()
            dst_conn = sqlite3.connect(str(tmp_path), timeout=5.0)
            try:
                src_conn.backup(dst_conn)
                chk = dst_conn.execute("PRAGMA integrity_check").fetchone()
                if chk is None or str(chk[0]).strip().lower() != "ok":
                    raise SocialAuthError(
                        "BACKUP_INTEGRITY_FAILED",
                        f"SQLite backup failed integrity_check: {chk!r}",
                        status_code=500,
                    )
            finally:
                dst_conn.close()
                src_conn.close()

            os.chmod(str(tmp_path), 0o600)
            os.replace(str(tmp_path), str(final_path))
            ensure_private_dir_and_file_perms(resolved_bk_dir, (final_path,))
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

        # Rotate local backups keeping newest `keep_last`
        pruned: List[str] = []
        keep_n = max(1, int(keep_last or 10))
        existing_snaps = sorted(
            resolved_bk_dir.glob("social_auth_*.db"),
            key=lambda p: (p.stat().st_mtime, p.name),
            reverse=True,
        )
        for stale in existing_snaps[keep_n:]:
            try:
                stale.unlink(missing_ok=True)
                pruned.append(str(stale))
            except OSError:
                pass

        gcs_upload_info: Optional[Dict[str, Any]] = None
        if gcs_backup_store is not None:
            clean_pfx = str(backup_object_prefix or "backups/social_auth").strip().strip("/")
            obj_path = f"{clean_pfx}/{final_name}"
            upload_private_fn = getattr(gcs_backup_store, "upload_private_backup_file", None)
            if callable(upload_private_fn):
                gcs_upload_info = upload_private_fn(
                    obj_path,
                    final_path,
                    content_type="application/x-sqlite3",
                )
            else:
                gcs_upload_info = gcs_backup_store.put_file_streaming(
                    obj_path,
                    final_path,
                    content_type="application/x-sqlite3",
                    conflict_policy="replace",
                )

        return {
            "ok": True,
            "backup_path": str(final_path),
            "size_bytes": int(final_path.stat().st_size),
            "integrity_check": "ok",
            "pruned_backups": pruned,
            "gcs_iam_verified": gcs_iam_check,
            "gcs_upload": gcs_upload_info,
        }
