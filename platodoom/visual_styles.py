"""
Visual Style Presets, Whole-Episode Resolution, Input Conditioning & Reference Provenance.

Pure-stdlib domain module (imported on hot startup path; < 2 ms overhead).
Single source of truth for FS-028 visual style controls across:
  - platodoom/channels.py (render profile routing, thin 6-section wrapper & validator)
  - platodoom/episode_compiler.py (contradiction-free LLM inputs & provenance guidance)
  - platodoom/films.py (Studio UI presets, channel defaults & per-clip provenance)
"""

from __future__ import annotations

import copy
import math
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

VALID_PROVENANCE_VALUES: Tuple[str, ...] = ("raw_photo", "stylized")
VALID_REF_IMAGE_SIZES: Tuple[str, ...] = ("match", "max")
VALID_BASE_UI_STEPS: Tuple[int, ...] = (20, 30)
DEFAULT_BASE_STEPS: int = 20
MIN_BASE_STEPS: int = 10
MAX_BASE_STEPS: int = 50
REF_IMAGE_MAX_EDGE_PX: int = 1536

VALID_VISUAL_RETENTION_MARKERS: Tuple[str, ...] = (
    "fully_preserved",
    "partially_preserved",
    "attribute_transfer",
    "weak_reference",
)
VALID_VISUAL_RETENTION_MODES: Tuple[str, ...] = (
    "auto",
    "fully_preserved",
    "partially_preserved",
    "attribute_transfer",
    "weak_reference",
)
FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS: Tuple[str, ...] = (
    "fully_copy",
    "partially_copy",
    "reference",
)
VISUAL_RETENTION_SHORT_LABELS: Dict[str, str] = {
    "fully_preserved": "Full",
    "partially_preserved": "Partial",
    "attribute_transfer": "Transfer",
    "weak_reference": "Weak",
}

VISUAL_STYLE_PRESETS: Dict[str, Dict[str, Any]] = {
    "photorealistic": {
        "id": "photorealistic",
        "preset": "photorealistic",
        "label": "Photorealistic (Default)",
        "is_stylized": False,
        "prompt": "",
        "short_tags": (
            "photorealistic",
            "live-action",
            "live action",
            "realism",
            "default",
        ),
        "default_style_opening": (
            "A candid live-action video captured with natural location lighting, "
            "authentic everyday surface texture, and organic real-world motion."
        ),
    },
    "low_poly_ps2": {
        "id": "low_poly_ps2",
        "preset": "low_poly_ps2",
        "label": "Low-Poly PS2 3D CG",
        "is_stylized": True,
        "prompt": (
            "Early-2000s PlayStation 2 low-poly 3D CG video game cutscene with visibly "
            "faceted low-polygon character and prop meshes, crisp flat and Gouraud vertex "
            "shading, low-resolution pixelated bitmap textures, bold arcade color contrast, "
            "and snappy game-engine animation cadence."
        ),
        "short_tags": (
            "low poly",
            "low-poly",
            "lowpoly",
            "ps2",
            "ps1",
            "retro 3d",
            "early 2000s 3d",
            "playstation 2",
            "playstation",
        ),
        "default_style_opening": (
            "The video is rendered in an early-2000s PlayStation 2 low-poly 3D CG cutscene "
            "style with visibly faceted polygon geometry, crisp flat and Gouraud vertex "
            "shading, and pixelated low-resolution game textures."
        ),
    },
    "claymation": {
        "id": "claymation",
        "preset": "claymation",
        "label": "Claymation Stop-Motion",
        "is_stylized": True,
        "prompt": (
            "Handcrafted stop-motion claymation animation built from matte plasticine "
            "modeling clay with tactile thumbprint textures, miniature physical diorama sets, "
            "soft tabletop studio lighting, and stepped 12fps stop-motion frame cadence."
        ),
        "short_tags": (
            "claymation",
            "stop-motion",
            "stop motion",
            "plasticine",
            "clay",
        ),
        "default_style_opening": (
            "The video is crafted in tactile stop-motion claymation with hand-sculpted "
            "plasticine figures, visible clay thumbprint textures, miniature tabletop set "
            "lighting, and stepped stop-motion frame cadence."
        ),
    },
}

_PRESET_ORDER: Tuple[str, ...] = ("photorealistic", "low_poly_ps2", "claymation")

_PHOTOREALISTIC_ALIASES = frozenset(
    {
        "photorealistic",
        "photorealistic (default)",
        "default",
        "live_action",
        "live-action",
        "live action",
        "realism",
        "none",
    }
)

_PRESET_LABEL_TO_ID: Dict[str, str] = {
    p["label"].strip().lower(): pid for pid, p in VISUAL_STYLE_PRESETS.items()
}

_LIVE_ACTION_AESTHETIC_HEADING_RE = re.compile(
    r"^\s*[-*]\s*\*\*\s*(?:look\s*&\s*lighting|visual\s*look|cinematography|"
    r"lighting\s*&\s*texture|visual\s*style|visual\s*appearance|camera\s*&\s*lighting)"
    r"\s*:?\s*\*\*",
    re.IGNORECASE,
)

_LIVE_ACTION_AESTHETIC_CONTENT_RE = re.compile(
    r"\b(?:live[-\s]?action(?:\s+everyday)?\s+realism|natural\s+location\s+lighting|"
    r"raw\s+exposure|subtle\s+digital\s+grain|authentic\s+surface\s+texture|"
    r"photorealistic|candid\s+live[-\s]?action)\b",
    re.IGNORECASE,
)

_NON_VERBAL_DIALOGUE_LINE_RE = re.compile(
    r"^\s*[-*]\s*\*\*\s*dialogue\s*:?\s*\*\*\s*"
    r"(?:off|none|disabled|(?:strictly\s+|purely\s+)?non[- ]?verbal(?:\s+only)?|"
    r"(?:strictly\s+|purely\s+)?(?:zero|no)\s+(?:spoken\s+)?dialogue[^.\n]*)[.\s]*$",
    re.IGNORECASE,
)

_NON_VERBAL_PHRASE_RULES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b(?:with\s+)?(?:strictly\s+|purely\s+)?(?:zero|no|without(?:\s+any)?)\s+"
            r"spoken\s+dialogue(?:\s+required|\s+needed|\s+allowed)?\b",
            re.IGNORECASE,
        ),
        "",
    ),
    (
        re.compile(
            r"\b(?:with\s+)?(?:strictly\s+|purely\s+)?(?:zero|no|without(?:\s+any)?)\s+"
            r"(?:human\s+)?(?:dialogue|speech(?:\s+or\s+voices)?|spoken\s+words?|spoken\s+lines?)"
            r"(?:\s+required|\s+needed|\s+allowed)?\b",
            re.IGNORECASE,
        ),
        "",
    ),
    (
        re.compile(r"\(\s*(?:purely\s+|strictly\s+)?non[- ]?verbal(?:\s+only)?\s*\)", re.IGNORECASE),
        "",
    ),
    (
        re.compile(r"\b(?:strictly|purely)\s+non[- ]?verbal(?:\s+only)?\b", re.IGNORECASE),
        "",
    ),
    (
        re.compile(r"\bnon[- ]?verbal\s+only\b", re.IGNORECASE),
        "",
    ),
    (
        re.compile(r"\bsilent\s+(physical\s+comedy|slapstick)\b", re.IGNORECASE),
        r"\1",
    ),
    (
        re.compile(r"\bdialogue\s*:\s*(?:off|none|non[- ]?verbal(?:\s+only)?)\b", re.IGNORECASE),
        "",
    ),
)

_BULLET_HEADING_PREFIX_RE = re.compile(r"^(\s*[-*]\s*(?:\*\*[^*]+\*\*\s*)?)(.*)$")

_DIALOGUE_OVERRIDE_PREFIX: str = "- **Dialogue (Active Clip Override):**"
_DIALOGUE_OVERRIDE_BULLET: str = (
    "- **Dialogue (Active Clip Override):** Spoken dialogue is active for this clip. "
    "Characters speak naturally on-screen or in off-screen voiceover using official MiniMax-H3 "
    "speaker IDs `(S1)`, `(S2)` and `<d>[Language] ...</d>` tags with clear natural mouth movement during on-screen speech."
)

_EXACT_CAMERA_TRANSLATIONS: Dict[str, str] = {
    "handheld 3/4 angled view with natural depth across the scene": (
        "3/4 angled view with clear spatial depth across the scene"
    ),
    "fixed high-angle corner perspective overlooking the scene": (
        "Fixed high-angle corner perspective overlooking the scene"
    ),
    "low-angle wide handheld view from near ground level": (
        "Low-angle wide framing from near ground level"
    ),
    "handheld view positioned behind and to one side of the action": (
        "Over-the-shoulder side-rear framing following the action"
    ),
    "handheld tracking view panning with the movement": (
        "Dynamic tracking camera panning smoothly with the movement"
    ),
    "candid handheld view with clear action readability": (
        "Medium-wide dynamic framing with clear action readability"
    ),
}

_LIVE_ACTION_CAMERA_STRIP_RULES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bcandid\s+handheld\s+view\b", re.IGNORECASE), "clear angled framing"),
    (re.compile(r"\bhandheld\s+tracking\s+view\b", re.IGNORECASE), "dynamic tracking camera"),
    (re.compile(r"\bhandheld\s+tracking\b", re.IGNORECASE), "dynamic tracking"),
    (re.compile(r"\bhandheld\s+view\b", re.IGNORECASE), "dynamic camera view"),
    (re.compile(r"\bwide\s+handheld\s+view\b", re.IGNORECASE), "wide framing"),
    (re.compile(r"\b(?:shaky[-\s]?cam|found[-\s]?footage|camcorder|bodycam|dslr)\b", re.IGNORECASE), "dynamic camera"),
    (re.compile(r"\bhandheld\b", re.IGNORECASE), ""),
    (re.compile(r"\bcandid\s+live[-\s]?action\b", re.IGNORECASE), "expressive"),
    (re.compile(r"\blive[-\s]?action\b", re.IGNORECASE), ""),
)

_STOP_WORDS = frozenset({"the", "a", "an", "in", "of", "and", "or", "with", "style", "visual", "look", "mode"})


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on", "y")
    return False


_CITATION_TAG_RE = re.compile(r"\[\s*cite\s*:[^\]]*\]", flags=re.IGNORECASE)


def _clean_whitespace(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip())


def sanitize_visual_style_text(text: Any) -> str:
    """Deterministically strip pasted citation markup (e.g. `[cite: 11]`) without altering creative prose."""
    cleaned = _CITATION_TAG_RE.sub("", str(text or ""))
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return _clean_whitespace(cleaned)


def _short_custom_label(prompt: str) -> str:
    cleaned = sanitize_visual_style_text(prompt)
    if not cleaned:
        return "Custom Style"
    if len(cleaned) <= 44:
        return cleaned
    return cleaned[:41].rstrip(" ,;:-") + "..."


def _compute_style_signature(preset: str, is_stylized: bool, prompt: str) -> str:
    if preset == "style_ref" and is_stylized:
        return "style_ref|1|style_ref"
    norm_prompt = sanitize_visual_style_text(prompt).lower()
    return f"{preset}|{int(bool(is_stylized))}|{norm_prompt}"


def _make_style_spec(
    *,
    preset: str,
    label: str,
    prompt: str,
    is_stylized: bool,
    triggered_by_style_ref: bool = False,
) -> Dict[str, Any]:
    clean_prompt = sanitize_visual_style_text(prompt) if is_stylized else ""
    clean_label = sanitize_visual_style_text(label) or ("Custom Style" if preset == "custom" else str(label or ""))
    return {
        "preset": preset,
        "label": clean_label,
        "prompt": clean_prompt,
        "is_stylized": bool(is_stylized),
        "triggered_by_style_ref": bool(triggered_by_style_ref),
        "signature": _compute_style_signature(preset, bool(is_stylized), clean_prompt),
    }


def _photorealistic_spec() -> Dict[str, Any]:
    pdef = VISUAL_STYLE_PRESETS["photorealistic"]
    return _make_style_spec(
        preset="photorealistic",
        label=pdef["label"],
        prompt="",
        is_stylized=False,
        triggered_by_style_ref=False,
    )


def list_visual_style_presets() -> List[Dict[str, Any]]:
    """Return ordered built-in starter presets for UI dropdown hydration (no custom CRUD)."""
    out: List[Dict[str, Any]] = []
    for pid in _PRESET_ORDER:
        item = copy.deepcopy(VISUAL_STYLE_PRESETS[pid])
        item["short_tags"] = list(item.get("short_tags") or ())
        out.append(item)
    return out


def normalize_visual_style_input(raw_style: Any) -> Optional[Dict[str, Any]]:
    """
    Normalize a raw visual style input (`None`, `str`, or `Mapping`) into a canonical
    `VisualStyleSpec` dict, or `None` when omitted (allowing channel-default inheritance).
    """
    if raw_style is None:
        return None

    if isinstance(raw_style, str):
        cleaned = sanitize_visual_style_text(raw_style)
        if not cleaned:
            return None
        low = cleaned.lower()
        if low in _PHOTOREALISTIC_ALIASES:
            return _photorealistic_spec()
        if low in VISUAL_STYLE_PRESETS:
            pdef = VISUAL_STYLE_PRESETS[low]
            return _make_style_spec(
                preset=low,
                label=pdef["label"],
                prompt=pdef["prompt"],
                is_stylized=bool(pdef["is_stylized"]),
            )
        if low in _PRESET_LABEL_TO_ID:
            pid = _PRESET_LABEL_TO_ID[low]
            pdef = VISUAL_STYLE_PRESETS[pid]
            return _make_style_spec(
                preset=pid,
                label=pdef["label"],
                prompt=pdef["prompt"],
                is_stylized=bool(pdef["is_stylized"]),
            )
        return _make_style_spec(
            preset="custom",
            label=_short_custom_label(cleaned),
            prompt=cleaned,
            is_stylized=True,
        )

    if isinstance(raw_style, Mapping):
        raw_preset = sanitize_visual_style_text(
            raw_style.get("preset")
            or raw_style.get("visual_style_preset")
            or raw_style.get("id")
            or ""
        ).lower()
        raw_prompt = sanitize_visual_style_text(
            raw_style.get("prompt")
            or raw_style.get("visual_style_prompt")
            or raw_style.get("text")
            or ""
        )
        raw_label = sanitize_visual_style_text(raw_style.get("label") or "")
        explicit_photo = _parse_bool(raw_style.get("explicit_photorealistic"))
        triggered_by_ref = _parse_bool(raw_style.get("triggered_by_style_ref"))

        if explicit_photo or raw_preset in _PHOTOREALISTIC_ALIASES:
            return _photorealistic_spec()

        if raw_preset in _PRESET_LABEL_TO_ID:
            raw_preset = _PRESET_LABEL_TO_ID[raw_preset]

        if raw_preset in VISUAL_STYLE_PRESETS:
            pdef = VISUAL_STYLE_PRESETS[raw_preset]
            if not pdef["is_stylized"]:
                return _photorealistic_spec()
            prompt_val = raw_prompt or pdef["prompt"]
            return _make_style_spec(
                preset=raw_preset,
                label=pdef["label"],
                prompt=prompt_val,
                is_stylized=True,
                triggered_by_style_ref=False,
            )

        if raw_preset == "style_ref" or triggered_by_ref:
            prompt_val = (
                raw_prompt
                or "Visual rendering treatment, color palette, shading, and texture style transferred directly from the attached Style Reference image."
            )
            return _make_style_spec(
                preset="style_ref",
                label=raw_label or "Style Reference Transfer",
                prompt=prompt_val,
                is_stylized=True,
                triggered_by_style_ref=True,
            )

        if raw_preset == "custom":
            if not raw_prompt:
                return None
            return _make_style_spec(
                preset="custom",
                label=raw_label or _short_custom_label(raw_prompt),
                prompt=raw_prompt,
                is_stylized=True,
                triggered_by_style_ref=False,
            )

        if raw_prompt:
            return _make_style_spec(
                preset="custom",
                label=raw_label or _short_custom_label(raw_prompt),
                prompt=raw_prompt,
                is_stylized=True,
                triggered_by_style_ref=False,
            )

        if raw_preset:
            return _make_style_spec(
                preset="custom",
                label=raw_label or _short_custom_label(raw_preset),
                prompt=raw_preset,
                is_stylized=True,
                triggered_by_style_ref=False,
            )

        if "is_stylized" in raw_style and raw_style.get("is_stylized") is False:
            return _photorealistic_spec()

        return None

    raise ValueError(f"Unsupported visual_style value type: {type(raw_style).__name__}")


def resolve_visual_style(
    *,
    episode_style: Any = None,
    channel_default_style: Any = None,
    has_style_reference: Optional[bool] = None,
    style_ref_slots: Sequence[int] = (),
) -> Dict[str, Any]:
    """
    Resolve whole-episode visual style with deterministic precedence:
      1. Explicit `episode_style` (including explicit `photorealistic` override)
      2. `channel_default_style`
      3. Built-in `photorealistic` default
    If resolved style is photorealistic AND a Style Reference image is attached,
    upgrades to `preset="style_ref"` (`is_stylized=True`, `triggered_by_style_ref=True`).
    Idempotent when given an already-resolved `style_ref` spec without explicit `has_style_reference=False`.
    """
    slots = [int(s) for s in (style_ref_slots or ()) if int(s) >= 1]
    explicit_no_style_ref = (has_style_reference is False) and not slots
    has_style_ref = bool(has_style_reference or slots)

    ep_norm = normalize_visual_style_input(episode_style)
    if ep_norm is not None and ep_norm.get("preset") == "style_ref" and explicit_no_style_ref:
        ep_norm = None

    ch_norm = normalize_visual_style_input(channel_default_style)
    if ch_norm is not None and ch_norm.get("preset") == "style_ref" and explicit_no_style_ref:
        ch_norm = None

    chosen = ep_norm if ep_norm is not None else (ch_norm if ch_norm is not None else _photorealistic_spec())

    if not chosen["is_stylized"] and has_style_ref:
        if slots:
            slots_txt = " and ".join(f"<Subject {s}>" for s in slots)
            prompt = (
                f"Visual rendering treatment, color palette, shading, and texture style "
                f"transferred directly from {slots_txt}."
            )
        else:
            prompt = (
                "Visual rendering treatment, color palette, shading, and texture style "
                "transferred directly from the attached Style Reference image."
            )
        return _make_style_spec(
            preset="style_ref",
            label="Style Reference Transfer",
            prompt=prompt,
            is_stylized=True,
            triggered_by_style_ref=True,
        )

    return copy.deepcopy(chosen)


def build_default_style_opening(
    visual_style: Optional[Mapping[str, Any]],
    *,
    style_ref_slots: Sequence[int] = (),
) -> str:
    """
    Build a guaranteed non-empty 1-2 sentence positive-only plain-English style opening
    placed on its own dedicated line immediately above `[Shot 1]`.
    """
    slots = [int(s) for s in (style_ref_slots or ()) if int(s) >= 1]
    vs = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=bool(slots),
        style_ref_slots=slots,
    )
    slots_txt = " and ".join(f"<Subject {s}>" for s in slots) if slots else ""

    if not vs["is_stylized"]:
        return VISUAL_STYLE_PRESETS["photorealistic"]["default_style_opening"]

    if vs["preset"] == "style_ref" or vs.get("triggered_by_style_ref"):
        if slots_txt:
            return (
                f"The video is rendered in the visual style of {slots_txt}, adopting its "
                f"surface textures, shading model, lighting treatment, and color palette across the scene."
            )
        return (
            "The video is rendered in the visual style of the attached style reference, "
            "adopting its surface textures, shading model, lighting treatment, and color palette."
        )

    preset_id = vs.get("preset") or ""
    prompt_val = _clean_whitespace(vs.get("prompt") or "")
    if preset_id in VISUAL_STYLE_PRESETS and prompt_val == VISUAL_STYLE_PRESETS[preset_id]["prompt"]:
        base_opening = VISUAL_STYLE_PRESETS[preset_id]["default_style_opening"]
        if slots_txt:
            return (
                f"{base_opening} Its overall surface rendering, shading, and color palette "
                f"follow the visual treatment of {slots_txt}."
            )
        return base_opening

    clean_body = prompt_val.rstrip(". ")
    if not clean_body:
        clean_body = "distinct stylized artwork"
    if slots_txt:
        return (
            f"The video is rendered in the visual style of {slots_txt}, featuring {clean_body}."
        )
    low = clean_body.lower()
    if low.startswith(("the video", "this video", "a ", "an ")):
        return f"{clean_body[0].upper()}{clean_body[1:]}."
    return f"The video is rendered in {clean_body}."


def condition_aesthetics_markdown_for_style(
    aesthetics_md: str,
    visual_style: Optional[Mapping[str, Any]],
) -> str:
    """
    Selectively condition channel `aesthetics.md` for the active visual style:
      - Photorealistic: returns `aesthetics_md` byte-for-byte unchanged.
      - Stylized: strips live-action visual `Look & Lighting` lines/phrases while
        preserving `- **Motion & Physics:**` and `- **Sound:**` DNA verbatim, and
        inserts `- **Visual Style (Active Override):** ...`.
    """
    if not isinstance(visual_style, Mapping) or not bool(visual_style.get("is_stylized")):
        return aesthetics_md

    raw_text = str(aesthetics_md or "")
    style_prompt = _clean_whitespace(visual_style.get("prompt") or "")
    if not style_prompt:
        style_prompt = _clean_whitespace(visual_style.get("label") or "Custom stylized visual treatment")
    override_line = f"- **Visual Style (Active Override):** {style_prompt}"

    kept_lines: List[str] = []
    heading_idx: Optional[int] = None
    for line in raw_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and heading_idx is None:
            heading_idx = len(kept_lines)
            kept_lines.append(line)
            continue
        if _LIVE_ACTION_AESTHETIC_HEADING_RE.match(line):
            continue
        if stripped and _LIVE_ACTION_AESTHETIC_CONTENT_RE.search(stripped):
            # Only strip non-motion/non-sound lines containing live-action visual look phrases.
            low_s = stripped.lower()
            if "**motion" not in low_s and "**sound" not in low_s:
                continue
        kept_lines.append(line)

    if heading_idx is not None:
        insert_at = heading_idx + 1
        while insert_at < len(kept_lines) and not kept_lines[insert_at].strip():
            insert_at += 1
        kept_lines.insert(insert_at, override_line)
        if insert_at == heading_idx + 1:
            kept_lines.insert(insert_at, "")
    else:
        kept_lines.insert(0, override_line)

    # Collapse redundant consecutive blank lines
    out_lines: List[str] = []
    prev_blank = False
    for ln in kept_lines:
        is_blank = not ln.strip()
        if is_blank and prev_blank:
            continue
        out_lines.append(ln)
        prev_blank = is_blank
    return "\n".join(out_lines).strip()


def condition_aesthetics_markdown_for_dialogue(
    aesthetics_md: str,
    dialogue_mode: str,
) -> str:
    """
    Selectively condition channel `aesthetics.md` / `aesthetic_vibe` for per-clip dialogue:
      - `non_verbal_only` (or anything other than `dialogue_allowed`): returns `aesthetics_md`
        byte-for-byte unchanged.
      - `dialogue_allowed`: surgically removes contradictory non-verbal / zero-dialogue clauses
        (such as knightcore's "with zero spoken dialogue required") while preserving look,
        Visual Style overrides, motion/physics, and ambient/foley sound DNA verbatim, and
        appends an explicit active Dialogue override bullet without mutating disk/GCS.
    """
    if str(dialogue_mode or "non_verbal_only").strip().lower() != "dialogue_allowed":
        return aesthetics_md

    raw_text = str(aesthetics_md or "")
    if not raw_text.strip():
        return _DIALOGUE_OVERRIDE_BULLET

    kept_lines: List[str] = []
    has_override_already = False

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            kept_lines.append("")
            continue
        if stripped.startswith(_DIALOGUE_OVERRIDE_PREFIX):
            has_override_already = True
            kept_lines.append(line)
            continue
        if stripped.startswith("- **Visual Style (Active Override):**"):
            kept_lines.append(line)
            continue
        if _NON_VERBAL_DIALOGUE_LINE_RE.match(line):
            continue

        m_pref = _BULLET_HEADING_PREFIX_RE.match(line)
        prefix = m_pref.group(1) if m_pref else ""
        body = m_pref.group(2) if m_pref else line

        updated = body
        for pat, repl in _NON_VERBAL_PHRASE_RULES:
            updated = pat.sub(repl, updated)

        if updated != body:
            updated = re.sub(r"[ \t]{2,}", " ", updated)
            updated = re.sub(
                r"(?:,?\s*\b(?:and|with|or)\s*)+(?=[.,;:!?]|$)",
                "",
                updated,
                flags=re.IGNORECASE,
            )
            updated = re.sub(r"\s+([.,;:!?])", r"\1", updated)
            updated = re.sub(r"[,;:]+\s*([.!?])", r"\1", updated)
            updated = re.sub(r",\s*,+", ",", updated)
            updated = updated.lstrip(" ,;:-").strip()
            if not re.search(r"[A-Za-z0-9]", updated):
                continue
            if prefix:
                kept_lines.append(f"{prefix.rstrip()} {updated}")
            else:
                kept_lines.append(updated)
        else:
            kept_lines.append(line)

    if not has_override_already:
        kept_lines.append(_DIALOGUE_OVERRIDE_BULLET)

    out_lines: List[str] = []
    prev_blank = False
    for ln in kept_lines:
        is_blank = not ln.strip()
        if is_blank and prev_blank:
            continue
        out_lines.append(ln)
        prev_blank = is_blank
    return "\n".join(out_lines).strip()


def translate_camera_style_for_style(
    camera_text: str,
    visual_style: Optional[Mapping[str, Any]],
) -> str:
    """
    Translate live-action camera strings (e.g. `"Handheld 3/4 angled view..."`) into
    medium-neutral framing/movement intent when stylized; unchanged when photorealistic.
    """
    if not isinstance(visual_style, Mapping) or not bool(visual_style.get("is_stylized")):
        return camera_text

    cleaned = _clean_whitespace(camera_text)
    if not cleaned:
        return "Clear dynamic framing with readable spatial depth"

    exact = _EXACT_CAMERA_TRANSLATIONS.get(cleaned.lower())
    if exact:
        return exact

    out = cleaned
    for pattern, repl in _LIVE_ACTION_CAMERA_STRIP_RULES:
        out = pattern.sub(repl, out)
    out = re.sub(r"\s+", " ", out).strip(" ,;-")
    if not out:
        return "Clear dynamic framing with readable spatial depth"
    return out[0].upper() + out[1:]


def normalize_reference_provenance(
    raw_provenance: Any = None,
    *,
    already_stylized: Any = None,
    style_label: Any = None,
) -> Tuple[str, str]:
    """Normalize uploaded reference provenance to `('raw_photo' | 'stylized', style_label)`."""
    if raw_provenance is not None and str(raw_provenance).strip():
        rp = str(raw_provenance).strip().lower()
        prov = (
            "stylized"
            if rp in ("stylized", "already_stylized", "pre_stylized", "pre-stylized", "target_style")
            else "raw_photo"
        )
    else:
        prov = "stylized" if _parse_bool(already_stylized) else "raw_photo"

    clean_label = _clean_whitespace(style_label)[:80]
    if prov != "stylized":
        clean_label = ""
    return prov, clean_label


def _normalize_match_phrase(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").strip().lower()).strip()


def style_label_matches_visual_style(
    style_label: str,
    visual_style: Optional[Mapping[str, Any]],
) -> bool:
    """
    Return True iff a non-empty saved `style_label` matches the active stylized
    episode `visual_style`. Empty/unset labels ALWAYS return False (default to restyle).
    """
    norm_lbl = _normalize_match_phrase(style_label)
    if not norm_lbl or len(norm_lbl) < 2:
        return False
    if not isinstance(visual_style, Mapping) or not bool(visual_style.get("is_stylized")):
        return False

    preset_id = str(visual_style.get("preset") or "").strip().lower()
    haystack_parts = [
        _normalize_match_phrase(preset_id),
        _normalize_match_phrase(str(visual_style.get("label") or "")),
        _normalize_match_phrase(str(visual_style.get("prompt") or "")),
    ]
    tags: List[str] = []
    if preset_id in VISUAL_STYLE_PRESETS:
        for t in VISUAL_STYLE_PRESETS[preset_id].get("short_tags") or ():
            nt = _normalize_match_phrase(str(t))
            if nt:
                tags.append(nt)
                haystack_parts.append(nt)

    haystack = " ".join(p for p in haystack_parts if p)
    if not haystack:
        return False

    # Compact variant handles "lowpoly" vs "low poly"
    compact_lbl = norm_lbl.replace(" ", "")
    compact_hay = haystack.replace(" ", "")

    # Direct exact/word-bounded phrase match
    if re.search(rf"(?:^|\s){re.escape(norm_lbl)}(?:\s|$)", haystack):
        return True
    if len(compact_lbl) >= 4 and compact_lbl in compact_hay:
        return True

    # Check preset short tags appearing in label
    for tag in tags:
        if re.search(rf"(?:^|\s){re.escape(tag)}(?:\s|$)", norm_lbl):
            return True
        ctag = tag.replace(" ", "")
        if len(ctag) >= 4 and ctag in compact_lbl:
            return True

    # Meaningful token overlap (all significant label tokens present in haystack)
    lbl_tokens = [tok for tok in norm_lbl.split() if len(tok) >= 2 and tok not in _STOP_WORDS]
    hay_tokens = set(haystack.split())
    if lbl_tokens and all(tok in hay_tokens for tok in lbl_tokens):
        return True

    return False


def validate_stylized_promotion_provenance(
    provenance: Any = None,
    style_label: Any = None,
    *,
    visual_style: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, str]:
    """
    Validates mandatory dual provenance tagging (`provenance` + `style_label`) for
    Image Studio promotion and RefRegistry entries (FS-050 §3.3.3, EC-12).
    Whenever `visual_style.is_stylized == True` or `provenance == "stylized"`,
    requires a non-empty `style_label` (and exact `style_label_matches_visual_style()`
    match when `visual_style.is_stylized == True`), failing fast with `ValueError`
    prefixed by `MISSING_STYLE_LABEL`.
    """
    is_stylized_channel = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))
    raw_clean_label = _clean_whitespace(style_label)[:80]
    prov, _ = normalize_reference_provenance(provenance, style_label=raw_clean_label)

    if is_stylized_channel or prov == "stylized":
        if not raw_clean_label:
            raise ValueError(
                "MISSING_STYLE_LABEL: Stylized promotion requires a non-empty style_label "
                "matching the active visual style."
            )
        if is_stylized_channel and not style_label_matches_visual_style(raw_clean_label, visual_style):
            raise ValueError(
                f"MISSING_STYLE_LABEL: style_label '{raw_clean_label}' does not match "
                "the active stylized visual_style."
            )
        return "stylized", raw_clean_label

    return "raw_photo", ""


def _infer_ref_kind(ref: Mapping[str, Any]) -> str:
    raw_k = str(ref.get("kind") or "").strip().lower()
    raw_cat = str(ref.get("category") or "").strip().lower()
    raw_sub = str(ref.get("asset_subfolder") or "").strip().lower()
    obj_path = str(
        ref.get("object_path")
        or ref.get("gcs_object_path")
        or ref.get("drive_rel_path")
        or ref.get("gcs_uri")
        or ""
    ).strip().lower()
    if raw_k == "style" or raw_cat == "styles" or "/styles/" in obj_path or obj_path.startswith("refs/styles/"):
        return "style"
    if raw_k in ("person", "prop", "weapon", "vehicle", "set"):
        return raw_k
    if raw_sub == "weapons":
        return "weapon"
    if raw_sub == "vehicles":
        return "vehicle"
    if raw_sub == "props":
        return "prop"
    if raw_cat == "people" or "/people/" in obj_path or obj_path.startswith("refs/people/"):
        return "person"
    if raw_cat == "assets" or "/assets/" in obj_path or obj_path.startswith("refs/assets/"):
        return "prop"
    if raw_cat == "scenes" or "/scenes/" in obj_path or obj_path.startswith("refs/scenes/"):
        return "set"
    return "set"


def normalize_visual_retention_mode(
    raw: Any,
    *,
    allow_auto: bool = True,
) -> str:
    """
    Validate and normalize a visual reference's `retention_mode` token.
    Accepts `None` / `""` / `"auto"` (when `allow_auto=True`) or one of MiniMax-H3's
    four official visual markers (`fully_preserved`, `partially_preserved`,
    `attribute_transfer`, `weak_reference`).
    Raises `ValueError` on non-string values, audio-only markers (`fully_copy`,
    `partially_copy`, `reference`), or any unrecognized string.
    """
    valid_tuple = VALID_VISUAL_RETENTION_MODES if allow_auto else VALID_VISUAL_RETENTION_MARKERS
    valid_str = ", ".join(valid_tuple)
    if raw is None:
        if allow_auto:
            return "auto"
        raise ValueError(f"Visual retention marker is required. Valid values: {valid_str}.")
    if isinstance(raw, bool) or not isinstance(raw, str):
        raise ValueError(
            f"Invalid visual retention_mode type '{type(raw).__name__}'. "
            f"Expected string in ({valid_str})."
        )
    cleaned = raw.strip().lower()
    if not cleaned:
        if allow_auto:
            return "auto"
        raise ValueError(f"Visual retention marker cannot be empty. Valid values: {valid_str}.")
    if cleaned in FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS:
        raise ValueError(
            f"Audio-only retention marker '{cleaned}' is forbidden on visual references. "
            f"Valid visual retention modes: {valid_str}."
        )
    if cleaned == "auto":
        if allow_auto:
            return "auto"
        raise ValueError(
            f"'auto' is not a concrete MiniMax-H3 visual marker. Valid markers: {valid_str}."
        )
    if cleaned in VALID_VISUAL_RETENTION_MARKERS:
        return cleaned
    raise ValueError(
        f"Invalid visual retention_mode '{raw.strip()}'. Valid visual retention modes: {valid_str}."
    )


def resolve_effective_visual_retention(
    ref: Mapping[str, Any],
    visual_style: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deterministic single-source-of-truth visual retention resolver (FS-030):
      - Validates `ref.get("retention_mode")` (`"auto"` or explicit visual marker).
      - Resolves `Auto` deterministically via `resolve_effective_clip_provenance`.
      - Explicit manual overrides strictly take precedence over `Auto` and FS-028's
        `Auto`-only raw-photo and `style` clamps.
      - Computes non-blocking physics advisory flags for high-conflict manual overrides.
    """
    kind = _infer_ref_kind(ref)
    frame_role = str(ref.get("frame_role") or "reference").strip().lower()
    is_pinned_keyframe = frame_role in ("start_frame", "middle_frame", "end_frame")
    mode = normalize_visual_retention_mode(ref.get("retention_mode"), allow_auto=True)
    prov_info = resolve_effective_clip_provenance(ref, visual_style)
    auto_marker = "fully_preserved" if is_pinned_keyframe else str(prov_info["recommended_marker"])
    is_manual = mode != "auto"
    locked_marker = mode if is_manual else auto_marker
    is_stylized = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))
    stored_prov = str(prov_info.get("stored_provenance") or prov_info.get("provenance") or "raw_photo").strip().lower()
    prov_override = prov_info.get("provenance_override")
    underlying_is_raw = stored_prov != "stylized"

    high_conflict_advisory: Optional[str] = None
    advisory_message: str = ""
    if not is_pinned_keyframe:
        if kind == "style":
            if is_manual and locked_marker == "fully_preserved":
                high_conflict_advisory = "STYLE_REF_FULLY_PRESERVED"
                advisory_message = (
                    "Style reference pinned to fully_preserved: MiniMax-H3 may copy the style image's "
                    "literal cast, objects, and layout instead of transferring only its visual treatment."
                )
        elif kind not in ("person", "set") and is_stylized and underlying_is_raw and (locked_marker == "fully_preserved" or prov_override == "stylized"):
            high_conflict_advisory = "RAW_PHOTO_FULLY_PRESERVED_STYLIZED"
            advisory_message = (
                "Raw photo pinned to fully_preserved or Keep as-is under active stylization: "
                "H3-VisualVAE photographic pixel latents (especially studio/ortho shots on white backdrops) "
                "may pull photographic surfaces, lighting, and studio backgrounds into the stylized render."
            )

    return {
        "kind": kind,
        "retention_mode": mode,
        "locked_marker": locked_marker,
        "auto_marker": auto_marker,
        "is_manual_override": is_manual,
        "short_label": VISUAL_RETENTION_SHORT_LABELS.get(locked_marker, locked_marker),
        "auto_short_label": VISUAL_RETENTION_SHORT_LABELS.get(auto_marker, auto_marker),
        "provenance": str(prov_info.get("provenance") or "photorealistic"),
        "stored_provenance": stored_prov,
        "provenance_override": prov_override,
        "already_in_target_style": bool(prov_info.get("already_in_target_style")),
        "high_conflict_advisory": high_conflict_advisory,
        "advisory_message": advisory_message,
    }


def build_default_retention_explanation(
    kind: str,
    marker: str,
    prov_info: Optional[Mapping[str, Any]] = None,
    is_stylized: bool = False,
    *,
    frame_role: str = "reference",
) -> str:
    """
    Build a concise, positive-only plain-English `retention_analysis:` explanation clause
    tailored accurately to `(kind, marker, provenance, is_stylized, frame_role)` ending with `.`.
    """
    norm_kind = str(kind or "set").strip().lower()
    norm_role = str(frame_role or "reference").strip().lower()
    norm_marker = normalize_visual_retention_mode(marker, allow_auto=False)
    prov = str((prov_info or {}).get("provenance") or ("stylized" if (prov_info or {}).get("already_in_target_style") else "raw_photo")).strip().lower()
    asset_word = norm_kind if norm_kind in ("weapon", "prop", "vehicle") else "object"

    if norm_role == "start_frame":
        if norm_marker == "fully_preserved":
            return "matches the opening framing, lighting, and initial subject posture directly as the first frame."
        if norm_marker == "partially_preserved":
            return "anchors the opening composition and subject stance while adapting subtle details smoothly into the motion."
        if norm_marker == "attribute_transfer":
            return "transfers the opening lighting, color palette, and tonal cues into the start of the shot."
        return "serves as loose opening compositional and atmospheric inspiration for the start of the shot."

    if norm_role == "middle_frame":
        if norm_marker == "fully_preserved":
            return "anchors the mid-clip spatial layout, subject posture, and framing cleanly at the target keyframe timestamp."
        if norm_marker == "partially_preserved":
            return "guides the mid-clip spatial layout and posture while allowing motion transitions to adapt naturally."
        if norm_marker == "attribute_transfer":
            return "transfers mid-clip lighting, palette, and tonal styling at the keyframe beat."
        return "serves as loose mid-clip compositional and mood inspiration for the keyframe beat."

    if norm_role == "end_frame":
        if norm_marker == "fully_preserved":
            return "resolves the concluding framing, environment, and final posture cleanly onto the final frame."
        if norm_marker == "partially_preserved":
            return "guides the concluding composition and destination framing while adapting fine details cleanly."
        if norm_marker == "attribute_transfer":
            return "transfers concluding lighting, palette, and atmospheric cues as the shot resolves."
        return "serves as loose concluding compositional and mood inspiration for the end of the shot."

    if norm_marker == "fully_preserved":
        if norm_kind == "style":
            return (
                "preserves the style reference image's visual rendering treatment, color palette, "
                "shading, and recognizable visual elements consistently across the scene."
            )
        if not is_stylized:
            if norm_kind == "person":
                return "maintains the character's visual identity, silhouette, proportions, markings, and surface traits depicted in the reference image consistently across the scene."
            if norm_kind in ("weapon", "prop", "vehicle"):
                return f"maintains the {asset_word}'s recognizable design, scale, and surface details throughout the action."
            return "preserves the location's spatial layout, environmental elements, ground/sky/surface details, and lighting consistently across the scene."
        if prov == "stylized":
            if norm_kind == "person":
                return "retains the already-stylized character's visual identity, silhouette, proportions, markings, and existing stylized rendering consistently."
            if norm_kind in ("weapon", "prop", "vehicle"):
                return f"retains the already-stylized {asset_word}'s geometry, proportions, and existing stylized rendering across the scene."
            return "retains the already-stylized environment layout and existing stylized surface treatment across the scene."
        if norm_kind == "person":
            return "preserves the character's full visual identity, silhouette, proportions, markings, and surface traits directly from the reference image across the scene."
        if norm_kind in ("weapon", "prop", "vehicle"):
            return f"preserves the {asset_word}'s full geometry, material finish, and surface details directly from the reference image across the action."
        return "preserves the environment's full spatial layout, visual elements, surface details, and lighting directly from the reference image."

    if norm_marker == "partially_preserved":
        if norm_kind == "style":
            return "retains recognizable stylistic elements, color palette, and motifs from the style reference while adapting them flexibly to the scene."
        if not is_stylized:
            if norm_kind == "person":
                return "retains the character's recognizable visual identity, silhouette, and proportions while allowing surface details, framing, and lighting to adapt naturally to the scene."
            if norm_kind in ("weapon", "prop", "vehicle"):
                return f"retains the {asset_word}'s recognizable silhouette and core design while allowing surface details and lighting to adapt to the scene."
            return "retains the location's spatial layout and recognizable environmental landmarks while adapting perspective and lighting to camera motion."
        if prov == "stylized":
            if norm_kind == "person":
                return "retains the character's core visual identity and silhouette while adapting surface details, framing, and stylized lighting to the scene."
            if norm_kind in ("weapon", "prop", "vehicle"):
                return f"retains the {asset_word}'s recognizable silhouette and design cues while adapting its stylized details and lighting to the action."
            return "retains the stylized environment's spatial layout while adapting framing and lighting to the camera movement."
        if norm_kind == "person":
            return "retains the character's core visual identity, silhouette, proportions, and primary color markings while adapting surfaces, materials, and lighting into the target visual style."
        if norm_kind in ("weapon", "prop", "vehicle"):
            return f"retains the {asset_word}'s recognizable silhouette and design cues while transforming its geometry, materials, and shading into the target visual style."
        return "retains overall spatial layout and recognizable landmarks while rebuilding surfaces, geometry, and lighting in the target visual style."

    if norm_marker == "attribute_transfer":
        if norm_kind == "style":
            return (
                "transfers its visual rendering style, shading, surface texture, and color palette onto "
                "the video while keeping its original cast, objects, and layout separate from the target scene."
            )
        if norm_kind == "person":
            return "transfers selected visual attributes such as color palette, markings, surface finish, or visual treatment from the reference onto the target subject or scene."
        if norm_kind in ("weapon", "prop", "vehicle"):
            return f"transfers selected visual attributes such as surface finish, color scheme, or design motifs from the {asset_word} reference onto the target scene."
        return "transfers atmospheric lighting, color palette, and surface material cues from the environment reference onto the target scene."

    # weak_reference
    if norm_kind == "style":
        return "provides loose stylistic, atmospheric, and color-mood inspiration for the video."
    if norm_kind == "person":
        return "serves as loose visual inspiration for overall styling, mood, or general character archetype."
    if norm_kind in ("weapon", "prop", "vehicle"):
        return f"serves as loose category, aesthetic, and visual mood inspiration for the {asset_word} motif in the scene."
    return "serves as loose compositional, spatial, and atmospheric inspiration for the setting."


def resolve_effective_clip_provenance(
    ref: Mapping[str, Any],
    visual_style: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """
    Resolve effective per-clip provenance and recommended MiniMax-H3 retention marker
    for a visual reference slot under the active episode visual style.
    """
    kind = _infer_ref_kind(ref)
    if kind == "style":
        return {
            "provenance": "style",
            "stored_provenance": "style",
            "already_in_target_style": False,
            "style_label": "",
            "provenance_override": None,
            "recommended_marker": "attribute_transfer",
        }

    stored_prov, style_label = normalize_reference_provenance(
        ref.get("provenance"),
        already_stylized=ref.get("already_stylized"),
        style_label=ref.get("style_label"),
    )
    is_stylized = bool(isinstance(visual_style, Mapping) and visual_style.get("is_stylized"))

    if not is_stylized:
        return {
            "provenance": "photorealistic",
            "stored_provenance": stored_prov,
            "already_in_target_style": False,
            "style_label": style_label,
            "provenance_override": None,
            "recommended_marker": "fully_preserved",
        }

    raw_override = str(ref.get("provenance_override") or "").strip().lower()
    if raw_override in ("stylized", "already_stylized", "keep_as_is"):
        return {
            "provenance": "stylized",
            "stored_provenance": stored_prov,
            "already_in_target_style": True,
            "style_label": style_label,
            "provenance_override": "stylized",
            "recommended_marker": "fully_preserved",
        }
    if raw_override in ("raw_photo", "restyle", "raw"):
        return {
            "provenance": "raw_photo",
            "stored_provenance": stored_prov,
            "already_in_target_style": False,
            "style_label": style_label,
            "provenance_override": "raw_photo",
            "recommended_marker": "partially_preserved",
        }

    if ref.get("keep_as_is") is not None:
        keep_bool = _parse_bool(ref.get("keep_as_is"))
        ov = "stylized" if keep_bool else "raw_photo"
        return {
            "provenance": ov,
            "stored_provenance": stored_prov,
            "already_in_target_style": keep_bool,
            "style_label": style_label,
            "provenance_override": ov,
            "recommended_marker": "fully_preserved" if keep_bool else "partially_preserved",
        }

    matched = stored_prov == "stylized" and style_label_matches_visual_style(style_label, visual_style)
    if matched:
        return {
            "provenance": "stylized",
            "stored_provenance": stored_prov,
            "already_in_target_style": True,
            "style_label": style_label,
            "provenance_override": None,
            "recommended_marker": "fully_preserved",
        }

    return {
        "provenance": "raw_photo",
        "stored_provenance": stored_prov,
        "already_in_target_style": False,
        "style_label": style_label,
        "provenance_override": None,
        "recommended_marker": "fully_preserved" if kind in ("person", "set") else "partially_preserved",
    }


def validate_ref_image_max_edge_px(
    raw_val: Any,
    *,
    default: int = REF_IMAGE_MAX_EDGE_PX,
) -> int:
    """
    Validates L4 compute-budget ceiling `ref_image_max_edge_px` (FS-046 F-07, EC-13).
    Accepts `None` or empty string -> `default` (`1536`), or an integer in `[1, 1536]`.
    Rejects booleans, non-integer floats/strings, non-positive values, and values > 1536.
    """
    if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
        return int(default)
    if isinstance(raw_val, bool):
        raise ValueError(f"ref_image_max_edge_px must be an integer in [1, {REF_IMAGE_MAX_EDGE_PX}] (got bool).")
    if isinstance(raw_val, int):
        val = int(raw_val)
    elif isinstance(raw_val, float):
        if not math.isfinite(raw_val) or not raw_val.is_integer():
            raise ValueError(
                f"ref_image_max_edge_px must be a whole integer in [1, {REF_IMAGE_MAX_EDGE_PX}] (got {raw_val!r})."
            )
        val = int(raw_val)
    elif isinstance(raw_val, str):
        text = raw_val.strip()
        if not re.fullmatch(r"[+-]?\d+", text):
            raise ValueError(
                f"ref_image_max_edge_px must be an integer in [1, {REF_IMAGE_MAX_EDGE_PX}] (got {raw_val!r})."
            )
        val = int(text)
    else:
        raise ValueError(
            f"ref_image_max_edge_px must be an integer in [1, {REF_IMAGE_MAX_EDGE_PX}] (got {type(raw_val).__name__})."
        )
    if val < 1 or val > REF_IMAGE_MAX_EDGE_PX:
        raise ValueError(
            f"ref_image_max_edge_px must be within [1, {REF_IMAGE_MAX_EDGE_PX}] (got {val})."
        )
    return val


def compute_capped_ref_dimensions(
    width: int,
    height: int,
    *,
    max_edge_px: int = REF_IMAGE_MAX_EDGE_PX,
) -> Tuple[int, int]:
    """
    Computes proportional reference-image dimensions capped at `max_edge_px <= 1536`
    longest edge (FS-046 F-07, EC-13). Never upscales smaller uploads.
    """
    if isinstance(width, bool) or not isinstance(width, int) or width < 1:
        raise ValueError(f"width must be a positive integer (got {width!r}).")
    if isinstance(height, bool) or not isinstance(height, int) or height < 1:
        raise ValueError(f"height must be a positive integer (got {height!r}).")
    cap = validate_ref_image_max_edge_px(max_edge_px)
    if max(width, height) <= cap:
        return (width, height)
    if width >= height:
        new_w = cap
        new_h = max(1, int(round(height * (cap / float(width)))))
    else:
        new_h = cap
        new_w = max(1, int(round(width * (cap / float(height)))))
    return (new_w, new_h)


def resolve_ref_image_size(
    clips_or_refs: Sequence[Mapping[str, Any]],
    *,
    requested_ref_image_size: Any = None,
    is_stylized: bool = False,
    visual_style: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Determine MiniMax-H3 `ref_image_size` (`"match"` or `"max"`, FS-046 §2.2):
      - Explicit `"match"` or `"max"` override is always honored.
      - Character-bearing episodes/clips (any ref with kind == `"person"`) default to
        `"max"` on BOTH photorealistic and stylized channels (paired with the
        `<= 1536 px` longest-edge ceiling in `REF_IMAGE_MAX_EDGE_PX`).
      - Non-character episodes preserve prior provenance-based sizing (`"max"` only when
        stylized and all content refs are already stylized; otherwise `"match"`).
    """
    req = str(requested_ref_image_size or "").strip().lower()
    if req == "match":
        return "match"
    if req == "max":
        return "max"

    refs: List[Mapping[str, Any]] = []
    for item in clips_or_refs or ():
        if not isinstance(item, Mapping):
            continue
        if isinstance(item.get("references"), list):
            for r in item["references"]:
                if isinstance(r, Mapping):
                    refs.append(r)
        else:
            refs.append(item)

    if any(_infer_ref_kind(r) == "person" for r in refs):
        return "max"

    if not is_stylized:
        return "match"

    content_refs = [r for r in refs if _infer_ref_kind(r) in ("person", "prop", "weapon", "vehicle", "set")]
    if not content_refs:
        return "match"

    for r in content_refs:
        if isinstance(visual_style, Mapping):
            eff = resolve_effective_clip_provenance(r, visual_style)
            if eff["provenance"] != "stylized":
                return "match"
        else:
            raw_ov = str(r.get("provenance_override") or "").strip().lower()
            if raw_ov in ("raw_photo", "restyle", "raw"):
                return "match"
            if raw_ov in ("stylized", "already_stylized", "keep_as_is"):
                continue
            if r.get("keep_as_is") is not None:
                if not _parse_bool(r.get("keep_as_is")):
                    return "match"
                continue
            prov, _ = normalize_reference_provenance(
                r.get("provenance"),
                already_stylized=r.get("already_stylized"),
                style_label=r.get("style_label"),
            )
            if prov != "stylized":
                return "match"

    return "max"
