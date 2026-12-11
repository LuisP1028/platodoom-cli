"""
Tests for Functional Specification 010 Storage & Domain Contracts:
  - `styles/*.md` bank loading, per-channel toggles/CRUD, and Stage 0 style/render-profile compatibility
  - `channels/knightcore/theatrics.md` separation + legacy `aesthetics.md` fallback
  - `knightcore` 10-seed Golden Action Seed Bank replacement + v1–v5 migration
  - `knightcore` 16-location Golden Location Bank CRUD & draw
  - `base_30step` render profile, `list_render_profiles(channel_kind=...)`, and `"gemini"` compiler backend
  - Bounded `0o600` rolling anti-repeat history (`<= 30` entries, `<= 256 KiB`, corruption recovery)
  - `format_ref2va_prompt` (`style_opening` before `[Shot 1]`, `person_retention_marker`, `r34l1sm` hygiene)
  - `validate_episode_manifest` provenance whitelisting and `config.py` defaults
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import stat
import tempfile
import time
import unittest

from platodoom.channels import (
    KNIGHTCORE_CHANNEL_ID,
    KNIGHTCORE_DEFAULT_THEATRICS,
    KNIGHTCORE_STYLE_BIBLE_VERSION,
    MAX_ROLLING_HISTORY_BYTES,
    MAX_ROLLING_HISTORY_ENTRIES,
    RENDER_PROFILE_REGISTRY,
    VALID_COMPILER_BACKENDS,
    append_channel_rolling_history,
    apply_locations_action,
    apply_styles_action,
    build_default_channel_manifest,
    draw_distinct_locations,
    draw_random_location,
    format_ref2va_prompt,
    get_channel_preferences,
    get_default_knightcore_locations,
    get_default_knightcore_seed_bank,
    list_render_profiles,
    load_channel_aesthetics_markdown,
    load_channel_rolling_history,
    load_channel_theatrics_markdown,
    load_default_styles_bank,
    normalize_locations,
    normalize_styles_bank,
    resolve_channel_history_path,
    resolve_channel_styles,
    resolve_render_profile,
    resolve_stage0_style_and_render_profile,
    save_channel_preferences,
    upgrade_legacy_seed_bank,
    validate_episode_manifest,
)
from platodoom.config import DEFAULT_USER_CONFIG_SCHEMA
from platodoom.films import FilmsValidationError


REPO_ROOT = Path(__file__).resolve().parent.parent


class TestFS010BanksStylesProfiles(unittest.TestCase):
    def test_01_styles_markdown_loading_and_crud(self) -> None:
        t0 = time.perf_counter()
        styles = load_default_styles_bank(repo_dir=REPO_ROOT)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 250.0)
        self.assertEqual([s["id"] for s in styles], ["photorealistic", "ps2", "claymation"])

        by_id = {s["id"]: s for s in styles}
        self.assertEqual(
            by_id["photorealistic"]["style_opening"],
            "The target video is in a live-action photorealistic style with natural lighting.",
        )
        self.assertEqual(
            by_id["photorealistic"]["compatible_render_profiles"],
            ["realism_30step", "base_30step", "turbo_8step"],
        )
        self.assertEqual(by_id["photorealistic"]["person_retention_marker"], "fully_preserved")
        self.assertTrue(by_id["photorealistic"]["builtin"])

        self.assertEqual(
            by_id["ps2"]["style_opening"],
            "The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting.",
        )
        self.assertEqual(by_id["ps2"]["compatible_render_profiles"], ["base_30step", "turbo_8step"])
        self.assertEqual(by_id["ps2"]["person_retention_marker"], "partially_preserved")

        self.assertEqual(
            by_id["claymation"]["style_opening"],
            "The target video is in a handcrafted claymation stop-motion style with matte clay textures and soft studio lighting.",
        )
        self.assertEqual(by_id["claymation"]["compatible_render_profiles"], ["base_30step", "turbo_8step"])
        self.assertEqual(by_id["claymation"]["person_retention_marker"], "partially_preserved")

        # Per-channel toggles and custom style CRUD
        toggled = apply_styles_action(styles, "toggle", {"id": "ps2", "enabled": False}, repo_dir=REPO_ROOT)
        self.assertFalse(next(s for s in toggled if s["id"] == "ps2")["enabled"])
        with self.assertRaises(FilmsValidationError) as prot_ctx:
            apply_styles_action(toggled, "delete", {"id": "ps2"}, repo_dir=REPO_ROOT)
        self.assertEqual(prot_ctx.exception.code, "BUILTIN_STYLE_PROTECTED")

        added = apply_styles_action(
            toggled,
            "add",
            {
                "id": "vhs_camcorder",
                "label": "VHS Camcorder",
                "style_opening": "The target video is in a 1990s handheld VHS camcorder style with analog scanlines.",
                "compatible_render_profiles": ["base_30step", "turbo_8step"],
                "person_retention_marker": "partially_preserved",
            },
            repo_dir=REPO_ROOT,
        )
        self.assertEqual(len(added), 4)
        self.assertFalse(added[-1]["builtin"])

        # Channel resolution merges list and dict overrides
        resolved_from_dict = resolve_channel_styles({"styles": {"claymation": False}}, repo_dir=REPO_ROOT)
        self.assertFalse(next(s for s in resolved_from_dict if s["id"] == "claymation")["enabled"])
        resolved_from_list = resolve_channel_styles({"styles": added}, repo_dir=REPO_ROOT)
        self.assertEqual(len(resolved_from_list), 4)
        self.assertFalse(next(s for s in resolved_from_list if s["id"] == "ps2")["enabled"])

        deleted = apply_styles_action(added, "delete", {"id": "vhs_camcorder"}, repo_dir=REPO_ROOT)
        self.assertEqual(len(deleted), 3)

    def test_02_theatrics_separation_and_legacy_aesthetics_fallback(self) -> None:
        theatrics_path = REPO_ROOT / "channels" / "knightcore" / "theatrics.md"
        legacy_aesthetics_path = REPO_ROOT / "channels" / "knightcore" / "aesthetics.md"
        self.assertTrue(theatrics_path.is_file())
        self.assertFalse(legacy_aesthetics_path.exists())

        loaded = load_channel_theatrics_markdown("knightcore", repo_dir=REPO_ROOT)
        low = loaded.lower()
        for forbidden_look in (
            "live-action",
            "photorealistic",
            "natural location lighting",
            "digital grain",
            "claymation",
            "playstation",
        ):
            self.assertNotIn(forbidden_look, low)
        self.assertIn("two friends joshin' around", low)
        self.assertEqual(load_channel_aesthetics_markdown("knightcore", repo_dir=REPO_ROOT), loaded)
        self.assertIn("ragdoll physics", KNIGHTCORE_DEFAULT_THEATRICS.lower())

        # Unmigrated custom channel with only aesthetics.md falls back cleanly
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_repo = Path(tmpdir)
            custom_dir = tmp_repo / "channels" / "retro-brawler"
            custom_dir.mkdir(parents=True)
            (custom_dir / "aesthetics.md").write_text("# Retro Brawler\n- Arcade pacing.\n", encoding="utf-8")
            fallback_md = load_channel_theatrics_markdown("retro-brawler", repo_dir=tmp_repo)
            self.assertIn("Arcade pacing", fallback_md)

            # theatrics.md takes priority over aesthetics.md if both exist
            (custom_dir / "theatrics.md").write_text("# Retro Theatrics\n- Peer mischief.\n", encoding="utf-8")
            preferred_md = load_channel_theatrics_markdown("retro-brawler", repo_dir=tmp_repo)
            self.assertIn("Peer mischief", preferred_md)

    def test_03_knightcore_10_seeds_and_v1_to_v5_migration(self) -> None:
        self.assertEqual(KNIGHTCORE_STYLE_BIBLE_VERSION, "6.0.0-theatrics-styles")
        seeds = get_default_knightcore_seed_bank()
        self.assertEqual(len(seeds), 10)
        self.assertEqual(seeds[0]["id"], "kc-seed-01-poker-rpg")
        self.assertNotIn("in a basement", seeds[0]["text"].lower())
        self.assertEqual(seeds[-1]["id"], "kc-seed-10-leaf-blower-sabotage")

        # Legacy v5 seed bank (even without from_version) migrates to 10 v6 seeds while preserving custom seeds & disabled flags
        legacy_v5 = [
            {
                "id": "kc-seed-01-poker-rpg",
                "title": "Poker Table Rocket Launcher",
                "tag": "flagship",
                "enabled": False,
                "pinned_assets": ["rpg_prop"],
                "text": "Two friends playing poker in a basement -> Subject 1 pulls an RPG from under the table and shoots a rocket missile across the table at Subject 2.",
            },
            {
                "id": "kc-seed-02-bar-fist-break",
                "title": "Dive Bar Table Toss",
                "tag": "flagship",
                "enabled": True,
                "pinned_assets": [],
                "text": "Dive bar confrontation -> a patron swings a punch at Subject 1, who grabs him and throws him sliding across a bar table.",
            },
            {
                "id": "user-custom-seed",
                "title": "User Custom",
                "tag": "custom",
                "enabled": True,
                "pinned_assets": [],
                "text": "Subject 1 tries to balance a stack of pancakes on a skateboard.",
            },
        ]
        migrated, changed = upgrade_legacy_seed_bank(legacy_v5, from_version=None)
        self.assertTrue(changed)
        self.assertEqual(len(migrated), 11)
        self.assertEqual(migrated[0]["id"], "kc-seed-01-poker-rpg")
        self.assertFalse(migrated[0]["enabled"])
        self.assertEqual(migrated[0]["pinned_assets"], ["rpg_prop"])
        self.assertNotIn("in a basement", migrated[0]["text"].lower())
        self.assertEqual(migrated[-1]["id"], "user-custom-seed")

        # Intentionally emptied [] stays empty
        empty_res, empty_changed = upgrade_legacy_seed_bank([], from_version="5.0.0-aesthetic-profile")
        self.assertEqual(empty_res, [])
        self.assertFalse(empty_changed)

        # Custom-only seed bank stays untouched
        custom_only = [{"id": "seed_duel_2p", "enabled": True, "text": "Two knights in armor have an intense staring contest."}]
        kept, kept_changed = upgrade_legacy_seed_bank(custom_only, from_version=None)
        self.assertFalse(kept_changed)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["id"], "seed_duel_2p")

    def test_04_locations_bank_16_entries_crud_and_draw(self) -> None:
        locs = get_default_knightcore_locations()
        self.assertEqual(len(locs), 16)
        cats = {loc["category"] for loc in locs}
        self.assertEqual(cats, {"hangouts", "formal", "historical_wild", "urban_nostalgic"})

        added = apply_locations_action(
            locs,
            "add",
            {"id": "loc_bowling", "label": "Bowling Alley", "category": "hangouts", "text": "A retro bowling alley with shiny lanes."},
        )
        self.assertEqual(len(added), 17)
        self.assertEqual(added[0]["id"], "loc_bowling")

        toggled = apply_locations_action(added, "toggle", {"id": "loc_bowling", "enabled": False})
        self.assertFalse(toggled[0]["enabled"])

        updated = apply_locations_action(toggled, "update", {"id": "loc_bowling", "label": "Neon Bowling Alley"})
        self.assertEqual(updated[0]["label"], "Neon Bowling Alley")

        deleted = apply_locations_action(updated, "delete", {"id": "loc_bowling"})
        self.assertEqual(len(deleted), 16)

        rng = random.Random(123)
        drawn = draw_random_location(locs, last_location_id="kc-loc-01-wood-basement", rng=rng)
        self.assertEqual(drawn["enabled_count"], 16)
        self.assertNotEqual(drawn["location"]["id"], "kc-loc-01-wood-basement")

        distinct = draw_distinct_locations(locs, 5, avoid_location_ids=["kc-loc-02-messy-home-office"], rng=rng)
        self.assertEqual(len(distinct), 5)
        self.assertEqual(len({d["id"] for d in distinct}), 5)

        all_disabled = normalize_locations([{"id": "l1", "text": "A quiet porch.", "enabled": False}])
        with self.assertRaises(FilmsValidationError) as emp_ctx:
            draw_random_location(all_disabled)
        self.assertEqual(emp_ctx.exception.code, "EMPTY_LOCATION_BANK")
        self.assertEqual(emp_ctx.exception.status_code, 400)

    def test_05_render_profiles_base_30step_and_stage0_compatibility(self) -> None:
        self.assertEqual(VALID_COMPILER_BACKENDS, ("agy-local", "qwen3.8-27b", "gemini"))
        self.assertIn("base_30step", RENDER_PROFILE_REGISTRY)

        ref2va_profiles = list_render_profiles()
        self.assertEqual([p["profile_id"] for p in ref2va_profiles], ["realism_30step", "base_30step", "turbo_8step"])
        self.assertEqual(
            [p["profile_id"] for p in list_render_profiles(channel_kind="ref2va")],
            ["realism_30step", "base_30step", "turbo_8step"],
        )
        swap_profiles = list_render_profiles(channel_kind="character_swap")
        self.assertTrue(all(p["profile_id"].startswith("swap_") for p in swap_profiles))

        base_rp = resolve_render_profile("base_30step")
        self.assertEqual(base_rp["workflow_mode"], "final_30step_base")
        self.assertEqual(base_rp["steps"], 30)
        self.assertEqual(base_rp["sampler"], "res_multistep")
        self.assertEqual(base_rp["scheduler"], "beta")
        self.assertFalse(base_rp["use_realism_lora"])
        self.assertEqual(base_rp["realism_lora_strength"], 0.0)
        self.assertEqual(base_rp["realism_trigger_token"], "")

        with self.assertRaises(FilmsValidationError) as combo_ctx:
            resolve_render_profile("base_30step", use_realism_lora=True, strict=True)
        self.assertEqual(combo_ctx.exception.code, "FORBIDDEN_PROFILE_COMBO")
        self.assertEqual(combo_ctx.exception.status_code, 400)

        with self.assertRaises(FilmsValidationError) as str_ctx:
            resolve_render_profile("base_30step", realism_lora_strength=0.5, strict=True)
        self.assertEqual(str_ctx.exception.code, "FORBIDDEN_PROFILE_COMBO")
        self.assertEqual(str_ctx.exception.status_code, 400)

        styles = load_default_styles_bank(repo_dir=REPO_ROOT)

        # Empty enabled style bank fails fast
        all_off = apply_styles_action(styles, "toggle", {"id": "photorealistic", "enabled": False})
        all_off = apply_styles_action(all_off, "toggle", {"id": "ps2", "enabled": False})
        all_off = apply_styles_action(all_off, "toggle", {"id": "claymation", "enabled": False})
        with self.assertRaises(FilmsValidationError) as emp_style:
            resolve_stage0_style_and_render_profile(all_off, auto_profile=True)
        self.assertEqual(emp_style.exception.code, "EMPTY_STYLE_BANK")
        self.assertEqual(emp_style.exception.status_code, 400)

        # Locked realism_30step restricts to photorealistic only
        locked_real = resolve_stage0_style_and_render_profile(
            styles,
            requested_profile_id="realism_30step",
            clip_count=3,
            rng=random.Random(1),
        )
        self.assertFalse(locked_real["auto_resolved_profile"])
        self.assertEqual(locked_real["render_profile"]["profile_id"], "realism_30step")
        self.assertTrue(all(s["id"] == "photorealistic" for s in locked_real["clip_styles"]))

        # Locked realism_30step with photorealistic disabled -> 400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE
        no_photo = apply_styles_action(styles, "toggle", {"id": "photorealistic", "enabled": False})
        with self.assertRaises(FilmsValidationError) as inc_ctx:
            resolve_stage0_style_and_render_profile(no_photo, requested_profile_id="realism_30step")
        self.assertEqual(inc_ctx.exception.code, "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE")
        self.assertEqual(inc_ctx.exception.status_code, 400)

        # Locked realism_30step + requested ps2 -> 400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE
        with self.assertRaises(FilmsValidationError) as inc_req_ctx:
            resolve_stage0_style_and_render_profile(styles, requested_profile_id="realism_30step", requested_style_id="ps2")
        self.assertEqual(inc_req_ctx.exception.code, "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE")

        # Auto profile mode: ps2 or claymation resolves to base_30step; photorealistic resolves to realism_30step
        auto_ps2 = resolve_stage0_style_and_render_profile(styles, auto_profile=True, requested_style_id="ps2")
        self.assertTrue(auto_ps2["auto_resolved_profile"])
        self.assertEqual(auto_ps2["render_profile"]["profile_id"], "base_30step")
        self.assertFalse(auto_ps2["render_profile"]["use_realism_lora"])

        auto_photo = resolve_stage0_style_and_render_profile(styles, requested_profile_id="auto", requested_style_id="photorealistic")
        self.assertTrue(auto_photo["auto_resolved_profile"])
        self.assertEqual(auto_photo["render_profile"]["profile_id"], "realism_30step")

        # Episode-level coherence: 3-clip auto draw with mixed styles resolves to base_30step
        auto_multi = resolve_stage0_style_and_render_profile(
            styles,
            auto_profile=True,
            clip_count=3,
            same_style_per_episode=False,
            rng=random.Random(7),
        )
        self.assertTrue(any(s["id"] != "photorealistic" for s in auto_multi["clip_styles"]))
        self.assertEqual(auto_multi["render_profile"]["profile_id"], "base_30step")

    def test_06_rolling_history_bounds_0600_and_corruption_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {"PLATODOOM_CONFIG_DIR": tmpdir}
            initial = load_channel_rolling_history("knightcore", env=env)
            self.assertEqual(initial["recent_actions"], [])
            self.assertEqual(initial["recent_locations"], [])
            self.assertIsNone(initial["corrupt_warning"])

            # Append 35 entries -> capped at 30 newest
            for idx in range(35):
                append_channel_rolling_history(
                    "knightcore",
                    action_entries=[{"tag": f"act-{idx}", "props_used": [f"prop-{idx}"]}],
                    location_entries=[{"tag": f"loc-{idx}"}],
                    env=env,
                )
            loaded = load_channel_rolling_history("knightcore", env=env)
            self.assertEqual(len(loaded["recent_actions"]), MAX_ROLLING_HISTORY_ENTRIES)
            self.assertEqual(len(loaded["recent_locations"]), MAX_ROLLING_HISTORY_ENTRIES)
            self.assertEqual(loaded["recent_actions"][0]["tag"], "act-5")
            self.assertEqual(loaded["recent_actions"][-1]["tag"], "act-34")

            hist_path = resolve_channel_history_path("knightcore", env=env)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(hist_path.stat().st_mode), 0o600)

            # Enforce <= 256 KiB cap on oversized entries
            big_blob = "x" * 20000
            for idx in range(20):
                append_channel_rolling_history(
                    "knightcore",
                    action_entries=[{"tag": f"big-{idx}", "summary": big_blob}],
                    env=env,
                )
            self.assertLessEqual(hist_path.stat().st_size, MAX_ROLLING_HISTORY_BYTES)

            # Corrupt JSON logs warning & recovers cleanly without crashing
            hist_path.write_text("{corrupt-json", encoding="utf-8")
            corrupt_loaded = load_channel_rolling_history("knightcore", env=env)
            self.assertIsNotNone(corrupt_loaded["corrupt_warning"])
            self.assertEqual(corrupt_loaded["recent_actions"], [])

            with self.assertRaises(FilmsValidationError) as strict_ctx:
                load_channel_rolling_history("knightcore", env=env, strict_corrupt=True)
            self.assertEqual(strict_ctx.exception.code, "CORRUPT_CHANNEL_HISTORY")

            recovered = append_channel_rolling_history(
                "knightcore",
                action_entries=[{"tag": "fresh-after-corrupt"}],
                env=env,
            )
            self.assertEqual([e["tag"] for e in recovered["recent_actions"]], ["fresh-after-corrupt"])
            self.assertIsNone(load_channel_rolling_history("knightcore", env=env)["corrupt_warning"])

    def test_07_format_ref2va_prompt_style_opening_retention_and_manifest_provenance(self) -> None:
        refs = [
            {"kind": "person", "category": "people", "name": "alice.png", "picture_slot": 1},
            {"kind": "person", "category": "people", "name": "bob.png", "picture_slot": 2},
        ]
        ps2_opening = "The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting."
        base_rp = resolve_render_profile("base_30step")

        prompt = format_ref2va_prompt(
            detailed_description="[Shot 1] r34l1sm <Subject 1> blasts <Subject 2> with a giant tuba.",
            overall_soundscape="r34l1sm Loud brass horn blast.",
            references=refs,
            render_profile=base_rp,
            music_mode="native_music_allowed",
            non_diegetic_music="r34l1sm none",
            style_opening=ps2_opening,
            person_retention_marker="partially_preserved",
        )
        self.assertNotIn("r34l1sm", prompt.lower())
        self.assertIn(f"detailed_description:\n{ps2_opening} [Shot 1]", prompt)
        # Fallback summary is derived BEFORE prepending style_opening
        summary_block = prompt.split("summary:\n", 1)[1].split("\n\nretention_analysis:", 1)[0]
        self.assertNotIn("PlayStation 2", summary_block)
        self.assertIn("<Subject 1> (appears in [Shot 1]): partially_preserved.", prompt)
        self.assertIn("<Subject 2> (appears in [Shot 1]): partially_preserved.", prompt)

        # Duplicate style_opening injection is idempotent
        prompt_dedup = format_ref2va_prompt(
            detailed_description=f"{ps2_opening} [Shot 1] <Subject 1> blasts <Subject 2>.",
            overall_soundscape="Brass blast.",
            references=refs,
            render_profile=base_rp,
            style_opening=ps2_opening,
            person_retention_marker="partially_preserved",
        )
        self.assertEqual(prompt_dedup.count(ps2_opening), 1)

        # Validate episode manifest preserves all Stage 0-2 provenance keys and base_30step
        manifest = {
            "episode_id": "ep_fs010_test",
            "channel_id": "knightcore",
            "render_profile": {"profile_id": "base_30step"},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "prompt": prompt,
                    "references": [
                        {"kind": "person", "category": "people", "name": "alice.png", "object_path": "refs/people/alice.png"},
                        {"kind": "person", "category": "people", "name": "bob.png", "object_path": "refs/people/bob.png"},
                    ],
                    "style_id": "ps2",
                    "style_label": "PS2 3D CG",
                    "style_opening": ps2_opening,
                    "person_retention_marker": "partially_preserved",
                    "action_source": "writer",
                    "source_seed_id": None,
                    "action_tag": "tuba ambush",
                    "location_source": "writer",
                    "source_location_id": None,
                    "location_tag": "stone castle",
                    "location_locked_by_set_ref": False,
                    "camera_style_id": "kc-cam-angled-34",
                    "camera_style_label": "Handheld 3/4 Angled View",
                    "resolved_render_profile": "base_30step",
                    "writer_backend": "gemini",
                    "action_writer_latency_ms": 142.5,
                    "location_writer_latency_ms": 118.2,
                }
            ],
            "compiler_telemetry": {
                "backend": "gemini",
                "writer_backend": "gemini",
                "action_writer_latency_ms": 142.5,
                "location_writer_latency_ms": 118.2,
                "resolved_render_profile": "base_30step",
                "style_ids": ["ps2"],
                "history_corrupt_warning": None,
                "writer_retries": 0,
            },
        }
        validated = validate_episode_manifest(manifest, strict_profile=True)
        clip0 = validated["clips"][0]
        self.assertEqual(clip0["style_id"], "ps2")
        self.assertEqual(clip0["person_retention_marker"], "partially_preserved")
        self.assertEqual(clip0["action_source"], "writer")
        self.assertIsNone(clip0["source_seed_id"])
        self.assertEqual(clip0["location_tag"], "stone castle")
        self.assertFalse(clip0["location_locked_by_set_ref"])
        self.assertEqual(clip0["writer_backend"], "gemini")
        self.assertEqual(validated["render_profile"]["profile_id"], "base_30step")
        self.assertEqual(validated["compiler_telemetry"]["style_ids"], ["ps2"])
        self.assertEqual(validated["compiler_telemetry"]["writer_retries"], 0)

    def test_08_config_defaults_preferences_and_default_manifest(self) -> None:
        kc_cfg = DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]
        for key in ("theatrics_markdown", "locations", "styles", "action_source", "location_source", "last_random_location_id"):
            self.assertIn(key, kc_cfg)

        with tempfile.TemporaryDirectory() as tmpdir:
            env = {"PLATODOOM_CONFIG_DIR": tmpdir}
            prefs = get_channel_preferences(KNIGHTCORE_CHANNEL_ID, env=env)
            self.assertEqual(len(prefs["seed_bank"]), 10)
            self.assertEqual(len(prefs["locations"]), 16)
            self.assertEqual([s["id"] for s in prefs["styles"]], ["photorealistic", "ps2", "claymation"])
            self.assertEqual(prefs["action_source"], "writer")
            self.assertEqual(prefs["location_source"], "writer")

            updated = save_channel_preferences(
                {
                    "compiler_backend": "gemini",
                    "render_profile": "base_30step",
                    "action_source": "seed_bank",
                    "location_source": "location_bank",
                },
                channel_id=KNIGHTCORE_CHANNEL_ID,
                env=env,
            )
            self.assertEqual(updated["compiler_backend"], "gemini")
            self.assertEqual(updated["render_profile"], "base_30step")
            self.assertEqual(updated["action_source"], "seed_bank")
            self.assertEqual(updated["location_source"], "location_bank")

            manifest = build_default_channel_manifest(KNIGHTCORE_CHANNEL_ID, env=env)
            self.assertIn("theatrics_markdown", manifest)
            self.assertEqual(len(manifest["locations"]), 16)
            self.assertEqual(len(manifest["styles"]), 3)
            self.assertEqual(manifest["sticky_render_profile"]["profile_id"], "base_30step")


if __name__ == "__main__":
    unittest.main()
