"""
Universal Provider-Agnostic LLM Registry, 3-Tier Thinking Engine & Cancellable Async Compile Job Manager.

Pure Python standard library module (zero third-party runtime packages; < 30 ms cold import).
Implements FS-050 Part 1 contracts:
  - Lane 1 HTTP APIs (HF Inference Router, Generic OpenAI-Compatible + 9 quick-fill presets,
    Direct Anthropic Messages, Direct Google Gemini)
  - Lane 2 Local Headless CLIs (agy, claude, codex, gemini) with PATH auto-discovery,
    0o700 isolated scratch directories, start_new_session=True, and 8.0 GiB workstation-safe
    bounded concurrency (<= 2 default, hard ceiling 3)
  - Exact 4-step runtime "auto" provider resolution
  - Canonical 3-Tier Thinking capability probing & TTL cache (<= 300 s, refreshable)
  - Strict pre-flight capability guards, single-control wire mapping, exclusive 5-channel
    reasoning extraction, verbatim multi-turn opaque signature passthrough, HTTP 200 / SSE
    in-body error inspection, and empty-content truncation detection
  - Zero arbitrary LLM compile timeouts (bounded TCP/TLS connect <= 10 s, unbounded read)
    paired with active CancellationToken + POSIX PGID teardown (SIGTERM -> <= 3 s -> SIGKILL
    -> <= 2 s reap) and reusable CompileJobManager
  - Universal secret redaction and 0o600 credential persistence reusing auth.hf_token &
    films.gemini_api_key
"""

from __future__ import annotations

import base64
import copy
import errno
import http.client
import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import signal
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from platodoom.config import (
    load_user_config,
    resolve_platodoom_config,
    save_user_config,
)

logger = logging.getLogger("platodoom.llm_providers")

# ---------------------------------------------------------------------------
# Constants, Timeouts, Concurrency Bounds & Preset Registry
# ---------------------------------------------------------------------------

CONNECT_TIMEOUT_SEC: float = 10.0
PROBE_TIMEOUT_SEC: float = 8.0
WARM_COLAB_PROBE_TIMEOUT_SEC: float = 0.8
DEFAULT_CAPABILITY_CACHE_TTL_SEC: float = 300.0
MAX_CAPABILITY_CACHE_TTL_SEC: float = 300.0

DEFAULT_LANE2_CLI_CONCURRENCY: int = 2
MAX_LANE2_CLI_CONCURRENCY: int = 3
DEFAULT_LANE1_API_CONCURRENCY: int = 4
DEFAULT_LOCAL_GPU_CONCURRENCY: int = 2

HF_ROUTER_BASE_URL: str = "https://router.huggingface.co/v1"
HF_HUB_API_BASE_URL: str = "https://huggingface.co/api/models"
HF_ROUTER_DEFAULT_MODEL: str = "Qwen/Qwen4-35B-A3B"
HF_ROUTER_DEFAULT_THINKING: str = "high"

ANTHROPIC_MESSAGES_URL: str = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODELS_URL: str = "https://api.anthropic.com/v1/models"
ANTHROPIC_API_VERSION: str = "2023-06-01"

GEMINI_API_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/models"

CANONICAL_THINKING_INTENTS: Tuple[str, ...] = (
    "default",
    "off",
    "on",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
)

EFFORT_TIERS: Tuple[str, ...] = (
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
)

MANUAL_WIRE_PROTOCOLS: Tuple[str, ...] = (
    "omit",
    "reasoning_effort",
    "reasoning_object",
    "chat_template_kwargs_enable_thinking",
)

COMPILE_JOB_STATES: Tuple[str, ...] = (
    "queued",
    "compiling",
    "repairing",
    "completed",
    "failed",
    "cancelled",
)

OPENAI_COMPAT_PRESETS: Dict[str, Dict[str, Any]] = {
    "openrouter": {
        "preset_id": "openrouter",
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "requires_api_key": True,
        "tier": 1,
        "local_gpu": False,
        "env_keys": ("PLATODOOM_OPENROUTER_API_KEY", "OPENROUTER_API_KEY"),
    },
    "openai": {
        "preset_id": "openai",
        "label": "Direct OpenAI",
        "base_url": "https://api.openai.com/v1",
        "requires_api_key": True,
        "tier": 2,
        "local_gpu": False,
        "env_keys": ("PLATODOOM_OPENAI_API_KEY", "OPENAI_API_KEY"),
    },
    "xai": {
        "preset_id": "xai",
        "label": "xAI / Grok",
        "base_url": "https://api.x.ai/v1",
        "requires_api_key": True,
        "tier": 1,
        "local_gpu": False,
        "env_keys": ("PLATODOOM_XAI_API_KEY", "XAI_API_KEY"),
    },
    "ollama": {
        "preset_id": "ollama",
        "label": "Ollama (Local)",
        "base_url": "http://127.0.0.1:11434/v1",
        "requires_api_key": False,
        "tier": 1,
        "local_gpu": True,
        "env_keys": (),
    },
    "lmstudio": {
        "preset_id": "lmstudio",
        "label": "LM Studio (Local)",
        "base_url": "http://127.0.0.1:1234/v1",
        "requires_api_key": False,
        "tier": 1,
        "local_gpu": True,
        "env_keys": (),
    },
    "llamacpp": {
        "preset_id": "llamacpp",
        "label": "llama.cpp Server (Local)",
        "base_url": "http://127.0.0.1:8080/v1",
        "requires_api_key": False,
        "tier": 1,
        "local_gpu": True,
        "env_keys": (),
    },
    "mlx": {
        "preset_id": "mlx",
        "label": "MLX Server (Apple Silicon)",
        "base_url": "http://127.0.0.1:8080/v1",
        "requires_api_key": False,
        "tier": 3,
        "local_gpu": True,
        "env_keys": (),
    },
    "colab_supervisor": {
        "preset_id": "colab_supervisor",
        "label": "Warm Colab Supervisor (vLLM / llama.cpp)",
        "base_url": None,
        "requires_api_key": False,
        "tier": 1,
        "local_gpu": True,
        "env_keys": (
            "PLATODOOM_TUNNEL_TOKEN",
            "SANDCASTLE_VLLM_API_KEY",
            "VLLM_API_KEY",
        ),
    },
    "custom": {
        "preset_id": "custom",
        "label": "Custom OpenAI-Compatible Endpoint",
        "base_url": None,
        "requires_api_key": False,
        "tier": 3,
        "local_gpu": False,
        "env_keys": ("PLATODOOM_LLM_API_KEY",),
    },
}

_LOCAL_CLI_SPECS: Tuple[Tuple[str, str, str], ...] = (
    ("agy_local", "agy", "agy-local"),
    ("claude_cli", "claude", "claude-cli"),
    ("codex_cli", "codex", "codex-cli"),
    ("gemini_cli", "gemini", "gemini-cli"),
)

_HF_PROVIDER_ALIAS_MAP: Dict[str, str] = {
    "featherless": "featherless-ai",
    "fireworks": "fireworks-ai",
}

_HF_VISION_PIPELINE_TAGS: frozenset[str] = frozenset(
    {
        "image-text-to-text",
        "any-to-any",
        "visual-question-answering",
        "document-question-answering",
        "video-text-to-text",
        "image-to-text",
    }
)

_THINK_TAG_RE: re.Pattern[str] = re.compile(r"<think>([\s\S]*?)</think>", re.IGNORECASE)
_ANSI_ESCAPE_RE: re.Pattern[str] = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_AGY_EFFORT_SUFFIX_RE: re.Pattern[str] = re.compile(
    r"^(?P<base>.+?)-(?P<effort>low|medium|high|xhigh|max)$",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Universal Secret Redaction (Self-Contained + Defense-in-Depth)
# ---------------------------------------------------------------------------

_SECRET_ENV_KEYS: Tuple[str, ...] = (
    "PLATODOOM_HF_TOKEN",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "PLATODOOM_GEMINI_API_KEY",
    "GEMINI_API_KEY",
    "PLATODOOM_ANTHROPIC_API_KEY",
    "ANTHROPIC_API_KEY",
    "PLATODOOM_OPENAI_API_KEY",
    "OPENAI_API_KEY",
    "PLATODOOM_OPENROUTER_API_KEY",
    "OPENROUTER_API_KEY",
    "PLATODOOM_XAI_API_KEY",
    "XAI_API_KEY",
    "PLATODOOM_LLM_API_KEY",
    "PLATODOOM_TUNNEL_TOKEN",
    "SANDCASTLE_VLLM_API_KEY",
    "VLLM_API_KEY",
)

_SECRET_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "hf_token",
        "gemini_api_key",
        "anthropic_api_key",
        "openai_api_key",
        "openrouter_api_key",
        "xai_api_key",
        "custom_api_key",
        "llm_api_key",
        "provider_api_key",
        "bearer_token",
        "auth_token",
        "tunnel_token",
        "access_token",
        "refresh_token",
        "client_secret",
        "oauth_client_secret",
        "private_key",
        "password",
        "secret",
        "authorization",
        "x-api-key",
        "x_api_key",
        "x-goog-api-key",
        "x_goog_api_key",
    }
)

_INLINE_SECRET_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"sk-plato-[0-9a-fA-F]{12,64}"), "[REDACTED]"),
    (re.compile(r"\bsk-(?:proj-|ant-|or-|live-|test-)?[A-Za-z0-9_-]{12,}"), "[REDACTED]"),
    (re.compile(r"\bhf_[A-Za-z0-9_-]{8,}"), "[REDACTED]"),
    (re.compile(r"\bxai-[A-Za-z0-9_-]{8,}"), "[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{16,}"), "[REDACTED]"),
    (re.compile(r"\bya29\.[0-9A-Za-z_-]{12,}"), "[REDACTED]"),
    (
        re.compile(
            r"(?i)\b(Bearer|Basic)\s+(?!\[REDACTED\])([A-Za-z0-9._~+/=-]{8,})"
        ),
        r"\1 [REDACTED]",
    ),
    (
        re.compile(
            r"(?i)\b(x-api-key|x-goog-api-key|authorization)\s*([=:])\s*(?!\[REDACTED\])([^\s,\"'}\]]+)"
        ),
        r"\1\2 [REDACTED]",
    ),
    (
        re.compile(r"([?&]key=)(?!\[REDACTED\])([^&\s]+)", re.IGNORECASE),
        r"\1[REDACTED]",
    ),
)


def collect_configured_secrets(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    extra_secrets: Sequence[str] = (),
) -> Tuple[str, ...]:
    """Collects non-empty secret strings from env, config, and explicit extras, sorted longest-first."""
    eff_env = env if env is not None else os.environ
    found: List[str] = []

    def _add(val: Any) -> None:
        if isinstance(val, str):
            s = val.strip()
            if len(s) >= 4 and s != "[REDACTED]":
                found.append(s)

    for s in extra_secrets:
        _add(s)

    for key in _SECRET_ENV_KEYS:
        _add(eff_env.get(key))

    if isinstance(config, Mapping):
        def _walk(node: Any) -> None:
            if isinstance(node, Mapping):
                for k, v in node.items():
                    if str(k).lower() in _SECRET_FIELD_NAMES and isinstance(v, str):
                        _add(v)
                    elif isinstance(v, (Mapping, list, tuple)):
                        _walk(v)
            elif isinstance(node, (list, tuple)):
                for item in node:
                    _walk(item)

        _walk(config)

    unique = sorted(set(found), key=len, reverse=True)
    return tuple(unique)


def scrub_secrets_text(
    text: str,
    *,
    extra_secrets: Sequence[str] = (),
) -> str:
    """Scrubs exact secret literals and provider token patterns from arbitrary text."""
    result = str(text or "")
    if not result:
        return result

    literals = sorted(
        {str(s).strip() for s in extra_secrets if isinstance(s, str) and len(str(s).strip()) >= 4},
        key=len,
        reverse=True,
    )
    for lit in literals:
        if lit != "[REDACTED]" and lit in result:
            result = result.replace(lit, "[REDACTED]")

    for pattern, repl in _INLINE_SECRET_PATTERNS:
        result = pattern.sub(repl, result)

    # Secondary defense-in-depth via platodoom.security when available
    try:
        from platodoom.security import redact_secrets_strict

        result, _ = redact_secrets_strict(result, extra_literals=literals or None)
    except Exception:
        pass

    return result


def redact_llm_payload(
    obj: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> Any:
    """Recursively scrubs secret fields and token signatures from dicts, lists, and strings."""
    if isinstance(obj, Mapping):
        out: Dict[str, Any] = {}
        for k, v in obj.items():
            key_lower = str(k).lower()
            if key_lower in _SECRET_FIELD_NAMES:
                if v is None:
                    out[k] = None
                elif isinstance(v, str):
                    out[k] = "[REDACTED]" if v.strip() else ""
                else:
                    out[k] = "[REDACTED]"
            else:
                out[k] = redact_llm_payload(v, extra_secrets=extra_secrets)
        return out
    if isinstance(obj, list):
        return [redact_llm_payload(item, extra_secrets=extra_secrets) for item in obj]
    if isinstance(obj, tuple):
        return [redact_llm_payload(item, extra_secrets=extra_secrets) for item in obj]
    if isinstance(obj, str):
        return scrub_secrets_text(obj, extra_secrets=extra_secrets)
    return obj


def mask_secret_preview(secret: Optional[str]) -> Optional[str]:
    """Returns a non-reversible masked preview (never exposing key prefixes or full tokens)."""
    if not secret or not str(secret).strip():
        return None
    s = str(secret).strip()
    if len(s) <= 6:
        return "****"
    return f"****{s[-4:]}"


# ---------------------------------------------------------------------------
# Errors & Core Data Structures
# ---------------------------------------------------------------------------


class LLMProviderError(RuntimeError):
    """Fail-fast structured error for universal LLM resolution, probing, wire mapping, and execution."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 500,
        provider_id: Optional[str] = None,
        model_id: Optional[str] = None,
        retryable: bool = False,
        details: Optional[Dict[str, Any]] = None,
        extra_secrets: Sequence[str] = (),
    ) -> None:
        self.code = str(code or "PROVIDER_UPSTREAM_ERROR")
        self.status_code = int(status_code)
        self.provider_id = provider_id
        self.model_id = model_id
        self.retryable = bool(retryable)
        self.message = scrub_secrets_text(str(message or self.code), extra_secrets=extra_secrets)
        self.details: Dict[str, Any] = redact_llm_payload(
            dict(details or {}),
            extra_secrets=extra_secrets,
        )
        super().__init__(f"[{self.code}] {self.message}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "code": self.code,
            "status_code": self.status_code,
            "provider_id": self.provider_id,
            "model_id": self.model_id,
            "retryable": self.retryable,
            "message": self.message,
            "details": copy.deepcopy(self.details),
        }


@dataclass(frozen=True)
class ResolvedProvider:
    provider_id: str
    backend_alias: str
    lane: str  # "api" | "cli"
    preset_id: Optional[str] = None
    base_url: Optional[str] = None
    model_id: Optional[str] = None
    default_thinking: str = "default"
    executable_path: Optional[str] = None
    resolution_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "backend_alias": self.backend_alias,
            "lane": self.lane,
            "preset_id": self.preset_id,
            "base_url": self.base_url,
            "model_id": self.model_id,
            "default_thinking": self.default_thinking,
            "executable_path": self.executable_path,
            "resolution_reason": self.resolution_reason,
        }


@dataclass(frozen=True)
class ModelCapabilityDescriptor:
    provider_id: str
    preset_id: Optional[str]
    model_id: str
    base_model_id: str
    pinned_provider: Optional[str]
    routing_policy: Optional[str]
    tier: int  # 1 | 2 | 3
    supports_thinking: bool
    control_kind: str  # "none" | "toggle" | "effort" | "budget" | "manual"
    mandatory: bool
    supported_efforts: Tuple[str, ...]
    default_effort: Optional[str]
    wire_control: str
    supported_parameters: Tuple[str, ...]
    supports_vision: Optional[bool]
    supports_tools: Optional[bool]
    max_completion_tokens: Optional[int]
    gated: Optional[bool]
    pipeline_tag: Optional[str]
    live_providers: Tuple[Dict[str, Any], ...] = ()
    agy_effort_slug_map: Dict[str, str] = field(default_factory=dict)
    probed_at: float = field(default_factory=time.time)
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC
    raw_probe_source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "preset_id": self.preset_id,
            "model_id": self.model_id,
            "base_model_id": self.base_model_id,
            "pinned_provider": self.pinned_provider,
            "routing_policy": self.routing_policy,
            "tier": self.tier,
            "supports_thinking": self.supports_thinking,
            "control_kind": self.control_kind,
            "mandatory": self.mandatory,
            "supported_efforts": list(self.supported_efforts),
            "default_effort": self.default_effort,
            "wire_control": self.wire_control,
            "supported_parameters": list(self.supported_parameters),
            "supports_vision": self.supports_vision,
            "supports_tools": self.supports_tools,
            "max_completion_tokens": self.max_completion_tokens,
            "gated": self.gated,
            "pipeline_tag": self.pipeline_tag,
            "live_providers": copy.deepcopy(list(self.live_providers)),
            "agy_effort_slug_map": dict(self.agy_effort_slug_map),
            "probed_at": self.probed_at,
            "ttl_sec": self.ttl_sec,
            "raw_probe_source": self.raw_probe_source,
        }


@dataclass
class ExtractedResponse:
    content: str
    reasoning: str = ""
    reasoning_channel: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    opaque_turn_state: Dict[str, Any] = field(default_factory=dict)
    finish_reason: Optional[str] = None
    usage: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMInvocationResult:
    ok: bool
    provider_id: str
    preset_id: Optional[str]
    model_id: str
    lane: str
    thinking_requested: str
    thinking_applied: Optional[str]
    wire_control_used: str
    content: str
    parsed_json: Optional[Any]
    reasoning: str
    reasoning_channel: Optional[str]
    tool_calls: List[Dict[str, Any]]
    opaque_turn_state: Dict[str, Any]
    finish_reason: Optional[str]
    usage: Dict[str, Any]
    elapsed_ms: float
    descriptor: ModelCapabilityDescriptor

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "provider_id": self.provider_id,
            "preset_id": self.preset_id,
            "model_id": self.model_id,
            "lane": self.lane,
            "thinking_requested": self.thinking_requested,
            "thinking_applied": self.thinking_applied,
            "wire_control_used": self.wire_control_used,
            "content": self.content,
            "parsed_json": copy.deepcopy(self.parsed_json),
            "reasoning": self.reasoning,
            "reasoning_channel": self.reasoning_channel,
            "tool_calls": copy.deepcopy(self.tool_calls),
            "opaque_turn_state": copy.deepcopy(self.opaque_turn_state),
            "finish_reason": self.finish_reason,
            "usage": copy.deepcopy(self.usage),
            "elapsed_ms": self.elapsed_ms,
            "descriptor": self.descriptor.to_dict(),
        }


# ---------------------------------------------------------------------------
# Credential Resolution & 0o600 Persistence
# ---------------------------------------------------------------------------


def _effective_config(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    if config is not None:
        return dict(config)
    try:
        return load_user_config(env=dict(env) if env is not None else None)
    except Exception:
        return {}


def resolve_provider_credential(
    provider_id: str,
    *,
    preset_id: Optional[str] = None,
    explicit_api_key: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolves API credentials reusing `auth.hf_token` for HF Router and `films.gemini_api_key`
    for Direct Gemini, and `llm_providers.providers.<slot>.api_key` for other Lane 1 providers.
    Returns `(secret_or_none, source_label)`.
    """
    if explicit_api_key is not None and str(explicit_api_key).strip():
        return str(explicit_api_key).strip(), "explicit"

    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)
    providers_cfg = (
        cfg.get("llm_providers", {}).get("providers", {})
        if isinstance(cfg.get("llm_providers"), Mapping)
        else {}
    )

    if provider_id == "hf_router":
        auth_cfg = cfg.get("auth") if isinstance(cfg.get("auth"), Mapping) else {}
        hf_env_name = str(auth_cfg.get("hf_token_env") or "PLATODOOM_HF_TOKEN").strip()
        for env_key in (hf_env_name, "PLATODOOM_HF_TOKEN", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
            val = str(eff_env.get(env_key) or "").strip()
            if val:
                return val, f"env:{env_key}"
        saved = str(auth_cfg.get("hf_token") or "").strip()
        if saved:
            return saved, "config:auth.hf_token"
        films_cfg = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        legacy_hf = str(films_cfg.get("hf_token") or "").strip()
        if legacy_hf:
            return legacy_hf, "config:films.hf_token"
        return None, None

    if provider_id == "gemini":
        for env_key in ("PLATODOOM_GEMINI_API_KEY", "GEMINI_API_KEY"):
            val = str(eff_env.get(env_key) or "").strip()
            if val:
                return val, f"env:{env_key}"
        films_cfg = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        saved = str(films_cfg.get("gemini_api_key") or "").strip()
        if saved:
            return saved, "config:films.gemini_api_key"
        return None, None

    if provider_id == "anthropic":
        for env_key in ("PLATODOOM_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"):
            val = str(eff_env.get(env_key) or "").strip()
            if val:
                return val, f"env:{env_key}"
        ant_cfg = providers_cfg.get("anthropic") if isinstance(providers_cfg.get("anthropic"), Mapping) else {}
        saved = str(ant_cfg.get("api_key") or "").strip()
        if saved:
            return saved, "config:llm_providers.providers.anthropic.api_key"
        return None, None

    if provider_id == "openai_compat":
        preset_key = preset_id or "custom"
        preset_meta = OPENAI_COMPAT_PRESETS.get(preset_key, OPENAI_COMPAT_PRESETS["custom"])
        for env_key in preset_meta.get("env_keys", ()):
            val = str(eff_env.get(env_key) or "").strip()
            if val:
                return val, f"env:{env_key}"
        slot_cfg = providers_cfg.get(preset_key) if isinstance(providers_cfg.get(preset_key), Mapping) else {}
        saved = str(slot_cfg.get("api_key") or "").strip()
        if saved:
            return saved, f"config:llm_providers.providers.{preset_key}.api_key"
        compat_cfg = (
            providers_cfg.get("openai_compat")
            if isinstance(providers_cfg.get("openai_compat"), Mapping)
            else {}
        )
        if preset_key in ("custom", "openai_compat", None) or compat_cfg.get("preset") == preset_key:
            saved_compat = str(compat_cfg.get("api_key") or "").strip()
            if saved_compat:
                return saved_compat, "config:llm_providers.providers.openai_compat.api_key"
        if preset_key == "colab_supervisor":
            bearer = str(cfg.get("bearer_token") or "").strip()
            if bearer:
                return bearer, "config:bearer_token"
        return None, None

    return None, None


def save_provider_credential(
    provider_id: str,
    *,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    default_thinking: Optional[str] = None,
    preset_id: Optional[str] = None,
    manual_wire_protocol: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    config_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Atomically persists provider credentials and non-secret defaults in `~/.platodoom/config.json` (0o600),
    reusing `auth.hf_token` for HF Router and `films.gemini_api_key` for Direct Gemini.
    Returns strictly redacted status metadata (never raw secret tokens).
    """
    norm_provider, norm_preset = normalize_provider_spec(provider_id, preset=preset_id)
    eff_env = dict(env) if env is not None else None
    cfg = load_user_config(config_path=config_path, env=eff_env)
    llm_cfg = cfg.setdefault("llm_providers", {})
    providers_cfg = llm_cfg.setdefault("providers", {})

    if default_thinking is not None:
        default_thinking = normalize_thinking_intent(default_thinking)

    storage_slot = ""
    stored_secret: Optional[str] = None

    if norm_provider == "hf_router":
        slot = providers_cfg.setdefault("hf_router", {})
        if api_key is not None:
            cfg.setdefault("auth", {})["hf_token"] = str(api_key).strip() or None
        stored_secret = cfg.get("auth", {}).get("hf_token")
        storage_slot = "auth.hf_token"
    elif norm_provider == "gemini":
        slot = providers_cfg.setdefault("gemini", {})
        if api_key is not None:
            cfg.setdefault("films", {})["gemini_api_key"] = str(api_key).strip() or None
        stored_secret = cfg.get("films", {}).get("gemini_api_key")
        storage_slot = "films.gemini_api_key"
    elif norm_provider == "anthropic":
        slot = providers_cfg.setdefault("anthropic", {})
        if api_key is not None:
            slot["api_key"] = str(api_key).strip() or None
        stored_secret = slot.get("api_key")
        storage_slot = "llm_providers.providers.anthropic.api_key"
    elif norm_provider == "openai_compat":
        slot_name = norm_preset or "openai_compat"
        slot = providers_cfg.setdefault(slot_name, {})
        if api_key is not None:
            slot["api_key"] = str(api_key).strip() or None
        if manual_wire_protocol is not None:
            if manual_wire_protocol not in MANUAL_WIRE_PROTOCOLS:
                raise LLMProviderError(
                    "UNSUPPORTED_THINKING_EFFORT",
                    f"Invalid manual_wire_protocol '{manual_wire_protocol}'. "
                    f"Supported: {', '.join(MANUAL_WIRE_PROTOCOLS)}.",
                    status_code=400,
                    provider_id=norm_provider,
                )
            slot["manual_wire_protocol"] = manual_wire_protocol
        stored_secret = slot.get("api_key")
        storage_slot = f"llm_providers.providers.{slot_name}.api_key"
    else:
        slot = providers_cfg.setdefault(norm_provider, {})
        storage_slot = f"llm_providers.providers.{norm_provider}"

    if base_url is not None:
        slot["base_url"] = str(base_url).strip() or None
    if model_id is not None:
        slot["model_id"] = str(model_id).strip() or None
    if default_thinking is not None:
        slot["default_thinking"] = default_thinking

    written_path = save_user_config(cfg, config_path=config_path, env=eff_env)
    return {
        "ok": True,
        "provider_id": norm_provider,
        "preset_id": norm_preset,
        "config_path": str(written_path),
        "storage_slot": storage_slot,
        "configured": bool(stored_secret and str(stored_secret).strip()),
        "key_preview": mask_secret_preview(stored_secret),
        "base_url": slot.get("base_url"),
        "model_id": slot.get("model_id"),
        "default_thinking": slot.get("default_thinking"),
    }


# ---------------------------------------------------------------------------
# Provider Normalization, Lane 2 CLI Discovery & Runtime "auto" Resolution
# ---------------------------------------------------------------------------


def discover_local_clis(
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Auto-discovers Lane 2 local headless CLIs (`agy`, `claude`, `codex`, `gemini`) on PATH."""
    eff_env = env if env is not None else os.environ
    path_str = eff_env.get("PATH")
    discovered: Dict[str, Dict[str, Any]] = {}
    for provider_id, binary_name, alias in _LOCAL_CLI_SPECS:
        exe_path: Optional[str] = None
        if path_str is not None and str(path_str).strip():
            exe_path = shutil.which(binary_name, path=str(path_str))
        elif env is None:
            exe_path = shutil.which(binary_name)
        discovered[provider_id] = {
            "provider_id": provider_id,
            "backend_alias": alias,
            "binary": binary_name,
            "available": bool(exe_path),
            "executable_path": exe_path,
        }
    return discovered


def normalize_provider_spec(
    backend: str,
    *,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[str, Optional[str]]:
    """Normalizes backend aliases and preset names to `(provider_id, preset_id)`."""
    raw = str(backend or "").strip().lower()
    raw_preset = str(preset or "").strip().lower() or None

    if raw in ("", "auto"):
        return "auto", raw_preset
    if raw in ("hf-router", "hf_router", "huggingface", "hf"):
        return "hf_router", None
    if raw in ("anthropic", "claude-api", "anthropic-api"):
        return "anthropic", None
    if raw in ("gemini", "google-gemini", "gemini-api"):
        return "gemini", None
    if raw in ("agy-local", "agy_local", "agy"):
        return "agy_local", None
    if raw in ("claude-cli", "claude_cli", "claude"):
        return "claude_cli", None
    if raw in ("codex-cli", "codex_cli", "codex"):
        return "codex_cli", None
    if raw in ("gemini-cli", "gemini_cli"):
        return "gemini_cli", None
    if raw in ("qwen3.8-27b", "colab-supervisor", "colab_supervisor", "colab"):
        return "openai_compat", "colab_supervisor"
    if raw in ("llama.cpp", "llama-cpp", "llamacpp"):
        return "openai_compat", "llamacpp"
    if raw in ("lm-studio", "lm_studio", "lmstudio"):
        return "openai_compat", "lmstudio"
    if raw in ("xai", "grok", "xai-grok"):
        return "openai_compat", "xai"
    if raw in OPENAI_COMPAT_PRESETS:
        return "openai_compat", raw
    if raw in ("openai-compat", "openai_compat", "openai-compatible"):
        if raw_preset and raw_preset in OPENAI_COMPAT_PRESETS:
            return "openai_compat", raw_preset
        if raw_preset in ("llama.cpp", "llama-cpp"):
            return "openai_compat", "llamacpp"
        if raw_preset in ("lm-studio", "lm_studio"):
            return "openai_compat", "lmstudio"
        if raw_preset in ("colab-supervisor", "qwen3.8-27b"):
            return "openai_compat", "colab_supervisor"
        return "openai_compat", raw_preset or "custom"

    raise LLMProviderError(
        "UNKNOWN_LLM_PROVIDER",
        f"Unrecognized LLM provider/backend '{backend}'.",
        status_code=400,
        provider_id=raw,
        details={"backend": str(backend)},
    )


def _discover_warm_colab_url() -> Optional[str]:
    try:
        from scripts.provision_colab_serving import discover_warm_colab_endpoints

        res = discover_warm_colab_endpoints(
            probe_timeout_sec=WARM_COLAB_PROBE_TIMEOUT_SEC,
            allow_leased_switch=False,
        )
        if isinstance(res, Mapping):
            url = str(res.get("base_url") or res.get("endpoint_url") or "").strip()
            if url:
                return url.rstrip("/") + ("/v1" if not url.rstrip("/").endswith("/v1") else "")
            endpoints = res.get("endpoints")
            if isinstance(endpoints, list) and endpoints:
                first = endpoints[0]
                if isinstance(first, Mapping):
                    url = str(first.get("base_url") or first.get("endpoint_url") or "").strip()
                    if url:
                        return url.rstrip("/") + ("/v1" if not url.rstrip("/").endswith("/v1") else "")
    except Exception:
        return None
    return None


def resolve_auto_provider(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    probe_warm_colab: bool = False,
) -> ResolvedProvider:
    """
    Exact 4-step runtime "auto" provider cascade:
      1. Local `agy` executable on PATH -> `agy_local` (`agy-local`)
      2. Else if HF_TOKEN is configured -> `hf_router` (`Qwen/Qwen4-35B-A3B` at `"high"` effort)
      3. Else highest-priority configured Lane 1 API or installed Lane 2 CLI
      4. Else fail fast with `NO_LLM_COMPILER_CONFIGURED` (HTTP 503)
    """
    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)
    providers_cfg = (
        cfg.get("llm_providers", {}).get("providers", {})
        if isinstance(cfg.get("llm_providers"), Mapping)
        else {}
    )

    clis = discover_local_clis(env=eff_env)

    # Step 1: Local agy on PATH
    if clis["agy_local"]["available"]:
        return ResolvedProvider(
            provider_id="agy_local",
            backend_alias="agy-local",
            lane="cli",
            preset_id=None,
            base_url=None,
            model_id=None,
            default_thinking="default",
            executable_path=clis["agy_local"]["executable_path"],
            resolution_reason="auto:local_agy_on_path",
        )

    # Step 2: HF_TOKEN configured -> HF Inference Router Qwen/Qwen4-35B-A3B at "high"
    hf_secret, hf_src = resolve_provider_credential("hf_router", config=cfg, env=eff_env)
    if hf_secret:
        hf_cfg = providers_cfg.get("hf_router") if isinstance(providers_cfg.get("hf_router"), Mapping) else {}
        return ResolvedProvider(
            provider_id="hf_router",
            backend_alias="hf-router",
            lane="api",
            preset_id=None,
            base_url=str(hf_cfg.get("base_url") or HF_ROUTER_BASE_URL).strip(),
            model_id=str(hf_cfg.get("model_id") or HF_ROUTER_DEFAULT_MODEL).strip(),
            default_thinking=str(hf_cfg.get("default_thinking") or HF_ROUTER_DEFAULT_THINKING).strip(),
            executable_path=None,
            resolution_reason=f"auto:hf_token_configured({hf_src})",
        )

    # Step 3a: Highest-priority configured Lane 1 API
    ant_secret, ant_src = resolve_provider_credential("anthropic", config=cfg, env=eff_env)
    if ant_secret:
        ant_cfg = providers_cfg.get("anthropic") if isinstance(providers_cfg.get("anthropic"), Mapping) else {}
        return ResolvedProvider(
            provider_id="anthropic",
            backend_alias="anthropic",
            lane="api",
            preset_id=None,
            base_url=str(ant_cfg.get("base_url") or ANTHROPIC_MESSAGES_URL).strip(),
            model_id=str(ant_cfg.get("model_id") or "claude-sonnet-4-5").strip(),
            default_thinking=str(ant_cfg.get("default_thinking") or "default").strip(),
            executable_path=None,
            resolution_reason=f"auto:anthropic_configured({ant_src})",
        )

    gem_secret, gem_src = resolve_provider_credential("gemini", config=cfg, env=eff_env)
    if gem_secret:
        gem_cfg = providers_cfg.get("gemini") if isinstance(providers_cfg.get("gemini"), Mapping) else {}
        batch_cfg = cfg.get("batch") if isinstance(cfg.get("batch"), Mapping) else {}
        return ResolvedProvider(
            provider_id="gemini",
            backend_alias="gemini",
            lane="api",
            preset_id=None,
            base_url=str(gem_cfg.get("base_url") or GEMINI_API_BASE_URL).strip(),
            model_id=str(
                gem_cfg.get("model_id")
                or batch_cfg.get("gemini_compiler_model")
                or "gemini-2.5-flash"
            ).strip(),
            default_thinking=str(gem_cfg.get("default_thinking") or "default").strip(),
            executable_path=None,
            resolution_reason=f"auto:gemini_configured({gem_src})",
        )

    for preset_id in ("openrouter", "openai", "xai"):
        key_val, key_src = resolve_provider_credential(
            "openai_compat",
            preset_id=preset_id,
            config=cfg,
            env=eff_env,
        )
        if key_val:
            slot_cfg = providers_cfg.get(preset_id) if isinstance(providers_cfg.get(preset_id), Mapping) else {}
            preset_meta = OPENAI_COMPAT_PRESETS[preset_id]
            return ResolvedProvider(
                provider_id="openai_compat",
                backend_alias=preset_id,
                lane="api",
                preset_id=preset_id,
                base_url=str(slot_cfg.get("base_url") or preset_meta["base_url"]).strip(),
                model_id=str(slot_cfg.get("model_id") or "").strip() or None,
                default_thinking=str(slot_cfg.get("default_thinking") or "default").strip(),
                executable_path=None,
                resolution_reason=f"auto:{preset_id}_configured({key_src})",
            )

    # Configured custom OpenAI-compatible base URL
    for slot_name in ("custom", "openai_compat"):
        slot_cfg = providers_cfg.get(slot_name) if isinstance(providers_cfg.get(slot_name), Mapping) else {}
        custom_url = str(slot_cfg.get("base_url") or "").strip()
        if custom_url:
            preset_choice = str(slot_cfg.get("preset") or "custom").strip() or "custom"
            return ResolvedProvider(
                provider_id="openai_compat",
                backend_alias=preset_choice,
                lane="api",
                preset_id=preset_choice,
                base_url=custom_url,
                model_id=str(slot_cfg.get("model_id") or "").strip() or None,
                default_thinking=str(slot_cfg.get("default_thinking") or "default").strip(),
                executable_path=None,
                resolution_reason=f"auto:custom_openai_compat_configured({slot_name})",
            )

    if probe_warm_colab:
        warm_url = _discover_warm_colab_url()
        if warm_url:
            return ResolvedProvider(
                provider_id="openai_compat",
                backend_alias="colab-supervisor",
                lane="api",
                preset_id="colab_supervisor",
                base_url=warm_url,
                model_id=None,
                default_thinking="default",
                executable_path=None,
                resolution_reason="auto:warm_colab_supervisor",
            )

    # Step 3b: Installed Lane 2 local CLIs (claude -> codex -> gemini)
    for cli_id in ("claude_cli", "codex_cli", "gemini_cli"):
        if clis[cli_id]["available"]:
            return ResolvedProvider(
                provider_id=cli_id,
                backend_alias=clis[cli_id]["backend_alias"],
                lane="cli",
                preset_id=None,
                base_url=None,
                model_id=None,
                default_thinking="default",
                executable_path=clis[cli_id]["executable_path"],
                resolution_reason=f"auto:local_{cli_id}_on_path",
            )

    # Step 4: Fail fast with HTTP 503 NO_LLM_COMPILER_CONFIGURED
    raise LLMProviderError(
        "NO_LLM_COMPILER_CONFIGURED",
        (
            "No LLM compiler provider is available. Configure HF_TOKEN (Hugging Face Inference Router), "
            "an API key for Anthropic/Gemini/OpenRouter/OpenAI/xAI, a custom OpenAI-compatible base_url, "
            "or install a supported local CLI (agy, claude, codex, gemini) on PATH."
        ),
        status_code=503,
        provider_id="auto",
        details={
            "checked_local_clis": [name for _, name, _ in _LOCAL_CLI_SPECS],
            "checked_api_providers": ["hf_router", "anthropic", "gemini", "openrouter", "openai", "xai", "custom"],
        },
    )


def resolve_provider(
    backend: str = "auto",
    *,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    probe_warm_colab: bool = False,
) -> ResolvedProvider:
    """Resolves `"auto"` or an explicit provider/preset into a concrete `ResolvedProvider`."""
    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)
    norm_provider, norm_preset = normalize_provider_spec(
        backend,
        preset=preset,
        base_url=base_url,
        model_id=model_id,
        config=cfg,
        env=eff_env,
    )

    if norm_provider == "auto":
        resolved = resolve_auto_provider(
            config=cfg,
            env=eff_env,
            probe_warm_colab=probe_warm_colab,
        )
        if base_url or model_id:
            return ResolvedProvider(
                provider_id=resolved.provider_id,
                backend_alias=resolved.backend_alias,
                lane=resolved.lane,
                preset_id=resolved.preset_id,
                base_url=base_url or resolved.base_url,
                model_id=model_id or resolved.model_id,
                default_thinking=resolved.default_thinking,
                executable_path=resolved.executable_path,
                resolution_reason=resolved.resolution_reason,
            )
        return resolved

    providers_cfg = (
        cfg.get("llm_providers", {}).get("providers", {})
        if isinstance(cfg.get("llm_providers"), Mapping)
        else {}
    )

    if norm_provider in ("agy_local", "claude_cli", "codex_cli", "gemini_cli"):
        clis = discover_local_clis(env=eff_env)
        cli_info = clis[norm_provider]
        return ResolvedProvider(
            provider_id=norm_provider,
            backend_alias=cli_info["backend_alias"],
            lane="cli",
            preset_id=None,
            base_url=None,
            model_id=model_id,
            default_thinking="default",
            executable_path=cli_info["executable_path"],
            resolution_reason=f"explicit:{norm_provider}",
        )

    if norm_provider == "hf_router":
        slot = providers_cfg.get("hf_router") if isinstance(providers_cfg.get("hf_router"), Mapping) else {}
        return ResolvedProvider(
            provider_id="hf_router",
            backend_alias="hf-router",
            lane="api",
            preset_id=None,
            base_url=str(base_url or slot.get("base_url") or HF_ROUTER_BASE_URL).strip(),
            model_id=str(model_id or slot.get("model_id") or HF_ROUTER_DEFAULT_MODEL).strip(),
            default_thinking=str(slot.get("default_thinking") or HF_ROUTER_DEFAULT_THINKING).strip(),
            executable_path=None,
            resolution_reason="explicit:hf_router",
        )

    if norm_provider == "anthropic":
        slot = providers_cfg.get("anthropic") if isinstance(providers_cfg.get("anthropic"), Mapping) else {}
        return ResolvedProvider(
            provider_id="anthropic",
            backend_alias="anthropic",
            lane="api",
            preset_id=None,
            base_url=str(base_url or slot.get("base_url") or ANTHROPIC_MESSAGES_URL).strip(),
            model_id=str(model_id or slot.get("model_id") or "claude-sonnet-4-5").strip(),
            default_thinking=str(slot.get("default_thinking") or "default").strip(),
            executable_path=None,
            resolution_reason="explicit:anthropic",
        )

    if norm_provider == "gemini":
        slot = providers_cfg.get("gemini") if isinstance(providers_cfg.get("gemini"), Mapping) else {}
        batch_cfg = cfg.get("batch") if isinstance(cfg.get("batch"), Mapping) else {}
        return ResolvedProvider(
            provider_id="gemini",
            backend_alias="gemini",
            lane="api",
            preset_id=None,
            base_url=str(base_url or slot.get("base_url") or GEMINI_API_BASE_URL).strip(),
            model_id=str(
                model_id
                or slot.get("model_id")
                or batch_cfg.get("gemini_compiler_model")
                or "gemini-2.5-flash"
            ).strip(),
            default_thinking=str(slot.get("default_thinking") or "default").strip(),
            executable_path=None,
            resolution_reason="explicit:gemini",
        )

    # openai_compat
    eff_preset = norm_preset or "custom"
    preset_meta = OPENAI_COMPAT_PRESETS.get(eff_preset, OPENAI_COMPAT_PRESETS["custom"])
    slot = providers_cfg.get(eff_preset) if isinstance(providers_cfg.get(eff_preset), Mapping) else {}
    compat_slot = (
        providers_cfg.get("openai_compat")
        if isinstance(providers_cfg.get("openai_compat"), Mapping)
        else {}
    )
    eff_base_url = (
        base_url
        or slot.get("base_url")
        or (compat_slot.get("base_url") if eff_preset == "custom" else None)
        or preset_meta.get("base_url")
    )
    if eff_preset == "colab_supervisor" and not eff_base_url and probe_warm_colab:
        eff_base_url = _discover_warm_colab_url()
    eff_model = model_id or slot.get("model_id") or (compat_slot.get("model_id") if eff_preset == "custom" else None)
    return ResolvedProvider(
        provider_id="openai_compat",
        backend_alias=eff_preset,
        lane="api",
        preset_id=eff_preset,
        base_url=str(eff_base_url).strip() if eff_base_url else None,
        model_id=str(eff_model).strip() if eff_model else None,
        default_thinking=str(slot.get("default_thinking") or "default").strip(),
        executable_path=None,
        resolution_reason=f"explicit:openai_compat:{eff_preset}",
    )


def get_llm_providers_status(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    refresh: bool = False,
) -> Dict[str, Any]:
    """Returns a complete, strictly redacted status snapshot of all Lane 1 & Lane 2 providers."""
    if refresh:
        clear_capability_cache()
    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)
    extra_secrets = collect_configured_secrets(config=cfg, env=eff_env)

    try:
        auto_resolved = resolve_auto_provider(config=cfg, env=eff_env)
        auto_status: Dict[str, Any] = {"ok": True, **auto_resolved.to_dict()}
    except LLMProviderError as exc:
        auto_status = exc.to_dict()

    lane1: Dict[str, Any] = {}
    for pid in ("hf_router", "anthropic", "gemini"):
        sec, src = resolve_provider_credential(pid, config=cfg, env=eff_env)
        lane1[pid] = {
            "provider_id": pid,
            "configured": bool(sec),
            "credential_source": src,
            "key_preview": mask_secret_preview(sec),
        }

    presets_status: Dict[str, Any] = {}
    for preset_id, meta in OPENAI_COMPAT_PRESETS.items():
        sec, src = resolve_provider_credential(
            "openai_compat",
            preset_id=preset_id,
            config=cfg,
            env=eff_env,
        )
        presets_status[preset_id] = {
            "preset_id": preset_id,
            "label": meta["label"],
            "base_url": meta["base_url"],
            "tier": meta["tier"],
            "requires_api_key": meta["requires_api_key"],
            "configured": bool(sec) if meta["requires_api_key"] else True,
            "credential_source": src,
            "key_preview": mask_secret_preview(sec),
        }

    lane1["openai_compat"] = {
        "provider_id": "openai_compat",
        "presets": presets_status,
    }

    lane2 = discover_local_clis(env=eff_env)

    llm_cfg = cfg.get("llm_providers") if isinstance(cfg.get("llm_providers"), Mapping) else {}
    lane2_conc = min(
        MAX_LANE2_CLI_CONCURRENCY,
        max(1, int(llm_cfg.get("lane2_cli_concurrency") or DEFAULT_LANE2_CLI_CONCURRENCY)),
    )
    lane1_conc = max(1, int(llm_cfg.get("lane1_api_concurrency") or DEFAULT_LANE1_API_CONCURRENCY))

    payload = {
        "ok": True,
        "auto_resolution": auto_status,
        "lane1_api": lane1,
        "lane2_cli": lane2,
        "concurrency": {
            "lane2_cli_max": lane2_conc,
            "lane2_cli_hard_ceiling": MAX_LANE2_CLI_CONCURRENCY,
            "lane1_api_max": lane1_conc,
            "local_gpu_max": DEFAULT_LOCAL_GPU_CONCURRENCY,
        },
        "capability_cache_ttl_sec": min(
            MAX_CAPABILITY_CACHE_TTL_SEC,
            max(1.0, float(llm_cfg.get("capability_cache_ttl_sec") or DEFAULT_CAPABILITY_CACHE_TTL_SEC)),
        ),
    }
    return redact_llm_payload(payload, extra_secrets=extra_secrets)


# ---------------------------------------------------------------------------
# POSIX Process-Group Teardown, CancellationToken & Isolated Scratch Dir
# ---------------------------------------------------------------------------


def _reap_pgid_nonblocking(pgid: int) -> None:
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return
    for target in (-pgid, pgid):
        for _ in range(16):
            try:
                reaped, _ = os.waitpid(target, os.WNOHANG)
                if reaped <= 0:
                    break
            except (ChildProcessError, OSError):
                break


def _is_pgid_alive(pgid: int) -> bool:
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return False
    _reap_pgid_nonblocking(pgid)
    try:
        os.killpg(pgid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False
    except OSError as exc:
        if exc.errno in (errno.ESRCH, errno.EPERM):
            return False
        return False


def _signal_pgid(pgid: int, sig: int) -> bool:
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return False
    try:
        if pgid == os.getpgrp():
            return False
    except OSError:
        pass
    _reap_pgid_nonblocking(pgid)
    try:
        os.killpg(pgid, sig)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # macOS returns EPERM when signaling a zombie session leader; reap and treat as gone.
        _reap_pgid_nonblocking(pgid)
        return False
    except OSError as exc:
        if exc.errno in (errno.ESRCH, errno.EPERM):
            _reap_pgid_nonblocking(pgid)
            return False
        raise


def terminate_process_group_cleanly(
    proc_or_pgid: Union[subprocess.Popen[Any], int],
    *,
    grace_sec: float = 3.0,
    reap_sec: float = 2.0,
) -> Dict[str, Any]:
    """
    Terminates a detached POSIX process group cleanly:
      os.killpg(pgid, SIGTERM) -> poll <= grace_sec (<= 3.0 s) ->
      os.killpg(pgid, SIGKILL) -> poll/reap <= reap_sec (<= 2.0 s).
    Refuses pgid <= 1 or current process group. Guarantees 0 orphan child/grandchild PIDs.
    """
    t0 = time.monotonic()
    proc: Optional[subprocess.Popen[Any]] = None
    if isinstance(proc_or_pgid, subprocess.Popen):
        proc = proc_or_pgid
        try:
            pgid = os.getpgid(int(proc.pid))
        except OSError:
            pgid = int(proc.pid)
    else:
        pgid = int(proc_or_pgid)

    try:
        self_pgid = os.getpgrp()
    except OSError:
        self_pgid = -1

    if pgid <= 1 or pgid == self_pgid:
        return {
            "pgid": pgid,
            "terminated": False,
            "escalated_sigkill": False,
            "elapsed_ms": 0.0,
        }

    eff_grace = min(3.0, max(0.05, float(grace_sec)))
    eff_reap = min(2.0, max(0.05, float(reap_sec)))
    escalated = False

    def _close_pipes() -> None:
        if proc is None:
            return
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass

    def _poll_proc() -> None:
        if proc is not None:
            try:
                proc.poll()
            except OSError:
                pass
        _reap_pgid_nonblocking(pgid)

    _poll_proc()
    if not _is_pgid_alive(pgid):
        _close_pipes()
        return {
            "pgid": pgid,
            "terminated": True,
            "escalated_sigkill": False,
            "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
        }

    _signal_pgid(pgid, signal.SIGTERM)
    term_deadline = time.monotonic() + eff_grace
    while time.monotonic() < term_deadline:
        _poll_proc()
        if not _is_pgid_alive(pgid):
            break
        time.sleep(0.05)

    if _is_pgid_alive(pgid):
        escalated = True
        _signal_pgid(pgid, signal.SIGKILL)
        kill_deadline = time.monotonic() + eff_reap
        while time.monotonic() < kill_deadline:
            _poll_proc()
            if not _is_pgid_alive(pgid):
                break
            time.sleep(0.05)

    if proc is not None:
        try:
            proc.wait(timeout=0.1)
        except Exception:
            pass
    _reap_pgid_nonblocking(pgid)
    _close_pipes()

    terminated = not _is_pgid_alive(pgid)
    return {
        "pgid": pgid,
        "terminated": terminated,
        "escalated_sigkill": escalated,
        "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }


class CancellationToken:
    """Thread-safe active cancellation token wiring instant HTTP socket aborts, PGID kills, and scratch cleanup."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._reason: Optional[str] = None
        self._abort_callbacks: List[Callable[[], None]] = []
        self._processes: List[Union[subprocess.Popen[Any], int]] = []
        self._scratch_dirs: List[Path] = []

    @property
    def reason(self) -> Optional[str]:
        with self._lock:
            return self._reason

    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(
        self,
        *,
        provider_id: Optional[str] = None,
        model_id: Optional[str] = None,
    ) -> None:
        if self._event.is_set():
            raise LLMProviderError(
                "LLM_REQUEST_CANCELLED",
                f"LLM compilation cancelled ({self.reason or 'operator_cancelled'}).",
                status_code=499,
                provider_id=provider_id,
                model_id=model_id,
                retryable=False,
            )

    def register_abort_callback(self, fn: Callable[[], None]) -> None:
        run_now = False
        with self._lock:
            if self._event.is_set():
                run_now = True
            elif fn not in self._abort_callbacks:
                self._abort_callbacks.append(fn)
        if run_now:
            try:
                fn()
            except Exception:
                pass

    def unregister_abort_callback(self, fn: Callable[[], None]) -> None:
        with self._lock:
            if fn in self._abort_callbacks:
                self._abort_callbacks.remove(fn)

    def register_process(self, proc_or_pgid: Union[subprocess.Popen[Any], int]) -> None:
        kill_now = False
        with self._lock:
            if self._event.is_set():
                kill_now = True
            elif proc_or_pgid not in self._processes:
                self._processes.append(proc_or_pgid)
        if kill_now:
            terminate_process_group_cleanly(proc_or_pgid)

    def unregister_process(self, proc_or_pgid: Union[subprocess.Popen[Any], int]) -> None:
        with self._lock:
            if proc_or_pgid in self._processes:
                self._processes.remove(proc_or_pgid)

    def register_scratch_dir(self, path: Union[Path, str]) -> None:
        p = Path(path).resolve()
        remove_now = False
        with self._lock:
            if self._event.is_set():
                remove_now = True
            elif p not in self._scratch_dirs:
                self._scratch_dirs.append(p)
        if remove_now:
            shutil.rmtree(p, ignore_errors=True)

    def unregister_scratch_dir(self, path: Union[Path, str]) -> None:
        p = Path(path).resolve()
        with self._lock:
            if p in self._scratch_dirs:
                self._scratch_dirs.remove(p)

    def cancel(self, reason: str = "operator_cancelled") -> Dict[str, Any]:
        with self._lock:
            already = self._event.is_set()
            if not already:
                self._reason = str(reason or "operator_cancelled")
                self._event.set()
            callbacks = list(self._abort_callbacks)
            procs = list(self._processes)
            scratches = list(self._scratch_dirs)
            self._abort_callbacks.clear()
            self._processes.clear()
            self._scratch_dirs.clear()

        aborted_callbacks = 0
        for cb in callbacks:
            try:
                cb()
                aborted_callbacks += 1
            except Exception:
                pass

        pgid_results: List[Dict[str, Any]] = []
        for proc_or_pgid in procs:
            try:
                pgid_results.append(terminate_process_group_cleanly(proc_or_pgid))
            except Exception:
                pass

        cleaned_scratches: List[str] = []
        for sdir in scratches:
            try:
                if sdir.exists():
                    shutil.rmtree(sdir, ignore_errors=True)
                    cleaned_scratches.append(str(sdir))
            except Exception:
                pass

        return {
            "cancelled": True,
            "already_cancelled": already,
            "reason": self._reason,
            "aborted_callbacks": aborted_callbacks,
            "process_groups": pgid_results,
            "cleaned_scratch_dirs": cleaned_scratches,
        }


class IsolatedScratchDir:
    """Context manager creating a 0o700 isolated scratch directory registered with CancellationToken."""

    def __init__(
        self,
        *,
        prefix: str = "platodoom_llm_",
        cancel_token: Optional[CancellationToken] = None,
    ) -> None:
        self._prefix = prefix
        self._cancel_token = cancel_token
        self.path: Optional[Path] = None

    def __enter__(self) -> Path:
        raw = tempfile.mkdtemp(prefix=self._prefix)
        self.path = Path(raw).resolve()
        try:
            os.chmod(self.path, 0o700)
        except OSError:
            pass
        if self._cancel_token is not None:
            self._cancel_token.register_scratch_dir(self.path)
            self._cancel_token.raise_if_cancelled()
        return self.path

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.path is not None:
            if self._cancel_token is not None:
                self._cancel_token.unregister_scratch_dir(self.path)
            shutil.rmtree(self.path, ignore_errors=True)


# ---------------------------------------------------------------------------
# Lane Concurrency Pools (8.0 GiB Host Protection)
# ---------------------------------------------------------------------------

_SEMAPHORE_LOCK = threading.Lock()
_LANE_SEMAPHORES: Dict[Tuple[str, int], threading.BoundedSemaphore] = {}


def get_lane_semaphore(
    lane_key: str,
    *,
    configured_limit: Optional[int] = None,
) -> threading.BoundedSemaphore:
    """Returns a bounded semaphore protecting host RAM and local GPU lanes."""
    if lane_key == "cli":
        raw = DEFAULT_LANE2_CLI_CONCURRENCY if configured_limit is None else int(configured_limit)
        limit = min(MAX_LANE2_CLI_CONCURRENCY, max(1, raw))
    elif lane_key == "local_gpu":
        raw = DEFAULT_LOCAL_GPU_CONCURRENCY if configured_limit is None else int(configured_limit)
        limit = max(1, raw)
    else:
        raw = DEFAULT_LANE1_API_CONCURRENCY if configured_limit is None else int(configured_limit)
        limit = max(1, raw)

    key = (lane_key, limit)
    with _SEMAPHORE_LOCK:
        sem = _LANE_SEMAPHORES.get(key)
        if sem is None:
            sem = threading.BoundedSemaphore(limit)
            _LANE_SEMAPHORES[key] = sem
        return sem


# ---------------------------------------------------------------------------
# Pure-Stdlib HTTP Transport (Bounded Connect, Unbounded LLM Read, SSE & Cancel)
# ---------------------------------------------------------------------------


def _merge_sse_chunks(
    chunks: List[Dict[str, Any]],
    *,
    provider_kind: str,
) -> Dict[str, Any]:
    """Folds parsed SSE event objects into a canonical non-streaming response dict."""
    if provider_kind == "anthropic":
        content_blocks: Dict[int, Dict[str, Any]] = {}
        stop_reason: Optional[str] = None
        usage: Dict[str, Any] = {}
        for chunk in chunks:
            ctype = chunk.get("type")
            if ctype == "message_start":
                msg = chunk.get("message") or {}
                if isinstance(msg.get("usage"), dict):
                    usage.update(msg["usage"])
            elif ctype == "content_block_start":
                idx = int(chunk.get("index", len(content_blocks)))
                content_blocks[idx] = copy.deepcopy(chunk.get("content_block") or {})
            elif ctype == "content_block_delta":
                idx = int(chunk.get("index", 0))
                blk = content_blocks.setdefault(idx, {"type": "text", "text": ""})
                delta = chunk.get("delta") or {}
                dtype = delta.get("type")
                if dtype == "text_delta":
                    blk["text"] = str(blk.get("text") or "") + str(delta.get("text") or "")
                elif dtype == "thinking_delta":
                    blk["thinking"] = str(blk.get("thinking") or "") + str(delta.get("thinking") or "")
                elif dtype == "signature_delta":
                    blk["signature"] = str(blk.get("signature") or "") + str(delta.get("signature") or "")
                elif dtype == "input_json_delta":
                    blk["_partial_json"] = str(blk.get("_partial_json") or "") + str(delta.get("partial_json") or "")
            elif ctype == "message_delta":
                delta = chunk.get("delta") or {}
                if delta.get("stop_reason"):
                    stop_reason = str(delta["stop_reason"])
                if isinstance(chunk.get("usage"), dict):
                    usage.update(chunk["usage"])
        ordered_blocks: List[Dict[str, Any]] = []
        for idx in sorted(content_blocks.keys()):
            blk = content_blocks[idx]
            if "_partial_json" in blk:
                try:
                    blk["input"] = json.loads(blk.pop("_partial_json"))
                except Exception:
                    blk.pop("_partial_json", None)
            ordered_blocks.append(blk)
        return {
            "type": "message",
            "content": ordered_blocks,
            "stop_reason": stop_reason,
            "usage": usage,
        }

    if provider_kind == "gemini":
        merged_parts: List[Dict[str, Any]] = []
        finish_reason: Optional[str] = None
        usage = {}
        for chunk in chunks:
            cands = chunk.get("candidates") or []
            if cands and isinstance(cands[0], dict):
                cand = cands[0]
                if cand.get("finishReason"):
                    finish_reason = str(cand["finishReason"])
                parts = (cand.get("content") or {}).get("parts") or []
                for p in parts:
                    if isinstance(p, dict):
                        merged_parts.append(copy.deepcopy(p))
            if isinstance(chunk.get("usageMetadata"), dict):
                usage.update(chunk["usageMetadata"])
        return {
            "candidates": [
                {
                    "content": {"role": "model", "parts": merged_parts},
                    "finishReason": finish_reason,
                }
            ],
            "usageMetadata": usage,
        }

    # OpenAI Responses SSE format
    if any(str(c.get("type") or "").startswith("response.") for c in chunks):
        for chunk in reversed(chunks):
            if chunk.get("type") == "response.completed" and isinstance(chunk.get("response"), dict):
                return copy.deepcopy(chunk["response"])
        # Fallback accumulation
        text_parts: List[str] = []
        reasoning_parts: List[str] = []
        for chunk in chunks:
            ctype = str(chunk.get("type") or "")
            if ctype == "response.output_text.delta":
                text_parts.append(str(chunk.get("delta") or ""))
            elif ctype in ("response.reasoning_summary_text.delta", "response.reasoning_text.delta"):
                reasoning_parts.append(str(chunk.get("delta") or ""))
        output: List[Dict[str, Any]] = []
        if reasoning_parts:
            output.append({"type": "reasoning", "summary": [{"type": "summary_text", "text": "".join(reasoning_parts)}]})
        output.append({"type": "message", "content": [{"type": "output_text", "text": "".join(text_parts)}]})
        return {"output": output, "status": "completed"}

    # Standard OpenAI-compatible / HF Router Chat Completions SSE
    content_parts: List[str] = []
    reasoning_parts: List[str] = []
    reasoning_content_parts: List[str] = []
    reasoning_details: List[Any] = []
    tool_calls_by_idx: Dict[int, Dict[str, Any]] = {}
    finish_reason = None
    usage = {}

    for chunk in chunks:
        if isinstance(chunk.get("usage"), dict):
            usage.update(chunk["usage"])
        choices = chunk.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            continue
        choice = choices[0]
        if choice.get("finish_reason") is not None:
            finish_reason = choice.get("finish_reason")
        delta = choice.get("delta") or choice.get("message") or {}
        if not isinstance(delta, dict):
            continue
        if isinstance(delta.get("content"), str):
            content_parts.append(delta["content"])
        if isinstance(delta.get("reasoning"), str):
            reasoning_parts.append(delta["reasoning"])
        if isinstance(delta.get("reasoning_content"), str):
            reasoning_content_parts.append(delta["reasoning_content"])
        if isinstance(delta.get("reasoning_details"), list):
            reasoning_details.extend(copy.deepcopy(delta["reasoning_details"]))
        elif isinstance(delta.get("reasoning_details"), str):
            reasoning_details.append(delta["reasoning_details"])
        if isinstance(delta.get("tool_calls"), list):
            for tc in delta["tool_calls"]:
                if not isinstance(tc, dict):
                    continue
                idx = int(tc.get("index", len(tool_calls_by_idx)))
                slot = tool_calls_by_idx.setdefault(
                    idx,
                    {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                )
                if tc.get("id"):
                    slot["id"] = str(tc["id"])
                if tc.get("type"):
                    slot["type"] = str(tc["type"])
                fn = tc.get("function") or {}
                if isinstance(fn, dict):
                    if fn.get("name"):
                        slot["function"]["name"] += str(fn["name"])
                    if fn.get("arguments"):
                        slot["function"]["arguments"] += str(fn["arguments"])

    msg: Dict[str, Any] = {"role": "assistant", "content": "".join(content_parts)}
    if reasoning_parts:
        msg["reasoning"] = "".join(reasoning_parts)
    if reasoning_content_parts:
        msg["reasoning_content"] = "".join(reasoning_content_parts)
    if reasoning_details:
        msg["reasoning_details"] = reasoning_details
    if tool_calls_by_idx:
        msg["tool_calls"] = [tool_calls_by_idx[i] for i in sorted(tool_calls_by_idx.keys())]

    return {
        "choices": [{"index": 0, "message": msg, "finish_reason": finish_reason}],
        "usage": usage,
    }


def _stdlib_http_request(
    method: str,
    url: str,
    *,
    headers: Optional[Mapping[str, str]] = None,
    json_body: Optional[Any] = None,
    connect_timeout_sec: float = CONNECT_TIMEOUT_SEC,
    read_timeout_sec: Optional[float] = None,
    cancel_token: Optional[CancellationToken] = None,
    provider_id: Optional[str] = None,
    model_id: Optional[str] = None,
    provider_kind: str = "openai_compat",
    thinking_sent: bool = False,
    extra_secrets: Sequence[str] = (),
) -> Tuple[int, Dict[str, str], Any]:
    """
    Pure-stdlib `http.client` transport enforcing:
      - Bounded TCP/TLS connect timeout (`connect_timeout_sec`, default 10.0 s)
      - Optional unbounded read timeout (`read_timeout_sec=None` for LLM calls)
      - Instant socket abort on `CancellationToken.cancel()`
      - Line-by-line SSE parsing with per-chunk HTTP 200 in-body error inspection
    """
    if cancel_token is not None:
        cancel_token.raise_if_cancelled(provider_id=provider_id, model_id=model_id)

    parsed = urllib.parse.urlsplit(url)
    scheme = (parsed.scheme or "https").lower()
    host = parsed.hostname
    if not host:
        raise LLMProviderError(
            "PROVIDER_TRANSPORT_ERROR",
            f"Invalid URL '{scrub_secrets_text(url, extra_secrets=extra_secrets)}': missing hostname.",
            status_code=400,
            provider_id=provider_id,
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
    port = parsed.port or (443 if scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    body_bytes: Optional[bytes] = None
    req_headers: Dict[str, str] = {"Accept": "application/json"}
    if headers:
        for k, v in headers.items():
            req_headers[str(k)] = str(v)
    if json_body is not None:
        body_bytes = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
        req_headers["Content-Length"] = str(len(body_bytes))

    if scheme == "https":
        ctx = ssl.create_default_context()
        conn: http.client.HTTPConnection = http.client.HTTPSConnection(
            host,
            port,
            timeout=float(connect_timeout_sec),
            context=ctx,
        )
    else:
        conn = http.client.HTTPConnection(host, port, timeout=float(connect_timeout_sec))

    abort_lock = threading.Lock()
    closed_flag = {"closed": False}
    tracked_sockets: List[Any] = []
    tracked_resp: List[Any] = []

    def _track_sock(sock_obj: Any) -> None:
        if sock_obj is None:
            return
        with abort_lock:
            if sock_obj not in tracked_sockets:
                tracked_sockets.append(sock_obj)
            already_closed = closed_flag["closed"]
        if already_closed:
            try:
                sock_obj.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock_obj.close()
            except OSError:
                pass

    def _abort_socket() -> None:
        with abort_lock:
            if closed_flag["closed"]:
                return
            closed_flag["closed"] = True
            socks = list(tracked_sockets)
            if conn.sock is not None and conn.sock not in socks:
                socks.append(conn.sock)
            for r in tracked_resp:
                fp = getattr(r, "fp", None)
                raw_fp = getattr(fp, "raw", None)
                rs = getattr(raw_fp, "_sock", None)
                if rs is not None and rs not in socks:
                    socks.append(rs)
        for sock in socks:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        for r in list(tracked_resp):
            try:
                r.close()
            except Exception:
                pass
        try:
            conn.close()
        except Exception:
            pass

    if cancel_token is not None:
        cancel_token.register_abort_callback(_abort_socket)

    try:
        conn.connect()
        _track_sock(conn.sock)
        if cancel_token is not None:
            cancel_token.raise_if_cancelled(provider_id=provider_id, model_id=model_id)

        # After TCP/TLS connect succeeds, apply explicit read_timeout_sec (None => unbounded LLM read)
        if conn.sock is not None:
            conn.sock.settimeout(read_timeout_sec)

        conn.request(method.upper(), path, body=body_bytes, headers=req_headers)
        resp = conn.getresponse()
        with abort_lock:
            tracked_resp.append(resp)
        fp = getattr(resp, "fp", None)
        raw_fp = getattr(fp, "raw", None)
        _track_sock(getattr(raw_fp, "_sock", None))
        if cancel_token is not None:
            cancel_token.raise_if_cancelled(provider_id=provider_id, model_id=model_id)
        status = int(resp.status)
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        content_type = resp_headers.get("content-type", "").lower()

        if "text/event-stream" in content_type:
            sse_chunks: List[Dict[str, Any]] = []
            data_lines: List[str] = []
            while True:
                if cancel_token is not None:
                    cancel_token.raise_if_cancelled(provider_id=provider_id, model_id=model_id)
                raw_line = resp.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if not line:
                    if data_lines:
                        joined = "\n".join(data_lines).strip()
                        data_lines.clear()
                        if joined and joined != "[DONE]":
                            try:
                                parsed_chunk = json.loads(joined)
                            except json.JSONDecodeError:
                                continue
                            if isinstance(parsed_chunk, dict):
                                inspect_http200_and_sse_errors(
                                    parsed_chunk,
                                    provider_id=provider_id,
                                    model_id=model_id,
                                    thinking_sent=thinking_sent,
                                    extra_secrets=extra_secrets,
                                )
                                sse_chunks.append(parsed_chunk)
                    continue
                if line.startswith(":"):
                    continue
                if line.startswith("data:"):
                    payload_part = line[5:].lstrip(" ")
                    if payload_part == "[DONE]":
                        data_lines.clear()
                        break
                    data_lines.append(payload_part)
            if data_lines:
                joined = "\n".join(data_lines).strip()
                if joined and joined != "[DONE]":
                    try:
                        parsed_chunk = json.loads(joined)
                        if isinstance(parsed_chunk, dict):
                            inspect_http200_and_sse_errors(
                                parsed_chunk,
                                provider_id=provider_id,
                                model_id=model_id,
                                thinking_sent=thinking_sent,
                                extra_secrets=extra_secrets,
                            )
                            sse_chunks.append(parsed_chunk)
                    except json.JSONDecodeError:
                        pass
            merged = _merge_sse_chunks(sse_chunks, provider_kind=provider_kind)
            return status, resp_headers, merged

        raw_body = resp.read()
        text_body = raw_body.decode("utf-8", errors="replace")
        if not text_body.strip():
            return status, resp_headers, {}
        try:
            parsed_body = json.loads(text_body)
        except json.JSONDecodeError:
            parsed_body = {"_raw_text": text_body}
        return status, resp_headers, parsed_body

    except LLMProviderError:
        raise
    except (OSError, http.client.HTTPException, ssl.SSLError, TimeoutError) as exc:
        if cancel_token is not None and cancel_token.is_cancelled():
            raise LLMProviderError(
                "LLM_REQUEST_CANCELLED",
                f"HTTP request aborted due to cancellation ({cancel_token.reason or 'operator_cancelled'}).",
                status_code=499,
                provider_id=provider_id,
                model_id=model_id,
                retryable=False,
                extra_secrets=extra_secrets,
            ) from exc
        raise LLMProviderError(
            "PROVIDER_TRANSPORT_ERROR",
            f"HTTP transport error calling {scrub_secrets_text(url, extra_secrets=extra_secrets)}: {exc}",
            status_code=503,
            provider_id=provider_id,
            model_id=model_id,
            retryable=True,
            extra_secrets=extra_secrets,
        ) from exc
    finally:
        if cancel_token is not None:
            cancel_token.unregister_abort_callback(_abort_socket)
        _abort_socket()


# ---------------------------------------------------------------------------
# Capability Probing Cache & 3-Tier Live/Family/Manual Probers
# ---------------------------------------------------------------------------

_CAPABILITY_CACHE_LOCK = threading.Lock()
_CAPABILITY_CACHE: Dict[Tuple[str, str, str, str], Tuple[float, ModelCapabilityDescriptor]] = {}
_HF_CATALOG_CACHE: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
_AGY_MODELS_CACHE: Dict[str, Tuple[float, Dict[str, Dict[str, Any]]]] = {}


def clear_capability_cache() -> None:
    """Clears all cached capability descriptors, HF Router catalog entries, and agy model parses."""
    with _CAPABILITY_CACHE_LOCK:
        _CAPABILITY_CACHE.clear()
        _HF_CATALOG_CACHE.clear()
        _AGY_MODELS_CACHE.clear()


def parse_hf_model_id(model_id: str) -> Tuple[str, Optional[str], Optional[str]]:
    """
    Splits an HF Inference Router model spec into `(base_model_id, pinned_provider, routing_policy)`.
    Normalizes `:featherless` -> `featherless-ai` and `:fireworks` -> `fireworks-ai`.
    """
    raw = str(model_id or "").strip()
    if ":" not in raw:
        return raw, None, None
    base, suffix = raw.rsplit(":", 1)
    base = base.strip()
    suffix_clean = suffix.strip().lower()
    if not suffix_clean:
        return base, None, None
    if suffix_clean in ("fastest", "cheapest"):
        return base, None, suffix_clean
    normalized_provider = _HF_PROVIDER_ALIAS_MAP.get(suffix_clean, suffix_clean)
    return base, normalized_provider, None


def parse_agy_models_output(stdout: str) -> Dict[str, Dict[str, Any]]:
    """
    Parses `agy models` stdout (both real column-aligned CLI output with ANSI spinner preambles
    and tab-delimited fixtures), grouping effort-suffixed slugs under their base slug.
    """
    grouped: Dict[str, Dict[str, Any]] = {}
    cleaned_all = _ANSI_ESCAPE_RE.sub("", str(stdout or ""))
    for raw_line in cleaned_all.splitlines():
        segment = raw_line.split("\r")[-1].strip()
        if not segment:
            continue
        low = segment.lower()
        if "fetching available models" in low or segment[0] in "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏":
            continue
        parts = re.split(r"\t+|\s{2,}", segment, maxsplit=1)
        slug = parts[0].strip()
        display = parts[1].strip() if len(parts) > 1 else slug
        if not slug or " " in slug:
            continue
        m = _AGY_EFFORT_SUFFIX_RE.match(slug)
        if m:
            base = m.group("base")
            effort = m.group("effort").lower()
            entry = grouped.setdefault(
                base,
                {
                    "base_slug": base,
                    "display_name": re.sub(r"\s*\([^)]+\)\s*$", "", display).strip() or base,
                    "effort_slugs": {},
                    "standalone": False,
                    "all_slugs": [],
                },
            )
            entry["effort_slugs"][effort] = slug
            if slug not in entry["all_slugs"]:
                entry["all_slugs"].append(slug)
        else:
            entry = grouped.setdefault(
                slug,
                {
                    "base_slug": slug,
                    "display_name": display,
                    "effort_slugs": {},
                    "standalone": True,
                    "all_slugs": [],
                },
            )
            entry["standalone"] = True
            if slug not in entry["all_slugs"]:
                entry["all_slugs"].append(slug)
    return grouped


def _call_probe_http(
    method: str,
    url: str,
    *,
    headers: Optional[Mapping[str, str]] = None,
    json_body: Optional[Any] = None,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    provider_id: Optional[str] = None,
    model_id: Optional[str] = None,
    timeout_sec: float = PROBE_TIMEOUT_SEC,
    extra_secrets: Sequence[str] = (),
) -> Tuple[int, Dict[str, str], Any]:
    if transport_fn is not None:
        return transport_fn(
            method,
            url,
            headers=dict(headers or {}),
            json_body=json_body,
            timeout_sec=timeout_sec,
            cancel_token=cancel_token,
        )
    return _stdlib_http_request(
        method,
        url,
        headers=headers,
        json_body=json_body,
        connect_timeout_sec=min(CONNECT_TIMEOUT_SEC, timeout_sec),
        read_timeout_sec=timeout_sec,
        cancel_token=cancel_token,
        provider_id=provider_id,
        model_id=model_id,
        extra_secrets=extra_secrets,
    )


def _extract_hf_supported_efforts(
    base_model_id: str,
    entry: Mapping[str, Any],
    eligible_providers: Sequence[Mapping[str, Any]],
) -> Tuple[bool, str, bool, Tuple[str, ...], Optional[str], str, Tuple[str, ...]]:
    """Computes HF Router thinking metadata and strictly ONE wire control."""
    merged_params: List[str] = []
    for p in eligible_providers:
        for param in p.get("supported_parameters") or ():
            ps = str(param).strip()
            if ps and ps not in merged_params:
                merged_params.append(ps)
    for param in entry.get("supported_parameters") or ():
        ps = str(param).strip()
        if ps and ps not in merged_params:
            merged_params.append(ps)

    explicit_efforts: Optional[List[str]] = None
    mandatory_flag: Optional[bool] = None
    supports_reasoning_flag = bool(entry.get("supports_reasoning"))

    for source in (*eligible_providers, entry):
        if source.get("supports_reasoning") is True:
            supports_reasoning_flag = True
        if source.get("mandatory_reasoning") is True:
            mandatory_flag = True
        reasoning_obj = source.get("reasoning")
        if isinstance(reasoning_obj, Mapping):
            if reasoning_obj.get("mandatory") is True:
                mandatory_flag = True
            for key in ("allowed_options", "supported_efforts", "efforts"):
                raw_opts = reasoning_obj.get(key)
                if isinstance(raw_opts, list) and raw_opts:
                    explicit_efforts = [str(x).strip().lower() for x in raw_opts if str(x).strip()]
                    break
        for key in ("supported_efforts", "reasoning_efforts", "allowed_reasoning_efforts", "reasoning_effort_levels"):
            raw_opts = source.get(key)
            if isinstance(raw_opts, list) and raw_opts:
                explicit_efforts = [str(x).strip().lower() for x in raw_opts if str(x).strip()]
                break
        if explicit_efforts is not None:
            break

    has_reasoning_effort_param = "reasoning_effort" in merged_params
    has_reasoning_param = "reasoning" in merged_params
    supports_thinking = (
        supports_reasoning_flag
        or has_reasoning_effort_param
        or has_reasoning_param
        or bool(explicit_efforts)
    )

    if not supports_thinking:
        return False, "none", False, (), None, "omit", tuple(merged_params)

    # Strictly ONE wire control (NEVER both, NEVER chat_template_kwargs)
    if has_reasoning_effort_param:
        wire_control = "reasoning_effort"
    elif has_reasoning_param:
        wire_control = "reasoning_object"
    else:
        wire_control = "reasoning_effort"

    base_lower = base_model_id.lower()
    if explicit_efforts is not None:
        efforts = tuple(explicit_efforts)
    elif base_lower.startswith("qwen/qwen4-"):
        # Verified live HF Router Qwen4 effort set: ["xhigh", "high", "low", "none"]
        efforts = ("xhigh", "high", "low", "none")
    else:
        efforts = ("low", "medium", "high") if mandatory_flag else ("low", "medium", "high", "none")

    if mandatory_flag is None:
        if any(tok in base_lower for tok in ("deepseek-r1", "/qwq-")):
            mandatory = True
        else:
            mandatory = not any(opt in ("none", "off") for opt in efforts)
    else:
        mandatory = bool(mandatory_flag)

    if base_lower.startswith("qwen/qwen4-"):
        default_effort: Optional[str] = "high"
    elif "medium" in efforts:
        default_effort = "medium"
    elif "high" in efforts:
        default_effort = "high"
    else:
        default_effort = efforts[0] if efforts else None

    return True, "effort", mandatory, efforts, default_effort, wire_control, tuple(merged_params)


def probe_hf_router_capabilities(
    model_id: str,
    *,
    api_key: Optional[str] = None,
    base_url: str = HF_ROUTER_BASE_URL,
    hub_api_base_url: str = HF_HUB_API_BASE_URL,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    refresh: bool = False,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 live HF Inference Router capability probe with :provider stripping & Hub fallback."""
    base_id, pinned_provider, routing_policy = parse_hf_model_id(model_id)
    if not base_id:
        raise LLMProviderError(
            "HF_ROUTER_MODEL_UNROUTABLE",
            "HF Router model_id must be a non-empty '<org>/<model>' string.",
            status_code=422,
            provider_id="hf_router",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )

    eff_ttl = min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec)))
    headers: Dict[str, str] = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    norm_base = base_url.rstrip("/")
    entry: Optional[Dict[str, Any]] = None
    probe_source = "hf_router:models_single"

    # Try cached catalog first ONLY when unpinned and not forcing single-model lookup
    catalog_data: Optional[List[Dict[str, Any]]] = None
    if not pinned_provider:
        now = time.time()
        with _CAPABILITY_CACHE_LOCK:
            cached_cat = _HF_CATALOG_CACHE.get(norm_base)
            if not refresh and cached_cat is not None and (now - cached_cat[0]) < eff_ttl:
                catalog_data = cached_cat[1]
        if catalog_data is None:
            cat_status, _, cat_body = _call_probe_http(
                "GET",
                f"{norm_base}/models",
                headers=headers,
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                provider_id="hf_router",
                model_id=model_id,
                extra_secrets=extra_secrets,
            )
            if cat_status in (401, 402, 403):
                raise LLMProviderError(
                    "PROVIDER_AUTH_ERROR",
                    f"HF Router authentication failed (HTTP {cat_status}).",
                    status_code=cat_status,
                    provider_id="hf_router",
                    model_id=model_id,
                    extra_secrets=extra_secrets,
                )
            if cat_status == 200 and isinstance(cat_body, Mapping) and isinstance(cat_body.get("data"), list):
                catalog_data = [x for x in cat_body["data"] if isinstance(x, dict)]
                with _CAPABILITY_CACHE_LOCK:
                    _HF_CATALOG_CACHE[norm_base] = (time.time(), catalog_data)
        if catalog_data:
            for item in catalog_data:
                if str(item.get("id") or "").strip() == base_id:
                    entry = item
                    probe_source = "hf_router:models_catalog"
                    break

    # Fall back to single-model GET /v1/models/{base_id} (also always used for pinned :provider)
    if entry is None:
        encoded_base = urllib.parse.quote(base_id, safe="/")
        single_url = f"{norm_base}/models/{encoded_base}"
        s_status, _, s_body = _call_probe_http(
            "GET",
            single_url,
            headers=headers,
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            provider_id="hf_router",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
        if s_status in (401, 402):
            raise LLMProviderError(
                "PROVIDER_AUTH_ERROR",
                f"HF Router authentication failed for '{base_id}' (HTTP {s_status}).",
                status_code=s_status,
                provider_id="hf_router",
                model_id=model_id,
                extra_secrets=extra_secrets,
            )
        if s_status == 403:
            raise LLMProviderError(
                "HF_MODEL_GATED_ACCESS_DENIED",
                f"HF Router access denied (gated model or missing permissions) for '{base_id}'.",
                status_code=403,
                provider_id="hf_router",
                model_id=model_id,
                extra_secrets=extra_secrets,
            )
        if s_status == 404 or not isinstance(s_body, Mapping) or "_raw_text" in s_body:
            raise LLMProviderError(
                "HF_ROUTER_MODEL_UNROUTABLE",
                f"HF Router model '{base_id}' is not routable (HTTP {s_status}).",
                status_code=422,
                provider_id="hf_router",
                model_id=model_id,
                details={"base_model_id": base_id, "http_status": s_status},
                extra_secrets=extra_secrets,
            )
        if s_status != 200:
            raise LLMProviderError(
                "PROVIDER_TRANSPORT_ERROR",
                f"HF Router probe failed for '{base_id}' with HTTP {s_status}.",
                status_code=503,
                provider_id="hf_router",
                model_id=model_id,
                retryable=True,
                extra_secrets=extra_secrets,
            )
        entry = dict(s_body)
        probe_source = "hf_router:models_single"

    raw_providers = entry.get("providers")
    if not isinstance(raw_providers, list) or len(raw_providers) == 0:
        raise LLMProviderError(
            "HF_ROUTER_MODEL_UNROUTABLE",
            f"HF Router model '{base_id}' has no Inference Providers attached (`providers: []`).",
            status_code=422,
            provider_id="hf_router",
            model_id=model_id,
            details={"base_model_id": base_id, "providers_count": 0},
            extra_secrets=extra_secrets,
        )

    live_providers = [
        dict(p)
        for p in raw_providers
        if isinstance(p, Mapping) and str(p.get("status") or "").strip().lower() == "live"
    ]
    if not live_providers:
        raise LLMProviderError(
            "HF_ROUTER_MODEL_UNROUTABLE",
            f"HF Router model '{base_id}' has zero providers with status == 'live'.",
            status_code=422,
            provider_id="hf_router",
            model_id=model_id,
            details={
                "base_model_id": base_id,
                "provider_statuses": [
                    {"provider": p.get("provider"), "status": p.get("status")}
                    for p in raw_providers
                    if isinstance(p, Mapping)
                ],
            },
            extra_secrets=extra_secrets,
        )

    if pinned_provider:
        matched_live = [
            p
            for p in live_providers
            if str(p.get("provider") or "").strip().lower() == pinned_provider.lower()
        ]
        if not matched_live:
            raise LLMProviderError(
                "HF_ROUTER_PROVIDER_UNAVAILABLE",
                (
                    f"Pinned HF Inference Provider '{pinned_provider}' is unavailable or not live "
                    f"for '{base_id}'. Live providers: {[p.get('provider') for p in live_providers]}."
                ),
                status_code=503,
                provider_id="hf_router",
                model_id=model_id,
                details={
                    "base_model_id": base_id,
                    "pinned_provider": pinned_provider,
                    "live_providers": [p.get("provider") for p in live_providers],
                },
                extra_secrets=extra_secrets,
            )
        eligible_providers = matched_live
    else:
        eligible_providers = live_providers

    # Resolve vision modality & gated status; fall back to HF Hub /api/models/{base_id} when input_modalities absent
    arch = entry.get("architecture") if isinstance(entry.get("architecture"), Mapping) else {}
    input_modalities = arch.get("input_modalities")
    pipeline_tag: Optional[str] = str(entry.get("pipeline_tag") or "").strip() or None
    gated: Optional[bool] = bool(entry["gated"]) if "gated" in entry and entry["gated"] is not None else None
    supports_vision: Optional[bool] = None

    if isinstance(input_modalities, list) and len(input_modalities) > 0:
        supports_vision = any(str(m).strip().lower() in ("image", "vision", "video") for m in input_modalities)
    else:
        encoded_hub = urllib.parse.quote(base_id, safe="/")
        hub_url = f"{hub_api_base_url.rstrip('/')}/{encoded_hub}"
        h_status, _, h_body = _call_probe_http(
            "GET",
            hub_url,
            headers=headers,
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            provider_id="hf_router",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
        if h_status == 200 and isinstance(h_body, Mapping):
            probe_source = f"{probe_source}+hf_hub"
            raw_ptag = str(h_body.get("pipeline_tag") or "").strip().lower()
            if raw_ptag:
                pipeline_tag = raw_ptag
            raw_gated = h_body.get("gated")
            if raw_gated is not None:
                gated = bool(raw_gated)
            if pipeline_tag:
                if pipeline_tag in _HF_VISION_PIPELINE_TAGS:
                    supports_vision = True
                elif pipeline_tag in ("text-generation", "text2text-generation", "conversational"):
                    supports_vision = False

    # Resolve tool calling support
    tool_flags = [
        p.get("supports_tools")
        for p in eligible_providers
        if isinstance(p.get("supports_tools"), bool)
    ]
    merged_params_all = {
        str(param).strip().lower()
        for p in eligible_providers
        for param in (p.get("supported_parameters") or ())
    }
    if any(tool_flags) or "tools" in merged_params_all or "tool_choice" in merged_params_all:
        supports_tools: Optional[bool] = True
    elif tool_flags and all(flag is False for flag in tool_flags):
        supports_tools = False
    else:
        supports_tools = None

    # Heterogeneous max_completion_tokens ceiling
    token_caps: List[int] = []
    for p in eligible_providers:
        raw_cap = p.get("max_completion_tokens") or p.get("max_output_tokens")
        if isinstance(raw_cap, int) and not isinstance(raw_cap, bool) and raw_cap > 0:
            token_caps.append(raw_cap)
    max_completion_tokens: Optional[int] = min(token_caps) if token_caps else None

    (
        supports_thinking,
        control_kind,
        mandatory,
        supported_efforts,
        default_effort,
        wire_control,
        supported_parameters,
    ) = _extract_hf_supported_efforts(base_id, entry, eligible_providers)

    return ModelCapabilityDescriptor(
        provider_id="hf_router",
        preset_id=None,
        model_id=model_id,
        base_model_id=base_id,
        pinned_provider=pinned_provider,
        routing_policy=routing_policy,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind=control_kind,
        mandatory=mandatory,
        supported_efforts=supported_efforts,
        default_effort=default_effort,
        wire_control=wire_control,
        supported_parameters=supported_parameters,
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=max_completion_tokens,
        gated=gated,
        pipeline_tag=pipeline_tag,
        live_providers=tuple(eligible_providers),
        probed_at=time.time(),
        ttl_sec=eff_ttl,
        raw_probe_source=probe_source,
    )


def probe_openrouter_capabilities(
    model_id: str,
    *,
    api_key: Optional[str] = None,
    base_url: str = "https://openrouter.ai/api/v1",
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 OpenRouter capability probe (`GET /api/v1/models`)."""
    headers: Dict[str, str] = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    status, _, body = _call_probe_http(
        "GET",
        f"{base_url.rstrip('/')}/models",
        headers=headers,
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    entry: Optional[Dict[str, Any]] = None
    if status == 200 and isinstance(body, Mapping) and isinstance(body.get("data"), list):
        for item in body["data"]:
            if isinstance(item, Mapping) and str(item.get("id") or "").strip() == model_id:
                entry = dict(item)
                break
    if entry is None:
        return ModelCapabilityDescriptor(
            provider_id="openai_compat",
            preset_id="openrouter",
            model_id=model_id,
            base_model_id=model_id,
            pinned_provider=None,
            routing_policy=None,
            tier=1,
            supports_thinking=False,
            control_kind="none",
            mandatory=False,
            supported_efforts=(),
            default_effort=None,
            wire_control="omit",
            supported_parameters=(),
            supports_vision=None,
            supports_tools=None,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
            raw_probe_source="openrouter:not_found",
        )

    params = tuple(str(p) for p in (entry.get("supported_parameters") or ()) if str(p))
    params_lower = {p.lower() for p in params}
    reasoning_cfg = entry.get("reasoning")
    supports_thinking = bool(
        "reasoning" in params_lower
        or "include_reasoning" in params_lower
        or (isinstance(reasoning_cfg, bool) and reasoning_cfg)
        or (isinstance(reasoning_cfg, Mapping) and reasoning_cfg.get("supported", True))
    )
    mandatory = bool(isinstance(reasoning_cfg, Mapping) and reasoning_cfg.get("mandatory"))
    efforts: Tuple[str, ...] = ()
    if supports_thinking:
        if isinstance(reasoning_cfg, Mapping) and isinstance(reasoning_cfg.get("efforts"), list):
            efforts = tuple(str(x).lower() for x in reasoning_cfg["efforts"])
        else:
            efforts = ("minimal", "low", "medium", "high", "xhigh")

    arch = entry.get("architecture") if isinstance(entry.get("architecture"), Mapping) else {}
    in_mods = arch.get("input_modalities") or []
    supports_vision: Optional[bool] = (
        any(str(m).lower() in ("image", "vision") for m in in_mods) if isinstance(in_mods, list) and in_mods else None
    )
    supports_tools: Optional[bool] = ("tools" in params_lower) if params else None
    top_prov = entry.get("top_provider") if isinstance(entry.get("top_provider"), Mapping) else {}
    max_comp = top_prov.get("max_completion_tokens") or entry.get("max_completion_tokens")
    max_comp_int = int(max_comp) if isinstance(max_comp, int) and max_comp > 0 else None

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="openrouter",
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind="effort" if supports_thinking else "none",
        mandatory=mandatory,
        supported_efforts=efforts,
        default_effort="medium" if "medium" in efforts else (efforts[0] if efforts else None),
        wire_control="reasoning_object" if supports_thinking else "omit",
        supported_parameters=params,
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=max_comp_int,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="openrouter:models",
    )


def probe_anthropic_capabilities(
    model_id: str,
    *,
    api_key: Optional[str] = None,
    models_url: str = ANTHROPIC_MODELS_URL,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 Direct Anthropic capability probe (`GET /v1/models/{id}`)."""
    headers: Dict[str, str] = {
        "anthropic-version": ANTHROPIC_API_VERSION,
        "Accept": "application/json",
    }
    if api_key:
        headers["x-api-key"] = api_key
    encoded = urllib.parse.quote(model_id, safe="")
    status, _, body = _call_probe_http(
        "GET",
        f"{models_url.rstrip('/')}/{encoded}",
        headers=headers,
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="anthropic",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    if status in (401, 402, 403):
        raise LLMProviderError(
            "PROVIDER_AUTH_ERROR",
            f"Anthropic authentication failed (HTTP {status}).",
            status_code=status,
            provider_id="anthropic",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
    data = body if (status == 200 and isinstance(body, Mapping)) else {}
    caps = data.get("capabilities") if isinstance(data.get("capabilities"), Mapping) else {}
    thinking = caps.get("thinking") if isinstance(caps.get("thinking"), Mapping) else {}
    effort = caps.get("effort") if isinstance(caps.get("effort"), Mapping) else {}
    types = thinking.get("types") if isinstance(thinking.get("types"), Mapping) else {}

    supports_thinking = bool(thinking.get("supported"))
    adaptive_supported = bool(
        (isinstance(types.get("adaptive"), Mapping) and types["adaptive"].get("supported"))
        or effort.get("supported")
    )
    enabled_supported = bool(
        isinstance(types.get("enabled"), Mapping) and types["enabled"].get("supported")
    )

    if supports_thinking and adaptive_supported:
        eff_levels: List[str] = []
        for lvl in ("low", "medium", "high", "xhigh", "max"):
            entry_lvl = effort.get(lvl)
            if isinstance(entry_lvl, Mapping) and entry_lvl.get("supported"):
                eff_levels.append(lvl)
            elif entry_lvl is True:
                eff_levels.append(lvl)
        if not eff_levels and isinstance(effort.get("levels"), list):
            eff_levels = [str(x).lower() for x in effort["levels"]]
        if not eff_levels:
            eff_levels = ["low", "medium", "high"]
        control_kind = "effort"
        wire_control = "anthropic_adaptive"
        supported_efforts = tuple(eff_levels)
        default_effort: Optional[str] = "high" if "high" in supported_efforts else supported_efforts[0]
    elif supports_thinking or enabled_supported:
        supports_thinking = True
        control_kind = "budget"
        wire_control = "anthropic_budget"
        supported_efforts = ("low", "medium", "high")
        default_effort = "medium"
    else:
        control_kind = "none"
        wire_control = "omit"
        supported_efforts = ()
        default_effort = None

    img_cap = caps.get("image_input")
    if isinstance(img_cap, Mapping):
        supports_vision: Optional[bool] = bool(img_cap.get("supported"))
    elif isinstance(img_cap, bool):
        supports_vision = img_cap
    else:
        supports_vision = True

    max_tokens_raw = data.get("max_tokens") or data.get("max_output_tokens")
    max_comp = int(max_tokens_raw) if isinstance(max_tokens_raw, int) and max_tokens_raw > 0 else None

    return ModelCapabilityDescriptor(
        provider_id="anthropic",
        preset_id=None,
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind=control_kind,
        mandatory=bool(thinking.get("mandatory")),
        supported_efforts=supported_efforts,
        default_effort=default_effort,
        wire_control=wire_control,
        supported_parameters=(),
        supports_vision=supports_vision,
        supports_tools=True,
        max_completion_tokens=max_comp,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="anthropic:models",
    )


def probe_xai_capabilities(
    model_id: str,
    *,
    api_key: Optional[str] = None,
    base_url: str = "https://api.x.ai/v1",
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 xAI / Grok capability probe (`GET /v1/models/{id}`)."""
    headers: Dict[str, str] = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    encoded = urllib.parse.quote(model_id, safe="")
    status, _, body = _call_probe_http(
        "GET",
        f"{base_url.rstrip('/')}/models/{encoded}",
        headers=headers,
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    if status in (401, 402, 403):
        raise LLMProviderError(
            "PROVIDER_AUTH_ERROR",
            f"xAI authentication failed (HTTP {status}).",
            status_code=status,
            provider_id="openai_compat",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
    data = body if (status == 200 and isinstance(body, Mapping)) else {}
    caps = data.get("capabilities") if isinstance(data.get("capabilities"), Mapping) else {}
    re_cap = caps.get("reasoning_effort")

    efforts: List[str] = []
    mandatory = False
    if isinstance(re_cap, list):
        efforts = [str(x).strip().lower() for x in re_cap if str(x).strip()]
    elif isinstance(re_cap, Mapping):
        mandatory = bool(re_cap.get("mandatory"))
        for k in ("allowed", "levels", "supported_efforts", "values"):
            if isinstance(re_cap.get(k), list):
                efforts = [str(x).strip().lower() for x in re_cap[k] if str(x).strip()]
                break
        if not efforts and re_cap.get("supported"):
            efforts = ["low", "high"]

    supports_thinking = len(efforts) > 0
    in_mods = data.get("input_modalities") or caps.get("input_modalities")
    supports_vision: Optional[bool] = (
        any(str(m).lower() in ("image", "vision") for m in in_mods) if isinstance(in_mods, list) and in_mods else None
    )
    supports_tools = caps.get("tools") if isinstance(caps.get("tools"), bool) else True

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="xai",
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind="effort" if supports_thinking else "none",
        mandatory=mandatory,
        supported_efforts=tuple(efforts),
        default_effort=efforts[0] if efforts else None,
        wire_control="reasoning_effort" if supports_thinking else "omit",
        supported_parameters=("reasoning_effort",) if supports_thinking else (),
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="xai:models",
    )


def _strip_v1_suffix(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    if stripped.endswith("/v1"):
        return stripped[:-3]
    return stripped


def probe_ollama_capabilities(
    model_id: str,
    *,
    base_url: str = "http://127.0.0.1:11434/v1",
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 Ollama capability probe (`POST /api/show`)."""
    root = _strip_v1_suffix(base_url)
    status, _, body = _call_probe_http(
        "POST",
        f"{root}/api/show",
        json_body={"name": model_id, "model": model_id},
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    data = body if (status == 200 and isinstance(body, Mapping)) else {}
    caps_list = [str(c).strip().lower() for c in (data.get("capabilities") or ()) if str(c).strip()]
    thinking_meta = data.get("thinking")

    supports_thinking = "thinking" in caps_list or bool(thinking_meta)
    supports_vision: Optional[bool] = ("vision" in caps_list) if caps_list else None
    supports_tools: Optional[bool] = ("tools" in caps_list) if caps_list else None
    mandatory = bool(isinstance(thinking_meta, Mapping) and thinking_meta.get("mandatory"))

    efforts: Tuple[str, ...] = ()
    control_kind = "none"
    if supports_thinking:
        if isinstance(thinking_meta, Mapping) and isinstance(thinking_meta.get("levels"), list):
            efforts = tuple(str(x).lower() for x in thinking_meta["levels"])
            control_kind = "effort"
        else:
            efforts = ("low", "medium", "high", "none") if not mandatory else ("low", "medium", "high")
            control_kind = "toggle"

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="ollama",
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind=control_kind,
        mandatory=mandatory,
        supported_efforts=efforts,
        default_effort="medium" if supports_thinking else None,
        wire_control="reasoning_effort" if supports_thinking else "omit",
        supported_parameters=("reasoning_effort",) if supports_thinking else (),
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="ollama:api_show",
    )


def probe_lmstudio_capabilities(
    model_id: str,
    *,
    base_url: str = "http://127.0.0.1:1234/v1",
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 LM Studio capability probe (`GET /api/v1/models`)."""
    root = _strip_v1_suffix(base_url)
    status, _, body = _call_probe_http(
        "GET",
        f"{root}/api/v1/models",
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    if status != 200:
        status, _, body = _call_probe_http(
            "GET",
            f"{base_url.rstrip('/')}/models",
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            provider_id="openai_compat",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )

    items: List[Mapping[str, Any]] = []
    if status == 200 and isinstance(body, Mapping):
        for key in ("models", "data"):
            if isinstance(body.get(key), list):
                items = [x for x in body[key] if isinstance(x, Mapping)]
                break
    elif status == 200 and isinstance(body, list):
        items = [x for x in body if isinstance(x, Mapping)]

    entry: Optional[Mapping[str, Any]] = None
    for item in items:
        cand_id = str(item.get("key") or item.get("id") or item.get("model_key") or "").strip()
        if cand_id == model_id:
            entry = item
            break

    reasoning = entry.get("reasoning") if (entry and isinstance(entry.get("reasoning"), Mapping)) else {}
    allowed_raw = reasoning.get("allowed_options") or []
    allowed = tuple(str(x).strip().lower() for x in allowed_raw if str(x).strip())
    supports_thinking = len(allowed) > 0
    mandatory = bool(reasoning.get("mandatory")) or (
        supports_thinking and not any(opt in ("off", "none") for opt in allowed)
    )
    caps = entry.get("capabilities") if (entry and isinstance(entry.get("capabilities"), Mapping)) else {}
    supports_vision = caps.get("vision") if isinstance(caps.get("vision"), bool) else None
    tools_val = caps.get("trained_for_tool_use")
    if tools_val is None:
        tools_val = caps.get("tools")
    supports_tools = tools_val if isinstance(tools_val, bool) else None

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="lmstudio",
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind="effort" if supports_thinking else "none",
        mandatory=mandatory,
        supported_efforts=allowed,
        default_effort=str(reasoning.get("default") or "").lower() or (allowed[0] if allowed else None),
        wire_control="reasoning_effort" if supports_thinking else "omit",
        supported_parameters=("reasoning_effort",) if supports_thinking else (),
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="lmstudio:api_v1_models",
    )


def probe_llamacpp_capabilities(
    model_id: str,
    *,
    base_url: str = "http://127.0.0.1:8080/v1",
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 llama.cpp capability probe (`GET /props`)."""
    root = _strip_v1_suffix(base_url)
    status, _, body = _call_probe_http(
        "GET",
        f"{root}/props",
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    data = body if (status == 200 and isinstance(body, Mapping)) else {}
    caps = data.get("chat_template_caps") if isinstance(data.get("chat_template_caps"), Mapping) else {}
    modalities = data.get("modalities") if isinstance(data.get("modalities"), Mapping) else {}
    rejected = {str(x).strip().lower() for x in (data.get("reasoning_effort_rejected") or ()) if str(x).strip()}
    raw_levels = [
        str(x).strip().lower()
        for x in (data.get("reasoning_effort_levels") or ())
        if str(x).strip() and str(x).strip().lower() not in rejected
    ]

    supports_thinking_cap = bool(caps.get("supports_thinking") or raw_levels)
    if raw_levels:
        control_kind = "effort"
        efforts = tuple(raw_levels)
    elif supports_thinking_cap:
        control_kind = "toggle"
        efforts = tuple(lvl for lvl in ("low", "medium", "high", "none") if lvl not in rejected)
    else:
        control_kind = "none"
        efforts = ()

    mandatory = supports_thinking_cap and ("none" in rejected or "off" in rejected)
    supports_vision = modalities.get("vision") if isinstance(modalities.get("vision"), bool) else None
    supports_tools = caps.get("supports_tools") if isinstance(caps.get("supports_tools"), bool) else None

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="llamacpp",
        model_id=model_id,
        base_model_id=model_id,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking_cap,
        control_kind=control_kind,
        mandatory=mandatory,
        supported_efforts=efforts,
        default_effort=efforts[0] if efforts else None,
        wire_control="reasoning_effort" if supports_thinking_cap else "omit",
        supported_parameters=("reasoning_effort",) if supports_thinking_cap else (),
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="llamacpp:props",
    )


def probe_colab_supervisor_capabilities(
    model_id: Optional[str] = None,
    *,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """Tier 1 Colab Supervisor capability probe (`GET /v1/models`, inspecting both `supports_enable_thinking` and `reasoning`)."""
    eff_url = base_url or _discover_warm_colab_url()
    if not eff_url:
        raise LLMProviderError(
            "PROVIDER_TRANSPORT_ERROR",
            "Warm Colab Supervisor endpoint is not configured or reachable.",
            status_code=503,
            provider_id="openai_compat",
            model_id=model_id,
            extra_secrets=extra_secrets,
        )
    headers: Dict[str, str] = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    status, _, body = _call_probe_http(
        "GET",
        f"{eff_url.rstrip('/')}/models",
        headers=headers,
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="openai_compat",
        model_id=model_id,
        extra_secrets=extra_secrets,
    )
    entry: Dict[str, Any] = {}
    if status == 200 and isinstance(body, Mapping) and isinstance(body.get("data"), list) and body["data"]:
        for item in body["data"]:
            if isinstance(item, Mapping):
                if not model_id or str(item.get("id") or "") == model_id:
                    entry = dict(item)
                    break
        if not entry and isinstance(body["data"][0], Mapping):
            entry = dict(body["data"][0])

    resolved_model = str(model_id or entry.get("id") or "qwen3.8-27b")
    supports_thinking = bool(entry.get("supports_enable_thinking") or entry.get("reasoning"))
    in_mods = entry.get("input_modalities") or []
    if isinstance(entry.get("vision"), bool):
        supports_vision: Optional[bool] = entry["vision"]
    elif isinstance(in_mods, list) and in_mods:
        supports_vision = any(str(m).lower() in ("image", "vision") for m in in_mods)
    else:
        supports_vision = None
    supports_tools = entry.get("supports_tools") if isinstance(entry.get("supports_tools"), bool) else True
    max_out = entry.get("max_output_tokens") or entry.get("max_completion_tokens")
    max_comp = int(max_out) if isinstance(max_out, int) and max_out > 0 else None

    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="colab_supervisor",
        model_id=resolved_model,
        base_model_id=resolved_model,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=supports_thinking,
        control_kind="effort" if supports_thinking else "none",
        mandatory=False,
        supported_efforts=("minimal", "low", "medium", "high", "xhigh", "max", "none") if supports_thinking else (),
        default_effort="high" if supports_thinking else None,
        wire_control="reasoning_effort" if supports_thinking else "omit",
        supported_parameters=("reasoning_effort",) if supports_thinking else (),
        supports_vision=supports_vision,
        supports_tools=supports_tools,
        max_completion_tokens=max_comp,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="colab_supervisor:v1_models",
    )


def probe_agy_cli_capabilities(
    model_id: Optional[str] = None,
    *,
    executable_path: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    refresh: bool = False,
) -> ModelCapabilityDescriptor:
    """Tier 1 local `agy` CLI capability probe via cached `agy models`."""
    eff_ttl = min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec)))
    exe = executable_path or discover_local_clis(env=env)["agy_local"]["executable_path"] or "agy"
    cache_key = str(exe)

    catalog: Optional[Dict[str, Dict[str, Any]]] = None
    now = time.time()
    with _CAPABILITY_CACHE_LOCK:
        cached = _AGY_MODELS_CACHE.get(cache_key)
        if not refresh and cached is not None and (now - cached[0]) < eff_ttl:
            catalog = cached[1]

    if catalog is None:
        stdout_text = ""
        try:
            if subprocess_fn is not None:
                res = subprocess_fn([exe, "models"], timeout=PROBE_TIMEOUT_SEC)
                stdout_text = res.stdout if hasattr(res, "stdout") else str(res)
            else:
                proc = subprocess.run(
                    [exe, "models"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=PROBE_TIMEOUT_SEC,
                    env=dict(env) if env is not None else None,
                    check=False,
                )
                stdout_text = proc.stdout or ""
        except Exception as exc:
            logger.debug("agy models probe failed: %s", exc)
            stdout_text = ""
        catalog = parse_agy_models_output(stdout_text)
        with _CAPABILITY_CACHE_LOCK:
            _AGY_MODELS_CACHE[cache_key] = (time.time(), catalog)

    req_model = str(model_id or "").strip()
    m = _AGY_EFFORT_SUFFIX_RE.match(req_model) if req_model else None
    base_candidate = m.group("base") if m else req_model

    matched: Optional[Dict[str, Any]] = None
    if base_candidate and base_candidate in catalog:
        matched = catalog[base_candidate]
    elif req_model and req_model in catalog:
        matched = catalog[req_model]

    if matched and matched.get("effort_slugs"):
        slug_map = dict(matched["effort_slugs"])
        ordered_efforts = tuple(e for e in ("low", "medium", "high", "xhigh", "max") if e in slug_map)
        return ModelCapabilityDescriptor(
            provider_id="agy_local",
            preset_id=None,
            model_id=req_model or matched["base_slug"],
            base_model_id=matched["base_slug"],
            pinned_provider=None,
            routing_policy=None,
            tier=1,
            supports_thinking=True,
            control_kind="effort",
            mandatory=False,
            supported_efforts=ordered_efforts,
            default_effort=None,
            wire_control="agy_model_suffix",
            supported_parameters=("model_suffix",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            agy_effort_slug_map=slug_map,
            ttl_sec=eff_ttl,
            raw_probe_source="agy:models",
        )

    if matched and matched.get("standalone"):
        return ModelCapabilityDescriptor(
            provider_id="agy_local",
            preset_id=None,
            model_id=req_model or matched["base_slug"],
            base_model_id=matched["base_slug"],
            pinned_provider=None,
            routing_policy=None,
            tier=1,
            supports_thinking=False,
            control_kind="none",
            mandatory=False,
            supported_efforts=(),
            default_effort=None,
            wire_control="omit",
            supported_parameters=(),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            agy_effort_slug_map={},
            ttl_sec=eff_ttl,
            raw_probe_source="agy:models_standalone",
        )

    # Non-suffixed / unprobed model passed directly to agy -> allow base --model + --effort (never suffix+effort!)
    if m:
        # Caller explicitly supplied an effort-suffixed model string not in catalog
        return ModelCapabilityDescriptor(
            provider_id="agy_local",
            preset_id=None,
            model_id=req_model,
            base_model_id=m.group("base"),
            pinned_provider=None,
            routing_policy=None,
            tier=1,
            supports_thinking=True,
            control_kind="effort",
            mandatory=False,
            supported_efforts=(m.group("effort").lower(),),
            default_effort=m.group("effort").lower(),
            wire_control="agy_model_suffix",
            supported_parameters=("model_suffix",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            agy_effort_slug_map={m.group("effort").lower(): req_model},
            ttl_sec=eff_ttl,
            raw_probe_source="agy:suffix_inferred",
        )

    return ModelCapabilityDescriptor(
        provider_id="agy_local",
        preset_id=None,
        model_id=req_model,
        base_model_id=req_model,
        pinned_provider=None,
        routing_policy=None,
        tier=1,
        supports_thinking=True,
        control_kind="effort",
        mandatory=False,
        supported_efforts=("low", "medium", "high", "xhigh"),
        default_effort=None,
        wire_control="agy_effort_flag",
        supported_parameters=("effort",),
        supports_vision=True,
        supports_tools=True,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        agy_effort_slug_map={},
        ttl_sec=eff_ttl,
        raw_probe_source="agy:effort_flag_default",
    )


def probe_gemini_capabilities(
    model_id: str,
    *,
    api_key: Optional[str] = None,
    base_url: str = GEMINI_API_BASE_URL,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    cancel_token: Optional[CancellationToken] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
    extra_secrets: Sequence[str] = (),
) -> ModelCapabilityDescriptor:
    """
    Tier 2 Direct Gemini partial probe (`GET /v1beta/models/{id}`) + versioned family rules:
      - Gemini 2.5* -> thinkingConfig.thinkingBudget (never thinkingLevel)
      - Gemini 3+ / 4+ -> thinkingConfig.thinkingLevel (never thinkingBudget)
      - Unknown pasted Gemini ID -> strictly "Model Default" (omit thinking params)
    """
    clean_id = str(model_id or "").strip()
    if clean_id.startswith("models/"):
        clean_id = clean_id[len("models/") :]

    headers: Dict[str, str] = {"Accept": "application/json"}
    if api_key:
        headers["x-goog-api-key"] = api_key

    encoded = urllib.parse.quote(clean_id, safe="")
    status, _, body = _call_probe_http(
        "GET",
        f"{base_url.rstrip('/')}/{encoded}",
        headers=headers,
        transport_fn=transport_fn,
        cancel_token=cancel_token,
        provider_id="gemini",
        model_id=clean_id,
        extra_secrets=extra_secrets,
    )
    if status in (401, 402, 403):
        raise LLMProviderError(
            "PROVIDER_AUTH_ERROR",
            f"Gemini authentication failed (HTTP {status}).",
            status_code=status,
            provider_id="gemini",
            model_id=clean_id,
            extra_secrets=extra_secrets,
        )

    data = body if (status == 200 and isinstance(body, Mapping)) else {}
    probed_thinking = data.get("thinking")
    out_limit = data.get("outputTokenLimit")
    max_comp = int(out_limit) if isinstance(out_limit, int) and out_limit > 0 else None

    low = clean_id.lower()
    is_25 = bool(re.match(r"^gemini-2\.5(?:-|$)", low))
    is_3plus = bool(re.match(r"^gemini-(?:[3-9]|\d{2,})(?:\.\d+)?(?:-|$)", low))
    is_known_non_thinking = bool(re.match(r"^gemini-(?:1\.0|1\.5|2\.0)(?:-|$)", low))

    if probed_thinking is False or is_known_non_thinking:
        return ModelCapabilityDescriptor(
            provider_id="gemini",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=False,
            control_kind="none",
            mandatory=False,
            supported_efforts=(),
            default_effort=None,
            wire_control="omit",
            supported_parameters=(),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=max_comp,
            gated=None,
            pipeline_tag=None,
            ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
            raw_probe_source="gemini:v1beta_models+family_non_thinking",
        )

    if is_25:
        mandatory = "pro" in low
        efforts = ("low", "medium", "high") if mandatory else ("off", "low", "medium", "high")
        return ModelCapabilityDescriptor(
            provider_id="gemini",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=True,
            control_kind="budget",
            mandatory=mandatory,
            supported_efforts=efforts,
            default_effort="medium",
            wire_control="gemini_thinking_budget",
            supported_parameters=("thinkingBudget",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=max_comp,
            gated=None,
            pipeline_tag=None,
            ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
            raw_probe_source="gemini:v1beta_models+family_2_5",
        )

    if is_3plus:
        mandatory = "pro" in low and "flash" not in low
        efforts = ("low", "medium", "high") if mandatory else ("minimal", "low", "medium", "high")
        return ModelCapabilityDescriptor(
            provider_id="gemini",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=True,
            control_kind="effort",
            mandatory=mandatory,
            supported_efforts=efforts,
            default_effort="medium",
            wire_control="gemini_thinking_level",
            supported_parameters=("thinkingLevel",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=max_comp,
            gated=None,
            pipeline_tag=None,
            ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
            raw_probe_source="gemini:v1beta_models+family_3plus",
        )

    # Unknown pasted Gemini model ID -> strictly "Model Default" (omit thinking params)
    return ModelCapabilityDescriptor(
        provider_id="gemini",
        preset_id=None,
        model_id=clean_id,
        base_model_id=clean_id,
        pinned_provider=None,
        routing_policy=None,
        tier=2,
        supports_thinking=False,
        control_kind="none",
        mandatory=False,
        supported_efforts=(),
        default_effort=None,
        wire_control="omit",
        supported_parameters=(),
        supports_vision=True,
        supports_tools=True,
        max_completion_tokens=max_comp,
        gated=None,
        pipeline_tag=None,
        ttl_sec=min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec))),
        raw_probe_source="gemini:unknown_id_default_omit",
    )


def resolve_openai_family_capabilities(
    model_id: str,
    *,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
) -> ModelCapabilityDescriptor:
    """
    Tier 2 Direct OpenAI versioned family rules:
      - o1* / o3* / o4* -> mandatory reasoning_effort (low/medium/high), max_completion_tokens,
        omit temperature/top_p/logprobs, /v1/responses for reasoning+tools
      - gpt-5* -> reasoning_effort, max_completion_tokens, omit sampling params when thinking active
      - Unknown pasted OpenAI model ID -> strictly "Model Default" (omit thinking params)
    """
    clean_id = str(model_id or "").strip()
    low = clean_id.lower()
    eff_ttl = min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec)))

    if re.match(r"^o[134](?:$|[-.])", low):
        supports_vision = not low.startswith("o1-mini")
        return ModelCapabilityDescriptor(
            provider_id="openai_compat",
            preset_id="openai",
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=True,
            control_kind="effort",
            mandatory=True,
            supported_efforts=("low", "medium", "high"),
            default_effort="medium",
            wire_control="openai_reasoning_effort",
            supported_parameters=("reasoning_effort", "max_completion_tokens"),
            supports_vision=supports_vision,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="openai:family_o_series",
        )

    if re.match(r"^gpt-5(?:$|[-.])", low):
        mandatory = "pro" in low
        efforts = ("low", "medium", "high", "xhigh") if mandatory else ("minimal", "low", "medium", "high", "xhigh", "none")
        return ModelCapabilityDescriptor(
            provider_id="openai_compat",
            preset_id="openai",
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=True,
            control_kind="effort",
            mandatory=mandatory,
            supported_efforts=efforts,
            default_effort="medium",
            wire_control="openai_reasoning_effort",
            supported_parameters=("reasoning_effort", "max_completion_tokens"),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="openai:family_gpt5",
        )

    if re.match(r"^gpt-(?:4o|4\.1|4-turbo|3\.5)", low):
        return ModelCapabilityDescriptor(
            provider_id="openai_compat",
            preset_id="openai",
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=2,
            supports_thinking=False,
            control_kind="none",
            mandatory=False,
            supported_efforts=(),
            default_effort=None,
            wire_control="omit",
            supported_parameters=(),
            supports_vision=not low.startswith("gpt-3.5"),
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="openai:family_non_reasoning",
        )

    # Unknown pasted OpenAI model ID -> strictly "Model Default" (omit thinking params)
    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id="openai",
        model_id=clean_id,
        base_model_id=clean_id,
        pinned_provider=None,
        routing_policy=None,
        tier=2,
        supports_thinking=False,
        control_kind="none",
        mandatory=False,
        supported_efforts=(),
        default_effort=None,
        wire_control="omit",
        supported_parameters=(),
        supports_vision=None,
        supports_tools=True,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=eff_ttl,
        raw_probe_source="openai:unknown_id_default_omit",
    )


def resolve_tier3_capabilities(
    provider_id: str,
    model_id: Optional[str] = None,
    *,
    preset_id: Optional[str] = None,
    ttl_sec: float = DEFAULT_CAPABILITY_CACHE_TTL_SEC,
) -> ModelCapabilityDescriptor:
    """Tier 3 descriptors for Custom OpenAI-Compat URLs, MLX, and claude/codex/gemini CLIs."""
    clean_id = str(model_id or "").strip()
    eff_ttl = min(MAX_CAPABILITY_CACHE_TTL_SEC, max(1.0, float(ttl_sec)))

    if provider_id == "claude_cli":
        return ModelCapabilityDescriptor(
            provider_id="claude_cli",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=3,
            supports_thinking=True,
            control_kind="effort",
            mandatory=False,
            supported_efforts=("low", "medium", "high", "max"),
            default_effort=None,
            wire_control="claude_effort_flag",
            supported_parameters=("effort",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="tier3:claude_cli",
        )

    if provider_id == "codex_cli":
        return ModelCapabilityDescriptor(
            provider_id="codex_cli",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=3,
            supports_thinking=True,
            control_kind="effort",
            mandatory=False,
            supported_efforts=("minimal", "low", "medium", "high", "xhigh"),
            default_effort=None,
            wire_control="codex_config_effort",
            supported_parameters=("model_reasoning_effort",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="tier3:codex_cli",
        )

    if provider_id == "gemini_cli":
        return ModelCapabilityDescriptor(
            provider_id="gemini_cli",
            preset_id=None,
            model_id=clean_id,
            base_model_id=clean_id,
            pinned_provider=None,
            routing_policy=None,
            tier=3,
            supports_thinking=True,
            control_kind="effort",
            mandatory=False,
            supported_efforts=("off", "minimal", "low", "medium", "high"),
            default_effort=None,
            wire_control="gemini_cli_settings",
            supported_parameters=("thinkingConfig",),
            supports_vision=True,
            supports_tools=True,
            max_completion_tokens=None,
            gated=None,
            pipeline_tag=None,
            ttl_sec=eff_ttl,
            raw_probe_source="tier3:gemini_cli",
        )

    # Custom OpenAI-Compat URLs & MLX: strictly "Model Default" + opt-in manual wire protocol
    return ModelCapabilityDescriptor(
        provider_id="openai_compat",
        preset_id=preset_id or "custom",
        model_id=clean_id,
        base_model_id=clean_id,
        pinned_provider=None,
        routing_policy=None,
        tier=3,
        supports_thinking=False,
        control_kind="manual",
        mandatory=False,
        supported_efforts=(),
        default_effort=None,
        wire_control="omit",
        supported_parameters=(),
        supports_vision=None,
        supports_tools=None,
        max_completion_tokens=None,
        gated=None,
        pipeline_tag=None,
        ttl_sec=eff_ttl,
        raw_probe_source=f"tier3:{preset_id or 'custom'}_manual_default",
    )


def probe_model_capabilities(
    provider_id: str,
    model_id: Optional[str] = None,
    *,
    preset_id: Optional[str] = None,
    base_url: Optional[str] = None,
    hub_api_base_url: str = HF_HUB_API_BASE_URL,
    api_key: Optional[str] = None,
    executable_path: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    ttl_sec: Optional[float] = None,
    refresh: bool = False,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    cancel_token: Optional[CancellationToken] = None,
) -> ModelCapabilityDescriptor:
    """Thread-safe 3-Tier capability prober with <= 300 s TTL cache and explicit refresh support."""
    norm_provider, norm_preset = normalize_provider_spec(provider_id, preset=preset_id)
    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)
    llm_cfg = cfg.get("llm_providers") if isinstance(cfg.get("llm_providers"), Mapping) else {}
    eff_ttl = min(
        MAX_CAPABILITY_CACHE_TTL_SEC,
        max(
            1.0,
            float(
                ttl_sec
                if ttl_sec is not None
                else llm_cfg.get("capability_cache_ttl_sec", DEFAULT_CAPABILITY_CACHE_TTL_SEC)
            ),
        ),
    )

    eff_base_url = base_url or ""
    if not eff_base_url:
        if norm_provider == "hf_router":
            eff_base_url = HF_ROUTER_BASE_URL
        elif norm_provider == "anthropic":
            eff_base_url = ANTHROPIC_MODELS_URL
        elif norm_provider == "gemini":
            eff_base_url = GEMINI_API_BASE_URL
        elif norm_provider == "openai_compat" and norm_preset in OPENAI_COMPAT_PRESETS:
            eff_base_url = str(OPENAI_COMPAT_PRESETS[norm_preset].get("base_url") or "")

    eff_model = str(model_id or "").strip()
    cache_key = (norm_provider, str(norm_preset or ""), eff_base_url.rstrip("/"), eff_model)

    if not refresh:
        now = time.time()
        with _CAPABILITY_CACHE_LOCK:
            cached = _CAPABILITY_CACHE.get(cache_key)
            if cached is not None and (now - cached[0]) < cached[1].ttl_sec:
                return cached[1]

    extra_secrets = collect_configured_secrets(
        config=cfg,
        env=eff_env,
        extra_secrets=(api_key,) if api_key else (),
    )
    eff_key = api_key
    if not eff_key and norm_provider in ("hf_router", "anthropic", "gemini", "openai_compat"):
        eff_key, _ = resolve_provider_credential(
            norm_provider,
            preset_id=norm_preset,
            config=cfg,
            env=eff_env,
        )

    if norm_provider == "hf_router":
        desc = probe_hf_router_capabilities(
            eff_model or HF_ROUTER_DEFAULT_MODEL,
            api_key=eff_key,
            base_url=eff_base_url or HF_ROUTER_BASE_URL,
            hub_api_base_url=hub_api_base_url,
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            ttl_sec=eff_ttl,
            refresh=refresh,
            extra_secrets=extra_secrets,
        )
    elif norm_provider == "anthropic":
        models_endpoint = eff_base_url
        if models_endpoint.rstrip("/").endswith("/messages"):
            models_endpoint = models_endpoint.rstrip("/")[: -len("/messages")] + "/models"
        desc = probe_anthropic_capabilities(
            eff_model,
            api_key=eff_key,
            models_url=models_endpoint or ANTHROPIC_MODELS_URL,
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            ttl_sec=eff_ttl,
            extra_secrets=extra_secrets,
        )
    elif norm_provider == "gemini":
        desc = probe_gemini_capabilities(
            eff_model,
            api_key=eff_key,
            base_url=eff_base_url or GEMINI_API_BASE_URL,
            transport_fn=transport_fn,
            cancel_token=cancel_token,
            ttl_sec=eff_ttl,
            extra_secrets=extra_secrets,
        )
    elif norm_provider == "agy_local":
        desc = probe_agy_cli_capabilities(
            eff_model or None,
            executable_path=executable_path,
            env=eff_env,
            subprocess_fn=subprocess_fn,
            ttl_sec=eff_ttl,
            refresh=refresh,
        )
    elif norm_provider in ("claude_cli", "codex_cli", "gemini_cli"):
        desc = resolve_tier3_capabilities(
            norm_provider,
            eff_model or None,
            ttl_sec=eff_ttl,
        )
    elif norm_provider == "openai_compat":
        if norm_preset == "openrouter":
            desc = probe_openrouter_capabilities(
                eff_model,
                api_key=eff_key,
                base_url=eff_base_url or OPENAI_COMPAT_PRESETS["openrouter"]["base_url"],
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        elif norm_preset == "openai":
            desc = resolve_openai_family_capabilities(eff_model, ttl_sec=eff_ttl)
        elif norm_preset == "xai":
            desc = probe_xai_capabilities(
                eff_model,
                api_key=eff_key,
                base_url=eff_base_url or OPENAI_COMPAT_PRESETS["xai"]["base_url"],
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        elif norm_preset == "ollama":
            desc = probe_ollama_capabilities(
                eff_model,
                base_url=eff_base_url or OPENAI_COMPAT_PRESETS["ollama"]["base_url"],
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        elif norm_preset == "lmstudio":
            desc = probe_lmstudio_capabilities(
                eff_model,
                base_url=eff_base_url or OPENAI_COMPAT_PRESETS["lmstudio"]["base_url"],
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        elif norm_preset == "llamacpp":
            desc = probe_llamacpp_capabilities(
                eff_model,
                base_url=eff_base_url or OPENAI_COMPAT_PRESETS["llamacpp"]["base_url"],
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        elif norm_preset == "colab_supervisor":
            desc = probe_colab_supervisor_capabilities(
                eff_model or None,
                api_key=eff_key,
                base_url=eff_base_url or None,
                transport_fn=transport_fn,
                cancel_token=cancel_token,
                ttl_sec=eff_ttl,
                extra_secrets=extra_secrets,
            )
        else:
            desc = resolve_tier3_capabilities(
                "openai_compat",
                eff_model or None,
                preset_id=norm_preset or "custom",
                ttl_sec=eff_ttl,
            )
    else:
        raise LLMProviderError(
            "UNKNOWN_LLM_PROVIDER",
            f"Unsupported provider '{norm_provider}'.",
            status_code=400,
            provider_id=norm_provider,
            model_id=eff_model,
        )

    with _CAPABILITY_CACHE_LOCK:
        _CAPABILITY_CACHE[cache_key] = (time.time(), desc)
    return desc


# ---------------------------------------------------------------------------
# Thinking Intent Normalization & Fail-Fast Pre-Flight Guard
# ---------------------------------------------------------------------------


def normalize_thinking_intent(raw: Any) -> str:
    """Normalizes operator thinking intent to canonical tokens; fails fast on invalid tokens."""
    if raw is None:
        return "default"
    if isinstance(raw, bool):
        return "on" if raw else "off"
    cleaned = str(raw).strip().lower()
    if cleaned in ("", "default", "model default", "model_default", "auto", "omit"):
        return "default"
    if cleaned in ("off", "none", "disabled", "disable", "false", "0"):
        return "off"
    if cleaned in ("on", "enabled", "enable", "true", "1"):
        return "on"
    if cleaned in EFFORT_TIERS:
        return cleaned
    raise LLMProviderError(
        "UNSUPPORTED_THINKING_EFFORT",
        (
            f"Invalid thinking intent '{raw}'. Valid intents: "
            f"{', '.join(CANONICAL_THINKING_INTENTS)}."
        ),
        status_code=400,
        details={"requested_thinking": str(raw)},
    )


def validate_preflight_capabilities(
    descriptor: ModelCapabilityDescriptor,
    *,
    thinking: Any = "default",
    has_images: bool = False,
    has_tools: bool = False,
    manual_wire_protocol: Optional[str] = None,
) -> str:
    """
    Fail-fast pre-flight validation BEFORE any network or CLI invocation:
      - Vision required on text-only model -> VISION_NOT_SUPPORTED (422)
      - Tools required on tool-less model -> TOOL_CALLING_UNSUPPORTED_BY_MODEL (422)
      - Invalid / unsupported thinking effort or disabling mandatory thinking ->
        UNSUPPORTED_THINKING_EFFORT (400)
    Returns normalized thinking intent.
    """
    intent = normalize_thinking_intent(thinking)

    if has_images and descriptor.supports_vision is False:
        raise LLMProviderError(
            "VISION_NOT_SUPPORTED",
            (
                f"Model '{descriptor.model_id}' on '{descriptor.provider_id}' does not support "
                "vision/image inputs. Select a multimodal model rather than stripping images."
            ),
            status_code=422,
            provider_id=descriptor.provider_id,
            model_id=descriptor.model_id,
            details={"pipeline_tag": descriptor.pipeline_tag},
        )

    if has_tools and descriptor.supports_tools is False:
        raise LLMProviderError(
            "TOOL_CALLING_UNSUPPORTED_BY_MODEL",
            (
                f"Model '{descriptor.model_id}' on '{descriptor.provider_id}' does not support "
                "tool calling. Switch models or explicitly enable Direct-Context Mode."
            ),
            status_code=422,
            provider_id=descriptor.provider_id,
            model_id=descriptor.model_id,
        )

    if intent == "default":
        return "default"

    if descriptor.control_kind == "manual":
        proto = str(manual_wire_protocol or "omit").strip().lower()
        if proto not in MANUAL_WIRE_PROTOCOLS:
            raise LLMProviderError(
                "UNSUPPORTED_THINKING_EFFORT",
                f"Unknown manual_wire_protocol '{manual_wire_protocol}'.",
                status_code=400,
                provider_id=descriptor.provider_id,
                model_id=descriptor.model_id,
            )
        if proto == "omit":
            raise LLMProviderError(
                "UNSUPPORTED_THINKING_EFFORT",
                (
                    f"Unprobed Tier 3 endpoint '{descriptor.model_id}' defaults strictly to "
                    "'Model Default'. Supply an explicit opt-in manual_wire_protocol to send "
                    f"thinking='{intent}'."
                ),
                status_code=400,
                provider_id=descriptor.provider_id,
                model_id=descriptor.model_id,
            )
        return intent

    if not descriptor.supports_thinking or descriptor.control_kind == "none":
        raise LLMProviderError(
            "UNSUPPORTED_THINKING_EFFORT",
            (
                f"Model '{descriptor.model_id}' on '{descriptor.provider_id}' does not expose "
                f"configurable thinking controls (requested '{intent}')."
            ),
            status_code=400,
            provider_id=descriptor.provider_id,
            model_id=descriptor.model_id,
            details={"supported_efforts": list(descriptor.supported_efforts)},
        )

    if intent == "off":
        if descriptor.mandatory:
            raise LLMProviderError(
                "UNSUPPORTED_THINKING_EFFORT",
                (
                    f"Thinking is mandatory for '{descriptor.model_id}' on '{descriptor.provider_id}' "
                    "and cannot be disabled ('off')."
                ),
                status_code=400,
                provider_id=descriptor.provider_id,
                model_id=descriptor.model_id,
                details={"mandatory": True, "supported_efforts": list(descriptor.supported_efforts)},
            )
        if (
            descriptor.provider_id == "hf_router"
            and descriptor.supported_efforts
            and not any(opt in ("none", "off") for opt in descriptor.supported_efforts)
        ):
            raise LLMProviderError(
                "UNSUPPORTED_THINKING_EFFORT",
                (
                    f"Model '{descriptor.model_id}' does not support disabling thinking. "
                    f"Supported efforts: {list(descriptor.supported_efforts)}."
                ),
                status_code=400,
                provider_id=descriptor.provider_id,
                model_id=descriptor.model_id,
                details={"supported_efforts": list(descriptor.supported_efforts)},
            )
        return "off"

    if intent == "on":
        return "on"

    # Specific effort tier requested
    if descriptor.supported_efforts and intent not in descriptor.supported_efforts:
        raise LLMProviderError(
            "UNSUPPORTED_THINKING_EFFORT",
            (
                f"Thinking effort '{intent}' is not supported by '{descriptor.model_id}' "
                f"on '{descriptor.provider_id}'. Supported efforts: {list(descriptor.supported_efforts)}."
            ),
            status_code=400,
            provider_id=descriptor.provider_id,
            model_id=descriptor.model_id,
            details={"requested": intent, "supported_efforts": list(descriptor.supported_efforts)},
        )

    return intent


# ---------------------------------------------------------------------------
# Multimodal Image Helper & Pure Lane 1 HTTP Wire Builders
# ---------------------------------------------------------------------------


def _normalize_image_attachments(
    images: Sequence[Any],
) -> List[Dict[str, str]]:
    """Normalizes image paths, bytes, or base64 dicts into `{mime_type, data_base64, url}` items."""
    out: List[Dict[str, str]] = []
    for item in images or ():
        if isinstance(item, (Path, str)):
            p = Path(item).expanduser().resolve()
            raw = p.read_bytes()
            mime, _ = mimetypes.guess_type(str(p))
            mime = mime or "image/png"
            b64 = base64.b64encode(raw).decode("ascii")
            out.append({"mime_type": mime, "data_base64": b64, "url": f"data:{mime};base64,{b64}", "path": str(p)})
        elif isinstance(item, Mapping):
            if item.get("url") and not item.get("data_base64") and not item.get("bytes"):
                out.append({"mime_type": str(item.get("mime_type") or "image/png"), "data_base64": "", "url": str(item["url"])})
            elif item.get("data_base64"):
                mime = str(item.get("mime_type") or "image/png")
                b64 = str(item["data_base64"])
                out.append({"mime_type": mime, "data_base64": b64, "url": f"data:{mime};base64,{b64}"})
            elif isinstance(item.get("bytes"), (bytes, bytearray)):
                mime = str(item.get("mime_type") or "image/png")
                b64 = base64.b64encode(bytes(item["bytes"])).decode("ascii")
                out.append({"mime_type": mime, "data_base64": b64, "url": f"data:{mime};base64,{b64}"})
            elif item.get("path"):
                p = Path(str(item["path"])).expanduser().resolve()
                raw = p.read_bytes()
                mime = str(item.get("mime_type") or mimetypes.guess_type(str(p))[0] or "image/png")
                b64 = base64.b64encode(raw).decode("ascii")
                out.append({"mime_type": mime, "data_base64": b64, "url": f"data:{mime};base64,{b64}", "path": str(p)})
    return out


def _build_openai_messages(
    system_prompt: str,
    user_prompt: str,
    *,
    images: Sequence[Dict[str, str]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    if messages is not None:
        built: List[Dict[str, Any]] = []
        has_system = any(str(m.get("role") or "") == "system" for m in messages)
        if system_prompt and not has_system:
            built.append({"role": "system", "content": system_prompt})
        for m in messages:
            built.append(copy.deepcopy(dict(m)))
        return built

    built = []
    if system_prompt:
        built.append({"role": "system", "content": system_prompt})
    if images:
        parts: List[Dict[str, Any]] = [{"type": "text", "text": user_prompt}]
        for img in images:
            parts.append({"type": "image_url", "image_url": {"url": img["url"]}})
        built.append({"role": "user", "content": parts})
    else:
        built.append({"role": "user", "content": user_prompt})
    return built


def _build_openai_response_format(
    response_schema: Optional[Mapping[str, Any]],
    *,
    schema_name: str = "structured_output",
) -> Optional[Dict[str, Any]]:
    if not response_schema:
        return None
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema_name,
            "strict": True,
            "schema": copy.deepcopy(dict(response_schema)),
        },
    }


def build_hf_router_request(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    api_key: Optional[str] = None,
    base_url: str = HF_ROUTER_BASE_URL,
    response_schema: Optional[Mapping[str, Any]] = None,
    images: Sequence[Any] = (),
    tools: Sequence[Mapping[str, Any]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    stream: bool = False,
) -> Tuple[str, Dict[str, str], Dict[str, Any], str, bool]:
    """
    Pure builder for HF Inference Router requests:
      - Strictly ONE thinking wire control (`reasoning_effort` XOR `reasoning` object; ZERO `chat_template_kwargs`)
      - Normalizes `"off"` -> `"none"`
      - Caps explicit `max_tokens` strictly `<= descriptor.max_completion_tokens` (omits when unbounded)
    """
    norm_images = _normalize_image_attachments(images)
    intent = validate_preflight_capabilities(
        descriptor,
        thinking=thinking,
        has_images=bool(norm_images),
        has_tools=bool(tools),
    )

    wire_model = descriptor.base_model_id
    if descriptor.pinned_provider:
        wire_model = f"{descriptor.base_model_id}:{descriptor.pinned_provider}"
    elif descriptor.routing_policy:
        wire_model = f"{descriptor.base_model_id}:{descriptor.routing_policy}"

    body: Dict[str, Any] = {
        "model": wire_model,
        "messages": _build_openai_messages(
            system_prompt,
            user_prompt,
            images=norm_images,
            messages=messages,
        ),
    }
    if stream:
        body["stream"] = True

    wire_control_used = "omit"
    thinking_sent = False

    if intent != "default":
        wire_val = "none" if intent == "off" else (descriptor.default_effort or "high" if intent == "on" else intent)
        if descriptor.wire_control == "reasoning_object":
            body["reasoning"] = {"enabled": False} if wire_val == "none" else {"effort": wire_val}
            wire_control_used = "reasoning_object"
        else:
            body["reasoning_effort"] = wire_val
            wire_control_used = "reasoning_effort"
        thinking_sent = True

    if max_tokens is not None:
        capped = int(max_tokens)
        if descriptor.max_completion_tokens is not None and descriptor.max_completion_tokens > 0:
            capped = min(capped, descriptor.max_completion_tokens)
        body["max_tokens"] = capped

    if temperature is not None:
        body["temperature"] = float(temperature)

    rf = _build_openai_response_format(response_schema)
    if rf is not None:
        body["response_format"] = rf

    if tools:
        body["tools"] = [copy.deepcopy(dict(t)) for t in tools]

    headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    return f"{base_url.rstrip('/')}/chat/completions", headers, body, wire_control_used, thinking_sent


def build_openai_compat_request(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    api_key: Optional[str] = None,
    base_url: str = "",
    response_schema: Optional[Mapping[str, Any]] = None,
    images: Sequence[Any] = (),
    tools: Sequence[Mapping[str, Any]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    logprobs: Optional[bool] = None,
    manual_wire_protocol: Optional[str] = None,
    stream: bool = False,
) -> Tuple[str, Dict[str, str], Dict[str, Any], str, bool]:
    """Pure builder covering all 9 OpenAI-compatible presets (OpenRouter, OpenAI, xAI, Ollama, LM Studio, llama.cpp, MLX, Colab Supervisor, Custom)."""
    norm_images = _normalize_image_attachments(images)
    intent = validate_preflight_capabilities(
        descriptor,
        thinking=thinking,
        has_images=bool(norm_images),
        has_tools=bool(tools),
        manual_wire_protocol=manual_wire_protocol,
    )
    preset = descriptor.preset_id or "custom"
    eff_base = (base_url or OPENAI_COMPAT_PRESETS.get(preset, {}).get("base_url") or "").rstrip("/")
    if not eff_base:
        raise LLMProviderError(
            "PROVIDER_TRANSPORT_ERROR",
            f"Missing base_url for OpenAI-compatible preset '{preset}'.",
            status_code=400,
            provider_id="openai_compat",
            model_id=descriptor.model_id,
        )

    headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    # Direct OpenAI reasoning + tools -> route through /v1/responses preserving opaque reasoning items
    openai_reasoning_active = (
        preset == "openai"
        and descriptor.supports_thinking
        and intent != "off"
        and (intent != "default" or descriptor.mandatory)
    )
    if openai_reasoning_active and tools:
        input_items: List[Dict[str, Any]] = []
        if messages is not None:
            if system_prompt and not any(str(m.get("role") or "") == "system" for m in messages):
                input_items.append({"role": "system", "content": system_prompt})
            for m in messages:
                if m.get("type") in ("reasoning", "function_call", "function_call_output"):
                    input_items.append(copy.deepcopy(dict(m)))
                else:
                    input_items.append(copy.deepcopy(dict(m)))
        else:
            if system_prompt:
                input_items.append({"role": "system", "content": system_prompt})
            if norm_images:
                parts: List[Dict[str, Any]] = [{"type": "input_text", "text": user_prompt}]
                for img in norm_images:
                    parts.append({"type": "input_image", "image_url": img["url"]})
                input_items.append({"role": "user", "content": parts})
            else:
                input_items.append({"role": "user", "content": user_prompt})

        body: Dict[str, Any] = {
            "model": descriptor.model_id,
            "input": input_items,
            "tools": [copy.deepcopy(dict(t)) for t in tools],
        }
        if stream:
            body["stream"] = True
        wire_control_used = "omit"
        thinking_sent = False
        if intent != "default":
            eff_val = descriptor.default_effort or "medium" if intent == "on" else intent
            body["reasoning"] = {"effort": eff_val}
            wire_control_used = "openai_responses_reasoning"
            thinking_sent = True
        if max_tokens is not None:
            body["max_output_tokens"] = int(max_tokens)
        if response_schema:
            body["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "structured_output",
                    "strict": True,
                    "schema": copy.deepcopy(dict(response_schema)),
                }
            }
        # Strictly omit temperature, top_p, logprobs for OpenAI reasoning
        return f"{eff_base}/responses", headers, body, wire_control_used, thinking_sent

    body = {
        "model": descriptor.model_id,
        "messages": _build_openai_messages(
            system_prompt,
            user_prompt,
            images=norm_images,
            messages=messages,
        ),
    }
    if stream:
        body["stream"] = True

    wire_control_used = "omit"
    thinking_sent = False

    if preset == "openrouter":
        if intent != "default":
            if intent == "off":
                body["reasoning"] = {"enabled": False}
            else:
                eff_val = descriptor.default_effort or "medium" if intent == "on" else intent
                body["reasoning"] = {"effort": eff_val}
            wire_control_used = "reasoning_object"
            thinking_sent = True
    elif preset == "openai":
        if intent != "default":
            wire_val = "none" if intent == "off" else (descriptor.default_effort or "medium" if intent == "on" else intent)
            body["reasoning_effort"] = wire_val
            wire_control_used = "openai_reasoning_effort"
            thinking_sent = True
    elif preset == "xai":
        if intent != "default":
            wire_val = "none" if intent == "off" else (descriptor.default_effort or "high" if intent == "on" else intent)
            body["reasoning_effort"] = wire_val
            wire_control_used = "reasoning_effort"
            thinking_sent = True
    elif preset == "ollama":
        if intent != "default":
            # Ollama /v1/chat/completions requires reasoning_effort ("none" to disable; NEVER think: false)
            wire_val = "none" if intent == "off" else ("medium" if intent == "on" else intent)
            body["reasoning_effort"] = wire_val
            wire_control_used = "reasoning_effort"
            thinking_sent = True
    elif preset == "lmstudio":
        if intent != "default":
            if intent == "off":
                wire_val = "off" if "off" in descriptor.supported_efforts else "none"
            else:
                wire_val = descriptor.default_effort or "medium" if intent == "on" else intent
            body["reasoning_effort"] = wire_val
            wire_control_used = "reasoning_effort"
            thinking_sent = True
    elif preset in ("llamacpp", "colab_supervisor"):
        if intent != "default":
            wire_val = "none" if intent == "off" else (descriptor.default_effort or "high" if intent == "on" else intent)
            body["reasoning_effort"] = wire_val
            wire_control_used = "reasoning_effort"
            thinking_sent = True
    else:
        # Tier 3 custom / mlx: omit unless explicit manual_wire_protocol opt-in
        proto = str(manual_wire_protocol or "omit").strip().lower()
        if intent != "default" and proto != "omit":
            if proto == "reasoning_effort":
                body["reasoning_effort"] = "none" if intent == "off" else ("high" if intent == "on" else intent)
                wire_control_used = "reasoning_effort"
                thinking_sent = True
            elif proto == "reasoning_object":
                body["reasoning"] = (
                    {"enabled": False}
                    if intent == "off"
                    else {"effort": ("high" if intent == "on" else intent)}
                )
                wire_control_used = "reasoning_object"
                thinking_sent = True
            elif proto == "chat_template_kwargs_enable_thinking":
                body["chat_template_kwargs"] = {"enable_thinking": intent != "off"}
                wire_control_used = "chat_template_kwargs_enable_thinking"
                thinking_sent = True

    # Token cap mapping
    if max_tokens is not None:
        capped = int(max_tokens)
        if descriptor.max_completion_tokens is not None and descriptor.max_completion_tokens > 0:
            capped = min(capped, descriptor.max_completion_tokens)
        if preset == "openai" and (descriptor.supports_thinking or "max_completion_tokens" in descriptor.supported_parameters):
            body["max_completion_tokens"] = capped
        else:
            body["max_tokens"] = capped

    # Sampling params: strictly omit temperature/top_p/logprobs on OpenAI reasoning models
    if not openai_reasoning_active:
        if temperature is not None:
            body["temperature"] = float(temperature)
        if top_p is not None:
            body["top_p"] = float(top_p)
        if logprobs is not None:
            body["logprobs"] = bool(logprobs)

    rf = _build_openai_response_format(response_schema)
    if rf is not None:
        body["response_format"] = rf

    if tools:
        body["tools"] = [copy.deepcopy(dict(t)) for t in tools]

    return f"{eff_base}/chat/completions", headers, body, wire_control_used, thinking_sent


_ANTHROPIC_BUDGET_MAP: Dict[str, int] = {
    "minimal": 1024,
    "low": 2048,
    "medium": 8192,
    "on": 8192,
    "high": 16384,
    "xhigh": 24576,
    "max": 32768,
}


def build_anthropic_request(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    api_key: Optional[str] = None,
    base_url: str = ANTHROPIC_MESSAGES_URL,
    response_schema: Optional[Mapping[str, Any]] = None,
    images: Sequence[Any] = (),
    tools: Sequence[Mapping[str, Any]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    top_k: Optional[int] = None,
    stream: bool = False,
) -> Tuple[str, Dict[str, str], Dict[str, Any], str, bool]:
    """
    Pure builder for Direct Anthropic Messages API:
      - Adaptive (`thinking: {"type": "adaptive"}` + `output_config: {"effort": ...}`)
        vs Legacy (`thinking: {"type": "enabled", "budget_tokens": N}`, enforcing `max_tokens > N`)
      - Strictly omits `temperature`, `top_p`, and `top_k` whenever thinking is enabled
    """
    norm_images = _normalize_image_attachments(images)
    intent = validate_preflight_capabilities(
        descriptor,
        thinking=thinking,
        has_images=bool(norm_images),
        has_tools=bool(tools),
    )

    if messages is not None:
        ant_messages = [copy.deepcopy(dict(m)) for m in messages if str(m.get("role") or "") != "system"]
    else:
        if norm_images:
            content_blocks: List[Dict[str, Any]] = []
            for img in norm_images:
                content_blocks.append(
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": img["mime_type"],
                            "data": img["data_base64"],
                        },
                    }
                )
            content_blocks.append({"type": "text", "text": user_prompt})
            ant_messages = [{"role": "user", "content": content_blocks}]
        else:
            ant_messages = [{"role": "user", "content": user_prompt}]

    eff_max_tokens = int(max_tokens) if (max_tokens is not None and int(max_tokens) > 0) else 8192
    if descriptor.max_completion_tokens is not None and descriptor.max_completion_tokens > 0:
        eff_max_tokens = min(eff_max_tokens, descriptor.max_completion_tokens)

    body: Dict[str, Any] = {
        "model": descriptor.model_id,
        "messages": ant_messages,
        "max_tokens": eff_max_tokens,
    }
    if system_prompt:
        body["system"] = system_prompt
    if stream:
        body["stream"] = True

    wire_control_used = "omit"
    thinking_sent = False
    thinking_enabled = False

    if intent == "off":
        body["thinking"] = {"type": "disabled"}
        wire_control_used = "anthropic_disabled"
        thinking_sent = True
    elif intent != "default":
        if descriptor.wire_control == "anthropic_adaptive":
            eff_lvl = descriptor.default_effort or "high" if intent == "on" else intent
            body["thinking"] = {"type": "adaptive"}
            body["output_config"] = {"effort": eff_lvl}
            wire_control_used = "anthropic_adaptive"
            thinking_sent = True
            thinking_enabled = True
        else:
            budget = _ANTHROPIC_BUDGET_MAP.get(intent, 8192)
            if descriptor.max_completion_tokens is not None and descriptor.max_completion_tokens > 2048:
                budget = min(budget, descriptor.max_completion_tokens - 1024)
            if eff_max_tokens <= budget:
                eff_max_tokens = budget + 4096
                if descriptor.max_completion_tokens is not None and descriptor.max_completion_tokens > 0:
                    eff_max_tokens = min(eff_max_tokens, descriptor.max_completion_tokens)
                    if eff_max_tokens <= budget:
                        budget = max(1024, eff_max_tokens - 1024)
                body["max_tokens"] = eff_max_tokens
            body["thinking"] = {"type": "enabled", "budget_tokens": budget}
            wire_control_used = "anthropic_budget"
            thinking_sent = True
            thinking_enabled = True

    # Strictly omit temperature, top_p, and top_k whenever thinking is enabled
    if not thinking_enabled:
        if temperature is not None:
            body["temperature"] = float(temperature)
        if top_p is not None:
            body["top_p"] = float(top_p)
        if top_k is not None:
            body["top_k"] = int(top_k)

    if response_schema:
        body.setdefault("output_config", {})["format"] = {
            "type": "json_schema",
            "schema": copy.deepcopy(dict(response_schema)),
        }

    if tools:
        body["tools"] = [copy.deepcopy(dict(t)) for t in tools]

    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "anthropic-version": ANTHROPIC_API_VERSION,
    }
    if api_key:
        headers["x-api-key"] = api_key

    return base_url or ANTHROPIC_MESSAGES_URL, headers, body, wire_control_used, thinking_sent


_GEMINI_25_BUDGET_MAP: Dict[str, int] = {
    "off": 0,
    "minimal": 512,
    "low": 1024,
    "medium": 8192,
    "on": 8192,
    "high": 24576,
    "xhigh": 24576,
    "max": 24576,
}


def build_gemini_request(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    api_key: Optional[str] = None,
    base_url: str = GEMINI_API_BASE_URL,
    response_schema: Optional[Mapping[str, Any]] = None,
    images: Sequence[Any] = (),
    tools: Sequence[Mapping[str, Any]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    stream: bool = False,
) -> Tuple[str, Dict[str, str], Dict[str, Any], str, bool]:
    """
    Pure builder for Direct Google Gemini REST API:
      - Authenticates via `x-goog-api-key` header (zero query-param key)
      - Gemini 2.5 -> `thinkingConfig.thinkingBudget` XOR Gemini 3+ -> `thinkingConfig.thinkingLevel`
      - Strictly omits `temperature` whenever thinking is active
    """
    norm_images = _normalize_image_attachments(images)
    intent = validate_preflight_capabilities(
        descriptor,
        thinking=thinking,
        has_images=bool(norm_images),
        has_tools=bool(tools),
    )

    if messages is not None:
        contents: List[Dict[str, Any]] = []
        for m in messages:
            if "parts" in m:
                contents.append(copy.deepcopy(dict(m)))
            else:
                role = "model" if str(m.get("role") or "") in ("assistant", "model") else "user"
                contents.append({"role": role, "parts": [{"text": str(m.get("content") or "")}]})
    else:
        user_parts: List[Dict[str, Any]] = []
        for img in norm_images:
            user_parts.append(
                {
                    "inlineData": {
                        "mimeType": img["mime_type"],
                        "data": img["data_base64"],
                    }
                }
            )
        user_parts.append({"text": user_prompt})
        contents = [{"role": "user", "parts": user_parts}]

    gen_cfg: Dict[str, Any] = {}
    wire_control_used = "omit"
    thinking_sent = False
    thinking_enabled = bool(descriptor.mandatory and descriptor.supports_thinking)

    if intent != "default":
        if descriptor.wire_control == "gemini_thinking_budget":
            budget = _GEMINI_25_BUDGET_MAP.get(intent, 8192)
            gen_cfg["thinkingConfig"] = {"thinkingBudget": budget}
            wire_control_used = "gemini_thinking_budget"
            thinking_sent = True
            thinking_enabled = budget > 0
        elif descriptor.wire_control == "gemini_thinking_level":
            lvl = "NONE" if intent == "off" else ("MEDIUM" if intent == "on" else intent.upper())
            gen_cfg["thinkingConfig"] = {"thinkingLevel": lvl}
            wire_control_used = "gemini_thinking_level"
            thinking_sent = True
            thinking_enabled = intent != "off"

    # Strictly omit temperature whenever thinking is active
    if not thinking_enabled and temperature is not None:
        gen_cfg["temperature"] = float(temperature)

    if max_tokens is not None:
        gen_cfg["maxOutputTokens"] = int(max_tokens)

    if response_schema:
        gen_cfg["responseMimeType"] = "application/json"
        gen_cfg["responseJsonSchema"] = copy.deepcopy(dict(response_schema))

    body: Dict[str, Any] = {"contents": contents}
    if system_prompt:
        body["systemInstruction"] = {"parts": [{"text": system_prompt}]}
    if gen_cfg:
        body["generationConfig"] = gen_cfg
    if tools:
        body["tools"] = [copy.deepcopy(dict(t)) for t in tools]

    headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["x-goog-api-key"] = api_key

    clean_model = descriptor.base_model_id
    if clean_model.startswith("models/"):
        clean_model = clean_model[len("models/") :]
    encoded = urllib.parse.quote(clean_model, safe="")
    action = "streamGenerateContent?alt=sse" if stream else "generateContent"
    url = f"{base_url.rstrip('/')}/{encoded}:{action}"
    return url, headers, body, wire_control_used, thinking_sent


# ---------------------------------------------------------------------------
# Pure Lane 2 Local Headless CLI Command Builders
# ---------------------------------------------------------------------------


def _combine_cli_prompt(system_prompt: str, user_prompt: str) -> str:
    if system_prompt and user_prompt:
        return f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
    return (system_prompt or user_prompt or "").strip()


def build_agy_cli_command(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    executable_path: str = "agy",
    response_schema: Optional[Mapping[str, Any]] = None,
    add_dirs: Sequence[Union[Path, str]] = (),
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[List[str], Dict[str, str], Optional[Path], str]:
    """
    Pure builder for local `agy` CLI:
      - Enforces strict mutual exclusion: effort-suffixed `--model` XOR base `--model` + `--effort`
      - Always passes `--print-timeout 0s` (zero arbitrary compile timeout)
      - Zero hardcoded `"medium"` or `"gemini-4-hydrogen-low"` defaults
    """
    intent = validate_preflight_capabilities(descriptor, thinking=thinking)
    argv: List[str] = [
        str(executable_path or "agy"),
        "--print-timeout",
        "0s",
        "--output-format",
        "json",
        "--disable-slash-commands",
        "--dangerously-skip-permissions",
    ]

    wire_control_used = "omit"
    req_model = str(descriptor.model_id or "").strip()
    slug_map = dict(descriptor.agy_effort_slug_map or {})
    suffix_match = _AGY_EFFORT_SUFFIX_RE.match(req_model) if req_model else None

    if slug_map:
        # Suffixed model family from `agy models` -> NEVER pass `--effort`!
        if intent == "default":
            if suffix_match:
                chosen_model = req_model
                wire_control_used = "agy_model_suffix"
            else:
                chosen_model = req_model or descriptor.base_model_id
                wire_control_used = "omit"
        else:
            eff_key = "high" if intent == "on" else intent
            if eff_key not in slug_map:
                raise LLMProviderError(
                    "UNSUPPORTED_THINKING_EFFORT",
                    (
                        f"agy model family '{descriptor.base_model_id}' does not have effort '{eff_key}'. "
                        f"Available suffixed efforts: {sorted(slug_map.keys())}."
                    ),
                    status_code=400,
                    provider_id="agy_local",
                    model_id=req_model,
                )
            chosen_model = slug_map[eff_key]
            wire_control_used = "agy_model_suffix"
        if chosen_model:
            argv.extend(["--model", chosen_model])
    elif suffix_match:
        # Caller supplied an effort-suffixed slug directly -> NEVER pair with `--effort`
        argv.extend(["--model", req_model])
        wire_control_used = "agy_model_suffix"
    else:
        if req_model:
            argv.extend(["--model", req_model])
        if intent not in ("default", "off"):
            eff_val = "high" if intent == "on" else intent
            argv.extend(["--effort", eff_val])
            wire_control_used = "agy_effort_flag"

    if response_schema:
        argv.extend(["--json-schema", json.dumps(response_schema, separators=(",", ":"), ensure_ascii=False)])

    for d in add_dirs or ():
        argv.extend(["--add-dir", str(Path(d).expanduser().resolve())])

    argv.extend(["-p", _combine_cli_prompt(system_prompt, user_prompt)])

    child_env = dict(env if env is not None else os.environ)
    return argv, child_env, None, wire_control_used


def build_claude_cli_command(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    thinking: Any = "default",
    executable_path: str = "claude",
    response_schema: Optional[Mapping[str, Any]] = None,
    add_dirs: Sequence[Union[Path, str]] = (),
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[List[str], Dict[str, str], Optional[Path], str]:
    """
    Pure builder for local `claude` CLI:
      - Passes `--effort <level>` when requested
      - ALWAYS strips host `CLAUDE_CODE_EFFORT_LEVEL` from child env
      - ALWAYS pairs `--verbose` with `--output-format stream-json`
    """
    intent = validate_preflight_capabilities(descriptor, thinking=thinking)
    argv: List[str] = [
        str(executable_path or "claude"),
        "-p",
        _combine_cli_prompt(system_prompt, user_prompt),
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    if descriptor.model_id:
        argv.extend(["--model", descriptor.model_id])

    wire_control_used = "omit"
    if intent not in ("default", "off"):
        eff_val = "high" if intent == "on" else intent
        argv.extend(["--effort", eff_val])
        wire_control_used = "claude_effort_flag"

    if response_schema:
        argv.extend(["--json-schema", json.dumps(response_schema, separators=(",", ":"), ensure_ascii=False)])

    for d in add_dirs or ():
        argv.extend(["--add-dir", str(Path(d).expanduser().resolve())])

    child_env = dict(env if env is not None else os.environ)
    child_env.pop("CLAUDE_CODE_EFFORT_LEVEL", None)
    return argv, child_env, None, wire_control_used


def build_codex_cli_command(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    scratch_dir: Path,
    thinking: Any = "default",
    executable_path: str = "codex",
    response_schema: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[List[str], Dict[str, str], Optional[Path], str]:
    """
    Pure builder for local `codex` CLI:
      - Emits `exec --skip-git-repo-check --ephemeral`
      - Emits `-c 'model_reasoning_effort="<lvl>"'` when thinking requested
      - Writes `--output-schema` file + `-o <output_path>` inside `0o700` scratch dir
    """
    intent = validate_preflight_capabilities(descriptor, thinking=thinking)
    out_path = Path(scratch_dir).resolve() / "codex_last_message.txt"
    argv: List[str] = [
        str(executable_path or "codex"),
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "-o",
        str(out_path),
    ]
    if descriptor.model_id:
        argv.extend(["-m", descriptor.model_id])

    wire_control_used = "omit"
    if intent not in ("default", "off"):
        eff_val = "high" if intent == "on" else intent
        argv.extend(["-c", f'model_reasoning_effort="{eff_val}"'])
        wire_control_used = "codex_config_effort"

    if response_schema:
        schema_path = Path(scratch_dir).resolve() / "codex_output_schema.json"
        schema_path.write_text(json.dumps(response_schema, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(schema_path, 0o600)
        except OSError:
            pass
        argv.extend(["--output-schema", str(schema_path)])

    argv.append(_combine_cli_prompt(system_prompt, user_prompt))
    child_env = dict(env if env is not None else os.environ)
    return argv, child_env, out_path, wire_control_used


def build_gemini_cli_command(
    descriptor: ModelCapabilityDescriptor,
    *,
    system_prompt: str,
    user_prompt: str,
    scratch_dir: Path,
    thinking: Any = "default",
    executable_path: str = "gemini",
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[List[str], Dict[str, str], Optional[Path], str]:
    """
    Pure builder for local `gemini` CLI:
      - Injects ephemeral `modelConfigs` `thinkingConfig` via `GEMINI_CLI_SYSTEM_SETTINGS_PATH`
        inside the 0o700 scratch directory
      - Caller enforces strict Python JSON schema validation on stdout
    """
    intent = validate_preflight_capabilities(descriptor, thinking=thinking)
    child_env = dict(env if env is not None else os.environ)
    wire_control_used = "omit"

    if intent != "default":
        model_key = descriptor.model_id or "default"
        is_25 = bool(re.match(r"^gemini-2\.5(?:-|$)", model_key.lower()))
        if is_25:
            thinking_cfg: Dict[str, Any] = {"thinkingBudget": _GEMINI_25_BUDGET_MAP.get(intent, 8192)}
        else:
            lvl = "NONE" if intent == "off" else ("MEDIUM" if intent == "on" else intent.upper())
            thinking_cfg = {"thinkingLevel": lvl}

        settings_payload = {
            "modelConfigs": {
                "customOverrides": [
                    {
                        "match": {"model": model_key},
                        "modelConfig": {
                            "generateContentConfig": {
                                "thinkingConfig": thinking_cfg,
                            }
                        },
                    }
                ]
            }
        }
        settings_path = Path(scratch_dir).resolve() / "gemini_system_settings.json"
        settings_path.write_text(json.dumps(settings_payload, indent=2), encoding="utf-8")
        try:
            os.chmod(settings_path, 0o600)
        except OSError:
            pass
        child_env["GEMINI_CLI_SYSTEM_SETTINGS_PATH"] = str(settings_path)
        wire_control_used = "gemini_cli_settings"

    argv: List[str] = [
        str(executable_path or "gemini"),
        "-p",
        _combine_cli_prompt(system_prompt, user_prompt),
        "--output-format",
        "json",
    ]
    if descriptor.model_id:
        argv.extend(["-m", descriptor.model_id])

    return argv, child_env, None, wire_control_used


# ---------------------------------------------------------------------------
# HTTP 200 / SSE Error Inspection, 5-Channel Extraction, Opaque Signatures & JSON Schema
# ---------------------------------------------------------------------------


def _looks_like_thinking_rejection(message: str) -> bool:
    low = str(message or "").lower()
    keywords = (
        "reasoning_effort",
        "reasoning",
        "thinking",
        "thinkingconfig",
        "thinkingbudget",
        "thinkinglevel",
        "budget_tokens",
        "output_config",
        "effort",
        "unsupported parameter",
        "unknown parameter",
        "extra inputs are not permitted",
        "not supported",
    )
    return any(kw in low for kw in keywords)


def inspect_http200_and_sse_errors(
    payload: Any,
    *,
    provider_id: Optional[str] = None,
    model_id: Optional[str] = None,
    thinking_sent: bool = False,
    extra_secrets: Sequence[str] = (),
) -> None:
    """Inspects HTTP 200 non-streaming payloads and individual SSE chunks for in-body errors."""
    if not isinstance(payload, Mapping):
        return

    err_obj: Any = None
    if payload.get("error"):
        err_obj = payload.get("error")
    elif isinstance(payload.get("response"), Mapping) and payload["response"].get("error"):
        err_obj = payload["response"].get("error")
    elif str(payload.get("type") or "").lower() == "error":
        err_obj = payload
    else:
        for ch in payload.get("choices") or ():
            if isinstance(ch, Mapping):
                if ch.get("error"):
                    err_obj = ch.get("error")
                    break
                if str(ch.get("finish_reason") or "").lower() == "error":
                    err_obj = {
                        "message": f"Provider returned choice finish_reason='error' for model '{model_id or ''}'.",
                        "choice": dict(ch),
                    }
                    break

    if err_obj is None:
        return

    if isinstance(err_obj, Mapping):
        raw_msg = str(
            err_obj.get("message")
            or err_obj.get("detail")
            or err_obj.get("error")
            or json.dumps(dict(err_obj), ensure_ascii=False)
        )
        raw_code = err_obj.get("code") or err_obj.get("status") or err_obj.get("type")
    else:
        raw_msg = str(err_obj)
        raw_code = None

    low_msg = raw_msg.lower()
    raw_code_str = str(raw_code or "").lower()

    if (
        raw_code in (401, 402, 403)
        or raw_code_str in ("401", "402", "403", "authentication_error", "permission_error", "insufficient_quota")
        or any(k in low_msg for k in ("invalid api key", "unauthorized", "authentication failed", "insufficient credits"))
    ):
        status = int(raw_code) if isinstance(raw_code, int) and raw_code in (401, 402, 403) else 401
        raise LLMProviderError(
            "PROVIDER_AUTH_ERROR",
            raw_msg,
            status_code=status,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            details={"raw_code": raw_code},
            extra_secrets=extra_secrets,
        )

    if thinking_sent and (
        raw_code in (400, 422) or raw_code_str in ("400", "422") or _looks_like_thinking_rejection(raw_msg)
    ):
        status = int(raw_code) if isinstance(raw_code, int) and raw_code in (400, 422) else 400
        raise LLMProviderError(
            "THINKING_PARAM_REJECTED_BY_PROVIDER",
            raw_msg,
            status_code=status,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            details={"raw_code": raw_code},
            extra_secrets=extra_secrets,
        )

    raise LLMProviderError(
        "PROVIDER_IN_BODY_ERROR",
        raw_msg,
        status_code=502,
        provider_id=provider_id,
        model_id=model_id,
        retryable=False,
        details={"raw_code": raw_code},
        extra_secrets=extra_secrets,
    )


def _extract_reasoning_details_text(details: Any) -> str:
    if isinstance(details, str):
        return details.strip()
    if isinstance(details, list):
        parts: List[str] = []
        for item in details:
            if isinstance(item, str) and item.strip():
                parts.append(item.strip())
            elif isinstance(item, Mapping):
                for key in ("text", "summary", "content", "thinking"):
                    val = item.get(key)
                    if isinstance(val, str) and val.strip():
                        parts.append(val.strip())
                        break
        return "\n".join(parts).strip()
    return ""


def _strip_think_tags(text: str) -> Tuple[str, str]:
    """Returns `(visible_text_without_think, extracted_think_text)`."""
    matches = [m.group(1).strip() for m in _THINK_TAG_RE.finditer(text) if m.group(1).strip()]
    visible = _THINK_TAG_RE.sub("", text).strip()
    return visible, "\n".join(matches).strip()


def extract_reasoning_and_content(
    payload: Mapping[str, Any],
    *,
    provider_kind: str,
    provider_id: Optional[str] = None,
    model_id: Optional[str] = None,
    thinking_sent: bool = False,
    extra_secrets: Sequence[str] = (),
) -> ExtractedResponse:
    """
    Exclusive 5-channel reasoning extractor + verbatim opaque multi-turn signature preservation
    + empty-content length truncation guard (`COMPLETION_TRUNCATED_LENGTH`):
      Channel 1: `message.reasoning`
      Channel 2: `message.reasoning_content`
      Channel 3: `message.reasoning_details`
      Channel 4: Anthropic `content[].type == "thinking"` / Gemini `parts[].thought == True` /
                 OpenAI Responses `output[].type == "reasoning"`
      Channel 5: `<think>...</think>` stripping fallback (strictly when channels 1-4 are empty)
    """
    inspect_http200_and_sse_errors(
        payload,
        provider_id=provider_id,
        model_id=model_id,
        thinking_sent=thinking_sent,
        extra_secrets=extra_secrets,
    )

    content = ""
    reasoning = ""
    reasoning_channel: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = []
    opaque_turn_state: Dict[str, Any] = {}
    finish_reason: Optional[str] = None
    usage: Dict[str, Any] = dict(payload.get("usage") or payload.get("usageMetadata") or {})

    if provider_kind == "anthropic":
        blocks = payload.get("content") or []
        text_parts: List[str] = []
        think_parts: List[str] = []
        preserved_blocks: List[Dict[str, Any]] = []
        for blk in blocks:
            if not isinstance(blk, Mapping):
                continue
            btype = str(blk.get("type") or "")
            preserved_blocks.append(copy.deepcopy(dict(blk)))
            if btype == "thinking":
                t_val = str(blk.get("thinking") or "").strip()
                if t_val:
                    think_parts.append(t_val)
            elif btype == "redacted_thinking":
                # Preserved verbatim in preserved_blocks (never altered or dropped)
                pass
            elif btype == "text":
                text_parts.append(str(blk.get("text") or ""))
            elif btype == "tool_use":
                tool_calls.append(copy.deepcopy(dict(blk)))
        if preserved_blocks:
            opaque_turn_state["anthropic_content_blocks"] = preserved_blocks
        raw_visible = "".join(text_parts)
        if think_parts:
            reasoning = "\n".join(think_parts)
            reasoning_channel = "structured_thinking_block"
            content, _ = _strip_think_tags(raw_visible)
        else:
            content, fb_think = _strip_think_tags(raw_visible)
            if fb_think:
                reasoning = fb_think
                reasoning_channel = "think_tag_fallback"
        finish_reason = payload.get("stop_reason")

    elif provider_kind == "gemini":
        cands = payload.get("candidates") or []
        cand = cands[0] if (cands and isinstance(cands[0], Mapping)) else {}
        parts = (cand.get("content") or {}).get("parts") or []
        text_parts = []
        think_parts = []
        preserved_parts: List[Dict[str, Any]] = []
        for p in parts:
            if not isinstance(p, Mapping):
                continue
            preserved_parts.append(copy.deepcopy(dict(p)))
            if p.get("thought") is True:
                t_val = str(p.get("text") or "").strip()
                if t_val:
                    think_parts.append(t_val)
                # Strictly exclude thought parts from visible content!
                continue
            if "text" in p and p["text"] is not None:
                text_parts.append(str(p["text"]))
            if isinstance(p.get("functionCall"), Mapping):
                tool_calls.append(copy.deepcopy(dict(p["functionCall"])))
        if preserved_parts:
            opaque_turn_state["gemini_parts"] = preserved_parts
            sigs = [
                p.get("thoughtSignature") or p.get("thought_signature")
                for p in preserved_parts
                if p.get("thoughtSignature") or p.get("thought_signature")
            ]
            if sigs:
                opaque_turn_state["thought_signatures"] = sigs
        raw_visible = "".join(text_parts)
        if think_parts:
            reasoning = "\n".join(think_parts)
            reasoning_channel = "structured_thinking_block"
            content, _ = _strip_think_tags(raw_visible)
        else:
            content, fb_think = _strip_think_tags(raw_visible)
            if fb_think:
                reasoning = fb_think
                reasoning_channel = "think_tag_fallback"
        finish_reason = cand.get("finishReason")

    elif isinstance(payload.get("output"), list):
        # OpenAI /v1/responses format
        text_parts = []
        think_parts = []
        reasoning_items: List[Dict[str, Any]] = []
        for item in payload["output"]:
            if not isinstance(item, Mapping):
                continue
            itype = str(item.get("type") or "")
            if itype == "reasoning":
                reasoning_items.append(copy.deepcopy(dict(item)))
                for s in item.get("summary") or ():
                    if isinstance(s, Mapping) and s.get("text"):
                        think_parts.append(str(s["text"]).strip())
                if isinstance(item.get("text"), str) and item["text"].strip():
                    think_parts.append(item["text"].strip())
            elif itype == "message":
                for cpart in item.get("content") or ():
                    if isinstance(cpart, Mapping) and cpart.get("type") in ("output_text", "text"):
                        text_parts.append(str(cpart.get("text") or ""))
            elif itype == "function_call":
                tool_calls.append(copy.deepcopy(dict(item)))
        if reasoning_items:
            opaque_turn_state["responses_reasoning_items"] = reasoning_items
        raw_visible = "".join(text_parts)
        if think_parts:
            reasoning = "\n".join(think_parts)
            reasoning_channel = "structured_thinking_block"
            content, _ = _strip_think_tags(raw_visible)
        else:
            content, fb_think = _strip_think_tags(raw_visible)
            if fb_think:
                reasoning = fb_think
                reasoning_channel = "think_tag_fallback"
        incomplete = payload.get("incomplete_details") if isinstance(payload.get("incomplete_details"), Mapping) else {}
        finish_reason = incomplete.get("reason") or payload.get("status")

    else:
        # OpenAI-compatible / HF Router Chat Completions format
        choices = payload.get("choices") or []
        choice = choices[0] if (choices and isinstance(choices[0], Mapping)) else {}
        msg = choice.get("message") if isinstance(choice.get("message"), Mapping) else {}

        raw_content = msg.get("content")
        if isinstance(raw_content, list):
            raw_visible = "".join(
                str(part.get("text") or "")
                for part in raw_content
                if isinstance(part, Mapping) and part.get("type") in ("text", "output_text")
            )
        else:
            raw_visible = str(raw_content or "")

        if msg.get("reasoning_details") is not None:
            opaque_turn_state["reasoning_details"] = copy.deepcopy(msg["reasoning_details"])

        # Strict exclusive 5-channel precedence (first populated channel ONLY)
        ch1 = str(msg.get("reasoning") or "").strip() if isinstance(msg.get("reasoning"), str) else ""
        ch2 = str(msg.get("reasoning_content") or "").strip() if isinstance(msg.get("reasoning_content"), str) else ""
        ch3 = _extract_reasoning_details_text(msg.get("reasoning_details"))

        if ch1:
            reasoning = ch1
            reasoning_channel = "message.reasoning"
            content, _ = _strip_think_tags(raw_visible)
        elif ch2:
            reasoning = ch2
            reasoning_channel = "message.reasoning_content"
            content, _ = _strip_think_tags(raw_visible)
        elif ch3:
            reasoning = ch3
            reasoning_channel = "message.reasoning_details"
            content, _ = _strip_think_tags(raw_visible)
        else:
            content, fb_think = _strip_think_tags(raw_visible)
            if fb_think:
                reasoning = fb_think
                reasoning_channel = "think_tag_fallback"

        if isinstance(msg.get("tool_calls"), list):
            tool_calls = [copy.deepcopy(dict(tc)) for tc in msg["tool_calls"] if isinstance(tc, Mapping)]
        finish_reason = choice.get("finish_reason")

    # Empty-content truncation guard (reasoning starvation)
    norm_finish = str(finish_reason or "").strip().lower()
    if norm_finish in ("length", "max_tokens", "max_output_tokens") and not content.strip() and not tool_calls:
        raise LLMProviderError(
            "COMPLETION_TRUNCATED_LENGTH",
            (
                f"Model '{model_id or ''}' terminated with finish_reason='{finish_reason}' and empty visible "
                "content (likely consumed output budget on reasoning tokens)."
            ),
            status_code=502,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            details={
                "finish_reason": finish_reason,
                "reasoning_chars": len(reasoning),
                "usage": usage,
            },
            extra_secrets=extra_secrets,
        )

    return ExtractedResponse(
        content=content,
        reasoning=reasoning,
        reasoning_channel=reasoning_channel,
        tool_calls=tool_calls,
        opaque_turn_state=opaque_turn_state,
        finish_reason=str(finish_reason) if finish_reason is not None else None,
        usage=usage,
    )


def append_assistant_turn_with_signatures(
    messages: Sequence[Mapping[str, Any]],
    result: Union[LLMInvocationResult, ExtractedResponse],
    *,
    provider_kind: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Appends an assistant turn preserving opaque multi-turn reasoning signatures verbatim."""
    updated = [copy.deepcopy(dict(m)) for m in messages]
    state = result.opaque_turn_state or {}
    eff_kind = provider_kind or (result.provider_id if isinstance(result, LLMInvocationResult) else "openai_compat")

    if eff_kind == "anthropic" and "anthropic_content_blocks" in state:
        updated.append(
            {
                "role": "assistant",
                "content": copy.deepcopy(state["anthropic_content_blocks"]),
            }
        )
        return updated

    if eff_kind == "gemini" and "gemini_parts" in state:
        updated.append(
            {
                "role": "model",
                "parts": copy.deepcopy(state["gemini_parts"]),
            }
        )
        return updated

    if "responses_reasoning_items" in state:
        for item in state["responses_reasoning_items"]:
            updated.append(copy.deepcopy(item))
        if result.tool_calls:
            for tc in result.tool_calls:
                updated.append(copy.deepcopy(tc))
        if result.content:
            updated.append({"role": "assistant", "content": result.content})
        return updated

    assistant_msg: Dict[str, Any] = {
        "role": "assistant",
        "content": result.content,
    }
    if result.tool_calls:
        assistant_msg["tool_calls"] = copy.deepcopy(result.tool_calls)
    if "reasoning_details" in state:
        assistant_msg["reasoning_details"] = copy.deepcopy(state["reasoning_details"])
    updated.append(assistant_msg)
    return updated


def parse_strict_json_output(text: str) -> Any:
    """Parses strict JSON output from model visible text (unwrapping ```json fences cleanly if present)."""
    raw = str(text or "").strip()
    if not raw:
        raise ValueError("Model returned empty visible content where JSON was required.")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw, re.IGNORECASE)
    if fence_match:
        return json.loads(fence_match.group(1).strip())
    raise ValueError(f"Model output is not valid JSON: {raw[:200]!r}")


def validate_json_against_schema(
    payload: Any,
    schema: Mapping[str, Any],
    *,
    path: str = "$",
) -> List[str]:
    """Pure-stdlib Draft-7 subset JSON Schema validator returning a list of violation strings (`[]` = valid)."""
    errors: List[str] = []
    if not isinstance(schema, Mapping):
        return errors

    expected_type = schema.get("type")
    if expected_type is not None:
        types = [expected_type] if isinstance(expected_type, str) else list(expected_type)
        matched_type = False
        for t in types:
            if t == "object" and isinstance(payload, dict):
                matched_type = True
            elif t == "array" and isinstance(payload, list):
                matched_type = True
            elif t == "string" and isinstance(payload, str):
                matched_type = True
            elif t == "integer" and isinstance(payload, int) and not isinstance(payload, bool):
                matched_type = True
            elif t == "number" and isinstance(payload, (int, float)) and not isinstance(payload, bool):
                matched_type = True
            elif t == "boolean" and isinstance(payload, bool):
                matched_type = True
            elif t == "null" and payload is None:
                matched_type = True
        if not matched_type:
            errors.append(f"{path}: expected type {expected_type}, got {type(payload).__name__}")
            return errors

    if "enum" in schema and payload not in schema["enum"]:
        errors.append(f"{path}: value {payload!r} not in enum {schema['enum']!r}")

    if isinstance(payload, str):
        min_len = schema.get("minLength")
        if isinstance(min_len, int) and len(payload) < min_len:
            errors.append(f"{path}: string length {len(payload)} < minLength {min_len}")

    if isinstance(payload, (int, float)) and not isinstance(payload, bool):
        if "minimum" in schema and payload < schema["minimum"]:
            errors.append(f"{path}: value {payload} < minimum {schema['minimum']}")
        if "maximum" in schema and payload > schema["maximum"]:
            errors.append(f"{path}: value {payload} > maximum {schema['maximum']}")

    if isinstance(payload, dict):
        props = schema.get("properties") if isinstance(schema.get("properties"), Mapping) else {}
        for req_key in schema.get("required") or ():
            if req_key not in payload:
                errors.append(f"{path}.{req_key}: missing required property")
        if schema.get("additionalProperties") is False:
            for k in payload.keys():
                if k not in props:
                    errors.append(f"{path}.{k}: additional property not allowed")
        for k, v in payload.items():
            if k in props:
                errors.extend(validate_json_against_schema(v, props[k], path=f"{path}.{k}"))

    if isinstance(payload, list):
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(payload) < min_items:
            errors.append(f"{path}: array length {len(payload)} < minItems {min_items}")
        max_items = schema.get("maxItems")
        if isinstance(max_items, int) and len(payload) > max_items:
            errors.append(f"{path}: array length {len(payload)} > maxItems {max_items}")
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for idx, item in enumerate(payload):
                errors.extend(validate_json_against_schema(item, item_schema, path=f"{path}[{idx}]"))

    if "anyOf" in schema and isinstance(schema["anyOf"], list):
        if not any(len(validate_json_against_schema(payload, sub, path=path)) == 0 for sub in schema["anyOf"]):
            errors.append(f"{path}: value did not satisfy anyOf schemas")

    if "oneOf" in schema and isinstance(schema["oneOf"], list):
        matches = sum(1 for sub in schema["oneOf"] if len(validate_json_against_schema(payload, sub, path=path)) == 0)
        if matches != 1:
            errors.append(f"{path}: value matched {matches} of oneOf schemas (expected 1)")

    return errors


# ---------------------------------------------------------------------------
# High-Level Execution Facade (`invoke_llm_structured_json`)
# ---------------------------------------------------------------------------


def _raise_http_error(
    status: int,
    body: Any,
    *,
    provider_id: str,
    model_id: str,
    thinking_sent: bool,
    extra_secrets: Sequence[str] = (),
) -> None:
    raw_msg = ""
    if isinstance(body, Mapping):
        err = body.get("error")
        if isinstance(err, Mapping):
            raw_msg = str(err.get("message") or err.get("detail") or err)
        elif err:
            raw_msg = str(err)
        else:
            raw_msg = str(body.get("message") or body.get("detail") or body.get("_raw_text") or body)
    else:
        raw_msg = str(body)

    if status in (401, 402, 403):
        if provider_id == "hf_router" and status == 403 and "gated" in raw_msg.lower():
            raise LLMProviderError(
                "HF_MODEL_GATED_ACCESS_DENIED",
                raw_msg or f"Gated model access denied for '{model_id}'.",
                status_code=403,
                provider_id=provider_id,
                model_id=model_id,
                retryable=False,
                extra_secrets=extra_secrets,
            )
        raise LLMProviderError(
            "PROVIDER_AUTH_ERROR",
            raw_msg or f"Provider '{provider_id}' rejected credentials (HTTP {status}).",
            status_code=status,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            extra_secrets=extra_secrets,
        )

    if status in (400, 422):
        if thinking_sent:
            raise LLMProviderError(
                "THINKING_PARAM_REJECTED_BY_PROVIDER",
                raw_msg or f"Provider '{provider_id}' rejected thinking parameters (HTTP {status}).",
                status_code=status,
                provider_id=provider_id,
                model_id=model_id,
                retryable=False,
                extra_secrets=extra_secrets,
            )
        raise LLMProviderError(
            "PROVIDER_TRANSPORT_ERROR",
            raw_msg or f"Provider '{provider_id}' rejected request (HTTP {status}).",
            status_code=status,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            extra_secrets=extra_secrets,
        )

    if status == 404 and provider_id == "hf_router":
        raise LLMProviderError(
            "HF_ROUTER_MODEL_UNROUTABLE",
            raw_msg or f"HF Router model '{model_id}' not found (HTTP 404).",
            status_code=422,
            provider_id=provider_id,
            model_id=model_id,
            retryable=False,
            extra_secrets=extra_secrets,
        )

    raise LLMProviderError(
        "PROVIDER_TRANSPORT_ERROR",
        raw_msg or f"Provider '{provider_id}' returned HTTP {status}.",
        status_code=status if status >= 400 else 502,
        provider_id=provider_id,
        model_id=model_id,
        retryable=status in (429, 500, 502, 503, 504),
        extra_secrets=extra_secrets,
    )


def _extract_cli_text_output(provider_id: str, stdout: str, output_file: Optional[Path]) -> str:
    if output_file is not None and output_file.is_file():
        return output_file.read_text(encoding="utf-8").strip()

    raw = str(stdout or "").strip()
    if not raw:
        return ""

    if provider_id == "claude_cli":
        # stream-json lines -> extract final result or concatenated assistant text
        text_parts: List[str] = []
        final_result: Optional[str] = None
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, Mapping):
                if obj.get("type") == "result" and isinstance(obj.get("result"), str):
                    final_result = obj["result"]
                elif obj.get("type") == "assistant" and isinstance(obj.get("message"), Mapping):
                    for blk in obj["message"].get("content") or ():
                        if isinstance(blk, Mapping) and blk.get("type") == "text":
                            text_parts.append(str(blk.get("text") or ""))
        if final_result is not None:
            return final_result.strip()
        if text_parts:
            return "".join(text_parts).strip()

    # agy / gemini JSON envelope unwrap if applicable
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, Mapping):
            for key in ("response", "result", "content", "output", "text"):
                val = parsed.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    except json.JSONDecodeError:
        pass
    return raw


def invoke_llm_structured_json(
    *,
    system_prompt: str,
    user_prompt: str,
    response_schema: Optional[Mapping[str, Any]] = None,
    backend: str = "auto",
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    hub_api_base_url: str = HF_HUB_API_BASE_URL,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Any = None,
    images: Sequence[Any] = (),
    tools: Sequence[Mapping[str, Any]] = (),
    messages: Optional[Sequence[Mapping[str, Any]]] = None,
    max_tokens: Optional[int] = None,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    top_k: Optional[int] = None,
    logprobs: Optional[bool] = None,
    manual_wire_protocol: Optional[str] = None,
    stream: bool = False,
    cancel_token: Optional[CancellationToken] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    refresh_capabilities: bool = False,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
) -> LLMInvocationResult:
    """
    Universal single-entry structured JSON / multi-turn LLM execution facade covering
    all Lane 1 HTTP APIs and Lane 2 local headless CLIs with zero arbitrary compile timeouts.
    """
    t0 = time.monotonic()
    eff_env = env if env is not None else os.environ
    cfg = _effective_config(config=config, env=eff_env)

    resolved = resolve_provider(
        backend,
        preset=preset,
        base_url=base_url,
        model_id=model_id,
        config=cfg,
        env=eff_env,
    )
    eff_thinking = resolved.default_thinking if thinking is None else thinking
    eff_model = model_id or resolved.model_id or ""

    eff_key, _ = resolve_provider_credential(
        resolved.provider_id,
        preset_id=resolved.preset_id,
        explicit_api_key=api_key,
        config=cfg,
        env=eff_env,
    )
    extra_secrets = collect_configured_secrets(
        config=cfg,
        env=eff_env,
        extra_secrets=(eff_key,) if eff_key else (),
    )

    # Check required credential on Lane 1 key-requiring providers before probing/calling
    if resolved.lane == "api":
        requires_key = resolved.provider_id in ("hf_router", "anthropic", "gemini") or (
            resolved.provider_id == "openai_compat"
            and bool(OPENAI_COMPAT_PRESETS.get(resolved.preset_id or "custom", {}).get("requires_api_key"))
        )
        if requires_key and not eff_key:
            raise LLMProviderError(
                "PROVIDER_AUTH_ERROR",
                f"Missing API credential for provider '{resolved.provider_id}' (preset={resolved.preset_id}).",
                status_code=401,
                provider_id=resolved.provider_id,
                model_id=eff_model,
                retryable=False,
                extra_secrets=extra_secrets,
            )

    if cancel_token is not None:
        cancel_token.raise_if_cancelled(provider_id=resolved.provider_id, model_id=eff_model)

    descriptor = probe_model_capabilities(
        resolved.provider_id,
        eff_model or None,
        preset_id=resolved.preset_id,
        base_url=resolved.base_url,
        hub_api_base_url=hub_api_base_url,
        api_key=eff_key,
        executable_path=resolved.executable_path,
        config=cfg,
        env=eff_env,
        refresh=refresh_capabilities,
        transport_fn=transport_fn,
        subprocess_fn=subprocess_fn,
        cancel_token=cancel_token,
    )

    llm_cfg = cfg.get("llm_providers") if isinstance(cfg.get("llm_providers"), Mapping) else {}
    if resolved.lane == "cli":
        lane_key = "cli"
        lane_limit = int(llm_cfg.get("lane2_cli_concurrency") or DEFAULT_LANE2_CLI_CONCURRENCY)
    elif resolved.preset_id and OPENAI_COMPAT_PRESETS.get(resolved.preset_id, {}).get("local_gpu"):
        lane_key = "local_gpu"
        lane_limit = DEFAULT_LOCAL_GPU_CONCURRENCY
    else:
        lane_key = "api"
        lane_limit = int(llm_cfg.get("lane1_api_concurrency") or DEFAULT_LANE1_API_CONCURRENCY)

    sem = get_lane_semaphore(lane_key, configured_limit=lane_limit)
    norm_intent = normalize_thinking_intent(eff_thinking)

    with sem:
        if cancel_token is not None:
            cancel_token.raise_if_cancelled(provider_id=resolved.provider_id, model_id=descriptor.model_id)

        if resolved.lane == "api":
            if resolved.provider_id == "hf_router":
                url, headers, body, wire_used, thinking_sent = build_hf_router_request(
                    descriptor,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    thinking=norm_intent,
                    api_key=eff_key,
                    base_url=resolved.base_url or HF_ROUTER_BASE_URL,
                    response_schema=response_schema,
                    images=images,
                    tools=tools,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=stream,
                )
                provider_kind = "hf_router"
            elif resolved.provider_id == "anthropic":
                url, headers, body, wire_used, thinking_sent = build_anthropic_request(
                    descriptor,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    thinking=norm_intent,
                    api_key=eff_key,
                    base_url=resolved.base_url or ANTHROPIC_MESSAGES_URL,
                    response_schema=response_schema,
                    images=images,
                    tools=tools,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    top_k=top_k,
                    stream=stream,
                )
                provider_kind = "anthropic"
            elif resolved.provider_id == "gemini":
                url, headers, body, wire_used, thinking_sent = build_gemini_request(
                    descriptor,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    thinking=norm_intent,
                    api_key=eff_key,
                    base_url=resolved.base_url or GEMINI_API_BASE_URL,
                    response_schema=response_schema,
                    images=images,
                    tools=tools,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=stream,
                )
                provider_kind = "gemini"
            else:
                url, headers, body, wire_used, thinking_sent = build_openai_compat_request(
                    descriptor,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    thinking=norm_intent,
                    api_key=eff_key,
                    base_url=resolved.base_url or "",
                    response_schema=response_schema,
                    images=images,
                    tools=tools,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    logprobs=logprobs,
                    manual_wire_protocol=manual_wire_protocol,
                    stream=stream,
                )
                provider_kind = "openai_compat"

            if transport_fn is not None:
                status, _, resp_body = transport_fn(
                    "POST",
                    url,
                    headers=headers,
                    json_body=body,
                    timeout_sec=None,
                    cancel_token=cancel_token,
                )
            else:
                # Bounded TCP/TLS connect (10s), UNBOUNDED LLM generation read timeout (None)
                status, _, resp_body = _stdlib_http_request(
                    "POST",
                    url,
                    headers=headers,
                    json_body=body,
                    connect_timeout_sec=CONNECT_TIMEOUT_SEC,
                    read_timeout_sec=None,
                    cancel_token=cancel_token,
                    provider_id=resolved.provider_id,
                    model_id=descriptor.model_id,
                    provider_kind=provider_kind,
                    thinking_sent=thinking_sent,
                    extra_secrets=extra_secrets,
                )

            if status >= 400:
                _raise_http_error(
                    status,
                    resp_body,
                    provider_id=resolved.provider_id,
                    model_id=descriptor.model_id,
                    thinking_sent=thinking_sent,
                    extra_secrets=extra_secrets,
                )

            extracted = extract_reasoning_and_content(
                resp_body if isinstance(resp_body, Mapping) else {},
                provider_kind=provider_kind,
                provider_id=resolved.provider_id,
                model_id=descriptor.model_id,
                thinking_sent=thinking_sent,
                extra_secrets=extra_secrets,
            )
        else:
            # Lane 2 local headless CLI execution inside 0o700 isolated scratch dir
            exe = resolved.executable_path
            if not exe and subprocess_fn is None:
                raise LLMProviderError(
                    "NO_LLM_COMPILER_CONFIGURED",
                    f"Local CLI '{resolved.provider_id}' was not found on PATH.",
                    status_code=503,
                    provider_id=resolved.provider_id,
                    model_id=descriptor.model_id,
                    extra_secrets=extra_secrets,
                )
            with IsolatedScratchDir(prefix=f"platodoom_{resolved.provider_id}_", cancel_token=cancel_token) as scratch_dir:
                add_dirs: List[Path] = []
                if images:
                    img_dir = scratch_dir / "images"
                    img_dir.mkdir(parents=True, exist_ok=True)
                    os.chmod(img_dir, 0o700)
                    for idx, norm_img in enumerate(_normalize_image_attachments(images), start=1):
                        if norm_img.get("path"):
                            src_p = Path(norm_img["path"])
                            shutil.copy2(src_p, img_dir / f"image_{idx}{src_p.suffix or '.png'}")
                        elif norm_img.get("data_base64"):
                            (img_dir / f"image_{idx}.png").write_bytes(base64.b64decode(norm_img["data_base64"]))
                    add_dirs.append(img_dir)

                if resolved.provider_id == "agy_local":
                    argv, child_env, out_file, wire_used = build_agy_cli_command(
                        descriptor,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        thinking=norm_intent,
                        executable_path=exe or "agy",
                        response_schema=response_schema,
                        add_dirs=add_dirs,
                        env=eff_env,
                    )
                elif resolved.provider_id == "claude_cli":
                    argv, child_env, out_file, wire_used = build_claude_cli_command(
                        descriptor,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        thinking=norm_intent,
                        executable_path=exe or "claude",
                        response_schema=response_schema,
                        add_dirs=add_dirs,
                        env=eff_env,
                    )
                elif resolved.provider_id == "codex_cli":
                    argv, child_env, out_file, wire_used = build_codex_cli_command(
                        descriptor,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        scratch_dir=scratch_dir,
                        thinking=norm_intent,
                        executable_path=exe or "codex",
                        response_schema=response_schema,
                        env=eff_env,
                    )
                else:
                    argv, child_env, out_file, wire_used = build_gemini_cli_command(
                        descriptor,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        scratch_dir=scratch_dir,
                        thinking=norm_intent,
                        executable_path=exe or "gemini",
                        env=eff_env,
                    )

                if subprocess_fn is not None:
                    proc_res = subprocess_fn(
                        argv,
                        cwd=str(scratch_dir),
                        env=child_env,
                        cancel_token=cancel_token,
                    )
                    rc = int(getattr(proc_res, "returncode", 0))
                    stdout_str = str(getattr(proc_res, "stdout", "") or "")
                    stderr_str = str(getattr(proc_res, "stderr", "") or "")
                else:
                    proc = subprocess.Popen(
                        argv,
                        cwd=str(scratch_dir),
                        env=child_env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        start_new_session=True,
                    )
                    if cancel_token is not None:
                        cancel_token.register_process(proc)
                    try:
                        # Unbounded compile wait; active cancellation kills the entire PGID immediately
                        stdout_str, stderr_str = proc.communicate()
                        rc = int(proc.returncode or 0)
                    finally:
                        if cancel_token is not None:
                            cancel_token.unregister_process(proc)

                if cancel_token is not None and cancel_token.is_cancelled():
                    cancel_token.raise_if_cancelled(
                        provider_id=resolved.provider_id,
                        model_id=descriptor.model_id,
                    )

                if rc != 0:
                    raise LLMProviderError(
                        "CLI_EXECUTION_ERROR",
                        f"Local CLI '{resolved.provider_id}' exited with code {rc}: {stderr_str.strip() or stdout_str.strip()}",
                        status_code=502,
                        provider_id=resolved.provider_id,
                        model_id=descriptor.model_id,
                        details={"returncode": rc},
                        extra_secrets=extra_secrets,
                    )

                raw_cli_out = _extract_cli_text_output(resolved.provider_id, stdout_str, out_file)
                visible_text, think_text = _strip_think_tags(raw_cli_out)
                extracted = ExtractedResponse(
                    content=visible_text,
                    reasoning=think_text,
                    reasoning_channel="think_tag_fallback" if think_text else None,
                    finish_reason="stop",
                )

    parsed_json: Optional[Any] = None
    if response_schema is not None:
        try:
            parsed_json = parse_strict_json_output(extracted.content)
        except Exception as exc:
            raise LLMProviderError(
                "SCHEMA_VALIDATION_ERROR",
                f"Failed to parse structured JSON response: {exc}",
                status_code=422,
                provider_id=resolved.provider_id,
                model_id=descriptor.model_id,
                details={"raw_preview": extracted.content[:240]},
                extra_secrets=extra_secrets,
            ) from exc
        schema_errors = validate_json_against_schema(parsed_json, response_schema)
        if schema_errors:
            raise LLMProviderError(
                "SCHEMA_VALIDATION_ERROR",
                f"Structured JSON failed schema validation: {'; '.join(schema_errors[:5])}",
                status_code=422,
                provider_id=resolved.provider_id,
                model_id=descriptor.model_id,
                details={"violations": schema_errors},
                extra_secrets=extra_secrets,
            )

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    return LLMInvocationResult(
        ok=True,
        provider_id=resolved.provider_id,
        preset_id=resolved.preset_id,
        model_id=descriptor.model_id,
        lane=resolved.lane,
        thinking_requested=norm_intent,
        thinking_applied=None if wire_used == "omit" else norm_intent,
        wire_control_used=wire_used,
        content=extracted.content,
        parsed_json=parsed_json,
        reasoning=extracted.reasoning,
        reasoning_channel=extracted.reasoning_channel,
        tool_calls=extracted.tool_calls,
        opaque_turn_state=extracted.opaque_turn_state,
        finish_reason=extracted.finish_reason,
        usage=extracted.usage,
        elapsed_ms=elapsed_ms,
        descriptor=descriptor,
    )


# ---------------------------------------------------------------------------
# Reusable Cancellable Async Compile Job Manager (Zero Arbitrary Timeouts)
# ---------------------------------------------------------------------------


class CompileJobContext:
    """Context object handed to background compile workers for state/event emission & cancellation."""

    def __init__(
        self,
        *,
        compile_job_id: str,
        cancel_token: CancellationToken,
        manager: "CompileJobManager",
    ) -> None:
        self.compile_job_id = compile_job_id
        self.cancel_token = cancel_token
        self._manager = manager

    def set_state(self, state: str, *, detail: Optional[str] = None) -> None:
        self._manager._transition_state(self.compile_job_id, state, detail=detail)

    def emit_event(self, event_type: str, payload: Optional[Mapping[str, Any]] = None) -> None:
        self._manager._emit_event(self.compile_job_id, event_type, payload=payload)


class CompileJobManager:
    """
    Thread-safe reusable async compile job manager:
      - Mints unique `compile_job_id`
      - Transitions strictly through `queued | compiling | repairing | completed | failed | cancelled`
      - Zero arbitrary wall-clock kill timers
      - Active cancellation aborts sockets, terminates POSIX PGIDs (SIGTERM -> <= 3 s -> SIGKILL
        -> <= 2 s reap), cleans 0o700 scratch dirs, and broadcasts redacted events
    """

    def __init__(self, *, max_events_per_job: int = 500) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._tokens: Dict[str, CancellationToken] = {}
        self._done_events: Dict[str, threading.Event] = {}
        self._subscribers: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}
        self._max_events = max(20, int(max_events_per_job))

    def _snapshot_locked(self, job: Dict[str, Any], *, since_seq: int = 0) -> Dict[str, Any]:
        events = [e for e in job["events"] if int(e["seq"]) > int(since_seq)]
        return {
            "compile_job_id": job["compile_job_id"],
            "kind": job["kind"],
            "state": job["state"],
            "provider_id": job["provider_id"],
            "model_id": job["model_id"],
            "metadata": copy.deepcopy(job["metadata"]),
            "created_at": job["created_at"],
            "started_at": job["started_at"],
            "finished_at": job["finished_at"],
            "result": copy.deepcopy(job["result"]),
            "error": copy.deepcopy(job["error"]),
            "event_count": job["last_seq"],
            "events": copy.deepcopy(events),
        }

    def _emit_event(
        self,
        compile_job_id: str,
        event_type: str,
        *,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> None:
        safe_payload = redact_llm_payload(dict(payload or {}))
        listeners: List[Callable[[Dict[str, Any]], None]] = []
        event_obj: Optional[Dict[str, Any]] = None
        with self._lock:
            job = self._jobs.get(compile_job_id)
            if job is None:
                return
            job["last_seq"] += 1
            event_obj = {
                "seq": job["last_seq"],
                "ts": time.time(),
                "compile_job_id": compile_job_id,
                "state": job["state"],
                "event_type": str(event_type),
                "payload": safe_payload,
            }
            job["events"].append(event_obj)
            if len(job["events"]) > self._max_events:
                del job["events"][: len(job["events"]) - self._max_events]
            listeners = list(self._subscribers.get(compile_job_id) or ())

        if event_obj is not None:
            for cb in listeners:
                try:
                    cb(copy.deepcopy(event_obj))
                except Exception:
                    pass

    def _transition_state(
        self,
        compile_job_id: str,
        new_state: str,
        *,
        detail: Optional[str] = None,
    ) -> None:
        if new_state not in COMPILE_JOB_STATES:
            raise ValueError(f"Invalid compile job state '{new_state}'.")
        with self._lock:
            job = self._jobs.get(compile_job_id)
            if job is None:
                return
            if job["state"] in ("completed", "failed", "cancelled"):
                return
            job["state"] = new_state
            if new_state == "compiling" and job["started_at"] is None:
                job["started_at"] = time.time()
            if new_state in ("completed", "failed", "cancelled"):
                job["finished_at"] = time.time()
        self._emit_event(
            compile_job_id,
            f"state:{new_state}",
            payload={"detail": detail} if detail else None,
        )

    def submit(
        self,
        worker_fn: Callable[[CompileJobContext], Any],
        *,
        kind: str = "compile",
        provider_id: Optional[str] = None,
        model_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        compile_job_id = f"cjob_{secrets.token_hex(8)}"
        token = CancellationToken()
        done_ev = threading.Event()
        safe_meta = redact_llm_payload(dict(metadata or {}))

        job_record: Dict[str, Any] = {
            "compile_job_id": compile_job_id,
            "kind": str(kind or "compile"),
            "state": "queued",
            "provider_id": provider_id,
            "model_id": model_id,
            "metadata": safe_meta,
            "created_at": time.time(),
            "started_at": None,
            "finished_at": None,
            "result": None,
            "error": None,
            "last_seq": 0,
            "events": [],
        }

        with self._lock:
            self._jobs[compile_job_id] = job_record
            self._tokens[compile_job_id] = token
            self._done_events[compile_job_id] = done_ev
            self._subscribers[compile_job_id] = []
            initial_snapshot = self._snapshot_locked(job_record)

        self._emit_event(compile_job_id, "state:queued")
        ctx = CompileJobContext(compile_job_id=compile_job_id, cancel_token=token, manager=self)

        def _runner() -> None:
            try:
                if token.is_cancelled():
                    self._transition_state(compile_job_id, "cancelled", detail=token.reason or "cancelled_before_start")
                    return
                self._transition_state(compile_job_id, "compiling")
                raw_res = worker_fn(ctx)
                if token.is_cancelled():
                    self._transition_state(compile_job_id, "cancelled", detail=token.reason or "operator_cancelled")
                    return
                serialized = raw_res.to_dict() if hasattr(raw_res, "to_dict") else raw_res
                safe_res = redact_llm_payload(serialized)
                with self._lock:
                    j = self._jobs.get(compile_job_id)
                    if j is not None and j["state"] not in ("cancelled", "failed"):
                        j["result"] = safe_res
                self._transition_state(compile_job_id, "completed")
            except LLMProviderError as exc:
                if exc.code == "LLM_REQUEST_CANCELLED" or token.is_cancelled():
                    with self._lock:
                        j = self._jobs.get(compile_job_id)
                        if j is not None:
                            j["error"] = redact_llm_payload(exc.to_dict())
                    self._transition_state(compile_job_id, "cancelled", detail=exc.message)
                else:
                    with self._lock:
                        j = self._jobs.get(compile_job_id)
                        if j is not None:
                            j["error"] = redact_llm_payload(exc.to_dict())
                    self._transition_state(compile_job_id, "failed", detail=exc.message)
            except Exception as exc:
                if token.is_cancelled():
                    self._transition_state(compile_job_id, "cancelled", detail=token.reason or "operator_cancelled")
                else:
                    err_dict = redact_llm_payload(
                        {
                            "ok": False,
                            "code": "COMPILE_WORKER_ERROR",
                            "status_code": 500,
                            "message": scrub_secrets_text(str(exc)),
                        }
                    )
                    with self._lock:
                        j = self._jobs.get(compile_job_id)
                        if j is not None:
                            j["error"] = err_dict
                    self._transition_state(compile_job_id, "failed", detail=err_dict["message"])
            finally:
                done_ev.set()

        thread = threading.Thread(
            target=_runner,
            name=f"platodoom-{compile_job_id}",
            daemon=True,
        )
        thread.start()
        return initial_snapshot

    def get_job(
        self,
        compile_job_id: str,
        *,
        since_seq: int = 0,
    ) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(compile_job_id)
            if job is None:
                return None
            return self._snapshot_locked(job, since_seq=since_seq)

    def list_jobs(
        self,
        *,
        limit: int = 50,
        state: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._jobs.values())
            if state:
                items = [j for j in items if j["state"] == state]
            items.sort(key=lambda j: j["created_at"], reverse=True)
            return [self._snapshot_locked(j) for j in items[: max(1, int(limit))]]

    def subscribe(
        self,
        compile_job_id: str,
        callback: Callable[[Dict[str, Any]], None],
    ) -> None:
        with self._lock:
            subs = self._subscribers.setdefault(compile_job_id, [])
            if callback not in subs:
                subs.append(callback)

    def unsubscribe(
        self,
        compile_job_id: str,
        callback: Callable[[Dict[str, Any]], None],
    ) -> None:
        with self._lock:
            subs = self._subscribers.get(compile_job_id)
            if subs and callback in subs:
                subs.remove(callback)

    def cancel_job(
        self,
        compile_job_id: str,
        *,
        reason: str = "operator_cancelled",
    ) -> Dict[str, Any]:
        with self._lock:
            token = self._tokens.get(compile_job_id)
            job = self._jobs.get(compile_job_id)
            if token is None or job is None:
                return {
                    "ok": False,
                    "compile_job_id": compile_job_id,
                    "code": "COMPILE_JOB_NOT_FOUND",
                }
            prev_state = job["state"]
            if prev_state not in ("completed", "failed", "cancelled"):
                job["state"] = "cancelled"
                job["finished_at"] = time.time()

        cancel_summary = token.cancel(reason=reason)
        if prev_state not in ("completed", "failed", "cancelled"):
            self._emit_event(
                compile_job_id,
                "state:cancelled",
                payload={"reason": reason, **cancel_summary},
            )
        snap = self.get_job(compile_job_id)
        return {
            "ok": True,
            "compile_job_id": compile_job_id,
            "state": snap["state"] if snap else "cancelled",
            "cancel_summary": cancel_summary,
        }

    def wait_for_job(
        self,
        compile_job_id: str,
        *,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            ev = self._done_events.get(compile_job_id)
        if ev is not None:
            ev.wait(timeout=timeout)
        snap = self.get_job(compile_job_id)
        if snap is None:
            raise LLMProviderError(
                "COMPILE_JOB_NOT_FOUND",
                f"Compile job '{compile_job_id}' does not exist.",
                status_code=404,
            )
        return snap

    def shutdown_all(self, reason: str = "manager_shutdown") -> None:
        with self._lock:
            job_ids = list(self._jobs.keys())
        for jid in job_ids:
            self.cancel_job(jid, reason=reason)


_DEFAULT_JOB_MANAGER_LOCK = threading.Lock()
_DEFAULT_JOB_MANAGER: Optional[CompileJobManager] = None


def get_default_compile_job_manager() -> CompileJobManager:
    global _DEFAULT_JOB_MANAGER
    with _DEFAULT_JOB_MANAGER_LOCK:
        if _DEFAULT_JOB_MANAGER is None:
            _DEFAULT_JOB_MANAGER = CompileJobManager()
        return _DEFAULT_JOB_MANAGER


__all__ = [
    "CONNECT_TIMEOUT_SEC",
    "PROBE_TIMEOUT_SEC",
    "WARM_COLAB_PROBE_TIMEOUT_SEC",
    "DEFAULT_CAPABILITY_CACHE_TTL_SEC",
    "MAX_CAPABILITY_CACHE_TTL_SEC",
    "DEFAULT_LANE2_CLI_CONCURRENCY",
    "MAX_LANE2_CLI_CONCURRENCY",
    "DEFAULT_LANE1_API_CONCURRENCY",
    "DEFAULT_LOCAL_GPU_CONCURRENCY",
    "HF_ROUTER_BASE_URL",
    "HF_HUB_API_BASE_URL",
    "HF_ROUTER_DEFAULT_MODEL",
    "HF_ROUTER_DEFAULT_THINKING",
    "ANTHROPIC_MESSAGES_URL",
    "ANTHROPIC_MODELS_URL",
    "ANTHROPIC_API_VERSION",
    "GEMINI_API_BASE_URL",
    "CANONICAL_THINKING_INTENTS",
    "EFFORT_TIERS",
    "MANUAL_WIRE_PROTOCOLS",
    "COMPILE_JOB_STATES",
    "OPENAI_COMPAT_PRESETS",
    "LLMProviderError",
    "ResolvedProvider",
    "ModelCapabilityDescriptor",
    "ExtractedResponse",
    "LLMInvocationResult",
    "collect_configured_secrets",
    "scrub_secrets_text",
    "redact_llm_payload",
    "mask_secret_preview",
    "resolve_provider_credential",
    "save_provider_credential",
    "discover_local_clis",
    "normalize_provider_spec",
    "resolve_auto_provider",
    "resolve_provider",
    "get_llm_providers_status",
    "parse_hf_model_id",
    "parse_agy_models_output",
    "clear_capability_cache",
    "probe_hf_router_capabilities",
    "probe_openrouter_capabilities",
    "probe_anthropic_capabilities",
    "probe_xai_capabilities",
    "probe_ollama_capabilities",
    "probe_lmstudio_capabilities",
    "probe_llamacpp_capabilities",
    "probe_colab_supervisor_capabilities",
    "probe_agy_cli_capabilities",
    "probe_gemini_capabilities",
    "resolve_openai_family_capabilities",
    "resolve_tier3_capabilities",
    "probe_model_capabilities",
    "normalize_thinking_intent",
    "validate_preflight_capabilities",
    "build_hf_router_request",
    "build_openai_compat_request",
    "build_anthropic_request",
    "build_gemini_request",
    "build_agy_cli_command",
    "build_claude_cli_command",
    "build_codex_cli_command",
    "build_gemini_cli_command",
    "inspect_http200_and_sse_errors",
    "extract_reasoning_and_content",
    "append_assistant_turn_with_signatures",
    "parse_strict_json_output",
    "validate_json_against_schema",
    "terminate_process_group_cleanly",
    "CancellationToken",
    "IsolatedScratchDir",
    "get_lane_semaphore",
    "invoke_llm_structured_json",
    "CompileJobContext",
    "CompileJobManager",
    "get_default_compile_job_manager",
]
