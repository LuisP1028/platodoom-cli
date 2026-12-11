"""
platodoom/channel_writers.py — Order A Per-Channel Creative Writers (FS-010).

Implements the 3 upstream stages sitting strictly ahead of the untouched Stage 3
MiniMax-H3 Ref2VA Prompt Compiler Node (`platodoom/episode_compiler.py`):
  - Stage 0 (`run_stage0_draw`): <= 10 ms deterministic draw (0 LLM / 0 network)
    resolving Styles Bank (`styles/*.md` + per-channel overrides), Render Profile
    (`realism_30step` | `base_30step` | `turbo_8step` | `auto`), Camera Styles,
    rolling anti-repeat history (`<= 10` recent items injected), and per-clip
    `<Subject 1..K>` / `Set` lock slots.
  - Stage 1 (`run_stage1_action_writer`): Contextualized Per-Channel Action Writer
    LLM (or direct Golden Action Seed Bank draw / explicit scenario pass-through).
  - Stage 2 (`run_stage2_location_writer`): Contextualized Per-Channel Location
    Writer LLM executing strictly AFTER Stage 1 (or direct Golden Location draw /
    0 ms `Set`-ref bypass).

Multi-backend parity across `"gemini"`, `"agy-local"`, and `"qwen3.8-27b"` with
<= 1 bounded contract retry and zero silent backend fallbacks.
"""

from __future__ import annotations

import copy
from pathlib import Path
import random
import re
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import platodoom.channels as _channels
from platodoom.films import FilmsError, FilmsValidationError

# ---------------------------------------------------------------------------
# Public Constants & Schemas
# ---------------------------------------------------------------------------
VALID_ACTION_SOURCES: Tuple[str, ...] = ("writer", "seed_bank")
VALID_LOCATION_SOURCES: Tuple[str, ...] = ("writer", "location_bank")
MAX_ACTION_TEXT_CHARS: int = 450
MAX_LOCATION_TEXT_CHARS: int = 350
MAX_HISTORY_INJECT_ITEMS: int = 10

_SUBJECT_OR_PICTURE_TAG_RE = re.compile(
    r"<\s*(?:Subject|Picture)\s+(\d+)\s*>|\bSubject\s+(\d+)\b",
    flags=re.IGNORECASE,
)
_DIALOGUE_TAG_RE = re.compile(r"<\s*/?\s*d\b[^>]*>", flags=re.IGNORECASE)

ACTION_WRITER_SYSTEM_PROMPT: str = """You are the Per-Channel Action Writer for a short-form 5-7 second video studio.
Invent brand-new, visually readable 1-2 beat physical action premises that strictly obey the channel's `theatrics.md` energy, comedy DNA, pacing, and character dynamics.

Hard rules:
1. Keep every clip's `action_text` concise (1-2 sentences, <= 450 characters), physically clear, and immediately readable in a single 5-7 second shot.
2. Use ONLY the exact attached `<Subject 1..K>` tags provided for each clip. Never invent unattached `<Subject N>` or `<Picture N>` tags. When only 1 person is attached, write a solo bit (plain-English unnamed bystanders are fine if needed). When 2+ people are attached, involve `<Subject 1>` and `<Subject 2>` (and any additional attached slots) as peers/frenemies.
3. Keep every action LOCATION-OPEN: mention only immediate props/surfaces required by the gag (e.g., a table, a wall, a computer, open floor) without locking a full venue, because the Location Writer will choose the physical setting in the next stage.
4. Never emit `<d>...</d>` spoken dialogue tags when Dialogue Mode is `non_verbal_only` and 0 voice references are attached.
5. Never repeat props, gags, or templates from the recent actions/props anti-repeat list, and make every clip in a multi-clip batch completely distinct.
6. Return ONLY valid JSON matching the required schema (`clips[].clip_index`, `action_text`, `action_tag`, `props_used`).
"""

LOCATION_WRITER_SYSTEM_PROMPT: str = """You are the Per-Channel Location Writer for a short-form 5-7 second video studio.
You run strictly AFTER the Action Writer. For each clip's chosen Action, invent a clean, pure, single-identity physical setting that physically accommodates the Action and reads strongly in the clip's drawn Visual Style.

Hard rules:
1. Keep every clip's `location_text` concise (1-2 sentences, <= 350 characters) and concrete.
2. Keep the setting PURE and SINGLE-IDENTITY (authentic everyday hangout, dead-serious formal room, historical/wild place, or iconic urban/nostalgic spot) — NO cluttered gimmick-mashup rooms.
3. Ensure the physical space genuinely fits the Action (e.g., open lane/deck/floor for moving vehicles, wall/alley for spraypainting, table/desk space for tabletop gags) WITHOUT changing, softening, or rewriting the Stage 1 Action.
4. NEVER include `<Subject N>`, `<Picture N>`, or `<d>` dialogue tags in `location_text`, and NEVER duplicate the drawn Style's official style opening sentence.
5. Never repeat settings from the recent locations anti-repeat list, and keep every clip's location distinct in a multi-clip batch.
6. Return ONLY valid JSON matching the required schema (`clips[].clip_index`, `location_text`, `location_tag`).
"""

ACTION_WRITER_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clips": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "clip_index": {"type": "integer", "minimum": 1},
                    "action_text": {"type": "string"},
                    "action_tag": {"type": "string"},
                    "props_used": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["clip_index", "action_text", "action_tag", "props_used"],
                "additionalProperties": True,
            },
        },
    },
    "required": ["clips"],
    "additionalProperties": True,
}

LOCATION_WRITER_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "clips": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "clip_index": {"type": "integer", "minimum": 1},
                    "location_text": {"type": "string"},
                    "location_tag": {"type": "string"},
                },
                "required": ["clip_index", "location_text", "location_tag"],
                "additionalProperties": True,
            },
        },
    },
    "required": ["clips"],
    "additionalProperties": True,
}


class WriterContractError(FilmsError):
    """Raised when Stage 1 Action Writer or Stage 2 Location Writer violates its output contract."""

    def __init__(
        self,
        message: str,
        *,
        violations: Sequence[str] = (),
        stage: str = "writer",
        code: str = "WRITER_CONTRACT_VIOLATION",
        status_code: int = 502,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.violations: List[str] = [str(v) for v in violations if str(v).strip()]
        self.stage: str = stage
        merged_details: Dict[str, Any] = dict(details or {})
        merged_details.setdefault("stage", stage)
        merged_details.setdefault("violations", list(self.violations))
        super().__init__(code, message, status_code=status_code, details=merged_details)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _slugify_tag(raw: str, fallback: str = "beat") -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", str(raw or "").strip().lower()).strip("-_")
    return slug[:64] if slug else fallback


def _is_set_ref(ref: Mapping[str, Any]) -> bool:
    kind = str(ref.get("kind") or "").strip().lower()
    cat = str(ref.get("category") or "").strip().lower()
    obj = str(ref.get("object_path") or ref.get("drive_rel_path") or "").strip().lower()
    return kind == "set" or cat == "sets" or "/sets/" in obj


def _is_item_ref(ref: Mapping[str, Any]) -> bool:
    kind = str(ref.get("kind") or "").strip().lower()
    cat = str(ref.get("category") or "").strip().lower()
    return kind in ("weapon", "prop", "vehicle") or cat == "assets"


def _is_person_ref(ref: Mapping[str, Any]) -> bool:
    if _is_set_ref(ref) or _is_item_ref(ref):
        return False
    kind = str(ref.get("kind") or "").strip().lower()
    cat = str(ref.get("category") or "").strip().lower()
    return kind in ("", "person") or cat == "people"


def _default_writer_timeout_sec(backend: str, clip_count: int) -> float:
    b = str(backend or "agy-local").strip().lower()
    is_multi = int(clip_count) > 1
    if b == "gemini":
        return 40.0 if is_multi else 25.0
    if b == "agy-local":
        return 85.0 if is_multi else 55.0
    if b == "qwen3.8-27b":
        return 55.0
    return 40.0 if is_multi else 25.0


def _extract_profile_request(
    render_profile_req: Any,
    *,
    auto_profile: bool,
    preferences: Optional[Mapping[str, Any]],
    channel_manifest: Optional[Mapping[str, Any]],
) -> Tuple[Optional[str], bool]:
    """
    Resolves `(requested_profile_id, eff_auto_profile)` and validates any explicit
    dict profile overrides strictly via `resolve_render_profile(..., strict=True)`.
    """
    eff_auto = bool(auto_profile)
    req_pid: Optional[str] = None

    if isinstance(render_profile_req, str):
        raw = render_profile_req.strip()
        if raw.lower() == "auto":
            eff_auto = True
        elif raw:
            resolved = _channels.resolve_render_profile(raw, strict=True)
            req_pid = str(resolved["profile_id"])
    elif isinstance(render_profile_req, Mapping):
        raw_pid = str(
            render_profile_req.get("profile_id")
            or render_profile_req.get("render_profile_id")
            or ""
        ).strip()
        if raw_pid.lower() == "auto":
            eff_auto = True
        else:
            resolved = _channels.resolve_render_profile(
                profile_id=raw_pid or None,
                workflow_mode=render_profile_req.get("workflow_mode"),
                use_realism_lora=render_profile_req.get("use_realism_lora"),
                realism_lora_strength=render_profile_req.get("realism_lora_strength"),
                strict=True,
            )
            req_pid = str(resolved["profile_id"])

    if not eff_auto and req_pid is None:
        # Check channel preferences / manifest sticky render profile
        sticky = None
        if isinstance(preferences, Mapping):
            srp = preferences.get("sticky_render_profile")
            if isinstance(srp, Mapping) and srp.get("profile_id"):
                sticky = str(srp.get("profile_id")).strip()
            elif isinstance(preferences.get("render_profile"), str) and str(preferences.get("render_profile")).strip():
                sticky = str(preferences.get("render_profile")).strip()
        if not sticky and isinstance(channel_manifest, Mapping):
            srp = channel_manifest.get("sticky_render_profile")
            if isinstance(srp, Mapping) and srp.get("profile_id"):
                sticky = str(srp.get("profile_id")).strip()
        if sticky:
            if sticky.lower() == "auto":
                eff_auto = True
            else:
                resolved = _channels.resolve_render_profile(sticky, strict=True)
                req_pid = str(resolved["profile_id"])

    return req_pid, eff_auto


# ---------------------------------------------------------------------------
# Stage 0 — Deterministic Pre-LLM Draw (<= 10 ms, 0 LLM, 0 Network)
# ---------------------------------------------------------------------------
def run_stage0_draw(
    *,
    channel_id: str,
    channel_manifest: Optional[Mapping[str, Any]],
    preferences: Optional[Mapping[str, Any]] = None,
    clip_count: int = 1,
    render_profile_req: Any = None,
    auto_profile: bool = False,
    requested_style_id: Optional[str] = None,
    same_style_per_episode: bool = False,
    camera_styles_bank: Optional[Sequence[Mapping[str, Any]]] = None,
    requested_camera_style_id: Optional[str] = None,
    clip_refs_plan: Sequence[Sequence[Mapping[str, Any]]] = (),
    clip_voices_plan: Sequence[Sequence[Mapping[str, Any]]] = (),
    dialogue_mode: str = "non_verbal_only",
    env: Optional[Mapping[str, str]] = None,
    repo_dir: Optional[Path | str] = None,
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    """
    Deterministic Stage 0 draw (`<= 10 ms`, `0` LLM calls, `0` network calls):
      - Validates per-clip MiniMax-H3 reference caps (`1..9` visual, `0..3` voice <= 15s, <= 12 total).
      - Loads `theatrics.md` (with `aesthetics.md` legacy fallback).
      - Resolves Styles Bank + Render Profile (`realism_30step` | `base_30step` | `turbo_8step` | `auto`).
      - Draws 1 Style/clip and 1 Camera Style/clip.
      - Loads bounded rolling anti-repeat history (`<= 10` recent items injected).
      - Inspects attached `<Subject 1..K>` slots, items, voices, and `Set` locks.
    """
    cid = _channels.validate_channel_id(channel_id)
    n_clips = int(clip_count)
    if n_clips < 1 or n_clips > int(_channels.MAX_EPISODE_CLIPS):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be between 1 and {_channels.MAX_EPISODE_CLIPS}; got {n_clips}.",
            status_code=400,
        )

    # 1. Inspect attached per-clip visual & voice reference slots and enforce MiniMax-H3 caps
    clip_slots: List[Dict[str, Any]] = []
    for idx in range(1, n_clips + 1):
        c_refs = list(clip_refs_plan[idx - 1]) if (clip_refs_plan and idx - 1 < len(clip_refs_plan) and clip_refs_plan[idx - 1]) else []
        c_voices = list(clip_voices_plan[idx - 1]) if (clip_voices_plan and idx - 1 < len(clip_voices_plan) and clip_voices_plan[idx - 1]) else []
        if c_refs:
            _channels.validate_clip_reference_caps(c_refs, c_voices)

        subject_slots: List[int] = []
        person_slots: List[int] = []
        item_labels: List[str] = []
        set_locked = False
        for slot_i, ref in enumerate(c_refs, start=1):
            if not isinstance(ref, Mapping):
                continue
            slot_num = int(ref.get("picture_slot") or slot_i)
            subject_slots.append(slot_num)
            if _is_set_ref(ref):
                set_locked = True
            elif _is_item_ref(ref):
                lbl = str(ref.get("asset_label") or ref.get("label") or ref.get("name") or f"item_{slot_num}").strip()
                if lbl:
                    item_labels.append(f"<Subject {slot_num}> ({lbl})")
            elif _is_person_ref(ref):
                person_slots.append(slot_num)

        clip_slots.append(
            {
                "clip_index": idx,
                "subject_slots": subject_slots,
                "person_slots": person_slots,
                "person_count": len(person_slots),
                "item_labels": item_labels,
                "has_voice_refs": bool(c_voices),
                "voice_count": len(c_voices),
                "location_locked_by_set_ref": set_locked,
            }
        )

    # 2. Load channel theatrics (pure channel energy/comedy/physics/sound; zero visual stylization)
    theatrics_markdown = _channels.load_channel_theatrics_markdown(
        cid,
        channel_manifest=channel_manifest,
        repo_dir=repo_dir,
    )

    # 3. Resolve Styles Bank & Stage 0 Style/Render-Profile compatibility
    style_state: Dict[str, Any] = dict(channel_manifest) if isinstance(channel_manifest, Mapping) else {}
    if style_state.get("styles") is None and isinstance(preferences, Mapping) and preferences.get("styles") is not None:
        style_state["styles"] = preferences["styles"]
    styles_bank = _channels.resolve_channel_styles(style_state, repo_dir=repo_dir)

    req_pid, eff_auto_profile = _extract_profile_request(
        render_profile_req,
        auto_profile=auto_profile,
        preferences=preferences,
        channel_manifest=channel_manifest,
    )

    stage0_style_res = _channels.resolve_stage0_style_and_render_profile(
        styles_bank,
        requested_profile_id=req_pid,
        auto_profile=eff_auto_profile,
        requested_style_id=(str(requested_style_id).strip() or None) if requested_style_id is not None else None,
        clip_count=n_clips,
        same_style_per_episode=bool(same_style_per_episode),
        rng=rng,
    )

    # 4. Draw Camera Styles (1 per clip)
    cam_bank = list(camera_styles_bank or [])
    if not cam_bank and isinstance(channel_manifest, Mapping) and isinstance(channel_manifest.get("camera_styles"), list):
        cam_bank = list(channel_manifest["camera_styles"])
    if not cam_bank:
        cam_bank = _channels.get_default_knightcore_camera_styles()

    req_cam_id = str(requested_camera_style_id or "").strip()
    if req_cam_id and req_cam_id.lower() != "auto":
        matched_cam = next(
            (copy.deepcopy(dict(c)) for c in cam_bank if isinstance(c, Mapping) and str(c.get("id") or "") == req_cam_id),
            None,
        )
        if matched_cam is not None:
            clip_camera_styles = [copy.deepcopy(matched_cam) for _ in range(n_clips)]
        else:
            clip_camera_styles = _channels.draw_distinct_camera_styles(cam_bank, n_clips, rng=rng)
    else:
        clip_camera_styles = _channels.draw_distinct_camera_styles(cam_bank, n_clips, rng=rng)

    # 5. Load bounded rolling anti-repeat history (inject <= 10 most recent entries)
    history = _channels.load_channel_rolling_history(cid, env=env, strict_corrupt=False)
    recent_actions = list(history.get("recent_actions") or [])[-MAX_HISTORY_INJECT_ITEMS:]
    recent_locations = list(history.get("recent_locations") or [])[-MAX_HISTORY_INJECT_ITEMS:]

    return {
        "channel_id": cid,
        "theatrics_markdown": theatrics_markdown,
        "styles_bank": styles_bank,
        "clip_styles": list(stage0_style_res["clip_styles"]),
        "render_profile": dict(stage0_style_res["render_profile"]),
        "auto_resolved_profile": bool(stage0_style_res.get("auto_resolved_profile", False)),
        "clip_camera_styles": clip_camera_styles,
        "recent_actions": recent_actions,
        "recent_locations": recent_locations,
        "history_corrupt_warning": history.get("corrupt_warning"),
        "clip_slots": clip_slots,
        "dialogue_mode": str(dialogue_mode or "non_verbal_only").strip().lower(),
    }


# ---------------------------------------------------------------------------
# Multi-Backend Writer LLM Dispatch (Zero Silent Fallback)
# ---------------------------------------------------------------------------
def _invoke_writer_llm(
    *,
    system_prompt: str,
    user_prompt: str,
    response_schema: Mapping[str, Any],
    backend: str,
    timeout_sec: float,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[Dict[str, Any], float]:
    """
    Dispatches a Stage 1 or Stage 2 writer structured JSON call to the explicitly
    selected backend (`gemini`, `agy-local`, or `qwen3.8-27b`) with zero silent fallback.
    """
    eff_backend = str(backend or "agy-local").strip().lower()
    valid_backends = tuple(getattr(_channels, "VALID_COMPILER_BACKENDS", ("agy-local", "qwen3.8-27b", "gemini")))
    if eff_backend not in valid_backends:
        raise FilmsValidationError(
            "INVALID_COMPILER_BACKEND",
            f"Unsupported writer backend '{eff_backend}'. Choose one of: {', '.join(valid_backends)}.",
            status_code=400,
        )

    eff_timeout = max(3.0, float(timeout_sec))

    if eff_backend == "gemini":
        from platodoom.gemini_compiler import invoke_gemini_structured_json

        return invoke_gemini_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            timeout_sec=eff_timeout,
            config=config,
            env=env,
            genai_client_fn=genai_client_fn,
        )

    if eff_backend == "agy-local":
        from platodoom.episode_compiler import (
            _extract_json_object_from_text,
            _invoke_headless_agy,
            check_plain_agy_preflight,
        )

        full_prompt = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
        if agy_runner_fn is not None:
            t0 = time.perf_counter()
            raw_out = agy_runner_fn(
                prompt=full_prompt,
                schema=dict(response_schema),
                timeout_sec=eff_timeout,
                mode="writer",
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            parsed = raw_out if isinstance(raw_out, dict) else _extract_json_object_from_text(str(raw_out))
            return parsed, elapsed_ms

        pf = check_plain_agy_preflight(env=env)
        return _invoke_headless_agy(
            full_prompt,
            schema=response_schema,
            timeout_sec=eff_timeout,
            env=env,
            agy_bin=pf["agy_bin"],
        )

    # eff_backend == "qwen3.8-27b"
    from platodoom.episode_compiler import _compile_via_warm_qwen

    return _compile_via_warm_qwen(
        prompt=user_prompt,
        system_prompt=system_prompt,
        timeout_sec=eff_timeout,
        probe_timeout_sec=5.0,
        env=env,
        qwen_client_fn=qwen_client_fn,
    )


# ---------------------------------------------------------------------------
# Stage 1 & Stage 2 Output Contract Validators
# ---------------------------------------------------------------------------
def validate_action_writer_output(
    raw_clips: Any,
    *,
    stage0_slots: Sequence[Mapping[str, Any]],
    dialogue_mode: str,
    expected_clip_count: int,
) -> List[Dict[str, Any]]:
    """
    Validates Stage 1 Action Writer JSON clips against FS-010 §4.2 & §6.4 contracts:
      - Exact clip count (`1..N`)
      - Non-empty `action_text` (`<= 450` chars/clip)
      - Non-empty `action_tag`
      - Zero out-of-range `<Subject N>` / `<Picture N>` tags
      - Zero `<d>` dialogue tags when `dialogue_mode == "non_verbal_only"` and 0 voice refs
    Raises `WriterContractError` on any violation.
    """
    violations: List[str] = []
    if not isinstance(raw_clips, list):
        raise WriterContractError(
            "Action Writer output missing 'clips' array.",
            violations=["Output must contain a JSON array at 'clips'."],
            stage="action_writer",
        )
    if len(raw_clips) != int(expected_clip_count):
        violations.append(
            f"Expected {expected_clip_count} action clip(s), received {len(raw_clips)}."
        )

    by_index: Dict[int, Mapping[str, Any]] = {}
    for pos, item in enumerate(raw_clips, start=1):
        if not isinstance(item, Mapping):
            violations.append(f"Clip entry #{pos} is not a JSON object.")
            continue
        raw_idx = item.get("clip_index")
        try:
            c_idx = int(raw_idx) if raw_idx is not None and not isinstance(raw_idx, bool) else pos
        except (TypeError, ValueError):
            violations.append(f"Clip entry #{pos} has invalid clip_index {raw_idx!r}.")
            continue
        if c_idx in by_index:
            violations.append(f"Duplicate clip_index {c_idx} in Action Writer output.")
            continue
        by_index[c_idx] = item

    eff_dialogue = str(dialogue_mode or "non_verbal_only").strip().lower()
    validated: List[Dict[str, Any]] = []

    for c_idx in range(1, int(expected_clip_count) + 1):
        item = by_index.get(c_idx)
        if item is None:
            violations.append(f"Missing action entry for clip_index={c_idx}.")
            continue

        action_text = str(item.get("action_text") or "").strip()
        if not action_text:
            violations.append(f"Clip {c_idx}: 'action_text' cannot be empty.")
        elif len(action_text) > MAX_ACTION_TEXT_CHARS:
            violations.append(
                f"Clip {c_idx}: 'action_text' is {len(action_text)} chars (max {MAX_ACTION_TEXT_CHARS})."
            )

        action_tag = str(item.get("action_tag") or "").strip()
        if not action_tag:
            violations.append(f"Clip {c_idx}: 'action_tag' must be a non-empty string.")

        raw_props = item.get("props_used")
        if raw_props is None:
            props_used: List[str] = []
        elif isinstance(raw_props, list):
            props_used = [str(p).strip() for p in raw_props if str(p or "").strip()][:12]
        else:
            violations.append(f"Clip {c_idx}: 'props_used' must be a list of strings.")
            props_used = []

        slot_info = stage0_slots[c_idx - 1] if (c_idx - 1) < len(stage0_slots) else {}
        subj_slots = list(slot_info.get("subject_slots") or [])
        if subj_slots:
            allowed_slots = {int(s) for s in subj_slots}
        else:
            p_cnt = int(slot_info.get("person_count") or 0)
            allowed_slots = set(range(1, max(1, p_cnt) + 1))

        for m in _SUBJECT_OR_PICTURE_TAG_RE.finditer(action_text):
            num = int(m.group(1) or m.group(2))
            if num not in allowed_slots:
                violations.append(
                    f"Clip {c_idx}: out-of-range subject tag <Subject {num}>; attached slots are {sorted(allowed_slots)}."
                )

        has_voices = bool(slot_info.get("has_voice_refs", False))
        if eff_dialogue == "non_verbal_only" and not has_voices:
            if _DIALOGUE_TAG_RE.search(action_text):
                violations.append(
                    f"Clip {c_idx}: forbidden <d> dialogue tag emitted while dialogue_mode='non_verbal_only' and 0 voice refs attached."
                )

        validated.append(
            {
                "clip_index": c_idx,
                "action_text": action_text,
                "action_tag": _slugify_tag(action_tag, fallback=f"action-{c_idx}"),
                "props_used": props_used,
                "action_source": "writer",
                "source_seed_id": None,
            }
        )

    if violations:
        raise WriterContractError(
            "Action Writer violated contract: " + "; ".join(violations),
            violations=violations,
            stage="action_writer",
        )

    return validated


def validate_location_writer_output(
    raw_clips: Any,
    *,
    stage0_slots: Sequence[Mapping[str, Any]],
    clip_styles: Sequence[Mapping[str, Any]],
    expected_indices: Sequence[int],
) -> List[Dict[str, Any]]:
    """
    Validates Stage 2 Location Writer JSON clips against FS-010 §4.3 contracts:
      - Exact matching entries for `expected_indices`
      - Non-empty `location_text` (`<= 350` chars/clip)
      - Non-empty `location_tag`
      - Zero `<Subject N>`, `<Picture N>`, or `<d>` tags
      - Does not duplicate the clip's drawn `style_opening` sentence
    Raises `WriterContractError` on any violation.
    """
    _ = stage0_slots
    expected_list = [int(i) for i in expected_indices]
    violations: List[str] = []

    if not isinstance(raw_clips, list):
        raise WriterContractError(
            "Location Writer output missing 'clips' array.",
            violations=["Output must contain a JSON array at 'clips'."],
            stage="location_writer",
        )
    if len(raw_clips) != len(expected_list):
        violations.append(
            f"Expected {len(expected_list)} location clip(s) for indices {expected_list}, received {len(raw_clips)}."
        )

    by_index: Dict[int, Mapping[str, Any]] = {}
    for pos, item in enumerate(raw_clips):
        if not isinstance(item, Mapping):
            violations.append(f"Location entry #{pos + 1} is not a JSON object.")
            continue
        raw_idx = item.get("clip_index")
        if raw_idx is not None and not isinstance(raw_idx, bool):
            try:
                c_idx = int(raw_idx)
            except (TypeError, ValueError):
                violations.append(f"Location entry #{pos + 1} has invalid clip_index {raw_idx!r}.")
                continue
        elif pos < len(expected_list):
            c_idx = expected_list[pos]
        else:
            violations.append(f"Location entry #{pos + 1} exceeds expected clip indices.")
            continue
        if c_idx in by_index:
            violations.append(f"Duplicate clip_index {c_idx} in Location Writer output.")
            continue
        by_index[c_idx] = item

    validated: List[Dict[str, Any]] = []
    for c_idx in expected_list:
        item = by_index.get(c_idx)
        if item is None:
            violations.append(f"Missing location entry for clip_index={c_idx}.")
            continue

        loc_text = str(item.get("location_text") or "").strip()
        if not loc_text:
            violations.append(f"Clip {c_idx}: 'location_text' cannot be empty.")
        elif len(loc_text) > MAX_LOCATION_TEXT_CHARS:
            violations.append(
                f"Clip {c_idx}: 'location_text' is {len(loc_text)} chars (max {MAX_LOCATION_TEXT_CHARS})."
            )

        loc_tag = str(item.get("location_tag") or "").strip()
        if not loc_tag:
            violations.append(f"Clip {c_idx}: 'location_tag' must be a non-empty string.")

        if _SUBJECT_OR_PICTURE_TAG_RE.search(loc_text):
            violations.append(
                f"Clip {c_idx}: 'location_text' must describe only the physical setting (found <Subject N>/<Picture N> tag)."
            )
        if _DIALOGUE_TAG_RE.search(loc_text):
            violations.append(
                f"Clip {c_idx}: 'location_text' must not contain <d> dialogue tags."
            )

        style_obj = clip_styles[c_idx - 1] if (c_idx - 1) < len(clip_styles) and isinstance(clip_styles[c_idx - 1], Mapping) else {}
        style_opening = str(style_obj.get("style_opening") or "").strip()
        if style_opening:
            norm_opening = style_opening.rstrip(".").strip().lower()
            if norm_opening and norm_opening in loc_text.lower():
                violations.append(
                    f"Clip {c_idx}: 'location_text' duplicated the drawn style_opening sentence."
                )

        validated.append(
            {
                "clip_index": c_idx,
                "location_text": loc_text,
                "location_tag": _slugify_tag(loc_tag, fallback=f"loc-{c_idx}"),
                "location_source": "writer",
                "source_location_id": None,
                "location_locked_by_set_ref": False,
            }
        )

    if violations:
        raise WriterContractError(
            "Location Writer violated contract: " + "; ".join(violations),
            violations=violations,
            stage="location_writer",
        )

    return validated


# ---------------------------------------------------------------------------
# Stage 1 — Per-Channel Action Writer (or Direct Seed Bank / Explicit Pass-Through)
# ---------------------------------------------------------------------------
def _build_action_writer_user_prompt(
    *,
    stage0: Mapping[str, Any],
    clip_count: int,
    enabled_seeds: Sequence[Mapping[str, Any]],
    dialogue_mode: str,
) -> str:
    cid = str(stage0.get("channel_id") or "knightcore")
    theatrics = str(stage0.get("theatrics_markdown") or "").strip()
    clip_styles = list(stage0.get("clip_styles") or [])
    clip_slots = list(stage0.get("clip_slots") or [])
    recent_actions = list(stage0.get("recent_actions") or [])[-MAX_HISTORY_INJECT_ITEMS:]

    seed_lines: List[str] = []
    for idx, s in enumerate(enabled_seeds[:15], start=1):
        title = str(s.get("title") or s.get("id") or f"Seed {idx}").strip()
        txt = str(s.get("text") or "").strip()
        if txt:
            seed_lines.append(f"  {idx}. {title}: {txt}")
    seeds_block = "\n".join(seed_lines) if seed_lines else "  (none — derive purely from theatrics.md)"

    recent_lines: List[str] = []
    for entry in recent_actions:
        if not isinstance(entry, Mapping):
            continue
        tag = str(entry.get("action_tag") or "").strip()
        summ = str(entry.get("summary") or "").strip()
        props = [str(p).strip() for p in (entry.get("props_used") or []) if str(p or "").strip()]
        props_str = f" [props: {', '.join(props)}]" if props else ""
        if summ or tag:
            recent_lines.append(f"  - ({tag or 'recent'}) {summ}{props_str}".strip())
    history_block = (
        "\n".join(recent_lines)
        if recent_lines
        else "  (none yet — establish fresh original premises)"
    )

    clip_specs: List[str] = []
    for c_idx in range(1, int(clip_count) + 1):
        st = clip_styles[c_idx - 1] if c_idx - 1 < len(clip_styles) and isinstance(clip_styles[c_idx - 1], Mapping) else {}
        sl = clip_slots[c_idx - 1] if c_idx - 1 < len(clip_slots) and isinstance(clip_slots[c_idx - 1], Mapping) else {}
        style_lbl = str(st.get("label") or st.get("id") or "Photorealistic")
        style_open = str(st.get("style_opening") or "").strip()
        subj_slots = list(sl.get("subject_slots") or [])
        person_slots = list(sl.get("person_slots") or [])
        p_count = int(sl.get("person_count") or len(person_slots))
        item_labels = list(sl.get("item_labels") or [])
        has_voice = bool(sl.get("has_voice_refs", False))

        tags_desc = ", ".join(f"<Subject {n}>" for n in subj_slots) if subj_slots else "<Subject 1>"
        person_desc = (
            f"{p_count} person(s): " + ", ".join(f"<Subject {n}>" for n in person_slots)
            if person_slots
            else f"{max(1, p_count)} person slot(s)"
        )
        items_desc = (", ".join(item_labels)) if item_labels else "none"
        eff_dial = "dialogue_allowed" if has_voice else str(dialogue_mode or "non_verbal_only")

        lines = [
            f"Clip {c_idx}:",
            f"  - Drawn Visual Style: {style_lbl}" + (f" ({style_open})" if style_open else ""),
            f"  - Attached Subject Tags (ONLY use these exact tags): {tags_desc}",
            f"  - Attached People: {person_desc}",
            f"  - Attached Items/Props: {items_desc}",
            f"  - Dialogue Mode: {eff_dial} (voices attached: {'yes' if has_voice else 'no'})",
        ]
        clip_specs.append("\n".join(lines))

    return (
        f"CHANNEL: `{cid}`\n\n"
        f"CHANNEL THEATRICS (`channels/{cid}/theatrics.md`):\n"
        f"{theatrics or '(standard physical comedy theatrics)'}\n\n"
        "GOLDEN ACTION SEED EXAMPLES (few-shot tone anchors — invent BRAND NEW actions in this exact spirit, do NOT copy verbatim):\n"
        f"{seeds_block}\n\n"
        "RECENT ACTIONS & PROPS ANTI-REPEAT HISTORY (DO NOT repeat these gags, props, or templates):\n"
        f"{history_block}\n\n"
        f"GENERATE {clip_count} DISTINCT, LOCATION-OPEN ACTION PREMISE(S):\n"
        + "\n\n".join(clip_specs)
        + "\n\nReturn ONLY strict JSON: "
        '{"clips": [{"clip_index": 1, "action_text": "...", "action_tag": "short-kebab-tag", "props_used": ["prop1"]}]}'
    )


def run_stage1_action_writer(
    *,
    stage0: Mapping[str, Any],
    clip_count: int = 1,
    action_source: str = "writer",
    seed_id: Optional[str] = None,
    explicit_scenarios: Sequence[Any] = (),
    seed_bank: Sequence[Mapping[str, Any]] = (),
    dialogue_mode: str = "non_verbal_only",
    backend: str = "agy-local",
    timeout_sec: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    """
    Stage 1 — Per-Channel Action Writer (or 0 ms direct Seed Bank / explicit scenario pass-through).
    Returns `{"clips": [...], "latency_ms": float, "retries": int}`.
    """
    n_clips = int(clip_count)
    eff_source = str(action_source or "writer").strip().lower()
    req_seed_id = str(seed_id or "").strip() or None

    # Mode A: Explicit caller scenarios (0 ms LLM)
    explicit_list = [s for s in (explicit_scenarios or ()) if s is not None and (isinstance(s, Mapping) or str(s).strip())]
    if explicit_list:
        clips_out: List[Dict[str, Any]] = []
        for idx in range(1, n_clips + 1):
            raw_entry = explicit_list[idx - 1] if idx - 1 < len(explicit_list) else explicit_list[-1]
            if isinstance(raw_entry, Mapping):
                txt = str(raw_entry.get("text") or raw_entry.get("action_text") or "").strip()
                s_id = str(raw_entry.get("id") or raw_entry.get("source_seed_id") or "").strip() or None
                tag = _slugify_tag(str(raw_entry.get("action_tag") or s_id or raw_entry.get("title") or txt[:32]), fallback=f"explicit-{idx}")
                src_name = str(raw_entry.get("action_source") or ("seed_bank" if s_id else "explicit"))
            else:
                txt = str(raw_entry).strip()
                s_id = None
                tag = _slugify_tag(txt[:36], fallback=f"explicit-{idx}")
                src_name = "explicit"
            clips_out.append(
                {
                    "clip_index": idx,
                    "action_text": txt,
                    "action_tag": tag,
                    "props_used": [],
                    "action_source": src_name,
                    "source_seed_id": s_id,
                }
            )
        return {"clips": clips_out, "latency_ms": 0.0, "retries": 0}

    # Mode B: Direct Golden Seed Bank draw or explicit seed_id (0 ms LLM)
    if req_seed_id or eff_source == "seed_bank":
        if req_seed_id:
            matched = next(
                (copy.deepcopy(dict(s)) for s in (seed_bank or ()) if isinstance(s, Mapping) and str(s.get("id") or "") == req_seed_id),
                None,
            )
            if matched is None:
                raise FilmsValidationError(
                    "SEED_NOT_FOUND",
                    f"Requested seed_id '{req_seed_id}' was not found in channel seed_bank.",
                    status_code=400,
                )
            drawn_seeds = [copy.deepcopy(matched) for _ in range(n_clips)]
        else:
            avoid_ids = [
                str(e.get("seed_id") or "").strip()
                for e in (stage0.get("recent_actions") or [])
                if isinstance(e, Mapping) and str(e.get("seed_id") or "").strip()
            ]
            drawn_seeds = _channels.draw_distinct_seeds(
                seed_bank or [],
                n_clips,
                avoid_seed_ids=avoid_ids,
                rng=rng,
            )

        clips_out = []
        for idx, sd in enumerate(drawn_seeds, start=1):
            sd_id = str(sd.get("id") or f"seed_{idx}").strip()
            sd_text = str(sd.get("text") or "").strip()
            clips_out.append(
                {
                    "clip_index": idx,
                    "action_text": sd_text,
                    "action_tag": _slugify_tag(sd_id or str(sd.get("title") or ""), fallback=f"seed-{idx}"),
                    "props_used": [],
                    "action_source": "seed_bank",
                    "source_seed_id": sd_id,
                }
            )
        return {"clips": clips_out, "latency_ms": 0.0, "retries": 0}

    if eff_source != "writer":
        raise FilmsValidationError(
            "INVALID_ACTION_SOURCE",
            f"Unsupported action_source '{eff_source}'. Choose one of: {', '.join(VALID_ACTION_SOURCES)}.",
            status_code=400,
        )

    # Mode C: Contextualized Per-Channel Action Writer LLM
    enabled_seeds = [
        dict(s)
        for s in (seed_bank or ())
        if isinstance(s, Mapping) and bool(s.get("enabled", True)) and str(s.get("text") or "").strip()
    ]
    theatrics_md = str(stage0.get("theatrics_markdown") or "").strip()
    if not theatrics_md and not enabled_seeds:
        raise FilmsValidationError(
            "EMPTY_ACTION_CONTEXT",
            "Cannot run Action Writer: both channel theatrics.md and enabled seed_bank are empty.",
            status_code=400,
        )

    eff_timeout = float(timeout_sec) if timeout_sec is not None else _default_writer_timeout_sec(backend, n_clips)
    base_user_prompt = _build_action_writer_user_prompt(
        stage0=stage0,
        clip_count=n_clips,
        enabled_seeds=enabled_seeds,
        dialogue_mode=dialogue_mode,
    )

    stage0_slots = list(stage0.get("clip_slots") or [])
    total_latency_ms = 0.0
    retries = 0
    user_prompt = base_user_prompt

    for attempt in range(2):
        try:
            raw_payload, call_ms = _invoke_writer_llm(
                system_prompt=ACTION_WRITER_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_schema=ACTION_WRITER_JSON_SCHEMA,
                backend=backend,
                timeout_sec=eff_timeout,
                env=env,
                config=config,
                agy_runner_fn=agy_runner_fn,
                qwen_client_fn=qwen_client_fn,
                genai_client_fn=genai_client_fn,
            )
            total_latency_ms += float(call_ms)
            validated_clips = validate_action_writer_output(
                raw_payload.get("clips") if isinstance(raw_payload, Mapping) else None,
                stage0_slots=stage0_slots,
                dialogue_mode=dialogue_mode,
                expected_clip_count=n_clips,
            )
            return {
                "clips": validated_clips,
                "latency_ms": round(total_latency_ms, 2),
                "retries": retries,
            }
        except FilmsError as err:
            if isinstance(err, WriterContractError):
                w_err = err
            elif getattr(err, "code", "") == "AGY_MALFORMED_OUTPUT":
                w_err = WriterContractError(
                    f"Action Writer returned malformed JSON: {err.message}",
                    violations=[f"Malformed JSON output: {err.message}"],
                    stage="action_writer",
                )
            else:
                raise
            if attempt == 0:
                retries += 1
                feedback = "\n".join(f"- {v}" for v in w_err.violations) or f"- {w_err.message}"
                user_prompt = (
                    f"{base_user_prompt}\n\n"
                    "PREVIOUS ATTEMPT FAILED CONTRACT VALIDATION. FIX EVERY VIOLATION BELOW:\n"
                    f"{feedback}\n"
                    "Return valid JSON only."
                )
                continue
            raise w_err

    raise WriterContractError("Action Writer failed after bounded retry.", stage="action_writer")


# ---------------------------------------------------------------------------
# Stage 2 — Per-Channel Location Writer (Runs Strictly AFTER Stage 1)
# ---------------------------------------------------------------------------
def _build_location_writer_user_prompt(
    *,
    stage0: Mapping[str, Any],
    stage1_by_index: Mapping[int, Mapping[str, Any]],
    open_indices: Sequence[int],
    enabled_locations: Sequence[Mapping[str, Any]],
) -> str:
    cid = str(stage0.get("channel_id") or "knightcore")
    theatrics = str(stage0.get("theatrics_markdown") or "").strip()
    clip_styles = list(stage0.get("clip_styles") or [])
    recent_locations = list(stage0.get("recent_locations") or [])[-MAX_HISTORY_INJECT_ITEMS:]

    loc_lines: List[str] = []
    for idx, loc in enumerate(enabled_locations[:20], start=1):
        cat = str(loc.get("category") or "general").strip()
        lbl = str(loc.get("label") or loc.get("id") or f"Location {idx}").strip()
        txt = str(loc.get("text") or "").strip()
        if txt:
            loc_lines.append(f"  {idx}. [{cat}] {lbl}: {txt}")
    locs_block = "\n".join(loc_lines) if loc_lines else "  (none — derive clean single-identity settings from theatrics.md)"

    recent_lines: List[str] = []
    for entry in recent_locations:
        if not isinstance(entry, Mapping):
            continue
        tag = str(entry.get("location_tag") or "").strip()
        summ = str(entry.get("summary") or "").strip()
        if summ or tag:
            recent_lines.append(f"  - ({tag or 'recent'}) {summ}".strip())
    history_block = (
        "\n".join(recent_lines)
        if recent_lines
        else "  (none yet — establish fresh iconic single-identity locations)"
    )

    clip_specs: List[str] = []
    for c_idx in open_indices:
        act = stage1_by_index.get(c_idx) or {}
        st = clip_styles[c_idx - 1] if c_idx - 1 < len(clip_styles) and isinstance(clip_styles[c_idx - 1], Mapping) else {}
        style_lbl = str(st.get("label") or st.get("id") or "Photorealistic")
        style_open = str(st.get("style_opening") or "").strip()
        props = [str(p).strip() for p in (act.get("props_used") or []) if str(p or "").strip()]
        clip_specs.append(
            f"Clip {c_idx}:\n"
            f"  - Stage 1 Action (DO NOT alter this action): {str(act.get('action_text') or '').strip()}\n"
            f"  - Stage 1 Action Tag / Props: {act.get('action_tag') or ''}" + (f" ({', '.join(props)})" if props else "") + "\n"
            f"  - Drawn Visual Style: {style_lbl}" + (f" (do NOT repeat this sentence: {style_open})" if style_open else "")
        )

    return (
        f"CHANNEL: `{cid}`\n\n"
        f"CHANNEL THEATRICS (`channels/{cid}/theatrics.md`):\n"
        f"{theatrics or '(standard physical comedy theatrics)'}\n\n"
        "GOLDEN LOCATION EXAMPLES (few-shot anchors — pure single-identity settings, NO cluttered mashup rooms):\n"
        f"{locs_block}\n\n"
        "RECENT LOCATIONS ANTI-REPEAT HISTORY (DO NOT repeat these settings or cliché defaults):\n"
        f"{history_block}\n\n"
        f"GENERATE {len(open_indices)} DISTINCT, CLEAN SINGLE-IDENTITY PHYSICAL LOCATION(S) FOR CLIP INDICES {list(open_indices)}:\n"
        + "\n\n".join(clip_specs)
        + "\n\nReturn ONLY strict JSON: "
        '{"clips": [{"clip_index": '
        + str(open_indices[0])
        + ', "location_text": "...", "location_tag": "short-kebab-tag"}]}'
    )


def run_stage2_location_writer(
    *,
    stage0: Mapping[str, Any],
    stage1_result: Mapping[str, Any],
    clip_count: int = 1,
    location_source: str = "writer",
    location_id: Optional[str] = None,
    locations_bank: Sequence[Mapping[str, Any]] = (),
    backend: str = "agy-local",
    timeout_sec: Optional[float] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    agy_runner_fn: Optional[Callable[..., Any]] = None,
    qwen_client_fn: Optional[Callable[..., Any]] = None,
    genai_client_fn: Optional[Callable[..., Any]] = None,
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    """
    Stage 2 — Per-Channel Location Writer. Executes strictly AFTER Stage 1.
      - Clips with `location_locked_by_set_ref == True` bypass Stage 2 (`0 ms` LLM, `location_source="set_ref"`).
      - `location_source == "location_bank"` or explicit `location_id`: `0 ms` deterministic draw.
      - `location_source == "bypass"`: `0 ms` operator-text bypass (no invented setting).
      - `location_source == "writer"`: contextualized LLM call with `<= 1` bounded contract retry.
    Returns `{"clips": [...], "latency_ms": float, "retries": int}`.
    """
    n_clips = int(clip_count)
    eff_source = str(location_source or "writer").strip().lower()
    req_loc_id = str(location_id or "").strip() or None

    stage0_slots = list(stage0.get("clip_slots") or [])
    clip_styles = list(stage0.get("clip_styles") or [])
    stage1_clips = list((stage1_result or {}).get("clips") or [])
    stage1_by_index: Dict[int, Mapping[str, Any]] = {
        int(c.get("clip_index") or idx): c
        for idx, c in enumerate(stage1_clips, start=1)
        if isinstance(c, Mapping)
    }

    resolved_by_index: Dict[int, Dict[str, Any]] = {}
    open_indices: List[int] = []
    for c_idx in range(1, n_clips + 1):
        sl = stage0_slots[c_idx - 1] if c_idx - 1 < len(stage0_slots) and isinstance(stage0_slots[c_idx - 1], Mapping) else {}
        if bool(sl.get("location_locked_by_set_ref", False)):
            resolved_by_index[c_idx] = {
                "clip_index": c_idx,
                "location_text": "",
                "location_tag": "set-ref-locked",
                "location_source": "set_ref",
                "source_location_id": None,
                "location_locked_by_set_ref": True,
            }
        else:
            open_indices.append(c_idx)

    # All clips locked by explicit Set references -> 0 LLM calls, 0 ms
    if not open_indices:
        return {
            "clips": [resolved_by_index[i] for i in range(1, n_clips + 1)],
            "latency_ms": 0.0,
            "retries": 0,
        }

    # Explicit operator-text bypass (0 ms LLM)
    if eff_source == "bypass" and not req_loc_id:
        for c_idx in open_indices:
            resolved_by_index[c_idx] = {
                "clip_index": c_idx,
                "location_text": "",
                "location_tag": "operator-provided",
                "location_source": "bypass",
                "source_location_id": None,
                "location_locked_by_set_ref": False,
            }
        return {
            "clips": [resolved_by_index[i] for i in range(1, n_clips + 1)],
            "latency_ms": 0.0,
            "retries": 0,
        }

    # Direct Golden Location Bank draw or explicit location_id (0 ms LLM)
    if req_loc_id or eff_source == "location_bank":
        if req_loc_id:
            matched = next(
                (copy.deepcopy(dict(l)) for l in (locations_bank or ()) if isinstance(l, Mapping) and str(l.get("id") or "") == req_loc_id),
                None,
            )
            if matched is None:
                raise FilmsValidationError(
                    "LOCATION_NOT_FOUND",
                    f"Requested location_id '{req_loc_id}' was not found in channel locations bank.",
                    status_code=400,
                )
            drawn_locs = [copy.deepcopy(matched) for _ in open_indices]
        else:
            avoid_ids = [
                str(e.get("location_id") or "").strip()
                for e in (stage0.get("recent_locations") or [])
                if isinstance(e, Mapping) and str(e.get("location_id") or "").strip()
            ]
            drawn_locs = _channels.draw_distinct_locations(
                locations_bank or [],
                len(open_indices),
                avoid_location_ids=avoid_ids,
                rng=rng,
            )

        for c_idx, loc in zip(open_indices, drawn_locs):
            lid = str(loc.get("id") or f"loc_{c_idx}").strip()
            ltxt = str(loc.get("text") or "").strip()
            resolved_by_index[c_idx] = {
                "clip_index": c_idx,
                "location_text": ltxt,
                "location_tag": _slugify_tag(lid or str(loc.get("label") or ""), fallback=f"loc-{c_idx}"),
                "location_source": "location_bank",
                "source_location_id": lid,
                "location_locked_by_set_ref": False,
            }
        return {
            "clips": [resolved_by_index[i] for i in range(1, n_clips + 1)],
            "latency_ms": 0.0,
            "retries": 0,
        }

    if eff_source != "writer":
        raise FilmsValidationError(
            "INVALID_LOCATION_SOURCE",
            f"Unsupported location_source '{eff_source}'. Choose one of: {', '.join(VALID_LOCATION_SOURCES)} (or 'bypass').",
            status_code=400,
        )

    # Contextualized Per-Channel Location Writer LLM
    enabled_locations = [
        dict(l)
        for l in (locations_bank or ())
        if isinstance(l, Mapping) and bool(l.get("enabled", True)) and str(l.get("text") or "").strip()
    ]
    theatrics_md = str(stage0.get("theatrics_markdown") or "").strip()
    if not theatrics_md and not enabled_locations:
        raise FilmsValidationError(
            "EMPTY_LOCATION_CONTEXT",
            "Cannot run Location Writer: both channel theatrics.md and enabled locations bank are empty.",
            status_code=400,
        )

    eff_timeout = float(timeout_sec) if timeout_sec is not None else _default_writer_timeout_sec(backend, len(open_indices))
    base_user_prompt = _build_location_writer_user_prompt(
        stage0=stage0,
        stage1_by_index=stage1_by_index,
        open_indices=open_indices,
        enabled_locations=enabled_locations,
    )

    total_latency_ms = 0.0
    retries = 0
    user_prompt = base_user_prompt

    for attempt in range(2):
        try:
            raw_payload, call_ms = _invoke_writer_llm(
                system_prompt=LOCATION_WRITER_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_schema=LOCATION_WRITER_JSON_SCHEMA,
                backend=backend,
                timeout_sec=eff_timeout,
                env=env,
                config=config,
                agy_runner_fn=agy_runner_fn,
                qwen_client_fn=qwen_client_fn,
                genai_client_fn=genai_client_fn,
            )
            total_latency_ms += float(call_ms)
            validated_open = validate_location_writer_output(
                raw_payload.get("clips") if isinstance(raw_payload, Mapping) else None,
                stage0_slots=stage0_slots,
                clip_styles=clip_styles,
                expected_indices=open_indices,
            )
            for item in validated_open:
                resolved_by_index[int(item["clip_index"])] = item
            return {
                "clips": [resolved_by_index[i] for i in range(1, n_clips + 1)],
                "latency_ms": round(total_latency_ms, 2),
                "retries": retries,
            }
        except FilmsError as err:
            if isinstance(err, WriterContractError):
                w_err = err
            elif getattr(err, "code", "") == "AGY_MALFORMED_OUTPUT":
                w_err = WriterContractError(
                    f"Location Writer returned malformed JSON: {err.message}",
                    violations=[f"Malformed JSON output: {err.message}"],
                    stage="location_writer",
                )
            else:
                raise
            if attempt == 0:
                retries += 1
                feedback = "\n".join(f"- {v}" for v in w_err.violations) or f"- {w_err.message}"
                user_prompt = (
                    f"{base_user_prompt}\n\n"
                    "PREVIOUS ATTEMPT FAILED CONTRACT VALIDATION. FIX EVERY VIOLATION BELOW:\n"
                    f"{feedback}\n"
                    "Return valid JSON only."
                )
                continue
            raise w_err

    raise WriterContractError("Location Writer failed after bounded retry.", stage="location_writer")


# ---------------------------------------------------------------------------
# Stage 1 + Stage 2 -> Stage 3 Scenario Combiner
# ---------------------------------------------------------------------------
def combine_action_and_location(
    action_text: str,
    location_text: str,
    *,
    location_locked_by_set_ref: bool = False,
) -> str:
    """
    Combines Stage 1 Action + Stage 2 Location into a clean plain-English Scenario
    for the untouched Stage 3 Ref2VA Prompt Compiler Node.
    Omits any invented venue when `location_locked_by_set_ref` is True.
    """
    act = str(action_text or "").strip()
    loc = str(location_text or "").strip()
    if location_locked_by_set_ref or not loc:
        return act
    if not act:
        return loc
    clean_loc = loc.rstrip(".").strip()
    return f"Setting: {clean_loc}. Action: {act}"
