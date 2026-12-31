"""
platodoom/episode_compiler.py — Plain Local Headless `agy` Prompt Compiler,
Single-Clip Custom Clip Builder Compiler, Optional Warm-Only `qwen3.8-27b` Backend,
Verbatim Bypass (`<= 200 ms`), and Single-Clip Re-Roll.

Zero Colab GPU allocation and zero `craft-lookup` MCP dependencies.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.channels import (
    ASSET_SUBFOLDER_TO_KIND,
    CANONICAL_CLIP_NUM_FRAMES,
    CANNED_SOUNDSCAPE_SPEECH_SUFFIX,
    CLIP_DURATION_SEC,
    CLIP_FPS,
    CLIP_HEIGHT,
    CLIP_NUM_FRAMES,
    CLIP_WIDTH,
    CONTINUATION_OVERLAP_FRAMES,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_EPISODE_CLIPS,
    DIALOGUE_GAP_LIP_CLOSURE_THRESHOLD_SEC,
    DIALOGUE_OPENING_SILENCE_CUE_THRESHOLD_SEC,
    FAST_MONTAGE_NUM_FRAMES,
    KIND_TO_ASSET_SUBFOLDER,
    KNIGHTCORE_CHANNEL_ID,
    KNIGHTCORE_DEFAULT_AESTHETIC_VIBE,
    KNIGHTCORE_STYLE_BIBLE_VERSION,
    MAX_CLIP_NUM_FRAMES,
    MAX_MIXED_REFS_PER_CLIP,
    MAX_REFS_PER_CLIP,
    MAX_SPOKEN_WORDS_PER_CLIP,
    MAX_VOICE_REFS_PER_CLIP,
    MIN_EPISODE_CLIPS,
    PINNED_KEYFRAME_ROLES,
    SEED_AUTO_ASSET_BINDING_MAP,
    SHOT_END_MIN_REMAINING_SEC,
    VALID_ASSET_SUBFOLDERS,
    VALID_CLIP_NUM_FRAMES,
    VALID_DIALOGUE_MODES,
    VALID_EPISODE_MODES,
    VALID_MUSIC_MODES,
    _DIALOGUE_TAG_RE,
    _NEGATIVE_SUBTITLE_PHRASE_RE,
    _extract_canonical_ref_coords,
    build_default_channel_manifest,
    canonicalize_dialogue_spoken_text,
    clean_asset_label,
    clean_voice_label,
    clip_duration_for_frames,
    compute_clip_compile_fingerprint,
    compute_dialogue_speech_spans,
    compute_dialogue_track_hash,
    compute_visual_slot_layout,
    count_spoken_words,
    draw_distinct_camera_styles,
    draw_distinct_seeds,
    draw_random_seed,
    effective_clip_visible_duration_sec,
    effective_clip_visible_frames,
    effective_clip_window_duration_sec,
    evaluate_clip_recompile_status,
    extract_dialogue_blocks,
    find_negative_subtitle_phrasing,
    format_offscreen_voiceover_line,
    format_ref2va_prompt,
    format_voice_profile_prose,
    generate_episode_id,
    get_channel_preferences,
    get_default_knightcore_camera_styles,
    get_knightcore_music_mix_defaults,
    get_knightcore_style_bible,
    get_sticky_render_profile,
    has_explicit_spoken_dialogue_input,
    is_dialogue_track_locked,
    is_ref2va_prompt,
    load_channel_aesthetics_markdown,
    normalize_clip_picture_tokens,
    normalize_frame_role,
    normalize_voice_language,
    normalize_voice_references,
    parse_ref2va_sections,
    RefRegistry,
    assert_chaining_allowed,
    assert_pure_native_video_audio,
    resolve_aspect_ratio_dimensions,
    resolve_clip_continuation,
    resolve_clip_realism_lora_active,
    resolve_clip_voice_mode,
    resolve_dialogue_timeline_spec,
    resolve_dialogue_track_speakers,
    resolve_effective_clip_dialogue_mode,
    resolve_effective_render_profile_for_style,
    resolve_render_profile,
    resolve_room_acoustics_preset,
    snap_clip_num_frames,
    strip_canned_soundscape_suffix,
    validate_channel_id,
    validate_clip_frame_roles,
    validate_clip_num_frames,
    validate_clip_reference_caps,
    validate_clip_speaker_bindings,
    validate_clip_voice_mode,
    validate_clip_voice_swap,
    validate_compiler_backend_name,
    validate_dialogue_locked_prompt_integrity,
    validate_dialogue_mode,
    validate_dialogue_tags_syntax,
    validate_dialogue_track,
    validate_episode_manifest,
    validate_picture_tokens,
    validate_ref2va_prompt,
    validate_room_acoustics_preset,
    validate_visual_retention_mode,
    validate_voice_no_retention_override,
    validate_voice_profile,
    validate_voice_profile_immutability,
    validate_voice_swap_dialogue_present,
)
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.visual_styles import (
    REF_IMAGE_MAX_EDGE_PX,
    build_default_style_opening,
    condition_aesthetics_markdown_for_dialogue,
    condition_aesthetics_markdown_for_style,
    normalize_reference_provenance,
    resolve_effective_clip_provenance,
    resolve_effective_visual_retention,
    resolve_ref_image_size,
    resolve_visual_style,
    translate_camera_style_for_style,
    validate_ref_image_max_edge_px,
)

# ---------------------------------------------------------------------------
# Public Constants, Dynamic Disk Prompt Loader & JSON Schemas (FS-050 §3.1)
# ---------------------------------------------------------------------------
MINIMAX_H3_PROMPT_FILENAME: str = "minimax_h3_ref2va.md"
DEFAULT_COMPILER_BACKEND: str = "auto"
COMPILER_BACKENDS: Tuple[str, ...] = (
    "auto",
    "agy-local",
    "hf_router",
    "hf-router",
    "openai_compat",
    "openai-compat",
    "anthropic",
    "gemini",
    "claude_cli",
    "claude-cli",
    "codex_cli",
    "codex-cli",
    "gemini_cli",
    "gemini-cli",
    "qwen3.8-27b",
    "openrouter",
    "openai",
    "xai",
    "ollama",
    "lmstudio",
    "llamacpp",
    "mlx",
    "colab_supervisor",
    "custom",
)
FULL_COMPILE_TIMEOUT_SEC: Optional[float] = None
CLIP_REROLL_TIMEOUT_SEC: Optional[float] = None
MAX_CLIP_COMPILE_RETRIES: int = 2
MAX_DIRECTOR_REPAIR_HOPS: int = 2
_DIRECTOR_UPSTREAM_DEFECT_CODES: frozenset[str] = frozenset(
    {
        "REF_CONTEXT_OVERFLOW",
        "MISSING_VISUAL_REFS",
        "NON_VISUAL_ENTITY_IN_FRAME",
        "INVALID_SPEAKER_SLOT_KIND",
        "SIMULTANEOUS_BASE_AND_VARIANT_REF",
        "MISSING_VOICE_PROFILE",
        "INVALID_VOICE_PROFILE",
        "VOICE_PROFILE_DRIFT",
        "DUPLICATE_CLIP_REF_ID",
        "REF_ID_IMMUTABILITY_VIOLATION",
    }
)


def _load_minimax_h3_system_prompt(*, env: Optional[Mapping[str, str]] = None) -> str:
    """Dynamically loads `platodoom/films_prompts/minimax_h3_ref2va.md` from disk (zero inline fallback)."""
    from platodoom.prompt_loader import PromptFileMissingError, load_prompt

    try:
        return load_prompt(MINIMAX_H3_PROMPT_FILENAME, env=env, require_canonical=True)
    except PromptFileMissingError as exc:
        raise FilmsError(
            exc.code,
            str(exc),
            status_code=exc.status_code,
            details=exc.details,
        ) from exc


def _invoke_compiler_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    response_schema: Mapping[str, Any],
    backend: str = DEFAULT_COMPILER_BACKEND,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Any = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    mode: str = "compile",
    clip_index: Optional[int] = None,
) -> Tuple[Dict[str, Any], float, Dict[str, Any]]:
    """
    Unified universal LLM invocation helper for `episode_compiler.py` (FS-050 §3.6.2–§3.6.3).
    Routes production & universal hook calls through `platodoom.llm_providers.invoke_llm_structured_json()`
    with zero arbitrary compile wall-clock timeouts and full `CancellationToken` propagation,
    while preserving legacy `agy_runner_fn` / `qwen_client_fn` / `genai_client_fn` test hooks.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_backend = str(backend or DEFAULT_COMPILER_BACKEND).strip().lower()

    from platodoom.llm_providers import (
        LLMProviderError,
        invoke_llm_structured_json,
        normalize_provider_spec,
    )

    try:
        norm_provider, norm_preset = normalize_provider_spec(
            eff_backend,
            preset=preset,
            base_url=base_url,
            model_id=model_id,
            config=config,
            env=eff_env,
        )
    except LLMProviderError as exc:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler backend '{backend}': {exc.message}",
            status_code=400,
            details={"backend": str(backend)},
        ) from exc

    # Legacy test hook paths (zero compile timeouts, dynamic system_prompt)
    if agy_runner_fn is not None and norm_provider in ("agy_local", "auto"):
        t0 = time.perf_counter()
        full_prompt = f"{system_prompt.strip()}\n\n{user_prompt}"
        hook_kwargs: Dict[str, Any] = {
            "prompt": full_prompt,
            "schema": response_schema,
            "timeout_sec": None,
            "mode": mode,
        }
        if clip_index is not None:
            hook_kwargs["clip_index"] = clip_index
        raw_out = agy_runner_fn(**hook_kwargs)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
        return payload, elapsed_ms, {"provider_id": "agy_local", "lane": "cli", "backend": eff_backend}

    if genai_client_fn is not None and norm_provider == "gemini":
        from platodoom.gemini_compiler import invoke_gemini_structured_json

        payload, elapsed_ms = invoke_gemini_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            timeout_sec=None,
            config=config,
            env=eff_env,
            genai_client_fn=genai_client_fn,
        )
        return payload, elapsed_ms, {"provider_id": "gemini", "lane": "api", "backend": eff_backend}

    if qwen_client_fn is not None and norm_provider == "openai_compat" and norm_preset == "colab_supervisor":
        payload, elapsed_ms = _compile_via_warm_qwen(
            prompt=user_prompt,
            system_prompt=system_prompt,
            env=eff_env,
            qwen_client_fn=qwen_client_fn,
        )
        return payload, elapsed_ms, {
            "provider_id": "openai_compat",
            "preset_id": "colab_supervisor",
            "lane": "api",
            "backend": eff_backend,
        }

    # Production & universal transport_fn / subprocess_fn path via Part 1 llm_providers
    lease_endpoint: Optional[str] = None
    lease_slug = ""
    eff_base_url = base_url
    eff_api_key = api_key
    eff_model_id = model_id

    if norm_provider == "openai_compat" and norm_preset == "colab_supervisor" and not eff_base_url and transport_fn is None:
        warm = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65)
        if warm is None:
            raise FilmsError(
                "WARM_QWEN_UNAVAILABLE",
                "No warm Colab `qwen3.8-27b` GPU endpoint is currently online. "
                "Use `auto` or another configured provider, or start a warm Colab serving session first.",
                status_code=503,
                details={"suggested_backend": "auto"},
            )
        eff_base_url = str(warm["endpoint_url"])
        eff_api_key = eff_api_key or str(warm.get("bearer_token") or "EMPTY")
        eff_model_id = eff_model_id or str(warm.get("model_alias") or "qwen3.8-27b")
        from platodoom.films import acquire_films_llm_lease, release_films_llm_lease

        lease_endpoint = eff_base_url
        lease_slug = f"films-compile-{os.getpid()}-{secrets.token_hex(3)}"
        acquire_films_llm_lease(
            lease_endpoint,
            model_alias=str(eff_model_id),
            gpu_tier=warm.get("gpu_tier"),
            role="borrower",
            session_slug=lease_slug,
            env=eff_env,
        )

    try:
        inv_res = invoke_llm_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            backend=eff_backend,
            preset=preset,
            base_url=eff_base_url,
            model_id=eff_model_id,
            api_key=eff_api_key,
            thinking=thinking,
            manual_wire_protocol=manual_wire_protocol,
            cancel_token=cancel_token,
            config=config,
            env=eff_env,
            transport_fn=transport_fn,
            subprocess_fn=subprocess_fn,
        )
        parsed = (
            inv_res.parsed_json
            if isinstance(inv_res.parsed_json, Mapping)
            else _extract_json_object_from_text(inv_res.content)
        )
        telemetry = {
            "provider_id": inv_res.provider_id,
            "preset_id": inv_res.preset_id,
            "model_id": inv_res.model_id,
            "lane": inv_res.lane,
            "thinking_requested": inv_res.thinking_requested,
            "thinking_applied": inv_res.thinking_applied,
            "wire_control_used": inv_res.wire_control_used,
            "elapsed_ms": inv_res.elapsed_ms,
        }
        return dict(parsed), float(inv_res.elapsed_ms), telemetry
    except LLMProviderError as exc:
        raise FilmsError(
            exc.code,
            exc.message,
            status_code=exc.status_code,
            details=dict(exc.details or {}),
        ) from exc
    finally:
        if lease_endpoint:
            from platodoom.films import release_films_llm_lease

            release_films_llm_lease(lease_endpoint, session_slug=lease_slug, env=eff_env)

_CLIP_ITEM_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clip_index": {"type": "integer", "minimum": 1},
        "num_frames": {"type": "integer", "enum": [56, 73, 90, 107, 124, 243, 362]},
        "subject_definitions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "summary": {"type": "string"},
        "retention_analysis": {
            "type": "array",
            "items": {"type": "string"},
        },
        "style_opening": {"type": "string"},
        "detailed_description": {"type": "string"},
        "overall_soundscape": {"type": "string"},
        "non_diegetic_music": {"type": "string"},
    },
    "required": [
        "clip_index",
        "subject_definitions",
        "summary",
        "retention_analysis",
        "style_opening",
        "detailed_description",
        "overall_soundscape",
    ],
    "additionalProperties": True,
}

EPISODE_COMPILE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "premise_summary": {"type": "string"},
        "clips": {
            "type": "array",
            "minItems": MIN_EPISODE_CLIPS,
            "items": _CLIP_ITEM_SCHEMA,
        },
    },
    "required": ["clips"],
    "additionalProperties": True,
}

CLIP_REROLL_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clip": _CLIP_ITEM_SCHEMA,
    },
    "required": ["clip"],
    "additionalProperties": True,
}

SINGLE_CLIP_COMPILE_JSON_SCHEMA: Dict[str, Any] = CLIP_REROLL_JSON_SCHEMA


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_agy_binary(env: Optional[Mapping[str, str]] = None) -> Optional[str]:
    eff = env if env is not None else os.environ
    override = str(eff.get("PLATODOOM_AGY_BIN") or "").strip()
    if override:
        if os.path.isfile(override) and os.access(override, os.X_OK):
            return override
        return shutil.which(override, path=eff.get("PATH"))
    found = shutil.which("agy", path=eff.get("PATH"))
    if found:
        return found
    home_local = Path(eff.get("HOME") or str(Path.home())).expanduser() / ".local" / "bin" / "agy"
    if home_local.is_file() and os.access(str(home_local), os.X_OK):
        return str(home_local)
    return None


# ---------------------------------------------------------------------------
# Preflight & Warm Endpoint Discovery (Plain Local Headless `agy` — Zero MCP)
# ---------------------------------------------------------------------------
def check_plain_agy_preflight(
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Fail-fast preflight verifying ONLY that the local headless `agy` binary exists
    and is executable. Zero `agy mcp list` subprocesses and zero MCP JSON-RPC probes.
    Raises `FilmsError("AGY_UNAVAILABLE", 503)` if `agy` is missing.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    agy_bin = _resolve_agy_binary(eff_env)
    if not agy_bin:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "Headless `agy` CLI binary was not found on PATH. Install/authenticate Antigravity CLI (`agy`), "
            "or switch to Verbatim mode to author clip prompts directly.",
            status_code=503,
            details={"suggested_fallback": "verbatim"},
        )
    return {
        "agy_bin": agy_bin,
        "ready": True,
        "label": "Local Headless agy",
    }


def check_agy_and_craft_lookup_preflight(
    *,
    env: Optional[Mapping[str, str]] = None,
    runner_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Deprecated compatibility alias delegating strictly to `check_plain_agy_preflight` with zero MCP calls."""
    _ = (runner_fn, mcp_probe_fn)
    return check_plain_agy_preflight(env=env)


def probe_warm_qwen_endpoint(
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout_sec: float = 0.5,
) -> Optional[Dict[str, Any]]:
    """
    Non-blocking (< 1s) check for an already-warm Colab `qwen3.8-27b` endpoint.
    NEVER provisions a cold Colab GPU.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    try:
        from scripts.provision_colab_serving import discover_warm_colab_endpoints

        disc = discover_warm_colab_endpoints(
            repo_dir=Path.cwd(),
            target_model="qwen3.8-27b",
            probe_timeout_sec=min(0.8, max(0.15, float(timeout_sec))),
            env=eff_env,
            allow_leased_switch=False,
        )
        if not isinstance(disc, dict):
            return None
        match_type = str(disc.get("match_type") or "none")
        best = disc.get("best_endpoint") or disc.get("endpoint")
        if match_type == "exact_model_loaded" and isinstance(best, dict) and best.get("endpoint_url"):
            return {
                "endpoint_url": str(best["endpoint_url"]),
                "bearer_token": str(best.get("bearer_token") or best.get("auth_token") or "EMPTY"),
                "model_alias": str(best.get("active_model") or best.get("model") or "qwen3.8-27b"),
                "gpu_tier": best.get("gpu_tier") or best.get("gpu_type"),
                "match_type": match_type,
            }
    except Exception:
        return None
    return None


def get_compiler_capabilities(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Fast (< 1s) read-only compiler capability status for `GET /api/channels/<id>`."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    agy_bin = _resolve_agy_binary(eff_env)
    warm_qwen = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.45)

    from platodoom.llm_providers import get_llm_providers_status

    providers_status = get_llm_providers_status(config=config, env=eff_env)
    gemini_key_present = bool(
        ((providers_status.get("lane1_api") or {}).get("gemini") or {}).get("configured")
    )

    return {
        "default_backend": DEFAULT_COMPILER_BACKEND,
        "auto_resolution": providers_status.get("auto_resolution"),
        "providers": providers_status,
        "backends": {
            "agy-local": {
                "available": bool(agy_bin),
                "agy_bin_found": bool(agy_bin),
                "requires_colab_gpu": False,
                "label": "Local Headless agy",
            },
            "gemini": {
                "available": gemini_key_present,
                "requires_colab_gpu": False,
                "label": "Gemini API (Direct · Zero agy)",
            },
            "qwen3.8-27b": {
                "available": warm_qwen is not None,
                "warm_online": warm_qwen is not None,
                "endpoint_url": warm_qwen["endpoint_url"] if warm_qwen else None,
                "gpu_tier": warm_qwen.get("gpu_tier") if warm_qwen else None,
                "requires_colab_gpu": True,
                "cold_provision_allowed": False,
                "label": (
                    "qwen3.8-27b (Warm Colab · Online)"
                    if warm_qwen is not None
                    else "qwen3.8-27b (Warm Colab Only · Offline)"
                ),
            },
        },
    }


# ---------------------------------------------------------------------------
# Headless `agy` Subprocess Runner
# ---------------------------------------------------------------------------
def _extract_json_object_from_text(raw_text: str) -> Dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Headless `agy` returned empty stdout.", status_code=502)

    try:
        parsed = json.loads(text)
    except Exception:
        # Attempt fenced JSON extraction if extra banner lines surrounded JSON
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not m:
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Headless `agy` did not return valid JSON output (preview: {text[:240]!r}).",
                status_code=502,
            )
        try:
            parsed = json.loads(m.group(0))
        except Exception as exc:
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Headless `agy` returned unparseable JSON: {exc}",
                status_code=502,
            ) from exc

    if not isinstance(parsed, dict):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Headless `agy` output must be a JSON object.", status_code=502)

    # Unwrap official `agy --output-format json` envelope when present
    if "structured_output" in parsed or ("status" in parsed and "response" in parsed):
        status_str = str(parsed.get("status") or "").upper()
        if status_str and status_str not in ("SUCCESS", "OK"):
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` returned non-success status '{status_str}': {str(parsed.get('error') or parsed.get('response') or '')[:240]}",
                status_code=503,
            )
        so = parsed.get("structured_output")
        if isinstance(so, dict):
            return so
        resp_text = str(parsed.get("response") or "").strip()
        if resp_text:
            try:
                inner = json.loads(resp_text)
                if isinstance(inner, dict):
                    return inner
            except Exception as exc:
                raise FilmsError(
                    "AGY_MALFORMED_OUTPUT",
                    f"Headless `agy` `response` field was not valid JSON: {exc}",
                    status_code=502,
                ) from exc
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Headless `agy` envelope contained neither valid `structured_output` nor JSON `response`.",
            status_code=502,
        )

    return parsed


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    """Best-effort termination of an isolated child process group so MCP subprocesses cannot orphan."""
    try:
        pgid = os.getpgid(proc.pid)
    except Exception:
        pgid = None
    try:
        if pgid is not None:
            os.killpg(pgid, signal.SIGTERM)
        else:
            proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=2.0)
        return
    except Exception:
        pass
    try:
        if pgid is not None:
            os.killpg(pgid, signal.SIGKILL)
        else:
            proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=2.0)
    except Exception:
        pass


def _invoke_headless_agy(
    prompt: str,
    *,
    schema: Mapping[str, Any],
    timeout_sec: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_bin: Optional[str] = None,
    add_dirs: Sequence[str] = (),
) -> Tuple[Dict[str, Any], float]:
    """
    Executes headless `agy` in an isolated temporary directory with strict JSON schema output.
    Always passes `--print-timeout 0s` with zero arbitrary wall-clock compile timeouts (FS-050 §3.6.3),
    and enforces strict mutual exclusion between effort-suffixed `--model` and `--effort` (B-06).
    """
    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary compile timeouts)
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_bin = agy_bin or _resolve_agy_binary(eff_env)
    if not resolved_bin:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "Headless `agy` binary is not installed or not found on PATH.",
            status_code=503,
        )

    t0 = time.perf_counter()
    raw_effort = eff_env.get("PLATODOOM_AGY_COMPILER_EFFORT")
    effort = str(raw_effort).strip() if raw_effort is not None else ""
    raw_model = eff_env.get("PLATODOOM_AGY_COMPILER_MODEL")
    if raw_model is None or str(raw_model).strip().lower() in ("", "default", "none"):
        model_override = ""
    else:
        model_override = str(raw_model).strip()

    # Strict mutual exclusion: NEVER pass both an effort-suffixed `--model` and `--effort` (Exit 1 bug)
    model_embeds_effort = bool(
        model_override and re.search(r"-(?:minimal|low|medium|high|xhigh|max)$", model_override, flags=re.IGNORECASE)
    )
    if model_embeds_effort and effort:
        effort = ""

    with tempfile.TemporaryDirectory(prefix="platodoom_agy_compile_") as tmp_dir:
        os.chmod(tmp_dir, 0o700)
        schema_path = os.path.join(tmp_dir, "episode_schema.json")
        with open(schema_path, "w", encoding="utf-8") as sf:
            json.dump(schema, sf)

        cmd: List[str] = [
            resolved_bin,
            "--output-format", "json",
            "--json-schema", schema_path,
            "--disable-slash-commands",
            "--dangerously-skip-permissions",
            "--print-timeout", "0s",
        ]
        if effort and not model_embeds_effort:
            cmd.extend(["--effort", effort])
        if model_override:
            cmd.extend(["--model", model_override])
        seen_dirs: set[str] = set()
        for d in (add_dirs or ()):
            d_str = str(d or "").strip()
            if d_str and os.path.isdir(d_str) and d_str not in seen_dirs:
                seen_dirs.add(d_str)
                cmd.extend(["--add-dir", d_str])
        cmd.extend(["--print", prompt])

        try:
            if subprocess_fn is not None:
                proc = subprocess_fn(
                    cmd,
                    cwd=tmp_dir,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=None,
                    env=eff_env,
                )
            else:
                popen_proc = subprocess.Popen(
                    cmd,
                    cwd=tmp_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=eff_env,
                    start_new_session=True,
                )
                try:
                    out_str, err_str = popen_proc.communicate()
                except BaseException:
                    _terminate_process_group(popen_proc)
                    raise
                proc = subprocess.CompletedProcess(cmd, int(popen_proc.returncode or 0), out_str, err_str)
        except FileNotFoundError as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` binary could not be launched: {exc}",
                status_code=503,
            ) from exc
        except Exception as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Unexpected error running headless `agy`: {exc}",
                status_code=503,
            ) from exc

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    rc = int(getattr(proc, "returncode", 1))
    stdout_str = str(getattr(proc, "stdout", "") or "")
    stderr_str = str(getattr(proc, "stderr", "") or "")
    if rc != 0:
        detail_msg = (stderr_str or stdout_str).strip()[:360]
        raise FilmsError(
            "AGY_UNAVAILABLE",
            f"Headless `agy` exited non-zero (code {rc}): {detail_msg or 'check agy login/authentication'}",
            status_code=503,
            details={"returncode": rc, "elapsed_ms": elapsed_ms},
        )

    payload = _extract_json_object_from_text(stdout_str)
    return payload, elapsed_ms


# ---------------------------------------------------------------------------
# Prompt Builders (Grounded in Locked `knightcore` Visual Bible)
# ---------------------------------------------------------------------------
def _copy_provenance_fields(src: Mapping[str, Any], dst: Dict[str, Any]) -> None:
    prov, slbl = normalize_reference_provenance(
        src.get("provenance"),
        already_stylized=src.get("already_stylized"),
        style_label=src.get("style_label"),
    )
    dst["provenance"] = prov
    dst["already_stylized"] = prov == "stylized"
    dst["style_label"] = slbl
    if src.get("provenance_override"):
        dst["provenance_override"] = str(src.get("provenance_override")).strip().lower()
    if src.get("keep_as_is") is not None:
        dst["keep_as_is"] = bool(src.get("keep_as_is"))


def _copy_visual_retention_field(
    src: Mapping[str, Any],
    dst: Dict[str, Any],
    *,
    field_label: str = "retention_mode",
) -> None:
    dst["retention_mode"] = validate_visual_retention_mode(
        src.get("retention_mode"),
        field_label=field_label,
    )


def _ref_identity_keys(ref: Mapping[str, Any]) -> List[str]:
    keys: List[str] = []
    for k in ("object_path", "gcs_uri", "drive_file_id", "id", "drive_rel_path", "drive_name", "name"):
        val = str(ref.get(k) or "").strip()
        if val:
            keys.append(f"{k}:{val}")
    for k in ("item_id", "set_id", "style_id"):
        val = str(ref.get(k) or "").strip()
        if val:
            keys.append(f"{k}:{val}")
    lbl = str(ref.get("label") or "").strip().lower()
    if lbl:
        keys.append(f"label:{lbl}")
    return keys


def _preserve_existing_clip_retention_modes(
    rebuilt_refs: List[Dict[str, Any]],
    existing_refs: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """Carries per-clip manual `retention_mode`, `frame_role`, and `keyframe_time_sec` from `existing_refs` onto `rebuilt_refs`."""
    if not rebuilt_refs or not existing_refs:
        return rebuilt_refs
    ret_by_key: Dict[str, str] = {}
    role_by_key: Dict[str, Tuple[str, Any]] = {}
    for er in existing_refs:
        if not isinstance(er, Mapping):
            continue
        rm = validate_visual_retention_mode(er.get("retention_mode"))
        role = normalize_frame_role(er.get("frame_role"))
        kf_t = er.get("keyframe_time_sec")
        for key in _ref_identity_keys(er):
            if rm != "auto":
                ret_by_key.setdefault(key, rm)
            if role != "reference":
                role_by_key.setdefault(key, (role, kf_t))
    for rr in rebuilt_refs:
        if not isinstance(rr, dict):
            continue
        existing_rm = validate_visual_retention_mode(rr.get("retention_mode"))
        if existing_rm == "auto" and ret_by_key:
            for key in _ref_identity_keys(rr):
                if key in ret_by_key:
                    rr["retention_mode"] = ret_by_key[key]
                    break
        existing_role = normalize_frame_role(rr.get("frame_role"))
        if existing_role == "reference" and role_by_key:
            for key in _ref_identity_keys(rr):
                if key in role_by_key:
                    rr["frame_role"], rr["keyframe_time_sec"] = role_by_key[key]
                    break
    return rebuilt_refs


def _copy_voice_binding_fields(src: Mapping[str, Any], dst: Dict[str, Any]) -> None:
    """Preserves optional character-chip Voice Studio binding fields (`voice_id`, `speaking`)."""
    raw_vid = src.get("voice_id")
    if raw_vid is not None and str(raw_vid).strip():
        dst["voice_id"] = str(raw_vid).strip()
    if "speaking" in src and src.get("speaking") is not None:
        dst["speaking"] = bool(src.get("speaking"))


def _normalize_subject_inputs(raw_subjects: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_subjects or [], start=1):
        if not isinstance(item, Mapping):
            continue
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix="refs/people",
            default_drive_rel_prefix="PLATODOOM_FILMS_REFS/people",
        )
        fname = coords["name"] or f"subject_{idx}.png"
        label = str(item.get("label") or f"Subject {idx}").strip()
        entry: Dict[str, Any] = {
            "label": label,
            "id": coords["id"],
            "name": fname,
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": fname,
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "people",
            "kind": "person",
        }
        _copy_provenance_fields(item, entry)
        _copy_visual_retention_field(item, entry, field_label=f"Subject reference #{idx} retention_mode")
        _copy_voice_binding_fields(item, entry)
        lp = str(item.get("local_path") or "").strip()
        if lp:
            entry["local_path"] = lp
        out.append(entry)
    return out


def _normalize_style_inputs(raw_styles: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Normalizes Style Reference images (`refs/styles/`) for Ref2VA `<Subject S>` (`attribute_transfer`)."""
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_styles or [], start=1):
        if not isinstance(item, Mapping):
            continue
        if "selected" in item and not bool(item.get("selected")):
            continue
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix="refs/styles",
            default_drive_rel_prefix="PLATODOOM_FILMS_REFS/styles",
        )
        if not coords["id"] and not coords["name"]:
            continue
        fname = coords["name"] or f"style_{idx}.png"
        style_id = str(item.get("style_id") or f"style_{idx}").strip()
        entry_st: Dict[str, Any] = {
            "style_id": style_id,
            "label": str(item.get("label") or f"Style {idx}").strip(),
            "id": coords["id"],
            "name": fname,
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": fname,
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "styles",
            "kind": "style",
        }
        if "selected" in item:
            entry_st["selected"] = bool(item.get("selected"))
        _copy_visual_retention_field(item, entry_st, field_label=f"Style reference #{idx} retention_mode")
        out.append(entry_st)
    return out


def _normalize_set_inputs(raw_sets: Sequence[Mapping[str, Any]], channel_id: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_sets or [], start=1):
        if not isinstance(item, Mapping):
            continue
        raw_cat = str(item.get("category") or "").strip().lower()
        obj_hint = str(item.get("object_path") or item.get("gcs_uri") or item.get("drive_rel_path") or "").lower()
        is_shared_scene = raw_cat == "scenes" or obj_hint.startswith("refs/scenes/") or "/scenes/" in obj_hint
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix="refs/scenes" if is_shared_scene else f"channels/{channel_id}/sets",
            default_drive_rel_prefix=(
                "PLATODOOM_FILMS_REFS/scenes"
                if is_shared_scene
                else f"PLATODOOM_FILMS/channels/{channel_id}/sets"
            ),
        )
        eff_cat = "scenes" if (is_shared_scene or str(coords.get("object_path") or "").startswith("refs/scenes/")) else "sets"
        fname = coords["name"] or f"set_{idx}.png"
        set_id = str(item.get("set_id") or f"set_{idx}").strip()
        entry_s: Dict[str, Any] = {
            "set_id": set_id,
            "label": str(item.get("label") or f"Set {idx}"),
            "id": coords["id"],
            "name": fname,
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": fname,
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": eff_cat,
            "kind": "set",
        }
        _copy_provenance_fields(item, entry_s)
        _copy_visual_retention_field(item, entry_s, field_label=f"Set reference #{idx} retention_mode")
        lp_s = str(item.get("local_path") or "").strip()
        if lp_s:
            entry_s["local_path"] = lp_s
        out.append(entry_s)
    return out


def _normalize_music_input(raw_music: Optional[Mapping[str, Any]], channel_id: str) -> Optional[Dict[str, Any]]:
    if not isinstance(raw_music, Mapping):
        return None
    coords = _extract_canonical_ref_coords(
        raw_music,
        default_gcs_prefix=f"channels/{channel_id}/music",
        default_drive_rel_prefix=f"PLATODOOM_FILMS/channels/{channel_id}/music",
    )
    if not coords["id"] and not coords["name"]:
        return None
    mix_defaults = get_knightcore_music_mix_defaults()
    raw_mix = raw_music.get("mix_config")
    if isinstance(raw_mix, Mapping):
        mix_defaults.update(raw_mix)
    return {
        "id": coords["id"],
        "name": coords["name"],
        "object_path": coords["object_path"],
        "gcs_uri": coords["gcs_uri"],
        "generation": coords["generation"],
        "drive_file_id": coords["drive_file_id"],
        "drive_name": coords["drive_name"],
        "drive_rel_path": coords["drive_rel_path"],
        "size_bytes": int(raw_music.get("size_bytes") or 0),
        "mix_config": mix_defaults,
    }


def _normalize_item_inputs(raw_items: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Normalizes physical object references (`refs/assets/{props,weapons,vehicles}`) for Ref2VA binding."""
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_items or [], start=1):
        if not isinstance(item, Mapping):
            continue
        raw_sub = str(item.get("asset_subfolder") or item.get("subfolder") or "").strip().lower()
        raw_kind = str(item.get("kind") or "").strip().lower()
        if raw_sub not in VALID_ASSET_SUBFOLDERS:
            rel_low = str(item.get("object_path") or item.get("drive_rel_path") or "").lower().replace("\\", "/")
            inferred_sub = ""
            for cand_sub in VALID_ASSET_SUBFOLDERS:
                if f"/assets/{cand_sub}/" in rel_low or rel_low.startswith(f"assets/{cand_sub}/") or rel_low.startswith(f"refs/assets/{cand_sub}/"):
                    inferred_sub = cand_sub
                    break
            raw_sub = inferred_sub or KIND_TO_ASSET_SUBFOLDER.get(raw_kind, "props")
        kind = raw_kind if raw_kind in ("weapon", "prop", "vehicle") else ASSET_SUBFOLDER_TO_KIND.get(raw_sub, "prop")
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix=f"refs/assets/{raw_sub}",
            default_drive_rel_prefix=f"PLATODOOM_FILMS_REFS/assets/{raw_sub}",
        )
        fname = coords["name"] or f"item_{idx}.png"
        item_id = str(item.get("item_id") or f"item_{idx}").strip()
        asset_label = clean_asset_label(item, fallback_kind=kind)
        entry_i: Dict[str, Any] = {
            "item_id": item_id,
            "label": str(item.get("label") or asset_label),
            "asset_label": asset_label,
            "kind": kind,
            "asset_subfolder": raw_sub,
            "id": coords["id"],
            "name": fname,
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": fname,
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(item.get("size_bytes") or 0),
            "category": "assets",
        }
        _copy_provenance_fields(item, entry_i)
        _copy_visual_retention_field(item, entry_i, field_label=f"Asset reference #{idx} retention_mode")
        if "selected" in item:
            entry_i["selected"] = bool(item.get("selected"))
        out.append(entry_i)
    return out


def _normalize_voice_inputs(raw_voices: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Normalizes standalone voice references (`refs/voices/`) for Ref2VA `<Audio 1..3>` binding."""
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_voices or [], start=1):
        if not isinstance(item, Mapping):
            continue
        validate_voice_no_retention_override(item, slot_label=f"Voice reference #{idx}")
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix="refs/voices",
            default_drive_rel_prefix="PLATODOOM_FILMS_REFS/voices",
        )
        if not coords["id"] and not coords["name"]:
            continue
        fname = coords["name"] or f"voice_{idx}.wav"
        vlbl = clean_voice_label(item, fallback=f"voice {idx}")
        raw_role = str(item.get("target_role") or "").strip().lower()
        target_role = "narrator" if raw_role == "narrator" else "subject"
        raw_slot = item.get("target_subject_slot")
        target_slot: Optional[int] = None
        if target_role != "narrator" and raw_slot is not None and str(raw_slot).strip() != "":
            try:
                parsed_slot = int(raw_slot)
                if parsed_slot >= 1:
                    target_slot = parsed_slot
            except (TypeError, ValueError):
                target_slot = None
        raw_dur = item.get("duration_sec")
        dur_val: Optional[float] = None
        if raw_dur is not None and raw_dur != "":
            try:
                dur_f = float(raw_dur)
                if dur_f > 0:
                    dur_val = round(dur_f, 2)
            except (TypeError, ValueError):
                dur_val = None
        entry_v: Dict[str, Any] = {
            "voice_id": str(item.get("voice_id") or f"voice_{idx}").strip(),
            "label": str(item.get("label") or vlbl).strip(),
            "voice_label": vlbl,
            "kind": "voice",
            "category": "voices",
            "id": coords["id"],
            "name": fname,
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": fname,
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(item.get("size_bytes") or 0),
            "duration_sec": dur_val,
            "target_role": target_role,
            "target_subject_id": str(item.get("target_subject_id") or "").strip() or None,
            "target_subject_slot": target_slot,
            "language": normalize_voice_language(item.get("language")),
        }
        if "selected" in item:
            entry_v["selected"] = bool(item.get("selected"))
        else:
            entry_v["selected"] = True
        out.append(entry_v)
    return out


_AT_MENTION_RE = re.compile(r"(?<![A-Za-z0-9._-])@([A-Za-z0-9][A-Za-z0-9_.-]{0,120})")


def _extract_at_mentions(text: str) -> List[str]:
    out: List[str] = []
    for m in _AT_MENTION_RE.finditer(str(text or "")):
        tok = m.group(1).strip().rstrip(".,;:!?").lower()
        if tok and tok not in out:
            out.append(tok)
    return out


def _matches_ref_token(entity: Mapping[str, Any], token: str) -> bool:
    key = str(token or "").strip().lstrip("@").lower()
    if not key:
        return False
    fname = str(entity.get("drive_name") or entity.get("name") or "").strip().lower()
    stem = os.path.splitext(fname)[0].lower() if fname else ""
    albl = str(entity.get("voice_label") or entity.get("asset_label") or entity.get("label") or "").strip().lower()
    albl_slug = re.sub(r"[\s_-]+", "_", albl)
    stem_slug = re.sub(r"[\s_-]+", "_", stem)
    key_slug = re.sub(r"[\s_-]+", "_", key)
    candidates = {
        str(entity.get("drive_file_id") or "").strip().lower(),
        str(entity.get("id") or "").strip().lower(),
        str(entity.get("item_id") or "").strip().lower(),
        str(entity.get("voice_id") or "").strip().lower(),
        str(entity.get("set_id") or "").strip().lower(),
        fname,
        stem,
        albl,
        albl_slug,
        stem_slug,
        f"{entity.get('asset_subfolder', '')}/{fname}".strip("/").lower(),
        f"{entity.get('asset_subfolder', '')}/{stem}".strip("/").lower(),
        f"voices/{fname}".lower() if entity.get("kind") == "voice" else "",
        f"voices/{stem}".lower() if entity.get("kind") == "voice" else "",
    }
    candidates.discard("")
    return key in candidates or key_slug in candidates


def _resolve_seed_bound_voices(
    *,
    seed: Optional[Mapping[str, Any]],
    premise_text: str,
    available_voices: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Resolves voice references for a clip:
      1. Explicit `@mention` tags in `seed.text` or `premise_text` matching a voice filename/label.
      2. Voices explicitly selected by the operator in the UI (`selected=True`).
    """
    if not available_voices:
        return []
    matched: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add_voice(v: Mapping[str, Any]) -> None:
        uid = str(v.get("drive_file_id") or v.get("drive_name") or v.get("voice_id"))
        if uid not in seen_ids:
            seen_ids.add(uid)
            matched.append(dict(v))

    combined_text = f"{seed.get('text', '') if isinstance(seed, Mapping) else ''} {premise_text}".strip()
    for mention in _extract_at_mentions(combined_text):
        for v in available_voices:
            if _matches_ref_token(v, mention):
                _add_voice(v)
                break

    for v in available_voices:
        if v.get("selected") is True:
            _add_voice(v)

    return matched


def _preassign_clip_voice_references(
    *,
    clip_count: int,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]],
    premise: str,
    voices: Sequence[Mapping[str, Any]],
    clip_refs_plan: Sequence[Sequence[Mapping[str, Any]]],
) -> List[List[Dict[str, Any]]]:
    """
    Deterministically assigns compacted `<Audio 1..M>` voice references (`0 <= M <= 3`,
    `K + M <= 12`, total known duration `<= 15s`) per clip, auto-pairing to `<Subject N>`
    or `narrator` with global speaker IDs `S1..SM`.
    """
    plan: List[List[Dict[str, Any]]] = []
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        seed_text = str(sd.get("text") or "") if isinstance(sd, Mapping) else str(premise or "")
        combined_text = f"{seed_text} {premise}".strip()
        c_refs = list(clip_refs_plan[idx - 1]) if idx - 1 < len(clip_refs_plan) else []
        bound = _resolve_seed_bound_voices(seed=sd, premise_text=combined_text, available_voices=voices)
        norm_voices = normalize_voice_references(bound, visual_references=c_refs) if bound else []
        plan.append(norm_voices)
    return plan


def _resolve_seed_bound_items(
    *,
    seed: Optional[Mapping[str, Any]],
    premise_text: str,
    available_items: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Strictly opt-in resolution of physical weapon/prop/vehicle items for a clip:
      1. Explicit `seed.pinned_assets` matched in order against `available_items`.
      2. Explicit `@mention` tags in `seed.text` or `premise_text` (e.g. `@rpg_launcher`).
      3. Items explicitly marked `selected=True` by the operator in the UI.
      4. Never auto-attaches assets via background keyword/regex scanning.
    """
    if not available_items:
        return []

    matched: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add_item(it: Mapping[str, Any]) -> None:
        uid = str(it.get("drive_file_id") or it.get("drive_name") or it.get("item_id"))
        if uid not in seen_ids:
            seen_ids.add(uid)
            matched.append(dict(it))

    # 1. Explicit seed.pinned_assets
    if isinstance(seed, Mapping) and isinstance(seed.get("pinned_assets"), (list, tuple)):
        for pin in seed["pinned_assets"]:
            for it in available_items:
                if _matches_ref_token(it, str(pin)):
                    _add_item(it)
                    break

    # 2. Explicit @mention in seed text or custom premise text
    combined_text = f"{seed.get('text', '') if isinstance(seed, Mapping) else ''} {premise_text}".strip()
    for mention in _extract_at_mentions(combined_text):
        for it in available_items:
            if _matches_ref_token(it, mention):
                _add_item(it)
                break

    # 3. Explicitly selected items from UI (`selected=True`)
    for it in available_items:
        if it.get("selected") is True:
            _add_item(it)

    return matched


def _extract_channel_toggles(
    channel_manifest: Mapping[str, Any],
    request: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, str, str]:
    req = request if isinstance(request, Mapping) else {}
    sb = channel_manifest.get("style_bible") if isinstance(channel_manifest.get("style_bible"), Mapping) else {}

    if "dialogue_mode" in req and req.get("dialogue_mode") is not None:
        dm = validate_dialogue_mode(req["dialogue_mode"], field_label="request dialogue_mode") or "non_verbal_only"
    else:
        raw_dm = channel_manifest.get("dialogue_mode") or sb.get("dialogue_mode") or "non_verbal_only"
        dm = validate_dialogue_mode(raw_dm, field_label="channel dialogue_mode", default="non_verbal_only") or "non_verbal_only"

    mm = str(req.get("music_mode") or channel_manifest.get("music_mode") or sb.get("music_mode") or "external_bed_only").strip().lower()
    if mm not in VALID_MUSIC_MODES:
        mm = "external_bed_only"

    em_raw = req.get("episode_mode")
    if em_raw is not None and str(em_raw).strip():
        em = str(em_raw).strip().lower()
    elif req.get("multi_scenario") is not None:
        em = "multi_scenario_montage" if bool(req.get("multi_scenario")) else "continuous_narrative"
    else:
        em = str(channel_manifest.get("episode_mode") or sb.get("episode_mode") or "multi_scenario_montage").strip().lower()
    if em not in VALID_EPISODE_MODES:
        em = "multi_scenario_montage"

    return dm, mm, em


def _preassign_clip_references(
    *,
    clip_count: int,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]],
    premise: str,
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    styles: Sequence[Mapping[str, Any]] = (),
) -> List[List[Dict[str, Any]]]:
    """
    Deterministically assigns compacted `<Picture 1..K>` / `<Subject 1..K>` references for each clip
    preserving ALL operator-selected references (`person` -> `weapon`/`prop`/`vehicle` -> `set` -> `style`),
    failing fast if a clip would exceed MiniMax-H3's 9-visual ceiling (`MAX_REFS_PER_CLIP`).
    """
    plan: List[List[Dict[str, Any]]] = []
    subj_list = [dict(s) for s in (subjects or [])]
    set_list = [dict(st) for st in (sets or [])]
    style_list = [dict(sty) for sty in (styles or [])]
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        seed_text = str(sd.get("text") or "") if isinstance(sd, Mapping) else str(premise or "")
        combined_text = f"{seed_text} {premise}".strip()

        chosen_subjs: List[Dict[str, Any]] = [dict(s) for s in subj_list]
        bound_items = _resolve_seed_bound_items(seed=sd, premise_text=combined_text, available_items=items)
        chosen_sets: List[Dict[str, Any]] = [dict(st) for st in set_list]
        chosen_styles: List[Dict[str, Any]] = [dict(sty) for sty in style_list]

        clip_refs: List[Dict[str, Any]] = []
        slot = 1
        for s in chosen_subjs:
            entry_s: Dict[str, Any] = {
                "picture_slot": slot,
                "kind": "person",
                "label": s["label"],
                "drive_file_id": s["drive_file_id"],
                "drive_name": s["drive_name"],
                "object_path": s.get("object_path") or "",
                "gcs_uri": s.get("gcs_uri") or "",
                "category": "people",
                "drive_rel_path": s["drive_rel_path"],
            }
            _copy_provenance_fields(s, entry_s)
            _copy_visual_retention_field(s, entry_s, field_label=f"Clip {idx} subject #{slot} retention_mode")
            _copy_voice_binding_fields(s, entry_s)
            clip_refs.append(entry_s)
            slot += 1
        for it in bound_items:
            entry_it: Dict[str, Any] = {
                "picture_slot": slot,
                "kind": it["kind"],
                "label": it.get("label") or it["asset_label"],
                "asset_label": it["asset_label"],
                "asset_subfolder": it["asset_subfolder"],
                "item_id": it["item_id"],
                "drive_file_id": it["drive_file_id"],
                "drive_name": it["drive_name"],
                "object_path": it.get("object_path") or "",
                "gcs_uri": it.get("gcs_uri") or "",
                "category": "assets",
                "drive_rel_path": it["drive_rel_path"],
            }
            _copy_provenance_fields(it, entry_it)
            _copy_visual_retention_field(it, entry_it, field_label=f"Clip {idx} asset #{slot} retention_mode")
            clip_refs.append(entry_it)
            slot += 1
        for st in chosen_sets:
            entry_st_ref: Dict[str, Any] = {
                "picture_slot": slot,
                "kind": "set",
                "label": st.get("label") or st["set_id"],
                "set_id": st["set_id"],
                "drive_file_id": st["drive_file_id"],
                "drive_name": st["drive_name"],
                "object_path": st.get("object_path") or "",
                "gcs_uri": st.get("gcs_uri") or "",
                "category": "sets",
                "drive_rel_path": st["drive_rel_path"],
            }
            _copy_visual_retention_field(st, entry_st_ref, field_label=f"Clip {idx} set #{slot} retention_mode")
            clip_refs.append(entry_st_ref)
            slot += 1
        for sty in chosen_styles:
            entry_sty_ref: Dict[str, Any] = {
                "picture_slot": slot,
                "kind": "style",
                "label": sty.get("label") or sty["style_id"],
                "style_id": sty["style_id"],
                "drive_file_id": sty["drive_file_id"],
                "drive_name": sty["drive_name"],
                "object_path": sty.get("object_path") or "",
                "gcs_uri": sty.get("gcs_uri") or "",
                "category": "styles",
                "drive_rel_path": sty["drive_rel_path"],
            }
            _copy_visual_retention_field(sty, entry_sty_ref, field_label=f"Clip {idx} style #{slot} retention_mode")
            clip_refs.append(entry_sty_ref)
            slot += 1
        if len(clip_refs) > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                (
                    f"Clip {idx} has {len(clip_refs)} selected visual references "
                    f"({len(chosen_subjs)} people, {len(bound_items)} assets, {len(chosen_sets)} sets, {len(chosen_styles)} styles; "
                    f"Style Reference images count toward MiniMax-H3's {MAX_REFS_PER_CLIP}-visual ceiling). "
                    f"Deselect {len(clip_refs) - MAX_REFS_PER_CLIP} reference(s) and try again."
                ),
                status_code=400,
            )
        plan.append(clip_refs)
    return plan


def _format_ref_slot_for_llm(
    slot: int,
    r: Mapping[str, Any],
    *,
    visual_style: Optional[Mapping[str, Any]] = None,
    subject_slot: Optional[int] = None,
) -> str:
    """Formats a reference slot for the LLM with role, independent `<Subject s>` vs pinned `<Picture k>`, provenance, and locked retention marker."""
    raw_k = str(r.get("kind") or "").strip().lower()
    raw_cat = str(r.get("category") or "").strip().lower()
    obj_path = str(r.get("object_path") or r.get("drive_rel_path") or "").strip().lower()
    frame_role = normalize_frame_role(r.get("frame_role"))
    ret_info = resolve_effective_visual_retention(r, visual_style)
    locked_marker = ret_info["locked_marker"]
    pin_tag = "OPERATOR-PINNED OVERRIDE" if ret_info["is_manual_override"] else "AUTO-LOCKED"

    marker_guidance = {
        "fully_preserved": "preserve full appearance and features directly from the reference",
        "partially_preserved": "retain core identity or layout anchors while adapting secondary surface traits consistently",
        "attribute_transfer": "apply selected visual attributes or rendering treatment onto the target scene or specified target subject",
        "weak_reference": "draw loose compositional, atmospheric, or color-mood inspiration",
    }[locked_marker]
    lock_clause = f"| locked_marker: {locked_marker} ({pin_tag}; {marker_guidance})"

    if frame_role == "start_frame":
        return (
            f"    - <Picture {slot}> | role: start_frame | anchor: \"the shot begins from <Picture {slot}>\" {lock_clause}"
        )
    if frame_role == "middle_frame":
        t_val = r.get("keyframe_time_sec")
        t_str = f" @ {float(t_val):.1f}s" if t_val is not None else ""
        return (
            f"    - <Picture {slot}> | role: middle_frame{t_str} | anchor: \"the shot's keyframe corresponds to <Picture {slot}>\" {lock_clause}"
        )
    if frame_role == "end_frame":
        return (
            f"    - <Picture {slot}> | role: end_frame | anchor: \"the shot ends on <Picture {slot}>\" {lock_clause}"
        )

    s_ord = subject_slot if subject_slot is not None else slot

    if raw_k == "style" or raw_cat == "styles" or "/styles/" in obj_path or obj_path.startswith("refs/styles/"):
        return f"    - <Subject {s_ord}> -> <Picture {slot}> | role: visual style {lock_clause}"

    is_stylized = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))
    prov_info = resolve_effective_clip_provenance(r, visual_style)
    prov_tag = (
        f" | provenance: {prov_info['provenance']}"
        if is_stylized
        else ""
    )

    if raw_k in ("weapon", "prop", "vehicle"):
        albl = str(r.get("asset_label") or r.get("label") or raw_k).strip()
        return f"    - <Subject {s_ord}> -> <Picture {slot}> | role: {raw_k} ({albl}){prov_tag} {lock_clause}"

    if raw_k == "set":
        return f"    - <Subject {s_ord}> -> <Picture {slot}> | role: environment{prov_tag} {lock_clause}"

    return f"    - <Subject {s_ord}> -> <Picture {slot}> | role: character{prov_tag} {lock_clause}"


def _format_voice_slot_for_llm(v: Mapping[str, Any]) -> str:
    """Formats a voice reference slot `<Audio j>` for the LLM with its assigned speaker & language."""
    aslot = int(v.get("audio_slot") or 1)
    spk = str(v.get("speaker_id") or f"S{aslot}")
    lang = str(v.get("language") or "English")
    if v.get("target_role") == "subject" and v.get("target_subject_slot"):
        tslot = int(v["target_subject_slot"])
        return f"    - <Audio {aslot}> -> <Subject {tslot}> ({spk}), {lang}"
    return f"    - <Audio {aslot}> -> off-screen narrator ({spk}), {lang}"


def _dialogue_word_pacing_hint(
    num_frames: int,
    *,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
) -> Tuple[int, float, str]:
    if chain_from_previous:
        vis_frames = effective_clip_visible_frames(
            int(num_frames),
            chain_from_previous=True,
            continuation=continuation,
        )
    else:
        vis_frames = snap_clip_num_frames(num_frames, default=CLIP_NUM_FRAMES)
    dur = clip_duration_for_frames(vis_frames)
    if vis_frames <= 56:
        hint = "~4-7 spoken words (1 short punchy line)"
    elif vis_frames <= 73:
        hint = "~6-10 spoken words (1 crisp line)"
    elif vis_frames <= 90:
        hint = "~8-13 spoken words (1 line or quick 2-beat exchange)"
    elif vis_frames <= 107:
        hint = "~9-15 spoken words (1-2 crisp lines)"
    elif vis_frames <= 124:
        hint = "~12-18 spoken words (1-2 crisp lines)"
    elif vis_frames <= 170:
        hint = "~14-22 spoken words (2 crisp lines)"
    elif vis_frames <= 215:
        hint = "~18-28 spoken words (2-3 natural lines/exchanges)"
    elif vis_frames <= 265:
        hint = "~22-34 spoken words (2-4 natural lines/exchanges)"
    elif vis_frames <= 320:
        hint = "~28-42 spoken words (3-5 natural lines/exchanges)"
    else:
        hint = "~32-50 spoken words (3-6 natural lines/exchanges)"
    return vis_frames, dur, hint


def _resolve_inherited_previous_camera(
    previous_clip: Optional[Mapping[str, Any]],
    cam_bank: Sequence[Mapping[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Deterministically recovers Clip `i-1`'s camera framing dict `{id, label, text}` for chained inheritance."""
    if not isinstance(previous_clip, Mapping):
        return None
    bank = [dict(c) for c in (cam_bank or ()) if isinstance(c, Mapping)]
    prev_cam_id = str(previous_clip.get("camera_style_id") or "").strip()
    prev_cam_label = str(previous_clip.get("camera_style_label") or "").strip()
    prev_cam_motion = str(previous_clip.get("camera_motion") or "").strip()
    if prev_cam_id:
        matched = next((c for c in bank if str(c.get("id") or "").strip() == prev_cam_id), None)
        if matched is not None:
            return dict(matched)
        lbl = prev_cam_label or prev_cam_motion or prev_cam_id
        return {"id": prev_cam_id, "label": lbl, "text": lbl}
    cand_label = prev_cam_label or prev_cam_motion
    if cand_label:
        cand_low = cand_label.lower()
        matched = next((c for c in bank if str(c.get("label") or "").strip().lower() == cand_low), None)
        if matched is not None:
            return dict(matched)
        return {"id": "", "label": cand_label, "text": cand_label}
    return None


def _build_start_frame_continuity_instructions(
    layout: Mapping[str, Any],
    *,
    dialogue_mode: str = "non_verbal_only",
) -> str:
    """
    When a clip combines a pinned `start_frame` (`<Picture k>`) with character `person` references
    (`<Subject 1..S>`), emits explicit Start-Frame scale, environment, and acoustics continuity
    guidance so MiniMax-H3 stays inside `<Picture k>`'s world instead of cutting to studio backdrops.
    """
    entries = list(layout.get("entries") or []) if isinstance(layout, Mapping) else []
    start_entry = next((e for e in entries if e.get("frame_role") == "start_frame"), None)
    person_entries = [
        e for e in entries
        if e.get("subject_slot") is not None and str(e.get("kind") or "").lower() == "person"
    ]
    if start_entry is None or not person_entries:
        return ""
    kf_tag = f"<Picture {start_entry['picture_slot']}>"
    person_tags = ", ".join(f"<Subject {e['subject_slot']}>" for e in person_entries)
    lines = [
        f"START-FRAME CONTINUITY ({kf_tag} + {person_tags}):",
        f"- Open `[Shot 1]` inside {kf_tag}'s visible environment, lighting, and palette using `the shot begins from {kf_tag}`.",
        f"- Ground {person_tags} directly inside {kf_tag}'s physical space, bridging distance through natural movement or smooth camera push-in.",
        f"- Ground `overall_soundscape` strictly in {kf_tag}'s visible setting acoustics.",
    ]
    if str(dialogue_mode or "").strip().lower() == "dialogue_allowed":
        lines.append(
            f"- Unfold spoken `<d>...</d>` exchanges directly inside {kf_tag}'s environment alongside {person_tags}."
        )
    return "\n".join(lines)


def _format_previous_clip_continuity_block(
    previous_clip: Optional[Mapping[str, Any]],
    *,
    prev_clip_index: int,
    current_refs: Sequence[Mapping[str, Any]] = (),
    window_duration_sec: Optional[float] = None,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
    selected_camera: Optional[Mapping[str, Any]] = None,
    camera_explicitly_changed: bool = False,
) -> str:
    """
    Builds an overlap-aligned, camera-aware, anti-teleport preceding-clip continuity block
    for chained clip compilation & single-clip re-roll (FS-038 §2.2).
    """
    eff_ov = int(overlap_frames) if overlap_frames is not None else CONTINUATION_OVERLAP_FRAMES
    ov_sec = float(eff_ov) / float(CLIP_FPS)
    ov_tc = f"00:{ov_sec:06.3f}"
    min_cut_sec = round(ov_sec + SHOT_END_MIN_REMAINING_SEC, 3)
    min_cut_tc = f"00:{min_cut_sec:06.3f}"

    timeline_lines = [
        f"- Hidden Overlap Window (`00:00.000–{ov_tc}`, {eff_ov}f): Physically occupied by Clip #{prev_clip_index}'s ending latent tail (discarded during splice). `[Shot 1]` MUST continue directly inside Clip #{prev_clip_index}'s ending subject pose, facing direction, lighting, and location across `00:00.000–{ov_tc}` before progressing into this clip's new beat after `{ov_tc}`.",
    ]
    if window_duration_sec is not None:
        win_sec = float(window_duration_sec)
        max_cut_sec = max(min_cut_sec, round(win_sec - SHOT_END_MIN_REMAINING_SEC, 2))
        timeline_lines.append(
            f"- Sampled Window & Timed-Cut Bounds: Full sampled timeline spans `00:00.000` to `{win_sec:.2f}s`. Every `[Shot N] At MM:SS.mmm` (`N >= 2`) MUST lie strictly within `[{min_cut_tc}, {max_cut_sec:.2f}s]`."
        )

    if not isinstance(previous_clip, Mapping):
        return "\n".join(
            [
                f"PRECEDING CLIP CONTINUITY CONTEXT (CLIP #{prev_clip_index}):",
                *timeline_lines,
                "- Maintain Clip #{0}'s ending camera vantage and direction continuously across the `00:00.000–{1}` handoff.".format(
                    prev_clip_index, ov_tc
                ),
            ]
        )

    prev_sound = str(previous_clip.get("sfx_notes") or "").strip()
    prev_prompt = str(previous_clip.get("prompt") or "").strip()
    if prev_prompt and is_ref2va_prompt(prev_prompt) and not prev_sound:
        try:
            psec = parse_ref2va_sections(prev_prompt)
            prev_sound = psec.get("overall_soundscape", "").strip()
        except Exception:
            pass

    def _env_key(r: Mapping[str, Any]) -> Optional[str]:
        rk = str(r.get("kind") or "").strip().lower()
        rrole = normalize_frame_role(r.get("frame_role"))
        if rk == "set" or rrole in PINNED_KEYFRAME_ROLES:
            ident = str(
                r.get("object_path")
                or r.get("gcs_object_path")
                or r.get("drive_file_id")
                or r.get("id")
                or r.get("name")
                or r.get("drive_name")
                or ""
            ).strip().lower()
            return ident or None
        return None

    prev_refs_summary: List[str] = []
    prev_env_keys: set[str] = set()
    for r in (previous_clip.get("references") or []):
        if not isinstance(r, Mapping):
            continue
        rname = str(r.get("name") or r.get("label") or r.get("drive_name") or "").strip()
        rkind = str(r.get("kind") or "ref").strip()
        rrole = normalize_frame_role(r.get("frame_role"))
        prev_refs_summary.append(f"{rname or rkind} ({rkind}, {rrole})")
        ek = _env_key(r)
        if ek:
            prev_env_keys.add(ek)

    cur_new_envs: List[str] = []
    for r in (current_refs or ()):
        if not isinstance(r, Mapping):
            continue
        ek = _env_key(r)
        if ek and ek not in prev_env_keys:
            cur_new_envs.append(str(r.get("name") or r.get("label") or r.get("drive_name") or ek))

    prev_cam_label = str(
        previous_clip.get("camera_style_label")
        or previous_clip.get("camera_motion")
        or previous_clip.get("camera_style_id")
        or ""
    ).strip()
    sel_cam_label = (
        str(selected_camera.get("label") or selected_camera.get("text") or selected_camera.get("id") or "").strip()
        if isinstance(selected_camera, Mapping)
        else ""
    )

    prev_dur = previous_clip.get("duration_sec") or clip_duration_for_frames(int(previous_clip.get("num_frames") or CLIP_NUM_FRAMES))
    lines = [
        f"PRECEDING CLIP CONTINUITY CONTEXT (CLIP #{prev_clip_index}, {prev_dur}s):",
        *timeline_lines,
    ]
    if prev_cam_label:
        lines.append(f"- Preceding Clip Camera Framing: {prev_cam_label}")
    if camera_explicitly_changed and sel_cam_label:
        lines.append(
            f"- Camera Transition Directive (Operator Requested Change to '{sel_cam_label}'): "
            f"Open `[Shot 1]` from Clip #{prev_clip_index}'s ending camera vantage across `00:00.000–{ov_tc}`, "
            f"then transition smoothly into '{sel_cam_label}' via continuous camera motion or an intentional timed `[Shot 2] At MM:SS.mmm` cut strictly `>= {min_cut_tc}`."
        )
    else:
        lines.append(
            f"- Camera Continuity Directive: Preserve Clip #{prev_clip_index}'s camera vantage, lens perspective, and facing direction continuously across `00:00.000–{ov_tc}` (no sudden 180-degree camera flip at `00:00.000`)."
        )
    if cur_new_envs:
        lines.append(
            f"- Location Transition Continuity (New Environment Attached: {', '.join(cur_new_envs)}): "
            f"Do not teleport instantaneously into the new set at `00:00.000`. Either carry the characters physically out of Clip #{prev_clip_index}'s ending space into the new environment after `{ov_tc}` inside `[Shot 1]`, "
            f"OR sustain Clip #{prev_clip_index}'s ending motion and setting past `{min_cut_tc}` before cutting cleanly into the new environment on a timed `[Shot 2] At MM:SS.mmm` (`>= {min_cut_tc}`)."
        )
    if prev_refs_summary:
        lines.append(f"- Preceding Clip References: {', '.join(prev_refs_summary)}")
    if prev_sound:
        lines.append(f"- Preceding Clip Soundscape: {prev_sound}")
    return "\n".join(lines)


def _compute_dialogue_line_overlaps(lines: Sequence[Mapping[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """Computes per-line simultaneous overlap metadata (`compound_speaker_tag` like `(S1,S2)`)."""
    def _tag_sort_key(tag: str) -> Tuple[int, str]:
        m = re.match(r"^S(\d+)$", tag)
        return (int(m.group(1)), tag) if m else (10**9, tag)

    n = len(lines)
    adj: Dict[int, List[int]] = {i: [] for i in range(n)}
    for i in range(n):
        si = lines[i].get("start_offset_sec")
        ei = lines[i].get("end_offset_sec")
        if ei is None and si is not None and lines[i].get("duration_sec") is not None:
            ei = float(si) + float(lines[i]["duration_sec"])
        if si is None or ei is None:
            continue
        si_f, ei_f = float(si), float(ei)
        for j in range(i + 1, n):
            sj = lines[j].get("start_offset_sec")
            ej = lines[j].get("end_offset_sec")
            if ej is None and sj is not None and lines[j].get("duration_sec") is not None:
                ej = float(sj) + float(lines[j]["duration_sec"])
            if sj is None or ej is None:
                continue
            sj_f, ej_f = float(sj), float(ej)
            if max(si_f, sj_f) < min(ei_f, ej_f) - 1e-4:
                adj[i].append(j)
                adj[j].append(i)

    out: Dict[int, Dict[str, Any]] = {}
    for i, nbrs in adj.items():
        if not nbrs:
            continue
        involved = sorted({i, *nbrs})
        tags = sorted({str(lines[k].get("speaker_tag") or f"S{k + 1}") for k in involved}, key=_tag_sort_key)
        out[i] = {
            "overlapping_indices": [k for k in involved if k != i],
            "speaker_tags": tags,
            "compound_speaker_tag": "(" + ",".join(tags) + ")",
        }
    return out


def build_locked_dialogue_prose_lines(
    dialogue_track: Mapping[str, Any],
    *,
    overlap_metadata: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Deterministic chronological prose composer for `dialogue_track.mode == 'voice_studio_locked'`
    (FS-043 §5 #2–#3):
      - Opening closed-mouth cue when `lines[0].start_offset_sec >= 0.50s`
      - Exact `<Subject N> (Sx)` or `The off-screen narrator (Sx)` attribution with compound
        `(S1,S2)` overlap notation and verbatim `<d>[Language] ...</d>` blocks
      - Explicit lip-closure cues on every silent gap `>= 0.40s` and at clip tail
      - Zero `<Audio N>` tokens and positive clean-frame wording (ComfyUI `#18311`)
    """
    lines = [ln for ln in (dialogue_track.get("lines") or ()) if isinstance(ln, Mapping)]
    if not lines:
        return ""
    if isinstance(overlap_metadata, Mapping) and isinstance(overlap_metadata.get("line_overlaps"), Mapping):
        line_overlaps = dict(overlap_metadata["line_overlaps"])
    else:
        line_overlaps = _compute_dialogue_line_overlaps(lines)

    clip_dur = float(dialogue_track.get("clip_duration_sec") or 0.0)
    parts: List[str] = []

    start0 = float(lines[0].get("start_offset_sec") or 0.0)
    if start0 >= DIALOGUE_OPENING_SILENCE_CUE_THRESHOLD_SEC - 1e-6:
        first_spk = (
            f"<Subject {int(lines[0]['subject_slot'])}>"
            if lines[0].get("speaker_type") == "character" and lines[0].get("subject_slot") is not None
            else "the dialogue"
        )
        parts.append(
            f"[t=0.00..{start0:.2f}s] During the opening beat, on-screen characters keep their mouths closed "
            f"in silence before {first_spk} begins speaking."
        )

    running_max_end = 0.0
    had_on_screen_before_gap = False
    for i, ln in enumerate(lines):
        start_i = float(ln.get("start_offset_sec") or 0.0)
        end_i = float(
            ln.get("end_offset_sec")
            if ln.get("end_offset_sec") is not None
            else (start_i + float(ln.get("duration_sec") or 0.0))
        )
        running_max_end = max(running_max_end, end_i)
        spk_tag = str(ln.get("speaker_tag") or f"S{i + 1}")
        lang = normalize_voice_language(ln.get("language"))
        canon_text = canonicalize_dialogue_spoken_text(str(ln.get("spoken_text") or ""))
        ov = line_overlaps.get(i)
        ov_clause = f", speaking in overlapping dialogue {ov['compound_speaker_tag']}," if ov else ""

        if str(ln.get("speaker_type") or "") == "character" and ln.get("subject_slot") is not None:
            subj = int(ln["subject_slot"])
            had_on_screen_before_gap = True
            if ov_clause:
                parts.append(
                    f"[t={start_i:.2f}..{end_i:.2f}s] <Subject {subj}> ({spk_tag}){ov_clause} "
                    f"says, <d>[{lang}] {canon_text}</d>"
                )
            else:
                parts.append(
                    f"[t={start_i:.2f}..{end_i:.2f}s] <Subject {subj}> ({spk_tag}) "
                    f"says, <d>[{lang}] {canon_text}</d>"
                )
        else:
            if ov_clause:
                parts.append(
                    f"[t={start_i:.2f}..{end_i:.2f}s] The off-screen narrator ({spk_tag}){ov_clause} "
                    f"says in an off-screen voiceover: <d>[{lang}] {canon_text}</d> "
                    "while on-screen characters' lips remain closed."
                )
            else:
                parts.append(
                    f"[t={start_i:.2f}..{end_i:.2f}s] The off-screen narrator ({spk_tag}) "
                    f"says in an off-screen voiceover: <d>[{lang}] {canon_text}</d> "
                    "while on-screen characters' lips remain closed."
                )

        if i + 1 < len(lines):
            next_start = float(lines[i + 1].get("start_offset_sec") or 0.0)
            gap = next_start - running_max_end
            if had_on_screen_before_gap and gap >= DIALOGUE_GAP_LIP_CLOSURE_THRESHOLD_SEC - 1e-6:
                parts.append(
                    f"[t={running_max_end:.2f}..{next_start:.2f}s] On-screen characters close their lips "
                    "naturally during the silent pause."
                )
                had_on_screen_before_gap = False

    tail_end = max(clip_dur, running_max_end)
    if tail_end > running_max_end + 1e-4:
        parts.append(
            f"[t={running_max_end:.2f}..{tail_end:.2f}s] After finishing speech, on-screen characters close "
            "their lips naturally through the end of the clip in a clean unobstructed frame."
        )
    else:
        parts.append(
            "After finishing speech, on-screen characters close their lips naturally in a clean unobstructed frame."
        )
    return " ".join(parts)


def _sanitize_negative_subtitle_phrasing(text: str) -> str:
    """
    Replaces negative subtitle/caption phrasing (`'no subtitles'`, `'without captions'`, etc.,
    ComfyUI `#18311`) with positive `'clean unobstructed frame'` wording strictly OUTSIDE
    `<d>...</d>` spoken dialogue spans so character speech is preserved byte-for-byte.
    """
    raw = str(text or "")
    if not raw:
        return raw

    out_chunks: List[str] = []
    cursor = 0
    for m in _DIALOGUE_TAG_BLOCK_RE.finditer(raw):
        outside = raw[cursor : m.start()]
        if outside:
            cleaned = _NEGATIVE_SUBTITLE_PHRASE_RE.sub("clean unobstructed frame", outside)
            cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
            out_chunks.append(cleaned)
        out_chunks.append(m.group(0))
        cursor = m.end()

    tail = raw[cursor:]
    if tail:
        cleaned = _NEGATIVE_SUBTITLE_PHRASE_RE.sub("clean unobstructed frame", tail)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        out_chunks.append(cleaned)
    return "".join(out_chunks)


def _sanitize_section_negative_subtitle(raw_val: Any) -> Any:
    if raw_val is None:
        return None
    if isinstance(raw_val, str):
        return _sanitize_negative_subtitle_phrasing(raw_val)
    if isinstance(raw_val, (list, tuple)):
        return [_sanitize_negative_subtitle_phrasing(str(item)) for item in raw_val]
    return raw_val


def _extract_request_clip_dialogue_tracks(
    request: Mapping[str, Any],
    clip_count: int,
) -> List[Optional[Mapping[str, Any]]]:
    raw_by_list = request.get("clip_dialogue_tracks")
    raw_clips = request.get("clips")
    out: List[Optional[Mapping[str, Any]]] = []
    for i in range(int(clip_count)):
        dt: Optional[Mapping[str, Any]] = None
        if isinstance(raw_by_list, (list, tuple)) and i < len(raw_by_list) and raw_by_list[i] is not None:
            dt = raw_by_list[i]
        elif (
            isinstance(raw_clips, (list, tuple))
            and i < len(raw_clips)
            and isinstance(raw_clips[i], Mapping)
            and raw_clips[i].get("dialogue_track") is not None
        ):
            dt = raw_clips[i].get("dialogue_track")
        out.append(dt)
    return out


def _extract_request_clip_list_field(
    request: Mapping[str, Any],
    *,
    list_key: str,
    clip_key: str,
    clip_count: int,
) -> List[Any]:
    raw_by_list = request.get(list_key)
    raw_clips = request.get("clips")
    out: List[Any] = []
    for i in range(int(clip_count)):
        val: Any = None
        if isinstance(raw_by_list, (list, tuple)) and i < len(raw_by_list) and raw_by_list[i] is not None:
            val = raw_by_list[i]
        elif (
            isinstance(raw_clips, (list, tuple))
            and i < len(raw_clips)
            and isinstance(raw_clips[i], Mapping)
            and raw_clips[i].get(clip_key) is not None
        ):
            val = raw_clips[i].get(clip_key)
        out.append(val)
    return out


def _build_dialogue_instructions(
    dialogue_mode: str,
    voice_items: Sequence[Mapping[str, Any]] = (),
    *,
    num_frames: int = CLIP_NUM_FRAMES,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: str = "native",
    voice_swap: Optional[Mapping[str, Any]] = None,
    director_mode: bool = False,
) -> str:
    """
    Pure Native MiniMax-H3 Official Dialogue Instruction Builder (FS-050 §3.4 & §3.5):
      - Fails fast with `RETIRED_VOICE_MODE` on any retired voice mode, voice_swap,
        voice_references, or locked dialogue_track.
      - Never injects stopwatch `_dialogue_word_pacing_hint()` into Director clips.
    """
    _ = (num_frames, chain_from_previous, continuation, director_mode)
    assert_pure_native_video_audio(
        voice_mode=voice_mode,
        voice_swap=voice_swap,
        voice_references=voice_items,
        dialogue_track=dialogue_track,
    )
    norm_dm = str(dialogue_mode or "non_verbal_only").strip().lower()
    if norm_dm == "dialogue_allowed":
        lines = [
            "DIALOGUE MODE: Native MiniMax-H3 speech enabled.",
            "- Preserve supplied spoken wording verbatim inside `<d>[Language] ...</d>` with sequential `(S1)`, `(S2)` speaker IDs strictly inside `detailed_description`.",
            "- Bind visible speaking subjects as `<Subject s> (Sx)` and off-screen speakers strictly as `Off-screen speaker (Sx)` using `says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.`",
            "- State each speaker's locked acoustic voice profile verbatim right outside `<d>` on first vocal appearance (or neutral pitch, timbre, pace, and cadence when free-form), plus momentary delivery.",
            "- Follow on-screen speech with a brief natural lip-closure cue when silent beats continue afterward.",
        ]
        return "\n".join(lines)

    return "DIALOGUE MODE: Visual action and diegetic soundscape strictly (purely visual clip)."


def _build_voice_reference_instructions(voice_items: Sequence[Mapping[str, Any]]) -> str:
    """Backward-compatible wrapper failing fast with `RETIRED_VOICE_MODE` on legacy voice refs."""
    if not voice_items:
        return ""
    assert_pure_native_video_audio(voice_references=voice_items)
    return ""


def _adapt_scenario_for_attached_refs(
    scenario_text: str,
    clip_refs: Sequence[Mapping[str, Any]],
    clip_voices: Sequence[Mapping[str, Any]] = (),
    *,
    preserve_all_subject_slots: bool = False,
) -> str:
    """
    Layout-aware fail-fast scenario adapter (FS-050 §3.5, EC-16):
      - Any out-of-range explicit `<Subject N>` (or bare `Subject N` when `preserve_all_subject_slots=True`)
        fails fast with `INVALID_PICTURE_SLOT` (ZERO silent rewriting to `"another character"`).
      - Rejects `<Audio N>` / legacy `clip_voices` with `RETIRED_VOICE_MODE`.
      - Resolves `@mention` tokens against `compute_visual_slot_layout(clip_refs)`.
    """
    if clip_voices:
        assert_pure_native_video_audio(voice_references=clip_voices)
    text = str(scenario_text or "").strip()
    if not text:
        return text
    assert_pure_native_video_audio(prompt_texts=(text,))

    layout = compute_visual_slot_layout(clip_refs)
    max_subj = int(layout["subject_count"])
    person_subject_slots = [
        int(e["subject_slot"])
        for e in layout["entries"]
        if e["subject_slot"] is not None and e["kind"] == "person"
    ]

    def _replace_subj_num(m: re.Match[str]) -> str:
        if m.group(1) is not None:
            num = int(m.group(1))
            if 1 <= num <= max_subj:
                return f"<Subject {num}>"
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Scenario references out-of-range <Subject {num}> (valid subject slots: 1..{max_subj}).",
                status_code=400,
                details={"slot": num, "subject_count": max_subj},
            )
        num = int(m.group(2))
        if preserve_all_subject_slots:
            if 1 <= num <= max_subj:
                return f"<Subject {num}>"
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Scenario references out-of-range Subject {num} (valid subject slots: 1..{max_subj}).",
                status_code=400,
                details={"slot": num, "subject_count": max_subj},
            )
        if 1 <= num <= len(person_subject_slots):
            return f"<Subject {person_subject_slots[num - 1]}>"
        raise FilmsValidationError(
            "INVALID_PICTURE_SLOT",
            f"Scenario references out-of-range Subject {num} (available person subject slots: 1..{len(person_subject_slots)}).",
            status_code=400,
            details={"slot": num, "person_subject_count": len(person_subject_slots)},
        )

    text = re.sub(
        r"<\s*Subject\s+(\d+)\s*>|\bSubject\s+(\d+)\b",
        _replace_subj_num,
        text,
        flags=re.IGNORECASE,
    )

    def _replace_mention(m: re.Match[str]) -> str:
        tok = m.group(1).strip().rstrip(".,;:!?")
        for entry in layout["entries"]:
            if _matches_ref_token(entry["ref"], tok):
                if entry["subject_slot"] is not None:
                    return f"<Subject {entry['subject_slot']}>"
                return f"<Picture {entry['picture_slot']}>"
        return tok.replace("_", " ")

    text = _AT_MENTION_RE.sub(_replace_mention, text)

    mentioned_slots = {
        int(m.group(1))
        for m in re.finditer(r"<\s*Subject\s+(\d+)\s*>", text, flags=re.IGNORECASE)
    }
    unmentioned_people = [f"<Subject {slot}>" for slot in person_subject_slots if slot not in mentioned_slots]
    if unmentioned_people:
        text = f"{text} (Include {', '.join(unmentioned_people)} in the scene action.)"
    return text


def _format_active_visual_style_block(
    visual_style: Optional[Mapping[str, Any]],
    *,
    style_ref_slots: Sequence[int] = (),
) -> str:
    eff = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=bool(style_ref_slots),
        style_ref_slots=style_ref_slots,
    )
    if not eff.get("is_stylized"):
        return (
            "ACTIVE VISUAL STYLE: Photorealistic live-action medium with authentic real-world lighting, surfaces, and camera physics."
        )
    slots_note = ""
    if style_ref_slots:
        stags = ", ".join(f"<Subject {int(s)}>" for s in style_ref_slots)
        slots_note = (
            f"\n- Style Reference Binding: Bind the video's overall visual rendering treatment to {stags} "
            f"via `attribute_transfer`, keeping its original cast, objects, and layout separate from the target scene."
        )
    return (
        f"ACTIVE VISUAL STYLE ({eff.get('label') or 'Stylized'}):\n"
        f"- Target Medium: {eff.get('prompt') or eff.get('label')}\n"
        f"- Render every surface, character, object, environment, lighting model, and motion cadence natively in this medium."
        f"{slots_note}"
    )


def _build_episode_compiler_prompt(
    *,
    channel_manifest: Mapping[str, Any],
    clip_count: int,
    premise: str,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    styles: Sequence[Mapping[str, Any]] = (),
    voices: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    visual_style: Optional[Mapping[str, Any]] = None,
    aspect_ratio: Optional[str] = None,
    craft_context_note: Optional[str] = None,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_voices_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_frame_targets: Optional[Sequence[int]] = None,
    clip_dialogue_modes: Optional[Sequence[str]] = None,
    clip_dialogue_tracks: Optional[Sequence[Optional[Mapping[str, Any]]]] = None,
    clip_voice_modes: Optional[Sequence[str]] = None,
    clip_voice_swaps: Optional[Sequence[Optional[Mapping[str, Any]]]] = None,
    fast_cuts: bool = False,
    include_system_prompt: bool = True,
) -> str:
    cid = str(channel_manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    raw_aesthetics_md = load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest)

    plan_style_slots: List[int] = []
    for c_refs in (clip_refs_plan or ()):
        for r_i, ref in enumerate(c_refs or (), start=1):
            if str(ref.get("kind") or "").lower() == "style":
                slot = int(ref.get("picture_slot") or r_i)
                if slot not in plan_style_slots:
                    plan_style_slots.append(slot)
    eff_visual_style = resolve_visual_style(
        episode_style=visual_style,
        channel_default_style=channel_manifest.get("default_visual_style"),
        has_style_reference=bool(styles or plan_style_slots),
        style_ref_slots=plan_style_slots,
    )
    eff_clip_dms: List[str] = []
    for idx in range(1, int(clip_count) + 1):
        c_dt_i = (
            clip_dialogue_tracks[idx - 1]
            if (clip_dialogue_tracks and idx - 1 < len(clip_dialogue_tracks))
            else None
        )
        c_voices_i = (
            []
            if is_dialogue_track_locked(c_dt_i)
            else (
                list(clip_voices_plan[idx - 1])
                if (clip_voices_plan and idx - 1 < len(clip_voices_plan) and clip_voices_plan[idx - 1])
                else []
            )
        )
        sd_i = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        explicit_dm_i = (
            clip_dialogue_modes[idx - 1]
            if (clip_dialogue_modes and idx - 1 < len(clip_dialogue_modes) and clip_dialogue_modes[idx - 1] is not None)
            else (sd_i.get("dialogue_mode") if isinstance(sd_i, Mapping) and sd_i.get("dialogue_mode") is not None else None)
        )
        eff_clip_dms.append(
            resolve_effective_clip_dialogue_mode(
                {"dialogue_mode": explicit_dm_i, "voice_references": c_voices_i, "dialogue_track": c_dt_i},
                episode_dialogue_mode=dialogue_mode,
            )
        )

    planned_voice_items: List[Mapping[str, Any]] = []
    for v_idx, cv in enumerate(clip_voices_plan or ()):
        c_dt_v = (
            clip_dialogue_tracks[v_idx]
            if (clip_dialogue_tracks and v_idx < len(clip_dialogue_tracks))
            else None
        )
        if cv and not is_dialogue_track_locked(c_dt_v):
            planned_voice_items.extend(cv)
    any_locked_track = any(is_dialogue_track_locked(dt) for dt in (clip_dialogue_tracks or ()))
    if not planned_voice_items and not any_locked_track:
        planned_voice_items = [v for v in (voices or ()) if bool(v.get("selected", True))]

    any_clip_dialogue = any(dm == "dialogue_allowed" for dm in eff_clip_dms) or bool(planned_voice_items) or any_locked_track
    aesthetics_md = condition_aesthetics_markdown_for_style(raw_aesthetics_md, eff_visual_style)
    if any_clip_dialogue:
        aesthetics_md = condition_aesthetics_markdown_for_dialogue(aesthetics_md, "dialogue_allowed")

    ar_info = resolve_aspect_ratio_dimensions(
        aspect_ratio or channel_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO,
        render_profile=render_profile,
        strict=False,
    )
    frame_w = int(ar_info["width"])
    frame_h = int(ar_info["height"])
    eff_ar = str(ar_info["aspect_ratio"])

    guide_frames = (
        int(clip_frame_targets[0])
        if (clip_frame_targets and len(clip_frame_targets) > 0)
        else (FAST_MONTAGE_NUM_FRAMES[0] if fast_cuts else CLIP_NUM_FRAMES)
    )
    dialogue_line = _build_dialogue_instructions(
        "dialogue_allowed" if any_clip_dialogue else "non_verbal_only",
        planned_voice_items,
        num_frames=guide_frames,
    )

    clip_blocks: List[str] = []
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        raw_scenario = (
            str(sd.get("text") or "").strip()
            if isinstance(sd, Mapping) and str(sd.get("text") or "").strip()
            else (premise or f"Episode beat {idx} for {cid}")
        )
        c_refs = (
            list(clip_refs_plan[idx - 1])
            if (clip_refs_plan and idx - 1 < len(clip_refs_plan) and clip_refs_plan[idx - 1])
            else []
        )
        c_dt = (
            clip_dialogue_tracks[idx - 1]
            if (clip_dialogue_tracks and idx - 1 < len(clip_dialogue_tracks))
            else None
        )
        c_voices = (
            []
            if is_dialogue_track_locked(c_dt)
            else (
                list(clip_voices_plan[idx - 1])
                if (clip_voices_plan and idx - 1 < len(clip_voices_plan) and clip_voices_plan[idx - 1])
                else []
            )
        )
        scenario_text = _adapt_scenario_for_attached_refs(raw_scenario, c_refs, c_voices) if (c_refs or c_voices) else raw_scenario

        cs = clip_camera_styles[idx - 1] if (clip_camera_styles and idx - 1 < len(clip_camera_styles)) else None
        raw_cam_text = (
            str(cs.get("text") or "").strip()
            if isinstance(cs, Mapping) and str(cs.get("text") or "").strip()
            else ""
        )
        cam_text = translate_camera_style_for_style(raw_cam_text, eff_visual_style) if raw_cam_text else ""
        target_f = (
            int(clip_frame_targets[idx - 1])
            if (clip_frame_targets and idx - 1 < len(clip_frame_targets))
            else (FAST_MONTAGE_NUM_FRAMES[(idx - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES)
        )
        target_dur = clip_duration_for_frames(target_f)

        c_dm = eff_clip_dms[idx - 1]
        c_vm = (
            str(clip_voice_modes[idx - 1])
            if (clip_voice_modes and idx - 1 < len(clip_voice_modes) and clip_voice_modes[idx - 1])
            else ("precision_override" if is_dialogue_track_locked(c_dt) else "native")
        )
        c_vs = (
            clip_voice_swaps[idx - 1]
            if (clip_voice_swaps and idx - 1 < len(clip_voice_swaps))
            else None
        )
        lines = [f"Clip {idx} ({target_f}f / {target_dur:.2f}s @ {CLIP_FPS}fps, {frame_w}x{frame_h} {eff_ar}):"]
        lines.append(f"- Scenario: {scenario_text}")
        if is_dialogue_track_locked(c_dt):
            lines.append(
                _build_dialogue_instructions(
                    "dialogue_allowed",
                    (),
                    num_frames=target_f,
                    dialogue_track=c_dt,
                    voice_mode="precision_override",
                )
            )
        elif c_vm == "voice_swap":
            lines.append(
                _build_dialogue_instructions(
                    "dialogue_allowed",
                    (),
                    num_frames=target_f,
                    voice_mode="voice_swap",
                    voice_swap=c_vs,
                )
            )
        elif c_dm == "dialogue_allowed":
            if c_voices:
                lines.append(
                    "- Spoken Dialogue: ALLOWED (bound voice reference(s) attached — follow Official MiniMax-H3 dialogue contract)."
                )
            else:
                lines.append(
                    "- Spoken Dialogue: ALLOWED (0 voice reference files attached — use sequential <Subject N> (S1)/(S2), describe each speaker's voice delivery neutrally right outside <d>, wrap speech in <d>[Language] ...</d>, and never write <Audio N>)."
                )
        else:
            lines.append("- Spoken Dialogue: NONE (non-verbal physical action only; zero <d> tags).")
        if cam_text:
            lines.append(f"- Camera Framing: {cam_text}")
        if c_refs:
            lines.append("- Attached References:")
            for r_i, ref in enumerate(c_refs, start=1):
                lines.append(_format_ref_slot_for_llm(int(ref.get("picture_slot") or r_i), ref, visual_style=eff_visual_style))
        if c_voices:
            lines.append("- Attached Voice References:")
            for v in c_voices:
                lines.append(_format_voice_slot_for_llm(v))
        clip_blocks.append("\n".join(lines))

    global_refs_section = ""
    if not clip_refs_plan:
        ref_lines: List[str] = []
        slot_cursor = 1
        for s in subjects:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, s, visual_style=eff_visual_style))
            slot_cursor += 1
        for it in items:
            if it.get("selected") is True:
                ref_lines.append(_format_ref_slot_for_llm(slot_cursor, it, visual_style=eff_visual_style))
                slot_cursor += 1
        for st in sets:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, st, visual_style=eff_visual_style))
            slot_cursor += 1
        for sty in styles:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, sty, visual_style=eff_visual_style))
            slot_cursor += 1
        if ref_lines:
            global_refs_section = "\nAttached References:\n" + "\n".join(ref_lines) + "\n"

    sys_prefix = ""
    if include_system_prompt:
        sys_prompt_text = _load_minimax_h3_system_prompt()
        sys_prefix = f"{sys_prompt_text.strip()}\n\n"
    dialogue_block = f"{dialogue_line.strip()}\n\n" if dialogue_line.strip() else ""
    style_block = _format_active_visual_style_block(eff_visual_style, style_ref_slots=plan_style_slots)
    music_rule = (
        "Native in-scene music allowed if requested (`non_diegetic_music`)."
        if music_mode == "native_music_allowed"
        else "External bed only (`non_diegetic_music` must be `N/A`)."
    )
    clips_section = "\n\n".join(clip_blocks)

    return f"""{sys_prefix}{dialogue_block}Channel: `{cid}` (Mode: {episode_mode}, Frame: {frame_w}x{frame_h} {eff_ar}, Music: {music_rule})

{style_block}

Channel Aesthetics (channels/{cid}/aesthetics.md):
{aesthetics_md}

{clips_section}
{global_refs_section}
Return ONLY valid JSON matching the schema with `{clip_count}` items in `clips` (`clip_index`, `num_frames`, `subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description`, `overall_soundscape`, optional `non_diegetic_music`).
"""


def _build_reroll_compiler_prompt(
    *,
    channel_manifest: Mapping[str, Any],
    draft: Mapping[str, Any],
    target_clip_index: int,
    instruction: str,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    styles: Sequence[Mapping[str, Any]] = (),
    voices: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    visual_style: Optional[Mapping[str, Any]] = None,
    craft_context_note: Optional[str] = None,
    clip_camera_style: Optional[Mapping[str, Any]] = None,
    camera_explicitly_changed: bool = False,
    clip_dialogue_mode: Optional[str] = None,
    window_duration_sec: Optional[float] = None,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
    target_chained_override: Optional[bool] = None,
    target_num_frames_override: Optional[int] = None,
    target_continuation_override: Optional[Mapping[str, Any]] = None,
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: Optional[str] = None,
    voice_swap: Optional[Mapping[str, Any]] = None,
    situation_override: Optional[str] = None,
    include_system_prompt: bool = True,
) -> str:
    cid = str(channel_manifest.get("channel_id") or draft.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    raw_aesthetics_md = load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest, draft)

    target_prev = None
    for clip in draft.get("clips") or []:
        if int(clip.get("clip_index") or 0) == target_clip_index:
            target_prev = clip
            break

    prev_refs = list((target_prev or {}).get("references") or [])
    eff_dt = dialogue_track if dialogue_track is not None else ((target_prev or {}).get("dialogue_track") if isinstance(target_prev, Mapping) else None)
    dt_locked = is_dialogue_track_locked(eff_dt)
    has_explicit_clip_voices_key = isinstance(target_prev, Mapping) and ("voice_references" in target_prev)
    if dt_locked:
        prev_voices: List[Mapping[str, Any]] = []
    else:
        prev_voices = list((target_prev or {}).get("voice_references") or [])
        if not prev_voices and not has_explicit_clip_voices_key and voices:
            prev_voices = normalize_voice_references(
                [v for v in voices if v.get("selected", True)],
                visual_references=prev_refs,
            )

    eff_clip_dialogue = resolve_effective_clip_dialogue_mode(
        {
            "dialogue_mode": (
                clip_dialogue_mode
                if clip_dialogue_mode is not None
                else ((target_prev or {}).get("dialogue_mode") if isinstance(target_prev, Mapping) else None)
            ),
            "voice_references": prev_voices,
            "dialogue_track": eff_dt,
        },
        episode_dialogue_mode=dialogue_mode,
    )

    prev_layout = compute_visual_slot_layout(prev_refs) if prev_refs else None
    reroll_style_slots = (
        list(prev_layout["style_subject_slots"])
        if prev_layout is not None
        else [
            int(ref.get("picture_slot") or r_i)
            for r_i, ref in enumerate(prev_refs, start=1)
            if str(ref.get("kind") or "").lower() == "style"
        ]
    )
    eff_visual_style = resolve_visual_style(
        episode_style=visual_style if visual_style is not None else draft.get("visual_style"),
        channel_default_style=channel_manifest.get("default_visual_style"),
        has_style_reference=bool(reroll_style_slots or styles),
        style_ref_slots=reroll_style_slots,
    )
    aesthetics_md = condition_aesthetics_markdown_for_style(raw_aesthetics_md, eff_visual_style)
    aesthetics_md = condition_aesthetics_markdown_for_dialogue(aesthetics_md, eff_clip_dialogue)
    draft_vs = draft.get("video_spec") if isinstance(draft.get("video_spec"), Mapping) else {}
    ar_info = resolve_aspect_ratio_dimensions(
        draft_vs.get("aspect_ratio") or draft.get("aspect_ratio") or channel_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO,
        render_profile=render_profile,
        strict=False,
    )
    frame_w = int(draft_vs.get("width") or ar_info["width"])
    frame_h = int(draft_vs.get("height") or ar_info["height"])
    eff_ar = str(ar_info["aspect_ratio"])

    ref_lines: List[str] = []
    if prev_refs and prev_layout is not None:
        for entry in prev_layout["entries"]:
            ref_lines.append(
                _format_ref_slot_for_llm(
                    entry["picture_slot"],
                    entry["ref"],
                    visual_style=eff_visual_style,
                    subject_slot=entry["subject_slot"],
                )
            )
    else:
        slot_cursor = 1
        for s in subjects:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, s, visual_style=eff_visual_style))
            slot_cursor += 1
        for it in items:
            if it.get("selected") is True:
                ref_lines.append(_format_ref_slot_for_llm(slot_cursor, it, visual_style=eff_visual_style))
                slot_cursor += 1
        for st in sets:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, st, visual_style=eff_visual_style))
            slot_cursor += 1
        for sty in styles:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, sty, visual_style=eff_visual_style))
            slot_cursor += 1

    voice_block = ""
    if prev_voices:
        vlines = [_format_voice_slot_for_llm(v) for v in prev_voices]
        voice_block = "\n- Attached Voice References:\n" + "\n".join(vlines)

    prev_frames = (
        int(target_num_frames_override)
        if target_num_frames_override is not None
        else int((target_prev or {}).get("num_frames") or FAST_MONTAGE_NUM_FRAMES[0])
    )
    is_chained = (
        bool(target_chained_override)
        if target_chained_override is not None
        else (bool((target_prev or {}).get("chain_from_previous", False)) and target_clip_index >= 2)
    )
    raw_target_cont = (
        target_continuation_override
        if target_continuation_override is not None
        else (
            (target_prev or {}).get("continuation")
            if (
                target_num_frames_override is None
                or int(target_num_frames_override) == int((target_prev or {}).get("num_frames") or 0)
            )
            else None
        )
    )
    target_cont = (
        resolve_clip_continuation(
            prev_frames,
            chain_from_previous=True,
            raw_continuation=raw_target_cont,
        )
        if is_chained
        else None
    )
    vis_dur = effective_clip_visible_duration_sec(
        prev_frames,
        chain_from_previous=is_chained,
        continuation=target_cont,
    )
    eff_win_dur = (
        float(window_duration_sec)
        if window_duration_sec is not None
        else effective_clip_window_duration_sec(
            prev_frames,
            chain_from_previous=is_chained,
            continuation=target_cont,
        )
    )
    eff_ov = int(target_cont["overlap_frames"]) if (is_chained and target_cont) else int(overlap_frames)
    eff_reroll_vmode = resolve_clip_voice_mode(
        voice_mode if voice_mode is not None else ((target_prev or {}).get("voice_mode") if isinstance(target_prev, Mapping) else None),
        visual_references=prev_refs,
        voice_references=prev_voices,
        dialogue_track=eff_dt,
        voice_swap=voice_swap if voice_swap is not None else ((target_prev or {}).get("voice_swap") if isinstance(target_prev, Mapping) else None),
    )
    eff_reroll_vswap = (
        voice_swap
        if voice_swap is not None
        else ((target_prev or {}).get("voice_swap") if isinstance(target_prev, Mapping) else None)
    )
    dialogue_line = _build_dialogue_instructions(
        eff_clip_dialogue,
        [] if eff_reroll_vmode == "voice_swap" else prev_voices,
        num_frames=prev_frames,
        chain_from_previous=is_chained,
        continuation=target_cont,
        dialogue_track=eff_dt,
        voice_mode=eff_reroll_vmode,
        voice_swap=eff_reroll_vswap,
    )
    continuity_block = ""
    if is_chained:
        all_draft_clips = draft.get("clips") or []
        prev_sibling = all_draft_clips[target_clip_index - 2] if (target_clip_index - 2) < len(all_draft_clips) else None
        continuity_block = "\n\n" + _format_previous_clip_continuity_block(
            prev_sibling if isinstance(prev_sibling, Mapping) else None,
            prev_clip_index=target_clip_index - 1,
            current_refs=prev_refs,
            window_duration_sec=eff_win_dur,
            overlap_frames=eff_ov,
            selected_camera=clip_camera_style,
            camera_explicitly_changed=camera_explicitly_changed,
        )
    start_frame_guidance = (
        _build_start_frame_continuity_instructions(prev_layout, dialogue_mode=eff_clip_dialogue)
        if prev_layout is not None
        else ""
    )
    start_frame_block = f"\n\n{start_frame_guidance}" if start_frame_guidance else ""

    raw_cam = (
        str(clip_camera_style.get("text") or "").strip()
        if isinstance(clip_camera_style, Mapping)
        else ""
    )
    translated_cam = translate_camera_style_for_style(raw_cam, eff_visual_style) if raw_cam else ""
    cam_line = f"- Camera Framing: {translated_cam}\n" if translated_cam else ""
    raw_scenario = str(
        (situation_override if situation_override is not None else (target_prev or {}).get("situation"))
        or draft.get("premise")
        or "(active channel scenario)"
    )
    scenario_text = (
        _adapt_scenario_for_attached_refs(
            raw_scenario,
            prev_refs,
            prev_voices,
            preserve_all_subject_slots=True,
        )
        if (prev_refs or prev_voices)
        else raw_scenario
    )
    sys_prefix = ""
    if include_system_prompt:
        sys_prompt_text = _load_minimax_h3_system_prompt()
        sys_prefix = f"{sys_prompt_text.strip()}\n\n"
    dialogue_block = f"{dialogue_line.strip()}\n\n" if dialogue_line.strip() else ""
    style_block = _format_active_visual_style_block(eff_visual_style, style_ref_slots=reroll_style_slots)
    music_rule = (
        "Native in-scene music allowed if requested."
        if music_mode == "native_music_allowed"
        else "External bed only (`non_diegetic_music` must be `N/A`)."
    )
    min_cut_sec = round((float(eff_ov) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 3) if is_chained else SHOT_END_MIN_REMAINING_SEC
    max_cut_sec = max(min_cut_sec, round((eff_win_dur if is_chained else vis_dur) - SHOT_END_MIN_REMAINING_SEC, 2))
    cut_window_desc = (
        f"window={eff_win_dur:.2f}s; any `[Shot N] At MM:SS.mmm` cut MUST be within [00:{min_cut_sec:06.3f}, {max_cut_sec:.2f}s]"
        if is_chained
        else f"any `[Shot N] At MM:SS.mmm` cut MUST be within [00:{min_cut_sec:06.3f}, {max_cut_sec:.2f}s]"
    )
    chain_note = f" [CHAINED CONTINUATION from Clip {target_clip_index - 1}; visible={vis_dur:.2f}s, window={eff_win_dur:.2f}s]" if is_chained else ""

    return f"""{sys_prefix}{dialogue_block}Re-rolling Clip {target_clip_index} of `{cid}` (Mode: {episode_mode}, Frame: {frame_w}x{frame_h} {eff_ar}, Music: {music_rule}).

{style_block}

Channel Aesthetics (channels/{cid}/aesthetics.md):
{aesthetics_md}{continuity_block}{start_frame_block}

Clip {target_clip_index} ({prev_frames}f / {vis_dur:.2f}s visible @ {CLIP_FPS}fps, {frame_w}x{frame_h} {eff_ar}; {cut_window_desc}){chain_note}:
- Scenario / Premise: {scenario_text}
{cam_line}- Direction: {instruction or 'Write fresh `subject_definitions`, `summary`, `retention_analysis`, `style_opening`, `detailed_description` (starting directly with `[Shot 1]`), and `overall_soundscape` matching the active visual style, camera framing, and aesthetics.'}
- Attached References:
{chr(10).join(ref_lines)}{voice_block}

Return ONLY valid JSON matching the single-clip re-roll schema with `clip.clip_index = {target_clip_index}`, `clip.num_frames`, `clip.subject_definitions`, `clip.summary`, `clip.retention_analysis`, `clip.style_opening`, `clip.detailed_description`, and `clip.overall_soundscape`.
"""


# ---------------------------------------------------------------------------
# Clip Hydration & Contract Validation
# ---------------------------------------------------------------------------
_PROMPT_PIC_SLOT_RE = re.compile(r"<\s*Picture\s+(\d+)\s*>", flags=re.IGNORECASE)
_PROMPT_SUBJ_REF_RE = re.compile(r"<\s*Subject\s+(\d+)\s*>|\bSubject\s+(\d+)\b", flags=re.IGNORECASE)
_PROMPT_SET_REF_RE = re.compile(r"<\s*set[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])set_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_PROMPT_ITEM_REF_RE = re.compile(r"<\s*item[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])item_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_DIALOGUE_TAG_BLOCK_RE = re.compile(r"<\s*d\b[^>]*>(.*?)<\s*/\s*d\s*>", flags=re.IGNORECASE | re.DOTALL)
_DIALOGUE_TAG_ANY_RE = _DIALOGUE_TAG_RE


def _strip_dialogue_tags(text: str) -> str:
    cleaned = _DIALOGUE_TAG_BLOCK_RE.sub("", str(text or ""))
    cleaned = _DIALOGUE_TAG_ANY_RE.sub("", cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _assign_clip_references(
    raw_clip: Mapping[str, Any],
    *,
    clip_index: int,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    styles: Sequence[Mapping[str, Any]] = (),
    clip_seed: Optional[Mapping[str, Any]] = None,
    premise_text: str = "",
) -> List[Dict[str, Any]]:
    """
    Compacts a clip's references strictly to the `1..K` (`1 <= K <= 9`) entities participating
    in that clip in deterministic order: `person` -> `weapon`/`prop`/`vehicle` -> `set` -> `style` (`0` ghost refs).
    """
    # If explicit structured `references` were already provided (e.g. Verbatim mode), preserve & validate them
    if isinstance(raw_clip.get("references"), list) and raw_clip["references"]:
        refs = list(raw_clip["references"])
        if len(refs) > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Clip {clip_index} has {len(refs)} references, exceeding MiniMax-H3 ceiling of {MAX_REFS_PER_CLIP}.",
            )
        return refs

    prompt_str = "\n".join(
        str(raw_clip.get(k) or "")
        for k in ("summary", "detailed_description", "prompt")
        if raw_clip.get(k)
    )
    episode_refs: List[Tuple[str, Mapping[str, Any]]] = (
        [("person", s) for s in subjects]
        + [(str(it.get("kind") or "prop"), it) for it in items if it.get("selected") is not False]
        + [("set", st) for st in sets]
        + [("style", sty) for sty in styles]
    )

    subj_by_label = {str(s["label"]).lower(): s for s in subjects}
    subj_by_angle = {f"<{str(s['label']).lower()}>": s for s in subjects}
    subj_by_name = {str(s["drive_name"]).lower(): s for s in subjects}

    item_by_id = {str(it["item_id"]).lower(): it for it in items}
    item_by_fid = {str(it.get("drive_file_id") or "").lower(): it for it in items if it.get("drive_file_id")}
    item_by_name = {str(it["drive_name"]).lower(): it for it in items}
    item_by_label = {str(it.get("asset_label") or it["label"]).lower(): it for it in items}

    set_by_id = {str(s["set_id"]).lower(): s for s in sets}
    set_by_label = {str(s.get("label") or s["set_id"]).lower(): s for s in sets}
    set_by_name = {str(s["drive_name"]).lower(): s for s in sets}

    def _ep_slot_entity(slot_1based: int) -> Optional[Tuple[str, Mapping[str, Any]]]:
        if 1 <= slot_1based <= len(episode_refs):
            return episode_refs[slot_1based - 1]
        return None

    chosen_subjects: List[Mapping[str, Any]] = []
    for raw_lbl in raw_clip.get("subject_labels") or []:
        key = str(raw_lbl or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = subj_by_label.get(clean_key) or subj_by_angle.get(key) or subj_by_name.get(clean_key)
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject|knight)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                pidx = int(pm.group(1))
                if 1 <= pidx <= len(subjects):
                    match = subjects[pidx - 1]
        if match and match not in chosen_subjects:
            chosen_subjects.append(match)

    chosen_items: List[Mapping[str, Any]] = []
    has_explicit_item_ids = (
        ("item_ids" in raw_clip and raw_clip.get("item_ids") is not None)
        or ("asset_ids" in raw_clip and raw_clip.get("asset_ids") is not None)
    )
    raw_item_refs = list(raw_clip.get("item_ids") or []) + list(raw_clip.get("asset_ids") or [])
    for raw_iid in raw_item_refs:
        key = str(raw_iid or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = (
            item_by_id.get(clean_key)
            or item_by_fid.get(clean_key)
            or item_by_name.get(clean_key)
            or item_by_label.get(clean_key)
        )
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                ent = _ep_slot_entity(int(pm.group(1)))
                if ent and ent[0] in ("weapon", "prop", "vehicle"):
                    match = ent[1]
        if match and match not in chosen_items:
            chosen_items.append(match)

    chosen_sets: List[Mapping[str, Any]] = []
    has_explicit_set_ids = "set_ids" in raw_clip and raw_clip.get("set_ids") is not None
    for raw_sid in raw_clip.get("set_ids") or []:
        key = str(raw_sid or "").strip().lower()
        clean_key = key.strip("<>").strip()
        match = set_by_id.get(clean_key) or set_by_label.get(clean_key) or set_by_name.get(clean_key)
        if match is None:
            pm = re.fullmatch(r"(?:picture|subject)\s*(\d+)", clean_key, flags=re.IGNORECASE)
            if pm:
                ent = _ep_slot_entity(int(pm.group(1)))
                if ent and ent[0] == "set":
                    match = ent[1]
        if match and match not in chosen_sets:
            chosen_sets.append(match)

    # Inspect `<Picture N>`, `<Subject k>`, `<item_m>`, `<set_m>` mentions in prompt
    prompt_pic_nums = sorted({int(m.group(1)) for m in _PROMPT_PIC_SLOT_RE.finditer(prompt_str)})
    prompt_subj_nums = sorted({int(m.group(1) or m.group(2)) for m in _PROMPT_SUBJ_REF_RE.finditer(prompt_str)})
    all_slot_nums = sorted(set(prompt_pic_nums) | set(prompt_subj_nums))

    if not chosen_subjects and subjects:
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] == "person" and ent[1] not in chosen_subjects:
                chosen_subjects.append(ent[1])
        if not chosen_subjects:
            chosen_subjects = list(subjects)

    if not chosen_items and items:
        for m in _PROMPT_ITEM_REF_RE.finditer(prompt_str):
            inum = int(m.group(1) or m.group(2))
            match = item_by_id.get(f"item_{inum}") or (items[inum - 1] if 1 <= inum <= len(items) else None)
            if match and match not in chosen_items:
                chosen_items.append(match)
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] in ("weapon", "prop", "vehicle") and ent[1] not in chosen_items:
                chosen_items.append(ent[1])
        if not chosen_items and not has_explicit_item_ids:
            seed_bound = _resolve_seed_bound_items(
                seed=clip_seed,
                premise_text=premise_text or prompt_str,
                available_items=items,
            )
            for b in seed_bound:
                if b not in chosen_items:
                    chosen_items.append(b)

    if not chosen_sets and sets:
        for m in _PROMPT_SET_REF_RE.finditer(prompt_str):
            st_num = int(m.group(1) or m.group(2))
            match = set_by_id.get(f"set_{st_num}") or (sets[st_num - 1] if 1 <= st_num <= len(sets) else None)
            if match and match not in chosen_sets:
                chosen_sets.append(match)
        for s_num in all_slot_nums:
            ent = _ep_slot_entity(s_num)
            if ent and ent[0] == "set" and ent[1] not in chosen_sets:
                chosen_sets.append(ent[1])
        if not chosen_sets and not has_explicit_set_ids:
            chosen_sets = list(sets)

    # Build compacted contiguous 1..K references: person -> weapon/prop/vehicle -> set -> style (0 ghost refs)
    refs_out: List[Dict[str, Any]] = []
    slot = 1
    for s in chosen_subjects:
        entry_s: Dict[str, Any] = {
            "picture_slot": slot,
            "kind": "person",
            "label": s["label"],
            "drive_file_id": s["drive_file_id"],
            "drive_name": s["drive_name"],
            "object_path": s.get("object_path") or "",
            "gcs_uri": s.get("gcs_uri") or "",
            "category": "people",
            "drive_rel_path": s["drive_rel_path"],
        }
        _copy_provenance_fields(s, entry_s)
        _copy_visual_retention_field(s, entry_s, field_label=f"Clip {clip_index} subject #{slot} retention_mode")
        _copy_voice_binding_fields(s, entry_s)
        refs_out.append(entry_s)
        slot += 1
    for it in chosen_items:
        entry_it: Dict[str, Any] = {
            "picture_slot": slot,
            "kind": it["kind"],
            "label": it.get("label") or it["asset_label"],
            "asset_label": it["asset_label"],
            "asset_subfolder": it["asset_subfolder"],
            "item_id": it["item_id"],
            "drive_file_id": it["drive_file_id"],
            "drive_name": it["drive_name"],
            "object_path": it.get("object_path") or "",
            "gcs_uri": it.get("gcs_uri") or "",
            "category": "assets",
            "drive_rel_path": it["drive_rel_path"],
        }
        _copy_provenance_fields(it, entry_it)
        _copy_visual_retention_field(it, entry_it, field_label=f"Clip {clip_index} asset #{slot} retention_mode")
        refs_out.append(entry_it)
        slot += 1
    for st in chosen_sets:
        entry_st_out: Dict[str, Any] = {
            "picture_slot": slot,
            "kind": "set",
            "label": st.get("label") or st["set_id"],
            "set_id": st["set_id"],
            "drive_file_id": st["drive_file_id"],
            "drive_name": st["drive_name"],
            "object_path": st.get("object_path") or "",
            "gcs_uri": st.get("gcs_uri") or "",
            "category": "sets",
            "drive_rel_path": st["drive_rel_path"],
        }
        _copy_visual_retention_field(st, entry_st_out, field_label=f"Clip {clip_index} set #{slot} retention_mode")
        refs_out.append(entry_st_out)
        slot += 1
    for sty in styles:
        entry_sty_out: Dict[str, Any] = {
            "picture_slot": slot,
            "kind": "style",
            "label": sty.get("label") or sty.get("style_id") or f"Style {slot}",
            "style_id": sty.get("style_id") or f"style_{slot}",
            "drive_file_id": sty["drive_file_id"],
            "drive_name": sty["drive_name"],
            "object_path": sty.get("object_path") or "",
            "gcs_uri": sty.get("gcs_uri") or "",
            "category": "styles",
            "drive_rel_path": sty["drive_rel_path"],
        }
        _copy_visual_retention_field(sty, entry_sty_out, field_label=f"Clip {clip_index} style #{slot} retention_mode")
        refs_out.append(entry_sty_out)
        slot += 1

    if len(refs_out) > MAX_REFS_PER_CLIP:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Clip {clip_index} resolved to {len(refs_out)} visual references (including Style Reference images), "
            f"exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}.",
        )
    return refs_out


def _remap_episode_slots_to_clip_slots(
    text: str,
    *,
    clip_refs: Sequence[Mapping[str, Any]],
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    styles: Sequence[Mapping[str, Any]] = (),
    target_tag: Optional[str] = None,
    clip_local: bool = False,
    source_clip_refs: Optional[Sequence[Mapping[str, Any]]] = None,
) -> str:
    """
    Slot token normalizer / legacy episode-subset remapper:
      - Branch 1 (`clip_local=True` OR pinned keyframes present): NEVER constructs category-sorted
        episode slot tables! Preserves exact clip-local `<Subject 1..S>` / `<Picture 1..K>` order
        for any arbitrary attachment order (`[person, person, set, person]`, `[set, person]`, etc.).
        When `target_tag="Subject"`, maps non-keyframe `<Picture k>` -> `<Subject pic_to_subject[k]>`
        while keeping pinned `<Picture k>` and valid `<Subject 1..S>` untouched.
      - Branch 2 (`clip_local=False` and 0 keyframes — legacy episode-subset compaction ONLY):
        Remaps strictly from `source_clip_refs` (if provided) or `subjects + selected_items + sets + styles`
        (never counting unselected `selected=False` library items).
    """
    if not text or not clip_refs:
        return text

    layout = compute_visual_slot_layout(clip_refs)
    if clip_local or layout["keyframe_slots_set"]:
        if not target_tag:
            return text
        kf_set = layout["keyframe_slots_set"]
        pic_to_subj = layout["pic_to_subject"]
        subj_to_pic = layout["subject_to_pic"]
        subj_count = layout["subject_count"]
        pic_count = layout["pic_count"]
        tgt_low = target_tag.lower()

        def _sub_clip_local(m: re.Match[str]) -> str:
            tok_kind = m.group(1).lower()
            num = int(m.group(2))
            if tgt_low == "subject":
                if tok_kind == "picture":
                    if num in kf_set:
                        return f"<Picture {num}>"
                    if num in pic_to_subj:
                        return f"<Subject {pic_to_subj[num]}>"
                    return f"<Picture {num}>"
                if 1 <= num <= subj_count:
                    return f"<Subject {num}>"
                return m.group(0)
            if tgt_low == "picture":
                if tok_kind == "subject":
                    if num in subj_to_pic:
                        return f"<Picture {subj_to_pic[num]}>"
                    return m.group(0)
                if 1 <= num <= pic_count:
                    return f"<Picture {num}>"
                return m.group(0)
            return m.group(0)

        return re.sub(r"<\s*(Subject|Picture)\s+(\d+)\s*>", _sub_clip_local, text, flags=re.IGNORECASE)

    def _ref_keys(r: Mapping[str, Any], default_kind: str = "") -> List[Tuple[str, str, str]]:
        k = str(r.get("kind") or default_kind).strip().lower()
        nm = str(r.get("drive_name") or r.get("name") or "").strip().lower()
        out_keys: List[Tuple[str, str, str]] = []
        for id_field in ("object_path", "drive_file_id", "id"):
            val = str(r.get(id_field) or "").strip().lower()
            if val:
                tup = (k, val, nm)
                if tup not in out_keys:
                    out_keys.append(tup)
        if not out_keys:
            out_keys.append((k, "", nm))
        return out_keys

    episode_slots: Dict[Tuple[str, str, str], int] = {}
    if source_clip_refs:
        for src_idx, sref in enumerate(source_clip_refs, start=1):
            if not isinstance(sref, Mapping):
                continue
            for rk in _ref_keys(sref):
                episode_slots.setdefault(rk, src_idx)
    else:
        ep_idx = 1
        for s in subjects:
            for rk in _ref_keys(s, "person"):
                episode_slots.setdefault(rk, ep_idx)
            ep_idx += 1
        for it in items:
            if it.get("selected") is False:
                continue
            for rk in _ref_keys(it, "prop"):
                episode_slots.setdefault(rk, ep_idx)
            ep_idx += 1
        for st in sets:
            for rk in _ref_keys(st, "set"):
                episode_slots.setdefault(rk, ep_idx)
            ep_idx += 1
        for sty in styles:
            for rk in _ref_keys(sty, "style"):
                episode_slots.setdefault(rk, ep_idx)
            ep_idx += 1

    ep_to_clip: Dict[int, int] = {}
    for clip_pos, cref in enumerate(clip_refs, start=1):
        cslot = int(cref.get("picture_slot") or clip_pos)
        old_ep: Optional[int] = None
        for rk in _ref_keys(cref):
            if rk in episode_slots:
                old_ep = episode_slots[rk]
                break
        if old_ep is not None:
            ep_to_clip[old_ep] = cslot

    if not target_tag and (not ep_to_clip or all(k == v for k, v in ep_to_clip.items())):
        return text

    ref_count = len(clip_refs)

    def _sub_tok(m: re.Match[str]) -> str:
        tag = target_tag or m.group(1)
        num = int(m.group(2))
        if num in ep_to_clip:
            return f"<{tag} {ep_to_clip[num]}>"
        if 1 <= num <= ref_count:
            return f"<{tag} {num}>"
        return m.group(0)

    return re.sub(r"<\s*(Subject|Picture)\s+(\d+)\s*>", _sub_tok, text, flags=re.IGNORECASE)


def _enforce_realism_trigger_in_prompt(prompt: str, render_profile: Mapping[str, Any]) -> str:
    text = str(prompt or "").strip()
    if not text:
        return text
    if not render_profile.get("use_realism_lora"):
        cleaned = re.sub(r"\br34l1sm\b[\.,:\s]*", "", text, flags=re.IGNORECASE).strip()
        return cleaned or text
    return text


def _compact_clip_voices_for_prompt(
    desc_text: str,
    summary_text: str,
    planned_voices: Sequence[Mapping[str, Any]],
    *,
    visual_refs: Sequence[Mapping[str, Any]],
    prune_unused: bool = True,
) -> Tuple[List[Dict[str, Any]], str, str]:
    """
    Eliminates ghost voice references for a clip:
      - If `prune_unused=True` and the clip has no `<d>` spoken lines (and no `<Audio N>` mentions
        in `detailed_description`), omits voice references from that clip and strips stray `<Audio N>`
        mentions from `summary_text`.
      - When multiple voices were planned, retains only the speakers who vocalize in `detailed_description`
        (matching `<Audio j>`, `(Sx)`, bound `<Subject N>` near `<d>`, or narrator/voiceover cues),
        re-compacting surviving voices to contiguous `<Audio 1..M'>` / `(S1..SM')` and remapping tokens.
    """
    norm_planned = (
        normalize_voice_references(planned_voices, visual_references=visual_refs)
        if planned_voices
        else []
    )
    if not norm_planned:
        return [], desc_text, summary_text
    if not prune_unused:
        return norm_planned, desc_text, summary_text

    has_dialogue = bool(_DIALOGUE_TAG_BLOCK_RE.search(desc_text) or _DIALOGUE_TAG_ANY_RE.search(desc_text))
    has_audio_tag = bool(re.search(r"<\s*Audio\s+\d+\s*>", desc_text, flags=re.IGNORECASE))
    if not has_dialogue and not has_audio_tag:
        clean_sum = re.sub(r"\s*[^.]*<\s*Audio\s+\d+\s*>[^.]*\.?", "", summary_text or "", flags=re.IGNORECASE).strip()
        return [], desc_text, clean_sum

    if len(norm_planned) == 1:
        return norm_planned, desc_text, summary_text

    d_spans = [m.start() for m in _DIALOGUE_TAG_BLOCK_RE.finditer(desc_text)]
    kept: List[Dict[str, Any]] = []
    for v in norm_planned:
        aslot = int(v["audio_slot"])
        spk = str(v["speaker_id"])
        tslot = v.get("target_subject_slot")
        role = str(v.get("target_role") or "subject")
        cited_audio = bool(re.search(rf"<\s*Audio\s+{aslot}\s*>", desc_text, flags=re.IGNORECASE))
        cited_spk = bool(re.search(rf"\([^)]*\b{re.escape(spk)}\b[^)]*\)", desc_text, flags=re.IGNORECASE))
        cited_subj_speaking = False
        if role == "subject" and tslot:
            subj_pat = re.compile(rf"<\s*Subject\s+{int(tslot)}\s*>", flags=re.IGNORECASE)
            for ds in d_spans:
                window = desc_text[max(0, ds - 140) : ds]
                if subj_pat.search(window):
                    cited_subj_speaking = True
                    break
        elif role == "narrator":
            if re.search(r"\b(?:narrator|voiceover|voice-over)\b", desc_text, flags=re.IGNORECASE):
                cited_subj_speaking = True
        if cited_audio or cited_spk or cited_subj_speaking:
            kept.append(dict(v))

    if not kept:
        kept = [dict(norm_planned[0])]

    if len(kept) == len(norm_planned):
        return norm_planned, desc_text, summary_text

    audio_remap: Dict[int, int] = {}
    spk_remap: Dict[str, str] = {}
    recompacted: List[Dict[str, Any]] = []
    for new_slot, v in enumerate(kept, start=1):
        old_slot = int(v["audio_slot"])
        old_spk = str(v["speaker_id"])
        new_spk = f"S{new_slot}"
        audio_remap[old_slot] = new_slot
        spk_remap[old_spk.upper()] = new_spk
        v_copy = dict(v)
        v_copy["audio_slot"] = new_slot
        v_copy["speaker_id"] = new_spk
        recompacted.append(v_copy)

    def _remap_tokens(text_in: str) -> str:
        if not text_in:
            return text_in

        def _sub_aud(m: re.Match[str]) -> str:
            old_n = int(m.group(1))
            if old_n in audio_remap:
                return f"<Audio {audio_remap[old_n]}>"
            return ""

        def _sub_spk(m: re.Match[str]) -> str:
            parts = [p.strip() for p in m.group(1).split(",")]
            remapped = [spk_remap.get(p.upper(), p) for p in parts]
            return "(" + ",".join(remapped) + ")"

        out = re.sub(r"<\s*Audio\s+(\d+)\s*>", _sub_aud, text_in, flags=re.IGNORECASE)
        out = re.sub(r"\(\s*(S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*)\s*\)", _sub_spk, out, flags=re.IGNORECASE)
        return re.sub(r"[ \t]{2,}", " ", out).strip()

    recompacted_norm = normalize_voice_references(recompacted, visual_references=visual_refs)
    return recompacted_norm, _remap_tokens(desc_text), _remap_tokens(summary_text)


def _build_clip_ref2va_prompt(
    rc: Mapping[str, Any],
    *,
    refs: Sequence[Mapping[str, Any]],
    voice_refs: Sequence[Mapping[str, Any]] = (),
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    styles: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    dialogue_mode: str,
    music_mode: str,
    visual_style: Optional[Mapping[str, Any]] = None,
    prune_unused_voices: bool = True,
    verbatim: bool = False,
    chain_from_previous: bool = False,
    visible_duration_sec: Optional[float] = None,
    clip_local_slots: bool = True,
    source_clip_refs: Optional[Sequence[Mapping[str, Any]]] = None,
    window_duration_sec: Optional[float] = None,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: str = "native",
    voice_swap: Optional[Mapping[str, Any]] = None,
    operator_text: str = "",
    enforce_appearance_neutrality: bool = False,
    realism_lora_active: Optional[bool] = None,
) -> Tuple[str, str, str, int, List[Dict[str, Any]]]:
    """
    Step 4: Thin structural assembly of the canonical 6-section MiniMax-H3 `Ref2VA` prompt
    (FS-050 §3.4 & §3.5): pure native MiniMax-H3 audio only (`RETIRED_VOICE_MODE` fail-fast),
    fail-fast slot bijection, and strict per-clip `realism_lora_active`.
    """
    _ = (prune_unused_voices, operator_text, enforce_appearance_neutrality)
    raw_prompt = str(rc.get("prompt") or "").strip()
    raw_desc = str(rc.get("detailed_description") or "").strip()
    raw_summary = str(rc.get("summary") or "").strip()
    raw_style_opening = str(rc.get("style_opening") or "").strip()
    raw_subj_defs = rc.get("subject_definitions")
    raw_ret_analysis = rc.get("retention_analysis")
    raw_soundscape = str(rc.get("overall_soundscape") or rc.get("sfx_notes") or "").strip()
    raw_music = str(rc.get("non_diegetic_music") or "N/A").strip() or "N/A"

    assert_pure_native_video_audio(
        voice_mode=voice_mode,
        voice_swap=voice_swap,
        voice_references=voice_refs,
        dialogue_track=dialogue_track,
        prompt_texts=(raw_prompt, raw_desc, raw_summary, raw_style_opening, raw_soundscape, raw_music),
    )

    eff_dialogue_mode = validate_dialogue_mode(dialogue_mode, field_label="clip dialogue_mode") or "non_verbal_only"

    # Verbatim silent fail-fast gate: NEVER silently delete user-authored Verbatim `<d>...</d>` dialogue!
    if verbatim and eff_dialogue_mode == "non_verbal_only":
        has_verbatim_dialogue = bool(
            _DIALOGUE_TAG_ANY_RE.search(raw_prompt)
            or _DIALOGUE_TAG_ANY_RE.search(raw_desc)
            or _DIALOGUE_TAG_ANY_RE.search(raw_summary)
            or count_spoken_words(str(rc.get("spoken_dialogue") or "")) > 0
        )
        if has_verbatim_dialogue:
            raise FilmsValidationError(
                "SPOKEN_WORDS_EXCEEDED",
                "Verbatim clip contains spoken dialogue (<d>...</d>), but Dialogue is OFF ('non_verbal_only') for this clip. "
                "Enable per-clip Dialogue ON and try again.",
                status_code=400,
                details={"dialogue_mode": "non_verbal_only", "verbatim": True},
            )

    layout = compute_visual_slot_layout(refs)
    style_slots = list(layout["style_subject_slots"])
    eff_visual_style = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=bool(style_slots),
        style_ref_slots=style_slots,
    )

    use_realism = (
        bool(realism_lora_active)
        if realism_lora_active is not None
        else resolve_clip_realism_lora_active(
            render_profile,
            visual_style=eff_visual_style,
            dialogue_mode=eff_dialogue_mode,
            has_spoken_dialogue=bool(count_spoken_words(str(rc.get("spoken_dialogue") or "")) > 0),
            prompt_text=raw_prompt or raw_desc,
        )
    )

    # Case 1: Caller explicitly provided a full 6-section Ref2VA prompt -> normalize & validate
    if raw_prompt and is_ref2va_prompt(raw_prompt):
        sec = parse_ref2va_sections(raw_prompt)
        if not use_realism:
            for k in list(sec.keys()):
                sec[k] = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sec[k], flags=re.IGNORECASE).strip()
        if str(music_mode or "external_bed_only").strip().lower() == "external_bed_only":
            sec["non_diegetic_music"] = "N/A"
        if eff_dialogue_mode == "non_verbal_only":
            for k in ("summary", "detailed_description", "overall_soundscape"):
                sec[k] = _strip_dialogue_tags(sec[k])
        sec["overall_soundscape"] = strip_canned_soundscape_suffix(sec["overall_soundscape"]) or sec["overall_soundscape"]

        assembled = format_ref2va_prompt(
            detailed_description=sec["detailed_description"],
            overall_soundscape=sec["overall_soundscape"],
            references=refs,
            voice_references=(),
            summary=sec["summary"],
            render_profile=render_profile,
            music_mode=music_mode,
            non_diegetic_music=sec["non_diegetic_music"],
            subject_definitions=sec["subject_definitions"],
            retention_analysis=sec["retention_analysis"],
            style_opening=raw_style_opening,
            visual_style=eff_visual_style,
            chain_from_previous=chain_from_previous,
            visible_duration_sec=visible_duration_sec,
            auto_anchor_missing_subjects=bool(verbatim),
            voice_mode="native",
            dialogue_mode=eff_dialogue_mode,
            realism_lora_active=use_realism,
        )
        validated_sec = validate_ref2va_prompt(
            assembled,
            refs,
            voice_references=(),
            render_profile=render_profile,
            dialogue_mode=eff_dialogue_mode,
            visual_style=eff_visual_style,
            strict_style_sections=True,
            chain_from_previous=chain_from_previous,
            visible_duration_sec=visible_duration_sec,
            window_duration_sec=window_duration_sec,
            overlap_frames=overlap_frames,
            voice_mode="native",
            realism_lora_active=use_realism,
        )
        if eff_dialogue_mode == "non_verbal_only":
            spoken = ""
            words = 0
        else:
            d_blocks = extract_dialogue_blocks(validated_sec["detailed_description"])
            spoken = " ".join(d_blocks) if d_blocks else str(rc.get("spoken_dialogue") or "").strip()
            words = count_spoken_words(spoken)
        return assembled, validated_sec["overall_soundscape"], spoken, words, []

    # Case 2 (Standard Path): Thin structural assembly preserving LLM semantic sections
    desc_text = raw_desc or raw_prompt
    if not desc_text:
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Compiler returned an empty detailed_description/prompt for clip.",
            status_code=502,
        )

    def _remap_any_lines(raw_lines: Any) -> Any:
        if raw_lines is None:
            return None
        if isinstance(raw_lines, str):
            return _remap_episode_slots_to_clip_slots(
                raw_lines,
                clip_refs=refs,
                subjects=subjects,
                items=items,
                sets=sets,
                styles=styles,
                clip_local=clip_local_slots,
                source_clip_refs=source_clip_refs,
            )
        if isinstance(raw_lines, (list, tuple)):
            return [
                _remap_episode_slots_to_clip_slots(
                    str(ln),
                    clip_refs=refs,
                    subjects=subjects,
                    items=items,
                    sets=sets,
                    styles=styles,
                    clip_local=clip_local_slots,
                    source_clip_refs=source_clip_refs,
                )
                for ln in raw_lines
                if str(ln or "").strip()
            ]
        return raw_lines

    desc_text = _remap_episode_slots_to_clip_slots(
        desc_text,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        styles=styles,
        target_tag="Subject",
        clip_local=clip_local_slots,
        source_clip_refs=source_clip_refs,
    )
    summary_text = _remap_episode_slots_to_clip_slots(
        raw_summary,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        styles=styles,
        target_tag="Subject",
        clip_local=clip_local_slots,
        source_clip_refs=source_clip_refs,
    )
    style_opening_text = _remap_episode_slots_to_clip_slots(
        raw_style_opening,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        styles=styles,
        target_tag="Subject",
        clip_local=clip_local_slots,
        source_clip_refs=source_clip_refs,
    )
    remapped_subj_defs = _remap_any_lines(raw_subj_defs)
    remapped_ret_analysis = _remap_any_lines(raw_ret_analysis)

    if eff_dialogue_mode == "non_verbal_only":
        desc_text = _strip_dialogue_tags(desc_text)
        summary_text = _strip_dialogue_tags(summary_text)
        soundscape_text = _strip_dialogue_tags(raw_soundscape)
    else:
        soundscape_text = raw_soundscape

    assembled = format_ref2va_prompt(
        detailed_description=desc_text,
        overall_soundscape=soundscape_text,
        references=refs,
        voice_references=(),
        summary=summary_text,
        render_profile=render_profile,
        music_mode=music_mode,
        non_diegetic_music=raw_music,
        subject_definitions=remapped_subj_defs,
        retention_analysis=remapped_ret_analysis,
        style_opening=style_opening_text,
        visual_style=eff_visual_style,
        chain_from_previous=chain_from_previous,
        visible_duration_sec=visible_duration_sec,
        auto_anchor_missing_subjects=bool(verbatim),
        voice_mode="native",
        dialogue_mode=eff_dialogue_mode,
        realism_lora_active=use_realism,
    )
    validated_sec = validate_ref2va_prompt(
        assembled,
        refs,
        voice_references=(),
        render_profile=render_profile,
        dialogue_mode=eff_dialogue_mode,
        visual_style=eff_visual_style,
        strict_style_sections=True,
        chain_from_previous=chain_from_previous,
        visible_duration_sec=visible_duration_sec,
        window_duration_sec=window_duration_sec,
        overlap_frames=overlap_frames,
        voice_mode="native",
        realism_lora_active=use_realism,
    )
    if eff_dialogue_mode == "non_verbal_only":
        spoken = ""
        words = 0
    else:
        d_blocks = extract_dialogue_blocks(validated_sec["detailed_description"])
        spoken = " ".join(d_blocks) if d_blocks else str(rc.get("spoken_dialogue") or "").strip()
        words = count_spoken_words(spoken)
    return assembled, validated_sec["overall_soundscape"], spoken, words, []


def _validate_and_hydrate_compiled_clips(
    raw_payload: Mapping[str, Any],
    *,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    styles: Sequence[Mapping[str, Any]] = (),
    voices: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    expected_clip_count: int,
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    episode_id: Optional[str] = None,
    premise: str = "",
    music: Optional[Mapping[str, Any]] = None,
    backend: str = "agy-local",
    latency_ms: float = 0.0,
    level2_enabled: bool = True,
    require_craft_terms: bool = False,
    fast_cuts: bool = False,
    default_num_frames: int = CLIP_NUM_FRAMES,
    dialogue_mode: str = "non_verbal_only",
    music_mode: str = "external_bed_only",
    episode_mode: str = "multi_scenario_montage",
    aspect_ratio: Optional[str] = None,
    visual_style: Optional[Mapping[str, Any]] = None,
    ref_image_size: Optional[str] = None,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_voices_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_dialogue_modes: Optional[Sequence[Optional[str]]] = None,
    clip_dialogue_tracks: Optional[Sequence[Optional[Mapping[str, Any]]]] = None,
    clip_voice_modes: Optional[Sequence[Optional[str]]] = None,
    clip_voice_swaps: Optional[Sequence[Optional[Mapping[str, Any]]]] = None,
    clip_room_acoustics_presets: Optional[Sequence[Optional[str]]] = None,
    ref_image_max_edge_px: Optional[int] = None,
    creator: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Validates raw compiler JSON output, compacts per-clip `1..K` visual references and `0..3`
    voice references (`0` ghost refs), formats every clip into canonical 6-section `Ref2VA`
    prose (zero word/shot caps), and runs `validate_episode_manifest(..., strict_profile=True)`.
    """
    if not isinstance(raw_payload, Mapping):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Compiled episode payload must be a JSON object.", status_code=502)

    raw_clips = raw_payload.get("clips")
    if not isinstance(raw_clips, list):
        raise FilmsError("AGY_MALFORMED_OUTPUT", "Compiled episode payload missing 'clips' array.", status_code=502)
    if len(raw_clips) != int(expected_clip_count):
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            f"Compiler returned {len(raw_clips)} clips but {expected_clip_count} were requested.",
            status_code=502,
            details={"expected_clip_count": expected_clip_count, "actual_clip_count": len(raw_clips)},
        )

    top_terms: List[str] = []
    for t in raw_payload.get("craft_lookup_terms") or []:
        ts = str(t or "").strip()
        if ts and ts not in top_terms:
            top_terms.append(ts)

    hydrated_clips: List[Dict[str, Any]] = []
    used_items_by_key: Dict[str, Dict[str, Any]] = {}
    used_voices_by_key: Dict[str, Dict[str, Any]] = {}
    any_voices_used = False
    for idx, rc in enumerate(raw_clips, start=1):
        if not isinstance(rc, Mapping):
            raise FilmsError("AGY_MALFORMED_OUTPUT", f"Compiled clip #{idx} is not a JSON object.", status_code=502)
        if not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Compiler returned an empty prompt for clip {idx}.",
                status_code=502,
            )

        clip_terms: List[str] = []
        for t in rc.get("craft_lookup_terms") or []:
            ts = str(t or "").strip()
            if ts and ts not in clip_terms:
                clip_terms.append(ts)
            if ts and ts not in top_terms:
                top_terms.append(ts)

        c_seed = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        c_premise = str(c_seed.get("text") or "") if isinstance(c_seed, Mapping) else premise

        planned_refs = (
            [
                {k: v for k, v in dict(r).items() if k != "local_path"}
                for r in clip_refs_plan[idx - 1]
            ]
            if (clip_refs_plan and idx - 1 < len(clip_refs_plan) and clip_refs_plan[idx - 1])
            else None
        )
        has_explicit_override = bool(
            rc.get("subject_labels") or rc.get("item_ids") or rc.get("asset_ids") or rc.get("set_ids") or rc.get("references")
        )
        # When `clip_refs_plan` pre-assigned exact `<Picture 1..K>` slots for the LLM, preserve them
        # unless a legacy mock caller explicitly supplied override arrays without a pre-planned match.
        if planned_refs and not has_explicit_override:
            refs = planned_refs
        else:
            refs = _assign_clip_references(
                rc,
                clip_index=idx,
                subjects=subjects,
                sets=sets,
                items=items,
                styles=styles,
                clip_seed=c_seed,
                premise_text=c_premise,
            )
        if not refs:
            raise FilmsValidationError(
                "MISSING_ASSET",
                f"Clip {idx} has no assigned <Picture 1..K> reference image. Select at least one reference from people/ or assets/.",
                status_code=400,
            )

        for r in refs:
            if r.get("kind") in ("weapon", "prop", "vehicle"):
                ukey = str(r.get("drive_file_id") or r.get("drive_name") or r.get("item_id"))
                used_items_by_key[ukey] = dict(r)

        if isinstance(rc.get("voice_references"), list) and len(rc.get("voice_references") or ()) > 0:
            assert_pure_native_video_audio(voice_references=rc.get("voice_references"), clip_index=idx)
        if clip_voices_plan and idx - 1 < len(clip_voices_plan) and clip_voices_plan[idx - 1]:
            assert_pure_native_video_audio(voice_references=clip_voices_plan[idx - 1], clip_index=idx)
        if voices:
            assert_pure_native_video_audio(voices=voices, clip_index=idx)

        c_chained, c_transition = assert_chaining_allowed(
            rc.get("chain_from_previous", False),
            transition_from_previous=rc.get("transition_from_previous"),
            env=env,
            clip_index=idx,
        )
        if c_chained and idx == 1:
            raise FilmsValidationError(
                "INVALID_CHAIN_ON_FIRST_CLIP",
                "Clip 1 cannot set chain_from_previous=true.",
                status_code=400,
                details={"clip_index": 1},
            )
        fallback_frames = (
            (56 if (idx % 2 == 1) else 73)
            if fast_cuts
            else snap_clip_num_frames(default_num_frames, default=CLIP_NUM_FRAMES)
        )
        raw_c_frames = rc.get("num_frames")
        if c_chained:
            c_frames = validate_clip_num_frames(
                raw_c_frames if raw_c_frames is not None else fallback_frames,
                allowed_frames=CANONICAL_CLIP_NUM_FRAMES,
                allow_default_if_none=False,
            )
        elif not level2_enabled and raw_c_frames is not None:
            c_frames = validate_clip_num_frames(
                raw_c_frames,
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                allow_default_if_none=False,
            )
        elif raw_c_frames is not None and not isinstance(raw_c_frames, bool):
            c_frames = snap_clip_num_frames(raw_c_frames, default=fallback_frames)
        else:
            c_frames = fallback_frames
        c_continuation = resolve_clip_continuation(
            c_frames,
            chain_from_previous=c_chained,
            raw_continuation=rc.get("continuation"),
        )
        c_dur = effective_clip_visible_duration_sec(
            c_frames,
            chain_from_previous=c_chained,
            continuation=c_continuation,
        )
        c_window_dur = effective_clip_window_duration_sec(
            c_frames,
            chain_from_previous=c_chained,
            continuation=c_continuation,
        )
        c_ov_frames = (
            int(c_continuation["overlap_frames"])
            if (c_chained and c_continuation)
            else CONTINUATION_OVERLAP_FRAMES
        )
        if c_chained:
            refs = validate_clip_frame_roles(
                refs,
                visible_duration_sec=c_dur,
                num_frames=c_frames,
                chain_from_previous=True,
                continuation=c_continuation,
                clip_index=idx,
            )

        raw_clip_dt = (
            clip_dialogue_tracks[idx - 1]
            if (clip_dialogue_tracks and idx - 1 < len(clip_dialogue_tracks) and clip_dialogue_tracks[idx - 1] is not None)
            else rc.get("dialogue_track")
        )
        raw_clip_vmode = (
            clip_voice_modes[idx - 1]
            if (clip_voice_modes and idx - 1 < len(clip_voice_modes) and clip_voice_modes[idx - 1] is not None)
            else rc.get("voice_mode")
        )
        raw_clip_vswap = (
            clip_voice_swaps[idx - 1]
            if (clip_voice_swaps and idx - 1 < len(clip_voice_swaps) and clip_voice_swaps[idx - 1] is not None)
            else rc.get("voice_swap")
        )
        raw_clip_acoustics = (
            clip_room_acoustics_presets[idx - 1]
            if (clip_room_acoustics_presets and idx - 1 < len(clip_room_acoustics_presets) and clip_room_acoustics_presets[idx - 1] is not None)
            else rc.get("room_acoustics_preset")
        )
        assert_pure_native_video_audio(
            voice_mode=raw_clip_vmode,
            voice_swap=raw_clip_vswap,
            voice_references=rc.get("voice_references"),
            voice_refs=rc.get("voice_refs"),
            dialogue_track=raw_clip_dt,
            clip_index=idx,
        )
        clip_scene_text = " ".join(
            p for p in (str(rc.get("situation") or "").strip(), c_premise) if p
        )
        clip_acoustics_res = resolve_room_acoustics_preset(raw_clip_acoustics, scene_text=clip_scene_text)

        clip_layout = compute_visual_slot_layout(refs)
        clip_style_slots = list(clip_layout["style_subject_slots"])
        eff_clip_style = resolve_visual_style(
            episode_style=visual_style,
            has_style_reference=bool(clip_style_slots or styles),
            style_ref_slots=clip_style_slots,
        )

        explicit_rc_dm = (
            validate_dialogue_mode(
                rc["dialogue_mode"],
                field_label=f"Clip {idx} dialogue_mode",
                allow_none=True,
            )
            if "dialogue_mode" in rc
            else None
        )
        planned_dm = (
            clip_dialogue_modes[idx - 1]
            if (clip_dialogue_modes and idx - 1 < len(clip_dialogue_modes))
            else None
        )
        clip_dm = resolve_effective_clip_dialogue_mode(
            {
                "dialogue_mode": explicit_rc_dm if explicit_rc_dm is not None else planned_dm,
                "voice_mode": "native",
                "references": refs,
            },
            episode_dialogue_mode=dialogue_mode,
        )

        def _ordered_ref_ids(seq: Sequence[Mapping[str, Any]]) -> List[Tuple[str, str, str]]:
            return [
                (
                    str(r.get("kind") or "").strip().lower(),
                    str(r.get("object_path") or r.get("drive_file_id") or r.get("id") or "").strip().lower(),
                    str(r.get("drive_name") or r.get("name") or "").strip().lower(),
                )
                for r in (seq or ())
                if isinstance(r, Mapping)
            ]

        refs_match_planned = bool(planned_refs) and (_ordered_ref_ids(refs) == _ordered_ref_ids(planned_refs))
        use_clip_local = bool(
            (planned_refs and not has_explicit_override)
            or (not level2_enabled)
            or refs_match_planned
            or (isinstance(rc.get("references"), list) and bool(rc["references"]))
        )

        clip_realism_active = resolve_clip_realism_lora_active(
            render_profile,
            visual_style=eff_clip_style,
            dialogue_mode=clip_dm,
            has_spoken_dialogue=bool(count_spoken_words(str(rc.get("spoken_dialogue") or "")) > 0),
            prompt_text=str(rc.get("detailed_description") or rc.get("prompt") or ""),
        )

        prompt_text, soundscape_out, spoken, words, active_voice_refs = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=(),
            subjects=subjects,
            items=items,
            sets=sets,
            styles=styles,
            render_profile=render_profile,
            dialogue_mode=clip_dm,
            music_mode=music_mode,
            visual_style=eff_clip_style,
            prune_unused_voices=False,
            verbatim=(not level2_enabled),
            chain_from_previous=c_chained,
            visible_duration_sec=c_dur,
            clip_local_slots=use_clip_local,
            source_clip_refs=(planned_refs if (planned_refs and not use_clip_local) else None),
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            voice_mode="native",
            realism_lora_active=clip_realism_active,
        )

        raw_seed = rc.get("seed")
        try:
            seed_val = int(raw_seed) if raw_seed is not None and int(raw_seed) > 0 else secrets.randbelow(2**31 - 1) + 1
        except (TypeError, ValueError):
            seed_val = secrets.randbelow(2**31 - 1) + 1

        c_cam_style = (
            clip_camera_styles[idx - 1]
            if (clip_camera_styles and idx - 1 < len(clip_camera_styles) and isinstance(clip_camera_styles[idx - 1], Mapping))
            else None
        )
        clip_entry: Dict[str, Any] = {
            "clip_index": idx,
            "beat_role": str(rc.get("beat_role") or f"clip_{idx}").strip(),
            "shot_scale": str(rc.get("shot_scale") or "").strip(),
            "camera_motion": str(rc.get("camera_motion") or "").strip(),
            "sfx_notes": soundscape_out,
            "craft_lookup_terms": clip_terms,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "transition_from_previous": c_transition,
            "chain_from_previous": c_chained,
            "continuation": c_continuation,
            "seed": seed_val,
            "prompt": prompt_text,
            "dialogue_mode": clip_dm,
            "voice_mode": "native",
            "voice_swap": None,
            "realism_lora_active": clip_realism_active,
            "room_acoustics_preset": clip_acoustics_res["requested_preset"],
            "room_acoustics_resolved": clip_acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": [],
        }
        if rc.get("situation"):
            clip_entry["situation"] = str(rc.get("situation"))
        if c_cam_style:
            clip_entry["camera_style_id"] = str(c_cam_style.get("id") or "")
            clip_entry["camera_style_label"] = str(c_cam_style.get("label") or "")
        clip_entry["style_signature"] = str(eff_clip_style.get("signature") or "")
        clip_entry["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_entry)
        hydrated_clips.append(clip_entry)

    manifest_items = list(used_items_by_key.values()) if used_items_by_key else []
    manifest_voices = list(used_voices_by_key.values()) if used_voices_by_key else []
    eff_dialogue_mode = (
        "dialogue_allowed"
        if any(c.get("dialogue_mode") == "dialogue_allowed" for c in hydrated_clips)
        else "non_verbal_only"
    )
    ar_info = resolve_aspect_ratio_dimensions(
        aspect_ratio or DEFAULT_ASPECT_RATIO,
        render_profile=render_profile,
        strict=True,
    )
    eff_ep_visual_style = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=bool(styles) or any(
            str(r.get("kind") or "").lower() == "style"
            for c in hydrated_clips
            for r in (c.get("references") or [])
        ),
    )
    eff_ref_image_size = resolve_ref_image_size(
        hydrated_clips,
        requested_ref_image_size=ref_image_size,
        is_stylized=bool(eff_ep_visual_style.get("is_stylized")),
        visual_style=eff_ep_visual_style,
    )
    try:
        eff_max_edge_px = validate_ref_image_max_edge_px(ref_image_max_edge_px, default=REF_IMAGE_MAX_EDGE_PX)
    except ValueError as exc:
        raise FilmsValidationError("INVALID_REF_IMAGE_RESOLUTION", str(exc), status_code=400) from exc
    manifest: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": episode_id or generate_episode_id(channel_id),
        "channel_id": channel_id,
        "creator": creator,
        "title": title,
        "description": description,
        "dialogue_mode": eff_dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "aspect_ratio": ar_info["aspect_ratio"],
        "visual_style": eff_ep_visual_style,
        "ref_image_size": eff_ref_image_size,
        "ref_image_max_edge_px": eff_max_edge_px,
        "created_at": _utc_now_iso(),
        "premise": premise or str(raw_payload.get("premise_summary") or "").strip(),
        "clip_count": int(expected_clip_count),
        "video_spec": {
            "aspect_ratio": ar_info["aspect_ratio"],
            "width": ar_info["production_width"],
            "height": ar_info["production_height"],
            "fps": CLIP_FPS,
            "num_frames": CLIP_NUM_FRAMES,
            "clip_duration_sec": CLIP_DURATION_SEC,
            "export_profile": "mp4_hq",
            "video_crf": 14.0,
        },
        "render_profile": dict(render_profile),
        "assets": {
            "subjects": list(subjects),
            "items": manifest_items,
            "sets": list(sets),
            "styles": list(styles),
            "voices": manifest_voices,
            "music": dict(music) if isinstance(music, Mapping) else None,
        },
        "clips": hydrated_clips,
        "compiler_telemetry": {
            "level2_enabled": bool(level2_enabled),
            "backend": backend,
            "latency_ms": round(float(latency_ms), 2),
            "reroll_history": [],
        },
    }
    validated_ep = validate_episode_manifest(manifest, strict_profile=True, env=env)
    for c_norm in validated_ep.get("clips") or []:
        c_norm["needs_recompile"] = False
        c_norm["recompile_reason"] = ""
        c_norm["compiled_input_hash"] = compute_clip_compile_fingerprint(c_norm)
    return validated_ep


# ---------------------------------------------------------------------------
# Level 2 OFF Verbatim Pass-Through (< 200 ms, 0 agy / 0 craft-lookup / 0 LLM)
# ---------------------------------------------------------------------------
def compile_verbatim_episode(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Zero-LLM / zero-agy / zero-MCP verbatim clip builder (< 200 ms).
    Wraps operator-authored clip prompts into canonical 6-section `Ref2VA` format
    binding compacted `person`, `weapon`/`prop`/`vehicle`, `set`, and `style` references
    with dedicated pre-`[Shot 1]` `style_opening` and truthful provenance retention lines.
    """
    t0 = time.perf_counter()
    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    assert_pure_native_video_audio(
        voice_mode=request.get("voice_mode"),
        voice_swap=request.get("voice_swap"),
        voice_references=request.get("voice_references"),
        voice_refs=request.get("voice_refs"),
        voices=request.get("voices"),
        dialogue_track=request.get("dialogue_track"),
    )
    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    styles = _normalize_style_inputs(request.get("styles") or [])
    voices: List[Dict[str, Any]] = []
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items) and not (episode_mode in ("custom_clip_builder", "director_chapter") and (sets or styles or items)):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    eff_visual_style = resolve_visual_style(
        episode_style=request.get("visual_style"),
        channel_default_style=eff_manifest.get("default_visual_style"),
        has_style_reference=bool(styles),
    )
    render_profile = resolve_effective_render_profile_for_style(
        request.get("render_profile"),
        visual_style=eff_visual_style,
        steps=request.get("steps"),
        channel_id=cid,
        env=env,
        strict=True,
    )

    raw_clips = request.get("clips")
    if isinstance(raw_clips, list) and len(raw_clips) > 0:
        raw_cc = request.get("clip_count") if request.get("clip_count") is not None else len(raw_clips)
        if isinstance(raw_cc, bool):
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
                status_code=400,
            )
        try:
            clip_count = int(raw_cc)
        except (TypeError, ValueError) as exc:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
                status_code=400,
            ) from exc
        if clip_count < MIN_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count}.",
                status_code=400,
            )
        if len(raw_clips) != clip_count:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Expected {clip_count} verbatim clips; received {len(raw_clips)}.",
                status_code=400,
            )
        prepared_clips = list(raw_clips)
    else:
        raw_cc = request.get("clip_count") if request.get("clip_count") is not None else DEFAULT_EPISODE_CLIPS
        if isinstance(raw_cc, bool):
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
                status_code=400,
            )
        try:
            clip_count = int(raw_cc)
        except (TypeError, ValueError) as exc:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
                status_code=400,
            ) from exc
        if clip_count < MIN_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count}.",
                status_code=400,
            )
        bound_items = _resolve_seed_bound_items(seed=None, premise_text=premise, available_items=items)
        total_refs = len(subjects) + len(bound_items) + len(sets) + len(styles)
        if total_refs > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                (
                    f"Selected {total_refs} visual references ({len(subjects)} people, {len(bound_items)} assets, "
                    f"{len(sets)} sets, {len(styles)} styles; Style Reference images count toward MiniMax-H3's "
                    f"{MAX_REFS_PER_CLIP}-visual ceiling). Deselect {total_refs - MAX_REFS_PER_CLIP} reference(s) and try again."
                ),
                status_code=400,
            )
        preview_visual_refs: List[Dict[str, Any]] = []
        v_slot = 1
        for s in subjects:
            preview_visual_refs.append({"picture_slot": v_slot, "kind": "person", "drive_file_id": s["drive_file_id"]})
            v_slot += 1
        for it in bound_items:
            preview_visual_refs.append({"picture_slot": v_slot, "kind": it["kind"], "drive_file_id": it["drive_file_id"]})
            v_slot += 1
        for st in sets:
            preview_visual_refs.append({"picture_slot": v_slot, "kind": "set", "drive_file_id": st["drive_file_id"]})
            v_slot += 1
        style_slots_preview: List[int] = []
        for sty in styles:
            preview_visual_refs.append({"picture_slot": v_slot, "kind": "style", "drive_file_id": sty["drive_file_id"]})
            style_slots_preview.append(v_slot)
            v_slot += 1
        default_verbatim_action = (
            "dynamic action scene with clear spatial staging"
            if eff_visual_style.get("is_stylized")
            else "clear physical scene with direct spatial staging"
        )
        verbatim_style_opening = build_default_style_opening(eff_visual_style, style_ref_slots=style_slots_preview)

        subj_slots = [f"<Subject {i}>" for i in range(1, len(subjects) + 1)]
        subjs_tag = (
            ", ".join(subj_slots[:-1]) + f" and {subj_slots[-1]}"
            if len(subj_slots) > 1
            else (subj_slots[0] if subj_slots else "<Subject 1>")
        )
        item_offset = len(subj_slots)
        item_suffix = (
            " with " + " and ".join(f"<Subject {item_offset + i}>" for i in range(1, len(bound_items) + 1))
            if bound_items
            else ""
        )
        set_offset = item_offset + len(bound_items)
        set_suffix = (
            " inside " + " and ".join(f"<Subject {set_offset + i}>" for i in range(1, len(sets) + 1))
            if sets
            else ""
        )

        verb_dt_list = _extract_request_clip_dialogue_tracks(request, clip_count)
        prepared_clips = []
        for idx in range(1, clip_count + 1):
            role = f"Clip {idx}"
            c_dt = verb_dt_list[idx - 1] if idx - 1 < len(verb_dt_list) else None
            assert_pure_native_video_audio(dialogue_track=c_dt, clip_index=idx)
            base_desc = (
                f"[Shot 1] Verbatim Clip {idx}: {subjs_tag}{item_suffix}{set_suffix}, "
                f"{premise or default_verbatim_action}."
            )
            clip_prep: Dict[str, Any] = {
                "clip_index": idx,
                "beat_role": role,
                "style_opening": verbatim_style_opening,
                "detailed_description": base_desc,
                "overall_soundscape": "Natural ambient room tone and physical impact sounds matching the visible action.",
                "spoken_dialogue": "",
                "subject_labels": [s["label"] for s in subjects],
                "item_ids": [it["item_id"] for it in bound_items],
                "set_ids": [st["set_id"] for st in sets],
                "voice_references": [],
                "craft_lookup_terms": [],
            }
            prepared_clips.append(clip_prep)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    req_default_frames = (
        snap_clip_num_frames(request.get("num_frames"), default=CLIP_NUM_FRAMES)
        if request.get("num_frames") is not None
        else CLIP_NUM_FRAMES
    )
    req_aspect = request.get("aspect_ratio") or eff_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    raw_verb_dms = request.get("clip_dialogue_modes")
    verb_clip_dms: Optional[List[Optional[str]]] = None
    if isinstance(raw_verb_dms, (list, tuple)):
        verb_clip_dms = [
            validate_dialogue_mode(dm_i, field_label=f"clip_dialogue_modes[{i}]", allow_none=True)
            for i, dm_i in enumerate(raw_verb_dms)
        ]
    verb_clip_dts = _extract_request_clip_dialogue_tracks(request, clip_count)
    verb_clip_vmodes = _extract_request_clip_list_field(request, list_key="clip_voice_modes", clip_key="voice_mode", clip_count=clip_count)
    verb_clip_vswaps = _extract_request_clip_list_field(request, list_key="clip_voice_swaps", clip_key="voice_swap", clip_count=clip_count)
    verb_clip_acoustics = _extract_request_clip_list_field(request, list_key="clip_room_acoustics_presets", clip_key="room_acoustics_preset", clip_count=clip_count)
    for idx_v in range(1, clip_count + 1):
        assert_pure_native_video_audio(
            voice_mode=verb_clip_vmodes[idx_v - 1],
            voice_swap=verb_clip_vswaps[idx_v - 1],
            dialogue_track=verb_clip_dts[idx_v - 1],
            clip_index=idx_v,
        )
    return _validate_and_hydrate_compiled_clips(
        {"clips": prepared_clips},
        subjects=subjects,
        sets=sets,
        items=items,
        styles=styles,
        voices=[],
        render_profile=render_profile,
        expected_clip_count=clip_count,
        channel_id=cid,
        episode_id=request.get("episode_id"),
        premise=premise,
        music=music,
        backend="verbatim",
        latency_ms=elapsed_ms,
        level2_enabled=False,
        require_craft_terms=False,
        default_num_frames=req_default_frames,
        dialogue_mode=dialogue_mode,
        music_mode=music_mode,
        episode_mode=episode_mode,
        aspect_ratio=str(req_aspect),
        visual_style=eff_visual_style,
        ref_image_size=request.get("ref_image_size"),
        clip_dialogue_modes=verb_clip_dms,
        clip_dialogue_tracks=verb_clip_dts,
        clip_voice_modes=verb_clip_vmodes,
        clip_voice_swaps=verb_clip_vswaps,
        clip_room_acoustics_presets=verb_clip_acoustics,
        ref_image_max_edge_px=request.get("ref_image_max_edge_px"),
        creator=request.get("creator"),
        title=request.get("title"),
        description=request.get("description"),
        env=env,
    )


# ---------------------------------------------------------------------------
# Optional Warm-Only `qwen3.8-27b` Compiler Execution (Spec 880 Lease Safe)
# ---------------------------------------------------------------------------
def _compile_via_warm_qwen(
    *,
    prompt: str,
    system_prompt: Optional[str] = None,
    craft_question: str = "",
    env: Optional[Mapping[str, str]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_call_fn: Optional[Callable[..., Any]] = None,
    cancel_token: Optional[Any] = None,
    thinking: Any = None,
    transport_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    _ = (craft_question, mcp_call_fn)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_sys_prompt = system_prompt if system_prompt is not None else _load_minimax_h3_system_prompt(env=eff_env)

    warm = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65) if qwen_client_fn is None else {
        "endpoint_url": "http://127.0.0.1:8000/v1",
        "bearer_token": "EMPTY",
        "model_alias": "qwen3.8-27b",
        "gpu_tier": "A100",
    }
    if warm is None:
        raise FilmsError(
            "WARM_QWEN_UNAVAILABLE",
            "No warm Colab `qwen3.8-27b` GPU endpoint is currently online. "
            "Use `auto` or another configured provider, or start a warm Colab serving session first.",
            status_code=503,
            details={"suggested_backend": "auto"},
        )

    from platodoom.films import acquire_films_llm_lease, release_films_llm_lease

    lease_slug = f"films-compile-{os.getpid()}-{secrets.token_hex(3)}"
    endpoint_url = str(warm["endpoint_url"])
    acquire_films_llm_lease(
        endpoint_url,
        model_alias=str(warm.get("model_alias") or "qwen3.8-27b"),
        gpu_tier=warm.get("gpu_tier"),
        role="borrower",
        session_slug=lease_slug,
        env=eff_env,
    )
    try:
        messages = [
            {
                "role": "system",
                "content": eff_sys_prompt,
            },
            {"role": "user", "content": prompt},
        ]
        if qwen_client_fn is not None:
            raw_resp = qwen_client_fn(messages=messages, warm_endpoint=warm, craft_terms=[])
            if isinstance(raw_resp, dict):
                payload = raw_resp
            else:
                payload = _extract_json_object_from_text(str(raw_resp))
        else:
            from platodoom.llm_providers import LLMProviderError, invoke_llm_structured_json

            try:
                inv_res = invoke_llm_structured_json(
                    system_prompt=eff_sys_prompt,
                    user_prompt=prompt,
                    response_schema=EPISODE_COMPILE_JSON_SCHEMA,
                    backend="qwen3.8-27b",
                    base_url=endpoint_url,
                    api_key=str(warm.get("bearer_token") or "EMPTY"),
                    model_id=str(warm.get("model_alias") or "qwen3.8-27b"),
                    thinking=thinking,
                    cancel_token=cancel_token,
                    env=eff_env,
                    transport_fn=transport_fn,
                )
                payload = (
                    dict(inv_res.parsed_json)
                    if isinstance(inv_res.parsed_json, Mapping)
                    else _extract_json_object_from_text(inv_res.content)
                )
            except LLMProviderError as exc:
                raise FilmsError(
                    exc.code,
                    exc.message,
                    status_code=exc.status_code,
                    details=dict(exc.details or {}),
                ) from exc

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return payload, elapsed_ms
    finally:
        release_films_llm_lease(endpoint_url, session_slug=lease_slug, env=eff_env)


# ---------------------------------------------------------------------------
# Public Compilation & Single-Clip Re-Roll Entrypoints
# ---------------------------------------------------------------------------
def compile_episode_prompts(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    cancel_token: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Compiles a `1..N` (unlimited) clip episode draft (`3..8` default for Seed Bank Montage) for any valid channel:
      - `level2_enabled=False`: Verbatim pass-through (`< 200 ms`, `0` LLM calls).
      - Pure native MiniMax-H3 audio only (`RETIRED_VOICE_MODE` fail-fast BEFORE any LLM call).
      - Dynamically loads `platodoom/films_prompts/minimax_h3_ref2va.md` (`PROMPT_FILE_MISSING`).
      - Routes through `platodoom.llm_providers.invoke_llm_structured_json()` with `backend="auto"`
        default and zero arbitrary compile wall-clock timeouts.
    """
    _ = mcp_probe_fn
    level2_enabled = bool(request.get("level2_enabled", True))
    if not level2_enabled:
        return compile_verbatim_episode(request, channel_manifest=channel_manifest, env=env)

    eff_env = dict(env) if env is not None else dict(os.environ)
    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    backend = validate_compiler_backend_name(
        request.get("backend") or request.get("compiler_backend") or DEFAULT_COMPILER_BACKEND,
        allow_none=False,
        default=DEFAULT_COMPILER_BACKEND,
    ) or DEFAULT_COMPILER_BACKEND

    # Pre-LLM fail-fast pure-native audio gate (0 LLM calls on retired video voice modes)
    assert_pure_native_video_audio(
        voice_mode=request.get("voice_mode"),
        voice_swap=request.get("voice_swap"),
        voice_references=request.get("voice_references"),
        voice_refs=request.get("voice_refs"),
        voices=request.get("voices"),
        dialogue_track=request.get("dialogue_track"),
    )

    raw_cc = request.get("clip_count") if request.get("clip_count") is not None else DEFAULT_EPISODE_CLIPS
    if isinstance(raw_cc, bool):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
            status_code=400,
        )
    try:
        clip_count = int(raw_cc)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {raw_cc!r}.",
            status_code=400,
        ) from exc
    if clip_count < MIN_EPISODE_CLIPS:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count}.",
            status_code=400,
        )

    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    styles = _normalize_style_inputs(request.get("styles") or [])
    voices: List[Dict[str, Any]] = []
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=eff_env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items) and not (
        episode_mode in ("custom_clip_builder", "director_chapter") and (sets or styles or items)
    ):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    eff_visual_style = resolve_visual_style(
        episode_style=request.get("visual_style"),
        channel_default_style=eff_manifest.get("default_visual_style"),
        has_style_reference=bool(styles),
    )
    render_profile = resolve_effective_render_profile_for_style(
        request.get("render_profile"),
        visual_style=eff_visual_style,
        steps=request.get("steps"),
        channel_id=cid,
        env=eff_env,
        strict=True,
    )

    eff_manifest["dialogue_mode"] = dialogue_mode
    eff_manifest["music_mode"] = music_mode
    eff_manifest["episode_mode"] = episode_mode

    raw_clip_seeds = request.get("clip_seeds")
    explicit_multi = request.get("multi_scenario")
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        multi_scenario = True
    elif explicit_multi is not None:
        multi_scenario = bool(explicit_multi)
    elif episode_mode in ("continuous_narrative", "director_chapter"):
        multi_scenario = False
    else:
        multi_scenario = not bool(premise)

    fast_cuts = bool(request.get("fast_cuts", False)) or multi_scenario
    clip_seeds: Optional[List[Dict[str, Any]]] = None
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        clip_seeds = [
            dict(s) if isinstance(s, Mapping) else {"id": f"seed_{i + 1}", "text": str(s)}
            for i, s in enumerate(raw_clip_seeds)
        ]
    elif multi_scenario:
        sb = eff_manifest.get("seed_bank")
        if isinstance(sb, list) and len(sb) > 0:
            clip_seeds = draw_distinct_seeds(sb, clip_count)
        elif explicit_multi is True:
            clip_seeds = draw_distinct_seeds(sb or [], clip_count)
    elif not premise:
        sb = eff_manifest.get("seed_bank")
        if isinstance(sb, list) and len(sb) > 0:
            drawn = draw_random_seed(sb)
            premise = str(drawn["seed"]["text"]).strip()

    if clip_seeds:
        full_joined = " | ".join(
            f"[{i + 1}] {s.get('id', f'seed_{i + 1}')}: {str(s.get('text', '')).strip()}"
            for i, s in enumerate(clip_seeds)
        )
        if not premise or explicit_multi is True:
            premise = full_joined

    if episode_mode == "director_chapter":
        clip_camera_styles: List[Dict[str, Any]] = []
    else:
        raw_cam_bank = eff_manifest.get("camera_styles")
        if not isinstance(raw_cam_bank, list) or not raw_cam_bank:
            raw_cam_bank = get_default_knightcore_camera_styles()
        clip_camera_styles = draw_distinct_camera_styles(raw_cam_bank or [], clip_count)

    clip_refs_plan = _preassign_clip_references(
        clip_count=clip_count,
        clip_seeds=clip_seeds,
        premise=premise,
        subjects=subjects,
        items=items,
        sets=sets,
        styles=styles,
    )
    clip_voices_plan: List[List[Dict[str, Any]]] = [[] for _ in range(clip_count)]
    raw_clip_dialogue_tracks = _extract_request_clip_dialogue_tracks(request, clip_count)
    raw_clip_vmodes = _extract_request_clip_list_field(request, list_key="clip_voice_modes", clip_key="voice_mode", clip_count=clip_count)
    raw_clip_vswaps = _extract_request_clip_list_field(request, list_key="clip_voice_swaps", clip_key="voice_swap", clip_count=clip_count)
    raw_clip_acoustics = _extract_request_clip_list_field(request, list_key="clip_room_acoustics_presets", clip_key="room_acoustics_preset", clip_count=clip_count)
    req_clips_raw = request.get("clips") if isinstance(request.get("clips"), (list, tuple)) else ()

    try:
        validate_ref_image_max_edge_px(request.get("ref_image_max_edge_px"), default=REF_IMAGE_MAX_EDGE_PX)
    except ValueError as exc:
        raise FilmsValidationError("INVALID_REF_IMAGE_RESOLUTION", str(exc), status_code=400) from exc

    clip_frame_targets: List[int] = []
    for idx in range(1, clip_count + 1):
        rc_i = req_clips_raw[idx - 1] if (idx - 1 < len(req_clips_raw) and isinstance(req_clips_raw[idx - 1], Mapping)) else {}
        assert_pure_native_video_audio(
            voice_mode=raw_clip_vmodes[idx - 1],
            voice_swap=raw_clip_vswaps[idx - 1],
            voice_references=rc_i.get("voice_references"),
            voice_refs=rc_i.get("voice_refs"),
            dialogue_track=raw_clip_dialogue_tracks[idx - 1],
            clip_index=idx,
        )
        validate_room_acoustics_preset(raw_clip_acoustics[idx - 1], default="auto")
        clip_frame_targets.append(
            FAST_MONTAGE_NUM_FRAMES[(idx - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES
        )

    raw_clip_dms = request.get("clip_dialogue_modes")
    clip_dialogue_modes: List[str] = []
    for idx in range(1, clip_count + 1):
        explicit_dm = None
        if isinstance(raw_clip_dms, (list, tuple)) and idx - 1 < len(raw_clip_dms) and raw_clip_dms[idx - 1] is not None:
            explicit_dm = validate_dialogue_mode(
                raw_clip_dms[idx - 1],
                field_label=f"clip_dialogue_modes[{idx - 1}]",
                allow_none=True,
            )
        elif clip_seeds and idx - 1 < len(clip_seeds) and isinstance(clip_seeds[idx - 1], Mapping) and "dialogue_mode" in clip_seeds[idx - 1]:
            explicit_dm = validate_dialogue_mode(
                clip_seeds[idx - 1].get("dialogue_mode"),
                field_label=f"clip_seeds[{idx - 1}].dialogue_mode",
                allow_none=True,
            )
        clip_dialogue_modes.append(
            resolve_effective_clip_dialogue_mode(
                {
                    "dialogue_mode": explicit_dm,
                    "voice_mode": "native",
                    "references": clip_refs_plan[idx - 1],
                },
                episode_dialogue_mode=dialogue_mode,
            )
        )

    system_prompt = _load_minimax_h3_system_prompt(env=eff_env)

    req_aspect = request.get("aspect_ratio") or eff_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    user_prompt_text = _build_episode_compiler_prompt(
        channel_manifest=eff_manifest,
        clip_count=clip_count,
        premise=premise,
        subjects=subjects,
        sets=sets,
        items=items,
        styles=styles,
        voices=[],
        render_profile=render_profile,
        visual_style=eff_visual_style,
        aspect_ratio=str(req_aspect),
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles if clip_camera_styles else None,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_frame_targets=clip_frame_targets,
        clip_dialogue_modes=clip_dialogue_modes,
        clip_dialogue_tracks=[None] * clip_count,
        clip_voice_modes=["native"] * clip_count,
        clip_voice_swaps=[None] * clip_count,
        fast_cuts=fast_cuts,
        include_system_prompt=False,
    )

    eff_genai_fn = genai_client_fn if callable(genai_client_fn) else (
        request.get("genai_client_fn") if callable(request.get("genai_client_fn")) else None
    )
    raw_payload, elapsed_ms, _ = _invoke_compiler_llm(
        system_prompt=system_prompt,
        user_prompt=user_prompt_text,
        response_schema=EPISODE_COMPILE_JSON_SCHEMA,
        backend=backend,
        preset=request.get("preset"),
        base_url=request.get("base_url"),
        model_id=request.get("model_id"),
        api_key=request.get("api_key"),
        thinking=request.get("thinking"),
        manual_wire_protocol=request.get("manual_wire_protocol"),
        cancel_token=cancel_token,
        config=config,
        env=eff_env,
        transport_fn=transport_fn,
        subprocess_fn=subprocess_fn,
        agy_runner_fn=agy_runner_fn,
        qwen_client_fn=qwen_client_fn,
        genai_client_fn=eff_genai_fn,
        mode="compile",
    )

    return _validate_and_hydrate_compiled_clips(
        raw_payload,
        subjects=[{k: v for k, v in s.items() if k != "local_path"} for s in subjects],
        sets=[{k: v for k, v in s.items() if k != "local_path"} for s in sets],
        items=[{k: v for k, v in it.items() if k != "local_path"} for it in items],
        styles=[{k: v for k, v in sty.items() if k not in ("local_path", "selected")} for sty in styles],
        voices=[],
        render_profile=render_profile,
        expected_clip_count=clip_count,
        channel_id=cid,
        episode_id=request.get("episode_id"),
        premise=premise,
        music=music,
        backend=backend,
        latency_ms=elapsed_ms,
        level2_enabled=True,
        require_craft_terms=False,
        fast_cuts=fast_cuts,
        dialogue_mode=dialogue_mode,
        music_mode=music_mode,
        episode_mode=episode_mode,
        aspect_ratio=str(req_aspect),
        visual_style=eff_visual_style,
        ref_image_size=request.get("ref_image_size"),
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles if clip_camera_styles else None,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_dialogue_modes=clip_dialogue_modes,
        clip_dialogue_tracks=[None] * clip_count,
        clip_voice_modes=["native"] * clip_count,
        clip_voice_swaps=[None] * clip_count,
        clip_room_acoustics_presets=raw_clip_acoustics,
        ref_image_max_edge_px=request.get("ref_image_max_edge_px"),
        creator=request.get("creator"),
        title=request.get("title"),
        description=request.get("description"),
        env=eff_env,
    )


def reroll_single_clip(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    cancel_token: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Re-rolls ONLY `clip_index` (`1..N`) inside an existing draft episode manifest,
    preserving all other clips (`1..k-1`, `k+1..N`) byte-for-byte intact and recording
    the re-roll in `compiler_telemetry.reroll_history` (pure native audio, universal LLM).
    """
    _ = mcp_probe_fn
    eff_env = dict(env) if env is not None else dict(os.environ)
    raw_draft = request.get("draft") or request.get("episode")
    if not isinstance(raw_draft, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "Re-roll requires an existing 'draft' episode manifest.")

    req_clip_dm = (
        validate_dialogue_mode(request["dialogue_mode"], field_label="dialogue_mode", allow_none=True)
        if "dialogue_mode" in request
        else None
    )
    try:
        target_idx = int(request.get("clip_index") or request.get("target_clip_index") or 0)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError("CLIP_LIMIT_EXCEEDED", "clip_index must be an integer within 1..N.") from exc

    # Pre-LLM fail-fast pure-native audio gate on incoming re-roll request
    assert_pure_native_video_audio(
        voice_mode=request.get("voice_mode"),
        voice_swap=request.get("voice_swap"),
        voice_references=request.get("voice_references"),
        voice_refs=request.get("voice_refs"),
        voices=request.get("voices"),
        dialogue_track=request.get("dialogue_track"),
        clip_index=target_idx if target_idx > 0 else None,
    )

    raw_level2 = bool(request.get("level2_enabled", ((raw_draft.get("compiler_telemetry") or {}).get("level2_enabled", True) if isinstance(raw_draft.get("compiler_telemetry"), Mapping) else True)))
    raw_backend = str(request.get("backend") or request.get("compiler_backend") or ((raw_draft.get("compiler_telemetry") or {}).get("backend") if isinstance(raw_draft.get("compiler_telemetry"), Mapping) else None) or DEFAULT_COMPILER_BACKEND).strip().lower()
    draft_for_validation: Any = raw_draft
    raw_target_explicit_dm: Optional[str] = None
    raw_target_prev_acoustics: Any = None
    if isinstance(raw_draft.get("clips"), list) and 1 <= target_idx <= len(raw_draft["clips"]):
        raw_target_clip = raw_draft["clips"][target_idx - 1]
        if isinstance(raw_target_clip, Mapping):
            assert_pure_native_video_audio(
                voice_mode=raw_target_clip.get("voice_mode"),
                voice_swap=raw_target_clip.get("voice_swap"),
                voice_references=raw_target_clip.get("voice_references"),
                voice_refs=raw_target_clip.get("voice_refs"),
                dialogue_track=raw_target_clip.get("dialogue_track"),
                clip_index=target_idx,
            )
            if raw_target_clip.get("room_acoustics_preset") is not None:
                raw_target_prev_acoustics = raw_target_clip.get("room_acoustics_preset")
            if "dialogue_mode" in raw_target_clip:
                raw_target_explicit_dm = validate_dialogue_mode(
                    raw_target_clip["dialogue_mode"],
                    field_label=f"Clip {target_idx} dialogue_mode",
                    allow_none=True,
                )
            need_relax_dm = (
                raw_level2
                and raw_backend != "verbatim"
                and raw_target_explicit_dm == "non_verbal_only"
                and _DIALOGUE_TAG_ANY_RE.search(str(raw_target_clip.get("prompt") or ""))
            )
            need_relax_dirty = bool(raw_target_clip.get("needs_recompile", False))
            if not need_relax_dirty:
                try:
                    need_relax_dirty = bool(evaluate_clip_recompile_status(raw_target_clip)["needs_recompile"])
                except Exception:
                    need_relax_dirty = True
            if need_relax_dm or need_relax_dirty:
                draft_for_validation = copy.deepcopy(dict(raw_draft))
                t_val = draft_for_validation["clips"][target_idx - 1]
                has_d_out = bool(_DIALOGUE_TAG_ANY_RE.search(str(t_val.get("prompt") or "")))
                if need_relax_dm or has_d_out:
                    t_val["dialogue_mode"] = "dialogue_allowed"
                if need_relax_dirty:
                    t_val["needs_recompile"] = False
                    t_val["recompile_reason"] = ""
                    t_val.pop("compiled_input_hash", None)

    validated_draft = validate_episode_manifest(draft_for_validation, strict_profile=True, env=eff_env)
    clip_count = int(validated_draft["clip_count"])
    if target_idx < 1 or target_idx > clip_count:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"target clip_index ({target_idx}) is out of range 1..{clip_count}.",
        )

    cid = validated_draft["channel_id"]
    render_profile = validated_draft["render_profile"]
    subjects = _normalize_subject_inputs((validated_draft.get("assets") or {}).get("subjects") or [])
    items = _normalize_item_inputs(
        request.get("items") or (validated_draft.get("assets") or {}).get("items") or []
    )
    sets = _normalize_set_inputs((validated_draft.get("assets") or {}).get("sets") or [], cid)
    styles = _normalize_style_inputs(
        request.get("styles") or (validated_draft.get("assets") or {}).get("styles") or []
    )
    instruction = str(request.get("instruction") or "").strip()
    level2_enabled = bool(request.get("level2_enabled", (validated_draft.get("compiler_telemetry") or {}).get("level2_enabled", True)))
    backend = raw_backend
    if backend == "verbatim":
        level2_enabled = False
    elif level2_enabled:
        backend = validate_compiler_backend_name(backend, default=DEFAULT_COMPILER_BACKEND) or DEFAULT_COMPILER_BACKEND

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=eff_env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, validated_draft)

    updated_draft = copy.deepcopy(validated_draft)
    existing_clip = updated_draft["clips"][target_idx - 1]
    target_raw_acoustics = (
        request.get("room_acoustics_preset")
        if "room_acoustics_preset" in request
        else raw_target_prev_acoustics
    )
    req_situation: Optional[str] = (
        str(request.get("situation") or "").strip()
        if ("situation" in request and request.get("situation") is not None)
        else None
    )
    effective_situation = (
        req_situation
        if req_situation is not None
        else str(existing_clip.get("situation") or "").strip()
    )
    reroll_scene_hint = " ".join(
        p
        for p in (
            effective_situation,
            instruction,
            (str(validated_draft.get("premise") or "").strip() if req_situation is None else ""),
        )
        if p
    )
    target_acoustics_res = resolve_room_acoustics_preset(target_raw_acoustics, scene_text=reroll_scene_hint)

    if req_clip_dm is not None:
        eff_clip_dialogue = req_clip_dm
    elif raw_target_explicit_dm is not None:
        eff_clip_dialogue = raw_target_explicit_dm
    elif existing_clip.get("dialogue_mode") is not None:
        eff_clip_dialogue = str(existing_clip["dialogue_mode"])
    else:
        eff_clip_dialogue = dialogue_mode

    existing_style_slots = [
        int(r.get("picture_slot") or i)
        for i, r in enumerate(existing_clip.get("references") or (), start=1)
        if str(r.get("kind") or "").lower() == "style"
    ]
    eff_visual_style = resolve_visual_style(
        episode_style=request.get("visual_style") if request.get("visual_style") is not None else validated_draft.get("visual_style"),
        channel_default_style=eff_manifest.get("default_visual_style"),
        has_style_reference=bool(existing_style_slots or styles),
        style_ref_slots=existing_style_slots,
    )
    updated_draft["visual_style"] = eff_visual_style
    if request.get("visual_style") is not None:
        render_profile = resolve_effective_render_profile_for_style(
            request.get("render_profile") or render_profile,
            visual_style=eff_visual_style,
            steps=request.get("steps") or (render_profile.get("steps") if isinstance(render_profile, Mapping) else None),
            channel_id=cid,
            env=eff_env,
            strict=True,
        )
        updated_draft["render_profile"] = copy.deepcopy(render_profile)
    if request.get("num_frames") is not None and not (isinstance(request.get("num_frames"), str) and not str(request.get("num_frames")).strip()):
        validate_clip_num_frames(
            request.get("num_frames"),
            allowed_frames=VALID_CLIP_NUM_FRAMES,
            allow_default_if_none=False,
        )

    existing_chained = bool(existing_clip.get("chain_from_previous", False))
    req_chain_flag = bool(request.get("chain_from_previous")) if "chain_from_previous" in request else existing_chained
    req_trans = request.get("transition_from_previous") if "transition_from_previous" in request else existing_clip.get("transition_from_previous")
    target_chained, target_transition = assert_chaining_allowed(
        req_chain_flag,
        transition_from_previous=req_trans,
        env=eff_env,
        clip_index=target_idx,
    )
    if target_idx == 1 and target_chained:
        raise FilmsValidationError(
            "INVALID_CHAIN_ON_FIRST_CLIP",
            "Clip 1 cannot set chain_from_previous=true.",
            status_code=400,
            details={"clip_index": target_idx},
        )

    t0 = time.perf_counter()

    req_seed: Optional[int] = None
    raw_req_seed = request.get("seed")
    if raw_req_seed is not None and not isinstance(raw_req_seed, bool) and str(raw_req_seed).strip() != "":
        try:
            parsed_req_seed = int(raw_req_seed)
            if parsed_req_seed > 0:
                req_seed = parsed_req_seed
        except (TypeError, ValueError):
            req_seed = None

    prev_sibling_clip = (
        updated_draft["clips"][target_idx - 2]
        if (target_chained and target_idx >= 2)
        else None
    )

    raw_req_cont = request.get("continuation") if "continuation" in request else None

    if not level2_enabled:
        if req_seed is not None:
            new_seed = req_seed
        elif target_chained and isinstance(prev_sibling_clip, Mapping) and int(prev_sibling_clip.get("seed") or 0) > 0:
            new_seed = int(prev_sibling_clip["seed"])
        else:
            new_seed = secrets.randbelow(2**31 - 1) + 1
            if new_seed == existing_clip["seed"]:
                new_seed = (new_seed % (2**31 - 2)) + 1
        raw_new_prompt = str(request.get("prompt") or existing_clip["prompt"]).strip()
        raw_req_frames = request.get("num_frames")
        c_frames = (
            validate_clip_num_frames(
                raw_req_frames,
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                allow_default_if_none=False,
            )
            if raw_req_frames is not None and not (isinstance(raw_req_frames, str) and not raw_req_frames.strip())
            else validate_clip_num_frames(
                existing_clip.get("num_frames"),
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                default=CLIP_NUM_FRAMES,
            )
        )
        eff_raw_cont = (
            raw_req_cont
            if raw_req_cont is not None
            else (
                existing_clip.get("continuation")
                if (target_chained and int(c_frames) == int(existing_clip.get("num_frames") or 0))
                else None
            )
        )
        c_cont = resolve_clip_continuation(
            c_frames,
            chain_from_previous=target_chained,
            raw_continuation=eff_raw_cont,
        )
        c_vis_dur = effective_clip_visible_duration_sec(
            c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
        )
        c_window_dur = effective_clip_window_duration_sec(
            c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
        )
        c_ov_frames = (
            int(c_cont["overlap_frames"])
            if (target_chained and c_cont)
            else CONTINUATION_OVERLAP_FRAMES
        )
        new_clip = copy.deepcopy(existing_clip)
        new_clip["references"] = validate_clip_frame_roles(
            new_clip["references"],
            visible_duration_sec=c_vis_dur,
            num_frames=c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
            clip_index=target_idx,
        )
        clip_realism_active = resolve_clip_realism_lora_active(
            render_profile,
            visual_style=eff_visual_style,
            dialogue_mode=eff_clip_dialogue,
            prompt_text=raw_new_prompt,
        )
        hydrated_prompt, soundscape_out, new_spoken, words, _ = _build_clip_ref2va_prompt(
            {
                "prompt": raw_new_prompt,
                "sfx_notes": request.get("sfx_notes") or existing_clip.get("sfx_notes") or "",
                "spoken_dialogue": request.get("spoken_dialogue") or existing_clip.get("spoken_dialogue") or "",
            },
            refs=new_clip["references"],
            voice_refs=(),
            subjects=subjects,
            items=items,
            sets=sets,
            styles=styles,
            render_profile=render_profile,
            dialogue_mode=eff_clip_dialogue,
            music_mode=music_mode,
            visual_style=eff_visual_style,
            prune_unused_voices=False,
            verbatim=True,
            chain_from_previous=target_chained,
            visible_duration_sec=c_vis_dur,
            clip_local_slots=True,
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            voice_mode="native",
            realism_lora_active=clip_realism_active,
        )
        new_clip["prompt"] = hydrated_prompt
        new_clip["dialogue_mode"] = eff_clip_dialogue
        new_clip["voice_mode"] = "native"
        new_clip["voice_swap"] = None
        new_clip["realism_lora_active"] = clip_realism_active
        new_clip["room_acoustics_preset"] = target_acoustics_res["requested_preset"]
        new_clip["room_acoustics_resolved"] = target_acoustics_res
        new_clip["needs_recompile"] = False
        new_clip["recompile_reason"] = ""
        new_clip["sfx_notes"] = soundscape_out
        new_clip["spoken_dialogue"] = new_spoken
        new_clip["spoken_word_count"] = words
        new_clip["voice_references"] = []
        new_clip["num_frames"] = c_frames
        new_clip["duration_sec"] = c_vis_dur
        new_clip["transition_from_previous"] = target_transition
        new_clip["chain_from_previous"] = target_chained
        new_clip["continuation"] = c_cont
        new_clip["seed"] = new_seed
        new_clip["style_signature"] = str(eff_visual_style.get("signature") or "")
        if effective_situation:
            new_clip["situation"] = effective_situation
        new_clip.pop("dialogue_track", None)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        used_backend = "verbatim"
        new_terms: List[str] = []
    else:
        eff_manifest["dialogue_mode"] = eff_clip_dialogue
        eff_manifest["music_mode"] = music_mode
        eff_manifest["episode_mode"] = episode_mode

        reroll_cam_style: Optional[Dict[str, Any]] = None
        camera_explicitly_changed = False
        if episode_mode != "director_chapter":
            raw_cam_bank = eff_manifest.get("camera_styles")
            if not isinstance(raw_cam_bank, list) or not raw_cam_bank:
                raw_cam_bank = get_default_knightcore_camera_styles()
            req_cam_id = str(request.get("camera_style_id") or "").strip()
            if target_chained and isinstance(prev_sibling_clip, Mapping):
                inherited_cam = _resolve_inherited_previous_camera(prev_sibling_clip, raw_cam_bank or ())
                if req_cam_id and req_cam_id.lower() != "auto":
                    reroll_cam_style = next(
                        (dict(c) for c in (raw_cam_bank or ()) if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id),
                        None,
                    )
                    if reroll_cam_style is None:
                        reroll_cam_style = inherited_cam
                    else:
                        camera_explicitly_changed = bool(
                            inherited_cam and str(inherited_cam.get("id") or "") != req_cam_id
                        )
                else:
                    reroll_cam_style = inherited_cam or _resolve_inherited_previous_camera(existing_clip, raw_cam_bank or ())
                if reroll_cam_style is None and raw_cam_bank:
                    drawn_fb = draw_distinct_camera_styles(raw_cam_bank, 1)
                    reroll_cam_style = drawn_fb[0] if drawn_fb else None
            else:
                if req_cam_id and req_cam_id.lower() != "auto":
                    reroll_cam_style = next(
                        (dict(c) for c in (raw_cam_bank or ()) if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id),
                        None,
                    )
                if reroll_cam_style is None:
                    prev_cam_id = str(existing_clip.get("camera_style_id") or "").strip()
                    drawn_reroll_cams = draw_distinct_camera_styles(
                        raw_cam_bank or [],
                        1,
                        avoid_style_ids=[prev_cam_id] if prev_cam_id else (),
                    )
                    reroll_cam_style = drawn_reroll_cams[0] if drawn_reroll_cams else None

        existing_frames_preview = validate_clip_num_frames(
            existing_clip.get("num_frames"),
            allowed_frames=VALID_CLIP_NUM_FRAMES,
            default=CLIP_NUM_FRAMES,
        )
        raw_req_frames_preview = request.get("num_frames")
        preview_frames = (
            validate_clip_num_frames(
                raw_req_frames_preview,
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                allow_default_if_none=False,
            )
            if raw_req_frames_preview is not None and not (isinstance(raw_req_frames_preview, str) and not raw_req_frames_preview.strip())
            else existing_frames_preview
        )
        preview_raw_cont = (
            raw_req_cont
            if raw_req_cont is not None
            else (
                existing_clip.get("continuation")
                if (target_chained and int(preview_frames) == int(existing_clip.get("num_frames") or 0))
                else None
            )
        )
        preview_cont = resolve_clip_continuation(
            preview_frames,
            chain_from_previous=target_chained,
            raw_continuation=preview_raw_cont,
        )
        preview_win_dur = effective_clip_window_duration_sec(
            preview_frames,
            chain_from_previous=target_chained,
            continuation=preview_cont,
        )
        preview_ov_frames = (
            int(preview_cont["overlap_frames"])
            if (target_chained and preview_cont)
            else CONTINUATION_OVERLAP_FRAMES
        )

        system_prompt = _load_minimax_h3_system_prompt(env=eff_env)

        reroll_prompt = _build_reroll_compiler_prompt(
            channel_manifest=eff_manifest,
            draft=validated_draft,
            target_clip_index=target_idx,
            instruction=instruction,
            subjects=subjects,
            sets=sets,
            items=items,
            styles=styles,
            voices=[],
            render_profile=render_profile,
            visual_style=eff_visual_style,
            clip_camera_style=reroll_cam_style,
            camera_explicitly_changed=camera_explicitly_changed,
            clip_dialogue_mode=eff_clip_dialogue,
            window_duration_sec=preview_win_dur,
            overlap_frames=preview_ov_frames,
            target_chained_override=target_chained,
            target_num_frames_override=preview_frames,
            target_continuation_override=preview_cont,
            dialogue_track=None,
            voice_mode="native",
            voice_swap=None,
            situation_override=effective_situation if req_situation is not None else None,
            include_system_prompt=False,
        )
        eff_genai_fn = genai_client_fn if callable(genai_client_fn) else (
            request.get("genai_client_fn") if callable(request.get("genai_client_fn")) else None
        )
        raw_payload, elapsed_ms, _ = _invoke_compiler_llm(
            system_prompt=system_prompt,
            user_prompt=reroll_prompt,
            response_schema=CLIP_REROLL_JSON_SCHEMA,
            backend=backend,
            preset=request.get("preset"),
            base_url=request.get("base_url"),
            model_id=request.get("model_id"),
            api_key=request.get("api_key"),
            thinking=request.get("thinking"),
            manual_wire_protocol=request.get("manual_wire_protocol"),
            cancel_token=cancel_token,
            config=config,
            env=eff_env,
            transport_fn=transport_fn,
            subprocess_fn=subprocess_fn,
            agy_runner_fn=agy_runner_fn,
            qwen_client_fn=qwen_client_fn,
            genai_client_fn=eff_genai_fn,
            mode="reroll",
            clip_index=target_idx,
        )

        rc = raw_payload.get("clip") if isinstance(raw_payload.get("clip"), Mapping) else raw_payload
        if not isinstance(rc, Mapping) or not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
            raise FilmsError(
                "AGY_MALFORMED_OUTPUT",
                f"Single-clip re-roll for clip {target_idx} returned an empty or malformed clip object.",
                status_code=502,
            )
        new_terms = [
            str(t).strip()
            for t in (list(raw_payload.get("craft_lookup_terms") or []) + list(rc.get("craft_lookup_terms") or []))
            if str(t).strip()
        ]
        new_terms = list(dict.fromkeys(new_terms))

        existing_frames = existing_frames_preview
        raw_req_frames = request.get("num_frames")
        if raw_req_frames is not None and not (isinstance(raw_req_frames, str) and not raw_req_frames.strip()):
            c_frames = validate_clip_num_frames(
                raw_req_frames,
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                allow_default_if_none=False,
            )
        elif rc.get("num_frames") is not None and not isinstance(rc.get("num_frames"), bool):
            c_frames = validate_clip_num_frames(
                rc.get("num_frames"),
                allowed_frames=VALID_CLIP_NUM_FRAMES,
                default=existing_frames,
            )
        else:
            c_frames = existing_frames
        post_raw_cont = (
            raw_req_cont
            if raw_req_cont is not None
            else (
                existing_clip.get("continuation")
                if (target_chained and int(c_frames) == int(existing_clip.get("num_frames") or 0))
                else None
            )
        )
        c_cont = resolve_clip_continuation(
            c_frames,
            chain_from_previous=target_chained,
            raw_continuation=post_raw_cont,
        )
        c_dur = effective_clip_visible_duration_sec(
            c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
        )
        c_window_dur = effective_clip_window_duration_sec(
            c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
        )
        c_ov_frames = (
            int(c_cont["overlap_frames"])
            if (target_chained and c_cont)
            else CONTINUATION_OVERLAP_FRAMES
        )

        if existing_clip.get("references"):
            refs = copy.deepcopy(existing_clip["references"])
        else:
            refs = _assign_clip_references(
                rc,
                clip_index=target_idx,
                subjects=subjects,
                sets=sets,
                items=items,
                styles=styles,
                premise_text=str(validated_draft.get("premise") or ""),
            )
        refs = validate_clip_frame_roles(
            refs,
            visible_duration_sec=c_dur,
            num_frames=c_frames,
            chain_from_previous=target_chained,
            continuation=c_cont,
            clip_index=target_idx,
        )
        clip_realism_active = resolve_clip_realism_lora_active(
            render_profile,
            visual_style=eff_visual_style,
            dialogue_mode=eff_clip_dialogue,
            prompt_text=str(rc.get("detailed_description") or rc.get("prompt") or ""),
        )
        hydrated_prompt, soundscape_out, spoken, words, _ = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=(),
            subjects=subjects,
            items=items,
            sets=sets,
            styles=styles,
            render_profile=render_profile,
            dialogue_mode=eff_clip_dialogue,
            music_mode=music_mode,
            visual_style=eff_visual_style,
            prune_unused_voices=False,
            verbatim=False,
            chain_from_previous=target_chained,
            visible_duration_sec=c_dur,
            clip_local_slots=True,
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            voice_mode="native",
            realism_lora_active=clip_realism_active,
        )

        if req_seed is not None:
            new_seed = req_seed
        elif target_chained and isinstance(prev_sibling_clip, Mapping) and int(prev_sibling_clip.get("seed") or 0) > 0:
            new_seed = int(prev_sibling_clip["seed"])
        else:
            new_seed = secrets.randbelow(2**31 - 1) + 1
            if new_seed == existing_clip["seed"]:
                new_seed = (new_seed % (2**31 - 2)) + 1

        new_clip = {
            "clip_index": target_idx,
            "beat_role": str(rc.get("beat_role") or existing_clip["beat_role"]).strip(),
            "shot_scale": str(rc.get("shot_scale") or existing_clip.get("shot_scale") or "").strip(),
            "camera_motion": str(
                rc.get("camera_motion")
                or (reroll_cam_style.get("label") if isinstance(reroll_cam_style, Mapping) else "")
                or existing_clip.get("camera_motion")
                or ""
            ).strip(),
            "sfx_notes": soundscape_out,
            "craft_lookup_terms": new_terms,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "transition_from_previous": target_transition,
            "chain_from_previous": target_chained,
            "continuation": c_cont,
            "seed": new_seed,
            "prompt": hydrated_prompt,
            "dialogue_mode": eff_clip_dialogue,
            "voice_mode": "native",
            "voice_swap": None,
            "realism_lora_active": clip_realism_active,
            "room_acoustics_preset": target_acoustics_res["requested_preset"],
            "room_acoustics_resolved": target_acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": [],
            "style_signature": str(eff_visual_style.get("signature") or ""),
        }
        if isinstance(reroll_cam_style, Mapping):
            if reroll_cam_style.get("id"):
                new_clip["camera_style_id"] = str(reroll_cam_style["id"])
            if reroll_cam_style.get("label"):
                new_clip["camera_style_label"] = str(reroll_cam_style["label"])
        else:
            if existing_clip.get("camera_style_id"):
                new_clip["camera_style_id"] = str(existing_clip["camera_style_id"])
            if existing_clip.get("camera_style_label"):
                new_clip["camera_style_label"] = str(existing_clip["camera_style_label"])
        if effective_situation:
            new_clip["situation"] = effective_situation
        used_backend = backend

    # Replace ONLY clips[target_idx - 1]; if this clip is an unchained chain root, propagate its
    # new seed forward across immediately contiguous chained followers (`FS-038 §2.2 #3`).
    updated_draft["clips"][target_idx - 1] = new_clip
    if not new_clip.get("chain_from_previous"):
        for follow_idx in range(target_idx, len(updated_draft["clips"])):
            follower = updated_draft["clips"][follow_idx]
            if not isinstance(follower, Mapping) or not follower.get("chain_from_previous"):
                break
            follower["seed"] = int(new_clip["seed"])
    updated_draft["dialogue_mode"] = (
        "dialogue_allowed"
        if any(
            resolve_effective_clip_dialogue_mode(c, episode_dialogue_mode=validated_draft["dialogue_mode"]) == "dialogue_allowed"
            for c in updated_draft["clips"]
        )
        else "non_verbal_only"
    )
    tel = updated_draft.setdefault("compiler_telemetry", {})
    existing_terms = list(tel.get("craft_lookup_terms") or [])
    for t in new_terms:
        if t not in existing_terms:
            existing_terms.append(t)
    tel["craft_lookup_terms"] = existing_terms
    reroll_hist = list(tel.get("reroll_history") or [])
    reroll_hist.append(
        {
            "clip_index": target_idx,
            "backend": used_backend,
            "latency_ms": elapsed_ms,
            "craft_lookup_terms": new_terms,
            "previous_seed": existing_clip["seed"],
            "new_seed": new_clip["seed"],
            "timestamp": _utc_now_iso(),
        }
    )
    tel["reroll_history"] = reroll_hist

    final_draft = validate_episode_manifest(updated_draft, strict_profile=True, env=eff_env)
    target_final_clip = final_draft["clips"][target_idx - 1]
    target_final_clip["needs_recompile"] = False
    target_final_clip["recompile_reason"] = ""
    target_final_clip["compiled_input_hash"] = compute_clip_compile_fingerprint(target_final_clip)
    return {
        "ok": True,
        "clip_index": target_idx,
        "clip": target_final_clip,
        "draft": final_draft,
        "latency_ms": elapsed_ms,
        "backend": used_backend,
    }


# ---------------------------------------------------------------------------
# Seed-Bank-Free Custom Clip Builder: Independent Single-Clip Compiler (Spec 003)
# ---------------------------------------------------------------------------
def reindex_custom_clips(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deterministically renumbers `clip_index = 1..len(clips)` (unbounded) after delete or reorder
    while keeping each clip's internal slots/references intact and enforcing FS-042 Choice A
    chaining invariants cleanly:
      - Clip #1 always resets `chain_from_previous=False`, `continuation=None`.
      - Continuous chain runs have ZERO cumulative frame ceiling; every chained clip at position
        `2..N` preserves valid `39f`/`51m` continuation (failing fast on explicit legacy `22f`
        without silent mutation) and propagates the chain root's shared seed.
    """
    out: List[Dict[str, Any]] = []
    cur_chain_root_seed: Optional[int] = None
    for new_idx, raw_clip in enumerate(clips or [], start=1):
        if not isinstance(raw_clip, Mapping):
            continue
        clip_copy = copy.deepcopy(dict(raw_clip))
        old_clip_idx = clip_copy.get("clip_index")
        was_chained = bool(clip_copy.get("chain_from_previous", False))
        clip_copy["clip_index"] = new_idx
        if not str(clip_copy.get("beat_role") or "").strip() or re.fullmatch(r"clip_\d+", str(clip_copy.get("beat_role") or "").strip()):
            clip_copy["beat_role"] = f"clip_{new_idx}"
        c_frames = int(clip_copy.get("num_frames") or CLIP_NUM_FRAMES)
        want_chain = bool(clip_copy.get("chain_from_previous", False))

        def _parse_pos_seed(val: Any) -> Optional[int]:
            if val is None or isinstance(val, bool):
                return None
            try:
                iv = int(val)
                return iv if iv > 0 else None
            except (TypeError, ValueError):
                return None

        if new_idx == 1 or not want_chain:
            clip_copy["chain_from_previous"] = False
            clip_copy["continuation"] = None
            clip_copy["duration_sec"] = clip_duration_for_frames(c_frames)
            cur_chain_root_seed = _parse_pos_seed(clip_copy.get("seed"))
        else:
            cont = resolve_clip_continuation(
                c_frames,
                chain_from_previous=True,
                raw_continuation=clip_copy.get("continuation"),
            )
            assert cont is not None
            clip_copy["chain_from_previous"] = True
            clip_copy["continuation"] = cont
            clip_copy["duration_sec"] = clip_duration_for_frames(cont["extension_frames"])
            if cur_chain_root_seed is not None:
                clip_copy["seed"] = cur_chain_root_seed

        dt = clip_copy.get("dialogue_track")
        if is_dialogue_track_locked(dt) and isinstance(dt, dict):
            unchained_at_pos1 = bool(new_idx == 1 and was_chained)
            idx_changed = False
            if old_clip_idx is not None and not isinstance(old_clip_idx, bool):
                try:
                    idx_changed = int(old_clip_idx) != new_idx
                except (TypeError, ValueError):
                    idx_changed = True
            if unchained_at_pos1:
                new_spec = resolve_dialogue_timeline_spec(c_frames, chain_from_previous=False)
                dt["target_frame_count"] = new_spec["target_frame_count"]
                dt["target_audio_tokens"] = new_spec["target_audio_tokens"]
                dt["clip_duration_sec"] = new_spec["clip_duration_sec"]
                recomputed_spans = compute_dialogue_speech_spans(
                    dt.get("lines") or (),
                    target_audio_tokens=dt["target_audio_tokens"],
                    clip_duration_sec=dt["clip_duration_sec"],
                )
                dt["speech_spans"] = recomputed_spans["speech_spans"]
                dt["speech_token_spans"] = recomputed_spans["speech_token_spans"]
                dt["silent_spans"] = recomputed_spans["silent_spans"]
                dt["dialogue_track_hash"] = compute_dialogue_track_hash(
                    target_frame_count=dt["target_frame_count"],
                    target_audio_tokens=dt["target_audio_tokens"],
                    audio_policy=str(dt.get("audio_policy") or "studio_dialogue_only"),
                    lines=dt.get("lines") or (),
                )
                clip_copy["needs_recompile"] = True
                clip_copy["recompile_reason"] = "clip_unchained_timeline_changed"
            if unchained_at_pos1 or idx_changed:
                dt["assembled_master_48k_gcs_path"] = None
                dt["assembled_guide_32k_gcs_path"] = None
                dt["assembled_guide_sample_count"] = None
                dt["assembled_master_sample_count"] = None
        out.append(clip_copy)
    return out


def _normalize_single_clip_visual_references(
    visual_references: Sequence[Mapping[str, Any]],
    *,
    channel_id: str,
    visible_duration_sec: float = CLIP_DURATION_SEC,
    num_frames: int = CLIP_NUM_FRAMES,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
    clip_index: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Binds `1..9` operator-selected visual references strictly in exact selection order
    to `<Picture 1..K>` (`picture_slot = 1..K`) with canonical GCS coordinates, provenance,
    `retention_mode`, and validated bridging roles (`frame_role`, `keyframe_time_sec`).
    """
    norm_refs: List[Dict[str, Any]] = []
    person_ord = 0
    item_ord = 0
    set_ord = 0
    style_ord = 0
    for slot_idx, raw_ref in enumerate(visual_references or [], start=1):
        if not isinstance(raw_ref, Mapping):
            raise FilmsValidationError("INVALID_REFERENCE", f"Visual reference #{slot_idx} must be a JSON object.", status_code=400)
        raw_kind = str(raw_ref.get("kind") or "").strip().lower()
        raw_cat = str(raw_ref.get("category") or "").strip().lower()
        raw_sub = str(raw_ref.get("asset_subfolder") or raw_ref.get("subfolder") or "").strip().lower()
        obj_hint = str(raw_ref.get("object_path") or raw_ref.get("gcs_uri") or raw_ref.get("drive_rel_path") or "").lower()

        is_state_variant = (
            raw_cat == "state_variants"
            or obj_hint.startswith("refs/state_variants/")
            or "/state_variants/" in obj_hint
        )

        if is_state_variant:
            sv_kind = raw_kind if raw_kind in ("person", "prop", "weapon", "vehicle", "set", "style") else "person"
            if sv_kind == "person":
                person_ord += 1
                sv_lbl = f"Subject {person_ord}"
            elif sv_kind in ("weapon", "prop", "vehicle"):
                item_ord += 1
                sv_lbl = clean_asset_label(raw_ref, fallback_kind=sv_kind)
            elif sv_kind == "style":
                style_ord += 1
                sv_lbl = f"Style {style_ord}"
            else:
                set_ord += 1
                sv_lbl = f"Set {set_ord}"
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix="refs/state_variants",
                default_drive_rel_prefix="PLATODOOM_FILMS_REFS/state_variants",
            )
            entry = {
                "picture_slot": slot_idx,
                "kind": sv_kind,
                "category": "state_variants",
                "label": str(raw_ref.get("label") or sv_lbl),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
            _copy_provenance_fields(raw_ref, entry)
        elif raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint or obj_hint.startswith("refs/styles/"):
            style_ord += 1
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix="refs/styles",
                default_drive_rel_prefix="PLATODOOM_FILMS_REFS/styles",
            )
            entry: Dict[str, Any] = {
                "picture_slot": slot_idx,
                "kind": "style",
                "category": "styles",
                "style_id": str(raw_ref.get("style_id") or f"style_{style_ord}"),
                "label": str(raw_ref.get("label") or f"Style {style_ord}"),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
        elif raw_kind in ("weapon", "prop", "vehicle") or raw_cat == "assets" or raw_sub in VALID_ASSET_SUBFOLDERS or "/assets/" in obj_hint or obj_hint.startswith("refs/assets/"):
            if raw_sub not in VALID_ASSET_SUBFOLDERS:
                inferred = next(
                    (s for s in VALID_ASSET_SUBFOLDERS if f"/assets/{s}/" in obj_hint or obj_hint.startswith(f"refs/assets/{s}/")),
                    "",
                )
                raw_sub = inferred or KIND_TO_ASSET_SUBFOLDER.get(raw_kind, "props")
            kind = raw_kind if raw_kind in ("weapon", "prop", "vehicle") else ASSET_SUBFOLDER_TO_KIND.get(raw_sub, "prop")
            item_ord += 1
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix=f"refs/assets/{raw_sub}",
                default_drive_rel_prefix=f"PLATODOOM_FILMS_REFS/assets/{raw_sub}",
            )
            albl = clean_asset_label(raw_ref, fallback_kind=kind)
            entry = {
                "picture_slot": slot_idx,
                "kind": kind,
                "category": "assets",
                "asset_subfolder": raw_sub,
                "item_id": str(raw_ref.get("item_id") or f"item_{item_ord}"),
                "asset_label": albl,
                "label": str(raw_ref.get("label") or albl),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
            _copy_provenance_fields(raw_ref, entry)
        elif (
            raw_kind in ("set", "scene")
            or raw_cat in ("sets", "scenes")
            or "/sets/" in obj_hint
            or "/scenes/" in obj_hint
            or obj_hint.startswith("refs/scenes/")
        ):
            set_ord += 1
            is_shared_scene = (
                raw_kind == "scene"
                or raw_cat == "scenes"
                or "/scenes/" in obj_hint
                or obj_hint.startswith("refs/scenes/")
            )
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix="refs/scenes" if is_shared_scene else f"channels/{channel_id}/sets",
                default_drive_rel_prefix=(
                    "PLATODOOM_FILMS_REFS/scenes"
                    if is_shared_scene
                    else f"PLATODOOM_FILMS/channels/{channel_id}/sets"
                ),
            )
            eff_cat = "scenes" if (is_shared_scene or str(coords.get("object_path") or "").startswith("refs/scenes/")) else "sets"
            entry = {
                "picture_slot": slot_idx,
                "kind": "set",
                "category": eff_cat,
                "set_id": str(raw_ref.get("set_id") or f"set_{set_ord}"),
                "label": str(raw_ref.get("label") or f"Set {set_ord}"),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
            _copy_provenance_fields(raw_ref, entry)
        else:
            person_ord += 1
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix="refs/people",
                default_drive_rel_prefix="PLATODOOM_FILMS_REFS/people",
            )
            entry = {
                "picture_slot": slot_idx,
                "kind": "person",
                "category": "people",
                "label": str(raw_ref.get("label") or f"Subject {person_ord}"),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
            _copy_provenance_fields(raw_ref, entry)
            _copy_voice_binding_fields(raw_ref, entry)
        if not entry["id"] and not entry["name"]:
            raise FilmsValidationError(
                "MISSING_ASSET",
                f"Visual reference #{slot_idx} is missing object_path/id and filename.",
                status_code=400,
            )
        _copy_visual_retention_field(raw_ref, entry, field_label=f"Visual reference #{slot_idx} retention_mode")
        if "frame_role" in raw_ref:
            entry["frame_role"] = raw_ref.get("frame_role")
        if "keyframe_time_sec" in raw_ref:
            entry["keyframe_time_sec"] = raw_ref.get("keyframe_time_sec")
        if raw_ref.get("ref_id") is not None and str(raw_ref.get("ref_id") or "").strip():
            entry["ref_id"] = str(raw_ref.get("ref_id")).strip()
        if raw_ref.get("entity_id") is not None and str(raw_ref.get("entity_id") or "").strip():
            entry["entity_id"] = str(raw_ref.get("entity_id")).strip()
        if raw_ref.get("state_hash") is not None and str(raw_ref.get("state_hash") or "").strip():
            entry["state_hash"] = str(raw_ref.get("state_hash")).strip()
        if isinstance(raw_ref.get("active_deltas"), Mapping):
            entry["active_deltas"] = {str(k): str(v) for k, v in raw_ref["active_deltas"].items()}
        if raw_ref.get("default_character_ref") is not None and str(raw_ref.get("default_character_ref") or "").strip():
            entry["default_character_ref"] = str(raw_ref.get("default_character_ref")).strip()
        norm_refs.append(entry)
    return validate_clip_frame_roles(
        norm_refs,
        visible_duration_sec=visible_duration_sec,
        num_frames=num_frames,
        chain_from_previous=chain_from_previous,
        continuation=continuation,
        clip_index=clip_index,
    )


def compile_single_custom_clip(
    *,
    channel_id: str,
    visual_references: Sequence[Mapping[str, Any]],
    voice_references: Sequence[Mapping[str, Any]] = (),
    situation: str = "",
    raw_prompt: str = "",
    verbatim: bool = False,
    num_frames: int = 124,
    camera_style_id: Optional[str] = None,
    camera_styles_bank: Optional[Sequence[Mapping[str, Any]]] = None,
    render_profile: Any = None,
    visual_style: Any = None,
    aspect_ratio: Optional[str] = None,
    steps: Optional[int] = None,
    ref_image_size: Optional[str] = None,
    ref_image_max_edge_px: Optional[int] = None,
    dialogue_mode: str = "non_verbal_only",
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: Optional[str] = None,
    voice_swap: Optional[Mapping[str, Any]] = None,
    room_acoustics_preset: str = "auto",
    music_mode: str = "external_bed_only",
    aesthetic_vibe: Optional[str] = None,
    clip_index: int = 1,
    seed: Optional[int] = None,
    chain_from_previous: bool = False,
    transition_from_previous: Optional[str] = None,
    previous_clip: Optional[Mapping[str, Any]] = None,
    chain_run_prior_frames: int = 0,
    continuation: Optional[Mapping[str, Any]] = None,
    strict_canonical_frames: bool = True,
    compiler_backend: str = DEFAULT_COMPILER_BACKEND,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Any = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    episode_mode: Optional[str] = None,
    framing: Optional[str] = None,
    motion: Optional[str] = None,
    sound: Optional[str] = None,
    already_visible_on_ref: Optional[Sequence[Any]] = None,
    occurs_in_this_shot: Optional[Sequence[Any]] = None,
    speaker_voice_profiles: Optional[Mapping[str, Mapping[str, Any]]] = None,
    speakers: Optional[Sequence[Mapping[str, Any]]] = None,
    timeout_sec: Optional[float] = None,
    repo_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    config: Optional[Mapping[str, Any]] = None,
    channel_manifest: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a single clip for the Seed-Bank-Free Custom Clip Builder, Director Chapters & Public `+ Create`:
      - Pure native MiniMax-H3 audio only (`RETIRED_VOICE_MODE` fail-fast BEFORE any LLM call;
        `default_character_ref` / `voice_id` visual refs attach cleanly as pure visual refs).
      - Default `"cut"` transitions; experimental chaining gated behind `PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1`
        (`CHAINING_DISABLED_UNPROVEN`).
      - Strict `1..9` visual refs, `0` voice refs, `RefRegistry` validation (`REF_ID_IMMUTABILITY_VIOLATION`,
        `DUPLICATE_CLIP_REF_ID`, `SIMULTANEOUS_BASE_AND_VARIANT_REF`).
      - Strict per-clip `realism_lora_active: bool` (keeping episode-level `realism_30step` intact).
      - Universal LLM routing via `platodoom.llm_providers.invoke_llm_structured_json()` with
        `compiler_backend="auto"` default, dynamic `load_prompt("minimax_h3_ref2va.md")`, and
        zero arbitrary compile wall-clock timeouts.
    """
    _ = (repo_dir, chain_run_prior_frames, timeout_sec)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    cid = validate_channel_id(channel_id)
    c_idx = max(1, int(clip_index or 1))

    # 1. Pre-LLM Fail-Fast Pure-Native Audio & Chaining Gates (0 LLM calls)
    assert_pure_native_video_audio(
        voice_mode=voice_mode,
        voice_swap=voice_swap,
        voice_references=voice_references,
        dialogue_track=dialogue_track,
        prompt_texts=(situation, raw_prompt),
        clip_index=c_idx,
    )
    is_chained, eff_transition = assert_chaining_allowed(
        chain_from_previous,
        transition_from_previous=transition_from_previous,
        env=eff_env,
        clip_index=c_idx,
    )
    allowed_set = CANONICAL_CLIP_NUM_FRAMES if strict_canonical_frames else VALID_CLIP_NUM_FRAMES
    c_frames = validate_clip_num_frames(
        num_frames,
        allowed_frames=allowed_set,
        default=CLIP_NUM_FRAMES,
        allow_default_if_none=True,
    )
    if c_idx == 1 and is_chained:
        raise FilmsValidationError(
            "INVALID_CHAIN_ON_FIRST_CLIP",
            "Clip 1 cannot set chain_from_previous=true.",
            status_code=400,
            details={"clip_index": c_idx},
        )
    c_continuation = resolve_clip_continuation(
        c_frames,
        chain_from_previous=is_chained,
        raw_continuation=continuation,
    )
    c_dur = effective_clip_visible_duration_sec(
        c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
    )

    # 2. Hard MiniMax-H3 Reference Caps Gate (`1..9` visual, `0` voice)
    validate_clip_reference_caps(visual_references, ())

    situation_text = str(situation or "").strip()
    raw_prompt_text = str(raw_prompt or "").strip()
    framing_text = str(framing or "").strip()
    motion_text = str(motion or "").strip()
    sound_text = str(sound or "").strip()
    is_director_style = bool(
        str(episode_mode or "").strip().lower() == "director_chapter"
        or framing_text
        or motion_text
    )

    if verbatim:
        if not raw_prompt_text and not situation_text and not motion_text:
            raise FilmsValidationError(
                "EMPTY_CLIP_PROMPT",
                "Provide a raw clip prompt (or situation description) when Verbatim mode is enabled.",
                status_code=400,
            )
    else:
        if not situation_text and not raw_prompt_text and not motion_text and not framing_text:
            raise FilmsValidationError(
                "EMPTY_SITUATION",
                "Describe this clip's situation in plain English before compiling (or switch to Verbatim mode).",
                status_code=400,
            )

    # 3. Deterministic Slot Binding, RefRegistry & Speaker Validation
    try:
        eff_max_edge_px = validate_ref_image_max_edge_px(ref_image_max_edge_px, default=REF_IMAGE_MAX_EDGE_PX)
    except ValueError as exc:
        raise FilmsValidationError(
            "INVALID_REF_IMAGE_RESOLUTION",
            str(exc),
            status_code=400,
            details={"ref_image_max_edge_px": ref_image_max_edge_px, "max_allowed": REF_IMAGE_MAX_EDGE_PX},
        ) from exc

    bound_refs = _normalize_single_clip_visual_references(
        visual_references,
        channel_id=cid,
        visible_duration_sec=c_dur,
        num_frames=c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
        clip_index=c_idx,
    )
    layout = compute_visual_slot_layout(bound_refs)
    style_subject_slots = list(layout["style_subject_slots"])

    ch_prefs = get_channel_preferences(cid, config=config, env=eff_env)
    ch_default_style = (
        channel_manifest.get("default_visual_style")
        if isinstance(channel_manifest, Mapping) and "default_visual_style" in channel_manifest
        else ch_prefs.get("default_visual_style")
    )
    eff_visual_style = resolve_visual_style(
        episode_style=visual_style,
        channel_default_style=ch_default_style,
        has_style_reference=bool(style_subject_slots),
        style_ref_slots=style_subject_slots,
    )

    clip_registry = RefRegistry(visual_style=eff_visual_style)
    clip_registry.validate_clip_refs(bound_refs, clip_index=c_idx)

    validated_speakers: Dict[str, Dict[str, Any]] = {}
    if speakers:
        validated_speakers = validate_clip_speaker_bindings(
            speakers,
            visual_references=bound_refs,
            locked_voice_profiles=speaker_voice_profiles,
            clip_index=c_idx,
        )
    elif speaker_voice_profiles:
        for ent_id, vp in speaker_voice_profiles.items():
            if vp is not None:
                norm_vp = validate_voice_profile(vp, required=True, entity_id=str(ent_id))
                if norm_vp is not None:
                    validated_speakers[str(ent_id)] = {
                        "entity_id": str(ent_id),
                        "appears_visually": True,
                        "on_screen": True,
                        "subject_slot": None,
                        "voice_profile": norm_vp,
                        "delivery": "",
                    }

    acoustics_scene_hint = (
        situation_text
        if situation_text
        else (raw_prompt_text if (raw_prompt_text and not is_ref2va_prompt(raw_prompt_text)) else motion_text)
    )
    acoustics_res = resolve_room_acoustics_preset(room_acoustics_preset, scene_text=acoustics_scene_hint)

    eff_dialogue = validate_dialogue_mode(dialogue_mode, field_label="dialogue_mode") or "non_verbal_only"

    # Keep episode-level render profile intact (mixed photorealistic chapters retain `realism_30step`);
    # resolve Realism LoRA strictly per clip via `realism_lora_active`.
    resolved_rp = resolve_effective_render_profile_for_style(
        render_profile,
        visual_style=eff_visual_style,
        steps=steps,
        channel_id=cid,
        env=eff_env,
        strict=True,
    )
    clip_realism_active = resolve_clip_realism_lora_active(
        resolved_rp,
        visual_style=eff_visual_style,
        dialogue_mode=eff_dialogue,
        prompt_text=raw_prompt_text or situation_text,
    )

    eff_ar_raw = (
        aspect_ratio
        or (channel_manifest.get("aspect_ratio") if isinstance(channel_manifest, Mapping) else None)
        or ch_prefs.get("aspect_ratio")
        or DEFAULT_ASPECT_RATIO
    )
    ar_info = resolve_aspect_ratio_dimensions(eff_ar_raw, render_profile=resolved_rp, strict=False)
    frame_w = int(ar_info["width"])
    frame_h = int(ar_info["height"])
    eff_ar = str(ar_info["aspect_ratio"])

    eff_music = str(music_mode or "external_bed_only").strip().lower()
    if eff_music not in VALID_MUSIC_MODES:
        eff_music = "external_bed_only"

    has_explicit_seed = seed is not None and not isinstance(seed, bool) and str(seed).strip() != ""
    if has_explicit_seed:
        try:
            c_seed = int(seed)
            if c_seed < 0:
                c_seed = secrets.randbelow(2**31 - 1) + 1
        except (TypeError, ValueError):
            c_seed = secrets.randbelow(2**31 - 1) + 1
    elif is_chained and isinstance(previous_clip, Mapping):
        try:
            prev_seed_val = int(previous_clip.get("seed"))
            c_seed = prev_seed_val if prev_seed_val > 0 else (secrets.randbelow(2**31 - 1) + 1)
        except (TypeError, ValueError):
            c_seed = secrets.randbelow(2**31 - 1) + 1
    else:
        c_seed = secrets.randbelow(2**31 - 1) + 1

    selected_cam: Optional[Dict[str, Any]] = None
    camera_explicitly_changed = False
    if not is_director_style:
        cam_bank = list(camera_styles_bank or [])
        if not cam_bank and isinstance(channel_manifest, Mapping) and isinstance(channel_manifest.get("camera_styles"), list):
            cam_bank = list(channel_manifest["camera_styles"])
        if not cam_bank:
            cam_bank = get_default_knightcore_camera_styles()
        req_cam_id = str(camera_style_id or "").strip()
        if is_chained:
            inherited_cam = _resolve_inherited_previous_camera(previous_clip, cam_bank)
            if req_cam_id and req_cam_id.lower() != "auto":
                selected_cam = next((dict(c) for c in cam_bank if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id), None)
                if selected_cam is None:
                    selected_cam = inherited_cam
                else:
                    camera_explicitly_changed = bool(
                        inherited_cam and str(inherited_cam.get("id") or "") != req_cam_id
                    )
            else:
                selected_cam = inherited_cam
            if selected_cam is None and cam_bank:
                drawn = draw_distinct_camera_styles(cam_bank, 1)
                selected_cam = drawn[0] if drawn else None
        else:
            if req_cam_id and req_cam_id.lower() != "auto":
                selected_cam = next((dict(c) for c in cam_bank if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id), None)
            if selected_cam is None and cam_bank:
                drawn = draw_distinct_camera_styles(cam_bank, 1)
                selected_cam = drawn[0] if drawn else None

    c_window_dur = effective_clip_window_duration_sec(
        c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
    )
    c_ov_frames = (
        int(c_continuation["overlap_frames"])
        if (is_chained and c_continuation)
        else CONTINUATION_OVERLAP_FRAMES
    )

    subjects_only = [r for r in bound_refs if r.get("kind") == "person" and r.get("frame_role") == "reference"]
    items_only = [r for r in bound_refs if r.get("kind") in ("prop", "weapon", "vehicle") and r.get("frame_role") == "reference"]
    sets_only = [r for r in bound_refs if r.get("kind") == "set" and r.get("frame_role") == "reference"]
    styles_only = [r for r in bound_refs if r.get("kind") == "style" and r.get("frame_role") == "reference"]
    eff_ref_image_size = resolve_ref_image_size(
        bound_refs,
        requested_ref_image_size=ref_image_size,
        is_stylized=bool(eff_visual_style.get("is_stylized")),
        visual_style=eff_visual_style,
    )

    # 5. Fast Path: Verbatim Mode (<= 200 ms, 0 LLM calls)
    if verbatim:
        verbatim_body = raw_prompt_text or situation_text or motion_text
        verbatim_style_opening = build_default_style_opening(eff_visual_style, style_ref_slots=style_subject_slots)
        if not is_ref2va_prompt(verbatim_body):
            missing_tags = [
                f"<Subject {entry['subject_slot']}>"
                for entry in layout["entries"]
                if entry["subject_slot"] is not None
                and entry["kind"] != "style"
                and f"<Subject {entry['subject_slot']}>" not in verbatim_body
                and f"<Picture {entry['picture_slot']}>" not in verbatim_body
            ]
            if missing_tags:
                verbatim_body = f"{', '.join(missing_tags)}: {verbatim_body}"
            if not re.search(r"\[\s*Shot\s+\d+\s*\]", verbatim_body, flags=re.IGNORECASE):
                verbatim_body = f"[Shot 1] {verbatim_body}"
        clean_verbatim_summary = (
            _strip_dialogue_tags(
                re.sub(r"^\s*\[\s*Shot\s+\d+\s*\]\s*", "", situation_text, flags=re.IGNORECASE).strip()
            )[:220].strip()
            if situation_text
            else ""
        )
        hydrated_prompt, soundscape_out, spoken, words, _ = _build_clip_ref2va_prompt(
            {
                "prompt": verbatim_body if is_ref2va_prompt(verbatim_body) else "",
                "style_opening": verbatim_style_opening,
                "detailed_description": "" if is_ref2va_prompt(verbatim_body) else verbatim_body,
                "summary": clean_verbatim_summary,
                "overall_soundscape": sound_text or "Natural ambient room tone and diegetic physical sounds matching the visible action.",
            },
            refs=bound_refs,
            voice_refs=(),
            subjects=subjects_only,
            items=items_only,
            sets=sets_only,
            styles=styles_only,
            render_profile=resolved_rp,
            dialogue_mode=eff_dialogue,
            music_mode=eff_music,
            visual_style=eff_visual_style,
            prune_unused_voices=False,
            verbatim=True,
            chain_from_previous=is_chained,
            visible_duration_sec=c_dur,
            clip_local_slots=True,
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            voice_mode="native",
            realism_lora_active=clip_realism_active,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        clip_dict: Dict[str, Any] = {
            "clip_index": c_idx,
            "beat_role": f"clip_{c_idx}",
            "shot_scale": "",
            "camera_motion": str((selected_cam or {}).get("label") or ""),
            "sfx_notes": soundscape_out,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "transition_from_previous": eff_transition,
            "chain_from_previous": is_chained,
            "continuation": c_continuation,
            "seed": c_seed,
            "prompt": hydrated_prompt,
            "dialogue_mode": eff_dialogue,
            "voice_mode": "native",
            "voice_swap": None,
            "realism_lora_active": clip_realism_active,
            "room_acoustics_preset": acoustics_res["requested_preset"],
            "room_acoustics_resolved": acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "situation": situation_text or raw_prompt_text or motion_text,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": bound_refs,
            "voice_references": [],
            "style_signature": str(eff_visual_style.get("signature") or ""),
        }
        if selected_cam:
            clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
            clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
        clip_dict["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_dict)
        return {
            "ok": True,
            "clip": clip_dict,
            "visual_style": eff_visual_style,
            "render_profile": resolved_rp,
            "realism_lora_active": clip_realism_active,
            "ref_image_size": eff_ref_image_size,
            "ref_image_max_edge_px": eff_max_edge_px,
            "compile_ms": int(round(elapsed_ms)),
            "latency_ms": elapsed_ms,
            "compiler_backend": "verbatim",
            "verbatim": True,
            "voice_ref_advisories": [],
            "compiler_telemetry": {
                "backend": "verbatim",
                "latency_ms": elapsed_ms,
                "verbatim": True,
                "level2_enabled": False,
            },
        }

    # 6. Universal LLM Single-Clip Compilation (0 timeouts, dynamic disk prompt)
    backend = validate_compiler_backend_name(
        compiler_backend or DEFAULT_COMPILER_BACKEND,
        allow_none=False,
        default=DEFAULT_COMPILER_BACKEND,
    ) or DEFAULT_COMPILER_BACKEND
    system_prompt = _load_minimax_h3_system_prompt(env=eff_env)

    raw_aesthetics = (
        str(aesthetic_vibe).strip()
        if aesthetic_vibe is not None and str(aesthetic_vibe).strip()
        else load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    )
    eff_aesthetics = condition_aesthetics_markdown_for_style(raw_aesthetics, eff_visual_style)
    eff_aesthetics = condition_aesthetics_markdown_for_dialogue(eff_aesthetics, eff_dialogue)
    ref_lines = [
        _format_ref_slot_for_llm(
            entry["picture_slot"],
            entry["ref"],
            visual_style=eff_visual_style,
            subject_slot=entry["subject_slot"],
        )
        for entry in layout["entries"]
    ]
    dialogue_instructions = _build_dialogue_instructions(
        eff_dialogue,
        (),
        num_frames=c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
        voice_mode="native",
        director_mode=is_director_style,
    )
    if framing_text:
        cam_line = f"- Framing: {framing_text}"
    elif selected_cam:
        raw_cam_text = str(selected_cam.get("text") or selected_cam.get("label") or "").strip()
        eff_cam_text = translate_camera_style_for_style(raw_cam_text, eff_visual_style) if raw_cam_text else ""
        cam_line = f"- Camera Framing: {eff_cam_text}" if eff_cam_text else "- Camera Framing: Match the scene's natural spatial framing."
    else:
        cam_line = "- Camera Framing: Match the scene's natural spatial framing."

    music_rule = (
        "- Music: Native in-scene music allowed if requested (`non_diegetic_music`)."
        if eff_music == "native_music_allowed"
        else "- Music: External bed only (keep `non_diegetic_music` strictly `N/A`)."
    )
    style_block = _format_active_visual_style_block(eff_visual_style, style_ref_slots=style_subject_slots)
    min_cut_sec = round((float(c_ov_frames) / float(CLIP_FPS)) + SHOT_END_MIN_REMAINING_SEC, 3) if is_chained else SHOT_END_MIN_REMAINING_SEC
    max_cut_sec = max(min_cut_sec, round((c_window_dur if is_chained else c_dur) - SHOT_END_MIN_REMAINING_SEC, 2))
    continuity_section = (
        "\n\n"
        + _format_previous_clip_continuity_block(
            previous_clip,
            prev_clip_index=c_idx - 1,
            current_refs=bound_refs,
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            selected_camera=selected_cam,
            camera_explicitly_changed=camera_explicitly_changed,
        )
        if is_chained
        else ""
    )
    start_frame_guidance = _build_start_frame_continuity_instructions(layout, dialogue_mode=eff_dialogue)
    start_frame_section = f"\n\n{start_frame_guidance}" if start_frame_guidance else ""
    chain_spec_line = (
        f"- Continuation Mode: CHAINED from Clip #{c_idx - 1} "
        f"(overlap={c_continuation['overlap_frames']}f, extension={c_continuation['extension_frames']}f, "
        f"window={c_continuation['window_frames']}f / {c_window_dur:.2f}s, visible={c_dur:.2f}s)\n"
        if is_chained and c_continuation
        else ""
    )
    slot_header_note = (
        f"ATTACHED VISUAL REFERENCES (EXACT `<Picture 1..{layout['pic_count']}>` ORDER; "
        f"NORMAL REFS USE INDEPENDENT `<Subject 1..{layout['subject_count']}>`; "
        f"PINNED KEYFRAMES USE STANDALONE `<Picture k>` WITH NO `<Subject>` WRAPPER):"
        if layout["keyframe_slots_set"]
        else f"ATTACHED VISUAL REFERENCES (EXACT SLOT ORDER — USE EVERY TAG `<Subject 1..{layout['subject_count']}>`):"
    )
    cut_range_desc = (
        f"sampled window={c_window_dur:.2f}s; any `[Shot N] At MM:SS.mmm` cut MUST lie within [00:{min_cut_sec:06.3f}, {max_cut_sec:.2f}s]"
        if is_chained
        else f"any `[Shot N] At MM:SS.mmm` cut MUST lie within [00:{min_cut_sec:06.3f}, {max_cut_sec:.2f}s]"
    )

    world_delta_blocks: List[str] = []
    if already_visible_on_ref:
        av_lines = [f"- {str(item).strip()}" for item in already_visible_on_ref if str(item or "").strip()]
        if av_lines:
            world_delta_blocks.append("ALREADY VISIBLE ON ATTACHED REFERENCE:\n" + "\n".join(av_lines))
    if occurs_in_this_shot:
        oc_lines = [f"- {str(item).strip()}" for item in occurs_in_this_shot if str(item or "").strip()]
        if oc_lines:
            world_delta_blocks.append("OCCURS IN THIS SHOT:\n" + "\n".join(oc_lines))
    if validated_speakers:
        vp_lines: List[str] = []
        for ent_id, spk_rec in validated_speakers.items():
            vp_json = json.dumps(spk_rec["voice_profile"], ensure_ascii=False)
            pos_tag = (
                f"on_screen: <Subject {spk_rec['subject_slot']}>"
                if (spk_rec.get("on_screen") and spk_rec.get("subject_slot") is not None)
                else ("off_screen: Off-screen speaker" if not spk_rec.get("appears_visually", True) else "on_screen")
            )
            vp_lines.append(f"- {ent_id} ({pos_tag}): {vp_json}")
        world_delta_blocks.append("SPEAKER VOICE PROFILES:\n" + "\n".join(vp_lines))
    world_delta_section = ("\n\n" + "\n\n".join(world_delta_blocks)) if world_delta_blocks else ""

    action_body = situation_text or raw_prompt_text
    if motion_text:
        action_body = f"{action_body}\nMOTION:\n{motion_text}".strip() if action_body else f"MOTION:\n{motion_text}"
    if sound_text:
        action_body = f"{action_body}\nSOUND:\n{sound_text}".strip()

    user_prompt = (
        f"CHANNEL: {cid}\n"
        f"{style_block}\n\n"
        f"AESTHETICS (`aesthetics.md`):\n{eff_aesthetics}{continuity_section}{start_frame_section}\n\n"
        f"CLIP SPECIFICATION ({'CHAINED CONTINUATION' if is_chained else 'INDEPENDENT SINGLE'} CLIP #{c_idx}):\n"
        f"- Frame & Visible Duration: {c_frames}f preset ({c_dur:.2f}s visible @ {CLIP_FPS}fps, {frame_w}x{frame_h} {eff_ar}; "
        f"{cut_range_desc})\n"
        f"- Transition From Previous: {eff_transition}\n"
        f"{chain_spec_line}"
        f"{cam_line}\n"
        f"{music_rule}\n\n"
        f"{dialogue_instructions}\n\n"
        f"{slot_header_note}\n"
        + "\n".join(ref_lines)
        + world_delta_section
        + f"\n\nSITUATION FOR THIS CLIP:\n{action_body}\n\n"
        "Return strict JSON matching the schema: "
        '{"clip": {"clip_index": '
        f"{c_idx}, \"num_frames\": {c_frames}, \"subject_definitions\": [\"...\"], \"summary\": \"...\", "
        '"retention_analysis": ["..."], "style_opening": "...", '
        '"detailed_description": "[Shot 1] ...", "overall_soundscape": "..."}}.'
    )

    raw_payload, elapsed_ms, llm_tel = _invoke_compiler_llm(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
        backend=backend,
        preset=preset,
        base_url=base_url,
        model_id=model_id,
        api_key=api_key,
        thinking=thinking,
        manual_wire_protocol=manual_wire_protocol,
        cancel_token=cancel_token,
        config=config,
        env=eff_env,
        transport_fn=transport_fn,
        subprocess_fn=subprocess_fn,
        agy_runner_fn=agy_runner_fn,
        qwen_client_fn=qwen_client_fn,
        genai_client_fn=genai_client_fn,
        mode="single_clip",
        clip_index=c_idx,
    )

    rc = raw_payload.get("clip") if isinstance(raw_payload.get("clip"), Mapping) else raw_payload
    if not isinstance(rc, Mapping) or not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Single-clip compiler returned an empty or malformed clip object.",
            status_code=502,
        )

    hydrated_prompt, soundscape_out, spoken, words, _ = _build_clip_ref2va_prompt(
        rc,
        refs=bound_refs,
        voice_refs=(),
        subjects=subjects_only,
        items=items_only,
        sets=sets_only,
        styles=styles_only,
        render_profile=resolved_rp,
        dialogue_mode=eff_dialogue,
        music_mode=eff_music,
        visual_style=eff_visual_style,
        prune_unused_voices=False,
        verbatim=False,
        chain_from_previous=is_chained,
        visible_duration_sec=c_dur,
        clip_local_slots=True,
        window_duration_sec=c_window_dur,
        overlap_frames=c_ov_frames,
        voice_mode="native",
        realism_lora_active=clip_realism_active,
    )

    clip_dict = {
        "clip_index": c_idx,
        "beat_role": str(rc.get("beat_role") or f"clip_{c_idx}").strip(),
        "shot_scale": str(rc.get("shot_scale") or "").strip(),
        "camera_motion": str(rc.get("camera_motion") or (selected_cam or {}).get("label") or "").strip(),
        "sfx_notes": soundscape_out,
        "duration_sec": c_dur,
        "num_frames": c_frames,
        "fps": CLIP_FPS,
        "transition_from_previous": eff_transition,
        "chain_from_previous": is_chained,
        "continuation": c_continuation,
        "seed": c_seed,
        "prompt": hydrated_prompt,
        "dialogue_mode": eff_dialogue,
        "voice_mode": "native",
        "voice_swap": None,
        "realism_lora_active": clip_realism_active,
        "room_acoustics_preset": acoustics_res["requested_preset"],
        "room_acoustics_resolved": acoustics_res,
        "needs_recompile": False,
        "recompile_reason": "",
        "situation": situation_text or raw_prompt_text or motion_text,
        "spoken_dialogue": spoken,
        "spoken_word_count": words,
        "references": bound_refs,
        "voice_references": [],
        "style_signature": str(eff_visual_style.get("signature") or ""),
    }
    if selected_cam:
        clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
        clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
    clip_dict["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_dict)

    return {
        "ok": True,
        "clip": clip_dict,
        "visual_style": eff_visual_style,
        "render_profile": resolved_rp,
        "realism_lora_active": clip_realism_active,
        "ref_image_size": eff_ref_image_size,
        "ref_image_max_edge_px": eff_max_edge_px,
        "compile_ms": int(round(elapsed_ms)),
        "latency_ms": round(float(elapsed_ms), 2),
        "compiler_backend": backend,
        "verbatim": False,
        "voice_ref_advisories": [],
        "compiler_telemetry": {
            "backend": backend,
            "latency_ms": round(float(elapsed_ms), 2),
            "verbatim": False,
            "level2_enabled": True,
            **llm_tel,
        },
    }


# ---------------------------------------------------------------------------
# Stateless Zero-Halo Director Clip Compiler (FS-050 §3.5, EC-15..EC-17)
# ---------------------------------------------------------------------------
def _build_director_clip_user_prompt(
    *,
    channel_id: str,
    clip_index: int,
    num_frames: int,
    duration_sec: float,
    frame_w: int,
    frame_h: int,
    aspect_ratio: str,
    visual_style: Mapping[str, Any],
    style_subject_slots: Sequence[int],
    aesthetics_md: str,
    layout: Mapping[str, Any],
    framing: str,
    motion: str,
    sound: str = "",
    already_visible_on_ref: Sequence[Any] = (),
    occurs_in_this_shot: Sequence[Any] = (),
    speakers: Optional[Mapping[str, Mapping[str, Any]]] = None,
    dialogue_turns: Sequence[Mapping[str, Any]] = (),
    music_mode: str = "external_bed_only",
    transition_from_previous: str = "cut",
    repair_diagnostics: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Pure stateless `O(1)` Director Clip user prompt builder (FS-050 §3.5):
      - Zero prior-clip prose carry-over, zero random camera-style draws, zero heuristic
        word-pacing limits, and zero canned visual fallbacks.
      - Explicit two-bucket World-Delta sections (`ALREADY VISIBLE ON ATTACHED REFERENCE:` vs
        `OCCURS IN THIS SHOT:`).
      - Clip-local `SPEAKER VOICE PROFILES:` (exact 6-key JSON per participating speaker in Clip N only).
    """
    style_block = _format_active_visual_style_block(visual_style, style_ref_slots=style_subject_slots)
    music_rule = (
        "Native in-scene music allowed if requested (`non_diegetic_music`)."
        if music_mode == "native_music_allowed"
        else "External bed only (`non_diegetic_music` must be `N/A`)."
    )
    has_dialogue = bool(dialogue_turns)
    dialogue_block = _build_dialogue_instructions(
        "dialogue_allowed" if has_dialogue else "non_verbal_only",
        (),
        voice_mode="native",
        director_mode=True,
    )

    ref_lines: List[str] = []
    for entry in layout.get("entries") or ():
        base_line = _format_ref_slot_for_llm(
            entry["picture_slot"],
            entry["ref"],
            visual_style=visual_style,
            subject_slot=entry["subject_slot"],
        )
        ref_id = str(entry["ref"].get("ref_id") or "").strip()
        if ref_id:
            base_line = f"{base_line} | ref_id: {ref_id}"
        ref_lines.append(base_line)

    av_items = [f"- {str(x).strip()}" for x in (already_visible_on_ref or ()) if str(x or "").strip()]
    oc_items = [f"- {str(x).strip()}" for x in (occurs_in_this_shot or ()) if str(x or "").strip()]
    av_block = "\n".join(av_items) if av_items else "- None"
    oc_block = "\n".join(oc_items) if oc_items else "- None"

    speaker_lines: List[str] = []
    for ent_id, spk_rec in (speakers or {}).items():
        vp_json = json.dumps(spk_rec["voice_profile"], ensure_ascii=False)
        if spk_rec.get("on_screen") and spk_rec.get("subject_slot") is not None:
            binding_str = f"on_screen: <Subject {spk_rec['subject_slot']}>"
        else:
            binding_str = "off_screen: Off-screen speaker"
        speaker_lines.append(f"- {ent_id} ({binding_str}): {vp_json}")
    speakers_section = (
        "\n\nSPEAKER VOICE PROFILES:\n" + "\n".join(speaker_lines)
        if speaker_lines
        else ""
    )

    turn_lines: List[str] = []
    for idx_t, turn in enumerate(dialogue_turns or (), start=1):
        if not isinstance(turn, Mapping):
            continue
        spk_id = str(turn.get("speaker_id") or turn.get("entity_id") or f"speaker_{idx_t}").strip()
        speech_type = str(turn.get("speech_type") or "on_screen_speech").strip().lower()
        spoken_text = str(turn.get("text") or turn.get("spoken_text") or "").strip()
        delivery = str(turn.get("delivery") or "").strip()
        lang = str(turn.get("language") or "").strip()
        if not lang and speakers and spk_id in speakers:
            lang = str((speakers[spk_id].get("voice_profile") or {}).get("language") or "English")
        lang = lang or "English"
        del_part = f" | delivery: {delivery}" if delivery else ""
        turn_lines.append(
            f"- Turn {idx_t} [{speech_type}] speaker={spk_id} | language={lang}{del_part}: \"{spoken_text}\""
        )
    turns_section = (
        "\n\nDIALOGUE TURNS:\n" + "\n".join(turn_lines)
        if turn_lines
        else ""
    )

    repair_section = ""
    if isinstance(repair_diagnostics, Mapping) and repair_diagnostics:
        r_code = str(repair_diagnostics.get("code") or "VALIDATION_ERROR")
        r_msg = str(repair_diagnostics.get("message") or "").strip()
        repair_section = (
            "\n\nREPAIR DIAGNOSTICS (FIX THIS EXACT DEFECT ON THIS FRESH ATTEMPT):\n"
            f"- Error Code: {r_code}\n"
            f"- Diagnostic: {r_msg}"
        )

    max_cut_sec = max(SHOT_END_MIN_REMAINING_SEC, round(duration_sec - SHOT_END_MIN_REMAINING_SEC, 2))
    sound_section = f"\n\nSOUND:\n{sound.strip()}" if str(sound or "").strip() else ""

    return (
        f"CHANNEL: {channel_id}\n"
        f"{style_block}\n\n"
        f"AESTHETICS (`aesthetics.md`):\n{aesthetics_md}\n\n"
        f"CLIP SPECIFICATION (STATELESS DIRECTOR CLIP #{clip_index}):\n"
        f"- Frame & Visible Duration: {num_frames}f ({duration_sec:.2f}s @ {CLIP_FPS}fps, {frame_w}x{frame_h} {aspect_ratio}; "
        f"cut window [00:{SHOT_END_MIN_REMAINING_SEC:06.3f}, {max_cut_sec:.2f}s])\n"
        f"- Transition From Previous: {transition_from_previous}\n"
        f"- Music: {music_rule}\n\n"
        f"{dialogue_block}\n\n"
        f"FRAMING:\n{framing.strip()}\n\n"
        f"MOTION:\n{motion.strip()}"
        f"{sound_section}\n\n"
        f"ATTACHED VISUAL REFERENCES:\n"
        + "\n".join(ref_lines)
        + f"\n\nALREADY VISIBLE ON ATTACHED REFERENCE:\n{av_block}"
        + f"\n\nOCCURS IN THIS SHOT:\n{oc_block}"
        + speakers_section
        + turns_section
        + repair_section
        + "\n\nReturn strict JSON matching the schema: "
        '{"clip": {"clip_index": '
        f"{clip_index}, \"num_frames\": {num_frames}, \"subject_definitions\": [\"...\"], \"summary\": \"...\", "
        '"retention_analysis": ["..."], "style_opening": "...", '
        '"detailed_description": "[Shot 1] ...", "overall_soundscape": "..."}}.'
    )


def compile_director_clip(
    *,
    channel_id: str,
    visual_references: Sequence[Mapping[str, Any]],
    framing: str,
    motion: str,
    sound: str = "",
    dialogue_turns: Sequence[Mapping[str, Any]] = (),
    speakers: Sequence[Mapping[str, Any]] = (),
    locked_voice_profiles: Optional[Mapping[str, Mapping[str, Any]]] = None,
    already_visible_on_ref: Sequence[Any] = (),
    occurs_in_this_shot: Sequence[Any] = (),
    num_frames: int = 124,
    clip_index: int = 1,
    transition_from_previous: str = "cut",
    chain_from_previous: bool = False,
    render_profile: Any = None,
    visual_style: Any = None,
    aspect_ratio: Optional[str] = None,
    steps: Optional[int] = None,
    music_mode: str = "external_bed_only",
    aesthetic_vibe: Optional[str] = None,
    ref_registry: Optional[RefRegistry] = None,
    voice_mode: Optional[str] = None,
    voice_swap: Optional[Mapping[str, Any]] = None,
    voice_references: Sequence[Mapping[str, Any]] = (),
    dialogue_track: Optional[Mapping[str, Any]] = None,
    compiler_backend: str = DEFAULT_COMPILER_BACKEND,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Any = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    director_repair_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, Any]]] = None,
    max_clip_retries: int = MAX_CLIP_COMPILE_RETRIES,
    max_director_repair_hops: int = MAX_DIRECTOR_REPAIR_HOPS,
    seed: Optional[int] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Canonical Stateless Zero-Halo Director Clip Compiler (FS-050 §3.5, EC-15..EC-17):
      - Pure native MiniMax-H3 audio (`RETIRED_VOICE_MODE`), default `"cut"` (`CHAINING_DISABLED_UNPROVEN`),
        immutable `RefRegistry` (`REF_ID_IMMUTABILITY_VIOLATION`, `DUPLICATE_CLIP_REF_ID`,
        `SIMULTANEOUS_BASE_AND_VARIANT_REF`), 6-key `voice_profile` + drift + off-screen checks.
      - Per-clip `realism_lora_active: bool` (keeping episode-level `realism_30step` on mixed chapters).
      - Fresh stateless `O(1)` prompt envelope (`<= 12 KiB` typical) with explicit two-bucket World-Delta
        sections (`ALREADY VISIBLE ON ATTACHED REFERENCE:` vs `OCCURS IN THIS SHOT:`).
      - Bounded Tier 1 stateless retry loop (`<= max_clip_retries`, default `2`) + Tier 2 structured
        `DirectorRepairTicket` callback to `04_shot_director` (`<= max_director_repair_hops`, default `2`),
        failing fast with `FilmsError("CLIP_COMPILE_VALIDATION_EXHAUSTED", status_code=422)` when exhausted.
    """
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    cid = validate_channel_id(channel_id)
    c_idx = max(1, int(clip_index or 1))

    # Hard non-repairable pre-LLM contract gates (0 LLM calls)
    assert_pure_native_video_audio(
        voice_mode=voice_mode,
        voice_swap=voice_swap,
        voice_references=voice_references,
        dialogue_track=dialogue_track,
        prompt_texts=(framing, motion, sound),
        clip_index=c_idx,
    )
    is_chained, eff_transition = assert_chaining_allowed(
        chain_from_previous,
        transition_from_previous=transition_from_previous,
        env=eff_env,
        clip_index=c_idx,
    )
    backend = validate_compiler_backend_name(
        compiler_backend or DEFAULT_COMPILER_BACKEND,
        allow_none=False,
        default=DEFAULT_COMPILER_BACKEND,
    ) or DEFAULT_COMPILER_BACKEND

    ch_prefs = get_channel_preferences(cid, config=config, env=eff_env)
    ch_default_style = (
        channel_manifest.get("default_visual_style")
        if isinstance(channel_manifest, Mapping) and "default_visual_style" in channel_manifest
        else ch_prefs.get("default_visual_style")
    )
    raw_aesthetics = (
        str(aesthetic_vibe).strip()
        if aesthetic_vibe is not None and str(aesthetic_vibe).strip()
        else load_channel_aesthetics_markdown(cid, channel_manifest=channel_manifest)
    )
    eff_music = str(music_mode or "external_bed_only").strip().lower()
    if eff_music not in VALID_MUSIC_MODES:
        eff_music = "external_bed_only"

    tier1_cap = max(0, int(max_clip_retries))
    tier2_cap = max(0, int(max_director_repair_hops))

    cur_spec: Dict[str, Any] = {
        "visual_references": list(visual_references or ()),
        "framing": str(framing or "").strip(),
        "motion": str(motion or "").strip(),
        "sound": str(sound or "").strip(),
        "dialogue_turns": [dict(t) for t in (dialogue_turns or ()) if isinstance(t, Mapping)],
        "speakers": [dict(s) for s in (speakers or ()) if isinstance(s, Mapping)],
        "already_visible_on_ref": list(already_visible_on_ref or ()),
        "occurs_in_this_shot": list(occurs_in_this_shot or ()),
        "num_frames": num_frames,
    }

    diagnostics_history: List[Dict[str, Any]] = []
    total_tier1_retries = 0
    total_tier2_hops = 0

    for hop in range(tier2_cap + 1):
        # Validate shot spec (visual caps, RefRegistry, speaker voice_profiles)
        try:
            c_frames = validate_clip_num_frames(
                cur_spec["num_frames"],
                allowed_frames=CANONICAL_CLIP_NUM_FRAMES,
                default=CLIP_NUM_FRAMES,
                allow_default_if_none=True,
            )
            c_cont = resolve_clip_continuation(c_frames, chain_from_previous=is_chained)
            c_dur = effective_clip_visible_duration_sec(c_frames, chain_from_previous=is_chained, continuation=c_cont)
            c_window_dur = effective_clip_window_duration_sec(c_frames, chain_from_previous=is_chained, continuation=c_cont)
            c_ov_frames = int(c_cont["overlap_frames"]) if (is_chained and c_cont) else CONTINUATION_OVERLAP_FRAMES

            validate_clip_reference_caps(cur_spec["visual_references"], ())
            bound_refs = _normalize_single_clip_visual_references(
                cur_spec["visual_references"],
                channel_id=cid,
                visible_duration_sec=c_dur,
                num_frames=c_frames,
                chain_from_previous=is_chained,
                continuation=c_cont,
                clip_index=c_idx,
            )
            layout = compute_visual_slot_layout(bound_refs)
            style_subject_slots = list(layout["style_subject_slots"])
            eff_visual_style = resolve_visual_style(
                episode_style=visual_style,
                channel_default_style=ch_default_style,
                has_style_reference=bool(style_subject_slots),
                style_ref_slots=style_subject_slots,
            )
            active_registry = ref_registry if isinstance(ref_registry, RefRegistry) else RefRegistry(visual_style=eff_visual_style)
            active_registry.validate_clip_refs(bound_refs, clip_index=c_idx)

            validated_speakers = validate_clip_speaker_bindings(
                cur_spec["speakers"],
                visual_references=bound_refs,
                locked_voice_profiles=locked_voice_profiles,
                clip_index=c_idx,
            )
        except FilmsValidationError as exc:
            diagnostics_history.append({"hop": hop, "stage": "pre_llm_spec", "code": exc.code, "message": exc.message})
            if exc.code in _DIRECTOR_UPSTREAM_DEFECT_CODES and director_repair_fn is not None and hop < tier2_cap:
                total_tier2_hops += 1
                ticket = {
                    "ticket_type": "director_shot_repair",
                    "hop": total_tier2_hops,
                    "max_hops": tier2_cap,
                    "clip_index": c_idx,
                    "error_code": exc.code,
                    "error_message": exc.message,
                    "details": dict(exc.details or {}),
                    "diagnostics_history": list(diagnostics_history),
                }
                patched = director_repair_fn(ticket)
                if isinstance(patched, Mapping):
                    for pk in (
                        "visual_references",
                        "framing",
                        "motion",
                        "sound",
                        "dialogue_turns",
                        "speakers",
                        "already_visible_on_ref",
                        "occurs_in_this_shot",
                        "num_frames",
                    ):
                        if pk in patched and patched[pk] is not None:
                            cur_spec[pk] = patched[pk]
                continue
            if director_repair_fn is not None and exc.code in _DIRECTOR_UPSTREAM_DEFECT_CODES and hop >= tier2_cap:
                raise FilmsError(
                    "CLIP_COMPILE_VALIDATION_EXHAUSTED",
                    (
                        f"Clip {c_idx}: Director shot-spec validation exhausted after {total_tier2_hops} "
                        f"Tier 2 repair hop(s). Last error [{exc.code}]: {exc.message}"
                    ),
                    status_code=422,
                    details={
                        "clip_index": c_idx,
                        "tier1_retries": total_tier1_retries,
                        "tier2_hops": total_tier2_hops,
                        "last_error_code": exc.code,
                        "diagnostics": diagnostics_history,
                    },
                ) from exc
            raise

        has_spoken_turns = bool(cur_spec["dialogue_turns"])
        eff_dialogue = "dialogue_allowed" if has_spoken_turns else "non_verbal_only"
        resolved_rp = resolve_effective_render_profile_for_style(
            render_profile,
            visual_style=eff_visual_style,
            steps=steps,
            channel_id=cid,
            env=eff_env,
            strict=True,
        )
        clip_realism_active = resolve_clip_realism_lora_active(
            resolved_rp,
            visual_style=eff_visual_style,
            dialogue_mode=eff_dialogue,
            has_spoken_dialogue=has_spoken_turns,
        )
        eff_ar_raw = (
            aspect_ratio
            or (channel_manifest.get("aspect_ratio") if isinstance(channel_manifest, Mapping) else None)
            or ch_prefs.get("aspect_ratio")
            or DEFAULT_ASPECT_RATIO
        )
        ar_info = resolve_aspect_ratio_dimensions(eff_ar_raw, render_profile=resolved_rp, strict=False)
        frame_w = int(ar_info["width"])
        frame_h = int(ar_info["height"])
        eff_ar = str(ar_info["aspect_ratio"])

        eff_aesthetics = condition_aesthetics_markdown_for_style(raw_aesthetics, eff_visual_style)
        eff_aesthetics = condition_aesthetics_markdown_for_dialogue(eff_aesthetics, eff_dialogue)

        system_prompt = _load_minimax_h3_system_prompt(env=eff_env)

        subjects_only = [r for r in bound_refs if r.get("kind") == "person" and r.get("frame_role") == "reference"]
        items_only = [r for r in bound_refs if r.get("kind") in ("prop", "weapon", "vehicle") and r.get("frame_role") == "reference"]
        sets_only = [r for r in bound_refs if r.get("kind") == "set" and r.get("frame_role") == "reference"]
        styles_only = [r for r in bound_refs if r.get("kind") == "style" and r.get("frame_role") == "reference"]

        last_repair_diag: Optional[Dict[str, Any]] = None
        last_exc: Optional[FilmsError] = None
        last_user_prompt = ""

        for attempt in range(tier1_cap + 1):
            if attempt > 0:
                total_tier1_retries += 1
            last_user_prompt = _build_director_clip_user_prompt(
                channel_id=cid,
                clip_index=c_idx,
                num_frames=c_frames,
                duration_sec=c_dur,
                frame_w=frame_w,
                frame_h=frame_h,
                aspect_ratio=eff_ar,
                visual_style=eff_visual_style,
                style_subject_slots=style_subject_slots,
                aesthetics_md=eff_aesthetics,
                layout=layout,
                framing=cur_spec["framing"],
                motion=cur_spec["motion"],
                sound=cur_spec["sound"],
                already_visible_on_ref=cur_spec["already_visible_on_ref"],
                occurs_in_this_shot=cur_spec["occurs_in_this_shot"],
                speakers=validated_speakers,
                dialogue_turns=cur_spec["dialogue_turns"],
                music_mode=eff_music,
                transition_from_previous=eff_transition,
                repair_diagnostics=last_repair_diag,
            )

            raw_payload, llm_elapsed_ms, llm_tel = _invoke_compiler_llm(
                system_prompt=system_prompt,
                user_prompt=last_user_prompt,
                response_schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
                backend=backend,
                preset=preset,
                base_url=base_url,
                model_id=model_id,
                api_key=api_key,
                thinking=thinking,
                manual_wire_protocol=manual_wire_protocol,
                cancel_token=cancel_token,
                config=config,
                env=eff_env,
                transport_fn=transport_fn,
                subprocess_fn=subprocess_fn,
                agy_runner_fn=agy_runner_fn,
                qwen_client_fn=qwen_client_fn,
                genai_client_fn=genai_client_fn,
                mode="director_clip",
                clip_index=c_idx,
            )

            rc = raw_payload.get("clip") if isinstance(raw_payload.get("clip"), Mapping) else raw_payload
            try:
                if not isinstance(rc, Mapping) or not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
                    raise FilmsValidationError(
                        "INVALID_REF2VA_SCHEMA",
                        f"Clip {c_idx}: compiler returned an empty or malformed clip object.",
                        status_code=400,
                    )
                hydrated_prompt, soundscape_out, spoken, words, _ = _build_clip_ref2va_prompt(
                    rc,
                    refs=bound_refs,
                    voice_refs=(),
                    subjects=subjects_only,
                    items=items_only,
                    sets=sets_only,
                    styles=styles_only,
                    render_profile=resolved_rp,
                    dialogue_mode=eff_dialogue,
                    music_mode=eff_music,
                    visual_style=eff_visual_style,
                    prune_unused_voices=False,
                    verbatim=False,
                    chain_from_previous=is_chained,
                    visible_duration_sec=c_dur,
                    clip_local_slots=True,
                    window_duration_sec=c_window_dur,
                    overlap_frames=c_ov_frames,
                    voice_mode="native",
                    realism_lora_active=clip_realism_active,
                )
            except FilmsValidationError as val_exc:
                last_exc = val_exc
                last_repair_diag = {
                    "hop": hop,
                    "attempt": attempt,
                    "code": val_exc.code,
                    "message": val_exc.message,
                    "details": dict(val_exc.details or {}),
                }
                diagnostics_history.append(last_repair_diag)
                # Upstream shot-spec defects route immediately to Tier 2 (04_shot_director) if callback exists
                if val_exc.code in _DIRECTOR_UPSTREAM_DEFECT_CODES and director_repair_fn is not None:
                    break
                continue

            # Validated cleanly!
            c_seed = (
                int(seed)
                if (seed is not None and not isinstance(seed, bool) and int(seed) > 0)
                else (secrets.randbelow(2**31 - 1) + 1)
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            clip_dict: Dict[str, Any] = {
                "clip_index": c_idx,
                "beat_role": f"director_clip_{c_idx}",
                "shot_scale": "",
                "camera_motion": "",
                "sfx_notes": soundscape_out,
                "duration_sec": c_dur,
                "num_frames": c_frames,
                "fps": CLIP_FPS,
                "transition_from_previous": eff_transition,
                "chain_from_previous": is_chained,
                "continuation": c_cont,
                "seed": c_seed,
                "prompt": hydrated_prompt,
                "dialogue_mode": eff_dialogue,
                "voice_mode": "native",
                "voice_swap": None,
                "realism_lora_active": clip_realism_active,
                "needs_recompile": False,
                "recompile_reason": "",
                "situation": cur_spec["motion"],
                "spoken_dialogue": spoken,
                "spoken_word_count": words,
                "references": bound_refs,
                "voice_references": [],
                "style_signature": str(eff_visual_style.get("signature") or ""),
            }
            if cur_spec["speakers"]:
                clip_dict["speakers"] = copy.deepcopy(cur_spec["speakers"])
            clip_dict["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_dict)
            return {
                "ok": True,
                "clip": clip_dict,
                "visual_style": eff_visual_style,
                "render_profile": resolved_rp,
                "realism_lora_active": clip_realism_active,
                "tier1_retries_used": total_tier1_retries,
                "tier2_repair_hops_used": total_tier2_hops,
                "user_prompt_bytes": len(last_user_prompt.encode("utf-8")),
                "user_prompt": last_user_prompt,
                "compile_ms": int(round(elapsed_ms)),
                "latency_ms": elapsed_ms,
                "compiler_backend": backend,
                "compiler_telemetry": {
                    "backend": backend,
                    "latency_ms": elapsed_ms,
                    "llm_elapsed_ms": llm_elapsed_ms,
                    "tier1_retries_used": total_tier1_retries,
                    "tier2_repair_hops_used": total_tier2_hops,
                    **llm_tel,
                },
            }

        # Tier 1 retries exhausted (or upstream defect detected) -> route to Tier 2 if available
        if director_repair_fn is not None and hop < tier2_cap:
            total_tier2_hops += 1
            ticket = {
                "ticket_type": "director_shot_repair",
                "hop": total_tier2_hops,
                "max_hops": tier2_cap,
                "clip_index": c_idx,
                "error_code": last_exc.code if last_exc else "INVALID_REF2VA_SCHEMA",
                "error_message": last_exc.message if last_exc else "Clip validation failed.",
                "details": dict(last_exc.details or {}) if last_exc else {},
                "diagnostics_history": list(diagnostics_history),
            }
            patched = director_repair_fn(ticket)
            if isinstance(patched, Mapping):
                for pk in (
                    "visual_references",
                    "framing",
                    "motion",
                    "sound",
                    "dialogue_turns",
                    "speakers",
                    "already_visible_on_ref",
                    "occurs_in_this_shot",
                    "num_frames",
                ):
                    if pk in patched and patched[pk] is not None:
                        cur_spec[pk] = patched[pk]
            continue

        # Bounded Tier 1 & Tier 2 retries exhausted -> fail fast with HTTP 422
        raise FilmsError(
            "CLIP_COMPILE_VALIDATION_EXHAUSTED",
            (
                f"Clip {c_idx}: Ref2VA compilation failed validation after {total_tier1_retries} Tier 1 retry(ies) "
                f"and {total_tier2_hops} Tier 2 Director repair hop(s). "
                f"Last error [{last_exc.code if last_exc else 'UNKNOWN'}]: {last_exc.message if last_exc else ''}"
            ),
            status_code=422,
            details={
                "clip_index": c_idx,
                "tier1_retries": total_tier1_retries,
                "tier2_hops": total_tier2_hops,
                "last_error_code": last_exc.code if last_exc else None,
                "diagnostics": diagnostics_history,
            },
        ) from last_exc

    raise FilmsError(
        "CLIP_COMPILE_VALIDATION_EXHAUSTED",
        f"Clip {c_idx}: Ref2VA compilation exhausted bounded retry limits.",
        status_code=422,
        details={"clip_index": c_idx, "diagnostics": diagnostics_history},
    )
