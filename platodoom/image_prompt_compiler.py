"""
Authoritative Qwen/Qwen-Image-2.1 Local Multimodal Prompt Compiler & Syntax Linter
(FS-040 Part 2 of 2; FS-050 Part 2 of 7 — Zero Inline Prompts, Universal LLM Providers,
Pre-Flight Vision Gate, Zero Arbitrary Compile Timeouts).

Pure Python standard library at module import time:
  - Zero eager imports of `PIL`, `numpy`, `torch`, `selenium`, or `google.*`.
  - `PIL` (`Image`, `ImageOps`) is imported lazily ONLY when an attached reference
    exceeds `IMAGE_MAX_PIXELS` (`1,048,576` px) during local staging.
  - System prompts are loaded dynamically at compile time from
    `platodoom/films_prompts/qwen_image_2_1_t2i.md` and
    `platodoom/films_prompts/qwen_image_2_1_edit.md` via `platodoom.prompt_loader`.
  - Production LLM calls route through `platodoom.llm_providers.invoke_llm_structured_json()`
    with zero arbitrary compile wall-clock timeouts and a fail-fast pre-flight vision gate
    BEFORE downloading any reference image from GCS.

Public API:
  - `lint_qwen_image_prompt(prompt, reference_count=0)`
  - `get_image_compiler_backends_status(*, config=None, env=None)`
  - `get_image_prompt_compiler_backends(*, config=None, env=None)` (alias)
  - `resolve_compiler_canvas_dimensions(*, wh_ratio="", ratio_follow="", resolution_tier="2k", references=())`
  - `compile_qwen_image_prompt(...)`
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.error
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Authoritative Constants & Strict Structured Output JSON Schema
# ---------------------------------------------------------------------------
IMAGE_MAX_PIXELS: int = 1_048_576  # 1024 * 1024 (exact parity with Qwen-Image-2.1 pe_core.py)
MAX_REF_DOWNLOAD_WORKERS: int = 4
MAX_COMPILE_REPAIR_RETRIES: int = 1
MAX_REFERENCE_IMAGES: int = 10

QWEN_T2I_PROMPT_FILENAME: str = "qwen_image_2_1_t2i.md"
QWEN_EDIT_PROMPT_FILENAME: str = "qwen_image_2_1_edit.md"

OFFICIAL_WH_RATIOS: Tuple[str, ...] = (
    "1:1",
    "4:3",
    "3:4",
    "3:2",
    "2:3",
    "16:9",
    "9:16",
)
VALID_COMPILER_BACKENDS: Tuple[str, ...] = (
    "auto",
    "agy-local",
    "agy_local",
    "claude_cli",
    "codex_cli",
    "gemini_cli",
    "gemini",
    "openai",
    "anthropic",
    "openrouter",
    "hf_router",
    "ollama",
    "lmstudio",
    "vllm",
    "openai_compat",
    "qwen3.8-27b",
)
DEFAULT_COMPILER_BACKEND: str = "auto"
VALID_RESOLUTION_TIERS: Tuple[str, ...] = ("2k", "1k")

QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "rewritten_prompt": {"type": "string", "minLength": 1},
        "wh_ratio": {"type": "string"},
        "ratio_follow": {"type": "string"},
    },
    "required": ["rewritten_prompt", "wh_ratio", "ratio_follow"],
    "additionalProperties": False,
}


def _load_qwen_image_system_prompt(
    reference_count: int,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """
    Dynamically loads the authoritative Qwen-Image-2.1 T2I or Edit system prompt
    from `platodoom/films_prompts/` via `platodoom.prompt_loader.load_prompt()`.
    Zero inline prompt fallback; missing prompt files fail fast with HTTP 500
    `PROMPT_FILE_MISSING`.
    """
    from platodoom.films import FilmsError
    from platodoom.prompt_loader import PromptFileMissingError, load_prompt

    prompt_name = QWEN_T2I_PROMPT_FILENAME if int(reference_count) == 0 else QWEN_EDIT_PROMPT_FILENAME
    try:
        return load_prompt(prompt_name, env=env, require_canonical=True)
    except PromptFileMissingError as exc:
        raise FilmsError(
            "PROMPT_FILE_MISSING",
            str(exc),
            status_code=500,
            details=dict(exc.details or {}),
        ) from exc

# ---------------------------------------------------------------------------
# Precompiled Pure-Stdlib Regex Patterns (< 5 ms Linter & Validator)
# ---------------------------------------------------------------------------
_STRAIGHT_QUOTED_SPAN_RE: re.Pattern[str] = re.compile(r'"[^"\r\n]*"')
_THINK_BLOCK_RE: re.Pattern[str] = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)

# Angle/square bracketed image or picture tags: <image1>, <image 1>, <Image2>, [image1], <Picture 1>, etc.
_BRACKET_SLOT_TAG_RE: re.Pattern[str] = re.compile(
    r"(?P<open>[<\[])\s*(?P<kind>image|picture)\s*(?P<num>\d+)\s*(?P<close>[>\]])",
    re.IGNORECASE,
)
# Standalone legacy "Picture 1" / "picture 2" (only checked when N >= 1 and outside quotes)
_STANDALONE_PICTURE_TAG_RE: re.Pattern[str] = re.compile(
    r"(?<![<\[])\bPicture\s+(?P<num>\d+)\b(?!\s*[>\]])",
    re.IGNORECASE,
)

# Combined matcher for 1-click tag rewrite in multi-ref mode (matched on full prompt when N >= 2)
_REWRITABLE_TAG_RE: re.Pattern[str] = re.compile(
    r"(?:[<\[])\s*(?:image|picture)\s*(?P<bnum>\d+)\s*(?:[>\]])"
    r"|(?<![<\[])\bPicture\s+(?P<pnum>\d+)\b(?!\s*[>\]])",
    re.IGNORECASE,
)

_CANONICAL_RATIO_FOLLOW_RE: re.Pattern[str] = re.compile(r"^<image([1-9]|10)>$")
_WH_RATIO_RE: re.Pattern[str] = re.compile(r"^([1-9]\d*):([1-9]\d*)$")

# Unquoted aspect ratios, pixel dimensions, and resolution tiers
_UNQUOTED_RATIO_RE: re.Pattern[str] = re.compile(
    r"(?<![\d:.])(?:16:9|9:16|4:3|3:4|3:2|2:3|1:1|21:9|4:5|5:4)(?![\d:.])(?!\s*(?:am|pm|a\.m\.|p\.m\.))",
    re.IGNORECASE,
)
_UNQUOTED_PIXEL_DIMS_RE: re.Pattern[str] = re.compile(
    r"(?<!\d)\d{3,4}\s*[xX×]\s*\d{3,4}(?!\d)"
)
_UNQUOTED_RES_TIER_RE: re.Pattern[str] = re.compile(
    r"(?<![\$€£¥\w])(?:1k|2k|4k|8k|1080p|1440p|2160p|4320p|uhd)\b",
    re.IGNORECASE,
)

# T2I-only prohibited imperative openers and quality buzzwords (scanned on quote-stripped text)
_T2I_IMPERATIVE_OPENER_RE: re.Pattern[str] = re.compile(
    r"^\s*(?:please\s+)?(?:create|generate|make|draw|render|design|produce|paint|illustrate|show\s+me)\b",
    re.IGNORECASE,
)
_T2I_META_COMMAND_RE: re.Pattern[str] = re.compile(
    r"\b(?:make\s+sure|be\s+sure\s+to|you\s+should|you\s+must|do\s+not\s+include)\b",
    re.IGNORECASE,
)
_T2I_QUALITY_BUZZWORD_RE: re.Pattern[str] = re.compile(
    r"\b(?:masterpiece|best\s+quality|award[- ]winning|highly\s+detailed|ultra[- ]detailed|hyper[- ]?detailed|trending\s+on\s+artstation|no\s+noise)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Pure-Stdlib Text Helpers & Deterministic Syntax Linter (<= 5 ms, Zero I/O)
# ---------------------------------------------------------------------------
def _strip_straight_quoted_spans(text: str) -> str:
    """
    Replaces straight double-quoted literal text spans `"..."` with a space so
    legitimate visible text painted into the image (e.g. `"4K CINEMA"`) never
    causes false positives when scanning for unquoted ratio/resolution leaks or
    T2I buzzwords.
    """
    return _STRAIGHT_QUOTED_SPAN_RE.sub(" ", text)


def _find_unquoted_ratio_or_res_matches(prompt: str) -> List[str]:
    stripped = _strip_straight_quoted_spans(prompt)
    found: List[str] = []
    seen: set[str] = set()
    for pat in (_UNQUOTED_RATIO_RE, _UNQUOTED_PIXEL_DIMS_RE, _UNQUOTED_RES_TIER_RE):
        for m in pat.finditer(stripped):
            tok = m.group(0).strip()
            low = tok.lower()
            if tok and low not in seen:
                seen.add(low)
                found.append(tok)
    return found


def _scan_slot_tags(prompt: str, reference_count: int) -> Dict[str, Any]:
    """
    Single-pass deterministic scanner separating canonical `<imageK>` tags,
    malformed/spaced/legacy tags, and out-of-range slot indices.
    """
    canonical_in_range: List[int] = []
    canonical_seen: set[int] = set()
    malformed_tokens: List[Tuple[str, int]] = []
    out_of_range_tokens: List[Tuple[str, int]] = []
    seen_malformed: set[str] = set()
    seen_oor: set[str] = set()

    # 1) All angle/square bracketed tags anywhere in the prompt
    for m in _BRACKET_SLOT_TAG_RE.finditer(prompt):
        raw = m.group(0)
        num_str = m.group("num")
        k = int(num_str)
        is_canonical = (raw == f"<image{k}>") and (k >= 1) and (num_str == str(k))

        if reference_count == 0 or k < 1 or k > reference_count:
            if raw not in seen_oor:
                seen_oor.add(raw)
                out_of_range_tokens.append((raw, k))
            if reference_count >= 1 and not is_canonical and raw not in seen_malformed:
                seen_malformed.add(raw)
                malformed_tokens.append((raw, k))
        else:
            if is_canonical:
                if k not in canonical_seen:
                    canonical_seen.add(k)
                    canonical_in_range.append(k)
            else:
                if raw not in seen_malformed:
                    seen_malformed.add(raw)
                    malformed_tokens.append((raw, k))

    # 2) Standalone legacy "Picture N" when N >= 1 (outside straight quotes)
    if reference_count >= 1:
        unquoted = _strip_straight_quoted_spans(prompt)
        for m in _STANDALONE_PICTURE_TAG_RE.finditer(unquoted):
            raw = m.group(0)
            k = int(m.group("num"))
            if raw not in seen_malformed:
                seen_malformed.add(raw)
                malformed_tokens.append((raw, k))
            if k < 1 or k > reference_count:
                if raw not in seen_oor:
                    seen_oor.add(raw)
                    out_of_range_tokens.append((raw, k))

    return {
        "canonical_in_range": sorted(canonical_in_range),
        "malformed_tokens": malformed_tokens,
        "out_of_range_tokens": out_of_range_tokens,
    }


def _build_suggested_fixed_prompt(prompt: str, reference_count: int) -> Optional[str]:
    """
    Rewrites malformed in-range slot tags (`<image 1>`, `<Image2>`, `[image1]`,
    `<Picture 1>`, `Picture 2`) strictly to canonical zero-space `<imageK>` when
    `reference_count >= 2`. Preserves quoted strings for standalone `Picture N`
    and never invents out-of-range tags.
    """
    if reference_count < 2:
        return None

    # Track straight double-quoted ranges so standalone "Picture 1" inside literal text is untouched
    quoted_spans: List[Tuple[int, int]] = [
        (qm.start(), qm.end()) for qm in _STRAIGHT_QUOTED_SPAN_RE.finditer(prompt)
    ]

    def _in_quoted_span(pos: int) -> bool:
        for s, e in quoted_spans:
            if s <= pos < e:
                return True
        return False

    def _repl(match: re.Match[str]) -> str:
        raw = match.group(0)
        bnum = match.group("bnum")
        pnum = match.group("pnum")
        if bnum is not None:
            k = int(bnum)
            if 1 <= k <= reference_count:
                return f"<image{k}>"
            return raw
        if pnum is not None:
            if _in_quoted_span(match.start()):
                return raw
            k = int(pnum)
            if 1 <= k <= reference_count:
                return f"<image{k}>"
            return raw
        return raw

    fixed = _REWRITABLE_TAG_RE.sub(_repl, prompt)
    return fixed if fixed != prompt else None


def lint_qwen_image_prompt(prompt: str, reference_count: int = 0) -> Dict[str, Any]:
    """
    Instant deterministic Qwen/Qwen-Image-2.1 prompt syntax linter (`<= 5 ms`, pure stdlib, zero I/O).

    Detects all 5 FS-040 §3.4 conditions:
      1. `SPACED_IMAGE_TAG` (warning + 1-click `suggested_prompt` when `N >= 2`)
      2. `OUT_OF_RANGE_IMAGE_TAG` (error -> `valid = False`)
      3. `UNREFERENCED_MULTI_REF_SLOTS` (warning when `N >= 2`)
      4. `SINGLE_EDIT_EXPLICIT_TAG` (warning when `N == 1` and `<image1>` appears)
      5. `RATIO_OR_RES_IN_PROMPT` (warning on unquoted aspect ratios / pixel dims / 2K/4K/8K)
    """
    if not isinstance(prompt, str):
        from platodoom.films import FilmsValidationError

        raise FilmsValidationError(
            "INVALID_PROMPT",
            "prompt must be a string.",
            status_code=400,
        )
    if isinstance(reference_count, bool) or not isinstance(reference_count, int) or reference_count < 0:
        from platodoom.films import FilmsValidationError

        raise FilmsValidationError(
            "INVALID_REFERENCE_COUNT",
            f"reference_count must be a non-negative integer between 0 and {MAX_REFERENCE_IMAGES} (got {reference_count!r}).",
            status_code=400,
        )
    if reference_count > MAX_REFERENCE_IMAGES:
        from platodoom.films import FilmsValidationError

        raise FilmsValidationError(
            "TOO_MANY_REFERENCE_IMAGES",
            f"Qwen/Qwen-Image-2.1 supports at most {MAX_REFERENCE_IMAGES} reference images (got {reference_count}).",
            status_code=400,
        )

    mode = "t2i" if reference_count == 0 else ("single_edit" if reference_count == 1 else "multi_ref")
    if not prompt.strip():
        return {
            "ok": True,
            "valid": True,
            "reference_count": reference_count,
            "mode": mode,
            "warnings": [],
            "suggested_prompt": None,
        }

    warnings: List[Dict[str, str]] = []
    valid = True
    suggested_prompt: Optional[str] = None

    scan = _scan_slot_tags(prompt, reference_count)
    canonical_slots: List[int] = scan["canonical_in_range"]
    malformed_tokens: List[Tuple[str, int]] = scan["malformed_tokens"]
    out_of_range_tokens: List[Tuple[str, int]] = scan["out_of_range_tokens"]

    # 1) SPACED_IMAGE_TAG (when N >= 1)
    if reference_count >= 1 and malformed_tokens:
        sample_bad = ", ".join(tok for tok, _k in malformed_tokens[:4])
        if reference_count >= 2:
            suggested_prompt = _build_suggested_fixed_prompt(prompt, reference_count)
            msg = (
                f"Found malformed or legacy reference tag(s) ({sample_bad}). "
                f"Qwen-Image-2.1 requires zero-space lowercase tags <image1>..<image{reference_count}>."
            )
        else:
            msg = (
                f"Found malformed reference tag(s) ({sample_bad}). "
                "Single-Image Edit should use natural phrasing ('the image', 'the person') without explicit slot tags."
            )
        warnings.append(
            {
                "code": "SPACED_IMAGE_TAG",
                "severity": "warning",
                "message": msg,
            }
        )

    # 2) OUT_OF_RANGE_IMAGE_TAG (severity="error", valid=False)
    if out_of_range_tokens:
        valid = False
        sample_oor = ", ".join(tok for tok, _k in out_of_range_tokens[:4])
        if reference_count == 0:
            msg = (
                f"Found reference slot tag(s) ({sample_oor}), but 0 reference images are attached. "
                "Attach reference images or remove slot tags for Text-to-Image mode."
            )
        else:
            msg = (
                f"Found out-of-range reference tag(s) ({sample_oor}), but only {reference_count} "
                f"reference image(s) are attached (valid slots: 1..{reference_count})."
            )
        warnings.append(
            {
                "code": "OUT_OF_RANGE_IMAGE_TAG",
                "severity": "error",
                "message": msg,
            }
        )

    # 3) UNREFERENCED_MULTI_REF_SLOTS (N >= 2)
    if reference_count >= 2:
        missing_slots = [k for k in range(1, reference_count + 1) if k not in canonical_slots]
        if missing_slots:
            missing_tags = ", ".join(f"<image{k}>" for k in missing_slots)
            warnings.append(
                {
                    "code": "UNREFERENCED_MULTI_REF_SLOTS",
                    "severity": "warning",
                    "message": (
                        f"Attached multi-reference slot(s) not referenced with canonical tags: {missing_tags}. "
                        f"Use zero-space tags <image1>..<image{reference_count}> to bind every reference."
                    ),
                }
            )

    # 4) SINGLE_EDIT_EXPLICIT_TAG (N == 1 and canonical <image1> present)
    if reference_count == 1 and 1 in canonical_slots:
        warnings.append(
            {
                "code": "SINGLE_EDIT_EXPLICIT_TAG",
                "severity": "warning",
                "message": (
                    "Single-Image Edit works best without <image1> — refer naturally to "
                    "'the image', 'the person', or 'the background' per Qwen-Image-2.1 rules."
                ),
            }
        )

    # 5) RATIO_OR_RES_IN_PROMPT (unquoted aspect ratios, pixel dims, or resolution tiers)
    ratio_res_hits = _find_unquoted_ratio_or_res_matches(prompt)
    if ratio_res_hits:
        sample_hits = ", ".join(ratio_res_hits[:4])
        warnings.append(
            {
                "code": "RATIO_OR_RES_IN_PROMPT",
                "severity": "warning",
                "message": (
                    f"Prompt includes aspect-ratio or resolution text ({sample_hits}). "
                    "Remove size/ratio strings from the prompt and use the Aspect Ratio / Resolution selectors instead."
                ),
            }
        )

    return {
        "ok": True,
        "valid": valid,
        "reference_count": reference_count,
        "mode": mode,
        "warnings": warnings,
        "suggested_prompt": suggested_prompt,
    }


# ---------------------------------------------------------------------------
# Fast Backend Readiness Probe (< 50 ms, Zero Subprocesses, Zero Network)
# ---------------------------------------------------------------------------
def get_image_compiler_backends_status(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Lightweight (< 50 ms) compiler backend availability probe for
    `GET /api/image-studio/status`. Zero subprocesses and zero network calls.
    Embeds redacted universal LLM provider status (`providers`, `auto_resolution`)
    while retaining legacy `backends` keys for deferred callers.
    """
    from platodoom.episode_compiler import _resolve_agy_binary
    from platodoom.gemini_compiler import (
        resolve_compiler_gemini_api_key,
        resolve_compiler_model_id,
    )
    from platodoom.llm_providers import get_llm_providers_status

    eff_env = dict(env) if env is not None else dict(os.environ)
    agy_bin = _resolve_agy_binary(eff_env)
    gemini_key, key_source = resolve_compiler_gemini_api_key(config=config, env=eff_env)
    gemini_model = resolve_compiler_model_id(config=config, env=eff_env)
    provider_status = get_llm_providers_status(config=config, env=eff_env)

    return {
        "default_backend": DEFAULT_COMPILER_BACKEND,
        "auto_resolution": provider_status.get("auto_resolution"),
        "providers": provider_status.get("providers"),
        "default_thinking": provider_status.get("default_thinking"),
        "backends": {
            "agy-local": {
                "available": bool(agy_bin),
                "agy_bin_found": bool(agy_bin),
                "requires_colab_gpu": False,
                "label": "Local agy",
            },
            "gemini": {
                "available": bool(gemini_key),
                "key_source": key_source,
                "model_id": gemini_model,
                "requires_colab_gpu": False,
                "label": "Gemini",
            },
        },
    }


# Alias for backward-compatible blueprint naming
get_image_prompt_compiler_backends = get_image_compiler_backends_status


# ---------------------------------------------------------------------------
# Deterministic Auto Canvas Aspect-Ratio Resolver (FS-040 §3.5)
# ---------------------------------------------------------------------------
def resolve_compiler_canvas_dimensions(
    *,
    wh_ratio: str = "",
    ratio_follow: str = "",
    resolution_tier: str = "2k",
    references: Sequence[Mapping[str, Any]] = (),
) -> Dict[str, Any]:
    """
    Deterministically maps compiler `(wh_ratio, ratio_follow)` onto an exact
    multiple-of-32 `(aspect_ratio_spec, width, height)` envelope using
    `platodoom.image_studio` official tables & dimension math.
    """
    from platodoom.films import FilmsValidationError
    from platodoom.image_studio import (
        OFFICIAL_1K_ASPECT_RATIOS,
        OFFICIAL_2K_ASPECT_RATIOS,
        compute_match_image_dimensions,
    )

    tier = str(resolution_tier if resolution_tier is not None else "2k").strip().lower()
    if tier not in VALID_RESOLUTION_TIERS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_TIER",
            f"Unsupported resolution_tier '{resolution_tier}'. Expected '2k' or '1k'.",
            status_code=400,
        )

    preset_table = OFFICIAL_2K_ASPECT_RATIOS if tier == "2k" else OFFICIAL_1K_ASPECT_RATIOS
    default_w, default_h = preset_table["1:1"]

    norm_rf = str(ratio_follow or "").strip()
    norm_wh = str(wh_ratio or "").strip()
    ref_list = list(references or ())

    # 1) Explicit ratio_follow ("<imageK>")
    rf_match = _CANONICAL_RATIO_FOLLOW_RE.fullmatch(norm_rf)
    if rf_match is not None:
        k = int(rf_match.group(1))
        if 1 <= k <= len(ref_list):
            ref_k = ref_list[k - 1]
            src_w = ref_k.get("orig_width") or ref_k.get("width")
            src_h = ref_k.get("orig_height") or ref_k.get("height")
            if (
                isinstance(src_w, int)
                and not isinstance(src_w, bool)
                and isinstance(src_h, int)
                and not isinstance(src_h, bool)
                and src_w > 0
                and src_h > 0
            ):
                w, h = compute_match_image_dimensions(src_w, src_h, tier)
            else:
                w, h = default_w, default_h
            return {
                "aspect_ratio_spec": f"match_image_{k}",
                "width": int(w),
                "height": int(h),
                "resolution_tier": tier,
                "source": "ratio_follow",
            }

    # 2) Official wh_ratio preset
    if norm_wh in preset_table:
        w, h = preset_table[norm_wh]
        return {
            "aspect_ratio_spec": norm_wh,
            "width": int(w),
            "height": int(h),
            "resolution_tier": tier,
            "source": "wh_ratio_preset",
        }

    # 3) Custom W:H ratio -> exact multiple-of-32 dims via compute_match_image_dimensions
    wh_match = _WH_RATIO_RE.fullmatch(norm_wh)
    if wh_match is not None:
        rw = int(wh_match.group(1))
        rh = int(wh_match.group(2))
        if rw > 0 and rh > 0:
            w, h = compute_match_image_dimensions(rw, rh, tier)
            return {
                "aspect_ratio_spec": "custom",
                "width": int(w),
                "height": int(h),
                "resolution_tier": tier,
                "source": "wh_ratio_custom",
            }

    # 4) Default when both empty
    if len(ref_list) >= 1:
        ref_0 = ref_list[0]
        src_w = ref_0.get("orig_width") or ref_0.get("width")
        src_h = ref_0.get("orig_height") or ref_0.get("height")
        if (
            isinstance(src_w, int)
            and not isinstance(src_w, bool)
            and isinstance(src_h, int)
            and not isinstance(src_h, bool)
            and src_w > 0
            and src_h > 0
        ):
            w, h = compute_match_image_dimensions(src_w, src_h, tier)
        else:
            w, h = default_w, default_h
        return {
            "aspect_ratio_spec": "match_image_1",
            "width": int(w),
            "height": int(h),
            "resolution_tier": tier,
            "source": "default",
        }

    return {
        "aspect_ratio_spec": "1:1",
        "width": int(default_w),
        "height": int(default_h),
        "resolution_tier": tier,
        "source": "default",
    }


# ---------------------------------------------------------------------------
# Reference Downscaling & Isolated 0o700 Scratch Staging (Read-Only GCS)
# ---------------------------------------------------------------------------
def _downscale_image_bytes_if_needed(
    raw_bytes: bytes,
    *,
    orig_width: int,
    orig_height: int,
    fmt: str,
    mime_type: str,
    has_alpha: bool,
) -> Tuple[bytes, int, int, str, str]:
    """
    Downscales any reference exceeding `IMAGE_MAX_PIXELS` (`1,048,576` px) strictly
    in memory using lazy `PIL` LANCZOS while preserving aspect ratio and alpha.
    Performs ZERO `PIL` import when `orig_width * orig_height <= IMAGE_MAX_PIXELS`.
    """
    from platodoom.films import FilmsError

    norm_fmt = str(fmt or "png").strip().lower()
    ext_map = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "webp": "webp"}
    orig_ext = ext_map.get(norm_fmt, "png")

    if orig_width * orig_height <= IMAGE_MAX_PIXELS:
        return bytes(raw_bytes), int(orig_width), int(orig_height), orig_ext, str(mime_type or f"image/{norm_fmt}")

    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise FilmsError(
            "PIL_UNAVAILABLE",
            "Pillow (`PIL`) is required to downscale reference images exceeding 1,048,576 pixels for multimodal prompt compilation.",
            status_code=503,
            details={"orig_width": orig_width, "orig_height": orig_height, "max_pixels": IMAGE_MAX_PIXELS},
        ) from exc

    try:
        with Image.open(io.BytesIO(raw_bytes)) as opened:
            img = ImageOps.exif_transpose(opened)
            w, h = img.size
            if w * h > IMAGE_MAX_PIXELS:
                scale = math.sqrt(float(IMAGE_MAX_PIXELS) / float(w * h))
                new_w = max(1, int(math.floor(w * scale)))
                new_h = max(1, int(math.floor(h * scale)))
                while new_w * new_h > IMAGE_MAX_PIXELS:
                    if new_w >= new_h and new_w > 1:
                        new_w -= 1
                    elif new_h > 1:
                        new_h -= 1
                    else:
                        break
                resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                resized = img.resize((new_w, new_h), resample=resample)
            else:
                new_w, new_h = w, h
                resized = img

            buf = io.BytesIO()
            if has_alpha:
                out_img = resized.convert("RGBA") if resized.mode != "RGBA" else resized
                out_img.save(buf, format="PNG", optimize=True)
                return buf.getvalue(), int(new_w), int(new_h), "png", "image/png"

            out_img = resized.convert("RGB") if resized.mode != "RGB" else resized
            out_img.save(buf, format="JPEG", quality=90, optimize=True)
            return buf.getvalue(), int(new_w), int(new_h), "jpg", "image/jpeg"
    except FilmsError:
        raise
    except Exception as exc:
        raise FilmsError(
            "INVALID_IMAGE_FILE",
            f"Unable to decode/downscale reference image for multimodal compilation: {exc}",
            status_code=400,
        ) from exc


def _validate_reference_specs_only(
    raw_references: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Validates all `1..10` reference path/source-kind entries purely in memory
    BEFORE any capability probe or GCS download.
    """
    from platodoom.films import FilmsValidationError
    from platodoom.image_studio import (
        derive_reference_source_kind,
        validate_media_proxy_path,
    )

    validated_specs: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_references, start=1):
        if not isinstance(item, Mapping):
            raise FilmsValidationError(
                "INVALID_REFERENCES",
                f"Reference entry at slot {idx} must be a JSON object.",
                status_code=400,
            )
        raw_path = item.get("gcs_object_path") or item.get("object_path") or ""
        valid_path = validate_media_proxy_path(str(raw_path))
        source_kind = derive_reference_source_kind(valid_path, item.get("source_kind"))
        filename = str(item.get("filename") or Path(valid_path).name).strip() or Path(valid_path).name
        validated_specs.append(
            {
                "slot": idx,
                "tag": f"<image{idx}>",
                "gcs_object_path": valid_path,
                "source_kind": source_kind,
                "filename": filename,
            }
        )
    return validated_specs


def _stage_references_for_compilation(
    store: Any,
    raw_references: Sequence[Mapping[str, Any]],
    tmp_dir: str,
    *,
    validated_specs: Optional[Sequence[Mapping[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Validates all `1..10` reference paths fail-fast before GCS I/O, downloads unique
    objects concurrently (`<= 4` threads, read-only), inspects exact geometry/alpha,
    downscales any `> 1,048,576` px image strictly inside `tmp_dir` (`0o600`), and
    returns ordered per-slot metadata. Performs ZERO GCS writes.
    """
    from platodoom.films import FilmsError, FilmsValidationError
    from platodoom.image_studio import inspect_studio_image_payload

    if not raw_references and not validated_specs:
        return []

    specs = (
        [dict(s) for s in validated_specs]
        if validated_specs is not None
        else _validate_reference_specs_only(raw_references)
    )
    unique_paths: List[str] = []
    seen_paths: set[str] = set()
    for spec in specs:
        valid_path = str(spec["gcs_object_path"])
        if valid_path not in seen_paths:
            seen_paths.add(valid_path)
            unique_paths.append(valid_path)

    validated_specs = specs

    if store is None:
        raise FilmsError(
            "GCS_NOT_CONFIGURED",
            "GCS storage is required to inspect attached reference image(s) for multimodal prompt compilation.",
            status_code=503,
            details={"suggested_fallback": "raw"},
        )

    def _fetch_one(obj_path: str) -> bytes:
        try:
            if hasattr(store, "read_media_bytes"):
                raw_b, _meta = store.read_media_bytes(obj_path)
                return bytes(raw_b)
            if hasattr(store, "get_bytes"):
                from platodoom.films import MAX_UPLOAD_FILE_BYTES

                raw_b, _meta = store.get_bytes(obj_path, max_bytes=MAX_UPLOAD_FILE_BYTES)
                return bytes(raw_b)
            raise FilmsError(
                "GCS_NOT_CONFIGURED",
                "Storage handle does not support read_media_bytes/get_bytes.",
                status_code=503,
            )
        except FilmsError:
            raise
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            err_code = str(getattr(exc, "code", "") or "")
            if status_code == 404 or err_code in ("GCS_NOT_FOUND", "NOT_FOUND"):
                raise FilmsValidationError(
                    "REFERENCE_NOT_FOUND",
                    f"Referenced GCS object '{obj_path}' was not found.",
                    status_code=400,
                    details={"gcs_object_path": obj_path},
                ) from exc
            raise

    fetched_map: Dict[str, bytes] = {}
    if len(unique_paths) == 1:
        p0 = unique_paths[0]
        fetched_map[p0] = _fetch_one(p0)
    else:
        max_workers = min(MAX_REF_DOWNLOAD_WORKERS, len(unique_paths))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [(p, pool.submit(_fetch_one, p)) for p in unique_paths]
            for p, fut in futures:
                fetched_map[p] = fut.result()

    # Inspect and downscale each unique image once, then materialize per-slot files (0o600)
    processed_cache: Dict[str, Dict[str, Any]] = {}
    for p in unique_paths:
        raw_b = fetched_map[p]
        info = inspect_studio_image_payload(raw_b, Path(p).name)
        staged_b, staged_w, staged_h, staged_ext, staged_mime = _downscale_image_bytes_if_needed(
            raw_b,
            orig_width=int(info["width"]),
            orig_height=int(info["height"]),
            fmt=str(info["format"]),
            mime_type=str(info["mime_type"]),
            has_alpha=bool(info["has_alpha"]),
        )
        processed_cache[p] = {
            "orig_width": int(info["width"]),
            "orig_height": int(info["height"]),
            "staged_width": int(staged_w),
            "staged_height": int(staged_h),
            "has_alpha": bool(info["has_alpha"]),
            "mime_type": staged_mime,
            "ext": staged_ext,
            "staged_bytes": staged_b,
        }

    staged_records: List[Dict[str, Any]] = []
    for spec in validated_specs:
        slot = int(spec["slot"])
        proc = processed_cache[spec["gcs_object_path"]]
        slot_filename = f"slot_{slot:02d}.{proc['ext']}"
        staged_path = os.path.join(tmp_dir, slot_filename)
        with open(staged_path, "wb") as f:
            f.write(proc["staged_bytes"])
        try:
            os.chmod(staged_path, 0o600)
        except OSError:
            pass
        staged_records.append(
            {
                "slot": slot,
                "tag": spec["tag"],
                "gcs_object_path": spec["gcs_object_path"],
                "filename": spec["filename"],
                "source_kind": spec["source_kind"],
                "orig_width": proc["orig_width"],
                "orig_height": proc["orig_height"],
                "staged_width": proc["staged_width"],
                "staged_height": proc["staged_height"],
                "has_alpha": proc["has_alpha"],
                "mime_type": proc["mime_type"],
                "staged_path": staged_path,
                "staged_bytes": proc["staged_bytes"],
            }
        )

    return staged_records


# ---------------------------------------------------------------------------
# Compiler Prompt Construction, Parsing & POSIX Process-Group Teardown
# ---------------------------------------------------------------------------
def _build_compiler_user_prompt(
    *,
    raw_prompt: str,
    staged_refs: Sequence[Mapping[str, Any]],
    transparent_background: bool,
    resolution_tier: str,
    include_file_paths: bool,
    use_relative_cli_image_paths: bool = False,
    repair_violations: Optional[Sequence[Mapping[str, str]]] = None,
    previous_output: Optional[Mapping[str, Any]] = None,
) -> str:
    n = len(staged_refs)
    mode = "t2i" if n == 0 else ("single_edit" if n == 1 else "multi_ref")
    lines: List[str] = [
        f"Compilation Mode: {mode}",
        f"Reference Count: {n}",
    ]
    if transparent_background:
        lines.append(
            "Transparent Background (RGBA): ENABLED (the runtime applies Qwen's official RGBA wrapper "
            "post-compile — describe the isolated foreground subject cleanly)."
        )

    if n >= 1:
        lines.append("")
        if include_file_paths:
            lines.append(
                "Attached Staged Reference Image(s) — READ AND VISUALLY INSPECT EVERY FILE BELOW BEFORE WRITING `rewritten_prompt`:"
            )
        else:
            lines.append("Attached Reference Image(s) (matching the inline images provided in exact order):")

        for rec in staged_refs:
            slot = rec["slot"]
            tag = rec["tag"]
            fname = rec["filename"]
            ow, oh = rec["orig_width"], rec["orig_height"]
            alpha_str = "true (RGBA)" if rec["has_alpha"] else "false"
            slot_label = f"Input Image" if n == 1 else f"Slot {slot} ({tag})"
            if include_file_paths:
                if use_relative_cli_image_paths:
                    suffix = Path(str(rec["staged_path"])).suffix or ".png"
                    display_path = f"images/image_{slot}{suffix}"
                else:
                    display_path = str(rec["staged_path"])
                lines.append(
                    f"  - {slot_label}: path={display_path} | filename={fname} | orig_size={ow}x{oh} | has_alpha={alpha_str}"
                )
            else:
                lines.append(
                    f"  - {slot_label}: filename={fname} | orig_size={ow}x{oh} | has_alpha={alpha_str}"
                )

        lines.append("")
        if n == 1:
            lines.append(
                "SINGLE-IMAGE EDIT GUIDANCE: Refer naturally to the image, subject, object, or background in plain prose inside "
                "`rewritten_prompt` as a single continuous line, describing only the requested changes concretely and keeping "
                "untouched elements preserved via a concise abstract clause."
            )
        else:
            tag_list = ", ".join(f"<image{k}>" for k in range(1, n + 1))
            lines.append(
                f"MULTI-REFERENCE GUIDANCE: Reference every attached image using its exact zero-space lowercase tag "
                f"({tag_list}) in one single-line paragraph with clear per-slot roles."
            )

    lines.extend(
        [
            "",
            "Operator Raw Prompt:",
            raw_prompt.strip(),
        ]
    )

    if repair_violations:
        lines.extend(
            [
                "",
                "REPAIR REQUIRED — Your previous compiled JSON violated strict Qwen-Image-2.1 structural rules:",
            ]
        )
        for v in repair_violations:
            lines.append(f"  - [{v.get('code', 'RULE')}] {v.get('message', '')}")
        if previous_output:
            lines.append("")
            lines.append(f"Previous invalid JSON output: {json.dumps(previous_output, ensure_ascii=False)}")
        lines.append(
            "Fix ALL listed violations immediately while faithfully preserving the operator's intent and visual grounding."
        )

    lines.extend(
        [
            "",
            "Return ONLY a valid JSON object matching schema `{rewritten_prompt, wh_ratio, ratio_follow}` with no extra keys.",
        ]
    )
    return "\n".join(lines)


def _strip_think_blocks_and_parse_json(raw_text: str) -> Dict[str, Any]:
    """
    Removes optional `<think>...</think>` blocks (matching `QwenLM/Qwen-Image-2.1`
    `pe_core.py`), unwraps `agy --output-format json` envelopes when present, and
    returns a parsed JSON object. Maps malformed outputs to HTTP `502 PROMPT_COMPILE_FAILED`.
    """
    from platodoom.episode_compiler import _extract_json_object_from_text
    from platodoom.films import FilmsError

    text = str(raw_text or "").strip()
    if not text:
        raise FilmsError(
            "PROMPT_COMPILE_FAILED",
            "Prompt compiler returned empty output. Retry or switch to Raw / Verbatim mode.",
            status_code=502,
            details={"suggested_fallback": "raw"},
        )

    # Try parsing outer JSON first in case it is an `agy --output-format json` envelope
    # whose `response` string itself contains `<think>...</think>\n{...}`.
    try:
        outer = json.loads(text)
    except Exception:
        outer = None

    if isinstance(outer, dict) and ("structured_output" in outer or ("status" in outer and "response" in outer)):
        status_str = str(outer.get("status") or "").upper()
        if status_str and status_str not in ("SUCCESS", "OK"):
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` returned non-success status '{status_str}': "
                f"{str(outer.get('error') or outer.get('response') or '')[:240]}. "
                "Verify `agy` authentication or switch to Raw / Verbatim mode.",
                status_code=503,
                details={"suggested_fallback": "raw"},
            )
        so = outer.get("structured_output")
        if isinstance(so, dict):
            return so
        inner_raw = str(outer.get("response") or "")
        inner_clean = _THINK_BLOCK_RE.sub("", inner_raw).strip()
        try:
            return _extract_json_object_from_text(inner_clean)
        except FilmsError as exc:
            if exc.code == "AGY_UNAVAILABLE":
                raise
            raise FilmsError(
                "PROMPT_COMPILE_FAILED",
                f"Prompt compiler returned malformed JSON inside response: {exc.message}",
                status_code=502,
                details={"suggested_fallback": "raw"},
            ) from exc

    cleaned = _THINK_BLOCK_RE.sub("", text).strip()
    try:
        return _extract_json_object_from_text(cleaned)
    except FilmsError as exc:
        if exc.code == "AGY_UNAVAILABLE":
            raise FilmsError(
                "AGY_UNAVAILABLE",
                exc.message,
                status_code=503,
                details={"suggested_fallback": "raw"},
            ) from exc
        raise FilmsError(
            "PROMPT_COMPILE_FAILED",
            f"Prompt compiler did not return a valid JSON object: {exc.message}",
            status_code=502,
            details={"suggested_fallback": "raw"},
        ) from exc


def _terminate_process_group_gracefully(proc: subprocess.Popen[str]) -> None:
    """
    Mirrors `platodoom/rsi/agy_runner.py`: sends SIGTERM to the entire POSIX
    process group, waits up to 3.0s, escalates to SIGKILL, and reaps cleanly
    so timed-out `agy` never leaks orphan child processes.
    """
    if proc.poll() is not None:
        return
    pgid: Optional[int] = None
    if os.name == "posix" and hasattr(os, "getpgid") and hasattr(os, "killpg"):
        try:
            pgid = os.getpgid(proc.pid)
        except OSError:
            pgid = None

    try:
        if pgid is not None and pgid > 0:
            os.killpg(pgid, signal.SIGTERM)
        else:
            proc.terminate()
    except OSError:
        try:
            if proc.poll() is None:
                proc.terminate()
        except OSError:
            return

    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.05)

    try:
        if pgid is not None and pgid > 0:
            os.killpg(pgid, signal.SIGKILL)
        if proc.poll() is None:
            proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=2.0)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Compiler Dispatch: Universal `platodoom.llm_providers` + Legacy Test Hooks
# ---------------------------------------------------------------------------
def _invoke_agy_local_compiler(
    *,
    system_prompt: str,
    user_prompt: str,
    schema: Mapping[str, Any],
    tmp_dir: str,
    staged_refs: Sequence[Mapping[str, Any]],
    timeout_sec: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Legacy test-hook local headless `agy` adapter (used ONLY when tests inject
    `agy_runner_fn`). Zero hardcoded model/effort defaults, zero suffix+effort
    clashes, and zero arbitrary compile wall-clock timeouts (`--print-timeout 0s`).
    """
    from platodoom.episode_compiler import _resolve_agy_binary
    from platodoom.films import FilmsError

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.5: zero arbitrary compile timeouts)
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_bin = _resolve_agy_binary(eff_env)
    if not resolved_bin:
        if agy_runner_fn is None:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                "Local headless `agy` CLI binary was not found on PATH. Install/authenticate `agy`, "
                "select another LLM provider, or switch to Raw / Verbatim mode.",
                status_code=503,
                details={"suggested_fallback": "raw"},
            )
        resolved_bin = "agy"

    schema_path = os.path.join(tmp_dir, "qwen21_compile_schema.json")
    with open(schema_path, "w", encoding="utf-8") as sf:
        json.dump(dict(schema), sf, ensure_ascii=False)
    try:
        os.chmod(schema_path, 0o600)
    except OSError:
        pass

    raw_model = eff_env.get("PLATODOOM_AGY_COMPILER_MODEL")
    model_override = (
        str(raw_model).strip()
        if raw_model is not None and str(raw_model).strip().lower() not in ("", "default", "none")
        else ""
    )
    raw_effort = eff_env.get("PLATODOOM_AGY_COMPILER_EFFORT")
    effort = (
        str(raw_effort).strip()
        if raw_effort is not None and str(raw_effort).strip().lower() not in ("", "default", "none")
        else ""
    )
    model_embeds_effort = bool(
        model_override and re.search(r"-(?:low|medium|high|xhigh|max)$", model_override, flags=re.IGNORECASE)
    )

    combined_prompt = f"{system_prompt.strip()}\n\n---\n\n{user_prompt.strip()}"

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
    if staged_refs:
        cmd.extend(["--add-dir", tmp_dir])
    cmd.extend(["--print", combined_prompt])

    if agy_runner_fn is not None:
        try:
            proc_res = agy_runner_fn(
                cmd,
                cwd=tmp_dir,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=None,
                env=eff_env,
            )
        except FileNotFoundError as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` binary could not be launched: {exc}. Switch to Raw / Verbatim mode or fix `agy`.",
                status_code=503,
                details={"suggested_fallback": "raw"},
            ) from exc
        except FilmsError:
            raise
        except Exception as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Unexpected error invoking local `agy` compiler: {exc}",
                status_code=503,
                details={"suggested_fallback": "raw"},
            ) from exc

        if isinstance(proc_res, Mapping):
            return dict(proc_res)
        rc = int(getattr(proc_res, "returncode", 1))
        stdout_str = str(getattr(proc_res, "stdout", "") or "")
        stderr_str = str(getattr(proc_res, "stderr", "") or "")
    else:
        proc: Optional[subprocess.Popen[str]] = None
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=tmp_dir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=eff_env,
                start_new_session=(os.name == "posix"),
            )
            stdout_str, stderr_str = proc.communicate()
            rc = int(proc.returncode if proc.returncode is not None else 1)
        except FileNotFoundError as exc:
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Headless `agy` binary could not be launched: {exc}. Switch to Raw / Verbatim mode or install `agy`.",
                status_code=503,
                details={"suggested_fallback": "raw"},
            ) from exc
        except Exception as exc:
            if proc is not None and proc.poll() is None:
                _terminate_process_group_gracefully(proc)
            raise FilmsError(
                "AGY_UNAVAILABLE",
                f"Unexpected error invoking local `agy` compiler: {exc}",
                status_code=503,
                details={"suggested_fallback": "raw"},
            ) from exc

    if rc != 0:
        detail_msg = (stderr_str or stdout_str).strip()[:360]
        raise FilmsError(
            "AGY_UNAVAILABLE",
            f"Local `agy` exited non-zero (code {rc}): {detail_msg or 'check agy login/authentication'}. "
            "Fix `agy` auth or switch to Raw / Verbatim mode.",
            status_code=503,
            details={"returncode": rc, "suggested_fallback": "raw"},
        )

    return _strip_think_blocks_and_parse_json(stdout_str)


def _call_gemini_multimodal_rest(
    *,
    api_key: str,
    model_id: str,
    system_prompt: str,
    user_prompt: str,
    schema: Mapping[str, Any],
    staged_refs: Sequence[Mapping[str, Any]],
    timeout_sec: Optional[float] = None,
) -> str:
    from platodoom.gemini_compiler import (
        GEMINI_REST_API_BASE,
        _extract_text_from_genai_response,
    )

    _ = timeout_sec  # Deprecated no-op (zero arbitrary LLM generation read timeouts)
    parts: List[Dict[str, Any]] = [{"text": user_prompt}]
    single_ref_mode = len(staged_refs) == 1
    for rec in staged_refs:
        slot_prefix = "Input image" if single_ref_mode else f"Reference slot {rec['slot']} ({rec['tag']})"
        parts.append(
            {
                "text": (
                    f"{slot_prefix}: {rec['filename']} "
                    f"(original {rec['orig_width']}x{rec['orig_height']}, has_alpha={rec['has_alpha']})"
                )
            }
        )
        parts.append(
            {
                "inlineData": {
                    "mimeType": str(rec["mime_type"]),
                    "data": base64.b64encode(bytes(rec["staged_bytes"])).decode("ascii"),
                }
            }
        )

    url = f"{GEMINI_REST_API_BASE}/{urllib.parse.quote(model_id, safe='')}:generateContent"
    body_obj: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": dict(schema),
        },
    }
    if system_prompt.strip():
        body_obj["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    req = urllib.request.Request(
        url,
        data=json.dumps(body_obj, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=UTF-8",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed_env = json.loads(raw) if raw.strip() else {}
            return _extract_text_from_genai_response(parsed_env)
    except urllib.error.HTTPError as err:
        try:
            err_body = err.read().decode("utf-8", errors="replace") if hasattr(err, "read") else ""
        finally:
            try:
                err.close()
            except Exception:
                pass
        wrapped = RuntimeError(f"Gemini API HTTP {err.code}: {err_body[:600]}")
        setattr(wrapped, "status_code", int(err.code))
        raise wrapped from err


def _invoke_gemini_multimodal_compiler(
    *,
    system_prompt: str,
    user_prompt: str,
    schema: Mapping[str, Any],
    staged_refs: Sequence[Mapping[str, Any]],
    timeout_sec: Optional[float] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Legacy test-hook direct multimodal Gemini prompt compiler (used when tests
    inject `genai_client_fn`). Zero retries on missing key or HTTP 401/402/403
    (`503 GEMINI_NOT_CONFIGURED`), zero hardcoded `temperature`, and zero
    arbitrary compile timeouts.
    """
    from platodoom.films import FilmsError
    from platodoom.gemini_compiler import (
        GEMINI_REST_API_BASE,
        _extract_text_from_genai_response,
        _sanitize_schema_for_legacy_genai,
        resolve_compiler_gemini_api_key,
        resolve_compiler_model_id,
    )
    from platodoom.person_ortho import FatalGeminiAuthOrBillingError, _classify_gemini_fatal_error

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.5)
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_model = resolve_compiler_model_id(config=config, env=eff_env)
    resolved_key, _ = resolve_compiler_gemini_api_key(config=config, env=eff_env)

    if not resolved_key and genai_client_fn is None:
        raise FilmsError(
            "GEMINI_NOT_CONFIGURED",
            "Gemini API key is not configured for Image Studio prompt compilation. "
            "Set PLATODOOM_GEMINI_API_KEY / GEMINI_API_KEY or configure films.gemini_api_key, "
            "or switch to another LLM provider or Raw / Verbatim mode.",
            status_code=503,
            details={"suggested_fallback": "raw"},
        )

    try:
        if genai_client_fn is not None:
            image_parts = [
                {
                    "slot": int(rec["slot"]),
                    "tag": str(rec["tag"]),
                    "filename": str(rec["filename"]),
                    "mime_type": str(rec["mime_type"]),
                    "data": bytes(rec["staged_bytes"]),
                    "orig_width": int(rec["orig_width"]),
                    "orig_height": int(rec["orig_height"]),
                    "staged_width": int(rec["staged_width"]),
                    "staged_height": int(rec["staged_height"]),
                    "has_alpha": bool(rec["has_alpha"]),
                }
                for rec in staged_refs
            ]
            injected = genai_client_fn(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=dict(schema),
                model_id=resolved_model,
                api_key=resolved_key,
                timeout_sec=None,
                image_parts=image_parts,
            )
            if hasattr(injected, "models") and hasattr(injected.models, "generate_content"):
                contents: List[Any] = [user_prompt]
                single_img = len(image_parts) == 1
                for part in image_parts:
                    lbl = "Input image" if single_img else f"Reference slot {part['slot']} ({part['tag']})"
                    contents.append(f"{lbl}: {part['filename']}")
                    contents.append({"mime_type": part["mime_type"], "data": part["data"]})
                resp = injected.models.generate_content(
                    model=resolved_model,
                    contents=contents,
                    config={
                        "system_instruction": system_prompt,
                        "response_mime_type": "application/json",
                        "response_json_schema": dict(schema),
                    },
                )
                raw_text = _extract_text_from_genai_response(resp)
                return _strip_think_blocks_and_parse_json(raw_text)
            if isinstance(injected, Mapping) and "candidates" not in injected:
                return copy.deepcopy(dict(injected))
            raw_text = _extract_text_from_genai_response(injected)
            return _strip_think_blocks_and_parse_json(raw_text)

        try:
            from google import genai
            from google.genai import types

            has_sdk = True
        except ImportError:
            has_sdk = False

        default_rest_base = "https://generativelanguage.googleapis.com/v1beta/models"
        if has_sdk and GEMINI_REST_API_BASE == default_rest_base:
            client = genai.Client(api_key=resolved_key, vertexai=False)
            cfg_kwargs: Dict[str, Any] = {
                "system_instruction": system_prompt,
                "response_mime_type": "application/json",
            }
            model_fields = getattr(types.GenerateContentConfig, "model_fields", {})
            if "response_json_schema" in model_fields:
                cfg_kwargs["response_json_schema"] = dict(schema)
            else:
                cfg_kwargs["response_schema"] = _sanitize_schema_for_legacy_genai(schema)

            sdk_contents: List[Any] = [user_prompt]
            single_sdk = len(staged_refs) == 1
            for rec in staged_refs:
                sdk_lbl = "Input image" if single_sdk else f"Reference slot {rec['slot']} ({rec['tag']})"
                sdk_contents.append(
                    f"{sdk_lbl}: {rec['filename']} "
                    f"(original {rec['orig_width']}x{rec['orig_height']}, has_alpha={rec['has_alpha']})"
                )
                sdk_contents.append(
                    types.Part.from_bytes(
                        data=bytes(rec["staged_bytes"]),
                        mime_type=str(rec["mime_type"]),
                    )
                )

            resp = client.models.generate_content(
                model=resolved_model,
                contents=sdk_contents,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
            raw_text = _extract_text_from_genai_response(resp)
            return _strip_think_blocks_and_parse_json(raw_text)

        raw_text = _call_gemini_multimodal_rest(
            api_key=resolved_key,
            model_id=resolved_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=schema,
            staged_refs=staged_refs,
        )
        return _strip_think_blocks_and_parse_json(raw_text)

    except FilmsError:
        raise
    except FatalGeminiAuthOrBillingError as exc:
        raise FilmsError(
            "GEMINI_NOT_CONFIGURED",
            f"Gemini authentication/billing error ({exc.code}): {exc}. "
            "Verify your Gemini API key or switch to another LLM provider or Raw / Verbatim mode.",
            status_code=503,
            details={"suggested_fallback": "raw", "upstream_code": exc.code},
        ) from exc
    except Exception as exc:
        fatal_info = _classify_gemini_fatal_error(exc)
        if fatal_info is not None:
            f_status, f_code = fatal_info
            raise FilmsError(
                "GEMINI_NOT_CONFIGURED",
                f"Gemini API rejected compilation (HTTP {f_status} {f_code}): {exc}. "
                "Verify your Gemini API key or switch to another LLM provider or Raw / Verbatim mode.",
                status_code=503,
                details={"suggested_fallback": "raw", "upstream_status": f_status, "upstream_code": f_code},
            ) from exc

        raise FilmsError(
            "PROMPT_COMPILE_FAILED",
            f"Gemini prompt compilation failed: {exc}. Retry or switch to Raw / Verbatim mode.",
            status_code=502,
            details={"suggested_fallback": "raw"},
        ) from exc


def _invoke_universal_image_compiler(
    *,
    system_prompt: str,
    user_prompt: str,
    schema: Mapping[str, Any],
    staged_refs: Sequence[Mapping[str, Any]],
    backend: str,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Optional[str] = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Routes Image Studio prompt compilation through `platodoom.llm_providers.invoke_llm_structured_json()`
    with zero arbitrary compile timeouts, zero hardcoded `temperature`, and full
    cancellation + warm Colab lease support.
    """
    from platodoom.films import FilmsError
    from platodoom.llm_providers import (
        LLMProviderError,
        invoke_llm_structured_json,
        normalize_provider_spec,
    )

    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_base_url = base_url
    lease_acquired = False

    try:
        provider_id, norm_preset = normalize_provider_spec(
            backend,
            preset=preset,
            base_url=base_url,
            model_id=model_id,
            config=config,
            env=eff_env,
        )
    except LLMProviderError as exc:
        raise FilmsError(
            "INVALID_COMPILER_BACKEND",
            exc.message,
            status_code=400,
            details=dict(exc.details or {}),
        ) from exc

    if provider_id == "openai_compat" and norm_preset == "colab_supervisor" and not eff_base_url and transport_fn is None:
        from platodoom.episode_compiler import probe_warm_qwen_endpoint
        from platodoom.leases import acquire_films_llm_lease, release_films_llm_lease

        probe = probe_warm_qwen_endpoint(env=eff_env, timeout_sec=0.65)
        if not probe.get("available"):
            raise FilmsError(
                "WARM_QWEN_UNAVAILABLE",
                f"Warm Colab Qwen endpoint is offline ({probe.get('reason') or 'unreachable'}).",
                status_code=503,
                details={"suggested_fallback": "raw"},
            )
        eff_base_url = str(probe.get("endpoint") or "").strip() or None
        acquire_films_llm_lease(owner="image_prompt_compiler")
        lease_acquired = True

    image_specs = [
        {"path": str(rec["staged_path"]), "mime_type": str(rec["mime_type"])}
        for rec in staged_refs
    ]

    try:
        result = invoke_llm_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=dict(schema),
            backend=backend,
            preset=preset,
            base_url=eff_base_url,
            model_id=model_id,
            api_key=api_key,
            thinking=thinking,
            images=image_specs,
            manual_wire_protocol=manual_wire_protocol,
            cancel_token=cancel_token,
            config=config,
            env=eff_env,
            transport_fn=transport_fn,
            subprocess_fn=subprocess_fn,
        )
    except LLMProviderError as exc:
        err_details = dict(exc.details or {})
        err_details.setdefault("suggested_fallback", "raw")
        err_details.setdefault("provider_id", exc.provider_id)
        err_details.setdefault("model_id", exc.model_id)
        raise FilmsError(
            exc.code,
            exc.message,
            status_code=exc.status_code,
            details=err_details,
        ) from exc
    finally:
        if lease_acquired:
            from platodoom.leases import release_films_llm_lease

            release_films_llm_lease(owner="image_prompt_compiler")

    parsed = (
        dict(result.parsed_json)
        if isinstance(result.parsed_json, Mapping)
        else _strip_think_blocks_and_parse_json(result.content)
    )
    telemetry = {
        "provider_id": result.provider_id,
        "preset_id": result.preset_id,
        "model_id": result.model_id,
        "lane": result.lane,
        "thinking_applied": result.thinking_applied,
        "wire_control_used": result.wire_control_used,
    }
    return parsed, telemetry


# ---------------------------------------------------------------------------
# Strict Post-Compile Structural Validator (9 Authoritative Invariants)
# ---------------------------------------------------------------------------
def _normalize_and_validate_compiled_output(
    parsed: Mapping[str, Any],
    *,
    reference_count: int,
) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """
    Normalizes `(rewritten_prompt, wh_ratio, ratio_follow)` and checks all 9
    authoritative Qwen-Image-2.1 structural invariants.
    """
    violations: List[Dict[str, str]] = []

    raw_rp = parsed.get("rewritten_prompt")
    if isinstance(raw_rp, str):
        rp = raw_rp.strip()
        if reference_count >= 1:
            rp = re.sub(r"[\r\n]+", " ", rp)
            rp = re.sub(r"[ \t]{2,}", " ", rp).strip()
    else:
        rp = ""

    raw_wh = parsed.get("wh_ratio")
    wh_ratio = raw_wh.strip() if isinstance(raw_wh, str) else ("" if raw_wh is None else str(raw_wh).strip())

    raw_rf = parsed.get("ratio_follow")
    ratio_follow = raw_rf.strip() if isinstance(raw_rf, str) else ("" if raw_rf is None else str(raw_rf).strip())

    # Invariant 1: Non-empty rewritten_prompt (>= 3 chars)
    if len(rp) < 3:
        violations.append(
            {
                "code": "EMPTY_REWRITTEN_PROMPT",
                "severity": "error",
                "message": "rewritten_prompt must be a non-empty string of at least 3 characters.",
            }
        )

    # Invariant 2: Mutual exclusivity of wh_ratio and ratio_follow
    if wh_ratio and ratio_follow:
        violations.append(
            {
                "code": "MUTUALLY_EXCLUSIVE_RATIO_FIELDS",
                "severity": "error",
                "message": (
                    f"wh_ratio ('{wh_ratio}') and ratio_follow ('{ratio_follow}') are mutually exclusive; "
                    "at most one may be non-empty."
                ),
            }
        )

    # Invariant 3: ratio_follow validity
    if reference_count == 0:
        if ratio_follow:
            violations.append(
                {
                    "code": "INVALID_RATIO_FOLLOW",
                    "severity": "error",
                    "message": f"ratio_follow must be empty ('') in Text-to-Image mode (got '{ratio_follow}').",
                }
            )
    elif ratio_follow:
        rf_m = _CANONICAL_RATIO_FOLLOW_RE.fullmatch(ratio_follow)
        if rf_m is None or int(rf_m.group(1)) > reference_count:
            violations.append(
                {
                    "code": "INVALID_RATIO_FOLLOW",
                    "severity": "error",
                    "message": (
                        f"ratio_follow '{ratio_follow}' must be '' or a canonical tag '<image1>'..'<image{reference_count}>'."
                    ),
                }
            )

    # Invariant 4: wh_ratio validity
    if wh_ratio:
        wh_m = _WH_RATIO_RE.fullmatch(wh_ratio)
        if wh_m is None:
            violations.append(
                {
                    "code": "INVALID_WH_RATIO",
                    "severity": "error",
                    "message": f"wh_ratio '{wh_ratio}' must be '' or a positive integer ratio 'W:H' (e.g. '16:9').",
                }
            )
        else:
            rw, rh = int(wh_m.group(1)), int(wh_m.group(2))
            aspect = float(rw) / float(rh)
            if aspect < 0.25 or aspect > 4.0:
                violations.append(
                    {
                        "code": "INVALID_WH_RATIO",
                        "severity": "error",
                        "message": f"wh_ratio '{wh_ratio}' is outside the supported [1:4, 4:1] aspect ratio bounds.",
                    }
                )

    # Invariant 5: Zero unquoted ratio/resolution leaks inside rewritten_prompt
    ratio_res_hits = _find_unquoted_ratio_or_res_matches(rp)
    if ratio_res_hits:
        violations.append(
            {
                "code": "RATIO_OR_RES_IN_PROMPT",
                "severity": "error",
                "message": (
                    f"rewritten_prompt leaked aspect-ratio/resolution text ({', '.join(ratio_res_hits[:4])}). "
                    "Remove all ratio/resolution strings from rewritten_prompt."
                ),
            }
        )

    # Invariant 6: Zero out-of-range tags & zero malformed/spaced tags
    scan = _scan_slot_tags(rp, reference_count)
    canonical_slots: List[int] = scan["canonical_in_range"]
    if scan["out_of_range_tokens"]:
        bad_oor = ", ".join(tok for tok, _k in scan["out_of_range_tokens"][:4])
        violations.append(
            {
                "code": "INVALID_IMAGE_TAG_RANGE",
                "severity": "error",
                "message": (
                    f"rewritten_prompt contains out-of-range slot tag(s) ({bad_oor}) for reference_count={reference_count}."
                ),
            }
        )
    if reference_count >= 1 and scan["malformed_tokens"]:
        bad_sp = ", ".join(tok for tok, _k in scan["malformed_tokens"][:4])
        violations.append(
            {
                "code": "SPACED_IMAGE_TAG",
                "severity": "error",
                "message": (
                    f"rewritten_prompt contains malformed/legacy slot tag(s) ({bad_sp}). "
                    "Use strictly zero-space lowercase <imageK> tags for multi-ref or no tags for single-edit."
                ),
            }
        )

    # Invariant 7: T2I (N == 0) voice & buzzword gates
    if reference_count == 0 and rp:
        unquoted = _strip_straight_quoted_spans(rp)
        opener_m = _T2I_IMPERATIVE_OPENER_RE.search(unquoted)
        meta_m = _T2I_META_COMMAND_RE.search(unquoted)
        if opener_m or meta_m:
            bad_cmd = (opener_m or meta_m).group(0).strip()  # type: ignore[union-attr]
            violations.append(
                {
                    "code": "T2I_IMPERATIVE_COMMAND",
                    "severity": "error",
                    "message": (
                        f"T2I rewritten_prompt must use declarative third-person observer prose without imperative commands ('{bad_cmd}')."
                    ),
                }
            )
        buzz_m = _T2I_QUALITY_BUZZWORD_RE.search(unquoted)
        if buzz_m:
            violations.append(
                {
                    "code": "T2I_QUALITY_BUZZWORD",
                    "severity": "error",
                    "message": (
                        f"T2I rewritten_prompt contains prohibited quality buzzword ('{buzz_m.group(0)}'). "
                        "Replace buzzwords with concrete physical material, lighting, and lens descriptions."
                    ),
                }
            )

    # Invariant 8: Single-Edit (N == 1)
    if reference_count == 1:
        if 1 in canonical_slots:
            violations.append(
                {
                    "code": "SINGLE_EDIT_EXPLICIT_TAG",
                    "severity": "error",
                    "message": (
                        "Single-Image Edit (N=1) MUST NOT contain `<image1>`. Refer naturally to 'the image', 'the person', or 'the background'."
                    ),
                }
            )
        if "\n" in rp or "\r" in rp:
            violations.append(
                {
                    "code": "MULTILINE_EDIT_PROMPT",
                    "severity": "error",
                    "message": "Single-Image Edit rewritten_prompt must be a single paragraph with zero newline characters.",
                }
            )

    # Invariant 9: Multi-Ref (N >= 2)
    if reference_count >= 2:
        if "\n" in rp or "\r" in rp:
            violations.append(
                {
                    "code": "MULTILINE_EDIT_PROMPT",
                    "severity": "error",
                    "message": "Multi-Reference Edit rewritten_prompt must be a single paragraph with zero newline characters.",
                }
            )
        missing_slots = [k for k in range(1, reference_count + 1) if k not in canonical_slots]
        if missing_slots:
            missing_str = ", ".join(f"<image{k}>" for k in missing_slots)
            violations.append(
                {
                    "code": "UNREFERENCED_MULTI_REF_SLOTS",
                    "severity": "error",
                    "message": (
                        f"Multi-Reference Edit omitted required canonical slot tag(s): {missing_str}. "
                        f"Explicitly reference every attached slot <image1>..<image{reference_count}>."
                    ),
                }
            )

    normalized = {
        "rewritten_prompt": rp,
        "wh_ratio": wh_ratio,
        "ratio_follow": ratio_follow,
    }
    return normalized, violations


# ---------------------------------------------------------------------------
# Public Top-Level Multimodal Prompt Compiler Orchestrator
# ---------------------------------------------------------------------------
def compile_qwen_image_prompt(
    *,
    prompt: Any,
    references: Sequence[Mapping[str, Any]] = (),
    transparent_background: bool = False,
    resolution_tier: str = "2k",
    backend: Optional[str] = None,
    preset: Optional[str] = None,
    base_url: Optional[str] = None,
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
    thinking: Optional[str] = None,
    manual_wire_protocol: Optional[str] = None,
    cancel_token: Optional[Any] = None,
    store: Optional[Any] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout_sec: Optional[float] = None,
    transport_fn: Optional[Callable[..., Any]] = None,
    subprocess_fn: Optional[Callable[..., Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compiles a user prompt + `0..10` ordered GCS reference images into
    authoritative `Qwen/Qwen-Image-2.1` prompt syntax with:
      - Fail-fast input & reference-path validation before any GCS/disk/LLM I/O
      - Dynamic prompt loading from `platodoom/films_prompts/qwen_image_2_1_{t2i,edit}.md`
        (`500 PROMPT_FILE_MISSING` if missing)
      - Pre-flight vision capability gate (`422 VISION_NOT_SUPPORTED`) BEFORE
        downloading any reference image from GCS (zero wasted bandwidth on text-only models)
      - Universal LLM provider routing (`platodoom.llm_providers.invoke_llm_structured_json`)
        with zero arbitrary compile wall-clock timeouts and full `CancellationToken` support
      - Read-only GCS staging + `<= 1,048,576` px downscaling inside an isolated `0o700` temp dir
      - Unconditional `try/finally` scratch cleanup (0 leaked files on success or error)
      - Max 1 bounded structural repair retry + zero silent fallback to raw prompt
      - Post-compile idempotent RGBA wrapper and deterministic `Auto` canvas dimension resolution
    """
    from platodoom.films import FilmsError, FilmsValidationError
    from platodoom.image_studio import format_rgba_effective_prompt
    from platodoom.llm_providers import (
        LLMProviderError,
        normalize_provider_spec,
        probe_model_capabilities,
        resolve_provider,
        resolve_provider_credential,
        validate_preflight_capabilities,
    )

    _ = timeout_sec  # Deprecated no-op (FS-050 §3.5: zero arbitrary compile timeouts)
    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)

    # 1) Fail-fast input validation before any GCS, disk, or LLM work
    if not isinstance(prompt, str) or not prompt.strip():
        raise FilmsValidationError(
            "EMPTY_PROMPT",
            "Prompt must be a non-empty string.",
            status_code=400,
        )
    raw_prompt = prompt.strip()

    if references is None:
        raw_refs: List[Any] = []
    elif isinstance(references, (list, tuple)):
        raw_refs = list(references)
    else:
        raise FilmsValidationError(
            "INVALID_REFERENCES",
            "references must be a list of 0..10 reference objects.",
            status_code=400,
        )

    if len(raw_refs) > MAX_REFERENCE_IMAGES:
        raise FilmsValidationError(
            "TOO_MANY_REFERENCE_IMAGES",
            f"Qwen/Qwen-Image-2.1 supports at most {MAX_REFERENCE_IMAGES} reference images (got {len(raw_refs)}).",
            status_code=400,
        )

    if not isinstance(transparent_background, bool):
        raise FilmsValidationError(
            "INVALID_TRANSPARENT_BACKGROUND",
            "transparent_background must be a boolean.",
            status_code=400,
        )

    eff_tier = str(resolution_tier if resolution_tier is not None else "2k").strip().lower()
    if eff_tier not in VALID_RESOLUTION_TIERS:
        raise FilmsValidationError(
            "INVALID_RESOLUTION_TIER",
            f"Unsupported resolution_tier '{resolution_tier}'. Expected '2k' or '1k'.",
            status_code=400,
        )

    if backend is None or (isinstance(backend, str) and not backend.strip()):
        if agy_runner_fn is not None:
            eff_backend = "agy-local"
        elif genai_client_fn is not None:
            eff_backend = "gemini"
        else:
            eff_backend = DEFAULT_COMPILER_BACKEND
        norm_provider, _norm_preset = normalize_provider_spec(
            eff_backend,
            preset=preset,
            base_url=base_url,
            model_id=model_id,
            config=config,
            env=eff_env,
        )
    elif isinstance(backend, str):
        eff_backend = backend.strip()
        try:
            norm_provider, _norm_preset = normalize_provider_spec(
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
                exc.message,
                status_code=400,
                details=dict(exc.details or {}),
            ) from exc
    else:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported compiler backend '{backend}'.",
            status_code=400,
        )

    n_refs = len(raw_refs)
    mode = "t2i" if n_refs == 0 else ("single_edit" if n_refs == 1 else "multi_ref")

    # Validate reference path syntax purely in memory BEFORE capability probes or GCS I/O
    validated_ref_specs: List[Dict[str, Any]] = _validate_reference_specs_only(raw_refs) if n_refs >= 1 else []

    # 2) Dynamic prompt file load (fail-fast 500 PROMPT_FILE_MISSING if deleted)
    system_prompt = _load_qwen_image_system_prompt(n_refs, env=eff_env)

    # 3) Pre-flight cancellation + vision capability gate BEFORE GCS download (EC-04)
    use_agy_hook = (agy_runner_fn is not None) and (norm_provider in ("agy_local", "auto"))
    use_gemini_hook = (genai_client_fn is not None) and (
        norm_provider == "gemini" or (norm_provider == "auto" and not use_agy_hook)
    )
    use_legacy_hook = use_agy_hook or use_gemini_hook
    resolved_lane: str = "cli" if use_agy_hook else "api"
    if not use_legacy_hook:
        if cancel_token is not None and hasattr(cancel_token, "raise_if_cancelled"):
            try:
                cancel_token.raise_if_cancelled()
            except LLMProviderError as exc:
                raise FilmsError(
                    exc.code,
                    exc.message,
                    status_code=exc.status_code,
                    details=dict(exc.details or {}),
                ) from exc
        try:
            resolved_provider = resolve_provider(
                eff_backend,
                preset=preset,
                base_url=base_url,
                model_id=model_id,
                config=config,
                env=eff_env,
            )
            resolved_lane = resolved_provider.lane
            if n_refs >= 1 and resolved_provider.lane == "api":
                eff_api_key, _ = resolve_provider_credential(
                    resolved_provider.provider_id,
                    preset_id=resolved_provider.preset_id,
                    explicit_api_key=api_key,
                    config=config,
                    env=eff_env,
                )
                desc = probe_model_capabilities(
                    resolved_provider.provider_id,
                    resolved_provider.model_id,
                    preset_id=resolved_provider.preset_id,
                    base_url=resolved_provider.base_url,
                    api_key=eff_api_key,
                    executable_path=resolved_provider.executable_path,
                    config=config,
                    env=eff_env,
                    transport_fn=transport_fn,
                    subprocess_fn=subprocess_fn,
                    cancel_token=cancel_token,
                )
                validate_preflight_capabilities(
                    desc,
                    thinking=thinking if thinking is not None else resolved_provider.default_thinking,
                    has_images=True,
                    manual_wire_protocol=manual_wire_protocol,
                )
        except LLMProviderError as exc:
            err_details = dict(exc.details or {})
            err_details.setdefault("suggested_fallback", "raw")
            err_details.setdefault("provider_id", exc.provider_id)
            err_details.setdefault("model_id", exc.model_id)
            raise FilmsError(
                exc.code,
                exc.message,
                status_code=exc.status_code,
                details=err_details,
            ) from exc

    # 4) Isolated 0o700 scratch dir with unconditional cleanup
    tmp_dir = tempfile.mkdtemp(prefix="platodoom_qwen21_compile_")
    try:
        os.chmod(tmp_dir, 0o700)
    except OSError:
        pass

    try:
        staged_refs: List[Dict[str, Any]] = []
        if n_refs >= 1:
            staged_refs = _stage_references_for_compilation(
                store,
                raw_refs,
                tmp_dir,
                validated_specs=validated_ref_specs,
            )

        last_telemetry: Dict[str, Any] = {}

        def _invoke_once(user_prompt_text: str) -> Dict[str, Any]:
            if use_agy_hook:
                return _invoke_agy_local_compiler(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt_text,
                    schema=QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA,
                    tmp_dir=tmp_dir,
                    staged_refs=staged_refs,
                    env=eff_env,
                    agy_runner_fn=agy_runner_fn,
                )
            if use_gemini_hook:
                return _invoke_gemini_multimodal_compiler(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt_text,
                    schema=QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA,
                    staged_refs=staged_refs,
                    config=config,
                    env=eff_env,
                    genai_client_fn=genai_client_fn,
                )
            parsed_out, telem = _invoke_universal_image_compiler(
                system_prompt=system_prompt,
                user_prompt=user_prompt_text,
                schema=QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA,
                staged_refs=staged_refs,
                backend=eff_backend,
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
            )
            last_telemetry.clear()
            last_telemetry.update(telem)
            return parsed_out

        include_cli_paths = (resolved_lane == "cli")
        use_rel_cli_paths = include_cli_paths and (not use_agy_hook)

        user_prompt_1 = _build_compiler_user_prompt(
            raw_prompt=raw_prompt,
            staged_refs=staged_refs,
            transparent_background=transparent_background,
            resolution_tier=eff_tier,
            include_file_paths=include_cli_paths,
            use_relative_cli_image_paths=use_rel_cli_paths,
        )

        parsed_1 = _invoke_once(user_prompt_1)
        normalized, violations = _normalize_and_validate_compiled_output(parsed_1, reference_count=n_refs)
        repaired = False

        # 5) Bounded 1-retry structural repair if any hard Qwen-Image-2.1 rule failed
        if violations:
            user_prompt_repair = _build_compiler_user_prompt(
                raw_prompt=raw_prompt,
                staged_refs=staged_refs,
                transparent_background=transparent_background,
                resolution_tier=eff_tier,
                include_file_paths=include_cli_paths,
                use_relative_cli_image_paths=use_rel_cli_paths,
                repair_violations=violations,
                previous_output=normalized,
            )
            parsed_2 = _invoke_once(user_prompt_repair)
            normalized, violations = _normalize_and_validate_compiled_output(parsed_2, reference_count=n_refs)
            if violations:
                violation_summary = "; ".join(f"{v['code']}: {v['message']}" for v in violations[:3])
                raise FilmsError(
                    "INVALID_COMPILED_PROMPT",
                    f"Compiled prompt still violated Qwen-Image-2.1 rules after 1 bounded repair retry ({violation_summary}). "
                    "Retry or switch explicitly to Raw / Verbatim mode.",
                    status_code=502,
                    details={
                        "violations": violations,
                        "violation_codes": [v["code"] for v in violations],
                        "compiler_backend": eff_backend,
                        "suggested_fallback": "raw",
                    },
                )
            repaired = True

        compiled_prompt = normalized["rewritten_prompt"]
        wh_ratio = normalized["wh_ratio"]
        ratio_follow = normalized["ratio_follow"]
        effective_prompt = format_rgba_effective_prompt(compiled_prompt, transparent_background)
        compiler_ratio_suggestion = {"wh_ratio": wh_ratio, "ratio_follow": ratio_follow}
        recommended_dimensions = resolve_compiler_canvas_dimensions(
            wh_ratio=wh_ratio,
            ratio_follow=ratio_follow,
            resolution_tier=eff_tier,
            references=staged_refs,
        )
        lint_out = lint_qwen_image_prompt(compiled_prompt, reference_count=n_refs)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        response: Dict[str, Any] = {
            "ok": True,
            "mode": mode,
            "raw_prompt": raw_prompt,
            "compiled_prompt": compiled_prompt,
            "effective_prompt": effective_prompt,
            "wh_ratio": wh_ratio,
            "ratio_follow": ratio_follow,
            "compiler_ratio_suggestion": compiler_ratio_suggestion,
            "recommended_dimensions": recommended_dimensions,
            "syntax_warnings": lint_out["warnings"],
            "compiler_backend": eff_backend,
            "repaired": repaired,
            "elapsed_ms": elapsed_ms,
        }
        if last_telemetry:
            response["provider_id"] = last_telemetry.get("provider_id")
            response["preset_id"] = last_telemetry.get("preset_id")
            response["model_id"] = last_telemetry.get("model_id")
            response["thinking_applied"] = last_telemetry.get("thinking_applied")
            response["wire_control_used"] = last_telemetry.get("wire_control_used")
        return response
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
