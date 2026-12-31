"""
platodoom/character_swap.py — Greenfield Video-to-Video Character Swap V1.5 Domain Model,
Local FFprobe Video Inspection & First-Frame Thumbnail Extractor, H3 Relay 2.0 Canvas &
Window Geometry Planners, Strict Safety Guards, and Dedicated 6-Section Video-Editing
Prompt-Refiner (`agy-local` / Warm-Only `qwen3.8-27b` / Instant Verbatim).

Strictly aligned with upstream primary contracts:
  - Adapter: `akatz-ai/MiniMax-H3-Character-Swap-LoRA` (`h3_character_swap_v1.5.safetensors`)
  - 8-Step Companion Turbo: `lightx2v/Minimax-h3-Turbo` (`minimax_h3_fl2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors`)
  - Masking: `Comfy-Org/sam3.1` (`checkpoints/sam3.1_multiplex_fp16.safetensors`)
  - Timeline & Mask Nodes: `github.com/akatz-ai/h3-relay` (H3 Relay 2.0)

Zero third-party Python dependencies (pure standard library + local `ffprobe`/`ffmpeg`).
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.films import (
    FilmsError,
    FilmsValidationError,
    MAX_VIDEO_UPLOAD_FILE_BYTES,
    sanitize_reference_filename,
)
from platodoom.visual_styles import (
    FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS,
    VALID_VISUAL_RETENTION_MARKERS,
    build_default_retention_explanation,
    normalize_visual_retention_mode,
)

# ---------------------------------------------------------------------------
# Authoritative Upstream Model & Hardware Constants
# ---------------------------------------------------------------------------
CHANNEL_KIND_REF2VA: str = "ref2va"
CHANNEL_KIND_CHARACTER_SWAP: str = "character_swap"
VALID_CHANNEL_KINDS: Tuple[str, ...] = (CHANNEL_KIND_REF2VA, CHANNEL_KIND_CHARACTER_SWAP)
CHARACTER_SWAP_CHANNEL_ID: str = "character-swap"

CHARACTER_SWAP_V15_REPO: str = "akatz-ai/MiniMax-H3-Character-Swap-LoRA"
CHARACTER_SWAP_V15_FILENAME: str = "h3_character_swap_v1.5.safetensors"
CHARACTER_SWAP_V15_SHA256: str = "8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f"
CHARACTER_SWAP_V15_SIZE_BYTES: int = 155_110_792

FL2V_TURBO_8STEP_REPO: str = "lightx2v/Minimax-h3-Turbo"
FL2V_TURBO_8STEP_FILENAME: str = "minimax_h3_fl2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"

SAM31_REPO: str = "Comfy-Org/sam3.1"
SAM31_CHECKPOINT_REL: str = "checkpoints/sam3.1_multiplex_fp16.safetensors"

CHARACTER_SWAP_NOTEBOOK_NAME: str = "MiniMax_H3_Character_Swap.ipynb"
CHARACTER_SWAP_BACKING_NOTEBOOK: str = f"notebooks/{CHARACTER_SWAP_NOTEBOOK_NAME}"

DEFAULT_SWAP_RENDER_PROFILE_ID: str = "swap_turbo_8step"
VALID_SWAP_EXECUTION_MODES: Tuple[str, ...] = ("full_swap", "mask_preview_only")
VALID_SWAP_RESOLUTION_CAPS: Tuple[str, ...] = ("768", "480")
VALID_SAM_SELECTIONS: Tuple[str, ...] = ("largest", "index")
VALID_SWAP_STYLES: Tuple[str, ...] = ("true_replace", "meld")
DEFAULT_SWAP_STYLE: str = "true_replace"
VALID_REF_IMAGE_SIZES: Tuple[str, ...] = ("max", "match")


def normalize_swap_style(
    raw: Any,
    *,
    default: str = DEFAULT_SWAP_STYLE,
    strict: bool = False,
) -> str:
    """Normalize swap fidelity mode (`true_replace` or `meld`)."""
    if raw is None or str(raw).strip() == "":
        return default
    cleaned = re.sub(r"[\s-]+", "_", str(raw).strip().lower())
    if cleaned in VALID_SWAP_STYLES:
        return cleaned
    if strict:
        raise FilmsValidationError(
            "INVALID_SWAP_STYLE",
            f"Unsupported swap_style {raw!r}. Choose 'true_replace' or 'meld'.",
            status_code=400,
        )
    return default


def ref_image_size_for_swap_style(swap_style: str) -> str:
    """Map swap fidelity mode to native MiniMaxH3ReferenceToVideo `ref_image_size`."""
    style = normalize_swap_style(swap_style, default=DEFAULT_SWAP_STYLE, strict=True)
    return "max" if style == "true_replace" else "match"


def normalize_ref_image_size(
    raw: Any,
    *,
    swap_style: str = DEFAULT_SWAP_STYLE,
    strict: bool = True,
) -> str:
    """Validate explicit `ref_image_size` (`max` or `match`) or derive from `swap_style`."""
    if raw is None or str(raw).strip() == "":
        return ref_image_size_for_swap_style(swap_style)
    cleaned = str(raw).strip().lower()
    if cleaned in VALID_REF_IMAGE_SIZES:
        return cleaned
    if strict:
        raise FilmsValidationError(
            "INVALID_REF_IMAGE_SIZE",
            f"Unsupported ref_image_size {raw!r}. Choose 'max' or 'match'.",
            status_code=400,
        )
    return ref_image_size_for_swap_style(swap_style)

SWAP_FPS: int = 24
SWAP_WINDOW_FRAMES: int = 124
SWAP_HISTORY_FRAMES: int = 18
SWAP_MIN_DURATION_SEC: float = 0.5
SWAP_LONG_CLIP_ADVISORY_SEC: float = 30.0
SWAP_MAX_FRAMES: int = 3592  # Largest 17n+5 within H3's 3600 limit
SWAP_PIXEL_BUDGETS: Dict[str, int] = {"480": 500_000, "768": 1_000_000}
_H3_WINDOWS: Tuple[int, ...] = tuple(range(22, 363, 17))
_H3_HISTORY: Tuple[int, ...] = (0, 1, *range(18, 342, 17))

DEFAULT_SWAP_INSTRUCTION: str = (
    "Replace the selected person in <Video 1> with the character in <Picture 1>. "
    "Keep the reference character's face, hair and clothing. "
    "Follow the source performance's pose, gaze, expression and movement. "
    "Preserve the scene and the other people."
)

DEFAULT_SAM_CONFIG: Dict[str, Any] = {
    "target_description": "person",
    "selection": "largest",
    "index": 0,
    "expansion_px": 64,
    "detect_threshold": 0.35,
    "track_threshold": 0.50,
    "recover_empty_frames": True,
}

# Forbidden legacy / cross-adapter artifacts on Character Swap channels
_FORBIDDEN_SWAP_LORA_MARKERS: Tuple[str, ...] = (
    "h3-realism-people-t2v-i2v-r2v",
    "h3_realism",
    "h3_character_swap_pro4500_1000",
    "minimax_h3_ref2v_turbo",
    "turbo_4step",
    "4step",
    "pika_h3_flex",
)

SWAP_SECTION_HEADERS: Tuple[str, ...] = (
    "subject_definitions:",
    "summary:",
    "retention_analysis:",
    "detailed_description:",
    "overall_soundscape:",
    "non_diegetic_music:",
)

CHARACTER_SWAP_RENDER_PROFILES: Dict[str, Dict[str, Any]] = {
    "swap_turbo_8step": {
        "profile_id": "swap_turbo_8step",
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "display_label": "8-Step FL2V Turbo (Relay 2.0 + SAM 3.1)",
        "short_label": "8-Step Swap Turbo · Relay+SAM",
        "lora_pill": "Swap V1.5 + FL2V Turbo8",
        "workflow_mode": "swap_turbo_8step",
        "backing_notebook": CHARACTER_SWAP_BACKING_NOTEBOOK,
        "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
        "lora_repo": CHARACTER_SWAP_V15_REPO,
        "lora_filename": CHARACTER_SWAP_V15_FILENAME,
        "lora_sha256": CHARACTER_SWAP_V15_SHA256,
        "lora_size_bytes": CHARACTER_SWAP_V15_SIZE_BYTES,
        "lora_strength": 1.0,
        "use_fl2v_turbo": True,
        "turbo_lora_repo": FL2V_TURBO_8STEP_REPO,
        "turbo_lora_filename": FL2V_TURBO_8STEP_FILENAME,
        "turbo_lora_strength": 1.0,
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 8,
        "cfg": 1.0,
        "sampler": "er_sde",
        "scheduler": "normal",
        "shift_video": 12.0,
        "shift_audio": 3.0,
        "eta_a100": "~1–2 min/window",
        "eta_l4": "~2.5–4 min/window",
        "is_default": True,
    },
    "swap_hero_30step": {
        "profile_id": "swap_hero_30step",
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "display_label": "30-Step Un-Distilled (Relay 2.0 + SAM 3.1)",
        "short_label": "30-Step Swap Hero · Relay+SAM",
        "lora_pill": "Swap V1.5 Only · 30-Step",
        "workflow_mode": "swap_hero_30step",
        "backing_notebook": CHARACTER_SWAP_BACKING_NOTEBOOK,
        "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
        "lora_repo": CHARACTER_SWAP_V15_REPO,
        "lora_filename": CHARACTER_SWAP_V15_FILENAME,
        "lora_sha256": CHARACTER_SWAP_V15_SHA256,
        "lora_size_bytes": CHARACTER_SWAP_V15_SIZE_BYTES,
        "lora_strength": 1.0,
        "use_fl2v_turbo": False,
        "turbo_lora_repo": "",
        "turbo_lora_filename": "",
        "turbo_lora_strength": 0.0,
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 30,
        "cfg": 1.0,
        "sampler": "res_multistep",
        "scheduler": "beta",
        "shift_video": 12.0,
        "shift_audio": 3.0,
        "eta_a100": "~7–9 min/window",
        "eta_l4": "~14–18 min/window",
        "is_default": False,
    },
}

_SWAP_PROFILE_ALIASES: Dict[str, str] = {
    "swap_turbo_8step": "swap_turbo_8step",
    "swap_turbo": "swap_turbo_8step",
    "fl2v_turbo_8step": "swap_turbo_8step",
    "swap_8step": "swap_turbo_8step",
    "swap_hero_30step": "swap_hero_30step",
    "swap_hero": "swap_hero_30step",
    "swap_30step": "swap_hero_30step",
    "swap_undistilled_30step": "swap_hero_30step",
}

_REF2VA_PROFILE_IDS: frozenset[str] = frozenset(
    {
        "realism_30step",
        "turbo_8step",
        "final_30step_realism",
        "draft_turbo_8step",
        "final_20step_realism",
        "pika_flex_6step_realism",
        "turbo_4step",
        "draft_turbo_4step",
    }
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_character_swap_render_profiles() -> List[Dict[str, Any]]:
    """Returns the 2 canonical Character Swap V1.5 render profiles in deterministic order."""
    return [
        copy.deepcopy(CHARACTER_SWAP_RENDER_PROFILES["swap_turbo_8step"]),
        copy.deepcopy(CHARACTER_SWAP_RENDER_PROFILES["swap_hero_30step"]),
    ]


def resolve_character_swap_profile(
    profile_id: Any = None,
    *,
    workflow_mode: Optional[str] = None,
    use_fl2v_turbo: Optional[bool] = None,
    use_realism_lora: Optional[bool] = None,
    realism_lora_strength: Optional[float] = None,
    lora_filename: Optional[str] = None,
    turbo_lora_filename: Optional[str] = None,
    turbo_lora_repo: Optional[str] = None,
    steps: Optional[int] = None,
    strict: bool = True,
) -> Dict[str, Any]:
    """
    Resolves and strictly validates a Character Swap V1.5 render profile.
    Enforces ALL hard safety invariants fail-fast (`HTTP 400 FORBIDDEN_PROFILE_COMBO`):
      - Rejects Ref2VA episode profiles (`realism_30step`, `turbo_8step`) on Character Swap channels.
      - Rejects Realism LoRA (`use_realism_lora=True`, `realism_lora_strength > 0`).
      - Rejects V1 Character Swap LoRA stacking, Ref2V Turbo v1.1, and 4-step Turbo.
      - Rejects any Turbo adapter on `swap_hero_30step`.
      - Rejects wrong `Comfy-Org/MiniMax-H3` repository for FL2V Turbo (must be `lightx2v/Minimax-h3-Turbo`).
    """
    if isinstance(profile_id, Mapping):
        rp_map = profile_id
        profile_id = rp_map.get("profile_id") or rp_map.get("render_profile_id")
        if workflow_mode is None:
            workflow_mode = rp_map.get("workflow_mode")
        if use_fl2v_turbo is None and "use_fl2v_turbo" in rp_map:
            use_fl2v_turbo = rp_map.get("use_fl2v_turbo")
        if use_realism_lora is None and "use_realism_lora" in rp_map:
            use_realism_lora = rp_map.get("use_realism_lora")
        if realism_lora_strength is None and rp_map.get("realism_lora_strength") is not None:
            realism_lora_strength = rp_map.get("realism_lora_strength")
        if lora_filename is None:
            lora_filename = rp_map.get("lora_filename")
        if turbo_lora_filename is None:
            turbo_lora_filename = rp_map.get("turbo_lora_filename")
        if turbo_lora_repo is None:
            turbo_lora_repo = rp_map.get("turbo_lora_repo")
        if steps is None and rp_map.get("steps") is not None:
            steps = rp_map.get("steps")

    if use_realism_lora is True or (realism_lora_strength is not None and float(realism_lora_strength) > 0.0):
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            "FORBIDDEN COMBINATION: Character Swap channels MUST NEVER load Realism LoRA (`h3-realism-people-t2v-i2v-r2v.safetensors`) or inject `r34l1sm`.",
            status_code=400,
        )

    for candidate_name in (lora_filename, turbo_lora_filename):
        if candidate_name:
            low_n = str(candidate_name).strip().lower()
            for marker in _FORBIDDEN_SWAP_LORA_MARKERS:
                if marker in low_n:
                    raise FilmsValidationError(
                        "FORBIDDEN_PROFILE_COMBO",
                        f"FORBIDDEN ADAPTER '{candidate_name}' on Character Swap V1.5 channel. "
                        f"Only '{CHARACTER_SWAP_V15_FILENAME}' (plus '{FL2V_TURBO_8STEP_FILENAME}' in 8-step FL2V Turbo mode) is allowed.",
                        status_code=400,
                    )

    if turbo_lora_repo and str(turbo_lora_repo).strip() and str(turbo_lora_repo).strip() != FL2V_TURBO_8STEP_REPO:
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            f"FL2V Turbo 8-step LoRA must be fetched from '{FL2V_TURBO_8STEP_REPO}', not '{turbo_lora_repo}'.",
            status_code=400,
        )

    raw_id = str(profile_id or workflow_mode or "").strip().lower()
    if raw_id in _REF2VA_PROFILE_IDS:
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            f"Ref2VA episode profile '{raw_id}' is forbidden on Character Swap channels. "
            "Choose 'swap_turbo_8step' or 'swap_hero_30step'.",
            status_code=400,
            details={"requested_profile": raw_id, "channel_kind": CHANNEL_KIND_CHARACTER_SWAP},
        )

    resolved_id: Optional[str] = None
    if raw_id:
        resolved_id = _SWAP_PROFILE_ALIASES.get(raw_id)
        if resolved_id is None:
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"Unknown Character Swap render profile '{profile_id or workflow_mode}'. "
                f"Choose one of: {', '.join(CHARACTER_SWAP_RENDER_PROFILES.keys())}.",
                status_code=400,
                details={
                    "requested_profile": raw_id,
                    "valid_profiles": list(CHARACTER_SWAP_RENDER_PROFILES.keys()),
                },
            )
    else:
        resolved_id = DEFAULT_SWAP_RENDER_PROFILE_ID

    if workflow_mode and profile_id:
        wf_mapped = _SWAP_PROFILE_ALIASES.get(str(workflow_mode).strip().lower())
        if wf_mapped and wf_mapped != resolved_id:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"Character Swap profile '{resolved_id}' does not match workflow_mode '{workflow_mode}'.",
                status_code=400,
            )

    base = copy.deepcopy(CHARACTER_SWAP_RENDER_PROFILES[resolved_id])

    if resolved_id == "swap_hero_30step":
        if strict and (use_fl2v_turbo is True or bool(turbo_lora_filename)):
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: 30-Step Un-Distilled Hero Character Swap (`swap_hero_30step`) "
                "must NOT attach any Turbo adapter (`use_fl2v_turbo=True` rejected).",
                status_code=400,
            )
        base["use_fl2v_turbo"] = False
        base["turbo_lora_repo"] = ""
        base["turbo_lora_filename"] = ""
        base["turbo_lora_strength"] = 0.0
        if steps is not None:
            try:
                steps_int = int(steps)
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError("INVALID_RENDER_PROFILE", f"steps must be an integer; got {steps!r}.") from exc
            if not (10 <= steps_int <= 60):
                raise FilmsValidationError("INVALID_RENDER_PROFILE", f"30-Step Hero steps must be between 10 and 60; got {steps_int}.")
            base["steps"] = steps_int
    else:
        # swap_turbo_8step
        if strict and use_fl2v_turbo is False:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "8-Step FL2V Turbo (`swap_turbo_8step`) requires `use_fl2v_turbo=True`. Switch to `swap_hero_30step` for un-distilled rendering.",
                status_code=400,
            )
        if turbo_lora_filename and str(turbo_lora_filename).strip() != FL2V_TURBO_8STEP_FILENAME:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"8-Step FL2V Turbo requires '{FL2V_TURBO_8STEP_FILENAME}', got '{turbo_lora_filename}'.",
                status_code=400,
            )
        base["use_fl2v_turbo"] = True
        base["steps"] = 8

    if lora_filename and str(lora_filename).strip() != CHARACTER_SWAP_V15_FILENAME:
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            f"Character Swap V1.5 requires '{CHARACTER_SWAP_V15_FILENAME}', got '{lora_filename}'.",
            status_code=400,
        )

    return base


# ---------------------------------------------------------------------------
# Upstream H3 Relay 2.0 Canvas & Adaptive Window Geometry Planners
# (Exact parity with `h3_relay/video_prep.py` and `h3_relay/planning.py`)
# ---------------------------------------------------------------------------
def compute_h3_canvas_dimensions(
    width: float,
    height: float,
    resolution: str = "768",
    *,
    preserve_aligned: bool = True,
) -> Tuple[int, int]:
    """
    Computes H3 Relay 2.0's exact 32px-aligned canvas dimensions strictly within the pixel cap
    (`768` -> <= 1,000,000 px, `480` -> <= 500,000 px) while preserving source aspect ratio.
    """
    cap = str(resolution or "768").strip()
    if cap not in SWAP_PIXEL_BUDGETS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_CAP",
            f"Resolution cap must be '768' or '480'; got {resolution!r}.",
            status_code=400,
        )
    budget = SWAP_PIXEL_BUDGETS[cap]
    if not all(math.isfinite(x) and x > 0 for x in (float(width), float(height))):
        raise FilmsValidationError("INVALID_VIDEO_DIMENSIONS", "Video has invalid display dimensions.")
    w_f, h_f = float(width), float(height)
    if preserve_aligned and w_f * h_f <= budget and int(round(w_f)) % 32 == 0 and int(round(h_f)) % 32 == 0:
        return int(round(w_f)), int(round(h_f))
    ratio = w_f / h_f
    ideal_w = math.sqrt(budget * ratio)
    ideal_h = math.sqrt(budget / ratio)
    candidates: List[Tuple[float, int, int, int]] = []
    for cand_w in range(32, min(16384, budget // 32) + 1, 32):
        max_h = min(16384, (budget // cand_w // 32) * 32)
        if max_h < 32:
            continue
        for cand_h in {
            max(32, min(max_h, int(ideal_h // 32) * 32)),
            max(32, min(max_h, math.ceil(ideal_h / 32) * 32)),
        }:
            score = math.log(cand_w / ideal_w) ** 2 + math.log(cand_h / ideal_h) ** 2
            candidates.append((score, -(cand_w * cand_h), cand_w, cand_h))
    _, _, out_w, out_h = min(candidates)
    return int(out_w), int(out_h)


def estimate_h3_relay_windows(
    source_frames: int,
    *,
    window_frames: int = SWAP_WINDOW_FRAMES,
    history_frames: int = SWAP_HISTORY_FRAMES,
) -> List[Dict[str, Any]]:
    """
    Exact pure-Python adaptive window schedule matching `h3_relay/planning.py:plan_windows`
    (`124f` window, `18f` `H-1` history overlap).
    """
    count = int(source_frames)
    if count < 1:
        return []
    count = min(count, SWAP_MAX_FRAMES)
    window = int(window_frames)
    history = int(history_frames)
    result: List[Dict[str, Any]] = []
    covered = 0
    while covered < count:
        effective_history = history if result else 0
        start = covered - (1 if effective_history else 0)
        needed = min(count - start, window)
        size = next(v for v in _H3_WINDOWS if v >= needed and v > effective_history)
        end = min(count, start + size)
        result.append(
            {
                "index": len(result),
                "source_start": start,
                "source_end_exclusive": end,
                "window_frames": size,
                "padded_tail_frames": size - (end - start),
                "history_frames": effective_history,
                "delivered_frames": end - covered,
            }
        )
        covered = end
    return result


def compute_aspect_ratio_label(width: float, height: float) -> str:
    if not (width > 0 and height > 0):
        return "unknown"
    ratio = float(width) / float(height)
    common = [
        (16 / 9, "16:9"),
        (9 / 16, "9:16"),
        (1.0, "1:1"),
        (4 / 3, "4:3"),
        (3 / 4, "3:4"),
        (3 / 2, "3:2"),
        (2 / 3, "2:3"),
        (21 / 9, "21:9"),
    ]
    for target, label in common:
        if abs(ratio - target) <= 0.04:
            return label
    g = math.gcd(int(round(width)), int(round(height))) or 1
    rw = int(round(width)) // g
    rh = int(round(height)) // g
    if rw <= 32 and rh <= 32:
        return f"{rw}:{rh}"
    return f"{ratio:.2f}:1"


def compute_video_relay_estimates(
    *,
    width: Optional[int],
    height: Optional[int],
    duration_sec: Optional[float],
) -> Dict[str, Any]:
    """Derives 24 fps frame count, 768p/480p 32px-aligned output dimensions, and Relay window count."""
    out: Dict[str, Any] = {
        "aspect_ratio": compute_aspect_ratio_label(width, height) if (width and height) else None,
        "estimated_24fps_frames": None,
        "estimated_dimensions": {},
        "estimated_window_count": None,
        "long_clip_warning": False,
        "advisories": [],
    }
    if width and height and width > 0 and height > 0:
        w768, h768 = compute_h3_canvas_dimensions(width, height, "768")
        w480, h480 = compute_h3_canvas_dimensions(width, height, "480")
        out["estimated_dimensions"] = {
            "768": [w768, h768],
            "480": [w480, h480],
        }
    if duration_sec is not None and duration_sec > 0:
        est_frames = min(SWAP_MAX_FRAMES, max(1, math.floor(float(duration_sec) * SWAP_FPS)))
        windows = estimate_h3_relay_windows(est_frames)
        win_count = len(windows)
        out["estimated_24fps_frames"] = est_frames
        out["estimated_window_count"] = win_count
        if float(duration_sec) > SWAP_LONG_CLIP_ADVISORY_SEC:
            out["long_clip_warning"] = True
            out["advisories"].append(
                f"Long clip ({duration_sec:.1f}s -> {win_count} Relay windows): "
                f"~{win_count * 1.5:.0f}m in 8-Step Turbo or ~{win_count * 8:.0f}m in 30-Step Hero on A100. "
                "Consider testing a 5.0s slice first."
            )
    return out


# ---------------------------------------------------------------------------
# Fail-Fast Local Video File Validation (`ffprobe` + First-Frame JPEG Thumb)
# ---------------------------------------------------------------------------
_HEIF_BRANDS = frozenset({b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis"})
_ISOBMFF_BOX_TYPES = frozenset({b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot"})


def _parse_ffprobe_fps(raw_rate: Any) -> Optional[float]:
    val = str(raw_rate or "").strip()
    if not val or val in ("0/0", "N/A"):
        return None
    try:
        frac = Fraction(val)
        if frac > 0:
            return round(float(frac), 3)
    except (ValueError, ZeroDivisionError):
        return None
    return None


def _extract_stream_display_dims(stream: Mapping[str, Any]) -> Tuple[int, int]:
    raw_w = int(stream.get("width") or 0)
    raw_h = int(stream.get("height") or 0)
    if raw_w <= 0 or raw_h <= 0:
        return 0, 0
    sar_str = str(stream.get("sample_aspect_ratio") or "1:1").strip()
    try:
        sar = float(Fraction(sar_str.replace(":", "/")))
        if sar <= 0:
            sar = 1.0
    except (ValueError, ZeroDivisionError):
        sar = 1.0
    w_f, h_f = raw_w * sar, float(raw_h)
    rotation = 0.0
    for sd in (stream.get("side_data_list") or []):
        if isinstance(sd, Mapping) and "rotation" in sd:
            try:
                rotation = float(sd["rotation"])
                break
            except (TypeError, ValueError):
                pass
    tags = stream.get("tags") if isinstance(stream.get("tags"), Mapping) else {}
    if rotation == 0.0 and "rotate" in tags:
        try:
            rotation = float(tags["rotate"])
        except (TypeError, ValueError):
            pass
    if round(rotation) % 180 == 90:
        w_f, h_f = h_f, w_f
    return int(round(w_f)), int(round(h_f))


def inspect_video_file_with_ffprobe(
    file_path: Path | str,
    filename: str = "video.mp4",
    *,
    max_bytes: int = MAX_VIDEO_UPLOAD_FILE_BYTES,
    extract_thumbnail: bool = True,
) -> Dict[str, Any]:
    """
    Fail-fast local video inspector operating directly on a disk file (<= 64 bytes header RAM,
    never loading 250 MiB into Python memory):
      1. Validates non-empty size <= `max_bytes`, `.mp4`/`.mov` extension, ISO-BMFF/QuickTime magic bytes,
         and rejects HEIC/HEIF masquerading files.
      2. Probes via local `ffprobe` to verify >= 1 valid video stream, duration >= 0.5s (>= 12 frames @ 24fps),
         display width/height (rotation + SAR aware), fps, and audio stream presence.
      3. Computes exact H3 Relay 2.0 32px-aligned 768p/480p dimensions and adaptive window count.
      4. Optionally extracts a first-frame JPEG thumbnail via local `ffmpeg`.
    """
    path_obj = Path(file_path)
    if not path_obj.is_file():
        raise FilmsValidationError("MISSING_FILE", f"Video file not found on disk: {path_obj}")
    size_bytes = int(path_obj.stat().st_size)
    if size_bytes <= 0:
        raise FilmsValidationError("EMPTY_FILE", "Video file is empty (0 bytes).")
    if size_bytes > int(max_bytes):
        limit_mb = int(max_bytes) / (1024 * 1024)
        raise FilmsValidationError(
            "FILE_TOO_LARGE",
            f"Video file size ({size_bytes:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
        )

    sanitized_initial = sanitize_reference_filename(filename)
    _, raw_ext = os.path.splitext(sanitized_initial)
    raw_ext_lower = raw_ext.lower()
    if raw_ext_lower and raw_ext_lower not in (".mp4", ".mov"):
        raise FilmsValidationError(
            "UNSUPPORTED_VIDEO_FORMAT",
            f"Unsupported video extension '{raw_ext_lower}'. Source performance videos must be .mp4 or .mov.",
        )

    with path_obj.open("rb") as fh:
        header = fh.read(64)

    if len(header) < 12 or header[4:8] not in _ISOBMFF_BOX_TYPES:
        raise FilmsValidationError(
            "MAGIC_BYTE_MISMATCH",
            f"File '{sanitized_initial}' does not contain valid MP4/QuickTime container magic bytes.",
        )

    box_type = header[4:8]
    major_brand = header[8:12].lower() if box_type == b"ftyp" else b""
    if major_brand in _HEIF_BRANDS:
        raise FilmsValidationError(
            "UNSUPPORTED_VIDEO_FORMAT",
            "HEIC/HEIF still images are not valid source performance videos. Upload .mp4 or .mov.",
        )

    if box_type == b"ftyp" and major_brand == b"qt  ":
        fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
    elif box_type != b"ftyp":
        if raw_ext_lower == ".mp4":
            fmt, mime_type, canonical_ext = "MP4", "video/mp4", ".mp4"
        else:
            fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
    else:
        if raw_ext_lower == ".mov":
            fmt, mime_type, canonical_ext = "MOV", "video/quicktime", ".mov"
        else:
            fmt, mime_type, canonical_ext = "MP4", "video/mp4", ".mp4"

    if raw_ext_lower:
        if fmt == "MOV" and major_brand == b"qt  " and raw_ext_lower != ".mov":
            raise FilmsValidationError(
                "MAGIC_BYTE_MISMATCH",
                f"File '{sanitized_initial}' has extension '{raw_ext_lower}' but container is QuickTime MOV.",
            )
        final_name = sanitized_initial
    else:
        final_name = sanitize_reference_filename(sanitized_initial, expected_ext=canonical_ext)

    fp_bin = shutil.which("ffprobe")
    if not fp_bin:
        raise FilmsError(
            "FFPROBE_UNAVAILABLE",
            "Local `ffprobe` binary is required to validate source performance videos. Install FFmpeg (`brew install ffmpeg`).",
            status_code=503,
        )

    try:
        probe = subprocess.run(
            [
                fp_bin,
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(path_obj),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise FilmsValidationError(
            "VIDEO_PROBE_TIMEOUT",
            f"Timed out probing video '{final_name}' via ffprobe.",
            status_code=400,
        ) from exc

    if probe.returncode != 0 or not probe.stdout.strip():
        err_snip = (probe.stderr or "").strip()[:240]
        raise FilmsValidationError(
            "INVALID_VIDEO_STREAM",
            f"File '{final_name}' failed ffprobe validation (corrupt or unsupported container): {err_snip or 'no valid streams'}.",
            status_code=400,
        )

    try:
        info = json.loads(probe.stdout)
    except Exception as exc:
        raise FilmsValidationError(
            "INVALID_VIDEO_STREAM",
            f"ffprobe returned malformed metadata for '{final_name}': {exc}",
            status_code=400,
        ) from exc

    streams = info.get("streams") or []
    video_streams = [
        s
        for s in streams
        if isinstance(s, Mapping)
        and s.get("codec_type") == "video"
        and not (isinstance(s.get("disposition"), Mapping) and int(s["disposition"].get("attached_pic") or 0) == 1)
    ]
    if not video_streams:
        raise FilmsValidationError(
            "NO_VIDEO_STREAM",
            f"File '{final_name}' contains zero valid video streams. Upload a playable .mp4 or .mov clip.",
            status_code=400,
        )

    v0 = video_streams[0]
    width, height = _extract_stream_display_dims(v0)
    if width <= 0 or height <= 0:
        raise FilmsValidationError(
            "INVALID_VIDEO_STREAM",
            f"Video '{final_name}' reported invalid video dimensions ({width}x{height}).",
            status_code=400,
        )

    fmt_block = info.get("format") if isinstance(info.get("format"), Mapping) else {}
    raw_dur = fmt_block.get("duration") or v0.get("duration")
    duration_sec: Optional[float] = None
    if raw_dur not in (None, "", "N/A"):
        try:
            d_val = float(raw_dur)
            if math.isfinite(d_val) and d_val > 0:
                duration_sec = round(d_val, 3)
        except (TypeError, ValueError):
            duration_sec = None

    if duration_sec is None or duration_sec < SWAP_MIN_DURATION_SEC:
        shown = f"{duration_sec:.2f}s" if duration_sec is not None else "0.00s"
        raise FilmsValidationError(
            "VIDEO_TOO_SHORT",
            f"Video '{final_name}' is too short ({shown}). Source videos must be at least {SWAP_MIN_DURATION_SEC:.1f}s (>= 12 frames at 24 fps).",
            status_code=400,
            details={"duration_sec": duration_sec, "min_duration_sec": SWAP_MIN_DURATION_SEC},
        )

    fps = _parse_ffprobe_fps(v0.get("avg_frame_rate")) or _parse_ffprobe_fps(v0.get("r_frame_rate")) or float(SWAP_FPS)
    audio_streams = [s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"]
    has_audio = len(audio_streams) > 0

    relay_est = compute_video_relay_estimates(width=width, height=height, duration_sec=duration_sec)
    advisories = list(relay_est["advisories"])
    if not has_audio:
        advisories.append("Silent source video (silent audio conditioning will be supplied automatically).")

    thumbnail_jpeg: Optional[bytes] = None
    if extract_thumbnail:
        ff_bin = shutil.which("ffmpeg")
        if ff_bin:
            try:
                tproc = subprocess.run(
                    [
                        ff_bin,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-nostdin",
                        "-i",
                        str(path_obj),
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale='min(480,iw)':-2",
                        "-q:v",
                        "4",
                        "-f",
                        "image2pipe",
                        "-vcodec",
                        "mjpeg",
                        "-",
                    ],
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                if tproc.returncode == 0 and len(tproc.stdout) >= 128 and tproc.stdout[:2] == b"\xff\xd8":
                    thumbnail_jpeg = tproc.stdout
            except Exception:
                thumbnail_jpeg = None

    return {
        "ok": True,
        "format": fmt,
        "mime_type": mime_type,
        "filename": final_name,
        "size_bytes": size_bytes,
        "width": width,
        "height": height,
        "duration_sec": duration_sec,
        "fps": fps,
        "has_audio": has_audio,
        "aspect_ratio": relay_est["aspect_ratio"],
        "estimated_24fps_frames": relay_est["estimated_24fps_frames"],
        "estimated_dimensions": relay_est["estimated_dimensions"],
        "estimated_window_count": relay_est["estimated_window_count"],
        "long_clip_warning": relay_est["long_clip_warning"],
        "advisories": advisories,
        "thumbnail_jpeg": thumbnail_jpeg,
    }


# ---------------------------------------------------------------------------
# Dedicated Character Swap Prompt-Refiners (Dynamic Disk Prompts — FS-050 §3.1)
#   - `true_replace` (Default): short, direct 1-2 sentence native LoRA V1.5 prompt
#   - `meld`: Akatz's 6-section `[video editing + reference generation]` prompt
# (Completely Separate from `knightcore` / Ref2VA Episode Compiler)
# ---------------------------------------------------------------------------
CHARACTER_SWAP_TRUE_REPLACE_PROMPT_FILENAME: str = "character_swap_true_replace.md"
CHARACTER_SWAP_REFINER_PROMPT_FILENAME: str = "character_swap_refiner.md"
DEFAULT_SWAP_COMPILER_BACKEND: str = "auto"

CHARACTER_SWAP_TRUE_REPLACE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string"},
    },
    "required": ["prompt"],
    "additionalProperties": True,
}

CHARACTER_SWAP_COMPILE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "lead_line": {"type": "string"},
        "subject_1_def": {"type": "string"},
        "subject_2_def": {"type": "string"},
        "video_1_def": {"type": "string"},
        "summary": {"type": "string"},
        "detailed_description": {"type": "string"},
        "overall_soundscape": {"type": "string"},
        "non_diegetic_music": {"type": "string"},
    },
    "required": [
        "lead_line",
        "subject_1_def",
        "subject_2_def",
        "video_1_def",
        "summary",
        "detailed_description",
        "overall_soundscape",
        "non_diegetic_music",
    ],
    "additionalProperties": True,
}

_R34L1SM_RE = re.compile(r"\br34l1sm\b[\.,:]*[ \t]*", flags=re.IGNORECASE)
_VIDEO_1_RE = re.compile(r"<\s*Video\s+1\s*>", flags=re.IGNORECASE)
_PICTURE_1_RE = re.compile(r"<\s*Picture\s+1\s*>", flags=re.IGNORECASE)
_SWAP_SUBJECT_1_RE = re.compile(r"<\s*Subject\s+1\s*>", flags=re.IGNORECASE)
_SWAP_RET_MARKER_RE = re.compile(r"^([a-z][a-z0-9_]*)\b", flags=re.IGNORECASE)


def validate_swap_retention_mode(
    raw: Any,
    *,
    field_label: str = "Character reference (<Picture 1>) retention_mode",
) -> str:
    """Validate optional manual visual retention mode on Character Swap `<Picture 1>`."""
    try:
        return normalize_visual_retention_mode(raw, allow_auto=True)
    except ValueError as exc:
        raise FilmsValidationError(
            "INVALID_RETENTION_MODE",
            f"{field_label}: {exc}",
            status_code=400,
            details={"field": field_label, "invalid_value": raw},
        ) from exc


def resolve_swap_subject_retention_marker(raw_mode: Any) -> Tuple[str, str]:
    """Return `(normalized_mode, locked_marker)` for Character Swap `<Subject 1>`."""
    mode = validate_swap_retention_mode(raw_mode)
    return mode, ("fully_preserved" if mode == "auto" else mode)


def _strip_forbidden_tokens(text: str) -> str:
    cleaned = _R34L1SM_RE.sub("", str(text or ""))
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return cleaned


def format_character_swap_prompt(
    fields: Mapping[str, Any],
    *,
    sam_target: str = "person",
    has_audio: Optional[bool] = True,
    retention_mode: Any = "auto",
) -> str:
    """
    Deterministically assembles Akatz's verified 6-section `[video editing + reference generation]`
    Character Swap prompt, stripping any accidental `r34l1sm` token and guaranteeing exact
    section order, reference tags (`<Video 1>`, `<Picture 1>`), and locked `<Subject 1>` retention marker.
    """
    target_desc = str(sam_target or "person").strip() or "person"
    _norm_mode, locked_s1_marker = resolve_swap_subject_retention_marker(retention_mode)

    lead_line = _strip_forbidden_tokens(str(fields.get("lead_line") or ""))
    if not lead_line:
        lead_line = f"Replace the {target_desc} in <Video 1> with the character in <Picture 1>."
    if not _VIDEO_1_RE.search(lead_line):
        lead_line = f"{lead_line.rstrip('.')} in <Video 1>."
    if not _PICTURE_1_RE.search(lead_line):
        lead_line = f"{lead_line.rstrip('.')} with the character in <Picture 1>."

    s1_def = _strip_forbidden_tokens(str(fields.get("subject_1_def") or ""))
    if not s1_def:
        s1_def = (
            f"<Subject 1> is the replacement character from <Picture 1> (preserving face, hair, clothing, and rendering medium), "
            f"performing the motion, posture, gaze, and expressions of the target {target_desc} in <Video 1>."
        )
    elif "<Subject 1>" not in s1_def:
        s1_def = f"<Subject 1>: {s1_def}"
    if not _PICTURE_1_RE.search(s1_def):
        s1_def = f"{s1_def.rstrip('.')} from <Picture 1>."

    s2_def = _strip_forbidden_tokens(str(fields.get("subject_2_def") or ""))
    if not s2_def:
        s2_def = (
            "<Subject 2> is the surrounding scene, background, lighting, props, environment, "
            "and all non-target people from <Video 1>."
        )
    elif "<Subject 2>" not in s2_def:
        s2_def = f"<Subject 2>: {s2_def}"

    v1_def = _strip_forbidden_tokens(str(fields.get("video_1_def") or ""))
    if not v1_def:
        v1_def = (
            "<Video 1> is the source performance video supplying exact camera framing, camera motion, "
            "timing, lighting environment, and action sequence."
        )
    elif not _VIDEO_1_RE.search(v1_def):
        v1_def = f"<Video 1>: {v1_def}"

    summary_raw = _strip_forbidden_tokens(str(fields.get("summary") or ""))
    summary_raw = re.sub(r"^\s*\[[^\]]*\]\s*", "", summary_raw).strip()
    if not summary_raw:
        summary_raw = (
            f"Replace the target {target_desc} in <Video 1> with <Subject 1> from <Picture 1> while "
            "preserving the source performance, timing, and <Subject 2>."
        )
    summary_line = f"[video editing + reference generation] {summary_raw}"

    s1_ret_line = (
        "<Subject 1>: fully_preserved (face, hair, clothing, identity, and rendering medium from <Picture 1>)."
        if locked_s1_marker == "fully_preserved"
        else f"<Subject 1>: {locked_s1_marker} - {build_default_retention_explanation('person', locked_s1_marker)}"
    )
    retention_block = "\n".join(
        [
            s1_ret_line,
            "<Subject 2>: fully_preserved (background, lighting, environment, objects, and other people from <Video 1>).",
            "<Video 1>: partially_preserved (source framing, camera movement, timing, and target performance retained while replacing the selected person with <Subject 1>).",
        ]
    )

    detail = _strip_forbidden_tokens(str(fields.get("detailed_description") or ""))
    if not detail:
        detail = (
            f"Preserve the exact camera framing, crop, scale, and movement of <Video 1>. "
            f"Replace only the target {target_desc} with <Subject 1> from <Picture 1>, matching the original subject's "
            "posture, gestures, gaze, facial expressions, and mouth movement across every frame. "
            "Source the entire environment, staging, and lighting exclusively from <Subject 2>, adapting <Subject 1>'s "
            "illumination, shading, shadows, perspective, and foreground/background occlusions naturally into <Subject 2>."
        )

    soundscape = _strip_forbidden_tokens(str(fields.get("overall_soundscape") or ""))
    if not soundscape:
        if has_audio is False:
            soundscape = "Source video <Video 1> is silent; preserve complete silence across the entire clip."
        else:
            soundscape = (
                "Preserve the exact original soundtrack, ambient room tone, speech, and diegetic sound of <Video 1> verbatim."
            )

    music = _strip_forbidden_tokens(str(fields.get("non_diegetic_music") or ""))
    if not music:
        if has_audio is False:
            music = "N/A (preserve complete silence from <Video 1>)."
        else:
            music = "Preserve exclusively any existing music already present in <Video 1>."

    return (
        f"{lead_line}\n\n"
        f"subject_definitions:\n{s1_def}\n{s2_def}\n{v1_def}\n\n"
        f"summary:\n{summary_line}\n\n"
        f"retention_analysis:\n{retention_block}\n\n"
        f"detailed_description:\n{detail}\n\n"
        f"overall_soundscape:\n{soundscape}\n\n"
        f"non_diegetic_music:\n{music}"
    )


def format_true_replace_prompt(raw_prompt: Any) -> str:
    """
    Cleans a compiled `true_replace` prompt (strips accidental `r34l1sm` trigger tokens,
    markdown fences, and excess surrounding quotes/whitespace) without adding boilerplate.
    """
    text = str(raw_prompt or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    if len(text) >= 2 and ((text[0] == '"' and text[-1] == '"') or (text[0] == "'" and text[-1] == "'")):
        text = text[1:-1].strip()
    text = _strip_forbidden_tokens(text)
    text = re.sub(r"\s*\n+\s*", " ", text).strip()
    if not text:
        raise FilmsError(
            "SWAP_COMPILE_EMPTY",
            "True Replace prompt refiner returned an empty prompt.",
            status_code=502,
        )
    return text


def validate_character_swap_prompt(
    prompt: str,
    *,
    prompt_mode: str = "refined",
    swap_style: str = DEFAULT_SWAP_STYLE,
    retention_mode: Any = "auto",
    strict_tags: bool = True,
) -> Dict[str, Any]:
    """
    Validates a Character Swap prompt in `true_replace` or `meld` style (`refined` or `verbatim`).
    Hard-rejects `r34l1sm` trigger tokens (`HTTP 400 FORBIDDEN_PROFILE_COMBO`), invalid retention
    modes (`HTTP 400 INVALID_RETENTION_MODE`), and `<Subject 1>` retention marker drift when an
    explicit manual override is set on a 6-section `meld` prompt.
    Returns warnings and structural flags.
    """
    style = normalize_swap_style(swap_style, default=DEFAULT_SWAP_STYLE, strict=False)
    norm_ret_mode, locked_s1_marker = resolve_swap_subject_retention_marker(retention_mode)
    text = str(prompt or "").strip()
    if not text:
        raise FilmsValidationError(
            "EMPTY_SWAP_PROMPT",
            "Character Swap prompt cannot be empty.",
            status_code=400,
        )
    if _R34L1SM_RE.search(text):
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            "FORBIDDEN TOKEN: `r34l1sm` is forbidden on Character Swap channels. Remove `r34l1sm` before publishing.",
            status_code=400,
        )

    has_video_1 = bool(_VIDEO_1_RE.search(text))
    has_picture_1 = bool(_PICTURE_1_RE.search(text))
    warnings: List[str] = []
    if not has_video_1:
        warnings.append("Prompt does not reference <Video 1>.")
    if not has_picture_1:
        warnings.append("Prompt does not reference <Picture 1>.")

    if strict_tags and (not has_video_1 or not has_picture_1):
        missing_tags = []
        if not has_video_1:
            missing_tags.append("<Video 1>")
        if not has_picture_1:
            missing_tags.append("<Picture 1>")
        raise FilmsValidationError(
            "MISSING_REFERENCE_TAGS",
            f"Character Swap prompt must reference both <Video 1> and <Picture 1> (missing: {', '.join(missing_tags)}).",
            status_code=400,
            details={"missing_tags": missing_tags},
        )

    is_six_section = all(hdr in text for hdr in SWAP_SECTION_HEADERS)
    has_video_edit_tag = "[video editing + reference generation]" in text.lower()
    if style == "meld" and prompt_mode == "refined" and is_six_section and not has_video_edit_tag:
        warnings.append("6-section prompt summary should use '[video editing + reference generation]'.")

    s1_actual_marker: Optional[str] = None
    if is_six_section:
        ret_sec = text.split("retention_analysis:", 1)[1].split("detailed_description:", 1)[0]
        ret_lines = [ln.strip() for ln in ret_sec.splitlines() if ln.strip()]
        s1_lines = [ln for ln in ret_lines if ":" in ln and _SWAP_SUBJECT_1_RE.search(ln.split(":", 1)[0])]
        if s1_lines:
            rhs = s1_lines[0].split(":", 1)[1].strip()
            mk_match = _SWAP_RET_MARKER_RE.match(rhs)
            s1_actual_marker = mk_match.group(1).lower() if mk_match else ""
            if s1_actual_marker in FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS:
                raise FilmsValidationError(
                    "INVALID_RETENTION_MODE",
                    f"<Subject 1> in retention_analysis: uses audio-only marker '{s1_actual_marker}', which is forbidden on visual references. "
                    f"Use one of: {', '.join(VALID_VISUAL_RETENTION_MARKERS)}.",
                    status_code=400,
                    details={"actual_marker": s1_actual_marker},
                )
            if s1_actual_marker not in VALID_VISUAL_RETENTION_MARKERS:
                raise FilmsValidationError(
                    "INVALID_RETENTION_MODE",
                    f"<Subject 1> in retention_analysis: must lead with a valid visual marker "
                    f"({', '.join(VALID_VISUAL_RETENTION_MARKERS)}); got '{s1_actual_marker or '(missing)'}'.",
                    status_code=400,
                    details={"actual_marker": s1_actual_marker},
                )
            if norm_ret_mode != "auto" and s1_actual_marker != locked_s1_marker:
                raise FilmsValidationError(
                    "INVALID_RETENTION_MODE",
                    f"<Subject 1> in retention_analysis: uses '{s1_actual_marker}', which disagrees with the explicit "
                    f"manual retention override '{locked_s1_marker}'.",
                    status_code=400,
                    details={
                        "expected_marker": locked_s1_marker,
                        "actual_marker": s1_actual_marker,
                    },
                )

    return {
        "ok": True,
        "swap_style": style,
        "retention_mode": norm_ret_mode,
        "locked_retention_marker": locked_s1_marker,
        "subject_1_retention_marker": s1_actual_marker,
        "has_video_1": has_video_1,
        "has_picture_1": has_picture_1,
        "is_six_section": is_six_section,
        "has_video_edit_tag": has_video_edit_tag,
        "warnings": warnings,
    }


def compile_character_swap_prompt(
    request: Mapping[str, Any],
    *,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    timeout_sec: Optional[float] = None,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Any = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a Character Swap prompt in either `true_replace` (default: 1-2 direct sentences +
    `ref_image_size="max"`) or `meld` (6-section `[video editing + reference generation]` +
    `ref_image_size="match"`):
      - `prompt_refiner_enabled=False` (Verbatim): `< 10 ms`, 0 LLM calls, 0 disk prompt reads.
      - `prompt_refiner_enabled=True`: loads externalized `.md` prompt dynamically via
        `platodoom.prompt_loader.load_prompt()` (`PROMPT_FILE_MISSING` fail-fast) and routes
        through the universal provider registry (`platodoom.llm_providers.invoke_llm_structured_json()`)
        with `backend="auto"` default and zero arbitrary compile wall-clock timeouts.
    """
    _ = timeout_sec  # Deprecated no-op (FS-050 §3.6.3 removes arbitrary compile timeouts)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)

    raw_instruction = str(request.get("instruction") or request.get("prompt") or "").strip()
    if not raw_instruction:
        raw_instruction = DEFAULT_SWAP_INSTRUCTION

    swap_style = normalize_swap_style(request.get("swap_style"), default=DEFAULT_SWAP_STYLE, strict=True)
    ref_image_size = ref_image_size_for_swap_style(swap_style)

    raw_mode = str(request.get("prompt_mode") or "").strip().lower()
    if "prompt_refiner_enabled" in request:
        refiner_on = bool(request.get("prompt_refiner_enabled"))
    elif "level2_enabled" in request:
        refiner_on = bool(request.get("level2_enabled"))
    elif raw_mode == "verbatim":
        refiner_on = False
    else:
        refiner_on = True

    sam_target = str(request.get("sam_target") or request.get("target_description") or "person").strip() or "person"
    source_video = request.get("source_video") if isinstance(request.get("source_video"), Mapping) else {}
    character_image = request.get("character_image") if isinstance(request.get("character_image"), Mapping) else {}
    raw_retention = request.get("retention_mode") if "retention_mode" in request else character_image.get("retention_mode")
    retention_mode, locked_retention_marker = resolve_swap_subject_retention_marker(raw_retention)
    has_audio = source_video.get("has_audio")

    # 1. Verbatim Mode (< 10 ms, 0 LLM calls, 0 disk prompt reads)
    if not refiner_on:
        validation = validate_character_swap_prompt(
            raw_instruction,
            prompt_mode="verbatim",
            swap_style=swap_style,
            retention_mode=retention_mode,
            strict_tags=False,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "swap_style": swap_style,
            "ref_image_size": ref_image_size,
            "retention_mode": retention_mode,
            "locked_retention_marker": locked_retention_marker,
            "prompt_mode": "verbatim",
            "prompt_refiner_enabled": False,
            "backend": "verbatim",
            "raw_instruction": raw_instruction,
            "compiled_prompt": raw_instruction,
            "validation": validation,
            "latency_ms": elapsed_ms,
        }

    backend = str(
        request.get("backend")
        or request.get("compiler_backend")
        or DEFAULT_SWAP_COMPILER_BACKEND
    ).strip().lower()
    eff_preset = preset if preset is not None else request.get("preset")
    eff_base_url = base_url if base_url is not None else request.get("base_url")
    eff_model_id = model_id if model_id is not None else request.get("model_id")
    eff_api_key = api_key if api_key is not None else request.get("api_key")
    eff_thinking = thinking if thinking is not None else request.get("thinking")
    eff_manual_wire = manual_wire_protocol if manual_wire_protocol is not None else request.get("manual_wire_protocol")

    from platodoom.llm_providers import (
        LLMProviderError,
        invoke_llm_structured_json,
        normalize_provider_spec,
    )

    try:
        norm_provider, norm_preset = normalize_provider_spec(
            backend,
            preset=eff_preset,
            base_url=eff_base_url,
            model_id=eff_model_id,
            config=config,
            env=eff_env,
        )
    except LLMProviderError as exc:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler backend '{backend}': {exc.message}",
            status_code=400,
        ) from exc

    from platodoom.prompt_loader import PromptFileMissingError, load_prompt

    prompt_filename = (
        CHARACTER_SWAP_TRUE_REPLACE_PROMPT_FILENAME
        if swap_style == "true_replace"
        else CHARACTER_SWAP_REFINER_PROMPT_FILENAME
    )
    try:
        system_prompt = load_prompt(prompt_filename, env=eff_env, require_canonical=True)
    except PromptFileMissingError as exc:
        raise FilmsError(
            exc.code,
            str(exc),
            status_code=exc.status_code,
            details=exc.details,
        ) from exc

    # Build concise single-turn user prompt for refiner (no Ref2VA/knightcore leakage)
    vid_meta_parts = []
    if source_video.get("drive_name") or source_video.get("name"):
        vid_meta_parts.append(f"filename={source_video.get('drive_name') or source_video.get('name')}")
    if source_video.get("aspect_ratio"):
        vid_meta_parts.append(f"aspect_ratio={source_video['aspect_ratio']}")
    if source_video.get("duration_sec"):
        vid_meta_parts.append(f"duration={source_video['duration_sec']}s")
    if has_audio is not None:
        vid_meta_parts.append(f"audio={'present' if has_audio else 'silent'}")

    char_meta_parts = []
    if character_image.get("drive_name") or character_image.get("name"):
        char_meta_parts.append(f"filename={character_image.get('drive_name') or character_image.get('name')}")
    if character_image.get("width") and character_image.get("height"):
        char_meta_parts.append(f"dimensions={character_image['width']}x{character_image['height']}")

    if swap_style == "true_replace":
        compile_schema = CHARACTER_SWAP_TRUE_REPLACE_JSON_SCHEMA
        user_prompt = (
            f"Assigned media slots:\n"
            f"- <Video 1>: {', '.join(vid_meta_parts) or 'source performance video'}\n"
            f"- <Picture 1>: {', '.join(char_meta_parts) or 'character reference image'}\n"
            f"Target person: {sam_target}\n"
            f"User instruction: {raw_instruction}"
        )
    else:
        compile_schema = CHARACTER_SWAP_COMPILE_JSON_SCHEMA
        user_prompt = (
            f"INPUT METADATA:\n"
            f"- <Video 1>: {', '.join(vid_meta_parts) or 'source performance video'}\n"
            f"- <Picture 1>: {', '.join(char_meta_parts) or 'character reference image'}\n"
            f"- SAM Target Person Description: {sam_target}\n"
            f"- LOCKED <Subject 1> retention_analysis marker: `{locked_retention_marker}` "
            f"({'OPERATOR-PINNED OVERRIDE' if retention_mode != 'auto' else 'AUTO-LOCKED'}) — align `subject_1_def` and `detailed_description` with this retention strength, preserving the marker verbatim.\n\n"
            f"USER SWAP INSTRUCTION:\n{raw_instruction}\n\n"
            "Expand the user swap instruction into concise, high-fidelity values for the JSON schema fields: "
            "`lead_line`, `subject_1_def`, `subject_2_def`, `video_1_def`, `summary`, `detailed_description`, "
            "`overall_soundscape`, `non_diegetic_music`."
        )

    from platodoom.episode_compiler import (
        _extract_json_object_from_text,
        _invoke_headless_agy,
        probe_warm_qwen_endpoint,
    )

    llm_telemetry: Dict[str, Any] = {}
    if agy_runner_fn is not None and norm_provider in ("agy_local", "auto"):
        payload, latency_ms = _invoke_headless_agy(
            f"{system_prompt}\n\n{user_prompt}",
            schema=compile_schema,
            timeout_sec=None,
            env=eff_env,
            subprocess_fn=agy_runner_fn,
            agy_bin="agy",
        )
    elif genai_client_fn is not None and norm_provider == "gemini":
        from platodoom.gemini_compiler import invoke_gemini_structured_json

        payload, latency_ms = invoke_gemini_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=compile_schema,
            timeout_sec=None,
            config=config,
            env=eff_env,
            genai_client_fn=genai_client_fn,
        )
    elif qwen_client_fn is not None and norm_provider == "openai_compat" and norm_preset == "colab_supervisor":
        warm = {
            "endpoint_url": str(eff_base_url or "http://127.0.0.1:8000/v1"),
            "bearer_token": "EMPTY",
            "model_alias": str(eff_model_id or "qwen3.8-27b"),
            "gpu_tier": "A100",
        }
        from platodoom.films import acquire_films_llm_lease, release_films_llm_lease

        lease_slug = f"films-swap-compile-{os.getpid()}-{secrets.token_hex(3)}"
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
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            raw_resp = qwen_client_fn(messages=messages, warm_endpoint=warm)
            if isinstance(raw_resp, dict):
                payload = raw_resp
            elif swap_style == "true_replace":
                raw_text = str(raw_resp or "").strip()
                try:
                    parsed = _extract_json_object_from_text(raw_text)
                    payload = parsed if isinstance(parsed, dict) and parsed.get("prompt") else {"prompt": raw_text}
                except Exception:
                    payload = {"prompt": raw_text}
            else:
                payload = _extract_json_object_from_text(str(raw_resp))
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        finally:
            release_films_llm_lease(endpoint_url, session_slug=lease_slug, env=eff_env)
    else:
        lease_endpoint: Optional[str] = None
        lease_slug = ""
        resolved_base_url = eff_base_url
        resolved_api_key = eff_api_key
        resolved_model_id = eff_model_id

        if norm_provider == "openai_compat" and norm_preset == "colab_supervisor" and not resolved_base_url and transport_fn is None:
            warm = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65)
            if warm is None:
                raise FilmsError(
                    "WARM_QWEN_UNAVAILABLE",
                    "No warm Colab `qwen3.8-27b` GPU endpoint is currently online. "
                    "Use `auto` or another configured provider, or switch to Verbatim mode.",
                    status_code=503,
                    details={"suggested_fallback": "verbatim", "suggested_backend": "auto"},
                )
            resolved_base_url = str(warm["endpoint_url"])
            resolved_api_key = resolved_api_key or str(warm.get("bearer_token") or "EMPTY")
            resolved_model_id = resolved_model_id or str(warm.get("model_alias") or "qwen3.8-27b")
            from platodoom.films import acquire_films_llm_lease, release_films_llm_lease

            lease_endpoint = resolved_base_url
            lease_slug = f"films-swap-compile-{os.getpid()}-{secrets.token_hex(3)}"
            acquire_films_llm_lease(
                lease_endpoint,
                model_alias=str(resolved_model_id),
                gpu_tier=warm.get("gpu_tier"),
                role="borrower",
                session_slug=lease_slug,
                env=eff_env,
            )

        try:
            inv_res = invoke_llm_structured_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=compile_schema,
                backend=backend,
                preset=eff_preset,
                base_url=resolved_base_url,
                model_id=resolved_model_id,
                api_key=resolved_api_key,
                thinking=eff_thinking,
                manual_wire_protocol=eff_manual_wire,
                cancel_token=cancel_token,
                config=config,
                env=eff_env,
                transport_fn=transport_fn,
                subprocess_fn=subprocess_fn,
            )
            payload = inv_res.parsed_json if isinstance(inv_res.parsed_json, Mapping) else _extract_json_object_from_text(inv_res.content)
            latency_ms = float(inv_res.elapsed_ms)
            llm_telemetry = {
                "provider_id": inv_res.provider_id,
                "preset_id": inv_res.preset_id,
                "model_id": inv_res.model_id,
                "lane": inv_res.lane,
                "thinking_requested": inv_res.thinking_requested,
                "thinking_applied": inv_res.thinking_applied,
                "wire_control_used": inv_res.wire_control_used,
            }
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

    if swap_style == "true_replace":
        compiled_prompt = format_true_replace_prompt(payload.get("prompt") if isinstance(payload, Mapping) else payload)
    else:
        compiled_prompt = format_character_swap_prompt(
            payload,
            sam_target=sam_target,
            has_audio=has_audio if isinstance(has_audio, bool) else None,
            retention_mode=retention_mode,
        )
    validation = validate_character_swap_prompt(
        compiled_prompt,
        prompt_mode="refined",
        swap_style=swap_style,
        retention_mode=retention_mode,
        strict_tags=True,
    )
    out_doc: Dict[str, Any] = {
        "ok": True,
        "swap_style": swap_style,
        "ref_image_size": ref_image_size,
        "retention_mode": retention_mode,
        "locked_retention_marker": locked_retention_marker,
        "prompt_mode": "refined",
        "prompt_refiner_enabled": True,
        "backend": backend,
        "raw_instruction": raw_instruction,
        "compiled_prompt": compiled_prompt,
        "validation": validation,
        "latency_ms": round(float(latency_ms), 2),
    }
    if llm_telemetry:
        out_doc["llm_telemetry"] = llm_telemetry
    return out_doc


# ---------------------------------------------------------------------------
# Swap Job Manifest Normalization & Strict Validation
# ---------------------------------------------------------------------------
def generate_swap_job_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"swap_{ts}_{secrets.token_hex(2)}"


def sanitize_swap_job_id(raw_job_id: Any) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(raw_job_id or "").strip()).strip("._-")
    if not cleaned:
        return generate_swap_job_id()
    if len(cleaned) > 96:
        cleaned = cleaned[:96].rstrip("._-") or generate_swap_job_id()
    return cleaned


def normalize_sam_config(raw_sam: Any) -> Dict[str, Any]:
    cfg = dict(DEFAULT_SAM_CONFIG)
    if isinstance(raw_sam, Mapping):
        if raw_sam.get("target_description") is not None:
            td = str(raw_sam.get("target_description") or "").strip()
            cfg["target_description"] = td or "person"
        if raw_sam.get("selection") is not None:
            sel = str(raw_sam.get("selection") or "largest").strip().lower()
            if sel not in VALID_SAM_SELECTIONS:
                raise FilmsValidationError(
                    "INVALID_SAM_CONFIG",
                    f"Unsupported SAM selection rule '{sel}'. Choose 'largest' or 'index'.",
                    status_code=400,
                )
            cfg["selection"] = sel
        if raw_sam.get("index") is not None:
            try:
                idx_val = int(raw_sam.get("index"))
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError("INVALID_SAM_CONFIG", "SAM selection index must be an integer >= 0.") from exc
            if idx_val < 0:
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"SAM selection index must be >= 0; got {idx_val}.")
            cfg["index"] = idx_val
        if raw_sam.get("expansion_px") is not None:
            try:
                exp_val = int(raw_sam.get("expansion_px"))
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError("INVALID_SAM_CONFIG", "SAM expansion_px must be an integer between 0 and 160.") from exc
            if not (0 <= exp_val <= 160):
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"SAM mask expansion must be within 0–160 px; got {exp_val}.")
            cfg["expansion_px"] = exp_val
        if raw_sam.get("detect_threshold") is not None:
            try:
                dt_val = float(raw_sam.get("detect_threshold"))
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError("INVALID_SAM_CONFIG", "SAM detect_threshold must be a number in (0, 1].") from exc
            if not (0.05 <= dt_val <= 0.99):
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"SAM detect_threshold must be within [0.05, 0.99]; got {dt_val}.")
            cfg["detect_threshold"] = round(dt_val, 3)
        if raw_sam.get("track_threshold") is not None:
            try:
                tt_val = float(raw_sam.get("track_threshold"))
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError("INVALID_SAM_CONFIG", "SAM track_threshold must be a number in (0, 1].") from exc
            if not (0.05 <= tt_val <= 0.99):
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"SAM track_threshold must be within [0.05, 0.99]; got {tt_val}.")
            cfg["track_threshold"] = round(tt_val, 3)
        if raw_sam.get("recover_empty_frames") is not None:
            cfg["recover_empty_frames"] = bool(raw_sam.get("recover_empty_frames"))
    return cfg


def _normalize_swap_media_ref(
    raw_ref: Mapping[str, Any],
    *,
    default_gcs_prefix: str,
    default_drive_subdir: str,
    refs_root_name: str,
    gcs_bucket: Optional[str],
    missing_code: str,
    slot_label: str,
) -> Dict[str, Any]:
    """
    Normalizes `<Video 1>` or `<Picture 1>` to canonical GCS fields (`gcs_uri`, `object_path`,
    `generation`, `name`, `id`) while retaining backward-compatible normalization for migrated
    legacy manifests carrying `drive_file_id` / `drive_rel_path`.
    """
    import urllib.parse

    gcs_uri = str(raw_ref.get("gcs_uri") or "").strip()
    object_path = str(raw_ref.get("object_path") or "").strip()
    generation = str(raw_ref.get("generation") or "").strip() or None
    legacy_drive_id = str(raw_ref.get("drive_file_id") or "").strip()
    raw_id = str(raw_ref.get("id") or "").strip()
    raw_name = str(raw_ref.get("name") or raw_ref.get("drive_name") or "").strip()

    uri_bucket: Optional[str] = None
    if gcs_uri.startswith("gs://"):
        rest = gcs_uri[5:]
        if "/" in rest:
            uri_bucket, uri_obj = rest.split("/", 1)
            uri_bucket = uri_bucket.strip() or None
            if not object_path:
                object_path = uri_obj.strip()

    if not object_path and raw_id:
        decoded_id = urllib.parse.unquote(raw_id).strip()
        if decoded_id.startswith("gs://"):
            rest = decoded_id[5:]
            if "/" in rest:
                b_part, o_part = rest.split("/", 1)
                uri_bucket = uri_bucket or (b_part.strip() or None)
                object_path = o_part.strip()
        elif decoded_id.startswith(("refs/", "channels/", "studio_assets/", "feeds/", "submissions/", "queue/")):
            object_path = decoded_id

    if object_path:
        cleaned_obj = object_path.lstrip("/")
        if "\x00" in cleaned_obj or "\\" in cleaned_obj or ".." in cleaned_obj.split("/"):
            raise FilmsValidationError(
                "INVALID_GCS_OBJECT_PATH",
                f"{slot_label} object_path '{object_path}' contains forbidden traversal characters.",
                status_code=400,
            )
        object_path = cleaned_obj

    name = raw_name or (Path(object_path).name if object_path else "")
    if not object_path and name and not legacy_drive_id:
        object_path = f"{default_gcs_prefix.rstrip('/')}/{name}"

    eff_bucket = (uri_bucket or (str(gcs_bucket).strip() if gcs_bucket else "") or "").strip()
    if object_path and not gcs_uri and eff_bucket:
        gcs_uri = f"gs://{eff_bucket}/{object_path}"

    canonical_id = object_path or raw_id or legacy_drive_id
    if not canonical_id or not name:
        raise FilmsValidationError(
            missing_code,
            f"{slot_label} requires a canonical GCS object_path/gcs_uri (or file identifier) and filename.",
            status_code=400,
        )

    out: Dict[str, Any] = {
        "id": canonical_id,
        "name": name,
        "object_path": object_path or None,
        "gcs_uri": gcs_uri or None,
        "generation": generation,
        "drive_file_id": legacy_drive_id or canonical_id,
        "drive_name": name,
        "drive_rel_path": str(raw_ref.get("drive_rel_path") or object_path or f"{refs_root_name}/{default_drive_subdir}/{name}"),
    }
    return out


def validate_swap_job_manifest(
    manifest: Mapping[str, Any],
    *,
    channel_id: Optional[str] = None,
    refs_root_name: str = "PLATODOOM_FILMS_REFS",
    gcs_bucket: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates and normalizes `swap_job.json` enforcing strictly:
      - 1 bound source performance video (`<Video 1>`) with canonical GCS coordinates
      - 1 bound character reference image (`<Picture 1>`) with canonical GCS coordinates
      - Valid Character Swap render profile (`swap_turbo_8step` or `swap_hero_30step`)
      - Valid execution_mode (`full_swap` or `mask_preview_only`)
      - Valid SAM 3.1 config, trim range (`start_sec >= 0`, `start_sec < source_duration`, valid duration),
        resolution cap (`768` or `480`), deterministic seed, and clean prompt (zero `r34l1sm`).
    """
    from platodoom.channels import validate_channel_id

    if not isinstance(manifest, Mapping):
        raise FilmsValidationError("INVALID_SWAP_JOB", "Swap job manifest must be a JSON object.")

    cid = validate_channel_id(str(channel_id or manifest.get("channel_id") or CHARACTER_SWAP_CHANNEL_ID))
    job_id = sanitize_swap_job_id(manifest.get("job_id"))
    eff_bucket = str(gcs_bucket or manifest.get("gcs_bucket") or "").strip() or None

    exec_mode = str(manifest.get("execution_mode") or "full_swap").strip().lower()
    if exec_mode not in VALID_SWAP_EXECUTION_MODES:
        raise FilmsValidationError(
            "INVALID_EXECUTION_MODE",
            f"Unsupported execution_mode '{exec_mode}'. Choose 'full_swap' or 'mask_preview_only'.",
            status_code=400,
        )

    # Reject extra multi-video / multi-character arrays
    extra_pics = manifest.get("extra_pictures") or manifest.get("references")
    if isinstance(extra_pics, list) and len(extra_pics) > 1:
        raise FilmsValidationError(
            "SINGLE_CHARACTER_PASS_ONLY",
            "Character Swap V1.5 binds strictly 1 source video (<Video 1>) and 1 character image (<Picture 1>).",
            status_code=400,
        )

    raw_rp = manifest.get("render_profile")
    if isinstance(raw_rp, Mapping):
        resolved_rp = resolve_character_swap_profile(
            profile_id=raw_rp.get("profile_id") or raw_rp.get("render_profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_fl2v_turbo=raw_rp.get("use_fl2v_turbo"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            lora_filename=raw_rp.get("lora_filename"),
            turbo_lora_filename=raw_rp.get("turbo_lora_filename"),
            turbo_lora_repo=raw_rp.get("turbo_lora_repo"),
            steps=raw_rp.get("steps"),
            strict=True,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        resolved_rp = resolve_character_swap_profile(raw_rp.strip(), strict=True)
    else:
        resolved_rp = resolve_character_swap_profile(DEFAULT_SWAP_RENDER_PROFILE_ID, strict=True)

    # Strictly 1 source video (<Video 1>)
    raw_vid = manifest.get("source_video")
    if not isinstance(raw_vid, Mapping):
        raise FilmsValidationError(
            "MISSING_SOURCE_VIDEO",
            "Select or upload a source performance video (<Video 1>) before publishing.",
            status_code=400,
        )
    vid_base = _normalize_swap_media_ref(
        raw_vid,
        default_gcs_prefix="refs/videos",
        default_drive_subdir="videos",
        refs_root_name=refs_root_name,
        gcs_bucket=eff_bucket,
        missing_code="MISSING_SOURCE_VIDEO",
        slot_label="Source performance video (<Video 1>)",
    )
    vid_name = vid_base["name"]
    vid_dur = raw_vid.get("duration_sec")
    vid_dur_f: Optional[float] = None
    if vid_dur is not None and str(vid_dur).strip() != "":
        try:
            d_val = float(vid_dur)
            if math.isfinite(d_val) and d_val > 0:
                vid_dur_f = round(d_val, 3)
        except (TypeError, ValueError):
            vid_dur_f = None
    if vid_dur_f is not None and vid_dur_f < SWAP_MIN_DURATION_SEC:
        raise FilmsValidationError(
            "VIDEO_TOO_SHORT",
            f"Source video '{vid_name}' is too short ({vid_dur_f:.2f}s < {SWAP_MIN_DURATION_SEC:.1f}s minimum).",
            status_code=400,
        )

    source_video_out: Dict[str, Any] = {
        **vid_base,
        "size_bytes": int(raw_vid.get("size_bytes") or 0),
        "duration_sec": vid_dur_f,
        "width": int(raw_vid.get("width") or 0) or None,
        "height": int(raw_vid.get("height") or 0) or None,
        "fps": float(raw_vid["fps"]) if raw_vid.get("fps") not in (None, "") else None,
        "has_audio": bool(raw_vid["has_audio"]) if raw_vid.get("has_audio") is not None else None,
        "aspect_ratio": str(raw_vid.get("aspect_ratio") or "") or None,
    }

    # Strictly 1 character image (<Picture 1>) — required for full_swap and always bound in job
    raw_char = manifest.get("character_image")
    if not isinstance(raw_char, Mapping):
        raise FilmsValidationError(
            "MISSING_CHARACTER_IMAGE",
            "Select or upload a character reference image (<Picture 1>) before publishing.",
            status_code=400,
        )
    char_base = _normalize_swap_media_ref(
        raw_char,
        default_gcs_prefix="refs/people",
        default_drive_subdir="people",
        refs_root_name=refs_root_name,
        gcs_bucket=eff_bucket,
        missing_code="MISSING_CHARACTER_IMAGE",
        slot_label="Character reference image (<Picture 1>)",
    )
    char_retention_mode, _locked_char_marker = resolve_swap_subject_retention_marker(
        raw_char.get("retention_mode") if "retention_mode" in raw_char else manifest.get("retention_mode")
    )
    character_image_out: Dict[str, Any] = {
        **char_base,
        "size_bytes": int(raw_char.get("size_bytes") or 0),
        "width": int(raw_char.get("width") or 0) or None,
        "height": int(raw_char.get("height") or 0) or None,
        "retention_mode": char_retention_mode,
    }

    # Trim / slice controls
    raw_trim = manifest.get("trim_config") if isinstance(manifest.get("trim_config"), Mapping) else {}
    raw_start = raw_trim.get("start_sec", manifest.get("start_sec", 0.0))
    raw_dur = raw_trim.get("duration_sec", manifest.get("duration_sec", 0.0))
    try:
        start_sec = round(float(raw_start or 0.0), 3)
        trim_dur_sec = round(float(raw_dur or 0.0), 3)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError("INVALID_TRIM_RANGE", "Trim start_sec and duration_sec must be numbers.") from exc
    if not math.isfinite(start_sec) or start_sec < 0.0:
        raise FilmsValidationError("INVALID_TRIM_RANGE", f"Trim start_sec cannot be negative; got {start_sec}.")
    if not math.isfinite(trim_dur_sec) or trim_dur_sec < 0.0:
        raise FilmsValidationError("INVALID_TRIM_RANGE", f"Trim duration_sec cannot be negative; got {trim_dur_sec}.")
    if trim_dur_sec > 0.0 and trim_dur_sec < SWAP_MIN_DURATION_SEC:
        raise FilmsValidationError(
            "INVALID_TRIM_RANGE",
            f"Trim duration ({trim_dur_sec:.2f}s) must be 0 (full video) or >= {SWAP_MIN_DURATION_SEC:.1f}s.",
            status_code=400,
        )
    if vid_dur_f is not None:
        if start_sec >= vid_dur_f:
            raise FilmsValidationError(
                "INVALID_TRIM_RANGE",
                f"Trim start_sec ({start_sec:.2f}s) must be less than source video duration ({vid_dur_f:.2f}s).",
                status_code=400,
            )
        remaining = vid_dur_f - start_sec
        if remaining < SWAP_MIN_DURATION_SEC:
            raise FilmsValidationError(
                "INVALID_TRIM_RANGE",
                f"Remaining clip after start_sec={start_sec:.2f}s is only {remaining:.2f}s (< {SWAP_MIN_DURATION_SEC:.1f}s minimum).",
                status_code=400,
            )
        if trim_dur_sec > remaining + 0.5:
            raise FilmsValidationError(
                "INVALID_TRIM_RANGE",
                f"Requested trim duration ({trim_dur_sec:.2f}s) exceeds remaining source length ({remaining:.2f}s from {start_sec:.2f}s).",
                status_code=400,
            )

    resolution_cap_raw = str(manifest.get("resolution_cap") or "768").strip().lower()
    resolution_cap = resolution_cap_raw[:-1] if resolution_cap_raw.endswith("p") else resolution_cap_raw
    if resolution_cap not in VALID_SWAP_RESOLUTION_CAPS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_CAP",
            f"Resolution cap must be '768' or '480'; got {manifest.get('resolution_cap')!r}.",
            status_code=400,
        )

    sam_config = normalize_sam_config(manifest.get("sam_config"))

    swap_style = normalize_swap_style(manifest.get("swap_style"), default=DEFAULT_SWAP_STYLE, strict=True)
    ref_image_size = normalize_ref_image_size(
        manifest.get("ref_image_size"),
        swap_style=swap_style,
        strict=True,
    )

    prompt_mode = str(manifest.get("prompt_mode") or "refined").strip().lower()
    if prompt_mode in ("refiner", "refined"):
        prompt_mode = "refined"
    elif prompt_mode != "verbatim":
        prompt_mode = "refined"
    raw_instruction = str(manifest.get("raw_instruction") or manifest.get("instruction") or "").strip()
    prompt_text = str(manifest.get("prompt") or raw_instruction or DEFAULT_SWAP_INSTRUCTION).strip()
    validate_character_swap_prompt(
        prompt_text,
        prompt_mode=prompt_mode,
        swap_style=swap_style,
        retention_mode=char_retention_mode,
        strict_tags=(exec_mode == "full_swap"),
    )

    try:
        seed_val = int(manifest.get("seed")) if manifest.get("seed") not in (None, "") else (secrets.randbelow(2**31 - 1) + 1)
        if seed_val < 0:
            seed_val = secrets.randbelow(2**31 - 1) + 1
    except (TypeError, ValueError):
        seed_val = secrets.randbelow(2**31 - 1) + 1

    eff_clip_dur = (
        min(trim_dur_sec, (vid_dur_f - start_sec)) if (trim_dur_sec > 0 and vid_dur_f) else
        (trim_dur_sec if trim_dur_sec > 0 else ((vid_dur_f - start_sec) if vid_dur_f else None))
    )
    estimates = compute_video_relay_estimates(
        width=source_video_out["width"],
        height=source_video_out["height"],
        duration_sec=eff_clip_dur,
    )

    from platodoom.gcs_storage import GCSStorageError, normalize_video_metadata
    from platodoom.watermark import extract_watermark_enabled, normalize_watermark_config

    try:
        human_meta = normalize_video_metadata(manifest, strict=True)
    except GCSStorageError as exc:
        raise FilmsValidationError(
            exc.code,
            exc.message,
            status_code=400,
            details=exc.details,
        ) from exc

    raw_pp = manifest.get("post_processing") if isinstance(manifest.get("post_processing"), Mapping) else {}
    wm_raw = raw_pp.get("watermark") if "watermark" in raw_pp else manifest.get("watermark_enabled")
    wm_cfg = normalize_watermark_config(
        wm_raw,
        default_enabled=extract_watermark_enabled(manifest, default_enabled=True),
    )

    now_iso = _utc_now_iso()
    out_manifest: Dict[str, Any] = {
        "schema_version": 1,
        "job_id": job_id,
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
        "creator": human_meta["creator"],
        "title": human_meta["title"],
        "description": human_meta["description"],
        "execution_mode": exec_mode,
        "swap_style": swap_style,
        "ref_image_size": ref_image_size,
        "created_at": str(manifest.get("created_at") or now_iso),
        "updated_at": now_iso,
        "render_profile": resolved_rp,
        "source_video": source_video_out,
        "character_image": character_image_out,
        "prompt_mode": prompt_mode,
        "raw_instruction": raw_instruction or prompt_text,
        "prompt": prompt_text,
        "compiler_backend": str(manifest.get("compiler_backend") or ("verbatim" if prompt_mode == "verbatim" else "agy-local")),
        "sam_config": sam_config,
        "trim_config": {
            "start_sec": start_sec,
            "duration_sec": trim_dur_sec,
        },
        "resolution_cap": resolution_cap,
        "seed": seed_val,
        "watermark_enabled": wm_cfg["enabled"],
        "post_processing": {
            "watermark": wm_cfg,
        },
        "estimates": estimates,
    }
    if eff_bucket:
        out_manifest["gcs_bucket"] = eff_bucket
    return out_manifest
