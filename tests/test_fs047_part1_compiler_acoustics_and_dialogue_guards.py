"""
FS-047 Part 1 of 3 — Empty-Dialogue Guard Under `voice_swap`, Default `fully_preserved`
Set Retention & Set-Neutrality Prompting, Non-Hallucinated Operator-Only `room_acoustics_preset`,
Non-Blocking Voice-Reference Hygiene Advisories, Exact `ep_20261228134214` End-to-End Repro,
183-Entry `RUNTIME_BUNDLE_MANIFEST` Parity & Subprocess Cold-Import Budget.

Authoritative Part 1 Scope:
  - `ERR-03`, `ERR-05`, `FM-02`: `VOICE_SWAP_MISSING_SPOKEN_DIALOGUE` (HTTP 400, 0 LLM calls)
  - `ERR-04 (i)`, `FM-04`: `set` -> `fully_preserved` default + `FABRICATED_SET_ARCHITECTURE_TERM`
  - `ERR-04 (ii)`, `R-05`, `FM-04`: operator-only `room_acoustics_preset="auto"` + expanded outdoor keywords
  - `ERR-04 (iii)`, `FM-03`: non-blocking `voice_ref_advisories` across Voice Library, compile & GCS publish
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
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


def _make_tiniman_ref(*, voice_id: str = "trump", speaking: bool = True, slot: int = 1) -> Dict[str, Any]:
    ref: Dict[str, Any] = {
        "picture_slot": slot,
        "kind": "person",
        "category": "people",
        "id": "refs/people/tiniman_ortho.jpeg",
        "name": "tiniman_ortho.jpeg",
        "object_path": "refs/people/tiniman_ortho.jpeg",
        "label": "Subject 1",
        "provenance": "raw_photo",
    }
    if voice_id:
        ref["voice_id"] = voice_id
        ref["speaking"] = speaking
    return ref


def _make_outdoor_set_ref(*, slot: int = 2, retention_mode: str = "auto") -> Dict[str, Any]:
    ref: Dict[str, Any] = {
        "picture_slot": slot,
        "kind": "set",
        "category": "sets",
        "id": "channels/red-blue-surrealism/sets/IMG_2609.jpg",
        "name": "IMG_2609.jpg",
        "object_path": "channels/red-blue-surrealism/sets/IMG_2609.jpg",
        "label": "Set 1",
        "provenance": "raw_photo",
    }
    if retention_mode != "auto":
        ref["retention_mode"] = retention_mode
    return ref


def _make_prop_ref(*, slot: int = 2, retention_mode: str = "auto") -> Dict[str, Any]:
    ref: Dict[str, Any] = {
        "picture_slot": slot,
        "kind": "prop",
        "category": "assets",
        "asset_subfolder": "props",
        "id": "refs/assets/props/green_tube.png",
        "name": "green_tube.png",
        "object_path": "refs/assets/props/green_tube.png",
        "label": "green tube",
        "provenance": "raw_photo",
    }
    if retention_mode != "auto":
        ref["retention_mode"] = retention_mode
    return ref


def _make_trump_voice_meta(
    *,
    duration_sec: float = 5.44,
    cleanup_applied: bool = False,
    origin: str = "designed_voxcpm2",
    rvc_model_gcs_path: str | None = None,
) -> Dict[str, Any]:
    return {
        "schema_version": 1,
        "voice_id": "trump",
        "display_name": "dev homo",
        "origin": origin,
        "language": "Auto",
        "ref_text": "Devon is a tremendous friend. Really tremendous.",
        "design_instruct": "",
        "has_lora": False,
        "lora_gcs_prefix": None,
        "qwen_prompt_model_size": None,
        "default_character_ref": "refs/people/tiniman_ortho.jpeg",
        "duration_sec": duration_sec,
        "sample_rate": 48000,
        "cleanup_applied": cleanup_applied,
        "pitch_shift_semitones": None,
        "rvc_model_gcs_path": rvc_model_gcs_path,
        "created_at": "2026-12-27T19:58:43Z",
        "updated_at": "2026-12-27T19:58:43Z",
    }


# ---------------------------------------------------------------------------
# Group 1 — Spoken-Dialogue Detector & Fail-Fast VOICE_SWAP_MISSING_SPOKEN_DIALOGUE
# ---------------------------------------------------------------------------
class TestGroup1SpokenDialogueGuard(unittest.TestCase):
    def test_spoken_dialogue_detector_exhaustive_matrix(self) -> None:
        from platodoom.channels import has_explicit_spoken_dialogue_input

        false_cases = [
            "",
            "   \n\t  ",
            "<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs",
            "Character greets viewers enthusiastically.",
            "<Subject 1> shouts loudly at the sky, and runs away.",
            "<Subject 1> whispers softly to <Subject 2> in the dark.",
            "<Subject 1> inspects the dog's bowl and doesn't blink.",
            "<d>[English]</d>",
            "<Subject 1> says <d>[English]</d>",
            "In the '90s, the cats' bowls don't move.",
            "<Subject 1> yells at <Subject 2> from across the yard.",
            "<Subject 1> whispers nothing and turns away.",
        ]
        for text in false_cases:
            self.assertFalse(
                has_explicit_spoken_dialogue_input(text),
                msg=f"Expected False (no spoken dialogue) for: {text!r}",
            )

        true_cases = [
            '<Subject 1> says, "Tremendous flower field!"',
            "<Subject 1> yells: Get back here!",
            "<Subject 1> says, Watch out behind you!",
            "<Subject 1> whispers we need to leave now",
            "Dialogue: Move out.",
            "<Subject 1> (S1) says, <d>[English] Hello world.</d>",
            "<Subject 1> shouts “Hold the line!”",
            "<Subject 1> shouts 'Run now!'",
            "<Subject 1> says to <Subject 2>: Stay right there.",
        ]
        for text in true_cases:
            self.assertTrue(
                has_explicit_spoken_dialogue_input(text),
                msg=f"Expected True (authored spoken dialogue) for: {text!r}",
            )

    def test_all_four_compiler_entrypoints_fail_fast_with_zero_llm_calls(self) -> None:
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            compile_verbatim_episode,
            reroll_single_clip,
        )
        from platodoom.films import FilmsValidationError

        char_ref = _make_tiniman_ref(voice_id="trump", slot=1)
        action_only = "<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"
        voice_swap_payload = {
            "voice_id": "trump",
            "master_ref_gcs_path": "refs/voices/trump/master_ref.wav",
            "ref_text": "Stored voice studio clip words that Voice Swap ignores.",
            "language": "English",
        }
        llm_calls: List[str] = []

        def _should_never_run(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            llm_calls.append(prompt)
            raise AssertionError("LLM backend MUST NOT be invoked when VOICE_SWAP_MISSING_SPOKEN_DIALOGUE fires")

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}

            # 1a. compile_single_custom_clip (LLM path)
            with self.assertRaises(FilmsValidationError) as ctx1a:
                compile_single_custom_clip(
                    channel_id="red-blue-surrealism",
                    visual_references=[char_ref],
                    situation=action_only,
                    voice_mode="voice_swap",
                    voice_swap=voice_swap_payload,
                    env=env,
                    agy_runner_fn=_should_never_run,
                )
            self.assertEqual(ctx1a.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(ctx1a.exception.status_code, 400)
            self.assertEqual(len(llm_calls), 0)
            self.assertIn("Precision Override", ctx1a.exception.message)
            self.assertIn("situation", ctx1a.exception.message.lower())
            self.assertEqual(ctx1a.exception.details["voice_id"], "trump")
            self.assertTrue(ctx1a.exception.details["has_stored_ref_text"])
            self.assertIn("switch_to_precision_override", ctx1a.exception.details["recommended_actions"])

            # 1b. compile_single_custom_clip (verbatim path)
            with self.assertRaises(FilmsValidationError) as ctx1b:
                compile_single_custom_clip(
                    channel_id="red-blue-surrealism",
                    visual_references=[char_ref],
                    situation=action_only,
                    voice_mode="voice_swap",
                    voice_swap=voice_swap_payload,
                    verbatim=True,
                    env=env,
                )
            self.assertEqual(ctx1b.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(ctx1b.exception.status_code, 400)

            # 2. compile_episode_prompts (pre-LLM)
            with self.assertRaises(FilmsValidationError) as ctx2:
                compile_episode_prompts(
                    {
                        "channel_id": "knightcore",
                        "clip_count": 1,
                        "premise": action_only,
                        "subjects": [char_ref],
                        "clip_voice_modes": ["voice_swap"],
                        "clip_voice_swaps": [voice_swap_payload],
                    },
                    env=env,
                    agy_runner_fn=_should_never_run,
                )
            self.assertEqual(ctx2.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(ctx2.exception.status_code, 400)
            self.assertEqual(len(llm_calls), 0)

            # 3. compile_verbatim_episode
            with self.assertRaises(FilmsValidationError) as ctx3:
                compile_verbatim_episode(
                    {
                        "channel_id": "knightcore",
                        "clip_count": 1,
                        "premise": action_only,
                        "subjects": [char_ref],
                        "clips": [
                            {
                                "clip_index": 1,
                                "num_frames": 124,
                                "situation": action_only,
                                "detailed_description": f"[Shot 1] {action_only}.",
                                "voice_mode": "voice_swap",
                                "voice_swap": voice_swap_payload,
                            }
                        ],
                    },
                    env=env,
                )
            self.assertEqual(ctx3.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(ctx3.exception.status_code, 400)

            # 4a & 4b. reroll_single_clip (LLM & verbatim) when updated situation lacks speech
            base_ok = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char_ref],
                situation='<Subject 1> leaps forward and yells: "Tremendous day!"',
                raw_prompt='[Shot 1] <Subject 1> (S1) leaps forward and yells, <d>[English] Tremendous day!</d>',
                voice_mode="voice_swap",
                voice_swap=voice_swap_payload,
                verbatim=True,
                env=env,
            )
            draft_doc = {
                "episode_id": "ep_reroll_guard_test",
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 1,
                "premise": action_only,
                "assets": {"subjects": [char_ref], "items": [], "sets": [], "styles": [], "voices": []},
                "clips": [base_ok["clip"]],
            }
            with self.assertRaises(FilmsValidationError) as ctx4a:
                reroll_single_clip(
                    {
                        "draft": draft_doc,
                        "clip_index": 1,
                        "situation": action_only,
                        "level2_enabled": True,
                        "backend": "agy-local",
                    },
                    env=env,
                    agy_runner_fn=_should_never_run,
                )
            self.assertEqual(ctx4a.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(len(llm_calls), 0)

            with self.assertRaises(FilmsValidationError) as ctx4b:
                reroll_single_clip(
                    {
                        "draft": draft_doc,
                        "clip_index": 1,
                        "situation": action_only,
                        "prompt": f"[Shot 1] {action_only}.",
                        "level2_enabled": False,
                        "backend": "verbatim",
                    },
                    env=env,
                )
            self.assertEqual(ctx4b.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")

    def test_ec05_ordering_non_voice_swap_modes_and_zero_invented_dialogue_directive(self) -> None:
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError

        char1 = _make_tiniman_ref(voice_id="trump", slot=1)
        char2 = {
            "picture_slot": 2,
            "kind": "person",
            "category": "people",
            "id": "refs/people/friend.png",
            "name": "friend.png",
            "object_path": "refs/people/friend.png",
            "label": "Subject 2",
            "voice_id": "other_voice",
            "speaking": True,
        }
        action_only = "<Subject 1> and <Subject 2> walk across the meadow silently."

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}

            # Ordering invariant: EC-05 MULTI_SPEAKER_VOICE_SWAP_CONFLICT MUST fire BEFORE VOICE_SWAP_MISSING_SPOKEN_DIALOGUE
            with self.assertRaises(FilmsValidationError) as ctx_ec05:
                compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=[char1, char2],
                    situation=action_only,
                    voice_mode="voice_swap",
                    verbatim=True,
                    env=env,
                )
            self.assertEqual(ctx_ec05.exception.code, "MULTI_SPEAKER_VOICE_SWAP_CONFLICT")

            # Non-voice_swap modes with action-only situation continue compiling cleanly:
            # (a) native silent clip
            silent_ref = _make_tiniman_ref(voice_id="", slot=1)
            res_native = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[silent_ref],
                situation="<Subject 1> runs across the field.",
                voice_mode="native",
                verbatim=True,
                env=env,
            )
            self.assertTrue(res_native["ok"])
            self.assertEqual(res_native["clip"]["voice_mode"], "native")

            # (b) precision_override clip (uses dialogue_track audio, action-only situation is valid)
            po_dt = {
                "mode": "voice_studio_locked",
                "target_frame_count": 124,
                "lines": [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/tiniman_ortho.jpeg",
                        "voice_id": "trump",
                        "audio_gcs_path": "voice_studio/jobs/job1/outputs/line1.wav",
                        "spoken_text": "Exact pre-recorded line.",
                        "language": "English",
                        "start_offset_sec": 0.4,
                        "duration_sec": 1.6,
                    }
                ],
            }
            res_po = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[silent_ref],
                situation="<Subject 1> emerges from behind the green tube.",
                dialogue_track=po_dt,
                verbatim=True,
                env=env,
            )
            self.assertTrue(res_po["ok"])
            self.assertEqual(res_po["clip"]["voice_mode"], "precision_override")

            # (c) legacy_timbre clip
            res_legacy = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[silent_ref],
                voice_references=[
                    {
                        "audio_slot": 1,
                        "object_path": "refs/voices/legacy_hero.wav",
                        "name": "legacy_hero.wav",
                        "target_role": "subject",
                        "target_subject_slot": 1,
                        "language": "English",
                    }
                ],
                situation="<Subject 1> runs forward.",
                raw_prompt='[Shot 1] <Subject 1> (S1), using the voice timbre referenced from <Audio 1>, says, <d>[English] Onward!</d>',
                voice_mode="legacy_timbre",
                verbatim=True,
                env=env,
            )
            self.assertTrue(res_legacy["ok"])
            self.assertEqual(res_legacy["clip"]["voice_mode"], "legacy_timbre")

            # Prompt inspection: voice_swap LLM prompt includes ZERO INVENTED DIALOGUE anti-fabrication rule
            captured: List[str] = []

            def _vs_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                captured.append(prompt)
                return {
                    "clip": {
                        "clip_index": 1,
                        "num_frames": 243,
                        "subject_definitions": [
                            "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity, silhouette, proportions, markings, and surface traits.",
                        ],
                        "summary": "<Subject 1> calls out brightly.",
                        "retention_analysis": [
                            "<Subject 1> (appears in [Shot 1]): fully_preserved - preserves full visual identity directly from the reference image.",
                        ],
                        "style_opening": "Candid live-action footage in natural sunlight.",
                        "detailed_description": (
                            "[Shot 1] <Subject 1> (S1) runs toward camera and yells in a lively voice, "
                            "<d>[English] Tremendous day!</d> Their mouth closes as they pause."
                        ),
                        "overall_soundscape": "Soft footsteps and light breeze.",
                    }
                }

            res_llm = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char1],
                situation='<Subject 1> runs toward camera and yells: "Tremendous day!"',
                num_frames=243,
                env=env,
                agy_runner_fn=_vs_llm,
            )
            self.assertTrue(res_llm["ok"])
            self.assertEqual(len(captured), 1)
            self.assertIn("ZERO INVENTED DIALOGUE", captured[0])
            self.assertIn("NEVER invent, fabricate, extrapolate, or pad", captured[0])


# ---------------------------------------------------------------------------
# Group 2 — Default fully_preserved for set References & Set-Neutrality Guard
# ---------------------------------------------------------------------------
class TestGroup2SetRetentionAndNeutralPrompting(unittest.TestCase):
    def test_set_defaults_fully_preserved_across_styles_and_manual_overrides_honored(self) -> None:
        from platodoom.channels import (
            PROHIBITED_FABRICATED_ANATOMY_PATTERNS,
            PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS,
            format_ref2va_prompt,
        )
        from platodoom.episode_compiler import (
            MINIMAX_H3_REF2VA_SYSTEM_PROMPT,
            _format_ref_slot_for_llm,
        )
        from platodoom.visual_styles import (
            build_default_retention_explanation,
            resolve_effective_clip_provenance,
            resolve_effective_visual_retention,
            resolve_ref_image_size,
            resolve_visual_style,
        )

        # Immutable anatomy pattern count + new set architecture pattern count
        self.assertEqual(len(PROHIBITED_FABRICATED_ANATOMY_PATTERNS), 17)
        self.assertEqual(len(PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS), 20)

        set_ref = _make_outdoor_set_ref(slot=1)
        prop_ref = _make_prop_ref(slot=2)
        style_ref = {
            "picture_slot": 3,
            "kind": "style",
            "category": "styles",
            "id": "refs/styles/surreal.png",
            "name": "surreal.png",
            "object_path": "refs/styles/surreal.png",
        }
        kf_ref = {**set_ref, "frame_role": "start_frame"}

        styles_to_test = (
            resolve_visual_style(episode_style="photorealistic"),
            resolve_visual_style(episode_style="low_poly_ps2"),
            resolve_visual_style(episode_style="claymation"),
            resolve_visual_style(episode_style={"preset": "custom", "prompt": "Red-blue surrealism with stark contrast."}),
        )
        for vs in styles_to_test:
            prov = resolve_effective_clip_provenance(set_ref, vs)
            self.assertEqual(prov["recommended_marker"], "fully_preserved", vs)
            ret = resolve_effective_visual_retention(set_ref, vs)
            self.assertEqual(ret["locked_marker"], "fully_preserved", vs)
            self.assertFalse(ret["is_manual_override"])
            self.assertIsNone(ret["high_conflict_advisory"])
            self.assertEqual(ret["advisory_message"], "")

            # build_default_retention_explanation emits zero "architectural" wording across all 4 markers
            for mk in ("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"):
                expl = build_default_retention_explanation("set", mk, prov, is_stylized=bool(vs["is_stylized"]))
                self.assertNotIn("architectur", expl.lower(), (vs, mk, expl))

            # _format_ref_slot_for_llm emits ENVIRONMENT-NEUTRAL with leading "set (location environment)" prefix
            slot_line = _format_ref_slot_for_llm(1, set_ref, visual_style=vs, subject_slot=1)
            self.assertIn(": set (location environment)", slot_line)
            self.assertIn("ENVIRONMENT-NEUTRAL", slot_line)

        # Manual per-set overrides & keep_as_is=False / provenance_override="raw_photo" honored
        styl_vs = styles_to_test[3]
        for mk in ("partially_preserved", "attribute_transfer", "weak_reference"):
            ov = resolve_effective_visual_retention({**set_ref, "retention_mode": mk}, styl_vs)
            self.assertTrue(ov["is_manual_override"])
            self.assertEqual(ov["locked_marker"], mk)
            self.assertIsNone(ov["high_conflict_advisory"])

        self.assertEqual(
            resolve_effective_clip_provenance({**set_ref, "keep_as_is": False}, styl_vs)["recommended_marker"],
            "partially_preserved",
        )
        self.assertEqual(
            resolve_effective_clip_provenance({**set_ref, "provenance_override": "raw_photo"}, styl_vs)["recommended_marker"],
            "partially_preserved",
        )

        # Non-set invariants preserved
        self.assertEqual(resolve_effective_visual_retention(style_ref, styl_vs)["locked_marker"], "attribute_transfer")
        self.assertEqual(resolve_effective_visual_retention(kf_ref, styl_vs)["locked_marker"], "fully_preserved")
        self.assertEqual(resolve_effective_visual_retention(prop_ref, styl_vs)["locked_marker"], "partially_preserved")
        prop_forced = resolve_effective_visual_retention({**prop_ref, "retention_mode": "fully_preserved"}, styl_vs)
        self.assertEqual(prop_forced["high_conflict_advisory"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")

        # Set-only stylized episode keeps ref_image_size == "match" (L4 VRAM budget)
        self.assertEqual(resolve_ref_image_size([set_ref], is_stylized=True, visual_style=styl_vs), "match")

        # format_ref2va_prompt & system prompt are environment-neutral
        self.assertIn("STRICT ENVIRONMENT / SET-NEUTRALITY RULE", MINIMAX_H3_REF2VA_SYSTEM_PROMPT)
        formatted = format_ref2va_prompt(
            summary="<Subject 1> opens wide.",
            detailed_description="[Shot 1] Wide glide across <Subject 1>.",
            overall_soundscape="Soft outdoor breeze.",
            style_opening="Bold red-blue surrealism.",
            references=[set_ref],
            visual_style=styl_vs,
        )
        self.assertNotIn("architectur", formatted.lower())

    def test_fabricated_set_architecture_terms_rejected_and_exemptions_honored(self) -> None:
        from platodoom.channels import (
            PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS,
            find_fabricated_set_architecture_terms,
            format_ref2va_prompt,
            validate_episode_manifest,
            validate_ref2va_prompt,
        )
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import resolve_visual_style

        styl_vs = resolve_visual_style(episode_style={"preset": "custom", "prompt": "Red-blue surrealism."})
        char_ref = _make_tiniman_ref(voice_id="", slot=1)
        set_ref = _make_outdoor_set_ref(slot=2)

        # Every single one of the 20 prohibited patterns is detected when absent from operator_text
        for term, _pat in PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS:
            sample = f"The scene unfolds inside a bleak {term} under harsh light."
            hits = find_fabricated_set_architecture_terms({"detailed_description": sample}, allowed_source_text="")
            self.assertTrue(len(hits) >= 1, f"Expected violation for term={term!r}")
            self.assertEqual(hits[0]["term"], term)

            # Exemption (a): explicitly authored in operator_text
            exempt_hits = find_fabricated_set_architecture_terms(
                {"detailed_description": sample},
                allowed_source_text=f"Walk through the {term} calmly.",
            )
            self.assertEqual(exempt_hits, [], f"Expected operator_text exemption for term={term!r}")

            # Exemption (b): spoken strictly inside <d>...</d>
            spoken_sample = f"[Shot 1] <Subject 1> (S1) says, <d>[English] Escape the {term}!</d>"
            spoken_hits = find_fabricated_set_architecture_terms(
                {"detailed_description": spoken_sample},
                allowed_source_text="",
            )
            self.assertEqual(spoken_hits, [], f"Expected <d> exemption for term={term!r}")

        # validate_ref2va_prompt rejects fabricated corridor/fluorescent over fully_preserved set ref
        rogue_prompt = format_ref2va_prompt(
            summary="<Subject 1> sprints through a sterile backrooms corridor in <Subject 2>.",
            detailed_description="[Shot 1] <Subject 1> sprints beneath overhead fluorescent panels inside <Subject 2>.",
            overall_soundscape="Loud fluorescent hum echoing down the hallway.",
            style_opening="Bold red-blue surrealism with vivid lighting.",
            references=[char_ref, set_ref],
            visual_style=styl_vs,
        )
        with self.assertRaises(FilmsValidationError) as ctx_rogue:
            validate_ref2va_prompt(
                rogue_prompt,
                [char_ref, set_ref],
                visual_style=styl_vs,
                strict_style_sections=True,
                enforce_appearance_neutrality=True,
                operator_text="<Subject 1> runs forward across the field.",
            )
        self.assertEqual(ctx_rogue.exception.code, "FABRICATED_SET_ARCHITECTURE_TERM")
        self.assertEqual(ctx_rogue.exception.status_code, 400)

        # Exemption (a) end-to-end: operator explicitly requested backrooms corridor & fluorescent panels + hallway
        validate_ref2va_prompt(
            rogue_prompt,
            [char_ref, set_ref],
            visual_style=styl_vs,
            strict_style_sections=True,
            enforce_appearance_neutrality=True,
            operator_text="<Subject 1> runs down a sterile backrooms corridor under fluorescent panels with fluorescent hum in the hallway.",
        )

        # Exemption (c): clips with NO fully_preserved set ref (person-only OR manually downgraded set) are NOT blocked
        person_only_prompt = format_ref2va_prompt(
            summary="<Subject 1> sprints down a corridor.",
            detailed_description="[Shot 1] <Subject 1> runs down a corridor.",
            overall_soundscape="Footsteps.",
            style_opening="Bold red-blue surrealism.",
            references=[char_ref],
            visual_style=styl_vs,
        )
        validate_ref2va_prompt(
            person_only_prompt,
            [char_ref],
            visual_style=styl_vs,
            strict_style_sections=True,
            enforce_appearance_neutrality=True,
            operator_text="<Subject 1> sprints.",
        )
        partial_set = _make_outdoor_set_ref(slot=2, retention_mode="partially_preserved")
        partial_set_prompt = format_ref2va_prompt(
            summary="<Subject 1> walks through a corridor in <Subject 2>.",
            detailed_description="[Shot 1] <Subject 1> walks through a corridor inside <Subject 2>.",
            overall_soundscape="Footsteps.",
            style_opening="Bold red-blue surrealism.",
            references=[char_ref, partial_set],
            visual_style=styl_vs,
        )
        validate_ref2va_prompt(
            partial_set_prompt,
            [char_ref, partial_set],
            visual_style=styl_vs,
            strict_style_sections=True,
            enforce_appearance_neutrality=True,
            operator_text="<Subject 1> walks.",
        )

        # Flat-prompt fallback in validate_episode_manifest also enforces FABRICATED_SET_ARCHITECTURE_TERM
        flat_manifest = {
            "episode_id": "ep_flat_set_guard",
            "channel_id": "red-blue-surrealism",
            "episode_mode": "custom_clip_builder",
            "clip_count": 1,
            "visual_style": styl_vs,
            "assets": {"subjects": [char_ref], "items": [], "sets": [set_ref], "styles": [], "voices": []},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "situation": "<Subject 1> runs forward.",
                    "references": [char_ref, set_ref],
                    "voice_references": [],
                    "prompt": "<Picture 1> runs through a sterile corridor beneath fluorescent panels in <Picture 2>.",
                }
            ],
        }
        with self.assertRaises(FilmsValidationError) as ctx_flat:
            validate_episode_manifest(
                flat_manifest,
                strict_profile=False,
                enforce_appearance_neutrality=True,
            )
        self.assertEqual(ctx_flat.exception.code, "FABRICATED_SET_ARCHITECTURE_TERM")

        # Real-world channel style_opening nuance: a channel's own configured visual_style.prompt
        # (e.g. red-blue-surrealism's "Liminal, fever-dream backrooms aesthetic") is permitted ONLY in the
        # pre-[Shot 1] style_opening line (so Verbatim compiles work), NEVER inside [Shot 1], summary, or soundscape!
        backrooms_style = resolve_visual_style(
            episode_style={
                "preset": "custom",
                "prompt": "Liminal, fever-dream backrooms aesthetic: surreal lighting and bold color contrast.",
            }
        )
        ok_style_opening_only = format_ref2va_prompt(
            summary="<Subject 1> runs across <Subject 2>.",
            detailed_description="[Shot 1] <Subject 1> sprints briskly across <Subject 2>.",
            overall_soundscape="Brisk footsteps and light breeze.",
            style_opening="The video is rendered in Liminal, fever-dream backrooms aesthetic: surreal lighting and bold color contrast.",
            references=[char_ref, set_ref],
            visual_style=backrooms_style,
        )
        validate_ref2va_prompt(
            ok_style_opening_only,
            [char_ref, set_ref],
            visual_style=backrooms_style,
            strict_style_sections=True,
            enforce_appearance_neutrality=True,
            operator_text="<Subject 1> runs across the field.",
        )
        leaked_into_shot = format_ref2va_prompt(
            summary="<Subject 1> runs across <Subject 2>.",
            detailed_description="[Shot 1] <Subject 1> runs through the backrooms inside <Subject 2>.",
            overall_soundscape="Brisk footsteps.",
            style_opening="The video is rendered in Liminal, fever-dream backrooms aesthetic: surreal lighting and bold color contrast.",
            references=[char_ref, set_ref],
            visual_style=backrooms_style,
        )
        with self.assertRaises(FilmsValidationError) as ctx_bleed:
            validate_ref2va_prompt(
                leaked_into_shot,
                [char_ref, set_ref],
                visual_style=backrooms_style,
                strict_style_sections=True,
                enforce_appearance_neutrality=True,
                operator_text="<Subject 1> runs across the field.",
            )
        self.assertEqual(ctx_bleed.exception.code, "FABRICATED_SET_ARCHITECTURE_TERM")


# ---------------------------------------------------------------------------
# Group 3 — Non-Hallucinated room_acoustics_preset="auto" Across All Part 1 Callers
# ---------------------------------------------------------------------------
class TestGroup3NonHallucinatedRoomAcoustics(unittest.TestCase):
    def test_outdoor_keyword_expansion_and_manual_overrides(self) -> None:
        from platodoom.channels import resolve_room_acoustics_preset

        for kw in (
            "flower field",
            "sunny meadow",
            "garden path",
            "back yard",
            "open lawn",
            "grassy hill",
            "mountain ridge",
            "river valley",
            "desert trail",
            "open air picnic",
            "blue sky overhead",
            "city street",
            "windy rooftop",
        ):
            res = resolve_room_acoustics_preset("auto", scene_text=f"Character runs across a {kw}.")
            self.assertEqual(res["resolved_preset"], "outdoor", kw)
            self.assertAlmostEqual(res["wet_mix"], 0.05)
            self.assertAlmostEqual(res["decay_sec"], 0.18)

        for hw in ("school hallway", "concrete corridor", "subway tunnel", "echoing stairwell"):
            res = resolve_room_acoustics_preset("auto", scene_text=f"Walking through a {hw}.")
            self.assertEqual(res["resolved_preset"], "hallway", hw)
            self.assertAlmostEqual(res["wet_mix"], 0.15)
            self.assertAlmostEqual(res["decay_sec"], 0.85)

        neutral = resolve_room_acoustics_preset(
            "auto",
            scene_text="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs",
        )
        self.assertEqual(neutral["resolved_preset"], "subtle_room")
        self.assertAlmostEqual(neutral["wet_mix"], 0.10)
        self.assertAlmostEqual(neutral["decay_sec"], 0.35)

        # Manual presets always override text
        self.assertEqual(resolve_room_acoustics_preset("hallway", scene_text="Sunny flower meadow")["resolved_preset"], "hallway")
        self.assertEqual(resolve_room_acoustics_preset("outdoor", scene_text="Long sterile corridor")["resolved_preset"], "outdoor")
        self.assertEqual(resolve_room_acoustics_preset("subtle_room", scene_text="Echoing stairwell")["resolved_preset"], "subtle_room")
        self.assertEqual(resolve_room_acoustics_preset("dry", scene_text="Echoing hallway")["resolved_preset"], "dry")

    def test_validate_manifest_hydrator_and_post_edit_ignore_hallucinated_prompt_text(self) -> None:
        from platodoom.channels import (
            apply_clip_post_compile_edit,
            format_ref2va_prompt,
            validate_episode_manifest,
        )
        from platodoom.episode_compiler import compile_episode_prompts, compile_single_custom_clip

        char_ref = _make_tiniman_ref(voice_id="", slot=1)
        action_only = "<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs"

        # 1. validate_episode_manifest MUST ignore "corridor" / "hallway" inside compiled prompt_text
        hallucinated_prompt = format_ref2va_prompt(
            summary="<Subject 1> runs through a sterile backrooms corridor.",
            detailed_description="[Shot 1] <Subject 1> dashes down a long hallway with echoing corridor reverb.",
            overall_soundscape="Hollow hallway echo and buzzing lights.",
            style_opening="Candid live-action shot.",
            references=[char_ref],
        )
        manifest = {
            "episode_id": "ep_acoustics_manifest_repro",
            "channel_id": "knightcore",
            "episode_mode": "custom_clip_builder",
            "clip_count": 1,
            "premise": action_only,
            "assets": {"subjects": [char_ref], "items": [], "sets": [], "styles": [], "voices": []},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "situation": action_only,
                    "room_acoustics_preset": "auto",
                    "references": [char_ref],
                    "voice_references": [],
                    "prompt": hallucinated_prompt,
                }
            ],
        }
        validated = validate_episode_manifest(manifest, strict_profile=True)
        self.assertEqual(validated["clips"][0]["room_acoustics_resolved"]["resolved_preset"], "subtle_room")

        # 2. _validate_and_hydrate_compiled_clips via compile_episode_prompts MUST ignore LLM detailed_description "corridor"
        def _corridor_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            return {
                "clips": [
                    {
                        "clip_index": 1,
                        "num_frames": 124,
                        "subject_definitions": [
                            "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity.",
                        ],
                        "summary": "<Subject 1> sprints along a long corridor.",
                        "retention_analysis": [
                            "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps visual identity.",
                        ],
                        "style_opening": "Candid live-action shot.",
                        "detailed_description": "[Shot 1] <Subject 1> runs along a quiet corridor toward camera.",
                        "overall_soundscape": "Soft footsteps.",
                    }
                ]
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            ep_llm = compile_episode_prompts(
                {
                    "channel_id": "knightcore",
                    "clip_count": 1,
                    "premise": action_only,
                    "subjects": [char_ref],
                    "clip_room_acoustics_presets": ["auto"],
                },
                env=env,
                agy_runner_fn=_corridor_llm,
            )
            self.assertEqual(ep_llm["clips"][0]["room_acoustics_resolved"]["resolved_preset"], "subtle_room")

            # 3. apply_clip_post_compile_edit MUST NOT fall back to compiled prompt & MUST sync auto on situation edit
            clip_empty_sit = copy.deepcopy(validated["clips"][0])
            clip_empty_sit["situation"] = ""
            edited_auto = apply_clip_post_compile_edit(clip_empty_sit, {"room_acoustics_preset": "auto"})
            self.assertEqual(edited_auto["room_acoustics_resolved"]["resolved_preset"], "subtle_room")

            edited_outdoor = apply_clip_post_compile_edit(
                edited_auto,
                {"situation": "Standing in a sunny flower field under blue sky."},
            )
            self.assertEqual(edited_outdoor["room_acoustics_resolved"]["resolved_preset"], "outdoor")

            # 4. compile_single_custom_clip with pasted Ref2VA raw_prompt and empty situation MUST NOT scan Ref2VA prompt
            res_pasted = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char_ref],
                situation="",
                raw_prompt=hallucinated_prompt,
                room_acoustics_preset="auto",
                verbatim=True,
                env=env,
            )
            self.assertEqual(res_pasted["clip"]["room_acoustics_resolved"]["resolved_preset"], "subtle_room")


# ---------------------------------------------------------------------------
# Group 4 — Non-Blocking Voice-Reference Hygiene Advisories
# ---------------------------------------------------------------------------
class TestGroup4VoiceReferenceHygieneAdvisories(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState(bucket="test-fs047-bucket")
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")
        self.state.seed("channels/red-blue-surrealism/sets/IMG_2609.jpg", TINY_PNG_BYTES, content_type="image/jpeg")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_evaluate_voice_reference_hygiene_direct_unit_matrix(self) -> None:
        from platodoom.voice_studio import evaluate_voice_reference_hygiene

        # Empty / None -> []
        self.assertEqual(evaluate_voice_reference_hygiene(None), [])
        self.assertEqual(evaluate_voice_reference_hygiene({}), [])

        # Short + uncleaned human clone -> 2 warning advisories
        adv_clone = evaluate_voice_reference_hygiene(
            {"duration_sec": 5.44, "cleanup_applied": False, "origin": "cloned_recording"},
            voice_id="trump",
            clip_index=1,
        )
        self.assertEqual([a["code"] for a in adv_clone], ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED"])
        self.assertTrue(all(a["severity"] == "warning" for a in adv_clone))
        self.assertTrue(all(a["clip_index"] == 1 and a["voice_id"] == "trump" for a in adv_clone))

        # Short + uncleaned synthetic (voxcpm2 & qwen3) -> all 3 warning advisories
        for syn_origin in ("designed_voxcpm2", "designed_qwen3"):
            adv_syn = evaluate_voice_reference_hygiene(
                {"duration_sec": 5.44, "cleanup_applied": False, "origin": syn_origin},
                voice_id="trump",
            )
            self.assertEqual(
                [a["code"] for a in adv_syn],
                ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
            )
            self.assertTrue(all(a["severity"] == "warning" for a in adv_syn))

        # Clean >= 6.0s recording -> []
        self.assertEqual(
            evaluate_voice_reference_hygiene(
                {"duration_sec": 8.0, "cleanup_applied": True, "origin": "cloned_recording"},
                voice_id="clean_voice",
            ),
            [],
        )

        # RVC model bound -> downgrades severity to "info"
        adv_rvc = evaluate_voice_reference_hygiene(
            {"duration_sec": 5.44, "cleanup_applied": False, "origin": "designed_voxcpm2"},
            voice_id="trump",
            rvc_model_gcs_path="refs/voices/trump/rvc/m.pth",
        )
        self.assertEqual(len(adv_rvc), 3)
        self.assertTrue(all(a["severity"] == "info" for a in adv_rvc))
        self.assertTrue(all(a["details"]["has_rvc_model"] is True for a in adv_rvc))

    def test_loopback_gcs_voice_listing_dedup_validation_publish_and_compile_advisories(self) -> None:
        from platodoom.channels import (
            ChannelGCSStore,
            compute_clip_compile_fingerprint,
            validate_clip_voice_swap,
        )
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.voice_studio import VoiceStudioGCSStore, verify_voice_studio_reference_on_gcs

        short_wav = _make_tone_wav_bytes(duration_sec=5.44, sample_rate=48000, channels=1, freq_hz=200.0)
        vmeta = _make_trump_voice_meta(duration_sec=5.44, cleanup_applied=False, origin="designed_voxcpm2")
        self.state.seed("refs/voices/trump/master_ref.wav", short_wav, content_type="audio/wav")
        self.state.seed("refs/voices/trump/voice_meta.json", json.dumps(vmeta).encode("utf-8"), content_type="application/json")
        self.state.seed("refs/voices/legacy_flat.wav", short_wav, content_type="audio/wav")

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            store = ChannelGCSStore(gcs_store=self.gcs, env=env)
            vstore = VoiceStudioGCSStore(self.gcs, env=env)

            # 1. list_reference_files & VoiceStudioGCSStore.list_voices surface advisories with ZERO head_object calls
            head_calls: List[str] = []
            orig_head = self.gcs.head_object

            def _counting_head(obj_path: str) -> Any:
                head_calls.append(obj_path)
                return orig_head(obj_path)

            self.gcs.head_object = _counting_head  # type: ignore[method-assign]
            try:
                listed_refs = store.list_reference_files(category="voices", include_voices=True)
                self.assertEqual(len(head_calls), 0)
                voices_list = listed_refs["categories"]["voices"]
                trump_item = next(v for v in voices_list if v.get("voice_id") == "trump")
                flat_item = next(v for v in voices_list if not v.get("structured"))
                self.assertEqual(
                    [a["code"] for a in trump_item["voice_ref_advisories"]],
                    ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
                )
                self.assertEqual(flat_item["voice_ref_advisories"], [])

                vs_listed = vstore.list_voices()
                self.assertEqual(len(head_calls), 0)
                vs_trump = next(v for v in vs_listed["voices"] if v.get("voice_id") == "trump")
                self.assertEqual(len(vs_trump["voice_ref_advisories"]), 3)
            finally:
                self.gcs.head_object = orig_head  # type: ignore[method-assign]

            # 2. verify_voice_studio_reference_on_gcs returns non-blocking advisories
            ver = verify_voice_studio_reference_on_gcs(self.gcs, "trump", clip_index=1)
            self.assertTrue(ver["ok"])
            self.assertEqual(
                [a["code"] for a in ver["voice_ref_advisories"]],
                ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
            )

            # 3. validate_clip_voice_swap & compile_single_custom_clip surface advisories without GCS I/O
            #    and do NOT affect compute_clip_compile_fingerprint!
            char_ref = _make_tiniman_ref(voice_id="trump", slot=1)
            vs_with_meta = validate_clip_voice_swap(
                {"voice_id": "trump", "voice_meta": vmeta},
                visual_references=[char_ref],
                voice_mode="voice_swap",
                clip_index=1,
            )
            vs_no_meta = validate_clip_voice_swap(
                {"voice_id": "trump"},
                visual_references=[char_ref],
                voice_mode="voice_swap",
                clip_index=1,
            )
            self.assertEqual(len(vs_with_meta["voice_ref_advisories"]), 3)
            self.assertEqual(vs_no_meta["voice_ref_advisories"], [])

            c_with = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char_ref],
                situation='<Subject 1> says, "Hello there!"',
                raw_prompt='[Shot 1] <Subject 1> (S1) says, <d>[English] Hello there!</d>',
                voice_mode="voice_swap",
                voice_swap={"voice_id": "trump", "voice_meta": vmeta},
                verbatim=True,
                env=env,
            )
            c_without = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[char_ref],
                situation='<Subject 1> says, "Hello there!"',
                raw_prompt='[Shot 1] <Subject 1> (S1) says, <d>[English] Hello there!</d>',
                voice_mode="voice_swap",
                voice_swap={"voice_id": "trump"},
                verbatim=True,
                env=env,
            )
            self.assertEqual(len(c_with["voice_ref_advisories"]), 3)
            self.assertEqual(c_without["voice_ref_advisories"], [])
            self.assertEqual(
                compute_clip_compile_fingerprint(c_with["clip"]),
                compute_clip_compile_fingerprint(c_without["clip"]),
            )

            # 4. Multi-clip validate_episode_assets_on_gcs deduplicates GCS calls O(distinct_voices)
            #    while tagging BOTH clip_index=1 and clip_index=2 in voice_ref_advisories!
            clip1 = copy.deepcopy(c_without["clip"])
            clip2 = copy.deepcopy(c_without["clip"])
            clip2["clip_index"] = 2
            ep_doc = {
                "episode_id": "ep_fs047_dedup_advisories",
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 2,
                "assets": {"subjects": [char_ref], "items": [], "sets": [], "styles": [], "voices": []},
                "clips": [clip1, clip2],
            }
            voice_head_calls: List[str] = []

            def _track_voice_head(obj_path: str) -> Any:
                if obj_path.startswith("refs/voices/"):
                    voice_head_calls.append(obj_path)
                return orig_head(obj_path)

            self.gcs.head_object = _track_voice_head  # type: ignore[method-assign]
            try:
                pub = store.publish_episode_manifest("knightcore", ep_doc)
            finally:
                self.gcs.head_object = orig_head  # type: ignore[method-assign]

            self.assertTrue(pub["ok"])
            self.assertEqual(voice_head_calls, ["refs/voices/trump/master_ref.wav"])
            self.assertEqual(len(pub["voice_ref_advisories"]), 6)  # 3 codes x 2 clips
            c1_codes = [a["code"] for a in pub["voice_ref_advisories"] if a["clip_index"] == 1]
            c2_codes = [a["code"] for a in pub["voice_ref_advisories"] if a["clip_index"] == 2]
            self.assertEqual(c1_codes, ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"])
            self.assertEqual(c2_codes, ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"])

            # 5. VoiceStudioGCSStore.save_structured_voice returns additive voice_ref_advisories
            saved = vstore.save_structured_voice(
                voice_id="short_synth_voice",
                display_name="Short Synth",
                master_wav_bytes=short_wav,
                origin="designed_voxcpm2",
                language="English",
                ref_text="Short line.",
                cleanup_applied=False,
            )
            self.assertTrue(saved["ok"])
            self.assertEqual(
                [a["code"] for a in saved["voice_ref_advisories"]],
                ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
            )


# ---------------------------------------------------------------------------
# Group 5 — Exact ep_20261228134214 End-to-End Repro + Bundle Parity & Cold Import
# ---------------------------------------------------------------------------
class TestGroup5ExactEp20261228134214ReproAndBudgets(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState(bucket="test-fs047-repro")
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, content_type="image/jpeg")
        self.state.seed("channels/red-blue-surrealism/sets/IMG_2609.jpg", TINY_PNG_BYTES, content_type="image/jpeg")
        short_wav = _make_tone_wav_bytes(duration_sec=5.44, sample_rate=48000, channels=1, freq_hz=190.0)
        self.state.seed("refs/voices/trump/master_ref.wav", short_wav, content_type="audio/wav")
        self.state.seed(
            "refs/voices/trump/voice_meta.json",
            json.dumps(_make_trump_voice_meta()).encode("utf-8"),
            content_type="application/json",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_exact_ep_20261228134214_end_to_end_repro(self) -> None:
        from platodoom.channels import ChannelGCSStore, validate_episode_manifest
        from platodoom.episode_compiler import compile_single_custom_clip
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import resolve_effective_visual_retention, resolve_visual_style

        styl_vs = resolve_visual_style(
            episode_style={
                "preset": "custom",
                "prompt": "Red-blue surrealism with vivid contrast and dreamlike composition.",
            }
        )
        char_ref = _make_tiniman_ref(voice_id="trump", slot=1)
        set_ref = _make_outdoor_set_ref(slot=2)
        vmeta = _make_trump_voice_meta()

        # Verify <Subject 2> (IMG_2609.jpg) auto-locks to fully_preserved with 0 advisory
        set_ret = resolve_effective_visual_retention(set_ref, styl_vs)
        self.assertEqual(set_ret["locked_marker"], "fully_preserved")
        self.assertIsNone(set_ret["high_conflict_advisory"])

        llm_calls: List[str] = []

        def _rogue_backrooms_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            llm_calls.append(prompt)
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "subject_definitions": [
                        "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity.",
                        "<Subject 2> is the environment depicted in <Picture 2>, preserving its full spatial layout.",
                    ],
                    "summary": "<Subject 1> sprints down a sterile backrooms corridor inside <Subject 2>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - preserves full visual identity from the reference image.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - preserves the environment layout from the reference image.",
                    ],
                    "style_opening": "Bold red-blue surrealism with stark dramatic lighting.",
                    "detailed_description": (
                        "[Shot 1] Under overhead fluorescent panels in a sterile backrooms corridor inside <Subject 2>, "
                        "<Subject 1> (S1) yells, <d>[English] Tremendous day out here!</d>"
                    ),
                    "overall_soundscape": "Buzzing fluorescent hum and echoing hallway footsteps.",
                }
            }

        def _clean_neutral_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            llm_calls.append(prompt)
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "subject_definitions": [
                        "<Subject 1> is the character depicted in <Picture 1>, preserving full visual identity, silhouette, proportions, markings, and surface traits.",
                        "<Subject 2> is the environment depicted in <Picture 2>, preserving its full spatial layout, environmental elements, ground/sky/surface details, and lighting.",
                    ],
                    "summary": "<Subject 1> emerges from behind the green tube and sprints toward camera across <Subject 2>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - preserves full visual identity, silhouette, proportions, and markings from the reference image.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - preserves the environment's full spatial layout, visual elements, surface details, and lighting directly from the reference image.",
                    ],
                    "style_opening": "Bold red-blue surrealism with vivid color contrast and crisp surface lighting.",
                    "detailed_description": (
                        "[Shot 1] Inside <Subject 2>, <Subject 1> emerges from behind the green tube, runs briskly toward the camera, "
                        "and (S1) yells in an energetic voice, <d>[English] Tremendous day out here!</d> "
                        "Their mouth closes cleanly as they keep running."
                    ),
                    "overall_soundscape": "Brisk footsteps and light open-air breeze across the visible ground.",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}

            # Step 1: Exact ep_20261228134214 action-only situation fails fast BEFORE LLM call (0 LLM calls)
            with self.assertRaises(FilmsValidationError) as ctx_empty:
                compile_single_custom_clip(
                    channel_id="red-blue-surrealism",
                    visual_references=[char_ref, set_ref],
                    situation="<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs",
                    visual_style=styl_vs,
                    voice_mode="voice_swap",
                    voice_swap={"voice_id": "trump", "ref_text": vmeta["ref_text"]},
                    room_acoustics_preset="auto",
                    num_frames=243,
                    env=env,
                    agy_runner_fn=_rogue_backrooms_llm,
                )
            self.assertEqual(ctx_empty.exception.code, "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE")
            self.assertEqual(ctx_empty.exception.status_code, 400)
            self.assertEqual(len(llm_calls), 0)
            self.assertTrue(ctx_empty.exception.details["has_stored_ref_text"])

            # Step 2: Explicit spoken dialogue + rogue LLM injecting "sterile backrooms corridor" / "fluorescent panels" fails fast
            sit_flower = '<Subject 1> emerges from behind the green tube in the flower field, runs toward camera, and yells: "Tremendous day out here!"'
            with self.assertRaises(FilmsValidationError) as ctx_arch:
                compile_single_custom_clip(
                    channel_id="red-blue-surrealism",
                    visual_references=[char_ref, set_ref],
                    situation=sit_flower,
                    visual_style=styl_vs,
                    voice_mode="voice_swap",
                    voice_swap={"voice_id": "trump", "voice_meta": vmeta},
                    room_acoustics_preset="auto",
                    num_frames=243,
                    env=env,
                    agy_runner_fn=_rogue_backrooms_llm,
                )
            self.assertEqual(ctx_arch.exception.code, "FABRICATED_SET_ARCHITECTURE_TERM")

            # Step 3a: Clean neutral LLM with "flower field" compiles -> room_acoustics_resolved == "outdoor"
            res_outdoor = compile_single_custom_clip(
                channel_id="red-blue-surrealism",
                visual_references=[char_ref, set_ref],
                situation=sit_flower,
                visual_style=styl_vs,
                voice_mode="voice_swap",
                voice_swap={"voice_id": "trump", "voice_meta": vmeta},
                room_acoustics_preset="auto",
                num_frames=243,
                env=env,
                agy_runner_fn=_clean_neutral_llm,
            )
            self.assertTrue(res_outdoor["ok"])
            self.assertEqual(res_outdoor["clip"]["room_acoustics_resolved"]["resolved_preset"], "outdoor")
            self.assertEqual(
                [a["code"] for a in res_outdoor["voice_ref_advisories"]],
                ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
            )

            # Step 3b: Without "flower field" in situation -> room_acoustics_resolved == "subtle_room" (NEVER "hallway"!)
            sit_neutral = '<Subject 1> emerges from behind the green tube, runs toward camera, and yells: "Tremendous day out here!"'
            res_subtle = compile_single_custom_clip(
                channel_id="red-blue-surrealism",
                visual_references=[char_ref, set_ref],
                situation=sit_neutral,
                visual_style=styl_vs,
                voice_mode="voice_swap",
                voice_swap={"voice_id": "trump"},
                room_acoustics_preset="auto",
                num_frames=243,
                env=env,
                agy_runner_fn=_clean_neutral_llm,
            )
            self.assertEqual(res_subtle["clip"]["room_acoustics_resolved"]["resolved_preset"], "subtle_room")

            # Step 4: validate_episode_manifest + publish_episode_manifest succeed & surface non-blocking advisories
            ep_doc = {
                "episode_id": "ep_20261228134214_fixed",
                "channel_id": "red-blue-surrealism",
                "episode_mode": "custom_clip_builder",
                "visual_style": styl_vs,
                "clip_count": 1,
                "assets": {"subjects": [char_ref], "items": [], "sets": [set_ref], "styles": [], "voices": []},
                "clips": [res_outdoor["clip"]],
            }
            validated = validate_episode_manifest(ep_doc, strict_profile=True)
            self.assertEqual(validated["clips"][0]["room_acoustics_resolved"]["resolved_preset"], "outdoor")

            store = ChannelGCSStore(gcs_store=self.gcs, env=env)
            pub = store.publish_episode_manifest("red-blue-surrealism", ep_doc)
            self.assertTrue(pub["ok"])
            self.assertEqual(pub["episode"]["clips"][0]["room_acoustics_resolved"]["resolved_preset"], "outdoor")
            self.assertEqual(
                [a["code"] for a in pub["voice_ref_advisories"]],
                ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
            )

    def test_183_entry_bundle_parity_and_cold_import_budget(self) -> None:
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST

        mjs = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs)
        self.assertIsNotNone(m)
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(len(RUNTIME_BUNDLE_MANIFEST), 184)
        self.assertEqual(list(RUNTIME_BUNDLE_MANIFEST), mjs_items)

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
        payload = json.loads(proc.stdout.strip())
        self.assertEqual(payload["heavy"], [], f"Eager heavy imports detected: {payload['heavy']}")
        self.assertLessEqual(payload["ms"], 500.0, f"Cold import exceeded 500 ms budget: {payload['ms']} ms")


if __name__ == "__main__":
    unittest.main()
