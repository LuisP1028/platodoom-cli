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
import random
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import platodoom.channels as _channels
from platodoom.channels import (
    ASSET_SUBFOLDER_TO_KIND,
    CANNED_SOUNDSCAPE_SPEECH_SUFFIX,
    CLIP_DURATION_SEC,
    CLIP_FPS,
    CLIP_HEIGHT,
    CLIP_NUM_FRAMES,
    CLIP_WIDTH,
    DEFAULT_ASPECT_RATIO,
    DEFAULT_EPISODE_CLIPS,
    FAST_MONTAGE_NUM_FRAMES,
    KIND_TO_ASSET_SUBFOLDER,
    KNIGHTCORE_CHANNEL_ID,
    KNIGHTCORE_DEFAULT_AESTHETIC_VIBE,
    KNIGHTCORE_STYLE_BIBLE_VERSION,
    MAX_EPISODE_CLIPS,
    MAX_MIXED_REFS_PER_CLIP,
    MAX_REFS_PER_CLIP,
    MAX_SPOKEN_WORDS_PER_CLIP,
    MAX_VOICE_REFS_PER_CLIP,
    MIN_EPISODE_CLIPS,
    SEED_AUTO_ASSET_BINDING_MAP,
    VALID_ASSET_SUBFOLDERS,
    VALID_CLIP_NUM_FRAMES,
    VALID_DIALOGUE_MODES,
    VALID_EPISODE_MODES,
    VALID_MUSIC_MODES,
    _extract_canonical_ref_coords,
    build_default_channel_manifest,
    clean_asset_label,
    clean_voice_label,
    clip_duration_for_frames,
    count_spoken_words,
    draw_distinct_camera_styles,
    draw_distinct_seeds,
    draw_random_seed,
    format_ref2va_prompt,
    generate_episode_id,
    get_channel_preferences,
    get_default_knightcore_camera_styles,
    get_knightcore_music_mix_defaults,
    get_knightcore_style_bible,
    get_sticky_render_profile,
    is_ref2va_prompt,
    load_channel_aesthetics_markdown,
    normalize_clip_picture_tokens,
    normalize_voice_language,
    normalize_voice_references,
    parse_ref2va_sections,
    resolve_aspect_ratio_dimensions,
    resolve_render_profile,
    snap_clip_num_frames,
    strip_canned_soundscape_suffix,
    validate_channel_id,
    validate_clip_reference_caps,
    validate_episode_manifest,
    validate_picture_tokens,
    validate_ref2va_prompt,
)
from platodoom.films import FilmsError, FilmsValidationError

# ---------------------------------------------------------------------------
# Public Constants, Prompt-Refiner System Prompt & JSON Schemas
# ---------------------------------------------------------------------------
COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b", "gemini")
DEFAULT_AGY_COMPILER_MODEL: str = "gemini-4-hydrogen-high"
DEFAULT_AGY_COMPILER_EFFORT: str = "high"
FULL_COMPILE_TIMEOUT_SEC: float = 95.0
CLIP_REROLL_TIMEOUT_SEC: float = 55.0

MINIMAX_H3_REF2VA_SYSTEM_PROMPT: str = """Write the MiniMax-H3 Ref2VA fields (`summary`, `detailed_description`, `overall_soundscape`) for each clip in simple, straightforward, practical language like a shooting script. State clearly what the camera sees and what happens in chronological order.

For each clip, output:
1. `summary`: State the main focus of the clip using the attached `<Subject 1..K>` tags.
2. `detailed_description`: Start directly with `[Shot 1]`. State the Camera Style, setting, where `<Subject 1..K>` are positioned, and what happens in chronological order, applying the visual and motion style from `aesthetics.md` in plain words.
   - Use `<Subject 1>` through `<Subject K>` for the attached visual references, and let the reference images define their appearance.
   - Name any other people or objects from the Scenario in plain English words.
3. `overall_soundscape`: Describe the ambient sound and diegetic sounds of the scene (never repeat spoken dialogue here).
"""

REF2VA_PROMPT_REFINER_SYSTEM_PROMPT: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT

_CLIP_ITEM_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clip_index": {"type": "integer", "minimum": 1, "maximum": MAX_EPISODE_CLIPS},
        "num_frames": {"type": "integer", "enum": [56, 73, 90, 107, 124]},
        "summary": {"type": "string"},
        "detailed_description": {"type": "string"},
        "overall_soundscape": {"type": "string"},
    },
    "required": [
        "clip_index",
        "summary",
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
            "maxItems": MAX_EPISODE_CLIPS,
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
            probe_timeout_sec=min(5.0, max(0.15, float(timeout_sec))),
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


def get_compiler_capabilities(*, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Fast (< 1s) read-only compiler capability status for `GET /api/channels/<id>`."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    agy_bin = _resolve_agy_binary(eff_env)
    warm_qwen = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.45)
    gemini_key_present = bool(
        str(eff_env.get("PLATODOOM_GEMINI_API_KEY") or eff_env.get("GEMINI_API_KEY") or "").strip()
    )
    if not gemini_key_present:
        try:
            from platodoom.config import load_user_config

            cfg = load_user_config(env=eff_env)
            gemini_key_present = bool(str((cfg.get("films") or {}).get("gemini_api_key") or "").strip())
        except Exception:
            gemini_key_present = False

    return {
        "default_backend": "agy-local",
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


def _invoke_headless_agy(
    prompt: str,
    *,
    schema: Mapping[str, Any],
    timeout_sec: float,
    env: Optional[Mapping[str, str]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_bin: Optional[str] = None,
    add_dirs: Sequence[str] = (),
) -> Tuple[Dict[str, Any], float]:
    """
    Executes headless `agy` in an isolated temporary directory with strict JSON schema output
    and bounded subprocess timeout. Zero workspace files are modified.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_bin = agy_bin or _resolve_agy_binary(eff_env)
    if not resolved_bin:
        raise FilmsError(
            "AGY_UNAVAILABLE",
            "Headless `agy` binary is not installed or not found on PATH.",
            status_code=503,
        )

    t0 = time.perf_counter()
    run_fn = subprocess_fn or subprocess.run
    bounded_timeout = max(5.0, float(timeout_sec))
    print_timeout_int = max(5, int(bounded_timeout))
    raw_effort = eff_env.get("PLATODOOM_AGY_COMPILER_EFFORT")
    effort = str(raw_effort).strip() if raw_effort is not None else ""
    raw_model = eff_env.get("PLATODOOM_AGY_COMPILER_MODEL")
    if raw_model is None:
        model_override = DEFAULT_AGY_COMPILER_MODEL
    elif str(raw_model).strip().lower() in ("", "default", "none"):
        model_override = ""
    else:
        model_override = str(raw_model).strip()

    model_embeds_effort = bool(
        re.search(r"-(?:low|medium|high|xhigh|max)$", model_override, flags=re.IGNORECASE)
    )
    if not effort and not model_embeds_effort:
        effort = DEFAULT_AGY_COMPILER_EFFORT

    with tempfile.TemporaryDirectory(prefix="platodoom_agy_compile_") as tmp_dir:
        schema_path = os.path.join(tmp_dir, "episode_schema.json")
        with open(schema_path, "w", encoding="utf-8") as sf:
            json.dump(schema, sf)

        cmd: List[str] = [
            resolved_bin,
            "--output-format", "json",
            "--json-schema", schema_path,
            "--disable-slash-commands",
            "--dangerously-skip-permissions",
            "--print-timeout", f"{print_timeout_int}s",
        ]
        if effort and not (raw_effort is None and model_embeds_effort):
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
            proc = run_fn(
                cmd,
                cwd=tmp_dir,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=bounded_timeout,
                env=eff_env,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raise FilmsError(
                "AGY_TIMEOUT",
                f"Headless `agy` prompt compilation timed out after {bounded_timeout:.0f}s "
                "(retry or switch Level 2 OFF for instant verbatim editing).",
                status_code=504,
                details={"timeout_sec": bounded_timeout, "elapsed_ms": elapsed_ms},
            ) from exc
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
        if "timeout" in detail_msg.lower() or "timed out" in detail_msg.lower():
            raise FilmsError(
                "AGY_TIMEOUT",
                f"Headless `agy` hit print-timeout ({print_timeout_int}s): {detail_msg}",
                status_code=504,
                details={"returncode": rc, "elapsed_ms": elapsed_ms},
            )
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
        lp = str(item.get("local_path") or "").strip()
        if lp:
            entry["local_path"] = lp
        out.append(entry)
    return out


def _normalize_set_inputs(raw_sets: Sequence[Mapping[str, Any]], channel_id: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_sets or [], start=1):
        if not isinstance(item, Mapping):
            continue
        coords = _extract_canonical_ref_coords(
            item,
            default_gcs_prefix=f"channels/{channel_id}/sets",
            default_drive_rel_prefix=f"PLATODOOM_FILMS/channels/{channel_id}/sets",
        )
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
            "category": "sets",
            "kind": "set",
        }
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

    dm = str(req.get("dialogue_mode") or channel_manifest.get("dialogue_mode") or sb.get("dialogue_mode") or "non_verbal_only").strip().lower()
    if dm not in VALID_DIALOGUE_MODES:
        dm = "non_verbal_only"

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
) -> List[List[Dict[str, Any]]]:
    """
    Deterministically assigns compacted `<Picture 1..K>` / `<Subject 1..K>` references for each clip
    preserving ALL operator-selected references (`person` -> `weapon`/`prop`/`vehicle` -> `set`),
    failing fast if a clip would exceed MiniMax-H3's 9-reference ceiling (`MAX_REFS_PER_CLIP`).
    """
    plan: List[List[Dict[str, Any]]] = []
    subj_list = [dict(s) for s in (subjects or [])]
    set_list = [dict(st) for st in (sets or [])]
    for idx in range(1, int(clip_count) + 1):
        sd = clip_seeds[idx - 1] if (clip_seeds and idx - 1 < len(clip_seeds)) else None
        seed_text = str(sd.get("text") or "") if isinstance(sd, Mapping) else str(premise or "")
        combined_text = f"{seed_text} {premise}".strip()

        chosen_subjs: List[Dict[str, Any]] = [dict(s) for s in subj_list]
        bound_items = _resolve_seed_bound_items(seed=sd, premise_text=combined_text, available_items=items)
        chosen_sets: List[Dict[str, Any]] = [dict(st) for st in set_list]

        clip_refs: List[Dict[str, Any]] = []
        slot = 1
        for s in chosen_subjs:
            clip_refs.append(
                {
                    "picture_slot": slot,
                    "kind": "person",
                    "label": s["label"],
                    "drive_file_id": s["drive_file_id"],
                    "drive_name": s["drive_name"],
                    "category": "people",
                    "drive_rel_path": s["drive_rel_path"],
                }
            )
            slot += 1
        for it in bound_items:
            clip_refs.append(
                {
                    "picture_slot": slot,
                    "kind": it["kind"],
                    "label": it.get("label") or it["asset_label"],
                    "asset_label": it["asset_label"],
                    "asset_subfolder": it["asset_subfolder"],
                    "item_id": it["item_id"],
                    "drive_file_id": it["drive_file_id"],
                    "drive_name": it["drive_name"],
                    "category": "assets",
                    "drive_rel_path": it["drive_rel_path"],
                }
            )
            slot += 1
        for st in chosen_sets:
            clip_refs.append(
                {
                    "picture_slot": slot,
                    "kind": "set",
                    "label": st.get("label") or st["set_id"],
                    "set_id": st["set_id"],
                    "drive_file_id": st["drive_file_id"],
                    "drive_name": st["drive_name"],
                    "category": "sets",
                    "drive_rel_path": st["drive_rel_path"],
                }
            )
            slot += 1
        if len(clip_refs) > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                (
                    f"Clip {idx} has {len(clip_refs)} selected references "
                    f"({len(chosen_subjs)} people, {len(bound_items)} assets, {len(chosen_sets)} sets), "
                    f"exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}. "
                    f"Deselect {len(clip_refs) - MAX_REFS_PER_CLIP} reference(s) and try again."
                ),
                status_code=400,
            )
        plan.append(clip_refs)
    return plan


def _format_ref_slot_for_llm(slot: int, r: Mapping[str, Any]) -> str:
    """Formats a reference slot for the LLM by category only (never exposing local file paths)."""
    kind = str(r.get("kind") or "person").strip().lower()
    if kind in ("weapon", "prop", "vehicle"):
        albl = str(r.get("asset_label") or r.get("label") or kind).strip()
        return f"    - <Subject {slot}> (bound to <Picture {slot}>): {kind} ({albl})"
    if kind == "set":
        return f"    - <Subject {slot}> (bound to <Picture {slot}>): set (location environment)"
    return f"    - <Subject {slot}> (bound to <Picture {slot}>): person"


def _format_voice_slot_for_llm(v: Mapping[str, Any]) -> str:
    """Formats a voice reference slot `<Audio j>` for the LLM with its assigned speaker & language."""
    aslot = int(v.get("audio_slot") or 1)
    spk = str(v.get("speaker_id") or f"S{aslot}")
    lang = str(v.get("language") or "English")
    if v.get("target_role") == "subject" and v.get("target_subject_slot"):
        tslot = int(v["target_subject_slot"])
        return f"    - <Audio {aslot}> -> <Subject {tslot}> ({spk}), {lang}"
    return f"    - <Audio {aslot}> -> off-screen narrator ({spk}), {lang}"


def _build_voice_reference_instructions(voice_items: Sequence[Mapping[str, Any]]) -> str:
    """Builds clean, example-free voice reference formatting instructions for attached roles only."""
    if not voice_items:
        return ""
    has_subject = any(str(v.get("target_role") or "subject").strip().lower() != "narrator" for v in voice_items)
    has_narrator = any(str(v.get("target_role") or "").strip().lower() == "narrator" for v in voice_items)
    lines = [
        "\nVoice References:",
        "- Reference each attached `<Audio j>` where its assigned speaker talks, wrapping only `[Language]` and the spoken words inside `<d>...</d>` (keep delivery notes outside `<d>`).",
    ]
    if has_subject:
        lines.append(
            "- On-screen speaker format: `<Subject N> (Sx), using the voice from <Audio j>, says, <d>[Language] ...</d>`"
        )
    if has_narrator:
        lines.append(
            "- Off-screen narrator format: `The off-screen narrator (Sx), using the voice from <Audio j>, says in an off-screen voiceover: <d>[Language] ...</d>` (note that on-screen characters' lips remain closed)."
        )
    return "\n".join(lines) + "\n"


def _adapt_scenario_for_attached_refs(
    scenario_text: str,
    clip_refs: Sequence[Mapping[str, Any]],
    clip_voices: Sequence[Mapping[str, Any]] = (),
) -> str:
    """
    Rewrites `@mention` tokens to their assigned `<Subject slot>` or `<Audio slot>` tag and converts any
    `Subject N` in a scenario where `N` exceeds the number of attached person references
    into plain text (`"the other person"`) so the LLM never invents unattached `<Subject N>` tags.
    """
    text = str(scenario_text or "").strip()
    if not text:
        return text

    person_slots = [
        int(r.get("picture_slot") or idx)
        for idx, r in enumerate(clip_refs, start=1)
        if str(r.get("kind") or "person").lower() == "person"
    ]
    max_person_count = len(person_slots)

    def _replace_subj_num(m: re.Match[str]) -> str:
        num = int(m.group(1) or m.group(2))
        if 1 <= num <= max_person_count:
            return f"<Subject {person_slots[num - 1]}>"
        return "the other person"

    text = re.sub(
        r"<\s*Subject\s+(\d+)\s*>|\bSubject\s+(\d+)\b",
        _replace_subj_num,
        text,
        flags=re.IGNORECASE,
    )

    def _replace_mention(m: re.Match[str]) -> str:
        tok = m.group(1).strip().rstrip(".,;:!?")
        for idx, r in enumerate(clip_refs, start=1):
            if _matches_ref_token(r, tok):
                slot = int(r.get("picture_slot") or idx)
                return f"<Subject {slot}>"
        for v_i, v in enumerate(clip_voices or (), start=1):
            if _matches_ref_token(v, tok):
                aslot = int(v.get("audio_slot") or v_i)
                return f"<Audio {aslot}>"
        return tok.replace("_", " ")

    text = _AT_MENTION_RE.sub(_replace_mention, text)

    mentioned_slots = {
        int(m.group(1))
        for m in re.finditer(r"<\s*Subject\s+(\d+)\s*>", text, flags=re.IGNORECASE)
    }
    unmentioned_people = [f"<Subject {slot}>" for slot in person_slots if slot not in mentioned_slots]
    if unmentioned_people:
        text = f"{text} (Include {', '.join(unmentioned_people)} in the scene action.)"
    return text


def _build_episode_compiler_prompt(
    *,
    channel_manifest: Mapping[str, Any],
    clip_count: int,
    premise: str,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
    voices: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    craft_context_note: Optional[str] = None,
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_voices_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_frame_targets: Optional[Sequence[int]] = None,
    fast_cuts: bool = False,
    include_system_prompt: bool = True,
) -> str:
    cid = str(channel_manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    theatrics_md = _channels.load_channel_theatrics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest)

    planned_voice_items: List[Mapping[str, Any]] = []
    for cv in (clip_voices_plan or ()):
        if cv:
            planned_voice_items.extend(cv)
    if not planned_voice_items:
        planned_voice_items = [v for v in (voices or ()) if bool(v.get("selected", True))]

    if planned_voice_items:
        dialogue_line = _build_voice_reference_instructions(planned_voice_items)
    elif dialogue_mode != "non_verbal_only":
        dialogue_line = (
            "\nFormat spoken lines as: <Subject N> (S1) says, <d>[Language] ...</d> "
            "(assign sequential (S1), (S2), (S3) for distinct speakers).\n"
        )
    else:
        dialogue_line = ""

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
        c_voices = (
            list(clip_voices_plan[idx - 1])
            if (clip_voices_plan and idx - 1 < len(clip_voices_plan) and clip_voices_plan[idx - 1])
            else []
        )
        scenario_text = _adapt_scenario_for_attached_refs(raw_scenario, c_refs, c_voices) if (c_refs or c_voices) else raw_scenario

        cs = clip_camera_styles[idx - 1] if (clip_camera_styles and idx - 1 < len(clip_camera_styles)) else None
        cam_text = (
            str(cs.get("text") or "").strip()
            if isinstance(cs, Mapping) and str(cs.get("text") or "").strip()
            else ""
        )
        target_f = (
            int(clip_frame_targets[idx - 1])
            if (clip_frame_targets and idx - 1 < len(clip_frame_targets))
            else (FAST_MONTAGE_NUM_FRAMES[(idx - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES)
        )
        target_dur = clip_duration_for_frames(target_f)

        lines = [f"Clip {idx} ({target_f}f / {target_dur:.2f}s @ {CLIP_FPS}fps, {CLIP_WIDTH}x{CLIP_HEIGHT} 16:9):"]
        lines.append(f"- Scenario: {scenario_text}")
        if cam_text:
            lines.append(f"- Camera Style: {cam_text}")
        if c_refs:
            lines.append("- Attached References:")
            for r_i, ref in enumerate(c_refs, start=1):
                lines.append(_format_ref_slot_for_llm(int(ref.get("picture_slot") or r_i), ref))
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
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, s))
            slot_cursor += 1
        for it in items:
            if it.get("selected") is True:
                ref_lines.append(_format_ref_slot_for_llm(slot_cursor, it))
                slot_cursor += 1
        for st in sets:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, st))
            slot_cursor += 1
        if ref_lines:
            global_refs_section = "\nAttached References:\n" + "\n".join(ref_lines) + "\n"

    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""
    dialogue_block = f"{dialogue_line.strip()}\n\n" if dialogue_line.strip() else ""
    clips_section = "\n\n".join(clip_blocks)

    return f"""{sys_prefix}{dialogue_block}Channel: `{cid}` (Mode: {episode_mode})

Channel Theatrics (channels/{cid}/theatrics.md):
{theatrics_md}

{clips_section}
{global_refs_section}
Return ONLY valid JSON matching the schema with `{clip_count}` items in `clips` (`clip_index`, `num_frames`, `summary`, `detailed_description`, `overall_soundscape`).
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
    voices: Sequence[Mapping[str, Any]] = (),
    render_profile: Mapping[str, Any],
    craft_context_note: Optional[str] = None,
    clip_camera_style: Optional[Mapping[str, Any]] = None,
    include_system_prompt: bool = True,
) -> str:
    cid = str(channel_manifest.get("channel_id") or draft.get("channel_id") or KNIGHTCORE_CHANNEL_ID)
    theatrics_md = _channels.load_channel_theatrics_markdown(cid, channel_manifest=channel_manifest)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(channel_manifest, draft)

    target_prev = None
    for clip in draft.get("clips") or []:
        if int(clip.get("clip_index") or 0) == target_clip_index:
            target_prev = clip
            break

    prev_refs = list((target_prev or {}).get("references") or [])
    prev_voices = list((target_prev or {}).get("voice_references") or [])
    if not prev_voices and voices:
        prev_voices = normalize_voice_references(
            [v for v in voices if v.get("selected", True)],
            visual_references=prev_refs,
        )

    ref_lines: List[str] = []
    if prev_refs:
        for r_i, ref in enumerate(prev_refs, start=1):
            slot = int(ref.get("picture_slot") or r_i)
            ref_lines.append(_format_ref_slot_for_llm(slot, ref))
    else:
        slot_cursor = 1
        for s in subjects:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, s))
            slot_cursor += 1
        for it in items:
            if it.get("selected") is True:
                ref_lines.append(_format_ref_slot_for_llm(slot_cursor, it))
                slot_cursor += 1
        for st in sets:
            ref_lines.append(_format_ref_slot_for_llm(slot_cursor, st))
            slot_cursor += 1

    voice_block = ""
    if prev_voices:
        vlines = [_format_voice_slot_for_llm(v) for v in prev_voices]
        voice_block = "\n- Attached Voice References:\n" + "\n".join(vlines)

    if prev_voices:
        dialogue_line = _build_voice_reference_instructions(prev_voices)
    elif dialogue_mode != "non_verbal_only":
        dialogue_line = (
            "\nFormat spoken lines as: <Subject N> (S1) says, <d>[Language] ...</d> "
            "(assign sequential (S1), (S2), (S3) for distinct speakers).\n"
        )
    else:
        dialogue_line = ""

    cam_line = (
        f"- Camera Style: {clip_camera_style.get('text', '')}\n"
        if isinstance(clip_camera_style, Mapping) and str(clip_camera_style.get("text") or "").strip()
        else ""
    )
    prev_frames = int((target_prev or {}).get("num_frames") or FAST_MONTAGE_NUM_FRAMES[0])
    raw_scenario = str(draft.get("premise") or "(active channel scenario)")
    scenario_text = (
        _adapt_scenario_for_attached_refs(raw_scenario, prev_refs, prev_voices)
        if (prev_refs or prev_voices)
        else raw_scenario
    )
    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""
    dialogue_block = f"{dialogue_line.strip()}\n\n" if dialogue_line.strip() else ""

    return f"""{sys_prefix}{dialogue_block}Re-rolling Clip {target_clip_index} of `{cid}` (Mode: {episode_mode}).

Channel Theatrics (channels/{cid}/theatrics.md):
{theatrics_md}

Clip {target_clip_index} ({prev_frames}f / {clip_duration_for_frames(prev_frames):.2f}s @ {CLIP_FPS}fps):
- Scenario / Premise: {scenario_text}
{cam_line}- Direction: {instruction or 'Write fresh `summary`, `detailed_description` (starting directly with `[Shot 1]`), and `overall_soundscape` in plain script language matching the Camera Style and theatrics.md.'}
- Attached References:
{chr(10).join(ref_lines)}{voice_block}

Return ONLY valid JSON matching the single-clip re-roll schema with `clip.clip_index = {target_clip_index}`, `clip.num_frames`, `clip.summary`, `clip.detailed_description`, and `clip.overall_soundscape`.
"""


# ---------------------------------------------------------------------------
# Clip Hydration & Contract Validation
# ---------------------------------------------------------------------------
_PROMPT_PIC_SLOT_RE = re.compile(r"<\s*Picture\s+(\d+)\s*>", flags=re.IGNORECASE)
_PROMPT_SUBJ_REF_RE = re.compile(r"<\s*Subject\s+(\d+)\s*>|\bSubject\s+(\d+)\b", flags=re.IGNORECASE)
_PROMPT_SET_REF_RE = re.compile(r"<\s*set[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])set_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_PROMPT_ITEM_REF_RE = re.compile(r"<\s*item[_\s]*(\d+)\s*>|(?<![A-Za-z0-9_./-])item_(\d+)(?![A-Za-z0-9_./-])", flags=re.IGNORECASE)
_DIALOGUE_TAG_BLOCK_RE = re.compile(r"<\s*d\b[^>]*>(.*?)<\s*/\s*d\s*>", flags=re.IGNORECASE | re.DOTALL)
_DIALOGUE_TAG_ANY_RE = re.compile(r"<\s*/?\s*d\b[^>]*>", flags=re.IGNORECASE)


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
    clip_seed: Optional[Mapping[str, Any]] = None,
    premise_text: str = "",
) -> List[Dict[str, Any]]:
    """
    Compacts a clip's references strictly to the `1..K` (`1 <= K <= 9`) entities participating
    in that clip in deterministic order: `person` -> `weapon`/`prop`/`vehicle` -> `set` (`0` ghost refs).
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
        + [(str(it.get("kind") or "prop"), it) for it in items]
        + [("set", st) for st in sets]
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

    # Build compacted contiguous 1..K references: person -> weapon/prop/vehicle -> set (0 ghost refs)
    refs_out: List[Dict[str, Any]] = []
    slot = 1
    for s in chosen_subjects:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": "person",
                "label": s["label"],
                "drive_file_id": s["drive_file_id"],
                "drive_name": s["drive_name"],
                "category": "people",
                "drive_rel_path": s["drive_rel_path"],
            }
        )
        slot += 1
    for it in chosen_items:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": it["kind"],
                "label": it.get("label") or it["asset_label"],
                "asset_label": it["asset_label"],
                "asset_subfolder": it["asset_subfolder"],
                "item_id": it["item_id"],
                "drive_file_id": it["drive_file_id"],
                "drive_name": it["drive_name"],
                "category": "assets",
                "drive_rel_path": it["drive_rel_path"],
            }
        )
        slot += 1
    for st in chosen_sets:
        refs_out.append(
            {
                "picture_slot": slot,
                "kind": "set",
                "label": st.get("label") or st["set_id"],
                "set_id": st["set_id"],
                "drive_file_id": st["drive_file_id"],
                "drive_name": st["drive_name"],
                "category": "sets",
                "drive_rel_path": st["drive_rel_path"],
            }
        )
        slot += 1

    if len(refs_out) > MAX_REFS_PER_CLIP:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Clip {clip_index} resolved to {len(refs_out)} references, exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}.",
        )
    return refs_out


def _remap_episode_slots_to_clip_slots(
    text: str,
    *,
    clip_refs: Sequence[Mapping[str, Any]],
    subjects: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    target_tag: Optional[str] = None,
) -> str:
    """
    Remaps episode-level `<Picture N>` / `<Subject N>` slots (from `subjects + items + sets`)
    to compacted clip-level `1..K` slots in a single pass so zero ghost slots or stale indices remain.
    When `target_tag="Picture"`, rewrites both `<Subject N>` and `<Picture N>` directly to `<Picture {slot}>`.
    """
    if not text or not clip_refs:
        return text

    def _ref_key(r: Mapping[str, Any]) -> Tuple[str, str, str]:
        return (
            str(r.get("kind") or "").lower(),
            str(r.get("drive_file_id") or "").lower(),
            str(r.get("drive_name") or "").lower(),
        )

    episode_slots: Dict[Tuple[str, str, str], int] = {}
    ep_idx = 1
    for s in subjects:
        episode_slots[("person", str(s.get("drive_file_id") or "").lower(), str(s.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1
    for it in items:
        episode_slots[(str(it.get("kind") or "prop").lower(), str(it.get("drive_file_id") or "").lower(), str(it.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1
    for st in sets:
        episode_slots[("set", str(st.get("drive_file_id") or "").lower(), str(st.get("drive_name") or "").lower())] = ep_idx
        ep_idx += 1

    ep_to_clip: Dict[int, int] = {}
    for clip_pos, cref in enumerate(clip_refs, start=1):
        cslot = int(cref.get("picture_slot") or clip_pos)
        old_ep = episode_slots.get(_ref_key(cref))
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
        cited_spk = bool(re.search(rf"\(\s*{re.escape(spk)}\s*\)", desc_text, flags=re.IGNORECASE))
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
            old_s = f"S{int(m.group(1))}"
            if old_s in spk_remap:
                return f"({spk_remap[old_s]})"
            return m.group(0)

        out = re.sub(r"<\s*Audio\s+(\d+)\s*>", _sub_aud, text_in, flags=re.IGNORECASE)
        out = re.sub(r"\(\s*S(\d+)\s*\)", _sub_spk, out, flags=re.IGNORECASE)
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
    render_profile: Mapping[str, Any],
    dialogue_mode: str,
    music_mode: str,
    prune_unused_voices: bool = True,
    style_spec: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, str, str, int, List[Dict[str, Any]]]:
    """
    Step 4: Deterministically assembles the canonical 6-section MiniMax-H3 `Ref2VA` prompt
    (`subject_definitions:`, `summary:`, `retention_analysis:`, `detailed_description:`,
    `overall_soundscape:`, `non_diegetic_music:`) from the LLM's structured creative fields
    (`summary`, `detailed_description`, `overall_soundscape`), visual `<Picture 1..K>` /
    `<Subject 1..K>` references, optional standalone `<Audio 1..M>` voice references, and
    optional `style_spec` (`style_opening`, `person_retention_marker`).
    """
    raw_prompt = str(rc.get("prompt") or "").strip()
    raw_desc = str(rc.get("detailed_description") or "").strip()
    raw_summary = str(rc.get("summary") or "").strip()
    raw_soundscape = str(rc.get("overall_soundscape") or rc.get("sfx_notes") or "").strip()
    raw_music = str(rc.get("non_diegetic_music") or "N/A").strip() or "N/A"
    wf = str((render_profile or {}).get("workflow_mode") or "").strip().lower()
    rp_id = str((render_profile or {}).get("profile_id") or "").strip().lower()
    use_realism = (
        False
        if (wf in ("draft_turbo_8step", "draft_turbo_4step", "final_30step_base") or rp_id in ("turbo_8step", "base_30step"))
        else bool((render_profile or {}).get("use_realism_lora", True))
    )
    style_opening = (
        str(style_spec.get("style_opening") or "").strip()
        if isinstance(style_spec, Mapping)
        else ""
    )
    person_retention_marker = (
        str(style_spec.get("person_retention_marker") or "fully_preserved").strip()
        if isinstance(style_spec, Mapping)
        else "fully_preserved"
    ) or "fully_preserved"
    norm_voices = normalize_voice_references(voice_refs, visual_references=refs) if voice_refs else []
    eff_dialogue_mode = "dialogue_allowed" if norm_voices else dialogue_mode

    # Case 1: Caller explicitly provided a full 6-section Ref2VA prompt -> normalize & validate
    if raw_prompt and is_ref2va_prompt(raw_prompt):
        sec = parse_ref2va_sections(raw_prompt)
        if not use_realism:
            for k in list(sec.keys()):
                sec[k] = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sec[k], flags=re.IGNORECASE).strip()
        if style_opening:
            desc_cur = sec.get("detailed_description") or ""
            if style_opening.rstrip(".").lower() not in desc_cur.lower():
                if "[Shot 1]" in desc_cur:
                    sec["detailed_description"] = desc_cur.replace("[Shot 1]", f"{style_opening} [Shot 1]", 1)
                else:
                    sec["detailed_description"] = f"{style_opening} {desc_cur}".strip()
        if str(music_mode or "external_bed_only").strip().lower() == "external_bed_only":
            sec["non_diegetic_music"] = "N/A"
        if eff_dialogue_mode == "non_verbal_only" and not norm_voices:
            for k in ("summary", "detailed_description", "overall_soundscape"):
                sec[k] = _strip_dialogue_tags(sec[k])
            spoken = ""
            words = 0
        else:
            raw_spoken = str(rc.get("spoken_dialogue") or "").strip()
            if not raw_spoken:
                d_matches = [m.strip() for m in _DIALOGUE_TAG_BLOCK_RE.findall(sec["detailed_description"]) if m.strip()]
                raw_spoken = " ".join(d_matches)
            spoken = raw_spoken
            words = count_spoken_words(spoken)
        sec["overall_soundscape"] = strip_canned_soundscape_suffix(sec["overall_soundscape"]) or sec["overall_soundscape"]

        assembled = (
            "subject_definitions:\n" + sec["subject_definitions"]
            + "\n\nsummary:\n" + sec["summary"]
            + "\n\nretention_analysis:\n" + sec["retention_analysis"]
            + "\n\ndetailed_description:\n" + sec["detailed_description"]
            + "\n\noverall_soundscape:\n" + sec["overall_soundscape"]
            + "\n\nnon_diegetic_music:\n" + sec["non_diegetic_music"]
        )
        validated_sec = validate_ref2va_prompt(
            assembled,
            refs,
            voice_references=norm_voices,
            render_profile=render_profile,
            dialogue_mode=eff_dialogue_mode,
        )
        return assembled, validated_sec["overall_soundscape"], spoken, words, norm_voices

    # Case 2 (Standard Path): Deterministically assemble the 6-section MiniMax-H3 Ref2VA prompt
    desc_text = raw_desc or raw_prompt
    if not desc_text:
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Compiler returned an empty detailed_description/prompt for clip.",
            status_code=502,
        )

    desc_text = _remap_episode_slots_to_clip_slots(
        desc_text,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        target_tag="Subject",
    )
    summary_text = _remap_episode_slots_to_clip_slots(
        raw_summary,
        clip_refs=refs,
        subjects=subjects,
        items=items,
        sets=sets,
        target_tag="Subject",
    )

    active_voices, desc_text, summary_text = _compact_clip_voices_for_prompt(
        desc_text,
        summary_text,
        norm_voices,
        visual_refs=refs,
        prune_unused=prune_unused_voices,
    )
    eff_dialogue_mode = "dialogue_allowed" if active_voices else eff_dialogue_mode

    if eff_dialogue_mode == "non_verbal_only" and not active_voices:
        desc_text = _strip_dialogue_tags(desc_text)
        summary_text = _strip_dialogue_tags(summary_text)
        soundscape_text = _strip_dialogue_tags(raw_soundscape)
        spoken = ""
        words = 0
    else:
        soundscape_text = raw_soundscape
        raw_spoken = str(rc.get("spoken_dialogue") or "").strip()
        if not raw_spoken:
            d_matches = [m.strip() for m in _DIALOGUE_TAG_BLOCK_RE.findall(desc_text) if m.strip()]
            raw_spoken = " ".join(d_matches)
        spoken = raw_spoken
        words = count_spoken_words(spoken)

    assembled = format_ref2va_prompt(
        detailed_description=desc_text,
        overall_soundscape=soundscape_text,
        references=refs,
        voice_references=active_voices,
        summary=summary_text,
        render_profile=render_profile,
        music_mode=music_mode,
        non_diegetic_music=raw_music,
        style_opening=style_opening,
        person_retention_marker=person_retention_marker,
    )
    validated_sec = validate_ref2va_prompt(
        assembled,
        refs,
        voice_references=active_voices,
        render_profile=render_profile,
        dialogue_mode=eff_dialogue_mode,
    )
    return assembled, validated_sec["overall_soundscape"], spoken, words, active_voices


def _validate_and_hydrate_compiled_clips(
    raw_payload: Mapping[str, Any],
    *,
    subjects: Sequence[Mapping[str, Any]],
    sets: Sequence[Mapping[str, Any]],
    items: Sequence[Mapping[str, Any]] = (),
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
    clip_seeds: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_camera_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_refs_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_voices_plan: Optional[Sequence[Sequence[Mapping[str, Any]]]] = None,
    clip_styles: Optional[Sequence[Mapping[str, Any]]] = None,
    clip_provenance: Optional[Sequence[Mapping[str, Any]]] = None,
    extra_telemetry: Optional[Mapping[str, Any]] = None,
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

        if isinstance(rc.get("voice_references"), list):
            planned_clip_voices = list(rc.get("voice_references") or [])
            prune_flag = False
        elif clip_voices_plan and idx - 1 < len(clip_voices_plan):
            planned_clip_voices = list(clip_voices_plan[idx - 1] or [])
            prune_flag = bool(level2_enabled)
        elif voices:
            planned_clip_voices = _resolve_seed_bound_voices(
                seed=c_seed,
                premise_text=c_premise,
                available_voices=voices,
            )
            prune_flag = bool(level2_enabled)
        else:
            planned_clip_voices = []
            prune_flag = False

        c_style = (
            clip_styles[idx - 1]
            if (clip_styles and idx - 1 < len(clip_styles) and isinstance(clip_styles[idx - 1], Mapping))
            else None
        )
        c_prov = (
            clip_provenance[idx - 1]
            if (clip_provenance and idx - 1 < len(clip_provenance) and isinstance(clip_provenance[idx - 1], Mapping))
            else None
        )

        prompt_text, soundscape_out, spoken, words, active_voice_refs = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=planned_clip_voices,
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
            prune_unused_voices=prune_flag,
            style_spec=c_style,
        )
        if active_voice_refs:
            any_voices_used = True
            for v in active_voice_refs:
                vkey = str(v.get("drive_file_id") or v.get("drive_name") or v.get("voice_id"))
                used_voices_by_key[vkey] = dict(v)

        raw_seed = rc.get("seed")
        try:
            seed_val = int(raw_seed) if raw_seed is not None and int(raw_seed) > 0 else secrets.randbelow(2**31 - 1) + 1
        except (TypeError, ValueError):
            seed_val = secrets.randbelow(2**31 - 1) + 1

        fallback_frames = (
            (56 if (idx % 2 == 1) else 73)
            if fast_cuts
            else snap_clip_num_frames(default_num_frames, default=CLIP_NUM_FRAMES)
        )
        raw_c_frames = rc.get("num_frames")
        if raw_c_frames is not None and not isinstance(raw_c_frames, bool):
            c_frames = snap_clip_num_frames(raw_c_frames, default=fallback_frames)
        else:
            c_frames = fallback_frames
        c_dur = clip_duration_for_frames(c_frames)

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
            "seed": seed_val,
            "prompt": prompt_text,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": active_voice_refs,
        }
        if c_cam_style:
            clip_entry["camera_style_id"] = str(c_cam_style.get("id") or "")
            clip_entry["camera_style_label"] = str(c_cam_style.get("label") or "")
        if c_style:
            clip_entry["style_id"] = str(c_style.get("id") or "")
            clip_entry["style_label"] = str(c_style.get("label") or "")
            clip_entry["style_opening"] = str(c_style.get("style_opening") or "")
            clip_entry["person_retention_marker"] = str(c_style.get("person_retention_marker") or "fully_preserved")
        if c_prov:
            for pk in (
                "action_source",
                "source_seed_id",
                "action_tag",
                "location_source",
                "source_location_id",
                "location_tag",
                "location_locked_by_set_ref",
                "resolved_render_profile",
                "writer_backend",
                "action_writer_latency_ms",
                "location_writer_latency_ms",
            ):
                if pk in c_prov:
                    clip_entry[pk] = c_prov[pk]
        hydrated_clips.append(clip_entry)

    manifest_items = list(used_items_by_key.values()) if used_items_by_key else []
    manifest_voices = list(used_voices_by_key.values()) if used_voices_by_key else []
    eff_dialogue_mode = "dialogue_allowed" if (any_voices_used or bool(manifest_voices)) else dialogue_mode
    ar_info = resolve_aspect_ratio_dimensions(
        aspect_ratio or DEFAULT_ASPECT_RATIO,
        render_profile=render_profile,
        strict=True,
    )
    manifest: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": episode_id or generate_episode_id(channel_id),
        "channel_id": channel_id,
        "dialogue_mode": eff_dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "aspect_ratio": ar_info["aspect_ratio"],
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
            "voices": manifest_voices,
            "music": dict(music) if isinstance(music, Mapping) else None,
        },
        "clips": hydrated_clips,
        "compiler_telemetry": {
            "level2_enabled": bool(level2_enabled),
            "backend": backend,
            "latency_ms": round(float(latency_ms), 2),
            "reroll_history": [],
            **(dict(extra_telemetry) if isinstance(extra_telemetry, Mapping) else {}),
        },
    }
    return validate_episode_manifest(manifest, strict_profile=True)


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
    binding compacted `person`, `weapon`/`prop`/`vehicle`, and `set` references.
    """
    t0 = time.perf_counter()
    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    voices = _normalize_voice_inputs(request.get("voices") or [])
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    bound_voices_preview = _resolve_seed_bound_voices(seed=None, premise_text=premise, available_voices=voices)
    if bound_voices_preview and dialogue_mode == "non_verbal_only":
        dialogue_mode = "dialogue_allowed"

    raw_rp = request.get("render_profile")
    if isinstance(raw_rp, Mapping):
        render_profile = resolve_render_profile(
            profile_id=raw_rp.get("profile_id") or raw_rp.get("render_profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            strict=True,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        render_profile = resolve_render_profile(raw_rp.strip(), strict=True)
    else:
        render_profile = get_sticky_render_profile(cid, env=env)

    raw_clips = request.get("clips")
    if isinstance(raw_clips, list) and len(raw_clips) > 0:
        clip_count = int(request.get("clip_count") or len(raw_clips))
        if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
            )
        if len(raw_clips) != clip_count:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Expected {clip_count} verbatim clips; received {len(raw_clips)}.",
            )
        prepared_clips = list(raw_clips)
    else:
        clip_count = int(request.get("clip_count") or DEFAULT_EPISODE_CLIPS)
        if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Episode clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
            )
        bound_items = _resolve_seed_bound_items(seed=None, premise_text=premise, available_items=items)
        total_refs = len(subjects) + len(bound_items) + len(sets)
        if total_refs > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                (
                    f"Selected {total_refs} references ({len(subjects)} people, {len(bound_items)} assets, {len(sets)} sets), "
                    f"exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}. "
                    f"Deselect {total_refs - MAX_REFS_PER_CLIP} reference(s) and try again."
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
        norm_clip_voices = (
            normalize_voice_references(bound_voices_preview, visual_references=preview_visual_refs)
            if bound_voices_preview
            else []
        )

        subj_slots = [f"<Subject {i}>" for i in range(1, len(subjects) + 1)]
        subjs_tag = ", ".join(subj_slots[:-1]) + f" and {subj_slots[-1]}" if len(subj_slots) > 1 else (subj_slots[0] if subj_slots else "<Subject 1>")
        item_offset = len(subj_slots)
        item_suffix = (
            " with " + " and ".join(f"<Subject {item_offset + idx}>" for idx in range(1, len(bound_items) + 1))
            if bound_items
            else ""
        )
        set_offset = item_offset + len(bound_items)
        set_suffix = (
            " inside " + " and ".join(f"<Subject {set_offset + idx}>" for idx in range(1, len(sets) + 1))
            if sets
            else ""
        )
        voice_sentences: List[str] = []
        for v in norm_clip_voices:
            aslot = int(v["audio_slot"])
            spk = str(v["speaker_id"])
            lang = str(v.get("language") or "English")
            if v.get("target_role") == "subject" and v.get("target_subject_slot"):
                tslot = int(v["target_subject_slot"])
                voice_sentences.append(
                    f"<Subject {tslot}> ({spk}), using the voice timbre referenced from <Audio {aslot}>, "
                    f"says, <d>[{lang}] Watch this.</d>"
                )
            else:
                voice_sentences.append(
                    f"The off-screen narrator ({spk}), using the voice timbre referenced from <Audio {aslot}>, "
                    f"says in an off-screen voiceover: <d>[{lang}] Watch what happens next.</d> "
                    "while on-screen characters' lips remain closed."
                )
        voice_desc_suffix = (" " + " ".join(voice_sentences)) if voice_sentences else ""

        prepared_clips = []
        for idx in range(1, clip_count + 1):
            role = f"Clip {idx}"
            base_desc = (
                f"[Shot 1] Verbatim Clip {idx}: {subjs_tag}{item_suffix}{set_suffix}, "
                f"{premise or 'candid handheld physical scene in a modern everyday setting'}.{voice_desc_suffix}"
            )
            prepared_clips.append(
                {
                    "clip_index": idx,
                    "beat_role": role,
                    "detailed_description": base_desc,
                    "overall_soundscape": "Natural ambient room tone and physical impact sounds matching the visible action.",
                    "spoken_dialogue": "",
                    "subject_labels": [s["label"] for s in subjects],
                    "item_ids": [it["item_id"] for it in bound_items],
                    "set_ids": [st["set_id"] for st in sets],
                    "voice_references": copy.deepcopy(norm_clip_voices),
                    "craft_lookup_terms": [],
                }
            )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    req_default_frames = (
        snap_clip_num_frames(request.get("num_frames"), default=CLIP_NUM_FRAMES)
        if request.get("num_frames") is not None
        else CLIP_NUM_FRAMES
    )
    req_aspect = request.get("aspect_ratio") or eff_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    return _validate_and_hydrate_compiled_clips(
        {"clips": prepared_clips},
        subjects=subjects,
        sets=sets,
        items=items,
        voices=voices,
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
    )


# ---------------------------------------------------------------------------
# Optional Warm-Only `qwen3.8-27b` Compiler Execution (Spec 880 Lease Safe)
# ---------------------------------------------------------------------------
def _compile_via_warm_qwen(
    *,
    prompt: str,
    craft_question: str = "",
    system_prompt: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
    timeout_sec: float = 55.0,
    probe_timeout_sec: float = 5.0,
    env: Optional[Mapping[str, str]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_call_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    _ = (craft_question, mcp_call_fn)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)

    eff_probe_timeout = min(5.0, max(0.25, float(probe_timeout_sec or 5.0)))
    warm = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=eff_probe_timeout) if qwen_client_fn is None else {
        "endpoint_url": "http://127.0.0.1:8000/v1",
        "bearer_token": "EMPTY",
        "model_alias": "qwen3.8-27b",
        "gpu_tier": "A100",
    }
    if warm is None:
        raise FilmsError(
            "WARM_QWEN_UNAVAILABLE",
            "No warm Colab `qwen3.8-27b` GPU endpoint is currently online. "
            "Use the default local `agy-local` compiler (zero Colab GPU) or start a warm Colab serving session first.",
            status_code=503,
            details={"suggested_backend": "agy-local"},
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
                "content": str(system_prompt or MINIMAX_H3_REF2VA_SYSTEM_PROMPT),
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
            from curation.api_client import ColabClient

            client = ColabClient(
                base_url=endpoint_url,
                api_key=str(warm.get("bearer_token") or "EMPTY"),
                timeout=max(5, int(round(float(timeout_sec or 55.0)))),
                max_retries=1,
            )
            resp = client.chat_completion(
                messages=messages,
                role_or_model=str(warm.get("model_alias") or "qwen3.8-27b"),
                temperature=0.2,
                max_tokens=3072,
                enable_thinking=False,
            )
            content = ""
            if isinstance(resp, dict):
                choices = resp.get("choices") or []
                content = str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""
            else:
                choices = getattr(resp, "choices", None) or []
                if choices:
                    msg = getattr(choices[0], "message", None)
                    content = str(getattr(msg, "content", "") or "")
            payload = _extract_json_object_from_text(content)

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
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a `1..24` clip episode draft (`3..8` default for Seed Bank Montage) for any valid channel:
      - `level2_enabled=False`: Verbatim pass-through (`< 200 ms`, `0` agy/LLM calls).
      - `backend="agy-local"` (default): Preflights plain local headless `agy` (zero MCP dependencies)
        and invokes headless `agy` with `MINIMAX_H3_REF2VA_SYSTEM_PROMPT`.
      - `backend="qwen3.8-27b"` (optional): Warm-only Colab GPU path with Spec 880 lease protection.
    """
    level2_enabled = bool(request.get("level2_enabled", True))
    if not level2_enabled:
        return compile_verbatim_episode(request, channel_manifest=channel_manifest, env=env)

    cid = validate_channel_id(str(request.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    backend = str(request.get("backend") or "agy-local").strip().lower()
    if backend not in COMPILER_BACKENDS:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler backend '{backend}'. Choose one of: {', '.join(COMPILER_BACKENDS)}.",
        )

    try:
        clip_count = int(request.get("clip_count") or DEFAULT_EPISODE_CLIPS)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}.",
        ) from exc
    if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
        )

    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    voices = _normalize_voice_inputs(request.get("voices") or [])
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    raw_rp = request.get("render_profile")
    req_style_id = str(request.get("style_id") or "").strip() or None
    auto_profile = bool(request.get("auto_profile", False)) or (
        isinstance(raw_rp, str) and raw_rp.strip().lower() == "auto"
    )
    if raw_rp is None and req_style_id and req_style_id.lower() != "photorealistic":
        auto_profile = True

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    prefs = get_channel_preferences(cid, env=env)
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    eff_manifest["dialogue_mode"] = dialogue_mode
    eff_manifest["music_mode"] = music_mode
    eff_manifest["episode_mode"] = episode_mode

    raw_clip_seeds = request.get("clip_seeds")
    explicit_multi = request.get("multi_scenario")
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        multi_scenario = True
    elif explicit_multi is not None:
        multi_scenario = bool(explicit_multi)
    elif episode_mode == "continuous_narrative":
        multi_scenario = False
    else:
        multi_scenario = not bool(premise)

    fast_cuts = bool(request.get("fast_cuts", False)) or multi_scenario
    pre_clip_seeds: Optional[List[Dict[str, Any]]] = None
    if isinstance(raw_clip_seeds, list) and len(raw_clip_seeds) > 0:
        pre_clip_seeds = [
            dict(s) if isinstance(s, Mapping) else {"id": f"seed_{i + 1}", "text": str(s)}
            for i, s in enumerate(raw_clip_seeds)
        ]

    # Pre-assign per-clip visual & voice refs BEFORE Stage 0 so Stage 0 knows exact
    # `<Subject 1..K>` slot counts and whether any clip is `Set`-locked (`location_locked_by_set_ref`).
    clip_refs_plan = _preassign_clip_references(
        clip_count=clip_count,
        clip_seeds=pre_clip_seeds,
        premise=premise,
        subjects=subjects,
        items=items,
        sets=sets,
    )
    clip_voices_plan = _preassign_clip_voice_references(
        clip_count=clip_count,
        clip_seeds=pre_clip_seeds,
        premise=premise,
        voices=voices,
        clip_refs_plan=clip_refs_plan,
    )
    if any(bool(cv) for cv in clip_voices_plan) and dialogue_mode == "non_verbal_only":
        dialogue_mode = "dialogue_allowed"
        eff_manifest["dialogue_mode"] = dialogue_mode

    # -----------------------------------------------------------------------
    # Order A Upstream Pipeline: Stage 0 -> Stage 1 (Action) -> Stage 2 (Location)
    # -----------------------------------------------------------------------
    from platodoom.channel_writers import (
        combine_action_and_location,
        run_stage0_draw,
        run_stage1_action_writer,
        run_stage2_location_writer,
    )

    rng_seed_val = request.get("rng_seed")
    rng = random.Random(int(rng_seed_val)) if rng_seed_val is not None else None
    repo_dir = request.get("repo_dir")
    genai_client_fn = request.get("genai_client_fn") if callable(request.get("genai_client_fn")) else None
    req_config = request.get("config") if isinstance(request.get("config"), Mapping) else None

    stage0 = run_stage0_draw(
        channel_id=cid,
        channel_manifest=eff_manifest,
        preferences=prefs,
        clip_count=clip_count,
        render_profile_req=raw_rp,
        auto_profile=auto_profile,
        requested_style_id=req_style_id,
        same_style_per_episode=bool(request.get("same_style_per_episode", False)),
        camera_styles_bank=eff_manifest.get("camera_styles"),
        requested_camera_style_id=request.get("camera_style_id"),
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        dialogue_mode=dialogue_mode,
        env=env,
        repo_dir=repo_dir,
        rng=rng,
    )
    render_profile = stage0["render_profile"]
    clip_styles = stage0["clip_styles"]
    clip_camera_styles = stage0["clip_camera_styles"]

    req_action_source = str(request.get("action_source") or "").strip().lower() or None
    req_seed_id = str(request.get("seed_id") or "").strip() or None
    req_location_source = str(request.get("location_source") or "").strip().lower() or None
    req_location_id = str(request.get("location_id") or "").strip() or None
    update_history = bool(request.get("update_history", True))

    seed_bank = (
        eff_manifest["seed_bank"]
        if isinstance(eff_manifest.get("seed_bank"), list)
        else (prefs.get("seed_bank") if isinstance(prefs.get("seed_bank"), list) else [])
    )
    locations_bank = (
        eff_manifest["locations"]
        if isinstance(eff_manifest.get("locations"), list)
        else (
            prefs["locations"]
            if isinstance(prefs.get("locations"), list)
            else (_channels.get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
    )

    explicit_scenarios: List[Any] = []
    if pre_clip_seeds:
        explicit_scenarios = list(pre_clip_seeds)
        eff_action_source = "explicit"
    elif premise and req_action_source is None and req_seed_id is None:
        explicit_scenarios = [premise for _ in range(clip_count)]
        eff_action_source = "explicit"
    else:
        eff_action_source = req_action_source or ("seed_bank" if req_seed_id else str(prefs.get("action_source") or "writer"))

    stage1_res = run_stage1_action_writer(
        stage0=stage0,
        clip_count=clip_count,
        action_source=eff_action_source,
        seed_id=req_seed_id,
        explicit_scenarios=explicit_scenarios,
        seed_bank=seed_bank,
        dialogue_mode=dialogue_mode,
        backend=backend,
        timeout_sec=request.get("writer_timeout_sec"),
        env=env,
        config=req_config,
        agy_runner_fn=agy_runner_fn,
        qwen_client_fn=qwen_client_fn,
        genai_client_fn=genai_client_fn,
        rng=rng,
    )

    if eff_action_source == "explicit":
        eff_location_source = req_location_source or (
            "location_bank" if req_location_id else "bypass"
        )
    else:
        eff_location_source = req_location_source or (
            "location_bank" if req_location_id else str(prefs.get("location_source") or "writer")
        )
    stage2_res = run_stage2_location_writer(
        stage0=stage0,
        stage1_result=stage1_res,
        clip_count=clip_count,
        location_source=eff_location_source,
        location_id=req_location_id,
        locations_bank=locations_bank,
        backend=backend,
        timeout_sec=request.get("writer_timeout_sec"),
        env=env,
        config=req_config,
        agy_runner_fn=agy_runner_fn,
        qwen_client_fn=qwen_client_fn,
        genai_client_fn=genai_client_fn,
        rng=rng,
    )

    stage1_by_idx = {int(c["clip_index"]): c for c in (stage1_res.get("clips") or [])}
    stage2_by_idx = {int(c["clip_index"]): c for c in (stage2_res.get("clips") or [])}
    action_latency_ms = round(float(stage1_res.get("latency_ms") or 0.0), 2)
    location_latency_ms = round(float(stage2_res.get("latency_ms") or 0.0), 2)
    writer_retries = int(stage1_res.get("retries") or 0) + int(stage2_res.get("retries") or 0)

    clip_seeds: List[Dict[str, Any]] = []
    clip_provenance: List[Dict[str, Any]] = []
    for idx in range(1, clip_count + 1):
        s1 = stage1_by_idx[idx]
        s2 = stage2_by_idx[idx]
        combined_scenario = combine_action_and_location(
            str(s1.get("action_text") or ""),
            str(s2.get("location_text") or ""),
            location_locked_by_set_ref=bool(s2.get("location_locked_by_set_ref", False)),
        )
        clip_seeds.append(
            {
                "id": str(s1.get("source_seed_id") or s1.get("action_tag") or f"clip_{idx}"),
                "text": combined_scenario,
            }
        )
        clip_provenance.append(
            {
                "action_source": str(s1.get("action_source") or eff_action_source),
                "source_seed_id": s1.get("source_seed_id"),
                "action_tag": str(s1.get("action_tag") or ""),
                "location_source": str(s2.get("location_source") or eff_location_source),
                "source_location_id": s2.get("source_location_id"),
                "location_tag": str(s2.get("location_tag") or ""),
                "location_locked_by_set_ref": bool(s2.get("location_locked_by_set_ref", False)),
                "resolved_render_profile": str(render_profile.get("profile_id") or ""),
                "writer_backend": backend,
                "action_writer_latency_ms": action_latency_ms,
                "location_writer_latency_ms": location_latency_ms,
            }
        )

    if clip_seeds:
        full_joined = " | ".join(
            f"[{i + 1}] {s.get('id', f'clip_{i + 1}')}: {str(s.get('text', '')).strip()}"
            for i, s in enumerate(clip_seeds)
        )
        if not premise or explicit_multi is True:
            premise = full_joined

    clip_frame_targets = [
        FAST_MONTAGE_NUM_FRAMES[(i - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES
        for i in range(1, clip_count + 1)
    ]

    prompt_text = _build_episode_compiler_prompt(
        channel_manifest=eff_manifest,
        clip_count=clip_count,
        premise=premise,
        subjects=subjects,
        sets=sets,
        items=items,
        voices=voices,
        render_profile=render_profile,
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_frame_targets=clip_frame_targets,
        fast_cuts=fast_cuts,
        include_system_prompt=(backend == "agy-local"),
    )

    if backend == "agy-local":
        if agy_runner_fn is not None:
            t0 = time.perf_counter()
            raw_out = agy_runner_fn(
                prompt=prompt_text,
                schema=EPISODE_COMPILE_JSON_SCHEMA,
                timeout_sec=FULL_COMPILE_TIMEOUT_SEC,
                mode="compile",
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raw_payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
        else:
            agy_bin = _resolve_agy_binary(env)
            if not agy_bin:
                raise FilmsError(
                    "AGY_UNAVAILABLE",
                    "Headless `agy` binary is not installed or not found on PATH.",
                    status_code=503,
                )
            raw_payload, elapsed_ms = _invoke_headless_agy(
                prompt_text,
                schema=EPISODE_COMPILE_JSON_SCHEMA,
                timeout_sec=FULL_COMPILE_TIMEOUT_SEC,
                env=env,
                agy_bin=agy_bin,
            )
    elif backend == "gemini":
        from platodoom.gemini_compiler import invoke_gemini_structured_json

        raw_payload, elapsed_ms = invoke_gemini_structured_json(
            system_prompt=MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
            user_prompt=prompt_text,
            response_schema=EPISODE_COMPILE_JSON_SCHEMA,
            timeout_sec=min(45.0, float(request.get("timeout_sec") or 45.0)),
            config=req_config,
            env=env,
            genai_client_fn=genai_client_fn,
        )
    else:
        raw_payload, elapsed_ms = _compile_via_warm_qwen(
            prompt=prompt_text,
            craft_question="",
            env=env,
            qwen_client_fn=qwen_client_fn,
            mcp_call_fn=mcp_probe_fn,
        )

    extra_telemetry: Dict[str, Any] = {
        "writer_backend": backend,
        "action_writer_latency_ms": action_latency_ms,
        "location_writer_latency_ms": location_latency_ms,
        "resolved_render_profile": str(render_profile.get("profile_id") or ""),
        "style_ids": [str(st.get("id") or "") for st in clip_styles if isinstance(st, Mapping)],
        "history_corrupt_warning": stage0.get("history_corrupt_warning"),
        "writer_retries": writer_retries,
    }
    req_aspect = request.get("aspect_ratio") or eff_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    validated_manifest = _validate_and_hydrate_compiled_clips(
        raw_payload,
        subjects=[{k: v for k, v in s.items() if k != "local_path"} for s in subjects],
        sets=[{k: v for k, v in s.items() if k != "local_path"} for s in sets],
        items=[{k: v for k, v in it.items() if k not in ("local_path", "selected")} for it in items],
        voices=[{k: v for k, v in v.items() if k not in ("local_path", "selected")} for v in voices],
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
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_styles=clip_styles,
        clip_provenance=clip_provenance,
        extra_telemetry=extra_telemetry,
    )

    # Post-Stage-3 Atomic Rolling History Commit (ONLY after Stage 3 validation succeeds!)
    if update_history:
        now_iso = _utc_now_iso()
        action_entries: List[Dict[str, Any]] = []
        location_entries: List[Dict[str, Any]] = []
        for idx in range(1, clip_count + 1):
            s1 = stage1_by_idx[idx]
            s2 = stage2_by_idx[idx]
            if str(s1.get("action_source") or "") in ("writer", "seed_bank"):
                action_entries.append(
                    {
                        "summary": str(s1.get("action_text") or "")[:450],
                        "action_tag": str(s1.get("action_tag") or ""),
                        "props_used": list(s1.get("props_used") or []),
                        "source": str(s1.get("action_source") or "writer"),
                        "seed_id": s1.get("source_seed_id"),
                        "created_at": now_iso,
                    }
                )
            if not bool(s2.get("location_locked_by_set_ref", False)) and str(s2.get("location_source") or "") in ("writer", "location_bank"):
                location_entries.append(
                    {
                        "summary": str(s2.get("location_text") or "")[:350],
                        "location_tag": str(s2.get("location_tag") or ""),
                        "source": str(s2.get("location_source") or "writer"),
                        "location_id": s2.get("source_location_id"),
                        "created_at": now_iso,
                    }
                )
        if action_entries or location_entries:
            _channels.append_channel_rolling_history(
                cid,
                action_entries=action_entries,
                location_entries=location_entries,
                env=env,
            )

    return validated_manifest


def reroll_single_clip(
    request: Mapping[str, Any],
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Re-rolls ONLY `clip_index` (`1..N`) inside an existing draft episode manifest,
    preserving all other clips (`1..k-1`, `k+1..N`) byte-for-byte intact and recording
    the re-roll in `compiler_telemetry.reroll_history`.
    """
    raw_draft = request.get("draft") or request.get("episode")
    if not isinstance(raw_draft, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "Re-roll requires an existing 'draft' episode manifest.")

    validated_draft = validate_episode_manifest(raw_draft, strict_profile=True)
    clip_count = int(validated_draft["clip_count"])
    try:
        target_idx = int(request.get("clip_index") or request.get("target_clip_index") or 0)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError("CLIP_LIMIT_EXCEEDED", "clip_index must be an integer within 1..N.") from exc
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
    voices = _normalize_voice_inputs(
        request.get("voices") or (validated_draft.get("assets") or {}).get("voices") or []
    )
    instruction = str(request.get("instruction") or "").strip()
    level2_enabled = bool(request.get("level2_enabled", (validated_draft.get("compiler_telemetry") or {}).get("level2_enabled", True)))
    backend = str(request.get("backend") or (validated_draft.get("compiler_telemetry") or {}).get("backend") or "agy-local").strip().lower()
    if backend == "verbatim":
        level2_enabled = False

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, validated_draft)

    updated_draft = copy.deepcopy(validated_draft)
    existing_clip = updated_draft["clips"][target_idx - 1]
    existing_clip_voices = list(existing_clip.get("voice_references") or [])
    if existing_clip_voices and dialogue_mode == "non_verbal_only":
        dialogue_mode = "dialogue_allowed"
    t0 = time.perf_counter()

    if not level2_enabled:
        new_seed = secrets.randbelow(2**31 - 1) + 1
        if new_seed == existing_clip["seed"]:
            new_seed = (new_seed % (2**31 - 2)) + 1
        raw_new_prompt = str(request.get("prompt") or existing_clip["prompt"]).strip()
        raw_req_frames = request.get("num_frames")
        c_frames = (
            snap_clip_num_frames(raw_req_frames, default=int(existing_clip.get("num_frames") or CLIP_NUM_FRAMES))
            if raw_req_frames is not None and not isinstance(raw_req_frames, bool)
            else snap_clip_num_frames(existing_clip.get("num_frames"), default=CLIP_NUM_FRAMES)
        )
        new_clip = copy.deepcopy(existing_clip)
        hydrated_prompt, soundscape_out, new_spoken, words, active_voices = _build_clip_ref2va_prompt(
            {
                "prompt": raw_new_prompt,
                "sfx_notes": request.get("sfx_notes") or existing_clip.get("sfx_notes") or "",
                "spoken_dialogue": request.get("spoken_dialogue") or existing_clip.get("spoken_dialogue") or "",
            },
            refs=new_clip["references"],
            voice_refs=existing_clip_voices,
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
            prune_unused_voices=False,
        )
        new_clip["prompt"] = hydrated_prompt
        new_clip["sfx_notes"] = soundscape_out
        new_clip["spoken_dialogue"] = new_spoken
        new_clip["spoken_word_count"] = words
        new_clip["voice_references"] = active_voices
        new_clip["num_frames"] = c_frames
        new_clip["duration_sec"] = clip_duration_for_frames(c_frames)
        new_clip["seed"] = new_seed
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        used_backend = "verbatim"
        new_terms: List[str] = []
    else:
        if backend not in COMPILER_BACKENDS:
            backend = "agy-local"
        eff_manifest["dialogue_mode"] = dialogue_mode
        eff_manifest["music_mode"] = music_mode
        eff_manifest["episode_mode"] = episode_mode
        raw_cam_bank = eff_manifest.get("camera_styles")
        if not isinstance(raw_cam_bank, list) or not raw_cam_bank:
            raw_cam_bank = get_default_knightcore_camera_styles()
        prev_cam_id = str(existing_clip.get("camera_style_id") or "").strip()
        drawn_reroll_cams = draw_distinct_camera_styles(
            raw_cam_bank or [],
            1,
            avoid_style_ids=[prev_cam_id] if prev_cam_id else (),
        )
        reroll_cam_style = drawn_reroll_cams[0] if drawn_reroll_cams else None
        reroll_prompt = _build_reroll_compiler_prompt(
            channel_manifest=eff_manifest,
            draft=validated_draft,
            target_clip_index=target_idx,
            instruction=instruction,
            subjects=subjects,
            sets=sets,
            items=items,
            voices=voices,
            render_profile=render_profile,
            clip_camera_style=reroll_cam_style,
            include_system_prompt=(backend == "agy-local"),
        )
        if backend == "agy-local":
            if agy_runner_fn is not None:
                raw_out = agy_runner_fn(
                    prompt=reroll_prompt,
                    schema=CLIP_REROLL_JSON_SCHEMA,
                    timeout_sec=CLIP_REROLL_TIMEOUT_SEC,
                    mode="reroll",
                    clip_index=target_idx,
                )
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                raw_payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
            else:
                agy_bin = _resolve_agy_binary(env)
                if not agy_bin:
                    raise FilmsError(
                        "AGY_UNAVAILABLE",
                        "Headless `agy` binary is not installed or not found on PATH.",
                        status_code=503,
                    )
                raw_payload, elapsed_ms = _invoke_headless_agy(
                    reroll_prompt,
                    schema=CLIP_REROLL_JSON_SCHEMA,
                    timeout_sec=CLIP_REROLL_TIMEOUT_SEC,
                    env=env,
                    agy_bin=agy_bin,
                )
        elif backend == "gemini":
            from platodoom.gemini_compiler import invoke_gemini_structured_json

            raw_payload, elapsed_ms = invoke_gemini_structured_json(
                system_prompt=MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
                user_prompt=reroll_prompt,
                response_schema=CLIP_REROLL_JSON_SCHEMA,
                timeout_sec=min(45.0, float(request.get("timeout_sec") or 45.0)),
                env=env,
                genai_client_fn=request.get("genai_client_fn") if callable(request.get("genai_client_fn")) else None,
            )
        else:
            raw_payload, elapsed_ms = _compile_via_warm_qwen(
                prompt=reroll_prompt,
                craft_question="",
                env=env,
                qwen_client_fn=qwen_client_fn,
                mcp_call_fn=mcp_probe_fn,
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

        refs = (
            _assign_clip_references(
                rc,
                clip_index=target_idx,
                subjects=subjects,
                sets=sets,
                items=items,
                premise_text=str(validated_draft.get("premise") or ""),
            )
            if (rc.get("subject_labels") or rc.get("item_ids") or rc.get("asset_ids") or rc.get("set_ids") or rc.get("references"))
            else copy.deepcopy(existing_clip["references"])
        )
        planned_reroll_voices = (
            list(rc.get("voice_references") or [])
            if isinstance(rc.get("voice_references"), list)
            else copy.deepcopy(existing_clip_voices)
        )
        existing_style_spec = (
            {
                "id": existing_clip.get("style_id"),
                "label": existing_clip.get("style_label"),
                "style_opening": existing_clip.get("style_opening"),
                "person_retention_marker": existing_clip.get("person_retention_marker") or "fully_preserved",
            }
            if (existing_clip.get("style_opening") or existing_clip.get("style_id"))
            else None
        )
        hydrated_prompt, soundscape_out, spoken, words, active_voices = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=planned_reroll_voices,
            subjects=subjects,
            items=items,
            sets=sets,
            render_profile=render_profile,
            dialogue_mode=dialogue_mode,
            music_mode=music_mode,
            prune_unused_voices=True,
            style_spec=existing_style_spec,
        )

        new_seed = secrets.randbelow(2**31 - 1) + 1
        if new_seed == existing_clip["seed"]:
            new_seed = (new_seed % (2**31 - 2)) + 1

        existing_frames = snap_clip_num_frames(existing_clip.get("num_frames"), default=CLIP_NUM_FRAMES)
        raw_reroll_frames = rc.get("num_frames") if rc.get("num_frames") is not None else request.get("num_frames")
        c_frames = (
            snap_clip_num_frames(raw_reroll_frames, default=existing_frames)
            if raw_reroll_frames is not None and not isinstance(raw_reroll_frames, bool)
            else existing_frames
        )
        c_dur = clip_duration_for_frames(c_frames)

        new_clip = {
            "clip_index": target_idx,
            "beat_role": str(rc.get("beat_role") or existing_clip["beat_role"]).strip(),
            "shot_scale": str(rc.get("shot_scale") or existing_clip.get("shot_scale") or "").strip(),
            "camera_motion": str(rc.get("camera_motion") or existing_clip.get("camera_motion") or "").strip(),
            "sfx_notes": soundscape_out,
            "craft_lookup_terms": new_terms,
            "duration_sec": c_dur,
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "seed": new_seed,
            "prompt": hydrated_prompt,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": active_voices,
        }
        for pk in (
            "style_id",
            "style_label",
            "style_opening",
            "person_retention_marker",
            "action_source",
            "source_seed_id",
            "action_tag",
            "location_source",
            "source_location_id",
            "location_tag",
            "location_locked_by_set_ref",
            "resolved_render_profile",
            "writer_backend",
            "action_writer_latency_ms",
            "location_writer_latency_ms",
        ):
            if pk in existing_clip:
                new_clip[pk] = existing_clip[pk]
        if reroll_cam_style:
            new_clip["camera_style_id"] = str(reroll_cam_style.get("id") or "")
            new_clip["camera_style_label"] = str(reroll_cam_style.get("label") or "")
        used_backend = backend

    # Replace ONLY clips[target_idx - 1], preserving every other clip verbatim!
    updated_draft["clips"][target_idx - 1] = new_clip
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

    final_draft = validate_episode_manifest(updated_draft, strict_profile=True)
    return {
        "ok": True,
        "clip_index": target_idx,
        "clip": final_draft["clips"][target_idx - 1],
        "draft": final_draft,
        "latency_ms": elapsed_ms,
        "backend": used_backend,
    }


# ---------------------------------------------------------------------------
# Seed-Bank-Free Custom Clip Builder: Independent Single-Clip Compiler (Spec 003)
# ---------------------------------------------------------------------------
def reindex_custom_clips(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deterministically renumbers `clip_index = 1..len(clips)` after delete or reorder
    while keeping each clip's internal `<Subject 1..K>`, `references`, `voice_references`,
    `num_frames`, `prompt`, `seed`, and `situation` intact.
    """
    out: List[Dict[str, Any]] = []
    for new_idx, raw_clip in enumerate(clips or [], start=1):
        if not isinstance(raw_clip, Mapping):
            continue
        clip_copy = copy.deepcopy(dict(raw_clip))
        clip_copy["clip_index"] = new_idx
        if not str(clip_copy.get("beat_role") or "").strip() or re.fullmatch(r"clip_\d+", str(clip_copy.get("beat_role") or "").strip()):
            clip_copy["beat_role"] = f"clip_{new_idx}"
        out.append(clip_copy)
    return out


def _normalize_single_clip_visual_references(
    visual_references: Sequence[Mapping[str, Any]],
    *,
    channel_id: str,
) -> List[Dict[str, Any]]:
    """
    Binds `1..9` operator-selected visual references strictly in exact selection order
    to `<Subject 1..K>` (`picture_slot = 1..K`) with canonical GCS coordinates.
    """
    norm_refs: List[Dict[str, Any]] = []
    person_ord = 0
    item_ord = 0
    set_ord = 0
    for slot_idx, raw_ref in enumerate(visual_references or [], start=1):
        if not isinstance(raw_ref, Mapping):
            raise FilmsValidationError("INVALID_REFERENCE", f"Visual reference #{slot_idx} must be a JSON object.", status_code=400)
        raw_kind = str(raw_ref.get("kind") or "").strip().lower()
        raw_cat = str(raw_ref.get("category") or "").strip().lower()
        raw_sub = str(raw_ref.get("asset_subfolder") or raw_ref.get("subfolder") or "").strip().lower()
        obj_hint = str(raw_ref.get("object_path") or raw_ref.get("drive_rel_path") or "").lower()

        if raw_kind in ("weapon", "prop", "vehicle") or raw_cat == "assets" or raw_sub in VALID_ASSET_SUBFOLDERS or "/assets/" in obj_hint or obj_hint.startswith("refs/assets/"):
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
            entry: Dict[str, Any] = {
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
        elif raw_kind == "set" or raw_cat == "sets" or "/sets/" in obj_hint:
            set_ord += 1
            coords = _extract_canonical_ref_coords(
                raw_ref,
                default_gcs_prefix=f"channels/{channel_id}/sets",
                default_drive_rel_prefix=f"PLATODOOM_FILMS/channels/{channel_id}/sets",
            )
            entry = {
                "picture_slot": slot_idx,
                "kind": "set",
                "category": "sets",
                "set_id": str(raw_ref.get("set_id") or f"set_{set_ord}"),
                "label": str(raw_ref.get("label") or f"Set {set_ord}"),
                "size_bytes": int(raw_ref.get("size_bytes") or 0),
                **coords,
            }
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
        if not entry["id"] and not entry["name"]:
            raise FilmsValidationError(
                "MISSING_ASSET",
                f"Visual reference #{slot_idx} is missing object_path/id and filename.",
                status_code=400,
            )
        norm_refs.append(entry)
    return norm_refs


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
    dialogue_mode: str = "non_verbal_only",
    music_mode: str = "external_bed_only",
    aesthetic_vibe: Optional[str] = None,
    clip_index: int = 1,
    seed: Optional[int] = None,
    compiler_backend: str = "agy-local",
    timeout_sec: float = 55.0,
    repo_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    config: Optional[Mapping[str, Any]] = None,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    action_source: Optional[str] = None,
    seed_id: Optional[str] = None,
    location_source: Optional[str] = None,
    location_id: Optional[str] = None,
    style_id: Optional[str] = None,
    auto_profile: bool = False,
    update_history: bool = True,
    rng: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Compiles a single completely independent clip for the Custom Clip Builder or headless
    single-clip jobs:
      - Enforces MiniMax-H3 caps via `validate_clip_reference_caps` (`1..9` visual, `0..3` voice <= 15s, <= 12 total).
      - Binds visual refs in exact selection order to `<Subject 1..K>` and voice refs to `<Audio 1..M>`.
      - Supports Order A (`Stage 0 -> Stage 1 Action Writer -> Stage 2 Location Writer -> Stage 3 Ref2VA`)
        when `action_source in ("writer", "seed_bank")` or `seed_id` is supplied, while preserving
        operator-authored `situation` / `verbatim` text untouched when no writer is requested.
    """
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    cid = validate_channel_id(channel_id)

    # 1. Hard MiniMax-H3 Reference Caps Gate (HTTP 400 on overflow/missing)
    validate_clip_reference_caps(visual_references, voice_references)

    situation_text = str(situation or "").strip()
    raw_prompt_text = str(raw_prompt or "").strip()
    req_action_source = str(action_source or "").strip().lower() or None
    req_seed_id = str(seed_id or "").strip() or None
    req_location_source = str(location_source or "").strip().lower() or None
    req_location_id = str(location_id or "").strip() or None
    req_style_id = str(style_id or "").strip() or None
    has_writer_or_seed_action = (req_action_source in ("writer", "seed_bank")) or bool(req_seed_id)

    if verbatim:
        if not raw_prompt_text and not situation_text:
            raise FilmsValidationError(
                "EMPTY_CLIP_PROMPT",
                "Provide a raw clip prompt (or situation description) when Verbatim mode is enabled.",
                status_code=400,
            )
    else:
        if not situation_text and not raw_prompt_text and not has_writer_or_seed_action:
            raise FilmsValidationError(
                "EMPTY_SITUATION",
                "Describe this clip's situation in plain English before compiling (or switch to Verbatim mode).",
                status_code=400,
            )

    # 2. Deterministic Slot Binding in exact operator selection order
    bound_refs = _normalize_single_clip_visual_references(visual_references, channel_id=cid)
    bound_voices = (
        normalize_voice_references(voice_references, visual_references=bound_refs)
        if voice_references
        else []
    )

    eff_dialogue = str(dialogue_mode or "non_verbal_only").strip().lower()
    if eff_dialogue not in VALID_DIALOGUE_MODES:
        eff_dialogue = "non_verbal_only"
    if bound_voices and eff_dialogue == "non_verbal_only":
        eff_dialogue = "dialogue_allowed"

    eff_music = str(music_mode or "external_bed_only").strip().lower()
    if eff_music not in VALID_MUSIC_MODES:
        eff_music = "external_bed_only"

    c_frames = snap_clip_num_frames(num_frames, default=CLIP_NUM_FRAMES)
    c_dur = clip_duration_for_frames(c_frames)
    c_idx = max(1, min(MAX_EPISODE_CLIPS, int(clip_index or 1)))
    try:
        c_seed = int(seed) if seed is not None and str(seed).strip() != "" else (secrets.randbelow(2**31 - 1) + 1)
        if c_seed < 0:
            c_seed = secrets.randbelow(2**31 - 1) + 1
    except (TypeError, ValueError):
        c_seed = secrets.randbelow(2**31 - 1) + 1

    cam_bank = list(camera_styles_bank or [])
    if not cam_bank and isinstance(channel_manifest, Mapping) and isinstance(channel_manifest.get("camera_styles"), list):
        cam_bank = list(channel_manifest["camera_styles"])
    if not cam_bank:
        cam_bank = get_default_knightcore_camera_styles()

    subjects_only = [r for r in bound_refs if r.get("kind") == "person"]
    items_only = [r for r in bound_refs if r.get("kind") in ("prop", "weapon", "vehicle")]
    sets_only = [r for r in bound_refs if r.get("kind") == "set"]

    eff_auto_profile = bool(auto_profile) or (
        isinstance(render_profile, str) and render_profile.strip().lower() == "auto"
    )
    if render_profile is None and req_style_id and req_style_id.lower() != "photorealistic":
        eff_auto_profile = True

    prefs = get_channel_preferences(cid, config=config, env=eff_env)
    eff_ch_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=eff_env)
    )

    # 3. Fast Path: Verbatim Mode (<= 200 ms, 0 LLM calls)
    if verbatim:
        selected_style_verb: Optional[Dict[str, Any]] = None
        if req_style_id or eff_auto_profile:
            from platodoom.channel_writers import run_stage0_draw

            st0_verb = run_stage0_draw(
                channel_id=cid,
                channel_manifest=eff_ch_manifest,
                preferences=prefs,
                clip_count=1,
                render_profile_req=render_profile,
                auto_profile=eff_auto_profile,
                requested_style_id=req_style_id,
                camera_styles_bank=cam_bank,
                requested_camera_style_id=camera_style_id,
                clip_refs_plan=[bound_refs],
                clip_voices_plan=[bound_voices],
                dialogue_mode=eff_dialogue,
                env=eff_env,
                repo_dir=repo_dir,
                rng=rng,
            )
            resolved_rp = st0_verb["render_profile"]
            selected_style_verb = st0_verb["clip_styles"][0] if st0_verb.get("clip_styles") else None
            selected_cam = st0_verb["clip_camera_styles"][0] if st0_verb.get("clip_camera_styles") else None
        else:
            if isinstance(render_profile, Mapping):
                resolved_rp = resolve_render_profile(
                    profile_id=render_profile.get("profile_id") or render_profile.get("render_profile_id"),
                    workflow_mode=render_profile.get("workflow_mode"),
                    use_realism_lora=render_profile.get("use_realism_lora"),
                    realism_lora_strength=render_profile.get("realism_lora_strength"),
                    strict=True,
                )
            elif isinstance(render_profile, str) and render_profile.strip():
                resolved_rp = resolve_render_profile(render_profile.strip(), strict=True)
            else:
                resolved_rp = get_sticky_render_profile(cid, env=eff_env)
            selected_cam = None
            req_cam_id = str(camera_style_id or "").strip()
            if req_cam_id and req_cam_id.lower() != "auto":
                selected_cam = next((dict(c) for c in cam_bank if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id), None)
            if selected_cam is None and cam_bank:
                drawn = draw_distinct_camera_styles(cam_bank, 1, rng=rng)
                selected_cam = drawn[0] if drawn else None

        verbatim_body = raw_prompt_text or situation_text
        if not is_ref2va_prompt(verbatim_body):
            missing_tags = [
                f"<Subject {slot}>"
                for slot in range(1, len(bound_refs) + 1)
                if f"<Subject {slot}>" not in verbatim_body and f"<Picture {slot}>" not in verbatim_body
            ]
            if missing_tags:
                verbatim_body = f"{', '.join(missing_tags)}: {verbatim_body}"
            if not verbatim_body.lstrip().startswith("[Shot 1]"):
                verbatim_body = f"[Shot 1] {verbatim_body}"
        hydrated_prompt, soundscape_out, spoken, words, active_voices = _build_clip_ref2va_prompt(
            {
                "prompt": verbatim_body if is_ref2va_prompt(verbatim_body) else "",
                "detailed_description": "" if is_ref2va_prompt(verbatim_body) else verbatim_body,
                "summary": situation_text[:220] if situation_text else "",
                "overall_soundscape": "Natural ambient room tone and diegetic physical sounds matching the visible action.",
            },
            refs=bound_refs,
            voice_refs=bound_voices,
            subjects=subjects_only,
            items=items_only,
            sets=sets_only,
            render_profile=resolved_rp,
            dialogue_mode=eff_dialogue,
            music_mode=eff_music,
            prune_unused_voices=False,
            style_spec=selected_style_verb,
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
            "seed": c_seed,
            "prompt": hydrated_prompt,
            "situation": situation_text or raw_prompt_text,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": bound_refs,
            "voice_references": active_voices,
            "resolved_render_profile": str(resolved_rp.get("profile_id") or ""),
        }
        if selected_cam:
            clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
            clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
        if selected_style_verb:
            clip_dict["style_id"] = str(selected_style_verb.get("id") or "")
            clip_dict["style_label"] = str(selected_style_verb.get("label") or "")
            clip_dict["style_opening"] = str(selected_style_verb.get("style_opening") or "")
            clip_dict["person_retention_marker"] = str(selected_style_verb.get("person_retention_marker") or "fully_preserved")
        return {
            "ok": True,
            "clip": clip_dict,
            "render_profile": resolved_rp,
            "compile_ms": int(round(elapsed_ms)),
            "latency_ms": elapsed_ms,
            "compiler_backend": "verbatim",
            "verbatim": True,
            "compiler_telemetry": {
                "backend": "verbatim",
                "latency_ms": elapsed_ms,
                "verbatim": True,
                "level2_enabled": False,
                "resolved_render_profile": str(resolved_rp.get("profile_id") or ""),
            },
        }

    # 4. Non-Verbatim Mode: Stage 0 -> Optional Stage 1 & Stage 2 -> Untouched Stage 3 Ref2VA
    backend = str(compiler_backend or "agy-local").strip().lower()
    if backend not in COMPILER_BACKENDS:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler_backend '{backend}'. Choose one of: {', '.join(COMPILER_BACKENDS)}.",
            status_code=400,
        )

    from platodoom.channel_writers import (
        combine_action_and_location,
        run_stage0_draw,
        run_stage1_action_writer,
        run_stage2_location_writer,
    )

    stage0 = run_stage0_draw(
        channel_id=cid,
        channel_manifest=eff_ch_manifest,
        preferences=prefs,
        clip_count=1,
        render_profile_req=render_profile,
        auto_profile=eff_auto_profile,
        requested_style_id=req_style_id,
        camera_styles_bank=cam_bank,
        requested_camera_style_id=camera_style_id,
        clip_refs_plan=[bound_refs],
        clip_voices_plan=[bound_voices],
        dialogue_mode=eff_dialogue,
        env=eff_env,
        repo_dir=repo_dir,
        rng=rng,
    )
    resolved_rp = stage0["render_profile"]
    selected_style = stage0["clip_styles"][0] if stage0.get("clip_styles") else None
    selected_cam = stage0["clip_camera_styles"][0] if stage0.get("clip_camera_styles") else None

    seed_bank = (
        eff_ch_manifest["seed_bank"]
        if isinstance(eff_ch_manifest.get("seed_bank"), list)
        else (prefs.get("seed_bank") if isinstance(prefs.get("seed_bank"), list) else [])
    )
    locations_bank = (
        eff_ch_manifest["locations"]
        if isinstance(eff_ch_manifest.get("locations"), list)
        else (
            prefs["locations"]
            if isinstance(prefs.get("locations"), list)
            else (_channels.get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
    )

    operator_text = situation_text or raw_prompt_text
    if operator_text and not has_writer_or_seed_action:
        # Operator explicitly typed a scenario -> preserve verbatim (0 Stage 1 calls);
        # only invoke Stage 2 if caller explicitly asked for location_source/location_id.
        stage1_res = run_stage1_action_writer(
            stage0=stage0,
            clip_count=1,
            action_source="explicit",
            explicit_scenarios=[operator_text],
            seed_bank=seed_bank,
            dialogue_mode=eff_dialogue,
            backend=backend,
            env=eff_env,
            config=config,
            rng=rng,
        )
        eff_loc_source = req_location_source or ("location_bank" if req_location_id else "bypass")
        stage2_res = run_stage2_location_writer(
            stage0=stage0,
            stage1_result=stage1_res,
            clip_count=1,
            location_source=eff_loc_source,
            location_id=req_location_id,
            locations_bank=locations_bank,
            backend=backend,
            timeout_sec=min(40.0, float(timeout_sec or 40.0)) if backend == "gemini" else float(timeout_sec or 55.0),
            env=eff_env,
            config=config,
            agy_runner_fn=agy_runner_fn,
            qwen_client_fn=qwen_client_fn,
            genai_client_fn=genai_client_fn,
            rng=rng,
        )
    else:
        eff_act_source = req_action_source or ("seed_bank" if req_seed_id else "writer")
        stage1_res = run_stage1_action_writer(
            stage0=stage0,
            clip_count=1,
            action_source=eff_act_source,
            seed_id=req_seed_id,
            seed_bank=seed_bank,
            dialogue_mode=eff_dialogue,
            backend=backend,
            timeout_sec=None,
            env=eff_env,
            config=config,
            agy_runner_fn=agy_runner_fn,
            qwen_client_fn=qwen_client_fn,
            genai_client_fn=genai_client_fn,
            rng=rng,
        )
        eff_loc_source = req_location_source or ("location_bank" if req_location_id else "writer")
        stage2_res = run_stage2_location_writer(
            stage0=stage0,
            stage1_result=stage1_res,
            clip_count=1,
            location_source=eff_loc_source,
            location_id=req_location_id,
            locations_bank=locations_bank,
            backend=backend,
            timeout_sec=None,
            env=eff_env,
            config=config,
            agy_runner_fn=agy_runner_fn,
            qwen_client_fn=qwen_client_fn,
            genai_client_fn=genai_client_fn,
            rng=rng,
        )

    s1_clip = stage1_res["clips"][0]
    s2_clip = stage2_res["clips"][0]
    action_latency_ms = round(float(stage1_res.get("latency_ms") or 0.0), 2)
    location_latency_ms = round(float(stage2_res.get("latency_ms") or 0.0), 2)
    writer_retries = int(stage1_res.get("retries") or 0) + int(stage2_res.get("retries") or 0)

    effective_scenario = combine_action_and_location(
        str(s1_clip.get("action_text") or ""),
        str(s2_clip.get("location_text") or ""),
        location_locked_by_set_ref=bool(s2_clip.get("location_locked_by_set_ref", False)),
    )

    eff_theatrics = (
        str(aesthetic_vibe).strip()
        if aesthetic_vibe is not None and str(aesthetic_vibe).strip()
        else str(stage0.get("theatrics_markdown") or _channels.load_channel_theatrics_markdown(cid, channel_manifest=eff_ch_manifest, repo_dir=repo_dir))
    )
    ref_lines = [_format_ref_slot_for_llm(slot_i, r) for slot_i, r in enumerate(bound_refs, start=1)]
    voice_block = _build_voice_reference_instructions(bound_voices) if bound_voices else ""
    cam_line = (
        f"- Camera Style: {selected_cam.get('text') or selected_cam.get('label')}"
        if selected_cam
        else "- Camera Style: Candid handheld view with clear action readability"
    )
    dialogue_rule = (
        "- Spoken Dialogue: ALLOWED. Use `<d>[Language] ...</d>` tags cleanly when characters speak."
        if eff_dialogue == "dialogue_allowed"
        else "- Spoken Dialogue: NONE (non-verbal physical action only; zero `<d>` tags)."
    )
    music_rule = (
        "- Music: Native in-scene music allowed if requested."
        if eff_music == "native_music_allowed"
        else "- Music: External bed only (keep non-diegetic music silent / N/A)."
    )

    user_prompt = (
        f"CHANNEL: {cid}\n"
        f"THEATRICS (`channels/{cid}/theatrics.md`):\n{eff_theatrics}\n\n"
        f"CLIP SPECIFICATION (INDEPENDENT SINGLE CLIP #{c_idx}):\n"
        f"- Target frames: {c_frames} ({c_dur}s @ {CLIP_FPS}fps)\n"
        f"{cam_line}\n"
        f"{dialogue_rule}\n"
        f"{music_rule}\n\n"
        "ATTACHED VISUAL REFERENCES (EXACT SLOT ORDER — USE EVERY TAG `<Subject 1..K>`):\n"
        + "\n".join(ref_lines)
        + (f"\n\n{voice_block}" if voice_block else "")
        + f"\n\nSITUATION FOR THIS CLIP:\n{effective_scenario}\n\n"
        "Return strict JSON matching the schema: "
        '{"clip": {"clip_index": '
        f"{c_idx}, \"num_frames\": {c_frames}, \"summary\": \"...\", "
        '"detailed_description": "[Shot 1] ...", "overall_soundscape": "..."}}.'
    )

    capped_timeout = min(55.0, max(10.0, float(timeout_sec or 55.0)))
    if backend == "agy-local":
        full_prompt = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT}\n\n{user_prompt}"
        if agy_runner_fn is not None:
            raw_out = agy_runner_fn(
                prompt=full_prompt,
                schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
                timeout_sec=capped_timeout,
                mode="single_clip",
                clip_index=c_idx,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raw_payload = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
        else:
            pf = check_plain_agy_preflight(env=eff_env)
            raw_payload, elapsed_ms = _invoke_headless_agy(
                full_prompt,
                schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
                timeout_sec=capped_timeout,
                env=eff_env,
                agy_bin=pf["agy_bin"],
            )
    elif backend == "gemini":
        from platodoom.gemini_compiler import invoke_gemini_structured_json

        raw_payload, elapsed_ms = invoke_gemini_structured_json(
            system_prompt=MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
            timeout_sec=min(45.0, float(timeout_sec or 45.0)),
            config=config,
            env=eff_env,
            genai_client_fn=genai_client_fn,
        )
    else:
        raw_payload, elapsed_ms = _compile_via_warm_qwen(
            prompt=user_prompt,
            env=eff_env,
            qwen_client_fn=qwen_client_fn,
        )

    rc = raw_payload.get("clip") if isinstance(raw_payload.get("clip"), Mapping) else raw_payload
    if not isinstance(rc, Mapping) or not str(rc.get("detailed_description") or rc.get("prompt") or "").strip():
        raise FilmsError(
            "AGY_MALFORMED_OUTPUT",
            "Single-clip compiler returned an empty or malformed clip object.",
            status_code=502,
        )

    hydrated_prompt, soundscape_out, spoken, words, active_voices = _build_clip_ref2va_prompt(
        rc,
        refs=bound_refs,
        voice_refs=bound_voices,
        subjects=subjects_only,
        items=items_only,
        sets=sets_only,
        render_profile=resolved_rp,
        dialogue_mode=eff_dialogue,
        music_mode=eff_music,
        prune_unused_voices=False,
        style_spec=selected_style,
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
        "seed": c_seed,
        "prompt": hydrated_prompt,
        "situation": effective_scenario,
        "spoken_dialogue": spoken,
        "spoken_word_count": words,
        "references": bound_refs,
        "voice_references": active_voices,
        "action_source": str(s1_clip.get("action_source") or ""),
        "source_seed_id": s1_clip.get("source_seed_id"),
        "action_tag": str(s1_clip.get("action_tag") or ""),
        "location_source": str(s2_clip.get("location_source") or ""),
        "source_location_id": s2_clip.get("source_location_id"),
        "location_tag": str(s2_clip.get("location_tag") or ""),
        "location_locked_by_set_ref": bool(s2_clip.get("location_locked_by_set_ref", False)),
        "resolved_render_profile": str(resolved_rp.get("profile_id") or ""),
        "writer_backend": backend,
        "action_writer_latency_ms": action_latency_ms,
        "location_writer_latency_ms": location_latency_ms,
    }
    if selected_cam:
        clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
        clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
    if selected_style:
        clip_dict["style_id"] = str(selected_style.get("id") or "")
        clip_dict["style_label"] = str(selected_style.get("label") or "")
        clip_dict["style_opening"] = str(selected_style.get("style_opening") or "")
        clip_dict["person_retention_marker"] = str(selected_style.get("person_retention_marker") or "fully_preserved")

    # Post-Stage-3 Atomic Rolling History Commit (ONLY after Stage 3 validation succeeds!)
    if update_history:
        now_iso = _utc_now_iso()
        act_entries: List[Dict[str, Any]] = []
        loc_entries: List[Dict[str, Any]] = []
        if str(s1_clip.get("action_source") or "") in ("writer", "seed_bank"):
            act_entries.append(
                {
                    "summary": str(s1_clip.get("action_text") or "")[:450],
                    "action_tag": str(s1_clip.get("action_tag") or ""),
                    "props_used": list(s1_clip.get("props_used") or []),
                    "source": str(s1_clip.get("action_source") or "writer"),
                    "seed_id": s1_clip.get("source_seed_id"),
                    "created_at": now_iso,
                }
            )
        if not bool(s2_clip.get("location_locked_by_set_ref", False)) and str(s2_clip.get("location_source") or "") in ("writer", "location_bank"):
            loc_entries.append(
                {
                    "summary": str(s2_clip.get("location_text") or "")[:350],
                    "location_tag": str(s2_clip.get("location_tag") or ""),
                    "source": str(s2_clip.get("location_source") or "writer"),
                    "location_id": s2_clip.get("source_location_id"),
                    "created_at": now_iso,
                }
            )
        if act_entries or loc_entries:
            _channels.append_channel_rolling_history(
                cid,
                action_entries=act_entries,
                location_entries=loc_entries,
                env=eff_env,
            )

    return {
        "ok": True,
        "clip": clip_dict,
        "render_profile": resolved_rp,
        "compile_ms": int(round(elapsed_ms)),
        "latency_ms": round(float(elapsed_ms), 2),
        "compiler_backend": backend,
        "verbatim": False,
        "compiler_telemetry": {
            "backend": backend,
            "writer_backend": backend,
            "latency_ms": round(float(elapsed_ms), 2),
            "action_writer_latency_ms": action_latency_ms,
            "location_writer_latency_ms": location_latency_ms,
            "resolved_render_profile": str(resolved_rp.get("profile_id") or ""),
            "style_ids": [str(selected_style.get("id") or "")] if selected_style else [],
            "history_corrupt_warning": stage0.get("history_corrupt_warning"),
            "writer_retries": writer_retries,
            "verbatim": False,
            "level2_enabled": True,
        },
    }
