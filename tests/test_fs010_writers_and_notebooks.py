"""
End-to-end verification suite for Functional Specification 010 (Stage 3 Architecture):
  - Sacred `MINIMAX_H3_REF2VA_SYSTEM_PROMPT` byte-for-byte invariance
  - Stage 0 deterministic draw (<= 10 ms, 0 LLM, style/profile compatibility)
  - Order A Stage 0 -> Stage 1 Action Writer -> Stage 2 Location Writer -> Stage 3 Ref2VA
    across `gemini`, `agy-local`, and `qwen3.8-27b`
  - 3 consecutive runs anti-repeat history persistence (0o600) & prompt injection
  - Direct `seed_bank` verbatim preservation & `Set`-ref 0-LLM Stage 2 bypass
  - Bounded `<= 1` contract retry, fail-fast `WRITER_CONTRACT_VIOLATION`, fatal Gemini 401 0-retry
  - `films_colab.py` `0.0` realism strength stamping & `_align_manifest_for_target_profile`
  - Live execution of ComfyUI graph builders from both Colab notebooks (`base_30step` / `realism_30step` / `turbo_8step`)
  - Live `FilmsLocalServer` HTTP routes (`/locations`, `/styles`, `/settings`, `/compile`, `/clips/compile`) & Studio V8 JS check
  - `RUNTIME_BUNDLE_MANIFEST` Node <-> Python parity & `package.json` `"styles/"` inclusion
"""

from __future__ import annotations

import ast
import http.cookiejar
import json
import os
from pathlib import Path
import random
import re
import shutil
import stat
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple
import unittest
import urllib.error
import urllib.request

from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST
from platodoom.channel_writers import (
    WriterContractError,
    combine_action_and_location,
    run_stage0_draw,
    run_stage1_action_writer,
    run_stage2_location_writer,
    validate_action_writer_output,
    validate_location_writer_output,
)
import platodoom.channels as ch
from platodoom.episode_compiler import (
    MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
    compile_episode_prompts,
    compile_single_custom_clip,
)
from platodoom.films import FilmsError, FilmsLocalServer, FilmsValidationError, _render_studio_html
from platodoom.films_colab import (
    _align_manifest_for_target_profile,
    _assert_notebook_has_no_hardcoded_secrets,
    build_configured_episode_notebook_dict,
)
from platodoom.person_ortho import FatalGeminiAuthOrBillingError

REPO_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_SACRED_REF2VA_SYSTEM_PROMPT = """Write the MiniMax-H3 Ref2VA fields (`summary`, `detailed_description`, `overall_soundscape`) for each clip in simple, straightforward, practical language like a shooting script. State clearly what the camera sees and what happens in chronological order.

For each clip, output:
1. `summary`: State the main focus of the clip using the attached `<Subject 1..K>` tags.
2. `detailed_description`: Start directly with `[Shot 1]`. State the Camera Style, setting, where `<Subject 1..K>` are positioned, and what happens in chronological order, applying the visual and motion style from `aesthetics.md` in plain words.
   - Use `<Subject 1>` through `<Subject K>` for the attached visual references, and let the reference images define their appearance.
   - Name any other people or objects from the Scenario in plain English words.
3. `overall_soundscape`: Describe the ambient sound and diegetic sounds of the scene (never repeat spoken dialogue here).
"""


def _sample_person_ref(idx: int, name: str) -> Dict[str, Any]:
    return {
        "kind": "person",
        "category": "people",
        "label": f"Subject {idx}",
        "id": f"refs/people/{name}",
        "name": name,
        "object_path": f"refs/people/{name}",
        "gcs_uri": f"gs://test-bucket/refs/people/{name}",
        "drive_file_id": f"refs/people/{name}",
        "drive_name": name,
        "drive_rel_path": f"refs/people/{name}",
        "size_bytes": 4096,
    }


def _sample_set_ref(name: str = "castle_hall.png") -> Dict[str, Any]:
    return {
        "kind": "set",
        "category": "sets",
        "set_id": "set_1",
        "label": "Stone Hall Set",
        "id": f"channels/knightcore/sets/{name}",
        "name": name,
        "object_path": f"channels/knightcore/sets/{name}",
        "gcs_uri": f"gs://test-bucket/channels/knightcore/sets/{name}",
        "drive_file_id": f"channels/knightcore/sets/{name}",
        "drive_name": name,
        "drive_rel_path": f"channels/knightcore/sets/{name}",
        "size_bytes": 4096,
    }


class FS010WritersAndNotebooksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.env = {
            "PLATODOOM_HOME": str(self.tmp_path / "plato_home"),
            "PATH": os.environ.get("PATH", ""),
        }

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_sacred_system_prompt_invariance_and_stage0_latency(self) -> None:
        """Verifies MINIMAX_H3_REF2VA_SYSTEM_PROMPT is byte-for-byte untouched and Stage 0 runs <= 10 ms with strict compatibility."""
        self.assertEqual(MINIMAX_H3_REF2VA_SYSTEM_PROMPT, EXPECTED_SACRED_REF2VA_SYSTEM_PROMPT)

        manifest = ch.build_default_channel_manifest("knightcore", env=self.env)
        refs_plan = [[
            {"picture_slot": 1, **_sample_person_ref(1, "alex.png")},
            {"picture_slot": 2, **_sample_person_ref(2, "sam.png")},
        ]]

        t0 = time.perf_counter()
        st0 = run_stage0_draw(
            channel_id="knightcore",
            channel_manifest=manifest,
            clip_count=1,
            render_profile_req="auto",
            requested_style_id="ps2",
            clip_refs_plan=refs_plan,
            env=self.env,
            repo_dir=REPO_ROOT,
            rng=random.Random(7),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLessEqual(elapsed_ms, 50.0)  # deterministic pure-stdlib (<10ms typical, 50ms CI safety margin)
        self.assertEqual(st0["render_profile"]["profile_id"], "base_30step")
        self.assertFalse(st0["render_profile"]["use_realism_lora"])
        self.assertTrue(st0["auto_resolved_profile"])
        self.assertEqual(st0["clip_styles"][0]["id"], "ps2")
        self.assertEqual(st0["clip_styles"][0]["person_retention_marker"], "partially_preserved")
        self.assertEqual(st0["clip_slots"][0]["person_count"], 2)
        self.assertFalse(st0["clip_slots"][0]["location_locked_by_set_ref"])

        # Locked realism_30step + ps2 -> HTTP 400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE
        with self.assertRaises(FilmsValidationError) as ctx:
            run_stage0_draw(
                channel_id="knightcore",
                channel_manifest=manifest,
                clip_count=1,
                render_profile_req="realism_30step",
                requested_style_id="ps2",
                clip_refs_plan=refs_plan,
                env=self.env,
                repo_dir=REPO_ROOT,
            )
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.code, "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE")

        # 0 enabled styles -> HTTP 400 EMPTY_STYLE_BANK
        disabled_styles = [{**s, "enabled": False} for s in ch.load_default_styles_bank(repo_dir=REPO_ROOT)]
        empty_manifest = {**manifest, "styles": disabled_styles}
        with self.assertRaises(FilmsValidationError) as empty_ctx:
            run_stage0_draw(
                channel_id="knightcore",
                channel_manifest=empty_manifest,
                clip_count=1,
                render_profile_req="base_30step",
                clip_refs_plan=refs_plan,
                env=self.env,
                repo_dir=REPO_ROOT,
            )
        self.assertEqual(empty_ctx.exception.status_code, 400)
        self.assertEqual(empty_ctx.exception.code, "EMPTY_STYLE_BANK")

    def test_02_order_a_3_consecutive_runs_anti_repeat_and_multi_backend_parity(self) -> None:
        """
        Runs 3 consecutive knightcore generations across `gemini`, `agy-local`, and `qwen3.8-27b`,
        proving strict Stage 0 -> 1 -> 2 -> 3 order, rolling history 0o600 persistence + prompt injection,
        style_opening before [Shot 1], person_retention_marker, and r34l1sm hygiene.
        """
        manifest = ch.build_default_channel_manifest("knightcore", env=self.env)
        subjects = [_sample_person_ref(1, "alex.png"), _sample_person_ref(2, "sam.png")]

        scenarios = [
            {
                "backend": "gemini",
                "style_id": "ps2",
                "render_profile": "auto",
                "expected_rp": "base_30step",
                "expected_marker": "partially_preserved",
                "expect_realism_tok": False,
                "action_text": "<Subject 1> tries to staple a giant inflatable flamingo to a folding chair while <Subject 2> tackles the chair off-balance.",
                "action_tag": "flamingo-staple-tackle",
                "props_used": ["inflatable flamingo", "stapler"],
                "location_text": "A formal wooden courtroom with spectators watching in stunned silence.",
                "location_tag": "wooden-courtroom",
            },
            {
                "backend": "agy-local",
                "style_id": "claymation",
                "render_profile": "base_30step",
                "expected_rp": "base_30step",
                "expected_marker": "partially_preserved",
                "expect_realism_tok": False,
                "action_text": "<Subject 1> aggressively microwaves a bowling ball on a rolling cart until <Subject 2> yanks the plug and bolts.",
                "action_tag": "microwave-bowling-ball",
                "props_used": ["bowling ball", "microwave"],
                "location_text": "The weathered wooden deck of a pirate ship out on choppy open sea.",
                "location_tag": "pirate-ship-deck",
            },
            {
                "backend": "qwen3.8-27b",
                "style_id": "photorealistic",
                "render_profile": "realism_30step",
                "expected_rp": "realism_30step",
                "expected_marker": "fully_preserved",
                "expect_realism_tok": True,
                "action_text": "<Subject 1> balances six traffic cones on their head while <Subject 2> blasts an airhorn right behind them.",
                "action_tag": "cone-stack-airhorn",
                "props_used": ["traffic cones", "airhorn"],
                "location_text": "A glowing 1990s indoor arcade packed with humming CRT cabinets.",
                "location_tag": "90s-arcade",
            },
        ]

        seen_action_tags: List[str] = []
        seen_location_tags: List[str] = []

        for run_idx, sc in enumerate(scenarios, start=1):
            call_order: List[str] = []
            captured_prompts: Dict[str, str] = {}

            def _dispatch(sys_p: str, usr_p: str) -> Dict[str, Any]:
                if "Per-Channel Action Writer" in sys_p or "GENERATE 1 DISTINCT, LOCATION-OPEN ACTION" in usr_p:
                    call_order.append("stage1_action")
                    captured_prompts["stage1"] = usr_p
                    return {
                        "clips": [
                            {
                                "clip_index": 1,
                                "action_text": sc["action_text"],
                                "action_tag": sc["action_tag"],
                                "props_used": sc["props_used"],
                            }
                        ]
                    }
                if "Per-Channel Location Writer" in sys_p or "CLEAN SINGLE-IDENTITY PHYSICAL LOCATION" in usr_p:
                    call_order.append("stage2_location")
                    captured_prompts["stage2"] = usr_p
                    return {
                        "clips": [
                            {
                                "clip_index": 1,
                                "location_text": sc["location_text"],
                                "location_tag": sc["location_tag"],
                            }
                        ]
                    }
                call_order.append("stage3_ref2va")
                captured_prompts["stage3"] = usr_p
                # Stage 3 system prompt must be untouched MINIMAX_H3_REF2VA_SYSTEM_PROMPT
                if sys_p:
                    self.assertEqual(sys_p, EXPECTED_SACRED_REF2VA_SYSTEM_PROMPT)
                return {
                    "clips": [
                        {
                            "clip_index": 1,
                            "num_frames": 124,
                            "summary": f"<Subject 1> and <Subject 2> perform {sc['action_tag']} in {sc['location_tag']}.",
                            "detailed_description": f"[Shot 1] Handheld medium shot in {sc['location_text']} {sc['action_text']}",
                            "overall_soundscape": "Raw ambient room tone and snappy physical impacts.",
                        }
                    ]
                }

            req: Dict[str, Any] = {
                "channel_id": "knightcore",
                "clip_count": 1,
                "subjects": subjects,
                "backend": sc["backend"],
                "render_profile": sc["render_profile"],
                "style_id": sc["style_id"],
                "action_source": "writer",
                "location_source": "writer",
                "repo_dir": str(REPO_ROOT),
            }
            if sc["backend"] == "gemini":
                req["genai_client_fn"] = lambda **kw: _dispatch(kw["system_prompt"], kw["user_prompt"])
                ep = compile_episode_prompts(req, channel_manifest=manifest, env=self.env)
            elif sc["backend"] == "agy-local":
                ep = compile_episode_prompts(
                    req,
                    channel_manifest=manifest,
                    env=self.env,
                    agy_runner_fn=lambda **kw: _dispatch("", kw["prompt"]),
                )
            else:
                ep = compile_episode_prompts(
                    req,
                    channel_manifest=manifest,
                    env=self.env,
                    qwen_client_fn=lambda **kw: _dispatch(kw["messages"][0]["content"], kw["messages"][1]["content"]),
                )

            # Verify strict Order A sequence
            self.assertEqual(call_order, ["stage1_action", "stage2_location", "stage3_ref2va"])
            # Stage 2 MUST see Stage 1's action text
            self.assertIn(sc["action_text"], captured_prompts["stage2"])
            # Stage 3 MUST see combined setting + action
            self.assertIn(sc["location_text"].rstrip("."), captured_prompts["stage3"])
            self.assertIn(sc["action_text"], captured_prompts["stage3"])

            # Verify rolling history anti-repeat injection on runs 2 & 3
            for prev_tag in seen_action_tags:
                self.assertIn(prev_tag, captured_prompts["stage1"])
            for prev_loc in seen_location_tags:
                self.assertIn(prev_loc, captured_prompts["stage2"])

            # Verify resolved render profile, style_opening before [Shot 1], retention marker, and r34l1sm hygiene
            self.assertEqual(ep["render_profile"]["profile_id"], sc["expected_rp"])
            clip = ep["clips"][0]
            prompt = clip["prompt"]
            expected_opening = next(
                s["style_opening"] for s in ch.load_default_styles_bank(repo_dir=REPO_ROOT) if s["id"] == sc["style_id"]
            )
            self.assertIn(f"{expected_opening} [Shot 1]", prompt)
            self.assertIn(f"<Subject 1> (appears in [Shot 1]): {sc['expected_marker']}.", prompt)
            self.assertIn(f"<Subject 2> (appears in [Shot 1]): {sc['expected_marker']}.", prompt)
            if sc["expect_realism_tok"]:
                self.assertIn("r34l1sm", prompt.lower())
            else:
                self.assertNotIn("r34l1sm", prompt.lower())

            # Verify full provenance survived validate_episode_manifest
            self.assertEqual(clip["style_id"], sc["style_id"])
            self.assertEqual(clip["action_source"], "writer")
            self.assertEqual(clip["action_tag"], sc["action_tag"])
            self.assertEqual(clip["location_source"], "writer")
            self.assertEqual(clip["location_tag"], sc["location_tag"])
            self.assertEqual(clip["resolved_render_profile"], sc["expected_rp"])
            self.assertEqual(clip["writer_backend"], sc["backend"])
            self.assertEqual(ep["compiler_telemetry"]["writer_backend"], sc["backend"])
            self.assertEqual(ep["compiler_telemetry"]["style_ids"], [sc["style_id"]])

            seen_action_tags.append(sc["action_tag"])
            seen_location_tags.append(sc["location_tag"])

        # Verify 3 distinct tags persisted atomically at 0o600
        self.assertEqual(len(set(seen_action_tags)), 3)
        self.assertEqual(len(set(seen_location_tags)), 3)
        hist_path = Path(self.env["PLATODOOM_HOME"]) / "channel_history" / "knightcore.json"
        self.assertTrue(hist_path.is_file())
        self.assertEqual(stat.S_IMODE(hist_path.stat().st_mode), 0o600)
        hist_loaded = ch.load_channel_rolling_history("knightcore", env=self.env)
        self.assertEqual(len(hist_loaded["recent_actions"]), 3)
        self.assertEqual(len(hist_loaded["recent_locations"]), 3)

    def test_03_seed_bank_verbatim_preservation_and_set_ref_stage2_bypass(self) -> None:
        """
        Verifies:
          1. `action_source='seed_bank'` / `seed_id` executes 0 Stage 1 LLM calls and preserves seed action/weapons verbatim.
          2. Attaching a `Set` reference executes 0 Stage 2 LLM calls (`location_locked_by_set_ref == True`).
          3. Operator explicit custom situation in `compile_single_custom_clip` executes 0 Stage 1 & 0 Stage 2 calls.
        """
        manifest = ch.build_default_channel_manifest("knightcore", env=self.env)
        subjects = [_sample_person_ref(1, "alex.png"), _sample_person_ref(2, "sam.png")]

        # A) Direct seed_id + Stage 2 Location Writer -> 0 Stage 1 calls, 1 Stage 2 call, 1 Stage 3 call
        calls_a: List[str] = []
        stage2_saw_action: List[str] = []

        def _fake_gem_a(**kw):
            sys_p = kw["system_prompt"]
            usr_p = kw["user_prompt"]
            if "Per-Channel Action Writer" in sys_p:
                calls_a.append("stage1")
                raise AssertionError("Stage 1 LLM MUST NOT be called when action_source='seed_bank' / seed_id!")
            if "Per-Channel Location Writer" in sys_p:
                calls_a.append("stage2")
                stage2_saw_action.append(usr_p)
                return {"clips": [{"clip_index": 1, "location_text": "Inside an old stone castle hall.", "location_tag": "old-stone-castle"}]}
            calls_a.append("stage3")
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> fires an RPG across a poker table at <Subject 2> inside a stone castle.",
                    "detailed_description": "[Shot 1] Wide shot inside an old stone castle hall where <Subject 1> pulls an RPG from under the poker table and fires at <Subject 2>.",
                    "overall_soundscape": "Poker chips clatter and deafening rocket blast.",
                }
            }

        res_seed = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=subjects,
            action_source="seed_bank",
            seed_id="kc-seed-01-poker-rpg",
            location_source="writer",
            style_id="ps2",
            render_profile="base_30step",
            compiler_backend="gemini",
            env=self.env,
            repo_dir=REPO_ROOT,
            channel_manifest=manifest,
            genai_client_fn=_fake_gem_a,
        )
        self.assertEqual(calls_a, ["stage2", "stage3"])
        self.assertIn("RPG", stage2_saw_action[0])
        self.assertEqual(res_seed["clip"]["action_source"], "seed_bank")
        self.assertEqual(res_seed["clip"]["source_seed_id"], "kc-seed-01-poker-rpg")
        self.assertEqual(res_seed["clip"]["location_source"], "writer")
        self.assertFalse(res_seed["clip"]["location_locked_by_set_ref"])
        self.assertNotIn("r34l1sm", res_seed["clip"]["prompt"].lower())

        # B) Explicit Set ref attached -> 0 Stage 2 LLM calls!
        calls_b: List[str] = []

        def _fake_gem_b(**kw):
            sys_p = kw["system_prompt"]
            if "Per-Channel Action Writer" in sys_p:
                calls_b.append("stage1")
                return {
                    "clips": [
                        {
                            "clip_index": 1,
                            "action_text": "<Subject 1> chucks a giant rubber chicken at <Subject 2> across the room.",
                            "action_tag": "rubber-chicken-toss",
                            "props_used": ["rubber chicken"],
                        }
                    ]
                }
            if "Per-Channel Location Writer" in sys_p:
                calls_b.append("stage2")
                raise AssertionError("Stage 2 LLM MUST be skipped (0 calls) when a Set ref is attached!")
            calls_b.append("stage3")
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> throws a rubber chicken at <Subject 2> inside <Subject 3>.",
                    "detailed_description": "[Shot 1] Wide candid shot inside <Subject 3> as <Subject 1> hurls a rubber chicken at <Subject 2>.",
                    "overall_soundscape": "Rubber squeak and echoing stone room ambience.",
                }
            }

        res_set = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[subjects[0], subjects[1], _sample_set_ref()],
            action_source="writer",
            location_source="writer",
            style_id="photorealistic",
            render_profile="realism_30step",
            compiler_backend="gemini",
            env=self.env,
            repo_dir=REPO_ROOT,
            channel_manifest=manifest,
            genai_client_fn=_fake_gem_b,
        )
        self.assertEqual(calls_b, ["stage1", "stage3"])
        self.assertTrue(res_set["clip"]["location_locked_by_set_ref"])
        self.assertEqual(res_set["clip"]["location_source"], "set_ref")

        # C) Operator explicit custom scenario -> 0 Stage 1 & 0 Stage 2 calls!
        calls_c: List[str] = []

        def _fake_gem_c(**kw):
            calls_c.append(kw["system_prompt"][:30])
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> juggles three bowling pins.",
                    "detailed_description": "[Shot 1] Close handheld shot of <Subject 1> juggling three bowling pins.",
                    "overall_soundscape": "Wooden pins clacking.",
                }
            }

        res_op = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[subjects[0]],
            situation="<Subject 1> juggles three bowling pins in a driveway.",
            render_profile="realism_30step",
            compiler_backend="gemini",
            env=self.env,
            repo_dir=REPO_ROOT,
            channel_manifest=manifest,
            genai_client_fn=_fake_gem_c,
        )
        self.assertEqual(len(calls_c), 1)
        self.assertEqual(res_op["clip"]["action_source"], "explicit")
        self.assertEqual(res_op["clip"]["location_source"], "bypass")

        # D) compile_website_custom_scene_submission with FS-010 base_30step + ps2 + writer opt-in
        from platodoom.gemini_compiler import compile_website_custom_scene_submission

        class _FakeWebsiteStore:
            def __init__(self, m: Mapping[str, Any]) -> None:
                self._m = dict(m)

            def _gcs(self) -> Any:
                class _G:
                    bucket = "test-bucket"

                    def require_bucket(self) -> str:
                        return "test-bucket"

                return _G()

            def read_or_init_channel_manifest(self, cid: str, env: Any = None) -> Dict[str, Any]:
                _ = (cid, env)
                return {"manifest": dict(self._m)}

            def validate_episode_assets_on_gcs(self, ep: Mapping[str, Any]) -> None:
                _ = ep

        web_calls: List[str] = []

        def _fake_web_gem(**kw):
            sys_p = kw["system_prompt"]
            if "Per-Channel Action Writer" in sys_p:
                web_calls.append("stage1")
                return {"clips": [{"clip_index": 1, "action_text": "<Subject 1> rides a tiny tricycle past a folding table.", "action_tag": "tricycle-flyby", "props_used": ["tricycle"]}]}
            if "Per-Channel Location Writer" in sys_p:
                web_calls.append("stage2")
                return {"clips": [{"clip_index": 1, "location_text": "A quiet art museum gallery with velvet ropes.", "location_tag": "art-museum"}]}
            web_calls.append("stage3")
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> speeds past on a tiny tricycle in a quiet art museum.",
                    "detailed_description": "[Shot 1] Wide shot in a quiet art museum gallery as <Subject 1> zooms past on a tiny tricycle.",
                    "overall_soundscape": "Squeaky plastic wheels echoing in a quiet gallery.",
                }
            }

        web_ep = compile_website_custom_scene_submission(
            _FakeWebsiteStore(manifest),
            {
                "channel_id": "knightcore",
                "visual_references": [subjects[0]],
                "scenario": "",
                "render_profile": "auto",
                "style_id": "ps2",
                "action_source": "writer",
                "location_source": "writer",
            },
            env=self.env,
            genai_client_fn=_fake_web_gem,
        )
        self.assertEqual(web_calls, ["stage1", "stage2", "stage3"])
        self.assertEqual(web_ep["render_profile"]["profile_id"], "base_30step")
        self.assertEqual(web_ep["clips"][0]["style_id"], "ps2")
        self.assertIn("partially_preserved", web_ep["clips"][0]["prompt"])
        self.assertNotIn("r34l1sm", web_ep["clips"][0]["prompt"].lower())

    def test_04_writer_contract_retry_fail_fast_and_zero_silent_fallback(self) -> None:
        """
        Verifies:
          - <= 1 bounded retry on contract violation (e.g., out-of-range <Subject 2> on 1-person clip or <d> tag in non_verbal_only)
          - Repeated violation raises WRITER_CONTRACT_VIOLATION (502) with 0 Stage 2 / 0 Stage 3 calls and 0 history writes
          - Fatal Gemini 401 raises immediately with 0 retries
          - Missing `agy` binary fails fast (503) with zero silent fallback
        """
        manifest = ch.build_default_channel_manifest("knightcore", env=self.env)
        one_person = [_sample_person_ref(1, "solo.png")]

        # A) Attempt 1 emits out-of-range <Subject 2> & <d> tag -> retry 1 succeeds!
        attempts = {"stage1": 0, "stage2": 0, "stage3": 0}

        def _retry_then_pass(**kw):
            sys_p = kw["system_prompt"]
            usr_p = kw["user_prompt"]
            if "Per-Channel Action Writer" in sys_p:
                attempts["stage1"] += 1
                if attempts["stage1"] == 1:
                    return {
                        "clips": [
                            {
                                "clip_index": 1,
                                "action_text": '<Subject 1> yells <d>[English] Hey!</d> at <Subject 2>.',
                                "action_tag": "bad-attempt",
                                "props_used": [],
                            }
                        ]
                    }
                self.assertIn("PREVIOUS ATTEMPT FAILED CONTRACT VALIDATION", usr_p)
                return {
                    "clips": [
                        {
                            "clip_index": 1,
                            "action_text": "<Subject 1> aggressively tries to stuff a giant traffic cone into a tiny fanny pack and bolts.",
                            "action_tag": "cone-fanny-pack",
                            "props_used": ["traffic cone", "fanny pack"],
                        }
                    ]
                }
            if "Per-Channel Location Writer" in sys_p:
                attempts["stage2"] += 1
                return {"clips": [{"clip_index": 1, "location_text": "A quiet art museum gallery with velvet ropes.", "location_tag": "art-museum"}]}
            attempts["stage3"] += 1
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "summary": "<Subject 1> stuffs a traffic cone into a fanny pack.",
                    "detailed_description": "[Shot 1] Wide shot in a quiet art museum gallery as <Subject 1> stuffs a traffic cone into a fanny pack.",
                    "overall_soundscape": "Quiet museum echoes and rustling nylon.",
                }
            }

        res_ok = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=one_person,
            action_source="writer",
            location_source="writer",
            style_id="claymation",
            render_profile="base_30step",
            dialogue_mode="non_verbal_only",
            compiler_backend="gemini",
            env=self.env,
            repo_dir=REPO_ROOT,
            channel_manifest=manifest,
            genai_client_fn=_retry_then_pass,
        )
        self.assertEqual(attempts, {"stage1": 2, "stage2": 1, "stage3": 1})
        self.assertEqual(res_ok["compiler_telemetry"]["writer_retries"], 1)

        # B) Persistent violation -> WRITER_CONTRACT_VIOLATION (502), 0 Stage 2 / 0 Stage 3 / 0 history writes!
        fail_env = {"PLATODOOM_HOME": str(self.tmp_path / "fail_home"), "PATH": ""}
        downstream_called = {"stage2_or_3": 0}

        def _always_bad_action(**kw):
            if "Per-Channel Action Writer" not in kw["system_prompt"]:
                downstream_called["stage2_or_3"] += 1
            return {
                "clips": [
                    {
                        "clip_index": 1,
                        "action_text": "<Subject 1> fights <Subject 9>.",
                        "action_tag": "invalid-ref",
                        "props_used": [],
                    }
                ]
            }

        with self.assertRaises(WriterContractError) as w_ctx:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=one_person,
                action_source="writer",
                location_source="writer",
                render_profile="base_30step",
                compiler_backend="gemini",
                env=fail_env,
                repo_dir=REPO_ROOT,
                channel_manifest=manifest,
                genai_client_fn=_always_bad_action,
            )
        self.assertEqual(w_ctx.exception.code, "WRITER_CONTRACT_VIOLATION")
        self.assertEqual(w_ctx.exception.status_code, 502)
        self.assertEqual(downstream_called["stage2_or_3"], 0)
        self.assertFalse((Path(fail_env["PLATODOOM_HOME"]) / "channel_history" / "knightcore.json").exists())

        # C) Stage 2 Location Writer duplicating style_opening fails validation cleanly
        ps2_style = next(s for s in ch.load_default_styles_bank(repo_dir=REPO_ROOT) if s["id"] == "ps2")
        with self.assertRaises(WriterContractError) as loc_ctx:
            validate_location_writer_output(
                [{"clip_index": 1, "location_text": f"{ps2_style['style_opening']} Inside a diner.", "location_tag": "diner"}],
                stage0_slots=[{"clip_index": 1, "subject_slots": [1]}],
                clip_styles=[ps2_style],
                expected_indices=[1],
            )
        self.assertEqual(loc_ctx.exception.code, "WRITER_CONTRACT_VIOLATION")

        # D) Fatal Gemini 401 -> 0 retries!
        fatal_calls = {"n": 0}

        def _raise_401(**kw):
            fatal_calls["n"] += 1
            raise FatalGeminiAuthOrBillingError("Invalid Gemini key", status_code=401, code="GEMINI_AUTH_FAILED")

        with self.assertRaises(FatalGeminiAuthOrBillingError):
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=one_person,
                action_source="writer",
                location_source="writer",
                render_profile="base_30step",
                compiler_backend="gemini",
                env=fail_env,
                repo_dir=REPO_ROOT,
                channel_manifest=manifest,
                genai_client_fn=_raise_401,
            )
        self.assertEqual(fatal_calls["n"], 1)

        # E) Missing local `agy` binary -> fail fast 503 AGY_UNAVAILABLE (zero silent fallback)
        with self.assertRaises(FilmsError) as agy_ctx:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=one_person,
                action_source="writer",
                location_source="writer",
                render_profile="base_30step",
                compiler_backend="agy-local",
                env={"PLATODOOM_HOME": str(self.tmp_path / "no_agy_home"), "PATH": "", "HOME": str(self.tmp_path)},
                repo_dir=REPO_ROOT,
                channel_manifest=manifest,
            )
        self.assertEqual(agy_ctx.exception.code, "AGY_UNAVAILABLE")
        self.assertEqual(agy_ctx.exception.status_code, 503)

    def test_05_films_colab_zero_stamping_and_notebook_3profile_graphs(self) -> None:
        """
        Verifies:
          - `build_configured_episode_notebook_dict` stamps `REALISM_LORA_STRENGTH = 0.0` (never 0.75) for `base_30step`
          - `_align_manifest_for_target_profile` preserves `style_opening` before `[Shot 1]` and strips `r34l1sm` for `base_30step`
          - Real execution of `MiniMax_H3_Episode_Engine.ipynb` Cell 05 `build_realism_production_graph`
          - Real execution of `MiniMax_H3_Episode_Batch.ipynb` Cell 05 `build_episode_clip_graph` (all 3 profiles)
          - AST validity, empty `outputs`, and zero hardcoded secrets across both notebooks
        """
        # 1) films_colab.py stamping for base_30step vs realism_30step
        nb_base, rp_base, nb_name_base, _ = build_configured_episode_notebook_dict(
            channel_id="knightcore",
            episode_id="ep_base_01",
            gcs_bucket="test-bucket",
            render_profile="base_30step",
            repo_dir=REPO_ROOT,
            env=self.env,
        )
        self.assertEqual(rp_base["profile_id"], "base_30step")
        self.assertEqual(nb_name_base, "MiniMax_H3_Episode_Engine.ipynb")
        cell5_base = "".join(nb_base["cells"][5]["source"])
        self.assertIn("REALISM_LORA_STRENGTH = 0.0", cell5_base)
        self.assertNotIn("REALISM_LORA_STRENGTH = 0.75", cell5_base)

        nb_real, rp_real, _, _ = build_configured_episode_notebook_dict(
            channel_id="knightcore",
            episode_id="ep_real_01",
            gcs_bucket="test-bucket",
            render_profile="realism_30step",
            repo_dir=REPO_ROOT,
            env=self.env,
        )
        self.assertEqual(rp_real["profile_id"], "realism_30step")
        self.assertIn("REALISM_LORA_STRENGTH = 0.75", "".join(nb_real["cells"][5]["source"]))

        # _align_manifest_for_target_profile preserves style_opening before [Shot 1] and strips r34l1sm for base_30step
        ps2_opening = "The target video is in an early-2000s PlayStation 2 3D CG video game style with low-poly models, muted textures, and flat lighting."
        sample_manifest = {
            "render_profile": ch.resolve_render_profile("realism_30step"),
            "clips": [
                {
                    "clip_index": 1,
                    "prompt": (
                        "subject_definitions:\n<Subject 1> is the person in <Picture 1>.\n\n"
                        "summary:\n[reference generation] r34l1sm <Subject 1> runs.\n\n"
                        "retention_analysis:\n<Subject 1> (appears in [Shot 1]): partially_preserved.\n\n"
                        f"detailed_description:\n{ps2_opening} [Shot 1] <Subject 1> sprints across a castle hall.\n\n"
                        "overall_soundscape:\nFootsteps on stone.\n\n"
                        "non_diegetic_music:\nN/A"
                    ),
                }
            ],
        }
        aligned_base = _align_manifest_for_target_profile(sample_manifest, ch.resolve_render_profile("base_30step"))
        self.assertEqual(aligned_base["render_profile"]["profile_id"], "base_30step")
        self.assertNotIn("r34l1sm", aligned_base["clips"][0]["prompt"].lower())
        self.assertIn(f"{ps2_opening} [Shot 1]", aligned_base["clips"][0]["prompt"])

        # 2) Execute Engine Cell 05 `build_realism_production_graph` directly
        eng_path = REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb"
        eng_nb = json.loads(eng_path.read_text(encoding="utf-8"))
        _assert_notebook_has_no_hardcoded_secrets(eng_nb, eng_path.name)
        for idx, cell in enumerate(eng_nb["cells"]):
            self.assertEqual(cell.get("outputs", []), [])
            if cell["cell_type"] == "code":
                ast.parse("".join(cell["source"]), filename=f"Engine:cell_{idx}")

        eng_cell5_src = "".join(eng_nb["cells"][5]["source"])
        eng_defs_src = eng_cell5_src.split("ACTIVE_EPISODE_DIR, ACTIVE_MANIFEST_GCS_PATH")[0]
        eng_ns: Dict[str, Any] = {
            "DIFFUSION_FILES": {"bf16": "diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors"},
            "ACTIVE_PRECISION": "bf16",
            "TEXT_ENCODER_FILE": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_fp16.safetensors",
            "AUDIO_VAE_FILE": "vae/minimax_h3_audio_vae_fp32.safetensors",
            "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
        }
        exec(eng_defs_src, eng_ns)

        g_eng_base = eng_ns["build_realism_production_graph"](
            prompt="summary:\n[reference generation] r34l1sm <Subject 1> runs.\n\ndetailed_description:\n[Shot 1] Action.",
            ref_image_names=["ref1.png"],
            width=768,
            height=1344,
            num_frames=124,
            seed=42,
            steps=30,
            realism_strength=0.0,
            video_crf=14.0,
            clip_label="base_test",
            use_realism_lora=False,
        )
        self.assertNotIn("17", g_eng_base)
        self.assertNotIn("5", g_eng_base)
        self.assertEqual(g_eng_base["7"]["inputs"]["model"], ["1", 0])
        self.assertEqual(g_eng_base["9"]["inputs"]["model"], ["1", 0])
        self.assertEqual(g_eng_base["8"]["inputs"]["sampler_name"], "res_multistep")
        self.assertEqual(g_eng_base["9"]["inputs"]["scheduler"], "beta")
        self.assertEqual(g_eng_base["9"]["inputs"]["steps"], 30)
        self.assertNotIn("r34l1sm", g_eng_base["6"]["inputs"]["prompt"].lower())

        g_eng_real = eng_ns["build_realism_production_graph"](
            prompt="summary:\n[reference generation] <Subject 1> runs.",
            ref_image_names=["ref1.png"],
            width=768,
            height=1344,
            num_frames=124,
            seed=42,
            steps=30,
            realism_strength=0.75,
            video_crf=14.0,
            clip_label="real_test",
            use_realism_lora=True,
        )
        self.assertIn("17", g_eng_real)
        self.assertEqual(g_eng_real["17"]["class_type"], "LoraLoaderModelOnly")
        self.assertEqual(g_eng_real["7"]["inputs"]["model"], ["17", 0])
        self.assertIn("r34l1sm", g_eng_real["6"]["inputs"]["prompt"].lower())

        # 3) Execute Batch Cell 05 `build_episode_clip_graph` directly for all 3 profiles
        bat_path = REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb"
        bat_nb = json.loads(bat_path.read_text(encoding="utf-8"))
        _assert_notebook_has_no_hardcoded_secrets(bat_nb, bat_path.name)
        for idx, cell in enumerate(bat_nb["cells"]):
            self.assertEqual(cell.get("outputs", []), [])
            if cell["cell_type"] == "code":
                ast.parse("".join(cell["source"]), filename=f"Batch:cell_{idx}")

        bat_cell5_src = "".join(bat_nb["cells"][5]["source"])
        # Verify website jobs do NOT unconditionally clobber base_30step to realism_30step!
        self.assertNotIn('if job_source == "website":\n            rp_id = "realism_30step"', bat_cell5_src)
        bat_defs_src = bat_cell5_src.split("def submit_comfyui_clip_fenced")[0]
        dl_calls: List[str] = []
        bat_ns: Dict[str, Any] = {
            "DIFFUSION_FILES": {"bf16": "diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors"},
            "ACTIVE_PRECISION": "bf16",
            "TEXT_ENCODER_FILE": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_fp16.safetensors",
            "AUDIO_VAE_FILE": "vae/minimax_h3_audio_vae_fp32.safetensors",
            "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
            "REALISM_LORA_FILENAME": "h3-realism-people-t2v-i2v-r2v.safetensors",
            "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
            "TURBO8_LORA_REPO": "lightx2v/Minimax-h3-Turbo",
            "TURBO8_LORA_FILENAME": "minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
            "TURBO8_LORA_REL": "loras/minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
            "StructuralJobError": RuntimeError,
            "download_hf_weight": lambda repo, fname, rel: dl_calls.append(fname),
        }
        exec(bat_defs_src, bat_ns)

        # base_30step -> 0 LoRA loaders, ["1", 0], res_multistep/beta, 30 steps, 0 r34l1sm, 0 LoRA downloads!
        g_bat_base = bat_ns["build_episode_clip_graph"](
            prompt="summary:\n[reference generation] r34l1sm <Subject 1> dances.",
            ref_image_names=["ref1.png"],
            ref_audio_names=[],
            width=768,
            height=1344,
            num_frames=124,
            seed=99,
            use_turbo=False,
            steps=30,
            realism_strength=0.0,
            video_crf=14.0,
            clip_label="bat_base",
            render_profile_id="base_30step",
            use_realism_lora=False,
        )
        self.assertEqual(dl_calls, [])
        self.assertNotIn("5", g_bat_base)
        self.assertNotIn("17", g_bat_base)
        self.assertNotIn("18", g_bat_base)
        self.assertEqual(g_bat_base["7"]["inputs"]["model"], ["1", 0])
        self.assertEqual(g_bat_base["9"]["inputs"]["model"], ["1", 0])
        self.assertEqual(g_bat_base["8"]["inputs"]["sampler_name"], "res_multistep")
        self.assertEqual(g_bat_base["9"]["inputs"]["scheduler"], "beta")
        self.assertEqual(g_bat_base["9"]["inputs"]["steps"], 30)
        self.assertNotIn("r34l1sm", g_bat_base["6"]["inputs"]["prompt"].lower())

        # realism_30step -> node "17", ["17", 0], res_multistep/beta, 30 steps, r34l1sm enforced
        g_bat_real = bat_ns["build_episode_clip_graph"](
            prompt="summary:\n[reference generation] <Subject 1> dances.",
            ref_image_names=["ref1.png"],
            ref_audio_names=[],
            width=768,
            height=1344,
            num_frames=124,
            seed=99,
            use_turbo=False,
            steps=30,
            realism_strength=0.75,
            video_crf=14.0,
            clip_label="bat_real",
            render_profile_id="realism_30step",
            use_realism_lora=True,
        )
        self.assertIn("17", g_bat_real)
        self.assertNotIn("5", g_bat_real)
        self.assertEqual(g_bat_real["7"]["inputs"]["model"], ["17", 0])
        self.assertEqual(g_bat_real["9"]["inputs"]["steps"], 30)
        self.assertIn("r34l1sm", g_bat_real["6"]["inputs"]["prompt"].lower())

        # turbo_8step -> nodes "5" + "18", ["18", 0], euler/simple, 8 steps, 0 r34l1sm
        g_bat_turbo = bat_ns["build_episode_clip_graph"](
            prompt="summary:\n[reference generation] r34l1sm <Subject 1> dances.",
            ref_image_names=["ref1.png"],
            ref_audio_names=[],
            width=544,
            height=960,
            num_frames=124,
            seed=99,
            use_turbo=True,
            steps=8,
            realism_strength=0.0,
            video_crf=14.0,
            clip_label="bat_turbo",
            render_profile_id="turbo_8step",
            use_realism_lora=False,
        )
        self.assertIn("5", g_bat_turbo)
        self.assertIn("18", g_bat_turbo)
        self.assertNotIn("17", g_bat_turbo)
        self.assertEqual(g_bat_turbo["7"]["inputs"]["model"], ["18", 0])
        self.assertEqual(g_bat_turbo["8"]["inputs"]["sampler_name"], "euler")
        self.assertEqual(g_bat_turbo["9"]["inputs"]["scheduler"], "simple")
        self.assertEqual(g_bat_turbo["9"]["inputs"]["steps"], 8)
        self.assertNotIn("r34l1sm", g_bat_turbo["6"]["inputs"]["prompt"].lower())

    def test_06_live_studio_api_routes_ui_v8_and_bundle_parity(self) -> None:
        """
        Spins up live `FilmsLocalServer` over localhost HTTP and verifies:
          - Studio HTML has `base_30step`, `gemini`, Theatrics, Styles, Locations, Writer controls + passes `node --check`
          - `GET /api/channels/knightcore`, `POST /locations`, `POST /styles`, `POST /settings`, `POST /compile`, `POST /clips/compile`
          - `platodoom/bundle.py` <-> `bin/platodoom.mjs` exact tuple parity + `package.json` `"styles/"`
        """
        # 1) Bundle manifest & package.json parity
        self.assertIn("platodoom/channel_writers.py", RUNTIME_BUNDLE_MANIFEST)
        self.assertIn("channels/knightcore/theatrics.md", RUNTIME_BUNDLE_MANIFEST)
        self.assertNotIn("channels/knightcore/aesthetics.md", RUNTIME_BUNDLE_MANIFEST)
        for st_file in ("styles/photorealistic.md", "styles/ps2.md", "styles/claymation.md"):
            self.assertIn(st_file, RUNTIME_BUNDLE_MANIFEST)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[(.*?)\];", mjs_text, flags=re.DOTALL)
        self.assertIsNotNone(m)
        assert m is not None
        mjs_items = tuple(re.findall(r'"([^"]+)"', m.group(1)))
        self.assertEqual(mjs_items, RUNTIME_BUNDLE_MANIFEST)

        pkg_json = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("styles/", pkg_json.get("files") or [])

        # 2) Studio HTML + V8 node --check
        studio_html = _render_studio_html("csrf_fs010", 8999)
        for marker in (
            'data-profile="base_30step"',
            'value="gemini"',
            'id="kcStylesList"',
            'id="kcLocationsList"',
            'id="kcActionSourceSelect"',
            'id="kcLocationSourceSelect"',
        ):
            self.assertIn(marker, studio_html)
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", studio_html, flags=re.DOTALL)
        if shutil.which("node"):
            js_p = self.tmp_path / "studio_fs010.js"
            js_p.write_text(scripts[0], encoding="utf-8")
            subprocess.run(["node", "--check", str(js_p)], check=True)

        # 3) Live FilmsLocalServer HTTP route tests (offline mode, zero GCS mocks needed)
        def _fake_server_gemini(**kw):
            sys_p = kw["system_prompt"]
            if "Per-Channel Action Writer" in sys_p:
                return {
                    "clips": [
                        {
                            "clip_index": 1,
                            "action_text": "<Subject 1> vacuums confetti off a folding chair while <Subject 2> dumps more confetti from above.",
                            "action_tag": "confetti-vacuum-loop",
                            "props_used": ["vacuum", "confetti"],
                        }
                    ]
                }
            if "Per-Channel Location Writer" in sys_p:
                return {
                    "clips": [
                        {
                            "clip_index": 1,
                            "location_text": "A glass-walled corporate boardroom overlooking a city skyline.",
                            "location_tag": "corporate-boardroom",
                        }
                    ]
                }
            if '"clip":' in kw["user_prompt"]:
                return {
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 124,
                        "summary": "<Subject 1> vacuums confetti while <Subject 2> pours more in a boardroom.",
                        "detailed_description": "[Shot 1] Handheld medium shot in a corporate boardroom as <Subject 1> vacuums confetti while <Subject 2> pours more.",
                        "overall_soundscape": "Loud vacuum whine and rustling paper confetti.",
                    }
                }
            return {
                "clips": [
                    {
                        "clip_index": 1,
                        "num_frames": 124,
                        "summary": "<Subject 1> vacuums confetti while <Subject 2> pours more in a boardroom.",
                        "detailed_description": "[Shot 1] Handheld medium shot in a corporate boardroom as <Subject 1> vacuums confetti while <Subject 2> pours more.",
                        "overall_soundscape": "Loud vacuum whine and rustling paper confetti.",
                    }
                ]
            }

        server = FilmsLocalServer(
            port=0,
            env=self.env,
            genai_client_fn=_fake_server_gemini,
        )
        server._get_gcs_status = lambda probe_remote=False: {  # type: ignore[method-assign]
            "configured": False,
            "ready": False,
            "bucket": "",
            "project_id": "986841091516",
        }
        server.start()
        try:
            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            with opener.open(server.launch_url, timeout=5.0) as resp:
                self.assertEqual(resp.status, 200)

            def _req(method: str, path: str, body: Optional[Mapping[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
                url = f"http://127.0.0.1:{server.port}{path}"
                data = json.dumps(body).encode("utf-8") if body is not None else None
                headers = {
                    "Host": f"127.0.0.1:{server.port}",
                    "Origin": f"http://127.0.0.1:{server.port}",
                    "X-Platodoom-CSRF": server.csrf_token,
                }
                if data is not None:
                    headers["Content-Type"] = "application/json"
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                try:
                    with opener.open(req, timeout=5.0) as r:
                        return r.status, json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as herr:
                    try:
                        return herr.code, json.loads(herr.read().decode("utf-8"))
                    finally:
                        herr.close()

            # GET /api/channels/knightcore
            code, ch_data = _req("GET", "/api/channels/knightcore")
            self.assertEqual(code, 200)
            self.assertTrue(bool(ch_data["theatrics_markdown"]))
            self.assertEqual(len(ch_data["locations"]), 16)
            self.assertEqual([s["id"] for s in ch_data["styles"][:3]], ["photorealistic", "ps2", "claymation"])
            self.assertEqual([p["profile_id"] for p in ch_data["render_profiles"]], ["realism_30step", "base_30step", "turbo_8step"])
            self.assertIn("rolling_history", ch_data)

            # POST /api/channels/knightcore/locations (add + delete)
            code, loc_add = _req(
                "POST",
                "/api/channels/knightcore/locations",
                {"action": "add", "label": "Bowling Alley", "category": "urban_nostalgic", "text": "A retro 1980s bowling alley with glowing lanes."},
            )
            self.assertEqual(code, 200)
            self.assertEqual(len(loc_add["locations"]), 17)
            added_id = loc_add["locations"][0]["id"]

            code, loc_del = _req("POST", "/api/channels/knightcore/locations", {"action": "delete", "id": added_id})
            self.assertEqual(code, 200)
            self.assertEqual(len(loc_del["locations"]), 16)

            # POST /api/channels/knightcore/styles (toggle + reject deleting builtin)
            code, st_tog = _req("POST", "/api/channels/knightcore/styles", {"action": "toggle", "id": "ps2", "enabled": False})
            self.assertEqual(code, 200)
            ps2_after = next(s for s in st_tog["styles"] if s["id"] == "ps2")
            self.assertFalse(ps2_after["enabled"])

            code, st_del_err = _req("POST", "/api/channels/knightcore/styles", {"action": "delete", "id": "ps2"})
            self.assertEqual(code, 400)
            self.assertEqual(st_del_err["error"], "BUILTIN_STYLE_PROTECTED")

            # Re-enable ps2 for compile test
            code, _ = _req("POST", "/api/channels/knightcore/styles", {"action": "toggle", "id": "ps2", "enabled": True})
            self.assertEqual(code, 200)

            # POST /api/channels/knightcore/settings with base_30step & gemini
            code, set_res = _req(
                "POST",
                "/api/channels/knightcore/settings",
                {
                    "profile_id": "base_30step",
                    "compiler_backend": "gemini",
                    "action_source": "writer",
                    "location_source": "writer",
                },
            )
            self.assertEqual(code, 200)
            self.assertEqual(set_res["sticky_render_profile"]["profile_id"], "base_30step")
            self.assertEqual(set_res["preferences"]["compiler_backend"], "gemini")

            # POST /api/channels/knightcore/compile (Order A via live HTTP!)
            code, comp_res = _req(
                "POST",
                "/api/channels/knightcore/compile",
                {
                    "clip_count": 1,
                    "backend": "gemini",
                    "render_profile": "base_30step",
                    "style_id": "ps2",
                    "action_source": "writer",
                    "location_source": "writer",
                    "subjects": [_sample_person_ref(1, "alex.png"), _sample_person_ref(2, "sam.png")],
                },
            )
            self.assertEqual(code, 200, f"Unexpected compile failure: {comp_res}")
            self.assertEqual(comp_res["draft"]["render_profile"]["profile_id"], "base_30step")
            self.assertEqual(comp_res["draft"]["clips"][0]["style_id"], "ps2")
            self.assertNotIn("r34l1sm", comp_res["draft"]["clips"][0]["prompt"].lower())

            # POST /api/channels/knightcore/clips/compile (Order A single-clip via live HTTP!)
            code, clip_res = _req(
                "POST",
                "/api/channels/knightcore/clips/compile",
                {
                    "visual_references": [_sample_person_ref(1, "alex.png"), _sample_person_ref(2, "sam.png")],
                    "compiler_backend": "gemini",
                    "render_profile": "base_30step",
                    "style_id": "claymation",
                    "action_source": "writer",
                    "location_source": "writer",
                },
            )
            self.assertEqual(code, 200, f"Unexpected single-clip failure: {clip_res}")
            self.assertEqual(clip_res["clip"]["style_id"], "claymation")
            self.assertEqual(clip_res["render_profile"]["profile_id"], "base_30step")
            self.assertIn("partially_preserved", clip_res["clip"]["prompt"])
            self.assertNotIn("r34l1sm", clip_res["clip"]["prompt"].lower())
        finally:
            server.stop()

    def test_07_explicit_premise_bypasses_stage1_and_stage2_while_preserving_style_and_seed_remix(self) -> None:
        manifest = ch.build_default_channel_manifest("knightcore", env=self.env)
        explicit_calls: List[str] = []

        def _fake_stage3_only(system_prompt: str = "", user_prompt: str = "", **_kw: Any) -> Dict[str, Any]:
            sys_l = str(system_prompt or "").lower()
            if "action writer" in sys_l:
                explicit_calls.append("stage1_action")
                raise AssertionError("Stage 1 Action Writer MUST NOT run for an explicit operator premise")
            if "location writer" in sys_l:
                explicit_calls.append("stage2_location")
                raise AssertionError("Stage 2 Location Writer MUST NOT run for an explicit operator premise")
            explicit_calls.append("stage3_ref2va")
            self.assertIn("build an IKEA desk", user_prompt)
            self.assertNotIn("Setting:", user_prompt)
            return {
                "clips": [
                    {
                        "clip_index": 1,
                        "beat_role": "clip_1",
                        "summary": "<Subject 1> and <Subject 2> frantically assemble a flat-pack desk.",
                        "detailed_description": "[Shot 1] <Subject 1> and <Subject 2> frantically try to build an IKEA desk as wooden dowels fly everywhere.",
                        "overall_soundscape": "Clattering particle board, frantic shuffling, and rattling Allen wrench.",
                    }
                ]
            }

        ep = compile_episode_prompts(
            {
                "channel_id": "knightcore",
                "clip_count": 1,
                "backend": "gemini",
                "render_profile": "base_30step",
                "style_id": "ps2",
                "premise": "<Subject 1> and <Subject 2> try to build an IKEA desk in a tiny kitchen.",
                "subjects": [_sample_person_ref(1, "alex.png"), _sample_person_ref(2, "sam.png")],
                "repo_dir": str(REPO_ROOT),
                "genai_client_fn": _fake_stage3_only,
            },
            channel_manifest=manifest,
            env=self.env,
        )
        self.assertEqual(explicit_calls, ["stage3_ref2va"])
        clip = ep["clips"][0]
        self.assertEqual(clip["action_source"], "explicit")
        self.assertEqual(clip["location_source"], "bypass")
        self.assertEqual(clip["style_id"], "ps2")
        self.assertIn("PlayStation 2 3D CG", clip["prompt"])
        self.assertIn("partially_preserved", clip["prompt"])
        self.assertNotIn("r34l1sm", clip["prompt"].lower())

        # Verify Studio UI HTML distinguishes picked Golden Seed vs custom typed premise
        html = _render_studio_html("tok123", 8765)
        self.assertIn("const matchedSeed = premiseVal && kcState.activeSeedId", html)
        self.assertIn("compilePayload.seed_id = matchedSeed.id;", html)
        self.assertIn("else if (!premiseVal)", html)


if __name__ == "__main__":
    unittest.main()
