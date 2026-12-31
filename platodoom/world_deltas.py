"""
Open Base-Anchored World-Delta Engine, Phase 2 Sub-Batch Reconciler & Phase 3 Asset Pre-Flight Lock
(`platodoom/world_deltas.py`).

Layer 1 module for FS-050 Part 3 (§3.3.2, §3.3.3, §3.7.2, B-05, EC-11..EC-13, EC-16, EC-21):
  - Top-level imports strictly pure stdlib + `platodoom.director_tools` (cold import <= 25 ms).
  - Open entity-scoped lowercase `snake_case` `delta_key` (`^[a-z][a-z0-9_]{1,47}$`) `SET`/`REPLACE`/`CLEAR`
    chronological state machine across humanoid and non-humanoid subjects, settings, and assets.
  - Content-addressed SHA-256 deduplication (`refs/state_variants/<entity_id>/<state_hash>.png`),
    immutable `v0_base` / explicit `v1_act_base` anchor law (never chaining `v1 -> v2 -> v3`;
    full `CLEAR` to `{}` reverts to base anchor with `0` GPU renders).
  - Phase 2 Sub-Batch 1 (`v0_base` / `v1_act_base` T2I) -> Sub-Batch 2 (Base-Anchored World-Delta Edits),
    warm operator selective re-roll & dependent variant cascade, `WORKER_LOST` live GCS object-existence
    reconciler (`0` duplicate GPU renders, completing unpromoted `out_01.png` via `rewriteTo`),
    mandatory dual stylized `provenance` + `style_label` enforcement (`MISSING_STYLE_LABEL`),
    and clean Phase 2 GPU shutdown verification (`PHASE2_GPU_RELEASE_UNVERIFIED`).
  - Pluggable `GPULockHooks` protocol for Part 4's Cross-Process 4-Plane 1-GPU Exclusivity Lock.
  - Phase 3 stateless `compile_chapter_episode()` + Mandatory 100% GCS Asset Pre-Flight Lock
    (`verify_phase3_episode_assets_locked()` raising `FilmsError("MISSING_PREREQUISITE_IMAGES")`
    with `0` GPUs booted on any missing/0-byte/invalid-prefix ref) + `channel_continuity.json` commit.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.director_tools import (
    ChapterWorkspace,
    DirectorToolError,
    scrub_director_secrets,
)

DELTA_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
ENTITY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")
STATE_HASH_RE = re.compile(r"^[0-9a-f]{8,64}$")

VALID_DELTA_OPERATIONS: Tuple[str, ...] = ("SET", "REPLACE", "CLEAR")
MAX_EDIT_REFERENCE_IMAGES = 10
STATE_HASH_HEX_LEN = 32

IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")

_CANONICAL_CHANNEL_SET_PATH_RE = re.compile(r"^channels/([a-z0-9][a-z0-9_-]{1,39})/sets/[^/\x00]+$")
_CANONICAL_STATE_VARIANT_PATH_RE = re.compile(r"^refs/state_variants/([a-z0-9][a-z0-9_-]{0,79})/([0-9a-f]{8,64})\.png$")

_ASSET_KIND_TO_SUBFOLDER: Dict[str, str] = {
    "prop": "props",
    "props": "props",
    "weapon": "weapons",
    "weapons": "weapons",
    "vehicle": "vehicles",
    "vehicles": "vehicles",
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class WorldDeltaError(Exception):
    """Fail-fast domain error for World-Delta replay, Phase 2 reconciliation, and Phase 3 pre-flight."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.code = str(code or "WORLD_DELTA_ERROR").strip()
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


@dataclass
class GPULockHooks:
    """
    Pluggable 1-GPU exclusivity hook protocol bound by Part 4 (`films_colab.py` 4-Plane Lock).
    Part 3 invokes `verify_clear` / `acquire` strictly AFTER Phase 3's 100% GCS Asset Pre-Flight Lock
    passes (`0` GPUs booted on `MISSING_PREREQUISITE_IMAGES`).
    """

    verify_clear: Optional[Callable[[], Dict[str, Any]]] = None
    acquire: Optional[Callable[[str, Mapping[str, Any]], Dict[str, Any]]] = None
    release: Optional[Callable[[str, Mapping[str, Any]], None]] = None


def normalize_visual_state_text(text: str) -> str:
    """Unicode NFC normalize + strip + collapse internal whitespace to single ASCII spaces."""
    if not isinstance(text, str):
        return ""
    nfc = unicodedata.normalize("NFC", text).strip()
    return re.sub(r"\s+", " ", nfc)


def validate_world_delta_entry(
    entry: Mapping[str, Any],
    *,
    known_entity_ids: Optional[Set[str]] = None,
) -> Dict[str, str]:
    """
    Validates one `{entity_id, delta_key, operation, visual_state}` World-Delta entry fail-fast:
      - `entity_id` matches `ENTITY_ID_RE` (and belongs to `known_entity_ids` if provided)
      - `delta_key` matches open lowercase `snake_case` `DELTA_KEY_RE` (`^[a-z][a-z0-9_]{1,47}$`)
      - `operation` in `{"SET", "REPLACE", "CLEAR"}`
      - `visual_state` empty strictly on `CLEAR` (`WORLD_DELTA_CLEAR_NONEMPTY_STATE`),
        non-empty on `SET` / `REPLACE` (`WORLD_DELTA_EMPTY_STATE`).
    """
    if not isinstance(entry, Mapping):
        raise WorldDeltaError("INVALID_WORLD_DELTA", "World-delta entry must be a JSON object.", status_code=400)

    entity_id = str(entry.get("entity_id") or "").strip()
    if not entity_id or not ENTITY_ID_RE.fullmatch(entity_id):
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"Invalid world_delta entity_id '{entity_id}' (must match {ENTITY_ID_RE.pattern}).",
            status_code=400,
            details={"entity_id": entity_id},
        )
    if known_entity_ids is not None and entity_id not in known_entity_ids:
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"World-delta entity_id '{entity_id}' is not registered in entities.json.",
            status_code=400,
            details={"entity_id": entity_id},
        )

    delta_key = str(entry.get("delta_key") or "").strip()
    if not delta_key or not DELTA_KEY_RE.fullmatch(delta_key):
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"Invalid delta_key '{delta_key}' on '{entity_id}' (must match lowercase snake_case {DELTA_KEY_RE.pattern}).",
            status_code=400,
            details={"entity_id": entity_id, "delta_key": delta_key},
        )

    operation = str(entry.get("operation") or "").strip().upper()
    if operation not in VALID_DELTA_OPERATIONS:
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"Unsupported world_delta operation '{entry.get('operation')}' on '{entity_id}.{delta_key}'. Expected {VALID_DELTA_OPERATIONS}.",
            status_code=400,
            details={"entity_id": entity_id, "delta_key": delta_key, "operation": str(entry.get("operation") or "")},
        )

    raw_vs = entry.get("visual_state")
    if raw_vs is None:
        norm_vs = ""
    elif isinstance(raw_vs, str):
        norm_vs = normalize_visual_state_text(raw_vs)
    else:
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"visual_state on '{entity_id}.{delta_key}' must be a string.",
            status_code=400,
            details={"entity_id": entity_id, "delta_key": delta_key},
        )

    if operation == "CLEAR":
        if norm_vs != "":
            raise WorldDeltaError(
                "WORLD_DELTA_CLEAR_NONEMPTY_STATE",
                f"CLEAR operation on '{entity_id}.{delta_key}' requires empty visual_state \"\" (got '{norm_vs[:80]}').",
                status_code=400,
                details={"entity_id": entity_id, "delta_key": delta_key, "visual_state": norm_vs},
            )
    else:
        if not norm_vs:
            raise WorldDeltaError(
                "WORLD_DELTA_EMPTY_STATE",
                f"{operation} operation on '{entity_id}.{delta_key}' requires a non-empty observable visual_state.",
                status_code=400,
                details={"entity_id": entity_id, "delta_key": delta_key, "operation": operation},
            )

    return {
        "entity_id": entity_id,
        "delta_key": delta_key,
        "operation": operation,
        "visual_state": norm_vs,
    }


def extract_equipped_asset_ids(
    active_deltas: Mapping[str, str],
    *,
    canonical_asset_ids: Set[str],
) -> List[str]:
    """
    Deterministically extracts sorted unique locked `asset` `entity_id`s cited via token-boundary
    matching inside active `visual_state` strings. Enforces `1 + len(equipped) <= MAX_EDIT_REFERENCE_IMAGES` (10),
    failing fast with `TOO_MANY_REFERENCE_IMAGES`.
    """
    found: Set[str] = set()
    if canonical_asset_ids and active_deltas:
        combined = "\n".join(str(v or "") for v in active_deltas.values())
        for aid in sorted(canonical_asset_ids):
            if not aid:
                continue
            pat = re.compile(rf"(?<![a-z0-9_-]){re.escape(aid)}(?![a-z0-9_-])")
            if pat.search(combined):
                found.add(aid)

    ordered = sorted(found)
    if 1 + len(ordered) > MAX_EDIT_REFERENCE_IMAGES:
        raise WorldDeltaError(
            "TOO_MANY_REFERENCE_IMAGES",
            (
                f"Base-Anchored World-Delta edit requires 1 anchor + {len(ordered)} equipped assets "
                f"= {1 + len(ordered)} images, exceeding Qwen-Image-2.1 ceiling of {MAX_EDIT_REFERENCE_IMAGES}."
            ),
            status_code=400,
            details={
                "total_edit_refs": 1 + len(ordered),
                "max_edit_refs": MAX_EDIT_REFERENCE_IMAGES,
                "equipped_asset_ids": ordered,
            },
        )
    return ordered


def compute_state_hash(
    *,
    anchor_ref_id: str,
    anchor_generation: Optional[str],
    active_deltas: Mapping[str, str],
    equipped_assets: Sequence[Tuple[str, Optional[str]]] = (),
) -> str:
    """
    Computes canonical content-addressed 32-char lowercase SHA-256 hex digest over:
      (anchor_ref_id + live generation,
       sorted (delta_key, normalized visual_state),
       sorted (equipped_asset_ref_id + live generation)).
    """
    clean_anchor = str(anchor_ref_id or "").strip()
    if not clean_anchor:
        raise WorldDeltaError("INVALID_ANCHOR_REF", "anchor_ref_id is required to compute state_hash.", status_code=400)

    payload = {
        "anchor_ref_id": clean_anchor,
        "anchor_generation": str(anchor_generation or "").strip() or "unmaterialized",
        "active_deltas": sorted(
            (str(k).strip(), normalize_visual_state_text(str(v)))
            for k, v in (active_deltas or {}).items()
            if str(k).strip()
        ),
        "equipped_assets": sorted(
            (str(rid).strip(), str(gen or "").strip() or "unmaterialized")
            for rid, gen in (equipped_assets or ())
            if str(rid).strip()
        ),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:STATE_HASH_HEX_LEN]


def make_state_variant_object_path(entity_id: str, state_hash: str) -> str:
    clean_eid = str(entity_id or "").strip()
    clean_hash = str(state_hash or "").strip().lower()
    if not ENTITY_ID_RE.fullmatch(clean_eid):
        raise WorldDeltaError("INVALID_ENTITY_ID", f"Invalid entity_id '{entity_id}'.", status_code=400)
    if not STATE_HASH_RE.fullmatch(clean_hash):
        raise WorldDeltaError("INVALID_STATE_HASH", f"Invalid state_hash '{state_hash}'.", status_code=400)
    return f"refs/state_variants/{clean_eid}/{clean_hash}.png"


def make_state_variant_ref_id(entity_id: str, state_hash: str) -> str:
    clean_eid = str(entity_id or "").strip()
    clean_hash = str(state_hash or "").strip().lower()
    if not ENTITY_ID_RE.fullmatch(clean_eid):
        raise WorldDeltaError("INVALID_ENTITY_ID", f"Invalid entity_id '{entity_id}'.", status_code=400)
    if not STATE_HASH_RE.fullmatch(clean_hash):
        raise WorldDeltaError("INVALID_STATE_HASH", f"Invalid state_hash '{state_hash}'.", status_code=400)
    return f"ref:{clean_eid}:sv_{clean_hash}"


def _flatten_entities_doc(entities_doc: Mapping[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], Set[str]]:
    flat: Dict[str, Dict[str, Any]] = {}
    asset_ids: Set[str] = set()
    for bucket, default_kind, default_ref_kind in (
        ("subjects", "subject", "person"),
        ("settings", "setting", "set"),
        ("assets", "asset", "prop"),
    ):
        raw_map = entities_doc.get(bucket)
        if not isinstance(raw_map, Mapping):
            continue
        for eid, rec in raw_map.items():
            if not isinstance(rec, Mapping):
                continue
            clean_eid = str(rec.get("entity_id") or eid).strip()
            if not clean_eid:
                continue
            item = copy.deepcopy(dict(rec))
            item["entity_id"] = clean_eid
            item.setdefault("entity_kind", default_kind)
            if bucket == "assets":
                ak = str(item.get("asset_kind") or item.get("ref_kind") or "prop").strip().lower()
                if ak not in ("prop", "weapon", "vehicle"):
                    ak = "prop"
                item["asset_kind"] = ak
                item.setdefault("ref_kind", ak)
                asset_ids.add(clean_eid)
            else:
                item.setdefault("ref_kind", default_ref_kind)

            if not item.get("base_ref_id"):
                item["base_ref_id"] = f"ref:{clean_eid}:v0_base"
            if not item.get("base_object_path"):
                item["base_object_path"] = _default_base_object_path(item)
            if not item.get("active_anchor_ref_id"):
                item["active_anchor_ref_id"] = item["base_ref_id"]
            if not item.get("active_anchor_object_path"):
                item["active_anchor_object_path"] = item["base_object_path"]
            if "active_anchor_generation" not in item:
                item["active_anchor_generation"] = item.get("base_generation")
            flat[clean_eid] = item
    return flat, asset_ids


def _default_base_object_path(entity: Mapping[str, Any]) -> str:
    eid = str(entity.get("entity_id") or "").strip()
    kind = str(entity.get("entity_kind") or "subject").strip().lower()
    if kind == "subject":
        return f"refs/people/{eid}.png"
    if kind == "setting":
        return f"refs/scenes/{eid}.png"
    ak = str(entity.get("asset_kind") or entity.get("ref_kind") or "prop").strip().lower()
    sub = _ASSET_KIND_TO_SUBFOLDER.get(ak, "props")
    return f"refs/assets/{sub}/{eid}.png"


def _entity_category_and_subfolder(entity: Mapping[str, Any]) -> Tuple[str, Optional[str]]:
    kind = str(entity.get("entity_kind") or "subject").strip().lower()
    if kind == "subject":
        return "people", None
    if kind == "setting":
        return "scenes", None
    ak = str(entity.get("asset_kind") or entity.get("ref_kind") or "prop").strip().lower()
    return "assets", _ASSET_KIND_TO_SUBFOLDER.get(ak, "props")


def promote_act_base(
    entities_doc: Dict[str, Any],
    *,
    entity_id: str,
    act_number: int,
    active_deltas_by_entity: Dict[str, Dict[str, str]],
    new_visual_brief: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Explicit Narrative Act Base Promotion (`v<N>_act_base`):
      - Mints immutable Act Base path `refs/{people,scenes,assets/<sub>}/<entity_id>_act<N>.png`
        and `ref_id = ref:<entity_id>:v<N>_act_base`.
      - Updates the entity's `active_anchor_ref_id` / `active_anchor_object_path` in `entities_doc`.
      - Resets `active_deltas_by_entity[entity_id] = {}` so subsequent World Deltas anchor cleanly
        to the new Act Base rather than chaining edits.
    """
    clean_eid = str(entity_id or "").strip()
    if not clean_eid or not ENTITY_ID_RE.fullmatch(clean_eid):
        raise WorldDeltaError("INVALID_ENTITY_ID", f"Invalid entity_id '{entity_id}' for Act Base promotion.", status_code=400)
    if isinstance(act_number, bool) or not isinstance(act_number, int) or act_number < 1:
        raise WorldDeltaError("INVALID_ACT_NUMBER", f"act_number must be an integer >= 1 (got {act_number!r}).", status_code=400)

    target_rec: Optional[Dict[str, Any]] = None
    target_bucket: Optional[str] = None
    for bucket in ("subjects", "settings", "assets"):
        group = entities_doc.get(bucket)
        if isinstance(group, dict) and clean_eid in group and isinstance(group[clean_eid], dict):
            target_rec = group[clean_eid]
            target_bucket = bucket
            break
    if target_rec is None or target_bucket is None:
        raise WorldDeltaError(
            "INVALID_WORLD_DELTA",
            f"Cannot promote Act Base for unknown entity_id '{clean_eid}'.",
            status_code=404,
            details={"entity_id": clean_eid},
        )

    cat, sub = _entity_category_and_subfolder(target_rec)
    filename = f"{clean_eid}_act{act_number}.png"
    if cat == "assets":
        assert sub is not None
        obj_path = f"refs/assets/{sub}/{filename}"
    else:
        obj_path = f"refs/{cat}/{filename}"

    act_ref_id = f"ref:{clean_eid}:v{act_number}_act_base"
    target_rec["active_anchor_ref_id"] = act_ref_id
    target_rec["active_anchor_object_path"] = obj_path
    target_rec["active_anchor_generation"] = None
    history = target_rec.setdefault("act_bases", [])
    if isinstance(history, list):
        history.append(
            {
                "act_number": act_number,
                "ref_id": act_ref_id,
                "object_path": obj_path,
                "promoted_at": _utc_now_iso(),
            }
        )

    active_deltas_by_entity[clean_eid] = {}

    return {
        "target_type": "act_base",
        "entity_id": clean_eid,
        "entity_kind": str(target_rec.get("entity_kind") or ("subject" if target_bucket == "subjects" else "setting" if target_bucket == "settings" else "asset")),
        "ref_kind": str(target_rec.get("ref_kind") or ("person" if target_bucket == "subjects" else "set" if target_bucket == "settings" else target_rec.get("asset_kind") or "prop")),
        "asset_kind": target_rec.get("asset_kind"),
        "act_number": act_number,
        "ref_id": act_ref_id,
        "category": cat,
        "asset_subfolder": sub,
        "filename": filename,
        "destination_object_path": obj_path,
        "visual_brief": str(new_visual_brief or "").strip(),
    }


def _normalize_initial_deltas(
    initial_active_deltas: Optional[Mapping[str, Mapping[str, Any]]],
    known_entity_ids: Set[str],
) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    if not isinstance(initial_active_deltas, Mapping):
        return out
    for raw_eid, delta_map in initial_active_deltas.items():
        eid = str(raw_eid or "").strip()
        if not eid or not isinstance(delta_map, Mapping):
            continue
        if known_entity_ids and eid not in known_entity_ids:
            continue
        clean_map: Dict[str, str] = {}
        for dk, dv in delta_map.items():
            key = str(dk or "").strip()
            if not key or not DELTA_KEY_RE.fullmatch(key):
                raise WorldDeltaError(
                    "INVALID_WORLD_DELTA",
                    f"Invalid inherited delta_key '{dk}' on '{eid}'.",
                    status_code=400,
                )
            if isinstance(dv, Mapping):
                vs = normalize_visual_state_text(str(dv.get("visual_state") or ""))
            else:
                vs = normalize_visual_state_text(str(dv or ""))
            if vs:
                clean_map[key] = vs
        if clean_map:
            out[eid] = clean_map
    return out


def _flatten_ordered_shots(ordered_scene_shots: Sequence[Mapping[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    flat: List[Tuple[str, Dict[str, Any]]] = []
    for item in ordered_scene_shots or ():
        if not isinstance(item, Mapping):
            continue
        if "shots" in item and isinstance(item["shots"], list):
            scene_id = str(item.get("scene_id") or "").strip()
            for sh in item["shots"]:
                if isinstance(sh, Mapping):
                    flat.append((scene_id or str(sh.get("scene_id") or ""), copy.deepcopy(dict(sh))))
        else:
            scene_id = str(item.get("scene_id") or "").strip()
            flat.append((scene_id, copy.deepcopy(dict(item))))
    return flat


def _entity_anchor_info(ent: Mapping[str, Any]) -> Tuple[str, str, Optional[str]]:
    ref_id = str(ent.get("active_anchor_ref_id") or ent.get("base_ref_id") or "").strip()
    obj_path = str(ent.get("active_anchor_object_path") or ent.get("base_object_path") or "").strip()
    gen = ent.get("active_anchor_generation")
    if gen is None:
        gen = ent.get("base_generation")
    gen_str = str(gen).strip() if gen is not None and str(gen).strip() else None
    return ref_id, obj_path, gen_str


def _build_edit_prompt_for_variant(
    entity: Mapping[str, Any],
    active_deltas: Mapping[str, str],
    equipped_asset_ids: Sequence[str],
    entity_map: Mapping[str, Mapping[str, Any]],
) -> str:
    """
    Constructs a concise base-anchored Qwen-Image-2.1 edit directive from immutable anchor + active deltas:
      - 1-ref edit (`len(equipped_asset_ids) == 0`): imperative opener, ZERO `<image1>` tag in prose.
      - Multi-ref edit (`len(equipped_asset_ids) >= 1`): explicitly references `<image1>` as the anchor
        and `<image2>..<imageK>` for each equipped canonical asset.
    """
    delta_clauses = [f"{k.replace('_', ' ')}: {v}" for k, v in sorted(active_deltas.items())]
    delta_summary = "; ".join(delta_clauses)
    if not equipped_asset_ids:
        return (
            f"Update the subject to exhibit the following persistent visual states directly on the base image: "
            f"{delta_summary}. Preserve exact identity, facial structure, proportions, neutral frontal pose, "
            "all untouched features, lighting, and studio backdrop."
        )
    slot_refs = []
    for idx, aid in enumerate(equipped_asset_ids, start=2):
        adisp = str((entity_map.get(aid) or {}).get("display_name") or aid)
        slot_refs.append(f"<image{idx}> ({adisp}, entity {aid})")
    slot_desc = ", ".join(slot_refs)
    return (
        f"Edit <image1> to incorporate {slot_desc} and apply these persistent visual states simultaneously: "
        f"{delta_summary}. Preserve exact identity, proportions, neutral pose, untouched features, lighting, "
        "and studio backdrop of <image1>."
    )


def replay_chapter_world_deltas(
    *,
    entities_doc: Mapping[str, Any],
    ordered_scene_shots: Sequence[Mapping[str, Any]],
    initial_active_deltas: Optional[Mapping[str, Mapping[str, Any]]] = None,
    act_promotions: Sequence[Mapping[str, Any]] = (),
) -> Dict[str, Any]:
    """
    Chronological deterministic World-Delta state machine (FS-050 §3.3.2, EC-11):
      - Seeds active deltas from `initial_active_deltas` (Chapter K surviving state).
      - Enforces `SET` (new key), `REPLACE` (active key), `CLEAR` (active key, empty `visual_state`).
      - Clearing last key (`{}`) reverts to immutable `v0_base` / `v1_act_base` with `0` GPU renders.
      - Deduplicates identical cumulative states via SHA-256 `state_hash` to one shared
        `refs/state_variants/<entity_id>/<state_hash>.png`.
      - Transition shot binds entering-state `ref_id` + `occurs_in_this_shot`; downstream shots
        bind strictly the single active variant `ref_id` + `already_visible_on_ref` (rejecting
        simultaneous base + variant with `SIMULTANEOUS_BASE_AND_VARIANT_REF` and `> 10` edit refs
        with `TOO_MANY_REFERENCE_IMAGES`).
    """
    working_entities_doc = copy.deepcopy(dict(entities_doc or {}))
    entity_map, canonical_asset_ids = _flatten_entities_doc(working_entities_doc)
    known_ids = set(entity_map.keys())
    active_deltas = _normalize_initial_deltas(initial_active_deltas, known_ids)

    # Index scheduled act promotions by before_shot_id / before_scene_id
    promo_by_shot: Dict[str, List[Mapping[str, Any]]] = {}
    promo_by_scene: Dict[str, List[Mapping[str, Any]]] = {}
    for p in act_promotions or ():
        if not isinstance(p, Mapping):
            continue
        if p.get("before_shot_id"):
            promo_by_shot.setdefault(str(p["before_shot_id"]), []).append(p)
        elif p.get("before_scene_id"):
            promo_by_scene.setdefault(str(p["before_scene_id"]), []).append(p)

    # Collect Sub-Batch 1 targets for brand-new visual entities
    subbatch_1_targets: List[Dict[str, Any]] = []
    for eid, ent in sorted(entity_map.items()):
        is_matched = bool(ent.get("matched_roster_id"))
        is_uploaded = bool(ent.get("user_uploaded"))
        appears_vis = ent.get("appears_visually", True) is not False
        if not is_matched and not is_uploaded and appears_vis:
            cat, sub = _entity_category_and_subfolder(ent)
            obj_path = str(ent.get("base_object_path") or _default_base_object_path(ent))
            subbatch_1_targets.append(
                {
                    "target_type": "v0_base",
                    "entity_id": eid,
                    "entity_kind": str(ent.get("entity_kind") or "subject"),
                    "ref_kind": str(ent.get("ref_kind") or "person"),
                    "asset_kind": ent.get("asset_kind"),
                    "ref_id": str(ent.get("base_ref_id") or f"ref:{eid}:v0_base"),
                    "category": cat,
                    "asset_subfolder": sub,
                    "filename": Path(obj_path).name,
                    "destination_object_path": obj_path,
                    "generation": ent.get("base_generation"),
                    "gcs_uri": ent.get("base_gcs_uri"),
                }
            )

    state_variants: Dict[str, Dict[str, Any]] = {}
    logical_to_variant_ref: Dict[str, str] = {}
    shot_bindings: List[Dict[str, Any]] = []
    seen_scenes: Set[str] = set()

    def _get_or_register_variant(eid: str, deltas_snapshot: Mapping[str, str]) -> Dict[str, Any]:
        ent = entity_map[eid]
        anchor_ref_id, anchor_obj_path, anchor_gen = _entity_anchor_info(ent)
        equipped_ids = extract_equipped_asset_ids(deltas_snapshot, canonical_asset_ids=canonical_asset_ids)
        equipped_tuples: List[Tuple[str, Optional[str]]] = []
        equipped_refs_detail: List[Dict[str, Any]] = []
        for aid in equipped_ids:
            a_ent = entity_map[aid]
            a_ref_id, a_obj_path, a_gen = _entity_anchor_info(a_ent)
            equipped_tuples.append((a_ref_id, a_gen))
            equipped_refs_detail.append(
                {
                    "entity_id": aid,
                    "ref_id": a_ref_id,
                    "object_path": a_obj_path,
                    "generation": a_gen,
                    "kind": str(a_ent.get("ref_kind") or a_ent.get("asset_kind") or "prop"),
                }
            )
        state_hash = compute_state_hash(
            anchor_ref_id=anchor_ref_id,
            anchor_generation=anchor_gen,
            active_deltas=deltas_snapshot,
            equipped_assets=equipped_tuples,
        )
        variant_ref_id = make_state_variant_ref_id(eid, state_hash)
        variant_obj_path = make_state_variant_object_path(eid, state_hash)
        logical_sig = json.dumps(
            {
                "entity_id": eid,
                "anchor_ref_id": anchor_ref_id,
                "deltas": sorted((k, normalize_visual_state_text(v)) for k, v in deltas_snapshot.items()),
                "equipped_asset_ids": equipped_ids,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        if variant_ref_id not in state_variants:
            state_variants[variant_ref_id] = {
                "variant_ref_id": variant_ref_id,
                "entity_id": eid,
                "entity_kind": str(ent.get("entity_kind") or "subject"),
                "ref_kind": str(ent.get("ref_kind") or "person"),
                "state_hash": state_hash,
                "destination_object_path": variant_obj_path,
                "anchor_ref_id": anchor_ref_id,
                "anchor_object_path": anchor_obj_path,
                "anchor_generation": anchor_gen,
                "active_deltas": {k: normalize_visual_state_text(v) for k, v in sorted(deltas_snapshot.items())},
                "equipped_asset_ids": list(equipped_ids),
                "equipped_asset_ref_ids": [r["ref_id"] for r in equipped_refs_detail],
                "equipped_asset_refs": equipped_refs_detail,
                "logical_state_key": logical_sig,
                "edit_prompt": _build_edit_prompt_for_variant(ent, deltas_snapshot, equipped_ids, entity_map),
                "reference_count": 1 + len(equipped_ids),
                "ratio_follow": "<image1>",
                "wh_ratio": "",
                "num_images_per_prompt": 1,
                "status": "pending",
                "job_id": None,
                "generation": None,
                "gcs_uri": None,
            }
            logical_to_variant_ref[logical_sig] = variant_ref_id
        return state_variants[variant_ref_id]

    flat_shots = _flatten_ordered_shots(ordered_scene_shots)
    for clip_index, (scene_id, shot) in enumerate(flat_shots, start=1):
        shot_id = str(shot.get("shot_id") or f"shot_{clip_index:03d}").strip()

        # Apply any scheduled Act Base promotions before this scene/shot
        if scene_id and scene_id not in seen_scenes:
            seen_scenes.add(scene_id)
            for p in promo_by_scene.get(scene_id, ()):
                act_target = promote_act_base(
                    working_entities_doc,
                    entity_id=str(p["entity_id"]),
                    act_number=int(p["act_number"]),
                    active_deltas_by_entity=active_deltas,
                    new_visual_brief=p.get("visual_brief"),
                )
                subbatch_1_targets.append(act_target)
                entity_map, canonical_asset_ids = _flatten_entities_doc(working_entities_doc)

        for p in promo_by_shot.get(shot_id, ()):
            act_target = promote_act_base(
                working_entities_doc,
                entity_id=str(p["entity_id"]),
                act_number=int(p["act_number"]),
                active_deltas_by_entity=active_deltas,
                new_visual_brief=p.get("visual_brief"),
            )
            subbatch_1_targets.append(act_target)
            entity_map, canonical_asset_ids = _flatten_entities_doc(working_entities_doc)

        # Reject explicit simultaneous base + variant attachment on a shot if caller supplied explicit refs
        explicit_refs = shot.get("visual_references") or shot.get("explicit_ref_ids") or ()
        if explicit_refs:
            seen_modes: Dict[str, Set[str]] = {}
            for er in explicit_refs:
                if isinstance(er, Mapping):
                    er_id = str(er.get("ref_id") or "")
                    er_path = str(er.get("object_path") or "")
                    er_eid = str(er.get("entity_id") or "")
                    if not er_eid and er_id.startswith("ref:"):
                        parts = er_id.split(":")
                        if len(parts) >= 3:
                            er_eid = parts[1]
                    is_var = bool(er.get("state_hash") or er_path.startswith("refs/state_variants/") or ":sv_" in er_id)
                else:
                    er_id = str(er or "")
                    er_eid = er_id.split(":")[1] if er_id.startswith("ref:") and len(er_id.split(":")) >= 3 else ""
                    is_var = ":sv_" in er_id or "refs/state_variants/" in er_id
                if er_eid:
                    modes = seen_modes.setdefault(er_eid, set())
                    modes.add("variant" if is_var else "base")
                    if "base" in modes and "variant" in modes:
                        raise WorldDeltaError(
                            "SIMULTANEOUS_BASE_AND_VARIANT_REF",
                            f"Shot '{shot_id}' simultaneously attaches base and state_variant references for '{er_eid}'.",
                            status_code=400,
                            details={"shot_id": shot_id, "entity_id": er_eid},
                        )

        visible_ids = [str(v).strip() for v in (shot.get("visible_asset_ids") or ()) if str(v or "").strip()]
        seen_vis: Set[str] = set()
        bound_refs: List[Dict[str, Any]] = []
        already_visible_on_ref: List[str] = []

        # 1) Bind strictly entering-state references for every visible entity in this shot
        for vis_id in visible_ids:
            if vis_id not in entity_map:
                raise WorldDeltaError(
                    "UNKNOWN_ENTITY_ID",
                    f"Shot '{shot_id}' references unknown visible_asset_id '{vis_id}'.",
                    status_code=400,
                    details={"scene_id": scene_id, "shot_id": shot_id, "entity_id": vis_id},
                )
            if vis_id in seen_vis:
                raise WorldDeltaError(
                    "DUPLICATE_CLIP_REF_ID",
                    f"Shot '{shot_id}' duplicates visible_asset_id '{vis_id}'.",
                    status_code=400,
                    details={"scene_id": scene_id, "shot_id": shot_id, "entity_id": vis_id},
                )
            seen_vis.add(vis_id)

            ent = entity_map[vis_id]
            cur_deltas = dict(active_deltas.get(vis_id) or {})
            if not cur_deltas:
                anchor_ref_id, anchor_obj_path, anchor_gen = _entity_anchor_info(ent)
                bound_refs.append(
                    {
                        "entity_id": vis_id,
                        "display_name": str(ent.get("display_name") or vis_id),
                        "ref_id": anchor_ref_id,
                        "object_path": anchor_obj_path,
                        "generation": anchor_gen,
                        "gcs_uri": ent.get("active_anchor_gcs_uri") or ent.get("base_gcs_uri"),
                        "kind": str(ent.get("ref_kind") or "person"),
                        "frame_role": "reference",
                        "provenance": str(ent.get("provenance") or "raw_photo"),
                        "style_label": str(ent.get("style_label") or ""),
                        "is_variant": False,
                        "state_hash": None,
                        "active_deltas": {},
                    }
                )
            else:
                var = _get_or_register_variant(vis_id, cur_deltas)
                bound_refs.append(
                    {
                        "entity_id": vis_id,
                        "display_name": str(ent.get("display_name") or vis_id),
                        "ref_id": var["variant_ref_id"],
                        "object_path": var["destination_object_path"],
                        "generation": var.get("generation"),
                        "gcs_uri": var.get("gcs_uri"),
                        "kind": str(ent.get("ref_kind") or "person"),
                        "frame_role": "reference",
                        "provenance": str(ent.get("provenance") or "raw_photo"),
                        "style_label": str(ent.get("style_label") or ""),
                        "is_variant": True,
                        "state_hash": var["state_hash"],
                        "logical_state_key": var["logical_state_key"],
                        "active_deltas": copy.deepcopy(var["active_deltas"]),
                    }
                )
                for dk, dv in sorted(cur_deltas.items()):
                    already_visible_on_ref.append(f"{vis_id}.{dk}: {dv}")

        # 2) Validate & apply this shot's occurring world_deltas[] (affecting subsequent shots)
        occurs_in_this_shot: List[str] = []
        applied_deltas: List[Dict[str, str]] = []
        touched_entities: Set[str] = set()
        for raw_delta in shot.get("world_deltas") or ():
            d = validate_world_delta_entry(raw_delta, known_entity_ids=known_ids)
            eid = d["entity_id"]
            dk = d["delta_key"]
            op = d["operation"]
            vs = d["visual_state"]
            ent_deltas = active_deltas.setdefault(eid, {})

            if op == "SET":
                if dk in ent_deltas:
                    raise WorldDeltaError(
                        "WORLD_DELTA_KEY_ALREADY_ACTIVE",
                        f"Shot '{shot_id}': SET on already-active delta_key '{eid}.{dk}'. Use REPLACE to update.",
                        status_code=400,
                        details={"scene_id": scene_id, "shot_id": shot_id, "entity_id": eid, "delta_key": dk},
                    )
                ent_deltas[dk] = vs
                occurs_in_this_shot.append(f"{eid}.{dk} [SET]: {vs}")
            elif op == "REPLACE":
                if dk not in ent_deltas:
                    raise WorldDeltaError(
                        "WORLD_DELTA_KEY_NOT_ACTIVE",
                        f"Shot '{shot_id}': REPLACE on inactive delta_key '{eid}.{dk}'. Use SET to introduce.",
                        status_code=400,
                        details={"scene_id": scene_id, "shot_id": shot_id, "entity_id": eid, "delta_key": dk},
                    )
                ent_deltas[dk] = vs
                occurs_in_this_shot.append(f"{eid}.{dk} [REPLACE]: {vs}")
            else:  # CLEAR
                if dk not in ent_deltas:
                    raise WorldDeltaError(
                        "WORLD_DELTA_KEY_NOT_ACTIVE",
                        f"Shot '{shot_id}': CLEAR on inactive delta_key '{eid}.{dk}'.",
                        status_code=400,
                        details={"scene_id": scene_id, "shot_id": shot_id, "entity_id": eid, "delta_key": dk},
                    )
                del ent_deltas[dk]
                if not ent_deltas:
                    active_deltas.pop(eid, None)
                occurs_in_this_shot.append(f"{eid}.{dk} [CLEAR]: reverted toward base state")

            applied_deltas.append(d)
            touched_entities.add(eid)

        # Validate equipped asset reference count cap immediately on any post-shot state
        for eid in sorted(touched_entities):
            post_deltas = active_deltas.get(eid) or {}
            if post_deltas:
                extract_equipped_asset_ids(post_deltas, canonical_asset_ids=canonical_asset_ids)

        shot_bindings.append(
            {
                "clip_index": clip_index,
                "scene_id": scene_id,
                "shot_id": shot_id,
                "visible_asset_ids": visible_ids,
                "bound_references": bound_refs,
                "already_visible_on_ref": already_visible_on_ref,
                "occurs_in_this_shot": occurs_in_this_shot,
                "applied_world_deltas": applied_deltas,
                "post_shot_active_deltas": copy.deepcopy(active_deltas),
            }
        )

    # Surviving active World Deltas at chapter close (for Chapter K+1 channel_continuity.json)
    surviving_world_deltas: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for eid, dmap in sorted(active_deltas.items()):
        if not dmap:
            continue
        equipped = extract_equipped_asset_ids(dmap, canonical_asset_ids=canonical_asset_ids)
        surviving_world_deltas[eid] = {
            dk: {
                "visual_state": dv,
                "equipped_asset_ids": [aid for aid in equipped if re.search(rf"(?<![a-z0-9_-]){re.escape(aid)}(?![a-z0-9_-])", dv)],
            }
            for dk, dv in sorted(dmap.items())
        }

    subbatch_2_targets = list(state_variants.values())
    return {
        "shot_bindings": shot_bindings,
        "state_variants": state_variants,
        "surviving_world_deltas": surviving_world_deltas,
        "subbatch_1_targets": subbatch_1_targets,
        "subbatch_2_targets": subbatch_2_targets,
        "updated_entities_doc": working_entities_doc,
    }


def _load_ordered_scene_shots_from_workspace(workspace: ChapterWorkspace) -> List[Dict[str, Any]]:
    try:
        chapter_doc = workspace.read_record("chapter")
    except DirectorToolError:
        chapter_doc = {}
    ordered_ids: List[str] = []
    for sb in chapter_doc.get("scene_boundaries") or ():
        if isinstance(sb, Mapping) and sb.get("scene_id"):
            sid = str(sb["scene_id"]).strip()
            if sid and sid not in ordered_ids:
                ordered_ids.append(sid)

    existing_shots = dict(workspace._iter_collection_docs("shots"))
    for sid in sorted(existing_shots.keys()):
        if sid not in ordered_ids:
            ordered_ids.append(sid)

    out: List[Dict[str, Any]] = []
    for sid in ordered_ids:
        if sid in existing_shots:
            out.append(existing_shots[sid])
    return out


def _resolve_manifest_provenance(
    visual_style: Optional[Mapping[str, Any]],
) -> Tuple[str, str, Dict[str, Any]]:
    from platodoom.visual_styles import validate_stylized_promotion_provenance

    vs = dict(visual_style) if isinstance(visual_style, Mapping) else {"id": "photorealistic", "is_stylized": False, "style_label": ""}
    is_stylized = bool(vs.get("is_stylized", False))
    raw_prov = "stylized" if is_stylized else "raw_photo"
    if "style_label" in vs:
        raw_label = str(vs.get("style_label") or "").strip()
    else:
        raw_label = str(vs.get("label") or vs.get("preset") or "").strip()
    try:
        eff_prov, eff_label = validate_stylized_promotion_provenance(
            raw_prov,
            raw_label,
            visual_style=vs,
        )
    except ValueError as exc:
        raise WorldDeltaError(
            "MISSING_STYLE_LABEL",
            str(exc),
            status_code=400,
            details={"visual_style": vs, "provenance": raw_prov, "style_label": raw_label},
        ) from exc
    return eff_prov, eff_label, vs


def build_phase2_manifest(
    workspace: ChapterWorkspace,
    *,
    visual_style: Optional[Mapping[str, Any]] = None,
    aspect_ratio: Optional[str] = None,
    resolution_tier: str = "2k",
    act_promotions: Sequence[Mapping[str, Any]] = (),
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Combines `chapter.json`, `entities.json`, `visual_briefs/*.json`, `shots/*.json`, and
    `channel_continuity.json` into the ordered Phase 2 Sub-Batch 1 -> Sub-Batch 2 manifest,
    enforcing mandatory dual stylized `provenance` + `style_label` validation fail-fast.
    """
    chapter_doc = workspace.read_record("chapter")
    entities_doc = workspace.read_record("entities")
    continuity_doc = workspace.load_channel_continuity()
    ordered_shots = _load_ordered_scene_shots_from_workspace(workspace)
    briefs_by_id = dict(workspace._iter_collection_docs("visual_briefs"))

    eff_ar = str(aspect_ratio or chapter_doc.get("aspect_ratio") or "9:16").strip()
    eff_vs_in = visual_style if visual_style is not None else chapter_doc.get("visual_style")
    eff_prov, eff_style_label, resolved_vs = _resolve_manifest_provenance(eff_vs_in)

    replay = replay_chapter_world_deltas(
        entities_doc=entities_doc,
        ordered_scene_shots=ordered_shots,
        initial_active_deltas=continuity_doc.get("surviving_world_deltas") or {},
        act_promotions=act_promotions,
    )

    subbatch_1: List[Dict[str, Any]] = []
    for t in replay["subbatch_1_targets"]:
        eid = t["entity_id"]
        brief_text = str(t.get("visual_brief") or "").strip()
        if not brief_text and eid in briefs_by_id:
            brief_text = str(briefs_by_id[eid].get("visual_brief") or "").strip()
        wh_ratio = eff_ar if t["entity_kind"] == "setting" else "1:1"
        entry = {
            **copy.deepcopy(t),
            "prompt": brief_text,
            "wh_ratio": wh_ratio,
            "ratio_follow": "",
            "resolution_tier": str(resolution_tier or "2k"),
            "num_images_per_prompt": 1,
            "provenance": eff_prov,
            "style_label": eff_style_label,
            "status": "pending",
            "job_id": None,
        }
        subbatch_1.append(entry)

    subbatch_2: List[Dict[str, Any]] = []
    for v in replay["subbatch_2_targets"]:
        entry = {
            **copy.deepcopy(v),
            "category": "state_variants",
            "resolution_tier": str(resolution_tier or "2k"),
            "num_images_per_prompt": 1,
            "provenance": eff_prov,
            "style_label": eff_style_label,
            "status": "pending",
        }
        subbatch_2.append(entry)

    manifest: Dict[str, Any] = {
        "schema_version": 1,
        "channel_id": workspace.channel_id,
        "chapter_id": workspace.chapter_id,
        "aspect_ratio": eff_ar,
        "resolution_tier": str(resolution_tier or "2k"),
        "visual_style": resolved_vs,
        "provenance": eff_prov,
        "style_label": eff_style_label,
        "subbatch_1": subbatch_1,
        "subbatch_2": subbatch_2,
        "built_at": _utc_now_iso(),
    }

    if persist:
        workspace.write_record(
            "world_deltas",
            {
                "shot_bindings": replay["shot_bindings"],
                "state_variants": replay["state_variants"],
                "surviving_world_deltas": replay["surviving_world_deltas"],
                "phase2_manifest": manifest,
            },
        )
    return manifest


def _rematerialize_subbatch2_hashes(
    manifest: Dict[str, Any],
    *,
    live_generations: Mapping[str, str],
    live_object_paths: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """
    Recomputes SHA-256 `state_hash`, `variant_ref_id`, and `destination_object_path` for every
    Sub-Batch 2 variant using live Sub-Batch 1 / GCS `generation` values.
    Returns `{old_variant_ref_id: new_variant_ref_id}` remap table.
    """
    remap: Dict[str, str] = {}
    for target in manifest.get("subbatch_2") or ():
        if not isinstance(target, dict):
            continue
        old_ref_id = str(target.get("variant_ref_id") or "")
        anchor_ref_id = str(target.get("anchor_ref_id") or "")
        new_anchor_gen = live_generations.get(anchor_ref_id) or target.get("anchor_generation")
        if new_anchor_gen:
            target["anchor_generation"] = str(new_anchor_gen)
        if live_object_paths and anchor_ref_id in live_object_paths:
            target["anchor_object_path"] = str(live_object_paths[anchor_ref_id])

        equipped_tuples: List[Tuple[str, Optional[str]]] = []
        for er in target.get("equipped_asset_refs") or ():
            if not isinstance(er, dict):
                continue
            er_rid = str(er.get("ref_id") or "")
            new_gen = live_generations.get(er_rid) or er.get("generation")
            if new_gen:
                er["generation"] = str(new_gen)
            if live_object_paths and er_rid in live_object_paths:
                er["object_path"] = str(live_object_paths[er_rid])
            equipped_tuples.append((er_rid, er.get("generation")))

        new_hash = compute_state_hash(
            anchor_ref_id=anchor_ref_id,
            anchor_generation=target.get("anchor_generation"),
            active_deltas=target.get("active_deltas") or {},
            equipped_assets=equipped_tuples,
        )
        eid = str(target["entity_id"])
        new_ref_id = make_state_variant_ref_id(eid, new_hash)
        new_obj_path = make_state_variant_object_path(eid, new_hash)
        target["state_hash"] = new_hash
        target["variant_ref_id"] = new_ref_id
        target["destination_object_path"] = new_obj_path
        if old_ref_id and old_ref_id != new_ref_id:
            remap[old_ref_id] = new_ref_id
    return remap


def _head_size_bytes(meta: Optional[Mapping[str, Any]]) -> int:
    if not isinstance(meta, Mapping):
        return 0
    try:
        return int(meta.get("size_bytes") if meta.get("size_bytes") is not None else (meta.get("size") or 0))
    except (TypeError, ValueError):
        return 0


def _reconcile_single_target(
    target: Dict[str, Any],
    *,
    gcs_store: Any,
    image_studio_store: Any,
    visual_style: Optional[Mapping[str, Any]],
) -> str:
    """
    Reconciles one Phase 2 target against live GCS object existence:
      1. Destination exists with `size_bytes > 0` -> `"already_promoted"` (`0` GPU renders).
      2. Prior `job_id` has completed unpromoted `out_01.png` -> zero-download promote -> `"promoted_from_orphaned_output"` (`0` GPU renders).
      3. Missing / `WORKER_LOST` -> `"pending"`.
    """
    dst_path = str(target.get("destination_object_path") or "").strip()
    meta = gcs_store.head_object(dst_path) if dst_path else None
    if meta is not None and _head_size_bytes(meta) > 0:
        target["status"] = "promoted"
        if meta.get("generation") is not None:
            target["generation"] = str(meta["generation"])
        if meta.get("gcs_uri"):
            target["gcs_uri"] = str(meta["gcs_uri"])
        target["size_bytes"] = _head_size_bytes(meta)
        return "already_promoted"

    prior_job_id = str(target.get("job_id") or "").strip()
    if prior_job_id and image_studio_store is not None:
        out_path = f"image_studio/jobs/{prior_job_id}/outputs/out_01.png"
        out_meta = gcs_store.head_object(out_path)
        if out_meta is not None and _head_size_bytes(out_meta) > 0:
            # Ensure job.json has outputs populated if worker crashed right after uploading out_01.png
            promote_kwargs: Dict[str, Any] = {
                "output_index": 0,
                "category": str(target.get("category") or "state_variants"),
                "conflict_policy": "replace",
                "provenance": target.get("provenance"),
                "style_label": target.get("style_label"),
                "visual_style": visual_style,
            }
            if promote_kwargs["category"] == "state_variants":
                promote_kwargs["entity_id"] = target["entity_id"]
                promote_kwargs["state_hash"] = target["state_hash"]
            else:
                if target.get("asset_subfolder"):
                    promote_kwargs["asset_subfolder"] = target["asset_subfolder"]
                promote_kwargs["filename"] = target.get("filename") or Path(dst_path).name

            promoted = image_studio_store.promote_output_to_reference_library(prior_job_id, **promote_kwargs)
            target["status"] = "promoted"
            target["generation"] = str(promoted.get("generation") or "")
            target["gcs_uri"] = str(promoted.get("gcs_uri") or "")
            target["destination_object_path"] = str(promoted.get("destination_gcs_path") or dst_path)
            target["size_bytes"] = int(promoted.get("size_bytes") or _head_size_bytes(out_meta))
            return "promoted_from_orphaned_output"

    target["status"] = "pending"
    return "pending"


def reconcile_phase2_manifest_against_gcs(
    manifest: Mapping[str, Any],
    *,
    gcs_store: Any,
    image_studio_store: Any,
    reconcile_subbatch_2: bool = True,
) -> Dict[str, Any]:
    """
    Live `WORKER_LOST` GCS Object-Existence Reconciler (`0` duplicate GPU renders):
      - Reconciles Sub-Batch 1 against live GCS `head_object()` + unpromoted `out_01.png` recovery.
      - Feeds live Sub-Batch 1 & existing roster GCS `generation`s into Sub-Batch 2 SHA-256 `state_hash`es.
      - Reconciles Sub-Batch 2 against live GCS `head_object()` + unpromoted `out_01.png` recovery.
    """
    updated = copy.deepcopy(dict(manifest))
    vs = updated.get("visual_style") if isinstance(updated.get("visual_style"), Mapping) else None

    already_promoted: List[str] = []
    promoted_from_orphaned: List[str] = []
    pending_sb1: List[Dict[str, Any]] = []
    pending_sb2: List[Dict[str, Any]] = []
    live_generations: Dict[str, str] = {}
    live_object_paths: Dict[str, str] = {}

    for t in updated.get("subbatch_1") or ():
        if not isinstance(t, dict):
            continue
        outcome = _reconcile_single_target(t, gcs_store=gcs_store, image_studio_store=image_studio_store, visual_style=vs)
        rid = str(t.get("ref_id") or t.get("entity_id") or "")
        if outcome == "already_promoted":
            already_promoted.append(rid)
        elif outcome == "promoted_from_orphaned_output":
            promoted_from_orphaned.append(rid)
        else:
            pending_sb1.append(t)
        if t.get("generation"):
            live_generations[rid] = str(t["generation"])
        if t.get("destination_object_path"):
            live_object_paths[rid] = str(t["destination_object_path"])

    # Also probe GCS for pre-existing roster anchors & equipped assets referenced by Sub-Batch 2
    if reconcile_subbatch_2:
        for t in updated.get("subbatch_2") or ():
            if not isinstance(t, dict):
                continue
            a_rid = str(t.get("anchor_ref_id") or "")
            a_path = str(t.get("anchor_object_path") or "")
            if a_rid and a_rid not in live_generations and a_path:
                meta = gcs_store.head_object(a_path)
                if meta is not None and _head_size_bytes(meta) > 0 and meta.get("generation") is not None:
                    live_generations[a_rid] = str(meta["generation"])
            for er in t.get("equipped_asset_refs") or ():
                if not isinstance(er, Mapping):
                    continue
                er_rid = str(er.get("ref_id") or "")
                er_path = str(er.get("object_path") or "")
                if er_rid and er_rid not in live_generations and er_path:
                    meta = gcs_store.head_object(er_path)
                    if meta is not None and _head_size_bytes(meta) > 0 and meta.get("generation") is not None:
                        live_generations[er_rid] = str(meta["generation"])

        hash_remap = _rematerialize_subbatch2_hashes(
            updated,
            live_generations=live_generations,
            live_object_paths=live_object_paths,
        )

        # Deduplicate Sub-Batch 2 if live generations caused two variants to converge
        seen_sb2: Set[str] = set()
        dedup_sb2: List[Dict[str, Any]] = []
        for t in updated.get("subbatch_2") or ():
            if not isinstance(t, dict):
                continue
            v_rid = str(t.get("variant_ref_id") or "")
            if v_rid in seen_sb2:
                continue
            seen_sb2.add(v_rid)
            outcome = _reconcile_single_target(t, gcs_store=gcs_store, image_studio_store=image_studio_store, visual_style=vs)
            if outcome == "already_promoted":
                already_promoted.append(v_rid)
            elif outcome == "promoted_from_orphaned_output":
                promoted_from_orphaned.append(v_rid)
            else:
                pending_sb2.append(t)
            dedup_sb2.append(t)
        updated["subbatch_2"] = dedup_sb2
    else:
        hash_remap = {}

    return {
        "manifest": updated,
        "already_promoted": already_promoted,
        "promoted_from_orphaned_output": promoted_from_orphaned,
        "pending_subbatch_1": pending_sb1,
        "pending_subbatch_2": pending_sb2,
        "live_generations": live_generations,
        "variant_ref_remap": hash_remap,
    }


def _apply_phase2_results_to_workspace(
    workspace: ChapterWorkspace,
    manifest: Mapping[str, Any],
    *,
    variant_ref_remap: Optional[Mapping[str, str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Persists finalized Sub-Batch 1 & 2 generations/URIs/remapped hashes into `entities.json` & `world_deltas.json`."""
    entities_doc = workspace.read_record("entities")
    sb1_by_eid = {
        str(t["entity_id"]): t
        for t in (manifest.get("subbatch_1") or ())
        if isinstance(t, Mapping) and t.get("entity_id")
    }
    for bucket in ("subjects", "settings", "assets"):
        group = entities_doc.get(bucket)
        if not isinstance(group, dict):
            continue
        for eid, ent in group.items():
            if not isinstance(ent, dict) or eid not in sb1_by_eid:
                continue
            t = sb1_by_eid[eid]
            if t.get("status") == "promoted":
                if t.get("target_type") == "act_base":
                    ent["active_anchor_ref_id"] = t["ref_id"]
                    ent["active_anchor_object_path"] = t["destination_object_path"]
                    ent["active_anchor_generation"] = t.get("generation")
                    ent["active_anchor_gcs_uri"] = t.get("gcs_uri")
                else:
                    ent["base_ref_id"] = t["ref_id"]
                    ent["base_object_path"] = t["destination_object_path"]
                    ent["base_generation"] = t.get("generation")
                    ent["base_gcs_uri"] = t.get("gcs_uri")
                    if ent.get("active_anchor_ref_id") == t["ref_id"]:
                        ent["active_anchor_object_path"] = t["destination_object_path"]
                        ent["active_anchor_generation"] = t.get("generation")
                        ent["active_anchor_gcs_uri"] = t.get("gcs_uri")
                ent["provenance"] = str(t.get("provenance") or ent.get("provenance") or "raw_photo")
                ent["style_label"] = str(t.get("style_label") or ent.get("style_label") or "")

    committed_entities = workspace.write_record(
        "entities",
        entities_doc,
        expected_version=int(entities_doc.get("version") or 0),
    )

    wd_doc = workspace.read_record("world_deltas")
    sb2_by_ref = {
        str(t["variant_ref_id"]): t
        for t in (manifest.get("subbatch_2") or ())
        if isinstance(t, Mapping) and t.get("variant_ref_id")
    }
    sb2_by_logical = {
        str(t.get("logical_state_key") or ""): t
        for t in (manifest.get("subbatch_2") or ())
        if isinstance(t, Mapping) and t.get("logical_state_key")
    }
    sb1_by_ref = {
        str(t["ref_id"]): t
        for t in (manifest.get("subbatch_1") or ())
        if isinstance(t, Mapping) and t.get("ref_id")
    }
    remap = dict(variant_ref_remap or {})

    for sb in wd_doc.get("shot_bindings") or ():
        if not isinstance(sb, dict):
            continue
        for ref in sb.get("bound_references") or ():
            if not isinstance(ref, dict):
                continue
            rid = str(ref.get("ref_id") or "")
            if ref.get("is_variant"):
                mapped_rid = remap.get(rid, rid)
                vt = sb2_by_ref.get(mapped_rid) or sb2_by_logical.get(str(ref.get("logical_state_key") or ""))
                if vt is not None:
                    ref["ref_id"] = vt["variant_ref_id"]
                    ref["state_hash"] = vt["state_hash"]
                    ref["object_path"] = vt["destination_object_path"]
                    ref["generation"] = vt.get("generation")
                    ref["gcs_uri"] = vt.get("gcs_uri")
                    ref["provenance"] = str(vt.get("provenance") or ref.get("provenance") or "raw_photo")
                    ref["style_label"] = str(vt.get("style_label") or ref.get("style_label") or "")
            else:
                bt = sb1_by_ref.get(rid)
                if bt is not None:
                    ref["object_path"] = bt["destination_object_path"]
                    ref["generation"] = bt.get("generation")
                    ref["gcs_uri"] = bt.get("gcs_uri")
                    ref["provenance"] = str(bt.get("provenance") or ref.get("provenance") or "raw_photo")
                    ref["style_label"] = str(bt.get("style_label") or ref.get("style_label") or "")

    wd_doc["state_variants"] = copy.deepcopy(sb2_by_ref)
    wd_doc["phase2_manifest"] = copy.deepcopy(dict(manifest))
    committed_wd = workspace.write_record(
        "world_deltas",
        wd_doc,
        expected_version=int(wd_doc.get("version") or 0),
    )
    return committed_entities, committed_wd


def verify_phase2_gpu_released(
    *,
    image_studio_store: Any,
    receipt_text: Optional[str] = None,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Verifies clean Phase 2 GPU teardown before Phase 3 may start:
      1. Issues `image_studio_store.request_shutdown(session_id=session_id, stop_autorun=False)`.
      2. Parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` verifying `unassign_invoked is True`.
      3. Verifies `image_studio_store.get_session_status(reconcile_stale_jobs=False)["raw_state"] == "offline"`.
    Fails fast with `WorldDeltaError("PHASE2_GPU_RELEASE_UNVERIFIED", status_code=409)` on any breach.
    """
    shutdown_res = image_studio_store.request_shutdown(session_id=session_id, stop_autorun=False)

    receipt: Optional[Dict[str, Any]] = None
    if receipt_text:
        matches = IMAGE_STUDIO_RECEIPT_SENTINEL_RE.findall(str(receipt_text))
        if matches:
            try:
                parsed = json.loads(matches[-1])
                if isinstance(parsed, dict):
                    receipt = parsed
            except json.JSONDecodeError:
                receipt = None

    if not isinstance(receipt, dict) or receipt.get("unassign_invoked") is not True:
        raise WorldDeltaError(
            "PHASE2_GPU_RELEASE_UNVERIFIED",
            (
                "Phase 2 GPU teardown receipt missing or unassign_invoked != true "
                "(PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON required before Phase 3)."
            ),
            status_code=409,
            details={"receipt": receipt, "shutdown_res": shutdown_res},
        )

    status = image_studio_store.get_session_status(reconcile_stale_jobs=False)
    raw_state = str(status.get("raw_state") or status.get("state") or "").strip().lower()
    if raw_state != "offline":
        raise WorldDeltaError(
            "PHASE2_GPU_RELEASE_UNVERIFIED",
            f"Phase 2 Image Studio session active.json raw_state is '{raw_state}', expected 'offline'.",
            status_code=409,
            details={"raw_state": raw_state, "status": status, "receipt": receipt},
        )

    return {
        "ok": True,
        "unassign_invoked": True,
        "session_state": "offline",
        "receipt": receipt,
        "shutdown": shutdown_res,
    }


def _execute_single_phase2_target(
    target: Dict[str, Any],
    *,
    is_edit: bool,
    gcs_store: Any,
    image_studio_store: Any,
    wait_for_job_fn: Callable[[str], Dict[str, Any]],
    visual_style: Optional[Mapping[str, Any]],
    compiler_kwargs: Optional[Mapping[str, Any]] = None,
    cancel_token: Optional[Any] = None,
    checkpoint_fn: Optional[Callable[[], None]] = None,
) -> Dict[str, Any]:
    from platodoom.image_prompt_compiler import compile_qwen_image_prompt

    if cancel_token is not None and callable(getattr(cancel_token, "raise_if_cancelled", None)):
        cancel_token.raise_if_cancelled()

    ckw = dict(compiler_kwargs or {})
    if is_edit:
        edit_refs: List[Dict[str, Any]] = [
            {
                "gcs_object_path": str(target["anchor_object_path"]),
                "object_path": str(target["anchor_object_path"]),
                "ref_id": str(target["anchor_ref_id"]),
                "kind": str(target.get("ref_kind") or "person"),
            }
        ]
        for er in target.get("equipped_asset_refs") or ():
            if isinstance(er, Mapping):
                edit_refs.append(
                    {
                        "gcs_object_path": str(er["object_path"]),
                        "object_path": str(er["object_path"]),
                        "ref_id": str(er["ref_id"]),
                        "kind": str(er.get("kind") or "prop"),
                    }
                )
        if len(edit_refs) > MAX_EDIT_REFERENCE_IMAGES:
            raise WorldDeltaError(
                "TOO_MANY_REFERENCE_IMAGES",
                f"Edit target '{target.get('variant_ref_id')}' has {len(edit_refs)} refs (max {MAX_EDIT_REFERENCE_IMAGES}).",
                status_code=400,
            )
        compiled = compile_qwen_image_prompt(
            prompt=str(target["edit_prompt"]),
            references=edit_refs,
            transparent_background=False,
            resolution_tier=str(target.get("resolution_tier") or "2k"),
            store=gcs_store,
            cancel_token=cancel_token,
            **ckw,
        )
        job_payload: Dict[str, Any] = {
            "prompt": compiled["compiled_prompt"],
            "raw_prompt": str(target["edit_prompt"]),
            "compiled_prompt": compiled["compiled_prompt"],
            "prompt_mode": "compiled",
            "references": edit_refs,
            "resolution_tier": str(target.get("resolution_tier") or "2k"),
            "aspect_ratio_spec": "match_image_1",
            "num_images_per_prompt": 1,
        }
    else:
        raw_brief = str(target.get("prompt") or "").strip()
        if not raw_brief:
            raise WorldDeltaError(
                "MISSING_VISUAL_BRIEF",
                f"Sub-Batch 1 target '{target.get('entity_id')}' has an empty visual_brief.",
                status_code=400,
            )
        compiled = compile_qwen_image_prompt(
            prompt=raw_brief,
            references=(),
            transparent_background=False,
            resolution_tier=str(target.get("resolution_tier") or "2k"),
            store=gcs_store,
            cancel_token=cancel_token,
            **ckw,
        )
        job_payload = {
            "prompt": compiled["compiled_prompt"],
            "raw_prompt": raw_brief,
            "compiled_prompt": compiled["compiled_prompt"],
            "prompt_mode": "compiled",
            "references": [],
            "resolution_tier": str(target.get("resolution_tier") or "2k"),
            "aspect_ratio_spec": str(target.get("wh_ratio") or "1:1"),
            "num_images_per_prompt": 1,
        }

    created = image_studio_store.create_job(job_payload)
    job_doc = created["job"] if isinstance(created, Mapping) and "job" in created else created
    job_id = str(job_doc["job_id"])
    target["job_id"] = job_id
    target["status"] = "queued"
    if checkpoint_fn is not None:
        checkpoint_fn()

    final_job = wait_for_job_fn(job_id)
    final_status = str((final_job or {}).get("status") or "").strip().lower()
    if final_status not in ("completed", "succeeded", "done"):
        err_info = (final_job or {}).get("error") or {}
        err_code = str(err_info.get("code") or "PHASE2_JOB_FAILED") if isinstance(err_info, Mapping) else "PHASE2_JOB_FAILED"
        raise WorldDeltaError(
            err_code,
            f"Phase 2 job '{job_id}' terminated with status '{final_status}': {err_info}",
            status_code=502,
            details={"job_id": job_id, "status": final_status, "error": err_info},
        )

    promote_kwargs: Dict[str, Any] = {
        "output_index": 0,
        "category": "state_variants" if is_edit else str(target["category"]),
        "conflict_policy": "replace",
        "provenance": target.get("provenance"),
        "style_label": target.get("style_label"),
        "visual_style": visual_style,
    }
    if is_edit:
        promote_kwargs["entity_id"] = target["entity_id"]
        promote_kwargs["state_hash"] = target["state_hash"]
    else:
        if target.get("asset_subfolder"):
            promote_kwargs["asset_subfolder"] = target["asset_subfolder"]
        promote_kwargs["filename"] = target.get("filename") or Path(str(target["destination_object_path"])).name

    promoted = image_studio_store.promote_output_to_reference_library(job_id, **promote_kwargs)
    target["status"] = "promoted"
    target["generation"] = str(promoted.get("generation") or "")
    target["gcs_uri"] = str(promoted.get("gcs_uri") or "")
    target["destination_object_path"] = str(promoted.get("destination_gcs_path") or target["destination_object_path"])
    target["size_bytes"] = int(promoted.get("size_bytes") or 0)
    return promoted


def execute_phase2_subbatches(
    workspace: ChapterWorkspace,
    *,
    gcs_store: Any,
    image_studio_store: Any,
    wait_for_job_fn: Callable[[str], Dict[str, Any]],
    gpu_lock_hooks: Optional[GPULockHooks] = None,
    shutdown_receipt_fn: Optional[Callable[[], str]] = None,
    compiler_kwargs: Optional[Mapping[str, Any]] = None,
    cancel_token: Optional[Any] = None,
    manifest: Optional[Mapping[str, Any]] = None,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes strict sequential Phase 2 (`Qwen_Image_2_1_Studio.ipynb`, `num_images_per_prompt = 1`):
      1. Acquires `gpu_lock_hooks` (`phase="phase2_image"`) if provided.
      2. Reconciles manifest against live GCS (`WORKER_LOST` `0`-duplicate-render recovery).
      3. Runs Sub-Batch 1 (`v0_base` / `v1_act_base`) -> immediate zero-download GCS promotion.
      4. Re-materializes Sub-Batch 2 SHA-256 `state_hash`es with live Sub-Batch 1 GCS `generation`s,
         re-reconciles against GCS, and verifies every prerequisite anchor & equipped asset exists in GCS.
      5. Runs Sub-Batch 2 (deduplicated Base-Anchored World-Delta edits directly from immutable anchor).
      6. Commits updated `entities.json` & `world_deltas.json` under OCC.
      7. Verifies clean Phase 2 GPU release (`verify_phase2_gpu_released()`) and releases `gpu_lock_hooks`.
    """
    if manifest is None:
        wd_doc = workspace.read_record("world_deltas")
        existing_manifest = wd_doc.get("phase2_manifest")
        if isinstance(existing_manifest, Mapping) and existing_manifest.get("subbatch_1") is not None:
            active_manifest: Dict[str, Any] = copy.deepcopy(dict(existing_manifest))
        else:
            active_manifest = build_phase2_manifest(workspace, persist=True)
    else:
        active_manifest = copy.deepcopy(dict(manifest))

    # Validate provenance fail-fast BEFORE acquiring any GPU
    _resolve_manifest_provenance(active_manifest.get("visual_style"))

    lock_acquired = False
    lock_meta = {"channel_id": workspace.channel_id, "chapter_id": workspace.chapter_id}
    if gpu_lock_hooks is not None:
        if gpu_lock_hooks.verify_clear is not None:
            gpu_lock_hooks.verify_clear()
        if gpu_lock_hooks.acquire is not None:
            gpu_lock_hooks.acquire("phase2_image", lock_meta)
            lock_acquired = True

    try:
        vs = active_manifest.get("visual_style") if isinstance(active_manifest.get("visual_style"), Mapping) else None
        all_remaps: Dict[str, str] = {}

        def _checkpoint() -> None:
            wd_cur = workspace.read_record("world_deltas")
            wd_cur["phase2_manifest"] = copy.deepcopy(active_manifest)
            workspace.write_record("world_deltas", wd_cur, expected_version=int(wd_cur.get("version") or 0))

        # Step 2: Reconcile Sub-Batch 1 against live GCS
        rec1 = reconcile_phase2_manifest_against_gcs(
            active_manifest,
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            reconcile_subbatch_2=False,
        )
        active_manifest = rec1["manifest"]
        executed_sb1: List[str] = []

        # Step 3: Run pending Sub-Batch 1 targets
        for target in active_manifest.get("subbatch_1") or ():
            if target.get("status") == "promoted":
                continue
            _execute_single_phase2_target(
                target,
                is_edit=False,
                gcs_store=gcs_store,
                image_studio_store=image_studio_store,
                wait_for_job_fn=wait_for_job_fn,
                visual_style=vs,
                compiler_kwargs=compiler_kwargs,
                cancel_token=cancel_token,
                checkpoint_fn=_checkpoint,
            )
            executed_sb1.append(str(target.get("ref_id") or target.get("entity_id")))
            _checkpoint()

        # Step 4: Re-materialize Sub-Batch 2 hashes with live Sub-Batch 1 GCS generations & reconcile GCS
        rec2 = reconcile_phase2_manifest_against_gcs(
            active_manifest,
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            reconcile_subbatch_2=True,
        )
        active_manifest = rec2["manifest"]
        all_remaps.update(rec2.get("variant_ref_remap") or {})

        # Verify 100% of Sub-Batch 2 prerequisite anchors & equipped assets exist in GCS before enqueueing Sub-Batch 2
        for target in active_manifest.get("subbatch_2") or ():
            if target.get("status") == "promoted":
                continue
            prereqs = [str(target["anchor_object_path"])] + [
                str(er["object_path"]) for er in (target.get("equipped_asset_refs") or ()) if isinstance(er, Mapping)
            ]
            for p_path in prereqs:
                meta = gcs_store.head_object(p_path)
                if meta is None or _head_size_bytes(meta) <= 0:
                    raise WorldDeltaError(
                        "MISSING_PREREQUISITE_IMAGES",
                        f"Phase 2 Sub-Batch 2 prerequisite '{p_path}' is missing or 0-byte in GCS.",
                        status_code=400,
                        details={"variant_ref_id": target.get("variant_ref_id"), "missing_object_path": p_path},
                    )

        # Step 5: Run strictly pending Sub-Batch 2 targets
        executed_sb2: List[str] = []
        for target in active_manifest.get("subbatch_2") or ():
            if target.get("status") == "promoted":
                continue
            _execute_single_phase2_target(
                target,
                is_edit=True,
                gcs_store=gcs_store,
                image_studio_store=image_studio_store,
                wait_for_job_fn=wait_for_job_fn,
                visual_style=vs,
                compiler_kwargs=compiler_kwargs,
                cancel_token=cancel_token,
                checkpoint_fn=_checkpoint,
            )
            executed_sb2.append(str(target.get("variant_ref_id")))
            _checkpoint()

        # Step 6: Commit updated entities.json & world_deltas.json under OCC
        _apply_phase2_results_to_workspace(workspace, active_manifest, variant_ref_remap=all_remaps)

        # Step 7: Verify clean Phase 2 GPU release when shutdown verifier is active
        release_report: Optional[Dict[str, Any]] = None
        if shutdown_receipt_fn is not None:
            receipt_text = shutdown_receipt_fn()
            release_report = verify_phase2_gpu_released(
                image_studio_store=image_studio_store,
                receipt_text=receipt_text,
                session_id=session_id,
            )

        return {
            "ok": True,
            "manifest": active_manifest,
            "reconciled_already_promoted": list(dict.fromkeys([*rec1["already_promoted"], *rec2["already_promoted"]])),
            "reconciled_orphaned_outputs": list(dict.fromkeys([*rec1["promoted_from_orphaned_output"], *rec2["promoted_from_orphaned_output"]])),
            "executed_subbatch_1": executed_sb1,
            "executed_subbatch_2": executed_sb2,
            "variant_ref_remap": all_remaps,
            "gpu_release_report": release_report,
        }
    finally:
        if lock_acquired and gpu_lock_hooks is not None and gpu_lock_hooks.release is not None:
            gpu_lock_hooks.release("phase2_image", lock_meta)


def reroll_phase2_asset_and_cascade(
    workspace: ChapterWorkspace,
    *,
    target_ref_id: str,
    gcs_store: Any,
    image_studio_store: Any,
    wait_for_job_fn: Callable[[str], Dict[str, Any]],
    override_visual_brief: Optional[str] = None,
    compiler_kwargs: Optional[Mapping[str, Any]] = None,
    cancel_token: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Warm operator selective re-roll while `Qwen_Image_2_1_Studio.ipynb` is alive:
      - Re-renders strictly `target_ref_id`, promoting with a new GCS `generation`.
      - If `target_ref_id` is a base anchor or equipped canonical asset, invalidates ONLY dependent
        `refs/state_variants/...` targets whose `anchor_ref_id == target_ref_id` OR
        `target_ref_id in equipped_asset_ref_ids`, recomputes new SHA-256 `state_hash`es with the
        new `generation`, selectively re-renders ONLY those dependent variants directly from the
        updated immutable anchor, and updates `entities.json` + `world_deltas.json` atomically.
    """
    clean_target = str(target_ref_id or "").strip()
    if not clean_target:
        raise WorldDeltaError("INVALID_TARGET_REF_ID", "target_ref_id must be non-empty.", status_code=400)

    wd_doc = workspace.read_record("world_deltas")
    manifest = copy.deepcopy(dict(wd_doc.get("phase2_manifest") or {}))
    if not manifest:
        raise WorldDeltaError("MISSING_PHASE2_MANIFEST", "No Phase 2 manifest exists in world_deltas.json.", status_code=404)
    vs = manifest.get("visual_style") if isinstance(manifest.get("visual_style"), Mapping) else None

    sb1_match: Optional[Dict[str, Any]] = None
    for t in manifest.get("subbatch_1") or ():
        if isinstance(t, dict) and str(t.get("ref_id") or "") == clean_target:
            sb1_match = t
            break

    sb2_match: Optional[Dict[str, Any]] = None
    if sb1_match is None:
        for t in manifest.get("subbatch_2") or ():
            if isinstance(t, dict) and str(t.get("variant_ref_id") or "") == clean_target:
                sb2_match = t
                break

    if sb1_match is None and sb2_match is None:
        raise WorldDeltaError(
            "RECORD_NOT_FOUND",
            f"target_ref_id '{clean_target}' was not found in Phase 2 manifest.",
            status_code=404,
            details={"target_ref_id": clean_target},
        )

    if sb2_match is not None:
        # Selective re-roll of a single leaf state variant (0 cascade needed)
        if override_visual_brief and override_visual_brief.strip():
            sb2_match["edit_prompt"] = override_visual_brief.strip()
        sb2_match["status"] = "pending"
        _execute_single_phase2_target(
            sb2_match,
            is_edit=True,
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            wait_for_job_fn=wait_for_job_fn,
            visual_style=vs,
            compiler_kwargs=compiler_kwargs,
            cancel_token=cancel_token,
        )
        _apply_phase2_results_to_workspace(workspace, manifest)
        return {
            "ok": True,
            "rerolled_target": copy.deepcopy(sb2_match),
            "invalidated_variant_ids": [clean_target],
            "rerendered_variants": [copy.deepcopy(sb2_match)],
            "unaffected_variant_ids": [
                str(t["variant_ref_id"])
                for t in (manifest.get("subbatch_2") or ())
                if str(t.get("variant_ref_id") or "") != clean_target
            ],
        }

    # Re-roll a Sub-Batch 1 base anchor / canonical asset -> cascade to dependent Sub-Batch 2 variants
    assert sb1_match is not None
    if override_visual_brief and override_visual_brief.strip():
        sb1_match["prompt"] = override_visual_brief.strip()
        eid = str(sb1_match["entity_id"])
        try:
            bdoc = workspace.read_record("visual_briefs", eid)
            bdoc["visual_brief"] = override_visual_brief.strip()
            workspace.write_record("visual_briefs", bdoc, record_id=eid, expected_version=int(bdoc.get("version") or 0))
        except DirectorToolError:
            pass

    sb1_match["status"] = "pending"
    _execute_single_phase2_target(
        sb1_match,
        is_edit=False,
        gcs_store=gcs_store,
        image_studio_store=image_studio_store,
        wait_for_job_fn=wait_for_job_fn,
        visual_style=vs,
        compiler_kwargs=compiler_kwargs,
        cancel_token=cancel_token,
    )
    new_gen = str(sb1_match.get("generation") or "")
    new_obj_path = str(sb1_match.get("destination_object_path") or "")

    invalidated_ids: List[str] = []
    unaffected_ids: List[str] = []
    affected_targets: List[Dict[str, Any]] = []
    for vt in manifest.get("subbatch_2") or ():
        if not isinstance(vt, dict):
            continue
        old_vid = str(vt.get("variant_ref_id") or "")
        is_dep = (
            str(vt.get("anchor_ref_id") or "") == clean_target
            or clean_target in [str(x) for x in (vt.get("equipped_asset_ref_ids") or ())]
        )
        if is_dep:
            invalidated_ids.append(old_vid)
            vt["status"] = "pending"
            affected_targets.append(vt)
        else:
            unaffected_ids.append(old_vid)

    remap = _rematerialize_subbatch2_hashes(
        manifest,
        live_generations={clean_target: new_gen},
        live_object_paths={clean_target: new_obj_path},
    )

    rerendered: List[Dict[str, Any]] = []
    for vt in affected_targets:
        _execute_single_phase2_target(
            vt,
            is_edit=True,
            gcs_store=gcs_store,
            image_studio_store=image_studio_store,
            wait_for_job_fn=wait_for_job_fn,
            visual_style=vs,
            compiler_kwargs=compiler_kwargs,
            cancel_token=cancel_token,
        )
        rerendered.append(copy.deepcopy(vt))

    _apply_phase2_results_to_workspace(workspace, manifest, variant_ref_remap=remap)
    return {
        "ok": True,
        "rerolled_target": copy.deepcopy(sb1_match),
        "invalidated_variant_ids": invalidated_ids,
        "rerendered_variants": rerendered,
        "unaffected_variant_ids": unaffected_ids,
        "variant_ref_remap": remap,
    }


def _extract_ref_object_path_and_uri(ref: Mapping[str, Any], bucket: Optional[str]) -> Tuple[str, str]:
    obj_path = str(ref.get("object_path") or ref.get("gcs_object_path") or "").strip().lstrip("/")
    gcs_uri = str(ref.get("gcs_uri") or "").strip()
    if not obj_path and gcs_uri.startswith("gs://") and "/" in gcs_uri[5:]:
        obj_path = gcs_uri[5:].split("/", 1)[1].strip().lstrip("/")
    if not obj_path:
        raw_id = str(ref.get("id") or "").strip()
        if raw_id.startswith(("refs/", "channels/")):
            obj_path = raw_id
    if not gcs_uri and obj_path and bucket:
        gcs_uri = f"gs://{bucket}/{obj_path}"
    elif not gcs_uri and obj_path:
        gcs_uri = f"gs://<bucket>/{obj_path}"
    return obj_path, gcs_uri


def _is_canonical_phase3_visual_path(object_path: str, *, expected_channel_id: Optional[str] = None) -> Tuple[bool, str]:
    if not object_path or "\x00" in object_path or "\\" in object_path or ".." in object_path.split("/"):
        return False, "INVALID_PATH_TRAVERSAL"
    if object_path.startswith("image_studio/"):
        return False, "UNPROMOTED_IMAGE_STUDIO_PATH"
    if object_path.startswith("refs/state_variants/"):
        if not _CANONICAL_STATE_VARIANT_PATH_RE.fullmatch(object_path):
            return False, "INVALID_STATE_VARIANT_PATH"
        return True, "ok"
    if object_path.startswith("refs/"):
        return True, "ok"
    m_set = _CANONICAL_CHANNEL_SET_PATH_RE.fullmatch(object_path)
    if m_set:
        if expected_channel_id and m_set.group(1) != expected_channel_id:
            return False, "CROSS_CHANNEL_SET_PATH"
        return True, "ok"
    return False, "NON_CANONICAL_ASSET_PREFIX"


def verify_phase3_episode_assets_locked(
    gcs_store: Any,
    episode_manifest: Mapping[str, Any],
    *,
    channel_id: Optional[str] = None,
    max_workers: int = 4,
) -> Dict[str, Any]:
    """
    Mandatory 100% GCS Asset Pre-Flight Lock (FS-050 §3.7.2, EC-21):
      - Scans EVERY clip and EVERY visual reference across the entire episode manifest.
      - Enforces canonical prefixes (`refs/...` or `channels/<cid>/sets/<file>`) and live GCS
        `head_object()` existence with `size_bytes > 0`.
      - Collects ALL gaps into `missing_assets` (`clip_index`, `slot`, `ref_id`, `object_path`,
        `gcs_uri`, `reason`) and raises `FilmsError("MISSING_PREREQUISITE_IMAGES", status_code=400)`
        BEFORE any GPU lock acquisition or Colab boot (`0` GPUs booted!).
    """
    from platodoom.films import FilmsError

    eff_cid = str(channel_id or episode_manifest.get("channel_id") or "").strip() or None
    bucket = str(getattr(gcs_store, "bucket_name", None) or episode_manifest.get("gcs_bucket") or "").strip() or None
    if not bucket and callable(getattr(gcs_store, "require_bucket", None)):
        try:
            bucket = str(gcs_store.require_bucket() or "")
        except Exception:
            bucket = None

    clips = episode_manifest.get("clips") if isinstance(episode_manifest.get("clips"), list) else []
    if not clips:
        raise FilmsError(
            "MISSING_PREREQUISITE_IMAGES",
            "Episode manifest contains zero clips to verify for Phase 3 pre-flight.",
            status_code=400,
            details={"missing_assets": [], "reason": "EMPTY_CLIPS"},
        )

    missing_assets: List[Dict[str, Any]] = []
    valid_refs_to_probe: List[Tuple[int, int, str, str, str]] = []
    total_refs = 0

    for idx_c, clip in enumerate(clips, start=1):
        if not isinstance(clip, Mapping):
            continue
        clip_index = int(clip.get("clip_index") or idx_c)
        refs = clip.get("references") if isinstance(clip.get("references"), list) else []
        if not refs:
            missing_assets.append(
                {
                    "clip_index": clip_index,
                    "slot": 1,
                    "ref_id": "",
                    "object_path": "",
                    "gcs_uri": "",
                    "reason": "MISSING_VISUAL_REFS",
                }
            )
            continue
        for slot_idx, ref in enumerate(refs, start=1):
            total_refs += 1
            if not isinstance(ref, Mapping):
                missing_assets.append(
                    {
                        "clip_index": clip_index,
                        "slot": slot_idx,
                        "ref_id": "",
                        "object_path": "",
                        "gcs_uri": "",
                        "reason": "MALFORMED_REFERENCE",
                    }
                )
                continue
            ref_id = str(ref.get("ref_id") or ref.get("id") or "").strip()
            obj_path, gcs_uri = _extract_ref_object_path_and_uri(ref, bucket)
            ok_prefix, reason = _is_canonical_phase3_visual_path(obj_path, expected_channel_id=eff_cid)
            if not ok_prefix:
                missing_assets.append(
                    {
                        "clip_index": clip_index,
                        "slot": slot_idx,
                        "ref_id": ref_id,
                        "object_path": obj_path,
                        "gcs_uri": gcs_uri,
                        "reason": reason,
                    }
                )
            else:
                valid_refs_to_probe.append((clip_index, slot_idx, ref_id, obj_path, gcs_uri))

    unique_paths = sorted({row[3] for row in valid_refs_to_probe})
    probe_results: Dict[str, Optional[Dict[str, Any]]] = {}

    def _probe_one(path: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        return path, gcs_store.head_object(path)

    if unique_paths:
        workers = max(1, min(4, int(max_workers or 4), len(unique_paths)))
        if workers == 1:
            for p in unique_paths:
                probe_results[p] = gcs_store.head_object(p)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for p, meta in pool.map(_probe_one, unique_paths):
                    probe_results[p] = meta

    for clip_index, slot_idx, ref_id, obj_path, gcs_uri in valid_refs_to_probe:
        meta = probe_results.get(obj_path)
        if meta is None:
            missing_assets.append(
                {
                    "clip_index": clip_index,
                    "slot": slot_idx,
                    "ref_id": ref_id,
                    "object_path": obj_path,
                    "gcs_uri": gcs_uri,
                    "reason": "OBJECT_NOT_FOUND",
                }
            )
        elif _head_size_bytes(meta) <= 0:
            missing_assets.append(
                {
                    "clip_index": clip_index,
                    "slot": slot_idx,
                    "ref_id": ref_id,
                    "object_path": obj_path,
                    "gcs_uri": str(meta.get("gcs_uri") or gcs_uri),
                    "reason": "ZERO_BYTE_OBJECT",
                }
            )

    if missing_assets:
        missing_assets.sort(key=lambda x: (int(x["clip_index"]), int(x["slot"]), str(x["object_path"])))
        summary = ", ".join(
            f"clip {m['clip_index']} slot {m['slot']} ({m['gcs_uri'] or m['object_path']}: {m['reason']})"
            for m in missing_assets[:5]
        )
        raise FilmsError(
            "MISSING_PREREQUISITE_IMAGES",
            (
                f"Phase 3 Pre-Flight Lock failed: {len(missing_assets)} prerequisite visual asset(s) "
                f"are missing, 0-byte, or non-canonical in GCS (0 GPUs booted): {summary}"
            ),
            status_code=400,
            details={
                "missing_assets": missing_assets,
                "missing_count": len(missing_assets),
                "total_checked": total_refs,
            },
        )

    return {
        "ok": True,
        "checked_clips": len(clips),
        "checked_refs": total_refs,
        "unique_objects_verified": len(unique_paths),
    }


def commit_chapter_continuity(
    workspace: ChapterWorkspace,
    *,
    replay_result: Optional[Mapping[str, Any]] = None,
    gcs_store: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Atomically merges the completed chapter's canonical `entity_id`s, aliases, promoted
    `v0_base` / `v1_act_base` refs (with live GCS `generation`s), locked immutable 6-key
    `voice_profile`s, closing `scene_end_state`, and `surviving_world_deltas` into
    `~/.platodoom/films/director/<channel_id>/channel_continuity.json` (+ GCS mirror).
    """
    from platodoom.channels import validate_voice_profile, validate_voice_profile_immutability

    chapter_doc = workspace.read_record("chapter")
    entities_doc = workspace.read_record("entities")
    ordered_shots = _load_ordered_scene_shots_from_workspace(workspace)
    existing_cont = workspace.load_channel_continuity()
    prev_entities = copy.deepcopy(existing_cont.get("entities") or {})

    if replay_result is None:
        try:
            wd_doc = workspace.read_record("world_deltas")
            surviving = copy.deepcopy(wd_doc.get("surviving_world_deltas") or {})
        except DirectorToolError:
            surviving = {}
    else:
        surviving = copy.deepcopy(dict(replay_result.get("surviving_world_deltas") or {}))

    entity_map, _ = _flatten_entities_doc(entities_doc)
    merged_entities: Dict[str, Dict[str, Any]] = copy.deepcopy(prev_entities)

    for eid, ent in sorted(entity_map.items()):
        prev = merged_entities.get(eid) if isinstance(merged_entities.get(eid), dict) else None
        cand_vp = ent.get("voice_profile")
        locked_vp: Optional[Dict[str, str]] = None
        if cand_vp is not None:
            locked_vp = validate_voice_profile(cand_vp, required=True, entity_id=eid)
        if prev is not None and prev.get("voice_profile") is not None:
            if locked_vp is None:
                locked_vp = validate_voice_profile(prev["voice_profile"], required=True, entity_id=eid)
            else:
                validate_voice_profile_immutability(prev["voice_profile"], locked_vp, entity_id=eid)

        prev_aliases = list(prev.get("aliases") or []) if prev else []
        merged_aliases = list(dict.fromkeys([*prev_aliases, *(ent.get("aliases") or [])]))
        prev_vis = bool(prev.get("appears_visually")) if prev else False
        eff_vis = bool(prev_vis or (ent.get("appears_visually", True) is not False))

        merged_entities[eid] = {
            "entity_id": eid,
            "entity_kind": str(ent.get("entity_kind") or (prev or {}).get("entity_kind") or "subject"),
            "ref_kind": str(ent.get("ref_kind") or (prev or {}).get("ref_kind") or "person"),
            "asset_kind": ent.get("asset_kind") if ent.get("asset_kind") is not None else (prev or {}).get("asset_kind"),
            "display_name": str(ent.get("display_name") or (prev or {}).get("display_name") or eid),
            "aliases": merged_aliases,
            "appears_visually": eff_vis,
            "voice_profile": locked_vp,
            "base_ref_id": str(ent.get("base_ref_id") or (prev or {}).get("base_ref_id") or f"ref:{eid}:v0_base"),
            "base_object_path": str(ent.get("base_object_path") or (prev or {}).get("base_object_path") or _default_base_object_path(ent)),
            "base_generation": ent.get("base_generation") or (prev or {}).get("base_generation"),
            "base_gcs_uri": ent.get("base_gcs_uri") or (prev or {}).get("base_gcs_uri"),
            "active_anchor_ref_id": str(
                ent.get("active_anchor_ref_id") or ent.get("base_ref_id") or (prev or {}).get("active_anchor_ref_id") or f"ref:{eid}:v0_base"
            ),
            "active_anchor_object_path": str(
                ent.get("active_anchor_object_path") or ent.get("base_object_path") or (prev or {}).get("active_anchor_object_path") or _default_base_object_path(ent)
            ),
            "active_anchor_generation": ent.get("active_anchor_generation") or ent.get("base_generation") or (prev or {}).get("active_anchor_generation"),
            "provenance": str(ent.get("provenance") or (prev or {}).get("provenance") or "raw_photo"),
            "style_label": str(ent.get("style_label") if ent.get("style_label") is not None else ((prev or {}).get("style_label") or "")),
        }

    closing_state: List[str] = []
    total_shots = 0
    for sdoc in ordered_shots:
        total_shots += len(sdoc.get("shots") or ())
        if isinstance(sdoc.get("scene_end_state"), list) and sdoc["scene_end_state"]:
            closing_state = [str(x).strip() for x in sdoc["scene_end_state"] if str(x or "").strip()]

    completed_chapters = [
        copy.deepcopy(c)
        for c in (existing_cont.get("completed_chapters") or ())
        if isinstance(c, Mapping) and str(c.get("chapter_id") or "") != workspace.chapter_id
    ]
    completed_chapters.append(
        {
            "chapter_id": workspace.chapter_id,
            "episode_title": str(chapter_doc.get("episode_title") or ""),
            "completed_at": _utc_now_iso(),
            "scene_count": len(ordered_shots),
            "shot_count": total_shots,
        }
    )

    new_payload = {
        "channel_id": workspace.channel_id,
        "completed_chapters": completed_chapters,
        "entities": merged_entities,
        "closing_scene_end_state": closing_state,
        "surviving_world_deltas": surviving,
    }
    saved = workspace.save_channel_continuity(
        new_payload,
        expected_version=int(existing_cont.get("version") or 0),
    )

    if gcs_store is not None and workspace.gcs_mirror is None:
        gcs_store.put_json(
            f"channels/{workspace.channel_id}/director/channel_continuity.json",
            scrub_director_secrets(saved),
            cache_control="no-cache, max-age=0",
        )
    return saved


def compile_chapter_episode(
    workspace: ChapterWorkspace,
    *,
    gcs_store: Any,
    episode_id: Optional[str] = None,
    director_repair_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, Any]]] = None,
    director_repair_factory: Optional[Callable[[str, str], Callable[[Dict[str, Any]], Mapping[str, Any]]]] = None,
    gpu_lock_hooks: Optional[GPULockHooks] = None,
    compiler_kwargs: Optional[Mapping[str, Any]] = None,
    cancel_token: Optional[Any] = None,
    enqueue_fn: Optional[Callable[[Mapping[str, Any]], Dict[str, Any]]] = None,
    commit_continuity: bool = True,
) -> Dict[str, Any]:
    """
    Phase 3 Stateless Chapter Compilation & 100% GCS Asset Pre-Flight Lock:
      1. Compiles every shot statelessly via `episode_compiler.compile_director_clip()` with
         shared immutable `RefRegistry`, locked 6-key `voice_profile`s, two-bucket World-Delta
         context (`already_visible_on_ref` vs `occurs_in_this_shot`), per-clip `realism_lora_active`,
         and Tier 1 (`<= 2`) + Tier 2 (`<= 2`) `04_shot_director` repair routing.
      2. Assembles `episode.json` (`episode_mode="director_chapter"`, `voice_mode="native"`).
      3. Runs mandatory `verify_phase3_episode_assets_locked()` (`MISSING_PREREQUISITE_IMAGES`,
         `0` GPUs booted on any missing/0-byte/non-canonical visual ref).
      4. Optionally acquires `gpu_lock_hooks` (`phase="phase3_video"`) and invokes `enqueue_fn`.
      5. Atomically commits `channel_continuity.json` to seed Chapter K+1.
    """
    from platodoom.channels import RefRegistry
    from platodoom.episode_compiler import compile_director_clip

    chapter_doc = workspace.read_record("chapter")
    entities_doc = workspace.read_record("entities")
    ordered_shots = _load_ordered_scene_shots_from_workspace(workspace)
    continuity_doc = workspace.load_channel_continuity()
    entity_map, _ = _flatten_entities_doc(entities_doc)

    try:
        wd_doc = workspace.read_record("world_deltas")
    except DirectorToolError:
        wd_doc = {}

    if not wd_doc.get("shot_bindings"):
        replay = replay_chapter_world_deltas(
            entities_doc=entities_doc,
            ordered_scene_shots=ordered_shots,
            initial_active_deltas=continuity_doc.get("surviving_world_deltas") or {},
        )
        shot_bindings = replay["shot_bindings"]
        surviving_deltas = replay["surviving_world_deltas"]
    else:
        shot_bindings = list(wd_doc.get("shot_bindings") or [])
        surviving_deltas = dict(wd_doc.get("surviving_world_deltas") or {})

    # Map (scene_id, shot_id) -> shot payload
    shots_lookup: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for sdoc in ordered_shots:
        sid = str(sdoc.get("scene_id") or "")
        for sh in sdoc.get("shots") or ():
            if isinstance(sh, Mapping):
                shots_lookup[(sid, str(sh.get("shot_id") or ""))] = dict(sh)

    # Collect locked 6-key voice profiles (inheriting prior continuity locks + current chapter)
    locked_voices: Dict[str, Dict[str, Any]] = {}
    for eid, cent in (continuity_doc.get("entities") or {}).items():
        if isinstance(cent, Mapping) and isinstance(cent.get("voice_profile"), Mapping):
            locked_voices[str(eid)] = copy.deepcopy(dict(cent["voice_profile"]))
    for eid, ent in entity_map.items():
        if isinstance(ent.get("voice_profile"), Mapping):
            locked_voices[eid] = copy.deepcopy(dict(ent["voice_profile"]))

    eff_vs = chapter_doc.get("visual_style") if isinstance(chapter_doc.get("visual_style"), Mapping) else None
    eff_rp = str(chapter_doc.get("render_profile") or "realism_30step")
    eff_ar = str(chapter_doc.get("aspect_ratio") or "9:16")
    aesthetic_vibe = str(chapter_doc.get("channel_aesthetic") or "")
    shared_registry = RefRegistry(visual_style=eff_vs)
    bucket = str(getattr(gcs_store, "bucket_name", None) or "").strip() or None
    if not bucket and callable(getattr(gcs_store, "require_bucket", None)):
        try:
            bucket = str(gcs_store.require_bucket() or "")
        except Exception:
            bucket = None

    ckw = dict(compiler_kwargs or {})
    compiled_clips: List[Dict[str, Any]] = []
    clip_reports: List[Dict[str, Any]] = []
    any_dialogue = False

    for binding in shot_bindings:
        c_idx = int(binding["clip_index"])
        scene_id = str(binding.get("scene_id") or "")
        shot_id = str(binding.get("shot_id") or "")
        shot = shots_lookup.get((scene_id, shot_id), {})

        vis_refs: List[Dict[str, Any]] = []
        for idx_r, br in enumerate(binding.get("bound_references") or (), start=1):
            obj_path = str(br.get("object_path") or "")
            gcs_uri = str(br.get("gcs_uri") or (f"gs://{bucket}/{obj_path}" if bucket and obj_path else ""))
            vis_refs.append(
                {
                    "id": obj_path or str(br.get("ref_id") or f"ref_{idx_r}"),
                    "ref_id": str(br.get("ref_id") or ""),
                    "entity_id": str(br.get("entity_id") or ""),
                    "name": str(br.get("display_name") or br.get("entity_id") or f"ref_{idx_r}"),
                    "kind": str(br.get("kind") or "person"),
                    "frame_role": "reference",
                    "object_path": obj_path,
                    "gcs_uri": gcs_uri,
                    "generation": br.get("generation"),
                    "provenance": str(br.get("provenance") or "raw_photo"),
                    "style_label": str(br.get("style_label") or ""),
                    "state_hash": br.get("state_hash"),
                    "active_deltas": copy.deepcopy(br.get("active_deltas") or {}),
                }
            )

        dialogue_turns: List[Dict[str, Any]] = []
        speakers_seen: Dict[str, Dict[str, Any]] = {}
        vis_entity_set = {str(r["entity_id"]) for r in vis_refs if r.get("entity_id")}

        for turn in shot.get("dialogue") or ():
            if not isinstance(turn, Mapping):
                continue
            spk_id = str(turn.get("speaker_id") or "").strip()
            st = str(turn.get("speech_type") or "on_screen_speech").strip().lower()
            txt = str(turn.get("text") or "").strip()
            deliv = str(turn.get("delivery") or "").strip()
            if not spk_id or not txt:
                continue
            any_dialogue = True
            ent = entity_map.get(spk_id) or {}
            vp = ent.get("voice_profile") or locked_voices.get(spk_id)
            lang = str((vp or {}).get("language") or "English")
            dialogue_turns.append(
                {
                    "speaker_id": spk_id,
                    "speech_type": st,
                    "text": txt,
                    "delivery": deliv,
                    "language": lang,
                }
            )
            if spk_id not in speakers_seen:
                appears_vis = ent.get("appears_visually", True) is not False
                on_screen = bool(st == "on_screen_speech" and spk_id in vis_entity_set)
                speakers_seen[spk_id] = {
                    "entity_id": spk_id,
                    "appears_visually": appears_vis,
                    "on_screen": on_screen,
                    "voice_profile": copy.deepcopy(vp) if isinstance(vp, Mapping) else None,
                    "delivery": deliv,
                }

        active_repair_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, Any]]] = None
        if director_repair_factory is not None:
            active_repair_fn = director_repair_factory(scene_id, shot_id)
        elif director_repair_fn is not None:
            def _wrapped_repair(ticket: Dict[str, Any], _sid: str = scene_id, _shid: str = shot_id) -> Mapping[str, Any]:
                enriched = {**ticket, "scene_id": _sid, "shot_id": _shid}
                return director_repair_fn(enriched)
            active_repair_fn = _wrapped_repair

        res = compile_director_clip(
            channel_id=workspace.channel_id,
            visual_references=vis_refs,
            framing=str(shot.get("framing") or ""),
            motion=str(shot.get("motion") or ""),
            sound=str(shot.get("sound") or ""),
            dialogue_turns=dialogue_turns,
            speakers=list(speakers_seen.values()),
            locked_voice_profiles=locked_voices,
            already_visible_on_ref=binding.get("already_visible_on_ref") or (),
            occurs_in_this_shot=binding.get("occurs_in_this_shot") or (),
            num_frames=int(shot.get("num_frames") or 243),
            clip_index=c_idx,
            transition_from_previous="cut",
            chain_from_previous=False,
            render_profile=eff_rp,
            visual_style=eff_vs,
            aspect_ratio=eff_ar,
            aesthetic_vibe=aesthetic_vibe or None,
            ref_registry=shared_registry,
            director_repair_fn=active_repair_fn,
            max_clip_retries=2,
            max_director_repair_hops=2,
            cancel_token=cancel_token,
            **ckw,
        )
        compiled_clips.append(res["clip"])
        clip_reports.append(
            {
                "clip_index": c_idx,
                "scene_id": scene_id,
                "shot_id": shot_id,
                "realism_lora_active": res["realism_lora_active"],
                "tier1_retries_used": res["tier1_retries_used"],
                "tier2_repair_hops_used": res["tier2_repair_hops_used"],
                "user_prompt_bytes": res["user_prompt_bytes"],
            }
        )

    eff_ep_id = str(episode_id or f"{workspace.chapter_id}_ep").strip()
    episode_manifest: Dict[str, Any] = {
        "schema_version": 1,
        "channel_id": workspace.channel_id,
        "chapter_id": workspace.chapter_id,
        "episode_id": eff_ep_id,
        "episode_title": str(chapter_doc.get("episode_title") or workspace.chapter_id),
        "summary": str(chapter_doc.get("summary") or ""),
        "episode_mode": "director_chapter",
        "voice_mode": "native",
        "dialogue_mode": "dialogue_allowed" if any_dialogue else "non_verbal_only",
        "music_mode": "external_bed_only",
        "render_profile": eff_rp,
        "aspect_ratio": eff_ar,
        "visual_style": copy.deepcopy(eff_vs) if eff_vs is not None else None,
        "gcs_bucket": bucket,
        "clip_count": len(compiled_clips),
        "clips": compiled_clips,
        "created_at": _utc_now_iso(),
    }

    # Mandatory 100% GCS Asset Pre-Flight Lock BEFORE touching any GPU lock or enqueueing!
    lock_report = verify_phase3_episode_assets_locked(
        gcs_store,
        episode_manifest,
        channel_id=workspace.channel_id,
    )

    enqueue_result: Optional[Dict[str, Any]] = None
    if enqueue_fn is not None:
        lock_acquired = False
        lock_meta = {"channel_id": workspace.channel_id, "chapter_id": workspace.chapter_id, "episode_id": eff_ep_id}
        try:
            if gpu_lock_hooks is not None:
                if gpu_lock_hooks.verify_clear is not None:
                    gpu_lock_hooks.verify_clear()
                if gpu_lock_hooks.acquire is not None:
                    gpu_lock_hooks.acquire("phase3_video", lock_meta)
                    lock_acquired = True
            enqueue_result = enqueue_fn(episode_manifest)
        finally:
            if lock_acquired and gpu_lock_hooks is not None and gpu_lock_hooks.release is not None:
                gpu_lock_hooks.release("phase3_video", lock_meta)

    continuity_saved: Optional[Dict[str, Any]] = None
    if commit_continuity:
        continuity_saved = commit_chapter_continuity(
            workspace,
            replay_result={"surviving_world_deltas": surviving_deltas},
            gcs_store=gcs_store,
        )

    chapter_cur = workspace.read_record("chapter")
    chapter_cur["status"] = "phase3_compiled"
    chapter_cur["episode_id"] = eff_ep_id
    workspace.write_record("chapter", chapter_cur, expected_version=int(chapter_cur.get("version") or 0))

    return {
        "ok": True,
        "episode_id": eff_ep_id,
        "episode_manifest": episode_manifest,
        "clip_reports": clip_reports,
        "asset_lock_report": lock_report,
        "enqueue_result": enqueue_result,
        "continuity": continuity_saved,
    }
