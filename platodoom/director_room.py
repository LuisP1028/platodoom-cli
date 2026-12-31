"""
Parallel Live Director Production Room, Pre-Image Coherence Gate & Multi-Chapter Continuity
(`platodoom/director_room.py`).

Layer 2 module for FS-050 Part 3 (§3.2.1..§3.2.4, EC-05, EC-09, EC-10, EC-15, EC-22):
  - Top-level imports strictly pure stdlib + `platodoom.director_tools` + `platodoom.world_deltas`.
  - Lazy imports of `platodoom.prompt_loader`, `platodoom.llm_providers`, and `platodoom.channels`
    inside runtime execution methods only.
  - Upfront zero-tool `00_scene_marker.md` partitioning (`SCENE_PARTITION_INVALID` + bounded
    `<REVISION_NOTE>` retries -> `REVISION_LIMIT_EXCEEDED`) with short-input auto-bypass
    (`<= 4` non-empty paragraphs AND `<= 2,500` chars with `< 2` multi-scene headers).
  - Pre-flight capability gate failing fast with `TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless
    explicit `direct_context_mode=True`.
  - Event-driven concurrent live worker pools (`01_screenwriter`, `02_entity_finder`,
    `04_shot_director`, `05a`/`05b`/`05c`) enforcing `8.0 GiB` host-bounded concurrency
    (`<= 2` Lane 2 CLI default / hard cap `<= 3`; `<= 4` Lane 1 API; `<= 2` local GPU).
  - Provider-agnostic multi-turn Lane 1 tool loop (preserving opaque reasoning signatures across
    Chat Completions, OpenAI `/v1/responses`, Anthropic, and Gemini), Direct-Context Mode, and
    Lane 2 CLI fast-path env wiring.
  - Live `needs_reply=True` single-item pause + single-hop servicer (`MESSAGE_RECURSION_BLOCKED`),
    live `05a`/`05b`/`05c` pre-Phase-2 in-place revision, OCC retry (`WORKSPACE_VERSION_CONFLICT`),
    redacted streaming telemetry, and operator inline `inspect_workspace()`,
    `operator_edit_artifact()`, and `cancel()`.
  - Quiescence barrier + deterministic zero-LLM 6-Invariant Pre-Image Coherence Gate with bounded
    targeted repair loop (`COHERENCE_GATE_FAILED` / `REVISION_LIMIT_EXCEEDED`).
  - Phase 3 Tier 2 `04_shot_director` repair callback factory (`build_tier2_shot_director_repair_fn`).
"""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.director_tools import (
    ChapterWorkspace,
    DirectorGCSMirror,
    DirectorToolError,
    films_context,
    films_message,
    list_messages,
    normalize_role_name,
    scrub_director_secrets,
)
from platodoom.world_deltas import (
    ENTITY_ID_RE,
    WorldDeltaError,
    replay_chapter_world_deltas,
)

PACING_TO_FRAMES: Dict[str, int] = {
    "brief": 124,
    "standard": 243,
    "extended": 362,
}
CLIP_FPS = 24
MAX_VISIBLE_REFS_DEFAULT = 9

SHORT_INPUT_MAX_PARAGRAPHS = 4
SHORT_INPUT_MAX_CHARS = 2500
DEFAULT_MAX_REVISIONS = 3

DEFAULT_LANE2_CLI_WORKERS = 2
MAX_LANE2_CLI_WORKERS = 3
DEFAULT_LANE1_API_WORKERS = 4
DEFAULT_LOCAL_GPU_WORKERS = 2
MAX_TOOL_LOOP_ROUNDS = 24

MULTI_SCENE_HEADER_RE = re.compile(
    r"(?im)^\s*(?:SCENE\s+\d+\b|ACT\s+[IVX0-9]+\b|(?:INT|EXT|INT\./EXT|EXT\./INT)\.\s+\S|CHAPTER\s+\d+\b|#{1,3}\s+Scene\b)"
)

# ---------------------------------------------------------------------------
# Strict Draft-7 JSON Schemas Matching `platodoom/films_prompts/00..05c`
# ---------------------------------------------------------------------------

SCENE_MARKER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["scenes"],
    "properties": {
        "scenes": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["scene_index", "start_paragraph", "end_paragraph", "label"],
                "properties": {
                    "scene_index": {"type": "integer", "minimum": 1},
                    "start_paragraph": {"type": "integer", "minimum": 1},
                    "end_paragraph": {"type": "integer", "minimum": 1},
                    "label": {"type": "string", "minLength": 1},
                },
            },
        }
    },
}

SCREENWRITER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["episode_title", "summary", "scenes"],
    "properties": {
        "episode_title": {"type": "string"},
        "summary": {"type": "string"},
        "scenes": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["scene_id", "setting", "subjects", "beats"],
                "properties": {
                    "scene_id": {"type": "string", "minLength": 1},
                    "setting": {"type": "string"},
                    "subjects": {"type": "array", "items": {"type": "string"}},
                    "beats": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": [
                                "beat_id",
                                "sequence_id",
                                "beat_type",
                                "speaker",
                                "spoken_line",
                                "delivery",
                                "visuals",
                                "sound",
                            ],
                            "properties": {
                                "beat_id": {"type": "string", "minLength": 1},
                                "sequence_id": {"type": "string"},
                                "beat_type": {
                                    "type": "string",
                                    "enum": ["on_screen_speech", "off_screen_speech", "voiceover", "visual"],
                                },
                                "speaker": {"type": "string"},
                                "spoken_line": {"type": "string"},
                                "delivery": {"type": "string"},
                                "visuals": {"type": "string"},
                                "sound": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    },
}

_VOICE_PROFILE_SCHEMA: Dict[str, Any] = {
    "type": ["object", "null"],
    "properties": {
        "language": {"type": "string"},
        "pitch": {"type": "string"},
        "timbre": {"type": "string"},
        "pace": {"type": "string"},
        "cadence": {"type": "string"},
        "accent": {"type": "string"},
    },
}

ENTITY_FINDER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["subjects", "settings", "assets"],
    "properties": {
        "subjects": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "existing_entity_id",
                    "display_name",
                    "aliases",
                    "matched_roster_id",
                    "appears_visually",
                    "script_context",
                    "beat_ids",
                    "voice_profile",
                ],
                "properties": {
                    "existing_entity_id": {"type": ["string", "null"]},
                    "display_name": {"type": "string", "minLength": 1},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "matched_roster_id": {"type": ["string", "null"]},
                    "appears_visually": {"type": "boolean"},
                    "script_context": {"type": "string"},
                    "beat_ids": {"type": "array", "items": {"type": "string"}},
                    "voice_profile": _VOICE_PROFILE_SCHEMA,
                },
            },
        },
        "settings": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "existing_entity_id",
                    "display_name",
                    "aliases",
                    "matched_roster_id",
                    "script_context",
                    "beat_ids",
                ],
                "properties": {
                    "existing_entity_id": {"type": ["string", "null"]},
                    "display_name": {"type": "string", "minLength": 1},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "matched_roster_id": {"type": ["string", "null"]},
                    "script_context": {"type": "string"},
                    "beat_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "assets": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "existing_entity_id",
                    "display_name",
                    "aliases",
                    "matched_roster_id",
                    "asset_kind",
                    "script_context",
                    "beat_ids",
                ],
                "properties": {
                    "existing_entity_id": {"type": ["string", "null"]},
                    "display_name": {"type": "string", "minLength": 1},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "matched_roster_id": {"type": ["string", "null"]},
                    "asset_kind": {"type": "string", "enum": ["prop", "weapon", "vehicle"]},
                    "script_context": {"type": "string"},
                    "beat_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
}

SHOT_DIRECTOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["scene_id", "shots", "scene_end_state"],
    "properties": {
        "scene_id": {"type": "string", "minLength": 1},
        "shots": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [
                    "shot_id",
                    "beat_ids",
                    "sequence_id",
                    "transition_from_previous",
                    "pacing",
                    "visible_asset_ids",
                    "framing",
                    "motion",
                    "dialogue",
                    "world_deltas",
                    "sound",
                ],
                "properties": {
                    "shot_id": {"type": "string", "minLength": 1},
                    "beat_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "sequence_id": {"type": "string"},
                    "transition_from_previous": {"type": "string"},
                    "pacing": {"type": "string", "enum": ["brief", "standard", "extended"]},
                    "visible_asset_ids": {"type": "array", "items": {"type": "string"}},
                    "framing": {"type": "string"},
                    "motion": {"type": "string"},
                    "dialogue": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["speaker_id", "speech_type", "text", "delivery"],
                            "properties": {
                                "speaker_id": {"type": "string"},
                                "speech_type": {
                                    "type": "string",
                                    "enum": ["on_screen_speech", "off_screen_speech", "voiceover"],
                                },
                                "text": {"type": "string"},
                                "delivery": {"type": "string"},
                            },
                        },
                    },
                    "world_deltas": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["entity_id", "delta_key", "operation", "visual_state"],
                            "properties": {
                                "entity_id": {"type": "string"},
                                "delta_key": {"type": "string"},
                                "operation": {"type": "string", "enum": ["SET", "REPLACE", "CLEAR"]},
                                "visual_state": {"type": "string"},
                            },
                        },
                    },
                    "sound": {"type": "string"},
                },
            },
        },
        "scene_end_state": {"type": "array", "items": {"type": "string"}},
    },
}

VISUAL_BRIEF_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["visual_brief"],
    "properties": {
        "visual_brief": {"type": "string", "minLength": 1},
    },
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class DirectorRoomError(Exception):
    """Fail-fast domain error for Parallel Live Director Production Room and Coherence Gate."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 422,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.code = str(code or "DIRECTOR_ROOM_ERROR").strip()
        self.message = str(scrub_director_secrets(str(message or self.code)))
        self.status_code = int(status_code)
        self.details: Dict[str, Any] = (
            dict(scrub_director_secrets(dict(details))) if isinstance(details, Mapping) else {}
        )
        super().__init__(f"[{self.code}] {self.message}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.code,
            "message": self.message,
            "status_code": self.status_code,
            "details": copy.deepcopy(self.details),
        }


# ---------------------------------------------------------------------------
# Pure Deterministic Helpers (`00_scene_marker`, ID Minting, Pacing Mapping)
# ---------------------------------------------------------------------------


def parse_numbered_paragraphs(source_text: str) -> List[Dict[str, Any]]:
    """Splits narrative input on blank-line boundaries into 1-based numbered paragraphs."""
    raw = str(source_text or "").strip()
    if not raw:
        raise DirectorRoomError("EMPTY_SOURCE_TEXT", "Source narrative text must be non-empty.", status_code=400)
    chunks = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", raw) if p.strip()]
    if not chunks:
        raise DirectorRoomError("EMPTY_SOURCE_TEXT", "Source narrative text contains no non-empty paragraphs.", status_code=400)
    return [{"index": idx, "text": chunk} for idx, chunk in enumerate(chunks, start=1)]


def should_bypass_scene_marker(
    source_text: str,
    paragraphs: Optional[Sequence[Mapping[str, Any]]] = None,
) -> bool:
    """
    Short-input auto-bypass predicate (FS-050 §3.2.1, EC-09):
    Returns True iff `1 <= paragraph_count <= 4` AND `len(source_text.strip()) <= 2500`
    AND fewer than 2 explicit multi-scene headers (`SCENE 1`, `INT.`, `EXT.`, `ACT I`, `CHAPTER 1`).
    """
    stripped = str(source_text or "").strip()
    if not stripped:
        return False
    paras = list(paragraphs) if paragraphs is not None else parse_numbered_paragraphs(stripped)
    if len(paras) < 1 or len(paras) > SHORT_INPUT_MAX_PARAGRAPHS:
        return False
    if len(stripped) > SHORT_INPUT_MAX_CHARS:
        return False
    if len(MULTI_SCENE_HEADER_RE.findall(stripped)) >= 2:
        return False
    return True


def validate_scene_partition(
    scenes: Any,
    *,
    paragraph_count: int,
) -> List[Dict[str, Any]]:
    """
    Enforces exact contiguous `1..PARAGRAPH_COUNT` coverage for `00_scene_marker.md` output.
    Fails fast with `DirectorRoomError("SCENE_PARTITION_INVALID", status_code=422)`.
    """
    if isinstance(paragraph_count, bool) or not isinstance(paragraph_count, int) or paragraph_count < 1:
        raise DirectorRoomError(
            "SCENE_PARTITION_INVALID",
            f"paragraph_count must be an integer >= 1 (got {paragraph_count!r}).",
            status_code=422,
        )
    if not isinstance(scenes, list) or len(scenes) < 1:
        raise DirectorRoomError(
            "SCENE_PARTITION_INVALID",
            "Scene partition must contain at least one scene.",
            status_code=422,
            details={"violations": ["scenes array is empty or not a list"], "paragraph_count": paragraph_count},
        )

    violations: List[str] = []
    normalized: List[Dict[str, Any]] = []
    prev_end = 0

    for expected_idx, raw_scene in enumerate(scenes, start=1):
        if not isinstance(raw_scene, Mapping):
            violations.append(f"Scene #{expected_idx} is not a JSON object.")
            continue
        s_idx = raw_scene.get("scene_index")
        start_p = raw_scene.get("start_paragraph")
        end_p = raw_scene.get("end_paragraph")
        label = str(raw_scene.get("label") or "").strip()

        if isinstance(s_idx, bool) or not isinstance(s_idx, int) or s_idx != expected_idx:
            violations.append(f"Scene #{expected_idx}: expected sequential 1-based scene_index={expected_idx}, got {s_idx!r}.")
        if isinstance(start_p, bool) or not isinstance(start_p, int) or isinstance(end_p, bool) or not isinstance(end_p, int):
            violations.append(f"Scene #{expected_idx}: start_paragraph and end_paragraph must be integers.")
            continue
        if expected_idx == 1 and start_p != 1:
            violations.append(f"Scene #1 must start at paragraph 1 (got {start_p}).")
        elif expected_idx > 1 and start_p != prev_end + 1:
            if start_p <= prev_end:
                violations.append(
                    f"Scene #{expected_idx}: overlap detected (start_paragraph={start_p} <= previous end_paragraph={prev_end})."
                )
            else:
                violations.append(
                    f"Scene #{expected_idx}: gap detected (start_paragraph={start_p}, expected {prev_end + 1})."
                )
        if start_p < 1 or end_p < start_p or end_p > paragraph_count:
            violations.append(
                f"Scene #{expected_idx}: invalid paragraph range [{start_p}, {end_p}] for paragraph_count={paragraph_count}."
            )
        if not label:
            violations.append(f"Scene #{expected_idx}: label must be non-empty.")

        prev_end = end_p
        scene_id = str(raw_scene.get("scene_id") or f"scene_{expected_idx:02d}").strip()
        normalized.append(
            {
                "scene_index": expected_idx,
                "scene_id": scene_id,
                "start_paragraph": start_p,
                "end_paragraph": end_p,
                "label": label,
            }
        )

    if normalized and normalized[-1]["end_paragraph"] != paragraph_count:
        violations.append(
            f"Final scene ends at paragraph {normalized[-1]['end_paragraph']}, expected {paragraph_count}."
        )

    if violations:
        raise DirectorRoomError(
            "SCENE_PARTITION_INVALID",
            f"Scene partition failed contiguous 1..{paragraph_count} coverage: {'; '.join(violations[:4])}",
            status_code=422,
            details={"violations": violations, "paragraph_count": paragraph_count},
        )
    return normalized


def partition_source_scenes(
    source_text: str,
    *,
    max_revisions: int = DEFAULT_MAX_REVISIONS,
    llm_kwargs: Optional[Mapping[str, Any]] = None,
    cancel_token: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Upfront zero-tool `00_scene_marker.md` scene partitioning with short-input auto-bypass
    and bounded `<REVISION_NOTE>` retry loop (`SCENE_PARTITION_INVALID` -> `REVISION_LIMIT_EXCEEDED`).
    """
    paragraphs = parse_numbered_paragraphs(source_text)
    p_count = len(paragraphs)

    if should_bypass_scene_marker(source_text, paragraphs):
        first_line = paragraphs[0]["text"].splitlines()[0].strip()[:80]
        return {
            "ok": True,
            "bypassed": True,
            "paragraph_count": p_count,
            "paragraphs": paragraphs,
            "scenes": [
                {
                    "scene_index": 1,
                    "scene_id": "scene_01",
                    "start_paragraph": 1,
                    "end_paragraph": p_count,
                    "label": first_line or "Single Scene",
                }
            ],
            "attempts": 0,
            "revisions_used": 0,
        }

    from platodoom.llm_providers import invoke_llm_structured_json
    from platodoom.prompt_loader import load_prompt

    system_prompt = load_prompt("00_scene_marker.md", require_canonical=True)
    numbered_block = "\n\n".join(f"[{p['index']}] {p['text']}" for p in paragraphs)
    rev_cap = max(0, int(max_revisions))
    lkw = dict(llm_kwargs or {})
    lkw.pop("tools", None)
    lkw.pop("response_schema", None)

    revision_note = ""
    last_violations: List[str] = []

    for attempt in range(rev_cap + 1):
        if cancel_token is not None and callable(getattr(cancel_token, "raise_if_cancelled", None)):
            cancel_token.raise_if_cancelled()

        user_prompt = (
            f"<PARAGRAPH_COUNT>\n{p_count}\n</PARAGRAPH_COUNT>\n\n"
            f"<NUMBERED_PARAGRAPHS>\n{numbered_block}\n</NUMBERED_PARAGRAPHS>"
        )
        if revision_note:
            user_prompt += f"\n\n<REVISION_NOTE>\n{revision_note}\n</REVISION_NOTE>"

        res = invoke_llm_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=SCENE_MARKER_SCHEMA,
            tools=(),
            cancel_token=cancel_token,
            **lkw,
        )
        parsed = res.parsed_json if isinstance(res.parsed_json, Mapping) else {}
        try:
            validated_scenes = validate_scene_partition(parsed.get("scenes"), paragraph_count=p_count)
            return {
                "ok": True,
                "bypassed": False,
                "paragraph_count": p_count,
                "paragraphs": paragraphs,
                "scenes": validated_scenes,
                "attempts": attempt + 1,
                "revisions_used": attempt,
            }
        except DirectorRoomError as exc:
            last_violations = list(exc.details.get("violations") or [exc.message])
            if attempt >= rev_cap:
                raise DirectorRoomError(
                    "REVISION_LIMIT_EXCEEDED",
                    (
                        f"00_scene_marker failed SCENE_PARTITION_INVALID after {rev_cap} bounded revision(s): "
                        f"{'; '.join(last_violations[:3])}"
                    ),
                    status_code=422,
                    details={
                        "last_error_code": "SCENE_PARTITION_INVALID",
                        "revisions_attempted": rev_cap,
                        "violations": last_violations,
                        "paragraph_count": p_count,
                    },
                ) from exc
            revision_note = (
                f"Previous scene partition failed SCENE_PARTITION_INVALID for PARAGRAPH_COUNT={p_count}. "
                f"Fix ALL violations: {'; '.join(last_violations)}. "
                f"Ensure contiguous 1-based scene_index starting at 1, start_paragraph=1 on scene 1, "
                f"each start_k == end_{{k-1}} + 1, and final end_paragraph == {p_count}."
            )

    raise DirectorRoomError("REVISION_LIMIT_EXCEEDED", "Scene partitioning exhausted revision limit.", status_code=422)


def mint_canonical_entity_id(entity_kind: str, display_name: str, existing_ids: Set[str]) -> str:
    """Deterministically mints a unique canonical entity_id matching `^[a-z0-9][a-z0-9_-]{0,79}$`."""
    prefix_map = {"subject": "subj", "setting": "set", "asset": "asset"}
    prefix = prefix_map.get(str(entity_kind or "").strip().lower(), "ent")
    raw_slug = re.sub(r"[^a-z0-9]+", "_", str(display_name or "").strip().lower()).strip("_")
    slug = raw_slug[:54] or "entity"
    base = f"{prefix}_{slug}"
    if base not in existing_ids and ENTITY_ID_RE.fullmatch(base):
        return base
    counter = 2
    while True:
        cand = f"{base[:68]}_{counter}"
        if cand not in existing_ids and ENTITY_ID_RE.fullmatch(cand):
            return cand
        counter += 1


def mint_base_ref_id(entity_id: str) -> str:
    clean = str(entity_id or "").strip()
    if not ENTITY_ID_RE.fullmatch(clean):
        raise DirectorRoomError("INVALID_ENTITY_ID", f"Cannot mint ref_id for invalid entity_id '{entity_id}'.", status_code=400)
    return f"ref:{clean}:v0_base"


def resolve_pacing_num_frames(pacing: str) -> int:
    """Maps qualitative Shot Director pacing strictly to canonical MiniMax-H3 frame counts @ 24 fps."""
    key = str(pacing or "").strip().lower()
    if key not in PACING_TO_FRAMES:
        raise DirectorRoomError(
            "INVALID_PACING",
            f"Unsupported pacing '{pacing}'. Expected one of {tuple(PACING_TO_FRAMES.keys())}.",
            status_code=400,
            details={"pacing": str(pacing or "")},
        )
    return PACING_TO_FRAMES[key]


# ---------------------------------------------------------------------------
# Provider-Agnostic Tool Definitions & Multi-Turn Wire Adapters
# ---------------------------------------------------------------------------

_CANONICAL_DIRECTOR_TOOL_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "name": "films_context",
        "description": (
            "Read-only query against the local chapter workspace (list, search, get) for committed "
            "scenes, entities, shots, sequences, world_deltas, visual_briefs, messages, and read-only prior_chapters."
        ),
        "parameters": {
            "type": "object",
            "required": ["op"],
            "properties": {
                "op": {"type": "string", "enum": ["list", "search", "get"]},
                "kind": {
                    "type": "string",
                    "enum": [
                        "chapter",
                        "scenes",
                        "entities",
                        "shots",
                        "sequences",
                        "world_deltas",
                        "visual_briefs",
                        "messages",
                        "prior_chapters",
                    ],
                },
                "record_id": {"type": "string"},
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "films_message",
        "description": (
            "Send an async Production Room peer message (needs_reply=false advisory or needs_reply=true "
            "targeted single-hop request) or reply to an incoming message_id."
        ),
        "parameters": {
            "type": "object",
            "required": ["to_role", "body"],
            "properties": {
                "to_role": {
                    "type": "string",
                    "enum": ["screenwriter", "entity_finder", "shot_director", "visual_designer", "operator"],
                },
                "body": {"type": "string", "minLength": 1},
                "needs_reply": {"type": "boolean"},
                "reply_to_message_id": {"type": ["string", "null"]},
                "artifact_refs": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
)


def _format_provider_tools(
    provider_id: str,
    *,
    preset_id: Optional[str] = None,
    use_responses_api: bool = False,
) -> List[Dict[str, Any]]:
    if provider_id == "anthropic":
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": copy.deepcopy(t["parameters"]),
            }
            for t in _CANONICAL_DIRECTOR_TOOL_SPECS
        ]
    if provider_id == "gemini":
        return [
            {
                "functionDeclarations": [
                    {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": copy.deepcopy(t["parameters"]),
                    }
                    for t in _CANONICAL_DIRECTOR_TOOL_SPECS
                ]
            }
        ]
    if use_responses_api or (provider_id == "openai_compat" and preset_id == "openai" and use_responses_api):
        return [
            {
                "type": "function",
                "name": t["name"],
                "description": t["description"],
                "parameters": copy.deepcopy(t["parameters"]),
            }
            for t in _CANONICAL_DIRECTOR_TOOL_SPECS
        ]
    # Chat Completions (hf_router / openai_compat)
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": copy.deepcopy(t["parameters"]),
            },
        }
        for t in _CANONICAL_DIRECTOR_TOOL_SPECS
    ]


def _extract_normalized_tool_call(tc: Mapping[str, Any], *, provider_id: str) -> Tuple[str, str, Dict[str, Any]]:
    """Extracts `(call_id, tool_name, args_dict)` across Chat Completions, Responses, Anthropic, and Gemini."""
    if provider_id == "anthropic" or tc.get("type") == "tool_use":
        call_id = str(tc.get("id") or f"call_{int(time.time() * 1000)}")
        name = str(tc.get("name") or "")
        raw_args = tc.get("input")
    elif provider_id == "gemini" or ("args" in tc and "function" not in tc):
        call_id = str(tc.get("id") or tc.get("name") or "gemini_call")
        name = str(tc.get("name") or "")
        raw_args = tc.get("args")
    elif tc.get("type") == "function_call" or "call_id" in tc:
        call_id = str(tc.get("call_id") or tc.get("id") or "resp_call")
        name = str(tc.get("name") or "")
        raw_args = tc.get("arguments")
    else:
        fn = tc.get("function") if isinstance(tc.get("function"), Mapping) else {}
        call_id = str(tc.get("id") or "chat_call")
        name = str(fn.get("name") or tc.get("name") or "")
        raw_args = fn.get("arguments") if "arguments" in fn else tc.get("arguments")

    if isinstance(raw_args, Mapping):
        args_dict = dict(raw_args)
    elif isinstance(raw_args, str) and raw_args.strip():
        try:
            parsed = json.loads(raw_args)
            args_dict = dict(parsed) if isinstance(parsed, Mapping) else {}
        except json.JSONDecodeError:
            args_dict = {}
    else:
        args_dict = {}
    return call_id, name, args_dict


def _append_tool_results_to_messages(
    messages: List[Dict[str, Any]],
    tool_outputs: Sequence[Tuple[str, str, Dict[str, Any]]],
    *,
    provider_id: str,
    use_responses_api: bool = False,
) -> None:
    if provider_id == "anthropic":
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": call_id,
                        "content": json.dumps(out_dict, ensure_ascii=False),
                    }
                    for call_id, _name, out_dict in tool_outputs
                ],
            }
        )
        return
    if provider_id == "gemini":
        messages.append(
            {
                "role": "user",
                "parts": [
                    {
                        "functionResponse": {
                            "name": tool_name,
                            "response": out_dict,
                        }
                    }
                    for _call_id, tool_name, out_dict in tool_outputs
                ],
            }
        )
        return
    if use_responses_api:
        for call_id, _name, out_dict in tool_outputs:
            messages.append(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(out_dict, ensure_ascii=False),
                }
            )
        return
    # Default Chat Completions
    for call_id, tool_name, out_dict in tool_outputs:
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "name": tool_name,
                "content": json.dumps(out_dict, ensure_ascii=False),
            }
        )


def _normalize_dialogue_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip())


# ---------------------------------------------------------------------------
# Deterministic Zero-LLM 6-Invariant Pre-Image Coherence Gate
# ---------------------------------------------------------------------------


def run_pre_image_coherence_gate(
    workspace: ChapterWorkspace,
    *,
    initial_active_deltas: Optional[Mapping[str, Mapping[str, Any]]] = None,
    locked_continuity_voices: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Deterministic zero-LLM 6-Invariant Pre-Image Coherence Gate (FS-050 §3.2.4, EC-10, EC-15):
      - Pre-check: `0` open `needs_reply=True` messages in `messages.json`.
      - Invariant 1: Contiguous paragraph coverage (`1..PARAGRAPH_COUNT`), chronological `beat_id`
        coverage across shots, and exact verbatim spoken dialogue coverage across split shots.
      - Invariant 2: Valid `entity_id`s, `1 <= len(visible_asset_ids) <= 9`, no duplicates,
        `appears_visually is True` for all visible subjects.
      - Invariant 3: Valid immutable 6-key `voice_profile`s; `on_screen_speech` speaker is animate
        subject inside `visible_asset_ids`; `off_screen_speech` and `voiceover` speakers strictly
        excluded from `visible_asset_ids`.
      - Invariant 4: Chronological `world_deltas.replay_chapter_world_deltas()` succeeds cleanly
        (valid `delta_key`/ops, `<= 10` edit refs, zero simultaneous base+variant).
      - Invariant 5: Every brand-new visual entity (`matched_roster_id is None`, not user-uploaded,
        and `appears_visually is True` for subjects) has a committed non-empty `visual_brief`.
      - Invariant 6: Every shot has `transition_from_previous == "cut"`, valid `pacing` mapped to
        `{124, 243, 362}` @ `24 fps`, and clean `sequence_id` grouping matching its covered beats.
    """
    from platodoom.channels import (
        FilmsValidationError,
        validate_voice_profile,
        validate_voice_profile_immutability,
    )

    violations: List[Dict[str, Any]] = []

    def _add_violation(
        invariant: int,
        code: str,
        message: str,
        *,
        target_role: str,
        scene_id: Optional[str] = None,
        shot_id: Optional[str] = None,
        entity_id: Optional[str] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        violations.append(
            {
                "invariant": invariant,
                "code": code,
                "message": message,
                "target_role": target_role,
                "scene_id": scene_id,
                "shot_id": shot_id,
                "entity_id": entity_id,
                "details": dict(details or {}),
            }
        )

    # Quiescence check: zero open needs_reply=True messages
    open_msgs = list_messages(workspace, status="open", needs_reply=True)["messages"]
    if open_msgs:
        for om in open_msgs:
            _add_violation(
                0,
                "OPEN_NEEDS_REPLY_MESSAGE",
                f"Unresolved needs_reply=true message '{om['message_id']}' from {om['from_role']} to {om['to_role']}.",
                target_role=str(om.get("to_role") or "shot_director"),
                details={"message_id": om["message_id"]},
            )

    chapter_doc = workspace.read_record("chapter")
    entities_doc = workspace.read_record("entities")
    scenes_by_id = dict(workspace._iter_collection_docs("scenes"))
    shots_by_id = dict(workspace._iter_collection_docs("shots"))
    briefs_by_id = dict(workspace._iter_collection_docs("visual_briefs"))

    subjects_map = entities_doc.get("subjects") if isinstance(entities_doc.get("subjects"), Mapping) else {}
    settings_map = entities_doc.get("settings") if isinstance(entities_doc.get("settings"), Mapping) else {}
    assets_map = entities_doc.get("assets") if isinstance(entities_doc.get("assets"), Mapping) else {}
    all_entities: Dict[str, Dict[str, Any]] = {}
    for kind_name, bucket in (("subject", subjects_map), ("setting", settings_map), ("asset", assets_map)):
        for eid, rec in bucket.items():
            if isinstance(rec, Mapping):
                entry = dict(rec)
                entry.setdefault("entity_id", eid)
                entry.setdefault("entity_kind", kind_name)
                all_entities[str(eid)] = entry

    # --- INVARIANT 1: Contiguous paragraphs, chronological beat_ids & verbatim spoken dialogue ---
    p_count = int(chapter_doc.get("paragraph_count") or len(chapter_doc.get("source_paragraphs") or ()) or 1)
    boundaries = chapter_doc.get("scene_boundaries") or []
    ordered_scene_ids: List[str] = []
    try:
        validated_bounds = validate_scene_partition(boundaries, paragraph_count=p_count)
        ordered_scene_ids = [b["scene_id"] for b in validated_bounds]
    except DirectorRoomError as exc:
        _add_violation(1, "SCENE_PARTITION_INVALID", exc.message, target_role="screenwriter", details=exc.details)
        ordered_scene_ids = sorted(scenes_by_id.keys())

    # Map speaker names/aliases -> subject entity_ids for beat-level speaker checks
    name_to_subject_id: Dict[str, str] = {}
    for eid, rec in subjects_map.items():
        if not isinstance(rec, Mapping):
            continue
        name_to_subject_id[str(eid).lower()] = str(eid)
        dn = str(rec.get("display_name") or "").strip().lower()
        if dn:
            name_to_subject_id[dn] = str(eid)
        for al in rec.get("aliases") or ():
            als = str(al or "").strip().lower()
            if als:
                name_to_subject_id[als] = str(eid)

    spoken_subject_ids: Set[str] = set()
    ordered_scene_shots: List[Dict[str, Any]] = []

    for sid in ordered_scene_ids:
        sdoc = scenes_by_id.get(sid)
        if sdoc is None:
            _add_violation(1, "MISSING_SCENE_SCRIPT", f"Scene '{sid}' has no committed script.", target_role="screenwriter", scene_id=sid)
            continue
        shdoc = shots_by_id.get(sid)
        if shdoc is None:
            _add_violation(1, "MISSING_SCENE_SHOTS", f"Scene '{sid}' has no committed shots.", target_role="shot_director", scene_id=sid)
            continue
        ordered_scene_shots.append(shdoc)

        beats = [b for b in (sdoc.get("beats") or ()) if isinstance(b, Mapping)]
        shots = [s for s in (shdoc.get("shots") or ()) if isinstance(s, Mapping)]
        if not beats:
            _add_violation(1, "EMPTY_SCENE_BEATS", f"Scene '{sid}' has zero beats.", target_role="screenwriter", scene_id=sid)
            continue
        if not shots:
            _add_violation(1, "EMPTY_SCENE_SHOTS", f"Scene '{sid}' has zero shots.", target_role="shot_director", scene_id=sid)
            continue

        beat_order = [str(b.get("beat_id") or "").strip() for b in beats]
        beat_by_id = {str(b.get("beat_id") or "").strip(): b for b in beats}
        beat_rank = {bid: i for i, bid in enumerate(beat_order)}

        # Record speakers referenced in beats
        for b in beats:
            if str(b.get("beat_type") or "") in ("on_screen_speech", "off_screen_speech", "voiceover"):
                raw_spk = str(b.get("speaker") or "").strip().lower()
                if raw_spk in name_to_subject_id:
                    spoken_subject_ids.add(name_to_subject_id[raw_spk])

        covered_beats: Set[str] = set()
        max_rank_seen = -1
        scene_shot_dialogue_parts: List[str] = []
        scene_beat_dialogue_parts: List[str] = [
            _normalize_dialogue_text(b.get("spoken_line") or "")
            for b in beats
            if str(b.get("beat_type") or "") in ("on_screen_speech", "off_screen_speech", "voiceover")
            and _normalize_dialogue_text(b.get("spoken_line") or "")
        ]

        for sh in shots:
            shot_id = str(sh.get("shot_id") or "").strip()
            sh_beats = [str(x).strip() for x in (sh.get("beat_ids") or ()) if str(x or "").strip()]
            if not sh_beats:
                _add_violation(1, "UNCOVERED_BEAT", f"Shot '{shot_id}' in '{sid}' lists empty beat_ids.", target_role="shot_director", scene_id=sid, shot_id=shot_id)
            else:
                first_rank_in_shot: Optional[int] = None
                for bid in sh_beats:
                    if bid not in beat_by_id:
                        _add_violation(
                            1,
                            "UNKNOWN_BEAT_ID",
                            f"Shot '{shot_id}' in '{sid}' references unknown beat_id '{bid}'.",
                            target_role="shot_director",
                            scene_id=sid,
                            shot_id=shot_id,
                        )
                        continue
                    r = beat_rank[bid]
                    if first_rank_in_shot is None:
                        first_rank_in_shot = r
                    if r < max_rank_seen:
                        _add_violation(
                            1,
                            "BEAT_ORDER_VIOLATION",
                            f"Shot '{shot_id}' in '{sid}' regresses beat order at '{bid}'.",
                            target_role="shot_director",
                            scene_id=sid,
                            shot_id=shot_id,
                        )
                    else:
                        max_rank_seen = r
                    covered_beats.add(bid)

            # Collect shot dialogue text for verbatim check
            for d_turn in sh.get("dialogue") or ():
                if isinstance(d_turn, Mapping):
                    dt = _normalize_dialogue_text(d_turn.get("text") or "")
                    if dt:
                        scene_shot_dialogue_parts.append(dt)

            # --- INVARIANT 2: Valid entity_ids, appears_visually==True, 1..9 visible_asset_ids ---
            vis_ids = [str(v).strip() for v in (sh.get("visible_asset_ids") or ()) if str(v or "").strip()]
            if len(vis_ids) < 1:
                _add_violation(2, "MISSING_VISUAL_REFS", f"Shot '{shot_id}' has 0 visible_asset_ids (requires 1..9).", target_role="shot_director", scene_id=sid, shot_id=shot_id)
            elif len(vis_ids) > MAX_VISIBLE_REFS_DEFAULT:
                _add_violation(
                    2,
                    "REF_CONTEXT_OVERFLOW",
                    f"Shot '{shot_id}' has {len(vis_ids)} visible_asset_ids (exceeds ceiling {MAX_VISIBLE_REFS_DEFAULT}).",
                    target_role="shot_director",
                    scene_id=sid,
                    shot_id=shot_id,
                )
            if len(set(vis_ids)) != len(vis_ids):
                _add_violation(2, "DUPLICATE_CLIP_REF_ID", f"Shot '{shot_id}' contains duplicate visible_asset_ids.", target_role="shot_director", scene_id=sid, shot_id=shot_id)

            for vid in vis_ids:
                ent = all_entities.get(vid)
                if ent is None:
                    _add_violation(2, "UNKNOWN_ENTITY_ID", f"Shot '{shot_id}' references unregistered entity_id '{vid}'.", target_role="shot_director", scene_id=sid, shot_id=shot_id, entity_id=vid)
                elif ent.get("entity_kind") == "subject" and ent.get("appears_visually") is False:
                    _add_violation(
                        2,
                        "NON_VISUAL_ENTITY_IN_FRAME",
                        f"Shot '{shot_id}' places appears_visually=false subject '{vid}' inside visible_asset_ids.",
                        target_role="shot_director",
                        scene_id=sid,
                        shot_id=shot_id,
                        entity_id=vid,
                    )

            # --- INVARIANT 3 (Shot-level): Speaker kind & off-screen/voiceover exclusion ---
            vis_set = set(vis_ids)
            for d_turn in sh.get("dialogue") or ():
                if not isinstance(d_turn, Mapping):
                    continue
                spk_id = str(d_turn.get("speaker_id") or "").strip()
                st = str(d_turn.get("speech_type") or "").strip().lower()
                ent = all_entities.get(spk_id)
                if ent is None:
                    _add_violation(3, "UNKNOWN_ENTITY_ID", f"Shot '{shot_id}' dialogue speaker '{spk_id}' is not registered.", target_role="entity_finder", scene_id=sid, shot_id=shot_id, entity_id=spk_id)
                    continue
                if ent.get("entity_kind") != "subject":
                    _add_violation(
                        3,
                        "INVALID_SPEAKER_SLOT_KIND",
                        f"Shot '{shot_id}' assigns non-subject entity '{spk_id}' (kind={ent.get('entity_kind')}) as speaker.",
                        target_role="shot_director",
                        scene_id=sid,
                        shot_id=shot_id,
                        entity_id=spk_id,
                    )
                    continue
                spoken_subject_ids.add(spk_id)
                if st == "on_screen_speech":
                    if ent.get("appears_visually") is False:
                        _add_violation(
                            3,
                            "NON_VISUAL_ENTITY_IN_FRAME",
                            f"Shot '{shot_id}' assigns appears_visually=false subject '{spk_id}' as on_screen_speech.",
                            target_role="shot_director",
                            scene_id=sid,
                            shot_id=shot_id,
                            entity_id=spk_id,
                        )
                    elif spk_id not in vis_set:
                        _add_violation(
                            3,
                            "INVALID_SPEAKER_SLOT_KIND",
                            f"Shot '{shot_id}' on_screen_speech speaker '{spk_id}' is not present in visible_asset_ids.",
                            target_role="shot_director",
                            scene_id=sid,
                            shot_id=shot_id,
                            entity_id=spk_id,
                        )
                elif st in ("off_screen_speech", "voiceover"):
                    if spk_id in vis_set:
                        _add_violation(
                            3,
                            "OFF_SCREEN_SPEAKER_IN_FRAME",
                            f"Shot '{shot_id}' {st} speaker '{spk_id}' must be strictly excluded from visible_asset_ids.",
                            target_role="shot_director",
                            scene_id=sid,
                            shot_id=shot_id,
                            entity_id=spk_id,
                        )

            # --- INVARIANT 6: "cut" transition, pacing -> 124/243/362 @ 24fps, clean sequence_id ---
            if str(sh.get("transition_from_previous") or "").strip().lower() != "cut":
                _add_violation(
                    6,
                    "INVALID_TRANSITION",
                    f"Shot '{shot_id}' transition_from_previous must be 'cut' (got {sh.get('transition_from_previous')!r}).",
                    target_role="shot_director",
                    scene_id=sid,
                    shot_id=shot_id,
                )
            pacing = str(sh.get("pacing") or "").strip().lower()
            if pacing not in PACING_TO_FRAMES:
                _add_violation(
                    6,
                    "INVALID_PACING",
                    f"Shot '{shot_id}' has unsupported pacing '{pacing}' (expected brief|standard|extended).",
                    target_role="shot_director",
                    scene_id=sid,
                    shot_id=shot_id,
                )
            else:
                expected_frames = PACING_TO_FRAMES[pacing]
                actual_frames = sh.get("num_frames")
                actual_fps = sh.get("fps", CLIP_FPS)
                if actual_frames is not None and int(actual_frames) != expected_frames:
                    _add_violation(
                        6,
                        "INVALID_PACING",
                        f"Shot '{shot_id}' num_frames={actual_frames} mismatches pacing '{pacing}' ({expected_frames}f).",
                        target_role="shot_director",
                        scene_id=sid,
                        shot_id=shot_id,
                    )
                if int(actual_fps) != CLIP_FPS:
                    _add_violation(
                        6,
                        "INVALID_PACING",
                        f"Shot '{shot_id}' fps={actual_fps} must be {CLIP_FPS}.",
                        target_role="shot_director",
                        scene_id=sid,
                        shot_id=shot_id,
                    )

            # Sequence grouping check against covered beats
            sh_seq = str(sh.get("sequence_id") or "").strip()
            beat_seqs = {
                str(beat_by_id[bid].get("sequence_id") or "").strip()
                for bid in sh_beats
                if bid in beat_by_id
            }
            if len(beat_seqs) > 1:
                _add_violation(
                    6,
                    "INVALID_SEQUENCE_BINDING",
                    f"Shot '{shot_id}' mixes beats from multiple sequence_ids: {sorted(beat_seqs)}.",
                    target_role="shot_director",
                    scene_id=sid,
                    shot_id=shot_id,
                )
            elif len(beat_seqs) == 1:
                only_seq = next(iter(beat_seqs))
                if sh_seq != only_seq:
                    _add_violation(
                        6,
                        "INVALID_SEQUENCE_BINDING",
                        f"Shot '{shot_id}' sequence_id={sh_seq!r} does not match covered beat sequence_id={only_seq!r}.",
                        target_role="shot_director",
                        scene_id=sid,
                        shot_id=shot_id,
                    )

        # Check all scene beats covered
        missing_beats = [bid for bid in beat_order if bid not in covered_beats]
        if missing_beats:
            _add_violation(
                1,
                "UNCOVERED_BEAT",
                f"Scene '{sid}' has uncovered beat_id(s): {missing_beats}.",
                target_role="shot_director",
                scene_id=sid,
                details={"missing_beats": missing_beats},
            )

        # Exact verbatim spoken dialogue coverage across scene's shots
        expected_dialogue_joined = _normalize_dialogue_text(" ".join(scene_beat_dialogue_parts))
        actual_dialogue_joined = _normalize_dialogue_text(" ".join(scene_shot_dialogue_parts))
        if expected_dialogue_joined != actual_dialogue_joined:
            _add_violation(
                1,
                "DIALOGUE_VERBATIM_MISMATCH",
                (
                    f"Scene '{sid}' spoken dialogue across shots does not match scene script verbatim "
                    f"(expected={expected_dialogue_joined[:120]!r}, actual={actual_dialogue_joined[:120]!r})."
                ),
                target_role="shot_director",
                scene_id=sid,
                details={"expected": expected_dialogue_joined, "actual": actual_dialogue_joined},
            )

    # --- INVARIANT 3 (Entity-level): Valid 6-key voice_profile & cross-chapter immutability ---
    for eid in sorted(spoken_subject_ids):
        rec = subjects_map.get(eid)
        if not isinstance(rec, Mapping):
            _add_violation(3, "MISSING_VOICE_PROFILE", f"Speaking subject '{eid}' missing from entities.json.", target_role="entity_finder", entity_id=eid)
            continue
        try:
            norm_vp = validate_voice_profile(rec.get("voice_profile"), required=True, entity_id=eid)
        except FilmsValidationError as exc:
            _add_violation(3, exc.code, exc.message, target_role="entity_finder", entity_id=eid)
            continue
        if isinstance(locked_continuity_voices, Mapping) and eid in locked_continuity_voices and norm_vp is not None:
            try:
                validate_voice_profile_immutability(locked_continuity_voices[eid], norm_vp, entity_id=eid)
            except FilmsValidationError as exc:
                _add_violation(3, exc.code, exc.message, target_role="entity_finder", entity_id=eid)

    # Also validate any non-null voice_profile on non-speaking subjects against drift/schema
    for eid, rec in sorted(subjects_map.items()):
        if not isinstance(rec, Mapping) or rec.get("voice_profile") is None or eid in spoken_subject_ids:
            continue
        try:
            norm_vp = validate_voice_profile(rec.get("voice_profile"), required=True, entity_id=eid)
            if isinstance(locked_continuity_voices, Mapping) and eid in locked_continuity_voices and norm_vp is not None:
                validate_voice_profile_immutability(locked_continuity_voices[eid], norm_vp, entity_id=eid)
        except FilmsValidationError as exc:
            _add_violation(3, exc.code, exc.message, target_role="entity_finder", entity_id=eid)

    # --- INVARIANT 4: Chronological Open World-Delta state machine ---
    replay_result: Optional[Dict[str, Any]] = None
    try:
        replay_result = replay_chapter_world_deltas(
            entities_doc=entities_doc,
            ordered_scene_shots=ordered_scene_shots,
            initial_active_deltas=initial_active_deltas,
        )
    except WorldDeltaError as exc:
        _add_violation(
            4,
            exc.code,
            exc.message,
            target_role="shot_director",
            scene_id=exc.details.get("scene_id"),
            shot_id=exc.details.get("shot_id"),
            entity_id=exc.details.get("entity_id"),
            details=exc.details,
        )

    # --- INVARIANT 5: Complete v0_base visual_briefs for all brand-new visual entities ---
    for eid, ent in sorted(all_entities.items()):
        needs_brief = (
            not ent.get("matched_roster_id")
            and not ent.get("user_uploaded")
            and (ent.get("appears_visually", True) is not False)
        )
        if not needs_brief:
            continue
        bdoc = briefs_by_id.get(eid)
        if bdoc is None or not str(bdoc.get("visual_brief") or "").strip():
            _add_violation(
                5,
                "MISSING_VISUAL_BRIEF",
                f"Brand-new visual entity '{eid}' ({ent.get('entity_kind')}) is missing a non-empty v0_base visual_brief.",
                target_role="visual_designer",
                entity_id=eid,
                details={"entity_kind": ent.get("entity_kind")},
            )

    return {
        "passed": len(violations) == 0,
        "checked_invariants": 6,
        "violation_count": len(violations),
        "violations": violations,
        "replay_result": replay_result,
    }


# ---------------------------------------------------------------------------
# Parallel Live Director Production Room Orchestrator
# ---------------------------------------------------------------------------


class DirectorProductionRoom:
    """
    Phase 1 0-GPU Concurrent Live Director Production Room (FS-050 §3.2):
      - Pre-flight tool-calling gate (`TOOL_CALLING_UNSUPPORTED_BY_MODEL` unless `direct_context_mode=True`).
      - Multi-chapter continuity seeding from `~/.platodoom/films/director/<channel_id>/channel_continuity.json`.
      - Upfront `00_scene_marker.md` partitioning (with short-input auto-bypass).
      - Event-driven concurrent workers (`01_screenwriter`, `02_entity_finder`, `04_shot_director`,
        `05a`/`05b`/`05c`) bounded to `8.0 GiB` workstation limits (`<= 2` Lane 2 CLI default / hard cap `<= 3`).
      - Live non-blocking `films_message` (`needs_reply=True` pauses strictly the dependent item;
        Single-Hop Reply Invariant enforced at tool boundary; live `05a`/`05b`/`05c` pre-Phase-2 revision).
      - Streaming redacted telemetry + inline operator `inspect_workspace()`, `operator_edit_artifact()`, `cancel()`.
      - Quiescence barrier + deterministic zero-LLM 6-Invariant Pre-Image Coherence Gate + bounded repairs.
    """

    def __init__(
        self,
        *,
        channel_id: str,
        chapter_id: str,
        source_text: str,
        channel_identity: str,
        channel_aesthetic: str,
        channel_roster: Sequence[Mapping[str, Any]] = (),
        episode_guests: Sequence[Mapping[str, Any]] = (),
        auto_create_assets: Optional[Mapping[str, bool]] = None,
        aspect_ratio: str = "9:16",
        visual_style: Optional[Mapping[str, Any]] = None,
        render_profile: str = "realism_30step",
        direct_context_mode: bool = False,
        max_revisions: int = DEFAULT_MAX_REVISIONS,
        max_workers: Optional[int] = None,
        event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        cancel_token: Optional[Any] = None,
        user_home: Optional[Path] = None,
        gcs_store: Optional[Any] = None,
        llm_kwargs: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.channel_id = channel_id
        self.chapter_id = chapter_id
        self.source_text = str(source_text or "")
        self.channel_identity = str(channel_identity or "")
        self.channel_aesthetic = str(channel_aesthetic or "")
        self.channel_roster: List[Dict[str, Any]] = [copy.deepcopy(dict(r)) for r in (channel_roster or ()) if isinstance(r, Mapping)]
        self.episode_guests: List[Dict[str, Any]] = [copy.deepcopy(dict(g)) for g in (episode_guests or ()) if isinstance(g, Mapping)]
        self.auto_create_assets: Dict[str, bool] = dict(
            auto_create_assets if isinstance(auto_create_assets, Mapping) else {"subjects": True, "settings": True, "assets": True}
        )
        self.aspect_ratio = str(aspect_ratio or "9:16")
        self.visual_style: Dict[str, Any] = copy.deepcopy(
            dict(visual_style) if isinstance(visual_style, Mapping) else {"id": "photorealistic", "is_stylized": False, "style_label": ""}
        )
        self.render_profile = str(render_profile or "realism_30step")
        self.direct_context_mode = bool(direct_context_mode)
        self.max_revisions = max(0, int(max_revisions))
        self.requested_max_workers = max_workers
        self.event_callback = event_callback
        self.llm_kwargs: Dict[str, Any] = dict(llm_kwargs or {})

        if cancel_token is None:
            from platodoom.llm_providers import CancellationToken

            self.cancel_token: Any = CancellationToken()
        else:
            self.cancel_token = cancel_token

        self.gcs_mirror: Optional[DirectorGCSMirror] = (
            DirectorGCSMirror(gcs_store, channel_id=channel_id, chapter_id=chapter_id)
            if gcs_store is not None
            else None
        )
        self.workspace = ChapterWorkspace(
            channel_id,
            chapter_id,
            user_home=user_home,
            gcs_mirror=self.gcs_mirror,
        )

        # Runtime synchronization & telemetry state
        self._state_lock = threading.RLock()
        self._cancelled = False
        self._active_workers: Dict[str, Dict[str, Any]] = {}
        self._active_futures: Set[Future[Any]] = set()
        self.max_observed_concurrency: int = 0
        self.resolved_worker_cap: int = DEFAULT_LANE1_API_WORKERS
        self.events: List[Dict[str, Any]] = []
        self._last_gate_report: Optional[Dict[str, Any]] = None
        self._resolved_provider: Any = None
        self._capability_descriptor: Any = None
        self._continuity_doc: Dict[str, Any] = {}
        self._locked_continuity_voices: Dict[str, Dict[str, Any]] = {}
        self._effective_roster: List[Dict[str, Any]] = []
        self._paragraphs: List[Dict[str, Any]] = []
        self._scene_boundaries: List[Dict[str, Any]] = []
        self._turn_seq = 0
        self._serviced_message_ids: Set[str] = set()
        self._visual_brief_notes_applied: Dict[str, Set[str]] = {}
        self._visual_brief_revisions: Dict[str, int] = {}

    def _next_turn_id(self, prefix: str) -> str:
        with self._state_lock:
            self._turn_seq += 1
            return f"{prefix}_t{self._turn_seq:04d}"

    def _emit_event(self, event_type: str, payload: Optional[Mapping[str, Any]] = None) -> None:
        event = scrub_director_secrets(
            {
                "type": event_type,
                "channel_id": self.channel_id,
                "chapter_id": self.chapter_id,
                "timestamp": _utc_now_iso(),
                **(dict(payload) if isinstance(payload, Mapping) else {}),
            },
            extra_secrets=self.workspace._extra_secrets,
        )
        with self._state_lock:
            self.events.append(event)
            if len(self.events) > 500:
                self.events = self.events[-500:]
        if self.event_callback is not None:
            try:
                self.event_callback(copy.deepcopy(event))
            except Exception:
                pass

    def _check_cancelled(self) -> None:
        if self._cancelled or (
            self.cancel_token is not None
            and callable(getattr(self.cancel_token, "is_cancelled", None))
            and self.cancel_token.is_cancelled()
        ):
            raise DirectorRoomError("DIRECTOR_ROOM_CANCELLED", "Director Production Room run was cancelled.", status_code=499)

    def _preflight_and_compute_worker_cap(self) -> int:
        from platodoom.llm_providers import (
            DEFAULT_LANE1_API_CONCURRENCY,
            DEFAULT_LANE2_CLI_CONCURRENCY,
            OPENAI_COMPAT_PRESETS,
            probe_model_capabilities,
            resolve_provider,
            resolve_provider_credential,
            validate_preflight_capabilities,
        )

        eff_env = self.llm_kwargs.get("env") or os.environ
        cfg = self.llm_kwargs.get("config")
        backend = str(self.llm_kwargs.get("backend") or "auto")
        resolved = resolve_provider(
            backend,
            preset=self.llm_kwargs.get("preset"),
            base_url=self.llm_kwargs.get("base_url"),
            model_id=self.llm_kwargs.get("model_id"),
            config=cfg,
            env=eff_env,
        )
        eff_key, _ = resolve_provider_credential(
            resolved.provider_id,
            preset_id=resolved.preset_id,
            explicit_api_key=self.llm_kwargs.get("api_key"),
            config=cfg,
            env=eff_env,
        )
        descriptor = probe_model_capabilities(
            resolved.provider_id,
            self.llm_kwargs.get("model_id") or resolved.model_id or None,
            preset_id=resolved.preset_id,
            base_url=resolved.base_url,
            api_key=eff_key,
            executable_path=resolved.executable_path,
            config=cfg,
            env=eff_env,
            transport_fn=self.llm_kwargs.get("transport_fn"),
            subprocess_fn=self.llm_kwargs.get("subprocess_fn"),
            cancel_token=self.cancel_token,
        )
        eff_thinking = self.llm_kwargs.get("thinking")
        if eff_thinking is None:
            eff_thinking = resolved.default_thinking

        # Pre-Flight Tool-Calling Gate (EC-05): raises LLMProviderError("TOOL_CALLING_UNSUPPORTED_BY_MODEL", 422)
        validate_preflight_capabilities(
            descriptor,
            thinking=eff_thinking,
            has_images=False,
            has_tools=not self.direct_context_mode,
            manual_wire_protocol=self.llm_kwargs.get("manual_wire_protocol"),
        )

        self._resolved_provider = resolved
        self._capability_descriptor = descriptor

        llm_cfg = (cfg.get("llm_providers") if isinstance(cfg, Mapping) else None) or {}
        if resolved.lane == "cli":
            base_limit = int(self.requested_max_workers or llm_cfg.get("lane2_cli_concurrency") or DEFAULT_LANE2_CLI_CONCURRENCY)
            cap = max(1, min(MAX_LANE2_CLI_WORKERS, base_limit))
        elif resolved.preset_id and OPENAI_COMPAT_PRESETS.get(resolved.preset_id, {}).get("local_gpu"):
            base_limit = int(self.requested_max_workers or DEFAULT_LOCAL_GPU_WORKERS)
            cap = max(1, min(DEFAULT_LOCAL_GPU_WORKERS, base_limit))
        else:
            base_limit = int(self.requested_max_workers or llm_cfg.get("lane1_api_concurrency") or DEFAULT_LANE1_API_CONCURRENCY)
            cap = max(1, base_limit)

        self.resolved_worker_cap = cap
        self._emit_event(
            "preflight_ok",
            {
                "provider_id": resolved.provider_id,
                "lane": resolved.lane,
                "model_id": descriptor.model_id,
                "direct_context_mode": self.direct_context_mode,
                "worker_cap": cap,
            },
        )
        return cap

    def _load_continuity_and_roster(self) -> None:
        self._continuity_doc = self.workspace.load_channel_continuity()
        roster = [copy.deepcopy(r) for r in self.channel_roster]
        existing_roster_ids = {str(r.get("roster_id") or r.get("entity_id") or "") for r in roster}

        for eid, cent in sorted((self._continuity_doc.get("entities") or {}).items()):
            if not isinstance(cent, Mapping):
                continue
            if isinstance(cent.get("voice_profile"), Mapping):
                self._locked_continuity_voices[str(eid)] = copy.deepcopy(dict(cent["voice_profile"]))
            if str(eid) not in existing_roster_ids:
                roster.append(
                    {
                        "roster_id": str(eid),
                        "entity_id": str(eid),
                        "kind": str(cent.get("entity_kind") or "subject"),
                        "ref_kind": str(cent.get("ref_kind") or "person"),
                        "asset_kind": cent.get("asset_kind"),
                        "display_name": str(cent.get("display_name") or eid),
                        "aliases": list(cent.get("aliases") or []),
                        "appears_visually": cent.get("appears_visually", True) is not False,
                        "voice_profile": copy.deepcopy(cent.get("voice_profile")),
                        "base_ref_id": cent.get("base_ref_id"),
                        "base_object_path": cent.get("base_object_path"),
                        "base_generation": cent.get("base_generation"),
                        "active_anchor_ref_id": cent.get("active_anchor_ref_id"),
                        "active_anchor_object_path": cent.get("active_anchor_object_path"),
                        "active_anchor_generation": cent.get("active_anchor_generation"),
                        "provenance": cent.get("provenance", "raw_photo"),
                        "style_label": cent.get("style_label", ""),
                        "source": "channel_continuity",
                    }
                )
        self._effective_roster = roster

    def _build_direct_context_snapshot(self) -> str:
        """Bounded deterministic workspace snapshot injected strictly in Direct-Context Mode."""
        inv = self.workspace.list_inventory()
        entities_doc = self.workspace.read_record("entities")
        msgs = list_messages(self.workspace)["messages"][-20:]
        snapshot = {
            "inventory": inv["inventory"],
            "entities": entities_doc,
            "recent_messages": msgs,
            "prior_chapter_continuity": {
                "completed_chapters": self._continuity_doc.get("completed_chapters") or [],
                "closing_scene_end_state": self._continuity_doc.get("closing_scene_end_state") or [],
                "surviving_world_deltas": self._continuity_doc.get("surviving_world_deltas") or {},
            },
        }
        return json.dumps(scrub_director_secrets(snapshot, extra_secrets=self.workspace._extra_secrets), ensure_ascii=False)

    def _run_role_llm_turn(
        self,
        *,
        role_name: str,
        prompt_filename: str,
        user_prompt: str,
        response_schema: Mapping[str, Any],
        worker_id: str,
        servicing_message_id: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Executes one Production Room role turn supporting all 3 modes:
          - Mode A: Lane 1 HTTP multi-turn tool loop (`response_schema=None` during tool rounds,
            verbatim signature echo via `append_assistant_turn_with_signatures()`, final strict JSON parse & validate).
          - Mode B: Explicit Direct-Context Mode (`tools=()`, bounded `<WORKSPACE_CONTEXT_SNAPSHOT>`, `response_schema=role_schema`).
          - Mode C: Lane 2 CLI mode (injects scoped `PLATODOOM_DIRECTOR_*` env vars & fast-path CLI instructions).
        Returns `(parsed_json, emitted_messages)`.
        """
        from platodoom.llm_providers import (
            LLMProviderError,
            append_assistant_turn_with_signatures,
            invoke_llm_structured_json,
            parse_strict_json_output,
            validate_json_against_schema,
        )
        from platodoom.prompt_loader import load_prompt

        self._check_cancelled()
        system_prompt = load_prompt(prompt_filename, require_canonical=True)
        turn_id = self._next_turn_id(role_name)
        emitted_messages: List[Dict[str, Any]] = []

        lkw = dict(self.llm_kwargs)
        lkw.pop("tools", None)
        lkw.pop("response_schema", None)
        lkw.pop("messages", None)

        # Mode B: Explicit Direct-Context Mode (zero tools; works on tool-less models)
        if self.direct_context_mode:
            snapshot_json = self._build_direct_context_snapshot()
            full_user_prompt = f"{user_prompt}\n\n<WORKSPACE_CONTEXT_SNAPSHOT>\n{snapshot_json}\n</WORKSPACE_CONTEXT_SNAPSHOT>"
            res = invoke_llm_structured_json(
                system_prompt=system_prompt,
                user_prompt=full_user_prompt,
                response_schema=response_schema,
                tools=(),
                cancel_token=self.cancel_token,
                **lkw,
            )
            return copy.deepcopy(dict(res.parsed_json or {})), emitted_messages

        # Mode C: Lane 2 Headless CLI
        if self._resolved_provider is not None and self._resolved_provider.lane == "cli":
            base_env = dict(lkw.get("env") or os.environ)
            base_env.update(
                {
                    "PLATODOOM_USER_HOME": str(self.workspace.user_home),
                    "PLATODOOM_DIRECTOR_CHANNEL_ID": self.channel_id,
                    "PLATODOOM_DIRECTOR_CHAPTER_ID": self.chapter_id,
                    "PLATODOOM_DIRECTOR_ROLE": role_name,
                    "PLATODOOM_DIRECTOR_WORKER_ID": worker_id,
                    "PLATODOOM_DIRECTOR_TURN_ID": turn_id,
                }
            )
            if servicing_message_id:
                base_env["PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID"] = servicing_message_id
            else:
                base_env.pop("PLATODOOM_DIRECTOR_SERVICING_MESSAGE_ID", None)
            lkw["env"] = base_env
            cli_hint = (
                "\n\n<CLI_FASTPATH_TOOLS>\n"
                f"Workspace scoped to channel='{self.channel_id}', chapter='{self.chapter_id}'. "
                "Invoke `platodoom films context list|search|get` and `platodoom films message send|list` as needed.\n"
                "</CLI_FASTPATH_TOOLS>"
            )
            res = invoke_llm_structured_json(
                system_prompt=system_prompt,
                user_prompt=f"{user_prompt}{cli_hint}",
                response_schema=response_schema,
                tools=(),
                cancel_token=self.cancel_token,
                **lkw,
            )
            return copy.deepcopy(dict(res.parsed_json or {})), emitted_messages

        # Mode A: Lane 1 HTTP multi-turn tool loop
        prov_id = str(self._resolved_provider.provider_id) if self._resolved_provider else "hf_router"
        preset_id = getattr(self._resolved_provider, "preset_id", None)
        use_responses = bool(
            prov_id == "openai_compat"
            and preset_id == "openai"
            and getattr(self._capability_descriptor, "supports_thinking", False)
        )
        provider_tools = _format_provider_tools(prov_id, preset_id=preset_id, use_responses_api=use_responses)

        if prov_id == "gemini":
            messages: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": user_prompt}]}]
        else:
            messages = [{"role": "user", "content": user_prompt}]

        for _round in range(MAX_TOOL_LOOP_ROUNDS):
            self._check_cancelled()
            res = invoke_llm_structured_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=None,
                tools=provider_tools,
                messages=messages,
                cancel_token=self.cancel_token,
                **lkw,
            )
            if res.tool_calls:
                messages = append_assistant_turn_with_signatures(
                    messages,
                    res,
                    provider_kind=prov_id,
                )
                tool_outputs: List[Tuple[str, str, Dict[str, Any]]] = []
                for tc in res.tool_calls:
                    call_id, t_name, t_args = _extract_normalized_tool_call(tc, provider_id=prov_id)
                    if t_name == "films_context":
                        try:
                            out = films_context(
                                self.workspace,
                                op=str(t_args.get("op") or "list"),
                                kind=t_args.get("kind"),
                                record_id=t_args.get("record_id") or t_args.get("id"),
                                query=t_args.get("query"),
                                limit=int(t_args.get("limit") or 20),
                                worker_id=worker_id,
                                turn_id=turn_id,
                            )
                        except DirectorToolError as exc:
                            # Fatal loop / scope violations propagate fail-fast immediately!
                            if exc.code in ("WORKER_TOOL_LOOP_STALL", "WORKSPACE_SCOPE_VIOLATION"):
                                raise
                            out = exc.to_dict()
                        tool_outputs.append((call_id, t_name, out))
                    elif t_name == "films_message":
                        try:
                            out = films_message(
                                self.workspace,
                                from_role=role_name,
                                to_role=str(t_args.get("to_role") or ""),
                                body=str(t_args.get("body") or ""),
                                needs_reply=bool(t_args.get("needs_reply", False)),
                                reply_to_message_id=t_args.get("reply_to_message_id"),
                                artifact_refs=t_args.get("artifact_refs") or (),
                                servicing_message_id=servicing_message_id,
                                worker_id=worker_id,
                                turn_id=turn_id,
                            )
                            msg_rec = out["message"]
                            emitted_messages.append(msg_rec)
                            self._emit_event(
                                "message_replied" if msg_rec.get("reply_to_message_id") else "message_posted",
                                {"message": msg_rec},
                            )
                        except DirectorToolError as exc:
                            # Single-Hop Reply Invariant & scope violations fail fast immediately!
                            if exc.code in ("MESSAGE_RECURSION_BLOCKED", "WORKSPACE_SCOPE_VIOLATION"):
                                raise
                            out = exc.to_dict()
                        tool_outputs.append((call_id, t_name, out))
                    else:
                        tool_outputs.append(
                            (
                                call_id,
                                t_name,
                                {"ok": False, "error_code": "UNKNOWN_TOOL", "message": f"Unknown tool '{t_name}'."},
                            )
                        )
                _append_tool_results_to_messages(
                    messages,
                    tool_outputs,
                    provider_id=prov_id,
                    use_responses_api=use_responses,
                )
                continue

            # Final visible JSON response (zero pending tool calls)
            parsed = parse_strict_json_output(res.content)
            schema_errs = validate_json_against_schema(parsed, response_schema)
            if schema_errs:
                raise LLMProviderError(
                    "SCHEMA_VALIDATION_ERROR",
                    f"{role_name} output failed JSON schema validation: {'; '.join(schema_errs[:5])}",
                    status_code=422,
                    provider_id=prov_id,
                    model_id=res.model_id,
                    details={"violations": schema_errs},
                )
            return copy.deepcopy(dict(parsed)), emitted_messages

        raise DirectorRoomError(
            "WORKER_TOOL_LOOP_STALL",
            f"Role '{role_name}' ({worker_id}) exceeded maximum tool-loop rounds ({MAX_TOOL_LOOP_ROUNDS}).",
            status_code=422,
        )

    # -----------------------------------------------------------------------
    # Deterministic Role Runners & Atomic OCC Committers
    # -----------------------------------------------------------------------

    def _scene_source_text(self, boundary: Mapping[str, Any]) -> str:
        start_p = int(boundary["start_paragraph"])
        end_p = int(boundary["end_paragraph"])
        chosen = [p["text"] for p in self._paragraphs if start_p <= int(p["index"]) <= end_p]
        return "\n\n".join(chosen)

    def _run_screenwriter_scene(
        self,
        boundary: Mapping[str, Any],
        *,
        revision_note: str = "",
        servicing_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        scene_id = str(boundary["scene_id"])
        scene_text = self._scene_source_text(boundary)
        scope_block = json.dumps(
            {
                "scene_id": scene_id,
                "scene_index": boundary["scene_index"],
                "label": boundary["label"],
                "chapter_id": self.chapter_id,
            },
            ensure_ascii=False,
        )
        user_prompt = (
            f"<CHANNEL_IDENTITY>\n{self.channel_identity}\n</CHANNEL_IDENTITY>\n\n"
            f"<SCENE_SCOPE>\n{scope_block}\n</SCENE_SCOPE>\n\n"
            f"<SOURCE_TEXT>\n{scene_text}\n</SOURCE_TEXT>\n\n"
            f"<CHANNEL_REGULARS>\n{json.dumps(self._effective_roster, ensure_ascii=False)}\n</CHANNEL_REGULARS>\n\n"
            f"<EPISODE_GUESTS>\n{json.dumps(self.episode_guests, ensure_ascii=False)}\n</EPISODE_GUESTS>\n\n"
            f"<AUTO_CREATE_ASSETS>\n{json.dumps(self.auto_create_assets, ensure_ascii=False)}\n</AUTO_CREATE_ASSETS>"
        )
        if revision_note:
            user_prompt += f"\n\n<REVISION_NOTE>\n{revision_note}\n</REVISION_NOTE>"

        parsed, emitted_msgs = self._run_role_llm_turn(
            role_name="screenwriter",
            prompt_filename="01_screenwriter.md",
            user_prompt=user_prompt,
            response_schema=SCREENWRITER_SCHEMA,
            worker_id=f"01_screenwriter:{scene_id}",
            servicing_message_id=servicing_message_id,
        )

        # Match target scene (enforce exact scene_id)
        raw_scenes = parsed.get("scenes") or []
        chosen_scene = dict(raw_scenes[0])
        for sc in raw_scenes:
            if isinstance(sc, Mapping) and str(sc.get("scene_id") or "") == scene_id:
                chosen_scene = dict(sc)
                break
        chosen_scene["scene_id"] = scene_id
        chosen_scene["scene_index"] = int(boundary["scene_index"])
        chosen_scene["start_paragraph"] = int(boundary["start_paragraph"])
        chosen_scene["end_paragraph"] = int(boundary["end_paragraph"])
        chosen_scene["label"] = str(boundary["label"])

        # Commit scene under OCC (refreshing expected_version if updating)
        committed = self._write_record_with_occ_retry("scenes", chosen_scene, record_id=scene_id)

        # Update chapter title/summary if provided and still empty
        ep_title = str(parsed.get("episode_title") or "").strip()
        ep_summary = str(parsed.get("summary") or "").strip()
        if ep_title or ep_summary:
            def _merge_chapter(cur: Dict[str, Any]) -> Dict[str, Any]:
                if ep_title and not cur.get("episode_title"):
                    cur["episode_title"] = ep_title
                if ep_summary and not cur.get("summary"):
                    cur["summary"] = ep_summary
                return cur
            self._update_record_with_occ_retry("chapter", _merge_chapter)

        self._emit_event("artifact_committed", {"kind": "scenes", "record_id": scene_id, "version": committed["version"]})
        return {"scene_id": scene_id, "record": committed, "emitted_messages": emitted_msgs}

    def _run_entity_finder_for_scene(
        self,
        scene_id: str,
        *,
        revision_note: str = "",
        servicing_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        from platodoom.channels import validate_voice_profile, validate_voice_profile_immutability

        scene_doc = self.workspace.read_record("scenes", scene_id)
        existing_entities = self.workspace.read_record("entities")
        user_prompt = (
            f"<SCRIPT_JSON>\n{json.dumps(scene_doc, ensure_ascii=False)}\n</SCRIPT_JSON>\n\n"
            f"<EXISTING_ENTITIES>\n{json.dumps(existing_entities, ensure_ascii=False)}\n</EXISTING_ENTITIES>\n\n"
            f"<CHANNEL_ROSTER>\n{json.dumps(self._effective_roster, ensure_ascii=False)}\n</CHANNEL_ROSTER>\n\n"
            f"<CHANNEL_IDENTITY>\n{self.channel_identity}\n</CHANNEL_IDENTITY>"
        )
        if revision_note:
            user_prompt += f"\n\n<REVISION_NOTE>\n{revision_note}\n</REVISION_NOTE>"

        parsed, emitted_msgs = self._run_role_llm_turn(
            role_name="entity_finder",
            prompt_filename="02_entity_finder.md",
            user_prompt=user_prompt,
            response_schema=ENTITY_FINDER_SCHEMA,
            worker_id=f"02_entity_finder:{scene_id}",
            servicing_message_id=servicing_message_id,
        )

        roster_by_id = {
            str(r.get("roster_id") or r.get("entity_id") or ""): r
            for r in self._effective_roster
            if isinstance(r, Mapping)
        }
        newly_created_visual: List[Tuple[str, str]] = []
        enriched_visual: List[Tuple[str, str]] = []

        def _merge_entities(cur: Dict[str, Any]) -> Dict[str, Any]:
            cur.setdefault("subjects", {})
            cur.setdefault("settings", {})
            cur.setdefault("assets", {})
            newly_created_visual.clear()
            enriched_visual.clear()

            existing_ids: Set[str] = set(cur["subjects"].keys()) | set(cur["settings"].keys()) | set(cur["assets"].keys())
            name_index: Dict[Tuple[str, str], str] = {}
            for bucket_k, kind_k in (("subjects", "subject"), ("settings", "setting"), ("assets", "asset")):
                for eid, rec in cur[bucket_k].items():
                    if not isinstance(rec, Mapping):
                        continue
                    dn = str(rec.get("display_name") or "").strip().lower()
                    if dn:
                        name_index[(kind_k, dn)] = eid
                    for al in rec.get("aliases") or ():
                        als = str(al or "").strip().lower()
                        if als:
                            name_index[(kind_k, als)] = eid

            for bucket_k, kind_k, default_ref_kind in (
                ("subjects", "subject", "person"),
                ("settings", "setting", "set"),
                ("assets", "asset", "prop"),
            ):
                for raw_item in parsed.get(bucket_k) or ():
                    if not isinstance(raw_item, Mapping):
                        continue
                    d_name = str(raw_item.get("display_name") or "").strip()
                    if not d_name:
                        continue
                    ex_id = str(raw_item.get("existing_entity_id") or "").strip() or None
                    matched_rid = str(raw_item.get("matched_roster_id") or "").strip() or None

                    # Resolve existing entity by explicit existing_entity_id, matched_roster_id, or display_name/alias
                    target_eid: Optional[str] = None
                    if ex_id and ex_id in cur[bucket_k]:
                        target_eid = ex_id
                    elif matched_rid and matched_rid in cur[bucket_k]:
                        target_eid = matched_rid
                    elif (kind_k, d_name.lower()) in name_index:
                        target_eid = name_index[(kind_k, d_name.lower())]
                    elif matched_rid and matched_rid in roster_by_id and ENTITY_ID_RE.fullmatch(matched_rid):
                        target_eid = matched_rid
                    else:
                        target_eid = mint_canonical_entity_id(kind_k, d_name, existing_ids)
                    existing_ids.add(target_eid)

                    prev = cur[bucket_k].get(target_eid)
                    roster_rec = roster_by_id.get(matched_rid) if matched_rid else None
                    is_brand_new = prev is None

                    prev_aliases = list(prev.get("aliases") or []) if isinstance(prev, Mapping) else []
                    new_aliases = [str(a).strip() for a in (raw_item.get("aliases") or ()) if str(a or "").strip()]
                    merged_aliases = list(dict.fromkeys([*prev_aliases, *new_aliases]))

                    prev_beats = list(prev.get("beat_ids") or []) if isinstance(prev, Mapping) else []
                    new_beats = [str(b).strip() for b in (raw_item.get("beat_ids") or ()) if str(b or "").strip()]
                    merged_beats = list(dict.fromkeys([*prev_beats, *new_beats]))

                    prev_ctx = str(prev.get("script_context") or "").strip() if isinstance(prev, Mapping) else ""
                    new_ctx = str(raw_item.get("script_context") or "").strip()
                    if prev_ctx and new_ctx and new_ctx not in prev_ctx:
                        merged_ctx = f"{prev_ctx} {new_ctx}"
                    else:
                        merged_ctx = new_ctx or prev_ctx

                    eff_matched = matched_rid or (prev.get("matched_roster_id") if isinstance(prev, Mapping) else None)
                    eff_uploaded = bool(prev.get("user_uploaded")) if isinstance(prev, Mapping) else False

                    # Monotonic appears_visually (once True, never reverts to False)
                    if kind_k == "subject":
                        prev_vis = bool(prev.get("appears_visually")) if isinstance(prev, Mapping) else False
                        eff_vis = bool(prev_vis or raw_item.get("appears_visually", False))
                    else:
                        eff_vis = True

                    # Voice profile validation & immutability enforcement
                    locked_vp: Optional[Dict[str, str]] = None
                    if kind_k == "subject":
                        cand_vp = raw_item.get("voice_profile")
                        prev_vp = prev.get("voice_profile") if isinstance(prev, Mapping) else None
                        cont_vp = self._locked_continuity_voices.get(target_eid) or (
                            roster_rec.get("voice_profile") if isinstance(roster_rec, Mapping) else None
                        )
                        if cand_vp is not None:
                            locked_vp = validate_voice_profile(cand_vp, required=True, entity_id=target_eid)
                        elif prev_vp is not None:
                            locked_vp = validate_voice_profile(prev_vp, required=True, entity_id=target_eid)
                        elif cont_vp is not None:
                            locked_vp = validate_voice_profile(cont_vp, required=True, entity_id=target_eid)

                        if cont_vp is not None and locked_vp is not None:
                            validate_voice_profile_immutability(cont_vp, locked_vp, entity_id=target_eid)
                        if prev_vp is not None and locked_vp is not None:
                            validate_voice_profile_immutability(prev_vp, locked_vp, entity_id=target_eid)

                    asset_kind = None
                    ref_kind = default_ref_kind
                    if kind_k == "asset":
                        asset_kind = str(raw_item.get("asset_kind") or (prev or {}).get("asset_kind") or "prop").strip().lower()
                        if asset_kind not in ("prop", "weapon", "vehicle"):
                            asset_kind = "prop"
                        ref_kind = asset_kind

                    base_ref_id = (
                        (prev.get("base_ref_id") if isinstance(prev, Mapping) else None)
                        or (roster_rec.get("base_ref_id") if isinstance(roster_rec, Mapping) else None)
                        or mint_base_ref_id(target_eid)
                    )
                    if kind_k == "subject":
                        default_obj = f"refs/people/{target_eid}.png"
                    elif kind_k == "setting":
                        default_obj = f"refs/scenes/{target_eid}.png"
                    else:
                        sub_dir = {"prop": "props", "weapon": "weapons", "vehicle": "vehicles"}[asset_kind or "prop"]
                        default_obj = f"refs/assets/{sub_dir}/{target_eid}.png"

                    base_obj = (
                        (prev.get("base_object_path") if isinstance(prev, Mapping) else None)
                        or (roster_rec.get("base_object_path") if isinstance(roster_rec, Mapping) else None)
                        or (roster_rec.get("object_path") if isinstance(roster_rec, Mapping) else None)
                        or default_obj
                    )
                    base_gen = (
                        (prev.get("base_generation") if isinstance(prev, Mapping) else None)
                        or (roster_rec.get("base_generation") if isinstance(roster_rec, Mapping) else None)
                    )

                    rec_out: Dict[str, Any] = {
                        "entity_id": target_eid,
                        "entity_kind": kind_k,
                        "ref_kind": ref_kind,
                        "asset_kind": asset_kind,
                        "display_name": d_name,
                        "aliases": merged_aliases,
                        "matched_roster_id": eff_matched,
                        "user_uploaded": eff_uploaded,
                        "appears_visually": eff_vis,
                        "script_context": merged_ctx,
                        "beat_ids": merged_beats,
                        "voice_profile": locked_vp if kind_k == "subject" else None,
                        "base_ref_id": base_ref_id,
                        "base_object_path": base_obj,
                        "base_generation": base_gen,
                        "active_anchor_ref_id": (
                            (prev.get("active_anchor_ref_id") if isinstance(prev, Mapping) else None)
                            or (roster_rec.get("active_anchor_ref_id") if isinstance(roster_rec, Mapping) else None)
                            or base_ref_id
                        ),
                        "active_anchor_object_path": (
                            (prev.get("active_anchor_object_path") if isinstance(prev, Mapping) else None)
                            or (roster_rec.get("active_anchor_object_path") if isinstance(roster_rec, Mapping) else None)
                            or base_obj
                        ),
                        "active_anchor_generation": (
                            (prev.get("active_anchor_generation") if isinstance(prev, Mapping) else None)
                            or (roster_rec.get("active_anchor_generation") if isinstance(roster_rec, Mapping) else None)
                            or base_gen
                        ),
                        "provenance": str(
                            (prev.get("provenance") if isinstance(prev, Mapping) else None)
                            or (roster_rec.get("provenance") if isinstance(roster_rec, Mapping) else None)
                            or ("stylized" if self.visual_style.get("is_stylized") else "raw_photo")
                        ),
                        "style_label": str(
                            (prev.get("style_label") if isinstance(prev, Mapping) and prev.get("style_label") is not None else None)
                            or (roster_rec.get("style_label") if isinstance(roster_rec, Mapping) and roster_rec.get("style_label") is not None else None)
                            or (self.visual_style.get("style_label") or "")
                        ),
                    }
                    cur[bucket_k][target_eid] = rec_out
                    name_index[(kind_k, d_name.lower())] = target_eid

                    if not eff_matched and not eff_uploaded and eff_vis:
                        if is_brand_new or (isinstance(prev, Mapping) and not prev.get("appears_visually") and eff_vis):
                            newly_created_visual.append((target_eid, kind_k))
                        elif prev_ctx != merged_ctx:
                            enriched_visual.append((target_eid, kind_k))
            return cur

        committed = self._update_record_with_occ_retry("entities", _merge_entities)
        self._emit_event(
            "artifact_committed",
            {
                "kind": "entities",
                "scene_id": scene_id,
                "version": committed["version"],
                "new_visual_entities": [e[0] for e in newly_created_visual],
            },
        )
        return {
            "scene_id": scene_id,
            "record": committed,
            "new_visual_entities": list(newly_created_visual),
            "enriched_visual_entities": list(enriched_visual),
            "emitted_messages": emitted_msgs,
        }

    def _run_visual_designer_entity(
        self,
        entity_id: str,
        *,
        revision_note: str = "",
        servicing_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        entities_doc = self.workspace.read_record("entities")
        ent: Optional[Dict[str, Any]] = None
        for bucket in ("subjects", "settings", "assets"):
            if entity_id in (entities_doc.get(bucket) or {}):
                ent = dict(entities_doc[bucket][entity_id])
                break
        if ent is None:
            raise DirectorRoomError("UNKNOWN_ENTITY_ID", f"Entity '{entity_id}' not found for visual designer.", status_code=404)

        ent_kind = str(ent.get("entity_kind") or "subject")
        if ent_kind == "subject":
            prompt_file = "05a_subject_visual_brief.md"
        elif ent_kind == "setting":
            prompt_file = "05b_setting_visual_brief.md"
        else:
            prompt_file = "05c_asset_visual_brief.md"

        parts = [
            f"<ENTITY_ID>\n{entity_id}\n</ENTITY_ID>",
            f"<DISPLAY_NAME>\n{ent.get('display_name') or entity_id}\n</DISPLAY_NAME>",
        ]
        if ent_kind == "asset":
            parts.append(f"<ASSET_KIND>\n{ent.get('asset_kind') or 'prop'}\n</ASSET_KIND>")
        parts.append(f"<SCRIPT_CONTEXT>\n{ent.get('script_context') or ''}\n</SCRIPT_CONTEXT>")
        parts.append(f"<CHANNEL_AESTHETIC>\n{self.channel_aesthetic}\n</CHANNEL_AESTHETIC>")
        if revision_note:
            parts.append(f"<REVISION_NOTE>\n{revision_note}\n</REVISION_NOTE>")

        parsed, emitted_msgs = self._run_role_llm_turn(
            role_name="visual_designer",
            prompt_filename=prompt_file,
            user_prompt="\n\n".join(parts),
            response_schema=VISUAL_BRIEF_SCHEMA,
            worker_id=f"05_visual_designer:{entity_id}",
            servicing_message_id=servicing_message_id,
        )

        brief_payload = {
            "entity_id": entity_id,
            "entity_kind": ent_kind,
            "asset_kind": ent.get("asset_kind"),
            "visual_brief": str(parsed.get("visual_brief") or "").strip(),
            "source_scenes_incorporated": sorted(k for k, _ in self.workspace._iter_collection_docs("scenes")),
        }
        committed = self._write_record_with_occ_retry("visual_briefs", brief_payload, record_id=entity_id)
        self._emit_event("artifact_committed", {"kind": "visual_briefs", "record_id": entity_id, "version": committed["version"]})
        return {"entity_id": entity_id, "record": committed, "emitted_messages": emitted_msgs}

    def _compute_entering_state_for_scene(self, scene_id: str) -> Dict[str, Any]:
        scene_ids = [b["scene_id"] for b in self._scene_boundaries]
        try:
            idx = scene_ids.index(scene_id)
        except ValueError:
            idx = 0

        entities_doc = self.workspace.read_record("entities")
        initial_deltas = self._continuity_doc.get("surviving_world_deltas") or {}
        if idx == 0:
            return {
                "scene_end_state": list(self._continuity_doc.get("closing_scene_end_state") or []),
                "active_world_deltas": copy.deepcopy(initial_deltas),
            }

        prior_shots_docs: List[Dict[str, Any]] = []
        last_end_state: List[str] = list(self._continuity_doc.get("closing_scene_end_state") or [])
        for prev_sid in scene_ids[:idx]:
            try:
                pdoc = self.workspace.read_record("shots", prev_sid)
                prior_shots_docs.append(pdoc)
                if isinstance(pdoc.get("scene_end_state"), list):
                    last_end_state = list(pdoc["scene_end_state"])
            except DirectorToolError:
                continue

        active_deltas: Dict[str, Any] = copy.deepcopy(initial_deltas)
        if prior_shots_docs:
            try:
                replay = replay_chapter_world_deltas(
                    entities_doc=entities_doc,
                    ordered_scene_shots=prior_shots_docs,
                    initial_active_deltas=initial_deltas,
                )
                active_deltas = replay["surviving_world_deltas"]
            except WorldDeltaError:
                pass
        return {
            "scene_end_state": last_end_state,
            "active_world_deltas": active_deltas,
        }

    def _run_shot_director_scene(
        self,
        scene_id: str,
        *,
        revision_note: str = "",
        servicing_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        scene_doc = self.workspace.read_record("scenes", scene_id)
        entities_doc = self.workspace.read_record("entities")
        entering_state = self._compute_entering_state_for_scene(scene_id)

        locked_summary: Dict[str, List[Dict[str, Any]]] = {"subjects": [], "settings": [], "assets": []}
        for bucket in ("subjects", "settings", "assets"):
            for eid, rec in sorted((entities_doc.get(bucket) or {}).items()):
                if not isinstance(rec, Mapping):
                    continue
                locked_summary[bucket].append(
                    {
                        "entity_id": eid,
                        "display_name": rec.get("display_name"),
                        "entity_kind": rec.get("entity_kind"),
                        "asset_kind": rec.get("asset_kind"),
                        "appears_visually": rec.get("appears_visually", True) is not False,
                    }
                )

        user_prompt = (
            f"<SCENE_JSON>\n{json.dumps(scene_doc, ensure_ascii=False)}\n</SCENE_JSON>\n\n"
            f"<CHANNEL_AESTHETIC>\n{self.channel_aesthetic}\n</CHANNEL_AESTHETIC>\n\n"
            f"<LOCKED_ENTITIES>\n{json.dumps(locked_summary, ensure_ascii=False)}\n</LOCKED_ENTITIES>\n\n"
            f"<MAX_VISIBLE_REFS>\n{MAX_VISIBLE_REFS_DEFAULT}\n</MAX_VISIBLE_REFS>\n\n"
            f"<ENTERING_STATE>\n{json.dumps(entering_state, ensure_ascii=False)}\n</ENTERING_STATE>"
        )
        if revision_note:
            user_prompt += f"\n\n<REVISION_NOTE>\n{revision_note}\n</REVISION_NOTE>"

        parsed, emitted_msgs = self._run_role_llm_turn(
            role_name="shot_director",
            prompt_filename="04_shot_director.md",
            user_prompt=user_prompt,
            response_schema=SHOT_DIRECTOR_SCHEMA,
            worker_id=f"04_shot_director:{scene_id}",
            servicing_message_id=servicing_message_id,
        )

        # Deterministic Python mapping of qualitative pacing -> canonical 124/243/362 @ 24 fps
        shots_out: List[Dict[str, Any]] = []
        for idx_s, raw_shot in enumerate(parsed.get("shots") or (), start=1):
            sh = copy.deepcopy(dict(raw_shot))
            sh["shot_id"] = str(sh.get("shot_id") or f"{scene_id}_sh{idx_s:02d}").strip()
            pacing = str(sh.get("pacing") or "standard").strip().lower()
            sh["pacing"] = pacing
            sh["num_frames"] = resolve_pacing_num_frames(pacing)
            sh["fps"] = CLIP_FPS
            shots_out.append(sh)

        shot_doc = {
            "scene_id": scene_id,
            "shots": shots_out,
            "scene_end_state": [str(x).strip() for x in (parsed.get("scene_end_state") or ()) if str(x or "").strip()],
        }
        committed = self._write_record_with_occ_retry("shots", shot_doc, record_id=scene_id)
        self._emit_event("artifact_committed", {"kind": "shots", "record_id": scene_id, "version": committed["version"]})
        return {"scene_id": scene_id, "record": committed, "emitted_messages": emitted_msgs}

    def _write_record_with_occ_retry(
        self,
        kind: str,
        payload: Mapping[str, Any],
        *,
        record_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        for attempt in range(max(1, self.max_revisions) + 2):
            try:
                cur = self.workspace.read_record(kind, record_id)
                exp_v = int(cur.get("version") or 0)
            except DirectorToolError:
                exp_v = 0
            try:
                return self.workspace.write_record(kind, payload, record_id=record_id, expected_version=exp_v)
            except DirectorToolError as exc:
                if exc.code == "WORKSPACE_VERSION_CONFLICT" and attempt < max(1, self.max_revisions) + 1:
                    time.sleep(0.005)
                    continue
                raise
        raise DirectorRoomError("REVISION_LIMIT_EXCEEDED", f"OCC retries exhausted writing ({kind}, {record_id}).", status_code=409)

    def _update_record_with_occ_retry(
        self,
        kind: str,
        mutator: Callable[[Dict[str, Any]], Dict[str, Any]],
        *,
        record_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        for attempt in range(max(1, self.max_revisions) + 3):
            try:
                cur = self.workspace.read_record(kind, record_id)
                exp_v = int(cur.get("version") or 0)
            except DirectorToolError:
                cur = {}
                exp_v = 0
            updated = mutator(copy.deepcopy(cur))
            try:
                return self.workspace.write_record(kind, updated, record_id=record_id, expected_version=exp_v)
            except DirectorToolError as exc:
                if exc.code == "WORKSPACE_VERSION_CONFLICT" and attempt < max(1, self.max_revisions) + 2:
                    self._emit_event("occ_conflict_retry", {"kind": kind, "record_id": record_id, "attempt": attempt + 1})
                    time.sleep(0.005)
                    continue
                raise
        raise DirectorRoomError("REVISION_LIMIT_EXCEEDED", f"OCC retries exhausted updating ({kind}, {record_id}).", status_code=409)

    def _service_open_message(self, msg: Mapping[str, Any]) -> Dict[str, Any]:
        """Single-hop servicing of an open `needs_reply=True` message (`MESSAGE_RECURSION_BLOCKED` active)."""
        msg_id = str(msg["message_id"])
        to_role = normalize_role_name(str(msg.get("to_role") or ""))
        from_role = str(msg.get("from_role") or "")
        art_refs = [str(r) for r in (msg.get("artifact_refs") or ())]
        body = str(msg.get("body") or "")

        rev_note = (
            f"INCOMING SINGLE-HOP REQUEST (message_id={msg_id}) from {from_role} "
            f"(artifact_refs={art_refs}): {body}\n"
            f"Resolve directly in a single hop against the workspace and reply using films_message with "
            f"reply_to_message_id='{msg_id}' and needs_reply=false."
        )

        # Pick relevant target artifact ID from artifact_refs or workspace
        scene_ids = [b["scene_id"] for b in self._scene_boundaries]
        matched_scene = next((r for r in art_refs if r in scene_ids), scene_ids[0] if scene_ids else "scene_01")

        result: Dict[str, Any] = {}
        if to_role == "screenwriter":
            boundary = next((b for b in self._scene_boundaries if b["scene_id"] == matched_scene), self._scene_boundaries[0])
            result = self._run_screenwriter_scene(boundary, revision_note=rev_note, servicing_message_id=msg_id)
        elif to_role == "entity_finder":
            result = self._run_entity_finder_for_scene(matched_scene, revision_note=rev_note, servicing_message_id=msg_id)
        elif to_role == "shot_director":
            result = self._run_shot_director_scene(matched_scene, revision_note=rev_note, servicing_message_id=msg_id)
        elif to_role == "visual_designer":
            entities_doc = self.workspace.read_record("entities")
            all_eids = set(entities_doc.get("subjects") or {}) | set(entities_doc.get("settings") or {}) | set(entities_doc.get("assets") or {})
            matched_eid = next((r for r in art_refs if r in all_eids), next(iter(sorted(all_eids)), None))
            if matched_eid:
                result = self._run_visual_designer_entity(matched_eid, revision_note=rev_note, servicing_message_id=msg_id)

        # Ensure target message transitions cleanly to replied if worker completed its local edit directly
        still_open = [
            m for m in list_messages(self.workspace, status="open", needs_reply=True)["messages"]
            if str(m.get("message_id") or "") == msg_id
        ]
        if still_open:
            reply_out = films_message(
                self.workspace,
                from_role=to_role,
                to_role=from_role or "system",
                body=f"Resolved single-hop request {msg_id} and committed updated workspace artifact.",
                needs_reply=False,
                reply_to_message_id=msg_id,
                artifact_refs=art_refs,
                servicing_message_id=msg_id,
            )
            self._emit_event("message_replied", {"message": reply_out["message"]})
        return result

    def _run_concurrent_scheduler(
        self,
        pool: ThreadPoolExecutor,
        *,
        initial_screenwriter_scenes: Sequence[Mapping[str, Any]] = (),
        initial_entity_scenes: Sequence[str] = (),
        initial_visual_entities: Sequence[str] = (),
        initial_shot_scenes: Sequence[str] = (),
        revision_notes_by_task: Optional[Mapping[Tuple[str, str], str]] = None,
    ) -> None:
        """
        Event-driven concurrent scheduler executing `01`, `02`, `05a`/`05b`/`05c`, `04`,
        and live `needs_reply=True` message servicing up to strict quiescence.
        """
        notes = dict(revision_notes_by_task or {})
        boundary_by_id = {b["scene_id"]: b for b in self._scene_boundaries}
        ordered_scene_ids = [b["scene_id"] for b in self._scene_boundaries]

        q_screenwriter: List[str] = [str(b["scene_id"]) for b in initial_screenwriter_scenes]
        q_entity: List[str] = list(initial_entity_scenes)
        q_visual: List[str] = list(initial_visual_entities)
        q_shots_desired: Set[str] = set(initial_shot_scenes)
        q_messages: List[Dict[str, Any]] = []

        # Scenes whose entities are already reconciled & shots already committed (from prior rounds)
        reconciled_scenes: Set[str] = {
            sid for sid, _ in self.workspace._iter_collection_docs("scenes") if sid not in q_screenwriter and sid not in q_entity
        }
        if not initial_screenwriter_scenes and not initial_entity_scenes:
            # Repair pass: existing committed shots remain valid unless explicitly re-queued
            committed_shots: Set[str] = {
                sid for sid, _ in self.workspace._iter_collection_docs("shots") if sid not in q_shots_desired
            }
        else:
            committed_shots = set()

        in_flight: Dict[Future[Any], Tuple[str, str]] = {}
        in_flight_keys: Set[Tuple[str, str]] = set()
        # Non-blocking single-item pause map: blocked_on_msg_id -> (task_type, target_id, reason_note)
        blocked_items: Dict[str, Tuple[str, str, str]] = {}

        def _track_start(task_key: Tuple[str, str]) -> None:
            with self._state_lock:
                self._active_workers[f"{task_key[0]}:{task_key[1]}"] = {
                    "role": task_key[0],
                    "target_id": task_key[1],
                    "started_at": _utc_now_iso(),
                }
                if len(self._active_workers) > self.max_observed_concurrency:
                    self.max_observed_concurrency = len(self._active_workers)
            self._emit_event("worker_started", {"role": task_key[0], "target_id": task_key[1]})

        def _track_done(task_key: Tuple[str, str]) -> None:
            with self._state_lock:
                self._active_workers.pop(f"{task_key[0]}:{task_key[1]}", None)
            self._emit_event("worker_completed", {"role": task_key[0], "target_id": task_key[1]})

        def _submit(task_key: Tuple[str, str], fn: Callable[[], Any]) -> None:
            if task_key in in_flight_keys:
                return
            in_flight_keys.add(task_key)

            def _wrapped() -> Any:
                _track_start(task_key)
                try:
                    return fn()
                finally:
                    _track_done(task_key)

            fut = pool.submit(_wrapped)
            in_flight[fut] = task_key
            with self._state_lock:
                self._active_futures.add(fut)

        def _scan_messages_for_triggers() -> None:
            all_msgs = list_messages(self.workspace)["messages"]
            entities_doc = self.workspace.read_record("entities")
            all_eids = (
                set(entities_doc.get("subjects") or {})
                | set(entities_doc.get("settings") or {})
                | set(entities_doc.get("assets") or {})
            )
            for m in all_msgs:
                mid = str(m.get("message_id") or "")
                # 1) Open needs_reply=True messages -> enqueue single-hop servicer
                if m.get("needs_reply") and m.get("status") == "open" and mid not in self._serviced_message_ids:
                    if ("message_service", mid) not in in_flight_keys and not any(x["message_id"] == mid for x in q_messages):
                        q_messages.append(m)
                # 2) Replied messages -> unblock paused dependent item!
                if m.get("status") == "replied" and mid in blocked_items:
                    t_type, t_id, _ = blocked_items.pop(mid)
                    reply_body = ""
                    replier_id = m.get("replied_by_message_id")
                    for rm in all_msgs:
                        if rm.get("message_id") == replier_id:
                            reply_body = str(rm.get("body") or "")
                            break
                    notes[(t_type, t_id)] = (
                        f"Your request ({mid}) has been answered: {reply_body}. "
                        "Inspect the updated workspace via films_context and finalize this item."
                    )
                    if t_type == "screenwriter" and t_id not in q_screenwriter:
                        q_screenwriter.append(t_id)
                    elif t_type == "entity_finder" and t_id not in q_entity:
                        q_entity.append(t_id)
                    elif t_type == "shot_director":
                        q_shots_desired.add(t_id)
                    elif t_type == "visual_designer" and t_id not in q_visual:
                        q_visual.append(t_id)

                # 3) Live pre-Phase-2 visual_designer advisory notes -> trigger in-place v0_base brief revision!
                if m.get("to_role") == "visual_designer" and not m.get("needs_reply"):
                    for ref in m.get("artifact_refs") or ():
                        if ref in all_eids:
                            applied = self._visual_brief_notes_applied.setdefault(ref, set())
                            if mid not in applied and self._visual_brief_revisions.get(ref, 0) < self.max_revisions:
                                applied.add(mid)
                                self._visual_brief_revisions[ref] = self._visual_brief_revisions.get(ref, 0) + 1
                                notes[("visual_designer", ref)] = (
                                    f"Baseline visual advisory ({mid}) from {m.get('from_role')}: {m.get('body')}. "
                                    "Incorporate this permanent baseline detail into the entity's v0_base visual_brief in place."
                                )
                                if ref not in q_visual:
                                    q_visual.append(ref)

        def _is_shot_scene_ready(sid: str) -> bool:
            if sid not in reconciled_scenes:
                return False
            if sid not in ordered_scene_ids:
                return True
            idx = ordered_scene_ids.index(sid)
            if idx == 0:
                return True
            return ordered_scene_ids[idx - 1] in committed_shots

        while True:
            self._check_cancelled()
            _scan_messages_for_triggers()

            # Fill available concurrency slots up to resolved_worker_cap
            # Priority: open single-hop message servicers -> 01 -> 02 -> 05 -> ready 04
            while len(in_flight) < self.resolved_worker_cap:
                if q_messages:
                    m = q_messages.pop(0)
                    mid = str(m["message_id"])
                    self._serviced_message_ids.add(mid)
                    _submit(("message_service", mid), lambda _m=m: self._service_open_message(_m))
                    continue

                if q_screenwriter:
                    sid = q_screenwriter.pop(0)
                    note = notes.pop(("screenwriter", sid), "")
                    _submit(
                        ("screenwriter", sid),
                        lambda _b=boundary_by_id[sid], _n=note: self._run_screenwriter_scene(_b, revision_note=_n),
                    )
                    continue

                if q_entity:
                    sid = q_entity.pop(0)
                    note = notes.pop(("entity_finder", sid), "")
                    _submit(
                        ("entity_finder", sid),
                        lambda _s=sid, _n=note: self._run_entity_finder_for_scene(_s, revision_note=_n),
                    )
                    continue

                if q_visual:
                    eid = q_visual.pop(0)
                    note = notes.pop(("visual_designer", eid), "")
                    _submit(
                        ("visual_designer", eid),
                        lambda _e=eid, _n=note: self._run_visual_designer_entity(_e, revision_note=_n),
                    )
                    continue

                ready_shot_sid = next(
                    (
                        sid
                        for sid in ordered_scene_ids
                        if sid in q_shots_desired
                        and ("shot_director", sid) not in in_flight_keys
                        and _is_shot_scene_ready(sid)
                    ),
                    None,
                )
                if ready_shot_sid is not None:
                    q_shots_desired.discard(ready_shot_sid)
                    note = notes.pop(("shot_director", ready_shot_sid), "")
                    _submit(
                        ("shot_director", ready_shot_sid),
                        lambda _s=ready_shot_sid, _n=note: self._run_shot_director_scene(_s, revision_note=_n),
                    )
                    continue

                break

            if not in_flight:
                _scan_messages_for_triggers()
                if q_messages or q_screenwriter or q_entity or q_visual:
                    continue
                if any(_is_shot_scene_ready(sid) for sid in q_shots_desired):
                    continue
                # Quiescence reached!
                break

            done_futs, _ = wait(in_flight.keys(), return_when=FIRST_COMPLETED)
            for fut in done_futs:
                task_key = in_flight.pop(fut)
                in_flight_keys.discard(task_key)
                with self._state_lock:
                    self._active_futures.discard(fut)
                res = fut.result()  # Propagates fail-fast exceptions cleanly!
                t_type, t_id = task_key

                # Check if this worker emitted any open needs_reply=True request -> pause strictly this item until reply
                emitted_open = [
                    m for m in (res.get("emitted_messages") or ())
                    if isinstance(m, Mapping) and m.get("needs_reply") and m.get("status") == "open"
                ]
                if emitted_open and t_type != "message_service":
                    for om in emitted_open:
                        blocked_items[str(om["message_id"])] = (t_type, t_id, str(om.get("body") or ""))

                if t_type == "screenwriter":
                    if not emitted_open and t_id not in q_entity and ("entity_finder", t_id) not in in_flight_keys:
                        q_entity.append(t_id)
                elif t_type == "entity_finder":
                    reconciled_scenes.add(t_id)
                    for new_eid, _ekind in res.get("new_visual_entities") or ():
                        if new_eid not in q_visual and ("visual_designer", new_eid) not in in_flight_keys:
                            q_visual.append(new_eid)
                    for enr_eid, _ekind in res.get("enriched_visual_entities") or ():
                        if self._visual_brief_revisions.get(enr_eid, 0) < self.max_revisions:
                            self._visual_brief_revisions[enr_eid] = self._visual_brief_revisions.get(enr_eid, 0) + 1
                            notes[("visual_designer", enr_eid)] = (
                                "Later scene commitments added new permanent baseline visual details to script_context. "
                                "Revise the entity's v0_base visual_brief in place prior to Phase 2."
                            )
                            if enr_eid not in q_visual and ("visual_designer", enr_eid) not in in_flight_keys:
                                q_visual.append(enr_eid)
                    if t_id not in committed_shots:
                        q_shots_desired.add(t_id)
                elif t_type == "shot_director":
                    if not emitted_open:
                        committed_shots.add(t_id)
                elif t_type == "message_service":
                    for new_eid, _ekind in res.get("new_visual_entities") or ():
                        if new_eid not in q_visual and ("visual_designer", new_eid) not in in_flight_keys:
                            q_visual.append(new_eid)
                    for enr_eid, _ekind in res.get("enriched_visual_entities") or ():
                        if self._visual_brief_revisions.get(enr_eid, 0) < self.max_revisions:
                            self._visual_brief_revisions[enr_eid] = self._visual_brief_revisions.get(enr_eid, 0) + 1
                            notes[("visual_designer", enr_eid)] = (
                                "Single-hop entity update enriched script_context. "
                                "Revise the entity's v0_base visual_brief in place prior to Phase 2."
                            )
                            if enr_eid not in q_visual and ("visual_designer", enr_eid) not in in_flight_keys:
                                q_visual.append(enr_eid)

    def run(self) -> Dict[str, Any]:
        """
        Executes complete Phase 1 Parallel Live Director Production Room:
          Stage 0: Pre-flight capability gate + continuity load.
          Stage 1: Upfront `00_scene_marker.md` (or auto-bypass).
          Stage 2: Concurrent event-driven live workers (`01`, `02`, `05a`/`05b`/`05c`, `04`, live messages).
          Stage 3: Quiescence barrier + Zero-LLM 6-Invariant Pre-Image Coherence Gate + bounded repair loop.
        """
        self._check_cancelled()
        worker_cap = self._preflight_and_compute_worker_cap()
        self._load_continuity_and_roster()

        # Stage 1: Upfront Scene Partitioning (zero tools / auto-bypass)
        part_res = partition_source_scenes(
            self.source_text,
            max_revisions=self.max_revisions,
            llm_kwargs=self.llm_kwargs,
            cancel_token=self.cancel_token,
        )
        self._paragraphs = list(part_res["paragraphs"])
        self._scene_boundaries = list(part_res["scenes"])

        self.workspace.init_chapter(
            {
                "episode_title": "",
                "summary": "",
                "status": "running",
                "scene_marker_bypassed": bool(part_res["bypassed"]),
                "source_paragraphs": self._paragraphs,
                "paragraph_count": part_res["paragraph_count"],
                "scene_boundaries": self._scene_boundaries,
                "channel_aesthetic": self.channel_aesthetic,
                "aspect_ratio": self.aspect_ratio,
                "visual_style": self.visual_style,
                "render_profile": self.render_profile,
            },
            overwrite=True,
        )
        self._emit_event(
            "scene_partitioned",
            {
                "bypassed": part_res["bypassed"],
                "paragraph_count": part_res["paragraph_count"],
                "scene_count": len(self._scene_boundaries),
            },
        )

        # Stage 2 + Stage 3: Concurrent Live Room -> Quiescence -> 6-Invariant Coherence Gate
        with ThreadPoolExecutor(max_workers=worker_cap, thread_name_prefix=f"director-{self.chapter_id}") as pool:
            self._run_concurrent_scheduler(
                pool,
                initial_screenwriter_scenes=self._scene_boundaries,
            )

            gate_report: Optional[Dict[str, Any]] = None
            for repair_round in range(self.max_revisions + 1):
                self._check_cancelled()
                self._update_record_with_occ_retry("chapter", lambda d: {**d, "status": "coherence_checking"})
                gate_report = run_pre_image_coherence_gate(
                    self.workspace,
                    initial_active_deltas=self._continuity_doc.get("surviving_world_deltas") or {},
                    locked_continuity_voices=self._locked_continuity_voices,
                )
                self._last_gate_report = copy.deepcopy(gate_report)
                self._emit_event(
                    "coherence_gate_checked",
                    {
                        "round": repair_round,
                        "passed": gate_report["passed"],
                        "violation_count": gate_report["violation_count"],
                    },
                )
                if gate_report["passed"]:
                    # Persist replayed world_deltas snapshot immediately
                    replay = gate_report.get("replay_result") or {}
                    self._write_record_with_occ_retry(
                        "world_deltas",
                        {
                            "shot_bindings": replay.get("shot_bindings") or [],
                            "state_variants": replay.get("state_variants") or {},
                            "surviving_world_deltas": replay.get("surviving_world_deltas") or {},
                            "phase2_manifest": {},
                        },
                    )
                    self._update_record_with_occ_retry("chapter", lambda d: {**d, "status": "phase1_complete"})
                    if self.gcs_mirror is not None:
                        self.gcs_mirror.flush(timeout_sec=10.0)
                    self._emit_event("phase1_complete", {"repair_rounds_used": repair_round})
                    return {
                        "ok": True,
                        "channel_id": self.channel_id,
                        "chapter_id": self.chapter_id,
                        "scene_marker_bypassed": bool(part_res["bypassed"]),
                        "scene_count": len(self._scene_boundaries),
                        "repair_rounds_used": repair_round,
                        "max_observed_concurrency": self.max_observed_concurrency,
                        "worker_cap": worker_cap,
                        "coherence_gate": gate_report,
                        "replay_result": replay,
                        "inventory": self.workspace.list_inventory()["inventory"],
                    }

                if repair_round >= self.max_revisions:
                    self._update_record_with_occ_retry("chapter", lambda d: {**d, "status": "failed"})
                    if self.gcs_mirror is not None:
                        self.gcs_mirror.flush(timeout_sec=5.0)
                    self._emit_event("coherence_gate_failed", {"violations": gate_report["violations"]})
                    raise DirectorRoomError(
                        "COHERENCE_GATE_FAILED",
                        (
                            f"Pre-Image Coherence Gate failed after {self.max_revisions} bounded repair round(s) "
                            f"with {gate_report['violation_count']} violation(s) (0 GPUs touched)."
                        ),
                        status_code=422,
                        details={
                            "revision_limit_exceeded": True,
                            "max_revisions": self.max_revisions,
                            "violations": gate_report["violations"],
                        },
                    )

                # Group violations by target role/item and dispatch bounded targeted repairs
                sw_scenes: List[Mapping[str, Any]] = []
                ef_scenes: List[str] = []
                vd_entities: List[str] = []
                sd_scenes: List[str] = []
                rev_notes: Dict[Tuple[str, str], List[str]] = {}
                boundary_by_id = {b["scene_id"]: b for b in self._scene_boundaries}
                default_sid = self._scene_boundaries[0]["scene_id"]

                for v in gate_report["violations"]:
                    role = str(v.get("target_role") or "shot_director")
                    sid = str(v.get("scene_id") or default_sid)
                    eid = str(v.get("entity_id") or "")
                    msg_line = f"[{v['code']}] {v['message']}"
                    if role == "screenwriter":
                        if sid in boundary_by_id and not any(b["scene_id"] == sid for b in sw_scenes):
                            sw_scenes.append(boundary_by_id[sid])
                        rev_notes.setdefault(("screenwriter", sid), []).append(msg_line)
                    elif role == "entity_finder":
                        if sid not in ef_scenes:
                            ef_scenes.append(sid)
                        rev_notes.setdefault(("entity_finder", sid), []).append(msg_line)
                    elif role == "visual_designer" and eid:
                        if eid not in vd_entities:
                            vd_entities.append(eid)
                        rev_notes.setdefault(("visual_designer", eid), []).append(msg_line)
                    else:
                        if sid not in sd_scenes:
                            sd_scenes.append(sid)
                        rev_notes.setdefault(("shot_director", sid), []).append(msg_line)

                flat_notes = {
                    k: f"Pre-Image Coherence Gate repair round {repair_round + 1}/{self.max_revisions}. Fix ALL violations:\n- "
                    + "\n- ".join(lines)
                    for k, lines in rev_notes.items()
                }
                self._emit_event(
                    "repair_dispatched",
                    {
                        "round": repair_round + 1,
                        "targets": [f"{k[0]}:{k[1]}" for k in flat_notes.keys()],
                    },
                )
                self._run_concurrent_scheduler(
                    pool,
                    initial_screenwriter_scenes=sw_scenes,
                    initial_entity_scenes=ef_scenes,
                    initial_visual_entities=vd_entities,
                    initial_shot_scenes=sd_scenes,
                    revision_notes_by_task=flat_notes,
                )

        raise DirectorRoomError("COHERENCE_GATE_FAILED", "Pre-Image Coherence Gate did not converge.", status_code=422)

    # -----------------------------------------------------------------------
    # Operator Inline Controls: Inspect / Edit (Scoped Invalidation) / Cancel
    # -----------------------------------------------------------------------

    def inspect_workspace(
        self,
        kind: Optional[str] = None,
        record_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Returns a live redacted snapshot of workspace artifacts, active workers, open messages, and gate status."""
        inv = self.workspace.list_inventory()
        open_msgs = list_messages(self.workspace, status="open", needs_reply=True)["messages"]
        with self._state_lock:
            active_workers = copy.deepcopy(list(self._active_workers.values()))
            recent_events = copy.deepcopy(self.events[-50:])
            gate_status = copy.deepcopy(self._last_gate_report)

        chapter_status = "initialized"
        try:
            chapter_status = str(self.workspace.read_record("chapter").get("status") or "initialized")
        except DirectorToolError:
            pass

        payload: Dict[str, Any] = {
            "ok": True,
            "channel_id": self.channel_id,
            "chapter_id": self.chapter_id,
            "status": chapter_status,
            "active_workers": active_workers,
            "active_worker_count": len(active_workers),
            "max_observed_concurrency": self.max_observed_concurrency,
            "worker_cap": self.resolved_worker_cap,
            "open_needs_reply_messages": open_msgs,
            "coherence_gate": gate_status,
            "inventory": inv["inventory"],
            "recent_events": recent_events,
        }
        if kind is not None:
            payload["record"] = self.workspace.read_record(kind, record_id)
        return scrub_director_secrets(payload, extra_secrets=self.workspace._extra_secrets)

    def operator_edit_artifact(
        self,
        kind: str,
        record_id: Optional[str],
        updated_payload: Mapping[str, Any],
        *,
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Atomically commits an operator inline edit with monotonic version bump under OCC and
        performs scoped downstream invalidation:
          - `scenes/<sid>` -> invalidates `shots/<sid>` (+ downstream scene shots) & resets stale `world_deltas`.
          - `entities` -> invalidates `shots/` referencing changed entities & `world_deltas`.
          - `shots/<sid>` -> invalidates downstream scene shots & `world_deltas`.
          - `visual_briefs/<eid>` -> in-place version bump only (`0` downstream deletions).
        """
        norm_kind = str(kind or "").strip().lower()
        prev_entities_doc: Optional[Dict[str, Any]] = None
        if norm_kind == "entities":
            try:
                prev_entities_doc = self.workspace.read_record("entities")
            except DirectorToolError:
                prev_entities_doc = None

        committed = self.workspace.write_record(
            norm_kind,
            updated_payload,
            record_id=record_id,
            expected_version=expected_version,
        )
        invalidated: List[str] = []

        ordered_scene_ids = [b["scene_id"] for b in self._scene_boundaries]
        if not ordered_scene_ids:
            try:
                cdoc = self.workspace.read_record("chapter")
                ordered_scene_ids = [str(b["scene_id"]) for b in (cdoc.get("scene_boundaries") or ()) if isinstance(b, Mapping)]
            except DirectorToolError:
                ordered_scene_ids = sorted(k for k, _ in self.workspace._iter_collection_docs("scenes"))

        if norm_kind == "scenes" and record_id:
            start_idx = ordered_scene_ids.index(record_id) if record_id in ordered_scene_ids else 0
            for downstream_sid in ordered_scene_ids[start_idx:]:
                if self.workspace.delete_record("shots", downstream_sid):
                    invalidated.append(f"shots/{downstream_sid}")
            self._write_record_with_occ_retry(
                "world_deltas",
                {"shot_bindings": [], "state_variants": {}, "surviving_world_deltas": {}, "phase2_manifest": {}},
            )
            invalidated.append("world_deltas")
        elif norm_kind == "shots" and record_id:
            if record_id in ordered_scene_ids:
                idx = ordered_scene_ids.index(record_id)
                for downstream_sid in ordered_scene_ids[idx + 1 :]:
                    if self.workspace.delete_record("shots", downstream_sid):
                        invalidated.append(f"shots/{downstream_sid}")
            self._write_record_with_occ_retry(
                "world_deltas",
                {"shot_bindings": [], "state_variants": {}, "surviving_world_deltas": {}, "phase2_manifest": {}},
            )
            invalidated.append("world_deltas")
        elif norm_kind == "entities":
            changed_eids: Set[str] = set()
            for bucket in ("subjects", "settings", "assets"):
                old_b = (prev_entities_doc or {}).get(bucket) if isinstance((prev_entities_doc or {}).get(bucket), Mapping) else {}
                new_b = committed.get(bucket) if isinstance(committed.get(bucket), Mapping) else {}
                for eid in set(old_b.keys()) | set(new_b.keys()):
                    if old_b.get(eid) != new_b.get(eid):
                        changed_eids.add(str(eid))
            for eid in sorted(changed_eids):
                if self.workspace.delete_record("visual_briefs", eid):
                    invalidated.append(f"visual_briefs/{eid}")
            if changed_eids:
                for sid, shdoc in self.workspace._iter_collection_docs("shots"):
                    referenced: Set[str] = set()
                    for sh in shdoc.get("shots") or ():
                        if not isinstance(sh, Mapping):
                            continue
                        referenced.update(str(v) for v in (sh.get("visible_asset_ids") or ()))
                        for dt in sh.get("dialogue") or ():
                            if isinstance(dt, Mapping) and dt.get("speaker_id"):
                                referenced.add(str(dt["speaker_id"]))
                        for wd in sh.get("world_deltas") or ():
                            if isinstance(wd, Mapping) and wd.get("entity_id"):
                                referenced.add(str(wd["entity_id"]))
                    if referenced & changed_eids:
                        if self.workspace.delete_record("shots", sid):
                            invalidated.append(f"shots/{sid}")
            self._write_record_with_occ_retry(
                "world_deltas",
                {"shot_bindings": [], "state_variants": {}, "surviving_world_deltas": {}, "phase2_manifest": {}},
            )
            invalidated.append("world_deltas")

        self._emit_event(
            "operator_edit",
            {
                "kind": norm_kind,
                "record_id": record_id,
                "version": committed["version"],
                "invalidated": invalidated,
            },
        )
        return {
            "ok": True,
            "edited": {
                "kind": norm_kind,
                "record_id": record_id,
                "version": committed["version"],
            },
            "record": committed,
            "invalidated": invalidated,
        }

    def cancel(self, reason: str = "operator_cancelled") -> Dict[str, Any]:
        """
        Trips `CancellationToken` (aborting HTTP sockets & killing Lane 2 POSIX process groups cleanly),
        waits <= 5.0 s for active worker futures to drain, preserves all committed checkpoints on disk,
        and marks `chapter.json` `status = "cancelled"`.
        """
        with self._state_lock:
            self._cancelled = True
            pending_futs = list(self._active_futures)

        if self.cancel_token is not None and callable(getattr(self.cancel_token, "cancel", None)):
            self.cancel_token.cancel(reason)

        if pending_futs:
            wait(pending_futs, timeout=5.0)

        try:
            self._update_record_with_occ_retry("chapter", lambda d: {**d, "status": "cancelled", "cancel_reason": str(reason)})
        except DirectorToolError:
            pass

        if self.gcs_mirror is not None:
            self.gcs_mirror.flush(timeout_sec=3.0)

        self._emit_event("cancelled", {"reason": str(reason)})
        return {
            "ok": True,
            "status": "cancelled",
            "reason": str(reason),
            "committed_inventory": self.workspace.list_inventory()["inventory"],
        }

    def _effective_env(self, env: Optional[Mapping[str, str]] = None) -> Optional[Dict[str, str]]:
        if env is not None:
            return dict(env)
        llm_env = self.llm_kwargs.get("env")
        if isinstance(llm_env, Mapping):
            return dict(llm_env)
        return None

    def build_director_gpu_lock_hooks(
        self,
        *,
        gcs: Optional[Any] = None,
        env: Optional[Mapping[str, str]] = None,
        config: Optional[Mapping[str, Any]] = None,
        launch_mode: str = "autorun",
        health_probe_fn: Optional[Callable[..., Any]] = None,
    ) -> Any:
        return build_director_gpu_lock_hooks(
            gcs=gcs,
            env=self._effective_env(env),
            config=config,
            channel_id=self.channel_id,
            chapter_id=self.chapter_id,
            launch_mode=launch_mode,
            health_probe_fn=health_probe_fn,
        )

    def handoff_phase1_to_phase2(
        self,
        *,
        endpoint_url: Optional[str] = None,
        bearer_token: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None,
        shutdown_fn: Optional[Callable[..., Any]] = None,
        health_probe_fn: Optional[Callable[..., Any]] = None,
        health_unreachable_timeout_sec: float = 15.0,
        poll_interval_sec: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Verifies Phase 1 reached `phase1_complete`, cleanly shuts down any active Phase 1
        Colab vLLM runtime (`POST /v1/internal/shutdown` `unassign_runtime=True` -> verify
        `/health` unreachable `<= 15 s` -> `mark_endpoint_forced_offline()` -> release Plane 4),
        and confirms Plane 3 is clear before Phase 2 starts.
        """
        from platodoom import leases as leases_mod

        chapter_doc = self.workspace.read_record("chapter")
        ch_status = str(chapter_doc.get("status") or "").strip().lower()
        if ch_status not in ("phase1_complete", "phase2_complete", "phase3_compiled"):
            raise DirectorRoomError(
                "PHASE1_NOT_COMPLETE",
                f"Cannot hand off to Phase 2 while chapter status is '{ch_status or 'unknown'}' (expected 'phase1_complete').",
                status_code=409,
                details={"chapter_id": self.chapter_id, "status": ch_status},
            )

        eff_env = self._effective_env(env)
        eff_ep = endpoint_url
        eff_tok = bearer_token
        if not eff_ep and self._resolved_provider is not None:
            preset = str(getattr(self._resolved_provider, "preset_id", "") or "").strip().lower()
            prov_id = str(getattr(self._resolved_provider, "provider_id", "") or "").strip().lower()
            if preset == "colab_supervisor" or prov_id == "colab_supervisor":
                eff_ep = str(getattr(self._resolved_provider, "base_url", "") or "").strip() or None
                if not eff_tok:
                    eff_tok = str(getattr(self._resolved_provider, "api_key", "") or "").strip() or None

        shutdown_report = shutdown_phase1_colab_vllm_if_active(
            endpoint_url=eff_ep,
            bearer_token=eff_tok,
            actor_session_slug=f"director_phase1_{self.chapter_id}",
            env=eff_env,
            check_all_vllm_leases=True,
            health_unreachable_timeout_sec=health_unreachable_timeout_sec,
            poll_interval_sec=poll_interval_sec,
            shutdown_fn=shutdown_fn,
            health_probe_fn=health_probe_fn,
        )

        probe = leases_mod.probe_colab_gpu_planes(
            gcs=None,
            env=eff_env,
            health_probe_fn=health_probe_fn,
        )
        p3 = (probe.get("planes") or {}).get("plane3") or {}
        if bool(p3.get("busy")):
            raise DirectorRoomError(
                "PHASE1_VLLM_SHUTDOWN_FAILED",
                f"Plane 3 Colab vLLM endpoint is still busy after Phase 1 teardown: {p3.get('holder')}",
                status_code=409,
                details={"plane3": p3, "shutdown_report": shutdown_report},
            )

        report = {
            "ok": True,
            "channel_id": self.channel_id,
            "chapter_id": self.chapter_id,
            "shutdown_report": shutdown_report,
            "plane3_clear": True,
        }
        self._emit_event("phase1_to_phase2_handoff", report)
        return report

    def run_phase2_with_gpu_lock(
        self,
        *,
        gcs_store: Any,
        image_studio_store: Any,
        wait_for_job_fn: Callable[[str], Dict[str, Any]],
        shutdown_receipt_fn: Optional[Callable[[], str]] = None,
        compiler_kwargs: Optional[Mapping[str, Any]] = None,
        session_id: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None,
        config: Optional[Mapping[str, Any]] = None,
        health_probe_fn: Optional[Callable[..., Any]] = None,
        shutdown_fn: Optional[Callable[..., Any]] = None,
        endpoint_url: Optional[str] = None,
        bearer_token: Optional[str] = None,
        health_unreachable_timeout_sec: float = 15.0,
        poll_interval_sec: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Executes Phase 1 -> Phase 2 handoff (`handoff_phase1_to_phase2`) and runs
        `world_deltas.execute_phase2_subbatches()` bound to the 4-Plane 1-GPU Lock.
        """
        from platodoom.world_deltas import execute_phase2_subbatches

        handoff = self.handoff_phase1_to_phase2(
            endpoint_url=endpoint_url,
            bearer_token=bearer_token,
            env=env,
            shutdown_fn=shutdown_fn,
            health_probe_fn=health_probe_fn,
            health_unreachable_timeout_sec=health_unreachable_timeout_sec,
            poll_interval_sec=poll_interval_sec,
        )
        hooks = self.build_director_gpu_lock_hooks(
            gcs=gcs_store,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
        )
        p2_res = execute_phase2_subbatches(
            self.workspace,
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            wait_for_job_fn=wait_for_job_fn,
            gpu_lock_hooks=hooks,
            shutdown_receipt_fn=shutdown_receipt_fn,
            compiler_kwargs=compiler_kwargs,
            cancel_token=self.cancel_token,
            session_id=session_id,
        )
        return {
            **p2_res,
            "handoff": handoff,
        }

    def run_phase3_with_gpu_lock(
        self,
        *,
        gcs_store: Any,
        episode_id: Optional[str] = None,
        enqueue_fn: Optional[Callable[[Mapping[str, Any]], Dict[str, Any]]] = None,
        compiler_kwargs: Optional[Mapping[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        config: Optional[Mapping[str, Any]] = None,
        health_probe_fn: Optional[Callable[..., Any]] = None,
        commit_continuity: bool = True,
    ) -> Dict[str, Any]:
        """
        Runs Phase 3 stateless compilation + mandatory 100% GCS Asset Pre-Flight Lock
        (`MISSING_PREREQUISITE_IMAGES` boots 0 GPUs and acquires 0 locks) + 4-Plane
        1-GPU locked FIFO batch enqueue.
        """
        from platodoom.world_deltas import compile_chapter_episode

        hooks = self.build_director_gpu_lock_hooks(
            gcs=gcs_store,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
        )
        return compile_chapter_episode(
            self.workspace,
            gcs_store=gcs_store,
            episode_id=episode_id,
            director_repair_factory=lambda sid, shid: build_tier2_shot_director_repair_fn(
                self, scene_id=sid, shot_id=shid
            ),
            gpu_lock_hooks=hooks,
            compiler_kwargs=compiler_kwargs,
            cancel_token=self.cancel_token,
            enqueue_fn=enqueue_fn,
            commit_continuity=commit_continuity,
        )

    def run_sequential_chapter_pipeline(
        self,
        *,
        gcs_store: Any,
        image_studio_store: Any,
        wait_for_job_fn: Callable[[str], Dict[str, Any]],
        shutdown_receipt_fn: Callable[[], str],
        enqueue_fn: Optional[Callable[[Mapping[str, Any]], Dict[str, Any]]] = None,
        episode_id: Optional[str] = None,
        phase2_compiler_kwargs: Optional[Mapping[str, Any]] = None,
        phase3_compiler_kwargs: Optional[Mapping[str, Any]] = None,
        env: Optional[Mapping[str, str]] = None,
        config: Optional[Mapping[str, Any]] = None,
        shutdown_fn: Optional[Callable[..., Any]] = None,
        health_probe_fn: Optional[Callable[..., Any]] = None,
        endpoint_url: Optional[str] = None,
        bearer_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Executes strict sequential Phase 1 -> Phase 2 -> Phase 3 under 1-GPU exclusivity."""
        phase1_res: Optional[Dict[str, Any]] = None
        already_p1 = False
        try:
            cdoc = self.workspace.read_record("chapter")
            if str(cdoc.get("status") or "").strip().lower() in ("phase1_complete", "phase2_complete", "phase3_compiled"):
                already_p1 = True
        except DirectorToolError:
            already_p1 = False

        if not already_p1:
            phase1_res = self.run()

        phase2_res = self.run_phase2_with_gpu_lock(
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            wait_for_job_fn=wait_for_job_fn,
            shutdown_receipt_fn=shutdown_receipt_fn,
            compiler_kwargs=phase2_compiler_kwargs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
            shutdown_fn=shutdown_fn,
            endpoint_url=endpoint_url,
            bearer_token=bearer_token,
        )
        phase3_res = self.run_phase3_with_gpu_lock(
            gcs_store=gcs_store,
            episode_id=episode_id,
            enqueue_fn=enqueue_fn,
            compiler_kwargs=phase3_compiler_kwargs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
        )
        return {
            "ok": True,
            "channel_id": self.channel_id,
            "chapter_id": self.chapter_id,
            "phase1": phase1_res,
            "phase2": phase2_res,
            "phase3": phase3_res,
        }


# ---------------------------------------------------------------------------
# Phase 1 -> Phase 2 -> Phase 3 GPU Handoff Helpers (Lazy Imports Only)
# ---------------------------------------------------------------------------


def _default_post_vllm_shutdown(
    endpoint_url: str,
    *,
    bearer_token: Optional[str] = None,
    reason: str = "phase1_to_phase2_handoff",
    timeout_sec: float = 6.0,
) -> Dict[str, Any]:
    """Issues bounded `POST <origin>/v1/internal/shutdown` with `{"unassign_runtime": True}`."""
    import urllib.error
    import urllib.request
    from platodoom.leases import endpoint_url_to_origin

    origin = endpoint_url_to_origin(endpoint_url)
    shutdown_url = f"{origin}/v1/internal/shutdown"
    payload = json.dumps({"unassign_runtime": True, "reason": str(reason)}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
        "User-Agent": "platodoom-director-handoff/1.0",
    }
    if bearer_token and str(bearer_token).strip():
        headers["Authorization"] = f"Bearer {str(bearer_token).strip()}"

    req = urllib.request.Request(shutdown_url, data=payload, headers=headers, method="POST")
    eff_timeout = min(max(0.5, float(timeout_sec)), 6.0)
    try:
        with urllib.request.urlopen(req, timeout=eff_timeout) as resp:
            code = int(getattr(resp, "status", 200) or 200)
            raw = resp.read(32768).decode("utf-8", errors="replace")
        return {"ok": 200 <= code < 300, "http_status": code, "body": raw, "shutdown_url": shutdown_url}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "http_status": int(getattr(exc, "code", 0) or 0), "error": str(exc), "shutdown_url": shutdown_url}
    except Exception as exc:
        return {"ok": False, "http_status": 0, "error": str(exc), "shutdown_url": shutdown_url}


def shutdown_phase1_colab_vllm_if_active(
    *,
    endpoint_url: Optional[str] = None,
    bearer_token: Optional[str] = None,
    actor_session_slug: str = "director_phase1",
    env: Optional[Mapping[str, str]] = None,
    check_all_vllm_leases: bool = True,
    shutdown_timeout_sec: float = 6.0,
    health_unreachable_timeout_sec: float = 15.0,
    poll_interval_sec: float = 0.5,
    shutdown_fn: Optional[Callable[..., Any]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Phase 1 -> Phase 2 Colab vLLM teardown protocol (FS-050 §3.7.1, EC-20):
      1. Discovers explicit `endpoint_url` and/or all non-offline/non-rotated leases in
         `platodoom.leases.list_all_endpoint_leases(env=env)`.
      2. Issues authenticated `POST <origin>/v1/internal/shutdown` (`unassign_runtime=True`, `<= 6.0 s`).
      3. Polls `GET <origin>/health` (`<= 3.0 s`/probe) until unreachable within `<= 15.0 s`.
      4. If `/health` stays live (`200`/`401`/`403`/`switching`) past the deadline, fails fast
         with `DirectorRoomError("PHASE1_VLLM_SHUTDOWN_FAILED", status_code=409)` WITHOUT marking
         offline or clearing Plane 4 — strictly blocking Phase 2!
      5. Once unreachable is verified, calls `mark_endpoint_forced_offline()` and releases
         Plane 4 if currently held by `phase == "vllm_serving"` (`terminal_verified=True`).
    """
    from platodoom import leases as leases_mod

    targets: List[Tuple[str, Optional[str]]] = []
    seen_norm: Set[str] = set()

    if endpoint_url and str(endpoint_url).strip():
        norm_ep = leases_mod.normalize_lease_endpoint_url(str(endpoint_url))
        if norm_ep:
            seen_norm.add(norm_ep)
            tok = (
                str(bearer_token).strip()
                if (bearer_token and str(bearer_token).strip())
                else leases_mod._resolve_bearer_token_for_endpoint(norm_ep, env=env)
            )
            targets.append((norm_ep, tok))

    if check_all_vllm_leases:
        all_leases = leases_mod.list_all_endpoint_leases(env=env)
        for norm_ep, info in sorted(all_leases.items()):
            if norm_ep in seen_norm:
                continue
            st = str((info or {}).get("status") or "").strip().lower()
            if st in ("offline", "rotated"):
                continue
            seen_norm.add(norm_ep)
            tok = leases_mod._resolve_bearer_token_for_endpoint(norm_ep, env=env)
            targets.append((norm_ep, tok))

    if not targets:
        return {"ok": True, "shutdown_attempted": False, "endpoints_shutdown": [], "plane4_released": False}

    eff_shutdown_fn = shutdown_fn or _default_post_vllm_shutdown
    eff_health_fn = health_probe_fn or leases_mod._probe_vllm_endpoint_health
    eff_poll = max(0.05, float(poll_interval_sec))
    eff_deadline_budget = max(0.1, float(health_unreachable_timeout_sec))

    endpoints_shutdown: List[Dict[str, Any]] = []
    for norm_ep, tok in targets:
        try:
            sd_res = eff_shutdown_fn(
                norm_ep,
                bearer_token=tok,
                reason="phase1_to_phase2_handoff",
                timeout_sec=min(max(0.5, float(shutdown_timeout_sec)), 6.0),
            )
        except TypeError:
            sd_res = eff_shutdown_fn(norm_ep)

        deadline = time.monotonic() + eff_deadline_budget
        last_probe: Dict[str, Any] = {"live": True, "status": "unknown"}
        while True:
            last_probe = leases_mod._invoke_health_probe_fn(
                eff_health_fn,
                norm_ep,
                bearer_token=tok,
                timeout_sec=min(leases_mod.PLANE3_HEALTH_TIMEOUT_SEC, max(0.2, deadline - time.monotonic())),
            )
            if not bool(last_probe.get("live")):
                break
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                raise DirectorRoomError(
                    "PHASE1_VLLM_SHUTDOWN_FAILED",
                    (
                        f"Phase 1 Colab vLLM endpoint '{norm_ep}' remained live "
                        f"(HTTP {last_probe.get('http_status')}, status={last_probe.get('status')}) "
                        f"{eff_deadline_budget:.1f}s after POST /v1/internal/shutdown. "
                        "Refusing to start Phase 2 while Phase 1 GPU is still active."
                    ),
                    status_code=409,
                    details={
                        "endpoint_url": norm_ep,
                        "shutdown_response": sd_res,
                        "last_health_probe": last_probe,
                    },
                )
            time.sleep(min(eff_poll, rem))

        offline_res = leases_mod.mark_endpoint_forced_offline(
            norm_ep,
            actor_session_slug=actor_session_slug,
            reason="Phase 1 -> Phase 2 handoff verified /health unreachable after /v1/internal/shutdown",
            env=env,
        )
        endpoints_shutdown.append(
            {
                "endpoint_url": norm_ep,
                "shutdown_response": sd_res,
                "last_health_probe": last_probe,
                "offline_result": offline_res,
            }
        )

    plane4_released = False
    cur_lock = leases_mod.inspect_colab_gpu_lock(env=env)
    if isinstance(cur_lock, Mapping) and str(cur_lock.get("phase") or "").strip().lower() == "vllm_serving":
        rel = leases_mod.release_colab_gpu_lock(
            str(cur_lock.get("session_id") or ""),
            terminal_verified=True,
            reason="phase1_vllm_shutdown_verified",
            env=env,
        )
        plane4_released = bool(rel.get("released"))

    return {
        "ok": True,
        "shutdown_attempted": True,
        "endpoints_shutdown": endpoints_shutdown,
        "plane4_released": plane4_released,
    }


def build_director_gpu_lock_hooks(
    *,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    channel_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    launch_mode: str = "autorun",
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Any:
    """Delegates to `platodoom.leases.build_colab_gpu_lock_hooks()` for Director Room Phases 2–3."""
    from platodoom.leases import build_colab_gpu_lock_hooks

    return build_colab_gpu_lock_hooks(
        gcs=gcs,
        env=env,
        config=config,
        owner_entrypoint="director_room",
        launch_mode=launch_mode,
        channel_id=channel_id,
        target_id=chapter_id,
        health_probe_fn=health_probe_fn,
    )


# ---------------------------------------------------------------------------
# Phase 3 Tier 2 `04_shot_director` Repair Callback Factory
# ---------------------------------------------------------------------------


def build_tier2_shot_director_repair_fn(
    room: DirectorProductionRoom,
    *,
    scene_id: str,
    shot_id: str,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """
    Returns the exact `director_repair_fn(ticket)` callback consumed by
    `episode_compiler.compile_director_clip()` (FS-050 §3.5, EC-16):
      - Translates the structured `DirectorRepairTicket` into a targeted `<REVISION_NOTE>`.
      - Runs one bounded single-scene `04_shot_director` repair turn (preserving OCC).
      - Replays `world_deltas.replay_chapter_world_deltas()` and commits updated `world_deltas.json`.
      - Returns the patched clip-spec dict expected by `compile_director_clip()`.
    """

    def _repair_fn(ticket: Dict[str, Any]) -> Dict[str, Any]:
        if room._resolved_provider is None:
            room._preflight_and_compute_worker_cap()
        if not room._scene_boundaries:
            try:
                cdoc = room.workspace.read_record("chapter")
                room._scene_boundaries = list(cdoc.get("scene_boundaries") or [])
            except DirectorToolError:
                pass
        if not room._continuity_doc:
            room._continuity_doc = room.workspace.load_channel_continuity()

        err_code = str(ticket.get("error_code") or "VALIDATION_ERROR")
        err_msg = str(ticket.get("error_message") or "")
        hop = int(ticket.get("hop") or 1)
        max_hops = int(ticket.get("max_hops") or 2)
        details_json = json.dumps(ticket.get("details") or {}, ensure_ascii=False)

        revision_note = (
            f"PHASE 3 TIER 2 CLIP VALIDATION REPAIR (hop {hop}/{max_hops}) for shot '{shot_id}' in scene '{scene_id}':\n"
            f"- Error Code: {err_code}\n"
            f"- Diagnostic: {err_msg}\n"
            f"- Details: {details_json}\n"
            "Fix this exact upstream shot defect in place while keeping all valid shots, scene_id, "
            "and verbatim spoken wording intact."
        )

        room._run_shot_director_scene(scene_id, revision_note=revision_note)

        entities_doc = room.workspace.read_record("entities")
        continuity_doc = room.workspace.load_channel_continuity()
        ordered_scene_ids = [b["scene_id"] for b in room._scene_boundaries] or sorted(
            k for k, _ in room.workspace._iter_collection_docs("shots")
        )
        ordered_shots: List[Dict[str, Any]] = []
        for sid in ordered_scene_ids:
            try:
                ordered_shots.append(room.workspace.read_record("shots", sid))
            except DirectorToolError:
                continue

        replay = replay_chapter_world_deltas(
            entities_doc=entities_doc,
            ordered_scene_shots=ordered_shots,
            initial_active_deltas=continuity_doc.get("surviving_world_deltas") or {},
        )
        room._write_record_with_occ_retry(
            "world_deltas",
            {
                "shot_bindings": replay["shot_bindings"],
                "state_variants": replay["state_variants"],
                "surviving_world_deltas": replay["surviving_world_deltas"],
                "phase2_manifest": (room.workspace.read_record("world_deltas").get("phase2_manifest") or {}),
            },
        )

        # Locate repaired shot and matching binding
        repaired_shot: Optional[Dict[str, Any]] = None
        scene_shot_doc = room.workspace.read_record("shots", scene_id)
        for sh in scene_shot_doc.get("shots") or ():
            if isinstance(sh, Mapping) and str(sh.get("shot_id") or "") == shot_id:
                repaired_shot = dict(sh)
                break
        if repaired_shot is None and (scene_shot_doc.get("shots") or []):
            repaired_shot = dict(scene_shot_doc["shots"][0])
        if repaired_shot is None:
            raise DirectorRoomError("REPAIR_TARGET_MISSING", f"Repaired shot '{shot_id}' not found in '{scene_id}'.", status_code=422)

        binding = next(
            (b for b in replay["shot_bindings"] if b["scene_id"] == scene_id and b["shot_id"] == repaired_shot["shot_id"]),
            None,
        )
        if binding is None:
            raise DirectorRoomError("REPAIR_TARGET_MISSING", f"Replayed binding for '{shot_id}' not found.", status_code=422)

        entity_map: Dict[str, Dict[str, Any]] = {}
        for bucket in ("subjects", "settings", "assets"):
            for eid, rec in (entities_doc.get(bucket) or {}).items():
                if isinstance(rec, Mapping):
                    entity_map[str(eid)] = dict(rec)

        vis_refs = [
            {
                "id": str(br.get("object_path") or br.get("ref_id") or ""),
                "ref_id": str(br.get("ref_id") or ""),
                "entity_id": str(br.get("entity_id") or ""),
                "name": str(br.get("display_name") or br.get("entity_id") or ""),
                "kind": str(br.get("kind") or "person"),
                "frame_role": "reference",
                "object_path": str(br.get("object_path") or ""),
                "gcs_uri": br.get("gcs_uri"),
                "generation": br.get("generation"),
                "provenance": str(br.get("provenance") or "raw_photo"),
                "style_label": str(br.get("style_label") or ""),
                "state_hash": br.get("state_hash"),
                "active_deltas": copy.deepcopy(br.get("active_deltas") or {}),
            }
            for br in (binding.get("bound_references") or ())
        ]
        vis_eids = {str(r["entity_id"]) for r in vis_refs if r.get("entity_id")}

        dialogue_turns: List[Dict[str, Any]] = []
        speakers_map: Dict[str, Dict[str, Any]] = {}
        for turn in repaired_shot.get("dialogue") or ():
            if not isinstance(turn, Mapping):
                continue
            spk_id = str(turn.get("speaker_id") or "").strip()
            st = str(turn.get("speech_type") or "on_screen_speech").strip().lower()
            txt = str(turn.get("text") or "").strip()
            deliv = str(turn.get("delivery") or "").strip()
            ent = entity_map.get(spk_id) or {}
            vp = ent.get("voice_profile")
            dialogue_turns.append(
                {
                    "speaker_id": spk_id,
                    "speech_type": st,
                    "text": txt,
                    "delivery": deliv,
                    "language": str((vp or {}).get("language") or "English"),
                }
            )
            if spk_id and spk_id not in speakers_map:
                speakers_map[spk_id] = {
                    "entity_id": spk_id,
                    "appears_visually": ent.get("appears_visually", True) is not False,
                    "on_screen": bool(st == "on_screen_speech" and spk_id in vis_eids),
                    "voice_profile": copy.deepcopy(vp) if isinstance(vp, Mapping) else None,
                    "delivery": deliv,
                }

        return {
            "visual_references": vis_refs,
            "framing": str(repaired_shot.get("framing") or ""),
            "motion": str(repaired_shot.get("motion") or ""),
            "sound": str(repaired_shot.get("sound") or ""),
            "dialogue_turns": dialogue_turns,
            "speakers": list(speakers_map.values()),
            "already_visible_on_ref": list(binding.get("already_visible_on_ref") or ()),
            "occurs_in_this_shot": list(binding.get("occurs_in_this_shot") or ()),
            "num_frames": int(repaired_shot.get("num_frames") or 243),
        }

    return _repair_fn
