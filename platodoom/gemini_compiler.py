"""
platodoom/gemini_compiler.py — Universal Website LLM Prompt Compiler (`gemini` + Part 1
`platodoom/llm_providers.py` Registry) & Non-Blocking Per-Job Compile Lock Helpers.

Key Architectural Invariants (FS-050 Part 7):
  - Routes website compilation through the unified provider-agnostic LLM registry
    (`platodoom/llm_providers.py`), defaulting to Direct Google Gemini when configured or
    auto-selecting any configured Lane 1 API provider (e.g., HF Inference Router via `HF_TOKEN`,
    Anthropic, OpenRouter, OpenAI, xAI, custom OpenAI-compatible URL) with ZERO arbitrary
    wall-clock compile timeouts (bounded `<= 10.0 s` TCP/TLS connect, unbounded generation read
    with active `CancellationToken` abort).
  - Gemini Thinking Bug Fixes: `_extract_text_from_genai_response()` inspects `candidates[].content.parts`
    before `.text`, strictly excludes `part.thought == True` blocks from visible JSON text, and
    never injects hardcoded low `temperature: 0.4` when thinking is active.
  - Fails fast immediately (`0` retries) on missing credentials or HTTP `401`/`402`/`403` auth/billing
    errors (`FatalGeminiAuthOrBillingError`), scrubbing ALL configured provider secrets via
    `llm_providers.scrub_secrets_text()`.
  - 100% Pure Native MiniMax-H3 Audio: rejects retired `voice_mode`, `voice_swap`, `voice_refs`,
    `voice_references`, `voices`, locked `dialogue_track`, and `<Audio N>` tokens with
    `HTTP 400 RETIRED_VOICE_MODE`; enforces per-clip `realism_lora_active` (OFF with zero `r34l1sm`
    on talking clips while preserving episode-level `realism_30step`).
  - Character Swap Website Contract: `swap_hero_30step` / `swap_turbo_8step`, `execution_mode = "full_swap"`,
    `1` `<Picture 1>`, `1` verified `<= 15.0 s` `<Video 1>`, required `target_description` mapped into
    `sam_config.target_description` (`recover_empty_frames = True`), zero `r34l1sm`.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import random
import re
import secrets
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request

from platodoom.batch_queue import (
    BatchQueueError,
    JobCancelledError,
    VALID_QUEUE_KINDS,
    _extract_index_summary_from_list_item,
    _get_job_json_cached,
    _monotonic_utc_iso,
    _normalize_and_sync_job_record,
    build_job_custom_metadata,
    enqueue_website_submission_job,
    fail_or_requeue_batch_job,
    queue_prefix_for_kind,
    transition_compiled_job_to_queued,
)
from platodoom.config import DEFAULT_USER_CONFIG_SCHEMA, load_user_config, resolve_platodoom_home
from platodoom.gcs_storage import normalize_creator_handle, normalize_creator_user_id
from platodoom.llm_providers import (
    CONNECT_TIMEOUT_SEC,
    CancellationToken,
    GEMINI_API_BASE_URL,
    LLMProviderError,
    OPENAI_COMPAT_PRESETS,
    _stdlib_http_request,
    _strip_think_tags,
    collect_configured_secrets,
    extract_reasoning_and_content,
    invoke_llm_structured_json,
    normalize_thinking_intent,
    resolve_provider,
    resolve_provider_credential,
    scrub_secrets_text,
)
from platodoom.person_ortho import FatalGeminiAuthOrBillingError, _classify_gemini_fatal_error

DEFAULT_GEMINI_COMPILER_MODEL: str = str(
    DEFAULT_USER_CONFIG_SCHEMA["batch"].get("gemini_compiler_model") or "gemini-2.5-flash"
)
WEBSITE_SWAP_MAX_DURATION_SEC: float = 15.0
GEMINI_REST_API_BASE: str = "https://generativelanguage.googleapis.com/v1beta/models"

_KNOWN_NON_THINKING_GEMINI_RE: re.Pattern[str] = re.compile(
    r"^gemini-(?:1\.0|1\.5|2\.0)(?:-|$)",
    re.IGNORECASE,
)

_SECOND_SUBJECT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"<\s*Subject\s*2\s*>", re.IGNORECASE),
    re.compile(r"\bSubject\s*2\b", re.IGNORECASE),
    re.compile(r"<\s*Picture\s*2\s*>", re.IGNORECASE),
    re.compile(
        r"\btwo\s+(?:people|knights|friends|roommates|characters|subjects|guys|men|women|players|competitors|rivals|coworkers)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bboth\s+(?:knights|subjects|people|friends|roommates|characters|players)\b", re.IGNORECASE),
    re.compile(r"\beach\s+other\b", re.IGNORECASE),
    re.compile(r"\b(?:versus|vs\.?|duel|arm[- ]wrestl|tug[- ]of[- ]war|staring\s+contest|high[- ]five)\b", re.IGNORECASE),
    re.compile(r"\b(?:co-?star|partner|second\s+person|other\s+knight|other\s+person)\b", re.IGNORECASE),
)


# ---------------------------------------------------------------------------
# Single-Key Resolution & Structured JSON Gemini API Client
# ---------------------------------------------------------------------------
def resolve_compiler_gemini_api_key(
    *,
    api_key: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[str, str]:
    """
    Resolves the single Gemini API key shared with `person_ortho` (`PLATODOOM_GEMINI_API_KEY` ->
    `GEMINI_API_KEY` -> `config.films.gemini_api_key` -> `~/.platodoom/config.json`).
    """
    if api_key is not None and str(api_key).strip():
        return str(api_key).strip(), "explicit"
    eff_env = env if env is not None else os.environ
    for env_key in ("PLATODOOM_GEMINI_API_KEY", "GEMINI_API_KEY"):
        val = str(eff_env.get(env_key) or "").strip()
        if val:
            return val, f"env:{env_key}"
    if isinstance(config, Mapping):
        films_block = config.get("films")
        if isinstance(films_block, Mapping):
            val = str(films_block.get("gemini_api_key") or "").strip()
            if val:
                return val, "config"
    loaded = load_user_config(env=dict(eff_env))
    films_loaded = loaded.get("films") if isinstance(loaded.get("films"), Mapping) else {}
    val = str(films_loaded.get("gemini_api_key") or "").strip()
    if val:
        return val, "config"
    return "", "none"


def resolve_compiler_model_id(
    *,
    model_id: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    if model_id and str(model_id).strip():
        return str(model_id).strip()
    eff_env = env if env is not None else os.environ
    env_m = str(eff_env.get("PLATODOOM_GEMINI_COMPILER_MODEL") or "").strip()
    if env_m:
        return env_m
    if isinstance(config, Mapping):
        batch_b = config.get("batch")
        if isinstance(batch_b, Mapping) and str(batch_b.get("gemini_compiler_model") or "").strip():
            return str(batch_b["gemini_compiler_model"]).strip()
        films_b = config.get("films")
        if isinstance(films_b, Mapping) and str(films_b.get("gemini_compiler_model") or "").strip():
            return str(films_b["gemini_compiler_model"]).strip()
    loaded = load_user_config(env=dict(eff_env))
    batch_loaded = loaded.get("batch") if isinstance(loaded.get("batch"), Mapping) else {}
    return str(batch_loaded.get("gemini_compiler_model") or DEFAULT_GEMINI_COMPILER_MODEL).strip()


def _sanitize_schema_for_legacy_genai(schema: Any) -> Any:
    """Strips `additionalProperties` recursively for SDK/REST paths expecting OpenAPI-subset Schema."""
    if isinstance(schema, Mapping):
        out: Dict[str, Any] = {}
        for k, v in schema.items():
            if k == "additionalProperties":
                continue
            out[str(k)] = _sanitize_schema_for_legacy_genai(v)
        return out
    if isinstance(schema, list):
        return [_sanitize_schema_for_legacy_genai(x) for x in schema]
    return schema


@dataclass(frozen=True)
class WebsiteCompilerSpec:
    """Resolved provider/model/thinking specification for Public Website prompt compilation."""

    backend: str
    provider_id: str
    preset_id: Optional[str]
    base_url: Optional[str]
    model_id: Optional[str]
    thinking: Any
    lane: str
    configured: bool
    missing_code: Optional[str] = None
    missing_message: Optional[str] = None


def _resolve_effective_gemini_temperature(
    model_id: str,
    thinking: Any,
    temperature: Optional[float],
) -> Optional[float]:
    """
    Omits `temperature` on Gemini thinking runs (including Gemini 2.5 Flash and Gemini 3+
    default thinking). Only emits an explicit caller `temperature` when thinking is
    explicitly disabled (`off`/`none`) or the target model is a known non-thinking model
    (`gemini-1.0`/`1.5`/`2.0`).
    """
    if temperature is None:
        return None
    norm_intent = normalize_thinking_intent(thinking) if thinking is not None else "default"
    clean_id = str(model_id or "").strip()
    if clean_id.startswith("models/"):
        clean_id = clean_id[len("models/") :]
    if norm_intent == "off" or bool(_KNOWN_NON_THINKING_GEMINI_RE.match(clean_id)):
        return float(temperature)
    return None


def resolve_website_compiler_spec(
    *,
    compiler_backend: Optional[str] = None,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    thinking: Any = None,
    api_key: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> WebsiteCompilerSpec:
    """
    Single source of truth resolving the Public Website LLM compiler provider, model,
    base URL, thinking intent, and credential readiness:
      1. Explicit override (`compiler_backend` arg -> `PLATODOOM_WEB_COMPILER_BACKEND` ->
         `config["web_api"]["compiler_backend"]` -> `config["compiler_backend"]`) resolves
         via `llm_providers.resolve_provider(...)` (supports any Lane 1 API, `"auto"`, or CLI).
      2. Injected `genai_client_fn` test hook (without an explicit non-Gemini override) resolves
         to Direct Gemini (`configured=True`).
      3. Default server auto-selection (headless public server):
         a. Direct Gemini when a Gemini API key is configured;
         b. Else highest-priority configured Lane 1 API (`hf_router` via `HF_TOKEN`, `anthropic`,
            `openrouter`, `openai`, `xai`, or configured custom `openai_compat` `base_url`) —
            never silently invoking local interactive Lane 2 CLIs on a public server;
         c. Else fails fast (`configured=False`, `missing_code="GEMINI_API_KEY_MISSING"`).
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    web_cfg = (
        config.get("web_api")
        if (isinstance(config, Mapping) and isinstance(config.get("web_api"), Mapping))
        else {}
    )
    loaded_cfg: Optional[Dict[str, Any]] = None

    def _get_loaded_cfg() -> Dict[str, Any]:
        nonlocal loaded_cfg
        if loaded_cfg is None:
            loaded_cfg = load_user_config(env=eff_env)
        return loaded_cfg

    explicit_backend = str(
        compiler_backend
        or eff_env.get("PLATODOOM_WEB_COMPILER_BACKEND")
        or web_cfg.get("compiler_backend")
        or (config.get("compiler_backend") if isinstance(config, Mapping) else "")
        or ""
    ).strip()
    if not explicit_backend:
        disk_web_cfg = _get_loaded_cfg().get("web_api")
        if isinstance(disk_web_cfg, Mapping) and str(disk_web_cfg.get("compiler_backend") or "").strip():
            explicit_backend = str(disk_web_cfg.get("compiler_backend") or "").strip()

    eff_preset = (
        str(
            preset
            or eff_env.get("PLATODOOM_WEB_COMPILER_PRESET")
            or web_cfg.get("compiler_preset")
            or ""
        ).strip()
        or None
    )
    eff_base_url = (
        str(
            base_url
            or eff_env.get("PLATODOOM_WEB_COMPILER_BASE_URL")
            or web_cfg.get("compiler_base_url")
            or ""
        ).strip()
        or None
    )
    eff_model = (
        str(
            model_id
            or eff_env.get("PLATODOOM_WEB_COMPILER_MODEL")
            or web_cfg.get("compiler_model")
            or ""
        ).strip()
        or None
    )
    eff_thinking = (
        thinking
        if thinking is not None
        else (
            str(
                eff_env.get("PLATODOOM_WEB_COMPILER_THINKING")
                or web_cfg.get("compiler_thinking")
                or ""
            ).strip()
            or None
        )
    )

    if explicit_backend:
        try:
            resolved = resolve_provider(
                explicit_backend,
                preset=eff_preset,
                base_url=eff_base_url,
                model_id=eff_model,
                config=config,
                env=eff_env,
            )
        except LLMProviderError as exc:
            return WebsiteCompilerSpec(
                backend=explicit_backend,
                provider_id=str(exc.provider_id or "auto"),
                preset_id=eff_preset,
                base_url=eff_base_url,
                model_id=eff_model,
                thinking=eff_thinking,
                lane="api",
                configured=False,
                missing_code=str(exc.code or "NO_LLM_COMPILER_CONFIGURED"),
                missing_message=str(exc.message or "No LLM compiler provider is configured."),
            )

        out_base_url = eff_base_url or resolved.base_url
        out_model = eff_model or resolved.model_id
        if resolved.provider_id == "gemini":
            out_base_url = out_base_url or GEMINI_REST_API_BASE
            out_model = resolve_compiler_model_id(model_id=out_model, config=config, env=eff_env)

        out_thinking = eff_thinking if eff_thinking is not None else resolved.default_thinking

        if resolved.provider_id == "gemini" and genai_client_fn is not None:
            return WebsiteCompilerSpec(
                backend=resolved.provider_id,
                provider_id=resolved.provider_id,
                preset_id=resolved.preset_id,
                base_url=out_base_url,
                model_id=out_model,
                thinking=out_thinking,
                lane=resolved.lane,
                configured=True,
            )

        if resolved.lane == "api":
            requires_key = resolved.provider_id in ("hf_router", "anthropic", "gemini") or (
                resolved.provider_id == "openai_compat"
                and bool(OPENAI_COMPAT_PRESETS.get(resolved.preset_id or "custom", {}).get("requires_api_key"))
            )
            if resolved.provider_id == "gemini":
                key_val, _ = resolve_compiler_gemini_api_key(api_key=api_key, config=config, env=eff_env)
            else:
                key_val_opt, _ = resolve_provider_credential(
                    resolved.provider_id,
                    preset_id=resolved.preset_id,
                    explicit_api_key=api_key,
                    config=config,
                    env=eff_env,
                )
                key_val = str(key_val_opt or "")
            if requires_key and not key_val:
                if resolved.provider_id == "gemini":
                    return WebsiteCompilerSpec(
                        backend="gemini",
                        provider_id="gemini",
                        preset_id=None,
                        base_url=out_base_url,
                        model_id=out_model,
                        thinking=out_thinking,
                        lane="api",
                        configured=False,
                        missing_code="GEMINI_API_KEY_MISSING",
                        missing_message=(
                            "Gemini API key is not configured on the SSH Server Mac. "
                            "Set PLATODOOM_GEMINI_API_KEY / GEMINI_API_KEY (or configure HF_TOKEN / "
                            "PLATODOOM_WEB_COMPILER_BACKEND) before accepting public renders."
                        ),
                    )
                return WebsiteCompilerSpec(
                    backend=resolved.backend_alias or resolved.provider_id,
                    provider_id=resolved.provider_id,
                    preset_id=resolved.preset_id,
                    base_url=out_base_url,
                    model_id=out_model,
                    thinking=out_thinking,
                    lane="api",
                    configured=False,
                    missing_code="NO_LLM_COMPILER_CONFIGURED",
                    missing_message=(
                        f"Missing API credential for configured website compiler backend "
                        f"'{resolved.provider_id}' (preset={resolved.preset_id})."
                    ),
                )
            return WebsiteCompilerSpec(
                backend=resolved.backend_alias or resolved.provider_id,
                provider_id=resolved.provider_id,
                preset_id=resolved.preset_id,
                base_url=out_base_url,
                model_id=out_model,
                thinking=out_thinking,
                lane="api",
                configured=True,
            )

        # Explicit Lane 2 CLI backend
        cli_ready = bool(resolved.executable_path)
        return WebsiteCompilerSpec(
            backend=resolved.backend_alias or resolved.provider_id,
            provider_id=resolved.provider_id,
            preset_id=None,
            base_url=None,
            model_id=out_model,
            thinking=out_thinking,
            lane="cli",
            configured=cli_ready,
            missing_code=None if cli_ready else "NO_LLM_COMPILER_CONFIGURED",
            missing_message=None if cli_ready else f"Configured CLI compiler '{resolved.provider_id}' was not found on PATH.",
        )

    # No explicit override: injected genai_client_fn test hook resolves directly to Gemini
    if genai_client_fn is not None:
        return WebsiteCompilerSpec(
            backend="gemini",
            provider_id="gemini",
            preset_id=None,
            base_url=eff_base_url or GEMINI_REST_API_BASE,
            model_id=resolve_compiler_model_id(model_id=eff_model, config=config, env=eff_env),
            thinking=eff_thinking,
            lane="api",
            configured=True,
        )

    # Default headless server priority: Direct Gemini first, then configured Lane 1 API providers
    gem_key, _ = resolve_compiler_gemini_api_key(api_key=api_key, config=config, env=eff_env)
    if gem_key:
        return WebsiteCompilerSpec(
            backend="gemini",
            provider_id="gemini",
            preset_id=None,
            base_url=eff_base_url or GEMINI_REST_API_BASE,
            model_id=resolve_compiler_model_id(model_id=eff_model, config=config, env=eff_env),
            thinking=eff_thinking,
            lane="api",
            configured=True,
        )

    for candidate_backend, candidate_provider, candidate_preset in (
        ("hf_router", "hf_router", None),
        ("anthropic", "anthropic", None),
        ("openrouter", "openai_compat", "openrouter"),
        ("openai", "openai_compat", "openai"),
        ("xai", "openai_compat", "xai"),
    ):
        cred, _ = resolve_provider_credential(
            candidate_provider,
            preset_id=candidate_preset,
            config=config,
            env=eff_env,
        )
        if cred:
            resolved = resolve_provider(
                candidate_backend,
                preset=candidate_preset,
                base_url=eff_base_url,
                model_id=eff_model,
                config=config,
                env=eff_env,
            )
            return WebsiteCompilerSpec(
                backend=resolved.backend_alias or resolved.provider_id,
                provider_id=resolved.provider_id,
                preset_id=resolved.preset_id,
                base_url=eff_base_url or resolved.base_url,
                model_id=eff_model or resolved.model_id,
                thinking=eff_thinking if eff_thinking is not None else resolved.default_thinking,
                lane="api",
                configured=True,
            )

    # Configured custom OpenAI-compatible base URL (no key required)
    merged_cfg = dict(_get_loaded_cfg())
    if isinstance(config, Mapping):
        merged_cfg.update(config)
    providers_cfg = (
        merged_cfg.get("llm_providers", {}).get("providers", {})
        if isinstance(merged_cfg.get("llm_providers"), Mapping)
        else {}
    )
    custom_url = eff_base_url or ""
    custom_model = eff_model
    custom_preset = eff_preset or "custom"
    if not custom_url and isinstance(providers_cfg, Mapping):
        for slot_name in ("custom", "openai_compat"):
            slot = providers_cfg.get(slot_name)
            if isinstance(slot, Mapping) and str(slot.get("base_url") or "").strip():
                custom_url = str(slot.get("base_url") or "").strip()
                custom_model = custom_model or (str(slot.get("model_id") or "").strip() or None)
                custom_preset = str(slot.get("preset") or custom_preset or "custom").strip() or "custom"
                break
    if custom_url:
        resolved = resolve_provider(
            "openai_compat",
            preset=custom_preset,
            base_url=custom_url,
            model_id=custom_model,
            config=config,
            env=eff_env,
        )
        return WebsiteCompilerSpec(
            backend=resolved.backend_alias or resolved.provider_id,
            provider_id=resolved.provider_id,
            preset_id=resolved.preset_id,
            base_url=resolved.base_url,
            model_id=resolved.model_id,
            thinking=eff_thinking if eff_thinking is not None else resolved.default_thinking,
            lane="api",
            configured=True,
        )

    return WebsiteCompilerSpec(
        backend="gemini",
        provider_id="gemini",
        preset_id=None,
        base_url=eff_base_url or GEMINI_REST_API_BASE,
        model_id=resolve_compiler_model_id(model_id=eff_model, config=config, env=eff_env),
        thinking=eff_thinking,
        lane="api",
        configured=False,
        missing_code="GEMINI_API_KEY_MISSING",
        missing_message=(
            "Gemini API key is not configured on the SSH Server Mac (and no fallback Lane 1 LLM API "
            "credential such as HF_TOKEN / ANTHROPIC_API_KEY / OPENAI_API_KEY is configured). "
            "Set PLATODOOM_GEMINI_API_KEY / GEMINI_API_KEY, HF_TOKEN, or PLATODOOM_WEB_COMPILER_BACKEND."
        ),
    )


def _extract_text_from_genai_response(resp: Any) -> str:
    """
    Extracts strictly visible text from a Gemini REST dict or `google-genai` SDK response:
      - Inspects `candidates[].content.parts` BEFORE falling back to `.text` (preventing
        SDK `.text` contamination from thought parts).
      - Strictly excludes every part where `part.thought is True` (both dict & SDK object).
      - Strips fallback `<think>...</think>` tags and fails fast with
        `COMPLETION_TRUNCATED_LENGTH` when `finishReason` is `MAX_TOKENS`/`LENGTH` with empty
        visible output.
    """
    if isinstance(resp, str):
        visible, _ = _strip_think_tags(resp)
        return visible

    if isinstance(resp, Mapping):
        if ("candidates" in resp and isinstance(resp["candidates"], list)) or "error" in resp:
            extracted = extract_reasoning_and_content(
                resp,
                provider_kind="gemini",
                provider_id="gemini",
            )
            return extracted.content
        return json.dumps(resp, ensure_ascii=False)

    # SDK GenerateContentResponse object: normalize `candidates` BEFORE reading `.text`
    raw_cands = getattr(resp, "candidates", None)
    if raw_cands:
        norm_cands: List[Dict[str, Any]] = []
        for cand in raw_cands:
            if isinstance(cand, Mapping):
                norm_cands.append(dict(cand))
                continue
            content = getattr(cand, "content", None)
            raw_parts = getattr(content, "parts", None) or []
            norm_parts: List[Dict[str, Any]] = []
            for p in raw_parts:
                if isinstance(p, Mapping):
                    norm_parts.append(dict(p))
                    continue
                p_dict: Dict[str, Any] = {}
                if getattr(p, "thought", False) is True:
                    p_dict["thought"] = True
                p_text = getattr(p, "text", None)
                if p_text is not None:
                    p_dict["text"] = str(p_text)
                sig = getattr(p, "thought_signature", None) or getattr(p, "thoughtSignature", None)
                if sig is not None:
                    p_dict["thoughtSignature"] = sig
                norm_parts.append(p_dict)
            finish = getattr(cand, "finish_reason", None)
            if finish is None:
                finish = getattr(cand, "finishReason", None)
            if finish is not None:
                if hasattr(finish, "name"):
                    finish = finish.name
                else:
                    finish_str = str(finish)
                    if "." in finish_str:
                        finish_str = finish_str.rsplit(".", 1)[-1]
                    finish = finish_str
            cand_dict: Dict[str, Any] = {"content": {"parts": norm_parts}}
            if finish is not None:
                cand_dict["finishReason"] = str(finish)
            norm_cands.append(cand_dict)

        extracted = extract_reasoning_and_content(
            {"candidates": norm_cands},
            provider_kind="gemini",
            provider_id="gemini",
        )
        return extracted.content

    direct_txt = getattr(resp, "text", None)
    if isinstance(direct_txt, str) and direct_txt.strip():
        visible, _ = _strip_think_tags(direct_txt)
        return visible
    return ""


def _call_gemini_rest_fallback(
    *,
    api_key: str,
    model_id: str,
    system_prompt: str,
    user_prompt: str,
    response_schema: Mapping[str, Any],
    timeout_sec: Optional[float] = None,
    temperature: Optional[float] = None,
    thinking: Any = None,
    cancel_token: Optional[CancellationToken] = None,
) -> str:
    """
    Pure-stdlib Gemini REST helper with bounded TCP/TLS connect (`<= 10.0 s`), unbounded
    LLM generation read timeout (`None`), zero hardcoded low `temperature: 0.4`, and strict
    `part.thought == True` filtering.
    """
    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary LLM compile timeouts)
    url = f"{GEMINI_REST_API_BASE.rstrip('/')}/{urllib.parse.quote(model_id, safe='')}:generateContent"
    gen_cfg: Dict[str, Any] = {
        "responseMimeType": "application/json",
        "responseJsonSchema": dict(response_schema),
    }
    eff_temp = _resolve_effective_gemini_temperature(model_id, thinking, temperature)
    if eff_temp is not None:
        gen_cfg["temperature"] = eff_temp

    body_obj: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": gen_cfg,
    }
    if system_prompt.strip():
        body_obj["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    extra_secrets = (api_key,) if api_key else ()
    status, _, parsed_env = _stdlib_http_request(
        "POST",
        url,
        headers={
            "Content-Type": "application/json; charset=UTF-8",
            "x-goog-api-key": api_key,
        },
        json_body=body_obj,
        connect_timeout_sec=CONNECT_TIMEOUT_SEC,
        read_timeout_sec=None,
        cancel_token=cancel_token,
        provider_id="gemini",
        model_id=model_id,
        provider_kind="gemini",
        extra_secrets=extra_secrets,
    )
    if status >= 400:
        err_text = scrub_secrets_text(
            json.dumps(parsed_env, ensure_ascii=False) if isinstance(parsed_env, Mapping) else str(parsed_env),
            extra_secrets=extra_secrets,
        )
        wrapped = RuntimeError(f"Gemini API HTTP {status}: {err_text[:600]}")
        setattr(wrapped, "status_code", int(status))
        raise wrapped
    return _extract_text_from_genai_response(parsed_env if isinstance(parsed_env, Mapping) else {})


def _map_llm_provider_error_for_gemini(
    exc: LLMProviderError,
    *,
    extra_secrets: Sequence[str] = (),
) -> Exception:
    from platodoom.films import FilmsError

    scrubbed = scrub_secrets_text(exc.message or str(exc), extra_secrets=extra_secrets)
    status = int(exc.status_code or 502)
    code = str(exc.code or "GEMINI_COMPILE_FAILED")
    if status in (401, 402, 403) or code == "PROVIDER_AUTH_ERROR":
        f_code = (
            "GEMINI_BILLING_OR_QUOTA_EXCEEDED"
            if status == 402
            else ("GEMINI_AUTH_FAILED" if status == 401 else "GEMINI_PERMISSION_DENIED")
        )
        return FatalGeminiAuthOrBillingError(scrubbed, status_code=status if status in (401, 402, 403) else 401, code=f_code)
    return FilmsError(code, scrubbed, status_code=status, details=dict(exc.details or {}))


def invoke_gemini_structured_json(
    *,
    system_prompt: str,
    user_prompt: str,
    response_schema: Mapping[str, Any],
    api_key: Optional[str] = None,
    model_id: Optional[str] = None,
    timeout_sec: Optional[float] = None,
    thinking: Any = None,
    temperature: Optional[float] = None,
    cancel_token: Optional[CancellationToken] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Tuple[int, Dict[str, str], Any]]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    """
    Compiles a structured JSON prompt via Direct Google Gemini routed through the Part 1
    universal provider layer (`platodoom/llm_providers.py`):
      - Zero arbitrary wall-clock compile timeouts (`timeout_sec` deprecated no-op; bounded
        `<= 10.0 s` TCP/TLS connect, unbounded LLM generation read + active `CancellationToken`).
      - Strictly excludes `part.thought == True` from visible JSON output and omits hardcoded
        low `temperature: 0.4` whenever thinking is active.
      - Fails fast (`0` retries) on missing credentials, HTTP `401`/`402`/`403` auth/billing
        (`FatalGeminiAuthOrBillingError`), `UNSUPPORTED_THINKING_EFFORT`,
        `THINKING_PARAM_REJECTED_BY_PROVIDER`, `COMPLETION_TRUNCATED_LENGTH`, and `LLM_CANCELLED`.
    """
    from platodoom.episode_compiler import _extract_json_object_from_text
    from platodoom.films import FilmsError

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary LLM compile timeouts)
    t0 = time.perf_counter()
    resolved_model = resolve_compiler_model_id(model_id=model_id, config=config, env=env)
    resolved_key, _ = resolve_compiler_gemini_api_key(api_key=api_key, config=config, env=env)
    extra_secrets = collect_configured_secrets(
        config=config,
        env=env,
        extra_secrets=(resolved_key,) if resolved_key else (),
    )
    eff_temp = _resolve_effective_gemini_temperature(resolved_model, thinking, temperature)

    if not resolved_key and genai_client_fn is None:
        raise FatalGeminiAuthOrBillingError(
            "Gemini API key is not configured for SSH Server Mac prompt compilation. "
            "Set PLATODOOM_GEMINI_API_KEY / GEMINI_API_KEY or configure films.gemini_api_key in ~/.platodoom/config.json.",
            status_code=401,
            code="GEMINI_KEY_MISSING",
        )

    max_attempts = 2
    last_err: Optional[BaseException] = None

    for attempt in range(1, max_attempts + 1):
        if cancel_token is not None:
            try:
                cancel_token.raise_if_cancelled(provider_id="gemini", model_id=resolved_model)
            except LLMProviderError as c_exc:
                raise _map_llm_provider_error_for_gemini(c_exc, extra_secrets=extra_secrets) from c_exc

        try:
            if genai_client_fn is not None:
                injected = genai_client_fn(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_schema=dict(response_schema),
                    model_id=resolved_model,
                    api_key=resolved_key,
                    timeout_sec=None,
                )
                if hasattr(injected, "models") and hasattr(injected.models, "generate_content"):
                    sdk_cfg: Dict[str, Any] = {
                        "system_instruction": system_prompt,
                        "response_mime_type": "application/json",
                        "response_json_schema": dict(response_schema),
                    }
                    if eff_temp is not None:
                        sdk_cfg["temperature"] = eff_temp
                    resp = injected.models.generate_content(
                        model=resolved_model,
                        contents=user_prompt,
                        config=sdk_cfg,
                    )
                    raw_text = _extract_text_from_genai_response(resp)
                    parsed = _extract_json_object_from_text(raw_text)
                elif isinstance(injected, dict) and "candidates" not in injected and "error" not in injected:
                    parsed = copy.deepcopy(injected)
                else:
                    raw_text = _extract_text_from_genai_response(injected)
                    parsed = _extract_json_object_from_text(raw_text)
            else:
                llm_res = invoke_llm_structured_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_schema=dict(response_schema),
                    backend="gemini",
                    base_url=GEMINI_REST_API_BASE,
                    model_id=resolved_model,
                    api_key=resolved_key,
                    thinking=thinking,
                    temperature=eff_temp,
                    cancel_token=cancel_token,
                    config=config,
                    env=env,
                    transport_fn=transport_fn,
                )
                parsed = (
                    dict(llm_res.parsed_json)
                    if isinstance(llm_res.parsed_json, Mapping)
                    else _extract_json_object_from_text(llm_res.content)
                )

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return parsed, elapsed_ms

        except FatalGeminiAuthOrBillingError:
            raise
        except LLMProviderError as llm_exc:
            last_err = llm_exc
            if llm_exc.retryable and attempt < max_attempts and (cancel_token is None or not cancel_token.is_cancelled()):
                time.sleep(0.5)
                continue
            raise _map_llm_provider_error_for_gemini(llm_exc, extra_secrets=extra_secrets) from llm_exc
        except Exception as exc:
            last_err = exc
            fatal_info = _classify_gemini_fatal_error(exc)
            if fatal_info is not None:
                f_status, f_code = fatal_info
                scrubbed = scrub_secrets_text(str(exc), extra_secrets=extra_secrets)
                raise FatalGeminiAuthOrBillingError(
                    f"Gemini API rejected prompt compilation (HTTP {f_status} {f_code}): {scrubbed}",
                    status_code=f_status,
                    code=f_code,
                ) from exc

            msg_low = str(exc).lower()
            code_val = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            is_transient = code_val in (429, 500, 502, 503, 504) or any(
                tok in msg_low
                for tok in ("429", "503", "502", "504", "temporarily", "unavailable", "rate limit")
            )
            if is_transient and attempt < max_attempts and (cancel_token is None or not cancel_token.is_cancelled()):
                time.sleep(0.5)
                continue

            if isinstance(exc, FilmsError):
                raise
            scrubbed = scrub_secrets_text(str(exc), extra_secrets=extra_secrets)
            raise FilmsError(
                "GEMINI_COMPILE_FAILED",
                f"Gemini API prompt compilation failed on model '{resolved_model}': {scrubbed}",
                status_code=502,
            ) from exc

    raise RuntimeError(f"Gemini prompt compilation exhausted attempts: {scrub_secrets_text(str(last_err), extra_secrets=extra_secrets)}")


# ---------------------------------------------------------------------------
# Pre-Made Channel Auto-Seed & Co-Star Fill (`select_website_auto_seed_and_costar`)
# ---------------------------------------------------------------------------
def _seed_requires_second_subject(seed: Mapping[str, Any]) -> bool:
    for count_key in ("min_subjects", "subject_count", "required_subjects", "min_people"):
        val = seed.get(count_key)
        if val is not None:
            try:
                if int(val) >= 2:
                    return True
            except (TypeError, ValueError):
                pass
    text = f"{seed.get('title') or ''} {seed.get('text') or ''}".strip()
    if not text:
        return False
    return any(pat.search(text) is not None for pat in _SECOND_SUBJECT_PATTERNS)


def _is_person_visual_ref(ref: Mapping[str, Any]) -> bool:
    kind = str(ref.get("kind") or "").strip().lower()
    cat = str(ref.get("category") or "").strip().lower()
    obj = str(ref.get("object_path") or ref.get("gcs_uri") or "").lower()
    if (
        kind in ("weapon", "prop", "vehicle", "set", "scene", "style")
        or cat in ("assets", "sets", "scenes", "styles")
        or "/scenes/" in obj
        or obj.startswith("refs/scenes/")
        or "/sets/" in obj
    ):
        return False
    if kind == "person" or cat == "people" or "/people/" in obj or obj.startswith("refs/people/"):
        return True
    # Website uploaded visitor ortho portraits default to person references unless tagged as asset/set
    return kind == "" and cat == ""


def select_website_auto_seed_and_costar(
    store: Any,
    channel_id: str,
    *,
    attached_visual_refs: Sequence[Mapping[str, Any]],
    channel_manifest: Mapping[str, Any],
    rng_seed: Optional[int] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Spec 004 §3.1 Pre-Made Channel Auto-Seed & Co-Star Fill:
      1. Deterministically draws an enabled scenario from the channel's Seed Bank.
      2. If the drawn seed requires a second subject (`Subject 2`) while the visitor attached
         only `1` person reference (and total visual refs `< 9`), automatically fills a co-star
         from the channel's eligible shared `refs/people/` library (excluding `excluded_subject_ids`
         and the already-attached person).
    """
    from platodoom.channels import (
        KNIGHTCORE_CHANNEL_ID,
        draw_random_seed,
        get_channel_preferences,
        get_default_knightcore_seed_bank,
        validate_channel_id,
    )

    cid = validate_channel_id(channel_id)
    rng = random.Random(rng_seed) if rng_seed is not None else None

    seed_bank = channel_manifest.get("seed_bank")
    if not isinstance(seed_bank, list) or not seed_bank:
        prefs = get_channel_preferences(cid)
        seed_bank = prefs.get("seed_bank") if isinstance(prefs.get("seed_bank"), list) else []
    if not seed_bank and cid == KNIGHTCORE_CHANNEL_ID:
        seed_bank = get_default_knightcore_seed_bank()

    last_seed_id = str(channel_manifest.get("last_random_seed_id") or "").strip() or None
    drawn_bundle = draw_random_seed(seed_bank or [], last_seed_id=last_seed_id, rng=rng)
    chosen_seed = copy.deepcopy(dict(drawn_bundle["seed"]))

    updated_refs: List[Dict[str, Any]] = [copy.deepcopy(dict(r)) for r in (attached_visual_refs or []) if isinstance(r, Mapping)]
    person_refs = [r for r in updated_refs if _is_person_visual_ref(r)]

    if _seed_requires_second_subject(chosen_seed) and len(person_refs) == 1 and len(updated_refs) < 9:
        excluded_ids = {
            str(x).strip().lower()
            for x in (channel_manifest.get("excluded_subject_ids") or [])
            if str(x).strip()
        }
        attached_paths_and_ids: set[str] = set()
        for r in person_refs:
            for k in ("object_path", "id", "name", "drive_name"):
                v = str(r.get(k) or "").strip().lower()
                if v:
                    attached_paths_and_ids.add(v)
                    attached_paths_and_ids.add(os.path.basename(v))

        people_pool: List[Dict[str, Any]] = []
        if hasattr(store, "list_reference_files"):
            refs_listing = store.list_reference_files(
                include_videos=False,
                include_voices=False,
                include_asset_subfolders=False,
            )
            people_pool = list(((refs_listing.get("categories") or {}).get("people")) or [])
        else:
            gcs = store._gcs()
            for meta in (gcs.list_objects("refs/people/", max_results=500).get("items") or []):
                obj_p = str(meta.get("object_path") or "")
                nm = str(meta.get("name") or os.path.basename(obj_p))
                if nm.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    people_pool.append(
                        {
                            "id": str(meta.get("id") or obj_p),
                            "name": nm,
                            "object_path": obj_p,
                            "gcs_uri": meta.get("gcs_uri") or f"gs://{gcs.bucket}/{obj_p}",
                            "kind": "person",
                            "category": "people",
                            "size_bytes": int(meta.get("size_bytes") or meta.get("size") or 0),
                        }
                    )

        eligible_costars: List[Dict[str, Any]] = []
        for cand in people_pool:
            if not isinstance(cand, Mapping):
                continue
            c_obj = str(cand.get("object_path") or "").strip().lower()
            c_id = str(cand.get("id") or "").strip().lower()
            c_name = str(cand.get("name") or os.path.basename(c_obj)).strip().lower()
            c_stem = os.path.splitext(c_name)[0]
            if any(tok and tok in excluded_ids for tok in (c_obj, c_id, c_name, c_stem)):
                continue
            if any(tok and tok in attached_paths_and_ids for tok in (c_obj, c_id, c_name)):
                continue
            eligible_costars.append(copy.deepcopy(dict(cand)))

        if eligible_costars:
            eligible_costars.sort(key=lambda item: str(item.get("object_path") or item.get("name") or ""))
            picked = rng.choice(eligible_costars) if rng is not None else secrets.choice(eligible_costars)
            costar_ref: Dict[str, Any] = {
                "kind": "person",
                "category": "people",
                "label": str(picked.get("label") or os.path.splitext(str(picked.get("name") or "Subject 2"))[0]),
                "id": str(picked.get("id") or picked.get("object_path") or ""),
                "name": str(picked.get("name") or os.path.basename(str(picked.get("object_path") or ""))),
                "object_path": str(picked.get("object_path") or ""),
                "gcs_uri": picked.get("gcs_uri"),
                "size_bytes": int(picked.get("size_bytes") or 0),
                "auto_filled_costar": True,
            }
            # Insert Subject 2 right after Subject 1 so <Subject 1> is visitor & <Subject 2> is co-star
            first_person_idx = next(i for i, r in enumerate(updated_refs) if _is_person_visual_ref(r))
            updated_refs.insert(first_person_idx + 1, costar_ref)

    return chosen_seed, updated_refs[:9]


# ---------------------------------------------------------------------------
# Website Submission Compilers (Custom Scene & Character Swap)
# ---------------------------------------------------------------------------
def _extract_visual_refs_from_submission(submission: Mapping[str, Any]) -> List[Dict[str, Any]]:
    for key in ("visual_references", "references"):
        raw = submission.get(key)
        if isinstance(raw, list) and raw:
            out: List[Dict[str, Any]] = []
            for x in raw:
                if not isinstance(x, Mapping):
                    continue
                d = copy.deepcopy(dict(x))
                obj_p = str(d.get("object_path") or "").strip()
                cat_l = str(d.get("category") or "").strip().lower()
                kind_l = str(d.get("kind") or "").strip().lower()
                if kind_l == "style" or cat_l == "styles" or obj_p.startswith("refs/styles/"):
                    d["kind"] = "style"
                    d["category"] = "styles"
                out.append(d)
            return out

    combined: List[Dict[str, Any]] = []
    for k, kind_val, cat_val in (
        ("subjects", "person", "people"),
        ("people", "person", "people"),
        ("items", "prop", "assets"),
        ("assets", "prop", "assets"),
        ("sets", "set", "sets"),
        ("styles", "style", "styles"),
    ):
        arr = submission.get(k)
        if isinstance(arr, list):
            for entry in arr:
                if isinstance(entry, Mapping):
                    d = copy.deepcopy(dict(entry))
                    d.setdefault("kind", kind_val)
                    d.setdefault("category", cat_val)
                    combined.append(d)
    return combined


def compile_website_custom_scene_submission(
    store: Any,
    submission: Mapping[str, Any],
    *,
    channel_id: Optional[str] = None,
    timeout_sec: Optional[float] = None,
    compiler_backend: Optional[str] = None,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    thinking: Any = None,
    cancel_token: Optional[CancellationToken] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a Platodoom Social / Website Custom Scene submission into a schema- and asset-validated
    1-clip MiniMax-H3 `episode.json` manifest via the unified provider-agnostic LLM layer:
      - 100% pure native MiniMax-H3 audio (`assert_pure_native_video_audio` fails fast with
        `HTTP 400 RETIRED_VOICE_MODE` on any retired voice fields or `<Audio N>` tokens; `0` voice refs).
      - Per-clip Realism LoRA enforcement (`realism_lora_active`: `True` on silent photorealistic
        `realism_30step`, `False` with zero `r34l1sm` on talking clips while preserving episode-level
        `realism_30step`).
      - Zero arbitrary compile timeouts (`timeout_sec` deprecated no-op).
    """
    from platodoom.channels import (
        CANONICAL_CLIP_NUM_FRAMES,
        CLIP_FPS,
        CLIP_NUM_FRAMES,
        DEFAULT_ASPECT_RATIO,
        KNIGHTCORE_CHANNEL_ID,
        assert_pure_native_video_audio,
        build_default_channel_manifest,
        clip_duration_for_frames,
        compute_visual_slot_layout,
        generate_episode_id,
        get_channel_preferences,
        normalize_episode_level_assets,
        resolve_aspect_ratio_dimensions,
        resolve_clip_realism_lora_active,
        resolve_effective_render_profile_for_style,
        resolve_render_profile,
        validate_channel_id,
        validate_clip_frame_roles,
        validate_clip_num_frames,
        validate_clip_reference_caps,
        validate_dialogue_mode,
        validate_episode_manifest,
    )
    from platodoom.episode_compiler import compile_single_custom_clip
    from platodoom.films import FilmsError, FilmsValidationError
    from platodoom.visual_styles import resolve_visual_style
    from platodoom.watermark import extract_watermark_enabled, normalize_watermark_config

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary LLM compile timeouts)
    if not isinstance(submission, Mapping):
        raise FilmsValidationError("INVALID_SUBMISSION", "Website submission must be a JSON object.", status_code=400)

    # First gate: 100% pure native MiniMax-H3 audio (reject retired voice modes/refs/<Audio N>)
    raw_scenario_texts = tuple(
        str(submission.get(k) or "")
        for k in ("scenario", "custom_scenario", "situation", "premise")
        if submission.get(k)
    )
    assert_pure_native_video_audio(
        voice_mode=submission.get("voice_mode"),
        voice_swap=submission.get("voice_swap"),
        voice_references=submission.get("voice_references"),
        voice_refs=submission.get("voice_refs"),
        voices=submission.get("voices"),
        dialogue_track=submission.get("dialogue_track"),
        prompt_texts=raw_scenario_texts,
        clip_index=1,
    )

    # Public + Create is strictly single-clip (zero multi-clip arrays or chaining).
    # Legacy scalar `clip_count` is ignored and locked to 1 for Spec 005 backward compatibility.
    if bool(submission.get("chain_from_previous")):
        raise FilmsValidationError(
            "PUBLIC_CHAINING_NOT_SUPPORTED",
            "Clip chaining is only available in local platodoom films Studio; public + Create generates a single clip (<= 15s).",
            status_code=400,
        )
    raw_clips_arr = submission.get("clips")
    if isinstance(raw_clips_arr, list) and (
        len(raw_clips_arr) > 1
        or any(isinstance(c, Mapping) and bool(c.get("chain_from_previous")) for c in raw_clips_arr)
    ):
        raise FilmsValidationError(
            "PUBLIC_CHAINING_NOT_SUPPORTED",
            "Multi-clip or chained episodes are not supported on public + Create; submit a single native clip (<= 15s).",
            status_code=400,
        )

    cid = validate_channel_id(str(channel_id or submission.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    gcs = store._gcs()
    bucket = gcs.require_bucket()

    try:
        ch_bundle = store.read_or_init_channel_manifest(cid, env=env)
        ch_manifest = ch_bundle["manifest"]
    except Exception:
        ch_manifest = build_default_channel_manifest(cid, env=env)
    prefs = get_channel_preferences(cid, config=config, env=env)

    # Strict canonical clip num_frames (124 / 243 / 362; > 362 fails fast with CLIP_DURATION_EXCEEDS_TRAINED_LIMIT)
    num_frames = validate_clip_num_frames(
        submission.get("num_frames"),
        allowed_frames=CANONICAL_CLIP_NUM_FRAMES,
        default=CLIP_NUM_FRAMES,
        allow_default_if_none=True,
    )

    visual_refs = _extract_visual_refs_from_submission(submission)

    # Lock style refs deterministically to attribute_transfer & reference role (FS-030 & FS-036)
    for vref in visual_refs:
        obj_p = str(vref.get("object_path") or "").strip()
        is_style_ref = (
            str(vref.get("kind") or "").strip().lower() == "style"
            or str(vref.get("category") or "").strip().lower() == "styles"
            or obj_p.startswith("refs/styles/")
        )
        if is_style_ref:
            vref["kind"] = "style"
            vref["category"] = "styles"
            explicit_ret = vref.get("retention_mode") if "retention_mode" in vref else vref.get("retention_override")
            if explicit_ret is not None and str(explicit_ret).strip().lower() not in ("", "auto", "attribute_transfer", "transfer"):
                raise FilmsValidationError(
                    "INVALID_RETENTION_MODE",
                    f"Style reference '{vref.get('label') or obj_p}' is locked to 'attribute_transfer' and cannot use '{explicit_ret}'.",
                    status_code=400,
                    details={"retention_mode": explicit_ret, "allowed": ["attribute_transfer"]},
                )
            vref["retention_mode"] = "attribute_transfer"

    # Pre-validate MiniMax-H3 reference caps (1..9 visual, 0 voice), FS-030 retention markers, & FS-036 frame roles
    validate_clip_reference_caps(visual_refs, ())
    visual_refs = validate_clip_frame_roles(
        visual_refs,
        visible_duration_sec=clip_duration_for_frames(num_frames),
        num_frames=num_frames,
        chain_from_previous=False,
        clip_index=1,
    )
    init_layout = compute_visual_slot_layout(visual_refs)
    style_slots: List[int] = list(init_layout["style_subject_slots"])

    # Resolve Visual Style (FS-028) & 3-way Render Profile with stylized Realism lock-out
    eff_visual_style = resolve_visual_style(
        episode_style=submission.get("visual_style"),
        channel_default_style=ch_manifest.get("default_visual_style"),
        has_style_reference=bool(style_slots),
        style_ref_slots=style_slots,
    )

    raw_rp = submission.get("render_profile") if submission.get("render_profile") is not None else submission.get("render_profile_id")
    if isinstance(raw_rp, Mapping):
        requested_rp_str = str(raw_rp.get("profile_id") or "").strip()
    else:
        requested_rp_str = str(raw_rp or "").strip()

    if requested_rp_str:
        norm_rp_alias = requested_rp_str.lower()
        if norm_rp_alias in ("base_zero_lora", "non_realism", "base_non_realism", "30_step_base", "30-step-base"):
            requested_rp_str = "base_30step"
        parsed_requested_rp = resolve_render_profile(requested_rp_str, strict=True, channel_kind="ref2va")
        if eff_visual_style.get("is_stylized") and parsed_requested_rp.get("profile_id") == "realism_30step":
            raise FilmsValidationError(
                "STYLIZED_REALISM_CONFLICT",
                "30-Step Realism cannot be combined with a stylized Visual Style or Style Reference. Choose 'base_30step' (30-Step Base / Non-Realism) or 'turbo_8step' (8-Step Turbo).",
                status_code=400,
                details={
                    "render_profile": "realism_30step",
                    "visual_style": eff_visual_style.get("preset") or eff_visual_style.get("label"),
                },
            )

    requested_or_default_rp = requested_rp_str or ("base_30step" if eff_visual_style.get("is_stylized") else "realism_30step")
    render_profile = resolve_effective_render_profile_for_style(
        requested_or_default_rp,
        visual_style=eff_visual_style,
        channel_id=cid,
        env=env,
        strict=True,
    )

    # Enforce requested aspect ratio & profile-aligned dimensions
    raw_aspect = submission.get("aspect_ratio") or ch_manifest.get("aspect_ratio") or prefs.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    aspect_info = resolve_aspect_ratio_dimensions(raw_aspect, render_profile=render_profile, strict=True)
    aspect_ratio = aspect_info["aspect_ratio"]
    width = aspect_info["width"]
    height = aspect_info["height"]

    custom_scenario = str(
        submission.get("scenario")
        or submission.get("custom_scenario")
        or submission.get("situation")
        or submission.get("premise")
        or ""
    ).strip()

    drawn_seed: Optional[Dict[str, Any]] = None
    if not custom_scenario:
        rng_seed_val = submission.get("rng_seed")
        drawn_seed, visual_refs = select_website_auto_seed_and_costar(
            store,
            cid,
            attached_visual_refs=visual_refs,
            channel_manifest=ch_manifest,
            rng_seed=int(rng_seed_val) if rng_seed_val is not None else None,
        )
        custom_scenario = str(drawn_seed.get("text") or "").strip()
        validate_clip_reference_caps(visual_refs, ())
        visual_refs = validate_clip_frame_roles(
            visual_refs,
            visible_duration_sec=clip_duration_for_frames(num_frames),
            num_frames=num_frames,
            chain_from_previous=False,
            clip_index=1,
        )
        post_layout = compute_visual_slot_layout(visual_refs)
        post_style_slots = list(post_layout["style_subject_slots"])
        if post_style_slots != style_slots:
            style_slots = post_style_slots
            eff_visual_style = resolve_visual_style(
                episode_style=submission.get("visual_style"),
                channel_default_style=ch_manifest.get("default_visual_style"),
                has_style_reference=bool(style_slots),
                style_ref_slots=style_slots,
            )

    raw_dialogue = submission.get("dialogue_mode")
    if isinstance(raw_dialogue, bool):
        raw_dialogue = "dialogue_allowed" if raw_dialogue else "non_verbal_only"
    elif isinstance(raw_dialogue, str) and raw_dialogue.strip().lower() in ("on", "true", "yes", "1"):
        raw_dialogue = "dialogue_allowed"
    elif isinstance(raw_dialogue, str) and raw_dialogue.strip().lower() in ("off", "false", "no", "0"):
        raw_dialogue = "non_verbal_only"

    eff_dialogue_mode = validate_dialogue_mode(
        raw_dialogue
        if (raw_dialogue is not None and str(raw_dialogue).strip() != "")
        else (ch_manifest.get("dialogue_mode") or prefs.get("dialogue_mode") or "non_verbal_only"),
        field_label="dialogue_mode",
        default="non_verbal_only",
    )

    music_mode = str(
        submission.get("music_mode")
        or ch_manifest.get("music_mode")
        or prefs.get("music_mode")
        or "external_bed_only"
    )

    spec = resolve_website_compiler_spec(
        compiler_backend=compiler_backend,
        preset=preset,
        base_url=base_url,
        model_id=model_id,
        thinking=thinking,
        config=config,
        env=env,
        genai_client_fn=genai_client_fn,
    )
    if not spec.configured:
        if spec.missing_code == "GEMINI_API_KEY_MISSING":
            raise FatalGeminiAuthOrBillingError(
                spec.missing_message or "Gemini API key is not configured.",
                status_code=401,
                code="GEMINI_KEY_MISSING",
            )
        raise FilmsError(
            spec.missing_code or "NO_LLM_COMPILER_CONFIGURED",
            spec.missing_message or "No website LLM compiler provider is configured.",
            status_code=503,
        )

    eff_genai_hook = genai_client_fn if spec.provider_id == "gemini" else None
    try:
        compiled_res = compile_single_custom_clip(
            channel_id=cid,
            visual_references=visual_refs,
            voice_references=(),
            voice_mode="native",
            situation=custom_scenario,
            verbatim=False,
            num_frames=num_frames,
            camera_style_id=submission.get("camera_style_id"),
            render_profile=render_profile,
            visual_style=eff_visual_style,
            aspect_ratio=aspect_ratio,
            dialogue_mode=eff_dialogue_mode,
            music_mode=music_mode,
            clip_index=1,
            seed=submission.get("seed"),
            chain_from_previous=False,
            strict_canonical_frames=True,
            compiler_backend=spec.backend,
            preset=spec.preset_id,
            base_url=spec.base_url,
            model_id=spec.model_id,
            thinking=spec.thinking,
            cancel_token=cancel_token,
            timeout_sec=None,
            env=env,
            config=config,
            transport_fn=transport_fn,
            subprocess_fn=subprocess_fn,
            genai_client_fn=eff_genai_hook,
            channel_manifest=ch_manifest,
        )
    except FilmsError as f_exc:
        if spec.provider_id == "gemini" and (
            int(getattr(f_exc, "status_code", 0) or 0) in (401, 402, 403)
            or str(getattr(f_exc, "code", "") or "") == "PROVIDER_AUTH_ERROR"
        ):
            extra_secrets = collect_configured_secrets(config=config, env=env)
            f_status = int(getattr(f_exc, "status_code", 401) or 401)
            f_code = (
                "GEMINI_BILLING_OR_QUOTA_EXCEEDED"
                if f_status == 402
                else ("GEMINI_AUTH_FAILED" if f_status == 401 else "GEMINI_PERMISSION_DENIED")
            )
            raise FatalGeminiAuthOrBillingError(
                scrub_secrets_text(str(f_exc), extra_secrets=extra_secrets),
                status_code=f_status,
                code=f_code,
            ) from f_exc
        raise

    clip_obj = compiled_res["clip"]
    bound_refs = list(clip_obj.get("references") or [])
    resolved_profile = compiled_res.get("render_profile") or render_profile
    resolved_style = compiled_res.get("visual_style") or eff_visual_style
    resolved_ref_img_size = str(compiled_res.get("ref_image_size") or "match")
    clip_realism_active = resolve_clip_realism_lora_active(
        resolved_profile,
        visual_style=resolved_style,
        dialogue_mode=eff_dialogue_mode,
        has_spoken_dialogue=bool(clip_obj.get("spoken_dialogue")),
        prompt_text=str(clip_obj.get("prompt") or ""),
    )
    clip_obj["realism_lora_active"] = clip_realism_active
    clip_obj["voice_mode"] = "native"
    clip_obj["voice_references"] = []
    if not clip_realism_active and "r34l1sm" in str(clip_obj.get("prompt") or "").lower():
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            "Talking or non-realism clip must not contain Realism LoRA token 'r34l1sm' (FS-050 EC-17).",
            status_code=400,
            details={"realism_lora_active": False, "dialogue_mode": eff_dialogue_mode},
        )

    final_dims = resolve_aspect_ratio_dimensions(aspect_ratio, render_profile=resolved_profile, strict=True)
    width = final_dims["width"]
    height = final_dims["height"]

    subjects_assets = [copy.deepcopy(r) for r in bound_refs if r.get("kind") == "person"]
    items_assets = [copy.deepcopy(r) for r in bound_refs if r.get("kind") in ("prop", "weapon", "vehicle")]
    sets_assets = [copy.deepcopy(r) for r in bound_refs if r.get("kind") == "set"]
    styles_assets = [copy.deepcopy(r) for r in bound_refs if r.get("kind") == "style"]
    music_asset = copy.deepcopy(dict(submission["music"])) if isinstance(submission.get("music"), Mapping) else None

    # Honor channel's saved watermark preference unless explicitly specified by channel config
    ch_wm_default = extract_watermark_enabled(ch_manifest, default_enabled=bool(prefs.get("watermark_enabled", True)))
    wm_cfg = normalize_watermark_config(
        submission.get("watermark") if "watermark" in submission else ch_wm_default,
        default_enabled=ch_wm_default,
    )

    eff_source = str(submission.get("source") or "website").strip().lower() or "website"
    eff_output_prefix = str(submission.get("gcs_output_prefix") or "").strip().strip("/") or None
    eff_creator_uid = normalize_creator_user_id(submission.get("creator_user_id"))
    eff_creator_handle = normalize_creator_handle(submission.get("creator_handle"))
    compiled_tel = compiled_res.get("compiler_telemetry") if isinstance(compiled_res.get("compiler_telemetry"), Mapping) else {}
    resolved_provider_id = str(compiled_tel.get("provider_id") or spec.provider_id or "gemini")
    resolved_model_id = str(compiled_tel.get("model_id") or spec.model_id or "")

    ep_id = str(submission.get("episode_id") or submission.get("target_id") or generate_episode_id()).strip()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw_manifest: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": ep_id,
        "channel_id": cid,
        "channel_title": str(ch_manifest.get("display_title") or prefs.get("display_title") or cid),
        "creator": submission.get("creator"),
        "creator_user_id": eff_creator_uid,
        "creator_handle": eff_creator_handle,
        "title": submission.get("title"),
        "description": submission.get("description"),
        "source": eff_source,
        "created_at": str(submission.get("created_at") or now_iso),
        "updated_at": now_iso,
        "premise": custom_scenario,
        "episode_mode": "custom_clip_builder",
        "visual_style": resolved_style,
        "ref_image_size": resolved_ref_img_size,
        "dialogue_mode": eff_dialogue_mode,
        "music_mode": music_mode,
        "aspect_ratio": aspect_ratio,
        "clip_count": 1,
        "render_profile": resolved_profile,
        "watermark_enabled": wm_cfg["enabled"],
        "post_processing": {"watermark": wm_cfg},
        "video_spec": {
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
            "fps": CLIP_FPS,
            "num_frames": num_frames,
            "clip_duration_sec": clip_duration_for_frames(num_frames),
            "video_crf": 14.0,
        },
        "assets": normalize_episode_level_assets(
            {
                "subjects": subjects_assets,
                "items": items_assets,
                "sets": sets_assets,
                "styles": styles_assets,
                "voices": [],
                "music": music_asset,
            }
        ),
        "clips": [clip_obj],
        "compiler_telemetry": {
            "backend": resolved_provider_id,
            "provider_id": resolved_provider_id,
            "model_id": resolved_model_id,
            "source": eff_source,
            "latency_ms": compiled_res["latency_ms"],
            "level2_enabled": True,
            "realism_lora_active": clip_realism_active,
            "auto_seed_id": str(drawn_seed.get("id") or "") if drawn_seed else None,
            "auto_costar_filled": any(bool(r.get("auto_filled_costar")) for r in visual_refs),
        },
    }
    if eff_output_prefix:
        raw_manifest["gcs_output_prefix"] = eff_output_prefix

    validated_ep = validate_episode_manifest(raw_manifest, strict_profile=True, gcs_bucket=bucket)
    validated_ep["source"] = eff_source
    validated_ep["creator_user_id"] = eff_creator_uid
    validated_ep["creator_handle"] = eff_creator_handle
    if eff_output_prefix:
        validated_ep["gcs_output_prefix"] = eff_output_prefix
    if validated_ep.get("clips"):
        validated_ep["clips"][0]["realism_lora_active"] = clip_realism_active
    tel_out = validated_ep.setdefault("compiler_telemetry", {})
    tel_out["backend"] = resolved_provider_id
    tel_out["provider_id"] = resolved_provider_id
    if resolved_model_id:
        tel_out["model_id"] = resolved_model_id
    if compiled_tel.get("thinking_applied") is not None:
        tel_out["thinking_applied"] = compiled_tel.get("thinking_applied")
    tel_out["realism_lora_active"] = clip_realism_active
    tel_out["source"] = eff_source
    tel_out["auto_seed_id"] = str(drawn_seed.get("id") or "") if drawn_seed else None
    tel_out["auto_costar_filled"] = any(bool(r.get("auto_filled_costar")) for r in visual_refs)
    store.validate_episode_assets_on_gcs(validated_ep)
    return validated_ep


def compile_website_swap_submission(
    store: Any,
    submission: Mapping[str, Any],
    *,
    channel_id: str = "character-swap",
    timeout_sec: Optional[float] = None,
    compiler_backend: Optional[str] = None,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    thinking: Any = None,
    cancel_token: Optional[CancellationToken] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a Spec 005 Website Character Swap submission into a schema- and asset-validated
    `swap_hero_30step` / `swap_turbo_8step` `swap_job.json` manifest via the unified LLM provider
    layer (`execution_mode="full_swap"`, `<= 15.0s` source video gate, required `target_description`
    mapped to `sam_config`, pure native audio, zero `r34l1sm`, zero arbitrary compile timeouts).
    """
    from platodoom.channels import (
        assert_pure_native_video_audio,
        build_default_channel_manifest,
        get_channel_preferences,
        validate_channel_id,
    )
    from platodoom.character_swap import (
        CHARACTER_SWAP_CHANNEL_ID,
        compile_character_swap_prompt,
        generate_swap_job_id,
        inspect_video_file_with_ffprobe,
        normalize_sam_config,
        resolve_character_swap_profile,
        validate_swap_job_manifest,
    )
    from platodoom.films import FilmsError, FilmsValidationError
    from platodoom.watermark import extract_watermark_enabled, normalize_watermark_config

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary LLM compile timeouts)
    if not isinstance(submission, Mapping):
        raise FilmsValidationError("INVALID_SUBMISSION", "Website swap submission must be a JSON object.", status_code=400)

    # First gate: reject retired video voice fields / <Audio N> tokens
    raw_swap_texts = tuple(
        str(submission.get(k) or "")
        for k in ("instruction", "raw_instruction", "target_description", "sam_target")
        if submission.get(k)
    )
    assert_pure_native_video_audio(
        voice_mode=submission.get("voice_mode"),
        voice_swap=submission.get("voice_swap"),
        voice_references=submission.get("voice_references"),
        voice_refs=submission.get("voice_refs"),
        voices=submission.get("voices"),
        dialogue_track=submission.get("dialogue_track"),
        prompt_texts=raw_swap_texts,
    )

    cid = validate_channel_id(str(channel_id or submission.get("channel_id") or CHARACTER_SWAP_CHANNEL_ID))
    gcs = store._gcs()
    bucket = gcs.require_bucket()

    try:
        ch_bundle = store.read_or_init_channel_manifest(cid, env=env)
        ch_manifest = ch_bundle["manifest"]
    except Exception:
        ch_manifest = build_default_channel_manifest(cid, env=env)
    prefs = get_channel_preferences(cid, config=config, env=env)

    # Strictly 1 source video (<Video 1>) and 1 character image (<Picture 1>)
    extra_refs = submission.get("extra_pictures") or submission.get("references")
    if isinstance(extra_refs, list) and len(extra_refs) > 1:
        raise FilmsValidationError(
            "SINGLE_CHARACTER_PASS_ONLY",
            "Website Character Swap accepts strictly 1 character reference (<Picture 1>) and 1 source video (<Video 1>).",
            status_code=400,
        )

    raw_video = submission.get("source_video")
    raw_char = submission.get("character_image")
    if not isinstance(raw_video, Mapping):
        raise FilmsValidationError("MISSING_SOURCE_VIDEO", "Website Character Swap requires source_video (<Video 1>).", status_code=400)
    if not isinstance(raw_char, Mapping):
        raise FilmsValidationError(
            "MISSING_CHARACTER_IMAGE",
            "Website Character Swap requires character_image (<Picture 1>).",
            status_code=400,
        )

    # Required user plain-English description of which character in the video to swap
    raw_sam_in = submission.get("sam_config") if isinstance(submission.get("sam_config"), Mapping) else {}
    target_desc = str(
        submission.get("target_description")
        or submission.get("sam_target")
        or raw_sam_in.get("target_description")
        or ""
    ).strip()
    if not target_desc:
        raise FilmsValidationError(
            "MISSING_SAM_TARGET_DESCRIPTION",
            "Website Character Swap requires 'target_description' describing which character in the video to replace.",
            status_code=400,
        )

    source_video_dict = copy.deepcopy(dict(raw_video))
    # Verify <= 15.0s hard duration cap on website Character Swap uploads
    dur_val = source_video_dict.get("duration_sec")
    dur_float: Optional[float] = None
    if dur_val is not None and str(dur_val).strip() != "":
        try:
            dur_float = float(dur_val)
        except (TypeError, ValueError):
            dur_float = None

    if dur_float is None:
        v_path, _ = store._collect_object_path_from_ref(source_video_dict, "refs/videos")
        if v_path and gcs.head_object(v_path) is not None:
            fd, tmp_vid = tempfile.mkstemp(prefix="platodoom_webswap_probe_", suffix=Path(v_path).suffix or ".mp4")
            os.close(fd)
            tmp_vid_path = Path(tmp_vid)
            try:
                gcs.download_to_path(v_path, tmp_vid_path)
                probed = inspect_video_file_with_ffprobe(tmp_vid_path)
                dur_float = float(probed["duration_sec"])
                source_video_dict["duration_sec"] = dur_float
                source_video_dict.setdefault("width", probed.get("width"))
                source_video_dict.setdefault("height", probed.get("height"))
                source_video_dict.setdefault("fps", probed.get("fps"))
                source_video_dict.setdefault("has_audio", probed.get("has_audio"))
                source_video_dict.setdefault("aspect_ratio", probed.get("aspect_ratio"))
            except FilmsValidationError:
                raise
            except Exception:
                pass
            finally:
                try:
                    tmp_vid_path.unlink(missing_ok=True)
                except OSError:
                    pass

    if dur_float is not None and dur_float > WEBSITE_SWAP_MAX_DURATION_SEC + 0.05:
        raise FilmsValidationError(
            "SWAP_DURATION_EXCEEDED",
            f"Website Character Swap source video duration ({dur_float:.2f}s) exceeds the {WEBSITE_SWAP_MAX_DURATION_SEC:.1f}s maximum.",
            status_code=400,
            details={"duration_sec": dur_float, "max_duration_sec": WEBSITE_SWAP_MAX_DURATION_SEC},
        )

    sam_config = normalize_sam_config(
        {
            **dict(raw_sam_in),
            "target_description": target_desc,
            "selection": str(raw_sam_in.get("selection") or "largest"),
            "recover_empty_frames": True,
        }
    )

    # Website Character Swap defaults to 6-section `[video editing + reference generation]` ("meld")
    swap_style = str(submission.get("swap_style") or "meld").strip().lower()
    user_instruction = str(
        submission.get("instruction")
        or submission.get("raw_instruction")
        or f"Replace the {target_desc} in <Video 1> with the character in <Picture 1> while preserving the scene, lighting, and performance."
    ).strip()

    spec = resolve_website_compiler_spec(
        compiler_backend=compiler_backend,
        preset=preset,
        base_url=base_url,
        model_id=model_id,
        thinking=thinking,
        config=config,
        env=env,
        genai_client_fn=genai_client_fn,
    )
    if not spec.configured:
        if spec.missing_code == "GEMINI_API_KEY_MISSING":
            raise FatalGeminiAuthOrBillingError(
                spec.missing_message or "Gemini API key is not configured.",
                status_code=401,
                code="GEMINI_KEY_MISSING",
            )
        raise FilmsError(
            spec.missing_code or "NO_LLM_COMPILER_CONFIGURED",
            spec.missing_message or "No website LLM compiler provider is configured.",
            status_code=503,
        )

    eff_genai_hook = genai_client_fn if spec.provider_id == "gemini" else None
    try:
        compiled_prompt_res = compile_character_swap_prompt(
            {
                "instruction": user_instruction,
                "swap_style": swap_style,
                "prompt_refiner_enabled": True,
                "backend": spec.backend,
                "sam_target": target_desc,
                "source_video": source_video_dict,
                "character_image": raw_char,
            },
            env=env,
            config=config,
            preset=spec.preset_id,
            base_url=spec.base_url,
            model_id=spec.model_id,
            thinking=spec.thinking,
            cancel_token=cancel_token,
            timeout_sec=None,
            transport_fn=transport_fn,
            subprocess_fn=subprocess_fn,
            genai_client_fn=eff_genai_hook,
        )
    except FilmsError as f_exc:
        if spec.provider_id == "gemini" and (
            int(getattr(f_exc, "status_code", 0) or 0) in (401, 402, 403)
            or str(getattr(f_exc, "code", "") or "") == "PROVIDER_AUTH_ERROR"
        ):
            extra_secrets = collect_configured_secrets(config=config, env=env)
            f_status = int(getattr(f_exc, "status_code", 401) or 401)
            f_code = (
                "GEMINI_BILLING_OR_QUOTA_EXCEEDED"
                if f_status == 402
                else ("GEMINI_AUTH_FAILED" if f_status == 401 else "GEMINI_PERMISSION_DENIED")
            )
            raise FatalGeminiAuthOrBillingError(
                scrub_secrets_text(str(f_exc), extra_secrets=extra_secrets),
                status_code=f_status,
                code=f_code,
            ) from f_exc
        raise

    ch_wm_default = extract_watermark_enabled(ch_manifest, default_enabled=bool(prefs.get("watermark_enabled", True)))
    wm_cfg = normalize_watermark_config(
        submission.get("watermark") if "watermark" in submission else ch_wm_default,
        default_enabled=ch_wm_default,
    )

    job_id = str(submission.get("job_id") or submission.get("target_id") or generate_swap_job_id()).strip()
    raw_swap_rp = submission.get("render_profile") if submission.get("render_profile") is not None else submission.get("render_profile_id")
    if isinstance(raw_swap_rp, Mapping):
        req_swap_rp_id = str(raw_swap_rp.get("profile_id") or "").strip()
    else:
        req_swap_rp_id = str(raw_swap_rp or "").strip()
    swap_profile = resolve_character_swap_profile(req_swap_rp_id or "swap_hero_30step", strict=True)
    eff_source = str(submission.get("source") or "website").strip().lower() or "website"
    eff_output_prefix = str(submission.get("gcs_output_prefix") or "").strip().strip("/") or None
    eff_creator_uid = normalize_creator_user_id(submission.get("creator_user_id"))
    eff_creator_handle = normalize_creator_handle(submission.get("creator_handle"))
    swap_llm_tel = compiled_prompt_res.get("llm_telemetry") if isinstance(compiled_prompt_res.get("llm_telemetry"), Mapping) else {}
    resolved_provider_id = str(swap_llm_tel.get("provider_id") or spec.provider_id or "gemini")

    raw_manifest: Dict[str, Any] = {
        "schema_version": 1,
        "job_id": job_id,
        "channel_id": cid,
        "creator": submission.get("creator"),
        "creator_user_id": eff_creator_uid,
        "creator_handle": eff_creator_handle,
        "title": submission.get("title"),
        "description": submission.get("description"),
        "source": eff_source,
        "execution_mode": "full_swap",
        "swap_style": compiled_prompt_res["swap_style"],
        "ref_image_size": compiled_prompt_res["ref_image_size"],
        "render_profile": swap_profile,
        "source_video": source_video_dict,
        "character_image": copy.deepcopy(dict(raw_char)),
        "prompt_mode": "refined",
        "raw_instruction": user_instruction,
        "prompt": compiled_prompt_res["compiled_prompt"],
        "compiler_backend": resolved_provider_id,
        "sam_config": sam_config,
        "trim_config": {"start_sec": 0.0, "duration_sec": 0.0},
        "resolution_cap": "768",
        "seed": submission.get("seed"),
        "watermark_enabled": wm_cfg["enabled"],
        "post_processing": {"watermark": wm_cfg},
    }
    if eff_output_prefix:
        raw_manifest["gcs_output_prefix"] = eff_output_prefix

    validated_swap = validate_swap_job_manifest(raw_manifest, channel_id=cid, gcs_bucket=bucket)
    validated_swap["source"] = eff_source
    validated_swap["compiler_backend"] = resolved_provider_id
    if swap_llm_tel:
        validated_swap["llm_telemetry"] = dict(swap_llm_tel)
    validated_swap["creator_user_id"] = eff_creator_uid
    validated_swap["creator_handle"] = eff_creator_handle
    if eff_output_prefix:
        validated_swap["gcs_output_prefix"] = eff_output_prefix
    store.validate_swap_job_assets_on_gcs(validated_swap)
    return validated_swap


# ---------------------------------------------------------------------------
# Per-Job Compile Lock & `PENDING_COMPILE` Sweep Engine
# ---------------------------------------------------------------------------
def _acquire_nonblocking_compile_lock(lock_dir: Path, batch_job_id: str) -> Optional[int]:
    lock_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(lock_dir), 0o700)
    except OSError:
        pass
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", batch_job_id)
    lock_file = lock_dir / f"compile_{safe_name}.lock"
    fd = os.open(str(lock_file), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    except Exception:
        os.close(fd)
        raise
    return fd


def _release_compile_lock(fd: Optional[int]) -> None:
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def _record_pending_compile_diagnostic(
    gcs: Any,
    job_path: str,
    *,
    error_code: str,
    message: str,
    retryable: bool,
) -> Dict[str, Any]:
    """
    Records a diagnostic `error` on a `PENDING_COMPILE` job while keeping `state="PENDING_COMPILE"`
    (used for fatal Gemini auth/billing circuit-breaker states or transient Gemini 429/503 errors
    so fixing credentials or retrying next cron tick automatically recovers without losing submissions).
    """
    def _mutate_diag(curr: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if curr is None:
            raise BatchQueueError("BATCH_JOB_NOT_FOUND", f"Batch job '{job_path}' not found.", status_code=404)
        norm = _normalize_and_sync_job_record(curr)
        if norm["state"] != "PENDING_COMPILE":
            return norm
        now_iso = _monotonic_utc_iso()
        norm["updated_at"] = now_iso
        norm["error"] = {
            "code": str(error_code),
            "message": str(message)[:2000],
            "stage": "pending_compile",
            "retryable": bool(retryable),
            "failed_at": now_iso,
        }
        norm["progress"]["label"] = f"PENDING_COMPILE ({error_code})"
        return _normalize_and_sync_job_record(norm)

    updated, _ = gcs.cas_update_json(job_path, _mutate_diag, metadata_fn=build_job_custom_metadata)
    return updated


def _bridge_raw_submissions_to_pending_queue(gcs: Any) -> int:
    """
    Idempotently bridges any raw `submissions/<id>/submission.json` Spec 005 staging objects
    that have not yet been enqueued into `queue/{episodes,swap}/` as `PENDING_COMPILE`.
    """
    bridged = 0
    try:
        listed = gcs.list_objects("submissions/", max_results=200)
    except Exception:
        return 0
    for item in listed.get("items") or []:
        if not isinstance(item, Mapping):
            continue
        obj_path = str(item.get("object_path") or "")
        if not obj_path.endswith("/submission.json"):
            continue
        meta = item.get("metadata") if isinstance(item.get("metadata"), Mapping) else {}
        if str(meta.get("bridged_to_queue") or "") == "1":
            continue
        try:
            sub_doc, sub_gen = gcs.get_json(obj_path, default=None)
        except Exception:
            continue
        if not isinstance(sub_doc, dict) or sub_doc.get("batch_job_id"):
            continue
        parts = obj_path.split("/")
        sub_id = str(sub_doc.get("submission_id") or (parts[1] if len(parts) >= 3 else secrets.token_hex(4)))
        raw_kind = str(sub_doc.get("queue_kind") or sub_doc.get("kind") or ("swap" if sub_doc.get("source_video") else "episodes"))
        qkind = "swap" if raw_kind.lower() in ("swap", "character_swap", "character-swap") else "episodes"
        cid = str(sub_doc.get("channel_id") or ("character-swap" if qkind == "swap" else "knightcore"))
        enq = enqueue_website_submission_job(
            gcs,
            queue_kind=qkind,
            channel_id=cid,
            submission_payload=sub_doc,
            submission_id=sub_id,
            submission_object_path=obj_path,
        )
        sub_doc["batch_job_id"] = enq["batch_job_id"]
        sub_doc["bridged_at"] = _monotonic_utc_iso()
        try:
            gcs.put_json(obj_path, sub_doc, if_generation_match=sub_gen, custom_metadata={"bridged_to_queue": "1"})
        except Exception:
            pass
        bridged += 1
    return bridged


def sweep_pending_compile_jobs(
    store: Any,
    *,
    lock_dir: Optional[Path | str] = None,
    timeout_per_job_sec: Optional[float] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    queue_scope: str = "all",
) -> Dict[str, Any]:
    """
    Compatibility helper sweeping `PENDING_COMPILE` submissions across `platodoomsocial/queue/`,
    `queue/episodes/`, and `queue/swap/` with per-job non-blocking `fcntl.flock` locks and zero
    arbitrary compile timeouts. (In FS-050 Part 7, `platodoom/web_api.py` is the sole runtime
    owner of website compilation and startup orphan reconciliation; `batch_orchestrator.py`
    never calls this function.)
    """
    from platodoom.batch_queue import _list_and_partition_summaries
    from platodoom.films import FilmsError, FilmsValidationError
    from platodoom.gcs_storage import write_social_metadata_json

    _ = timeout_per_job_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary compile timeouts)
    t0 = time.perf_counter()
    gcs = store._gcs()
    eff_env_dict = dict(env) if env is not None else dict(os.environ)
    extra_secrets = collect_configured_secrets(config=config, env=eff_env_dict)
    eff_lock_dir = (
        Path(lock_dir).expanduser().resolve()
        if lock_dir is not None
        else (resolve_platodoom_home(env=eff_env_dict) / "locks")
    )

    bridged_count = _bridge_raw_submissions_to_pending_queue(gcs)

    part = _list_and_partition_summaries(gcs, queue_scope=queue_scope)
    pending_candidates: List[Dict[str, Any]] = []
    for qkind in VALID_QUEUE_KINDS:
        for s in part[qkind]:
            if s["state"] == "PENDING_COMPILE":
                pending_candidates.append(s)

    pending_candidates.sort(key=lambda s: (str(s.get("created_at") or ""), str(s.get("batch_job_id") or "")))

    compiled_ids: List[str] = []
    failed_jobs: List[Dict[str, Any]] = []
    skipped_locked_count = 0
    fatal_gemini_error: Optional[Dict[str, Any]] = None

    def _sync_social_meta_status(job_doc: Mapping[str, Any], status_val: str) -> None:
        out_pfx = str(job_doc.get("gcs_output_prefix") or "").strip().strip("/")
        if out_pfx.startswith("platodoomsocial/"):
            try:
                write_social_metadata_json(
                    gcs,
                    gcs_output_prefix=out_pfx,
                    updates={"status": status_val},
                )
            except Exception:
                pass

    for cand in pending_candidates:
        jid = str(cand["batch_job_id"])
        qkind = str(cand["queue_kind"])
        obj_path = str(cand["object_path"])

        lock_fd = _acquire_nonblocking_compile_lock(eff_lock_dir, jid)
        if lock_fd is None:
            skipped_locked_count += 1
            continue

        try:
            doc, _ = _get_job_json_cached(gcs, obj_path)
            if doc is None or doc["state"] != "PENDING_COMPILE" or doc.get("cancel_requested"):
                continue

            sub_payload = doc.get("submission_payload")
            if not isinstance(sub_payload, Mapping) and doc.get("submission_object_path"):
                loaded_sub, _ = gcs.get_json(str(doc["submission_object_path"]), default=None)
                if isinstance(loaded_sub, Mapping):
                    sub_payload = loaded_sub

            if not isinstance(sub_payload, Mapping):
                fail_or_requeue_batch_job(
                    gcs,
                    obj_path,
                    lease_token=None,
                    error_code="MISSING_SUBMISSION_PAYLOAD",
                    message=f"PENDING_COMPILE job '{jid}' has no submission_payload or submission_object_path.",
                    stage="pending_compile",
                    retryable=False,
                )
                _sync_social_meta_status(doc, "failed")
                failed_jobs.append({"batch_job_id": jid, "queue_kind": qkind, "error_code": "MISSING_SUBMISSION_PAYLOAD"})
                continue

            try:
                if qkind == "episodes":
                    compiled_manifest = compile_website_custom_scene_submission(
                        store,
                        sub_payload,
                        channel_id=doc["channel_id"],
                        timeout_sec=None,
                        config=config,
                        env=eff_env_dict,
                        transport_fn=transport_fn,
                        subprocess_fn=subprocess_fn,
                        genai_client_fn=genai_client_fn,
                    )
                else:
                    compiled_manifest = compile_website_swap_submission(
                        store,
                        sub_payload,
                        channel_id=doc["channel_id"],
                        timeout_sec=None,
                        config=config,
                        env=eff_env_dict,
                        transport_fn=transport_fn,
                        subprocess_fn=subprocess_fn,
                        genai_client_fn=genai_client_fn,
                    )

                transition_compiled_job_to_queued(
                    store,
                    jid,
                    queue_kind=qkind,
                    compiled_manifest=compiled_manifest,
                    job_object_path_override=obj_path,
                )
                _sync_social_meta_status(doc, "queued")
                compiled_ids.append(jid)

            except JobCancelledError:
                continue
            except FatalGeminiAuthOrBillingError as fexc:
                safe_msg = scrub_secrets_text(str(fexc), extra_secrets=extra_secrets)
                _record_pending_compile_diagnostic(
                    gcs,
                    obj_path,
                    error_code=fexc.code,
                    message=safe_msg,
                    retryable=True,
                )
                fatal_gemini_error = {
                    "code": fexc.code,
                    "status_code": fexc.status_code,
                    "message": safe_msg,
                    "batch_job_id": jid,
                }
                # Fail fast: abort remaining calls immediately without stalling already-QUEUED GPU jobs!
                break
            except FilmsValidationError as vexc:
                err_code = str(getattr(vexc, "code", None) or "INVALID_SUBMISSION")
                safe_msg = scrub_secrets_text(str(vexc), extra_secrets=extra_secrets)
                fail_or_requeue_batch_job(
                    gcs,
                    obj_path,
                    lease_token=None,
                    error_code=err_code,
                    message=safe_msg,
                    stage="pending_compile",
                    retryable=False,
                )
                _sync_social_meta_status(doc, "failed")
                failed_jobs.append({"batch_job_id": jid, "queue_kind": qkind, "error_code": err_code, "message": safe_msg})
            except FilmsError as f_err:
                err_code = str(getattr(f_err, "code", None) or "GEMINI_COMPILE_FAILED")
                safe_msg = scrub_secrets_text(str(f_err), extra_secrets=extra_secrets)
                is_structural = int(getattr(f_err, "status_code", 500) or 500) in (400, 404, 422)
                if is_structural:
                    fail_or_requeue_batch_job(
                        gcs,
                        obj_path,
                        lease_token=None,
                        error_code=err_code,
                        message=safe_msg,
                        stage="pending_compile",
                        retryable=False,
                    )
                    _sync_social_meta_status(doc, "failed")
                    failed_jobs.append({"batch_job_id": jid, "queue_kind": qkind, "error_code": err_code, "message": safe_msg})
                else:
                    _record_pending_compile_diagnostic(
                        gcs,
                        obj_path,
                        error_code=err_code,
                        message=safe_msg,
                        retryable=True,
                    )
                    failed_jobs.append({"batch_job_id": jid, "queue_kind": qkind, "error_code": err_code, "message": safe_msg, "transient": True})
            except Exception as exc:
                err_code = "COMPILE_UNEXPECTED_ERROR"
                safe_msg = scrub_secrets_text(str(exc), extra_secrets=extra_secrets)
                fail_or_requeue_batch_job(
                    gcs,
                    obj_path,
                    lease_token=None,
                    error_code=err_code,
                    message=safe_msg,
                    stage="pending_compile",
                    retryable=False,
                )
                _sync_social_meta_status(doc, "failed")
                failed_jobs.append({"batch_job_id": jid, "queue_kind": qkind, "error_code": err_code, "message": safe_msg})
        finally:
            _release_compile_lock(lock_fd)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": fatal_gemini_error is None,
        "elapsed_ms": elapsed_ms,
        "bridged_submissions_count": bridged_count,
        "inspected_pending_count": len(pending_candidates),
        "compiled_count": len(compiled_ids),
        "failed_count": len(failed_jobs),
        "skipped_locked_count": skipped_locked_count,
        "compiled_job_ids": compiled_ids,
        "failed_jobs": failed_jobs,
        "fatal_gemini_error": fatal_gemini_error,
    }
