"""
Comprehensive verification suite for FS-031:
  - Per-Clip Dialogue Controls & Channel Default Isolation in `platodoom films`
  - Verbatim Official MiniMax-H3 Dialogue Syntax Contract (Ref2VA §2.4/§5.1/§5.4/§6/§7 & Base §4.4/§4.6)
  - Source-Level Channel Aesthetics Dialogue Conditioning (Zero Mutation of Disk/GCS)
  - All 3 Compiler Entrypoints + All 3 LLM Backends (`agy-local`, `qwen3.8-27b`, `gemini`) + Verbatim (`<= 10 ms`)
  - Mixed Silent + Talking Episodes, Legacy Pre-FS-031 Compatibility & Single-Clip Re-Roll Parity
  - Fail-Fast Validation (`INVALID_DIALOGUE_MODE`, `INVALID_DIALOGUE_SYNTAX`, `SPOKEN_WORDS_EXCEEDED`, `INVALID_REF2VA_SCHEMA`)
  - FS-028 + FS-030 + FS-031 Three-Way Composition (PS2 Low-Poly Base Zero-LoRA + Manual Retention + Per-Clip Dialogue ON)
  - Live `FilmsLocalServer` HTTP E2E, Cold Import (`<= 500 ms`), JS V8 Syntax (`node --check`), & Bundle Manifest Parity
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import types
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient
from tests.test_fs030_visual_retention_controls import _http_json, _make_ref, _make_voice


TINY_WAV_BYTES = (
    b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
    b"\x80>\x00\x00\x00}\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
)

LEGACY_KNIGHTCORE_SILENT_AESTHETICS = (
    "# Knightcore Aesthetics\n\n"
    "- **Look & Lighting:** Live-action everyday realism with natural location lighting, raw exposure, subtle digital grain, and authentic surface texture.\n"
    "- **Motion & Physics:** Jump straight into active physical motion and visual comedy with zero spoken dialogue required. Silent physical comedy with snappy ragdoll contact.\n"
    "- **Dialogue:** Non-verbal only.\n"
    "- **Sound:** Raw environmental ambience and punchy diegetic physical sound (non-verbal only)."
)


def _build_mock_talking_llm_clip(
    clip_index: int = 1,
    *,
    num_frames: int = 124,
    with_audio_ref: bool = False,
    with_second_speaker: bool = False,
    style_opening: str = "A candid live-action video captured with natural location lighting and organic everyday motion.",
    language: str = "English",
    line1: str = "We need way more protein after that joust",
    line2: str = "Grab two rotisserie chickens before they close.",
) -> Dict[str, Any]:
    subj_defs = [
        "<Subject 1> is the knight from <Picture 1>, wearing weathered plate armor.",
        "<Subject 2> is the squire from <Picture 2>, wearing a padded gambeson.",
    ]
    ret_lines = [
        "<Subject 1> (appears in [Shot 1]): fully_preserved - retains facial likeness and weathered armor.",
        "<Subject 2> (appears in [Shot 1]): fully_preserved - retains facial likeness and gambeson.",
    ]
    if with_audio_ref:
        subj_defs.append(
            f"<Audio 1> is the voice-timbre reference for <Subject 1> (S1), containing a spoken {language} vocal layer."
        )
        ret_lines.append(
            "<Audio 1>: reference - guides the vocal timbre of <Subject 1> without copying the original signal."
        )
        s1_intro = (
            f"<Subject 1> (S1), using the voice timbre referenced from <Audio 1>, leans toward <Subject 2> and says, "
            f"<d>[{language}] {line1}</d> He closes his lips and taps his gauntlet on the table."
        )
        summary = "Two friends <Subject 1> and <Subject 2> debate dinner using <Audio 1> for <Subject 1>."
    else:
        s1_intro = (
            f"<Subject 1> (S1) leans toward <Subject 2> and says in a deep earnest adult male voice with a steady conversational pace, "
            f"<d>[{language}] {line1}</d> He closes his mouth and gestures toward the counter."
        )
        summary = "Two friends <Subject 1> and <Subject 2> debate dinner plans at the counter."

    if with_second_speaker:
        s2_line = (
            f" <Subject 2> (S2) replies in a bright young male voice with an eager tone and crisp pace, "
            f"<d>[{language}] {line2}</d> He shuts his lips with a determined nod."
        )
    else:
        s2_line = ""

    return {
        "clip_index": clip_index,
        "num_frames": num_frames,
        "subject_definitions": subj_defs,
        "summary": summary,
        "retention_analysis": ret_lines,
        "style_opening": style_opening,
        "detailed_description": f"[Shot 1] Medium two-shot of <Subject 1> and <Subject 2>. {s1_intro}{s2_line}",
        "overall_soundscape": "Soft indoor room tone, clinking armor plates, and wooden table taps.",
        "non_diegetic_music": "N/A",
    }


def _build_mock_silent_llm_clip(clip_index: int = 1, *, num_frames: int = 124) -> Dict[str, Any]:
    return {
        "clip_index": clip_index,
        "num_frames": num_frames,
        "subject_definitions": [
            "<Subject 1> is the knight from <Picture 1>, wearing weathered plate armor.",
            "<Subject 2> is the squire from <Picture 2>, wearing a padded gambeson.",
        ],
        "summary": "<Subject 1> slips on a stray gauntlet while <Subject 2> catches a falling tray.",
        "retention_analysis": [
            "<Subject 1> (appears in [Shot 1]): fully_preserved - retains facial likeness and weathered armor.",
            "<Subject 2> (appears in [Shot 1]): fully_preserved - retains facial likeness and gambeson.",
        ],
        "style_opening": "A candid live-action video captured with natural location lighting and organic everyday motion.",
        "detailed_description": "[Shot 1] Wide handheld shot as <Subject 1> skids across the tiled floor while <Subject 2> lunges forward to catch the wobbling metal tray.",
        "overall_soundscape": "Sharp steel clatter, squeaking boots on linoleum, and muffled room hum.",
        "non_diegetic_music": "N/A",
    }


class TestFS031PerClipDialogueControls(unittest.TestCase):
    def test_01_cold_import_bundle_parity_and_studio_js_syntax(self) -> None:
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST
        import platodoom.films as pf

        # Bundle parity check (0 drift)
        mjs = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs)
        self.assertIsNotNone(m)
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(list(RUNTIME_BUNDLE_MANIFEST), mjs_items)

        # Cold import latency budget (<= 500 ms)
        cmd = [
            sys.executable,
            "-c",
            (
                "import time; t0=time.perf_counter(); "
                "import platodoom.visual_styles, platodoom.channels, platodoom.episode_compiler, platodoom.films; "
                "print(f'{(time.perf_counter()-t0)*1000.0:.2f}')"
            ),
        ]
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
        cold_ms = float(proc.stdout.strip())
        self.assertLessEqual(cold_ms, 500.0, f"Cold import exceeded 500 ms budget: {cold_ms} ms")

        # Rendered Studio HTML & JS V8 syntax check
        html = pf._render_studio_html("tok-fs031", 8080)
        for marker in (
            'id="ccDialogueCheck"',
            'id="ccDialogueLabelText"',
            "getCustomClipEffectiveDialogueMode",
            "summarizeKcDraftDialogue",
            "syncKcDraftDialogueMode",
            "validateDialogueTagsSyntaxJS",
            "refreshKcDraftHealthBadge",
            "clipDialogueToggle",
            "says in an off-screen voiceover:",
        ):
            self.assertIn(marker, html, f"Missing Studio UI marker: {marker}")

        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertGreaterEqual(len(scripts), 1)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            res = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"Studio JS syntax error:\n{res.stderr}")
        finally:
            os.unlink(js_path)

    def test_02_aesthetics_dialogue_conditioning_and_zero_disk_mutation(self) -> None:
        from platodoom.visual_styles import (
            condition_aesthetics_markdown_for_dialogue,
            condition_aesthetics_markdown_for_style,
            resolve_visual_style,
        )

        # non_verbal_only returns input byte-for-byte unchanged
        self.assertEqual(
            condition_aesthetics_markdown_for_dialogue(LEGACY_KNIGHTCORE_SILENT_AESTHETICS, "non_verbal_only"),
            LEGACY_KNIGHTCORE_SILENT_AESTHETICS,
        )

        # dialogue_allowed strips contradictory non-verbal directives while preserving look/motion/sound
        cond = condition_aesthetics_markdown_for_dialogue(LEGACY_KNIGHTCORE_SILENT_AESTHETICS, "dialogue_allowed")
        low = cond.lower()
        self.assertNotIn("zero spoken dialogue", low)
        self.assertNotIn("non-verbal only", low)
        self.assertNotIn("silent physical comedy", low)
        self.assertIn("physical comedy", low)
        self.assertIn("natural location lighting", low)
        self.assertIn("punchy diegetic physical sound", low)
        self.assertIn("- **Dialogue (Active Clip Override):**", cond)
        self.assertIn("<d>[Language] ...</d>", cond)

        # Idempotent on second call
        self.assertEqual(condition_aesthetics_markdown_for_dialogue(cond, "dialogue_allowed"), cond)

        # Composes cleanly after FS-028 visual style conditioning
        ps2 = resolve_visual_style(episode_style="low_poly_ps2")
        styled = condition_aesthetics_markdown_for_style(LEGACY_KNIGHTCORE_SILENT_AESTHETICS, ps2)
        both = condition_aesthetics_markdown_for_dialogue(styled, "dialogue_allowed")
        self.assertIn("- **Visual Style (Active Override):**", both)
        self.assertIn("- **Dialogue (Active Clip Override):**", both)
        self.assertNotIn("zero spoken dialogue", both.lower())
        self.assertNotIn("live-action everyday realism", both.lower())

        # Disk aesthetics.md untouched
        disk_md = (REPO_ROOT / "channels" / "knightcore" / "aesthetics.md").read_text(encoding="utf-8")
        self.assertNotIn("Active Clip Override", disk_md)

    def test_03_dialogue_validators_resolvers_unicode_words_and_prompt_hygiene(self) -> None:
        from platodoom.channels import (
            count_spoken_words,
            extract_dialogue_blocks,
            format_ref2va_prompt,
            parse_ref2va_sections,
            resolve_effective_clip_dialogue_mode,
            validate_dialogue_mode,
            validate_dialogue_tags_syntax,
            validate_ref2va_prompt,
        )
        from platodoom.films import FilmsValidationError

        # 1. validate_dialogue_mode strictness
        self.assertEqual(validate_dialogue_mode("non_verbal_only"), "non_verbal_only")
        self.assertEqual(validate_dialogue_mode(" DIALOGUE_ALLOWED "), "dialogue_allowed")
        self.assertIsNone(validate_dialogue_mode(None, allow_none=True))
        for bad in ("talk", "enabled", "", True, False, 123, ["dialogue_allowed"]):
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_dialogue_mode(bad)
            self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_MODE")
            self.assertEqual(ctx.exception.status_code, 400)

        # 2. 3-tier precedence resolver
        v1 = _make_voice("hero.wav", slot=1, target_slot=1)
        self.assertEqual(
            resolve_effective_clip_dialogue_mode(
                {"dialogue_mode": "non_verbal_only", "voice_references": [v1]},
                episode_dialogue_mode="non_verbal_only",
            ),
            "dialogue_allowed",
        )
        self.assertEqual(
            resolve_effective_clip_dialogue_mode(
                {"dialogue_mode": "dialogue_allowed", "voice_references": []},
                episode_dialogue_mode="non_verbal_only",
            ),
            "dialogue_allowed",
        )
        self.assertEqual(
            resolve_effective_clip_dialogue_mode(
                {"dialogue_mode": "non_verbal_only", "voice_references": []},
                episode_dialogue_mode="dialogue_allowed",
            ),
            "non_verbal_only",
        )
        self.assertEqual(
            resolve_effective_clip_dialogue_mode(
                {"voice_references": []},
                episode_dialogue_mode="dialogue_allowed",
            ),
            "dialogue_allowed",
        )

        # 3. Unicode / CJK word counting
        self.assertEqual(count_spoken_words("[English] Hey! Watch your dog!"), 4)
        self.assertEqual(count_spoken_words("[Spanish] ¡Hola, cómo estás amigo!"), 4)
        self.assertEqual(count_spoken_words("[Japanese] こんにちは。"), 5)
        self.assertEqual(count_spoken_words("[Chinese] 你好世界！"), 4)

        # 4. Syntax validator pass & fail-fast matrix
        valid_blocks = validate_dialogue_tags_syntax(
            "<Subject 1> (S1) says, <d>[English] Watch out!</d> "
            "<Subject 2> (S2) replies, <d>[Japanese] こんにちは。</d> "
            "<Subject 1> (S1,S2) shout, <d>[Spanish] ¡Vamos [unclear]!</d>"
        )
        self.assertEqual(len(valid_blocks), 3)

        bad_syntax_samples = [
            "<Subject 1> (S1) says, <d>[English] Unclosed line.",
            "<Subject 1> (S1) says, stray closing</d>",
            "<Subject 1> (S1) says, <d>[English] outer <d>[English] inner.</d></d>",
            "<Subject 1> (S1) says, <d></d>",
            "<Subject 1> (S1) says, <d>Missing language bracket.</d>",
            "<Subject 1> (S1) says, <d>[unclear] Wrong lang tag.</d>",
            "<Subject 1> (S1) says, <d>[English]   </d>",
            "<Subject 1> (S1) says, <d>[English] !!!</d>",
            '<Subject 1> (S1) says, <d lang="en">[English] Attrs not allowed.</d>',
            "<Subject 1> (S1) says, <d[English] Missing bracket</d>",
        ]
        for sample in bad_syntax_samples:
            with self.assertRaises(FilmsValidationError, msg=f"Should fail: {sample}") as ctx:
                validate_dialogue_tags_syntax(sample, clip_index=2)
            self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_SYNTAX")
            self.assertIn("Clip 2:", str(ctx.exception))

        # 5. format_ref2va_prompt deterministic normalization + validate_ref2va_prompt enforcement
        refs = [_make_ref("knight.png", slot=1), _make_ref("squire.png", slot=2)]
        formatted = format_ref2va_prompt(
            detailed_description=(
                "[Shot 1] <Subject 1> (S1) says in a deep voice, <d>[English]   We got this~~  • </d> "
                "<Subject 1> and <Subject 2> (S1,S2) shout, <d>[Spanish] ¡Vámonos</d>"
            ),
            overall_soundscape="Soft diner hum <d>[English] Leaked line.</d> and clinking plates.",
            references=refs,
            voice_references=[],
            summary="",  # Auto-derived summary must strip `<d>` cleanly!
            retention_analysis=[
                "<Subject 1> (appears in [Shot 1]): fully_preserved - (S1,S2) keeps armor and face.",
                "<Subject 2> (appears in [Shot 1]): fully_preserved - (S2) keeps gambeson.",
            ],
        )
        secs = parse_ref2va_sections(formatted)
        self.assertIn("<d>[English] We got this.</d>", secs["detailed_description"])
        self.assertIn("<d>[Spanish] ¡Vámonos.</d>", secs["detailed_description"])
        self.assertTrue(secs["summary"].startswith("[reference generation]"))
        self.assertNotIn("audio reference", secs["summary"].lower())
        self.assertNotIn("<d>", secs["summary"].lower())
        self.assertNotIn("<d>", secs["overall_soundscape"].lower())
        self.assertNotIn("(S1", secs["retention_analysis"])
        self.assertNotIn("(S2)", secs["retention_analysis"])
        # Passes validation when dialogue_allowed
        validate_ref2va_prompt(formatted, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(
            extract_dialogue_blocks(secs["detailed_description"]),
            ["[English] We got this.", "[Spanish] ¡Vámonos."],
        )

        # Fails when non_verbal_only
        with self.assertRaises(FilmsValidationError) as ctx_nv:
            validate_ref2va_prompt(formatted, refs, dialogue_mode="non_verbal_only")
        self.assertEqual(ctx_nv.exception.code, "SPOKEN_WORDS_EXCEEDED")

        # Fails if <d> leaked into overall_soundscape or non_diegetic_music
        bad_sound = formatted.replace(
            "overall_soundscape:\n" + secs["overall_soundscape"],
            "overall_soundscape:\nSoft hum <d>[English] Bad leak.</d>",
        )
        with self.assertRaises(FilmsValidationError) as ctx_s:
            validate_ref2va_prompt(bad_sound, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_s.exception.code, "INVALID_DIALOGUE_SYNTAX")

        bad_music = formatted.replace("non_diegetic_music:\nN/A", "non_diegetic_music:\n<d>[English] Singing.</d>")
        with self.assertRaises(FilmsValidationError) as ctx_m:
            validate_ref2va_prompt(bad_music, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_m.exception.code, "INVALID_DIALOGUE_SYNTAX")

        # Fails if compound (S1,S2) appears in retention_analysis
        bad_ret = formatted.replace(
            "<Subject 1> (appears in [Shot 1]): fully_preserved -",
            "<Subject 1> (S1,S2) (appears in [Shot 1]): fully_preserved -",
        )
        with self.assertRaises(FilmsValidationError) as ctx_r:
            validate_ref2va_prompt(bad_ret, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_r.exception.code, "INVALID_REF2VA_SCHEMA")

        # Fails if spurious [reference generation + audio reference] with 0 voices
        bad_prefix = formatted.replace("[reference generation]", "[reference generation + audio reference]", 1)
        with self.assertRaises(FilmsValidationError) as ctx_p:
            validate_ref2va_prompt(bad_prefix, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_p.exception.code, "INVALID_REF2VA_SCHEMA")

        # format_ref2va_prompt does NOT silently repair missing [Language], so validator fails fast
        unrepaired = format_ref2va_prompt(
            detailed_description="[Shot 1] <Subject 1> (S1) says, <d>Hello world.</d> to <Subject 2>.",
            overall_soundscape="Ambient room tone.",
            references=refs,
            voice_references=[],
        )
        with self.assertRaises(FilmsValidationError) as ctx_ml:
            validate_ref2va_prompt(unrepaired, refs, dialogue_mode="dialogue_allowed")
        self.assertEqual(ctx_ml.exception.code, "INVALID_DIALOGUE_SYNTAX")

        # Official Section 7 mixed-speaker clip: <Audio 1> bound to <Subject 1> (S1) + voice-ref-free <Subject 2> (S2)
        mixed_spk_prompt = format_ref2va_prompt(
            detailed_description=(
                "[Shot 1] <Subject 1> (S1), using the voice timbre referenced from <Audio 1>, exclaims, "
                "<d>[English] Hey! Watch your dog!</d> He closes his lips. "
                "[Shot 2] At 00:02.500, <Subject 2> (S2) says in a casual young male voice with a playful tone, "
                "<d>[English] He just likes cookies more than me.</d> He closes his mouth into a smile."
            ),
            overall_soundscape="Soft coffee-shop room tone.",
            references=refs,
            voice_references=[v1],
        )
        validate_ref2va_prompt(mixed_spk_prompt, refs, voice_references=[v1], dialogue_mode="non_verbal_only")
        self.assertNotIn("<Audio 2>", mixed_spk_prompt)

    def test_04_all_three_backends_and_all_three_entrypoints_official_conditioning(self) -> None:
        from platodoom.channels import build_default_channel_manifest, parse_ref2va_sections
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            reroll_single_clip,
        )

        refs = [_make_ref("knight.png", slot=1), _make_ref("squire.png", slot=2)]
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp, "GEMINI_API_KEY": "fake-test-key"}
            ch_manifest = build_default_channel_manifest("knightcore", env=env)
            ch_manifest["aesthetics_markdown"] = LEGACY_KNIGHTCORE_SILENT_AESTHETICS
            ch_manifest["aesthetic_vibe"] = LEGACY_KNIGHTCORE_SILENT_AESTHETICS
            ch_manifest["dialogue_mode"] = "non_verbal_only"

            def _assert_official_conditioning(full_text: str) -> None:
                self.assertNotIn("zero spoken dialogue required", full_text.lower())
                self.assertIn("Dialogue (Active Clip Override)", full_text)
                for req_phrase in (
                    "(S1)",
                    "(S2)",
                    "(S1,S2)",
                    "<Subject N> (Sx)",
                    "<d>[Language] ...</d>",
                    "says in an off-screen voiceover:",
                    "<scenetrans>",
                    "<cutoff>",
                    "retention_analysis",
                    "overall_soundscape",
                ):
                    self.assertIn(req_phrase, full_text, f"Missing official rule phrase: {req_phrase}")

            # 1. Single Custom Clip across all 3 backends (`agy-local`, `qwen3.8-27b`, `gemini`)
            for backend in ("agy-local", "qwen3.8-27b", "gemini"):
                calls: List[str] = []

                def _agy_fn(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                    calls.append(prompt)
                    return {"clip": _build_mock_talking_llm_clip(1, with_second_speaker=True)}

                def _qwen_fn(*, messages: Any, warm_endpoint: Any, craft_terms: Any) -> Dict[str, Any]:
                    calls.append("\n".join(str(m.get("content") or "") for m in (messages or [])))
                    return {"clip": _build_mock_talking_llm_clip(1, with_second_speaker=True)}

                def _gemini_fn(system_prompt: str, user_prompt: str, **kwargs: Any) -> Dict[str, Any]:
                    calls.append(system_prompt + "\n\n" + user_prompt)
                    return {"clip": _build_mock_talking_llm_clip(1, with_second_speaker=True)}

                res = compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    situation="Both knights debating how to get more protein after practice.",
                    dialogue_mode="dialogue_allowed",
                    compiler_backend=backend,
                    env=env,
                    channel_manifest=ch_manifest,
                    agy_runner_fn=_agy_fn if backend == "agy-local" else None,
                    qwen_client_fn=_qwen_fn if backend == "qwen3.8-27b" else None,
                    genai_client_fn=_gemini_fn if backend == "gemini" else None,
                )
                self.assertEqual(len(calls), 1, f"{backend} must execute strictly 1 LLM call")
                _assert_official_conditioning(calls[0])
                self.assertIn("NEVER write `<Audio N>`", calls[0])
                clip = res["clip"]
                self.assertEqual(clip["dialogue_mode"], "dialogue_allowed")
                secs = parse_ref2va_sections(clip["prompt"])
                self.assertTrue(secs["summary"].startswith("[reference generation]"))
                self.assertNotIn("audio reference", secs["summary"].lower())
                self.assertNotIn("<Audio", clip["prompt"])
                self.assertIn("<d>[English] We need way more protein after that joust.</d>", secs["detailed_description"])
                self.assertGreater(clip["spoken_word_count"], 5)
                self.assertIn("We need way more protein after that joust.", clip["spoken_dialogue"])
                self.assertNotIn("<d>", secs["overall_soundscape"])
                self.assertNotIn("(S1)", secs["retention_analysis"])

            # 2. Multi-Clip Episode Compile with mixed clip_dialogue_modes (`agy-local`)
            ep_calls: List[str] = []

            def _ep_agy(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                ep_calls.append(prompt)
                return {
                    "clips": [
                        _build_mock_silent_llm_clip(1),
                        _build_mock_talking_llm_clip(2, with_second_speaker=True),
                    ]
                }

            ep_draft = compile_episode_prompts(
                {
                    "channel_id": "knightcore",
                    "clip_count": 2,
                    "backend": "agy-local",
                    "dialogue_mode": "non_verbal_only",
                    "clip_dialogue_modes": ["non_verbal_only", "dialogue_allowed"],
                    "subjects": refs,
                    "clip_seeds": [
                        {"id": "s1", "text": "Silent slip on steel tray."},
                        {"id": "s2", "text": "Debating protein intake at the counter."},
                    ],
                },
                channel_manifest=ch_manifest,
                env=env,
                agy_runner_fn=_ep_agy,
            )
            self.assertEqual(len(ep_calls), 1)
            _assert_official_conditioning(ep_calls[0])
            self.assertEqual(ep_draft["dialogue_mode"], "dialogue_allowed")
            self.assertEqual(ep_draft["clips"][0]["dialogue_mode"], "non_verbal_only")
            self.assertEqual(ep_draft["clips"][0]["spoken_word_count"], 0)
            self.assertEqual(ep_draft["clips"][1]["dialogue_mode"], "dialogue_allowed")
            self.assertGreater(ep_draft["clips"][1]["spoken_word_count"], 5)

            # 3. Single-Clip Re-Roll honoring target clip dialogue_mode & conditioning
            rr_calls: List[str] = []

            def _rr_agy(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                rr_calls.append(prompt)
                return {"clip": _build_mock_talking_llm_clip(2, line1="Double the eggs and turkey legs!")}

            rr_res = reroll_single_clip(
                {
                    "draft": ep_draft,
                    "clip_index": 2,
                    "backend": "agy-local",
                    "instruction": "Make the protein line punchier.",
                },
                channel_manifest=ch_manifest,
                env=env,
                agy_runner_fn=_rr_agy,
            )
            self.assertEqual(len(rr_calls), 1)
            _assert_official_conditioning(rr_calls[0])
            self.assertEqual(rr_res["draft"]["clips"][0], ep_draft["clips"][0])  # sibling Clip 1 untouched
            self.assertEqual(rr_res["clip"]["dialogue_mode"], "dialogue_allowed")
            self.assertIn("Double the eggs and turkey legs!", rr_res["clip"]["prompt"])

    def test_05_verbatim_parity_latency_and_fail_fast_silent_guard(self) -> None:
        from platodoom.channels import parse_ref2va_sections, validate_episode_manifest
        from platodoom.episode_compiler import compile_single_custom_clip, compile_verbatim_episode
        from platodoom.films import FilmsValidationError

        refs = [_make_ref("knight.png", slot=1), _make_ref("squire.png", slot=2)]
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            sit = (
                "<Subject 1> (S1) says in a gruff voice, <d>[English] More protein today</d> "
                "while <Subject 2> nods enthusiastically."
            )

            # Warmup once then measure steady-state Verbatim latency (budget <= 10 ms)
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=refs,
                situation=sit,
                verbatim=True,
                dialogue_mode="dialogue_allowed",
                env=env,
            )
            t0 = time.perf_counter()
            res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=refs,
                situation=sit,
                verbatim=True,
                dialogue_mode="dialogue_allowed",
                env=env,
            )
            dt_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLessEqual(dt_ms, 10.0, f"Verbatim talking clip took {dt_ms:.2f} ms (> 10 ms budget)")

            clip = res["clip"]
            self.assertEqual(clip["dialogue_mode"], "dialogue_allowed")
            secs = parse_ref2va_sections(clip["prompt"])
            self.assertIn("<d>[English] More protein today.</d>", secs["detailed_description"])
            self.assertNotIn("<d>", secs["summary"])
            self.assertEqual(clip["spoken_dialogue"], "[English] More protein today.")
            self.assertEqual(clip["spoken_word_count"], 3)

            # Publishes cleanly via validate_episode_manifest
            ep = validate_episode_manifest(
                {
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "dialogue_mode": "non_verbal_only",
                    "clip_count": 1,
                    "clips": [clip],
                    "assets": {"subjects": clip["references"], "items": [], "sets": [], "styles": [], "voices": []},
                },
                strict_profile=True,
            )
            self.assertEqual(ep["dialogue_mode"], "dialogue_allowed")
            self.assertEqual(ep["clips"][0]["dialogue_mode"], "dialogue_allowed")

            # Verbatim silent clip containing `<d>` MUST fail fast (never silently deleted!)
            with self.assertRaises(FilmsValidationError) as ctx:
                compile_single_custom_clip(
                    channel_id="knightcore",
                    visual_references=refs,
                    situation=sit,
                    verbatim=True,
                    dialogue_mode="non_verbal_only",
                    env=env,
                )
            self.assertEqual(ctx.exception.code, "SPOKEN_WORDS_EXCEEDED")
            self.assertEqual(ctx.exception.status_code, 400)

            # Multi-clip Verbatim mixed episode + silent clip fail-fast
            verb_mixed = compile_verbatim_episode(
                {
                    "channel_id": "knightcore",
                    "clip_count": 2,
                    "dialogue_mode": "non_verbal_only",
                    "subjects": refs,
                    "clips": [
                        {
                            "clip_index": 1,
                            "dialogue_mode": "non_verbal_only",
                            "detailed_description": "[Shot 1] <Subject 1> and <Subject 2> sprint across the hall.",
                            "overall_soundscape": "Running boots.",
                        },
                        {
                            "clip_index": 2,
                            "dialogue_mode": "dialogue_allowed",
                            "detailed_description": "[Shot 1] <Subject 1> (S1) tells <Subject 2>, <d>[English] Hold the door!</d>",
                            "overall_soundscape": "Heavy wooden door slam.",
                        },
                    ],
                },
                env=env,
            )
            self.assertEqual(verb_mixed["dialogue_mode"], "dialogue_allowed")
            self.assertEqual(verb_mixed["clips"][0]["dialogue_mode"], "non_verbal_only")
            self.assertEqual(verb_mixed["clips"][1]["dialogue_mode"], "dialogue_allowed")
            self.assertEqual(verb_mixed["clips"][1]["spoken_word_count"], 3)

    def test_06_mixed_episode_validation_legacy_compat_and_reroll_toggle_off(self) -> None:
        from platodoom.channels import format_ref2va_prompt, validate_episode_manifest
        from platodoom.episode_compiler import reindex_custom_clips, reroll_single_clip
        from platodoom.films import FilmsValidationError

        refs = [_make_ref("knight.png", slot=1), _make_ref("squire.png", slot=2)]
        v1 = _make_voice("knight_voice.wav", slot=1, target_slot=1)

        p1_silent = format_ref2va_prompt(
            detailed_description="[Shot 1] <Subject 1> trips over a bucket as <Subject 2> dives aside.",
            overall_soundscape="Clanking bucket and echoing footsteps.",
            references=refs,
        )
        p2_talk_no_voice = format_ref2va_prompt(
            detailed_description=(
                "[Shot 1] <Subject 1> (S1) says in a gruff voice, <d>[English] We need steaks.</d> "
                "<Subject 1> and <Subject 2> (S1,S2) cheer together, <d>[English] Now!</d>"
            ),
            overall_soundscape="Diner chatter and clinking cutlery.",
            references=refs,
        )
        p3_talk_voice = format_ref2va_prompt(
            detailed_description=(
                "[Shot 1] <Subject 1> (S1), using the voice timbre referenced from <Audio 1>, tells <Subject 2>, "
                "<d>[English] Order four platters.</d> He closes his lips."
            ),
            overall_soundscape="Sizzling grill.",
            references=refs,
            voice_references=[v1],
        )

        mixed_manifest = {
            "channel_id": "knightcore",
            "episode_mode": "custom_clip_builder",
            "dialogue_mode": "non_verbal_only",
            "clip_count": 3,
            "assets": {"subjects": refs, "items": [], "sets": [], "styles": [], "voices": [v1]},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "duration_sec": 5.0,
                    "fps": 24,
                    "seed": 11,
                    "dialogue_mode": "non_verbal_only",
                    "prompt": p1_silent,
                    "references": copy.deepcopy(refs),
                    "voice_references": [],
                },
                {
                    "clip_index": 2,
                    "num_frames": 124,
                    "duration_sec": 5.0,
                    "fps": 24,
                    "seed": 22,
                    "dialogue_mode": "dialogue_allowed",
                    "prompt": p2_talk_no_voice,
                    "references": copy.deepcopy(refs),
                    "voice_references": [],
                },
                {
                    "clip_index": 3,
                    "num_frames": 124,
                    "duration_sec": 5.0,
                    "fps": 24,
                    "seed": 33,
                    "dialogue_mode": "non_verbal_only",  # Tier 1 voice_references overrides to dialogue_allowed!
                    "prompt": p3_talk_voice,
                    "references": copy.deepcopy(refs),
                    "voice_references": [copy.deepcopy(v1)],
                },
            ],
        }

        validated = validate_episode_manifest(mixed_manifest, strict_profile=True)
        self.assertEqual(validated["dialogue_mode"], "dialogue_allowed")
        self.assertEqual([c["dialogue_mode"] for c in validated["clips"]], ["non_verbal_only", "dialogue_allowed", "dialogue_allowed"])
        self.assertEqual(validated["clips"][0]["spoken_word_count"], 0)
        self.assertEqual(validated["clips"][1]["spoken_word_count"], 4)
        self.assertEqual(validated["clips"][2]["spoken_word_count"], 3)

        # Even though validated["dialogue_mode"] == "dialogue_allowed", injecting <d> into Clip 1 MUST STILL FAIL FAST!
        tampered = copy.deepcopy(validated)
        tampered["clips"][0]["prompt"] = tampered["clips"][0]["prompt"].replace(
            "dives aside.",
            "dives aside and yells, <d>[English] Watch it!</d>",
        )
        with self.assertRaises(FilmsValidationError) as ctx_t:
            validate_episode_manifest(tampered, strict_profile=True)
        self.assertEqual(ctx_t.exception.code, "SPOKEN_WORDS_EXCEEDED")
        self.assertIn("Clip 1", str(ctx_t.exception))

        # Reorder/delete preserves per-clip dialogue_mode cleanly
        reordered = reindex_custom_clips([validated["clips"][1], validated["clips"][0]])
        self.assertEqual(reordered[0]["clip_index"], 1)
        self.assertEqual(reordered[0]["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(reordered[1]["clip_index"], 2)
        self.assertEqual(reordered[1]["dialogue_mode"], "non_verbal_only")

        # Draft Card toggle talking Clip 2 -> OFF and clicking Re-Roll succeeds cleanly!
        toggled_draft = copy.deepcopy(validated)
        toggled_draft["clips"][1]["dialogue_mode"] = "non_verbal_only"
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            rr = reroll_single_clip(
                {
                    "draft": toggled_draft,
                    "clip_index": 2,
                    "dialogue_mode": "non_verbal_only",
                    "backend": "agy-local",
                },
                env=env,
                agy_runner_fn=lambda **kw: {"clip": _build_mock_silent_llm_clip(2)},
            )
            self.assertEqual(rr["clip"]["dialogue_mode"], "non_verbal_only")
            self.assertEqual(rr["clip"]["spoken_word_count"], 0)
            self.assertEqual(rr["draft"]["clips"][0], validated["clips"][0])
            self.assertEqual(rr["draft"]["clips"][2], validated["clips"][2])
            self.assertEqual(rr["draft"]["dialogue_mode"], "dialogue_allowed")  # Clip 3 still has voice

        # Legacy pre-FS-031 compatibility (no per-clip dialogue_mode field at all)
        legacy_silent = {
            "channel_id": "knightcore",
            "dialogue_mode": "non_verbal_only",
            "clip_count": 1,
            "assets": {"subjects": refs, "items": [], "sets": [], "styles": [], "voices": []},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "duration_sec": 5.0,
                    "fps": 24,
                    "seed": 7,
                    "prompt": p1_silent,
                    "references": copy.deepcopy(refs),
                }
            ],
        }
        v_ls = validate_episode_manifest(legacy_silent, strict_profile=True)
        self.assertEqual(v_ls["dialogue_mode"], "non_verbal_only")
        self.assertEqual(v_ls["clips"][0]["dialogue_mode"], "non_verbal_only")

        legacy_talking = copy.deepcopy(legacy_silent)
        legacy_talking["dialogue_mode"] = "dialogue_allowed"
        legacy_talking["clips"][0]["prompt"] = p2_talk_no_voice
        v_lt = validate_episode_manifest(legacy_talking, strict_profile=True)
        self.assertEqual(v_lt["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(v_lt["clips"][0]["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(v_lt["clips"][0]["spoken_word_count"], 4)

        legacy_voice = copy.deepcopy(legacy_silent)
        legacy_voice["dialogue_mode"] = "non_verbal_only"
        legacy_voice["clips"][0]["prompt"] = p3_talk_voice
        legacy_voice["clips"][0]["voice_references"] = [copy.deepcopy(v1)]
        v_lv = validate_episode_manifest(legacy_voice, strict_profile=True)
        self.assertEqual(v_lv["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(v_lv["clips"][0]["dialogue_mode"], "dialogue_allowed")

    def test_07_fs028_fs030_fs031_three_way_composition(self) -> None:
        from platodoom.channels import build_default_channel_manifest, parse_ref2va_sections, validate_episode_manifest
        from platodoom.episode_compiler import compile_single_custom_clip

        refs = [
            _make_ref("knight.png", slot=1, retention_mode="partially_preserved"),
            _make_ref("banner.png", kind="prop", slot=2, retention_mode="attribute_transfer"),
        ]
        captured: List[str] = []

        def _ps2_talk_runner(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            captured.append(prompt)
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is the low-poly knight based on identity anchors from <Picture 1>.",
                        "<Subject 2> transfers color palette and heraldic texture attributes from <Picture 2>.",
                    ],
                    "summary": "A low-poly PlayStation 2 cutscene of <Subject 1> rallying beside <Subject 2> palette motifs.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): partially_preserved - keeps silhouette and armor color while rebuilding faceted PS2 meshes.",
                        "<Subject 2> (appears in [Shot 1]): attribute_transfer - transfers crimson heraldic texture onto the scene banner.",
                    ],
                    "style_opening": (
                        "The video is rendered in an early-2000s PlayStation 2 low-poly 3D CG cutscene style "
                        "with visibly faceted polygon geometry and crisp vertex shading."
                    ),
                    "detailed_description": (
                        "[Shot 1] Faceted 3D camera pans around <Subject 1> (S1), who raises a polygonal sword "
                        "under banners styled from <Subject 2> and shouts in a bold young male voice with crisp arcade cadence, "
                        "<d>[English] Time to level up!</d> His low-poly jaw closes into a grin."
                    ),
                    "overall_soundscape": "Crisp retro footsteps and fluttering cloth ambience.",
                    "non_diegetic_music": "N/A",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "PLATODOOM_HOME": tmp}
            ch_manifest = build_default_channel_manifest("knightcore", env=env)
            ch_manifest["aesthetics_markdown"] = LEGACY_KNIGHTCORE_SILENT_AESTHETICS
            res = compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=refs,
                situation="PS2 knight rallies under heraldic banners.",
                visual_style="low_poly_ps2",
                render_profile="realism_30step",
                dialogue_mode="dialogue_allowed",
                compiler_backend="agy-local",
                env=env,
                channel_manifest=ch_manifest,
                agy_runner_fn=_ps2_talk_runner,
            )
            self.assertEqual(len(captured), 1)
            self.assertIn("- **Visual Style (Active Override):**", captured[0])
            self.assertIn("- **Dialogue (Active Clip Override):**", captured[0])
            self.assertNotIn("zero spoken dialogue", captured[0].lower())
            self.assertFalse(res["render_profile"]["use_realism_lora"])
            self.assertEqual(res["render_profile"]["workflow_mode"], "final_base_zero_lora")

            clip = res["clip"]
            self.assertEqual(clip["dialogue_mode"], "dialogue_allowed")
            self.assertNotIn("r34l1sm", clip["prompt"].lower())
            secs = parse_ref2va_sections(clip["prompt"])
            self.assertTrue(secs["summary"].startswith("[reference generation]"))
            self.assertNotIn("audio reference", secs["summary"].lower())
            self.assertIn("partially_preserved -", secs["retention_analysis"])
            self.assertIn("attribute_transfer -", secs["retention_analysis"])
            self.assertNotIn("(S1)", secs["retention_analysis"])
            self.assertIn("PlayStation 2 low-poly", secs["detailed_description"].splitlines()[0])
            self.assertIn("<d>[English] Time to level up!</d>", secs["detailed_description"])
            self.assertEqual(clip["spoken_word_count"], 4)

            ep = validate_episode_manifest(
                {
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "visual_style": res["visual_style"],
                    "render_profile": res["render_profile"],
                    "clip_count": 1,
                    "clips": [clip],
                    "assets": {"subjects": [clip["references"][0]], "items": [clip["references"][1]], "sets": [], "styles": [], "voices": []},
                },
                strict_profile=True,
            )
            self.assertEqual(ep["visual_style"]["preset"], "low_poly_ps2")
            self.assertEqual(ep["clips"][0]["dialogue_mode"], "dialogue_allowed")

    def test_08_live_films_local_server_http_fail_fast_mixed_episode_and_channel_isolation(self) -> None:
        from platodoom.channels import ChannelGCSStore, get_channel_preferences
        from platodoom.films import FilmsLocalServer, _SESSION_COOKIE_NAME

        with tempfile.TemporaryDirectory() as tmp:
            env = {
                **os.environ,
                "PLATODOOM_HOME": tmp,
                "PLATODOOM_FILMS_GCS_BUCKET": "test-platodoom-bucket",
                "PLATODOOM_GCS_PROJECT": "986841091516",
            }
            fake_gcs = _FakeGCSClient(bucket="test-platodoom-bucket")
            fake_gcs.put_bytes("refs/people/knight.png", TINY_PNG_BYTES, content_type="image/png")
            fake_gcs.put_bytes("refs/people/squire.png", TINY_PNG_BYTES, content_type="image/png")
            fake_gcs.put_bytes("refs/voices/knight_voice.wav", TINY_WAV_BYTES, content_type="audio/wav")
            store = ChannelGCSStore(fake_gcs, env=env)
            store.read_or_init_channel_manifest("knightcore", env=env)

            def _mock_agy(prompt: str, **kwargs: Any) -> Dict[str, Any]:
                mode = kwargs.get("mode")
                c_idx = int(kwargs.get("clip_index") or 1)
                if "Dialogue ENABLED" in prompt or "Dialogue (Active Clip Override)" in prompt:
                    has_aud = ("ATTACHED VOICE REFERENCES" in prompt) or ("- Attached Voice References:" in prompt)
                    return {"clip": _build_mock_talking_llm_clip(c_idx, with_audio_ref=has_aud, with_second_speaker=(not has_aud))}
                if mode == "compile":
                    return {"clips": [_build_mock_silent_llm_clip(1)]}
                return {"clip": _build_mock_silent_llm_clip(c_idx)}

            server = FilmsLocalServer(port=0, env=env)
            server._gcs_store = fake_gcs
            server._channel_store = store
            server._agy_runner_fn = _mock_agy
            server._get_gcs_store = lambda: fake_gcs
            server._get_channel_store = lambda: store
            server._get_gcs_status = lambda probe_remote=False: {
                "ready": True,
                "bucket": "test-platodoom-bucket",
                "configured": True,
                "message": "GCS ready (test fake)",
            }
            server.start()
            try:
                base_url = f"http://127.0.0.1:{server.port}"
                hdrs = {
                    "X-Platodoom-CSRF": server.csrf_token,
                    "Cookie": f"{_SESSION_COOKIE_NAME}={server.session_cookie_token}",
                }

                # Hydrate channel & verify knightcore starts non_verbal_only
                st_ch, ch_data = _http_json(f"{base_url}/api/channels/knightcore", headers=hdrs)
                self.assertEqual(st_ch, 200)
                self.assertEqual(ch_data["channel_manifest"]["dialogue_mode"], "non_verbal_only")

                # Invalid dialogue_mode HTTP 400 INVALID_DIALOGUE_MODE across endpoints
                p_refs = [_make_ref("knight.png", slot=1), _make_ref("squire.png", slot=2)]
                for bad_dm in ("talk", True, False, 123, ""):
                    st_bad, body_bad = _http_json(
                        f"{base_url}/api/channels/knightcore/clips/compile",
                        method="POST",
                        headers=hdrs,
                        payload={
                            "visual_references": p_refs,
                            "situation": "Debating dinner.",
                            "dialogue_mode": bad_dm,
                        },
                    )
                    self.assertEqual(st_bad, 400, f"Expected 400 for {bad_dm!r}, got {st_bad}: {body_bad}")
                    self.assertEqual(body_bad.get("code"), "INVALID_DIALOGUE_MODE")

                    st_set, body_set = _http_json(
                        f"{base_url}/api/channels/knightcore/settings",
                        method="POST",
                        headers=hdrs,
                        payload={"dialogue_mode": bad_dm},
                    )
                    self.assertEqual(st_set, 400)
                    self.assertEqual(body_set.get("code"), "INVALID_DIALOGUE_MODE")

                # Compile 3 clips for a mixed knightcore episode (Clip 1 silent, Clip 2 talking 0 voices, Clip 3 voice)
                st1, r1 = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": p_refs,
                        "situation": "Knight slips on a tray.",
                        "dialogue_mode": "non_verbal_only",
                        "clip_index": 1,
                    },
                )
                self.assertEqual(st1, 200, r1)
                self.assertEqual(r1["clip"]["dialogue_mode"], "non_verbal_only")
                self.assertEqual(r1["clip"]["spoken_word_count"], 0)

                st2, r2 = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": p_refs,
                        "situation": "Knights discuss protein intake.",
                        "dialogue_mode": "dialogue_allowed",
                        "clip_index": 2,
                    },
                )
                self.assertEqual(st2, 200, r2)
                self.assertEqual(r2["clip"]["dialogue_mode"], "dialogue_allowed")
                self.assertGreater(r2["clip"]["spoken_word_count"], 5)
                self.assertNotIn("<Audio", r2["clip"]["prompt"])

                v1 = _make_voice("knight_voice.wav", slot=1, target_slot=1)
                st3, r3 = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": p_refs,
                        "voice_references": [v1],
                        "situation": "Knight gives a dramatic speech.",
                        "dialogue_mode": "non_verbal_only",  # Voice overrides to dialogue_allowed
                        "clip_index": 3,
                    },
                )
                self.assertEqual(st3, 200, r3)
                self.assertEqual(r3["clip"]["dialogue_mode"], "dialogue_allowed")
                self.assertIn("<Audio 1>", r3["clip"]["prompt"])

                mixed_ep = {
                    "episode_id": "ep_20261224_051418_fs31",
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "dialogue_mode": "dialogue_allowed",
                    "clip_count": 3,
                    "clips": [r1["clip"], r2["clip"], r3["clip"]],
                    "assets": {"subjects": p_refs, "items": [], "sets": [], "styles": [], "voices": [v1]},
                }

                # Publish mixed episode -> HTTP 200 & persisted per-clip dialogue_mode in GCS
                st_pub, body_pub = _http_json(
                    f"{base_url}/api/channels/knightcore/episodes/publish",
                    method="POST",
                    headers=hdrs,
                    payload={"episode": mixed_ep},
                )
                self.assertEqual(st_pub, 200, body_pub)
                saved_ep = json.loads(
                    fake_gcs.objects["channels/knightcore/episodes/ep_20261224_051418_fs31/episode.json"]["data"].decode("utf-8")
                )
                self.assertEqual(saved_ep["dialogue_mode"], "dialogue_allowed")
                self.assertEqual(
                    [c["dialogue_mode"] for c in saved_ep["clips"]],
                    ["non_verbal_only", "dialogue_allowed", "dialogue_allowed"],
                )

                # Enqueue mixed episode to FIFO Batch Queue -> HTTP 200
                st_bq, body_bq = _http_json(
                    f"{base_url}/api/channels/knightcore/batch/enqueue",
                    method="POST",
                    headers=hdrs,
                    payload={"episode": mixed_ep},
                )
                self.assertEqual(st_bq, 200, body_bq)

                # Tamper Clip 1 (silent) with `<d>` -> HTTP 400 SPOKEN_WORDS_EXCEEDED
                bad_silent = copy.deepcopy(mixed_ep)
                bad_silent["clips"][0]["prompt"] = bad_silent["clips"][0]["prompt"].replace(
                    "metal tray.",
                    "metal tray and yells <d>[English] Oops!</d>",
                )
                st_bs, body_bs = _http_json(
                    f"{base_url}/api/channels/knightcore/episodes/publish",
                    method="POST",
                    headers=hdrs,
                    payload={"episode": bad_silent},
                )
                self.assertEqual(st_bs, 400)
                self.assertEqual(body_bs.get("code"), "SPOKEN_WORDS_EXCEEDED")

                # Tamper Clip 2 (talking) with missing `[Language]` -> HTTP 400 INVALID_DIALOGUE_SYNTAX
                bad_syn = copy.deepcopy(mixed_ep)
                bad_syn["clips"][1]["prompt"] = bad_syn["clips"][1]["prompt"].replace(
                    "<d>[English] ",
                    "<d>",
                    1,
                )
                st_sy, body_sy = _http_json(
                    f"{base_url}/api/channels/knightcore/episodes/publish",
                    method="POST",
                    headers=hdrs,
                    payload={"episode": bad_syn},
                )
                self.assertEqual(st_sy, 400)
                self.assertEqual(body_sy.get("code"), "INVALID_DIALOGUE_SYNTAX")

                # Re-roll Clip 2 with invalid dialogue_mode -> HTTP 400 INVALID_DIALOGUE_MODE
                st_rr_bad, body_rr_bad = _http_json(
                    f"{base_url}/api/channels/knightcore/reroll-clip",
                    method="POST",
                    headers=hdrs,
                    payload={"draft": mixed_ep, "clip_index": 2, "dialogue_mode": "talk"},
                )
                self.assertEqual(st_rr_bad, 400)
                self.assertEqual(body_rr_bad.get("code"), "INVALID_DIALOGUE_MODE")

                # Re-roll Clip 2 cleanly -> HTTP 200, preserves Clip 1 & Clip 3
                st_rr_ok, body_rr_ok = _http_json(
                    f"{base_url}/api/channels/knightcore/reroll-clip",
                    method="POST",
                    headers=hdrs,
                    payload={"draft": mixed_ep, "clip_index": 2, "dialogue_mode": "dialogue_allowed"},
                )
                self.assertEqual(st_rr_ok, 200, body_rr_ok)
                self.assertEqual(body_rr_ok["clip"]["dialogue_mode"], "dialogue_allowed")
                self.assertEqual(body_rr_ok["draft"]["clips"][0]["dialogue_mode"], "non_verbal_only")
                self.assertEqual(body_rr_ok["draft"]["clips"][2]["dialogue_mode"], "dialogue_allowed")

                # Verify ZERO mutations to knightcore saved default in local config & GCS channel.json!
                prefs_after = get_channel_preferences("knightcore", env=env)
                self.assertEqual(prefs_after["dialogue_mode"], "non_verbal_only")
                gcs_ch = json.loads(
                    fake_gcs.objects["channels/knightcore/channel.json"]["data"].decode("utf-8")
                )
                self.assertEqual(gcs_ch["dialogue_mode"], "non_verbal_only")
            finally:
                server.stop()


if __name__ == "__main__":
    unittest.main()
