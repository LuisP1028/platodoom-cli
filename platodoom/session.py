"""
Interactive Session State, Mid-Session Model & Access Switching, Slash Command Router,
Multi-Turn Tool/Skill/MCP Agent Loop, Real-Time SSE Stream Consumer, Plan vs. Build Mode,
Multi-Conversation Persistence, and Same-GPU Subagent Continuous Batching for platodoom.
Document ID: platodoom_session_859_v1
Governing Standards: platodoom specification (FR-1, FR-2, FR-3, FR-4, AC-1..4), LANGUAGE.md, RULE[user_global]
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import inspect
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request
import uuid
import weakref

from curation.api_client import (
    _open_http_request,
    atomic_write_json,
    compute_dir_slug,
    normalize_colab_endpoint_url,
    probe_colab_health,
    resolve_project_root,
    resolve_serving_bearer_token,
)
from curation.colab_server import validate_model_identifier_syntax
from platodoom.catalog import (
    BUILTIN_MODEL_CATALOG,
    GPU_TIER_SPECS,
    classify_model_family_neutral,
    compact_conversation_messages,
    compile_model_chat_messages,
    get_model_catalog,
    introspect_model_protocol,
    is_vision_capable_model,
    normalize_engine_preference,
    normalize_hardware_tier,
    resolve_model_profile,
    verify_vram_compatibility,
)
from platodoom.config import (
    normalize_colab_launch_mode,
    resolve_platodoom_config,
    resolve_response_cache_dir,
    resolve_user_platodoom_home,
)
from platodoom.leases import (
    acquire_lease,
    heartbeat_lease,
    inspect_endpoint_leases,
    list_all_endpoint_leases,
    mark_endpoint_forced_offline,
    rebind_session_lease,
    release_lease,
    resolve_rotated_endpoint_url,
    try_claim_idle_gpu_for_switch,
)
from platodoom.response_cache import LocalResponseCache, compute_response_cache_key
from scripts.provision_colab_serving import (
    discover_warm_colab_endpoints,
    ensure_colab_serving_endpoint,
    is_directory_daemon_alive,
    is_pid_alive,
    mark_endpoint_offline,
    probe_colab_qwen_endpoint,
    register_colab_qwen_endpoint,
    resolve_platodoom_session_dir,
    terminate_directory_daemon,
)

_ORIG_SESSION_URLOPEN = urllib.request.urlopen

# Optional module-level hook for test monkeypatching (falls back to scripts.omp_qwen_adapter.run_omp_turn)
run_omp_turn: Optional[Callable[..., Any]] = None


def _open_session_http_request(req: urllib.request.Request, timeout: Optional[float] = 30.0) -> Any:
    """Uses keep-alive pooled HTTP client unless urllib.request.urlopen is monkeypatched or timeout is None."""
    if timeout is None or urllib.request.urlopen is not _ORIG_SESSION_URLOPEN:
        return urllib.request.urlopen(req, timeout=timeout)
    return _open_http_request(req, timeout=timeout)

THINK_TAG_RE = re.compile(r"<think>([\s\S]*?)</think>\s*", re.DOTALL)

BUILTIN_SLASH_COMMANDS: Tuple[str, ...] = (
    "/auth",
    "/connect",
    "/films",
    "/plan",
    "/build",
    "/mode",
    "/model",
    "/vision",
    "/attach",
    "/detach",
    "/gpu",
    "/stack",
    "/access",
    "/history",
    "/sessions",
    "/resume",
    "/new",
    "/clear",
    "/rename",
    "/delete-session",
    "/status",
    "/skills",
    "/mcp",
    "/dirs",
    "/compact",
    "/sandcastle",
    "/rsi",
    "/afk",
    "/exit",
    "/quit",
    "/shutdown",
    "/help",
)

_PLACEHOLDER_CONVERSATION_TITLES = frozenset(
    {
        "",
        "new conversation",
        "resumed conversation",
        "interactive terminal session",
        "untitled",
        "untitled session",
        "untitled conversation",
    }
)
_RAW_SLUG_TITLE_RE = re.compile(
    r"^(?:platodoom-chat-[0-9a-f]{4,}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{8,32})$",
    re.IGNORECASE,
)
_DIRECT_SKILL_BANNER_RE = re.compile(r"^\[Direct User Skill Invocation:\s*/([^\]]+)\]", re.IGNORECASE)
_USER_REQUEST_SPLIT_RE = re.compile(r"\nUser Request:\s*\n", re.IGNORECASE)


def is_placeholder_or_raw_title(title: Optional[str]) -> bool:
    """Returns True if `title` is empty, a generic placeholder, or a raw slug/UUID/hex identifier."""
    cleaned = str(title or "").strip()
    if not cleaned:
        return True
    if cleaned.lower() in _PLACEHOLDER_CONVERSATION_TITLES:
        return True
    return bool(_RAW_SLUG_TITLE_RE.match(cleaned))


def _launch_mode_to_ownership_mode(launch_mode: Optional[str]) -> Optional[str]:
    clean = str(launch_mode or "").strip().lower()
    if clean == "manual":
        return "manual_colab"
    if clean == "background":
        return "background_colab"
    if clean == "external":
        return "external"
    return None


def format_endpoint_ownership_label(
    endpoint_url: Optional[str],
    endpoint_launch_mode: Optional[str] = None,
    ownership_mode: Optional[str] = None,
) -> str:
    """Returns canonical human-readable endpoint ownership label for banners and /status."""
    if not str(endpoint_url or "").strip():
        return "Detached"
    lm = str(endpoint_launch_mode or "").strip().lower()
    om = str(ownership_mode or "").strip().lower()
    if lm == "manual" or om == "manual_colab":
        return "Manual Colab"
    if lm == "external" or om == "external":
        return "External Endpoint"
    return "Background Colab (Headless Selenium)"


_MANUAL_URL_EXTRACT_RE = re.compile(r"(https?://[^\s\"'<>]+)", re.IGNORECASE)


def parse_manual_endpoint_input(
    raw_text: str,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parses a manually pasted Colab tunnel URL (bare origin, `/v1`, `/v1/chat/completions`,
    Cell 5 banner output line, `SANDCASTLE_COLAB_ENDPOINT_JSON:{...}`, or `<url> --token <tok>`).
    Returns `(normalized_v1_url, token_override, error_message)` failing fast on invalid syntax.
    """
    text = str(raw_text or "").strip()
    if not text:
        return (
            None,
            None,
            "Empty endpoint URL. Paste the public HTTPS tunnel URL emitted by Colab "
            "(for example: https://<subdomain>.trycloudflare.com or https://<subdomain>.ngrok-free.app).",
        )

    token_override: Optional[str] = None
    candidate_url: Optional[str] = None

    json_marker = re.search(r"SANDCASTLE_COLAB_ENDPOINT_JSON\s*:\s*(\{.*\})", text)
    if json_marker:
        try:
            parsed_obj = json.loads(json_marker.group(1))
            if isinstance(parsed_obj, dict):
                raw_ep = str(parsed_obj.get("endpoint_url") or "").strip()
                if raw_ep:
                    candidate_url = raw_ep
                raw_tok = str(
                    parsed_obj.get("bearer_token") or parsed_obj.get("auth_token") or ""
                ).strip()
                if raw_tok and raw_tok.upper() != "EMPTY" and raw_tok != "[REDACTED]":
                    token_override = raw_tok
        except Exception:
            pass

    if candidate_url is None:
        try:
            tokens = shlex.split(text)
        except ValueError:
            tokens = text.split()

        positional: List[str] = []
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx].strip()
            low = tok.lower()
            if low in ("--token", "-t", "--bearer-token", "--api-key") and idx + 1 < len(tokens):
                val = tokens[idx + 1].strip()
                if val:
                    token_override = val
                idx += 2
                continue
            if low.startswith(("--token=", "--bearer-token=", "--api-key=", "token=")):
                val = tok.split("=", 1)[1].strip()
                if val:
                    token_override = val
                idx += 1
                continue
            positional.append(tok)
            idx += 1

        if positional:
            first_pos = positional[0].strip().strip(".,;()[]<>\"'")
            if first_pos.lower().startswith(("http://", "https://")):
                candidate_url = first_pos
                if token_override is None and len(positional) == 2 and not positional[1].startswith("-"):
                    token_override = positional[1].strip()
            else:
                url_match = _MANUAL_URL_EXTRACT_RE.search(text)
                if url_match:
                    candidate_url = url_match.group(1).strip().rstrip(".,;)]>\"'")
                else:
                    candidate_url = first_pos

    if not candidate_url:
        return (
            None,
            token_override,
            f"Could not find a valid HTTP(S) endpoint URL in {text!r}. "
            "Expected a URL starting with https:// (or http://).",
        )

    if any(ch.isspace() or ord(ch) < 32 for ch in candidate_url):
        return (
            None,
            token_override,
            f"Malformed endpoint URL {candidate_url!r}: contains whitespace or control characters.",
        )

    parsed_u = urllib.parse.urlparse(candidate_url)
    scheme = (parsed_u.scheme or "").lower()
    if scheme not in ("http", "https"):
        return (
            None,
            token_override,
            f"Invalid endpoint URL {candidate_url!r}: scheme must be https:// or http://.",
        )
    if not parsed_u.netloc or not parsed_u.hostname:
        return (
            None,
            token_override,
            f"Invalid endpoint URL {candidate_url!r}: missing hostname.",
        )
    try:
        _ = parsed_u.port
    except ValueError:
        return (
            None,
            token_override,
            f"Invalid endpoint URL {candidate_url!r}: invalid port number.",
        )

    norm_url = normalize_colab_endpoint_url(candidate_url)
    if not norm_url:
        return (
            None,
            token_override,
            f"Invalid endpoint URL {candidate_url!r}: could not normalize to an OpenAI /v1 base URL.",
        )
    return norm_url, token_override, None


def derive_fallback_conversation_title(
    prompt: str,
    max_words: int = 7,
    max_chars: int = 60,
) -> str:
    """
    Produces a clean, deterministic, human-readable fallback title from an opening user message.
    Never returns raw slugs (`platodoom-chat-<hex>`), UUIDs, or empty placeholder strings.
    """
    raw = str(prompt or "").strip()
    if not raw:
        return "General Discussion"

    # Extract concise user request if an expanded direct-skill prompt was stored
    m_skill = _DIRECT_SKILL_BANNER_RE.match(raw)
    if m_skill:
        skill_lbl = m_skill.group(1).strip()
        parts = _USER_REQUEST_SPLIT_RE.split(raw, maxsplit=1)
        if len(parts) == 2 and parts[1].strip():
            raw = f"{skill_lbl}: {parts[1].strip()}"
        else:
            raw = f"{skill_lbl} workflow"

    # Strip fenced code blocks and markdown headings/quotes
    raw = re.sub(r"```[\s\S]*?```", " ", raw)
    first_lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    candidate = first_lines[0] if first_lines else raw
    candidate = re.sub(r"^#+\s*", "", candidate)
    candidate = candidate.strip().strip("\"'`*_")
    if candidate.startswith("/"):
        slash_parts = candidate[1:].split(maxsplit=1)
        if len(slash_parts) == 2 and slash_parts[1].strip():
            candidate = f"{slash_parts[0]}: {slash_parts[1].strip()}"
        elif slash_parts:
            candidate = f"{slash_parts[0]} session"
    candidate = " ".join(candidate.split()).strip()
    if not candidate:
        return "General Discussion"

    words = candidate.split()[: max(1, int(max_words))]
    joined = " ".join(words).strip(" ,;:-")
    if len(joined) > max_chars:
        joined = joined[: max_chars - 1].rsplit(" ", 1)[0].strip(" ,;:-") or joined[:max_chars].strip()
    if not joined or is_placeholder_or_raw_title(joined):
        return "General Discussion"
    return joined


def sanitize_generated_title(raw_text: str) -> Optional[str]:
    """Cleans model-generated title text (stripping <think>, quotes, prefixes, punctuation)."""
    if not raw_text:
        return None
    text = THINK_TAG_RE.sub("", str(raw_text))
    # Also strip unclosed <think> prefix if model truncated mid-reasoning
    if "<think>" in text:
        text = text.split("<think>", 1)[0]
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    cand = lines[0]
    cand = re.sub(r"^(?:title|conversation\s+title|topic|name)\s*[:\-]\s*", "", cand, flags=re.IGNORECASE)
    cand = re.sub(r"^[-*•\d.)\s]+", "", cand)
    cand = cand.strip().strip("\"'`*_").rstrip(".:;!?")
    cand = " ".join(cand.split()).strip()
    if len(cand) < 2 or is_placeholder_or_raw_title(cand):
        return None
    words = cand.split()
    if len(words) > 10:
        cand = " ".join(words[:10])
    if len(cand) > 72:
        cand = cand[:72].rsplit(" ", 1)[0].strip() or cand[:72].strip()
    if len(cand) < 2 or is_placeholder_or_raw_title(cand):
        return None
    return cand


def build_lightweight_title_excerpt(
    user_text: str,
    assistant_text: str = "",
    max_total_chars: int = 1000,
) -> str:
    """
    Constructs a strictly bounded opening excerpt (<= `max_total_chars`, default 1,000 chars)
    from Turn 1 ONLY. Never receives or serializes multi-turn conversation transcripts.
    """
    cap = max(120, int(max_total_chars))
    raw_u = str(user_text or "").strip()
    m_skill = _DIRECT_SKILL_BANNER_RE.match(raw_u)
    if m_skill:
        skill_lbl = m_skill.group(1).strip()
        parts = _USER_REQUEST_SPLIT_RE.split(raw_u, maxsplit=1)
        if len(parts) == 2 and parts[1].strip():
            raw_u = f"/{skill_lbl} {parts[1].strip()}"
        else:
            raw_u = f"/{skill_lbl}"
    clean_user = " ".join(raw_u.split()).strip()
    clean_asst = " ".join(THINK_TAG_RE.sub("", str(assistant_text or "")).split()).strip()

    user_prefix = "User: "
    asst_prefix = "\nAssistant: "

    if not clean_asst:
        u_budget = max(1, cap - len(user_prefix))
        return f"{user_prefix}{clean_user[:u_budget]}"[:cap]

    # Allocate ~65% to user prompt and ~35% to brief assistant excerpt, strictly <= cap
    u_budget = min(len(clean_user), max(80, int((cap - len(user_prefix) - len(asst_prefix)) * 0.65)))
    u_slice = clean_user[:u_budget]
    remaining = cap - len(user_prefix) - len(u_slice) - len(asst_prefix)
    if remaining <= 20:
        return f"{user_prefix}{clean_user[: max(1, cap - len(user_prefix))]}"[:cap]
    a_slice = clean_asst[:remaining]
    result = f"{user_prefix}{u_slice}{asst_prefix}{a_slice}"
    return result[:cap]


def generate_lightweight_conversation_title(
    endpoint_url: str,
    bearer_token: Optional[str],
    model_id: str,
    user_text: str,
    assistant_text: str = "",
    *,
    timeout_sec: float = 8.0,
    max_input_chars: int = 1000,
) -> Dict[str, Any]:
    """
    Requests a concise 3-7 word conversation title directly from the active OpenAI-compatible
    Colab endpoint using ONLY a strictly bounded Turn-1 excerpt (<= 1,000 chars, max_tokens=24).
    Failure-isolated: never raises unhandled exceptions into the interactive chat loop.
    """
    t0 = time.perf_counter()
    norm_url = normalize_colab_endpoint_url(str(endpoint_url or "").strip())
    excerpt = build_lightweight_title_excerpt(
        user_text,
        assistant_text,
        max_total_chars=min(int(max_input_chars), 1000),
    )
    if not norm_url or not excerpt.strip():
        return {
            "ok": False,
            "title": None,
            "input_chars": len(excerpt),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "error": "Missing endpoint_url or empty opening excerpt for title generation.",
        }

    url = f"{norm_url.rstrip('/')}/chat/completions"
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
    }
    tok = str(bearer_token or "").strip()
    if tok and tok.upper() != "EMPTY":
        headers["Authorization"] = f"Bearer {tok}"

    base_payload: Dict[str, Any] = {
        "model": str(model_id or "default"),
        "messages": [
            {
                "role": "system",
                "content": (
                    "Write a concise 3-7 word plain-text title summarizing this conversation topic. "
                    "Output ONLY the title text without quotes, labels, markdown, or random IDs."
                ),
            },
            {"role": "user", "content": excerpt},
        ],
        "max_tokens": 24,
        "temperature": 0.2,
        "stream": False,
    }

    last_err: Optional[str] = None
    for include_thinking_kwarg in (True, False):
        payload = dict(base_payload)
        if include_thinking_kwarg:
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with _open_session_http_request(req, timeout=float(timeout_sec)) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw_body)
            choices = data.get("choices") if isinstance(data, dict) else None
            if isinstance(choices, list) and choices:
                msg = choices[0].get("message") if isinstance(choices[0], dict) else {}
                raw_title = str((msg or {}).get("content") or choices[0].get("text") or "").strip()
                cleaned = sanitize_generated_title(raw_title)
                if cleaned:
                    return {
                        "ok": True,
                        "title": cleaned,
                        "input_chars": len(excerpt),
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                        "error": None,
                    }
                last_err = f"Model returned unusable title output: {raw_title[:80]!r}"
            else:
                last_err = "Title response contained no choices"
            break
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code}: {exc.reason}"
            if include_thinking_kwarg and exc.code in (400, 422):
                continue
            break
        except Exception as exc:
            last_err = str(exc)
            break

    return {
        "ok": False,
        "title": None,
        "input_chars": len(excerpt),
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "error": last_err or "Title generation failed",
    }

VALID_ACCESS_MODES: Tuple[str, ...] = (
    "read-only",
    "workspace-write",
    "full-access",
    "confirm-writes",
)
VALID_WORKFLOW_MODES: Tuple[str, ...] = ("plan", "build")


class WarmVisionMismatchError(RuntimeError):
    """Raised when --vision is explicitly requested against a warm text-only (--language-model-only) endpoint."""


def _resolve_hardware_tier_info(raw_tier: Optional[str]) -> Tuple[str, float, str, int]:
    """Resolves `(canonical_tier, usable_vram_gib, memory_type, 0)` directly from SSOT `platodoom.catalog.GPU_TIER_SPECS`."""
    norm = normalize_hardware_tier(raw_tier or "T4")
    spec = GPU_TIER_SPECS[norm]
    usable_vram = float(spec.get("usable_vram_gib", spec.get("vram_gb", 15.0)))
    return (
        norm,
        usable_vram,
        str(spec.get("memory_type", "VRAM")),
        0,
    )


def _generate_bearer_token() -> str:
    from platodoom.security import generate_ephemeral_tunnel_token

    return generate_ephemeral_tunnel_token()


def _resolve_config(
    cli_overrides: Optional[Dict[str, Any]] = None,
    cwd: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return resolve_platodoom_config(cli_overrides=cli_overrides, cwd=cwd, env=env)


def classify_model_family(
    identifier: str,
    override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Classifies model architecture family across Qwen4 MoE, Qwen3.5, Qwen3, DeepSeek, and generic CausalLM."""
    ovr = override or {}
    res = classify_model_family_neutral(
        identifier,
        model_config=ovr if ovr else None,
    )
    fam_name = str(res.get("architecture_family") or "").lower()
    mt_name = str(res.get("model_type") or "").lower()
    arch_name = str(res.get("architecture") or "")
    is_qwen4 = (
        fam_name == "qwen4_moe"
        or mt_name in ("qwen4_moe", "qwen4_moe_text", "qwen4")
        or arch_name == "Qwen4MoeForConditionalGeneration"
    )
    out = dict(res)
    out["is_qwen4_family"] = is_qwen4
    if is_qwen4:
        out["is_qwen35_family"] = False
        out["architecture_family"] = "qwen4_moe"
        out["vocab_size"] = int(out.get("vocab_size") or 248320)
    out["stop_token_ids"] = list(out.get("eos_token_ids") or [])
    return out


def _fallback_classify_family(identifier: str, override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Backward-compatible wrapper delegating strictly to SSOT `platodoom.catalog.classify_model_family_neutral`."""
    return classify_model_family(identifier, override)


def _get_catalog(config: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    return get_model_catalog(config)


def _resolve_model_profile(alias_or_hf_id: str, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return resolve_model_profile(alias_or_hf_id, config)


def _verify_vram_compatibility(
    model_alias: str,
    available_vram_gb: float,
    config: Optional[Dict[str, Any]] = None,
    *,
    active_gpu_tier: Optional[str] = None,
    precision: Optional[str] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    host_ram_avail_gib: Optional[float] = None,
    disk_free_gib: Optional[float] = None,
    enable_vision: bool = False,
) -> Dict[str, Any]:
    return verify_vram_compatibility(
        model_alias,
        available_vram_gb,
        config,
        active_gpu_tier=active_gpu_tier,
        precision=precision,
        engine_preference=engine_preference,
        gguf_repo_id=gguf_repo_id,
        gguf_file=gguf_file,
        host_ram_avail_gib=host_ram_avail_gib,
        disk_free_gib=disk_free_gib,
        enable_vision=enable_vision,
    )


def _introspect_model_protocol(hf_repo_id_or_alias: str, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return introspect_model_protocol(hf_repo_id_or_alias, config=config)


def _normalize_openai_http_tool_calls(
    messages: List[Dict[str, Any]],
    output_format: str = "openai_http",
) -> List[Dict[str, Any]]:
    """Ensures assistant.tool_calls[].function.arguments is a JSON str with zero extra top-level keys for vLLM HTTP."""
    if output_format != "openai_http":
        return messages
    out: List[Dict[str, Any]] = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        m_copy = dict(msg)
        if m_copy.get("role") == "assistant" and isinstance(m_copy.get("tool_calls"), list):
            norm_tcs: List[Dict[str, Any]] = []
            for tc in m_copy["tool_calls"]:
                if not isinstance(tc, dict):
                    continue
                tc_copy = dict(tc)
                fn = dict(tc_copy.get("function") or {})
                raw_name = fn.get("name") or tc_copy.get("name") or ""
                raw_a = fn.get("arguments") if "arguments" in fn else tc_copy.get("arguments", {})
                if isinstance(raw_a, (dict, list)):
                    arg_str = json.dumps(raw_a, ensure_ascii=False)
                elif raw_a is None:
                    arg_str = "{}"
                else:
                    arg_str = str(raw_a)
                fn["name"] = str(raw_name)
                fn["arguments"] = arg_str
                tc_copy["function"] = fn
                tc_copy.pop("arguments", None)
                tc_copy.pop("name", None)
                norm_tcs.append(tc_copy)
            m_copy["tool_calls"] = norm_tcs
        out.append(m_copy)
    return out


def _compile_model_chat_messages(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]],
    protocol_profile: Dict[str, Any],
    enable_thinking: Optional[bool] = None,
    *,
    output_format: str = "openai_http",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    try:
        comp_msgs, comp_kwargs = compile_model_chat_messages(
            messages=messages,
            tools=tools,
            protocol_profile=protocol_profile,
            enable_thinking=enable_thinking,
            output_format=output_format,
        )
    except TypeError:
        comp_msgs, comp_kwargs = compile_model_chat_messages(
            messages=messages,
            tools=tools,
            protocol_profile=protocol_profile,
            enable_thinking=enable_thinking,
        )
    comp_kwargs = dict(comp_kwargs)
    if "enable_thinking" in comp_kwargs:
        et_val = comp_kwargs.pop("enable_thinking")
        if et_val is not None:
            ctk = dict(comp_kwargs.get("chat_template_kwargs") or {})
            ctk.setdefault("enable_thinking", bool(et_val))
            comp_kwargs["chat_template_kwargs"] = ctk
    return _normalize_openai_http_tool_calls(comp_msgs, output_format=output_format), comp_kwargs


def _resolve_effective_max_model_len(
    profile: Mapping[str, Any],
    gpu_tier: Optional[str] = None,
    *,
    explicit_max_model_len: Optional[int] = None,
) -> int:
    """
    Returns an informational local context window for conversation compaction before live `/v1/models`
    telemetry arrives, never imposing a GPU-tier clamp. Outbound engine launch/switch requests pass
    `max_model_len` ONLY when explicitly requested by the operator (`explicit_max_model_len`).
    """
    _ = gpu_tier
    if explicit_max_model_len is not None and int(explicit_max_model_len) > 0:
        return int(explicit_max_model_len)
    for key in ("native_max_position_embeddings", "max_model_len"):
        raw = profile.get(key)
        if isinstance(raw, (int, float)) and not isinstance(raw, bool) and int(raw) > 0:
            return int(raw)
    mt = str(profile.get("model_type") or "").strip().lower()
    arch = str(profile.get("architecture") or "").strip()
    if mt in ("qwen4_moe", "qwen4_moe_text") or arch == "Qwen4MoeForConditionalGeneration":
        return 1048576
    return 32768


def _session_is_vision_capable(model_alias: str, config: Optional[Dict[str, Any]] = None) -> bool:
    return bool(is_vision_capable_model(model_alias, config=config))


def _extract_probe_model_vision_and_context(
    probe: Optional[Mapping[str, Any]],
    *,
    record: Optional[Mapping[str, Any]] = None,
    target_model: Optional[str] = None,
) -> Tuple[Optional[bool], Optional[int]]:
    """Extracts live `(vision_enabled, active_context_length)` from `/v1/models` & `/health` probe metadata."""
    vision_val: Optional[bool] = None
    ctx_val: Optional[int] = None

    details = (probe or {}).get("model_details") if isinstance(probe, Mapping) else None
    matched_rec: Optional[Mapping[str, Any]] = None
    if isinstance(details, Mapping) and details:
        clean_target = str(target_model or "").split("@", 1)[0].strip().lower()
        if clean_target:
            for k, v in details.items():
                if not isinstance(v, Mapping):
                    continue
                k_low = str(k).strip().lower()
                root_low = str(v.get("root") or "").strip().lower()
                if k_low == clean_target or root_low == clean_target or clean_target in k_low:
                    matched_rec = v
                    break
        if matched_rec is None:
            for v in details.values():
                if isinstance(v, Mapping):
                    matched_rec = v
                    break

    if isinstance(matched_rec, Mapping):
        if isinstance(matched_rec.get("vision"), bool):
            vision_val = bool(matched_rec["vision"])
        else:
            in_mods = matched_rec.get("input_modalities") or matched_rec.get("input")
            if isinstance(in_mods, (list, tuple)) and len(in_mods) > 0:
                vision_val = "image" in [str(m).strip().lower() for m in in_mods]
            elif str(matched_rec.get("modality") or "").strip().lower() in ("multimodal", "vision", "vlm"):
                vision_val = True
        for len_key in ("active_context_length", "max_model_len", "context_length", "contextWindow"):
            raw_len = matched_rec.get(len_key)
            if isinstance(raw_len, (int, float)) and not isinstance(raw_len, bool) and int(raw_len) > 0:
                ctx_val = int(raw_len)
                break

    if isinstance(probe, Mapping):
        if vision_val is None and isinstance(probe.get("vision"), bool):
            vision_val = bool(probe["vision"])
        if ctx_val is None:
            for len_key in ("active_context_length", "max_model_len"):
                raw_p_len = probe.get(len_key)
                if isinstance(raw_p_len, (int, float)) and not isinstance(raw_p_len, bool) and int(raw_p_len) > 0:
                    ctx_val = int(raw_p_len)
                    break

    if isinstance(record, Mapping):
        if vision_val is None:
            for rk in ("vision", "warm_vision_enabled", "enable_vision"):
                if isinstance(record.get(rk), bool):
                    vision_val = bool(record[rk])
                    break
            if vision_val is None:
                rec_mods = record.get("input_modalities") or record.get("input")
                if isinstance(rec_mods, (list, tuple)) and len(rec_mods) > 0:
                    vision_val = "image" in [str(m).strip().lower() for m in rec_mods]
        if ctx_val is None:
            for len_key in ("active_context_length", "max_model_len"):
                raw_r_len = record.get(len_key)
                if isinstance(raw_r_len, (int, float)) and not isinstance(raw_r_len, bool) and int(raw_r_len) > 0:
                    ctx_val = int(raw_r_len)
                    break

    return vision_val, ctx_val


def _compact_messages(messages: List[Dict[str, Any]], max_model_len: int = 32768, threshold_ratio: float = 0.80) -> List[Dict[str, Any]]:
    return compact_conversation_messages(messages, max_model_len=max_model_len, threshold_ratio=threshold_ratio)


def _discover_capabilities(
    workspace_dir: Path,
    home_dir: Optional[Path] = None,
    *,
    include_global: bool = False,
    include_global_mcp: Optional[bool] = None,
) -> Dict[str, Any]:
    try:
        from platodoom.discovery import discover_workspace_capabilities

        return discover_workspace_capabilities(
            workspace_dir,
            home_dir=home_dir,
            include_global=include_global,
            include_global_mcp=include_global_mcp,
        )
    except ImportError:
        return {
            "include_global": bool(include_global),
            "include_global_mcp": bool(include_global if include_global_mcp is None else include_global_mcp),
            "instructions": [],
            "skills": {},
            "commands": {},
            "mcp_servers": {},
            "elapsed_ms": 0.1,
        }


def _build_compass(
    workspace_dir: Path,
    capabilities: Dict[str, Any],
    max_tokens: int = 450,
    *,
    include_skills: bool = False,
) -> str:
    try:
        from platodoom.discovery import build_zero_turn_workspace_compass

        return build_zero_turn_workspace_compass(
            workspace_dir,
            capabilities=capabilities,
            max_tokens=max_tokens,
            include_skills=include_skills,
        )
    except ImportError:
        return (
            f"# Zero-Turn Workspace Compass\n"
            f"- Working Directory: {workspace_dir}\n"
            f"- Discovered Skills: {len(capabilities.get('skills', {}))}\n"
            f"- Discovered MCP Servers: {len(capabilities.get('mcp_servers', {}))}\n"
        )


def list_active_sessions() -> List[Dict[str, Any]]:
    """Lists active interactive and pipeline sessions from `~/.platodoom/sessions/`."""
    try:
        from platodoom.swarm import list_active_sessions as _swarm_list_sessions

        return _swarm_list_sessions()
    except ImportError:
        sessions: List[Dict[str, Any]] = []
        home_raw = os.environ.get("PLATODOOM_CONFIG_DIR") or os.environ.get("PLATODOOM_HOME")
        plato_home = Path(home_raw).expanduser().resolve() if home_raw else (Path.home() / ".platodoom").resolve()
        sess_root = plato_home / "sessions"
        if sess_root.is_dir():
            for ep_file in sorted(sess_root.glob("*/endpoint.json")):
                try:
                    data = json.loads(ep_file.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        sessions.append(data)
                except Exception:
                    continue
        return sessions


_PRESERVED_PERSISTENCE_KEYS: Tuple[str, ...] = (
    "session_id",
    "session_slug",
    "title",
    "model_alias",
    "active_model",
    "model",
    "model_id",
    "hf_repo_id",
    "gpu_tier",
    "gpu",
    "workflow_mode",
    "access_mode",
    "previous_write_access_mode",
    "workspace_dir",
    "stateful_cwd",
    "workspace_roots",
    "created_at",
    "updated_at",
    "updated_at_epoch",
    "updated_at_ns",
    "turn_count",
    "estimated_tokens",
    "message_count",
    "total_message_count",
    "role",
    "content",
    "reasoning_content",
    "tool_calls",
    "tool_call_id",
    "name",
    "type",
    "id",
    "index",
    "function",
    "arguments",
    "event",
    "timestamp",
    "endpoint_url",
    "storage_uri",
)

_SENSITIVE_PERSISTENCE_KEYS = {
    "bearer_token",
    "auth_token",
    "api_key",
    "tunnel_token",
    "hf_token",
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
}


_INLINE_PERSISTENCE_SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_\-]{16,}|hf_[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{30,}|ya29\.[0-9A-Za-z_\-]{16,})\b"
)


def _redact_persistence_payload(
    obj: Any,
    preserve_keys: Tuple[str, ...] = (),
) -> Any:
    """
    Recursively redacts secrets, API keys, DB credential URIs, prose passwords, PEM keys,
    and tokens from persistence payloads (session.json, messages.json, transcript.jsonl)
    before writing to disk (FR-4.1, FS-017 ERR-11).
    """
    try:
        from platodoom.security import redact_env_secrets, redact_secrets_strict
    except ImportError:
        def redact_env_secrets(text: str, env: Optional[Dict[str, str]] = None) -> str:
            return text

        def redact_secrets_strict(
            text: str,
            env: Optional[Mapping[str, str]] = None,
            *,
            placeholder: str = "[REDACTED_SECRET]",
            collect_literals: Optional[Any] = None,
        ) -> Tuple[str, int]:
            return text, 0

    preserved_set = set(_PRESERVED_PERSISTENCE_KEYS) | set(preserve_keys or ())

    def _walk(val: Any) -> Any:
        if isinstance(val, str):
            redacted_str, _ = redact_secrets_strict(val, placeholder="<REDACTED_SECRET>")
            redacted_str = redact_env_secrets(redacted_str)
            return _INLINE_PERSISTENCE_SECRET_RE.sub("<REDACTED_SECRET>", redacted_str)
        if isinstance(val, list):
            return [_walk(item) for item in val]
        if isinstance(val, tuple):
            return [_walk(item) for item in val]
        if isinstance(val, dict):
            out: Dict[str, Any] = {}
            for k, v in val.items():
                k_str = str(k)
                if k_str.lower() in _SENSITIVE_PERSISTENCE_KEYS and k_str not in preserved_set:
                    out[k_str] = "[REDACTED]" if v else v
                else:
                    out[k_str] = _walk(v)
            return out
        return val

    return _walk(obj)


def _close_omp_rpc_session_box(box: List[Any]) -> None:
    """Finalizer helper that terminates any persistent OmpRpcSession without retaining a strong ref to PlatoSession."""
    sess_obj = box[0] if box else None
    if box:
        box[0] = None
    if sess_obj is not None:
        try:
            sess_obj.close()
        except Exception:
            pass


def _ensure_dir_0700(dir_path: Path) -> Path:
    dir_path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(dir_path), 0o700)
    except OSError:
        pass
    return dir_path


def _atomic_write_json_0600(target_path: Path | str, payload: Any) -> Path:
    """Atomically writes JSON payload with 0600 file permissions and 0700 parent directory permissions."""
    resolved = Path(target_path).expanduser().resolve()
    _ensure_dir_0700(resolved.parent)
    try:
        if resolved.parent.parent.name in ("sessions", ".platodoom"):
            os.chmod(str(resolved.parent.parent), 0o700)
    except OSError:
        pass
    try:
        from platodoom.config import atomic_write_json as _cfg_atomic_write_json

        return _cfg_atomic_write_json(resolved, payload, mode=0o600)
    except (ImportError, TypeError):
        try:
            atomic_write_json(resolved, payload, mode=0o600)
        except TypeError:
            atomic_write_json(resolved, payload)
        try:
            os.chmod(str(resolved), 0o600)
        except OSError:
            pass
        return resolved


def estimate_messages_tokens(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
) -> int:
    """Estimates token count of an OpenAI-format message list (`len(text) // 4`)."""
    try:
        from platodoom.catalog import estimate_messages_tokens as _cat_est

        return _cat_est(messages, tools=tools)
    except ImportError:
        total_chars = 0
        for msg in messages or []:
            if not isinstance(msg, dict):
                continue
            total_chars += len(str(msg.get("role") or "")) + 4
            if msg.get("content") is not None:
                total_chars += len(str(msg.get("content") or ""))
            if msg.get("reasoning_content") is not None:
                total_chars += len(str(msg.get("reasoning_content") or ""))
            if msg.get("tool_calls") is not None:
                try:
                    total_chars += len(json.dumps(msg.get("tool_calls"), ensure_ascii=False))
                except Exception:
                    total_chars += len(str(msg.get("tool_calls")))
        if tools:
            try:
                total_chars += len(json.dumps(tools, ensure_ascii=False))
            except Exception:
                total_chars += len(str(tools))
        return max(1, total_chars // 4) if total_chars > 0 else 0


def _resolve_effective_sessions_root(
    sessions_root: Optional[Path | str] = None,
    env: Optional[Dict[str, str]] = None,
) -> Path:
    if sessions_root is not None:
        root = Path(sessions_root).expanduser().resolve()
        return _ensure_dir_0700(root)
    try:
        from platodoom.config import resolve_sessions_root_dir

        return resolve_sessions_root_dir(env=env)
    except ImportError:
        eff_env = env if env is not None else os.environ
        home_raw = eff_env.get("PLATODOOM_CONFIG_DIR") or eff_env.get("PLATODOOM_HOME")
        plato_home = Path(home_raw).expanduser().resolve() if home_raw else (Path.home() / ".platodoom").resolve()
        sess_dir = plato_home / "sessions"
        _ensure_dir_0700(plato_home)
        return _ensure_dir_0700(sess_dir)


def _reconstruct_messages_and_meta_from_transcript(
    transcript_path: Path | str,
    session_meta: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Internal helper that rebuilds both the OpenAI-format `messages` list and recovered session metadata
    from `transcript.jsonl` when `session.json` or `messages.json` is missing or corrupted (FR-4.1).
    """
    t_path = Path(transcript_path).expanduser().resolve()
    recovered_meta: Dict[str, Any] = dict(session_meta or {})
    reconstructed: List[Dict[str, Any]] = []

    if t_path.is_file():
        try:
            raw_lines = t_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            raw_lines = []

        for line in raw_lines:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                rec = json.loads(stripped)
            except Exception:
                continue
            if not isinstance(rec, dict):
                continue

            for meta_key in (
                "session_id",
                "session_slug",
                "title",
                "model_alias",
                "active_model",
                "model_id",
                "hf_repo_id",
                "gpu_tier",
                "workflow_mode",
                "access_mode",
                "workspace_dir",
            ):
                if rec.get(meta_key):
                    if meta_key == "title":
                        cur_title = str(recovered_meta.get("title") or "").strip()
                        new_title = str(rec["title"]).strip()
                        if new_title and (not cur_title or cur_title in ("New Conversation", "Interactive Terminal Session") or new_title not in ("New Conversation", "Interactive Terminal Session")):
                            recovered_meta["title"] = new_title
                    elif meta_key in ("active_model", "model_alias", "model_id", "hf_repo_id", "gpu_tier", "workflow_mode", "access_mode"):
                        recovered_meta[meta_key] = rec[meta_key]
                    elif not recovered_meta.get(meta_key):
                        recovered_meta[meta_key] = rec[meta_key]
            if rec.get("timestamp"):
                recovered_meta["updated_at"] = rec["timestamp"]
                if not recovered_meta.get("created_at"):
                    recovered_meta["created_at"] = rec["timestamp"]
            if rec.get("event") in ("mode_change", "mode_switch", "workflow_mode_change", "access_mode_change"):
                if rec.get("workflow_mode"):
                    recovered_meta["workflow_mode"] = rec["workflow_mode"]
                if rec.get("access_mode"):
                    recovered_meta["access_mode"] = rec["access_mode"]
                continue
            if rec.get("event") == "model_switch":
                if rec.get("active_model"):
                    recovered_meta["active_model"] = rec["active_model"]
                    recovered_meta["model_alias"] = rec["active_model"]
                    recovered_meta["model"] = rec["active_model"]
                continue
            if rec.get("event") == "session_rename":
                if rec.get("title"):
                    recovered_meta["title"] = str(rec["title"]).strip()
                continue

            ev_type = rec.get("event")
            if ev_type == "user_message" or (rec.get("role") == "user" and "content" in rec):
                content = str(rec.get("content") or "")
                reconstructed.append({"role": "user", "content": content})
            elif ev_type == "assistant_message" or (rec.get("role") == "assistant" and ("content" in rec or "tool_calls" in rec)):
                msg_obj: Dict[str, Any] = {
                    "role": "assistant",
                    "content": str(rec.get("content") or ""),
                }
                if rec.get("reasoning_content"):
                    msg_obj["reasoning_content"] = rec["reasoning_content"]
                if isinstance(rec.get("tool_calls"), list) and rec["tool_calls"]:
                    msg_obj["tool_calls"] = rec["tool_calls"]
                reconstructed.append(msg_obj)
            elif ev_type == "tool_result" or rec.get("role") == "tool":
                reconstructed.append(
                    {
                        "role": "tool",
                        "tool_call_id": str(rec.get("tool_call_id") or rec.get("id") or "call_recovered"),
                        "name": str(rec.get("name") or rec.get("tool") or "tool"),
                        "content": str(rec.get("content") if "content" in rec else rec.get("output") or ""),
                    }
                )
            elif ev_type == "turn_cancelled":
                c_txt = str(rec.get("partial_text") or rec.get("content") or "").strip()
                c_reas = str(rec.get("reasoning_content") or rec.get("reasoning") or "").strip()
                has_preceding_user = bool(reconstructed and reconstructed[-1].get("role") == "user")
                if has_preceding_user or c_txt or c_reas:
                    msg_obj = {
                        "role": "assistant",
                        "content": (
                            f"{c_txt}\n\n[Interrupted by user]"
                            if c_txt
                            else "[Response interrupted by user]"
                        ),
                        "interrupted": True,
                    }
                    if c_reas:
                        msg_obj["reasoning_content"] = c_reas
                    if isinstance(rec.get("reasoning_steps"), list) and rec["reasoning_steps"]:
                        msg_obj["reasoning_steps"] = rec["reasoning_steps"]
                    reconstructed.append(msg_obj)
            elif rec.get("role") == "system" and "content" in rec:
                if not reconstructed:
                    reconstructed.append({"role": "system", "content": str(rec["content"])})
            elif "user_message" in rec or "assistant_reply" in rec:
                if rec.get("user_message"):
                    reconstructed.append({"role": "user", "content": str(rec["user_message"])})
                if rec.get("assistant_reply") is not None:
                    reconstructed.append({"role": "assistant", "content": str(rec["assistant_reply"])})
            elif isinstance(rec.get("messages"), list):
                reconstructed = [dict(m) for m in rec["messages"] if isinstance(m, dict)]

    slug = str(recovered_meta.get("session_slug") or t_path.parent.name)
    recovered_meta.setdefault("session_slug", slug)
    recovered_meta.setdefault("session_id", slug.replace("platodoom-chat-", ""))
    model_alias = str(
        recovered_meta.get("active_model")
        or recovered_meta.get("model_alias")
        or recovered_meta.get("model")
        or "qwen3.8-27b"
    )
    recovered_meta.setdefault("active_model", model_alias)
    recovered_meta.setdefault("model_alias", model_alias)
    recovered_meta.setdefault("model", model_alias)
    recovered_meta.setdefault("workflow_mode", "plan" if recovered_meta.get("access_mode") == "read-only" else "build")
    recovered_meta.setdefault("access_mode", "read-only" if recovered_meta.get("workflow_mode") == "plan" else "confirm-writes")

    if not recovered_meta.get("title") or recovered_meta.get("title") in ("New Conversation", "Interactive Terminal Session"):
        for m in reconstructed:
            if m.get("role") == "user" and str(m.get("content") or "").strip():
                first_line = str(m["content"]).strip().splitlines()[0].strip()
                recovered_meta["title"] = first_line[:60]
                break
        else:
            recovered_meta["title"] = "Recovered Conversation"

    user_turns = sum(1 for m in reconstructed if m.get("role") == "user")
    recovered_meta["turn_count"] = max(int(recovered_meta.get("turn_count") or 0), user_turns)
    recovered_meta["message_count"] = len(reconstructed)
    recovered_meta["estimated_tokens"] = estimate_messages_tokens(reconstructed)
    if isinstance(session_meta, dict):
        session_meta.update(recovered_meta)
    return reconstructed, recovered_meta


def reconstruct_messages_from_transcript(
    transcript_path: Path | str,
    session_meta: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Rebuilds the OpenAI-format `messages` list from `transcript.jsonl` when `messages.json` is missing
    or corrupted (FR-4.1). If `session_meta` is passed as a dict, populates recovered metadata in-place.
    """
    reconstructed, _ = _reconstruct_messages_and_meta_from_transcript(
        transcript_path=transcript_path,
        session_meta=session_meta,
    )
    return reconstructed


def list_saved_sessions(
    sessions_root: Optional[Path | str] = None,
    *,
    human_only: bool = False,
    extra_sessions_roots: Optional[Sequence[Path | str]] = None,
    warnings_out: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Lists persisted conversations in `~/.platodoom/sessions/` ordered by `updated_at` descending
    with 1-based `"index"` keys in `<= 20 ms` without network probes (FR-4.1, FR-4.2, FS-019 §5.2).

    When `human_only=True`:
      - Excludes internal/swarm/verification/non-interactive directories and 0-turn empty shells.
      - Excludes ephemeral temp test workspaces when the sessions root itself is non-ephemeral.
      - Skips corrupt/unreadable session directories with visible warnings in `warnings_out`.
      - Upgrades missing, placeholder, or raw `platodoom-chat-<hex>` titles from the opening user prompt.
    """
    from platodoom.swarm import _is_path_in_ephemeral_temp

    primary_root = _resolve_effective_sessions_root(sessions_root=sessions_root)
    roots_to_scan: List[Path] = []
    seen_roots: set[str] = set()
    for raw_r in (primary_root, *(extra_sessions_roots or ())):
        if raw_r is None or not str(raw_r).strip():
            continue
        rp = Path(str(raw_r)).expanduser().resolve()
        rkey = str(rp)
        if rkey not in seen_roots and rp.is_dir():
            seen_roots.add(rkey)
            roots_to_scan.append(rp)

    if not roots_to_scan:
        return []

    by_slug: Dict[str, Dict[str, Any]] = {}

    for scan_root in roots_to_scan:
        scan_root_is_ephemeral = _is_path_in_ephemeral_temp(scan_root)
        try:
            children = sorted(scan_root.iterdir())
        except OSError as exc:
            if warnings_out is not None:
                warnings_out.append({"state_dir": str(scan_root), "slug": "", "error": str(exc)})
            continue

        for child in children:
            if not child.is_dir():
                continue
            if "-sub-" in child.name:
                continue
            if human_only and not child.name.startswith("platodoom-chat-"):
                continue

            session_file = child / "session.json"
            messages_file = child / "messages.json"
            transcript_file = child / "transcript.jsonl"
            endpoint_file = child / "endpoint.json"

            if not (session_file.is_file() or messages_file.is_file() or transcript_file.is_file() or endpoint_file.is_file()):
                continue

            meta: Dict[str, Any] = {}
            corrupt_session = False
            corrupt_reason: Optional[str] = None
            if session_file.is_file():
                try:
                    loaded_meta = json.loads(session_file.read_text(encoding="utf-8"))
                    if isinstance(loaded_meta, dict):
                        meta = loaded_meta
                    else:
                        corrupt_session = True
                        corrupt_reason = "session.json is not a JSON object"
                except Exception as exc:
                    corrupt_session = True
                    corrupt_reason = f"corrupt session.json ({exc})"

            sess_type = str(meta.get("session_type") or "interactive").strip().lower()
            if sess_type == "subagent":
                continue
            if human_only and sess_type != "interactive":
                continue

            if not meta and endpoint_file.is_file():
                try:
                    ep_data = json.loads(endpoint_file.read_text(encoding="utf-8"))
                    if isinstance(ep_data, dict):
                        meta = dict(ep_data)
                except Exception:
                    pass

            messages: List[Dict[str, Any]] = []
            corrupt_messages = False
            raw_title_check = str(meta.get("title") or "").strip()
            need_messages_inspection = (
                corrupt_session
                or not meta
                or meta.get("turn_count") is None
                or is_placeholder_or_raw_title(raw_title_check)
                or (human_only and int(meta.get("turn_count") or 0) == 0)
            )
            if need_messages_inspection and messages_file.is_file():
                try:
                    loaded_msgs = json.loads(messages_file.read_text(encoding="utf-8"))
                    if isinstance(loaded_msgs, list):
                        messages = [m for m in loaded_msgs if isinstance(m, dict)]
                    else:
                        corrupt_messages = True
                except Exception as exc:
                    corrupt_messages = True
                    if corrupt_reason is None:
                        corrupt_reason = f"corrupt messages.json ({exc})"

            if (corrupt_session or corrupt_messages or not meta or (need_messages_inspection and not messages)) and transcript_file.is_file():
                try:
                    rec_msgs, rec_meta = _reconstruct_messages_and_meta_from_transcript(transcript_file, session_meta=meta)
                    if not messages:
                        messages = rec_msgs
                    for k, v in rec_meta.items():
                        if k not in meta or meta[k] is None or meta[k] == "":
                            meta[k] = v
                except Exception as exc:
                    if corrupt_reason is None:
                        corrupt_reason = f"corrupt transcript.jsonl ({exc})"

            if (corrupt_session or corrupt_messages) and not messages and not meta.get("turn_count"):
                if warnings_out is not None:
                    warnings_out.append(
                        {
                            "state_dir": str(child),
                            "slug": child.name,
                            "error": corrupt_reason or "Corrupt saved session file",
                        }
                    )
                if human_only:
                    continue

            slug = str(meta.get("session_slug") or child.name)
            if human_only and not slug.startswith("platodoom-chat-"):
                continue

            session_id = str(meta.get("session_id") or slug.replace("platodoom-chat-", ""))
            model_alias = str(
                meta.get("model_alias")
                or meta.get("active_model")
                or meta.get("model")
                or "qwen3.8-27b"
            )
            model_id = str(meta.get("model_id") or meta.get("hf_repo_id") or model_alias)
            gpu_tier = str(meta.get("gpu_tier") or meta.get("gpu") or "T4")
            access_mode = str(meta.get("access_mode") or "confirm-writes")
            workflow_mode = str(
                meta.get("workflow_mode")
                or ("plan" if access_mode == "read-only" else "build")
            )
            workspace_dir_str = str(meta.get("workspace_dir") or Path.cwd())

            if human_only and not scan_root_is_ephemeral and _is_path_in_ephemeral_temp(workspace_dir_str):
                continue

            user_turns = sum(1 for m in messages if m.get("role") == "user")
            turn_count = max(int(meta.get("turn_count") or 0), user_turns)
            if human_only and turn_count <= 0:
                continue

            title = str(meta.get("title") or "").strip()
            title_source = str(meta.get("title_source") or "default").strip() or "default"
            title_upgraded = False
            if is_placeholder_or_raw_title(title):
                if not messages and messages_file.is_file():
                    try:
                        loaded_msgs = json.loads(messages_file.read_text(encoding="utf-8"))
                        if isinstance(loaded_msgs, list):
                            messages = [m for m in loaded_msgs if isinstance(m, dict)]
                    except Exception:
                        pass
                first_user_msg = ""
                for m in messages:
                    if m.get("role") == "user":
                        from platodoom.vision import extract_message_text_for_history

                        m_txt = extract_message_text_for_history(m).strip()
                        if m_txt:
                            first_user_msg = m_txt
                            break
                        break
                if first_user_msg:
                    title = derive_fallback_conversation_title(first_user_msg)
                    title_source = "fallback"
                    title_upgraded = True
                else:
                    title = "General Discussion" if human_only else "New Conversation"
                    if human_only:
                        title_source = "fallback"
                        title_upgraded = True

            message_count = len(messages) if messages else int(meta.get("message_count") or 0)
            estimated_tokens = (
                estimate_messages_tokens(messages)
                if messages
                else int(meta.get("estimated_tokens") or 0)
            )

            updated_at = str(meta.get("updated_at") or "")
            updated_at_ns = int(meta.get("updated_at_ns") or 0)
            updated_at_epoch = float(meta.get("updated_at_epoch") or (updated_at_ns / 1e9 if updated_at_ns else 0.0))
            if not updated_at or not updated_at_ns:
                try:
                    stat_res = (session_file if session_file.is_file() else child).stat()
                    if not updated_at:
                        updated_at = datetime.fromtimestamp(stat_res.st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    if not updated_at_ns:
                        updated_at_ns = int(getattr(stat_res, "st_mtime_ns", int(stat_res.st_mtime * 1e9)))
                    if not updated_at_epoch:
                        updated_at_epoch = float(stat_res.st_mtime)
                except OSError:
                    if not updated_at:
                        updated_at = "1970-01-01T00:00:00Z"
            created_at = str(meta.get("created_at") or updated_at)

            entry_dict: Dict[str, Any] = {
                "session_id": session_id,
                "session_slug": slug,
                "session_type": sess_type,
                "title": title,
                "title_source": title_source,
                "title_upgraded": title_upgraded,
                "model_alias": model_alias,
                "active_model": model_alias,
                "model": model_alias,
                "model_id": model_id,
                "hf_repo_id": model_id,
                "gpu_tier": gpu_tier,
                "gpu": gpu_tier,
                "workflow_mode": workflow_mode,
                "access_mode": access_mode,
                "previous_write_access_mode": str(meta.get("previous_write_access_mode") or "confirm-writes"),
                "workspace_dir": workspace_dir_str,
                "created_at": created_at,
                "updated_at": updated_at,
                "updated_at_epoch": updated_at_epoch,
                "updated_at_ns": updated_at_ns,
                "turn_count": turn_count,
                "message_count": message_count,
                "total_message_count": message_count,
                "estimated_tokens": estimated_tokens,
                "status": str(meta.get("status") or ("Online" if meta.get("endpoint_url") else "Saved")),
                "state_dir": str(child),
            }

            existing_entry = by_slug.get(slug)
            if existing_entry is None or (
                (entry_dict["updated_at_epoch"], entry_dict["updated_at_ns"])
                > (existing_entry["updated_at_epoch"], existing_entry["updated_at_ns"])
            ):
                by_slug[slug] = entry_dict

    raw_entries = list(by_slug.values())
    raw_entries.sort(
        key=lambda item: (
            float(item.get("updated_at_epoch") or 0.0),
            int(item.get("updated_at_ns") or 0),
            str(item.get("updated_at") or ""),
            str(item.get("session_slug") or ""),
        ),
        reverse=True,
    )
    for idx, entry in enumerate(raw_entries, start=1):
        entry["index"] = idx
    return raw_entries


def load_saved_session_payload(
    target: str | int,
    sessions_root: Optional[Path | str] = None,
    *,
    human_only: bool = False,
    extra_sessions_roots: Optional[Sequence[Path | str]] = None,
) -> Tuple[Path, Dict[str, Any], List[Dict[str, Any]]]:
    """
    Resolves `target` (1-based index, 'latest', session_id, session_slug, or title substring)
    and loads `(state_dir, session_meta, messages)` with automatic transcript recovery and self-healing (FR-4.1, FR-4.2).
    """
    root = _resolve_effective_sessions_root(sessions_root=sessions_root)
    sessions = list_saved_sessions(
        sessions_root=root,
        human_only=human_only,
        extra_sessions_roots=extra_sessions_roots,
    )

    raw_target = str(target if target is not None else "").strip()
    if not raw_target:
        raise ValueError("Resume target cannot be empty. Provide a 1-based index, 'latest', or title.")

    selected_summary: Optional[Dict[str, Any]] = None
    if isinstance(target, int) or raw_target.isdigit():
        idx = int(raw_target)
        for s in sessions:
            if s.get("index") == idx:
                selected_summary = s
                break
        if selected_summary is None:
            raise ValueError(
                f"Saved session index #{idx} not found (available: 1..{len(sessions)})."
            )
    elif raw_target.lower() in ("latest", "last", "recent"):
        if not sessions:
            raise ValueError(f"No saved sessions found in {root}.")
        selected_summary = sessions[0]
    else:
        for s in sessions:
            if raw_target in (s.get("session_slug"), s.get("session_id")):
                selected_summary = s
                break
        if selected_summary is None:
            for s in sessions:
                if str(s.get("session_slug", "")).startswith(raw_target) or str(s.get("session_id", "")).startswith(raw_target):
                    selected_summary = s
                    break
        if selected_summary is None:
            lower_q = raw_target.lower()
            for s in sessions:
                if lower_q in str(s.get("title", "")).lower():
                    selected_summary = s
                    break
        if selected_summary is None:
            search_roots = [root, *(Path(str(r)).expanduser().resolve() for r in (extra_sessions_roots or []) if r)]
            for r_dir in search_roots:
                cand_dir = r_dir / (raw_target if raw_target.startswith("platodoom-chat-") else f"platodoom-chat-{raw_target}")
                if cand_dir.is_dir():
                    selected_summary = {"state_dir": str(cand_dir), "session_slug": cand_dir.name}
                    break
                if (r_dir / raw_target).is_dir():
                    selected_summary = {"state_dir": str(r_dir / raw_target), "session_slug": raw_target}
                    break

    if selected_summary is None:
        raise ValueError(f"No saved session matching '{raw_target}' found in {root}.")

    state_dir = Path(str(selected_summary["state_dir"])).expanduser().resolve()
    session_file = state_dir / "session.json"
    messages_file = state_dir / "messages.json"
    transcript_file = state_dir / "transcript.jsonl"

    session_meta: Dict[str, Any] = dict(selected_summary)
    need_transcript_recovery = False

    if session_file.is_file():
        try:
            loaded_meta = json.loads(session_file.read_text(encoding="utf-8"))
            if isinstance(loaded_meta, dict):
                session_meta.update(loaded_meta)
            else:
                need_transcript_recovery = True
        except Exception:
            need_transcript_recovery = True
    else:
        need_transcript_recovery = True

    messages: List[Dict[str, Any]] = []
    if messages_file.is_file():
        try:
            loaded_msgs = json.loads(messages_file.read_text(encoding="utf-8"))
            if isinstance(loaded_msgs, list) and loaded_msgs:
                messages = [m for m in loaded_msgs if isinstance(m, dict)]
            else:
                need_transcript_recovery = True
        except Exception:
            need_transcript_recovery = True
    else:
        need_transcript_recovery = True

    if need_transcript_recovery and transcript_file.is_file():
        rec_msgs, rec_meta = _reconstruct_messages_and_meta_from_transcript(transcript_file, session_meta=session_meta)
        if not messages:
            messages = rec_msgs
        for k, v in rec_meta.items():
            if k not in session_meta or session_meta[k] is None or session_meta[k] == "":
                session_meta[k] = v
        # Self-heal missing or corrupted messages.json and session.json on disk (mode 0600)
        try:
            if messages:
                _atomic_write_json_0600(messages_file, _redact_persistence_payload(messages))
            _atomic_write_json_0600(session_file, _redact_persistence_payload(session_meta))
        except OSError:
            pass

    return state_dir, session_meta, messages


def delete_saved_session(
    target: str | int,
    sessions_root: Optional[Path | str] = None,
    active_session_slug: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deletes a saved session directory from `~/.platodoom/sessions/`, refusing to delete the active session
    with `error_code='CANNOT_DELETE_ACTIVE_SESSION'` (FR-4.2).
    """
    state_dir, meta, _ = load_saved_session_payload(target, sessions_root=sessions_root)
    slug = str(meta.get("session_slug") or state_dir.name)
    if active_session_slug and slug == str(active_session_slug).strip():
        msg = (
            f"Cannot delete currently active session '{slug}' (CANNOT_DELETE_ACTIVE_SESSION). "
            "Switch to another session with `/resume` or start `/new` first."
        )
        return {
            "ok": False,
            "deleted": False,
            "session_slug": slug,
            "error_code": "CANNOT_DELETE_ACTIVE_SESSION",
            "code": "CANNOT_DELETE_ACTIVE_SESSION",
            "error": msg,
            "message": msg,
        }
    shutil.rmtree(state_dir)
    return {
        "ok": True,
        "deleted": True,
        "session_slug": slug,
        "session_id": str(meta.get("session_id") or slug.replace("platodoom-chat-", "")),
        "title": str(meta.get("title") or ""),
        "state_dir": str(state_dir),
    }


class PlatoSession:
    """
    Stateful interactive or one-shot platodoom session managing isolated `platodoom-chat-<id>`
    state, mid-session `/model` switching (in-place GPU hot-swap or tier transition), mid-session
    `/plan` vs `/build` and `/access` mode toggling, multi-conversation persistence (`~/.platodoom/sessions/`),
    real-time SSE token streaming, multi-ecosystem Skill/MCP execution, and subagent continuous batching.
    """

    def __init__(
        self,
        model_alias: Optional[str] = None,
        access_mode: Optional[str] = None,
        workspace_dir: Optional[Path | str] = None,
        session_id: Optional[str] = None,
        attach_slug: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        endpoint_url: Optional[str] = None,
        bearer_token: Optional[str] = None,
        gpu_tier: Optional[str] = None,
        vram_total_gb: Optional[float] = None,
        session_type: str = "interactive",
        workflow_mode: Optional[str] = None,
        storage_uri: Optional[str] = None,
        resume_target: Optional[str | int] = None,
        title: Optional[str] = None,
        read_only: bool = False,
        parent_session_slug: Optional[str] = None,
        extra_workspace_roots: Optional[List[Path | str]] = None,
        confirm_callback: Optional[Callable[..., bool]] = None,
        env: Optional[Dict[str, str]] = None,
        new_gpu: bool = False,
        dedicated_gpu: bool = False,
        force_switch: bool = False,
        consumer_type: Optional[str] = None,
        enable_vision: Optional[bool] = None,
        engine_preference: Optional[str] = None,
        gguf_repo_id: Optional[str] = None,
        gguf_file: Optional[str] = None,
        max_model_len: Optional[int] = None,
        colab_launch_mode: Optional[str] = None,
        persistent_rpc: bool = False,
        **kwargs: Any,
    ) -> None:
        self._explicit_env: bool = env is not None
        self.env: Dict[str, str] = dict(os.environ) if env is None else dict(env)
        self._omp_session_approved_tools: set[str] = set()
        self._persistent_rpc: bool = bool(persistent_rpc)
        self._omp_rpc_session_box: List[Any] = [None]
        self._omp_rpc_finalizer = weakref.finalize(
            self,
            _close_omp_rpc_session_box,
            self._omp_rpc_session_box,
        )
        self.workspace_dir: Path = Path(workspace_dir).expanduser().resolve() if workspace_dir else Path.cwd().resolve()
        self.project_root: Path = resolve_project_root(self.workspace_dir)
        self.dir_slug: str = compute_dir_slug(self.project_root)
        self.parent_session_slug: Optional[str] = parent_session_slug
        self.confirm_callback: Optional[Callable[..., bool]] = confirm_callback

        self.config: Dict[str, Any] = config if isinstance(config, dict) else _resolve_config(cwd=self.workspace_dir, env=self.env)

        eff_attach_slug = attach_slug or kwargs.get("session_slug")
        if eff_attach_slug and str(eff_attach_slug).strip():
            self.session_slug: str = str(eff_attach_slug).strip()
            self.session_id: str = self.session_slug.replace("platodoom-chat-", "")
        else:
            raw_id = str(session_id).strip() if (session_id and str(session_id).strip()) else secrets.token_hex(4)
            self.session_id = raw_id.replace("platodoom-chat-", "")
            self.session_slug = raw_id if raw_id.startswith("platodoom-chat-") else f"platodoom-chat-{raw_id}"

        self.session_type: str = session_type
        custom_home_env = self.env.get("PLATODOOM_CONFIG_DIR") or self.env.get("PLATODOOM_HOME")
        if custom_home_env and str(custom_home_env).strip():
            sdir = Path(str(custom_home_env).strip()).expanduser().resolve() / "sessions" / self.session_slug
            _ensure_dir_0700(sdir.parent)
            _ensure_dir_0700(sdir)
            self.session_dir: Path = sdir
        else:
            self.session_dir = resolve_platodoom_session_dir(self.session_slug)
        self.state_dir: Path = self.session_dir

        resolved_model = str(
            model_alias
            or self.env.get("PLATODOOM_MODEL")
            or self.config.get("default_model")
            or "qwen-9b"
        ).strip()
        self.active_model: str = resolved_model
        self.model_profile: Dict[str, Any] = _resolve_model_profile(self.active_model, self.config)
        self.model_spec: Dict[str, Any] = self.model_profile
        self.hf_repo_id: str = str(self.model_profile.get("hf_repo_id", self.active_model))
        self.model_id: str = self.hf_repo_id
        self.protocol_profile: Dict[str, Any] = _introspect_model_protocol(self.hf_repo_id, self.config)
        self.tier_upgrade_callback: Optional[Callable[[str, str, Dict[str, Any]], Optional[Dict[str, Any]]]] = None

        raw_access = str(
            access_mode
            or self.env.get("PLATODOOM_ACCESS")
            or self.config.get("default_access")
            or "confirm-writes"
        ).strip().lower()
        if raw_access in ("yolo", "--yolo", "full"):
            raw_access = "full-access"
        elif raw_access in ("plan", "readonly"):
            raw_access = "read-only"
        elif raw_access in ("build", "confirm", "confirm_writes"):
            raw_access = "confirm-writes"
        if raw_access not in VALID_ACCESS_MODES:
            raw_access = "confirm-writes"

        raw_wf = str(workflow_mode or "").strip().lower()
        if read_only or raw_wf == "plan" or raw_access == "read-only":
            self.workflow_mode: str = "plan"
            self.previous_write_access_mode: str = (
                raw_access if raw_access in ("workspace-write", "confirm-writes", "full-access") else "confirm-writes"
            )
            self.access_mode: str = "read-only"
        else:
            self.workflow_mode = "build"
            self.access_mode = raw_access
            self.previous_write_access_mode = raw_access

        self.storage_uri: Optional[str] = storage_uri or self.model_profile.get("storage_uri")
        if not self.storage_uri:
            gcs_bucket = ((self.config.get("storage") or {}).get("gcs_bucket"))
            gcs_prefix = ((self.config.get("storage") or {}).get("gcs_models_prefix") or "models/")
            if gcs_bucket:
                self.storage_uri = f"gs://{gcs_bucket}/{str(gcs_prefix).lstrip('/')}"

        self.workspace_roots: List[Path] = [self.workspace_dir]
        if self.project_root not in self.workspace_roots:
            self.workspace_roots.append(self.project_root)
        if extra_workspace_roots:
            for extra_root in extra_workspace_roots:
                p_extra = Path(extra_root).expanduser().resolve()
                if p_extra not in self.workspace_roots:
                    self.workspace_roots.append(p_extra)
        self.stateful_cwd: Path = self.workspace_dir

        explicit_tok_raw = (
            str(bearer_token).strip()
            if (bearer_token and str(bearer_token).strip())
            else (
                str(self.env.get("PLATODOOM_TUNNEL_TOKEN") or "").strip()
                or str(self.env.get("SANDCASTLE_VLLM_API_KEY") or "").strip()
            )
        )
        self._explicit_bearer_token: Optional[str] = (
            explicit_tok_raw if (explicit_tok_raw and explicit_tok_raw.upper() != "EMPTY") else None
        )
        self.bearer_token: str = self._explicit_bearer_token or _generate_bearer_token()
        raw_ep = endpoint_url or self.env.get("PLATODOOM_ENDPOINT_URL") or self.env.get("SANDCASTLE_VLLM_URL")
        self.endpoint_url: Optional[str] = normalize_colab_endpoint_url(raw_ep) if raw_ep else None
        self._explicit_endpoint_requested: bool = bool(raw_ep)
        self.colab_launch_mode: str = str(
            normalize_colab_launch_mode(
                colab_launch_mode
                or self.env.get("PLATODOOM_COLAB_LAUNCH_MODE")
                or self.env.get("PLATODOOM_COLAB_LAUNCH")
                or (self.config.get("colab") or {}).get("launch_mode")
                or self.config.get("colab_launch_mode"),
                default="ask",
            )
            or "ask"
        )
        raw_ep_lm = str(
            kwargs.get("endpoint_launch_mode") or kwargs.get("launch_mode") or ""
        ).strip().lower() or None
        if raw_ep_lm not in ("manual", "background", "external"):
            raw_ep_lm = None
        self.endpoint_launch_mode: Optional[str] = (
            "external" if self._explicit_endpoint_requested else raw_ep_lm
        )
        self.ownership_mode: Optional[str] = _launch_mode_to_ownership_mode(self.endpoint_launch_mode)
        self._prepared_manual_notebook: Optional[Dict[str, Any]] = None
        self._launch_mode_prompt_handler: Optional[Callable[[], Optional[str]]] = None
        self._manual_launch_handler: Optional[Callable[[], Optional[Dict[str, Any]]]] = None
        self._explicit_gpu_requested: bool = bool(gpu_tier and str(gpu_tier).strip().lower() != "auto")
        self._sync_standby: bool = bool(kwargs.get("sync_standby", False))
        self._auto_attach_warm: Optional[bool] = kwargs.get("auto_attach_warm")
        self._auto_name_conversation: Optional[bool] = kwargs.get("auto_name_conversation")
        self._no_colab: bool = bool(kwargs.get("no_colab", False))
        self._model_explicit: bool = bool(
            kwargs.get(
                "model_explicit",
                bool(model_alias and str(model_alias).strip().lower() not in ("", "active", "selected")),
            )
        )
        self._last_warm_mismatch_info: Optional[Dict[str, Any]] = None
        self._new_gpu: bool = bool(new_gpu or dedicated_gpu)
        self._force_switch: bool = bool(force_switch)
        self.enable_vision: Optional[bool] = (
            bool(enable_vision) if enable_vision is not None else None
        )
        self.warm_vision_enabled: Optional[bool] = None
        from platodoom.config import resolve_vision_cache_dir
        from platodoom.vision import (
            DEFAULT_ACTIVE_IMAGE_BUDGET,
            DEFAULT_MAX_IMAGES_PER_TURN,
            DEFAULT_VISION_DETAIL,
            VisionImageLedger,
            normalize_detail_tier,
            prune_vision_cache,
        )

        vision_cfg = self.config.get("vision") if isinstance(self.config.get("vision"), dict) else {}
        try:
            self.vision_detail_tier: str = normalize_detail_tier(
                kwargs.get("vision_detail_tier") or vision_cfg.get("default_detail_tier") or DEFAULT_VISION_DETAIL
            )
        except ValueError:
            self.vision_detail_tier = DEFAULT_VISION_DETAIL
        self.active_image_budget: int = max(
            1, int(kwargs.get("active_image_budget") or vision_cfg.get("active_image_budget") or DEFAULT_ACTIVE_IMAGE_BUDGET)
        )
        self.max_images_per_turn: int = max(
            1, int(kwargs.get("max_images_per_turn") or vision_cfg.get("max_images_per_turn") or DEFAULT_MAX_IMAGES_PER_TURN)
        )
        self.pending_attachments: List[Any] = []
        self._vision_image_ledger: VisionImageLedger = VisionImageLedger()
        self.vision_cache_dir: Path = resolve_vision_cache_dir(self.session_slug, env=self.env)
        try:
            prune_vision_cache(
                self.vision_cache_dir,
                clear_all=False,
                ttl_sec=int(vision_cfg.get("attachment_cache_ttl_sec", 86400)),
            )
        except Exception:
            pass
        raw_eng = (
            engine_preference
            or self.env.get("PLATODOOM_ENGINE")
            or self.config.get("default_engine")
            or "auto"
        )
        self.engine_preference: str = normalize_engine_preference(raw_eng)
        raw_gguf_repo = gguf_repo_id or self.env.get("PLATODOOM_GGUF_REPO") or self.config.get("gguf_repo_id")
        self.gguf_repo_id: Optional[str] = str(raw_gguf_repo).strip() if (raw_gguf_repo and str(raw_gguf_repo).strip()) else None
        raw_gguf_file = gguf_file or self.env.get("PLATODOOM_GGUF_FILE") or self.config.get("gguf_file")
        self.gguf_file: Optional[str] = str(raw_gguf_file).strip() if (raw_gguf_file and str(raw_gguf_file).strip()) else None
        raw_explicit_ctx = (
            max_model_len
            if max_model_len is not None
            else (self.env.get("PLATODOOM_MAX_MODEL_LEN") or self.config.get("max_model_len"))
        )
        self.explicit_max_model_len: Optional[int] = None
        if raw_explicit_ctx is not None and str(raw_explicit_ctx).strip():
            parsed_ctx = int(str(raw_explicit_ctx).strip())
            if parsed_ctx > 0:
                self.explicit_max_model_len = parsed_ctx
        self.active_engine: Optional[str] = None
        self.checkpoint_id: Optional[str] = None
        self.memory_placement: Optional[str] = None
        self.accelerator_name: Optional[str] = None
        self.compute_capability: Optional[str] = None
        self.vram_free_gib: Optional[float] = None
        self.host_ram_total_gib: Optional[float] = None
        self.host_ram_available_gib: Optional[float] = None
        self.active_context_length: Optional[int] = None
        self._consumer_type: str = str(
            consumer_type
            or (
                "subagent"
                if session_type == "subagent"
                else ("oneshot" if session_type == "oneshot" else "cli")
            )
        ).strip().lower()
        self.gpu_role: Optional[str] = None
        self.owner_session_slug: Optional[str] = None
        self.owned_daemon_pid: Optional[int] = None
        self.adopted_daemon_pid: Optional[int] = None
        self.daemon_session_slug: Optional[str] = None
        self.last_lifecycle_notice: Optional[str] = None
        self.lifecycle_notices: List[str] = []
        self._lifecycle_notice_callback: Optional[Callable[[str], None]] = kwargs.get("lifecycle_notice_callback")
        self._defer_lifecycle_stderr: bool = bool(
            kwargs.get("defer_lifecycle_stderr", self._consumer_type == "cli")
        )
        init_res = kwargs.get("resident_models")
        self.resident_models: List[str] = (
            [str(m) for m in init_res if str(m).strip()]
            if isinstance(init_res, list) and init_res
            else ([self.active_model] if self.endpoint_url else [])
        )
        self.inactive_models: List[str] = [
            str(m) for m in (kwargs.get("inactive_models") or []) if str(m).strip()
        ]
        self.model_agent_counts: Dict[str, int] = {
            str(k): int(v) for k, v in (kwargs.get("model_agent_counts") or {}).items()
        }
        self.last_batch_meta: Optional[Dict[str, Any]] = None

        passed_cache = kwargs.get("response_cache")
        if isinstance(passed_cache, LocalResponseCache):
            self.response_cache: LocalResponseCache = passed_cache
        else:
            rc_cfg = self.config.get("response_cache") if isinstance(self.config.get("response_cache"), dict) else {}
            env_cache_flag = self.env.get("PLATODOOM_RESPONSE_CACHE")
            rc_enabled = (
                str(env_cache_flag).strip().lower() not in ("0", "false", "no", "off")
                if env_cache_flag is not None and str(env_cache_flag).strip()
                else bool(rc_cfg.get("enabled", True))
            )
            self.response_cache = LocalResponseCache(
                cache_dir=resolve_response_cache_dir(env=self.env),
                enabled=rc_enabled,
                ttl_seconds=float(rc_cfg.get("ttl_seconds", 604800.0)),
                env=self.env,
            )

        preferred_gpu_raw = str(
            gpu_tier
            or self.env.get("PLATODOOM_GPU")
            or self.config.get("default_gpu")
            or self.model_profile.get("preferred_gpu")
            or "T4"
        ).strip()
        if preferred_gpu_raw.lower() == "auto":
            preferred_gpu_raw = str(self.model_profile.get("preferred_gpu") or "T4")
        norm_gpu_tier, default_vram, mem_type, _ = _resolve_hardware_tier_info(preferred_gpu_raw)
        self.gpu_tier: str = norm_gpu_tier
        self.memory_type: str = mem_type
        self.vram_total_gb: float = float(vram_total_gb) if vram_total_gb is not None else default_vram
        self.max_model_len: int = _resolve_effective_max_model_len(
            self.model_profile,
            self.gpu_tier,
            explicit_max_model_len=self.explicit_max_model_len,
        )
        self.max_num_seqs: Optional[int] = None
        self.daemon_pid: Optional[int] = None
        if self.endpoint_url:
            explicit_role = str(kwargs.get("gpu_role") or "").strip().lower() or None
            explicit_owner_slug = str(kwargs.get("owner_session_slug") or "").strip() or None
            try:
                ep_lease_info = inspect_endpoint_leases(
                    self.endpoint_url,
                    viewer_session_slug=self.session_slug,
                    env=self.env,
                )
            except Exception:
                ep_lease_info = {}
            existing_owner = str(ep_lease_info.get("owner_session_slug") or "").strip() or None
            if self.endpoint_launch_mode is None and ep_lease_info.get("launch_mode"):
                inferred_init_lm = str(ep_lease_info.get("launch_mode") or "").strip().lower()
                if inferred_init_lm in ("manual", "background", "external"):
                    self.endpoint_launch_mode = inferred_init_lm
                    self.ownership_mode = _launch_mode_to_ownership_mode(inferred_init_lm)
            if (
                explicit_role == "borrower"
                or self.parent_session_slug
                or (existing_owner and existing_owner != self.session_slug)
            ):
                self.gpu_role = "borrower"
                self.owner_session_slug = explicit_owner_slug or existing_owner or self.parent_session_slug
                self.owned_daemon_pid = None
                self.daemon_pid = None
                self.adopted_daemon_pid = ep_lease_info.get("owner_daemon_pid")
                self.daemon_session_slug = ep_lease_info.get("daemon_session_slug") or self.owner_session_slug
                if str(ep_lease_info.get("status") or "active").lower() != "offline":
                    try:
                        acquire_lease(
                            self.endpoint_url,
                            session_slug=self.session_slug,
                            role="borrower",
                            consumer_type=self._consumer_type,
                            consumer_pid=os.getpid(),
                            model_alias=self.active_model,
                            gpu_tier=self.gpu_tier,
                            env=self.env,
                        )
                    except Exception:
                        pass
            else:
                self.gpu_role = explicit_role or "owner"
                self.owner_session_slug = self.session_slug
                self.owned_daemon_pid = None
                self.daemon_pid = None
                self.daemon_session_slug = self.session_slug
                try:
                    acquire_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        role="owner",
                        consumer_type=self._consumer_type,
                        consumer_pid=os.getpid(),
                        model_alias=self.active_model,
                        gpu_tier=self.gpu_tier,
                        daemon_pid=None,
                        daemon_session_slug=self.session_slug,
                        launch_mode=self.endpoint_launch_mode,
                        workspace_dir=self.workspace_dir,
                        env=self.env,
                    )
                except Exception:
                    pass

        raw_stack = (
            kwargs.get("stack_preset")
            or kwargs.get("stack")
            or self.env.get("PLATODOOM_STACK")
            or self.config.get("default_stack")
        )
        self.stack_preset: Optional[str] = str(raw_stack).strip() if (raw_stack and str(raw_stack).strip()) else None
        passed_active_stack = kwargs.get("active_stack")
        self.active_stack: Optional[Dict[str, Any]] = dict(passed_active_stack) if isinstance(passed_active_stack, dict) else None
        if self.stack_preset and self.active_stack is None:
            from platodoom.catalog import resolve_hardware_stack

            self.active_stack = resolve_hardware_stack(
                self.gpu_tier,
                stack_preset=self.stack_preset,
                model_alias=self.active_model,
                config=self.config,
            )
            self.stack_preset = str(self.active_stack.get("stack_preset") or self.stack_preset)
            stack_models = self.active_stack.get("models") or []
            stack_aliases = [str(m.get("alias")) for m in stack_models if m.get("alias")]
            if stack_aliases:
                self.resident_models = list(stack_aliases)
            if stack_aliases and model_alias is None and self.active_model not in stack_aliases:
                self.active_model = stack_aliases[0]
                self.model_profile = _resolve_model_profile(self.active_model, self.config)
                self.model_spec = self.model_profile
                self.hf_repo_id = str(self.model_profile.get("hf_repo_id", self.active_model))
                self.model_id = self.hf_repo_id
                self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        explicit_title = str(title).strip() if (title and str(title).strip()) else ""
        self.title: str = explicit_title if explicit_title else "New Conversation"
        self.title_source: str = (
            "user" if (explicit_title and not is_placeholder_or_raw_title(explicit_title)) else "default"
        )
        self.title_generated: bool = self.title_source == "user"
        self._title_lock = threading.Lock()
        self._title_thread: Optional[threading.Thread] = None
        self.created_at: str = now_iso
        self.updated_at: str = now_iso
        self.turn_count: int = 0
        self.total_prompt_tokens: int = 0
        self.total_completion_tokens: int = 0

        raw_home = kwargs.get("home_dir") or self.env.get("HOME")
        self.home_dir: Optional[Path] = Path(raw_home).expanduser().resolve() if raw_home else None
        self.capabilities: Dict[str, Any] = _discover_capabilities(
            self.workspace_dir,
            home_dir=self.home_dir,
            include_global=False,
            include_global_mcp=True,
        )
        self.workspace_compass: str = _build_compass(
            self.workspace_dir,
            self.capabilities,
            max_tokens=450,
            include_skills=False,
        )

        self.tool_state: Dict[str, Any] = {
            "cwd": self.stateful_cwd,
            "workspace_roots": self.workspace_roots,
            "access_mode": self.access_mode,
            "workflow_mode": self.workflow_mode,
            "session_slug": self.session_slug,
            "extra_denylist_globs": list((self.config.get("security") or {}).get("extra_denylist_globs") or []),
        }

        self.messages: List[Dict[str, Any]] = [{"role": "system", "content": self._build_system_prompt()}]
        self.switch_history: List[Dict[str, Any]] = []
        self.subagent_invocations: List[Dict[str, Any]] = []
        self._startup_warm_probe_attempted: bool = False
        self._warm_attach_attempted_with_switch: bool = False
        self._emitted_warm_attach_key: Optional[Tuple[str, str, str, str]] = None

        if resume_target is not None:
            self.resume_conversation(resume_target)
            if workflow_mode is not None or read_only:
                self.set_workflow_mode("plan" if (read_only or str(workflow_mode).lower() == "plan") else "build")
            if (
                self.endpoint_url is None
                and str(self.config.get("default_backend", "colab")).lower() == "colab"
                and self._should_attempt_warm_discovery()
            ):
                self._startup_warm_probe_attempted = True
                self.try_attach_warm_endpoint(
                    None if not self._model_explicit else self.active_model,
                    allow_inplace_switch=False,
                    probe_timeout_sec=0.65,
                )
        else:
            if (
                self.endpoint_url is None
                and str(self.config.get("default_backend", "colab")).lower() == "colab"
                and self._should_attempt_warm_discovery()
            ):
                self._startup_warm_probe_attempted = True
                self.try_attach_warm_endpoint(
                    None if not self._model_explicit else self.active_model,
                    allow_inplace_switch=False,
                    probe_timeout_sec=0.65,
                )
            self.save_state()

    def _build_system_prompt(self) -> str:
        mode_guidance = (
            "Strict Plan Mode (`workflow_mode=plan`, `access_mode=read-only`): "
            "File-modifying tools (`write_file`, `edit_file`) and mutating shell commands are disabled. "
            "Reply naturally and concisely to simple greetings (`hi`, `hello`) or conversational questions without invoking repository tools or reading files. "
            "When the user asks to analyze code or plan changes, inspect relevant files with read-only tools and instruct the user to run `/build` when ready to modify files."
            if self.workflow_mode == "plan" or self.access_mode == "read-only"
            else (
                f"Build Mode (`workflow_mode=build`, `access_mode={self.access_mode}`): Full tool suite active. "
                "Reply naturally and concisely to simple greetings (`hi`, `hello`) or conversational questions without invoking repository tools or reading files; "
                "inspect or modify files only when requested or required by the task."
            )
        )
        return (
            f"You are **platodoom** (active model: `{self.active_model}` / `{self.hf_repo_id}`), "
            f"an open-source interactive AI coding & reasoning assistant.\n"
            f"Workflow mode: `{self.workflow_mode}`. Access mode: `{self.access_mode}`.\n"
            f"{mode_guidance}\n\n"
            f"{self.workspace_compass}\n\n"
            f"Session slug: `{self.session_slug}`."
        )

    def _refresh_system_prompt(self) -> None:
        sys_prompt = self._build_system_prompt()
        if self.messages and self.messages[0].get("role") == "system":
            self.messages[0]["content"] = sys_prompt
        else:
            self.messages.insert(0, {"role": "system", "content": sys_prompt})

    @property
    def model_alias(self) -> str:
        return self.active_model

    @model_alias.setter
    def model_alias(self, val: str) -> None:
        self.active_model = str(val)

    @property
    def cwd(self) -> Path:
        return self.stateful_cwd

    @cwd.setter
    def cwd(self, val: Path | str) -> None:
        self.stateful_cwd = Path(val).expanduser().resolve()
        self.tool_state["cwd"] = self.stateful_cwd

    def save_state(self) -> Path:
        """
        Atomically persists `session.json`, `messages.json`, `endpoint.json`, and `colab_endpoint.json` (mode `0600`)
        inside `~/.platodoom/sessions/<session_slug>/` (mode `0700`) with secret redaction on conversation files
        in `<= 50 ms` (FR-2.1.2, FR-4.1, FR-5.4).
        """
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        now_ns = time.time_ns()
        self.updated_at = now_iso
        self.state_dir = self.session_dir
        _ensure_dir_0700(self.session_dir.parent)
        _ensure_dir_0700(self.session_dir)

        if is_placeholder_or_raw_title(self.title):
            from platodoom.vision import extract_message_text_for_history

            for m in self.messages:
                if m.get("role") == "user":
                    m_txt = extract_message_text_for_history(m).strip()
                    if m_txt:
                        self.title = derive_fallback_conversation_title(m_txt)
                        if self.title_source == "default":
                            self.title_source = "fallback"
                        break

        user_turns = sum(1 for m in self.messages if m.get("role") == "user")
        self.turn_count = max(self.turn_count, user_turns)
        est_tokens = estimate_messages_tokens(self.messages)

        endpoint_payload: Dict[str, Any] = {
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "session_type": self.session_type,
            "dir_slug": getattr(self, "dir_slug", None) or compute_dir_slug(self.project_root),
            "endpoint_url": self.endpoint_url or "",
            "bearer_token": self.bearer_token,
            "active_model": self.active_model,
            "model_alias": self.active_model,
            "model": self.active_model,
            "resident_models": list(
                getattr(self, "resident_models", None) or ([self.active_model] if self.endpoint_url else [])
            ),
            "inactive_models": list(getattr(self, "inactive_models", None) or []),
            "model_agent_counts": dict(getattr(self, "model_agent_counts", None) or {}),
            "hf_repo_id": self.hf_repo_id,
            "model_id": self.hf_repo_id,
            "gpu_tier": self.gpu_tier,
            "memory_type": getattr(self, "memory_type", "VRAM"),
            "vram_total_gb": self.vram_total_gb,
            "vram_free_gib": getattr(self, "vram_free_gib", None),
            "host_ram_total_gib": getattr(self, "host_ram_total_gib", None),
            "host_ram_available_gib": getattr(self, "host_ram_available_gib", None),
            "accelerator_name": getattr(self, "accelerator_name", None),
            "compute_capability": getattr(self, "compute_capability", None),
            "engine_preference": getattr(self, "engine_preference", "auto"),
            "active_engine": getattr(self, "active_engine", None),
            "checkpoint_id": getattr(self, "checkpoint_id", None),
            "memory_placement": getattr(self, "memory_placement", None),
            "gguf_repo_id": getattr(self, "gguf_repo_id", None),
            "gguf_file": getattr(self, "gguf_file", None),
            "explicit_max_model_len": getattr(self, "explicit_max_model_len", None),
            "active_context_length": getattr(self, "active_context_length", None),
            "stack_preset": getattr(self, "stack_preset", None),
            "active_stack": getattr(self, "active_stack", None),
            "max_model_len": self.max_model_len,
            "enable_vision": self.enable_vision,
            "warm_vision_enabled": self.warm_vision_enabled,
            "vision": self.warm_vision_enabled,
            "input_modalities": (
                list(getattr(self, "input_modalities", None))
                if isinstance(getattr(self, "input_modalities", None), list) and getattr(self, "input_modalities", None)
                else (
                    (["text", "image"] if self.warm_vision_enabled else ["text"])
                    if self.warm_vision_enabled is not None
                    else None
                )
            ),
            "vision_detail_tier": getattr(self, "vision_detail_tier", "medium"),
            "active_image_budget": int(getattr(self, "active_image_budget", 4)),
            "gpu_role": self.gpu_role,
            "owner_session_slug": self.owner_session_slug,
            "owned_daemon_pid": self.owned_daemon_pid,
            "adopted_daemon_pid": self.adopted_daemon_pid,
            "daemon_session_slug": self.daemon_session_slug,
            "colab_launch_mode": getattr(self, "colab_launch_mode", "ask"),
            "launch_mode": getattr(self, "endpoint_launch_mode", None),
            "endpoint_launch_mode": getattr(self, "endpoint_launch_mode", None),
            "ownership_mode": getattr(self, "ownership_mode", None),
            "manual_launch": getattr(self, "endpoint_launch_mode", None) == "manual",
            "daemon_pid": (
                None
                if (self.gpu_role == "borrower" or getattr(self, "endpoint_launch_mode", None) == "manual")
                else (self.owned_daemon_pid if self.owned_daemon_pid is not None else self.daemon_pid)
            ),
            "status": "Online" if self.endpoint_url else "Offline",
            "updated_at": now_iso,
            "updated_at_epoch": now_ns / 1e9,
            "heartbeat_epoch": now_ns / 1e9,
        }
        session_payload_raw: Dict[str, Any] = {
            **endpoint_payload,
            "title": self.title,
            "title_source": getattr(self, "title_source", "default"),
            "title_generated": bool(getattr(self, "title_generated", False)),
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            "previous_write_access_mode": self.previous_write_access_mode,
            "storage_uri": self.storage_uri,
            "workspace_dir": str(self.workspace_dir),
            "stateful_cwd": str(self.stateful_cwd),
            "workspace_roots": [str(p) for p in self.workspace_roots],
            "created_at": self.created_at,
            "updated_at": now_iso,
            "updated_at_epoch": now_ns / 1e9,
            "updated_at_ns": now_ns,
            "turn_count": self.turn_count,
            "message_count": len(self.messages),
            "total_message_count": len(self.messages),
            "estimated_tokens": est_tokens,
            "switch_history": self.switch_history,
            "image_history_index": (
                self._vision_image_ledger.export_records()
                if getattr(self, "_vision_image_ledger", None) is not None
                else []
            ),
            "last_batch_meta": getattr(self, "last_batch_meta", None),
        }
        redacted_session_payload = _redact_persistence_payload(session_payload_raw)
        redacted_messages_payload = _redact_persistence_payload(self.messages)

        endpoint_file = self.session_dir / "endpoint.json"
        colab_endpoint_file = self.session_dir / "colab_endpoint.json"
        session_file = self.session_dir / "session.json"
        messages_file = self.session_dir / "messages.json"

        _atomic_write_json_0600(endpoint_file, endpoint_payload)
        _atomic_write_json_0600(colab_endpoint_file, endpoint_payload)
        _atomic_write_json_0600(messages_file, redacted_messages_payload)
        _atomic_write_json_0600(session_file, redacted_session_payload)

        # Mirror active endpoint into user-global `~/.platodoom/active_endpoints/<slug>.json`
        # so cross-directory tools (`platodoom afk`, `platodoom rsi`, other workspace shells)
        # always discover and borrow live warm sessions regardless of working directory.
        eff_env = self.env if getattr(self, "_explicit_env", False) and isinstance(getattr(self, "env", None), dict) else os.environ
        allow_global_mirror = ("PYTEST_CURRENT_TEST" not in eff_env) or bool(str(eff_env.get("PLATODOOM_USER_HOME") or "").strip())
        if allow_global_mirror:
            try:
                from platodoom.config import resolve_user_platodoom_home

                user_home = resolve_user_platodoom_home(env=eff_env)
                local_home = self.session_dir.parent.parent.resolve()
                if user_home.resolve() != local_home:
                    mirror_dir = user_home / "active_endpoints"
                    mirror_file = mirror_dir / f"{self.session_slug}.json"
                    if self.endpoint_url:
                        _ensure_dir_0700(user_home)
                        _ensure_dir_0700(mirror_dir)
                        mirror_payload = {
                            **endpoint_payload,
                            "workspace_dir": str(self.workspace_dir),
                            "source_endpoint_path": str(endpoint_file),
                        }
                        _atomic_write_json_0600(mirror_file, mirror_payload)
                    else:
                        mirror_file.unlink(missing_ok=True)
            except OSError as exc:
                logging.getLogger("platodoom.session").warning(
                    "Unable to mirror active_endpoints/%s.json: %s",
                    self.session_slug,
                    exc,
                )

        if self.session_type == "interactive" and "PYTEST_CURRENT_TEST" not in os.environ:
            try:
                last_sel_file = self.session_dir.parent.parent / "last_cli_selection.json"
                _atomic_write_json_0600(last_sel_file, endpoint_payload)
            except OSError as exc:
                logging.getLogger("platodoom.session").warning(
                    "Unable to persist last_cli_selection.json: %s",
                    exc,
                )
        return endpoint_file

    def append_transcript_event(self, event: Dict[str, Any]) -> Path:
        """Appends a secret-redacted JSONL event to `~/.platodoom/sessions/<session_slug>/transcript.jsonl` (mode `0600`)."""
        _ensure_dir_0700(self.session_dir.parent)
        _ensure_dir_0700(self.session_dir)
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload = {
            "timestamp": now_iso,
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "title": self.title,
            "active_model": self.active_model,
            "model_alias": self.active_model,
            "gpu_tier": self.gpu_tier,
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            **(event or {}),
        }
        redacted = _redact_persistence_payload(payload)
        transcript_file = self.session_dir / "transcript.jsonl"
        line_bytes = (json.dumps(redacted, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        fd = os.open(str(transcript_file), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            os.write(fd, line_bytes)
            try:
                os.fsync(fd)
            except OSError:
                pass
        finally:
            os.close(fd)
        return transcript_file

    def set_workflow_mode(self, mode: str) -> Dict[str, Any]:
        """
        Transitions the session in-place between Plan Mode (`workflow_mode='plan'`, `access_mode='read-only'`)
        and Build Mode (`workflow_mode='build'`, `access_mode=previous_write_access_mode`) in `<= 25 ms`
        while preserving 100% of `self.messages` (FR-3.1, FR-3.2).
        """
        norm = str(mode or "").strip().lower()
        if norm not in VALID_WORKFLOW_MODES:
            raise ValueError(f"Invalid workflow mode '{mode}'. Valid workflow modes: {', '.join(VALID_WORKFLOW_MODES)}")

        prev_wf = self.workflow_mode
        prev_access = self.access_mode

        if norm == "plan":
            if self.access_mode != "read-only":
                self.previous_write_access_mode = self.access_mode
            self.workflow_mode = "plan"
            self.access_mode = "read-only"
        else:
            self.workflow_mode = "build"
            if self.access_mode == "read-only":
                restored = getattr(self, "previous_write_access_mode", None) or "confirm-writes"
                if restored == "read-only" or restored not in VALID_ACCESS_MODES:
                    restored = "confirm-writes"
                self.access_mode = restored

        self._omp_session_approved_tools.clear()
        self.close_omp_rpc_session()
        self.tool_state["workflow_mode"] = self.workflow_mode
        self.tool_state["access_mode"] = self.access_mode
        self._refresh_system_prompt()
        self.save_state()
        self.append_transcript_event(
            {
                "event": "mode_change",
                "previous_workflow_mode": prev_wf,
                "workflow_mode": self.workflow_mode,
                "previous_access_mode": prev_access,
                "access_mode": self.access_mode,
            }
        )
        return {
            "ok": True,
            "previous_workflow_mode": prev_wf,
            "workflow_mode": self.workflow_mode,
            "previous_access_mode": prev_access,
            "access_mode": self.access_mode,
            "previous_write_access_mode": self.previous_write_access_mode,
            "message_count": len(self.messages),
        }

    def _get_extra_sessions_roots(self) -> List[Path]:
        """Includes user-global `~/.platodoom/sessions/` when launched with workspace-local default PLATODOOM_HOME."""
        if str(self.env.get("PLATODOOM_HOME_IS_WORKSPACE") or "").strip() != "1":
            return []
        try:
            user_sessions = (resolve_user_platodoom_home(env=self.env) / "sessions").resolve()
            if user_sessions.is_dir() and user_sessions != self.session_dir.parent.resolve():
                return [user_sessions]
        except Exception:
            pass
        return []

    def _has_user_turns(self) -> bool:
        return self.turn_count > 0 or any(m.get("role") == "user" for m in self.messages)

    def _should_auto_name_conversation(self) -> bool:
        """Determines whether background Turn-1 model-generated conversation naming should run."""
        if self.session_type != "interactive":
            return False
        if self._auto_name_conversation is False:
            return False
        if self._auto_name_conversation is True:
            return True
        env_flag = str(self.env.get("PLATODOOM_AUTO_NAME") or "").strip().lower()
        if env_flag in ("1", "true", "yes", "on"):
            return True
        if env_flag in ("0", "false", "no", "off"):
            return False
        if "PYTEST_CURRENT_TEST" in os.environ:
            return False
        return True

    def _schedule_lightweight_title_generation(
        self,
        display_user_prompt: str,
        assistant_reply: str,
        *,
        served_model_id: Optional[str] = None,
        sync: bool = False,
    ) -> None:
        """
        Triggers non-blocking, failure-isolated model-generated conversation naming once after
        Turn 1 using ONLY a strictly bounded <= 1,000-char opening excerpt (never full transcript).
        """
        if self.session_type != "interactive":
            return
        if not self.endpoint_url or not str(display_user_prompt or "").strip():
            return

        with self._title_lock:
            if self.title_generated or self.title_source in ("model", "user"):
                return
            if is_placeholder_or_raw_title(self.title):
                self.title = derive_fallback_conversation_title(display_user_prompt)
                self.title_source = "fallback"
            fallback_title = self.title
            target_slug = self.session_slug
            target_dir = self.session_dir
            ep_url = str(self.endpoint_url)
            token = self.bearer_token
            model_for_title = str(served_model_id or self.hf_repo_id or self.active_model)
            # Reserve generation slot immediately so rapid Turn 2 never double-fires naming
            self.title_generated = True

        def _worker() -> None:
            res = generate_lightweight_conversation_title(
                endpoint_url=ep_url,
                bearer_token=token,
                model_id=model_for_title,
                user_text=display_user_prompt,
                assistant_text=assistant_reply,
                timeout_sec=8.0,
            )
            if res.get("ok") and res.get("title"):
                new_title = str(res["title"])
                with self._title_lock:
                    if self.session_slug == target_slug:
                        if self.title_source == "user":
                            return
                        self.title = new_title
                        self.title_source = "model"
                        self.title_generated = True
                        try:
                            self.save_state()
                            self.append_transcript_event(
                                {
                                    "event": "session_rename",
                                    "title": new_title,
                                    "title_source": "model",
                                    "input_chars": int(res.get("input_chars") or 0),
                                    "latency_ms": float(res.get("latency_ms") or 0.0),
                                }
                            )
                        except Exception:
                            pass
                    else:
                        # User already switched via /clear or /resume — update saved target cleanly on disk
                        target_session_file = target_dir / "session.json"
                        if target_session_file.is_file():
                            try:
                                saved_meta = json.loads(target_session_file.read_text(encoding="utf-8"))
                                if isinstance(saved_meta, dict) and saved_meta.get("title_source") != "user":
                                    saved_meta["title"] = new_title
                                    saved_meta["title_source"] = "model"
                                    saved_meta["title_generated"] = True
                                    _atomic_write_json_0600(
                                        target_session_file,
                                        _redact_persistence_payload(saved_meta),
                                    )
                                    t_file = target_dir / "transcript.jsonl"
                                    ev_line = json.dumps(
                                        _redact_persistence_payload(
                                            {
                                                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                "session_slug": target_slug,
                                                "event": "session_rename",
                                                "title": new_title,
                                                "title_source": "model",
                                                "input_chars": int(res.get("input_chars") or 0),
                                            }
                                        ),
                                        ensure_ascii=False,
                                        separators=(",", ":"),
                                    ) + "\n"
                                    with open(t_file, "a", encoding="utf-8") as fh:
                                        fh.write(ev_line)
                            except Exception:
                                pass
            else:
                err_payload = {
                    "event": "title_generation_error",
                    "error": str(res.get("error") or "unknown title generation error"),
                    "fallback_title": fallback_title,
                    "input_chars": int(res.get("input_chars") or 0),
                }
                with self._title_lock:
                    if self.session_slug == target_slug:
                        try:
                            self.append_transcript_event(err_payload)
                        except Exception:
                            pass
                    elif target_dir.is_dir():
                        try:
                            t_file = target_dir / "transcript.jsonl"
                            ev_line = json.dumps(
                                _redact_persistence_payload(
                                    {
                                        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                        "session_slug": target_slug,
                                        **err_payload,
                                    }
                                ),
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ) + "\n"
                            with open(t_file, "a", encoding="utf-8") as fh:
                                fh.write(ev_line)
                        except Exception:
                            pass

        if sync:
            _worker()
        else:
            t = threading.Thread(target=_worker, name=f"platodoom-title-{target_slug}", daemon=True)
            self._title_thread = t
            t.start()

    def resume_conversation(
        self,
        target: str | int,
        *,
        human_only: bool = False,
        extra_sessions_roots: Optional[Sequence[Path | str]] = None,
    ) -> Dict[str, Any]:
        """
        Loads a saved conversation from `~/.platodoom/sessions/` by 1-based index, 'latest', `session_id`,
        `session_slug`, or title substring in `<= 250 ms` on a warm GPU without reprovisioning (FR-4.2, FS-019 §5.2).

        HARD COMPUTE-PRESERVATION INVARIANT (RC-4):
        When `self.endpoint_url` (warm Colab GPU) is already connected, ALL live compute attributes
        (active_model, hf_repo_id, gpu_tier, vram, engine, context, vision, endpoint, token, leases)
        are preserved byte-for-byte unchanged — resuming a prior conversation from another model
        NEVER overwrites the active compute or triggers notebook restarts.
        """
        # Save active conversation before switching ONLY if it has real turns (prevent 0-turn shell clutter)
        if self._has_user_turns():
            try:
                self.save_state()
            except OSError:
                pass

        eff_extra_roots = (
            list(extra_sessions_roots)
            if extra_sessions_roots is not None
            else self._get_extra_sessions_roots()
        )
        state_dir, meta, loaded_msgs = load_saved_session_payload(
            target,
            sessions_root=self.session_dir.parent,
            human_only=human_only,
            extra_sessions_roots=eff_extra_roots,
        )
        old_slug = self.session_slug
        warm_endpoint = self.endpoint_url

        # Snapshot ALL live compute attributes before mutating conversation metadata
        live_compute_snapshot: Optional[Dict[str, Any]] = None
        if warm_endpoint:
            live_compute_snapshot = {
                "active_model": self.active_model,
                "model_profile": self.model_profile,
                "model_spec": self.model_spec,
                "hf_repo_id": self.hf_repo_id,
                "model_id": self.model_id,
                "protocol_profile": self.protocol_profile,
                "gpu_tier": self.gpu_tier,
                "memory_type": getattr(self, "memory_type", "VRAM"),
                "vram_total_gb": self.vram_total_gb,
                "vram_free_gib": getattr(self, "vram_free_gib", None),
                "host_ram_total_gib": getattr(self, "host_ram_total_gib", None),
                "host_ram_available_gib": getattr(self, "host_ram_available_gib", None),
                "accelerator_name": getattr(self, "accelerator_name", None),
                "compute_capability": getattr(self, "compute_capability", None),
                "engine_preference": getattr(self, "engine_preference", "auto"),
                "active_engine": getattr(self, "active_engine", None),
                "checkpoint_id": getattr(self, "checkpoint_id", None),
                "memory_placement": getattr(self, "memory_placement", None),
                "gguf_repo_id": getattr(self, "gguf_repo_id", None),
                "gguf_file": getattr(self, "gguf_file", None),
                "explicit_max_model_len": getattr(self, "explicit_max_model_len", None),
                "active_context_length": getattr(self, "active_context_length", None),
                "max_model_len": self.max_model_len,
                "stack_preset": getattr(self, "stack_preset", None),
                "active_stack": getattr(self, "active_stack", None),
                "resident_models": list(getattr(self, "resident_models", None) or []),
                "inactive_models": list(getattr(self, "inactive_models", None) or []),
                "model_agent_counts": dict(getattr(self, "model_agent_counts", None) or {}),
                "endpoint_url": self.endpoint_url,
                "bearer_token": self.bearer_token,
                "daemon_pid": self.daemon_pid,
                "gpu_role": self.gpu_role,
                "owner_session_slug": self.owner_session_slug,
                "owned_daemon_pid": self.owned_daemon_pid,
                "adopted_daemon_pid": self.adopted_daemon_pid,
                "daemon_session_slug": self.daemon_session_slug,
                "colab_launch_mode": getattr(self, "colab_launch_mode", "ask"),
                "endpoint_launch_mode": getattr(self, "endpoint_launch_mode", None),
                "ownership_mode": getattr(self, "ownership_mode", None),
                "enable_vision": self.enable_vision,
                "warm_vision_enabled": self.warm_vision_enabled,
            }

        original_model = str(
            meta.get("model_alias")
            or meta.get("active_model")
            or meta.get("model")
            or ""
        ).strip()
        original_gpu = str(meta.get("gpu_tier") or meta.get("gpu") or "").strip()

        self.session_dir = state_dir
        self.state_dir = state_dir
        self.session_slug = str(meta.get("session_slug") or state_dir.name)
        self.session_id = str(meta.get("session_id") or self.session_slug.replace("platodoom-chat-", ""))

        raw_loaded_title = str(meta.get("title") or "").strip()
        if is_placeholder_or_raw_title(raw_loaded_title):
            from platodoom.vision import extract_message_text_for_history

            first_user_msg = ""
            for m in loaded_msgs:
                if m.get("role") == "user":
                    m_txt = extract_message_text_for_history(m).strip()
                    if m_txt:
                        first_user_msg = m_txt
                        break
            self.title = derive_fallback_conversation_title(first_user_msg) if first_user_msg else "General Discussion"
            self.title_source = "fallback"
            self.title_generated = bool(first_user_msg)
        else:
            self.title = raw_loaded_title
            self.title_source = str(meta.get("title_source") or "model")
            self.title_generated = bool(meta.get("title_generated", True))

        self.created_at = str(meta.get("created_at") or self.created_at)
        self.updated_at = str(meta.get("updated_at") or self.updated_at)

        model_changed_note: Optional[str] = None
        if live_compute_snapshot is not None:
            # Restore ALL live compute/model/GPU/engine/context/vision/lease state byte-for-byte unchanged
            for attr_name, attr_val in live_compute_snapshot.items():
                setattr(self, attr_name, attr_val)
            self.owner_session_slug = (
                self.session_slug
                if live_compute_snapshot["gpu_role"] == "owner"
                else live_compute_snapshot["owner_session_slug"]
            )
            if original_model and original_model != self.active_model:
                orig_gpu_txt = f" on {original_gpu}" if original_gpu else ""
                model_changed_note = (
                    f"Originally created on '{original_model}'{orig_gpu_txt}; "
                    f"resumed on currently active model '{self.active_model}' ({self.gpu_tier})."
                )
        else:
            target_model = original_model or self.active_model
            self.active_model = target_model
            self.model_profile = _resolve_model_profile(self.active_model, self.config)
            self.model_spec = self.model_profile
            self.hf_repo_id = str(self.model_profile.get("hf_repo_id", self.active_model))
            self.model_id = self.hf_repo_id
            self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)

            if meta.get("gpu_tier"):
                norm_t, nom_vram, mem_t, _ = _resolve_hardware_tier_info(str(meta["gpu_tier"]))
                self.gpu_tier = norm_t
                self.memory_type = mem_t
                if meta.get("vram_total_gb") is not None:
                    self.vram_total_gb = float(meta["vram_total_gb"])
                else:
                    self.vram_total_gb = nom_vram
            if "stack_preset" in meta:
                self.stack_preset = meta.get("stack_preset")
            if "active_stack" in meta and isinstance(meta.get("active_stack"), dict):
                self.active_stack = meta.get("active_stack")
            if isinstance(meta.get("resident_models"), list):
                self.resident_models = [str(m) for m in meta["resident_models"] if str(m).strip()]
            if isinstance(meta.get("inactive_models"), list):
                self.inactive_models = [str(m) for m in meta["inactive_models"] if str(m).strip()]
            if isinstance(meta.get("model_agent_counts"), dict):
                self.model_agent_counts = {str(k): int(v) for k, v in meta["model_agent_counts"].items()}

        if isinstance(meta.get("last_batch_meta"), dict):
            self.last_batch_meta = dict(meta["last_batch_meta"])
        if meta.get("storage_uri"):
            self.storage_uri = str(meta["storage_uri"])

        restored_access = str(meta.get("access_mode") or "confirm-writes")
        restored_wf = str(
            meta.get("workflow_mode")
            or ("plan" if restored_access == "read-only" else "build")
        )
        self.workflow_mode = "plan" if (restored_wf == "plan" or restored_access == "read-only") else "build"
        self.access_mode = "read-only" if self.workflow_mode == "plan" else restored_access
        self.previous_write_access_mode = str(
            meta.get("previous_write_access_mode")
            or (restored_access if restored_access != "read-only" else "confirm-writes")
        )

        self._omp_session_approved_tools.clear()
        self.pending_attachments.clear()
        from platodoom.config import resolve_vision_cache_dir
        from platodoom.vision import normalize_detail_tier

        if meta.get("vision_detail_tier"):
            try:
                self.vision_detail_tier = normalize_detail_tier(str(meta["vision_detail_tier"]))
            except ValueError:
                pass
        if isinstance(meta.get("active_image_budget"), int) and int(meta["active_image_budget"]) > 0:
            self.active_image_budget = int(meta["active_image_budget"])
        self._vision_image_ledger.load_records(meta.get("image_history_index") or [])
        self.vision_cache_dir = resolve_vision_cache_dir(self.session_slug, env=self.env)
        self.close_omp_rpc_session()
        self.tool_state["session_slug"] = self.session_slug
        self.tool_state["workflow_mode"] = self.workflow_mode
        self.tool_state["access_mode"] = self.access_mode

        if loaded_msgs:
            self.messages = [dict(m) for m in loaded_msgs if isinstance(m, dict)]
            self._refresh_system_prompt()
        else:
            self.messages = [{"role": "system", "content": self._build_system_prompt()}]

        self.turn_count = sum(1 for m in self.messages if m.get("role") == "user")

        if warm_endpoint:
            if old_slug != self.session_slug:
                try:
                    rebind_session_lease(
                        warm_endpoint,
                        old_session_slug=old_slug,
                        new_session_slug=self.session_slug,
                        consumer_pid=os.getpid(),
                        model_alias=self.active_model,
                        env=self.env,
                    )
                except Exception:
                    pass
        else:
            ep_file = state_dir / "endpoint.json"
            if ep_file.is_file():
                try:
                    ep_data = json.loads(ep_file.read_text(encoding="utf-8"))
                    if isinstance(ep_data, dict):
                        ep_status = str(ep_data.get("status") or "").strip().lower()
                        if ep_data.get("endpoint_url") and ep_status not in ("offline", "terminated", "failed"):
                            self.endpoint_url = normalize_colab_endpoint_url(str(ep_data["endpoint_url"]))
                            self.gpu_role = ep_data.get("gpu_role")
                            self.owner_session_slug = ep_data.get("owner_session_slug")
                            self.owned_daemon_pid = ep_data.get("owned_daemon_pid")
                            self.adopted_daemon_pid = ep_data.get("adopted_daemon_pid")
                            self.daemon_session_slug = ep_data.get("daemon_session_slug")
                            restored_lm = str(
                                ep_data.get("endpoint_launch_mode")
                                or ep_data.get("launch_mode")
                                or ("manual" if ep_data.get("manual_launch") is True else "")
                            ).strip().lower() or None
                            if restored_lm in ("manual", "background", "external"):
                                self.endpoint_launch_mode = restored_lm
                                self.ownership_mode = _launch_mode_to_ownership_mode(restored_lm)
                            elif ep_data.get("ownership_mode"):
                                self.ownership_mode = str(ep_data["ownership_mode"]).strip().lower()
                            if isinstance(ep_data.get("warm_vision_enabled"), bool):
                                self.warm_vision_enabled = bool(ep_data["warm_vision_enabled"])
                        if self.enable_vision is None and isinstance(ep_data.get("enable_vision"), bool):
                            self.enable_vision = bool(ep_data["enable_vision"])
                        if ep_data.get("bearer_token") and ep_data["bearer_token"] != "[REDACTED]":
                            self.bearer_token = str(ep_data["bearer_token"])
                except Exception:
                    pass

        self.save_state()
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass
        return {
            "ok": True,
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "title": self.title,
            "active_model": self.active_model,
            "model_alias": self.active_model,
            "hf_repo_id": self.hf_repo_id,
            "gpu_tier": self.gpu_tier,
            "original_model": original_model or self.active_model,
            "original_gpu": original_gpu or self.gpu_tier,
            "compute_preserved": bool(warm_endpoint),
            "model_changed_note": model_changed_note,
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            "turn_count": self.turn_count,
            "message_count": len(self.messages),
            "estimated_tokens": estimate_messages_tokens(self.messages),
            "state_dir": str(self.session_dir),
        }

    def start_new_conversation(self, title: Optional[str] = None) -> Dict[str, Any]:
        """
        Flushes the current session to disk and starts a fresh conversation with a new `session_slug`
        while reusing the warm Colab GPU endpoint (`<= 200 ms`, FR-4.2) and rebinding its active lease.
        """
        self.save_state()
        old_slug = self.session_slug
        sessions_parent = self.session_dir.parent
        new_id = secrets.token_hex(4)
        new_slug = f"platodoom-chat-{new_id}"
        self.session_id = new_id
        self.session_slug = new_slug
        self.session_dir = sessions_parent / new_slug
        self.state_dir = self.session_dir

        if self.endpoint_url:
            if self.gpu_role == "owner":
                if not self.daemon_session_slug:
                    self.daemon_session_slug = old_slug
                self.owner_session_slug = self.session_slug
            try:
                rebind_session_lease(
                    self.endpoint_url,
                    old_session_slug=old_slug,
                    new_session_slug=self.session_slug,
                    consumer_pid=os.getpid(),
                    model_alias=self.active_model,
                    env=self.env,
                )
            except Exception:
                pass

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        explicit_t = str(title).strip() if (title and str(title).strip()) else ""
        self.title = explicit_t if explicit_t else "New Conversation"
        self.title_source = "user" if (explicit_t and not is_placeholder_or_raw_title(explicit_t)) else "default"
        self.title_generated = self.title_source == "user"
        self.created_at = now_iso
        self.updated_at = now_iso
        self.turn_count = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self._omp_session_approved_tools.clear()
        self.pending_attachments.clear()
        self._vision_image_ledger.clear()
        from platodoom.config import resolve_vision_cache_dir
        from platodoom.vision import prune_vision_cache

        try:
            prune_vision_cache(self.vision_cache_dir, clear_all=True)
        except Exception:
            pass
        self.vision_cache_dir = resolve_vision_cache_dir(self.session_slug, env=self.env)
        self.close_omp_rpc_session()
        self.tool_state["session_slug"] = self.session_slug
        self.messages = [{"role": "system", "content": self._build_system_prompt()}]
        self.save_state()
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass
        return {
            "ok": True,
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "title": self.title,
            "active_model": self.active_model,
            "gpu_tier": self.gpu_tier,
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            "message_count": len(self.messages),
            "state_dir": str(self.session_dir),
        }

    def clear_conversation(self) -> Dict[str, Any]:
        """
        AGY-style `/clear` (FS-019 §5.1):
        - If current conversation has >= 1 user turn: saves and preserves it (ensuring a clean
          human-readable title) and opens a brand-new conversation on the EXACT same model,
          Colab notebook, live endpoint, and GPU (<= 250 ms, 0 reprovisioning).
        - If current conversation has 0 user turns: resets cleanly in place without creating
          junk zero-turn directories in `~/.platodoom/sessions/`.
        """
        if self._has_user_turns():
            if is_placeholder_or_raw_title(self.title):
                from platodoom.vision import extract_message_text_for_history

                for m in self.messages:
                    if m.get("role") == "user":
                        m_txt = extract_message_text_for_history(m).strip()
                        if m_txt:
                            self.title = derive_fallback_conversation_title(m_txt)
                            if self.title_source == "default":
                                self.title_source = "fallback"
                            break
            prev_slug = self.session_slug
            prev_title = self.title
            created = self.start_new_conversation()
            return {
                **created,
                "saved_previous": True,
                "previous_session_slug": prev_slug,
                "previous_title": prev_title,
                "endpoint_url": self.endpoint_url,
            }

        # 0-turn empty conversation: reset cleanly in-place with zero junk directories created
        self.messages = [{"role": "system", "content": self._build_system_prompt()}]
        self.turn_count = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.title = "New Conversation"
        self.title_source = "default"
        self.title_generated = False
        self._omp_session_approved_tools.clear()
        self.pending_attachments.clear()
        self._vision_image_ledger.clear()
        from platodoom.vision import prune_vision_cache

        try:
            prune_vision_cache(self.vision_cache_dir, clear_all=True)
        except Exception:
            pass
        self.close_omp_rpc_session()
        return {
            "ok": True,
            "saved_previous": False,
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "title": self.title,
            "active_model": self.active_model,
            "gpu_tier": self.gpu_tier,
            "endpoint_url": self.endpoint_url,
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            "message_count": len(self.messages),
            "state_dir": str(self.session_dir),
        }

    def rename_conversation(self, new_title: str) -> Dict[str, Any]:
        """Updates the current conversation title and persists `session.json` and `transcript.jsonl` (FR-4.2)."""
        cleaned = str(new_title or "").strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be empty.")
        with self._title_lock:
            self.title = cleaned[:120]
            self.title_source = "user"
            self.title_generated = True
        self.save_state()
        self.append_transcript_event(
            {"event": "session_rename", "title": self.title, "title_source": "user"}
        )
        return {
            "ok": True,
            "session_id": self.session_id,
            "session_slug": self.session_slug,
            "title": self.title,
            "title_source": "user",
        }

    def _workspace_has_active_endpoint_record(self) -> bool:
        """Returns True if `<project_root>/.sandcastle/colab_qwen_endpoint.json` contains a non-empty online URL."""
        for fname in ("colab_qwen_endpoint.json", "colab_endpoint.json"):
            cand = self.project_root / ".sandcastle" / fname
            if cand.is_file():
                try:
                    data = json.loads(cand.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and str(data.get("endpoint_url") or "").strip():
                        if str(data.get("status") or "").strip().lower() not in ("offline", "terminated", "failed"):
                            return True
                except Exception:
                    continue
        return False

    def set_lifecycle_notice_mode(self, *, defer_stderr: bool) -> None:
        """Controls whether `_emit_lifecycle_notice` echoes to stderr immediately or buffers for REPL drain (`ERR-20-04`, `ERR-20-08`)."""
        self._defer_lifecycle_stderr = bool(defer_stderr)

    def _emit_lifecycle_notice(self, message: str) -> None:
        """Records and visibly emits concise GPU/async lifecycle decisions (single deduplicated delivery channel)."""
        cleaned = str(message or "").strip()
        if not cleaned:
            return
        self.last_lifecycle_notice = cleaned
        if callable(self._lifecycle_notice_callback):
            if cleaned not in self.lifecycle_notices:
                self.lifecycle_notices.append(cleaned)
            try:
                self._lifecycle_notice_callback(cleaned)
                return
            except Exception:
                pass
        if self._defer_lifecycle_stderr:
            if cleaned not in self.lifecycle_notices:
                self.lifecycle_notices.append(cleaned)
            return
        try:
            print(cleaned, file=sys.stderr)
        except Exception:
            pass

    def drain_lifecycle_notices(self) -> List[str]:
        """Returns and clears buffered lifecycle notices for interactive REPL display."""
        out = list(self.lifecycle_notices)
        self.lifecycle_notices.clear()
        return out

    @property
    def _omp_rpc_session(self) -> Optional[Any]:
        box = getattr(self, "_omp_rpc_session_box", None)
        return box[0] if box else None

    @_omp_rpc_session.setter
    def _omp_rpc_session(self, value: Optional[Any]) -> None:
        box = getattr(self, "_omp_rpc_session_box", None)
        if box is None:
            self._omp_rpc_session_box = [value]
        else:
            box[0] = value

    def set_persistent_rpc(self, enabled: bool) -> None:
        """Enables or disables persistent multi-turn `OmpRpcSession` reuse for this `PlatoSession` (`ERR-02`, `ERR-03`)."""
        want = bool(enabled)
        self._persistent_rpc = want
        if not want:
            self.close_omp_rpc_session()

    def close_omp_rpc_session(self) -> None:
        """Closes and tears down any active persistent `omp --mode rpc-ui` worker owned by this session."""
        box = getattr(self, "_omp_rpc_session_box", None)
        if box:
            _close_omp_rpc_session_box(box)

    def close(self) -> None:
        """Releases the session's persistent `omp` worker and active GPU lease without terminating shared daemons."""
        self.close_omp_rpc_session()
        self.release_lease()

    def __enter__(self) -> "PlatoSession":
        return self

    def __exit__(self, _exc_type: Any, _exc_val: Any, _exc_tb: Any) -> None:
        self.close()

    def release_lease(self) -> Dict[str, Any]:
        """Releases ONLY this session's active lease on `self.endpoint_url`. Never terminates any daemon."""
        self.close_omp_rpc_session()
        if not self.endpoint_url:
            return {"ok": True, "released": False, "remaining_leases": []}
        try:
            return release_lease(
                self.endpoint_url,
                session_slug=self.session_slug,
                env=self.env,
            )
        except Exception as exc:
            return {"ok": False, "released": False, "error": str(exc), "remaining_leases": []}

    def get_lease_status(self) -> Dict[str, Any]:
        """Returns live pruned lease inspection metadata for `self.endpoint_url`."""
        if not self.endpoint_url:
            return {
                "ok": True,
                "exists": False,
                "endpoint_url": None,
                "gpu_role": self.gpu_role,
                "owner_session_slug": self.owner_session_slug,
                "active_leases": [],
                "other_active_leases": [],
                "active_borrowers": [],
                "active_lease_count": 0,
                "active_borrower_count": 0,
                "status": "offline",
            }
        info = inspect_endpoint_leases(
            self.endpoint_url,
            viewer_session_slug=self.session_slug,
            env=self.env,
        )
        eff_role = self.gpu_role or info.get("role_for_session")
        if eff_role is None and info.get("owner_session_slug"):
            eff_role = "owner" if info["owner_session_slug"] == self.session_slug else "borrower"
        return {
            **info,
            "gpu_role": eff_role,
        }

    def _should_attempt_warm_discovery(self) -> bool:
        """Determines whether cross-registry warm discovery should run automatically without leaking into bare offline tmp tests."""
        if self._new_gpu:
            return False
        if self._auto_attach_warm is False:
            return False
        if self._auto_attach_warm is True:
            return True
        if (self.env.get("PLATODOOM_HOME") or "").strip() or (self.env.get("PLATODOOM_CONFIG_DIR") or "").strip():
            return True
        if self._workspace_has_active_endpoint_record():
            return True
        if "PYTEST_CURRENT_TEST" in os.environ:
            return False
        return True

    def _sync_standby_if_small(self) -> None:
        """Syncs small-tier (`T4` / `v5e-1`) live endpoints to `<platodoom_home>/standby/endpoint.json`."""
        if not self.endpoint_url:
            return
        has_isolated_home = bool(
            (self.env.get("PLATODOOM_CONFIG_DIR") or "").strip()
            or (self.env.get("PLATODOOM_HOME") or "").strip()
        )
        if not self._sync_standby and not has_isolated_home:
            if "PYTEST_CURRENT_TEST" in os.environ:
                return
            try:
                from platodoom.standby import resolve_standby_endpoint_path

                if not resolve_standby_endpoint_path(env=self.env).is_file():
                    return
            except Exception:
                return
        try:
            from platodoom.standby import sync_standby_from_live_small_endpoint

            is_manual_standby = getattr(self, "endpoint_launch_mode", None) == "manual"
            sync_standby_from_live_small_endpoint(
                {
                    "endpoint_url": self.endpoint_url,
                    "bearer_token": self.bearer_token,
                    "active_model": self.active_model,
                    "resident_models": getattr(self, "resident_models", None) or [self.active_model],
                    "gpu_tier": self.gpu_tier,
                    "vram_total_gb": self.vram_total_gb,
                    "launch_mode": getattr(self, "endpoint_launch_mode", None),
                    "ownership_mode": getattr(self, "ownership_mode", None),
                    "manual_launch": is_manual_standby,
                    "daemon_pid": (
                        None
                        if is_manual_standby
                        else (self.owned_daemon_pid or self.adopted_daemon_pid or os.getpid())
                    ),
                },
                env=self.env,
            )
        except Exception:
            pass

    def _ingest_live_telemetry(self, payload: Optional[Mapping[str, Any]]) -> None:
        """Ingests authoritative live `/health`, `/v1/models`, or switch/provision telemetry and reconciles physical GPU tier."""
        if not isinstance(payload, Mapping):
            return
        from platodoom.catalog import reconcile_physical_gpu_tier

        raw_eng = payload.get("engine") or payload.get("backend")
        if isinstance(raw_eng, str) and raw_eng.strip():
            self.active_engine = raw_eng.strip()
        raw_ckpt = payload.get("checkpoint_id")
        if isinstance(raw_ckpt, str) and raw_ckpt.strip():
            self.checkpoint_id = raw_ckpt.strip()
        raw_place = payload.get("memory_placement")
        if isinstance(raw_place, str) and raw_place.strip():
            self.memory_placement = raw_place.strip()
        raw_accel = payload.get("accelerator_name")
        if isinstance(raw_accel, str) and raw_accel.strip():
            self.accelerator_name = raw_accel.strip()
        raw_cc = payload.get("compute_capability")
        if isinstance(raw_cc, str) and raw_cc.strip():
            self.compute_capability = raw_cc.strip()

        measured_vram: Optional[float] = None
        for vkey in ("vram_total_gib", "vram_total_gb", "total_vram_gb"):
            val = payload.get(vkey)
            if isinstance(val, (int, float)) and not isinstance(val, bool) and float(val) > 0:
                measured_vram = float(val)
                self.vram_total_gb = measured_vram
                break

        raw_tier = payload.get("gpu_tier") or payload.get("gpu_type") or payload.get("colab_gpu_type")
        tier_input = (
            raw_tier.strip()
            if isinstance(raw_tier, str) and raw_tier.strip()
            else (self.gpu_tier if measured_vram is not None else None)
        )
        if tier_input or measured_vram is not None:
            eff_vram_for_reconcile = measured_vram
            if eff_vram_for_reconcile is None and isinstance(self.vram_total_gb, (int, float)) and float(self.vram_total_gb) > 0:
                # Preserve physical measured ~79.25 GiB A100-80GB when a generic "A100" arrives without VRAM field
                if str(tier_input or "").strip().upper() == "A100" and float(self.vram_total_gb) >= 70.0:
                    eff_vram_for_reconcile = float(self.vram_total_gb)
            reconciled_tier, reconciled_vram = reconcile_physical_gpu_tier(
                tier_input or self.gpu_tier,
                vram_total_gib=eff_vram_for_reconcile,
                compute_capability=getattr(self, "compute_capability", None),
                accelerator_name=getattr(self, "accelerator_name", None),
            )
            try:
                norm_t, _, mem_t, _ = _resolve_hardware_tier_info(reconciled_tier)
                self.gpu_tier = norm_t
                self.memory_type = mem_t
                if measured_vram is not None or eff_vram_for_reconcile is None:
                    self.vram_total_gb = reconciled_vram
            except ValueError:
                pass

        if isinstance(payload.get("vram_free_gib"), (int, float)) and not isinstance(payload.get("vram_free_gib"), bool):
            self.vram_free_gib = float(payload["vram_free_gib"])
        if isinstance(payload.get("host_ram_total_gib"), (int, float)) and not isinstance(payload.get("host_ram_total_gib"), bool):
            self.host_ram_total_gib = float(payload["host_ram_total_gib"])
        if isinstance(payload.get("host_ram_available_gib"), (int, float)) and not isinstance(payload.get("host_ram_available_gib"), bool):
            self.host_ram_available_gib = float(payload["host_ram_available_gib"])
        for ckey in ("active_context_length", "max_model_len"):
            cval = payload.get(ckey)
            if isinstance(cval, (int, float)) and not isinstance(cval, bool) and int(cval) > 0:
                self.active_context_length = int(cval)
                self.max_model_len = int(cval)
                break
        if isinstance(payload.get("vision"), bool):
            self.warm_vision_enabled = bool(payload["vision"])

    def _request_remote_colab_shutdown(
        self,
        endpoint_url: str,
        *,
        reason: str,
        timeout_sec: float = 6.0,
    ) -> Dict[str, Any]:
        """Issues authenticated `POST <origin>/v1/internal/shutdown` to stop serving and unassign Colab runtime."""
        norm_ep = normalize_colab_endpoint_url(endpoint_url)
        if not norm_ep:
            return {"ok": False, "attempted": False, "error": "empty endpoint_url"}
        origin = norm_ep[:-3] if norm_ep.endswith("/v1") else norm_ep
        shutdown_url = f"{origin}/v1/internal/shutdown"
        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "User-Agent": "Platodoom-Session-Shutdown/1.0",
        }
        tok = str(self.bearer_token or "").strip()
        if tok and tok != "EMPTY":
            headers["Authorization"] = f"Bearer {tok}"
        body = json.dumps({"unassign_runtime": True, "reason": str(reason or "operator shutdown")}).encode("utf-8")
        req = urllib.request.Request(shutdown_url, data=body, headers=headers, method="POST")
        try:
            with _open_session_http_request(req, timeout=min(6.0, max(1.0, float(timeout_sec)))) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(raw) if raw.strip() else {}
                except Exception:
                    parsed = {"raw": raw}
                return {
                    "ok": True,
                    "attempted": True,
                    "url": shutdown_url,
                    "response": parsed,
                }
        except Exception as exc:
            return {
                "ok": False,
                "attempted": True,
                "url": shutdown_url,
                "error": str(exc),
            }

    def _emit_warm_attach_notice_once(self) -> None:
        """Emits a single deduplicated `[platodoom] Warm-attached ...` notice with canonical physical GPU tier."""
        if not self.endpoint_url:
            return
        from platodoom.catalog import format_gpu_tier_label

        attach_key = (
            str(self.endpoint_url),
            str(self.gpu_role or "borrower"),
            str(self.active_model),
            str(self.gpu_tier),
        )
        if getattr(self, "_emitted_warm_attach_key", None) == attach_key:
            return
        self._emitted_warm_attach_key = attach_key
        owner_display = self.owner_session_slug or "unclaimed"
        gpu_label = format_gpu_tier_label(
            self.gpu_tier,
            vram_total_gib=self.vram_total_gb,
            compute_capability=getattr(self, "compute_capability", None),
            accelerator_name=getattr(self, "accelerator_name", None),
        )
        self._emit_lifecycle_notice(
            f"[platodoom] Warm-attached as {self.gpu_role} to {self.endpoint_url} "
            f"(owner: {owner_display}, model: {self.active_model}, gpu: {gpu_label})."
        )

    def _adopt_warm_endpoint_record(
        self,
        record: Dict[str, Any],
        probe: Optional[Dict[str, Any]] = None,
        *,
        save: bool = True,
        role: str = "borrower",
        acquire: bool = True,
        check_vision_mismatch: bool = True,
        emit_notice: bool = True,
    ) -> Dict[str, Any]:
        """
        Adopts a verified warm Colab endpoint record (`endpoint_url`, `bearer_token`, `gpu_tier`, `vram_total_gb`)
        while preserving distinct owner vs. borrower role and acquiring a lease without stealing daemon ownership.
        """
        from platodoom.catalog import reconcile_physical_gpu_tier

        norm_url = normalize_colab_endpoint_url(str(record.get("endpoint_url") or ""))
        if not norm_url:
            raise ValueError("Cannot adopt a warm endpoint record with an empty endpoint_url.")

        probe_vision, probe_max_len = _extract_probe_model_vision_and_context(
            probe,
            record=record,
            target_model=self.active_model,
        )
        if probe_vision is not None:
            self.warm_vision_enabled = probe_vision
        if check_vision_mismatch and self.enable_vision is True and self.warm_vision_enabled is False:
            raise WarmVisionMismatchError(
                f"Vision mode was explicitly requested (--vision), but warm GPU endpoint {norm_url} "
                f"is running text-only (vision=False / --language-model-only) for '{self.active_model}'. "
                "Use `--new-gpu --vision` to boot a fresh multimodal GPU or reload the model with vision enabled."
            )

        lease_info = (
            dict(record["_lease_info"])
            if isinstance(record.get("_lease_info"), dict)
            else inspect_endpoint_leases(norm_url, viewer_session_slug=self.session_slug, env=self.env)
        )
        if str(lease_info.get("status") or "active").lower() == "offline":
            raise RuntimeError(
                f"Cannot adopt warm endpoint {norm_url}: endpoint was marked offline "
                f"({lease_info.get('offline_reason') or 'operator shutdown'})."
            )

        self.endpoint_url = norm_url
        cand_tok = resolve_serving_bearer_token(record=record)
        if cand_tok and cand_tok != "EMPTY":
            self.bearer_token = cand_tok

        raw_tier = str(
            record.get("gpu_tier")
            or record.get("gpu_type")
            or record.get("colab_gpu_type")
            or self.gpu_tier
        ).strip()
        raw_vram_val: Optional[float] = None
        for vk in ("vram_total_gib", "vram_total_gb", "vram_gb"):
            if isinstance(record.get(vk), (int, float)) and not isinstance(record.get(vk), bool) and float(record[vk]) > 0:
                raw_vram_val = float(record[vk])
                break
        rec_tier, rec_vram = reconcile_physical_gpu_tier(
            raw_tier,
            vram_total_gib=raw_vram_val,
            compute_capability=record.get("compute_capability") or getattr(self, "compute_capability", None),
            accelerator_name=record.get("accelerator_name") or record.get("gpu_name") or getattr(self, "accelerator_name", None),
        )
        norm_tier, default_vram, mem_type, _ = _resolve_hardware_tier_info(rec_tier)
        self.gpu_tier = norm_tier
        self.memory_type = mem_type
        self.vram_total_gb = rec_vram if raw_vram_val is not None else default_vram

        owner_slug = (
            str(
                lease_info.get("owner_session_slug")
                or record.get("owner_session_slug")
                or record.get("session_slug")
                or ""
            ).strip()
            or None
        )
        eff_role = str(role or "borrower").strip().lower()
        if eff_role not in ("owner", "borrower"):
            eff_role = "borrower"
        self.gpu_role = eff_role

        raw_daemon_pid = (
            lease_info.get("owner_daemon_pid")
            or record.get("owned_daemon_pid")
            or record.get("daemon_pid")
        )
        live_owner_dpid = (
            int(raw_daemon_pid)
            if (isinstance(raw_daemon_pid, int) and not isinstance(raw_daemon_pid, bool) and is_pid_alive(raw_daemon_pid))
            else None
        )
        raw_adopted_lm = str(
            record.get("launch_mode")
            or record.get("endpoint_launch_mode")
            or lease_info.get("launch_mode")
            or ("manual" if record.get("manual_launch") is True else "")
        ).strip().lower()
        if raw_adopted_lm not in ("manual", "background", "external"):
            if str(record.get("ownership_mode") or "").strip().lower() == "manual_colab":
                raw_adopted_lm = "manual"
            elif live_owner_dpid is not None:
                raw_adopted_lm = "background"
            else:
                raw_adopted_lm = ""
        self.endpoint_launch_mode = raw_adopted_lm or None
        self.ownership_mode = _launch_mode_to_ownership_mode(self.endpoint_launch_mode)

        if eff_role == "owner":
            self.owner_session_slug = self.session_slug
            self.owned_daemon_pid = (
                None
                if self.endpoint_launch_mode == "manual"
                else (live_owner_dpid if (owner_slug in (None, self.session_slug)) else None)
            )
            self.daemon_pid = self.owned_daemon_pid
            self.adopted_daemon_pid = (
                None if (self.owned_daemon_pid is not None or self.endpoint_launch_mode == "manual") else live_owner_dpid
            )
            self.daemon_session_slug = (
                None
                if self.endpoint_launch_mode == "manual"
                else str(lease_info.get("daemon_session_slug") or record.get("daemon_session_slug") or self.session_slug).strip()
            )
        else:
            self.owner_session_slug = owner_slug
            self.owned_daemon_pid = None
            self.daemon_pid = None
            self.adopted_daemon_pid = None if self.endpoint_launch_mode == "manual" else live_owner_dpid
            self.daemon_session_slug = (
                None
                if self.endpoint_launch_mode == "manual"
                else (
                    str(lease_info.get("daemon_session_slug") or record.get("daemon_session_slug") or owner_slug or "").strip()
                    or None
                )
            )

        served = (probe or {}).get("models") or record.get("resident_models") or record.get("served_models")
        self.resident_models = (
            [str(m) for m in served if str(m).strip()]
            if isinstance(served, list) and served
            else [self.active_model]
        )
        if probe_max_len is not None and probe_max_len > 0:
            self.max_model_len = probe_max_len
            self.active_context_length = probe_max_len
        self._ingest_live_telemetry(record)
        self._ingest_live_telemetry(probe)

        if acquire:
            acq = acquire_lease(
                norm_url,
                session_slug=self.session_slug,
                role=eff_role,
                consumer_type=self._consumer_type,
                consumer_pid=os.getpid(),
                model_alias=self.active_model,
                gpu_tier=self.gpu_tier,
                daemon_pid=self.owned_daemon_pid,
                daemon_session_slug=self.daemon_session_slug,
                launch_mode=(self.endpoint_launch_mode if eff_role == "owner" else None),
                workspace_dir=self.workspace_dir if eff_role == "owner" else None,
                env=self.env,
            )
            if not acq.get("ok"):
                raise RuntimeError(str(acq.get("error") or f"Unable to acquire lease on {norm_url}."))

        if save:
            self.save_state()
            self._sync_standby_if_small()
        if emit_notice:
            self._emit_warm_attach_notice_once()
        return {
            "endpoint_url": self.endpoint_url,
            "bearer_token": self.bearer_token,
            "active_model": self.active_model,
            "gpu_tier": self.gpu_tier,
            "vram_total_gb": self.vram_total_gb,
            "resident_models": list(self.resident_models),
            "role": self.gpu_role,
            "gpu_role": self.gpu_role,
            "launch_mode": self.endpoint_launch_mode,
            "ownership_mode": self.ownership_mode,
            "owner_session_slug": self.owner_session_slug,
            "status": "Online",
        }

    def connect_manual_endpoint(
        self,
        raw_url: str,
        *,
        bearer_token: Optional[str] = None,
        probe_timeout_sec: float = 5.0,
        dns_retry_window_sec: float = 15.0,
        verify_inference: bool = False,
        discovery_source: str = "manual_paste",
    ) -> Dict[str, Any]:
        """
        FS-032 Part 1 State 3 verifier & registrar for a manually launched Colab endpoint:
        - Parses & validates URL syntax + optional `--token` override via `parse_manual_endpoint_input()`.
        - Pairs automatically with `self.bearer_token` unless overridden.
        - Probes live `/v1/models` + `/health` (`<= 5.0 s` per request; bounded DNS retries; fails fast on HTTP 401/403).
        - Registers manual ownership (`launch_mode="manual"`, `ownership_mode="manual_colab"`, `daemon_pid=None`)
          and acquires an atomic owner lease exempt from FR-7.1 Selenium Keep-Alive Daemon PID rejection.
        """
        norm_url, parsed_tok, parse_err = parse_manual_endpoint_input(raw_url)
        if parse_err or not norm_url:
            return {
                "ok": False,
                "auth_error": False,
                "error_code": "INVALID_ENDPOINT_URL",
                "error": parse_err or f"Invalid endpoint URL: {raw_url!r}",
            }

        eff_token = (
            str(bearer_token).strip()
            if (bearer_token and str(bearer_token).strip())
            else (parsed_tok or self.bearer_token)
        )
        bounded_timeout = min(max(float(probe_timeout_sec), 0.2), 5.0)
        probe_kwargs: Dict[str, Any] = {
            "api_key": eff_token,
            "bearer_token": eff_token,
            "timeout_sec": bounded_timeout,
            "verify_inference": bool(verify_inference),
            "expected_model": None,
            "dns_retry_window_sec": max(0.0, float(dns_retry_window_sec)),
            "dns_retry_interval_sec": 1.5,
            "fetch_health": True,
        }
        try:
            psig = inspect.signature(probe_colab_qwen_endpoint)
            if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in psig.parameters.values()):
                probe_kwargs = {k: v for k, v in probe_kwargs.items() if k in psig.parameters}
        except (ValueError, TypeError):
            pass

        probe = probe_colab_qwen_endpoint(norm_url, **probe_kwargs)
        http_status = probe.get("http_status") or probe.get("status_code")
        if probe.get("auth_error") or http_status in (401, 403) or probe.get("endpoint_state") == "unauthorized":
            auth_code = int(http_status or 401)
            return {
                "ok": False,
                "auth_error": True,
                "http_status": auth_code,
                "endpoint_state": "unauthorized",
                "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                "error": (
                    f"Authentication failed (HTTP {auth_code}): the server rejected the session bearer token. "
                    "Ensure you ran the notebook generated for this session, or supply the matching token via `--token <token>`."
                ),
            }

        if not probe.get("online"):
            return {
                "ok": False,
                "auth_error": False,
                "http_status": http_status,
                "endpoint_state": str(probe.get("endpoint_state") or "tunnel_unreachable"),
                "error_code": str(probe.get("error_code") or "COLAB_ENDPOINT_UNREACHABLE"),
                "error": str(
                    probe.get("error")
                    or probe.get("diagnostic_excerpt")
                    or f"Endpoint {norm_url} is unreachable or not ready."
                ),
            }

        health_sub = probe.get("health") if isinstance(probe.get("health"), Mapping) else None
        probe_vision, probe_max_len = _extract_probe_model_vision_and_context(
            probe,
            record=health_sub,
            target_model=self.active_model,
        )
        if probe_vision is None and isinstance(health_sub, Mapping) and isinstance(health_sub.get("vision"), bool):
            probe_vision = bool(health_sub["vision"])
        if self.enable_vision is True and probe_vision is False:
            return {
                "ok": False,
                "auth_error": False,
                "error_code": "VISION_MISMATCH",
                "error": (
                    f"Vision mode was requested (--vision), but manual Colab endpoint {norm_url} "
                    f"is serving text-only (vision=False)."
                ),
            }

        prev_ep = self.endpoint_url
        if prev_ep and normalize_colab_endpoint_url(prev_ep) != norm_url:
            try:
                self.release_lease()
            except Exception:
                pass

        self.endpoint_url = norm_url
        self.bearer_token = eff_token
        self.endpoint_launch_mode = "manual"
        self.ownership_mode = "manual_colab"
        self.gpu_role = "owner"
        self.owner_session_slug = self.session_slug
        self.owned_daemon_pid = None
        self.adopted_daemon_pid = None
        self.daemon_pid = None
        self.daemon_session_slug = None
        self._emitted_warm_attach_key = None

        served_models = [str(m) for m in (probe.get("models") or []) if str(m).strip()]
        self.resident_models = served_models if served_models else [self.active_model]
        if served_models:
            try:
                from curation.api_client import resolve_expected_model_identifiers

                expected_ids = {s.lower() for s in resolve_expected_model_identifiers(self.active_model)}
                matches_current = any(m.lower() in expected_ids for m in served_models)
                if not matches_current:
                    primary_served = served_models[0]
                    try:
                        cand_prof = _resolve_model_profile(primary_served, self.config)
                        self.active_model = str(cand_prof.get("alias") or primary_served)
                        self.model_profile = cand_prof
                        self.model_spec = cand_prof
                        self.hf_repo_id = str(cand_prof.get("hf_repo_id", primary_served))
                        self.model_id = self.hf_repo_id
                        self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)
                    except Exception:
                        pass
            except Exception:
                pass

        self._ingest_live_telemetry(probe)
        if health_sub is not None:
            self._ingest_live_telemetry(health_sub)
        if probe_vision is not None:
            self.warm_vision_enabled = probe_vision
        if probe_max_len is not None and probe_max_len > 0:
            self.active_context_length = probe_max_len
            self.max_model_len = probe_max_len

        self._refresh_system_prompt()

        live_input_modalities: Optional[List[str]] = None
        if isinstance(health_sub, dict):
            raw_h_mods = health_sub.get("input_modalities")
            if isinstance(raw_h_mods, list) and raw_h_mods:
                live_input_modalities = [str(m) for m in raw_h_mods if str(m).strip()]
        if not live_input_modalities and isinstance(probe, dict):
            p_details = probe.get("model_details") if isinstance(probe.get("model_details"), dict) else {}
            m_rec = p_details.get(self.active_model) if isinstance(p_details.get(self.active_model), dict) else None
            if m_rec is None and len(p_details) == 1:
                only_val = next(iter(p_details.values()))
                if isinstance(only_val, dict):
                    m_rec = only_val
            if isinstance(m_rec, dict):
                raw_m_mods = m_rec.get("input_modalities") or m_rec.get("input")
                if isinstance(raw_m_mods, list) and raw_m_mods:
                    live_input_modalities = [str(m) for m in raw_m_mods if str(m).strip()]
        if not live_input_modalities:
            live_input_modalities = ["text", "image"] if self.warm_vision_enabled else ["text"]
        self.input_modalities = list(live_input_modalities)

        reg_metadata: Dict[str, Any] = {
            "bearer_token": eff_token,
            "active_model": self.active_model,
            "model": self.active_model,
            "model_alias": self.active_model,
            "served_models": list(self.resident_models),
            "resident_models": list(self.resident_models),
            "gpu_tier": self.gpu_tier,
            "gpu_type": self.gpu_tier,
            "colab_gpu_type": self.gpu_tier,
            "vram_total_gb": self.vram_total_gb,
            "vram_total_gib": self.vram_total_gb,
            "vram_free_gib": self.vram_free_gib,
            "host_ram_total_gib": self.host_ram_total_gib,
            "host_ram_available_gib": self.host_ram_available_gib,
            "accelerator_name": self.accelerator_name,
            "compute_capability": self.compute_capability,
            "engine": self.active_engine,
            "active_engine": self.active_engine,
            "checkpoint_id": self.checkpoint_id,
            "memory_placement": self.memory_placement,
            "active_context_length": self.active_context_length,
            "max_model_len": self.active_context_length,
            "vision": self.warm_vision_enabled,
            "input_modalities": list(live_input_modalities),
            "gpu_role": "owner",
            "owner_session_slug": self.session_slug,
            "owner_pid": os.getpid(),
            "owned_daemon_pid": None,
            "daemon_pid": None,
            "daemon_session_slug": None,
            "launch_mode": "manual",
            "endpoint_launch_mode": "manual",
            "ownership_mode": "manual_colab",
            "manual_launch": True,
            "discovery_source": discovery_source,
            "latency_ms": float(probe.get("latency_ms") or 0.0),
            "inference_verified": bool(probe.get("inference_verified", False)),
            "message": f"Connected via Manual Colab ({discovery_source}) — Serving {self.active_model}",
        }
        try:
            register_colab_qwen_endpoint(
                norm_url,
                metadata=reg_metadata,
                repo_dir=self.project_root,
                include_global=False,
                session_slug=self.session_slug,
            )
        except Exception:
            pass

        acq = acquire_lease(
            norm_url,
            session_slug=self.session_slug,
            role="owner",
            consumer_type=self._consumer_type,
            consumer_pid=os.getpid(),
            model_alias=self.active_model,
            gpu_tier=self.gpu_tier,
            daemon_pid=None,
            daemon_session_slug=None,
            launch_mode="manual",
            workspace_dir=self.workspace_dir,
            env=self.env,
        )
        if not acq.get("ok"):
            return {
                "ok": False,
                "auth_error": False,
                "error_code": str(acq.get("error_code") or "LEASE_ACQUIRE_FAILED"),
                "error": str(acq.get("error") or f"Unable to acquire owner lease on {norm_url}."),
            }

        self.save_state()
        self._sync_standby_if_small()
        return {
            "ok": True,
            "connected": True,
            "status": "Online",
            "endpoint_url": self.endpoint_url,
            "launch_mode": "manual",
            "ownership_mode": "manual_colab",
            "ownership_label": "Manual Colab",
            "active_model": self.active_model,
            "gpu_tier": self.gpu_tier,
            "accelerator_name": self.accelerator_name,
            "vram_total_gb": self.vram_total_gb,
            "host_ram_total_gib": self.host_ram_total_gib,
            "active_engine": self.active_engine,
            "memory_placement": self.memory_placement,
            "active_context_length": self.active_context_length,
            "vision": self.warm_vision_enabled,
            "input_modalities": list(live_input_modalities),
            "resident_models": list(self.resident_models),
            "latency_ms": float(probe.get("latency_ms") or 0.0),
            "discovery_source": discovery_source,
        }

    def try_attach_warm_endpoint(
        self,
        target_model: Optional[str] = None,
        *,
        allow_inplace_switch: bool = True,
        probe_timeout_sec: float = 0.65,
        force_switch: Optional[bool] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Discovers and attaches to a live warm Colab instance across `standby/`, `.sandcastle/`, and `sessions/*`.
        - Bypassed completely when `--new-gpu` / `self._new_gpu` is enabled.
        - Bare startup (`not self._model_explicit and target_model is None`) adopts whatever model is
          already active on the live warm GPU with 0 evictions in < 1.0 s.
        - Attaches directly in `< 1.0 s` as a borrower when `target_model` is already loaded.
        - Performs an in-place model switch ONLY when the GPU has 0 other live leases (atomic claim win)
          or `force_switch=True`; leaves actively leased GPUs untouched so an isolated GPU is provisioned.
        """
        if self._new_gpu:
            self._emit_lifecycle_notice(
                "[platodoom] Dedicated GPU requested (--new-gpu); bypassing warm GPU reuse."
            )
            return None

        eff_model = str(target_model or self.active_model).strip()
        is_active_alias = eff_model.lower() in ("active", "selected") or (
            not self._model_explicit and target_model is None
        )
        eff_allow_inplace_switch = bool(allow_inplace_switch and not self._no_colab)
        if eff_allow_inplace_switch:
            self._warm_attach_attempted_with_switch = True
        eff_force = (
            False
            if self._no_colab
            else (self._force_switch if force_switch is None else bool(force_switch))
        )
        stack_specs = (
            (self.active_stack or {}).get("models")
            if isinstance(self.active_stack, dict) and int(self.active_stack.get("model_count", 1)) > 1
            else None
        )
        warm_res = discover_warm_colab_endpoints(
            repo_dir=self.workspace_dir,
            target_model=("active" if is_active_alias else eff_model),
            exclude_session_slug=self.session_slug,
            required_gpu_tier=(self.gpu_tier if self._explicit_gpu_requested else None),
            stack_models=stack_specs,
            probe_timeout_sec=probe_timeout_sec,
            config=self.config,
            env=self.env,
            allow_leased_switch=eff_force,
        )
        match_type = warm_res.get("match_type")
        cand = warm_res.get("candidate")
        probe = warm_res.get("probe")
        leased_others = warm_res.get("leased_other_endpoints") or []
        mismatched_live = warm_res.get("mismatched_live_endpoints") or []
        self._last_warm_mismatch_info = None

        if match_type != "exact_model_loaded":
            mismatch_candidates = mismatched_live or leased_others
            if not mismatch_candidates and match_type == "compatible_warm_switch" and isinstance(cand, dict) and not eff_allow_inplace_switch:
                mismatch_candidates = [
                    {
                        "endpoint_url": cand.get("endpoint_url"),
                        "resident_models": list((probe or {}).get("models") or cand.get("resident_models") or []),
                        "gpu_tier": cand.get("gpu_tier"),
                    }
                ]
            if mismatch_candidates:
                first_m = mismatch_candidates[0]
                self._last_warm_mismatch_info = {
                    "requested_model": eff_model,
                    "endpoint_url": first_m.get("endpoint_url"),
                    "served_models": list(first_m.get("resident_models") or []),
                    "gpu_tier": first_m.get("gpu_tier"),
                }

        if leased_others and match_type == "none":
            first_l = leased_others[0]
            l_models = ", ".join(first_l.get("resident_models") or ["unknown"])
            l_holders = ", ".join(
                str(e.get("session_slug") or e.get("lease_id") or "unknown")
                for e in (first_l.get("active_leases") or [])
            ) or str(first_l.get("owner_session_slug") or "active session")
            self._emit_lifecycle_notice(
                f"[platodoom] Existing warm GPU ({l_models} on {first_l.get('gpu_tier') or 'GPU'}) is actively leased "
                f"by {l_holders}; leaving it untouched (requested '{eff_model}')."
            )

        if not isinstance(cand, dict) or not cand.get("endpoint_url"):
            return None

        if match_type == "exact_model_loaded":
            live_models = [str(m).strip() for m in ((probe or {}).get("models") or cand.get("resident_models") or []) if str(m).strip()]
            probe_md = (probe or {}).get("model_details") if isinstance((probe or {}).get("model_details"), Mapping) else {}
            live_primary_model = ""
            if live_models:
                # Prefer an explicit alias match from live `/v1/models` over stale disk `cand["active_model"]`
                live_primary_model = live_models[0]
                first_md = probe_md.get(live_primary_model) if isinstance(probe_md, Mapping) else None
                if isinstance(first_md, Mapping) and str(first_md.get("alias") or "").strip():
                    live_primary_model = str(first_md["alias"]).strip()
            adopted_model_name = (
                str(live_primary_model or cand.get("active_model") or self.active_model).strip()
                if is_active_alias
                else eff_model
            )
            if adopted_model_name and adopted_model_name != self.active_model:
                try:
                    new_prof = _resolve_model_profile(adopted_model_name, self.config)
                    self.active_model = str(new_prof.get("alias", adopted_model_name))
                    self.model_profile = new_prof
                    self.model_spec = new_prof
                    self.hf_repo_id = str(new_prof.get("hf_repo_id", adopted_model_name))
                    self.model_id = self.hf_repo_id
                except Exception:
                    self.active_model = adopted_model_name
                    self.hf_repo_id = live_models[0] if live_models else adopted_model_name
                    self.model_id = self.hf_repo_id
                self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)
                self._refresh_system_prompt()
            try:
                adopted = self._adopt_warm_endpoint_record(cand, probe, save=True, role="borrower", acquire=True, emit_notice=True)
            except WarmVisionMismatchError:
                raise
            except Exception:
                return None
            return {
                **adopted,
                "attached": True,
                "match_type": "exact_model_loaded",
                "registry_source": cand.get("_registry_source"),
                "elapsed_ms": warm_res.get("elapsed_ms", 0.0),
            }

        if match_type == "compatible_warm_switch" and eff_allow_inplace_switch:
            cand_url = normalize_colab_endpoint_url(str(cand["endpoint_url"]))
            claimed_by_us = False
            claimed_role = "borrower"
            if not eff_force:
                claim_res = try_claim_idle_gpu_for_switch(
                    cand_url,
                    claimant_session_slug=self.session_slug,
                    target_model=eff_model,
                    consumer_type=self._consumer_type,
                    consumer_pid=os.getpid(),
                    gpu_tier=cand.get("gpu_tier"),
                    env=self.env,
                )
                if not claim_res.get("claimed"):
                    holders = ", ".join(
                        str(e.get("session_slug") or e.get("lease_id") or "unknown")
                        for e in (claim_res.get("active_leases") or [])
                    ) or str(claim_res.get("reason") or "active_leases_present")
                    self._emit_lifecycle_notice(
                        f"[platodoom] Warm GPU {cand_url} is actively leased ({holders}); "
                        f"leaving it untouched and provisioning an isolated GPU for '{eff_model}'."
                    )
                    return None
                claimed_by_us = True
                claimed_role = str(claim_res.get("role") or "borrower")

            prev_ep = self.endpoint_url
            prev_tok = self.bearer_token
            prev_tier = self.gpu_tier
            prev_mem = self.memory_type
            prev_vram = self.vram_total_gb
            prev_pid = self.daemon_pid
            prev_owned_pid = self.owned_daemon_pid
            prev_adopted_pid = self.adopted_daemon_pid
            prev_role = self.gpu_role
            prev_owner = self.owner_session_slug
            prev_dslug = self.daemon_session_slug
            prev_res = list(getattr(self, "resident_models", []))
            try:
                # Defer warm-attach notice until switch completes and physical tier/model settle
                self._adopt_warm_endpoint_record(
                    cand,
                    probe,
                    save=False,
                    role=claimed_role,
                    acquire=not claimed_by_us,
                    check_vision_mismatch=False,
                    emit_notice=False,
                )
                if stack_specs and self.stack_preset:
                    self.configure_stack(self.stack_preset)
                else:
                    self.switch_model(eff_model, force_switch=eff_force, enable_vision=self.enable_vision)
                self.save_state()
                self._sync_standby_if_small()
                self._emit_warm_attach_notice_once()
                return {
                    "attached": True,
                    "match_type": "compatible_warm_switch",
                    "endpoint_url": self.endpoint_url,
                    "bearer_token": self.bearer_token,
                    "active_model": self.active_model,
                    "gpu_tier": self.gpu_tier,
                    "vram_total_gb": self.vram_total_gb,
                    "role": self.gpu_role,
                    "gpu_role": self.gpu_role,
                    "owner_session_slug": self.owner_session_slug,
                    "registry_source": cand.get("_registry_source"),
                    "elapsed_ms": warm_res.get("elapsed_ms", 0.0),
                    "status": "Online",
                }
            except Exception:
                if claimed_by_us:
                    try:
                        release_lease(cand_url, session_slug=self.session_slug, env=self.env)
                    except Exception:
                        pass
                self.endpoint_url = prev_ep
                self.bearer_token = prev_tok
                self.gpu_tier = prev_tier
                self.memory_type = prev_mem
                self.vram_total_gb = prev_vram
                self.daemon_pid = prev_pid
                self.owned_daemon_pid = prev_owned_pid
                self.adopted_daemon_pid = prev_adopted_pid
                self.gpu_role = prev_role
                self.owner_session_slug = prev_owner
                self.daemon_session_slug = prev_dslug
                self.resident_models = prev_res
                return None

        return None

    def ensure_endpoint(
        self,
        auto_provision: bool = True,
        headless_launch: bool = True,
        force_reprovision: bool = False,
    ) -> Dict[str, Any]:
        """
        Verifies or provisions the isolated Colab GPU serving endpoint for `self.session_slug`,
        attaching in `< 1.0 s` to warm instances across registries before provisioning unless `--new-gpu` is active.
        """
        expected_probe_model: Any = self.active_model
        if isinstance(self.active_stack, dict) and int(self.active_stack.get("model_count", 1)) > 1:
            stack_aliases = [str(m.get("alias")) for m in (self.active_stack.get("models") or []) if m.get("alias")]
            if stack_aliases:
                expected_probe_model = stack_aliases

        # Detect operator-forced offline state immediately before attempting reuse
        if self.endpoint_url and not force_reprovision:
            try:
                cur_lease = inspect_endpoint_leases(
                    self.endpoint_url,
                    viewer_session_slug=self.session_slug,
                    env=self.env,
                )
            except Exception:
                cur_lease = {}
            if str(cur_lease.get("status") or "active").lower() == "offline":
                off_reason = str(
                    cur_lease.get("offline_reason")
                    or f"Endpoint {self.endpoint_url} was forced offline by operator."
                )
                self._emit_lifecycle_notice(
                    f"[platodoom] Attached endpoint {self.endpoint_url} is Offline: {off_reason}"
                )
                self.endpoint_url = None
                self.endpoint_launch_mode = None
                self.ownership_mode = None
                self.gpu_role = None
                self.owner_session_slug = None
                self.owned_daemon_pid = None
                self.adopted_daemon_pid = None
                self.daemon_pid = None
                self.daemon_session_slug = None
                self.save_state()
                if not auto_provision or self._explicit_endpoint_requested:
                    raise RuntimeError(f"Attached GPU endpoint is offline: {off_reason}")

        eff_auto_provision = bool(auto_provision and not self._no_colab)
        if (
            not self.endpoint_url
            and not force_reprovision
            and not self._explicit_endpoint_requested
            and not self._new_gpu
        ):
            attached = self.try_attach_warm_endpoint(
                None if not self._model_explicit else self.active_model,
                allow_inplace_switch=eff_auto_provision,
                probe_timeout_sec=0.65,
                force_switch=(self._force_switch if eff_auto_provision else False),
            )
            if attached and self.endpoint_url:
                return {
                    "endpoint_url": self.endpoint_url,
                    "bearer_token": self.bearer_token,
                    "active_model": self.active_model,
                    "gpu_tier": self.gpu_tier,
                    "vram_total_gb": self.vram_total_gb,
                    "stack_preset": self.stack_preset,
                    "active_stack": self.active_stack,
                    "match_type": attached.get("match_type"),
                    "gpu_role": self.gpu_role,
                    "owner_session_slug": self.owner_session_slug,
                    "status": "Online",
                }
            if not eff_auto_provision and self._last_warm_mismatch_info:
                mm = self._last_warm_mismatch_info
                raise RuntimeError(
                    f"No healthy Colab GPU endpoint is active for requested model '{mm.get('requested_model')}' "
                    f"(warm-only / auto-provisioning disabled; 0 notebooks booted): warm endpoint "
                    f"{mm.get('endpoint_url')} is currently serving {mm.get('served_models')} "
                    f"and will not be switched or hijacked."
                )

        if self.endpoint_url and not force_reprovision:
            probe_kwargs: Dict[str, Any] = {
                "api_key": self.bearer_token,
                "timeout_sec": 5.0,
                "verify_inference": False,
                "expected_model": expected_probe_model,
                "bearer_token": self.bearer_token,
            }
            try:
                psig = inspect.signature(probe_colab_qwen_endpoint)
                if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in psig.parameters.values()):
                    probe_kwargs = {k: v for k, v in probe_kwargs.items() if k in psig.parameters}
            except (ValueError, TypeError):
                pass

            probe = probe_colab_qwen_endpoint(self.endpoint_url, **probe_kwargs)
            if probe.get("online"):
                if probe.get("models"):
                    self.resident_models = [str(m) for m in probe["models"] if str(m).strip()]
                probe_vision, probe_max_len = _extract_probe_model_vision_and_context(
                    probe,
                    target_model=self.active_model,
                )
                if probe_vision is not None:
                    self.warm_vision_enabled = probe_vision
                if probe_max_len is not None and probe_max_len > 0:
                    self.max_model_len = probe_max_len
                    self.active_context_length = probe_max_len
                self._ingest_live_telemetry(probe)
                if self.enable_vision is True and self.warm_vision_enabled is False:
                    raise WarmVisionMismatchError(
                        f"Vision mode was explicitly requested (--vision), but warm GPU endpoint {self.endpoint_url} "
                        f"is running text-only (vision=False / --language-model-only) for '{self.active_model}'. "
                        "Use `--new-gpu --vision` to boot a fresh multimodal GPU or reload the model with vision enabled."
                    )
                try:
                    heartbeat_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        model_alias=self.active_model,
                        consumer_pid=os.getpid(),
                        env=self.env,
                    )
                except Exception:
                    pass
                self.save_state()
                self._sync_standby_if_small()
                return {
                    "endpoint_url": self.endpoint_url,
                    "bearer_token": self.bearer_token,
                    "active_model": self.active_model,
                    "gpu_tier": self.gpu_tier,
                    "stack_preset": self.stack_preset,
                    "active_stack": self.active_stack,
                    "gpu_role": self.gpu_role,
                    "owner_session_slug": self.owner_session_slug,
                    "status": "Online",
                }
            if probe.get("model_mismatch"):
                if not eff_auto_provision:
                    raise RuntimeError(
                        f"Colab model mismatch at {self.endpoint_url}: requested '{self.active_model}', "
                        f"but live warm session serves {probe.get('models')} "
                        f"(warm-only / auto-provisioning disabled; refusing to switch or hijack)."
                    )
                try:
                    if isinstance(self.active_stack, dict) and int(self.active_stack.get("model_count", 1)) > 1 and self.stack_preset:
                        self.configure_stack(self.stack_preset)
                    else:
                        self.switch_model(self.active_model, force_switch=self._force_switch, enable_vision=self.enable_vision)
                    self.save_state()
                    self._sync_standby_if_small()
                    return {
                        "endpoint_url": self.endpoint_url,
                        "bearer_token": self.bearer_token,
                        "active_model": self.active_model,
                        "gpu_tier": self.gpu_tier,
                        "stack_preset": self.stack_preset,
                        "active_stack": self.active_stack,
                        "gpu_role": self.gpu_role,
                        "owner_session_slug": self.owner_session_slug,
                        "status": "Online",
                    }
                except RuntimeError:
                    if not auto_provision:
                        raise
                    force_reprovision = True
            elif not self._explicit_endpoint_requested and not self._new_gpu and self._should_attempt_warm_discovery():
                # Stale session URL is unreachable; release stale lease and re-discover any warm endpoint before cold provisioning
                self.release_lease()
                self.endpoint_url = None
                self.endpoint_launch_mode = None
                self.ownership_mode = None
                self.gpu_role = None
                self.owner_session_slug = None
                self.owned_daemon_pid = None
                self.adopted_daemon_pid = None
                self.daemon_pid = None
                attached_fallback = self.try_attach_warm_endpoint(
                    None if not self._model_explicit else self.active_model,
                    allow_inplace_switch=eff_auto_provision,
                    probe_timeout_sec=0.65,
                    force_switch=(self._force_switch if eff_auto_provision else False),
                )
                if attached_fallback and self.endpoint_url:
                    return {
                        "endpoint_url": self.endpoint_url,
                        "bearer_token": self.bearer_token,
                        "active_model": self.active_model,
                        "gpu_tier": self.gpu_tier,
                        "vram_total_gb": self.vram_total_gb,
                        "stack_preset": self.stack_preset,
                        "active_stack": self.active_stack,
                        "match_type": attached_fallback.get("match_type"),
                        "gpu_role": self.gpu_role,
                        "owner_session_slug": self.owner_session_slug,
                        "status": "Online",
                    }

        if eff_auto_provision:
            if self.colab_launch_mode == "ask" and callable(self._launch_mode_prompt_handler):
                chosen_lm = self._launch_mode_prompt_handler()
                if not chosen_lm:
                    raise KeyboardInterrupt("Colab launch cancelled.")
                self.colab_launch_mode = str(normalize_colab_launch_mode(chosen_lm, default="manual") or "manual")
            if self.colab_launch_mode == "manual":
                if callable(self._manual_launch_handler):
                    handoff_res = self._manual_launch_handler()
                    if isinstance(handoff_res, dict) and handoff_res.get("connected") and self.endpoint_url:
                        return handoff_res
                    if isinstance(handoff_res, dict) and handoff_res.get("cancelled"):
                        raise KeyboardInterrupt("Manual Colab launch cancelled.")
                    err_detail = (
                        str(handoff_res.get("error") or "Manual Colab launch did not complete.")
                        if isinstance(handoff_res, dict)
                        else "Manual Colab launch did not complete."
                    )
                    raise RuntimeError(err_detail)
                raise RuntimeError(
                    "Manual Colab launch mode was explicitly requested in a non-interactive environment "
                    "with no live endpoint URL. Launch your Colab notebook manually and pass "
                    "`--endpoint <https-tunnel-url>` (or use `--background-colab` for automated headless launch)."
                )

        call_kwargs: Dict[str, Any] = {
            "repo_dir": self.workspace_dir,
            "auto_provision": eff_auto_provision,
            "include_global": False,
            "headless_launch": headless_launch,
            "session_slug": self.session_slug,
            "model_alias": self.active_model,
            "bearer_token": (
                self._explicit_bearer_token
                if not eff_auto_provision
                else (self._explicit_bearer_token or self.bearer_token)
            ),
            "gpu_override": (self.gpu_tier if self._explicit_gpu_requested else None),
            "max_parallel_agents": (
                sum(self.model_agent_counts.values()) if self.model_agent_counts else None
            ),
            "storage_uri": self.storage_uri,
            "stack_preset": self.stack_preset,
            "stack_models": (
                ((self.active_stack or {}).get("all_models") or (self.active_stack or {}).get("models"))
                if isinstance(self.active_stack, dict)
                else None
            ),
            "agent_counts": dict(self.model_agent_counts) if self.model_agent_counts else None,
            "force_reprovision": force_reprovision,
            "explicit_gpu_requested": self._explicit_gpu_requested,
            "sync_standby": self._sync_standby,
            "new_gpu": self._new_gpu,
            "force_switch": self._force_switch,
            "allow_cross_registry_warm": not self._new_gpu,
            "consumer_type": self._consumer_type,
            "enable_vision": self.enable_vision,
            "engine_preference": self.engine_preference,
            "gguf_repo_id": self.gguf_repo_id,
            "gguf_file": self.gguf_file,
            "max_model_len": self.explicit_max_model_len,
            "launch_mode": ("background" if self.colab_launch_mode in ("ask", "background") else self.colab_launch_mode),
        }
        try:
            sig = inspect.signature(ensure_colab_serving_endpoint)
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            if not has_var_kw:
                call_kwargs = {k: v for k, v in call_kwargs.items() if k in sig.parameters}
        except (ValueError, TypeError):
            pass

        rec = ensure_colab_serving_endpoint(**call_kwargs)
        self.endpoint_url = normalize_colab_endpoint_url(str(rec.get("endpoint_url", "")))
        rec_tok = str(rec.get("bearer_token") or rec.get("auth_token") or "").strip()
        if rec_tok and rec_tok != "EMPTY":
            self.bearer_token = rec_tok
        rec_tier = str(rec.get("gpu_tier") or rec.get("gpu_type") or rec.get("colab_gpu_type") or "").strip()
        if rec_tier:
            try:
                norm_t, def_vram, mem_t, _ = _resolve_hardware_tier_info(rec_tier)
                self.gpu_tier = norm_t
                self.memory_type = mem_t
                if rec.get("vram_total_gb") is not None:
                    self.vram_total_gb = float(rec["vram_total_gb"])
                elif not self._explicit_gpu_requested:
                    self.vram_total_gb = def_vram
            except Exception:
                pass
        if rec.get("served_models"):
            self.resident_models = [str(m) for m in rec["served_models"] if str(m).strip()]
        if isinstance(rec.get("vision"), bool):
            self.warm_vision_enabled = bool(rec["vision"])
        elif self.enable_vision is not None:
            self.warm_vision_enabled = bool(self.enable_vision)
        self._ingest_live_telemetry(rec)
        if self.enable_vision is True and self.warm_vision_enabled is False:
            raise WarmVisionMismatchError(
                f"Vision mode was explicitly requested (--vision), but endpoint {self.endpoint_url} "
                f"reported vision=False for '{self.active_model}'."
            )

        rec_lm = str(
            rec.get("launch_mode")
            or rec.get("endpoint_launch_mode")
            or ("manual" if rec.get("manual_launch") is True else "background")
        ).strip().lower()
        if rec_lm not in ("manual", "background", "external"):
            rec_lm = "background"
        self.endpoint_launch_mode = rec_lm
        self.ownership_mode = _launch_mode_to_ownership_mode(rec_lm)

        rec_role = str(rec.get("gpu_role") or "").strip().lower()
        is_borrowed_rec = (
            rec_role == "borrower"
            or (bool(rec.get("adopted_from_registry")) and rec_role != "owner")
            or (bool(rec.get("warm_attached")) and rec_role != "owner")
        )
        if is_borrowed_rec:
            self.gpu_role = "borrower"
            self.owner_session_slug = rec.get("owner_session_slug") or self.owner_session_slug
            self.owned_daemon_pid = None
            self.daemon_pid = None
            raw_ap = rec.get("adopted_daemon_pid")
            self.adopted_daemon_pid = (
                None if self.endpoint_launch_mode == "manual" else (int(raw_ap) if isinstance(raw_ap, int) else None)
            )
            self.daemon_session_slug = (
                None if self.endpoint_launch_mode == "manual" else (rec.get("daemon_session_slug") or self.owner_session_slug)
            )
            if self.endpoint_url:
                try:
                    acquire_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        role="borrower",
                        consumer_type=self._consumer_type,
                        consumer_pid=os.getpid(),
                        model_alias=self.active_model,
                        gpu_tier=self.gpu_tier,
                        env=self.env,
                    )
                except Exception:
                    pass
        else:
            self.gpu_role = "owner"
            self.owner_session_slug = self.session_slug
            raw_dpid = rec.get("owned_daemon_pid") if isinstance(rec.get("owned_daemon_pid"), int) else rec.get("daemon_pid")
            self.owned_daemon_pid = (
                None
                if self.endpoint_launch_mode == "manual"
                else (int(raw_dpid) if (isinstance(raw_dpid, int) and not isinstance(raw_dpid, bool) and raw_dpid > 1) else None)
            )
            self.daemon_pid = self.owned_daemon_pid
            self.adopted_daemon_pid = None
            self.daemon_session_slug = (
                None if self.endpoint_launch_mode == "manual" else str(rec.get("daemon_session_slug") or self.session_slug)
            )
            if self.endpoint_url:
                try:
                    acquire_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        role="owner",
                        consumer_type=self._consumer_type,
                        consumer_pid=os.getpid(),
                        model_alias=self.active_model,
                        gpu_tier=self.gpu_tier,
                        daemon_pid=self.owned_daemon_pid,
                        daemon_session_slug=self.daemon_session_slug,
                        launch_mode=self.endpoint_launch_mode,
                        workspace_dir=self.workspace_dir,
                        env=self.env,
                    )
                except Exception:
                    pass
                self._emit_lifecycle_notice(
                    f"[platodoom] Provisioned isolated GPU as owner: {self.endpoint_url} "
                    f"(model: {self.active_model}, gpu: {self.gpu_tier})."
                )
        self.save_state()
        self._sync_standby_if_small()
        return rec

    def _is_bound_daemon_alive(self) -> Optional[bool]:
        """Returns True if a tracked local Keep-Alive Daemon is alive, False if a tracked daemon died, or None if unmanaged/manual."""
        if getattr(self, "endpoint_launch_mode", None) == "manual":
            return None
        tracked_pids = [
            int(p)
            for p in (self.owned_daemon_pid, self.adopted_daemon_pid)
            if isinstance(p, int) and not isinstance(p, bool) and p > 1
        ]
        if tracked_pids:
            if any(is_pid_alive(p) for p in tracked_pids):
                return True
            eff_slug = self.daemon_session_slug or self.session_slug
            try:
                if is_directory_daemon_alive(self.project_root, session_slug=eff_slug):
                    return True
            except Exception:
                pass
            return False
        if self._explicit_endpoint_requested:
            return None
        eff_slug = self.daemon_session_slug or self.session_slug
        try:
            if is_directory_daemon_alive(self.project_root, session_slug=eff_slug):
                return True
        except Exception:
            pass
        return None

    def _poll_inflight_model_switch(
        self,
        base_url: str,
        target_alias: str,
        bearer_token: Optional[str] = None,
        *,
        expected_models: Optional[Sequence[str]] = None,
        poll_interval_sec: float = 2.0,
        max_consecutive_unreachable: int = 10,
        cancel_event: Optional[threading.Event] = None,
    ) -> Dict[str, Any]:
        """Polls `/v1/internal/switch-status` (falling back to `/health` + `/v1/models`) during async or tunnel-timeout
        model/stack switches with ZERO hardcoded wall-clock deadline. Fails fast on remote `failed`/`crashed`, HTTP 401,
        operator cancellation, dead bound daemon, or confirmed consecutive unreachability.
        """
        active_base_url = normalize_colab_endpoint_url(base_url) or str(base_url).strip().rstrip("/")
        tok = str(bearer_token or self.bearer_token or "").strip()
        headers = {
            "Authorization": f"Bearer {tok}",
            "ngrok-skip-browser-warning": "true",
            "User-Agent": "Platodoom-Session-Switch/1.0",
        }
        eff_interval = max(0.05, float(poll_interval_sec))
        eff_max_unreachable = max(1, int(max_consecutive_unreachable))
        consecutive_unreachable = 0
        idle_mismatch_count = 0
        last_stage: Optional[str] = None
        last_notice_mono = 0.0
        saw_live_daemon = self._is_bound_daemon_alive() is True

        def _sleep_step() -> None:
            if cancel_event is not None:
                if cancel_event.wait(eff_interval):
                    raise RuntimeError(f"Remote model switch to '{target_alias}' cancelled by operator.")
            else:
                time.sleep(eff_interval)

        def _check_rotation_or_dead_daemon(err_detail: str) -> bool:
            """Returns True if switched to a rotated live URL; raises immediately if bound daemon died."""
            nonlocal active_base_url
            try:
                rotated = resolve_rotated_endpoint_url(active_base_url, env=self.env)
            except Exception:
                rotated = None
            if rotated:
                norm_rot = normalize_colab_endpoint_url(rotated) or rotated
                if norm_rot and norm_rot != active_base_url:
                    self._emit_lifecycle_notice(
                        f"[platodoom] Endpoint rotated mid-switch ({active_base_url} -> {norm_rot}); continuing status polling."
                    )
                    active_base_url = norm_rot
                    return True
            daemon_state = self._is_bound_daemon_alive()
            if daemon_state is False or (saw_live_daemon and daemon_state is not True):
                raise RuntimeError(
                    f"Remote Colab daemon terminated mid-switch to '{target_alias}' ({err_detail})."
                )
            return False

        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise RuntimeError(f"Remote model switch to '{target_alias}' cancelled by operator.")

            server_root_url = active_base_url[:-3] if active_base_url.endswith("/v1") else active_base_url
            status_url = f"{server_root_url}/v1/internal/switch-status"
            health_url = f"{server_root_url}/health"
            use_health_fallback = False

            try:
                sreq = urllib.request.Request(status_url, headers=headers, method="GET")
                with _open_session_http_request(sreq, timeout=8.0) as sresp:
                    sdata = json.loads(sresp.read().decode("utf-8"))
                if isinstance(sdata, dict):
                    consecutive_unreachable = 0
                    j_status = str(sdata.get("status") or "").strip().lower()
                    cur_stage = str(sdata.get("stage") or j_status or "")
                    now_mono = time.monotonic()
                    if j_status == "running" and (cur_stage != last_stage or (now_mono - last_notice_mono) >= 15.0):
                        elapsed_val = sdata.get("elapsed_sec")
                        elapsed_txt = f" ({float(elapsed_val):.0f}s)" if isinstance(elapsed_val, (int, float)) else ""
                        self._emit_lifecycle_notice(
                            f"[platodoom] Switching to '{target_alias}': {cur_stage or 'running'}{elapsed_txt}..."
                        )
                        last_stage = cur_stage
                        last_notice_mono = now_mono

                    if j_status == "succeeded":
                        res_ok = dict(sdata["result"]) if isinstance(sdata.get("result"), dict) else {"ok": True, "active_model": target_alias}
                        if active_base_url != (normalize_colab_endpoint_url(base_url) or base_url):
                            res_ok.setdefault("rotated_endpoint_url", active_base_url)
                        return res_ok
                    if j_status == "failed":
                        res_err = sdata.get("result") if isinstance(sdata.get("result"), dict) else {}
                        return {
                            "ok": False,
                            **res_err,
                            "http_status": int(res_err.get("http_status") or sdata.get("http_status") or 500),
                        }
                    if j_status == "running":
                        idle_mismatch_count = 0
                        _sleep_step()
                        continue
                    use_health_fallback = True
                else:
                    use_health_fallback = True
            except urllib.error.HTTPError as http_err:
                if http_err.code in (401, 403):
                    raise RuntimeError(
                        f"HTTP {http_err.code} Unauthorized polling /v1/internal/switch-status for '{target_alias}'."
                    ) from http_err
                if http_err.code == 404:
                    use_health_fallback = True
                else:
                    err_desc = f"HTTP {http_err.code}"
                    if _check_rotation_or_dead_daemon(err_desc):
                        continue
                    consecutive_unreachable += 1
                    if consecutive_unreachable >= eff_max_unreachable:
                        raise RuntimeError(
                            f"Remote endpoint '{active_base_url}' unreachable for {consecutive_unreachable} consecutive "
                            f"switch-status polls ({err_desc}) while switching to '{target_alias}'."
                        ) from http_err
                    _sleep_step()
                    continue
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                err_desc = f"{type(exc).__name__}: {exc}"
                if _check_rotation_or_dead_daemon(err_desc):
                    continue
                consecutive_unreachable += 1
                if consecutive_unreachable >= eff_max_unreachable:
                    raise RuntimeError(
                        f"Remote endpoint '{active_base_url}' unreachable for {consecutive_unreachable} consecutive "
                        f"switch-status polls ({err_desc}) while switching to '{target_alias}'."
                    ) from exc
                _sleep_step()
                continue

            if use_health_fallback:
                hdata: Optional[Dict[str, Any]] = None
                health_err_desc = ""
                try:
                    hreq = urllib.request.Request(health_url, headers=headers, method="GET")
                    with _open_session_http_request(hreq, timeout=5.0) as hresp:
                        raw_h = hresp.read().decode("utf-8", errors="replace")
                        parsed_h = json.loads(raw_h) if raw_h.strip() else {}
                        if isinstance(parsed_h, dict):
                            hdata = parsed_h
                except urllib.error.HTTPError as herr:
                    if herr.code in (401, 403):
                        raise RuntimeError(
                            f"HTTP {herr.code} Unauthorized probing /health for '{target_alias}'."
                        ) from herr
                    try:
                        raw_h = herr.read().decode("utf-8", errors="replace")
                        parsed_h = json.loads(raw_h) if raw_h.strip() else {}
                        if isinstance(parsed_h, dict) and herr.code == 503 and parsed_h.get("status"):
                            hdata = parsed_h
                        else:
                            health_err_desc = f"HTTP {herr.code}"
                    except Exception:
                        health_err_desc = f"HTTP {herr.code}"
                except KeyboardInterrupt:
                    raise
                except Exception as hexc:
                    health_err_desc = f"{type(hexc).__name__}: {hexc}"

                if hdata is None:
                    if _check_rotation_or_dead_daemon(health_err_desc):
                        continue
                    consecutive_unreachable += 1
                    if consecutive_unreachable >= eff_max_unreachable:
                        raise RuntimeError(
                            f"Remote endpoint '{active_base_url}' unreachable for {consecutive_unreachable} consecutive "
                            f"polls ({health_err_desc}) while switching to '{target_alias}'."
                        )
                    _sleep_step()
                    continue

                consecutive_unreachable = 0
                status_str = str(hdata.get("status") or "").strip().lower()
                last_err = hdata.get("last_switch_error") or hdata.get("last_error_excerpt")
                if status_str == "crashed" or (status_str == "unloaded" and last_err):
                    raise RuntimeError(
                        f"Remote model switch to '{target_alias}' failed ({status_str}): {last_err or 'engine crashed/unloaded'}"
                    )
                if status_str == "switching":
                    idle_mismatch_count = 0
                    _sleep_step()
                    continue

                expected_arg: Any = list(expected_models) if expected_models else target_alias
                probe = probe_colab_qwen_endpoint(
                    active_base_url,
                    api_key=tok,
                    timeout_sec=5.0,
                    verify_inference=False,
                    expected_model=expected_arg,
                    bearer_token=tok,
                )
                if probe.get("online"):
                    return {"ok": True, "active_model": target_alias, "recovered_after_proxy_timeout": True}
                if probe.get("auth_error"):
                    raise RuntimeError(f"HTTP 401 Unauthorized probing /v1/models after switch to '{target_alias}'.")
                idle_mismatch_count += 1
                if idle_mismatch_count >= 3:
                    raise RuntimeError(
                        f"Remote switch status is idle and expected target '{target_alias}' is not loaded on "
                        f"'{active_base_url}' (served={probe.get('models')}, error={probe.get('error')})."
                    )
                _sleep_step()

    def configure_stack(
        self,
        preset_name: str,
        *,
        agent_counts: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Configures Solo (`x = 1`) or Co-Resident Multi-Model Stack (`x = 2..3`) preset on `self.gpu_tier`.
        Validates coarse declarative VRAM capacity (`sum(gpu_weights_gib) < usable_vram_gib`) before mutating state
        and loads all active (`n_i > 0`) stack models onto the bound serving endpoint while leaving `n_i == 0` models unloaded.
        """
        from platodoom.catalog import resolve_hardware_stack

        resolved_stack = resolve_hardware_stack(
            self.gpu_tier,
            stack_preset=preset_name,
            model_alias=self.active_model,
            config=self.config,
        )
        stack_models = list(resolved_stack.get("models") or [])
        if isinstance(agent_counts, dict):
            alloc_items: List[Dict[str, Any]] = []
            for sm in stack_models:
                al = str(sm.get("alias"))
                pr = str(sm.get("precision") or "Q4")
                n_val = agent_counts.get(f"{al}@{pr}", agent_counts.get(al, 1))
                alloc_items.append({"alias": al, "precision": pr, "agents": int(n_val)})
            return self.configure_multi_model_agents(
                alloc_items,
                gpu_tier=self.gpu_tier,
                stack_preset=str(resolved_stack.get("stack_preset") or preset_name),
            )
        stack_aliases = [str(m.get("alias")) for m in stack_models if m.get("alias")]
        remote_resp: Optional[Dict[str, Any]] = None

        if self.endpoint_url:
            norm_ep = normalize_colab_endpoint_url(self.endpoint_url)
            load_url = f"{norm_ep}/internal/load-stack"
            req_body = {
                "hardware_tier": self.gpu_tier,
                "stack_preset": resolved_stack.get("stack_preset"),
                "models": stack_models,
                "async": True,
            }
            req = urllib.request.Request(
                load_url,
                data=json.dumps(req_body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.bearer_token}",
                },
                method="POST",
            )
            stack_label = ",".join(stack_aliases) if stack_aliases else str(preset_name)
            try:
                with _open_session_http_request(req, timeout=30.0) as resp:
                    remote_resp = json.loads(resp.read().decode("utf-8"))
                    if isinstance(remote_resp, dict) and (
                        getattr(resp, "status", 200) == 202 or remote_resp.get("accepted") is True
                    ):
                        remote_resp = self._poll_inflight_model_switch(
                            norm_ep,
                            stack_label,
                            bearer_token=self.bearer_token,
                            expected_models=stack_aliases or None,
                        )
                    if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                        raise RuntimeError(
                            str(remote_resp.get("diagnostic") or remote_resp.get("error") or "Stack load failed.")
                        )
            except urllib.error.HTTPError as http_err:
                raw_err = ""
                try:
                    raw_err = http_err.read().decode("utf-8")
                except Exception:
                    pass
                if http_err.code == 524 or (http_err.code == 503 and "ERR_NGROK_3004" in raw_err):
                    remote_resp = self._poll_inflight_model_switch(
                        norm_ep,
                        stack_label,
                        bearer_token=self.bearer_token,
                        expected_models=stack_aliases or None,
                    )
                    if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                        raise RuntimeError(
                            str(remote_resp.get("diagnostic") or remote_resp.get("error") or "Stack load failed.")
                        )
                else:
                    raise RuntimeError(
                        f"Stack '{preset_name}' load rejected with HTTP {http_err.code}: {raw_err or http_err}"
                    ) from http_err
            except TimeoutError:
                remote_resp = self._poll_inflight_model_switch(
                    norm_ep,
                    stack_label,
                    bearer_token=self.bearer_token,
                    expected_models=stack_aliases or None,
                )
                if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                    raise RuntimeError(
                        str(remote_resp.get("diagnostic") or remote_resp.get("error") or "Stack load failed.")
                    )
            except RuntimeError:
                raise
            except Exception as exc:
                if "timed out" in str(exc).lower():
                    remote_resp = self._poll_inflight_model_switch(
                        norm_ep,
                        stack_label,
                        bearer_token=self.bearer_token,
                        expected_models=stack_aliases or None,
                    )
                    if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                        raise RuntimeError(
                            str(remote_resp.get("diagnostic") or remote_resp.get("error") or "Stack load failed.")
                        )
                else:
                    raise RuntimeError(f"Stack '{preset_name}' load failed on '{norm_ep}': {exc}") from exc

            if stack_aliases:
                post_probe = probe_colab_qwen_endpoint(
                    norm_ep,
                    api_key=self.bearer_token,
                    timeout_sec=5.0,
                    verify_inference=False,
                    expected_model=stack_aliases,
                    bearer_token=self.bearer_token,
                    fetch_health=True,
                )
                if not post_probe.get("online"):
                    raise RuntimeError(
                        f"Post-stack verification failed: endpoint '{norm_ep}' did not advertise {stack_aliases} ({post_probe.get('error')})."
                    )
                self._ingest_live_telemetry(post_probe)

        self.stack_preset = str(resolved_stack.get("stack_preset") or preset_name)
        self.active_stack = resolved_stack
        self.resident_models = list(stack_aliases)
        self.inactive_models = []
        self.model_agent_counts = {al: 1 for al in stack_aliases}
        if stack_aliases and self.active_model not in stack_aliases:
            self.active_model = stack_aliases[0]
            self.model_profile = _resolve_model_profile(self.active_model, self.config)
            self.model_spec = self.model_profile
            self.hf_repo_id = str(self.model_profile.get("hf_repo_id", self.active_model))
            self.model_id = self.hf_repo_id
            self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)
            self._refresh_system_prompt()

        self.save_state()
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass
        return {
            "ok": True,
            "hardware_tier": self.gpu_tier,
            "stack_preset": self.stack_preset,
            "stack_mode": resolved_stack.get("stack_mode"),
            "model_count": resolved_stack.get("model_count"),
            "active_model": self.active_model,
            "models": stack_models,
            "resident_models": list(self.resident_models),
            "inactive_unloaded_models": [],
            "total_weights_gb": resolved_stack.get("total_weights_gib", resolved_stack.get("total_weights_gb")),
            "total_weights_gib": resolved_stack.get("total_weights_gib", resolved_stack.get("total_weights_gb")),
            "remaining_vram_gib": resolved_stack.get("remaining_vram_gib"),
            "remote_load": remote_resp,
        }

    def configure_multi_model_agents(
        self,
        model_allocations: Any,
        *,
        gpu_tier: Optional[str] = None,
        stack_preset: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Configures `x` models with per-model agent counts `(n_1, ..., n_x)` on GPU 1 (`Spec 867`):
        - Loads ONLY active models (`n_i > 0`) once into GPU 1 VRAM.
        - Leaves `n_i == 0` models unloaded (`0` bytes VRAM, `0` compute).
        - Persists updated session metadata and transcript event exclusively on local disk.
        """
        from platodoom.catalog import resolve_multi_model_agent_allocation

        eff_tier = (
            gpu_tier
            if gpu_tier is not None
            else (self.gpu_tier if (self._explicit_gpu_requested or self.endpoint_url) else "auto")
        )
        alloc = resolve_multi_model_agent_allocation(
            model_allocations,
            gpu_tier=eff_tier,
            config=self.config,
        )
        selected_tier = str(alloc["hardware_tier"])
        norm_t, nom_vram, mem_t, tier_seqs = _resolve_hardware_tier_info(selected_tier)
        loaded_aliases = list(alloc["loaded_models"])
        inactive_aliases = list(alloc["inactive_unloaded_models"])
        remote_resp: Optional[Dict[str, Any]] = None

        if self.endpoint_url:
            norm_ep = normalize_colab_endpoint_url(self.endpoint_url)
            req_body = {
                "hardware_tier": norm_t,
                "stack_preset": stack_preset or "multi_model_agents",
                "models": alloc["all_models"],
                "agent_counts": alloc["agent_counts"],
                "async": True,
            }
            alloc_label = ",".join(loaded_aliases) if loaded_aliases else str(stack_preset or "multi_model_agents")
            last_err: Optional[Exception] = None
            for ep_suffix in ("/internal/load-stack", "/models/load_stack"):
                req = urllib.request.Request(
                    f"{norm_ep}{ep_suffix}",
                    data=json.dumps(req_body).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.bearer_token}",
                    },
                    method="POST",
                )
                try:
                    with _open_session_http_request(req, timeout=30.0) as resp:
                        remote_resp = json.loads(resp.read().decode("utf-8"))
                        if isinstance(remote_resp, dict) and (
                            getattr(resp, "status", 200) == 202 or remote_resp.get("accepted") is True
                        ):
                            remote_resp = self._poll_inflight_model_switch(
                                norm_ep,
                                alloc_label,
                                bearer_token=self.bearer_token,
                                expected_models=loaded_aliases or None,
                            )
                        if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                            raise RuntimeError(
                                str(remote_resp.get("diagnostic") or remote_resp.get("reason") or remote_resp.get("error") or "Multi-model agent load failed.")
                            )
                        last_err = None
                        break
                except urllib.error.HTTPError as http_err:
                    if http_err.code == 404 and ep_suffix == "/internal/load-stack":
                        last_err = http_err
                        continue
                    raw_err = ""
                    try:
                        raw_err = http_err.read().decode("utf-8")
                    except Exception:
                        pass
                    if http_err.code == 524 or (http_err.code == 503 and "ERR_NGROK_3004" in raw_err):
                        remote_resp = self._poll_inflight_model_switch(
                            norm_ep,
                            alloc_label,
                            bearer_token=self.bearer_token,
                            expected_models=loaded_aliases or None,
                        )
                        if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                            raise RuntimeError(
                                str(remote_resp.get("diagnostic") or remote_resp.get("reason") or remote_resp.get("error") or "Multi-model agent load failed.")
                            )
                        last_err = None
                        break
                    raise RuntimeError(
                        f"Multi-model agent allocation rejected with HTTP {http_err.code}: {raw_err or http_err}"
                    ) from http_err
                except TimeoutError:
                    remote_resp = self._poll_inflight_model_switch(
                        norm_ep,
                        alloc_label,
                        bearer_token=self.bearer_token,
                        expected_models=loaded_aliases or None,
                    )
                    if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                        raise RuntimeError(
                            str(remote_resp.get("diagnostic") or remote_resp.get("reason") or remote_resp.get("error") or "Multi-model agent load failed.")
                        )
                    last_err = None
                    break
                except RuntimeError:
                    raise
                except Exception as exc:
                    if "timed out" in str(exc).lower():
                        remote_resp = self._poll_inflight_model_switch(
                            norm_ep,
                            alloc_label,
                            bearer_token=self.bearer_token,
                            expected_models=loaded_aliases or None,
                        )
                        if isinstance(remote_resp, dict) and remote_resp.get("ok") is False:
                            raise RuntimeError(
                                str(remote_resp.get("diagnostic") or remote_resp.get("reason") or remote_resp.get("error") or "Multi-model agent load failed.")
                            )
                        last_err = None
                        break
                    raise RuntimeError(f"Multi-model agent allocation failed on '{norm_ep}': {exc}") from exc
            if last_err is not None:
                raise RuntimeError(f"Endpoint '{norm_ep}' did not accept multi-model stack load: {last_err}") from last_err

            if loaded_aliases:
                post_probe = probe_colab_qwen_endpoint(
                    norm_ep,
                    api_key=self.bearer_token,
                    timeout_sec=5.0,
                    verify_inference=False,
                    expected_model=loaded_aliases,
                    bearer_token=self.bearer_token,
                    fetch_health=True,
                )
                if not post_probe.get("online"):
                    raise RuntimeError(
                        f"Post-load verification failed: endpoint '{norm_ep}' did not advertise active models {loaded_aliases} ({post_probe.get('error')})."
                    )
                self._ingest_live_telemetry(post_probe)

        self.gpu_tier = norm_t
        self.memory_type = mem_t
        if not self.endpoint_url:
            self.vram_total_gb = nom_vram
        self.stack_preset = stack_preset or "multi_model_agents"
        self.active_stack = {
            "hardware_tier": norm_t,
            "stack_preset": self.stack_preset,
            "stack_mode": "idle_zero_agents" if len(loaded_aliases) == 0 else ("solo" if len(loaded_aliases) == 1 else "co_resident_stack"),
            "model_count": len(loaded_aliases),
            "configured_model_count": int(
                alloc.get("x_configured")
                if alloc.get("x_configured") is not None
                else alloc.get("configured_model_count", len(alloc.get("all_models") or []))
            ),
            "total_agents": int(alloc["total_agents"]),
            "models": list(alloc["active_models"]),
            "inactive_models": list(alloc["inactive_models"]),
            "all_models": list(alloc["all_models"]),
            "agent_counts": dict(alloc["agent_counts"]),
            "vram_allocated_by_model": dict(alloc["vram_allocated_by_model"]),
            "total_weights_gb": float(alloc.get("total_weights_gib", alloc.get("total_weights_gb", 0.0))),
            "total_weights_gib": float(alloc.get("total_weights_gib", alloc.get("total_weights_gb", 0.0))),
            "remaining_vram_gib": float(alloc.get("remaining_vram_gib", 0.0)),
        }
        self.resident_models = loaded_aliases
        self.inactive_models = inactive_aliases
        self.model_agent_counts = dict(alloc["agent_counts"])

        if loaded_aliases and self.active_model not in loaded_aliases:
            self.active_model = loaded_aliases[0]
            self.model_profile = _resolve_model_profile(self.active_model, self.config)
            self.model_spec = self.model_profile
            self.hf_repo_id = str(self.model_profile.get("hf_repo_id", self.active_model))
            self.model_id = self.hf_repo_id
            self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)
            self._refresh_system_prompt()

        self.save_state()
        self.append_transcript_event(
            {
                "event": "multi_model_agents_configured",
                "hardware_tier": self.gpu_tier,
                "configured_models": list(
                    alloc.get("configured_models")
                    or [m["alias"] for m in (alloc.get("all_models") or []) if isinstance(m, Mapping) and m.get("alias")]
                ),
                "loaded_models": loaded_aliases,
                "inactive_unloaded_models": inactive_aliases,
                "agent_counts": dict(alloc["agent_counts"]),
                "vram_allocated_by_model": dict(alloc["vram_allocated_by_model"]),
                "total_agents": int(alloc["total_agents"]),
            }
        )
        return {
            "ok": True,
            **alloc,
            "hardware_tier": self.gpu_tier,
            "stack_preset": self.stack_preset,
            "model_count": len(loaded_aliases),
            "active_model": self.active_model if loaded_aliases else None,
            "models": list(alloc["active_models"]),
            "resident_models": loaded_aliases,
            "remote_load": remote_resp,
        }

    def get_effective_vision_state(self) -> Tuple[bool, str]:
        """Single source of truth for session Vision state across banner, welcome, /status, /vision, and omp."""
        if self.warm_vision_enabled is not None:
            return bool(self.warm_vision_enabled), "live_endpoint"
        if self.enable_vision is not None:
            return bool(self.enable_vision), "session_flag"
        return False, "default_off"

    def set_vision_detail_tier(self, tier: str) -> Dict[str, Any]:
        """Updates session image normalization detail tier (`low` | `medium` | `high`) with 0 ms reload."""
        from platodoom.vision import VISION_DETAIL_TIERS, normalize_detail_tier

        norm = normalize_detail_tier(tier)
        self.vision_detail_tier = norm
        if self._omp_rpc_session is not None and callable(getattr(self._omp_rpc_session, "update_vision_policy", None)):
            try:
                self._omp_rpc_session.update_vision_policy(detail_tier=norm)
            except Exception:
                pass
        self.save_state()
        spec = VISION_DETAIL_TIERS[norm]
        return {
            "ok": True,
            "vision_detail_tier": norm,
            "max_edge_px": spec.max_edge_px,
            "max_b64_bytes": spec.max_b64_bytes,
            "output": (
                f"Vision detail tier set to '{norm}' "
                f"(max edge <= {spec.max_edge_px} px, budget <= {spec.max_b64_bytes // 1024} KiB b64)."
            ),
        }

    def attach_image(
        self,
        path: Path | str,
        *,
        detail_tier: Optional[str] = None,
        source_kind: str = "file",
    ) -> Any:
        """Validates, normalizes, and queues an image attachment onto `self.pending_attachments`."""
        from platodoom.vision import VisionImageValidationError, normalize_image_file, unescape_terminal_path

        if len(self.pending_attachments) >= int(self.max_images_per_turn):
            raise VisionImageValidationError(
                f"Single-turn image limit reached (max {self.max_images_per_turn} images per turn). "
                f"Use `/detach` to remove a queued image before attaching another."
            )
        raw_p = unescape_terminal_path(str(path))
        p_obj = Path(raw_p).expanduser()
        if not p_obj.is_absolute():
            p_obj = (self.stateful_cwd or self.workspace_dir) / p_obj
        att = normalize_image_file(
            p_obj,
            detail_tier=detail_tier or self.vision_detail_tier,
            source_kind=source_kind,
            cache_dir=self.vision_cache_dir,
        )
        self.pending_attachments.append(att)
        return att

    def detach_image(self, target: Optional[str] = None) -> Dict[str, Any]:
        """Removes a 1-based pending image attachment or clears all queued attachments."""
        raw = str(target or "").strip().lower()
        if not self.pending_attachments:
            return {"ok": True, "removed": 0, "remaining": 0, "output": "No pending image attachments to detach."}
        if not raw or raw in ("all", "*"):
            cnt = len(self.pending_attachments)
            self.pending_attachments.clear()
            return {
                "ok": True,
                "removed": cnt,
                "remaining": 0,
                "output": f"Detached all {cnt} pending image attachment(s).",
            }
        if not raw.isdigit():
            raise ValueError(f"Invalid `/detach` argument '{target}'. Use a 1-based index (e.g. `/detach 1`) or `/detach all`.")
        idx = int(raw)
        if idx < 1 or idx > len(self.pending_attachments):
            raise ValueError(
                f"Attachment index {idx} out of range (1..{len(self.pending_attachments)})."
            )
        removed_att = self.pending_attachments.pop(idx - 1)
        return {
            "ok": True,
            "removed": 1,
            "removed_filename": removed_att.filename,
            "remaining": len(self.pending_attachments),
            "output": f"Detached image #{idx} ({removed_att.filename}). {len(self.pending_attachments)} remaining.",
        }

    def set_vision_mode(self, enabled: bool) -> Dict[str, Any]:
        """Toggles multimodal Vision ON/OFF on the active model cleanly, reloading & verifying live readiness."""
        from platodoom.catalog import VISION_CAPABLE_MODEL_ALIASES

        want = bool(enabled)
        if want:
            if not _session_is_vision_capable(self.active_model, config=self.config):
                vision_list = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
                raise ValueError(
                    f"Model '{self.active_model}' is text-only and does not support Vision. "
                    f"Vision-capable catalog models: {vision_list}."
                )
            vcheck = _verify_vram_compatibility(
                self.active_model,
                float(self.vram_total_gb),
                self.config,
                active_gpu_tier=self.gpu_tier,
                engine_preference=self.engine_preference,
                gguf_repo_id=self.gguf_repo_id,
                gguf_file=self.gguf_file,
                host_ram_avail_gib=self.host_ram_available_gib,
                enable_vision=True,
            )
            if not vcheck.get("compatible", False):
                raise ValueError(
                    str(vcheck.get("diagnostic") or f"Cannot enable Vision for '{self.active_model}' on {self.gpu_tier}.")
                )
            if self.endpoint_url:
                if self.warm_vision_enabled is True:
                    self.enable_vision = True
                    self.save_state()
                    return {
                        "ok": True,
                        "vision": True,
                        "already_active": True,
                        "active_model": self.active_model,
                        "detail_tier": self.vision_detail_tier,
                        "output": f"Vision is already ON for '{self.active_model}' (detail={self.vision_detail_tier}).",
                    }
                sw_res = self.switch_model(self.active_model, enable_vision=True)
                self.close_omp_rpc_session()
                return {
                    "ok": True,
                    "vision": True,
                    "reloaded": True,
                    "switch_result": sw_res,
                    "active_model": self.active_model,
                    "detail_tier": self.vision_detail_tier,
                    "output": (
                        f"Vision: ON enabled for '{self.active_model}' ({self.gpu_tier}, detail={self.vision_detail_tier}). "
                        f"Live multimodal readiness verified."
                    ),
                }
            self.enable_vision = True
            self.close_omp_rpc_session()
            self.save_state()
            return {
                "ok": True,
                "vision": True,
                "reloaded": False,
                "active_model": self.active_model,
                "detail_tier": self.vision_detail_tier,
                "output": f"Vision: ON queued for '{self.active_model}' (will boot with multimodal Vision enabled).",
            }

        # Turning Vision OFF
        self.pending_attachments.clear()
        if self.endpoint_url and self.warm_vision_enabled is True:
            sw_res = self.switch_model(self.active_model, enable_vision=False)
            self.close_omp_rpc_session()
            return {
                "ok": True,
                "vision": False,
                "reloaded": True,
                "switch_result": sw_res,
                "active_model": self.active_model,
                "output": f"Vision: OFF (text-only) active for '{self.active_model}' ({self.gpu_tier}). Pending attachments cleared.",
            }
        self.enable_vision = False
        if self.endpoint_url:
            self.warm_vision_enabled = False
        self.close_omp_rpc_session()
        self.save_state()
        return {
            "ok": True,
            "vision": False,
            "reloaded": False,
            "active_model": self.active_model,
            "output": f"Vision: OFF (text-only) set for '{self.active_model}'. Pending attachments cleared.",
        }

    def will_model_switch_require_boot_or_reload(
        self,
        target_alias: str,
        *,
        allow_vision_reload: bool = False,
    ) -> bool:
        """Returns True iff switching to `target_alias` will boot a new GPU or reload the active GPU model."""
        raw = str(target_alias or "").strip()
        if not raw:
            return False
        if not self.endpoint_url:
            return True
        try:
            prof = _resolve_model_profile(raw, self.config)
            resolved_target = str(prof.get("alias") or raw)
        except Exception:
            resolved_target = raw.split("@", 1)[0].strip()

        co_resident_aliases = [
            str(m.get("alias"))
            for m in ((self.active_stack or {}).get("models") or [])
            if isinstance(m, dict) and m.get("alias")
        ]
        if (
            isinstance(self.active_stack, dict)
            and int(self.active_stack.get("model_count", 1)) > 1
            and resolved_target in co_resident_aliases
        ):
            return False

        resident = list(getattr(self, "resident_models", None) or [self.active_model])
        if resolved_target == self.active_model and resolved_target in resident:
            if allow_vision_reload and _session_is_vision_capable(resolved_target, config=self.config):
                return True
            return False
        return True

    def apply_preboot_model_selection(
        self,
        model_alias: str,
        *,
        explicit_gpu: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Rebinds all model-derived session fields prior to Colab notebook synthesis or launch
        so an interactive startup model pick never inherits stale default-model metadata.
        """
        resolved_model = str(model_alias or "").strip()
        if not resolved_model:
            raise ValueError("Model alias cannot be empty.")

        self.active_model = resolved_model
        self.model_profile = _resolve_model_profile(self.active_model, self.config)
        self.model_spec = self.model_profile
        self.hf_repo_id = str(self.model_profile.get("hf_repo_id", self.active_model))
        self.model_id = self.hf_repo_id
        self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)

        profile_uri = self.model_profile.get("storage_uri")
        if profile_uri:
            self.storage_uri = str(profile_uri)
        else:
            gcs_bucket = ((self.config.get("storage") or {}).get("gcs_bucket"))
            gcs_prefix = ((self.config.get("storage") or {}).get("gcs_models_prefix") or "models/")
            self.storage_uri = f"gs://{gcs_bucket}/{str(gcs_prefix).lstrip('/')}" if gcs_bucket else None

        preferred_gpu_raw = str(
            (explicit_gpu if (explicit_gpu and str(explicit_gpu).strip().lower() != "auto") else None)
            or (self.gpu_tier if self._explicit_gpu_requested else None)
            or self.env.get("PLATODOOM_GPU")
            or self.model_profile.get("preferred_gpu")
            or self.config.get("default_gpu")
            or "A100"
        ).strip()
        if preferred_gpu_raw.lower() == "auto":
            preferred_gpu_raw = str(self.model_profile.get("preferred_gpu") or "A100")
        norm_gpu_tier, default_vram, mem_type, _ = _resolve_hardware_tier_info(preferred_gpu_raw)
        self.gpu_tier = norm_gpu_tier
        self.memory_type = mem_type
        self.vram_total_gb = float(default_vram)
        self.max_model_len = _resolve_effective_max_model_len(
            self.model_profile,
            self.gpu_tier,
            explicit_max_model_len=self.explicit_max_model_len,
        )
        self._model_explicit = True
        self._prepared_manual_notebook = None
        return {
            "active_model": self.active_model,
            "hf_repo_id": self.hf_repo_id,
            "gpu_tier": self.gpu_tier,
            "max_model_len": self.max_model_len,
        }

    def switch_model(
        self,
        new_alias: str,
        target_vram_gb: Optional[float] = None,
        provisioner_callback: Optional[Callable[[str, str, Dict[str, Any]], Optional[Dict[str, Any]]]] = None,
        *,
        force_switch: Optional[bool] = None,
        enable_vision: Optional[bool] = None,
        engine_preference: Optional[str] = None,
        gguf_repo_id: Optional[str] = None,
        gguf_file: Optional[str] = None,
        max_model_len: Optional[int] = None,
        precision: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Switches the active model mid-session (`/model <alias>`, FR-2.1.4, FR-3.2, AC-4)
        while preserving 100% of `self.messages`, workspace state, and tool trajectory.
        - Protects active leases: NEVER issues `POST /v1/internal/switch-model` on an endpoint with
          other live leases unless `force_switch=True`, routing to an isolated GPU instead.
        - Physically switches weights & tokenizer on an unleased/owned serving endpoint (supporting both
          vLLM and llama.cpp engines) and verifies `GET /v1/models` reports `new_alias` before updating session state.
        """
        target_alias = str(new_alias or "").strip()
        if not target_alias:
            raise ValueError("Model alias cannot be empty.")

        inline_prec: Optional[str] = None
        if "@" in target_alias and not Path(target_alias).expanduser().exists():
            base_part, raw_inline_prec = target_alias.split("@", 1)
            target_alias = base_part.strip()
            inline_prec = raw_inline_prec.strip() or None
        explicit_precision: Optional[str] = (
            precision.strip() if isinstance(precision, str) and precision.strip() else None
        ) or inline_prec

        valid_syntax, syntax_err = validate_model_identifier_syntax(target_alias)
        if not valid_syntax:
            raise ValueError(syntax_err or f"Invalid model identifier '{target_alias}'.")

        eff_force = self._force_switch if force_switch is None else bool(force_switch)
        eff_engine = (
            normalize_engine_preference(engine_preference)
            if engine_preference is not None
            else self.engine_preference
        )
        eff_gguf_repo = gguf_repo_id.strip() if isinstance(gguf_repo_id, str) and gguf_repo_id.strip() else self.gguf_repo_id
        eff_gguf_file = gguf_file.strip() if isinstance(gguf_file, str) and gguf_file.strip() else self.gguf_file
        eff_explicit_max_len: Optional[int] = (
            int(max_model_len)
            if (max_model_len is not None and int(max_model_len) > 0)
            else self.explicit_max_model_len
        )
        if enable_vision is not None:
            eff_vision: Optional[bool] = bool(enable_vision)
        elif not _session_is_vision_capable(target_alias, config=self.config):
            eff_vision = False
        else:
            eff_vision = self.enable_vision
        post_vision: Optional[bool] = None
        post_max_len: Optional[int] = None
        post_probe_payload: Optional[Dict[str, Any]] = None
        previous_model = self.active_model
        previous_gpu = self.gpu_tier
        prev_ep = self.endpoint_url
        new_profile = _resolve_model_profile(target_alias, self.config)
        effective_vram = float(target_vram_gb) if target_vram_gb is not None else float(self.vram_total_gb)
        vram_check = _verify_vram_compatibility(
            target_alias,
            effective_vram,
            self.config,
            active_gpu_tier=self.gpu_tier,
            precision=explicit_precision,
            engine_preference=eff_engine,
            gguf_repo_id=eff_gguf_repo,
            gguf_file=eff_gguf_file,
            host_ram_avail_gib=self.host_ram_available_gib,
            enable_vision=bool(eff_vision),
        )

        remote_switch_response: Optional[Dict[str, Any]] = None
        transition_mode = "hot_swap" if self.endpoint_url else "pending_provision"
        transition_type = "hot_swap" if self.endpoint_url else "pending_provision"
        cb = provisioner_callback or self.tier_upgrade_callback

        new_source = str(new_profile.get("source") or "hf_hub")
        new_storage_uri = new_profile.get("storage_uri")
        next_endpoint_url = self.endpoint_url
        next_bearer_token = self.bearer_token
        next_gpu_tier = self.gpu_tier
        next_vram_gb = self.vram_total_gb
        switch_target_ep = self.endpoint_url
        next_role: Optional[str] = self.gpu_role
        next_owner_slug: Optional[str] = self.owner_session_slug
        next_owned_daemon_pid: Optional[int] = self.owned_daemon_pid
        next_adopted_daemon_pid: Optional[int] = self.adopted_daemon_pid
        next_daemon_session_slug: Optional[str] = self.daemon_session_slug
        claimed_switch_url: Optional[str] = None
        lease_blocked_reason: Optional[str] = None

        resolved_candidate_alias = str(new_profile.get("alias", target_alias))
        co_resident_aliases = [
            str(m.get("alias"))
            for m in ((self.active_stack or {}).get("models") or [])
            if isinstance(m, dict) and m.get("alias")
        ]
        is_co_resident_target = (
            isinstance(self.active_stack, dict)
            and int(self.active_stack.get("model_count", 1)) > 1
            and resolved_candidate_alias in co_resident_aliases
        )
        co_resident_fast_switched = False
        warm_attached_without_eviction = False
        if is_co_resident_target:
            if self.endpoint_url:
                norm_ep_fast = normalize_colab_endpoint_url(self.endpoint_url)
                fast_probe = probe_colab_qwen_endpoint(
                    norm_ep_fast,
                    api_key=self.bearer_token,
                    timeout_sec=5.0,
                    verify_inference=False,
                    expected_model=resolved_candidate_alias,
                    bearer_token=self.bearer_token,
                )
                if fast_probe.get("online"):
                    co_resident_fast_switched = True
                    transition_mode = "co_resident_stack"
                    transition_type = "zero_eviction_stack_select"
                    remote_switch_response = {
                        "ok": True,
                        "active_model": resolved_candidate_alias,
                        "co_resident": True,
                        "evicted_models": [],
                    }
            else:
                co_resident_fast_switched = True
                transition_mode = "co_resident_stack"
                transition_type = "zero_eviction_stack_select"

        if (
            not co_resident_fast_switched
            and not self._explicit_endpoint_requested
            and not self._new_gpu
            and self._should_attempt_warm_discovery()
        ):
            warm_res = discover_warm_colab_endpoints(
                repo_dir=self.workspace_dir,
                target_model=target_alias,
                exclude_session_slug=self.session_slug,
                probe_timeout_sec=0.65,
                config=self.config,
                env=self.env,
                allow_leased_switch=eff_force,
            )
            warm_match = warm_res.get("match_type")
            warm_cand = warm_res.get("candidate")
            warm_probe_v, _ = _extract_probe_model_vision_and_context(
                warm_res.get("probe"),
                record=warm_cand if isinstance(warm_cand, Mapping) else None,
                target_model=resolved_candidate_alias,
            )
            if (
                warm_match == "exact_model_loaded"
                and isinstance(warm_cand, dict)
                and warm_cand.get("endpoint_url")
                and not (eff_vision is True and warm_probe_v is False)
            ):
                next_endpoint_url = normalize_colab_endpoint_url(str(warm_cand["endpoint_url"]))
                cand_tok = resolve_serving_bearer_token(record=warm_cand)
                if cand_tok and cand_tok != "EMPTY":
                    next_bearer_token = cand_tok
                cand_tier_raw = str(
                    warm_cand.get("gpu_tier")
                    or warm_cand.get("gpu_type")
                    or warm_cand.get("colab_gpu_type")
                    or next_gpu_tier
                ).strip()
                norm_wt, def_wv, _, _ = _resolve_hardware_tier_info(cand_tier_raw)
                next_gpu_tier = norm_wt
                next_vram_gb = float(warm_cand.get("vram_total_gb") or def_wv)
                effective_vram = next_vram_gb
                vram_check = _verify_vram_compatibility(
                    target_alias,
                    effective_vram,
                    self.config,
                    active_gpu_tier=next_gpu_tier,
                    engine_preference=eff_engine,
                    gguf_repo_id=eff_gguf_repo,
                    gguf_file=eff_gguf_file,
                    enable_vision=bool(eff_vision),
                )
                warm_attached_without_eviction = True
                transition_mode = "warm_attach"
                transition_type = "warm_attach"
                lease_meta = warm_cand.get("_lease_info") if isinstance(warm_cand.get("_lease_info"), dict) else {}
                next_role = "borrower"
                next_owner_slug = (
                    lease_meta.get("owner_session_slug")
                    or warm_cand.get("owner_session_slug")
                    or warm_cand.get("session_slug")
                )
                next_owned_daemon_pid = None
                raw_ap = lease_meta.get("owner_daemon_pid") or warm_cand.get("owned_daemon_pid") or warm_cand.get("daemon_pid")
                next_adopted_daemon_pid = int(raw_ap) if (isinstance(raw_ap, int) and is_pid_alive(raw_ap)) else None
                next_daemon_session_slug = lease_meta.get("daemon_session_slug") or next_owner_slug
                remote_switch_response = {
                    "ok": True,
                    "active_model": resolved_candidate_alias,
                    "warm_attached": True,
                    "registry_source": warm_cand.get("_registry_source"),
                }
            elif (
                warm_match == "compatible_warm_switch"
                and (switch_target_ep is None or not vram_check.get("compatible", False))
                and isinstance(warm_cand, dict)
                and warm_cand.get("endpoint_url")
            ):
                cand_norm_url = normalize_colab_endpoint_url(str(warm_cand["endpoint_url"]))
                if cand_norm_url and cand_norm_url != switch_target_ep:
                    can_claim = True
                    claimed_role = "borrower"
                    if not eff_force:
                        claim_res = try_claim_idle_gpu_for_switch(
                            cand_norm_url,
                            claimant_session_slug=self.session_slug,
                            target_model=target_alias,
                            consumer_type=self._consumer_type,
                            consumer_pid=os.getpid(),
                            gpu_tier=warm_cand.get("gpu_tier"),
                            env=self.env,
                        )
                        can_claim = bool(claim_res.get("claimed"))
                        if can_claim:
                            claimed_switch_url = cand_norm_url
                            claimed_role = str(claim_res.get("role") or "borrower")
                    if can_claim:
                        switch_target_ep = cand_norm_url
                        next_endpoint_url = cand_norm_url
                        cand_tok = resolve_serving_bearer_token(record=warm_cand)
                        if cand_tok and cand_tok != "EMPTY":
                            next_bearer_token = cand_tok
                        cand_tier_raw = str(
                            warm_cand.get("gpu_tier")
                            or warm_cand.get("gpu_type")
                            or warm_cand.get("colab_gpu_type")
                            or next_gpu_tier
                        ).strip()
                        norm_wt, def_wv, _, _ = _resolve_hardware_tier_info(cand_tier_raw)
                        next_gpu_tier = norm_wt
                        next_vram_gb = float(warm_cand.get("vram_total_gb") or def_wv)
                        effective_vram = next_vram_gb
                        vram_check = _verify_vram_compatibility(
                            target_alias,
                            effective_vram,
                            self.config,
                            active_gpu_tier=next_gpu_tier,
                            engine_preference=eff_engine,
                            gguf_repo_id=eff_gguf_repo,
                            gguf_file=eff_gguf_file,
                            enable_vision=bool(eff_vision),
                        )
                        lease_meta = warm_cand.get("_lease_info") if isinstance(warm_cand.get("_lease_info"), dict) else {}
                        next_role = claimed_role
                        next_owner_slug = (
                            self.session_slug
                            if claimed_role == "owner"
                            else (lease_meta.get("owner_session_slug") or warm_cand.get("owner_session_slug") or warm_cand.get("session_slug"))
                        )
                        next_owned_daemon_pid = None
                        raw_ap = lease_meta.get("owner_daemon_pid") or warm_cand.get("owned_daemon_pid") or warm_cand.get("daemon_pid")
                        next_adopted_daemon_pid = int(raw_ap) if (isinstance(raw_ap, int) and is_pid_alive(raw_ap)) else None
                        next_daemon_session_slug = lease_meta.get("daemon_session_slug") or next_owner_slug

        # Lease-safety gate BEFORE sending POST /v1/internal/switch-model to switch_target_ep
        if switch_target_ep and not co_resident_fast_switched and not warm_attached_without_eviction:
            norm_ep_check = normalize_colab_endpoint_url(switch_target_ep)
            lease_check = inspect_endpoint_leases(
                norm_ep_check,
                viewer_session_slug=self.session_slug,
                env=self.env,
            )
            other_live = lease_check.get("other_active_leases") or []
            if (len(other_live) > 0 or lease_check.get("corrupt")) and not eff_force:
                holders_str = ", ".join(
                    str(e.get("session_slug") or e.get("lease_id") or "unknown") for e in other_live
                ) or "corrupt lease state"
                lease_blocked_reason = (
                    f"Endpoint {norm_ep_check} is actively leased by {holders_str}; "
                    f"refusing in-place model eviction to '{target_alias}'."
                )
                self._emit_lifecycle_notice(
                    f"[platodoom] {lease_blocked_reason} Provisioning an isolated GPU for '{target_alias}'."
                )
                transition_mode = "isolated_gpu"
                transition_type = "isolated_gpu"

        try:
            if (
                switch_target_ep
                and not co_resident_fast_switched
                and not warm_attached_without_eviction
                and transition_mode != "isolated_gpu"
            ):
                norm_ep = normalize_colab_endpoint_url(switch_target_ep)
                switch_url = f"{norm_ep}/internal/switch-model"
                req_body: Dict[str, Any] = {
                    "model_alias": target_alias,
                    "hf_repo_id": new_profile.get("hf_repo_id", target_alias),
                    "source": new_source,
                    "storage_uri": new_storage_uri,
                    "gcs_bucket": new_profile.get("gcs_bucket"),
                    "gcs_prefix": new_profile.get("gcs_prefix"),
                    "fallback_hf_repo_id": new_profile.get("fallback_hf_repo_id"),
                    "engine_preference": eff_engine,
                    "engine": eff_engine,
                    "async": True,
                }
                if explicit_precision:
                    req_body["precision"] = explicit_precision
                if eff_gguf_repo:
                    req_body["gguf_repo_id"] = eff_gguf_repo
                if eff_gguf_file:
                    req_body["gguf_file"] = eff_gguf_file
                if eff_explicit_max_len is not None:
                    req_body["max_model_len"] = eff_explicit_max_len
                if eff_vision is not None:
                    req_body["enable_vision"] = bool(eff_vision)
                req = urllib.request.Request(
                    switch_url,
                    data=json.dumps(req_body).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {next_bearer_token}",
                    },
                    method="POST",
                )
                try:
                    with _open_session_http_request(req, timeout=30.0) as resp:
                        remote_switch_response = json.loads(resp.read().decode("utf-8"))
                        if isinstance(remote_switch_response, dict) and (
                            getattr(resp, "status", 200) == 202 or remote_switch_response.get("accepted") is True
                        ):
                            remote_switch_response = self._poll_inflight_model_switch(
                                norm_ep, target_alias, bearer_token=next_bearer_token
                            )
                        if isinstance(remote_switch_response, dict) and remote_switch_response.get("ok") is False:
                            err_code = str(
                                remote_switch_response.get("code")
                                or (remote_switch_response.get("error") or {}).get("code")
                                or "switch_failed"
                            )
                            diag = str(
                                remote_switch_response.get("diagnostic")
                                or remote_switch_response.get("error")
                                or f"Switch to '{target_alias}' rejected."
                            )
                            if (
                                err_code in ("insufficient_vram", "MODEL_SWITCH_VRAM_EXCEEDED", "insufficient_resources", "gpu_vram_reclamation_failed")
                                and callable(cb)
                            ):
                                transition_mode = "tier_transition"
                                transition_type = "tier_upgrade"
                            else:
                                raise RuntimeError(f"Model switch to '{target_alias}' failed ({err_code}): {diag}")
                except urllib.error.HTTPError as http_err:
                    raw_err = ""
                    err_payload: Dict[str, Any] = {}
                    try:
                        raw_err = http_err.read().decode("utf-8")
                        err_payload = json.loads(raw_err)
                    except Exception:
                        err_payload = {"ok": False, "http_status": int(http_err.code), "error": raw_err or str(http_err)}
                    remote_switch_response = err_payload
                    err_code = str(
                        err_payload.get("code")
                        or (err_payload.get("error") if isinstance(err_payload.get("error"), dict) else {}).get("code")
                        or ""
                    ).strip()
                    diag = str(
                        err_payload.get("diagnostic")
                        or (err_payload.get("error") if isinstance(err_payload.get("error"), dict) else {}).get("message")
                        or err_payload.get("error")
                        or raw_err
                        or str(http_err)
                    )
                    _vram_codes = (
                        "insufficient_vram",
                        "MODEL_SWITCH_VRAM_EXCEEDED",
                        "insufficient_resources",
                        "gpu_vram_reclamation_failed",
                    )
                    if http_err.code == 409 and err_code == "switch_in_progress":
                        raise RuntimeError(
                            f"Model switch to '{target_alias}' rejected with HTTP 409 (switch_in_progress): {diag}"
                        ) from http_err
                    if (http_err.code == 507 and err_code in (*_vram_codes, "")) or (
                        http_err.code == 409 and err_code in _vram_codes
                    ):
                        if callable(cb):
                            transition_mode = "tier_transition"
                            transition_type = "tier_upgrade"
                        else:
                            raise RuntimeError(
                                f"Model switch to '{target_alias}' rejected with HTTP {http_err.code} ({err_code or 'insufficient_vram'}): {diag}"
                            ) from http_err
                    elif http_err.code == 524 or (http_err.code == 503 and "ERR_NGROK_3004" in raw_err):
                        remote_switch_response = self._poll_inflight_model_switch(
                            norm_ep, target_alias, bearer_token=next_bearer_token
                        )
                        if isinstance(remote_switch_response, dict) and remote_switch_response.get("ok") is False:
                            diag_p = str(remote_switch_response.get("diagnostic") or remote_switch_response.get("error") or "switch failed")
                            raise RuntimeError(f"Model switch to '{target_alias}' failed: {diag_p}") from http_err
                    else:
                        raise RuntimeError(
                            f"Model switch to '{target_alias}' failed with HTTP {http_err.code}"
                            f"{f' ({err_code})' if err_code else ''}: {diag}"
                        ) from http_err
                except TimeoutError:
                    remote_switch_response = self._poll_inflight_model_switch(
                        norm_ep, target_alias, bearer_token=next_bearer_token
                    )
                    if isinstance(remote_switch_response, dict) and remote_switch_response.get("ok") is False:
                        diag_p = str(remote_switch_response.get("diagnostic") or remote_switch_response.get("error") or "switch failed")
                        raise RuntimeError(f"Model switch to '{target_alias}' failed: {diag_p}")
                except RuntimeError:
                    raise
                except Exception as exc:
                    if "timed out" in str(exc).lower():
                        remote_switch_response = self._poll_inflight_model_switch(
                            norm_ep, target_alias, bearer_token=next_bearer_token
                        )
                        if isinstance(remote_switch_response, dict) and remote_switch_response.get("ok") is False:
                            diag_p = str(remote_switch_response.get("diagnostic") or remote_switch_response.get("error") or "switch failed")
                            raise RuntimeError(f"Model switch to '{target_alias}' failed: {diag_p}") from exc
                    else:
                        raise RuntimeError(f"Failed reaching endpoint '{norm_ep}' to switch model to '{target_alias}': {exc}") from exc
            elif (
                not co_resident_fast_switched
                and not warm_attached_without_eviction
                and transition_mode != "isolated_gpu"
            ):
                if switch_target_ep is None:
                    # Offline switch (no live endpoint connected yet): NEVER claim [hot_swap]!
                    if self._explicit_gpu_requested:
                        if not vram_check.get("compatible", False):
                            if callable(cb):
                                transition_mode = "tier_transition"
                                transition_type = "tier_upgrade"
                            else:
                                eligible_tiers = list(
                                    new_profile.get("supported_hardware_tiers")
                                    or new_profile.get("supported_gpus")
                                    or []
                                )
                                eligible_str = ", ".join(eligible_tiers) if eligible_tiers else str(new_profile.get("preferred_gpu") or "G4")
                                diag_msg = str(vram_check.get("diagnostic") or f"'{target_alias}' is not compatible with pinned GPU tier '{self.gpu_tier}'.")
                                raise ValueError(
                                    f"Cannot switch to '{target_alias}' on explicitly pinned GPU tier '{self.gpu_tier}': "
                                    f"{diag_msg} Eligible tier(s): [{eligible_str}]. "
                                    f"Run '/gpu auto' to let platodoom select an eligible tier automatically."
                                )
                        else:
                            transition_mode = "pending_provision"
                            transition_type = "pending_provision"
                    else:
                        # Unpinned session: route cleanly to target model's preferred GPU tier (never carry over a smaller prior tier)
                        preferred_gpu = str(new_profile.get("preferred_gpu") or "A100")
                        norm_pref_gpu, pref_vram_gb, _, _ = _resolve_hardware_tier_info(preferred_gpu)
                        pref_check = _verify_vram_compatibility(
                            target_alias,
                            pref_vram_gb,
                            self.config,
                            active_gpu_tier=norm_pref_gpu,
                            engine_preference=eff_engine,
                            gguf_repo_id=eff_gguf_repo,
                            gguf_file=eff_gguf_file,
                            host_ram_avail_gib=self.host_ram_available_gib,
                            enable_vision=bool(eff_vision),
                        )
                        if not pref_check.get("compatible", False) and not callable(cb):
                            raise ValueError(
                                str(pref_check.get("diagnostic") or f"Model '{target_alias}' is incompatible with preferred tier '{norm_pref_gpu}'.")
                            )
                        next_gpu_tier = norm_pref_gpu
                        next_vram_gb = pref_vram_gb
                        if next_gpu_tier != previous_gpu:
                            transition_mode = "tier_transition"
                            transition_type = "tier_upgrade"
                        else:
                            transition_mode = "pending_provision"
                            transition_type = "pending_provision"
                elif not vram_check.get("compatible", False):
                    transition_mode = "tier_transition"
                    transition_type = "tier_upgrade"

            if transition_mode in ("tier_transition", "isolated_gpu"):
                preferred_gpu = str(new_profile.get("preferred_gpu") or "A100")
                norm_pref_gpu, pref_vram_gb, _, _ = _resolve_hardware_tier_info(preferred_gpu)
                next_gpu_tier = norm_pref_gpu
                next_vram_gb = pref_vram_gb
                if callable(cb):
                    cb_res = cb(target_alias, norm_pref_gpu, new_profile)
                    if isinstance(cb_res, dict):
                        if cb_res.get("endpoint_url"):
                            next_endpoint_url = normalize_colab_endpoint_url(str(cb_res["endpoint_url"]))
                        if cb_res.get("bearer_token"):
                            next_bearer_token = str(cb_res["bearer_token"])
                        if cb_res.get("gpu_tier"):
                            next_gpu_tier = str(cb_res["gpu_tier"])
                        if cb_res.get("vram_total_gb") is not None:
                            next_vram_gb = float(cb_res["vram_total_gb"])
                        next_role = str(cb_res.get("gpu_role") or "owner")
                        next_owner_slug = self.session_slug if next_role == "owner" else cb_res.get("owner_session_slug")
                        raw_cb_pid = cb_res.get("owned_daemon_pid") or cb_res.get("daemon_pid")
                        next_owned_daemon_pid = int(raw_cb_pid) if (next_role == "owner" and isinstance(raw_cb_pid, int)) else None
                        next_adopted_daemon_pid = None if next_role == "owner" else (int(raw_cb_pid) if isinstance(raw_cb_pid, int) else None)
                        next_daemon_session_slug = str(cb_res.get("daemon_session_slug") or self.session_slug)
                elif transition_mode == "isolated_gpu" and not self._no_colab and not self._explicit_endpoint_requested:
                    if self.colab_launch_mode == "manual":
                        if callable(self._manual_launch_handler):
                            handoff_iso = self._manual_launch_handler()
                            if isinstance(handoff_iso, dict) and handoff_iso.get("connected") and self.endpoint_url:
                                next_endpoint_url = self.endpoint_url
                                next_bearer_token = self.bearer_token
                                next_gpu_tier = self.gpu_tier
                                next_vram_gb = self.vram_total_gb
                                next_role = "owner"
                                next_owner_slug = self.session_slug
                                next_owned_daemon_pid = None
                                next_adopted_daemon_pid = None
                                next_daemon_session_slug = None
                            elif isinstance(handoff_iso, dict) and handoff_iso.get("cancelled"):
                                raise KeyboardInterrupt("Manual Colab launch cancelled.")
                            else:
                                raise RuntimeError(
                                    str(
                                        (handoff_iso or {}).get("error")
                                        if isinstance(handoff_iso, dict)
                                        else "Manual Colab launch did not complete."
                                    )
                                )
                        else:
                            raise RuntimeError(
                                "Manual Colab launch mode cannot silently boot an isolated headless Selenium GPU. "
                                "Launch a separate Colab notebook manually and run `/connect <url>` (or switch to `--background-colab`)."
                            )
                    else:
                        iso_token = _generate_bearer_token()
                        iso_kwargs: Dict[str, Any] = {
                            "repo_dir": self.workspace_dir,
                            "auto_provision": True,
                            "include_global": False,
                            "headless_launch": True,
                            "session_slug": self.session_slug,
                            "model_alias": target_alias,
                            "bearer_token": iso_token,
                            "gpu_override": norm_pref_gpu,
                            "new_gpu": True,
                            "allow_cross_registry_warm": False,
                            "consumer_type": self._consumer_type,
                            "enable_vision": eff_vision,
                            "engine_preference": eff_engine,
                            "gguf_repo_id": eff_gguf_repo,
                            "gguf_file": eff_gguf_file,
                            "max_model_len": eff_explicit_max_len,
                        }
                        try:
                            iso_sig = inspect.signature(ensure_colab_serving_endpoint)
                            if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in iso_sig.parameters.values()):
                                iso_kwargs = {k: v for k, v in iso_kwargs.items() if k in iso_sig.parameters}
                        except (ValueError, TypeError):
                            pass
                        iso_rec = ensure_colab_serving_endpoint(**iso_kwargs)
                        next_endpoint_url = normalize_colab_endpoint_url(str(iso_rec.get("endpoint_url") or ""))
                        iso_tok = str(iso_rec.get("bearer_token") or iso_rec.get("auth_token") or iso_token).strip()
                        if iso_tok and iso_tok != "EMPTY":
                            next_bearer_token = iso_tok
                        if iso_rec.get("gpu_tier"):
                            next_gpu_tier = str(iso_rec["gpu_tier"])
                        if iso_rec.get("vram_total_gb") is not None:
                            next_vram_gb = float(iso_rec["vram_total_gb"])
                        next_role = "owner"
                        next_owner_slug = self.session_slug
                        raw_iso_pid = iso_rec.get("owned_daemon_pid") or iso_rec.get("daemon_pid")
                        next_owned_daemon_pid = int(raw_iso_pid) if isinstance(raw_iso_pid, int) else None
                        next_adopted_daemon_pid = None
                        next_daemon_session_slug = str(iso_rec.get("daemon_session_slug") or self.session_slug)
                        self.endpoint_launch_mode = "background"
                        self.ownership_mode = "background_colab"
                elif transition_mode == "isolated_gpu":
                    raise RuntimeError(
                        f"{lease_blocked_reason or 'Active leases prevent in-place switch.'} "
                        "Use `--force-switch` to explicitly override, or launch a separate dedicated GPU (`--new-gpu`)."
                    )
                elif switch_target_ep:
                    raise RuntimeError(
                        f"Model '{target_alias}' exceeds active endpoint VRAM ({effective_vram:.1f} GB) and no tier-upgrade provisioner is bound."
                    )

            resolved_target_alias = str(new_profile.get("alias", target_alias))
            if next_endpoint_url:
                post_kwargs: Dict[str, Any] = {
                    "api_key": next_bearer_token,
                    "timeout_sec": 5.0,
                    "verify_inference": False,
                    "verify_vision_inference": bool(eff_vision is True and not co_resident_fast_switched),
                    "expected_model": resolved_target_alias,
                    "bearer_token": next_bearer_token,
                    "fetch_health": True,
                }
                try:
                    psig = inspect.signature(probe_colab_qwen_endpoint)
                    if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in psig.parameters.values()):
                        post_kwargs = {k: v for k, v in post_kwargs.items() if k in psig.parameters}
                except (ValueError, TypeError):
                    pass
                post_probe = probe_colab_qwen_endpoint(next_endpoint_url, **post_kwargs)
                if not post_probe.get("online"):
                    raise RuntimeError(
                        f"Post-switch verification failed: endpoint '{next_endpoint_url}' did not report '{resolved_target_alias}' as loaded ({post_probe.get('error')})."
                    )
                post_probe_payload = dict(post_probe) if isinstance(post_probe, Mapping) else None
                if post_probe.get("models"):
                    self.resident_models = [str(m) for m in post_probe["models"] if str(m).strip()]
                post_vision, post_max_len = _extract_probe_model_vision_and_context(
                    post_probe,
                    target_model=resolved_target_alias,
                )
                if eff_vision is True and post_vision is False:
                    raise WarmVisionMismatchError(
                        f"Post-switch verification failed: vision mode was requested for '{resolved_target_alias}', "
                        f"but endpoint '{next_endpoint_url}' reported vision=False."
                    )
        except Exception:
            if claimed_switch_url:
                try:
                    release_lease(claimed_switch_url, session_slug=self.session_slug, env=self.env)
                except Exception:
                    pass
            raise

        # Strip completed <think>...</think> blocks from prior assistant messages only once switch succeeds (FR-3.4)
        for msg in self.messages:
            if msg.get("role") == "assistant" and isinstance(msg.get("content"), str) and "<think>" in msg["content"]:
                msg["content"] = THINK_TAG_RE.sub("", msg["content"]).strip()

        # Reconcile leases across endpoint transitions
        if prev_ep and next_endpoint_url and normalize_colab_endpoint_url(prev_ep) != normalize_colab_endpoint_url(next_endpoint_url):
            self._emitted_warm_attach_key = None
            try:
                release_lease(prev_ep, session_slug=self.session_slug, env=self.env)
            except Exception:
                pass
        elif not next_endpoint_url:
            self._emitted_warm_attach_key = None

        self.endpoint_url = next_endpoint_url
        self.bearer_token = next_bearer_token
        self.gpu_role = next_role
        self.owner_session_slug = next_owner_slug
        self.owned_daemon_pid = next_owned_daemon_pid
        self.adopted_daemon_pid = next_adopted_daemon_pid
        self.daemon_session_slug = next_daemon_session_slug
        self.daemon_pid = None if self.gpu_role == "borrower" else self.owned_daemon_pid
        self.gpu_tier = next_gpu_tier
        _, _, next_mem_type, _ = _resolve_hardware_tier_info(self.gpu_tier)
        self.memory_type = next_mem_type
        self.vram_total_gb = next_vram_gb
        self.engine_preference = eff_engine
        self.gguf_repo_id = eff_gguf_repo
        self.gguf_file = eff_gguf_file
        self.explicit_max_model_len = eff_explicit_max_len
        if not co_resident_fast_switched and isinstance(self.active_stack, dict) and int(self.active_stack.get("model_count", 1)) > 1:
            self.active_stack = None
            self.stack_preset = None
        self.active_model = resolved_target_alias
        if next_endpoint_url and not getattr(self, "resident_models", None):
            self.resident_models = [resolved_target_alias]
        self.model_profile = new_profile
        self.model_spec = new_profile
        self.hf_repo_id = str(new_profile.get("hf_repo_id", target_alias))
        self.model_id = self.hf_repo_id
        self.storage_uri = new_storage_uri
        self.max_model_len = _resolve_effective_max_model_len(
            new_profile,
            self.gpu_tier,
            explicit_max_model_len=self.explicit_max_model_len,
        )
        self._ingest_live_telemetry(remote_switch_response)
        self._ingest_live_telemetry(post_probe_payload)
        if isinstance(post_probe_payload, Mapping) and isinstance(post_probe_payload.get("health"), Mapping):
            self._ingest_live_telemetry(post_probe_payload.get("health"))
        if post_max_len is not None and post_max_len > 0:
            self.max_model_len = post_max_len
            self.active_context_length = post_max_len
        if post_vision is not None:
            self.warm_vision_enabled = post_vision
        elif next_endpoint_url and eff_vision is not None:
            self.warm_vision_enabled = eff_vision
        if enable_vision is not None:
            self.enable_vision = bool(enable_vision)
        elif not _session_is_vision_capable(resolved_target_alias, config=self.config):
            self.enable_vision = False
        self.close_omp_rpc_session()
        self.protocol_profile = _introspect_model_protocol(self.hf_repo_id, self.config)

        if self.endpoint_url:
            if not prev_ep or normalize_colab_endpoint_url(prev_ep) != normalize_colab_endpoint_url(self.endpoint_url):
                try:
                    acquire_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        role=self.gpu_role or "borrower",
                        consumer_type=self._consumer_type,
                        consumer_pid=os.getpid(),
                        model_alias=self.active_model,
                        gpu_tier=self.gpu_tier,
                        daemon_pid=self.owned_daemon_pid,
                        daemon_session_slug=self.daemon_session_slug,
                        launch_mode=(self.endpoint_launch_mode if self.gpu_role == "owner" else None),
                        workspace_dir=self.workspace_dir if self.gpu_role == "owner" else None,
                        env=self.env,
                    )
                except Exception:
                    pass
            else:
                try:
                    heartbeat_lease(
                        self.endpoint_url,
                        session_slug=self.session_slug,
                        model_alias=self.active_model,
                        consumer_pid=os.getpid(),
                        env=self.env,
                    )
                except Exception:
                    pass

        # Update system message header while keeping the rest of messages untouched
        self._refresh_system_prompt()

        switch_event = {
            "ok": True,
            "status": "switched",
            "previous_model": previous_model,
            "active_model": self.active_model,
            "model_alias": self.active_model,
            "hf_repo_id": self.hf_repo_id,
            "source": new_source,
            "storage_uri": self.storage_uri,
            "previous_gpu_tier": previous_gpu,
            "gpu_tier": self.gpu_tier,
            "vram_total_gb": self.vram_total_gb,
            "gpu_role": self.gpu_role,
            "owner_session_slug": self.owner_session_slug,
            "transition_mode": transition_mode,
            "transition_type": transition_type,
            "enable_vision": self.enable_vision,
            "warm_vision_enabled": self.warm_vision_enabled,
            "engine": self.active_engine,
            "engine_preference": self.engine_preference,
            "checkpoint_id": self.checkpoint_id,
            "memory_placement": self.memory_placement,
            "active_context_length": self.active_context_length,
            "max_model_len": self.max_model_len,
            "vram_check": vram_check,
            "protocol_profile": self.protocol_profile,
            "remote_switch": remote_switch_response,
            "messages_preserved": len(self.messages),
            "switched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.switch_history.append(switch_event)
        self.close_omp_rpc_session()
        self.save_state()
        self._sync_standby_if_small()
        return switch_event

    def set_access_mode(self, new_mode: str) -> Dict[str, Any]:
        """Transitions `self.access_mode` and synchronizes `self.workflow_mode` mid-session (`/access <mode>`, FR-3.1, FR-3.2)."""
        norm = str(new_mode or "").strip().lower()
        if norm in ("yolo", "--yolo", "full"):
            norm = "full-access"
        elif norm in ("plan", "readonly"):
            norm = "read-only"
        elif norm in ("build", "confirm", "confirm_writes"):
            norm = "confirm-writes"
        if norm not in VALID_ACCESS_MODES:
            raise ValueError(
                f"Invalid access mode '{new_mode}'. Valid modes: {', '.join(VALID_ACCESS_MODES)}"
            )
        prev = self.access_mode
        prev_wf = self.workflow_mode
        if norm == "read-only":
            if self.access_mode != "read-only":
                self.previous_write_access_mode = self.access_mode
            self.access_mode = "read-only"
            self.workflow_mode = "plan"
        else:
            self.access_mode = norm
            self.previous_write_access_mode = norm
            self.workflow_mode = "build"

        self._omp_session_approved_tools.clear()
        self.close_omp_rpc_session()
        self.tool_state["access_mode"] = self.access_mode
        self.tool_state["workflow_mode"] = self.workflow_mode
        self._refresh_system_prompt()
        self.append_transcript_event(
            {
                "event": "access_mode_change",
                "previous_access_mode": prev,
                "access_mode": self.access_mode,
                "previous_workflow_mode": prev_wf,
                "workflow_mode": self.workflow_mode,
            }
        )
        self.save_state()
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass
        return {
            "ok": True,
            "previous_access_mode": prev,
            "access_mode": self.access_mode,
            "previous_workflow_mode": prev_wf,
            "workflow_mode": self.workflow_mode,
        }

    def add_workspace_dir(self, path_str: str) -> Dict[str, Any]:
        """Authorizes an additional directory in `self.workspace_roots` (`/dirs <add_path>`, FR-2.1.6)."""
        target = Path(path_str).expanduser().resolve()
        if not target.exists() or not target.is_dir():
            return {"ok": False, "error": f"Directory does not exist: {path_str}"}
        if target not in self.workspace_roots:
            self.workspace_roots.append(target)
        self.close_omp_rpc_session()
        self.tool_state["workspace_roots"] = self.workspace_roots
        self.save_state()
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass
        return {"ok": True, "workspace_roots": [str(p) for p in self.workspace_roots]}

    def compact_context(self) -> Dict[str, Any]:
        """
        Manually or automatically compacts conversation history while preserving recent context (`/compact`, FR-3.4, FR-4.1).
        Updates `messages.json` with the compacted context while preserving all historical lines in `transcript.jsonl`.
        """
        before_count = len(self.messages)
        self.messages = _compact_messages(self.messages, max_model_len=self.max_model_len, threshold_ratio=0.80)
        self.save_state()
        self.append_transcript_event(
            {
                "event": "context_compacted",
                "messages_before": before_count,
                "messages_after": len(self.messages),
            }
        )
        return {
            "ok": True,
            "messages_before": before_count,
            "messages_after": len(self.messages),
        }

    def shutdown(self, force: bool = False) -> Dict[str, Any]:
        """
        Lease-safe `/shutdown [--force]`:
        - Borrower: detaches cleanly, releases only its own lease, leaves shared GPU & owner daemon Online
          (except explicit orphan reclaim when `force=True`, owner is dead, and 0 other live leases remain).
        - Owner (default `force=False`): refuses teardown when `>= 1` other live borrowers hold leases.
        - Owner (`force=True` or `0` other live borrowers after stale pruning): terminates ONLY owner's daemon,
          marks endpoint offline across referencing sessions, and clears local state.
        """
        ep_url = self.endpoint_url
        lease_info: Dict[str, Any] = {}
        if ep_url:
            try:
                lease_info = inspect_endpoint_leases(
                    ep_url,
                    viewer_session_slug=self.session_slug,
                    env=self.env,
                )
            except Exception:
                lease_info = {}

        owner_in_lease = str(lease_info.get("owner_session_slug") or "").strip() or None
        if self.gpu_role == "borrower" or (owner_in_lease is not None and owner_in_lease != self.session_slug):
            eff_role = "borrower"
        else:
            eff_role = "owner"

        other_leases = list(lease_info.get("other_active_leases") or [])
        is_manual_ep = (
            getattr(self, "endpoint_launch_mode", None) == "manual"
            or str(lease_info.get("launch_mode") or "").strip().lower() == "manual"
        )

        if eff_role == "borrower":
            owner_alive = bool(lease_info.get("owner_alive"))
            orphan_daemon_slug = str(
                lease_info.get("daemon_session_slug") or owner_in_lease or self.daemon_session_slug or ""
            ).strip()
            orphan_daemon_pid = lease_info.get("owner_daemon_pid") or self.adopted_daemon_pid
            if (
                force
                and ep_url
                and not owner_alive
                and len(other_leases) == 0
                and (orphan_daemon_slug or isinstance(orphan_daemon_pid, int) or is_manual_ep)
            ):
                orphan_ws = lease_info.get("owner_workspace_dir") or self.workspace_dir
                reason = (
                    f"Orphaned GPU reclaimed and shut down by borrower {self.session_slug} "
                    f"(/shutdown --force; owner '{owner_in_lease or 'unknown'}' was dead)."
                )
                remote_shutdown_res = self._request_remote_colab_shutdown(ep_url, reason=reason, timeout_sec=6.0)
                if is_manual_ep:
                    term_res: Any = False
                else:
                    term_kwargs: Dict[str, Any] = {
                        "session_slug": orphan_daemon_slug or self.session_slug,
                        "skip_remote_shutdown": True,
                    }
                    if isinstance(orphan_daemon_pid, int) and orphan_daemon_pid > 1:
                        term_kwargs["daemon_pid_override"] = orphan_daemon_pid
                    try:
                        tsig = inspect.signature(terminate_directory_daemon)
                        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in tsig.parameters.values())
                        if not has_var_kw:
                            term_kwargs = {k: v for k, v in term_kwargs.items() if k in tsig.parameters}
                    except (ValueError, TypeError):
                        pass
                    term_res = terminate_directory_daemon(orphan_ws, **term_kwargs)
                mark_endpoint_forced_offline(
                    ep_url,
                    actor_session_slug=self.session_slug,
                    reason=reason,
                    propagate_registries=True,
                    env=self.env,
                )
                self.close_omp_rpc_session()
                self.endpoint_url = None
                self.endpoint_launch_mode = None
                self.ownership_mode = None
                self.daemon_pid = None
                self.owned_daemon_pid = None
                self.adopted_daemon_pid = None
                self.gpu_role = None
                self.owner_session_slug = None
                self.daemon_session_slug = None
                self.save_state()
                msg = (
                    f"Reclaimed orphaned Manual Colab GPU (owner '{owner_in_lease or 'unknown'}' no longer alive) "
                    f"and requested remote runtime unassignment via `/shutdown --force`."
                    if is_manual_ep
                    else f"Reclaimed orphaned GPU (owner '{owner_in_lease or 'unknown'}' no longer alive) "
                    f"and terminated its Keep-Alive Daemon via `/shutdown --force`."
                )
                self._emit_lifecycle_notice(f"[platodoom] {msg}")
                return {
                    "ok": True,
                    "action": "orphan_reclaimed_shutdown",
                    "role": "borrower",
                    "forced": True,
                    "session_slug": self.session_slug,
                    "owner_session_slug": owner_in_lease,
                    "remote_shutdown": remote_shutdown_res,
                    "daemon_terminated": term_res,
                    "exit": True,
                    "exit_repl": True,
                    "keep_gpu_warm": False,
                    "output": msg,
                }

            # Safe borrower detach: release ONLY own lease; never touch owner's daemon or registry
            self.release_lease()
            owner_lbl = self.owner_session_slug or owner_in_lease or "another active session"
            self.endpoint_url = None
            self.endpoint_launch_mode = None
            self.ownership_mode = None
            self.daemon_pid = None
            self.owned_daemon_pid = None
            self.adopted_daemon_pid = None
            self.gpu_role = None
            self.owner_session_slug = None
            self.daemon_session_slug = None
            self.save_state()
            msg = (
                f"Detached borrower session '{self.session_slug}' and released its lease. "
                f"Shared GPU remains Online because it is owned by '{owner_lbl}'."
            )
            self._emit_lifecycle_notice(f"[platodoom] {msg}")
            return {
                "ok": True,
                "action": "detached",
                "role": "borrower",
                "forced": bool(force),
                "session_slug": self.session_slug,
                "owner_session_slug": owner_lbl,
                "daemon_terminated": False,
                "exit": True,
                "exit_repl": True,
                "keep_gpu_warm": True,
                "output": msg,
            }

        # Owner path: refuse default teardown if >= 1 other live borrowers still hold leases
        if len(other_leases) >= 1 and not force:
            borrower_lines = []
            for b in other_leases:
                b_slug = str(b.get("session_slug") or b.get("lease_id") or "unknown")
                b_type = str(b.get("consumer_type") or "cli")
                b_pid = b.get("consumer_pid")
                pid_lbl = f"pid={b_pid}" if b_pid is not None else "remote"
                borrower_lines.append(f"  - {b_slug} ({b_type}, {pid_lbl})")
            refusal_msg = (
                f"Refused `/shutdown` for owner '{self.session_slug}': {len(other_leases)} active borrower "
                f"lease(s) still depend on this GPU:\n"
                + "\n".join(borrower_lines)
                + "\nWait for borrowers to exit/detach, or run `/shutdown --force` to override and tear down immediately."
            )
            self._emit_lifecycle_notice(f"[platodoom] {refusal_msg}")
            return {
                "ok": False,
                "action": "refused_active_borrowers",
                "role": "owner",
                "forced": False,
                "session_slug": self.session_slug,
                "daemon_terminated": False,
                "active_borrowers": other_leases,
                "active_borrower_count": len(other_leases),
                "exit": False,
                "exit_repl": False,
                "keep_gpu_warm": True,
                "output": refusal_msg,
            }

        # Authorized owner teardown (0 live borrowers or explicit --force)
        self.close_omp_rpc_session()
        reason = (
            f"Operator forced shutdown by owner {self.session_slug} (/shutdown --force)."
            if force
            else f"Session {self.session_slug} shut down by operator."
        )
        remote_shutdown_res: Optional[Dict[str, Any]] = None
        if ep_url:
            remote_shutdown_res = self._request_remote_colab_shutdown(ep_url, reason=reason, timeout_sec=6.0)

        if is_manual_ep:
            res: Any = False
        else:
            target_daemon_slug = self.daemon_session_slug or self.session_slug
            term_kwargs = {
                "session_slug": target_daemon_slug,
                "skip_remote_shutdown": True,
            }
            if isinstance(self.owned_daemon_pid, int) and self.owned_daemon_pid > 1:
                term_kwargs["daemon_pid_override"] = self.owned_daemon_pid
            try:
                tsig = inspect.signature(terminate_directory_daemon)
                has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in tsig.parameters.values())
                if not has_var_kw:
                    term_kwargs = {k: v for k, v in term_kwargs.items() if k in tsig.parameters}
            except (ValueError, TypeError):
                pass
            res = terminate_directory_daemon(self.workspace_dir, **term_kwargs)

        propagated_info: Dict[str, Any] = {}
        if ep_url:
            try:
                propagated_info = mark_endpoint_forced_offline(
                    ep_url,
                    actor_session_slug=self.session_slug,
                    reason=reason,
                    propagate_registries=True,
                    env=self.env,
                )
            except Exception:
                propagated_info = {}
        mark_endpoint_offline(
            repo_dir=self.workspace_dir,
            reason=reason,
            include_global=False,
            session_slug=self.session_slug,
        )
        self.endpoint_url = None
        self.endpoint_launch_mode = None
        self.ownership_mode = None
        self.daemon_pid = None
        self.owned_daemon_pid = None
        self.adopted_daemon_pid = None
        self.gpu_role = None
        self.owner_session_slug = None
        self.daemon_session_slug = None
        self.save_state()
        if is_manual_ep:
            msg = (
                f"Requested remote runtime unassignment on Manual Colab endpoint for '{self.session_slug}' "
                f"(0 local Selenium daemons to stop; propagated Offline status to referencing sessions). "
                "Note: your browser tab itself stays open until you close it."
            )
        else:
            msg = (
                f"Force-terminated Colab GPU session and Keep-Alive Daemon for '{self.session_slug}' "
                f"(propagated Offline status to referencing sessions)."
                if force
                else f"Terminated Colab GPU session and Keep-Alive Daemon for '{self.session_slug}'."
            )
        self._emit_lifecycle_notice(f"[platodoom] {msg}")
        return {
            "ok": True,
            "action": "shutdown",
            "role": "owner",
            "forced": bool(force),
            "launch_mode": "manual" if is_manual_ep else "background",
            "session_slug": self.session_slug,
            "remote_shutdown": remote_shutdown_res,
            "daemon_terminated": res,
            "propagated_offline": propagated_info,
            "exit": True,
            "exit_repl": True,
            "keep_gpu_warm": False,
            "output": msg,
        }

    def handle_slash_command(
        self,
        raw_line: str,
        *,
        enable_vision: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Executes built-in interactive slash commands (`/plan`, `/build`, `/mode`, `/model`, `/access`,
        `/history`, `/sessions`, `/resume`, `/new`, `/rename`, `/delete-session`, `/status`, `/skills`,
        `/mcp`, `/dirs`, `/compact`, `/exit`, `/shutdown`, `/help`) and discovered custom commands
        (FR-3.1, FR-3.2, FR-4.2).
        """
        cmdline = str(raw_line or "").strip()
        if not cmdline.startswith("/"):
            return {"ok": False, "handled": False, "error": "Not a slash command"}

        parts = cmdline.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "/plan":
            res = self.set_workflow_mode("plan")
            follow_up = arg if arg else None
            return {
                "ok": True,
                "handled": True,
                "exit": False,
                "exit_repl": False,
                "command": "/plan",
                **res,
                "follow_up_prompt": follow_up,
                "custom_command_prompt": follow_up,
                "output": (
                    f"[PLAN | read-only] Switched to Plan Mode (messages={len(self.messages)} preserved). "
                    "File-modifying tools (write_file, edit_file) and mutating shell commands are disabled. "
                    "Use `/build` when ready to execute changes."
                ),
            }

        if cmd == "/build":
            if arg.lower() in ("confirm-writes", "workspace-write", "full-access", "yolo"):
                norm_write = "full-access" if arg.lower() == "yolo" else arg.lower()
                self.previous_write_access_mode = norm_write
                arg = ""
            res = self.set_workflow_mode("build")
            follow_up = arg if arg else None
            return {
                "ok": True,
                "handled": True,
                "exit": False,
                "exit_repl": False,
                "command": "/build",
                **res,
                "follow_up_prompt": follow_up,
                "custom_command_prompt": follow_up,
                "output": (
                    f"[BUILD | {self.access_mode}] Switched to Build Mode (messages={len(self.messages)} preserved). "
                    "Full tool suite (write_file, edit_file, run_command) enabled."
                ),
            }

        if cmd == "/mode":
            if not arg:
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/mode",
                    "workflow_mode": self.workflow_mode,
                    "access_mode": self.access_mode,
                    "output": f"Active mode: workflow={self.workflow_mode}, access={self.access_mode}",
                }
            if arg.lower() in ("plan", "build"):
                res = self.set_workflow_mode(arg.lower())
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/mode",
                    **res,
                    "output": f"Workflow mode updated: {res['previous_workflow_mode']} -> {res['workflow_mode']} (access={res['access_mode']})",
                }
            res = self.set_access_mode(arg)
            return {
                "ok": True,
                "handled": True,
                "command": "/mode",
                **res,
                "output": f"Access mode updated: {res['previous_access_mode']} -> {res['access_mode']} (workflow={res['workflow_mode']})",
            }

        if cmd == "/model":
            cat = _get_catalog(self.config)
            try:
                from platodoom.repl import get_model_selection_aliases, render_startup_model_table

                ordered_aliases = get_model_selection_aliases(cat)
            except Exception:
                ordered_aliases = list(cat.keys())
                render_startup_model_table = None  # type: ignore[assignment]

            if not arg:
                numbered_lines = (
                    "\n".join(
                        render_startup_model_table(
                            cat,
                            default_model=self.active_model,
                            ordered_aliases=ordered_aliases,
                        )
                    )
                    if callable(render_startup_model_table)
                    else "\n".join(f"  [{i}] {a}" for i, a in enumerate(ordered_aliases, start=1))
                )
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/model",
                    "active_model": self.active_model,
                    "available_models": ordered_aliases,
                    "output": (
                        f"Active model: {self.active_model} ({self.hf_repo_id}) on {self.gpu_tier} ({self.vram_total_gb:.0f}GB VRAM).\n"
                        f"{numbered_lines}\n"
                        f"Usage: /model <1-{len(ordered_aliases)} or alias>"
                    ),
                }
            arg_tokens = [t.strip() for t in arg.split() if t.strip()]
            cmd_force_switch = False
            cmd_vision: Optional[bool] = enable_vision
            cmd_engine: Optional[str] = None
            cmd_gguf_repo: Optional[str] = None
            cmd_gguf_file: Optional[str] = None
            cmd_max_model_len: Optional[int] = None
            model_tokens: List[str] = []
            tok_i = 0
            while tok_i < len(arg_tokens):
                t = arg_tokens[tok_i]
                low_t = t.lower()
                if low_t in ("--force-switch", "--force"):
                    cmd_force_switch = True
                elif low_t == "--vision":
                    cmd_vision = True
                elif low_t == "--no-vision":
                    cmd_vision = False
                elif low_t == "--engine" and tok_i + 1 < len(arg_tokens):
                    cmd_engine = arg_tokens[tok_i + 1]
                    tok_i += 1
                elif low_t.startswith("--engine="):
                    cmd_engine = t.split("=", 1)[1].strip()
                elif low_t == "--gguf-repo" and tok_i + 1 < len(arg_tokens):
                    cmd_gguf_repo = arg_tokens[tok_i + 1]
                    tok_i += 1
                elif low_t.startswith("--gguf-repo="):
                    cmd_gguf_repo = t.split("=", 1)[1].strip()
                elif low_t == "--gguf-file" and tok_i + 1 < len(arg_tokens):
                    cmd_gguf_file = arg_tokens[tok_i + 1]
                    tok_i += 1
                elif low_t.startswith("--gguf-file="):
                    cmd_gguf_file = t.split("=", 1)[1].strip()
                elif low_t == "--max-model-len" and tok_i + 1 < len(arg_tokens):
                    try:
                        cmd_max_model_len = int(arg_tokens[tok_i + 1])
                    except ValueError as exc:
                        return {
                            "ok": False,
                            "handled": True,
                            "command": "/model",
                            "active_model": self.active_model,
                            "error": f"Invalid --max-model-len value: {arg_tokens[tok_i + 1]!r}",
                            "output": f"Error switching model: invalid --max-model-len value {arg_tokens[tok_i + 1]!r} ({exc})",
                        }
                    tok_i += 1
                elif low_t.startswith("--max-model-len="):
                    raw_ml = t.split("=", 1)[1].strip()
                    try:
                        cmd_max_model_len = int(raw_ml)
                    except ValueError as exc:
                        return {
                            "ok": False,
                            "handled": True,
                            "command": "/model",
                            "active_model": self.active_model,
                            "error": f"Invalid --max-model-len value: {raw_ml!r}",
                            "output": f"Error switching model: invalid --max-model-len value {raw_ml!r} ({exc})",
                        }
                else:
                    model_tokens.append(t)
                tok_i += 1

            target_arg = (model_tokens[0] if model_tokens else self.active_model).strip().strip("[]")
            if target_arg.isdigit():
                pick_idx = int(target_arg) - 1
                if 0 <= pick_idx < len(ordered_aliases):
                    target_arg = ordered_aliases[pick_idx]
            try:
                switch_call_kwargs: Dict[str, Any] = {
                    "force_switch": (True if cmd_force_switch else None),
                    "enable_vision": cmd_vision,
                }
                if cmd_engine is not None:
                    switch_call_kwargs["engine_preference"] = cmd_engine
                if cmd_gguf_repo is not None:
                    switch_call_kwargs["gguf_repo_id"] = cmd_gguf_repo
                if cmd_gguf_file is not None:
                    switch_call_kwargs["gguf_file"] = cmd_gguf_file
                if cmd_max_model_len is not None:
                    switch_call_kwargs["max_model_len"] = cmd_max_model_len
                sw = self.switch_model(target_arg, **switch_call_kwargs)
            except (ValueError, RuntimeError) as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/model",
                    "active_model": self.active_model,
                    "error": str(exc),
                    "output": f"Error switching model to '{arg}': {exc}",
                }
            from platodoom.catalog import format_gpu_tier_label

            sw_gpu_label = format_gpu_tier_label(
                sw["gpu_tier"],
                vram_total_gib=self.vram_total_gb,
                compute_capability=getattr(self, "compute_capability", None),
                accelerator_name=getattr(self, "accelerator_name", None),
            )
            return {
                "ok": True,
                "handled": True,
                "command": "/model",
                **sw,
                "output": (
                    f"Switched model: {sw['previous_model']} -> {sw['active_model']} ({sw['hf_repo_id']}) "
                    f"[{sw['transition_mode']}, gpu={sw_gpu_label}, messages_preserved={sw['messages_preserved']}]."
                ),
            }

        if cmd == "/access":
            if not arg:
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/access",
                    "access_mode": self.access_mode,
                    "workflow_mode": self.workflow_mode,
                    "valid_modes": list(VALID_ACCESS_MODES),
                    "output": f"Active access mode: {self.access_mode} [workflow={self.workflow_mode}] (options: {', '.join(VALID_ACCESS_MODES)})",
                }
            res = self.set_access_mode(arg)
            return {
                "ok": True,
                "handled": True,
                "command": "/access",
                **res,
                "output": f"Access mode updated: {res['previous_access_mode']} -> {res['access_mode']}",
            }

        if cmd in ("/history", "/sessions"):
            show_all = arg.strip().lower() in ("--all", "-a", "all")
            scan_warnings: List[Dict[str, str]] = []
            saved = list_saved_sessions(
                sessions_root=self.session_dir.parent,
                human_only=not show_all,
                extra_sessions_roots=self._get_extra_sessions_roots(),
                warnings_out=scan_warnings,
            )
            if show_all:
                seen_slugs = {str(s.get("session_slug")) for s in saved}
                for active_s in list_active_sessions():
                    a_slug = str(active_s.get("session_slug") or "")
                    if a_slug and a_slug not in seen_slugs and "-sub-" not in a_slug:
                        saved.append(active_s)
                        seen_slugs.add(a_slug)
            try:
                all_leases = list_all_endpoint_leases(env=self.env)
            except Exception:
                all_leases = {}
            for entry in saved:
                ep_raw = str(entry.get("endpoint_url") or "").strip()
                norm_ep_s = normalize_colab_endpoint_url(ep_raw) if ep_raw else ""
                l_info = all_leases.get(norm_ep_s) if norm_ep_s else None
                if isinstance(l_info, dict):
                    s_slug = str(entry.get("session_slug") or "")
                    owner_s = l_info.get("owner_session_slug")
                    entry.setdefault("owner_session_slug", owner_s)
                    if owner_s and s_slug == owner_s:
                        entry["gpu_role"] = "owner"
                    elif any(str(b.get("session_slug") or "") == s_slug for b in (l_info.get("active_leases") or [])):
                        entry["gpu_role"] = "borrower"
                    entry["active_borrowers"] = list(l_info.get("active_borrowers") or [])
                    entry["active_borrower_count"] = int(l_info.get("active_borrower_count") or 0)
                    entry["lease_status"] = str(l_info.get("status") or "active")
            from platodoom.security import sanitize_record_for_display

            saved = [sanitize_record_for_display(entry) if isinstance(entry, Mapping) else entry for entry in saved]
            lines = [f"Saved Conversations ({len(saved)}):"]
            try:
                from platodoom.repl import format_sessions_table

                lines.append(format_sessions_table(saved, active_slug=self.session_slug))
            except Exception:
                for idx_s, s in enumerate(saved, start=1):
                    s_idx = s.get("index", idx_s)
                    s_slug = s.get("session_slug", "")
                    active_mark = " *active*" if s_slug == self.session_slug else ""
                    lines.append(
                        f"  [{s_idx}] {s.get('title', 'General Discussion')}{active_mark} · "
                        f"turns={s.get('turn_count', 0)} model={s.get('active_model') or s.get('model_alias')} "
                        f"updated={s.get('updated_at', '')}"
                    )
            for warn in scan_warnings:
                lines.append(f"  [warning] Skipped corrupt session {warn.get('slug')}: {warn.get('error')}")
            return {
                "ok": True,
                "handled": True,
                "command": cmd,
                "sessions": saved,
                "warnings": scan_warnings,
                "active_session_slug": self.session_slug,
                "output": "\n".join(lines),
            }

        if cmd == "/resume":
            extra_roots = self._get_extra_sessions_roots()
            if not arg:
                scan_warnings = []
                saved = list_saved_sessions(
                    sessions_root=self.session_dir.parent,
                    human_only=True,
                    extra_sessions_roots=extra_roots,
                    warnings_out=scan_warnings,
                )
                if not saved:
                    out_msg = "No saved conversations found."
                else:
                    try:
                        from platodoom.repl import format_resume_picker

                        out_msg = format_resume_picker(saved, active_slug=self.session_slug)
                    except Exception:
                        out_msg = "\n".join(
                            f"  [{s['index']}] {s['title']} ({s.get('turn_count', 0)} turns)"
                            for s in saved
                        )
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/resume",
                    "needs_interactive_picker": True,
                    "sessions": saved,
                    "warnings": scan_warnings,
                    "output": out_msg,
                }
            try:
                resumed = self.resume_conversation(
                    arg,
                    human_only=True,
                    extra_sessions_roots=extra_roots,
                )
            except Exception as first_exc:
                # Allow explicit slug/id fallback if non-digit and not in human_only
                if not arg.isdigit() and arg.lower() not in ("latest", "last", "recent"):
                    try:
                        resumed = self.resume_conversation(
                            arg,
                            human_only=False,
                            extra_sessions_roots=extra_roots,
                        )
                    except Exception:
                        return {
                            "ok": False,
                            "handled": True,
                            "command": "/resume",
                            "error": str(first_exc),
                            "output": f"Failed to resume conversation '{arg}': {first_exc}",
                        }
                else:
                    return {
                        "ok": False,
                        "handled": True,
                        "command": "/resume",
                        "error": str(first_exc),
                        "output": f"Failed to resume conversation '{arg}': {first_exc}",
                    }
            note_suffix = f"\n  Note: {resumed['model_changed_note']}" if resumed.get("model_changed_note") else ""
            return {
                "ok": True,
                "handled": True,
                "command": "/resume",
                "resumed": resumed,
                **resumed,
                "output": (
                    f"Resumed conversation '{self.title}' ({self.turn_count} turns) · "
                    f"active model={self.active_model} ({self.gpu_tier}), mode={self.workflow_mode}{note_suffix}"
                ),
            }

        if cmd == "/new":
            created = self.start_new_conversation(title=arg if arg else None)
            return {
                "ok": True,
                "handled": True,
                "command": "/new",
                "session": created,
                **created,
                "output": (
                    f"Started new conversation '{self.session_slug}' ('{self.title}') "
                    f"on warm endpoint (model={self.active_model}, gpu={self.gpu_tier}, mode={self.workflow_mode})."
                ),
            }

        if cmd == "/rename":
            if not arg:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/rename",
                    "error": "Usage: /rename <new_title>",
                    "output": "Usage: /rename <new_title>",
                }
            renamed = self.rename_conversation(arg)
            return {
                "ok": True,
                "handled": True,
                "command": "/rename",
                "session": renamed,
                **renamed,
                "output": f"Renamed conversation '{self.session_slug}' to '{self.title}'.",
            }

        if cmd == "/delete-session":
            if not arg:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/delete-session",
                    "error": "Usage: /delete-session <index|session_id>",
                    "output": "Usage: /delete-session <index|session_id>",
                }
            try:
                deleted = delete_saved_session(
                    arg,
                    sessions_root=self.session_dir.parent,
                    active_session_slug=self.session_slug,
                )
            except Exception as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/delete-session",
                    "error_code": "CANNOT_DELETE_ACTIVE_SESSION" if "active" in str(exc).lower() else "DELETE_FAILED",
                    "error": str(exc),
                    "output": str(exc),
                }
            if not deleted.get("ok", True):
                err_msg = str(deleted.get("message") or deleted.get("error") or "Cannot delete active session.")
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/delete-session",
                    **deleted,
                    "error": err_msg,
                    "output": err_msg,
                }
            return {
                "ok": True,
                "handled": True,
                "command": "/delete-session",
                "deleted": deleted,
                **deleted,
                "output": f"Deleted saved session '{deleted['session_slug']}' ('{deleted.get('title', '')}').",
            }

        if cmd == "/connect":
            if not arg.strip():
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/connect",
                    "needs_interactive_handoff": True,
                    "output": "Usage: /connect <https-tunnel-url> [--token <bearer-token>]",
                }
            conn_res = self.connect_manual_endpoint(arg, discovery_source="slash_connect")
            if conn_res.get("ok"):
                eng_part = f" · {conn_res['active_engine']}" if conn_res.get("active_engine") else ""
                place_part = f" ({conn_res['memory_placement']})" if conn_res.get("memory_placement") else ""
                ctx_part = f" · ctx={int(conn_res['active_context_length']):,}" if conn_res.get("active_context_length") else ""
                out_msg = (
                    f"Connected to Manual Colab ({conn_res['endpoint_url']}) — "
                    f"{conn_res['active_model']} · {conn_res['gpu_tier']}{eng_part}{place_part}{ctx_part}"
                )
                return {"handled": True, "command": "/connect", **conn_res, "output": out_msg}
            return {
                "handled": True,
                "command": "/connect",
                **conn_res,
                "output": f"Connection failed: {conn_res.get('error') or 'Endpoint unreachable'}",
            }

        if cmd == "/status":
            lease_status = self.get_lease_status()
            eff_launch_mode = (
                getattr(self, "endpoint_launch_mode", None)
                or lease_status.get("launch_mode")
                or ("external" if self._explicit_endpoint_requested else ("background" if self.endpoint_url else None))
            )
            eff_ownership_mode = _launch_mode_to_ownership_mode(eff_launch_mode) or getattr(self, "ownership_mode", None)
            ownership_label = format_endpoint_ownership_label(
                self.endpoint_url,
                eff_launch_mode,
                eff_ownership_mode,
            )
            daemon_alive = (
                False
                if eff_launch_mode == "manual"
                else is_directory_daemon_alive(
                    self.workspace_dir,
                    session_slug=self.daemon_session_slug or self.session_slug,
                )
            )
            live_health: Optional[Dict[str, Any]] = None
            if self.endpoint_url:
                try:
                    h_res = probe_colab_health(
                        self.endpoint_url,
                        bearer_token=self.bearer_token,
                        timeout_sec=2.0,
                    )
                    if isinstance(h_res, dict) and h_res.get("ok"):
                        live_health = h_res
                        self._ingest_live_telemetry(h_res)
                except Exception:
                    live_health = None
            from platodoom.catalog import format_gpu_tier_label

            mem_type = getattr(self, "memory_type", "VRAM")
            gpu_display_label = format_gpu_tier_label(
                self.gpu_tier,
                vram_total_gib=self.vram_total_gb,
                compute_capability=getattr(self, "compute_capability", None),
                accelerator_name=getattr(self, "accelerator_name", None),
            )
            eff_gpu_role = lease_status.get("gpu_role") or self.gpu_role or ("owner" if self.endpoint_url else "detached")
            eff_owner_slug = lease_status.get("owner_session_slug") or self.owner_session_slug
            active_borrowers = list(lease_status.get("active_borrowers") or [])
            borrower_count = int(lease_status.get("active_borrower_count") or len(active_borrowers))
            status_info = {
                "ok": True,
                "handled": True,
                "command": "/status",
                "session_id": self.session_id,
                "session_slug": self.session_slug,
                "title": self.title,
                "active_model": self.active_model,
                "hf_repo_id": self.hf_repo_id,
                "template_family": self.protocol_profile.get("template_family"),
                "gpu_tier": self.gpu_tier,
                "gpu_display_label": gpu_display_label,
                "accelerator_name": getattr(self, "accelerator_name", None),
                "compute_capability": getattr(self, "compute_capability", None),
                "memory_type": mem_type,
                "vram_total_gb": self.vram_total_gb,
                "vram_total_gib": self.vram_total_gb,
                "vram_free_gib": getattr(self, "vram_free_gib", None),
                "host_ram_total_gib": getattr(self, "host_ram_total_gib", None),
                "host_ram_available_gib": getattr(self, "host_ram_available_gib", None),
                "engine": getattr(self, "active_engine", None),
                "active_engine": getattr(self, "active_engine", None),
                "engine_preference": getattr(self, "engine_preference", "auto"),
                "checkpoint_id": getattr(self, "checkpoint_id", None),
                "memory_placement": getattr(self, "memory_placement", None),
                "active_context_length": getattr(self, "active_context_length", None),
                "live_health": live_health,
                "stack_preset": getattr(self, "stack_preset", None),
                "active_stack": getattr(self, "active_stack", None),
                "max_model_len": self.max_model_len,
                "enable_vision": self.enable_vision,
                "warm_vision_enabled": self.warm_vision_enabled,
                "workflow_mode": self.workflow_mode,
                "access_mode": self.access_mode,
                "endpoint_url": self.endpoint_url,
                "colab_launch_mode": getattr(self, "colab_launch_mode", "ask"),
                "launch_mode": eff_launch_mode,
                "ownership_mode": eff_ownership_mode,
                "ownership_label": ownership_label,
                "daemon_pid": self.daemon_pid,
                "owned_daemon_pid": self.owned_daemon_pid,
                "daemon_alive": daemon_alive,
                "gpu_role": eff_gpu_role,
                "role": eff_gpu_role,
                "owner_session_slug": eff_owner_slug,
                "active_borrowers": active_borrowers,
                "active_borrower_count": borrower_count,
                "active_lease_count": int(lease_status.get("active_lease_count") or 0),
                "lease_status": str(lease_status.get("status") or ("active" if self.endpoint_url else "offline")),
                "workspace_roots": [str(p) for p in self.workspace_roots],
                "stateful_cwd": str(self.stateful_cwd),
                "message_count": len(self.messages),
                "turn_count": self.turn_count,
                "estimated_tokens": estimate_messages_tokens(self.messages),
                "skills_count": len(self.capabilities.get("skills", {})),
                "mcp_servers_count": len(self.capabilities.get("mcp_servers", {})),
            }
            stack_summary = ""
            if isinstance(self.active_stack, dict) and int(self.active_stack.get("model_count", 1)) > 1:
                stack_summary = f" | Stack: {self.stack_preset} (x={self.active_stack.get('model_count')})"
            role_summary = (
                f"owner (borrowers: {borrower_count})"
                if eff_gpu_role == "owner"
                else (
                    f"borrower (owner: {eff_owner_slug or 'unknown'}, borrowers: {borrower_count})"
                    if eff_gpu_role == "borrower"
                    else str(eff_gpu_role)
                )
            )
            eff_vis_on, eff_vis_src = self.get_effective_vision_state()
            status_info["vision_enabled"] = eff_vis_on
            status_info["vision_source"] = eff_vis_src
            status_info["vision_detail_tier"] = self.vision_detail_tier
            status_info["active_image_budget"] = int(self.active_image_budget)
            status_info["pending_attachments_count"] = len(self.pending_attachments)
            vision_summary = (
                f" | Vision: ON ({self.vision_detail_tier}, budget={self.active_image_budget})"
                if eff_vis_on
                else " | Vision: OFF (text-only)"
            )
            vram_txt = f"{self.vram_total_gb:.1f} GiB {mem_type}"
            if self.vram_free_gib is not None:
                vram_txt += f", {self.vram_free_gib:.1f} GiB free"
            ram_txt = ""
            if self.host_ram_total_gib is not None:
                ram_txt = f", RAM {self.host_ram_total_gib:.1f} GiB"
                if self.host_ram_available_gib is not None:
                    ram_txt += f" ({self.host_ram_available_gib:.1f} GiB avail)"
            engine_txt = ""
            if self.active_engine:
                engine_txt = f" | Engine: {self.active_engine}"
                if self.memory_placement:
                    engine_txt += f" ({self.memory_placement})"
            elif self.engine_preference and self.engine_preference != "auto":
                engine_txt = f" | Engine: {self.engine_preference}"
            ctx_txt = ""
            if self.active_context_length:
                ctx_txt = f" | Context: {self.active_context_length:,}"
            status_info["output"] = (
                f"Session: {self.session_slug} ('{self.title}') | Launch: {ownership_label} | Model: {self.active_model} ({self.hf_repo_id}) | "
                f"GPU: {gpu_display_label} ({vram_txt}{ram_txt}){engine_txt}{ctx_txt}{stack_summary}{vision_summary} | Role: {role_summary} | "
                f"Mode: {self.workflow_mode} ({self.access_mode}) | "
                f"Messages: {len(self.messages)} | Skills: {status_info['skills_count']} | MCP: {status_info['mcp_servers_count']}"
            )
            return status_info

        if cmd == "/skills":
            from platodoom.skills import (
                detect_builtin_skill_collisions,
                list_discoverable_skills,
                scan_standalone_skills,
            )

            eff_env = self.env if self._explicit_env else os.environ
            scan_res = scan_standalone_skills(env=eff_env)
            listing = list_discoverable_skills(include_all=True, env=eff_env)
            collisions = detect_builtin_skill_collisions(BUILTIN_SLASH_COMMANDS, scan_res)
            skills_list = list(listing.get("skills") or [])
            if not scan_res.exists:
                out_text = (
                    f"Standalone skills directory not initialized: {scan_res.skills_dir}\n"
                    "Run `platodoom skills seed` to copy and normalize your standalone skills."
                )
            else:
                auto_cnt = sum(1 for s in skills_list if not s.get("disable_model_invocation"))
                slash_cnt = sum(1 for s in skills_list if s.get("disable_model_invocation"))
                lines = [
                    f"Standalone PlatoDoom Skills ({len(skills_list)} total: {auto_cnt} auto-invocable, {slash_cnt} slash-only) — {scan_res.skills_dir}:"
                ]
                for s_item in skills_list:
                    mode_tag = "slash-only" if s_item.get("disable_model_invocation") else "auto-invocable"
                    desc = str(s_item.get("description") or "")[:92]
                    lines.append(f"  /{s_item['name']}  [{mode_tag}]  — {desc}")
                for col in collisions:
                    lines.append(f"  [collision warning] {col['message']}")
                for warn in scan_res.warnings:
                    lines.append(f"  [warning] {warn.get('skill_dir')}: {warn.get('error')}")
                out_text = "\n".join(lines)
            return {
                "ok": scan_res.exists,
                "handled": True,
                "command": "/skills",
                "skills_dir": scan_res.skills_dir,
                "skills": skills_list,
                "collisions": collisions,
                "warnings": list(scan_res.warnings),
                "output": out_text,
            }

        if cmd == "/mcp":
            from platodoom.mcp_bridge import build_bridged_mcp_config
            from scripts.omp_qwen_adapter import resolve_scoped_mcp_allowlist

            eff_base_env = dict(os.environ)
            if isinstance(self.env, Mapping):
                eff_base_env.update({str(k): str(v) for k, v in self.env.items()})
            scoped_allow = resolve_scoped_mcp_allowlist(self.workspace_dir, env=eff_base_env)
            allowed_srvs = scoped_allow.get("servers") or None

            self.capabilities = _discover_capabilities(
                self.workspace_dir,
                home_dir=self.home_dir,
                include_global=False,
                include_global_mcp=True,
            )
            raw_mcp_servers = self.capabilities.get("mcp_servers") or {}
            if allowed_srvs is not None:
                allow_lower = {str(s).strip().lower() for s in allowed_srvs}
                mcp_servers = {
                    k: v for k, v in raw_mcp_servers.items() if str(k).strip().lower() in allow_lower
                }
            else:
                mcp_servers = raw_mcp_servers
            bridged = build_bridged_mcp_config(
                self.workspace_dir,
                home_dir=self.home_dir,
                include_global=True,
                allowed_servers=allowed_srvs,
            )
            rejected_map = bridged.get("rejected_servers") or {}
            bridged_names = list(bridged.get("server_names") or [])
            is_plan = self.workflow_mode == "plan" or self.access_mode == "read-only"
            scope_note = f", scoped to {', '.join(allowed_srvs)}" if allowed_srvs else ""
            mode_note = (
                f" (disabled in Plan/read-only mode{scope_note})"
                if is_plan
                else f" ({len(bridged_names)} bridged to omp{scope_note})"
            )
            lines = [f"Discovered MCP Servers ({len(mcp_servers)}){mode_note}:"]
            for m_name, m_meta in sorted(mcp_servers.items()):
                transport = m_meta.get("transport", "stdio")
                eco = m_meta.get("ecosystem", "unknown")
                scope = m_meta.get("scope", "project")
                rej_reason = rejected_map.get(m_name)
                if m_meta.get("disabled"):
                    status_tag = " [disabled]"
                elif rej_reason:
                    status_tag = f" [rejected: {rej_reason}]"
                else:
                    status_tag = ""
                lines.append(f"  - {m_name} [{eco}/{scope}/{transport}]{status_tag}")
            return {
                "ok": True,
                "handled": True,
                "command": "/mcp",
                "mcp_servers": mcp_servers,
                "bridged_servers": bridged_names,
                "rejected_servers": rejected_map,
                "scoped_servers": list(allowed_srvs) if allowed_srvs else None,
                "output": "\n".join(lines),
            }

        if cmd == "/dirs":
            if arg:
                res = self.add_workspace_dir(arg)
                return {
                    "ok": res["ok"],
                    "handled": True,
                    "command": "/dirs",
                    **res,
                    "output": (
                        f"Authorized workspace roots: {', '.join(res.get('workspace_roots', []))}"
                        if res["ok"]
                        else str(res.get("error"))
                    ),
                }
            roots = [str(p) for p in self.workspace_roots]
            return {
                "ok": True,
                "handled": True,
                "command": "/dirs",
                "workspace_roots": roots,
                "output": f"Authorized workspace roots: {', '.join(roots)}",
            }

        if cmd == "/compact":
            res = self.compact_context()
            return {
                "ok": True,
                "handled": True,
                "command": "/compact",
                **res,
                "output": f"Compacted context: {res['messages_before']} -> {res['messages_after']} messages.",
            }

        if cmd == "/gpu":
            if arg:
                cleaned_gpu_arg = arg.strip()
                if cleaned_gpu_arg.lower() == "auto":
                    prev_gpu = self.gpu_tier
                    pref_gpu = str(self.model_profile.get("preferred_gpu") or "A100")
                    norm_gpu, nom_vram, mem_type, _ = _resolve_hardware_tier_info(pref_gpu)
                    self._explicit_gpu_requested = False
                    self.gpu_tier = norm_gpu
                    self.memory_type = mem_type
                    self.vram_total_gb = nom_vram
                    self.active_stack = None
                    self.stack_preset = None
                    self.save_state()
                    return {
                        "ok": True,
                        "handled": True,
                        "command": "/gpu",
                        "previous_gpu_tier": prev_gpu,
                        "gpu_tier": self.gpu_tier,
                        "explicit_gpu_requested": False,
                        "memory_type": self.memory_type,
                        "vram_total_gb": self.vram_total_gb,
                        "output": (
                            f"GPU tier unpinned (auto): {prev_gpu} -> {self.gpu_tier} "
                            f"({self.vram_total_gb:.0f}GB {self.memory_type}; auto-selected for '{self.active_model}')."
                        ),
                    }
                try:
                    norm_gpu, nom_vram, mem_type, _ = _resolve_hardware_tier_info(cleaned_gpu_arg)
                except ValueError:
                    valid_str = "auto, G4, H100, A100-80GB, A100, v6e-1, L4, T4, v5e-1"
                    return {
                        "ok": False,
                        "handled": True,
                        "command": "/gpu",
                        "error": f"Invalid GPU/TPU tier '{arg}'. Valid tiers: {valid_str}",
                        "output": f"Invalid GPU/TPU tier '{arg}'. Valid tiers: {valid_str}",
                    }
                prev_gpu = self.gpu_tier
                self._explicit_gpu_requested = True
                self.gpu_tier = norm_gpu
                self.memory_type = mem_type
                self.vram_total_gb = nom_vram
                self.active_stack = None
                self.stack_preset = None
                self.save_state()
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/gpu",
                    "previous_gpu_tier": prev_gpu,
                    "gpu_tier": self.gpu_tier,
                    "explicit_gpu_requested": True,
                    "memory_type": self.memory_type,
                    "vram_total_gb": self.vram_total_gb,
                    "output": f"GPU tier pinned: {prev_gpu} -> {self.gpu_tier} ({self.vram_total_gb:.0f}GB {self.memory_type}).",
                }
            mem_type = getattr(self, "memory_type", "VRAM")
            return {
                "ok": True,
                "handled": True,
                "command": "/gpu",
                "gpu_tier": self.gpu_tier,
                "memory_type": mem_type,
                "vram_total_gb": self.vram_total_gb,
                "output": f"Active hardware tier: {self.gpu_tier} ({self.vram_total_gb:.0f}GB {mem_type}).",
            }

        if cmd == "/stack":
            from platodoom.catalog import get_stack_presets_for_tier

            if not arg:
                tier_presets = get_stack_presets_for_tier(self.gpu_tier, self.config)
                preset_names = ["solo", *list((tier_presets.get("presets") or {}).keys())]
                active_desc = (
                    f"{self.stack_preset} (x={self.active_stack.get('model_count')}: "
                    + " + ".join(f"{m['alias']}@{m['precision']}" for m in self.active_stack.get("models", []))
                    + ")"
                    if isinstance(self.active_stack, dict)
                    else f"solo (x=1: {self.active_model})"
                )
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/stack",
                    "gpu_tier": self.gpu_tier,
                    "stack_preset": self.stack_preset or "solo",
                    "active_stack": self.active_stack,
                    "available_presets": preset_names,
                    "tier_stack_catalog": tier_presets,
                    "output": (
                        f"Active stack on {self.gpu_tier} ({self.vram_total_gb:.0f}GB {getattr(self, 'memory_type', 'VRAM')}): {active_desc}\n"
                        f"Available stack presets: {', '.join(preset_names)}\n"
                        "Usage: /stack <preset>"
                    ),
                }
            try:
                st_res = self.configure_stack(arg)
            except (ValueError, RuntimeError) as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/stack",
                    "gpu_tier": self.gpu_tier,
                    "error": str(exc),
                    "output": f"Error configuring stack '{arg}' on {self.gpu_tier}: {exc}",
                }
            summary_models = " + ".join(f"{m['alias']}@{m['precision']}" for m in st_res.get("models", []))
            tot_w = float(st_res.get("total_weights_gib", st_res.get("total_weights_gb", 0.0)) or 0.0)
            rem_vram = float(st_res.get("remaining_vram_gib", 0.0) or 0.0)
            return {
                "ok": True,
                "handled": True,
                "command": "/stack",
                **st_res,
                "output": (
                    f"Configured stack '{st_res['stack_preset']}' (x={st_res['model_count']}) on {self.gpu_tier}: "
                    f"{summary_models} [{tot_w:.1f} GiB weights, {rem_vram:.1f} GiB remaining VRAM]."
                ),
            }

        if cmd == "/clear":
            cleared = self.clear_conversation()
            if cleared.get("saved_previous"):
                out_msg = (
                    f"Saved previous conversation ('{cleared.get('previous_title', '')}') and started a fresh "
                    f"conversation on active model={self.active_model} ({self.gpu_tier}) — 0 reprovisioning."
                )
            else:
                out_msg = (
                    f"Conversation reset cleanly on active model={self.active_model} ({self.gpu_tier}) "
                    "(0 prior turns; no empty session saved)."
                )
            return {
                "ok": True,
                "handled": True,
                "command": "/clear",
                **cleared,
                "output": out_msg,
            }

        if cmd == "/sandcastle":
            from platodoom.sandcastle import run_sandcastle_cli

            try:
                sc_argv = shlex.split(arg) if arg else ["--help"]
            except ValueError as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/sandcastle",
                    "error": f"Invalid /sandcastle arguments: {exc}",
                    "output": f"Invalid /sandcastle arguments: {exc}",
                }
            captured_lines: List[str] = []
            rc = run_sandcastle_cli(
                sc_argv,
                active_session=self,
                output_fn=captured_lines.append,
                env=self.env if self._explicit_env else os.environ,
            )
            return {
                "ok": rc == 0,
                "handled": True,
                "command": "/sandcastle",
                "exit_code": rc,
                "output": "\n".join(captured_lines),
            }

        if cmd == "/auth":
            try:
                auth_argv = shlex.split(arg) if arg else []
            except ValueError as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/auth",
                    "error": f"Invalid /auth arguments: {exc}",
                    "output": f"Invalid /auth arguments: {exc}",
                }
            if auth_argv and auth_argv[0].lower() in ("telegram", "github", "afk"):
                from platodoom.afk.onboarding import run_auth_afk_cli

                captured_auth: List[str] = []
                rc = run_auth_afk_cli(
                    auth_argv,
                    env=self.env if self._explicit_env else os.environ,
                    output_fn=captured_auth.append,
                )
                return {
                    "ok": rc == 0,
                    "handled": True,
                    "command": "/auth",
                    "exit_code": rc,
                    "output": "\n".join(captured_auth),
                }

        if cmd == "/afk":
            from platodoom.afk.cli import run_afk_cli

            try:
                afk_argv = shlex.split(arg) if arg else ["--help"]
            except ValueError as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/afk",
                    "error": f"Invalid /afk arguments: {exc}",
                    "output": f"Invalid /afk arguments: {exc}",
                }
            captured_afk: List[str] = []
            rc = run_afk_cli(
                afk_argv,
                active_session=self,
                output_fn=captured_afk.append,
                env=self.env if self._explicit_env else os.environ,
            )
            return {
                "ok": rc == 0,
                "handled": True,
                "command": "/afk",
                "exit_code": rc,
                "output": "\n".join(captured_afk),
            }

        if cmd == "/rsi":
            from platodoom.rsi.cli import run_rsi_cli

            try:
                rsi_argv = shlex.split(arg) if arg else ["--help"]
            except ValueError as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/rsi",
                    "error": f"Invalid /rsi arguments: {exc}",
                    "output": f"Invalid /rsi arguments: {exc}",
                }
            captured_lines = []
            rc = run_rsi_cli(
                rsi_argv,
                active_session=self,
                output_fn=captured_lines.append,
                env=self.env if self._explicit_env else os.environ,
            )
            return {
                "ok": rc == 0,
                "handled": True,
                "command": "/rsi",
                "exit_code": rc,
                "output": "\n".join(captured_lines),
            }

        if cmd in ("/exit", "/quit"):
            had_endpoint = bool(str(self.endpoint_url or "").strip())
            is_manual_ep = getattr(self, "endpoint_launch_mode", None) == "manual"
            self.release_lease()
            self.save_state()
            if had_endpoint and is_manual_ep:
                exit_msg = (
                    f"Exiting platodoom REPL. Local session lease released for '{self.session_slug}'. "
                    "Reminder: your Manual Colab browser tab is still running under your control — "
                    "disconnect it in Google Colab when finished (or use `/shutdown` next time to remotely unassign the runtime)."
                )
            elif had_endpoint:
                exit_msg = f"Exiting platodoom REPL. Lease released; Colab GPU session '{self.session_slug}' remains warm in background."
            else:
                exit_msg = f"Exiting platodoom REPL. Session '{self.session_slug}' state saved (no active Colab GPU session attached)."
            return {
                "ok": True,
                "handled": True,
                "command": "/exit",
                "exit": True,
                "exit_repl": True,
                "keep_gpu_warm": had_endpoint,
                "launch_mode": getattr(self, "endpoint_launch_mode", None),
                "output": exit_msg,
            }

        if cmd == "/shutdown":
            force_flag = any(tok.strip().lower() in ("--force", "-f", "force") for tok in arg.split())
            res = self.shutdown(force=force_flag)
            return {
                "handled": True,
                "command": "/shutdown",
                **res,
            }

        if cmd == "/auth":
            from platodoom.onboarding import (
                format_auth_status,
                get_auth_status,
                reset_onboarding_state,
            )

            if arg.lower() == "reset":
                reset_res = reset_onboarding_state()
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/auth",
                    **reset_res,
                    "output": f"Reset onboarding status in {reset_res['config_path']}. Run `/auth` or `platodoom auth` to configure credentials.",
                }
            status = get_auth_status(self.config)
            return {
                "ok": True,
                "handled": True,
                "command": "/auth",
                "auth_status": status,
                "output": format_auth_status(status),
            }

        if cmd == "/films":
            from platodoom.films import (
                FilmsError,
                ensure_films_server,
                format_films_modes_text,
                format_films_status_text,
                get_films_status,
                list_films_modes,
                resolve_active_swap_channel_id,
                stop_films_server,
            )

            sub_tokens = arg.split() if arg else []
            films_action = "open"
            films_port = 0
            films_no_open = False
            requested_channel: Optional[str] = None
            unexpected_swap_arg: Optional[str] = None
            tok_i = 0
            while tok_i < len(sub_tokens):
                t = sub_tokens[tok_i].strip()
                low_t = t.lower()
                if low_t in ("open", "status", "stop"):
                    films_action = low_t
                elif low_t in ("modes", "list"):
                    films_action = "modes"
                elif low_t == "swap":
                    films_action = "swap"
                elif low_t == "image":
                    films_action = "image"
                elif low_t == "voice":
                    films_action = "voice"
                elif low_t == "--channel" and tok_i + 1 < len(sub_tokens):
                    requested_channel = sub_tokens[tok_i + 1].strip()
                    tok_i += 1
                elif low_t.startswith("--channel="):
                    requested_channel = t.split("=", 1)[1].strip()
                elif low_t == "--no-open":
                    films_no_open = True
                elif low_t == "--open":
                    films_no_open = False
                elif low_t == "--port" and tok_i + 1 < len(sub_tokens):
                    try:
                        films_port = int(sub_tokens[tok_i + 1])
                    except ValueError:
                        return {
                            "ok": False,
                            "handled": True,
                            "command": "/films",
                            "error": f"Invalid --port value: {sub_tokens[tok_i + 1]!r}",
                            "output": f"Invalid --port value: {sub_tokens[tok_i + 1]!r}",
                        }
                    tok_i += 1
                elif low_t.startswith("--port="):
                    try:
                        films_port = int(t.split("=", 1)[1])
                    except ValueError:
                        return {
                            "ok": False,
                            "handled": True,
                            "command": "/films",
                            "error": f"Invalid --port value: {t!r}",
                            "output": f"Invalid --port value: {t!r}",
                        }
                elif films_action == "swap" and not t.startswith("-"):
                    unexpected_swap_arg = t
                tok_i += 1

            if films_action == "modes":
                modes_list = list_films_modes()
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/films",
                    "action": "modes",
                    "modes": modes_list,
                    "output": format_films_modes_text(modes_list),
                }

            if films_action == "status":
                st = get_films_status(config=self.config)
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/films",
                    "action": "status",
                    "films": st,
                    "output": format_films_status_text(st),
                }

            if films_action == "stop":
                stop_res = stop_films_server()
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/films",
                    "action": "stop",
                    **stop_res,
                    "output": stop_res["message"],
                }

            target_workspace: Optional[str] = None
            target_channel: Optional[str] = None
            if films_action == "swap":
                if unexpected_swap_arg:
                    msg = (
                        f"Legacy `/films swap {unexpected_swap_arg}` submodes have been retired. "
                        "Run `/films swap` to open the active Character Swap channel directly in the Studio UI."
                    )
                    return {
                        "ok": False,
                        "handled": True,
                        "command": "/films",
                        "action": "swap",
                        "error": msg,
                        "output": f"[platodoom /films error] {msg}",
                    }
                try:
                    target_channel = resolve_active_swap_channel_id(
                        requested_channel=requested_channel,
                        config=self.config,
                    )
                except FilmsError as exc:
                    return {
                        "ok": False,
                        "handled": True,
                        "command": "/films",
                        "action": "swap",
                        "error": exc.message,
                        "output": f"[platodoom /films error] {exc.message}",
                    }
                target_workspace = "channels"
            elif films_action == "image":
                target_workspace = "image"
            elif films_action == "voice":
                target_workspace = "voice"

            try:
                st = ensure_films_server(
                    port=films_port,
                    open_browser=not films_no_open,
                    config=self.config,
                    workspace=target_workspace,
                    channel_id=target_channel,
                )
            except FilmsError as exc:
                return {
                    "ok": False,
                    "handled": True,
                    "command": "/films",
                    "action": films_action,
                    "error": exc.message,
                    "output": f"[platodoom /films error] {exc.message}",
                }

            return {
                "ok": True,
                "handled": True,
                "command": "/films",
                "action": films_action,
                "workspace": target_workspace,
                "channel_id": target_channel,
                "films": st,
                "output": format_films_status_text(st),
            }

        if cmd == "/vision":
            from platodoom.vision import MAX_REQUEST_IMAGE_B64_BYTES, VISION_DETAIL_TIERS

            sub_parts = arg.split() if arg else []
            sub = sub_parts[0].lower() if sub_parts else "status"
            if sub in ("status", "info", "show"):
                eff_vis, vis_src = self.get_effective_vision_state()
                cap = _session_is_vision_capable(self.active_model, config=self.config)
                spec = VISION_DETAIL_TIERS.get(self.vision_detail_tier, VISION_DETAIL_TIERS["medium"])
                state_txt = "Vision: ON" if eff_vis else "Vision: OFF (text-only)"
                pending_cnt = len(self.pending_attachments)
                out_lines = [
                    f"{state_txt} (model={self.active_model}, capable={'yes' if cap else 'no'}, source={vis_src})",
                    f"  Detail tier: {self.vision_detail_tier} (max edge <= {spec.max_edge_px} px, <= {spec.max_b64_bytes // 1024} KiB b64)",
                    f"  Budgets: active_pixel_window={self.active_image_budget}, max_per_turn={self.max_images_per_turn}, max_request_b64={MAX_REQUEST_IMAGE_B64_BYTES / (1024 * 1024):.1f} MiB",
                    f"  Pending attachments: {pending_cnt}",
                    "  Commands: /vision on | /vision off | /vision detail <low|medium|high> | /attach <path> [tier] | /detach [index|all]",
                ]
                return {
                    "ok": True,
                    "handled": True,
                    "command": "/vision",
                    "vision": eff_vis,
                    "vision_capable": cap,
                    "detail_tier": self.vision_detail_tier,
                    "active_image_budget": self.active_image_budget,
                    "max_images_per_turn": self.max_images_per_turn,
                    "pending_attachments_count": pending_cnt,
                    "output": "\n".join(out_lines),
                }
            if sub in ("on", "enable", "true", "1"):
                res = self.set_vision_mode(True)
                return {"handled": True, "command": "/vision", **res}
            if sub in ("off", "disable", "false", "0"):
                res = self.set_vision_mode(False)
                return {"handled": True, "command": "/vision", **res}
            if sub in ("detail", "tier", "resolution"):
                if len(sub_parts) < 2:
                    raise ValueError("Usage: /vision detail <low|medium|high>")
                res = self.set_vision_detail_tier(sub_parts[1])
                return {"handled": True, "command": "/vision", **res}
            raise ValueError(
                f"Unknown `/vision` subcommand '{sub}'. Use `/vision`, `/vision on`, `/vision off`, or `/vision detail <low|medium|high>`."
            )

        if cmd == "/attach":
            if not arg:
                raise ValueError("Usage: /attach <path/to/image> [low|medium|high]")
            raw_attach = arg.strip()
            tier_override: Optional[str] = None
            path_part = raw_attach
            maybe_parts = raw_attach.rsplit(maxsplit=1)
            if len(maybe_parts) == 2 and maybe_parts[1].lower() in ("low", "medium", "high"):
                tier_override = maybe_parts[1].lower()
                path_part = maybe_parts[0].strip()
            att = self.attach_image(path_part, detail_tier=tier_override, source_kind="file")
            idx_num = len(self.pending_attachments)
            badge = att.badge(idx_num)
            eff_vis, _ = self.get_effective_vision_state()
            hint = ""
            if not _session_is_vision_capable(self.active_model, config=self.config):
                hint = f"\nNote: active model '{self.active_model}' is text-only; switch to a vision-capable model before sending."
            elif not eff_vis:
                hint = "\nNote: Vision is currently OFF; run `/vision on` or confirm when submitting your prompt."
            return {
                "ok": True,
                "handled": True,
                "command": "/attach",
                "attachment": att.to_history_record(self.turn_count).to_dict(),
                "badge": badge,
                "pending_attachments_count": idx_num,
                "output": f"Attached {badge} ({att.orig_width}×{att.orig_height} -> {att.norm_width}×{att.norm_height}, {att.b64_bytes / 1024:.1f} KiB b64, {att.normalized_ms:.0f} ms).{hint}",
            }

        if cmd == "/detach":
            res = self.detach_image(arg or None)
            return {"handled": True, "command": "/detach", **res}

        if cmd == "/help":
            help_text = (
                "Built-in slash commands:\n"
                "  /auth [status|reset|telegram|afk]             Sign into Colab, Telegram bot, or AFK factory onboarding\n"
                "  /connect [<url>] [--token <tok>]              Connect or reconnect to a manually launched Colab HTTPS tunnel URL\n"
                "  /films [open|swap|image|voice|status|stop|modes]  Launch /films Studio GUI (Character Swap, Qwen Image, or Voice Studio)\n"
                "  /plan [<prompt>]           Switch to read-only Plan Mode (inspect & design without modifying files)\n"
                "  /build [<prompt>]          Switch to Build Mode (enable write_file, edit_file, and shell commands)\n"
                "  /model [<alias>]           Show or switch the active model across catalog models\n"
                "  /vision [status|on|off|detail <low|medium|high>]  Inspect/toggle multimodal Vision and detail tier\n"
                "  /attach <path> [tier]      Attach a local image file to the next turn (optional low/medium/high tier)\n"
                "  /detach [<index>|all]      Remove a pending image attachment (or all queued images)\n"
                "  /gpu [<tier>]              Show or switch Colab GPU/TPU tier (G4, H100, A100-80GB, A100, v6e-1, L4, T4, v5e-1)\n"
                "  /stack [<preset>|solo]     Configure Solo (x=1) or Co-Resident Multi-Model Stack (x=2..3) preset\n"
                "  /access [<mode>]           Show or switch access mode (read-only, confirm-writes, workspace-write, full-access)\n"
                "  /clear                     Save current conversation (if non-empty) and start fresh on the exact same model & GPU\n"
                "  /resume [<#|latest|title>] Open interactive named conversation picker or resume directly on active model & GPU\n"
                "  /history | /sessions       List saved human conversations in ~/.platodoom/sessions/ (--all for internal)\n"
                "  /new [<title>]             Save current conversation and start a fresh conversation\n"
                "  /rename <new_title>        Rename the current conversation\n"
                "  /delete-session <#|id>     Delete a saved conversation from disk\n"
                "  /skills                    List standalone skills in ~/.platodoom/skills/ (auto-invocable vs slash-only)\n"
                "  /<skill-name> [args]       Directly invoke any standalone skill (bypassing discovery; works for slash-only skills too)\n"
                "  /sandcastle <task|spec>    Launch a local-Mac worktree Sandcastle using the active Colab model and/or AGY models\n"
                "  /rsi <preflight|run|status|trend>  Run the AFK RSI Factory reusing the active Colab model & GPU\n"
                "  /afk <on|off|status|preflight|drain|run-once|run-spec|telegram|provider|repos|schedule|tools|setup>  Control the autonomous AFK software factory\n"
                "  /status                    Show active model, GPU tier, workflow mode, tunnel health, and context stats\n"
                "  /mcp                       List all discovered MCP servers\n"
                "  /dirs [<path>]             Show or add authorized workspace directories\n"
                "  /compact                   Compact conversation history to free context window\n"
                "  /exit                      Exit terminal REPL, releasing lease while keeping Colab GPU warm\n"
                "  /shutdown [--force]        Detach borrower lease or safely terminate owned GPU (--force overrides active borrowers)"
            )
            return {"ok": True, "handled": True, "command": "/help", "output": help_text}

        # Direct User Slash Invocation of standalone skills (`~/.platodoom/skills/`, FS-019 §2.2.3)
        # Bypasses discovery completely (<= 50 ms), preserves `?`, `-`, `_`, and allows BOTH
        # `disable-model-invocation: false` and `disable-model-invocation: true` skills.
        from platodoom.skills import (
            format_slash_skill_turn_prompt,
            read_standalone_skill,
            scan_standalone_skills,
            suggest_unknown_slash_command,
        )

        eff_skills_env = self.env if self._explicit_env else os.environ
        raw_cmd_token = parts[0]
        skill_query = raw_cmd_token[1:]
        skill_res = read_standalone_skill(
            skill_query,
            caller_mode="user",
            env=eff_skills_env,
        )
        if skill_res.get("ok"):
            prompt_to_run = format_slash_skill_turn_prompt(skill_res, user_task=arg)
            return {
                "ok": True,
                "handled": True,
                "command": raw_cmd_token,
                "skill_invocation": True,
                "skill_name": skill_res["name"],
                "skill_file": skill_res["skill_file"],
                "skill_dir": skill_res["skill_dir"],
                "disable_model_invocation": bool(skill_res.get("disable_model_invocation", False)),
                "invocation_mode": skill_res.get("invocation_mode", "auto-invocable"),
                "sibling_files": list(skill_res.get("sibling_files") or []),
                "elapsed_ms": float(skill_res.get("elapsed_ms") or 0.0),
                "follow_up_prompt": prompt_to_run,
                "custom_command_prompt": prompt_to_run,
                "display_user_prompt": cmdline,
                "output": (
                    f"Loaded standalone skill /{skill_res['name']} "
                    f"[{skill_res.get('invocation_mode', 'auto-invocable')}] "
                    f"({float(skill_res.get('elapsed_ms') or 0.0):.1f} ms)."
                ),
            }

        # Check discovered custom slash commands
        custom_cmds = self.capabilities.get("commands") or {}
        cmd_key = cmd.lstrip("/")
        if cmd_key in custom_cmds:
            cmd_meta = custom_cmds[cmd_key]
            cmd_path = Path(str(cmd_meta.get("path", "")))
            body = cmd_path.read_text(encoding="utf-8", errors="replace") if cmd_path.is_file() else str(cmd_meta.get("content", ""))
            prompt_to_run = f"{body}\n\n{arg}".strip()
            return {
                "ok": True,
                "handled": True,
                "command": cmd,
                "follow_up_prompt": prompt_to_run,
                "custom_command_prompt": prompt_to_run,
                "display_user_prompt": cmdline,
                "output": f"Loaded custom command /{cmd_key} ({cmd_meta.get('ecosystem', 'custom')}).",
            }

        scan_for_suggest = scan_standalone_skills(env=eff_skills_env)
        suggestions = suggest_unknown_slash_command(raw_cmd_token, BUILTIN_SLASH_COMMANDS, scan_for_suggest)
        suggest_hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
        err_unknown = (
            f"Unknown slash command or skill '{raw_cmd_token}'.{suggest_hint} "
            "Type `/skills` to inspect standalone skills or `/help` for built-in commands."
        )
        return {
            "ok": False,
            "handled": True,
            "command": raw_cmd_token,
            "suggestions": suggestions,
            "error": err_unknown,
            "output": err_unknown,
        }

    @staticmethod
    def _format_async_wakeup_notice(text: str, *, max_chars: int = 400) -> str:
        """Normalizes whitespace and truncates strictly on word/sentence boundaries (`ERR-20-04` #3)."""
        collapsed = " ".join(str(text or "").split()).strip()
        if not collapsed or len(collapsed) <= max_chars:
            return collapsed
        budget = max(20, int(max_chars) - 3)
        cut = collapsed[:budget]
        if len(collapsed) > budget and not collapsed[budget].isspace():
            last_space = cut.rfind(" ")
            if last_space >= budget // 2:
                cut = cut[:last_space]
        return cut.rstrip(" ,;:-") + "..."

    @staticmethod
    def _cleanup_stale_omp_session_locks(omp_session_dir: Path) -> List[str]:
        """Removes orphaned `.jsonl.lock.os` files lacking a corresponding `.jsonl` session file (`ERR-20-09` #6)."""
        removed: List[str] = []
        if not omp_session_dir.is_dir():
            return removed
        try:
            for lock_fp in omp_session_dir.glob("**/*.jsonl.lock.os"):
                if not lock_fp.is_file():
                    continue
                jsonl_name = lock_fp.name[: -len(".lock.os")]
                sibling_jsonl = lock_fp.with_name(jsonl_name)
                if not sibling_jsonl.exists():
                    try:
                        lock_fp.unlink()
                        removed.append(lock_fp.name)
                    except OSError:
                        pass
        except OSError:
            pass
        return removed

    def _build_omp_capability_addendum(
        self,
        *,
        eff_cwd: Path,
        add_dirs: Sequence[Path],
        bridged_mcp: Mapping[str, Any],
        non_interactive_approval_blocked: bool = False,
    ) -> Optional[str]:
        """Builds a concise, truthful Build-mode capability addendum for `omp --append-system-prompt`. Returns `None` in Plan/`read-only` mode."""
        if self.workflow_mode == "plan" or self.access_mode == "read-only":
            return None
        builtin_list = (
            "read, edit, write, bash, grep, glob, eval, task, wait, todo, web_search, lsp, ast_edit, debug"
        )
        srv_names = [str(s) for s in (bridged_mcp.get("server_names") or []) if str(s).strip()]
        rejected = bridged_mcp.get("rejected_servers") if isinstance(bridged_mcp.get("rejected_servers"), Mapping) else {}
        add_dir_strs = [str(Path(d).expanduser().resolve()) for d in (add_dirs or [])]
        lines = [
            "[PlatoDoom Live System Capabilities]",
            f"- Working directory (cwd): {eff_cwd}",
        ]
        if add_dir_strs:
            lines.append(f"- Additional authorized roots (--add-dir): {', '.join(add_dir_strs)}")
        lines.append(f"- Active mode: Build ({self.access_mode})")
        eff_vis_add, _ = self.get_effective_vision_state()
        if eff_vis_add:
            lines.append(
                f"- Multimodal Vision: ON (detail={self.vision_detail_tier}, active_pixel_budget={self.active_image_budget}). "
                "Local image files opened via the `read` tool return native normalized image blocks; re-reading the same image path "
                "automatically upgrades resolution to `high` (1568 px) for fine text/diagrams, and evicted earlier images can be re-read by path."
            )
        else:
            lines.append("- Multimodal Vision: OFF (text-only).")
        lines.append(f"- Built-in local system tools available: {builtin_list}")
        if srv_names:
            lines.append(f"- Bridged MCP servers available ({len(srv_names)}): {', '.join(srv_names)}")
            lines.append("- MCP & discoverable tools are mounted under `xd://` devices (`read` `xd://` to list/inspect schemas; `write` JSON args to `xd://mcp__<server>_<tool>` to invoke).")
        else:
            lines.append("- Bridged MCP servers available: none")
        if rejected:
            lines.append(f"- Skipped/unhealthy MCP entries ({len(rejected)}): {', '.join(sorted(str(k) for k in rejected.keys())[:8])}")
        lines.append(
            "You have direct live access to these local workspace files, shell/system tools, and bridged MCP tools "
            "subject to the active access mode's approval policy. Use them directly when requested."
        )
        lines.extend(
            [
                "- Tool-call schema hygiene: match exact parameter names for `bash` (`command`) vs `eval` (`language`, `code`) when switching tools.",
                "- Python `eval` async contract: runs inside an active `asyncio` loop (use top-level `await`, NEVER `asyncio.run(...)`); `await tool.mcp__*()` returns `{hasError, text, details}` without raising, so check `hasError`.",
                "- Python env & pipeline exit discipline: prefer `uv venv` / `uv pip` over bare `pip3 install` or `python3 -m venv` on PEP 668 hosts; do not mask failing commands behind `| tail` without checking exit status.",
                "- CLI flag verification: inspect `<cmd> --help` before guessing unfamiliar flags, never repeat a flag that already failed, and verify HTTP status / valid JSON before piping into `jq`.",
                "- Bounded fail-fast on rate limits / anti-bot blocks: after <= 2 consecutive HTTP 429/403/paywall/anti-bot failures, STOP retrying, NEVER execute multi-minute `sleep` loops, and report the external block concisely.",
            ]
        )
        if non_interactive_approval_blocked:
            lines.append(
                "Non-interactive execution policy: if a tool fails because approval requires an interactive UI, "
                "do NOT retry it; report the restriction concisely and finish."
            )
        return "\n".join(lines)

    def _collect_owner_registry_records(self) -> List[Dict[str, Any]]:
        """Reads candidate owner/daemon endpoint registry files for live URL/status reconciliation."""
        records: List[Dict[str, Any]] = []
        candidate_paths: List[Path] = []
        seen_paths: set[str] = set()

        def _add_path(p: Path) -> None:
            try:
                rp = str(p.expanduser().resolve())
            except Exception:
                rp = str(p)
            if rp not in seen_paths and p.is_file():
                seen_paths.add(rp)
                candidate_paths.append(p)

        for fname in ("colab_qwen_endpoint.json", "colab_endpoint.json"):
            _add_path(self.project_root / ".sandcastle" / fname)

        home_base = self.home_dir if self.home_dir is not None else Path.home()
        daemons_root = home_base / ".sandcastle" / "daemons"
        if daemons_root.is_dir():
            for slug_cand in (
                self.daemon_session_slug,
                self.owner_session_slug,
                self.session_slug,
                compute_dir_slug(self.project_root),
            ):
                if slug_cand:
                    _add_path(daemons_root / str(slug_cand) / "colab_qwen_endpoint.json")
            try:
                for ep_f in sorted(daemons_root.glob("*/colab_qwen_endpoint.json")):
                    _add_path(ep_f)
            except OSError:
                pass

        if self.owner_session_slug:
            owner_dir = self.session_dir.parent / str(self.owner_session_slug)
            for fname in ("endpoint.json", "colab_endpoint.json"):
                _add_path(owner_dir / fname)

        standby_ep = self.session_dir.parent.parent / "standby" / "endpoint.json"
        _add_path(standby_ep)

        for cp in candidate_paths:
            try:
                raw = json.loads(cp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(raw, dict):
                rec_copy = dict(raw)
                rec_copy["_registry_path"] = str(cp)
                records.append(rec_copy)
        return records

    def _recover_or_classify_endpoint(
        self,
        *,
        cancel_event: Optional[threading.Event] = None,
        wait_budget_sec: float = 35.0,
    ) -> Dict[str, Any]:
        """
        Pre-turn warm endpoint verification & 4-step deterministic recovery pipeline (FS-016 Capability 2):
          Step 1 (<= 1.5s): Check rotated lease forwarding pointer + owner/daemon registries -> atomic re-bind.
          Step 2 (<= 35s): Bounded wait (abortable via cancel_event) when recovering tunnel or switching model.
          Step 3: Warm re-discovery fallback (`discover_warm_colab_endpoints`).
          Step 4: Truthful fail-fast classification (engine_crashed, engine_unloaded, tunnel_unreachable w/ cleanup,
                  or true model_mismatch ONLY when served_models is non-empty).
        """
        cur_url = normalize_colab_endpoint_url(str(self.endpoint_url or ""))
        if not cur_url:
            return {
                "ok": False,
                "recovered": False,
                "endpoint_url": None,
                "error_code": "NO_ENDPOINT",
                "error": f"No active OpenAI-compatible serving endpoint configured for session '{self.session_slug}'.",
            }

        def _probe_url(target_url: str, *, tok: Optional[str] = None, timeout_sec: float = 5.0) -> Dict[str, Any]:
            eff_tok = tok if tok is not None else self.bearer_token
            clean_tok = None if eff_tok in (None, "", "EMPTY") else str(eff_tok)
            return probe_colab_qwen_endpoint(
                target_url,
                api_key=clean_tok,
                bearer_token=clean_tok,
                expected_model=self.active_model,
                timeout_sec=timeout_sec,
                verify_inference=False,
            )

        def _try_adopt_rotated_or_registry_candidate(orig_url: str, *, probe_timeout: float = 1.2) -> Optional[Dict[str, Any]]:
            # 1a. Lease forwarding link (fastest path after Cell 5 URL rotation)
            candidates: List[Tuple[str, Dict[str, Any]]] = []
            seen_urls: set[str] = {orig_url}
            try:
                rot_url = resolve_rotated_endpoint_url(orig_url, env=self.env)
                if rot_url and rot_url not in seen_urls:
                    seen_urls.add(rot_url)
                    candidates.append(
                        (
                            rot_url,
                            {
                                "endpoint_url": rot_url,
                                "bearer_token": self.bearer_token,
                                "gpu_tier": self.gpu_tier,
                                "owner_session_slug": self.owner_session_slug,
                                "daemon_session_slug": self.daemon_session_slug,
                            },
                        )
                    )
            except Exception:
                pass

            # 1b. Owner / daemon registries
            for rec in self._collect_owner_registry_records():
                st_low = str(rec.get("status") or "").strip().lower()
                if st_low in ("offline", "terminated", "failed"):
                    continue
                cand_url = normalize_colab_endpoint_url(str(rec.get("endpoint_url") or ""))
                if not cand_url or cand_url in seen_urls:
                    continue
                # Prefer records matching our owner/daemon slug, workspace, or model
                rec_slug = str(rec.get("session_slug") or rec.get("owner_session_slug") or "").strip()
                slug_match = bool(
                    rec_slug
                    and rec_slug in {s for s in (self.owner_session_slug, self.daemon_session_slug, self.session_slug) if s}
                )
                reg_path = str(rec.get("_registry_path") or "")
                in_project = str(self.project_root) in reg_path
                if slug_match or in_project or not self.owner_session_slug:
                    seen_urls.add(cand_url)
                    candidates.append((cand_url, rec))

            for cand_url, cand_rec in candidates:
                if cancel_event is not None and cancel_event.is_set():
                    return None
                cand_tok = resolve_serving_bearer_token(record=cand_rec)
                eff_tok = cand_tok if (cand_tok and cand_tok != "EMPTY") else self.bearer_token
                p_cand = _probe_url(cand_url, tok=eff_tok, timeout_sec=probe_timeout)
                if p_cand.get("ok"):
                    self._emit_lifecycle_notice(
                        f"[platodoom] Warm endpoint URL refreshed -> {cand_url} (model: {self.active_model})."
                    )
                    self._adopt_warm_endpoint_record(
                        {**cand_rec, "endpoint_url": cand_url, "bearer_token": eff_tok},
                        probe=p_cand,
                        save=True,
                        role=self.gpu_role or "borrower",
                        acquire=True,
                        check_vision_mismatch=False,
                    )
                    return {
                        "ok": True,
                        "recovered": True,
                        "endpoint_url": self.endpoint_url,
                        "probe": p_cand,
                        "error_code": None,
                        "error": None,
                    }
            return None

        # Fast-path: check if lease forwarding pointer ALREADY points to a rotated live URL before hitting dead URL
        try:
            immediate_rot = resolve_rotated_endpoint_url(cur_url, env=self.env)
        except Exception:
            immediate_rot = None
        if immediate_rot and immediate_rot != cur_url:
            adopted_rot = _try_adopt_rotated_or_registry_candidate(cur_url, probe_timeout=1.2)
            if adopted_rot is not None:
                return adopted_rot

        # Initial liveness probe against currently bound URL
        probe = _probe_url(cur_url, timeout_sec=5.0)
        if probe.get("ok"):
            return {
                "ok": True,
                "recovered": False,
                "endpoint_url": self.endpoint_url,
                "probe": probe,
                "error_code": None,
                "error": None,
            }

        # Step 1 (<= 1.5s): Refresh rotated lease link & owner/daemon registries
        adopted_step1 = _try_adopt_rotated_or_registry_candidate(cur_url, probe_timeout=1.2)
        if adopted_step1 is not None:
            return adopted_step1

        # Step 2 (<= 35s bounded wait): Wait when owner daemon reports provisioning/recovering OR supervisor is switching
        def _is_recovering_or_switching(pr: Mapping[str, Any]) -> bool:
            if str(pr.get("endpoint_state") or "").strip().lower() == "switching":
                return True
            for rec in self._collect_owner_registry_records():
                st_low = str(rec.get("status") or "").strip().lower()
                if st_low in ("provisioning", "recovering"):
                    dpid = rec.get("daemon_pid")
                    if dpid is None or (isinstance(dpid, int) and is_pid_alive(dpid)):
                        return True
            return False

        if _is_recovering_or_switching(probe) and wait_budget_sec > 0:
            self._emit_lifecycle_notice(
                f"[platodoom] Warm endpoint is recovering/switching; waiting up to {int(wait_budget_sec)}s..."
            )
            wait_deadline = time.monotonic() + float(wait_budget_sec)
            poll_delay = 1.0
            while time.monotonic() < wait_deadline:
                if cancel_event is not None:
                    if cancel_event.wait(timeout=min(poll_delay, max(0.05, wait_deadline - time.monotonic()))):
                        return {
                            "ok": False,
                            "recovered": False,
                            "cancelled": True,
                            "cancel_reason": str(getattr(cancel_event, "cancel_reason", None) or "esc"),
                            "endpoint_url": self.endpoint_url,
                            "error_code": "CANCELLED",
                            "error": "Turn cancelled during warm endpoint recovery wait.",
                        }
                else:
                    time.sleep(min(poll_delay, max(0.05, wait_deadline - time.monotonic())))
                adopted_wait = _try_adopt_rotated_or_registry_candidate(cur_url, probe_timeout=1.2)
                if adopted_wait is not None:
                    return adopted_wait
                probe = _probe_url(cur_url, timeout_sec=3.0)
                if probe.get("ok"):
                    return {
                        "ok": True,
                        "recovered": True,
                        "endpoint_url": self.endpoint_url,
                        "probe": probe,
                        "error_code": None,
                        "error": None,
                    }
                if not _is_recovering_or_switching(probe):
                    break
                poll_delay = min(2.0, poll_delay * 1.25)

        # Step 3: Warm re-discovery fallback when bound URL is unreachable
        ep_state = str(probe.get("endpoint_state") or "").strip().lower()
        if ep_state == "tunnel_unreachable" and not self._new_gpu:
            try:
                warm_fb = discover_warm_colab_endpoints(
                    repo_dir=self.workspace_dir,
                    target_model=("active" if not self._model_explicit else self.active_model),
                    exclude_session_slug=self.session_slug,
                    probe_timeout_sec=1.2,
                    config=self.config,
                    env=self.env,
                    allow_leased_switch=False,
                )
                fb_cand = warm_fb.get("candidate")
                fb_probe = warm_fb.get("probe")
                if (
                    warm_fb.get("match_type") == "exact_model_loaded"
                    and isinstance(fb_cand, dict)
                    and fb_cand.get("endpoint_url")
                    and normalize_colab_endpoint_url(str(fb_cand["endpoint_url"])) != cur_url
                ):
                    self._adopt_warm_endpoint_record(
                        fb_cand,
                        probe=fb_probe,
                        save=True,
                        role="borrower",
                        acquire=True,
                        check_vision_mismatch=False,
                    )
                    return {
                        "ok": True,
                        "recovered": True,
                        "endpoint_url": self.endpoint_url,
                        "probe": fb_probe,
                        "error_code": None,
                        "error": None,
                    }
            except Exception:
                pass

        # Step 4: Truthful fail-fast classification (never report "Model mismatch ... serves []")
        served = list(probe.get("served_models") or probe.get("models") or [])
        diag = str(probe.get("diagnostic_excerpt") or probe.get("error") or "").strip()

        if ep_state == "engine_crashed":
            err = (
                f"Backing inference engine crashed on {cur_url}: {diag}"
                if diag
                else f"Backing inference engine crashed on {cur_url} (0 resident models)."
            )
            return {
                "ok": False,
                "recovered": False,
                "endpoint_url": cur_url,
                "error_code": "COLAB_ENGINE_CRASHED",
                "error": err,
            }

        if ep_state == "engine_unloaded":
            err = (
                f"Colab Port-8000 supervisor on {cur_url} is alive with 0 resident models loaded"
                + (f": {diag}" if diag else ". Run `/model <alias>` to reload a model.")
            )
            return {
                "ok": False,
                "recovered": False,
                "endpoint_url": cur_url,
                "error_code": "COLAB_ENGINE_UNLOADED",
                "error": err,
            }

        if probe.get("model_mismatch") and len(served) > 0:
            err = (
                f"Model mismatch at {cur_url}: requested '{self.active_model}', "
                f"but endpoint serves {served}. Run `/model {served[0]}` or switch models."
            )
            return {
                "ok": False,
                "recovered": False,
                "endpoint_url": cur_url,
                "error_code": "MODEL_MISMATCH",
                "error": err,
            }

        if ep_state == "unauthorized" or probe.get("auth_error"):
            auth_code = int(probe.get("http_status") or probe.get("status_code") or 401)
            auth_label = "Unauthorized" if auth_code == 401 else "Forbidden"
            return {
                "ok": False,
                "recovered": False,
                "endpoint_url": cur_url,
                "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                "error": f"HTTP {auth_code} {auth_label} at {cur_url}: verify serving bearer token.",
            }

        # Tunnel / runtime permanently unreachable -> clear stale attachment cleanly
        was_manual = getattr(self, "endpoint_launch_mode", None) == "manual"
        try:
            self.release_lease()
        except Exception:
            pass
        self.endpoint_url = None
        self.endpoint_launch_mode = None
        self.ownership_mode = None
        self.gpu_role = None
        self.owner_session_slug = None
        self.owned_daemon_pid = None
        self.adopted_daemon_pid = None
        self.daemon_pid = None
        self.save_state()
        if was_manual:
            err_offline = (
                f"Manual Colab endpoint at {cur_url} is offline/unreachable "
                "(browser tab closed, runtime disconnected, or tunnel expired). "
                "Cleared stale attachment; use `/connect <url>` to attach a live endpoint "
                "or send your next message to start a new launch."
            )
        else:
            err_offline = (
                f"Warm Colab GPU runtime at {cur_url} is offline/unreachable "
                f"({diag or 'tunnel disconnected or Colab VM unassigned'}). "
                "Cleared stale warm attachment; send your next message or run `/model` to re-provision."
            )
        return {
            "ok": False,
            "recovered": False,
            "endpoint_url": None,
            "error_code": "COLAB_RUNTIME_OFFLINE",
            "error": err_offline,
        }

    def _resolve_omp_turn_policy(
        self,
        *,
        approval_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
        interactive_confirm_fn: Optional[Callable[..., Any]] = None,
    ) -> Dict[str, Any]:
        """
        Computes the authoritative native `omp` tool surface, approval mode, MCP isolation, and
        interactive RPC approval handler for the session's active workflow/access mode (Spec 009 §3.2).
        """
        is_plan = (self.workflow_mode == "plan") or (self.access_mode == "read-only")
        if is_plan:
            return {
                "tools": "read,grep,glob",
                "auto_approve": True,
                "approval_mode": None,
                "disable_mcp": True,
                "no_extensions": True,
                "approval_handler": None,
                "interactive_confirm_fn": None,
                "session_approved_tools": None,
            }

        eff_confirm_fn = interactive_confirm_fn if interactive_confirm_fn is not None else self.confirm_callback
        if self.access_mode == "full-access":
            return {
                "tools": None,
                "auto_approve": True,
                "approval_mode": None,
                "disable_mcp": False,
                "no_extensions": False,
                "approval_handler": approval_handler,
                "interactive_confirm_fn": None,
                "session_approved_tools": None,
            }

        if self.access_mode == "workspace-write":
            return {
                "tools": None,
                "auto_approve": False,
                "approval_mode": "write",
                "disable_mcp": False,
                "no_extensions": False,
                "approval_handler": approval_handler,
                "interactive_confirm_fn": None if approval_handler is not None else eff_confirm_fn,
                "session_approved_tools": sorted(self._omp_session_approved_tools),
            }

        # Default Build Mode: confirm-writes -> omp --approval-mode always-ask
        return {
            "tools": None,
            "auto_approve": False,
            "approval_mode": "always-ask",
            "disable_mcp": False,
            "no_extensions": False,
            "approval_handler": approval_handler,
            "interactive_confirm_fn": None if approval_handler is not None else eff_confirm_fn,
            "session_approved_tools": sorted(self._omp_session_approved_tools),
        }

    def run_turn(
        self,
        user_prompt: str,
        max_tool_steps: Optional[int] = None,
        interactive_confirm_fn: Optional[Callable[..., Any]] = None,
        stream_callback: Optional[Callable[[Any], None]] = None,
        reasoning_callback: Optional[Callable[[str], None]] = None,
        sampling_kwargs: Optional[Dict[str, Any]] = None,
        stream: bool = True,
        max_steps: Optional[int] = None,
        max_hops: Optional[int] = None,
        use_cache: Optional[bool] = None,
        force_refresh: bool = False,
        *,
        approval_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
        cancel_event: Optional[threading.Event] = None,
        max_time_sec: Optional[float] = None,
        display_user_prompt: Optional[str] = None,
        images: Optional[Sequence[Any]] = None,
    ) -> Dict[str, Any]:
        """
        Unconditionally executes a conversational turn through the native `omp` coding-agent harness
        (with bidirectional JSON-Lines RPC approval when interactive confirmation is active) and
        synchronizes local session persistence (`messages.json`, `session.json`, `transcript.jsonl`).
        """
        eff_display_prompt = str(display_user_prompt if display_user_prompt is not None else user_prompt or "").strip()
        if user_prompt.strip().startswith("/"):
            slash_res = self.handle_slash_command(user_prompt.strip())
            follow_up = slash_res.get("custom_command_prompt") or slash_res.get("follow_up_prompt")
            if not follow_up:
                return slash_res
            eff_display_prompt = str(slash_res.get("display_user_prompt") or eff_display_prompt)
            user_prompt = str(follow_up)

        from platodoom.catalog import VISION_CAPABLE_MODEL_ALIASES
        from platodoom.vision import (
            NormalizedImageAttachment,
            extract_message_text_for_history,
        )

        turn_attachments: List[NormalizedImageAttachment] = []
        raw_rpc_images: List[Dict[str, Any]] = []
        if images:
            if len(images) > int(self.max_images_per_turn):
                err_msg = (
                    f"Too many images in a single turn ({len(images)} > max {self.max_images_per_turn}). "
                    f"Reduce the number of images attached to this message."
                )
                return {
                    "ok": False,
                    "exit_code": 1,
                    "error": err_msg,
                    "output": err_msg,
                    "response": "",
                    "tool_events": [],
                    "files_modified": [],
                    "session_slug": self.session_slug,
                }
            if not _session_is_vision_capable(self.active_model, config=self.config):
                vision_list = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
                err_msg = (
                    f"Model '{self.active_model}' is text-only and cannot accept image attachments. "
                    f"Vision-capable catalog models: {vision_list}."
                )
                return {
                    "ok": False,
                    "exit_code": 1,
                    "error": err_msg,
                    "output": err_msg,
                    "response": "",
                    "tool_events": [],
                    "files_modified": [],
                    "session_slug": self.session_slug,
                }
            eff_vis_pre, _ = self.get_effective_vision_state()
            if not eff_vis_pre:
                err_msg = (
                    f"Vision is currently OFF (text-only) for '{self.active_model}'. "
                    f"Enable Vision with `--vision` or `/vision on` before sending images."
                )
                return {
                    "ok": False,
                    "exit_code": 1,
                    "error": err_msg,
                    "output": err_msg,
                    "response": "",
                    "tool_events": [],
                    "files_modified": [],
                    "session_slug": self.session_slug,
                }
            for item in images:
                if isinstance(item, NormalizedImageAttachment):
                    turn_attachments.append(item)
                    raw_rpc_images.append(item.to_rpc_image())
                elif isinstance(item, Mapping):
                    raw_rpc_images.append(dict(item))

        if is_placeholder_or_raw_title(self.title) and eff_display_prompt:
            self.title = derive_fallback_conversation_title(eff_display_prompt)
            if self.title_source == "default":
                self.title_source = "fallback"

        if self.endpoint_url:
            try:
                hb_res = heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
                if str(hb_res.get("status") or "").lower() == "offline":
                    l_info = inspect_endpoint_leases(self.endpoint_url, viewer_session_slug=self.session_slug, env=self.env)
                    off_reason = str(l_info.get("offline_reason") or "Endpoint was forced offline by operator.")
                    self.endpoint_url = None
                    self.gpu_role = None
                    self.owner_session_slug = None
                    self.owned_daemon_pid = None
                    self.adopted_daemon_pid = None
                    self.daemon_pid = None
                    self.save_state()
                    return {
                        "ok": False,
                        "exit_code": 1,
                        "error_code": "ENDPOINT_FORCED_OFFLINE",
                        "error": f"Attached GPU endpoint is Offline: {off_reason}",
                        "output": f"Attached GPU endpoint is Offline: {off_reason}",
                        "session_slug": self.session_slug,
                    }
            except Exception:
                pass

        eff_thinking: Optional[str] = None
        if sampling_kwargs and isinstance(sampling_kwargs, dict):
            raw_effort = sampling_kwargs.get("reasoning_effort")
            if raw_effort is not None and str(raw_effort).strip():
                eff_raw = str(raw_effort).strip().lower()
                if eff_raw in ("none", "off", "disabled", "false", "0"):
                    eff_thinking = "off"
                elif eff_raw in ("minimal", "low", "medium", "high", "xhigh", "max", "auto"):
                    eff_thinking = eff_raw
                elif eff_raw in ("on", "enabled", "true", "1"):
                    eff_thinking = "high"
            if eff_thinking is None:
                et_val: Optional[bool] = None
                if "enable_thinking" in sampling_kwargs and sampling_kwargs["enable_thinking"] is not None:
                    et_val = bool(sampling_kwargs["enable_thinking"])
                elif isinstance(sampling_kwargs.get("chat_template_kwargs"), dict):
                    ctk = sampling_kwargs["chat_template_kwargs"]
                    if "enable_thinking" in ctk and ctk["enable_thinking"] is not None:
                        et_val = bool(ctk["enable_thinking"])
                if et_val is False:
                    eff_thinking = "off"
                elif et_val is True:
                    eff_thinking = "high"

        if not self.endpoint_url:
            self.ensure_endpoint(auto_provision=not self._no_colab, headless_launch=True)
        if not self.endpoint_url:
            err_msg = f"No active OpenAI-compatible serving endpoint configured for session '{self.session_slug}'."
            self.append_transcript_event({"event": "turn_error", "error": err_msg})
            self.save_state()
            return {
                "ok": False,
                "exit_code": 1,
                "error": err_msg,
                "response": "",
                "output": "",
                "reply": "",
                "content": "",
                "reasoning_content": None,
                "reasoning": None,
                "tool_events": [],
                "files_modified": [],
                "session_slug": self.session_slug,
                "session_dir": str(self.session_dir),
            }

        from scripts.omp_qwen_adapter import (
            OmpRpcSession,
            resolve_omp_runtime_env,
            run_omp_turn as _default_run_omp_turn,
        )
        eff_run_omp_turn = run_omp_turn if callable(run_omp_turn) else _default_run_omp_turn

        eff_base_env = self.env if self._explicit_env else None
        try:
            resolve_omp_runtime_env(base_env=eff_base_env)
        except FileNotFoundError as exc:
            err_msg = str(exc)
            self.append_transcript_event({"event": "turn_error", "error": err_msg, "exit_code": 127})
            self.save_state()
            return {
                "ok": False,
                "cancelled": False,
                "exit_code": 127,
                "error": err_msg,
                "response": "",
                "output": "",
                "reply": "",
                "content": "",
                "reasoning_content": None,
                "reasoning": None,
                "tool_events": [],
                "files_modified": [],
                "session_slug": self.session_slug,
                "session_dir": str(self.session_dir),
            }

        # Pre-turn warm endpoint verification & 4-step deterministic recovery (FS-016 Capability 2)
        rec_res = self._recover_or_classify_endpoint(cancel_event=cancel_event)
        if not rec_res.get("ok"):
            err_msg = str(rec_res.get("error") or "Attached GPU endpoint is unavailable.")
            is_rec_cancelled = bool(rec_res.get("cancelled", False))
            self.append_transcript_event(
                {
                    "event": "turn_cancelled" if is_rec_cancelled else "turn_error",
                    "error": err_msg,
                    "error_code": rec_res.get("error_code"),
                }
            )
            self.save_state()
            return {
                "ok": False,
                "cancelled": is_rec_cancelled,
                "cancel_reason": rec_res.get("cancel_reason"),
                "exit_code": 130 if is_rec_cancelled else 1,
                "error_code": rec_res.get("error_code"),
                "error": err_msg,
                "response": "",
                "output": err_msg,
                "reply": "",
                "content": "",
                "reasoning_content": None,
                "reasoning": None,
                "tool_events": [],
                "files_modified": [],
                "session_slug": self.session_slug,
                "session_dir": str(self.session_dir),
            }

        verified_probe = rec_res.get("probe") if isinstance(rec_res.get("probe"), dict) else {}
        verified_model_details = verified_probe.get("model_details") if isinstance(verified_probe.get("model_details"), dict) else {}
        verified_live_rec: Optional[Dict[str, Any]] = None
        if verified_model_details:
            if self.active_model in verified_model_details:
                verified_live_rec = verified_model_details[self.active_model]
            else:
                verified_live_rec = next(iter(verified_model_details.values()), None)
        if verified_live_rec is not None:
            live_v_from_probe, _ = _extract_probe_model_vision_and_context(
                verified_probe,
                target_model=self.active_model,
            )
            if live_v_from_probe is not None and self.warm_vision_enabled is None:
                self.warm_vision_enabled = bool(live_v_from_probe)

        eff_vision_turn, _ = self.get_effective_vision_state()
        if raw_rpc_images and not eff_vision_turn:
            err_msg = (
                f"Live endpoint '{self.endpoint_url}' is running with Vision OFF (text-only) for '{self.active_model}'. "
                f"Run `/vision on` or relaunch with `--vision` before sending images."
            )
            return {
                "ok": False,
                "exit_code": 1,
                "error": err_msg,
                "output": err_msg,
                "response": "",
                "tool_events": [],
                "files_modified": [],
                "session_slug": self.session_slug,
            }

        next_turn_idx = sum(1 for m in self.messages if m.get("role") == "user") + 1
        attachment_meta_records: List[Dict[str, Any]] = []
        for att in turn_attachments:
            hrec = att.to_history_record(turn_index=next_turn_idx)
            self._vision_image_ledger.register(hrec)
            attachment_meta_records.append(hrec.to_dict())

        user_msg_entry: Dict[str, Any] = {"role": "user", "content": user_prompt}
        if attachment_meta_records:
            user_msg_entry["attachments"] = attachment_meta_records
        self.messages.append(user_msg_entry)
        self.turn_count = sum(1 for m in self.messages if m.get("role") == "user")
        transcript_user_ev: Dict[str, Any] = {"event": "user_message", "role": "user", "content": user_prompt}
        if attachment_meta_records:
            transcript_user_ev["attachments"] = attachment_meta_records
        self.append_transcript_event(transcript_user_ev)
        self.save_state()

        omp_session_dir = self.session_dir / "omp"
        _ensure_dir_0700(omp_session_dir)
        explicit_agent_dir_env = str((eff_base_env or os.environ).get("PI_CODING_AGENT_DIR") or "").strip()
        omp_agent_dir = (
            Path(explicit_agent_dir_env).expanduser().resolve()
            if explicit_agent_dir_env
            else (self.session_dir / "omp_agent")
        )
        _ensure_dir_0700(omp_agent_dir)
        has_prior_omp_session = omp_session_dir.is_dir() and any(omp_session_dir.glob("**/*.jsonl"))

        policy = self._resolve_omp_turn_policy(
            approval_handler=approval_handler,
            interactive_confirm_fn=interactive_confirm_fn,
        )

        use_persistent_rpc = (
            bool(getattr(self, "_persistent_rpc", False))
            and not bool(policy["disable_mcp"])
            and self.workflow_mode != "plan"
            and self.access_mode != "read-only"
        )
        eff_rpc_session = None
        if use_persistent_rpc:
            if self._omp_rpc_session is None:
                self._omp_rpc_session = OmpRpcSession()
            eff_rpc_session = self._omp_rpc_session
        rpc_worker_alive = eff_rpc_session is not None and eff_rpc_session.is_alive()
        if not rpc_worker_alive:
            orphan_locks = self._cleanup_stale_omp_session_locks(omp_session_dir)
            if orphan_locks:
                self.append_transcript_event(
                    {
                        "event": "omp_orphan_lock_cleaned",
                        "removed_locks": orphan_locks,
                    }
                )

        eff_prompt = user_prompt
        if not has_prior_omp_session and not rpc_worker_alive and len(self.messages) > 1:
            prior_lines = []
            prior_msgs = list(self.messages[:-1])
            p_idx = 0
            while p_idx < len(prior_msgs):
                pm = prior_msgs[p_idx]
                p_role = str(pm.get("role") or "user")
                if p_role == "user" and p_idx + 1 < len(prior_msgs):
                    nxt = prior_msgs[p_idx + 1]
                    if str(nxt.get("role") or "") == "assistant" and nxt.get("error") is True:
                        # Skip failed (user, assistant) turn pairs, but retain interrupted=True turns (FS-024 Issue #1)
                        p_idx += 2
                        continue
                if pm.get("error") is True:
                    p_idx += 1
                    continue
                p_content = extract_message_text_for_history(pm).strip()
                if pm.get("interrupted") is True and p_role == "assistant":
                    p_reas = str(pm.get("reasoning_content") or "").strip()
                    if (not p_content or p_content.startswith("[Response interrupted")) and p_reas:
                        if len(p_reas) <= 1400:
                            excerpt = p_reas
                        else:
                            excerpt = f"{p_reas[:550].rstrip()}\n...\n{p_reas[-800:].lstrip()}"
                        p_content = f"[Response interrupted by user during reasoning. Partial analysis: {excerpt}]"
                    elif not p_content:
                        p_content = "[Response interrupted by user (Esc)]"
                if p_content and p_role in ("user", "assistant"):
                    prior_lines.append(f"[{p_role}]: {p_content[:2000]}")
                p_idx += 1
            if prior_lines:
                eff_prompt = (
                    "Prior conversation context:\n"
                    + "\n".join(prior_lines[-8:])
                    + f"\n\nCurrent user request:\n{user_prompt}"
                )

        eff_cwd = (self.stateful_cwd or self.workspace_dir).resolve()
        extra_add_dirs = [
            root
            for root in (self.workspace_roots or [])
            if Path(root).expanduser().resolve() != eff_cwd and Path(root).expanduser().resolve().is_dir()
        ]

        non_interactive_approval_blocked = bool(
            not policy["auto_approve"]
            and policy["approval_handler"] is None
            and policy["interactive_confirm_fn"] is None
            and self.workflow_mode != "plan"
            and self.access_mode != "read-only"
        )
        cap_addendum: Optional[str] = None
        if not policy["disable_mcp"] and not policy["no_extensions"]:
            try:
                from platodoom.mcp_bridge import build_bridged_mcp_config
                from scripts.omp_qwen_adapter import resolve_scoped_mcp_allowlist

                scoped_allow = resolve_scoped_mcp_allowlist(eff_cwd, env=eff_base_env)
                bridged_preview = build_bridged_mcp_config(
                    eff_cwd,
                    home_dir=self.home_dir,
                    include_global=True,
                    allowed_servers=scoped_allow.get("servers") or None,
                )
            except Exception:
                bridged_preview = {"server_names": [], "rejected_servers": {}}
            cap_addendum = self._build_omp_capability_addendum(
                eff_cwd=eff_cwd,
                add_dirs=extra_add_dirs,
                bridged_mcp=bridged_preview,
                non_interactive_approval_blocked=non_interactive_approval_blocked,
            )

        from platodoom.skills import build_skill_discovery_prompt_pointer

        skill_discovery_pointer = build_skill_discovery_prompt_pointer(env=eff_base_env)
        if cap_addendum and skill_discovery_pointer:
            combined_append_prompt: Optional[str] = f"{cap_addendum}\n\n{skill_discovery_pointer}"
        else:
            combined_append_prompt = cap_addendum or skill_discovery_pointer or None

        # Export ONLY non-secret session pointers into omp's shell env (RC-3 Secret Hygiene: zero bearer tokens!)
        omp_child_env: Dict[str, str] = dict(os.environ)
        if eff_base_env:
            omp_child_env.update({str(k): str(v) for k, v in eff_base_env.items()})
        omp_child_env["PLATODOOM_ACTIVE_SESSION_DIR"] = str(self.session_dir)
        omp_child_env["PLATODOOM_ACTIVE_SESSION_SLUG"] = str(self.session_slug)
        omp_child_env["PLATODOOM_ACTIVE_MODEL"] = str(self.active_model)
        omp_child_env["PLATODOOM_ACTIVE_GPU"] = str(self.gpu_tier)

        omp_call_kwargs: Dict[str, Any] = {
            "prompt": eff_prompt,
            "cwd": eff_cwd,
            "endpoint_url": self.endpoint_url,
            "api_key": self.bearer_token or "EMPTY",
            "model_id": self.active_model,
            "context_window": self.max_model_len,
            "emit_ndjson": False,
            "event_callback": stream_callback,
            "reasoning_callback": reasoning_callback,
            "session_dir": omp_session_dir,
            "continue_session": has_prior_omp_session,
            "tools": policy["tools"],
            "thinking": eff_thinking,
            "auto_approve": bool(policy["auto_approve"]),
            "approval_mode": policy["approval_mode"],
            "approval_handler": policy["approval_handler"],
            "interactive_confirm_fn": policy["interactive_confirm_fn"],
            "session_approved_tools": policy["session_approved_tools"],
            "disable_mcp": bool(policy["disable_mcp"]),
            "agent_dir": omp_agent_dir,
            "no_skills": True,
            "no_extensions": bool(policy["no_extensions"]),
            "add_dirs": extra_add_dirs or None,
            "gpu_tier": self.gpu_tier,
            "live_model_record": verified_live_rec,
            "config": self.config,
            "verify_endpoint": False,
            "enable_completion_closeout": False,
            "max_time_sec": max_time_sec,
            "cancel_event": cancel_event,
            "base_env": omp_child_env,
            "append_system_prompt": combined_append_prompt,
            "vision": bool(eff_vision_turn),
            "images": raw_rpc_images or None,
            "image_metadata": attachment_meta_records or None,
            "vision_detail_tier": self.vision_detail_tier,
            "active_image_budget": int(self.active_image_budget),
            "image_ledger": self._vision_image_ledger,
            "active_engine": self.active_engine,
        }
        if use_persistent_rpc and eff_rpc_session is not None:
            omp_call_kwargs["persistent_rpc"] = True
            omp_call_kwargs["rpc_session"] = eff_rpc_session

        try:
            omp_sig = inspect.signature(eff_run_omp_turn)
            if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in omp_sig.parameters.values()):
                for opt_k in ("images", "image_metadata", "vision_detail_tier", "active_image_budget", "image_ledger", "active_engine", "vision"):
                    if opt_k not in omp_sig.parameters:
                        omp_call_kwargs.pop(opt_k, None)
        except (ValueError, TypeError):
            pass

        omp_res = eff_run_omp_turn(**omp_call_kwargs)

        resp_txt = str(omp_res.get("response") or "")
        reas_txt = omp_res.get("reasoning")
        reas_steps = [str(s) for s in (omp_res.get("reasoning_steps") or []) if str(s).strip()]
        async_notifs = list(omp_res.get("async_notifications") or [])
        t_events = list(omp_res.get("tool_events") or [])
        omp_files_modified = list(omp_res.get("files_modified") or [])
        omp_ok = bool(omp_res.get("ok", False))
        omp_cancelled = bool(omp_res.get("cancelled", False))
        omp_err = omp_res.get("error")
        omp_exit_code = int(omp_res.get("exit_code") or (0 if omp_ok else 1))

        for granted_tool in omp_res.get("session_approved_tools") or []:
            gt = str(granted_tool).strip()
            if gt:
                self._omp_session_approved_tools.add(gt)

        if omp_res.get("context_window"):
            self.max_model_len = int(omp_res["context_window"])

        for notif in async_notifs:
            self.append_transcript_event(
                {
                    "event": "async_job_wakeup",
                    "notification": notif,
                }
            )
            if isinstance(notif, Mapping):
                n_msg = str(
                    notif.get("text")
                    or notif.get("message")
                    or notif.get("summary")
                    or notif.get("type")
                    or ""
                ).strip()
                if n_msg:
                    formatted_notice = self._format_async_wakeup_notice(n_msg, max_chars=400)
                    self._emit_lifecycle_notice(f"[platodoom async] {formatted_notice}")

        for te in t_events:
            te_record: Dict[str, Any] = {
                "event": "tool_event",
                "tool": te.get("tool") or te.get("name"),
                "arguments": te.get("arguments"),
                "output": te.get("output"),
                "is_error": bool(te.get("is_error", False)),
            }
            if te.get("masked_error"):
                te_record["masked_error"] = True
                if te.get("masked_error_category"):
                    te_record["masked_error_category"] = te.get("masked_error_category")
            if te.get("failed_subcalls"):
                te_record["failed_subcalls"] = te.get("failed_subcalls")
            self.append_transcript_event(te_record)

        if omp_ok:
            assistant_entry: Dict[str, Any] = {"role": "assistant", "content": resp_txt}
            if reas_txt:
                assistant_entry["reasoning_content"] = reas_txt
            if reas_steps:
                assistant_entry["reasoning_steps"] = reas_steps
            self.messages.append(assistant_entry)
            self.append_transcript_event(
                {
                    "event": "assistant_message",
                    "role": "assistant",
                    "content": resp_txt,
                    "reasoning_content": reas_txt,
                    "reasoning_steps": reas_steps,
                    "files_modified": omp_files_modified,
                }
            )
        elif omp_cancelled:
            partial_txt = str(omp_res.get("partial_text") or resp_txt or "").strip()
            interrupted_content = (
                f"{partial_txt}\n\n[Interrupted by user]"
                if partial_txt
                else "[Response interrupted by user]"
            )
            cancelled_entry: Dict[str, Any] = {
                "role": "assistant",
                "content": interrupted_content,
                "interrupted": True,
            }
            if reas_txt:
                cancelled_entry["reasoning_content"] = reas_txt
            if reas_steps:
                cancelled_entry["reasoning_steps"] = reas_steps
            self.messages.append(cancelled_entry)
            self.append_transcript_event(
                {
                    "event": "turn_cancelled",
                    "cancel_reason": omp_res.get("cancel_reason"),
                    "partial_text": partial_txt,
                    "reasoning_content": reas_txt,
                    "reasoning_steps": reas_steps,
                    "error": omp_err or "omp turn cancelled",
                    "files_modified": omp_files_modified,
                }
            )
        else:
            err_summary = str(omp_err or "omp turn failed").strip()
            self.messages.append(
                {
                    "role": "assistant",
                    "content": f"[Turn failed: {err_summary}]",
                    "error": True,
                }
            )
            self.append_transcript_event(
                {
                    "event": "turn_error",
                    "error": err_summary,
                    "exit_code": omp_exit_code,
                    "files_modified": omp_files_modified,
                }
            )

        self.save_state()
        if (
            omp_ok
            and self._should_auto_name_conversation()
            and self.turn_count == 1
            and not self.title_generated
            and self.title_source not in ("model", "user")
        ):
            served_for_title = None
            if isinstance(verified_live_rec, Mapping) and verified_live_rec.get("id"):
                served_for_title = str(verified_live_rec["id"])
            self._schedule_lightweight_title_generation(
                display_user_prompt=eff_display_prompt,
                assistant_reply=resp_txt,
                served_model_id=served_for_title,
            )
        if self.endpoint_url:
            try:
                heartbeat_lease(
                    self.endpoint_url,
                    session_slug=self.session_slug,
                    model_alias=self.active_model,
                    consumer_pid=os.getpid(),
                    env=self.env,
                )
            except Exception:
                pass

        return {
            "ok": omp_ok,
            "cancelled": omp_cancelled,
            "cancel_reason": omp_res.get("cancel_reason"),
            "exit_code": omp_exit_code,
            "error": omp_err,
            "session_slug": self.session_slug,
            "session_dir": str(self.session_dir),
            "omp_session_id": omp_res.get("session_id"),
            "title": self.title,
            "reply": resp_txt,
            "response": resp_txt,
            "partial_text": omp_res.get("partial_text", resp_txt),
            "output": resp_txt,
            "content": resp_txt,
            "reasoning_content": reas_txt,
            "reasoning": reas_txt,
            "reasoning_steps": reas_steps,
            "async_notifications": async_notifs,
            "rpc_worker_reused": bool(omp_res.get("rpc_worker_reused", False)),
            "rpc_worker_pid": omp_res.get("rpc_worker_pid"),
            "tool_events": t_events,
            "files_modified": omp_files_modified,
            "steps": int(omp_res.get("steps") or max(1, len(t_events))),
            "active_model": self.active_model,
            "hf_repo_id": self.hf_repo_id,
            "gpu_tier": self.gpu_tier,
            "workflow_mode": self.workflow_mode,
            "access_mode": self.access_mode,
            "turn_count": self.turn_count,
            "message_count": len(self.messages),
            "cache_hit": False,
            "cache_hits": 0,
            "cache_misses": 1,
            "cache_stats": self.response_cache.stats(),
            "batch_meta": self.last_batch_meta,
        }


def _is_model_coresident_on_session(model_alias: str, session: Optional[PlatoSession]) -> bool:
    if session is None:
        return False
    clean = str(model_alias or "").strip().split("@", 1)[0].strip()
    if not clean:
        return False
    if clean in (getattr(session, "inactive_models", None) or []):
        return False
    if clean == session.active_model:
        return True
    if clean in (getattr(session, "resident_models", None) or []):
        return True
    stack = getattr(session, "active_stack", None)
    if isinstance(stack, dict):
        for m in stack.get("models") or []:
            if isinstance(m, dict) and str(m.get("alias") or "") == clean:
                return True
    return False


def invoke_subagent(
    role: str,
    prompt: str,
    model_alias: Optional[str] = None,
    workspace_dir: Optional[Path | str] = None,
    read_only: bool = False,
    access_mode: Optional[str] = None,
    gpu_mode: str = "shared",
    parent_session: Optional[PlatoSession] = None,
    max_turns: int = 8,
    stream: Optional[bool] = None,
    use_cache: Optional[bool] = None,
    force_refresh: bool = False,
    launch_barrier: Optional[threading.Barrier] = None,
    skill_paths: Optional[Sequence[str | Path]] = None,
) -> Dict[str, Any]:
    """
    Spawns an isolated child subagent tool loop (FR-3.1, FR-6, AC-4, Spec 867).
    - Same-GPU Co-Resident Continuous Batching: When `model_alias` is None, matches `parent_session.active_model`,
      or belongs to `parent_session.resident_models` / `parent_session.active_stack`, routes directly to
      `parent_session.endpoint_url` using `parent_session.bearer_token` (`0` extra Colab VMs spawned!).
    - Strict Plan Mode Read-Only Inheritance: When `parent_session.workflow_mode == 'plan'` or
      `parent_session.access_mode == 'read-only'`, forces `read_only=True` and `child_access='read-only'`.
    """
    raw_eff = str(model_alias or (parent_session.active_model if parent_session else "qwen-9b")).strip()
    effective_model = raw_eff.split("@", 1)[0].strip() if "@" in raw_eff else raw_eff
    target_dir = (
        Path(workspace_dir).expanduser().resolve()
        if workspace_dir
        else (parent_session.stateful_cwd if parent_session else Path.cwd().resolve())
    )
    access_ranks = {"read-only": 0, "confirm-writes": 1, "workspace-write": 2, "full-access": 3}
    parent_access = parent_session.access_mode if parent_session else "confirm-writes"
    parent_wf = getattr(parent_session, "workflow_mode", "build") if parent_session else "build"

    if parent_wf == "plan" or parent_access == "read-only":
        read_only = True

    if read_only:
        requested_access = "read-only"
    elif access_mode and str(access_mode).strip().lower() in access_ranks:
        requested_access = str(access_mode).strip().lower()
    else:
        requested_access = parent_access

    # Never escalate beyond parent_session.access_mode (FR-3.1, FR-6.3)
    if parent_session and access_ranks.get(requested_access, 1) > access_ranks.get(parent_access, 1):
        child_access = parent_access
    else:
        child_access = requested_access

    child_wf = "plan" if child_access == "read-only" else "build"

    if parent_session and effective_model in (getattr(parent_session, "inactive_models", None) or []):
        raise ValueError(
            f"Model '{effective_model}' has 0 active agents assigned (n_i = 0) and is intentionally unloaded from GPU 1 VRAM."
        )

    same_gpu_reused = True
    extra_colab_vms_spawned = 0
    gpu_mode_used = "shared"
    parent_ep = parent_session.endpoint_url if parent_session else os.environ.get("PLATODOOM_ENDPOINT_URL")
    parent_tok = parent_session.bearer_token if parent_session else os.environ.get("PLATODOOM_TUNNEL_TOKEN")

    cfg = parent_session.config if parent_session else _resolve_config()
    max_sessions = int(((cfg.get("colab") or {}).get("max_concurrent_sessions")) or 2)
    req_gpu_mode = str(gpu_mode or "shared").strip().lower()
    is_coresident = _is_model_coresident_on_session(effective_model, parent_session)

    if req_gpu_mode == "dedicated":
        active_online = [s for s in list_active_sessions() if s.get("status") == "Online"]
        active_count = max(len(active_online), 1 if (parent_session and parent_session.endpoint_url) else 0)
        if active_count >= max_sessions or max_sessions <= 1:
            gpu_mode_used = "shared_fallback"
            same_gpu_reused = True
            extra_colab_vms_spawned = 0
        else:
            gpu_mode_used = "dedicated"
            same_gpu_reused = False
            extra_colab_vms_spawned = 1
    elif parent_session and not is_coresident and effective_model != parent_session.active_model:
        vram_check = _verify_vram_compatibility(effective_model, parent_session.vram_total_gb, parent_session.config)
        if not vram_check.get("compatible", False):
            if max_sessions <= 1:
                gpu_mode_used = "shared_fallback"
                same_gpu_reused = True
                extra_colab_vms_spawned = 0
            else:
                gpu_mode_used = "dedicated"
                same_gpu_reused = False
                extra_colab_vms_spawned = 1

    child_slug = f"{parent_session.session_slug if parent_session else 'platodoom-chat-root'}-sub-{uuid.uuid4().hex[:6]}"
    child_session = PlatoSession(
        model_alias=effective_model,
        access_mode=child_access,
        workflow_mode=child_wf,
        read_only=(child_access == "read-only"),
        workspace_dir=target_dir,
        attach_slug=child_slug,
        parent_session_slug=parent_session.session_slug if parent_session else None,
        config=parent_session.config if parent_session else None,
        endpoint_url=parent_ep,
        bearer_token=parent_tok,
        gpu_tier=parent_session.gpu_tier if parent_session else "T4",
        vram_total_gb=parent_session.vram_total_gb if parent_session else 16.0,
        session_type="subagent",
        consumer_type="subagent",
        gpu_role="borrower" if (same_gpu_reused and parent_ep) else None,
        owner_session_slug=(
            (getattr(parent_session, "owner_session_slug", None) or parent_session.session_slug)
            if (same_gpu_reused and parent_session)
            else None
        ),
        env=parent_session.env if parent_session else None,
        resident_models=list(getattr(parent_session, "resident_models", None) or []) if parent_session else None,
        inactive_models=list(getattr(parent_session, "inactive_models", None) or []) if parent_session else None,
        active_stack=getattr(parent_session, "active_stack", None) if parent_session else None,
        model_agent_counts=dict(getattr(parent_session, "model_agent_counts", None) or {}) if parent_session else None,
        response_cache=getattr(parent_session, "response_cache", None) if parent_session else None,
        enable_vision=(
            parent_session.get_effective_vision_state()[0]
            if (parent_session and callable(getattr(parent_session, "get_effective_vision_state", None)))
            else (getattr(parent_session, "enable_vision", None) if parent_session else None)
        ),
        vision_detail_tier=getattr(parent_session, "vision_detail_tier", "medium") if parent_session else "medium",
        active_image_budget=getattr(parent_session, "active_image_budget", 4) if parent_session else 4,
        auto_attach_warm=False if parent_ep else None,
        no_colab=bool(getattr(parent_session, "_no_colab", False)) if parent_session else False,
    )
    if parent_session is not None and getattr(parent_session, "warm_vision_enabled", None) is not None:
        child_session.warm_vision_enabled = bool(parent_session.warm_vision_enabled)

    # Propagate RULE[user_global], LANGUAGE.md invariants, and explicit standalone SKILL.md paths
    propagated_skill_files: List[str] = []
    skill_paths_block = ""
    if skill_paths:
        from platodoom.skills import format_propagated_skill_paths_block, resolve_skill_paths

        eff_skill_env = parent_session.env if (parent_session and parent_session._explicit_env) else os.environ
        resolved_skills = resolve_skill_paths(skill_paths, env=eff_skill_env)
        propagated_skill_files = [item["skill_file"] for item in resolved_skills]
        skill_paths_block = format_propagated_skill_paths_block(resolved_skills)

    subagent_prompt_parts = [
        f"[Subagent Role: {role}]",
        "Invariants: Follow LANGUAGE.md ({errors}, {correctness}, {functionality}, {correct required outputs}, "
        "{sufficient}, {insufficient}) and RULE[user_global] (First-Principles Modeling, Root-Cause Ownership, "
        "Fail Fast, Runtime Reality Verification).",
    ]
    if skill_paths_block:
        subagent_prompt_parts.append(skill_paths_block)
    subagent_prompt_parts.append(f"Task:\n{prompt}")
    subagent_task_prompt = "\n\n".join(subagent_prompt_parts)

    eff_stream = (not same_gpu_reused) if stream is None else bool(stream)
    if launch_barrier is not None:
        try:
            launch_barrier.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            pass

    try:
        turn_res = child_session.run_turn(
            user_prompt=subagent_task_prompt,
            max_tool_steps=max_turns,
            stream=eff_stream,
            use_cache=use_cache,
            force_refresh=force_refresh,
        )
        tool_steps_count = len(turn_res.get("tool_events", []))
        turns_used_count = max(1, tool_steps_count + (1 if turn_res.get("response") else 0))
        if turns_used_count > max_turns:
            turns_used_count = max_turns
        sub_ok = bool(turn_res.get("ok", False))
        sub_err = turn_res.get("error")
        result = {
            "status": "completed" if sub_ok else "failed",
            "ok": sub_ok,
            "error": sub_err,
            "role": role,
            "subagent_slug": child_slug,
            "session_dir": str(child_session.session_dir),
            "model_used": effective_model,
            "model_alias": effective_model,
            "workflow_mode": child_wf,
            "access_mode": child_access,
            "read_only": child_access == "read-only",
            "endpoint_url": child_session.endpoint_url,
            "same_gpu_reused": same_gpu_reused,
            "gpu_mode_used": gpu_mode_used,
            "extra_colab_vms_spawned": extra_colab_vms_spawned,
            "extra_vms_spawned": extra_colab_vms_spawned,
            "summary": turn_res.get("response", "") if sub_ok else (sub_err or f"Subagent '{role}' failed"),
            "response": turn_res.get("response", ""),
            "files_modified": turn_res.get("files_modified", []),
            "skill_paths": propagated_skill_files,
            "tool_steps": tool_steps_count,
            "turns_used": turns_used_count,
            "cache_hit": bool(turn_res.get("cache_hit", False)),
            "batch_meta": turn_res.get("batch_meta"),
            "verification_results": "Verified via live omp subagent turn execution." if sub_ok else str(sub_err or "Subagent turn failed"),
        }
    except Exception as exc:
        result = {
            "status": "failed",
            "ok": False,
            "role": role,
            "subagent_slug": child_slug,
            "session_dir": str(child_session.session_dir),
            "model_used": effective_model,
            "model_alias": effective_model,
            "workflow_mode": child_wf,
            "access_mode": child_access,
            "read_only": child_access == "read-only",
            "endpoint_url": child_session.endpoint_url,
            "same_gpu_reused": same_gpu_reused,
            "gpu_mode_used": gpu_mode_used,
            "extra_colab_vms_spawned": extra_colab_vms_spawned,
            "extra_vms_spawned": extra_colab_vms_spawned,
            "summary": f"Subagent '{role}' failed: {exc}",
            "files_modified": [],
            "tool_steps": 0,
            "turns_used": 0,
            "cache_hit": False,
            "batch_meta": None,
            "verification_results": str(exc),
        }
    finally:
        try:
            child_session.release_lease()
        except Exception:
            pass

    if parent_session is not None:
        parent_session.subagent_invocations.append(result)
    return result


def invoke_parallel_subagents(
    tasks: List[Dict[str, Any]],
    parent_session: Optional[PlatoSession] = None,
    max_workers: Optional[int] = None,
    gpu_mode: str = "shared",
    stream: Optional[bool] = None,
    use_cache: Optional[bool] = None,
    force_refresh: bool = False,
) -> List[Dict[str, Any]]:
    """
    Executes multiple child subagent tool loops concurrently over the parent session's warm Colab GPU 1
    co-resident model slots and per-model continuous batching queues (`0` extra Colab VMs spawned by default,
    FR-6, AC-4, Spec 867).
    """
    if not tasks:
        return []

    worker_count = max(1, len(tasks)) if max_workers is None else max(1, min(int(max_workers), len(tasks)))
    ordered_results: List[Optional[Dict[str, Any]]] = [None] * len(tasks)
    sync_barrier = threading.Barrier(parties=worker_count) if (worker_count > 1 and worker_count == len(tasks)) else None

    def _run_idx(idx: int, spec: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        res = invoke_subagent(
            role=str(spec.get("role") or f"subagent-{idx + 1}"),
            prompt=str(spec.get("prompt") or ""),
            model_alias=spec.get("model_alias") or spec.get("model"),
            workspace_dir=spec.get("workspace_dir"),
            read_only=bool(spec.get("read_only", False)),
            access_mode=spec.get("access_mode"),
            gpu_mode=str(spec.get("gpu_mode") or gpu_mode or "shared"),
            parent_session=parent_session,
            max_turns=int(spec.get("max_turns", 8)),
            stream=spec.get("stream", stream),
            use_cache=spec.get("use_cache", use_cache),
            force_refresh=bool(spec.get("force_refresh", force_refresh)),
            launch_barrier=sync_barrier,
            skill_paths=spec.get("skill_paths"),
        )
        return idx, res

    with ThreadPoolExecutor(max_workers=worker_count) as pool:
        futures = [pool.submit(_run_idx, i, t) for i, t in enumerate(tasks)]
        for fut in as_completed(futures):
            idx, res = fut.result()
            ordered_results[idx] = res

    return [r for r in ordered_results if r is not None]


PlatodoomSession = PlatoSession
