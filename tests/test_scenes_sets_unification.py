from __future__ import annotations

import copy
from pathlib import Path
import sys
from typing import Any, Dict, List

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from platodoom.channels import (
    ChannelGCSStore,
    merge_channel_sets_and_shared_scenes,
    validate_episode_manifest,
)
from platodoom.episode_compiler import (
    _normalize_set_inputs,
    _normalize_single_clip_visual_references,
)
from platodoom.gemini_compiler import _is_person_visual_ref
from platodoom.web_api import WebApiService
from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient


def _seed_store_with_scene_and_set() -> ChannelGCSStore:
    gcs = _FakeGCSClient(bucket="test-platodoom-films")
    gcs.put_bytes(
        "refs/scenes/dyckman.png",
        TINY_PNG_BYTES,
        content_type="image/png",
        custom_metadata={"category": "scenes", "width": "1344", "height": "768"},
    )
    gcs.put_bytes(
        "channels/knightcore/sets/planetfitness.png",
        TINY_PNG_BYTES,
        content_type="image/png",
        custom_metadata={"category": "sets", "channel_id": "knightcore", "width": "1344", "height": "768"},
    )
    return ChannelGCSStore(gcs_store=gcs)


def test_list_channel_assets_includes_shared_refs_scenes_in_sets() -> None:
    store = _seed_store_with_scene_and_set()
    assets = store.list_channel_assets("knightcore")
    sets = assets["sets"]
    by_path = {s["object_path"]: s for s in sets}

    assert "channels/knightcore/sets/planetfitness.png" in by_path
    assert "refs/scenes/dyckman.png" in by_path

    scene_item = by_path["refs/scenes/dyckman.png"]
    assert scene_item["kind"] == "set"
    assert scene_item["category"] == "scenes"
    assert scene_item["source_scope"] == "shared_scene"
    assert scene_item["provenance"] == "raw_photo"
    assert scene_item["thumbnail_url"]


def test_web_api_library_includes_shared_refs_scenes_in_sets() -> None:
    store = _seed_store_with_scene_and_set()
    svc = WebApiService(gcs_store=store._gcs(), channel_store=store)
    lib = svc.get_library("knightcore")
    by_path = {s["object_path"]: s for s in lib["sets"]}

    assert "channels/knightcore/sets/planetfitness.png" in by_path
    assert "refs/scenes/dyckman.png" in by_path
    assert by_path["refs/scenes/dyckman.png"]["kind"] == "set"
    assert by_path["refs/scenes/dyckman.png"]["public_thumbnail_url"].endswith("/refs/scenes/dyckman.png")


def test_shared_scene_compiles_validates_and_passes_gcs_head_check() -> None:
    store = _seed_store_with_scene_and_set()
    assets = store.list_channel_assets("knightcore")
    scene_item = next(s for s in assets["sets"] if s["object_path"] == "refs/scenes/dyckman.png")

    # Custom Clip Builder normalization preserves refs/scenes/ and kind="set"
    norm_cc = _normalize_single_clip_visual_references([scene_item], channel_id="knightcore")
    assert len(norm_cc) == 1
    assert norm_cc[0]["kind"] == "set"
    assert norm_cc[0]["category"] == "scenes"
    assert norm_cc[0]["object_path"] == "refs/scenes/dyckman.png"

    # Even minimal ref with only name + category="scenes" never falls through to person or channels/<cid>/sets/
    norm_cc_min = _normalize_single_clip_visual_references(
        [{"name": "dyckman.png", "category": "scenes"}],
        channel_id="knightcore",
    )
    assert norm_cc_min[0]["kind"] == "set"
    assert norm_cc_min[0]["category"] == "scenes"
    assert norm_cc_min[0]["object_path"] == "refs/scenes/dyckman.png"

    # Montage set normalization preserves refs/scenes/
    norm_sets = _normalize_set_inputs([scene_item], "knightcore")
    assert norm_sets[0]["kind"] == "set"
    assert norm_sets[0]["category"] == "scenes"
    assert norm_sets[0]["object_path"] == "refs/scenes/dyckman.png"

    # Website co-star helper never misclassifies a shared scene as a person
    assert _is_person_visual_ref(scene_item) is False
    assert _is_person_visual_ref({"object_path": "refs/scenes/dyckman.png", "category": "scenes"}) is False

    # Episode manifest validation + GCS head_object verification succeed cleanly
    manifest = {
        "schema_version": 2,
        "episode_id": "ep_20261224_scene_test",
        "channel_id": "knightcore",
        "episode_mode": "custom_clip_builder",
        "clip_count": 1,
        "render_profile": "realism_30step",
        "assets": {"subjects": [], "items": [], "sets": [norm_sets[0]], "voices": [], "music": None},
        "clips": [
            {
                "clip_index": 1,
                "num_frames": 124,
                "fps": 24,
                "duration_sec": 5.0,
                "references": [norm_cc[0]],
                "voice_references": [],
                "prompt": (
                    "subject_definitions:\n"
                    "<Subject 1>: <Picture 1> urban street corner at dusk.\n\n"
                    "summary:\n"
                    "Wide handheld shot of <Subject 1>.\n\n"
                    "retention_analysis:\n"
                    "<Subject 1>: partially_preserved - Preserve the storefront architecture and lighting.\n\n"
                    "detailed_description:\n"
                    "[Shot 1] Wide handheld camera tracks across <Subject 1> as headlights pass.\n\n"
                    "overall_soundscape:\n"
                    "Distant traffic hum and city wind.\n\n"
                    "non_diegetic_music:\n"
                    "N/A"
                ),
            }
        ],
    }
    validated = validate_episode_manifest(manifest, strict_profile=True, gcs_bucket="test-platodoom-films")
    clip_ref = validated["clips"][0]["references"][0]
    assert clip_ref["kind"] == "set"
    assert clip_ref["category"] == "scenes"
    assert clip_ref["object_path"] == "refs/scenes/dyckman.png"

    gcs_check = store.validate_episode_assets_on_gcs(validated)
    assert gcs_check["ok"] is True
    assert "refs/scenes/dyckman.png" in gcs_check["assets"]


def test_merge_channel_sets_and_shared_scenes_deduplicates() -> None:
    merged = merge_channel_sets_and_shared_scenes(
        [{"object_path": "channels/knightcore/sets/a.png", "name": "a.png", "modified_time": "2026-12-23T00:00:00Z"}],
        [
            {"object_path": "refs/scenes/b.png", "name": "b.png", "modified_time": "2026-12-24T00:00:00Z"},
            {"object_path": "refs/scenes/b.png", "name": "b.png", "modified_time": "2026-12-24T00:00:00Z"},
        ],
    )
    assert [m["object_path"] for m in merged] == [
        "refs/scenes/b.png",
        "channels/knightcore/sets/a.png",
    ]
