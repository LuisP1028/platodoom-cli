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
    find_fabricated_anatomy_terms,
    find_fabricated_set_architecture_terms,
    find_negative_subtitle_phrasing,
    format_ref2va_prompt,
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
    resolve_aspect_ratio_dimensions,
    resolve_clip_continuation,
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
    validate_clip_voice_mode,
    validate_clip_voice_swap,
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
# Public Constants, Prompt-Refiner System Prompt & JSON Schemas
# ---------------------------------------------------------------------------
COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b", "gemini")
DEFAULT_AGY_COMPILER_MODEL: str = "gemini-4-neon-medium"
DEFAULT_AGY_COMPILER_EFFORT: str = "medium"
FULL_COMPILE_TIMEOUT_SEC: Optional[float] = None
CLIP_REROLL_TIMEOUT_SEC: Optional[float] = None

MINIMAX_H3_REF2VA_SYSTEM_PROMPT: str = """You are the MiniMax-H3 Ref2VA prompt author. Write all six official MiniMax-H3 Full-Reference Ref2VA sections in a single structured JSON response using positive-only plain English.

STRICT APPEARANCE-NEUTRALITY RULE (MANDATORY — ZERO FABRICATED HUMAN ANATOMY OR WARDROBE):
- Attached visual references (`<Picture 1..K>`, `<Subject 1..S>`) may depict animals, non-human creatures, cartoon mascots, robots, stylized figures, props, or humans. You DO NOT inspect reference pixels during compilation, so you MUST NEVER assume human species, gender, anatomy, or attire.
- NEVER invent or inject unrequested human-assumption terms (`the person`, `man`, `woman`, `hairstyle`, `hair`, `skin`, `skin rendering`, `clothing`, `outfit`, `wardrobe`, `arms`, `hands`, `index finger`, `fingers`, `eyebrows`, `brows`, `sneakers`) unless the operator explicitly wrote those exact terms in the clip's situation or premise.
- Refer strictly neutrally to `<Subject N>` as `the character depicted in <Picture K>` (or `the subject in <Picture K>`), citing their visual identity, silhouette, proportions, markings, and surface traits from `<Picture K>`.
- Preserve the operator's stated action verbatim in neutral terms without expanding verbs like "gesturing" or "pointing" into unrequested human limbs, hands, fingers, eyebrows, or clothing.

STRICT ENVIRONMENT / SET-NEUTRALITY RULE (MANDATORY — ZERO FABRICATED INDOOR ARCHITECTURE OVER ATTACHED SETS):
- Attached `set` references (`<Picture k>`, `<Subject s>`) may depict outdoor fields, meadows, flower gardens, beaches, streets, nature, or indoor locations. You DO NOT inspect reference pixels during compilation, so you MUST NEVER assume an indoor corridor or office interior from channel style adjectives.
- Whenever a `set` reference is attached, NEVER invent or inject unrequested indoor architecture terms (`backrooms`, `corridor`, `hallway`, `stairwell`, `fluorescent`, `fluorescent panels`, `fluorescent lighting`, `fluorescent ceiling`, `fluorescent hum`, `ceiling`, `dropped ceiling`, `ceiling tiles`, `office ceiling`, `sterile walls`, `windowless walls`, `sterile corridor`, `sterile hallway`, `sterile room`, `linoleum`, `drywall`) derived from channel style adjectives unless the operator explicitly authored those environment words in the clip's situation or premise.
- Refer strictly neutrally to `<Subject s>` as `the environment depicted in <Picture k>`, preserving its visible spatial layout, environmental elements, ground/sky/surface details, lighting, and scene-grounded soundscape.

Core Model Physics & Positive-Only Rule:
- MiniMax-H3 runs guidance-distilled at CFG = 1.0 with NO negative prompt branch. NEVER write negative or prohibitive wording (such as "no photorealism", "not live-action", "no realistic surfaces", or "without camera grain"). Describe the active visual medium positively through concrete geometry, surface materials, shading, lighting, textures, color palette, and animation cadence.
- Independent `<Picture 1..K>` vs `<Subject 1..S>` Numbering: Every attached visual image has its exact 1-based `<Picture k>` attachment ordinal (`1..K`). Normal visual references (`role = reference`) receive independent sequential `<Subject 1..S>` labels citing their source `<Picture k>` (their `<Subject s>` ordinal does NOT need to equal `k` when pinned keyframes precede or interleave with references). Pinned keyframes (`Start Frame`, `Middle Frame`, `End Frame`) stand alone as `<Picture k>` lines and MUST NEVER be wrapped in an artificial `<Subject>` label. Use `<Audio 1>` through `<Audio M>` strictly for attached legacy voice references (never in Voice-Swap or Precision-Override clips).
- Never place speaker IDs like `(S1)` inside `retention_analysis`.

Required JSON fields per clip:
1. `subject_definitions` (array of strings, 1 line per attached visual `<Picture 1..K>` and voice `<Audio 1..M>`):
   - Normal references (`role = reference`): state neutrally what each `<Subject s>` denotes, its role, and that it follows the visual identity, silhouette, proportions, markings, and surface traits depicted in `<Picture k>` (always cite both `<Subject s>` and `<Picture k>` on its line; never define a character, prop, weapon, vehicle, or style reference as a "location environment").
   - Pinned Keyframes (`Start Frame`, `Middle Frame`, `End Frame`): write a standalone line starting directly with `<Picture k>` (NO `<Subject>` wrapper):
     * Start Frame: `<Picture k> is the first frame of [Shot 1], showing ...`
     * Middle Frame: `<Picture k> is the keyframe of [Shot 1], showing ...`
     * End Frame: `<Picture k> is the last frame of [Shot N], showing ...`
   - Raw reference under a non-photorealistic style when set to `partially_preserved`: scope `<Subject s>` strictly to appearance-neutral identity anchors (recognizable silhouette, proportions, and primary color markings from `<Picture k>`) rather than inventing species-specific anatomy or garments.
   - Already-stylized upload matching the active target style: define `<Subject s>` as the stylized character or object from `<Picture k>`, preserving its appearance and existing stylized treatment.
   - Style Reference (`<Picture k>`): define `<Subject s>` strictly as the visual rendering treatment of `<Picture k>` (form language, shading, texture, and color palette only), explicitly noting that its depicted cast, objects, and layout are not target scene content.
   - Voice Reference (`<Audio j>`, ONLY when attached in legacy timbre mode): define `<Audio j>` as the voice-timbre reference bound to `<Subject s> (Sx)` or the off-screen narrator `(Sx)` and its spoken language.
2. `summary` (string):
   - Concise English overview of the main scene focus, participating `<Subject 1..S>` / pinned `<Picture k>` / `<Audio 1..M>` labels, and active visual style (explicitly linking visual treatment to `<Subject s>` if a Style Reference is attached). Do NOT write leading `[reference generation]`, `[video continuation]`, `[keyframe completion]`, or `[audio reference]` brackets or `r34l1sm` — the structural wrapper inserts those deterministically.
3. `retention_analysis` (array of strings, 1 line per defined `<Subject 1..S>`, standalone pinned `<Picture k>`, and `<Audio 1..M>`):
   - Normal reference lines: `<Subject s> (appears in [Shot 1]): <locked_marker> - <concise explanation>` (list actual `[Shot k]` scopes if multi-shot; always include `- <explanation>`; never include `(Sx)` speaker IDs).
   - Pinned keyframe lines: `<Picture k> ([Shot 1] first frame | [Shot 1] keyframe | [Shot N] last frame): <locked_marker> - <concise explanation>` (preserve standalone `<Picture k>` label; never wrap in `<Subject>`).
   - **LOCKED VISUAL MARKERS (NEVER CHANGE OR INVENT):** Each visual reference in the user prompt states its exact **LOCKED** official MiniMax-H3 retention marker (`fully_preserved`, `partially_preserved`, `attribute_transfer`, or `weak_reference`), resolved deterministically before your call. Copy that exact locked marker token verbatim and author aligned, strictly appearance-neutral `subject_definitions`, `summary`, `detailed_description`, and `- <concise explanation>` prose around it:
     * `fully_preserved`: depict the reference's visual identity, silhouette, proportions, markings, and surface traits faithfully as attached.
     * `partially_preserved`: keep specified identity/layout anchors and explain what transforms or adapts (e.g. surface shading, lighting, or visual medium) consistently in `detailed_description`.
     * `attribute_transfer`: scope `<Subject s>` to the transferred attributes/style/traits and apply them onto the target scene or specified target `<Subject m>` without copying unrelated cast/objects/layout.
     * `weak_reference`: treat `<Subject s>` strictly as loose mood, framing, aesthetic, or compositional inspiration.
   - Official audio marker for every `<Audio j>`: `<Audio j>: reference - <concise explanation>` (never `fully_copy`).
4. `style_opening` (string):
   - 1-2 concrete positive plain-English sentences establishing the active visual style (placed on its own dedicated line immediately above `[Shot 1]`). If a Style Reference `<Subject s>` is attached, explicitly bind the video's visual rendering treatment to `<Subject s>` alongside the medium description.
5. `detailed_description` (string):
   - Start directly with `[Shot 1]` (NO timestamp on `[Shot 1]`).
   - Multi-Shot Timed Cuts: Single continuous scenes and smooth Start -> End motion bridges default to `[Shot 1]` only. When the situation warrants distinct shots/angles/beats (especially on `10s` or `15s` clips), use strictly sequential `[Shot 2] At MM:SS.mmm, ...`, `[Shot 3] At MM:SS.mmm, ...` with strictly monotonically increasing timestamps: on unchained clips every cut stays within `[00:00.500, visible_duration_sec - 0.50s]`; on chained clips (`chain_from_previous = true`), `[Shot 1]` spans the hidden `00:00.000–00:01.625` (`39f`) overlap inherited from the preceding clip before progressing, and every cut `[Shot N] At MM:SS.mmm` (`N >= 2`) must lie within `[00:02.125, window_duration_sec - 0.50s]`.
   - Official Keyframe Anchors: Whenever a pinned keyframe is attached, explicitly include the official anchor phrase in `detailed_description`:
     * Start Frame `<Picture s>`: `the shot begins from <Picture s>` near the start of `[Shot 1]`. When a pinned `start_frame` `<Picture s>` is combined with character `<Subject m>` references, open `[Shot 1]` continuously inside `<Picture s>`'s exact environment, lighting, and palette, and bring characters closer via smooth physical movement or camera push-in inside `<Picture s>`'s world.
     * Middle Frame `<Picture m>`: `the shot's keyframe corresponds to <Picture m>` at the matching mid-clip beat.
     * End Frame `<Picture e>`: `the shot ends on <Picture e>` at the conclusion of the final shot.
   - Continuation Clips (`chain_from_previous = true`): Open `[Shot 1]` by continuing directly and seamlessly from the preceding clip's ending pose, camera framing, lighting, and location across the hidden `00:00.000–00:01.625` (`39f`) overlap before progressing into the new beat or destination.
   - Duration-Proportional Detail: Distribute concrete action, camera movement, staging, and lighting proportionally across the requested `5s`, `10s`, or `15s` timeline (target `~350-500` crisp English words for rich multi-beat `10s`/`15s` clips without padding). Honor the declared aspect ratio and dimensions.
6. `overall_soundscape` (string):
   - 1-4 sentences summarizing continuous environmental ambience and diegetic physical sounds grounded strictly in the visible on-screen scene location and medium (reflecting `<Picture k>` / set acoustics rather than unrequested photo-studio or `"studio-like space"` cues when character portraits are attached; never repeat spoken `<d>` dialogue here).
7. `non_diegetic_music` (string, optional):
   - `"N/A"` when external bed only is active; concrete instrumentation, tempo, and mood when native music is allowed.

Official MiniMax-H3 Dialogue Syntax Contract (apply strictly whenever Spoken Dialogue is ENABLED for a clip):
- Language Rule: Write all six rewrite sections in English. Preserve the original language ONLY for spoken dialogue/lyrics inside `<d>[Language] ...</d>` and for text visibly present in the scene.
- Sequential Global Speaker IDs: Assign stable sequential IDs `(S1)`, `(S2)`, `(S3)` strictly in the order of actual vocal events in the target video, ONLY to characters or voices that actually vocalize (never assign `(Sx)` to non-speaking characters; NEVER write `(Sx)` or compound `(S1,S2)` inside `retention_analysis`). When multiple numbered speakers speak or sing simultaneously, use a compound ID such as `(S1,S2)`.
- Referenced Subject Speakers: Whenever a referenced visual subject physically speaks, keep both labels as `<Subject N> (Sx)` (if that subject speaks off-screen, keep `<Subject N> (Sx)` and explicitly mark it as `off-screen`).
- Voice-Reference-Free Speakers (`0` `<Audio>` clips, OR Voice-Swap speakers, OR secondary speaking characters without an `<Audio>` clip): On that speaker's first vocal appearance, describe vocal delivery neutrally right outside `<d>` (pitch/timbre, tone, speaking pace, or cadence without assuming unrequested species or gender — e.g., `<Subject 2> (S2) says in a clear expressive voice with a playful tone and an easy conversational pace, <d>[English] ...</d>`). Never invent unattached `<Audio N>` tags.
- Voice-Reference-Bound Speakers (`<Audio 1..M>` attached in legacy timbre mode): In `subject_definitions`, reuse that speaker's global `(Sx)` (e.g., `<Audio 1> is the voice-timbre reference for <Subject 1> (S1), containing a spoken English vocal layer.`); in `retention_analysis`, use `<Audio j>: reference - ...` (never `fully_copy` or `partially_copy`); in `detailed_description`, cite `<Audio j>` when that bound speaker talks without carrying over the reference audio's original words.
- `<d>[Language] ...</d>` Hygiene: Place speaker ID, delivery, emotion, and physical action strictly OUTSIDE `<d>`. Inside `<d>...</d>`, place ONLY the `[Language]` bracket and exact spoken words ending with `.`, `?`, or `!` before `</d>` (preserve explicit user-supplied dialogue verbatim; use `[unclear]` only for unintelligible spans; omit emoji, repeated tildes, and decorative bullets).
- Lip-Closure & Off-Screen Voiceover Rules: Include a brief natural lip/mouth-closure cue after on-screen speech when followed by silent beats (e.g., closing their lips into a smile or returning to action). For off-screen voiceovers, use the exact official phrase `says in an off-screen voiceover:` followed immediately after `</d>` by stating that on-screen characters' lips remain closed (e.g., `while on-screen characters' lips remain closed`).
- Shot-Cut & Ending Continuity Markers: Use `<scenetrans>` at connecting points in both shots plus explicit continuity phrasing (`continues seamlessly across the cut`, `continues uninterrupted into the next shot`) ONLY when the same line crosses a shot cut; use `<cutoff>` when speech is truncated by the end of the clip.
- Section Isolation: Write spoken dialogue exclusively inside `<d>...</d>` in `detailed_description`; NEVER repeat dialogue or `<d>` tags inside `summary`, `overall_soundscape`, or `non_diegetic_music`.
"""

REF2VA_PROMPT_REFINER_SYSTEM_PROMPT: str = MINIMAX_H3_REF2VA_SYSTEM_PROMPT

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
    When `timeout_sec` is `None` or `<= 0`, passes `--print-timeout 0s` and waits for completion
    without an arbitrary wall-clock cutoff. Zero workspace files are modified.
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
    bounded_timeout: Optional[float] = None
    if timeout_sec is not None:
        parsed_timeout = float(timeout_sec)
        if parsed_timeout > 0.0:
            bounded_timeout = max(5.0, parsed_timeout)
    print_timeout_int = (
        max(5, int(bounded_timeout) - 3)
        if (bounded_timeout is not None and bounded_timeout > 10.0)
        else (max(5, int(bounded_timeout)) if bounded_timeout is not None else 0)
    )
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
            if subprocess_fn is not None:
                proc = subprocess_fn(
                    cmd,
                    cwd=tmp_dir,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=bounded_timeout,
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
                    out_str, err_str = popen_proc.communicate(timeout=bounded_timeout)
                except subprocess.TimeoutExpired:
                    _terminate_process_group(popen_proc)
                    raise
                except BaseException:
                    _terminate_process_group(popen_proc)
                    raise
                proc = subprocess.CompletedProcess(cmd, int(popen_proc.returncode or 0), out_str, err_str)
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            timeout_lbl = f"{bounded_timeout:.0f}s" if bounded_timeout is not None else "configured limit"
            raise FilmsError(
                "AGY_TIMEOUT",
                f"Headless `agy` prompt compilation timed out after {timeout_lbl} "
                "(retry or switch to Verbatim mode for instant editing).",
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
        "fully_preserved": "depict its appearance/features faithfully as attached",
        "partially_preserved": "keep specified identity/layout anchors while adapting or transforming secondary details consistently",
        "attribute_transfer": "transfer selected visual attributes/style/traits onto the target scene or specified target subject without copying unrelated cast/objects/layout",
        "weak_reference": "use strictly as broad mood, framing, aesthetic, or compositional inspiration",
    }[locked_marker]
    lock_clause = (
        f"[LOCKED retention_analysis marker: `{locked_marker}` ({pin_tag}) — DO NOT change or invent this marker token; "
        f"author subject_definitions, summary, detailed_description, and `- <explanation>` to {marker_guidance}]"
    )

    if frame_role == "start_frame":
        return (
            f"    - <Picture {slot}> [PINNED START FRAME — standalone `<Picture {slot}>` line in subject_definitions & "
            f"retention_analysis, NO `<Subject>` wrapper; anchor near start of `[Shot 1]` with "
            f"`the shot begins from <Picture {slot}>`] {lock_clause}"
        )
    if frame_role == "middle_frame":
        t_val = r.get("keyframe_time_sec")
        t_str = f" @ {float(t_val):.1f}s" if t_val is not None else ""
        return (
            f"    - <Picture {slot}> [PINNED MIDDLE FRAME{t_str} — standalone `<Picture {slot}>` line in subject_definitions & "
            f"retention_analysis, NO `<Subject>` wrapper; anchor at matching beat with "
            f"`the shot's keyframe corresponds to <Picture {slot}>`] {lock_clause}"
        )
    if frame_role == "end_frame":
        return (
            f"    - <Picture {slot}> [PINNED END FRAME — standalone `<Picture {slot}>` line in subject_definitions & "
            f"retention_analysis, NO `<Subject>` wrapper; anchor at final beat with "
            f"`the shot ends on <Picture {slot}>`] {lock_clause}"
        )

    s_ord = subject_slot if subject_slot is not None else slot

    if raw_k == "style" or raw_cat == "styles" or "/styles/" in obj_path or obj_path.startswith("refs/styles/"):
        if ret_info["is_manual_override"] and locked_marker != "attribute_transfer":
            return (
                f"    - <Subject {s_ord}> (bound to <Picture {slot}>): STYLE REFERENCE "
                f"{lock_clause}"
            )
        return (
            f"    - <Subject {s_ord}> (bound to <Picture {slot}>): STYLE REFERENCE ONLY "
            f"{lock_clause}"
        )

    is_stylized = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))
    prov_info = resolve_effective_clip_provenance(r, visual_style)

    if raw_k in ("weapon", "prop", "vehicle"):
        albl = str(r.get("asset_label") or r.get("label") or raw_k).strip()
        if not is_stylized:
            return f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {raw_k} ({albl}) {lock_clause}"
        if prov_info["provenance"] == "stylized":
            return (
                f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {raw_k} ({albl}) "
                f"[ALREADY STYLIZED matching target style] {lock_clause}"
            )
        return (
            f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {raw_k} ({albl}) "
            f"[RAW REAL-LIFE PHOTOGRAPH] {lock_clause}"
        )

    if raw_k == "set":
        set_neutral_tag = (
            f"set (location environment) [ENVIRONMENT-NEUTRAL — rely 100% on <Picture {slot}> pixels; "
            "the photo may be an outdoor open-air scene or an indoor space; NEVER fabricate unrequested "
            "corridors, hallways, backrooms, fluorescent panels/hum, ceilings, drywall, linoleum, or "
            "sterile walls unless explicitly written by the operator]"
        )
        if not is_stylized:
            return f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {set_neutral_tag} {lock_clause}"
        if prov_info["provenance"] == "stylized":
            return (
                f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {set_neutral_tag} "
                f"[ALREADY STYLIZED matching target style] {lock_clause}"
            )
        return (
            f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {set_neutral_tag} "
            f"[RAW PHOTOGRAPH ENVIRONMENT] {lock_clause}"
        )

    neutral_tag = (
        f"character/subject [APPEARANCE-NEUTRAL — rely 100% on <Picture {slot}> pixels; "
        "NEVER assume human species, gender, hair, skin, hands, fingers, eyebrows, or clothing]"
    )
    if not is_stylized:
        return f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {neutral_tag} {lock_clause}"
    if prov_info["provenance"] == "stylized":
        return (
            f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {neutral_tag} "
            f"[ALREADY STYLIZED matching target style] {lock_clause}"
        )
    return (
        f"    - <Subject {s_ord}> (bound to <Picture {slot}>): {neutral_tag} "
        f"[RAW REFERENCE IMAGE] {lock_clause}"
    )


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
        f"START-FRAME SCALE & IDENTITY CONTINUITY ({kf_tag} + {person_tags}):",
        f"- Open `[Shot 1]` strictly inside {kf_tag}'s exact environment, lighting, and color palette, maintaining continuous spatial presence inside {kf_tag}'s world throughout the opening (zero cutaways to plain or gridded white studio backdrops).",
        f"- Bind {person_tags} directly onto the characters appearing, stepping forward, or emerging within {kf_tag}'s physical space; bridge distant figures smoothly into closer framing via continuous character movement or a steady camera push-in inside {kf_tag}'s environment.",
        f"- Ground `overall_soundscape` strictly in {kf_tag}'s visible on-screen location acoustics, avoiding unrequested photo-studio or \"studio-like space\" cues even when ortho character portraits are attached.",
    ]
    if str(dialogue_mode or "").strip().lower() == "dialogue_allowed":
        lines.append(
            f"- Keep all spoken `<d>...</d>` exchanges unfolding directly inside {kf_tag}'s environment during or after the smooth visual approach or push-in toward {person_tags}."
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

    prev_prompt = str(previous_clip.get("prompt") or "").strip()
    prev_desc = ""
    prev_sound = str(previous_clip.get("sfx_notes") or "").strip()
    if prev_prompt and is_ref2va_prompt(prev_prompt):
        try:
            psec = parse_ref2va_sections(prev_prompt)
            prev_desc = psec.get("detailed_description", "").strip()
            prev_sound = psec.get("overall_soundscape", "").strip() or prev_sound
        except Exception:
            prev_desc = prev_prompt
    else:
        prev_desc = prev_prompt or str(previous_clip.get("situation") or "").strip()
    if len(prev_desc) > 1400:
        prev_desc = prev_desc[:1400].rstrip() + "..."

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
    if prev_desc:
        lines.append(f"- Preceding Clip Visual Action (`detailed_description`):\n{prev_desc}")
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
) -> str:
    """
    Unified MiniMax-H3 Official Dialogue Instruction Builder (FS-031 + FS-043 + FS-046):
      - Branch 0 (Highest Precedence): Precision Override (`dialogue_track.mode == 'voice_studio_locked'`)
      - Branch 0.5: Voice-Swap Default (`voice_mode == 'voice_swap'`, 0 `<Audio N>`, 0 artificial timestamps, 0 `r34l1sm`)
      - Branch 1: Legacy attached `<Audio 1..M>` voice-bound speakers + optional co-speakers
      - Branch 2: Voice-reference-free spoken dialogue (`0` `<Audio>` files, `dialogue_allowed`)
      - Branch 3: Non-verbal only (`non_verbal_only`, `0` `<Audio>` files)
    """
    c_frames, dur, pacing_hint = _dialogue_word_pacing_hint(
        num_frames,
        chain_from_previous=chain_from_previous,
        continuation=continuation,
    )
    if is_dialogue_track_locked(dialogue_track):
        assert dialogue_track is not None
        dt_lines = [ln for ln in (dialogue_track.get("lines") or ()) if isinstance(ln, Mapping)]
        line_overlaps = _compute_dialogue_line_overlaps(dt_lines)
        clip_dur = float(dialogue_track.get("clip_duration_sec") or dur)
        inst: List[str] = [
            f"AUDIO-GUIDED DIALOGUE LOCK ACTIVE (Voice Studio Locked — 0 <Audio N> References, {c_frames}f / {clip_dur:.3f}s):",
            "- ZERO `<Audio N>` references are attached: NEVER write `<Audio 1>`, `<Audio 2>`, or any `<Audio N>` token in ANY of the 6 sections (`subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`).",
            "- `summary:` MUST begin with `[reference generation]` (or `[video continuation + reference generation]` when chained) — NEVER `+ audio reference`, and NEVER emit `r34l1sm` (Realism LoRA is bypassed on dialogue-locked clips).",
            "- Positive clean-frame wording ONLY (ComfyUI #18311 guard): NEVER write negative phrases such as 'no subtitles', 'without subtitles', 'no captions', or 'without captions' anywhere outside `<d>...</d>`; use positive phrasing such as 'clean unobstructed frame'.",
            "- NEVER write speaker IDs `(S1)` or `(S1,S2)` inside `retention_analysis:`.",
            "- Exact Chronological Dialogue Timeline (EVERY `<d>[Language] ...</d>` line MUST appear verbatim in `detailed_description` in exact chronological order, with ZERO paraphrasing, ZERO dropped lines, and ZERO extra `<d>` blocks):",
        ]
        if dt_lines:
            start0 = float(dt_lines[0].get("start_offset_sec") or 0.0)
            if start0 >= DIALOGUE_OPENING_SILENCE_CUE_THRESHOLD_SEC - 1e-6:
                inst.append(
                    f"  * Opening silence [t=0.00..{start0:.2f}s]: explicitly describe on-screen characters keeping their mouths closed before the first spoken line begins."
                )
            running_max_end = 0.0
            had_on_screen = False
            for i, ln in enumerate(dt_lines):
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
                ov_note = f" [OVERLAPPING DIALOGUE — annotate with compound speaker ID {ov['compound_speaker_tag']}]" if ov else ""
                if str(ln.get("speaker_type") or "") == "character" and ln.get("subject_slot") is not None:
                    had_on_screen = True
                    subj = int(ln["subject_slot"])
                    inst.append(
                        f"  * Line {i + 1} [t={start_i:.2f}..{end_i:.2f}s] <Subject {subj}> ({spk_tag}){ov_note}: "
                        f"attribute to `<Subject {subj}> ({spk_tag})` with concise facial/lip/acting direction and exact verbatim `<d>[{lang}] {canon_text}</d>`."
                    )
                else:
                    inst.append(
                        f"  * Line {i + 1} [t={start_i:.2f}..{end_i:.2f}s] The off-screen narrator ({spk_tag}){ov_note}: "
                        f"use `The off-screen narrator ({spk_tag}) says in an off-screen voiceover: <d>[{lang}] {canon_text}</d> while on-screen characters' lips remain closed.`"
                    )
                if i + 1 < len(dt_lines):
                    next_start = float(dt_lines[i + 1].get("start_offset_sec") or 0.0)
                    gap = next_start - running_max_end
                    if had_on_screen and gap >= DIALOGUE_GAP_LIP_CLOSURE_THRESHOLD_SEC - 1e-6:
                        inst.append(
                            f"  * Silent pause [t={running_max_end:.2f}..{next_start:.2f}s]: explicitly describe on-screen characters closing their lips naturally."
                        )
                        had_on_screen = False
            inst.append(
                f"  * Clip tail [t={running_max_end:.2f}..{max(clip_dur, running_max_end):.2f}s]: explicitly describe on-screen characters closing their lips naturally after finishing speech."
            )
        return "\n".join(inst)

    eff_vmode = str(voice_mode or "native").strip().lower()
    if eff_vmode == "voice_swap":
        vs_map = voice_swap if isinstance(voice_swap, Mapping) else {}
        subj_slot = vs_map.get("subject_slot")
        speaker_ref = f"<Subject {int(subj_slot)}> (S1)" if isinstance(subj_slot, int) and subj_slot >= 1 else "<Subject 1> (S1)"
        lang = normalize_voice_language(vs_map.get("language") or "English")
        lines = [
            f"VOICE-SWAP MODE ACTIVE (Default Post-Render Voice Swap — 0 <Audio N> References, {c_frames}f / {dur:.2f}s):",
            "- ZERO `<Audio N>` references are attached: NEVER write `<Audio 1>`, `<Audio 2>`, or `+ audio reference` anywhere in the 6 sections.",
            "- ZERO `r34l1sm` trigger token (Realism LoRA is disabled on all talking clips).",
            "- ZERO artificial timestamps or rigid word-offset schedules: let MiniMax-H3 own natural acting onset, emotional delivery, and lip-sync naturally inside the scene beat.",
            f"- ZERO INVENTED DIALOGUE (STRICT VERBATIM AUTHORING): Transcribe ONLY the operator's authored spoken line(s) from SITUATION verbatim inside <d>[{lang}] ...</d>. NEVER invent, fabricate, extrapolate, or pad extra spoken sentences, banter, or filler lines to meet a word-count target; if the operator authored a short line in a 10s or 15s clip, keep ONLY those exact spoken words and fill remaining duration with silent physical action and post-speech lip closure.",
            f"- Single swapped speaking character: attribute spoken dialogue cleanly to `{speaker_ref}` using exact verbatim `<d>[{lang}] ...</d>` (keep delivery and neutral acting cues strictly outside `<d>` without inventing unrequested species, gender, age, or human anatomy).",
            "- Include a brief natural lip/mouth-closure cue after speech when followed by silent beats; NEVER write `(S1)` inside `retention_analysis:` and NEVER repeat `<d>` inside `summary:`, `overall_soundscape:`, or `non_diegetic_music:`.",
            f"- Clip duration capacity ({c_frames}f / {dur:.2f}s): keep delivery naturally paced within this clip's duration (reference ceiling {pacing_hint}; NEVER pad shorter operator-authored speech up to this range).",
        ]
        return "\n".join(lines)

    voices = [v for v in (voice_items or ()) if isinstance(v, Mapping)]
    norm_dm = str(dialogue_mode or "non_verbal_only").strip().lower()

    if voices:
        has_subject = any(str(v.get("target_role") or "subject").strip().lower() != "narrator" for v in voices)
        has_narrator = any(str(v.get("target_role") or "").strip().lower() == "narrator" for v in voices)
        lines = [
            "Official MiniMax-H3 Dialogue & Voice Reference Rules (Dialogue ENABLED):",
            "- Reuse each bound speaker's global `(Sx)` in `subject_definitions` (`<Audio j> is the voice-timbre reference for <Subject N> (Sx), containing a spoken <Language> vocal layer.`), use `<Audio j>: reference - ...` in `retention_analysis` (never `fully_copy`, and zero `(Sx)`/`(S1,S2)` in `retention_analysis`), and cite `<Audio j>` in `detailed_description` without copying the reference audio's original words.",
        ]
        if has_subject:
            lines.append(
                "- Bound on-screen speaker format: `<Subject N> (Sx), using the voice timbre referenced from <Audio j>, says, <d>[Language] ...</d>` (include a brief post-speech lip-closure cue if followed by silent beats)."
            )
        if has_narrator:
            lines.append(
                "- Bound off-screen narrator format: `The off-screen narrator (Sx), using the voice timbre referenced from <Audio j>, says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.`"
            )
        lines.extend(
            [
                "- Co-speakers without an `<Audio>` file: assign the next sequential ID `(S2)` / `(S3)` to `<Subject M> (Sx)` (or compound `(S1,S2)` for simultaneous speech), describe their voice identity right outside `<d>` on first appearance (age/gender, pitch/timbre, tone, pace, accent), and NEVER invent out-of-range `<Audio N>` tokens.",
                f"- `<d>[Language] ...</d>` hygiene & pacing ({c_frames}f / {dur:.2f}s): keep delivery/action strictly outside `<d>`; place only `[Language]` + spoken words ending in `.`, `?`, or `!` before `</d>` (preserve explicit user lines verbatim; use `[unclear]` only for unintelligible spans); target roughly {pacing_hint}; use `<scenetrans>` + continuity phrasing only if dialogue crosses a cut and `<cutoff>` if truncated at clip end; NEVER place `<d>` inside `summary`, `overall_soundscape`, or `non_diegetic_music`.",
            ]
        )
        return "\n".join(lines)

    if norm_dm == "dialogue_allowed":
        lines = [
            "Official MiniMax-H3 Dialogue Rules (Dialogue ENABLED — 0 Voice Reference Files Attached):",
            "- Zero `<Audio>` files are attached: NEVER write `<Audio N>` tokens anywhere (`summary` uses `[reference generation]`, never `+ audio reference`).",
            "- Assign sequential global speaker IDs `(S1)`, `(S2)` strictly in order of actual vocal events, ONLY to characters/voices that actually speak (write `<Subject N> (Sx)` for referenced visual subjects, add `off-screen` when speaking off-screen, use compound `(S1,S2)` for simultaneous speech, and NEVER write `(Sx)` or `(S1,S2)` inside `retention_analysis`).",
            "- Voice-reference-free identity (REQUIRED on each speaker's first vocal appearance): describe vocal delivery neutrally right outside `<d>` — pitch/timbre, tone, speaking pace, or cadence without assuming unrequested species or gender (e.g., `<Subject 1> (S1) says in a clear expressive voice with an earnest tone and steady conversational pace, <d>[English] ...</d>`).",
            "- `<d>[Language] ...</d>` hygiene: keep speaker ID, delivery, and physical action strictly outside `<d>`. Inside `<d>`, put only `[Language]` and exact spoken words ending in `.`, `?`, or `!` before `</d>` (preserve explicit user-supplied lines verbatim; use `[unclear]` only for unintelligible spans; write all 6 sections in English while preserving original language inside `<d>`).",
            "- Lip-closure & voiceover rules: include a brief natural lip/mouth-closure cue after on-screen speech before silent beats. For off-screen voiceovers, use the exact official phrase `says in an off-screen voiceover: <d>[Language] ...</d>` followed immediately by stating that the on-screen character's lips remain closed.",
            f"- Continuity & pacing ({c_frames}f / {dur:.2f}s): pace spoken dialogue naturally for this duration (roughly {pacing_hint}); use `<scenetrans>` + continuity phrasing (`continues seamlessly across the cut`) only when dialogue crosses a shot cut and `<cutoff>` if truncated by the clip ending; NEVER duplicate dialogue or `<d>` inside `summary`, `overall_soundscape`, or `non_diegetic_music`.",
        ]
        return "\n".join(lines)

    return "- Spoken Dialogue: NONE (non-verbal physical action only; zero `<d>` tags and zero spoken words)."


def _build_voice_reference_instructions(voice_items: Sequence[Mapping[str, Any]]) -> str:
    """Backward-compatible wrapper delegating to `_build_dialogue_instructions`."""
    if not voice_items:
        return ""
    return "\n" + _build_dialogue_instructions("dialogue_allowed", voice_items) + "\n"


def _adapt_scenario_for_attached_refs(
    scenario_text: str,
    clip_refs: Sequence[Mapping[str, Any]],
    clip_voices: Sequence[Mapping[str, Any]] = (),
    *,
    preserve_all_subject_slots: bool = False,
) -> str:
    """
    Layout-aware scenario adapter:
      - Explicit `<Subject N>` tags within `1..layout["subject_count"]` are ALWAYS preserved intact
        (never deleting `<Subject 4>` when a `set`/`prop` precedes a `person`!).
      - Bare `Subject N` tokens preserve `1..subject_count` when `preserve_all_subject_slots=True`
        (re-roll / custom builder), or map onto attached `person_subject_slots` for generic seed-bank templates.
      - `@mention` tokens resolve against `compute_visual_slot_layout(clip_refs)` (`<Subject s>` or
        pinned keyframe `<Picture k>`) and attached `<Audio j>` voices.
    """
    text = str(scenario_text or "").strip()
    if not text:
        return text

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
            return "another character"
        num = int(m.group(2))
        if preserve_all_subject_slots:
            if 1 <= num <= max_subj:
                return f"<Subject {num}>"
            return "another character"
        if 1 <= num <= len(person_subject_slots):
            return f"<Subject {person_subject_slots[num - 1]}>"
        return "another character"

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
            "ACTIVE VISUAL STYLE: Photorealistic live-action default "
            "(render natively with authentic real-world lighting, textures, and camera behavior)."
        )
    slots_note = ""
    if style_ref_slots:
        stags = ", ".join(f"<Subject {int(s)}>" for s in style_ref_slots)
        slots_note = (
            f"\n- Style Reference Binding: Bind the video's overall visual rendering treatment to {stags} "
            f"via `attribute_transfer` (never copy its depicted cast, objects, or layout)."
        )
    return (
        f"ACTIVE VISUAL STYLE ({eff.get('label') or 'Stylized'}):\n"
        f"- Target Visual Medium (Positive-Only): {eff.get('prompt') or eff.get('label')}\n"
        f"- Every visual surface, character model, prop, environment, lighting model, and motion cadence "
        f"must be described natively in this visual medium using concrete positive descriptors."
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

    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""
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
    sys_prefix = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT.strip()}\n\n" if include_system_prompt else ""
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
    enforce_appearance_neutrality: bool = True,
) -> Tuple[str, str, str, int, List[Dict[str, Any]]]:
    """
    Step 4: Thin structural assembly of the canonical 6-section MiniMax-H3 `Ref2VA` prompt
    preserving LLM-authored `subject_definitions`, `summary`, `retention_analysis`,
    dedicated pre-`[Shot 1]` `style_opening`, `detailed_description`, `overall_soundscape`,
    and optional `non_diegetic_music`, with FS-046 appearance-neutrality enforcement,
    Voice-Swap zero-`<Audio>` isolation, and talking-clip `r34l1sm` suppression.
    """
    _ = voice_swap
    raw_prompt = str(rc.get("prompt") or "").strip()
    raw_desc = str(rc.get("detailed_description") or "").strip()
    raw_summary = str(rc.get("summary") or "").strip()
    raw_style_opening = str(rc.get("style_opening") or "").strip()
    raw_subj_defs = rc.get("subject_definitions")
    raw_ret_analysis = rc.get("retention_analysis")
    raw_soundscape = str(rc.get("overall_soundscape") or rc.get("sfx_notes") or "").strip()
    raw_music = str(rc.get("non_diegetic_music") or "N/A").strip() or "N/A"
    dialogue_locked = is_dialogue_track_locked(dialogue_track)
    eff_voice_mode = validate_clip_voice_mode(voice_mode, default="native") or "native"
    if dialogue_locked:
        eff_voice_mode = "precision_override"
    validated_dm = validate_dialogue_mode(dialogue_mode, field_label="clip dialogue_mode") or "non_verbal_only"
    if dialogue_locked or eff_voice_mode == "voice_swap":
        norm_voices: List[Dict[str, Any]] = []
        eff_dialogue_mode = "dialogue_allowed"
        prune_unused_voices = False
    else:
        norm_voices = normalize_voice_references(voice_refs, visual_references=refs) if voice_refs else []
        eff_dialogue_mode = "dialogue_allowed" if norm_voices else validated_dm

    wf = str((render_profile or {}).get("workflow_mode") or "").strip().lower()
    is_talking_clip = bool(
        dialogue_locked
        or eff_voice_mode in ("voice_swap", "precision_override")
        or norm_voices
        or eff_dialogue_mode == "dialogue_allowed"
    )
    use_realism = (
        False
        if (is_talking_clip or wf in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora"))
        else bool((render_profile or {}).get("use_realism_lora", True))
    )

    # Verbatim silent fail-fast gate: NEVER silently delete user-authored Verbatim `<d>...</d>` dialogue!
    if verbatim and eff_dialogue_mode == "non_verbal_only" and not norm_voices:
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
                "Enable per-clip Dialogue ON (or attach a Voice reference) and try again.",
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

    # Case 1: Caller explicitly provided a full 6-section Ref2VA prompt -> normalize & validate
    if raw_prompt and is_ref2va_prompt(raw_prompt):
        sec = parse_ref2va_sections(raw_prompt)
        if not use_realism:
            for k in list(sec.keys()):
                sec[k] = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sec[k], flags=re.IGNORECASE).strip()
        if str(music_mode or "external_bed_only").strip().lower() == "external_bed_only":
            sec["non_diegetic_music"] = "N/A"
        if eff_dialogue_mode == "non_verbal_only" and not norm_voices:
            for k in ("summary", "detailed_description", "overall_soundscape"):
                sec[k] = _strip_dialogue_tags(sec[k])
        sec["overall_soundscape"] = strip_canned_soundscape_suffix(sec["overall_soundscape"]) or sec["overall_soundscape"]
        if dialogue_locked and isinstance(dialogue_track, Mapping):
            if verbatim and not _DIALOGUE_TAG_ANY_RE.search(sec["detailed_description"]):
                locked_prose = build_locked_dialogue_prose_lines(dialogue_track)
                if locked_prose:
                    sec["detailed_description"] = (sec["detailed_description"].rstrip() + " " + locked_prose).strip()
            for k in list(sec.keys()):
                sec[k] = _sanitize_negative_subtitle_phrasing(sec[k])
            raw_style_opening = _sanitize_negative_subtitle_phrasing(raw_style_opening)

        assembled = format_ref2va_prompt(
            detailed_description=sec["detailed_description"],
            overall_soundscape=sec["overall_soundscape"],
            references=refs,
            voice_references=norm_voices,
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
            dialogue_track=dialogue_track,
            voice_mode=eff_voice_mode,
            dialogue_mode=eff_dialogue_mode,
        )
        validated_sec = validate_ref2va_prompt(
            assembled,
            refs,
            voice_references=norm_voices,
            render_profile=render_profile,
            dialogue_mode=eff_dialogue_mode,
            visual_style=eff_visual_style,
            strict_style_sections=True,
            chain_from_previous=chain_from_previous,
            visible_duration_sec=visible_duration_sec,
            window_duration_sec=window_duration_sec,
            overlap_frames=overlap_frames,
            dialogue_track=dialogue_track,
            voice_mode=eff_voice_mode,
            enforce_appearance_neutrality=enforce_appearance_neutrality,
            operator_text=operator_text,
        )
        if eff_dialogue_mode == "non_verbal_only" and not norm_voices:
            spoken = ""
            words = 0
        else:
            d_blocks = extract_dialogue_blocks(validated_sec["detailed_description"])
            spoken = " ".join(d_blocks) if d_blocks else str(rc.get("spoken_dialogue") or "").strip()
            words = count_spoken_words(spoken)
        return assembled, validated_sec["overall_soundscape"], spoken, words, norm_voices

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
    else:
        soundscape_text = raw_soundscape

    if dialogue_locked and isinstance(dialogue_track, Mapping):
        if verbatim and not _DIALOGUE_TAG_ANY_RE.search(desc_text):
            locked_prose = build_locked_dialogue_prose_lines(dialogue_track)
            if locked_prose:
                desc_text = (desc_text.rstrip() + " " + locked_prose).strip()
        desc_text = _sanitize_negative_subtitle_phrasing(desc_text)
        summary_text = _sanitize_negative_subtitle_phrasing(summary_text)
        style_opening_text = _sanitize_negative_subtitle_phrasing(style_opening_text)
        soundscape_text = _sanitize_negative_subtitle_phrasing(soundscape_text)
        remapped_subj_defs = _sanitize_section_negative_subtitle(remapped_subj_defs)
        remapped_ret_analysis = _sanitize_section_negative_subtitle(remapped_ret_analysis)

    assembled = format_ref2va_prompt(
        detailed_description=desc_text,
        overall_soundscape=soundscape_text,
        references=refs,
        voice_references=active_voices,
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
        dialogue_track=dialogue_track,
        voice_mode=eff_voice_mode,
        dialogue_mode=eff_dialogue_mode,
    )
    validated_sec = validate_ref2va_prompt(
        assembled,
        refs,
        voice_references=active_voices,
        render_profile=render_profile,
        dialogue_mode=eff_dialogue_mode,
        visual_style=eff_visual_style,
        strict_style_sections=True,
        chain_from_previous=chain_from_previous,
        visible_duration_sec=visible_duration_sec,
        window_duration_sec=window_duration_sec,
        overlap_frames=overlap_frames,
        dialogue_track=dialogue_track,
        voice_mode=eff_voice_mode,
        enforce_appearance_neutrality=enforce_appearance_neutrality,
        operator_text=operator_text,
    )
    if eff_dialogue_mode == "non_verbal_only" and not active_voices:
        spoken = ""
        words = 0
    else:
        d_blocks = extract_dialogue_blocks(validated_sec["detailed_description"])
        spoken = " ".join(d_blocks) if d_blocks else str(rc.get("spoken_dialogue") or "").strip()
        words = count_spoken_words(spoken)
    return assembled, validated_sec["overall_soundscape"], spoken, words, active_voices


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

        c_chained = bool(rc.get("chain_from_previous", False))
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
        clip_scene_text = " ".join(
            p for p in (str(rc.get("situation") or "").strip(), c_premise) if p
        )
        clip_acoustics_res = resolve_room_acoustics_preset(raw_clip_acoustics, scene_text=clip_scene_text)

        clip_voice_mode = resolve_clip_voice_mode(
            raw_clip_vmode,
            visual_references=refs,
            voice_references=planned_clip_voices,
            dialogue_track=raw_clip_dt,
            voice_swap=raw_clip_vswap,
        )
        norm_clip_vswap = validate_clip_voice_swap(
            raw_clip_vswap,
            visual_references=refs,
            voice_mode=clip_voice_mode,
            clip_index=idx,
        )
        if clip_voice_mode == "voice_swap" and not level2_enabled:
            verb_dialogue_text = " ".join(
                p
                for p in (
                    str(rc.get("situation") or "").strip(),
                    c_premise,
                    str(rc.get("detailed_description") or rc.get("prompt") or "").strip(),
                )
                if p
            )
            validate_voice_swap_dialogue_present(
                verb_dialogue_text,
                voice_swap=norm_clip_vswap,
                clip_index=idx,
            )

        norm_clip_dt = validate_dialogue_track(
            raw_clip_dt,
            visual_references=refs,
            num_frames=c_frames,
            chain_from_previous=c_chained,
            continuation=c_continuation,
            channel_id=channel_id,
            episode_id=episode_id,
            clip_index=idx,
            require_assembled=False,
            room_acoustics_preset=clip_acoustics_res["requested_preset"],
            scene_text=clip_scene_text,
        )
        clip_dt_locked = is_dialogue_track_locked(norm_clip_dt)
        if clip_dt_locked or clip_voice_mode == "voice_swap":
            planned_clip_voices = []
            prune_flag = False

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
                "voice_mode": clip_voice_mode,
                "voice_swap": norm_clip_vswap,
                "references": refs,
                "voice_references": planned_clip_voices,
                "dialogue_track": norm_clip_dt,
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

        clip_operator_text = " ".join(
            p
            for p in (
                premise,
                c_premise,
                str(rc.get("situation") or "").strip(),
                (str(rc.get("detailed_description") or rc.get("prompt") or "").strip() if not level2_enabled else ""),
            )
            if p
        )
        prompt_text, soundscape_out, spoken, words, active_voice_refs = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=planned_clip_voices,
            subjects=subjects,
            items=items,
            sets=sets,
            styles=styles,
            render_profile=render_profile,
            dialogue_mode=clip_dm,
            music_mode=music_mode,
            visual_style=eff_clip_style,
            prune_unused_voices=prune_flag,
            verbatim=(not level2_enabled),
            chain_from_previous=c_chained,
            visible_duration_sec=c_dur,
            clip_local_slots=use_clip_local,
            source_clip_refs=(planned_refs if (planned_refs and not use_clip_local) else None),
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            dialogue_track=norm_clip_dt,
            voice_mode=clip_voice_mode,
            voice_swap=norm_clip_vswap,
            operator_text=clip_operator_text,
            enforce_appearance_neutrality=True,
        )
        eff_clip_dm = "dialogue_allowed" if (active_voice_refs or clip_dt_locked or clip_voice_mode == "voice_swap") else clip_dm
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
            "chain_from_previous": c_chained,
            "continuation": c_continuation,
            "seed": seed_val,
            "prompt": prompt_text,
            "dialogue_mode": eff_clip_dm,
            "voice_mode": clip_voice_mode,
            "voice_swap": norm_clip_vswap,
            "room_acoustics_preset": clip_acoustics_res["requested_preset"],
            "room_acoustics_resolved": clip_acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": active_voice_refs,
        }
        if rc.get("situation"):
            clip_entry["situation"] = str(rc.get("situation"))
        if c_cam_style:
            clip_entry["camera_style_id"] = str(c_cam_style.get("id") or "")
            clip_entry["camera_style_label"] = str(c_cam_style.get("label") or "")
        clip_entry["style_signature"] = str(eff_clip_style.get("signature") or "")
        if norm_clip_dt is not None:
            clip_entry["dialogue_track"] = norm_clip_dt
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
    validated_ep = validate_episode_manifest(manifest, strict_profile=True)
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
    subjects = _normalize_subject_inputs(request.get("subjects") or [])
    items = _normalize_item_inputs(request.get("items") or request.get("assets") or [])
    sets = _normalize_set_inputs(request.get("sets") or [], cid)
    styles = _normalize_style_inputs(request.get("styles") or [])
    voices = _normalize_voice_inputs(request.get("voices") or [])
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items) and not (episode_mode == "custom_clip_builder" and (sets or styles or items)):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Select at least one subject reference from people/ (<Picture 1..K>) before compiling.",
            status_code=400,
        )

    bound_voices_preview = _resolve_seed_bound_voices(seed=None, premise_text=premise, available_voices=voices)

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
        default_verbatim_action = (
            "dynamic action scene with clear spatial staging"
            if eff_visual_style.get("is_stylized")
            else "candid handheld physical scene in a modern everyday setting"
        )
        verbatim_style_opening = build_default_style_opening(eff_visual_style, style_ref_slots=style_slots_preview)

        verb_dt_list = _extract_request_clip_dialogue_tracks(request, clip_count)
        prepared_clips = []
        for idx in range(1, clip_count + 1):
            role = f"Clip {idx}"
            c_dt = verb_dt_list[idx - 1] if idx - 1 < len(verb_dt_list) else None
            c_dt_locked = is_dialogue_track_locked(c_dt)
            c_voice_suffix = "" if c_dt_locked else voice_desc_suffix
            c_voice_refs = [] if c_dt_locked else copy.deepcopy(norm_clip_voices)
            base_desc = (
                f"[Shot 1] Verbatim Clip {idx}: {subjs_tag}{item_suffix}{set_suffix}, "
                f"{premise or default_verbatim_action}.{c_voice_suffix}"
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
                "voice_references": c_voice_refs,
                "craft_lookup_terms": [],
            }
            if c_dt is not None:
                clip_prep["dialogue_track"] = c_dt
                if isinstance(c_dt, Mapping) and isinstance(c_dt.get("target_frame_count"), int) and not isinstance(c_dt.get("target_frame_count"), bool):
                    clip_prep["num_frames"] = int(c_dt["target_frame_count"])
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
    has_verb_po = any(is_dialogue_track_locked(dt) for dt in verb_clip_dts) or any(str(vm or "").lower() == "precision_override" for vm in verb_clip_vmodes)
    has_verb_talking = bool(
        has_verb_po
        or dialogue_mode == "dialogue_allowed"
        or bool(bound_voices_preview)
        or any(dm == "dialogue_allowed" for dm in (verb_clip_dms or ()))
        or any(str(vm or "").lower() == "voice_swap" for vm in verb_clip_vmodes)
        or any(vs is not None for vs in verb_clip_vswaps)
        or any(str(s.get("voice_id") or "").strip() and s.get("speaking", True) is not False for s in subjects)
    )
    if has_verb_po or has_verb_talking:
        render_profile = resolve_effective_render_profile_for_style(
            request.get("render_profile"),
            visual_style=eff_visual_style,
            steps=request.get("steps"),
            channel_id=cid,
            env=env,
            strict=True,
            has_precision_override=has_verb_po,
            has_talking_clips=has_verb_talking,
        )
    return _validate_and_hydrate_compiled_clips(
        {"clips": prepared_clips},
        subjects=subjects,
        sets=sets,
        items=items,
        styles=styles,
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
    )


# ---------------------------------------------------------------------------
# Optional Warm-Only `qwen3.8-27b` Compiler Execution (Spec 880 Lease Safe)
# ---------------------------------------------------------------------------
def _compile_via_warm_qwen(
    *,
    prompt: str,
    craft_question: str = "",
    env: Optional[Mapping[str, str]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    mcp_call_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    _ = (craft_question, mcp_call_fn)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)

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
                "content": MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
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
                timeout=40,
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
    Compiles a `1..N` (unlimited) clip episode draft (`3..8` default for Seed Bank Montage) for any valid channel:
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
    voices = _normalize_voice_inputs(request.get("voices") or [])
    music = _normalize_music_input(request.get("music"), cid)
    premise = str(request.get("premise") or "").strip()

    eff_manifest = (
        dict(channel_manifest)
        if isinstance(channel_manifest, Mapping)
        else build_default_channel_manifest(cid, env=env)
    )
    dialogue_mode, music_mode, episode_mode = _extract_channel_toggles(eff_manifest, request)
    if not subjects and not (cid != KNIGHTCORE_CHANNEL_ID and items) and not (episode_mode == "custom_clip_builder" and (sets or styles or items)):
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
    clip_voices_plan = _preassign_clip_voice_references(
        clip_count=clip_count,
        clip_seeds=clip_seeds,
        premise=premise,
        voices=voices,
        clip_refs_plan=clip_refs_plan,
    )
    raw_clip_dialogue_tracks = _extract_request_clip_dialogue_tracks(request, clip_count)
    clip_frame_targets: List[int] = []
    for i in range(1, clip_count + 1):
        c_dt_raw = raw_clip_dialogue_tracks[i - 1]
        if is_dialogue_track_locked(c_dt_raw) and isinstance(c_dt_raw, Mapping):
            raw_tf = c_dt_raw.get("target_frame_count")
            if isinstance(raw_tf, int) and not isinstance(raw_tf, bool):
                clip_frame_targets.append(int(raw_tf))
            else:
                clip_frame_targets.append(CLIP_NUM_FRAMES)
        else:
            clip_frame_targets.append(
                FAST_MONTAGE_NUM_FRAMES[(i - 1) % len(FAST_MONTAGE_NUM_FRAMES)] if fast_cuts else CLIP_NUM_FRAMES
            )

    raw_clip_vmodes = _extract_request_clip_list_field(request, list_key="clip_voice_modes", clip_key="voice_mode", clip_count=clip_count)
    raw_clip_vswaps = _extract_request_clip_list_field(request, list_key="clip_voice_swaps", clip_key="voice_swap", clip_count=clip_count)
    raw_clip_acoustics = _extract_request_clip_list_field(request, list_key="clip_room_acoustics_presets", clip_key="room_acoustics_preset", clip_count=clip_count)

    try:
        validate_ref_image_max_edge_px(request.get("ref_image_max_edge_px"), default=REF_IMAGE_MAX_EDGE_PX)
    except ValueError as exc:
        raise FilmsValidationError("INVALID_REF_IMAGE_RESOLUTION", str(exc), status_code=400) from exc

    norm_clip_dialogue_tracks: List[Optional[Dict[str, Any]]] = []
    norm_clip_voice_modes: List[str] = []
    norm_clip_voice_swaps: List[Optional[Dict[str, Any]]] = []
    for idx in range(1, clip_count + 1):
        c_refs_i = clip_refs_plan[idx - 1]
        c_dt_raw_i = raw_clip_dialogue_tracks[idx - 1]
        c_vm_i = resolve_clip_voice_mode(
            raw_clip_vmodes[idx - 1],
            visual_references=c_refs_i,
            voice_references=clip_voices_plan[idx - 1],
            dialogue_track=c_dt_raw_i,
            voice_swap=raw_clip_vswaps[idx - 1],
        )
        if c_vm_i == "precision_override" and not is_dialogue_track_locked(c_dt_raw_i):
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"Clip {idx}: voice_mode='precision_override' requires dialogue_track.mode='voice_studio_locked'.",
                status_code=400,
                details={"clip_index": idx, "voice_mode": c_vm_i},
            )
        if c_vm_i == "voice_swap" and is_dialogue_track_locked(c_dt_raw_i):
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"Clip {idx}: voice_mode='voice_swap' cannot be combined with dialogue_track.mode='voice_studio_locked'.",
                status_code=400,
                details={"clip_index": idx, "voice_mode": c_vm_i},
            )
        c_vs_i = validate_clip_voice_swap(
            raw_clip_vswaps[idx - 1],
            visual_references=c_refs_i,
            voice_mode=c_vm_i,
            clip_index=idx,
        )
        req_clips_list = request.get("clips") if isinstance(request.get("clips"), (list, tuple)) else ()
        c_req_sit = (
            str(req_clips_list[idx - 1].get("situation") or "").strip()
            if (idx - 1 < len(req_clips_list) and isinstance(req_clips_list[idx - 1], Mapping))
            else ""
        )
        c_seed_text = (
            str(clip_seeds[idx - 1].get("text") or "").strip()
            if (clip_seeds and idx - 1 < len(clip_seeds) and isinstance(clip_seeds[idx - 1], Mapping))
            else ""
        )
        clip_op_text_i = " ".join(p for p in (c_req_sit, c_seed_text, premise) if p)
        if c_vm_i == "voice_swap":
            validate_voice_swap_dialogue_present(
                clip_op_text_i,
                voice_swap=c_vs_i,
                clip_index=idx,
            )
        validate_room_acoustics_preset(raw_clip_acoustics[idx - 1], default="auto")
        norm_dt_i = validate_dialogue_track(
            c_dt_raw_i,
            visual_references=c_refs_i,
            num_frames=clip_frame_targets[idx - 1],
            chain_from_previous=False,
            continuation=None,
            channel_id=cid,
            episode_id=request.get("episode_id"),
            clip_index=idx,
            require_assembled=False,
            room_acoustics_preset=raw_clip_acoustics[idx - 1],
            scene_text=clip_op_text_i,
        )
        norm_clip_dialogue_tracks.append(norm_dt_i)
        norm_clip_voice_modes.append(c_vm_i)
        norm_clip_voice_swaps.append(c_vs_i)
        if is_dialogue_track_locked(norm_dt_i) or c_vm_i == "voice_swap":
            clip_voices_plan[idx - 1] = []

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
                    "voice_mode": norm_clip_voice_modes[idx - 1],
                    "voice_swap": norm_clip_voice_swaps[idx - 1],
                    "references": clip_refs_plan[idx - 1],
                    "voice_references": clip_voices_plan[idx - 1],
                    "dialogue_track": norm_clip_dialogue_tracks[idx - 1],
                },
                episode_dialogue_mode=dialogue_mode,
            )
        )

    ep_has_po = any(vm == "precision_override" for vm in norm_clip_voice_modes)
    ep_has_talking = any(dm == "dialogue_allowed" for dm in clip_dialogue_modes)
    render_profile = resolve_effective_render_profile_for_style(
        request.get("render_profile"),
        visual_style=eff_visual_style,
        steps=request.get("steps"),
        channel_id=cid,
        env=env,
        strict=True,
        has_precision_override=ep_has_po,
        has_talking_clips=ep_has_talking,
    )

    req_aspect = request.get("aspect_ratio") or eff_manifest.get("aspect_ratio") or DEFAULT_ASPECT_RATIO
    prompt_text = _build_episode_compiler_prompt(
        channel_manifest=eff_manifest,
        clip_count=clip_count,
        premise=premise,
        subjects=subjects,
        sets=sets,
        items=items,
        styles=styles,
        voices=voices,
        render_profile=render_profile,
        visual_style=eff_visual_style,
        aspect_ratio=str(req_aspect),
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_frame_targets=clip_frame_targets,
        clip_dialogue_modes=clip_dialogue_modes,
        clip_dialogue_tracks=norm_clip_dialogue_tracks,
        clip_voice_modes=norm_clip_voice_modes,
        clip_voice_swaps=norm_clip_voice_swaps,
        fast_cuts=fast_cuts,
        include_system_prompt=(backend == "agy-local"),
    )

    if backend == "agy-local":
        raw_req_timeout = request.get("timeout_sec")
        eff_agy_timeout: Optional[float] = (
            float(raw_req_timeout)
            if raw_req_timeout not in (None, "") and float(raw_req_timeout) > 0.0
            else FULL_COMPILE_TIMEOUT_SEC
        )
        if agy_runner_fn is not None:
            t0 = time.perf_counter()
            raw_out = agy_runner_fn(
                prompt=prompt_text,
                schema=EPISODE_COMPILE_JSON_SCHEMA,
                timeout_sec=eff_agy_timeout,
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
                timeout_sec=eff_agy_timeout,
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
            env=env,
            genai_client_fn=request.get("genai_client_fn") if callable(request.get("genai_client_fn")) else None,
        )
    else:
        raw_payload, elapsed_ms = _compile_via_warm_qwen(
            prompt=prompt_text,
            craft_question="",
            env=env,
            qwen_client_fn=qwen_client_fn,
            mcp_call_fn=mcp_probe_fn,
        )

    return _validate_and_hydrate_compiled_clips(
        raw_payload,
        subjects=[{k: v for k, v in s.items() if k != "local_path"} for s in subjects],
        sets=[{k: v for k, v in s.items() if k != "local_path"} for s in sets],
        items=[{k: v for k, v in it.items() if k != "local_path"} for it in items],
        styles=[{k: v for k, v in sty.items() if k not in ("local_path", "selected")} for sty in styles],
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
        visual_style=eff_visual_style,
        ref_image_size=request.get("ref_image_size"),
        clip_seeds=clip_seeds,
        clip_camera_styles=clip_camera_styles,
        clip_refs_plan=clip_refs_plan,
        clip_voices_plan=clip_voices_plan,
        clip_dialogue_modes=clip_dialogue_modes,
        clip_dialogue_tracks=norm_clip_dialogue_tracks,
        clip_voice_modes=norm_clip_voice_modes,
        clip_voice_swaps=norm_clip_voice_swaps,
        clip_room_acoustics_presets=raw_clip_acoustics,
        ref_image_max_edge_px=request.get("ref_image_max_edge_px"),
        creator=request.get("creator"),
        title=request.get("title"),
        description=request.get("description"),
    )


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

    req_clip_dm = (
        validate_dialogue_mode(request["dialogue_mode"], field_label="dialogue_mode", allow_none=True)
        if "dialogue_mode" in request
        else None
    )
    try:
        target_idx = int(request.get("clip_index") or request.get("target_clip_index") or 0)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError("CLIP_LIMIT_EXCEEDED", "clip_index must be an integer within 1..N.") from exc

    # When re-rolling after operator toggled a talking clip OFF OR edited `dialogue_track` on the
    # target clip relative to its stale outgoing prompt, relax ONLY the outgoing target clip during
    # pre-reroll validation while strictly validating all sibling clips.
    raw_level2 = bool(request.get("level2_enabled", ((raw_draft.get("compiler_telemetry") or {}).get("level2_enabled", True) if isinstance(raw_draft.get("compiler_telemetry"), Mapping) else True)))
    raw_backend = str(request.get("backend") or ((raw_draft.get("compiler_telemetry") or {}).get("backend") if isinstance(raw_draft.get("compiler_telemetry"), Mapping) else None) or "agy-local").strip().lower()
    draft_for_validation: Any = raw_draft
    raw_target_explicit_dm: Optional[str] = None
    raw_target_prev_dt: Optional[Mapping[str, Any]] = None
    raw_target_prev_vmode: Any = None
    raw_target_prev_vswap: Any = None
    raw_target_prev_acoustics: Any = None
    raw_target_prev_refs: Optional[List[Dict[str, Any]]] = None
    if isinstance(raw_draft.get("clips"), list) and 1 <= target_idx <= len(raw_draft["clips"]):
        raw_target_clip = raw_draft["clips"][target_idx - 1]
        if isinstance(raw_target_clip, Mapping):
            if isinstance(raw_target_clip.get("dialogue_track"), Mapping):
                raw_target_prev_dt = copy.deepcopy(dict(raw_target_clip["dialogue_track"]))
            if "voice_mode" in raw_target_clip:
                raw_target_prev_vmode = raw_target_clip.get("voice_mode")
            if isinstance(raw_target_clip.get("voice_swap"), Mapping):
                raw_target_prev_vswap = copy.deepcopy(dict(raw_target_clip["voice_swap"]))
            if raw_target_clip.get("room_acoustics_preset") is not None:
                raw_target_prev_acoustics = raw_target_clip.get("room_acoustics_preset")
            if isinstance(raw_target_clip.get("references"), list):
                raw_target_prev_refs = copy.deepcopy(list(raw_target_clip["references"]))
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
                and not raw_target_clip.get("voice_references")
                and _DIALOGUE_TAG_ANY_RE.search(str(raw_target_clip.get("prompt") or ""))
            )
            need_relax_dt = is_dialogue_track_locked(raw_target_prev_dt)
            need_relax_dirty = bool(raw_target_clip.get("needs_recompile", False))
            if not need_relax_dirty:
                try:
                    need_relax_dirty = bool(evaluate_clip_recompile_status(raw_target_clip)["needs_recompile"])
                except Exception:
                    need_relax_dirty = True
            if need_relax_dm or need_relax_dt or need_relax_dirty:
                draft_for_validation = copy.deepcopy(dict(raw_draft))
                t_val = draft_for_validation["clips"][target_idx - 1]
                has_d_out = bool(_DIALOGUE_TAG_ANY_RE.search(str(t_val.get("prompt") or "")))
                if need_relax_dm or has_d_out:
                    t_val["dialogue_mode"] = "dialogue_allowed"
                if need_relax_dt or need_relax_dirty:
                    t_val.pop("dialogue_track", None)
                if need_relax_dirty:
                    t_val["needs_recompile"] = False
                    t_val["recompile_reason"] = ""
                    t_val.pop("compiled_input_hash", None)
                    t_val.pop("voice_swap", None)
                    t_val["voice_mode"] = "legacy_timbre" if t_val.get("voice_references") else "native"
                    if isinstance(t_val.get("references"), list):
                        for r_tmp in t_val["references"]:
                            if isinstance(r_tmp, dict):
                                r_tmp.pop("voice_id", None)
                                r_tmp.pop("speaking", None)

    validated_draft = validate_episode_manifest(draft_for_validation, strict_profile=True)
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
    if raw_target_prev_refs is not None:
        # Restore voice_id/speaking metadata if temporarily relaxed on a dirty outgoing clip
        for idx_r, r_dst in enumerate(existing_clip.get("references") or []):
            if idx_r < len(raw_target_prev_refs) and isinstance(raw_target_prev_refs[idx_r], Mapping):
                _copy_voice_binding_fields(raw_target_prev_refs[idx_r], r_dst)
    if raw_target_prev_dt is not None and "dialogue_track" not in existing_clip:
        existing_clip["dialogue_track"] = copy.deepcopy(dict(raw_target_prev_dt))
    target_raw_dt: Optional[Mapping[str, Any]] = (
        request.get("dialogue_track")
        if "dialogue_track" in request
        else existing_clip.get("dialogue_track")
    )
    target_raw_vmode = request.get("voice_mode") if "voice_mode" in request else raw_target_prev_vmode
    target_raw_vswap = request.get("voice_swap") if "voice_swap" in request else raw_target_prev_vswap
    target_raw_acoustics = (
        request.get("room_acoustics_preset")
        if "room_acoustics_preset" in request
        else raw_target_prev_acoustics
    )
    target_dt_locked = is_dialogue_track_locked(target_raw_dt)
    target_voice_mode = resolve_clip_voice_mode(
        target_raw_vmode,
        visual_references=existing_clip.get("references") or (),
        voice_references=() if target_dt_locked else (existing_clip.get("voice_references") or ()),
        dialogue_track=target_raw_dt,
        voice_swap=target_raw_vswap,
    )
    if target_voice_mode == "precision_override" and not target_dt_locked:
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"Clip {target_idx}: voice_mode='precision_override' requires dialogue_track.mode='voice_studio_locked'.",
            status_code=400,
        )
    if target_voice_mode == "voice_swap" and target_dt_locked:
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"Clip {target_idx}: voice_mode='voice_swap' cannot be combined with dialogue_track.mode='voice_studio_locked'.",
            status_code=400,
        )
    norm_target_vswap = validate_clip_voice_swap(
        target_raw_vswap,
        visual_references=existing_clip.get("references") or (),
        voice_mode=target_voice_mode,
        clip_index=target_idx,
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
    reroll_op_dialogue_text = " ".join(
        p
        for p in (
            effective_situation,
            instruction,
            (str(validated_draft.get("premise") or "").strip() if req_situation is None else ""),
            (
                str(request.get("prompt") or "").strip()
                if (not level2_enabled and str(request.get("prompt") or "").strip())
                else ""
            ),
        )
        if p
    )
    if target_voice_mode == "voice_swap":
        validate_voice_swap_dialogue_present(
            reroll_op_dialogue_text,
            voice_swap=norm_target_vswap,
            clip_index=target_idx,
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
    existing_clip_voices = [] if (target_dt_locked or target_voice_mode == "voice_swap") else list(existing_clip.get("voice_references") or [])
    if target_dt_locked or existing_clip_voices or target_voice_mode == "voice_swap":
        eff_clip_dialogue = "dialogue_allowed"
    elif req_clip_dm is not None:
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
            env=env,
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
    target_chained = bool(request.get("chain_from_previous")) if "chain_from_previous" in request else existing_chained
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

    def _finalize_reroll_dialogue_track(
        raw_dt_in: Optional[Mapping[str, Any]],
        *,
        clip_refs_in: Sequence[Mapping[str, Any]],
        clip_frames_in: int,
        clip_chained_in: bool,
        clip_cont_in: Optional[Mapping[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        norm_dt = validate_dialogue_track(
            raw_dt_in,
            visual_references=clip_refs_in,
            num_frames=clip_frames_in,
            chain_from_previous=clip_chained_in,
            continuation=clip_cont_in,
            channel_id=cid,
            episode_id=validated_draft.get("episode_id"),
            clip_index=target_idx,
            require_assembled=False,
            room_acoustics_preset=target_acoustics_res["requested_preset"],
            scene_text=reroll_scene_hint,
        )
        if norm_dt is not None and is_dialogue_track_locked(norm_dt):
            prev_hash = str((raw_target_prev_dt or {}).get("dialogue_track_hash") or "").strip()
            prev_frames_dt = (raw_target_prev_dt or {}).get("target_frame_count")
            same_hash = (
                is_dialogue_track_locked(raw_target_prev_dt)
                and bool(prev_hash)
                and prev_hash == norm_dt["dialogue_track_hash"]
                and prev_frames_dt == norm_dt["target_frame_count"]
            )
            if not same_hash:
                norm_dt["assembled_master_48k_gcs_path"] = None
                norm_dt["assembled_guide_32k_gcs_path"] = None
                norm_dt["assembled_guide_sample_count"] = None
                norm_dt["assembled_master_sample_count"] = None
        return norm_dt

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
        norm_target_dt = _finalize_reroll_dialogue_track(
            target_raw_dt,
            clip_refs_in=new_clip["references"],
            clip_frames_in=c_frames,
            clip_chained_in=target_chained,
            clip_cont_in=c_cont,
        )
        hydrated_prompt, soundscape_out, new_spoken, words, active_voices = _build_clip_ref2va_prompt(
            {
                "prompt": raw_new_prompt,
                "sfx_notes": request.get("sfx_notes") or existing_clip.get("sfx_notes") or "",
                "spoken_dialogue": request.get("spoken_dialogue") or existing_clip.get("spoken_dialogue") or "",
            },
            refs=new_clip["references"],
            voice_refs=[] if (is_dialogue_track_locked(norm_target_dt) or target_voice_mode == "voice_swap") else existing_clip_voices,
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
            dialogue_track=norm_target_dt,
            voice_mode=target_voice_mode,
            voice_swap=norm_target_vswap,
            operator_text=" ".join(p for p in (reroll_scene_hint, raw_new_prompt) if p),
            enforce_appearance_neutrality=True,
        )
        new_clip["prompt"] = hydrated_prompt
        new_clip["dialogue_mode"] = "dialogue_allowed" if (active_voices or is_dialogue_track_locked(norm_target_dt) or target_voice_mode == "voice_swap") else eff_clip_dialogue
        new_clip["voice_mode"] = target_voice_mode
        new_clip["voice_swap"] = norm_target_vswap
        new_clip["room_acoustics_preset"] = target_acoustics_res["requested_preset"]
        new_clip["room_acoustics_resolved"] = target_acoustics_res
        new_clip["needs_recompile"] = False
        new_clip["recompile_reason"] = ""
        new_clip["sfx_notes"] = soundscape_out
        new_clip["spoken_dialogue"] = new_spoken
        new_clip["spoken_word_count"] = words
        new_clip["voice_references"] = active_voices
        new_clip["num_frames"] = c_frames
        new_clip["duration_sec"] = c_vis_dur
        new_clip["chain_from_previous"] = target_chained
        new_clip["continuation"] = c_cont
        new_clip["seed"] = new_seed
        new_clip["style_signature"] = str(eff_visual_style.get("signature") or "")
        if effective_situation:
            new_clip["situation"] = effective_situation
        if norm_target_dt is not None:
            new_clip["dialogue_track"] = norm_target_dt
        else:
            new_clip.pop("dialogue_track", None)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        used_backend = "verbatim"
        new_terms: List[str] = []
    else:
        if backend not in COMPILER_BACKENDS:
            backend = "agy-local"
        eff_manifest["dialogue_mode"] = eff_clip_dialogue
        eff_manifest["music_mode"] = music_mode
        eff_manifest["episode_mode"] = episode_mode
        raw_cam_bank = eff_manifest.get("camera_styles")
        if not isinstance(raw_cam_bank, list) or not raw_cam_bank:
            raw_cam_bank = get_default_knightcore_camera_styles()

        req_cam_id = str(request.get("camera_style_id") or "").strip()
        camera_explicitly_changed = False
        reroll_cam_style: Optional[Dict[str, Any]] = None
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

        # Pre-LLM fail-fast gate for target clip's dialogue_track
        pre_norm_target_dt = _finalize_reroll_dialogue_track(
            target_raw_dt,
            clip_refs_in=existing_clip.get("references") or (),
            clip_frames_in=preview_frames,
            clip_chained_in=target_chained,
            clip_cont_in=preview_cont,
        )

        reroll_prompt = _build_reroll_compiler_prompt(
            channel_manifest=eff_manifest,
            draft=validated_draft,
            target_clip_index=target_idx,
            instruction=instruction,
            subjects=subjects,
            sets=sets,
            items=items,
            styles=styles,
            voices=(
                []
                if is_dialogue_track_locked(pre_norm_target_dt)
                else (
                    _normalize_voice_inputs(request.get("voices") or [])
                    if request.get("voices")
                    else existing_clip_voices
                )
            ),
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
            dialogue_track=pre_norm_target_dt,
            voice_mode=target_voice_mode,
            voice_swap=norm_target_vswap,
            situation_override=effective_situation if req_situation is not None else None,
            include_system_prompt=(backend == "agy-local"),
        )
        if backend == "agy-local":
            raw_req_timeout = request.get("timeout_sec")
            eff_reroll_timeout: Optional[float] = (
                float(raw_req_timeout)
                if raw_req_timeout not in (None, "") and float(raw_req_timeout) > 0.0
                else CLIP_REROLL_TIMEOUT_SEC
            )
            if agy_runner_fn is not None:
                raw_out = agy_runner_fn(
                    prompt=reroll_prompt,
                    schema=CLIP_REROLL_JSON_SCHEMA,
                    timeout_sec=eff_reroll_timeout,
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
                    timeout_sec=eff_reroll_timeout,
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

        # Clip-local reference binding: always preserve the target clip's own ordered `references`
        # instead of feeding cross-clip union `validated_draft["assets"]` back into `_assign_clip_references`.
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
        norm_target_dt = _finalize_reroll_dialogue_track(
            target_raw_dt,
            clip_refs_in=refs,
            clip_frames_in=c_frames,
            clip_chained_in=target_chained,
            clip_cont_in=c_cont,
        )
        planned_reroll_voices = (
            []
            if (is_dialogue_track_locked(norm_target_dt) or target_voice_mode == "voice_swap")
            else (
                list(rc.get("voice_references") or [])
                if isinstance(rc.get("voice_references"), list)
                else copy.deepcopy(existing_clip_voices)
            )
        )
        hydrated_prompt, soundscape_out, spoken, words, active_voices = _build_clip_ref2va_prompt(
            rc,
            refs=refs,
            voice_refs=planned_reroll_voices,
            subjects=subjects,
            items=items,
            sets=sets,
            styles=styles,
            render_profile=render_profile,
            dialogue_mode=eff_clip_dialogue,
            music_mode=music_mode,
            visual_style=eff_visual_style,
            prune_unused_voices=(False if (is_dialogue_track_locked(norm_target_dt) or target_voice_mode == "voice_swap") else (not bool(existing_clip_voices))),
            verbatim=False,
            chain_from_previous=target_chained,
            visible_duration_sec=c_dur,
            clip_local_slots=True,
            window_duration_sec=c_window_dur,
            overlap_frames=c_ov_frames,
            dialogue_track=norm_target_dt,
            voice_mode=target_voice_mode,
            voice_swap=norm_target_vswap,
            operator_text=reroll_scene_hint,
            enforce_appearance_neutrality=True,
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
            "chain_from_previous": target_chained,
            "continuation": c_cont,
            "seed": new_seed,
            "prompt": hydrated_prompt,
            "dialogue_mode": "dialogue_allowed" if (active_voices or is_dialogue_track_locked(norm_target_dt) or target_voice_mode == "voice_swap") else eff_clip_dialogue,
            "voice_mode": target_voice_mode,
            "voice_swap": norm_target_vswap,
            "room_acoustics_preset": target_acoustics_res["requested_preset"],
            "room_acoustics_resolved": target_acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": refs,
            "voice_references": active_voices,
            "style_signature": str(eff_visual_style.get("signature") or ""),
        }
        if norm_target_dt is not None:
            new_clip["dialogue_track"] = norm_target_dt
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

    final_draft = validate_episode_manifest(updated_draft, strict_profile=True)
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

        if raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint or obj_hint.startswith("refs/styles/"):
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
    previous_clip: Optional[Mapping[str, Any]] = None,
    chain_run_prior_frames: int = 0,
    continuation: Optional[Mapping[str, Any]] = None,
    strict_canonical_frames: bool = True,
    compiler_backend: str = "agy-local",
    timeout_sec: Optional[float] = None,
    repo_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    config: Optional[Mapping[str, Any]] = None,
    channel_manifest: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a single clip for the Seed-Bank-Free Custom Clip Builder & Public `+ Create`:
      - Enforces strict frame presets (`{124, 243, 362}` by default; fails fast `> 362` with
        `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`, never silently snapping/clamping).
      - Supports unlimited `clip_index >= 1` and unlimited continuous chains (`chain_run_prior_frames`
        retained strictly as a backward-compatible no-op until Part 2 updates `films.py`).
      - Enforces Clip #1 chaining ban (`INVALID_CHAIN_ON_FIRST_CLIP`), Choice A `39f`/`51m` relay grid
        (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` / `INVALID_RELAY_CONTINUATION_GRID`), and
        `Chain ON + Start Frame` exclusion (`CHAIN_START_FRAME_CONFLICT`) before any LLM call.
      - Enforces MiniMax-H3 caps (`1..9` visual, `0..3` voice <= 15s, <= 12 total) and
        per-image bridging roles (`reference` / `start_frame` / `middle_frame` / `end_frame`).
      - Verbatim mode (`verbatim=True`): `<= 200 ms`, 0 LLM calls.
    """
    _ = repo_dir
    _ = chain_run_prior_frames
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    cid = validate_channel_id(channel_id)

    # 1. Fail-Fast Temporal & Chaining Gates (BEFORE any LLM call)
    c_idx = max(1, int(clip_index or 1))
    is_chained = bool(chain_from_previous)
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

    # 2. Hard MiniMax-H3 Reference Caps Gate (HTTP 400 on overflow/missing)
    req_dialogue_locked = is_dialogue_track_locked(dialogue_track)
    validate_clip_reference_caps(visual_references, () if req_dialogue_locked else voice_references)

    situation_text = str(situation or "").strip()
    raw_prompt_text = str(raw_prompt or "").strip()
    if verbatim:
        if not raw_prompt_text and not situation_text:
            raise FilmsValidationError(
                "EMPTY_CLIP_PROMPT",
                "Provide a raw clip prompt (or situation description) when Verbatim mode is enabled.",
                status_code=400,
            )
    else:
        if not situation_text and not raw_prompt_text:
            raise FilmsValidationError(
                "EMPTY_SITUATION",
                "Describe this clip's situation in plain English before compiling (or switch to Verbatim mode).",
                status_code=400,
            )

    # 3. Deterministic Slot Binding, FS-046 Pre-LLM Voice/Acoustics/Resolution Gates & Layout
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
    eff_voice_mode = resolve_clip_voice_mode(
        voice_mode,
        visual_references=bound_refs,
        voice_references=() if req_dialogue_locked else voice_references,
        dialogue_track=dialogue_track,
        voice_swap=voice_swap,
    )
    if eff_voice_mode == "precision_override" and not req_dialogue_locked:
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"Clip {c_idx}: voice_mode='precision_override' requires dialogue_track.mode='voice_studio_locked'.",
            status_code=400,
            details={"clip_index": c_idx, "voice_mode": eff_voice_mode},
        )
    if eff_voice_mode == "voice_swap":
        if req_dialogue_locked:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"Clip {c_idx}: voice_mode='voice_swap' cannot be combined with dialogue_track.mode='voice_studio_locked'.",
                status_code=400,
                details={"clip_index": c_idx, "voice_mode": eff_voice_mode},
            )
        if voice_references:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"Clip {c_idx}: voice_mode='voice_swap' forbids legacy voice_references (<Audio N>).",
                status_code=400,
                details={"clip_index": c_idx, "voice_mode": eff_voice_mode},
            )
    norm_voice_swap = validate_clip_voice_swap(
        voice_swap,
        visual_references=bound_refs,
        voice_mode=eff_voice_mode,
        clip_index=c_idx,
    )
    dialogue_guard_text = " ".join(p for p in (situation_text, raw_prompt_text) if p)
    if eff_voice_mode == "voice_swap":
        validate_voice_swap_dialogue_present(
            dialogue_guard_text,
            voice_swap=norm_voice_swap,
            clip_index=c_idx,
        )
    acoustics_scene_hint = (
        situation_text
        if situation_text
        else (raw_prompt_text if (raw_prompt_text and not is_ref2va_prompt(raw_prompt_text)) else "")
    )
    clip_scene_hint = dialogue_guard_text
    acoustics_res = resolve_room_acoustics_preset(room_acoustics_preset, scene_text=acoustics_scene_hint)
    norm_dialogue_track = validate_dialogue_track(
        dialogue_track,
        visual_references=bound_refs,
        num_frames=c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
        channel_id=cid,
        clip_index=c_idx,
        require_assembled=False,
        room_acoustics_preset=acoustics_res["requested_preset"],
        scene_text=acoustics_scene_hint,
    )
    clip_dialogue_locked = is_dialogue_track_locked(norm_dialogue_track)
    bound_voices = (
        []
        if (clip_dialogue_locked or eff_voice_mode == "voice_swap")
        else (normalize_voice_references(voice_references, visual_references=bound_refs) if voice_references else [])
    )
    style_subject_slots = list(layout["style_subject_slots"])

    # 4. Resolve visual style, render profile (auto-Base on stylized & talking clips), aspect ratio, toggles, camera, and seed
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
    validated_dialogue = validate_dialogue_mode(dialogue_mode, field_label="dialogue_mode") or "non_verbal_only"
    eff_dialogue = "dialogue_allowed" if (bound_voices or clip_dialogue_locked or eff_voice_mode == "voice_swap") else validated_dialogue

    resolved_rp = resolve_effective_render_profile_for_style(
        render_profile,
        visual_style=eff_visual_style,
        steps=steps,
        channel_id=cid,
        env=eff_env,
        strict=True,
        has_precision_override=(eff_voice_mode == "precision_override"),
        has_talking_clips=(eff_dialogue == "dialogue_allowed"),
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

    cam_bank = list(camera_styles_bank or [])
    if not cam_bank and isinstance(channel_manifest, Mapping) and isinstance(channel_manifest.get("camera_styles"), list):
        cam_bank = list(channel_manifest["camera_styles"])
    if not cam_bank:
        cam_bank = get_default_knightcore_camera_styles()

    selected_cam: Optional[Dict[str, Any]] = None
    camera_explicitly_changed = False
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

    # 5. Fast Path: Verbatim Mode (<= 200 ms, 0 LLM calls, dedicated style_opening cleanly above [Shot 1])
    if verbatim:
        verbatim_body = raw_prompt_text or situation_text
        verbatim_style_opening = build_default_style_opening(eff_visual_style, style_ref_slots=style_subject_slots)
        if not is_ref2va_prompt(verbatim_body):
            # Ensure all non-style normal `<Subject 1..S>` tokens appear cleanly (keyframes are anchored in format_ref2va_prompt)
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
        hydrated_prompt, soundscape_out, spoken, words, active_voices = _build_clip_ref2va_prompt(
            {
                "prompt": verbatim_body if is_ref2va_prompt(verbatim_body) else "",
                "style_opening": verbatim_style_opening,
                "detailed_description": "" if is_ref2va_prompt(verbatim_body) else verbatim_body,
                "summary": clean_verbatim_summary,
                "overall_soundscape": "Natural ambient room tone and diegetic physical sounds matching the visible action.",
            },
            refs=bound_refs,
            voice_refs=bound_voices,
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
            dialogue_track=norm_dialogue_track,
            voice_mode=eff_voice_mode,
            voice_swap=norm_voice_swap,
            operator_text=clip_scene_hint,
            enforce_appearance_neutrality=True,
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
            "chain_from_previous": is_chained,
            "continuation": c_continuation,
            "seed": c_seed,
            "prompt": hydrated_prompt,
            "dialogue_mode": "dialogue_allowed" if (active_voices or clip_dialogue_locked or eff_voice_mode == "voice_swap") else eff_dialogue,
            "voice_mode": eff_voice_mode,
            "voice_swap": norm_voice_swap,
            "room_acoustics_preset": acoustics_res["requested_preset"],
            "room_acoustics_resolved": acoustics_res,
            "needs_recompile": False,
            "recompile_reason": "",
            "situation": situation_text or raw_prompt_text,
            "spoken_dialogue": spoken,
            "spoken_word_count": words,
            "references": bound_refs,
            "voice_references": active_voices,
            "style_signature": str(eff_visual_style.get("signature") or ""),
        }
        if norm_dialogue_track is not None:
            clip_dict["dialogue_track"] = norm_dialogue_track
        if selected_cam:
            clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
            clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
        clip_dict["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_dict)
        return {
            "ok": True,
            "clip": clip_dict,
            "visual_style": eff_visual_style,
            "render_profile": resolved_rp,
            "ref_image_size": eff_ref_image_size,
            "ref_image_max_edge_px": eff_max_edge_px,
            "compile_ms": int(round(elapsed_ms)),
            "latency_ms": elapsed_ms,
            "compiler_backend": "verbatim",
            "verbatim": True,
            "voice_ref_advisories": list((norm_voice_swap or {}).get("voice_ref_advisories") or []),
            "compiler_telemetry": {
                "backend": "verbatim",
                "latency_ms": elapsed_ms,
                "verbatim": True,
                "level2_enabled": False,
            },
        }

    # 6. Plain Headless `agy` / Gemini / Warm Qwen Single-Clip Mode (1 LLM call, contradiction-free inputs)
    backend = str(compiler_backend or "agy-local").strip().lower()
    if backend not in COMPILER_BACKENDS:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler_backend '{backend}'. Choose one of: {', '.join(COMPILER_BACKENDS)}.",
            status_code=400,
        )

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
    voice_slot_block = (
        "ATTACHED VOICE REFERENCES (EXACT `<Audio 1..M>` BINDINGS):\n"
        + "\n".join(_format_voice_slot_for_llm(v) for v in bound_voices)
        if bound_voices
        else ""
    )
    dialogue_instructions = _build_dialogue_instructions(
        eff_dialogue,
        bound_voices,
        num_frames=c_frames,
        chain_from_previous=is_chained,
        continuation=c_continuation,
        dialogue_track=norm_dialogue_track,
        voice_mode=eff_voice_mode,
        voice_swap=norm_voice_swap,
    )
    raw_cam_text = (
        str(selected_cam.get("text") or selected_cam.get("label") or "").strip()
        if selected_cam
        else "Candid handheld view with clear action readability"
    )
    eff_cam_text = translate_camera_style_for_style(raw_cam_text, eff_visual_style)
    cam_line = f"- Camera Framing: {eff_cam_text}"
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

    user_prompt = (
        f"CHANNEL: {cid}\n"
        f"{style_block}\n\n"
        f"AESTHETICS (`aesthetics.md`):\n{eff_aesthetics}{continuity_section}{start_frame_section}\n\n"
        f"CLIP SPECIFICATION ({'CHAINED CONTINUATION' if is_chained else 'INDEPENDENT SINGLE'} CLIP #{c_idx}):\n"
        f"- Frame & Visible Duration: {c_frames}f preset ({c_dur:.2f}s visible @ {CLIP_FPS}fps, {frame_w}x{frame_h} {eff_ar}; "
        f"{cut_range_desc})\n"
        f"{chain_spec_line}"
        f"{cam_line}\n"
        f"{music_rule}\n\n"
        f"{dialogue_instructions}\n\n"
        f"{slot_header_note}\n"
        + "\n".join(ref_lines)
        + (f"\n\n{voice_slot_block}" if voice_slot_block else "")
        + f"\n\nSITUATION FOR THIS CLIP:\n{situation_text or raw_prompt_text}\n\n"
        "Return strict JSON matching the schema: "
        '{"clip": {"clip_index": '
        f"{c_idx}, \"num_frames\": {c_frames}, \"subject_definitions\": [\"...\"], \"summary\": \"...\", "
        '"retention_analysis": ["..."], "style_opening": "...", '
        '"detailed_description": "[Shot 1] ...", "overall_soundscape": "..."}}.'
    )

    eff_agy_timeout: Optional[float] = (
        max(5.0, float(timeout_sec))
        if timeout_sec is not None and float(timeout_sec) > 0.0
        else None
    )
    if backend == "agy-local":
        full_prompt = f"{MINIMAX_H3_REF2VA_SYSTEM_PROMPT}\n\n{user_prompt}"
        if agy_runner_fn is not None:
            raw_out = agy_runner_fn(
                prompt=full_prompt,
                schema=SINGLE_CLIP_COMPILE_JSON_SCHEMA,
                timeout_sec=eff_agy_timeout,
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
                timeout_sec=eff_agy_timeout,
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
        dialogue_track=norm_dialogue_track,
        voice_mode=eff_voice_mode,
        voice_swap=norm_voice_swap,
        operator_text=clip_scene_hint,
        enforce_appearance_neutrality=True,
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
        "chain_from_previous": is_chained,
        "continuation": c_continuation,
        "seed": c_seed,
        "prompt": hydrated_prompt,
        "dialogue_mode": "dialogue_allowed" if (active_voices or clip_dialogue_locked or eff_voice_mode == "voice_swap") else eff_dialogue,
        "voice_mode": eff_voice_mode,
        "voice_swap": norm_voice_swap,
        "room_acoustics_preset": acoustics_res["requested_preset"],
        "room_acoustics_resolved": acoustics_res,
        "needs_recompile": False,
        "recompile_reason": "",
        "situation": situation_text or raw_prompt_text,
        "spoken_dialogue": spoken,
        "spoken_word_count": words,
        "references": bound_refs,
        "voice_references": active_voices,
        "style_signature": str(eff_visual_style.get("signature") or ""),
    }
    if norm_dialogue_track is not None:
        clip_dict["dialogue_track"] = norm_dialogue_track
    if selected_cam:
        clip_dict["camera_style_id"] = str(selected_cam.get("id") or "")
        clip_dict["camera_style_label"] = str(selected_cam.get("label") or "")
    clip_dict["compiled_input_hash"] = compute_clip_compile_fingerprint(clip_dict)

    return {
        "ok": True,
        "clip": clip_dict,
        "visual_style": eff_visual_style,
        "render_profile": resolved_rp,
        "ref_image_size": eff_ref_image_size,
        "ref_image_max_edge_px": eff_max_edge_px,
        "compile_ms": int(round(elapsed_ms)),
        "latency_ms": round(float(elapsed_ms), 2),
        "compiler_backend": backend,
        "verbatim": False,
        "voice_ref_advisories": list((norm_voice_swap or {}).get("voice_ref_advisories") or []),
        "compiler_telemetry": {
            "backend": backend,
            "latency_ms": round(float(elapsed_ms), 2),
            "verbatim": False,
            "level2_enabled": True,
        },
    }
