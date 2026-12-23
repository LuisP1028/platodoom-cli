"""3-layer secret redaction & presence-only credential gate for `platodoom afk`.

Delegates Layer 2/3 text scrubbing & canary assertions to `platodoom.security`
while adding Layer 1 structured scrubbing for CLI argv, env maps, HTTP headers,
MCP server configs, and raw Telegram bot tokens.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.paths import AfkPaths, parse_dotenv_file, resolve_afk_paths
from platodoom.security import assert_no_unredacted_secrets, redact_secrets_strict

REDACTED = "[REDACTED]"

_SENSITIVE_ENV_KEY_RE = re.compile(
    r"(?:KEY|TOKEN|SECRET|PASS(?:WORD|WD)?|AUTH|CREDENTIAL|COOKIE|PRIVATE|DSN|CONN(?:ECTION)?_?STR)",
    re.IGNORECASE,
)
_SENSITIVE_HEADER_KEYS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
        "x-hub-signature-256",
        "x-hub-signature",
    }
)
_SENSITIVE_HEADER_KEY_RE = re.compile(r"(?:auth|token|key|secret|cookie|session)", re.IGNORECASE)
_AUTH_SCHEME_RE = re.compile(
    r"^(Bearer|Basic|Digest|Token|ApiKey|AWS4-HMAC-SHA256)\s+(\S.*)$", re.IGNORECASE
)
_SENSITIVE_FLAG_NAME_RE = re.compile(
    r"(?:key|token|secret|pass(?:word|wd)?|auth|credential|cookie|private|dsn|conn(?:ection)?[-_]?str)",
    re.IGNORECASE,
)
_LONG_FLAG_EQ_RE = re.compile(r"^(--[A-Za-z0-9][A-Za-z0-9._-]*)=(.*)$")
_LONG_FLAG_BARE_RE = re.compile(r"^--([A-Za-z0-9][A-Za-z0-9._-]*)$")
_INLINE_ENV_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.+)$")
_RAW_TELEGRAM_TOKEN_RE = re.compile(r"\b[0-9]{6,14}:[A-Za-z0-9_-]{24,}\b")
_ENV_PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")


def _is_sensitive_header_key(key: str) -> bool:
    low = str(key or "").lower()
    return low in _SENSITIVE_HEADER_KEYS or bool(_SENSITIVE_HEADER_KEY_RE.search(low))


def redact_text(text: Any) -> str:
    """Applies `platodoom.security.redact_secrets_strict` plus raw Telegram token scrubbing."""
    if text is None:
        return ""
    raw = text if isinstance(text, str) else str(text)
    if not raw:
        return ""
    scrubbed, _ = redact_secrets_strict(raw, placeholder=REDACTED)
    scrubbed = _RAW_TELEGRAM_TOKEN_RE.sub(REDACTED, scrubbed)
    return scrubbed


def assert_clean_output(text: str, label: str = "tools_output") -> None:
    """Fail-fast canary ensuring no high-confidence secrets survived redaction."""
    assert_no_unredacted_secrets(text, artifact_label=label)


def redact_argv(argv: Sequence[Any]) -> List[str]:
    """Layer 1+2+3 ordered CLI argv scrubber."""
    if not isinstance(argv, (list, tuple)):
        return []
    out: List[str] = []
    i = 0
    n = len(argv)
    while i < n:
        token = str(argv[i] if argv[i] is not None else "")
        if token in ("-u", "--user"):
            out.append(token)
            if i + 1 < n:
                nxt = str(argv[i + 1] if argv[i + 1] is not None else "")
                if ":" in nxt:
                    user, _ = nxt.split(":", 1)
                    out.append(f"{user}:{REDACTED}")
                else:
                    out.append(redact_text(nxt))
                i += 1
            i += 1
            continue

        if token.startswith("-p="):
            out.append(f"-p={REDACTED}")
            i += 1
            continue

        m_eq = _LONG_FLAG_EQ_RE.match(token)
        if m_eq:
            flag, val = m_eq.group(1), m_eq.group(2)
            flag_body = flag[2:]
            if _SENSITIVE_FLAG_NAME_RE.search(flag_body):
                out.append(f"{flag}={REDACTED}")
            else:
                out.append(f"{flag}={redact_text(val)}")
            i += 1
            continue

        m_bare = _LONG_FLAG_BARE_RE.match(token)
        if m_bare:
            flag_body = m_bare.group(1)
            if not flag_body.lower().startswith("no-") and _SENSITIVE_FLAG_NAME_RE.search(flag_body):
                out.append(token)
                if i + 1 < n:
                    nxt = str(argv[i + 1] if argv[i + 1] is not None else "")
                    if not nxt.startswith("--"):
                        out.append(REDACTED)
                        i += 1
                i += 1
                continue
            out.append(token)
            i += 1
            continue

        m_env = _INLINE_ENV_ASSIGN_RE.match(token)
        if m_env:
            ek = m_env.group(1)
            if _SENSITIVE_ENV_KEY_RE.search(ek):
                out.append(f"{ek}={REDACTED}")
            else:
                out.append(f"{ek}={redact_text(m_env.group(2))}")
            i += 1
            continue

        out.append(redact_text(token))
        i += 1

    return out


def redact_env_map(env_map: Optional[Mapping[str, Any]]) -> Dict[str, str]:
    if not isinstance(env_map, Mapping):
        return {}
    out: Dict[str, str] = {}
    for k, v in env_map.items():
        ks = str(k)
        vs = "" if v is None else str(v)
        if _SENSITIVE_ENV_KEY_RE.search(ks):
            if vs.startswith("${") and vs.endswith("}"):
                out[ks] = vs
            else:
                out[ks] = REDACTED
        else:
            out[ks] = redact_text(vs)
    return out


def redact_headers_map(headers: Optional[Mapping[str, Any]]) -> Dict[str, str]:
    if not isinstance(headers, Mapping):
        return {}
    out: Dict[str, str] = {}
    for k, v in headers.items():
        ks = str(k)
        vs = "" if v is None else str(v)
        if _is_sensitive_header_key(ks):
            m_auth = _AUTH_SCHEME_RE.match(vs.strip())
            if m_auth:
                out[ks] = f"{m_auth.group(1)} {REDACTED}"
            else:
                out[ks] = REDACTED
        else:
            out[ks] = redact_text(vs)
    return out


def redact_mcp_server_config(cfg: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not isinstance(cfg, Mapping):
        return {}
    out: Dict[str, Any] = {}
    for k, v in cfg.items():
        if k == "args" and isinstance(v, (list, tuple)):
            out[k] = redact_argv(v)
        elif k == "env" and isinstance(v, Mapping):
            out[k] = redact_env_map(v)
        elif k == "headers" and isinstance(v, Mapping):
            out[k] = redact_headers_map(v)
        elif k in ("url", "serverUrl", "httpUrl") and isinstance(v, str):
            out[k] = redact_text(v)
        elif isinstance(v, str):
            out[k] = redact_text(v)
        elif isinstance(v, Mapping):
            out[k] = redact_mcp_server_config(v)
        elif isinstance(v, list):
            out[k] = [redact_text(x) if isinstance(x, str) else x for x in v]
        else:
            out[k] = v
    return out


def _extract_placeholders(obj: Any, found: Set[str]) -> None:
    if isinstance(obj, str):
        for m in _ENV_PLACEHOLDER_RE.finditer(obj):
            var = m.group(1) or m.group(2)
            if var:
                found.add(var)
    elif isinstance(obj, Mapping):
        for v in obj.values():
            _extract_placeholders(v, found)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _extract_placeholders(item, found)


def inspect_credential_status(
    raw_cfg: Optional[Mapping[str, Any]],
    *,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Presence-only credential gate checking `${VAR}` placeholders in env/args/headers.

    NEVER reads, returns, or logs any secret value — only boolean presence by variable name!
    """
    required: Set[str] = set()
    if isinstance(raw_cfg, Mapping):
        for field in ("env", "args", "headers", "url", "serverUrl", "httpUrl"):
            if field in raw_cfg:
                _extract_placeholders(raw_cfg[field], required)

    if not required:
        return {
            "status": "ok",
            "required_vars": [],
            "present_vars": [],
            "missing_vars": [],
        }

    eff_env = env if env is not None else os.environ
    resolved = paths or resolve_afk_paths(env=eff_env)
    dotenv_keys = {k for k, v in parse_dotenv_file(resolved.env_file).items() if str(v).strip()}

    present: List[str] = []
    missing: List[str] = []
    for var in sorted(required):
        in_env = bool(str(eff_env.get(var) or "").strip())
        in_file = var in dotenv_keys
        if in_env or in_file:
            present.append(var)
        else:
            missing.append(var)

    return {
        "status": "ok" if not missing else "missing_credentials",
        "required_vars": sorted(required),
        "present_vars": present,
        "missing_vars": missing,
    }
