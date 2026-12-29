"""
FS-046 Part 1 of 3 — Strictly Appearance-Neutral Prompt Compiler, Default `fully_preserved`
Character Identity Locks, `<= 1536 px` Reference Ceiling, Voice-Swap vs. Precision-Override
Schema Contracts, Zero Regex Prompt Surgery (`needs_recompile`), Exact 800-Sample 32 kHz
Alignment (`crop_input=False`), Speech-Span Export & `turbo_8step` <-> `base_20step` Profiles.

Verifies every Part 1 contract and edge case (`EC-01`, `EC-02`, `EC-03`, `EC-05`, `EC-06`,
`EC-07`, `EC-08`, `EC-09`, `EC-10`, `EC-11`, `EC-13`, `EC-16`, `§7.1 #1–#2`) against live
pure-stdlib validators, real local `ffmpeg`, real RIFF WAV payloads, in-memory/loopback GCS,
and isolated subprocess cold-import probes.
"""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from typing import Any, Dict, List
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.test_fs043_part2_dialogue_timeline_and_compiler import (
    _LoopbackGCSState,
    _make_tone_wav_bytes,
    _start_loopback_gcs_server,
)

TINY_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x01\x01\x01\x00\x18\xdd\x8d\xb1\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _make_pcm_wav_file(
    path: Path,
    *,
    sample_count: int,
    sample_rate: int = 32000,
    channels: int = 2,
    bits_per_sample: int = 16,
    pattern_seed: int = 17,
) -> bytes:
    """Writes a deterministic non-zero RIFF PCM WAV file with exact `sample_count` frames."""
    bytes_per_sample = bits_per_sample // 8
    block_align = channels * bytes_per_sample
    pcm_chunks: List[bytes] = []
    for i in range(sample_count):
        for ch in range(channels):
            if bits_per_sample == 16:
                val = int(12000 * math.sin(2.0 * math.pi * (220.0 + ch * 55.0 + pattern_seed) * (i / float(sample_rate))))
                pcm_chunks.append(struct.pack("<h", val))
            elif bits_per_sample == 24:
                val = int(2_000_000 * math.sin(2.0 * math.pi * (220.0 + ch * 40.0) * (i / float(sample_rate))))
                pcm_chunks.append(int(val).to_bytes(3, byteorder="little", signed=True))
            else:
                val = int(500_000_000 * math.sin(2.0 * math.pi * 220.0 * (i / float(sample_rate))))
                pcm_chunks.append(struct.pack("<i", val))
    pcm_bytes = b"".join(pcm_chunks)
    data_size = len(pcm_bytes)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        sample_rate * block_align,
        block_align,
        bits_per_sample,
        b"data",
        data_size,
    )
    path.write_bytes(header + pcm_bytes)
    return pcm_bytes


def _make_cat_refs() -> List[Dict[str, Any]]:
    return [
        {
            "picture_slot": 1,
            "kind": "person",
            "category": "people",
            "id": "refs/people/tiniman_ortho.jpeg",
            "name": "tiniman_ortho.jpeg",
            "object_path": "refs/people/tiniman_ortho.jpeg",
            "label": "Subject 1",
            "provenance": "raw_photo",
        },
        {
            "picture_slot": 2,
            "kind": "prop",
            "category": "assets",
            "asset_subfolder": "props",
            "id": "refs/assets/props/cat_tower.png",
            "name": "cat_tower.png",
            "object_path": "refs/assets/props/cat_tower.png",
            "label": "cat tower",
        },
        {
            "picture_slot": 3,
            "kind": "set",
            "category": "sets",
            "id": "channels/knightcore/sets/living_room.png",
            "name": "living_room.png",
            "object_path": "channels/knightcore/sets/living_room.png",
            "label": "Set 1",
            "provenance": "raw_photo",
        },
    ]


# ---------------------------------------------------------------------------
# Group 1: Appearance-Neutral Prompt Compilation & Prohibited Anatomy Validator
# ---------------------------------------------------------------------------
class TestGroup1AppearanceNeutrality(unittest.TestCase):
    def test_system_prompt_and_slot_formatter_are_strictly_appearance_neutral(self) -> None:
        from platodoom.episode_compiler import (
            MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
            _format_ref_slot_for_llm,
        )
        from platodoom.visual_styles import resolve_visual_style

        self.assertIn("STRICT APPEARANCE-NEUTRALITY RULE", MINIMAX_H3_REF2VA_SYSTEM_PROMPT)
        self.assertNotIn("hairstyle, build, and outfit color cues", MINIMAX_H3_REF2VA_SYSTEM_PROMPT)
        self.assertNotIn("casual young male voice", MINIMAX_H3_REF2VA_SYSTEM_PROMPT)
        self.assertNotIn("while his lips remain completely closed", MINIMAX_H3_REF2VA_SYSTEM_PROMPT)

        cat_ref = _make_cat_refs()[0]
        for vs in (
            resolve_visual_style(episode_style="photorealistic"),
            resolve_visual_style(episode_style="low_poly_ps2"),
            resolve_visual_style(episode_style="claymation"),
        ):
            line = _format_ref_slot_for_llm(1, cat_ref, visual_style=vs, subject_slot=1)
            self.assertIn("APPEARANCE-NEUTRAL", line)
            self.assertIn("<Picture 1>", line)
            self.assertNotIn(": person", line)

    def test_verbatim_and_llm_compilation_across_styles_emit_zero_fabricated_anatomy(self) -> None:
        from platodoom.channels import find_fabricated_anatomy_terms, parse_ref2va_sections
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            compile_verbatim_episode,
            reroll_single_clip,
        )

        refs = _make_cat_refs()
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}

            # 1. Verbatim compile_single_custom_clip across photorealistic, low_poly_ps2, claymation (EC-01)
            for style_id in ("photorealistic", "low_poly_ps2", "claymation"):
                res = compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    situation="<Subject 1> leaps onto <Subject 2> inside <Subject 3>, gesturing enthusiastically.",
                    verbatim=True,
                    visual_style=style_id,
                    env=env,
                )
                prompt = res["clip"]["prompt"]
                violations = find_fabricated_anatomy_terms(prompt, allowed_source_text=res["clip"]["situation"])
                self.assertEqual(violations, [], f"Style {style_id} leaked fabricated anatomy: {violations}")
                secs = parse_ref2va_sections(prompt)
                self.assertIn("fully_preserved -", secs["retention_analysis"])
                self.assertEqual(res["ref_image_size"], "max")
                self.assertEqual(res["ref_image_max_edge_px"], 1536)

            # 2. Verbatim compile_verbatim_episode
            ep_verb = compile_verbatim_episode(
                {
                    "channel_id": "knightcore",
                    "clip_count": 1,
                    "visual_style": "low_poly_ps2",
                    "premise": "<Subject 1> investigates <Subject 2> inside <Subject 3>.",
                    "subjects": [refs[0]],
                    "items": [refs[1]],
                    "sets": [refs[2]],
                },
                env=env,
            )
            self.assertEqual(find_fabricated_anatomy_terms(ep_verb["clips"][0]["prompt"]), [])

            # 3. LLM compile_episode_prompts & reroll_single_clip
            def _neutral_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                mode = kwargs.get("mode")
                clip_obj = {
                    "clip_index": kwargs.get("clip_index") or 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity, silhouette, proportions, markings, and surface traits.",
                        "<Subject 2> is the prop (cat tower) in <Picture 2>, preserving recognizable design.",
                        "<Subject 3> is the environment in <Picture 3>, retaining spatial layout.",
                    ],
                    "summary": "<Subject 1> hops onto <Subject 2> inside <Subject 3>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - retains visual identity, silhouette, proportions, and markings from the reference image.",
                        "<Subject 2> (appears in [Shot 1]): partially_preserved - keeps silhouette and core structure while adapting to claymation shading.",
                        "<Subject 3> (appears in [Shot 1]): fully_preserved - retains room layout consistently from the reference image.",
                    ],
                    "style_opening": "The video is rendered in tactile stop-motion claymation with sculptural matte surfaces.",
                    "detailed_description": "[Shot 1] Handheld medium shot as <Subject 1> perches atop <Subject 2> inside <Subject 3>, gesturing playfully toward camera.",
                    "overall_soundscape": "Soft thud on carpeted perch and quiet indoor room tone.",
                }
                if mode == "reroll":
                    return {"clip": clip_obj}
                return {"clips": [clip_obj]}

            ep_llm = compile_episode_prompts(
                {
                    "channel_id": "knightcore",
                    "clip_count": 1,
                    "visual_style": "claymation",
                    "premise": "Character perches on a cat tower and gestures playfully.",
                    "subjects": [refs[0]],
                    "items": [{**refs[1], "selected": True}],
                    "sets": [refs[2]],
                },
                env=env,
                agy_runner_fn=_neutral_llm,
            )
            self.assertEqual(find_fabricated_anatomy_terms(ep_llm["clips"][0]["prompt"]), [])
            rr = reroll_single_clip(
                {
                    "draft": ep_llm,
                    "clip_index": 1,
                    "instruction": "Add an extra bounce on landing.",
                },
                env=env,
                agy_runner_fn=_neutral_llm,
            )
            self.assertEqual(find_fabricated_anatomy_terms(rr["clip"]["prompt"]), [])

    def test_fabricated_anatomy_validator_catches_all_17_terms_exempts_operator_and_dialogue_and_zero_false_positives(self) -> None:
        from platodoom.channels import (
            PROHIBITED_FABRICATED_ANATOMY_PATTERNS,
            find_fabricated_anatomy_terms,
            format_ref2va_prompt,
            validate_ref2va_prompt,
        )
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError

        self.assertEqual(len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS), 17)
        cat_refs = [_make_cat_refs()[0]]

        # Every prohibited term is rejected when absent from operator_text
        for term, _ in PROHIBITED_FABRICATED_ANATOMY_PATTERNS:
            bad_prompt = format_ref2va_prompt(
                references=cat_refs,
                subject_definitions=[f"<Subject 1> is the character from <Picture 1> featuring {term}."],
                summary="<Subject 1> stands alert in frame.",
                detailed_description="[Shot 1] Medium shot of <Subject 1> looking toward camera.",
                overall_soundscape="Quiet room tone.",
            )
            with self.assertRaises(FilmsValidationError, msg=f"Failed to reject prohibited term {term!r}") as ctx:
                validate_ref2va_prompt(
                    bad_prompt,
                    cat_refs,
                    enforce_appearance_neutrality=True,
                    operator_text="Character sits calmly on a wooden stool.",
                )
            self.assertEqual(ctx.exception.code, "FABRICATED_ANATOMY_TERM")

        # Rogue LLM output inside compile_single_custom_clip fails fast with FABRICATED_ANATOMY_TERM
        def _rogue_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the person in <Picture 1>, wearing sneakers and raising their index finger with expressive eyebrows."
                    ],
                    "summary": "<Subject 1> waves with both hands.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - preserves hairstyle and skin rendering."
                    ],
                    "style_opening": "A candid live-action video.",
                    "detailed_description": "[Shot 1] <Subject 1> raises both arms and points an index finger.",
                    "overall_soundscape": "Soft indoor room tone.",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            with self.assertRaises(FilmsValidationError) as ctx_rogue:
                compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=cat_refs,
                    situation="Character gestures enthusiastically at the desk.",
                    env=env,
                    agy_runner_fn=_rogue_llm,
                )
            self.assertEqual(ctx_rogue.exception.code, "FABRICATED_ANATOMY_TERM")

        # Exemptions: (1) operator explicitly authored term; (2) term spoken inside <d>...</d>
        op_prompt = format_ref2va_prompt(
            references=cat_refs,
            summary="<Subject 1> wears red sneakers in the hallway.",
            detailed_description=(
                "[Shot 1] <Subject 1> (S1) trots in red sneakers and says, "
                "<d>[English] My hair, hands, and outfit look wild today!</d>"
            ),
            overall_soundscape="Footsteps on hardwood.",
            dialogue_mode="dialogue_allowed",
        )
        validate_ref2va_prompt(
            op_prompt,
            cat_refs,
            dialogue_mode="dialogue_allowed",
            enforce_appearance_neutrality=True,
            operator_text="Character wears red sneakers in the hallway.",
        )

        # Zero false positives on legitimate non-prohibited substrings
        safe_prompt = format_ref2va_prompt(
            references=cat_refs,
            summary="<Subject 1> in weathered armor inspects a chair while a handheld camera tracks past.",
            detailed_description=(
                "[Shot 1] Handheld camera follows <Subject 1> in claymation style as they browse a manager's "
                "manual in a calm manner beside a human-sized wooden chair."
            ),
            overall_soundscape="Soft creaking chair and armor clink.",
        )
        self.assertEqual(find_fabricated_anatomy_terms(safe_prompt), [])
        validate_ref2va_prompt(safe_prompt, cat_refs, enforce_appearance_neutrality=True)


# ---------------------------------------------------------------------------
# Group 2: Default `fully_preserved` Character Locks & `<= 1536 px` Ref Sizing
# ---------------------------------------------------------------------------
class TestGroup2FullyPreservedDefaultAndRefSizingCap(unittest.TestCase):
    def test_character_default_fully_preserved_manual_override_and_non_character_rules(self) -> None:
        from platodoom.visual_styles import (
            build_default_retention_explanation,
            resolve_effective_clip_provenance,
            resolve_effective_visual_retention,
            resolve_ref_image_size,
            resolve_visual_style,
        )
        from platodoom.channels import find_fabricated_anatomy_terms

        cat_ref = _make_cat_refs()[0]
        set_ref = _make_cat_refs()[2]
        style_ref = {"kind": "style", "category": "styles", "object_path": "refs/styles/ps2.png"}
        kf_ref = {**cat_ref, "frame_role": "start_frame"}

        for style_id in ("photorealistic", "low_poly_ps2", "claymation"):
            vs = resolve_visual_style(episode_style=style_id)
            prov = resolve_effective_clip_provenance(cat_ref, vs)
            ret = resolve_effective_visual_retention(cat_ref, vs)
            self.assertEqual(prov["recommended_marker"], "fully_preserved", style_id)
            self.assertEqual(ret["locked_marker"], "fully_preserved", style_id)
            self.assertFalse(ret["is_manual_override"])
            self.assertIsNone(ret["high_conflict_advisory"])

            # Neutral retention explanations across all 4 markers
            for marker in ("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"):
                expl = build_default_retention_explanation("person", marker, prov, is_stylized=bool(vs["is_stylized"]))
                self.assertEqual(find_fabricated_anatomy_terms({"retention_analysis": expl}), [], (style_id, marker, expl))

        # Manual per-character overrides honored cleanly on stylized channels (EC-02)
        ps2 = resolve_visual_style(episode_style="low_poly_ps2")
        for manual_mk in ("partially_preserved", "attribute_transfer", "weak_reference"):
            ov = resolve_effective_visual_retention({**cat_ref, "retention_mode": manual_mk}, ps2)
            self.assertTrue(ov["is_manual_override"])
            self.assertEqual(ov["locked_marker"], manual_mk)

        # Non-character defaults (FS-047 Part 1: set also auto-locks to fully_preserved with 0 advisory; style -> attribute_transfer; keyframe -> fully_preserved)
        self.assertEqual(resolve_effective_visual_retention(style_ref, ps2)["locked_marker"], "attribute_transfer")
        set_auto = resolve_effective_visual_retention(set_ref, ps2)
        self.assertEqual(set_auto["locked_marker"], "fully_preserved")
        self.assertIsNone(set_auto["high_conflict_advisory"])
        set_manual_partial = resolve_effective_visual_retention({**set_ref, "retention_mode": "partially_preserved"}, ps2)
        self.assertTrue(set_manual_partial["is_manual_override"])
        self.assertEqual(set_manual_partial["locked_marker"], "partially_preserved")
        self.assertIsNone(set_manual_partial["high_conflict_advisory"])
        self.assertEqual(resolve_effective_visual_retention(kf_ref, ps2)["locked_marker"], "fully_preserved")

        # Manual raw-prop lock to fully_preserved under stylization still warns (without "live-action skin")
        prop_ref = _make_cat_refs()[1]
        prop_locked = resolve_effective_visual_retention({**prop_ref, "retention_mode": "fully_preserved"}, ps2)
        self.assertEqual(prop_locked["high_conflict_advisory"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")
        self.assertNotIn("skin", prop_locked["advisory_message"].lower())

        # Character-bearing ref_image_size defaults to "max" on both photorealistic & stylized; respects explicit "match"
        self.assertEqual(resolve_ref_image_size([cat_ref], is_stylized=False), "max")
        self.assertEqual(resolve_ref_image_size([cat_ref, set_ref], is_stylized=True, visual_style=ps2), "max")
        self.assertEqual(
            resolve_ref_image_size([cat_ref], requested_ref_image_size="match", is_stylized=True, visual_style=ps2),
            "match",
        )
        self.assertEqual(resolve_ref_image_size([set_ref], is_stylized=True, visual_style=ps2), "match")

    def test_ref_image_1536_cap_dimensions_and_fail_fast_validation(self) -> None:
        from platodoom.channels import validate_episode_manifest
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import (
            REF_IMAGE_MAX_EDGE_PX,
            compute_capped_ref_dimensions,
            validate_ref_image_max_edge_px,
        )

        self.assertEqual(REF_IMAGE_MAX_EDGE_PX, 1536)
        self.assertEqual(compute_capped_ref_dimensions(4096, 4096), (1536, 1536))
        self.assertEqual(compute_capped_ref_dimensions(3000, 2000), (1536, 1024))
        self.assertEqual(compute_capped_ref_dimensions(2000, 3000), (1024, 1536))
        # Never upscales smaller uploads (EC-13)
        self.assertEqual(compute_capped_ref_dimensions(512, 768), (512, 768))
        self.assertEqual(compute_capped_ref_dimensions(1536, 1024), (1536, 1024))

        self.assertEqual(validate_ref_image_max_edge_px(None), 1536)
        self.assertEqual(validate_ref_image_max_edge_px(1024), 1024)
        for bad_px in (0, -1, 1537, 2048, True, False, 1536.5, "wide"):
            with self.assertRaises(ValueError):
                validate_ref_image_max_edge_px(bad_px)

        cat_ref = _make_cat_refs()[0]
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            with self.assertRaises(FilmsValidationError) as ctx:
                compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=[cat_ref],
                    situation="<Subject 1> poses calmly.",
                    verbatim=True,
                    ref_image_max_edge_px=2048,
                    env=env,
                )
            self.assertEqual(ctx.exception.code, "INVALID_REF_IMAGE_RESOLUTION")

            ok_res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[cat_ref],
                situation="<Subject 1> poses calmly.",
                verbatim=True,
                env=env,
            )
            ep_doc = {
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 1,
                "ref_image_max_edge_px": 2000,
                "clips": [ok_res["clip"]],
                "assets": {"subjects": [cat_ref], "items": [], "sets": [], "styles": [], "voices": []},
            }
            with self.assertRaises(FilmsValidationError) as ctx_ep:
                validate_episode_manifest(ep_doc)
            self.assertEqual(ctx_ep.exception.code, "INVALID_REF_IMAGE_RESOLUTION")


# ---------------------------------------------------------------------------
# Group 3: Voice-Swap Default, EC-03/05/06, Room Acoustics & voice_meta.json
# ---------------------------------------------------------------------------
class TestGroup3VoiceSwapAcousticsAndVoiceMeta(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")
        self.state.seed("refs/people/costar_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_voice_swap_default_zero_audio_zero_timestamps_zero_realism_and_native_silent_ec03(self) -> None:
        from platodoom.channels import ChannelGCSStore, parse_ref2va_sections
        from platodoom.episode_compiler import compile_single_custom_clip

        cat_with_voice = {**_make_cat_refs()[0], "voice_id": "dev_homo", "speaking": True}
        cat_silent = _make_cat_refs()[0]
        captured_prompts: List[str] = []

        def _vs_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(prompt)
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity and markings."
                    ],
                    "summary": "<Subject 1> delivers a witty remark.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - retains visual identity and proportions."
                    ],
                    "style_opening": "A candid live-action video with natural lighting.",
                    "detailed_description": (
                        "[Shot 1] <Subject 1> (S1) says in a clear expressive voice, "
                        "<d>[English] Welcome back to the studio.</d> Their mouth closes into a calm expression."
                    ),
                    "overall_soundscape": "Soft ambient room tone.",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            # Even if realism_30step is requested, Voice-Swap talking clip emits ZERO r34l1sm and ZERO <Audio>!
            res_vs = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[cat_with_voice],
                situation='Character greets viewers enthusiastically and says, "Welcome back to the studio."',
                render_profile="realism_30step",
                room_acoustics_preset="auto",
                env=env,
                agy_runner_fn=_vs_llm,
            )
            self.assertEqual(len(captured_prompts), 1)
            self.assertIn("VOICE-SWAP MODE ACTIVE", captured_prompts[0])
            self.assertIn("ZERO `<Audio N>`", captured_prompts[0])
            self.assertIn("ZERO artificial timestamps", captured_prompts[0])

            clip_vs = res_vs["clip"]
            self.assertEqual(clip_vs["voice_mode"], "voice_swap")
            self.assertEqual(clip_vs["dialogue_mode"], "dialogue_allowed")
            self.assertEqual(clip_vs["voice_references"], [])
            self.assertEqual(clip_vs["voice_swap"]["voice_id"], "dev_homo")
            self.assertEqual(clip_vs["voice_swap"]["master_ref_gcs_path"], "refs/voices/dev_homo/master_ref.wav")
            self.assertEqual(clip_vs["voice_swap"]["speaker_tag"], "S1")
            self.assertEqual(clip_vs["room_acoustics_preset"], "auto")
            self.assertEqual(clip_vs["room_acoustics_resolved"]["resolved_preset"], "subtle_room")
            self.assertNotIn("<Audio", clip_vs["prompt"])
            self.assertNotIn("r34l1sm", clip_vs["prompt"].lower())
            secs = parse_ref2va_sections(clip_vs["prompt"])
            self.assertTrue(secs["summary"].startswith("[reference generation]"))
            self.assertNotIn("audio reference", secs["summary"].lower())
            self.assertIn("<d>[English] Welcome back to the studio.</d>", secs["detailed_description"])

            # Silent clip defaults to voice_mode="native", voice_swap=None, publishes with 0 voice WAVs (EC-03)
            res_silent = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[cat_silent],
                situation="<Subject 1> naps peacefully in sunbeams.",
                verbatim=True,
                env=env,
            )
            self.assertEqual(res_silent["clip"]["voice_mode"], "native")
            self.assertIsNone(res_silent["clip"]["voice_swap"])
            self.assertEqual(res_silent["clip"]["voice_references"], [])
            store = ChannelGCSStore(gcs_store=self.gcs, env=env)
            pub_silent = store.publish_episode_manifest(
                "knightcore",
                {
                    "episode_id": "ep_fs046_silent_ec03",
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "clip_count": 1,
                    "clips": [res_silent["clip"]],
                    "assets": {"subjects": [cat_silent], "items": [], "sets": [], "styles": [], "voices": []},
                },
            )
            self.assertTrue(pub_silent["ok"])

    def test_multi_speaker_voice_swap_conflict_ec05_and_missing_voice_ref_ec06(self) -> None:
        from platodoom.channels import ChannelGCSStore, validate_clip_voice_swap
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError

        char1 = {**_make_cat_refs()[0], "voice_id": "dev_homo", "speaking": True}
        char2 = {
            "picture_slot": 2,
            "kind": "person",
            "category": "people",
            "id": "refs/people/costar_ortho.jpeg",
            "name": "costar_ortho.jpeg",
            "object_path": "refs/people/costar_ortho.jpeg",
            "label": "Subject 2",
            "voice_id": "narrator_deep",
            "speaking": True,
        }
        llm_called = {"count": 0}

        def _should_not_run(**kwargs: Any) -> Dict[str, Any]:
            llm_called["count"] += 1
            return {}

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            # EC-05: 2 speaking swapped voices in 1 clip -> fails fast BEFORE LLM call!
            with self.assertRaises(FilmsValidationError) as ctx_ec05:
                compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=[char1, char2],
                    situation="Both characters argue at once.",
                    env=env,
                    agy_runner_fn=_should_not_run,
                )
            self.assertEqual(ctx_ec05.exception.code, "MULTI_SPEAKER_VOICE_SWAP_CONFLICT")
            self.assertEqual(llm_called["count"], 0)
            self.assertEqual(ctx_ec05.exception.details["voice_ids"], ["dev_homo", "narrator_deep"])
            self.assertEqual(
                ctx_ec05.exception.details["recommended_actions"],
                ["split_into_single_speaker_clips", "switch_to_precision_override"],
            )

            # Also fails fast when multi-speaker passed via voice_swap["voice_ids"]
            with self.assertRaises(FilmsValidationError) as ctx_ec05_b:
                validate_clip_voice_swap(
                    {"voice_ids": ["dev_homo", "narrator_deep"]},
                    visual_references=[_make_cat_refs()[0]],
                    voice_mode="voice_swap",
                    clip_index=1,
                )
            self.assertEqual(ctx_ec05_b.exception.code, "MULTI_SPEAKER_VOICE_SWAP_CONFLICT")

            # Marking char2 speaking=False resolves to single speaker cleanly!
            char2_muted = {**char2, "speaking": False}
            res_ok = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char1, char2_muted],
                situation="<Subject 1> (S1) says, <d>[English] Only I am talking here.</d> while <Subject 2> listens.",
                verbatim=True,
                env=env,
            )
            self.assertEqual(res_ok["clip"]["voice_mode"], "voice_swap")
            self.assertEqual(res_ok["clip"]["voice_swap"]["voice_id"], "dev_homo")

            # EC-06: Publishing Voice-Swap clip with missing master_ref.wav fails fast BEFORE writing episode.json!
            store = ChannelGCSStore(gcs_store=self.gcs, env=env)
            ep_doc = {
                "episode_id": "ep_fs046_ec06_missing",
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 1,
                "clips": [res_ok["clip"]],
                "assets": {"subjects": [char1, char2_muted], "items": [], "sets": [], "styles": [], "voices": []},
            }
            with self.assertRaises(FilmsValidationError) as ctx_ec06:
                store.publish_episode_manifest("knightcore", ep_doc)
            self.assertEqual(ctx_ec06.exception.code, "MISSING_VOICE_STUDIO_REFERENCE")
            self.assertEqual(ctx_ec06.exception.details["voice_id"], "dev_homo")
            self.assertEqual(ctx_ec06.exception.details["object_path"], "refs/voices/dev_homo/master_ref.wav")
            self.assertIsNone(self.state.read_json("channels/knightcore/episodes/ep_fs046_ec06_missing/episode.json"))

            # Seed empty 0-byte master_ref.wav -> STILL fails fast with MISSING_VOICE_STUDIO_REFERENCE!
            self.state.seed("refs/voices/dev_homo/master_ref.wav", b"", content_type="audio/wav")
            with self.assertRaises(FilmsValidationError) as ctx_ec06_empty:
                store.publish_episode_manifest("knightcore", ep_doc)
            self.assertEqual(ctx_ec06_empty.exception.code, "MISSING_VOICE_STUDIO_REFERENCE")

            # Seed real master_ref.wav -> publish succeeds atomically!
            self.state.seed(
                "refs/voices/dev_homo/master_ref.wav",
                _make_tone_wav_bytes(duration_sec=4.0, sample_rate=48000, channels=1, freq_hz=210.0),
                content_type="audio/wav",
            )
            pub_ok = store.publish_episode_manifest("knightcore", ep_doc)
            self.assertTrue(pub_ok["ok"])
            self.assertIsNotNone(self.state.read_json("channels/knightcore/episodes/ep_fs046_ec06_missing/episode.json"))

            # Precision-Override clip referencing missing structured voice_id ALSO fails fast with MISSING_VOICE_STUDIO_REFERENCE
            self.state.seed(
                "voice_studio/jobs/job_po/outputs/line1.wav",
                _make_tone_wav_bytes(duration_sec=1.5, sample_rate=48000, channels=1, freq_hz=240.0),
                content_type="audio/wav",
            )
            po_dt = {
                "mode": "voice_studio_locked",
                "target_frame_count": 124,
                "lines": [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/tiniman_ortho.jpeg",
                        "voice_id": "ghost_voice_deleted",
                        "audio_gcs_path": "voice_studio/jobs/job_po/outputs/line1.wav",
                        "spoken_text": "Ready for action.",
                        "language": "English",
                        "start_offset_sec": 0.5,
                        "duration_sec": 1.5,
                    }
                ],
            }
            po_res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[_make_cat_refs()[0]],
                situation="<Subject 1> braces.",
                verbatim=True,
                dialogue_track=po_dt,
                env=env,
            )
            with self.assertRaises(FilmsValidationError) as ctx_po_missing:
                store.publish_episode_manifest(
                    "knightcore",
                    {
                        "episode_id": "ep_fs046_po_missing_voice",
                        "channel_id": "knightcore",
                        "episode_mode": "custom_clip_builder",
                        "clip_count": 1,
                        "clips": [po_res["clip"]],
                        "assets": {"subjects": [_make_cat_refs()[0]], "items": [], "sets": [], "styles": [], "voices": []},
                    },
                )
            self.assertEqual(ctx_po_missing.exception.code, "MISSING_VOICE_STUDIO_REFERENCE")
            self.assertEqual(ctx_po_missing.exception.details["voice_id"], "ghost_voice_deleted")

    def test_room_acoustics_and_voice_meta_optional_pitch_rvc_fields_ec16(self) -> None:
        from platodoom.channels import (
            ChannelGCSStore,
            resolve_room_acoustics_preset,
            validate_room_acoustics_preset,
        )
        from platodoom.films import FilmsValidationError
        from platodoom.voice_studio import VoiceStudioGCSStore, validate_voice_meta

        # Room acoustics resolution
        self.assertEqual(resolve_room_acoustics_preset("auto", scene_text="Walking down a school hallway")["resolved_preset"], "hallway")
        self.assertEqual(resolve_room_acoustics_preset("auto", scene_text="Standing on a windy rooftop plaza")["resolved_preset"], "outdoor")
        self.assertEqual(resolve_room_acoustics_preset("auto", scene_text="Sitting at a cozy kitchen table")["resolved_preset"], "subtle_room")
        dry_res = resolve_room_acoustics_preset("dry", scene_text="Cathedral corridor")
        self.assertEqual(dry_res["resolved_preset"], "dry")
        self.assertEqual(dry_res["wet_mix"], 0.0)
        for bad_ac in ("cathedral", "", True, 42):
            with self.assertRaises(FilmsValidationError) as ctx_ac:
                validate_room_acoustics_preset(bad_ac)
            self.assertEqual(ctx_ac.exception.code, "INVALID_ROOM_ACOUSTICS_PRESET")

        # voice_meta.json optional pitch_shift_semitones & rvc_model_gcs_path + legacy 15-field compat (EC-16)
        base_meta = {
            "voice_id": "dev_homo",
            "display_name": "Dev Homo",
            "origin": "cloned_recording",
            "language": "English",
            "ref_text": "Hello everyone.",
            "design_instruct": "",
            "duration_sec": 6.5,
            "sample_rate": 48000,
            "has_lora": False,
            "lora_gcs_prefix": None,
            "qwen_prompt_model_size": None,
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "cleanup_applied": True,
        }
        v_legacy = validate_voice_meta(base_meta)
        self.assertIsNone(v_legacy["pitch_shift_semitones"])
        self.assertIsNone(v_legacy["rvc_model_gcs_path"])

        v_full = validate_voice_meta(
            {
                **base_meta,
                "pitch_shift_semitones": -2.5,
                "rvc_model_gcs_path": "refs/voices/dev_homo/rvc/dev_homo_v2.pth",
            }
        )
        self.assertEqual(v_full["pitch_shift_semitones"], -2.5)
        self.assertEqual(v_full["rvc_model_gcs_path"], "refs/voices/dev_homo/rvc/dev_homo_v2.pth")

        for bad_pitch in (-12.5, 13.0, True, "up", float("nan")):
            with self.assertRaises(FilmsValidationError) as ctx_p:
                validate_voice_meta({**base_meta, "pitch_shift_semitones": bad_pitch})
            self.assertEqual(ctx_p.exception.code, "INVALID_VOICE_META")

        for bad_rvc in (
            "gs://bucket/refs/voices/dev_homo/m.pth",
            "refs/voices/other_voice/m.pth",
            "refs/voices/dev_homo/../escape.pth",
            "refs/voices/dev_homo/model.exe",
            "refs/people/tiniman.pth",
        ):
            with self.assertRaises(FilmsValidationError) as ctx_r:
                validate_voice_meta({**base_meta, "rvc_model_gcs_path": bad_rvc})
            self.assertEqual(ctx_r.exception.code, "INVALID_VOICE_META")

        # Persistence & hydration through VoiceStudioGCSStore + ChannelGCSStore.list_reference_files
        vstore = VoiceStudioGCSStore(self.gcs)
        wav_4s = _make_tone_wav_bytes(duration_sec=4.0, sample_rate=48000, channels=1, freq_hz=200.0)
        saved = vstore.save_structured_voice(
            voice_id="dev_homo",
            display_name="Dev Homo",
            master_wav_bytes=wav_4s,
            origin="cloned_recording",
            language="English",
            ref_text="Hello everyone.",
            pitch_shift_semitones=1.5,
            rvc_model_gcs_path="refs/voices/dev_homo/rvc/model.zip",
            overwrite=True,
        )
        self.assertEqual(saved["voice_meta"]["pitch_shift_semitones"], 1.5)
        self.assertEqual(saved["voice_meta"]["rvc_model_gcs_path"], "refs/voices/dev_homo/rvc/model.zip")

        # Missing RVC model fails verify_voice_reference fast; seeding makes it pass!
        with self.assertRaises(FilmsValidationError) as ctx_rvc_miss:
            vstore.verify_voice_reference("dev_homo")
        self.assertEqual(ctx_rvc_miss.exception.code, "MISSING_VOICE_STUDIO_REFERENCE")
        self.state.seed("refs/voices/dev_homo/rvc/model.zip", b"PK\x03\x04fakezip", content_type="application/zip")
        v_ok = vstore.verify_voice_reference("dev_homo")
        self.assertTrue(v_ok["ok"])
        self.assertEqual(v_ok["rvc_model_gcs_path"], "refs/voices/dev_homo/rvc/model.zip")

        # Hydrated in ChannelGCSStore.list_reference_files(include_voices=True)
        cstore = ChannelGCSStore(gcs_store=self.gcs)
        listed = cstore.list_reference_files(category="voices", include_voices=True)
        voices_list = listed["categories"]["voices"]
        dev_item = next(v for v in voices_list if v.get("voice_id") == "dev_homo")
        self.assertEqual(dev_item["pitch_shift_semitones"], 1.5)
        self.assertEqual(dev_item["rvc_model_gcs_path"], "refs/voices/dev_homo/rvc/model.zip")


# ---------------------------------------------------------------------------
# Group 4: Zero Regex Prompt Surgery & `needs_recompile` State Machine (EC-11)
# ---------------------------------------------------------------------------
class TestGroup4ZeroRegexSurgeryAndNeedsRecompile(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")
        self.state.seed(
            "refs/voices/dev_homo/master_ref.wav",
            _make_tone_wav_bytes(duration_sec=4.0, sample_rate=48000, channels=1, freq_hz=210.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "voice_studio/jobs/job_rc/outputs/take1.wav",
            _make_tone_wav_bytes(duration_sec=1.5, sample_rate=48000, channels=1, freq_hz=220.0),
            content_type="audio/wav",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_post_compile_edit_blocks_publish_until_clean_recompile_ec11(self) -> None:
        from platodoom.channels import (
            ChannelGCSStore,
            apply_clip_post_compile_edit,
            evaluate_clip_recompile_status,
        )
        from platodoom.episode_compiler import compile_single_custom_clip, reroll_single_clip
        from platodoom.films import FilmsValidationError

        cat_ref = {**_make_cat_refs()[0], "voice_id": "dev_homo", "speaking": True}
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[cat_ref],
                situation="<Subject 1> (S1) says, <d>[English] Original spoken line.</d>",
                verbatim=True,
                env=env,
            )
            clean_clip = res["clip"]
            self.assertFalse(clean_clip["needs_recompile"])
            self.assertEqual(len(clean_clip["compiled_input_hash"]), 64)
            self.assertFalse(evaluate_clip_recompile_status(clean_clip)["needs_recompile"])

            # Direct prompt patching is strictly forbidden (zero regex surgery)
            with self.assertRaises(FilmsValidationError) as ctx_reg:
                apply_clip_post_compile_edit(clean_clip, {"prompt": "hacked"})
            self.assertEqual(ctx_reg.exception.code, "REGEX_PROMPT_SURGERY_FORBIDDEN")

            # Editing spoken wording leaves prompt UNTOUCHED and flips needs_recompile=True
            edited_clip = apply_clip_post_compile_edit(
                clean_clip,
                {"situation": "<Subject 1> (S1) says, <d>[English] Updated wording after compile.</d>"},
            )
            self.assertEqual(edited_clip["prompt"], clean_clip["prompt"])
            self.assertTrue(edited_clip["needs_recompile"])
            self.assertEqual(edited_clip["recompile_reason"], "spoken_wording_edited")

            # Publish fails fast with CLIP_NEEDS_RECOMPILE and writes ZERO objects to GCS
            store = ChannelGCSStore(gcs_store=self.gcs, env=env)
            dirty_ep = {
                "episode_id": "ep_fs046_ec11_dirty",
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 1,
                "clips": [edited_clip],
                "assets": {"subjects": [cat_ref], "items": [], "sets": [], "styles": [], "voices": []},
            }
            with self.assertRaises(FilmsValidationError) as ctx_stale:
                store.publish_episode_manifest("knightcore", dirty_ep)
            self.assertEqual(ctx_stale.exception.code, "CLIP_NEEDS_RECOMPILE")
            self.assertEqual(ctx_stale.exception.details["stale_clip_indices"], [1])
            self.assertIsNone(self.state.read_json("channels/knightcore/episodes/ep_fs046_ec11_dirty/episode.json"))

            # Silent direct dict mutation (forgetting needs_recompile=True) is ALSO caught by fingerprint drift!
            silent_drift = copy.deepcopy(dirty_ep)
            silent_drift["clips"][0]["needs_recompile"] = False
            silent_drift["clips"][0]["recompile_reason"] = ""
            drift_status = evaluate_clip_recompile_status(silent_drift["clips"][0])
            self.assertTrue(drift_status["needs_recompile"])
            self.assertTrue(drift_status["hash_drifted"])
            with self.assertRaises(FilmsValidationError) as ctx_drift:
                store.publish_episode_manifest("knightcore", silent_drift)
            self.assertEqual(ctx_drift.exception.code, "CLIP_NEEDS_RECOMPILE")

            # Re-compiling via reroll_single_clip cleanly regenerates prompt, resets needs_recompile=False, and unblocks publish!
            def _reroll_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                return {
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 124,
                        "subject_definitions": [
                            "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity."
                        ],
                        "summary": "<Subject 1> delivers the revised line.",
                        "retention_analysis": [
                            "<Subject 1> (appears in [Shot 1]): fully_preserved - retains visual identity."
                        ],
                        "style_opening": "A candid live-action video.",
                        "detailed_description": (
                            "[Shot 1] <Subject 1> (S1) says in a clear expressive voice, "
                            "<d>[English] Updated wording after compile.</d> Mouth closes smoothly."
                        ),
                        "overall_soundscape": "Soft ambient room tone.",
                    }
                }

            rr = reroll_single_clip(
                {
                    "draft": dirty_ep,
                    "clip_index": 1,
                    "instruction": "Deliver the updated wording cleanly.",
                },
                env=env,
                agy_runner_fn=_reroll_llm,
            )
            self.assertFalse(rr["clip"]["needs_recompile"])
            self.assertNotEqual(rr["clip"]["compiled_input_hash"], clean_clip["compiled_input_hash"])
            self.assertIn("Updated wording after compile.", rr["clip"]["prompt"])
            pub_clean = store.publish_episode_manifest("knightcore", rr["draft"])
            self.assertTrue(pub_clean["ok"])

            # Clean Precision-Override publish (auto-assembling WAVs) MUST NOT falsely trip CLIP_NEEDS_RECOMPILE!
            po_dt = {
                "mode": "voice_studio_locked",
                "target_frame_count": 124,
                "lines": [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/tiniman_ortho.jpeg",
                        "voice_id": "dev_homo",
                        "audio_gcs_path": "voice_studio/jobs/job_rc/outputs/take1.wav",
                        "spoken_text": "Exact studio timing.",
                        "language": "English",
                        "start_offset_sec": 0.5,
                        "duration_sec": 1.5,
                    }
                ],
            }
            po_res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[_make_cat_refs()[0]],
                situation="<Subject 1> speaks precisely.",
                verbatim=True,
                dialogue_track=po_dt,
                env=env,
            )
            pub_po = store.publish_episode_manifest(
                "knightcore",
                {
                    "episode_id": "ep_fs046_po_clean_publish",
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "clip_count": 1,
                    "clips": [po_res["clip"]],
                    "assets": {"subjects": [_make_cat_refs()[0]], "items": [], "sets": [], "styles": [], "voices": []},
                },
            )
            self.assertTrue(pub_po["ok"])
            self.assertFalse(pub_po["episode"]["clips"][0]["needs_recompile"])


# ---------------------------------------------------------------------------
# Group 5: Exact 800-Sample 32 kHz Alignment & Speech-Span Export (EC-09, EC-10)
# ---------------------------------------------------------------------------
class TestGroup5Alignment800AndSpeechSpans(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")
        self.state.seed(
            "refs/voices/dev_homo/master_ref.wav",
            _make_tone_wav_bytes(duration_sec=5.0, sample_rate=48000, channels=1, freq_hz=210.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "voice_studio/jobs/job_ec09/outputs/line_5p4s.wav",
            _make_tone_wav_bytes(duration_sec=5.4, sample_rate=48000, channels=1, freq_hz=230.0),
            content_type="audio/wav",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_pure_stdlib_800_sample_wav_alignment_crop_input_false_ec10(self) -> None:
        from platodoom.dialogue_assembler import (
            align_sample_count_800,
            align_wav_32k_to_800_samples,
            probe_audio_file_exact,
        )
        from platodoom.films import FilmsValidationError

        self.assertEqual(align_sample_count_800(1), 800)
        self.assertEqual(align_sample_count_800(800), 800)
        self.assertEqual(align_sample_count_800(1601), 2400)
        self.assertEqual(align_sample_count_800(32400), 32800)
        self.assertEqual(align_sample_count_800(165201), 165600)
        for bad_n in (0, -1, True, 800.0):
            with self.assertRaises(FilmsValidationError) as ctx_n:
                align_sample_count_800(bad_n)  # type: ignore[arg-type]
            self.assertEqual(ctx_n.exception.code, "INVALID_AUDIO_ALIGNMENT_INPUT")

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            for in_samples, expected_out, ch, bps in (
                (1601, 2400, 2, 16),
                (32400, 32800, 1, 16),
                (165201, 165600, 2, 24),
                (3200, 3200, 2, 16),
            ):
                in_wav = td / f"in_{in_samples}_{ch}ch_{bps}b.wav"
                out_wav = td / f"out_{in_samples}_{ch}ch_{bps}b.wav"
                orig_pcm = _make_pcm_wav_file(in_wav, sample_count=in_samples, sample_rate=32000, channels=ch, bits_per_sample=bps)
                res = align_wav_32k_to_800_samples(in_wav, out_wav)
                self.assertTrue(res["ok"])
                self.assertFalse(res["crop_input"])
                self.assertEqual(res["input_sample_count"], in_samples)
                self.assertEqual(res["output_sample_count"], expected_out)
                self.assertEqual(res["padded_samples"], expected_out - in_samples)
                self.assertEqual(res["output_sample_count"] % 800, 0)
                self.assertEqual(res["audio_tokens"], expected_out // 800)

                # Byte-for-byte leading PCM preservation (0 leading samples dropped) + strictly zero tail padding
                out_bytes = out_wav.read_bytes()
                out_pcm = out_bytes[44:]
                self.assertEqual(out_pcm[: len(orig_pcm)], orig_pcm)
                tail_bytes = out_pcm[len(orig_pcm) :]
                self.assertEqual(tail_bytes, b"\x00" * ((expected_out - in_samples) * ch * (bps // 8)))
                probed = probe_audio_file_exact(out_wav)
                self.assertEqual(probed["sample_count"], expected_out)

            # In-place atomic alignment works cleanly
            inplace_wav = td / "inplace.wav"
            orig_in_pcm = _make_pcm_wav_file(inplace_wav, sample_count=1605, sample_rate=32000, channels=2, bits_per_sample=16)
            res_ip = align_wav_32k_to_800_samples(inplace_wav, inplace_wav)
            self.assertEqual(res_ip["output_sample_count"], 2400)
            self.assertEqual(inplace_wav.read_bytes()[44 : 44 + len(orig_in_pcm)], orig_in_pcm)

            # Wrong sample rate fails fast
            bad_sr = td / "bad_48k.wav"
            _make_pcm_wav_file(bad_sr, sample_count=1600, sample_rate=48000, channels=2, bits_per_sample=16)
            with self.assertRaises(FilmsValidationError) as ctx_sr:
                align_wav_32k_to_800_samples(bad_sr, td / "bad_out.wav")
            self.assertEqual(ctx_sr.exception.code, "INVALID_AUDIO_ALIGNMENT_INPUT")

    def test_precision_override_speech_spans_and_gcs_metadata_ec09(self) -> None:
        from platodoom.channels import compute_dialogue_track_hash
        from platodoom.dialogue_assembler import assemble_clip_dialogue_track

        refs = [_make_cat_refs()[0]]
        lines = [
            {
                "line_id": "line_01",
                "speaker_type": "character",
                "character_ref": "refs/people/tiniman_ortho.jpeg",
                "voice_id": "dev_homo",
                "audio_gcs_path": "voice_studio/jobs/job_ec09/outputs/line_5p4s.wav",
                "spoken_text": "Two point five seconds in and still crisp.",
                "language": "English",
                "start_offset_sec": 2.5,
                "duration_sec": 5.4,
            }
        ]
        asm = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_fs046_ec09",
            clip_index=1,
            visual_references=refs,
            lines=lines,
            num_frames=243,
            room_acoustics_preset="auto",
            scene_text="Echoing gym corridor",
        )
        self.assertTrue(asm["ok"])
        dt = asm["dialogue_track"]
        self.assertEqual(dt["target_frame_count"], 243)
        self.assertEqual(dt["target_audio_tokens"], 405)
        self.assertEqual(dt["assembled_guide_sample_count"], 324000)
        self.assertEqual(dt["assembled_guide_sample_count"] % 800, 0)
        self.assertFalse(dt["audio_vae_crop_input"])
        self.assertTrue(dt["ambient_bed_enabled"])
        self.assertEqual(dt["room_acoustics_preset"], "auto")
        self.assertEqual(dt["room_acoustics_resolved"]["resolved_preset"], "hallway")

        # EC-09: [2.5, 7.9] -> token span [100, 316], silent spans [0, 100] & [316, 405]
        self.assertEqual(len(dt["speech_spans"]), 1)
        sp0 = dt["speech_spans"][0]
        self.assertEqual(sp0["start_sec"], 2.5)
        self.assertEqual(sp0["end_sec"], 7.9)
        self.assertEqual(sp0["speaker_id"], "S1")
        self.assertEqual(sp0["voice_id"], "dev_homo")
        self.assertEqual(sp0["start_token"], 100)
        self.assertEqual(sp0["end_token"], 316)
        self.assertEqual(dt["speech_token_spans"], [[100, 316]])
        self.assertEqual(
            dt["silent_spans"],
            [
                {"start_sec": 0.0, "end_sec": 2.5, "start_token": 0, "end_token": 100},
                {"start_sec": 7.9, "end_sec": 10.125, "start_token": 316, "end_token": 405},
            ],
        )

        # GCS guide_32k.wav custom metadata carries exact speech_spans, crop_input=false, and stays < 2 KiB
        guide_meta = self.gcs.head_object(dt["assembled_guide_32k_gcs_path"])
        assert guide_meta is not None
        cm = guide_meta["metadata"]
        self.assertEqual(cm["audio_vae_crop_input"], "false")
        self.assertEqual(cm["room_acoustics_preset"], "auto")
        self.assertEqual(cm["room_acoustics_resolved"], "hallway")
        self.assertEqual(json.loads(cm["speech_token_spans"]), [[100, 316]])
        parsed_cm_spans = json.loads(cm["speech_spans"])
        self.assertEqual(parsed_cm_spans[0]["start_sec"], 2.5)
        self.assertEqual(parsed_cm_spans[0]["end_sec"], 7.9)
        self.assertEqual(parsed_cm_spans[0]["voice_id"], "dev_homo")
        meta_bytes = sum(len(k.encode()) + len(str(v).encode()) for k, v in cm.items())
        self.assertLess(meta_bytes, 2048)

        # Unchanged dialogue_track_hash contract preserves existing GCS cache compatibility
        expected_hash = compute_dialogue_track_hash(
            target_frame_count=243,
            target_audio_tokens=405,
            audio_policy="studio_dialogue_only",
            lines=dt["lines"],
        )
        self.assertEqual(dt["dialogue_track_hash"], expected_hash)


# ---------------------------------------------------------------------------
# Group 6: Render Profiles (`turbo_8step` <-> `base_20step`), Cold Import & Bundle
# ---------------------------------------------------------------------------
class TestGroup6RenderProfilesColdImportAndHygiene(unittest.TestCase):
    def test_render_profile_defaults_base_20step_stock_and_ec07_ec08_advisory(self) -> None:
        from platodoom.channels import (
            DEFAULT_RENDER_PROFILE_ID,
            get_channel_preferences,
            list_render_profiles,
            resolve_effective_render_profile_for_style,
            resolve_render_profile,
            save_channel_preferences,
            set_active_channel_id,
            validate_episode_manifest,
        )
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.visual_styles import DEFAULT_BASE_STEPS, resolve_visual_style

        self.assertEqual(DEFAULT_RENDER_PROFILE_ID, "turbo_8step")
        self.assertEqual(DEFAULT_BASE_STEPS, 20)

        ordered_ids = [p["profile_id"] for p in list_render_profiles("ref2va")]
        self.assertEqual(ordered_ids, ["turbo_8step", "base_20step", "base_30step", "realism_30step"])

        # Official Stock 20-step Base parameters (§5.3)
        b20 = resolve_render_profile("base_20step")
        self.assertEqual(b20["steps"], 20)
        self.assertEqual(b20["sampler"], "res_multistep")
        self.assertEqual(b20["scheduler"], "simple")
        self.assertEqual(b20["quantization"], "int8_convrot")
        self.assertEqual(b20["shift_video"], 12.0)
        self.assertEqual(b20["shift_audio"], 3.0)
        self.assertFalse(b20["use_realism_lora"])
        self.assertEqual(b20["realism_lora_strength"], 0.0)
        self.assertEqual(b20["realism_trigger_token"], "")

        # Fresh PLATODOOM_HOME defaults cleanly to turbo_8step & base_steps=20 with zero config.py seed leak
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            prefs = get_channel_preferences("knightcore", env=env)
            self.assertEqual(prefs["render_profile"], "turbo_8step")
            self.assertEqual(prefs["base_steps"], 20)

            # Writing active channel or unrelated preference does NOT leak legacy realism_30step / 30
            set_active_channel_id("knightcore", env=env)
            prefs_after_active = get_channel_preferences("knightcore", env=env)
            self.assertEqual(prefs_after_active["render_profile"], "turbo_8step")
            self.assertEqual(prefs_after_active["base_steps"], 20)

            save_channel_preferences({"aesthetic_vibe": "Crisp studio comedy."}, channel_id="knightcore", env=env)
            prefs_after_save = get_channel_preferences("knightcore", env=env)
            self.assertEqual(prefs_after_save["render_profile"], "turbo_8step")
            self.assertEqual(prefs_after_save["base_steps"], 20)

            # EC-07: Sticky base_20step is preserved on photorealistic mode (never silently overridden!)
            save_channel_preferences({"render_profile": "base_20step"}, channel_id="knightcore", env=env)
            photo = resolve_visual_style(episode_style="photorealistic")
            rp_sticky_b20 = resolve_effective_render_profile_for_style(None, visual_style=photo, channel_id="knightcore", env=env)
            self.assertEqual(rp_sticky_b20["profile_id"], "base_20step")

            # EC-08: Precision Override + turbo_8step keeps turbo_8step and attaches non-blocking advisory
            rp_po_turbo = resolve_effective_render_profile_for_style(
                "turbo_8step",
                visual_style=photo,
                has_precision_override=True,
                has_talking_clips=True,
                channel_id="knightcore",
                env=env,
            )
            self.assertEqual(rp_po_turbo["profile_id"], "turbo_8step")
            self.assertTrue(rp_po_turbo.get("precision_override_turbo_advisory"))
            self.assertIn("20-Step Base", rp_po_turbo.get("precision_override_advisory_message", ""))

            # Manifest-level EC-08 advisory verification
            cat_ref = _make_cat_refs()[0]
            po_dt = {
                "mode": "voice_studio_locked",
                "target_frame_count": 124,
                "lines": [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/tiniman_ortho.jpeg",
                        "voice_id": "dev_homo",
                        "audio_gcs_path": "voice_studio/jobs/job_ec08/outputs/take1.wav",
                        "spoken_text": "Testing turbo advisory.",
                        "language": "English",
                        "start_offset_sec": 0.5,
                        "duration_sec": 1.5,
                    }
                ],
            }
            po_clip = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[cat_ref],
                situation="<Subject 1> speaks cleanly.",
                verbatim=True,
                dialogue_track=po_dt,
                render_profile="turbo_8step",
                env=env,
            )["clip"]
            ep_val = validate_episode_manifest(
                {
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "render_profile": "turbo_8step",
                    "clip_count": 1,
                    "clips": [po_clip],
                    "assets": {"subjects": [cat_ref], "items": [], "sets": [], "styles": [], "voices": []},
                }
            )
            self.assertEqual(ep_val["render_profile"]["profile_id"], "turbo_8step")
            self.assertTrue(ep_val["render_profile"].get("precision_override_turbo_advisory"))
            self.assertTrue(bool(ep_val["render_profile"].get("precision_override_advisory_message")))

    def test_voice_swap_auto_language_normalizes_while_invalid_fails_fast(self) -> None:
        from platodoom.channels import FilmsValidationError, normalize_voice_language, validate_clip_voice_swap

        cat_ref = _make_cat_refs()[0]
        vs_auto = validate_clip_voice_swap(
            {
                "voice_id": "dev_homo",
                "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
                "language": "Auto",
            },
            voice_mode="voice_swap",
            visual_references=[cat_ref],
            clip_index=1,
        )
        self.assertEqual(vs_auto["language"], "English")
        self.assertEqual(normalize_voice_language("Auto"), "English")
        self.assertEqual(normalize_voice_language("auto"), "English")

        with self.assertRaises(FilmsValidationError) as ctx:
            validate_clip_voice_swap(
                {
                    "voice_id": "dev_homo",
                    "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
                    "language": "Klingon",
                },
                voice_mode="voice_swap",
                visual_references=[cat_ref],
                clip_index=1,
            )
        self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_LANGUAGE")

    def test_cold_import_hygiene_and_183_entry_bundle_parity(self) -> None:
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST

        # 1. Exact 183-entry lockstep parity between platodoom/bundle.py & bin/platodoom.mjs
        mjs = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs)
        self.assertIsNotNone(m)
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(list(RUNTIME_BUNDLE_MANIFEST), mjs_items)

        # 2. Subprocess cold-import probe verifying zero eager ML/DSP imports and <= 500 ms budget
        probe_code = (
            "import json, sys, time; "
            "t0 = time.perf_counter(); "
            "import platodoom.visual_styles, platodoom.dialogue_assembler, platodoom.voice_studio; "
            "ms = (time.perf_counter() - t0) * 1000.0; "
            "heavy = [m for m in ('numpy','scipy','torch','PIL','librosa','soundfile','google') if m in sys.modules]; "
            "print(json.dumps({'ms': round(ms, 2), 'heavy': heavy}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe_code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(proc.stdout.strip())
        self.assertEqual(info["heavy"], [], f"Unexpected eager third-party imports: {info['heavy']}")
        self.assertLessEqual(info["ms"], 500.0, f"Cold import exceeded 500 ms budget: {info['ms']} ms")


if __name__ == "__main__":
    unittest.main()
