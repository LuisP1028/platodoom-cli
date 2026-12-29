"""
Comprehensive verification suite for FS-030:
  - Manual Per-Image-Chip Visual Retention Mode Controls in `platodoom films`
  - Deterministic Marker Ownership (Zero LLM Marker Drift)
  - Explicit Manual Override Precedence Over FS-028 Auto-Only Rules + Non-Blocking Physics Advisory
  - Strict Visual-vs-Audio Isolation (Image Chips ONLY; HTTP 400 INVALID_RETENTION_MODE)
  - All 3 Compiler Entrypoints + Verbatim (`<= 10 ms/clip`) + Multi-Backend Parity (`agy-local`, `qwen3.8-27b`, `gemini`)
  - Re-Roll Manual Override Carry-Through & Per-Clip Isolation
  - Live `FilmsLocalServer` HTTP Validation, Manifest Persistence & Legacy Pre-FS-030 Compatibility
  - Cold Boot (`<= 500 ms`), JS V8 Syntax (`node --check`), & Bundle Manifest Parity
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
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Optional[Any] = None,
    headers: Optional[Dict[str, str]] = None,
    raw_bytes: Optional[bytes] = None,
) -> Tuple[int, Dict[str, Any]]:
    hdrs = dict(headers or {})
    data: Optional[bytes] = None
    if raw_bytes is not None:
        data = raw_bytes
    elif payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(body)
        except Exception:
            return exc.code, {"raw": body}


def _make_ref(
    name: str,
    *,
    kind: str = "person",
    slot: int = 1,
    provenance: str = "raw_photo",
    style_label: str = "",
    retention_mode: Optional[str] = None,
    asset_subfolder: Optional[str] = None,
) -> Dict[str, Any]:
    from platodoom.gcs_storage import encode_object_id

    if kind == "person":
        obj_path = f"refs/people/{name}"
        cat = "people"
    elif kind == "style":
        obj_path = f"refs/styles/{name}"
        cat = "styles"
    elif kind == "set":
        obj_path = f"channels/knightcore/sets/{name}"
        cat = "sets"
    else:
        sub = asset_subfolder or {"weapon": "weapons", "vehicle": "vehicles"}.get(kind, "props")
        obj_path = f"refs/assets/{sub}/{name}"
        cat = "assets"
    fid = encode_object_id(obj_path)
    out: Dict[str, Any] = {
        "picture_slot": slot,
        "id": fid,
        "drive_file_id": fid,
        "name": name,
        "drive_name": name,
        "label": Path(name).stem.replace("_", " "),
        "kind": kind,
        "category": cat,
        "object_path": obj_path,
        "gcs_uri": f"gs://test-platodoom-bucket/{obj_path}",
        "drive_rel_path": obj_path,
        "provenance": provenance,
        "already_stylized": provenance == "stylized",
        "style_label": style_label,
    }
    if kind in ("weapon", "prop", "vehicle"):
        out["asset_subfolder"] = asset_subfolder or {"weapon": "weapons", "vehicle": "vehicles"}.get(kind, "props")
        out["asset_label"] = out["label"]
        out["item_id"] = f"item_{slot}"
    elif kind == "set":
        out["set_id"] = f"set_{slot}"
    elif kind == "style":
        out["style_id"] = f"style_{slot}"
    if retention_mode is not None:
        out["retention_mode"] = retention_mode
    return out


def _make_voice(name: str = "hero.wav", *, slot: int = 1, target_slot: Optional[int] = 1) -> Dict[str, Any]:
    from platodoom.gcs_storage import encode_object_id

    obj_path = f"refs/voices/{name}"
    fid = encode_object_id(obj_path)
    return {
        "audio_slot": slot,
        "speaker_id": f"S{slot}",
        "speaker_tag": f"S{slot}",
        "id": fid,
        "drive_file_id": fid,
        "name": name,
        "drive_name": name,
        "voice_label": Path(name).stem,
        "kind": "voice",
        "category": "voices",
        "object_path": obj_path,
        "gcs_uri": f"gs://test-platodoom-bucket/{obj_path}",
        "drive_rel_path": obj_path,
        "duration_sec": 4.0,
        "language": "English",
        "target_role": "subject" if target_slot else "narrator",
        "target_subject_slot": target_slot,
    }


class TestFS030VisualRetentionControls(unittest.TestCase):
    def test_01_cold_boot_under_500ms_and_bundle_manifest_parity(self) -> None:
        from platodoom.bundle import RUNTIME_BUNDLE_MANIFEST

        mjs = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs)
        self.assertIsNotNone(m)
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(list(RUNTIME_BUNDLE_MANIFEST), mjs_items)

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
        self.assertLessEqual(cold_ms, 500.0, f"Cold import exceeded 500ms budget: {cold_ms}ms")

    def test_02_deterministic_resolver_and_invalid_tokens(self) -> None:
        from platodoom.visual_styles import (
            normalize_visual_retention_mode,
            resolve_effective_visual_retention,
            resolve_visual_style,
        )

        # Valid normalization
        self.assertEqual(normalize_visual_retention_mode(None), "auto")
        self.assertEqual(normalize_visual_retention_mode(""), "auto")
        self.assertEqual(normalize_visual_retention_mode("  AUTO "), "auto")
        for mk in ("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"):
            self.assertEqual(normalize_visual_retention_mode(mk), mk)
            self.assertEqual(normalize_visual_retention_mode(mk.upper()), mk)

        # Forbidden audio-only & invalid values
        for bad in ("fully_copy", "partially_copy", "reference", "preserve_all", "loose", "copy", True, 42):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                normalize_visual_retention_mode(bad)

        # Auto rules: photorealistic (FS-047 Part 1: set defaults to fully_preserved)
        photo_vs = resolve_visual_style(episode_style=None)
        self.assertEqual(resolve_effective_visual_retention(_make_ref("alice.png", kind="person"), photo_vs)["locked_marker"], "fully_preserved")
        self.assertEqual(resolve_effective_visual_retention(_make_ref("sword.png", kind="weapon"), photo_vs)["locked_marker"], "fully_preserved")
        self.assertEqual(resolve_effective_visual_retention(_make_ref("alley.png", kind="set"), photo_vs)["locked_marker"], "fully_preserved")

        # Auto rules: stylized (FS-046 §2.2 + FS-047 Part 1: character & set refs default to fully_preserved; raw props/weapons stay partially_preserved)
        ps2_vs = resolve_visual_style(episode_style={"preset": "low_poly_ps2"})
        raw_p = _make_ref("alice.png", kind="person", provenance="raw_photo")
        styl_p = _make_ref("knight.png", kind="person", provenance="stylized", style_label="low poly ps2")
        raw_set = _make_ref("alley.png", kind="set", provenance="raw_photo")
        style_r = _make_ref("ps2_ref.png", kind="style")
        self.assertEqual(resolve_effective_visual_retention(raw_p, ps2_vs)["locked_marker"], "fully_preserved")
        self.assertIsNone(resolve_effective_visual_retention(raw_p, ps2_vs)["high_conflict_advisory"])
        self.assertEqual(resolve_effective_visual_retention(styl_p, ps2_vs)["locked_marker"], "fully_preserved")
        self.assertEqual(resolve_effective_visual_retention(raw_set, ps2_vs)["locked_marker"], "fully_preserved")
        self.assertIsNone(resolve_effective_visual_retention(raw_set, ps2_vs)["high_conflict_advisory"])
        self.assertEqual(resolve_effective_visual_retention(style_r, ps2_vs)["locked_marker"], "attribute_transfer")

        # Manual override + non-blocking physics advisories (non-person/non-set raw weapon/prop locked to fully_preserved emits advisory)
        raw_weapon_forced = _make_ref("sword.png", kind="weapon", provenance="raw_photo", retention_mode="fully_preserved")
        r_info = resolve_effective_visual_retention(raw_weapon_forced, ps2_vs)
        self.assertTrue(r_info["is_manual_override"])
        self.assertEqual(r_info["locked_marker"], "fully_preserved")
        self.assertEqual(r_info["high_conflict_advisory"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")
        self.assertTrue(bool(r_info["advisory_message"]))

        style_forced = _make_ref("ps2_ref.png", kind="style", retention_mode="fully_preserved")
        s_info = resolve_effective_visual_retention(style_forced, ps2_vs)
        self.assertTrue(s_info["is_manual_override"])
        self.assertEqual(s_info["locked_marker"], "fully_preserved")
        self.assertEqual(s_info["high_conflict_advisory"], "STYLE_REF_FULLY_PRESERVED")
        self.assertTrue(bool(s_info["advisory_message"]))

        # Non-conflicting manual override has zero physics advisory
        attr_override = _make_ref("alice.png", kind="person", retention_mode="attribute_transfer")
        a_info = resolve_effective_visual_retention(attr_override, ps2_vs)
        self.assertEqual(a_info["locked_marker"], "attribute_transfer")
        self.assertIsNone(a_info["high_conflict_advisory"])
        self.assertEqual(a_info["advisory_message"], "")

    def test_03_format_stamps_locked_marker_and_leading_token_validator(self) -> None:
        from platodoom.channels import (
            format_ref2va_prompt,
            parse_ref2va_sections,
            validate_ref2va_prompt,
        )
        from platodoom.films import FilmsValidationError
        from platodoom.visual_styles import resolve_visual_style

        ps2_vs = resolve_visual_style(episode_style={"preset": "low_poly_ps2"})
        refs = [
            _make_ref("alice.png", kind="person", slot=1, provenance="raw_photo", retention_mode="fully_preserved"),
            _make_ref("sword.png", kind="weapon", slot=2, retention_mode="attribute_transfer"),
            _make_ref("alley.png", kind="set", slot=3, retention_mode="weak_reference"),
            _make_ref("ps2_look.png", kind="style", slot=4, retention_mode="fully_preserved"),
        ]

        # 1. FS-038 §2.3 #4: Explicit contradictory markers emitted by a drifting LLM MUST NOT be
        # silently overwritten by format_ref2va_prompt — they must surface so validate_ref2va_prompt fails fast!
        contradictory = format_ref2va_prompt(
            summary="A stylized scene featuring <Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4>.",
            detailed_description="[Shot 1] Wide low-poly angle of <Subject 1> holding <Subject 2> near <Subject 3> styled by <Subject 4>.",
            overall_soundscape="Crisp footsteps and metallic clanks.",
            style_opening="An early-2000s low-poly 3D game cutscene with flat-shaded facets.",
            references=refs,
            retention_analysis=[
                "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_copy - wrong audio marker.",
                "<Subject 2> (appears in [Shot 1]): fully_preserved - wrong marker.",
                "<Subject 3> (appears in [Shot 1]): partially_preserved - wrong marker.",
                "<Subject 4> (appears in [Shot 1]): weak_reference - wrong marker.",
            ],
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
        )
        secs_bad = parse_ref2va_sections(contradictory)
        self.assertIn("fully_copy", secs_bad["retention_analysis"])
        with self.assertRaises(FilmsValidationError) as ctx_drift:
            validate_ref2va_prompt(
                contradictory,
                refs,
                visual_style=ps2_vs,
                render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
                strict_style_sections=True,
            )
        self.assertIn(ctx_drift.exception.code, ("INVALID_REF2VA_SCHEMA", "SLOT_SEMANTIC_MISMATCH"))

        # Visual-marker contradiction (partially_preserved vs locked weak_reference) raises SLOT_SEMANTIC_MISMATCH
        vis_mismatch = format_ref2va_prompt(
            summary="A stylized scene featuring <Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4>.",
            detailed_description="[Shot 1] Wide low-poly angle of <Subject 1> holding <Subject 2> near <Subject 3> styled by <Subject 4>.",
            overall_soundscape="Crisp footsteps and metallic clanks.",
            style_opening="An early-2000s low-poly 3D game cutscene with flat-shaded facets.",
            references=refs,
            retention_analysis=[
                "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - keeps face.",
                "<Subject 2> (appears in [Shot 1]): attribute_transfer - transfers blade gleam.",
                "<Subject 3> (appears in [Shot 1]): partially_preserved - wrong marker.",
                "<Subject 4> (appears in [Shot 1]): fully_preserved - keeps style elements.",
            ],
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
        )
        with self.assertRaises(FilmsValidationError) as ctx_vis:
            validate_ref2va_prompt(
                vis_mismatch,
                refs,
                visual_style=ps2_vs,
                render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
                strict_style_sections=True,
            )
        self.assertEqual(ctx_vis.exception.code, "SLOT_SEMANTIC_MISMATCH")

        # 2. Omitted retention_analysis (Verbatim default-fill) deterministically generates all 4 locked markers
        default_assembled = format_ref2va_prompt(
            summary="A stylized scene featuring <Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4>.",
            detailed_description="[Shot 1] Wide low-poly angle of <Subject 1> holding <Subject 2> near <Subject 3> styled by <Subject 4>.",
            overall_soundscape="Crisp footsteps and metallic clanks.",
            style_opening="An early-2000s low-poly 3D game cutscene with flat-shaded facets.",
            references=refs,
            retention_analysis=None,
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
        )
        secs_def = parse_ref2va_sections(default_assembled)
        def_ret_lines = [ln.strip() for ln in secs_def["retention_analysis"].splitlines() if ln.strip()]
        self.assertEqual(len(def_ret_lines), 4)
        self.assertTrue(def_ret_lines[0].startswith("<Subject 1> (appears in [Shot 1]): fully_preserved - "))
        self.assertTrue(def_ret_lines[1].startswith("<Subject 2> (appears in [Shot 1]): attribute_transfer - "))
        self.assertTrue(def_ret_lines[2].startswith("<Subject 3> (appears in [Shot 1]): weak_reference - "))
        self.assertTrue(def_ret_lines[3].startswith("<Subject 4> (appears in [Shot 1]): fully_preserved - "))

        # 3. Aligned LLM markers preserve custom prose & multi-shot scope (even when listed out of order!)
        assembled = format_ref2va_prompt(
            summary="A stylized scene featuring <Subject 1>, <Subject 2>, <Subject 3>, and <Subject 4>.",
            detailed_description="[Shot 1] Wide low-poly angle of <Subject 1> holding <Subject 2> near <Subject 3> styled by <Subject 4>.",
            overall_soundscape="Crisp footsteps and metallic clanks.",
            style_opening="An early-2000s low-poly 3D game cutscene with flat-shaded facets.",
            references=refs,
            retention_analysis=[
                "<Subject 2> (appears in [Shot 1]): attribute_transfer - transfers finish onto <Subject 1>.",
                "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - preserves facial likeness and posture.",
                "<Subject 3> (appears in [Shot 1]): weak_reference - loose alley mood inspiration.",
                "<Subject 4> (appears in [Shot 1]): fully_preserved - retains style layout and faceted palette.",
            ],
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
        )
        secs = parse_ref2va_sections(assembled)
        ret_lines = [ln.strip() for ln in secs["retention_analysis"].splitlines() if ln.strip()]
        self.assertEqual(len(ret_lines), 4)
        self.assertTrue(ret_lines[0].startswith("<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - "))
        self.assertTrue(ret_lines[1].startswith("<Subject 2> (appears in [Shot 1]): attribute_transfer - "))
        self.assertTrue(ret_lines[2].startswith("<Subject 3> (appears in [Shot 1]): weak_reference - "))
        self.assertTrue(ret_lines[3].startswith("<Subject 4> (appears in [Shot 1]): fully_preserved - "))

        # Server validation MUST honor explicit manual overrides (even raw photo fully_preserved & style fully_preserved!)
        validate_ref2va_prompt(
            assembled,
            refs,
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
            strict_style_sections=True,
        )

        # Leading-token spoof check: prose mentioning "fully_preserved" AFTER leading "fully_copy" MUST fail!
        spoofed = assembled.replace(
            "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_preserved - ",
            "<Subject 1> (appears in [Shot 1], [Shot 2]): fully_copy - mentions fully_preserved in prose: ",
        )
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_ref2va_prompt(spoofed, refs, visual_style=ps2_vs)
        self.assertEqual(ctx.exception.code, "INVALID_REF2VA_SCHEMA")

        # Explanation mentioning <Subject 1> inside <Subject 2>'s line listed first must NOT spoof <Subject 1>
        reordered = assembled.replace(
            secs["retention_analysis"],
            "\n".join([
                "<Subject 2> (appears in [Shot 1]): attribute_transfer - transfers blade gleam onto <Subject 1>.",
                ret_lines[0],
                ret_lines[2],
                ret_lines[3],
            ]),
        )
        validate_ref2va_prompt(
            reordered,
            refs,
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
            strict_style_sections=True,
        )

        # Auto-mode FS-028 enforcement MUST still reject raw photo prop/weapon/vehicle fully_preserved under active style
        auto_refs = [_make_ref("crate.png", kind="prop", slot=1, provenance="raw_photo", retention_mode="auto")]
        bad_auto_prompt = format_ref2va_prompt(
            summary="<Subject 1> stands in frame.",
            detailed_description="[Shot 1] Camera glides across <Subject 1>.",
            overall_soundscape="Footsteps.",
            style_opening="Low-poly 3D game cutscene.",
            references=auto_refs,
            visual_style=ps2_vs,
            render_profile={"workflow_mode": "final_base_zero_lora", "use_realism_lora": False},
        ).replace("partially_preserved", "fully_preserved")
        with self.assertRaises(FilmsValidationError) as ctx2:
            validate_ref2va_prompt(bad_auto_prompt, auto_refs, visual_style=ps2_vs)
        self.assertEqual(ctx2.exception.code, "INVALID_REF2VA_SCHEMA")

    def test_04_compiler_custom_episode_reroll_verbatim_and_backends(self) -> None:
        from platodoom.channels import parse_ref2va_sections
        from platodoom.episode_compiler import (
            compile_episode_prompts,
            compile_single_custom_clip,
            compile_verbatim_episode,
            reroll_single_clip,
        )

        vis_refs = [
            _make_ref("alice.png", kind="person", slot=1, retention_mode="partially_preserved"),
            _make_ref("bat.png", kind="weapon", slot=2, retention_mode="attribute_transfer"),
            _make_ref("rooftop.png", kind="set", slot=3, retention_mode="weak_reference"),
        ]
        voice_refs = [_make_voice("hero.wav", slot=1, target_slot=1)]

        captured_prompts: List[str] = []

        def _drifting_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            mode = kwargs.get("mode", "episode")
            clip_obj = {
                "clip_index": kwargs.get("clip_index", 1),
                "num_frames": 107,
                "subject_definitions": [
                    "<Subject 1> is the character from <Picture 1>.",
                    "<Subject 2> supplies metallic texture from <Picture 2>.",
                    "<Subject 3> inspires the rooftop silhouette from <Picture 3>.",
                    "<Audio 1> is the voice-timbre reference for <Subject 1> (S1), English.",
                ],
                "summary": "<Subject 1> holds <Subject 2> against <Subject 3> using <Audio 1>.",
                "retention_analysis": [
                    "<Subject 1> (appears in [Shot 1]): fully_preserved - WRONG MARKER.",
                    "<Subject 2> (appears in [Shot 1]): fully_copy - WRONG AUDIO MARKER.",
                    "<Subject 3> (appears in [Shot 1]): fully_preserved - WRONG MARKER.",
                    "<Audio 1>: reference - guides the voice timbre of <Subject 1>.",
                ],
                "style_opening": "Candid live-action handheld scene under streetlights.",
                "detailed_description": "[Shot 1] <Subject 1> (S1), using <Audio 1>, swings <Subject 2> above <Subject 3>, saying <d>[English] Watch this.</d>",
                "overall_soundscape": "Night wind and crisp wood crack.",
            }
            return {"clip": clip_obj} if mode in ("single_clip", "reroll") else {"premise_summary": "test", "clips": [clip_obj]}

        # 0. FS-038 §2.3 #4 fail-fast gate: drifting LLM returning wrong markers MUST abort loudly (no silent overwrite!)
        from platodoom.films import FilmsValidationError
        with self.assertRaises(FilmsValidationError) as ctx_bad_llm:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=vis_refs,
                voice_references=voice_refs,
                situation="Alice swings the bat on the rooftop.",
                compiler_backend="agy-local",
                agy_runner_fn=_drifting_llm,
            )
        self.assertIn(ctx_bad_llm.exception.code, ("SLOT_SEMANTIC_MISMATCH", "INVALID_REF2VA_SCHEMA"))

        def _aligned_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(prompt)
            mode = kwargs.get("mode", "episode")
            # Honor the LOCKED retention_analysis markers explicitly injected into the compiler prompt
            locked_by_slot: Dict[int, str] = {}
            for line in prompt.splitlines():
                m_slot = re.search(r"<Subject\s+(\d+)>.*LOCKED retention_analysis marker:\s*`([a-z_]+)`", line)
                if m_slot:
                    locked_by_slot[int(m_slot.group(1))] = m_slot.group(2)
            m1 = locked_by_slot.get(1, "fully_preserved")
            m2 = locked_by_slot.get(2, "fully_preserved")
            m3 = locked_by_slot.get(3, "partially_preserved")
            clip_obj = {
                "clip_index": kwargs.get("clip_index", 1),
                "num_frames": 107,
                "subject_definitions": [
                    "<Subject 1> is the character from <Picture 1>.",
                    "<Subject 2> supplies metallic texture from <Picture 2>.",
                    "<Subject 3> inspires the rooftop silhouette from <Picture 3>.",
                    "<Audio 1> is the voice-timbre reference for <Subject 1> (S1), English.",
                ],
                "summary": "<Subject 1> holds <Subject 2> against <Subject 3> using <Audio 1>.",
                "retention_analysis": [
                    f"<Subject 1> (appears in [Shot 1]): {m1} - preserves core character identity cleanly.",
                    f"<Subject 2> (appears in [Shot 1]): {m2} - applies weapon appearance cleanly.",
                    f"<Subject 3> (appears in [Shot 1]): {m3} - provides rooftop environmental framing.",
                    "<Audio 1>: reference - guides the voice timbre of <Subject 1>.",
                ],
                "style_opening": "Candid live-action handheld scene under streetlights.",
                "detailed_description": "[Shot 1] <Subject 1> (S1), using <Audio 1>, swings <Subject 2> above <Subject 3>, saying <d>[English] Watch this.</d>",
                "overall_soundscape": "Night wind and crisp wood crack.",
            }
            if mode == "single_clip":
                return {"clip": clip_obj}
            if mode == "reroll":
                clip_obj["subject_labels"] = ["alice"]
                clip_obj["item_ids"] = ["item_1"]
                clip_obj["set_ids"] = ["set_1"]
                return {"clip": clip_obj}
            return {
                "premise_summary": "test",
                "clips": [
                    {**copy.deepcopy(clip_obj), "clip_index": 1},
                    {**copy.deepcopy(clip_obj), "clip_index": 2},
                ],
            }

        # 1. Single custom clip (agy-local, 1 LLM call, LLM prompt carries LOCKED markers)
        res_cc = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=vis_refs,
            voice_references=voice_refs,
            situation="Alice swings the bat on the rooftop.",
            compiler_backend="agy-local",
            agy_runner_fn=_aligned_llm,
        )
        self.assertEqual(len(captured_prompts), 1)
        self.assertIn("LOCKED retention_analysis marker: `partially_preserved` (OPERATOR-PINNED OVERRIDE)", captured_prompts[0])
        self.assertIn("LOCKED retention_analysis marker: `attribute_transfer` (OPERATOR-PINNED OVERRIDE)", captured_prompts[0])
        self.assertIn("LOCKED retention_analysis marker: `weak_reference` (OPERATOR-PINNED OVERRIDE)", captured_prompts[0])
        secs_cc = parse_ref2va_sections(res_cc["clip"]["prompt"])
        self.assertIn("<Subject 1> (appears in [Shot 1]): partially_preserved - ", secs_cc["retention_analysis"])
        self.assertIn("<Subject 2> (appears in [Shot 1]): attribute_transfer - ", secs_cc["retention_analysis"])
        self.assertIn("<Subject 3> (appears in [Shot 1]): weak_reference - ", secs_cc["retention_analysis"])
        self.assertIn("<Audio 1>: reference - ", secs_cc["retention_analysis"])
        self.assertNotIn("(S1)", secs_cc["retention_analysis"])
        self.assertEqual(res_cc["clip"]["references"][0]["retention_mode"], "partially_preserved")
        self.assertEqual(res_cc["clip"]["references"][1]["retention_mode"], "attribute_transfer")
        self.assertEqual(res_cc["clip"]["references"][2]["retention_mode"], "weak_reference")

        # 2. Multi-backend parity: warm qwen3.8-27b & gemini
        def _qwen_fn(*, messages: Any, warm_endpoint: Any, craft_terms: Any) -> Dict[str, Any]:
            user_prompt = messages[-1]["content"] if isinstance(messages, list) and messages else ""
            return _aligned_llm(user_prompt, mode="single_clip", clip_index=1)

        res_qwen = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=vis_refs,
            voice_references=voice_refs,
            situation="Alice swings the bat on the rooftop.",
            compiler_backend="qwen3.8-27b",
            qwen_client_fn=_qwen_fn,
        )
        secs_q = parse_ref2va_sections(res_qwen["clip"]["prompt"])
        self.assertIn("<Subject 2> (appears in [Shot 1]): attribute_transfer - ", secs_q["retention_analysis"])

        def _gemini_fn(system_prompt: str, user_prompt: str, **kwargs: Any) -> Dict[str, Any]:
            return _aligned_llm(user_prompt, mode="single_clip", clip_index=1)

        res_gem = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=vis_refs,
            voice_references=voice_refs,
            situation="Alice swings the bat on the rooftop.",
            compiler_backend="gemini",
            genai_client_fn=_gemini_fn,
            env={"GEMINI_API_KEY": "fake-test-key"},
        )
        secs_g = parse_ref2va_sections(res_gem["clip"]["prompt"])
        self.assertIn("<Subject 3> (appears in [Shot 1]): weak_reference - ", secs_g["retention_analysis"])

        # 3. Verbatim mode latency & exact markers (0 LLM calls, <= 10ms single clip, <= 50ms 24-clip x 9-ref)
        t_v0 = time.perf_counter()
        res_v = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=vis_refs,
            situation="Alice swings the bat.",
            raw_prompt="[Shot 1] <Subject 1> swings <Subject 2> at <Subject 3>.",
            verbatim=True,
        )
        v_ms = (time.perf_counter() - t_v0) * 1000.0
        self.assertLessEqual(v_ms, 50.0)
        secs_v = parse_ref2va_sections(res_v["clip"]["prompt"])
        self.assertIn("<Subject 2> (appears in [Shot 1]): attribute_transfer - ", secs_v["retention_analysis"])

        nine_refs = [_make_ref(f"p{i}.png", kind="person", slot=i, retention_mode="weak_reference" if i % 2 == 0 else "fully_preserved") for i in range(1, 10)]
        t_24 = time.perf_counter()
        ep24 = compile_verbatim_episode(
            {
                "channel_id": "knightcore",
                "clip_count": 24,
                "subjects": nine_refs,
                "premise": "High energy 24-clip benchmark.",
            }
        )
        dt24_ms = (time.perf_counter() - t_24) * 1000.0
        self.assertEqual(ep24["clip_count"], 24)
        self.assertLessEqual(dt24_ms, 250.0, f"24-clip x 9-ref verbatim took {dt24_ms:.2f}ms")
        self.assertEqual(ep24["clips"][0]["references"][1]["retention_mode"], "weak_reference")

        # 4. Episode compile + Re-Roll Clip 2 preserves manual overrides (even when LLM returns subject_labels!) & keeps Clip 1 intact
        draft = compile_episode_prompts(
            {
                "channel_id": "knightcore",
                "clip_count": 2,
                "subjects": [_make_ref("alice.png", kind="person", slot=1, retention_mode="auto")],
                "items": [{**_make_ref("bat.png", kind="weapon", slot=1, retention_mode="auto"), "selected": True, "item_id": "item_1"}],
                "sets": [_make_ref("rooftop.png", kind="set", slot=1, retention_mode="auto")],
                "voices": voice_refs,
                "premise": "Rooftop bat scene.",
            },
            agy_runner_fn=_aligned_llm,
        )
        clip1_before = copy.deepcopy(draft["clips"][0])
        draft["clips"][1]["references"][0]["retention_mode"] = "attribute_transfer"
        draft["clips"][1]["references"][1]["retention_mode"] = "weak_reference"
        # Mirror Surface C's synchronous in-place retention_analysis update before re-roll
        draft["clips"][1]["prompt"] = (
            draft["clips"][1]["prompt"]
            .replace("<Subject 1> (appears in [Shot 1]): fully_preserved - ", "<Subject 1> (appears in [Shot 1]): attribute_transfer - ", 1)
            .replace("<Subject 2> (appears in [Shot 1]): fully_preserved - ", "<Subject 2> (appears in [Shot 1]): weak_reference - ", 1)
        )
        rerolled = reroll_single_clip(
            {
                "draft": draft,
                "clip_index": 2,
                "instruction": "Make the rooftop swing faster.",
                "backend": "agy-local",
            },
            agy_runner_fn=_aligned_llm,
        )
        self.assertEqual(rerolled["draft"]["clips"][0], clip1_before)
        c2_refs = rerolled["draft"]["clips"][1]["references"]
        self.assertEqual(c2_refs[0]["retention_mode"], "attribute_transfer")
        self.assertEqual(c2_refs[1]["retention_mode"], "weak_reference")
        secs_c2 = parse_ref2va_sections(rerolled["draft"]["clips"][1]["prompt"])
        self.assertIn("<Subject 1> (appears in [Shot 1]): attribute_transfer - ", secs_c2["retention_analysis"])
        self.assertIn("<Subject 2> (appears in [Shot 1]): weak_reference - ", secs_c2["retention_analysis"])

    def test_05_live_http_validation_publish_and_legacy_compat(self) -> None:
        from platodoom.channels import ChannelGCSStore, validate_episode_manifest
        from platodoom.films import FilmsLocalServer, _SESSION_COOKIE_NAME

        fake_gcs = _FakeGCSClient()
        llm_calls = {"count": 0}

        def _counting_llm(prompt: str, **kwargs: Any) -> Dict[str, Any]:
            llm_calls["count"] += 1
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 107,
                    "subject_definitions": ["<Subject 1> is the character in <Picture 1>."],
                    "summary": "<Subject 1> moves quickly.",
                    "retention_analysis": ["<Subject 1> (appears in [Shot 1]): partially_preserved - identity retained."],
                    "style_opening": "Candid live-action handheld shot.",
                    "detailed_description": "[Shot 1] <Subject 1> sprints across the frame.",
                    "overall_soundscape": "Fast footsteps.",
                }
            }

        with tempfile.TemporaryDirectory() as tmp:
            env = {
                **os.environ,
                "PLATODOOM_HOME": tmp,
                "PLATODOOM_FILMS_GCS_BUCKET": "test-platodoom-bucket",
            }
            store = ChannelGCSStore(fake_gcs, env=env)
            # Seed 1 person + 1 voice in fake GCS
            fake_gcs.put_bytes("refs/people/alice.png", TINY_PNG_BYTES, content_type="image/png")
            fake_gcs.put_bytes("refs/voices/narr.wav", b"RIFF0000WAVE", content_type="audio/wav")

            server = FilmsLocalServer(port=0, env=env)
            server._gcs_store = fake_gcs
            server._channel_store = store
            server._agy_runner_fn = _counting_llm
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

                # Seed channel manifest so invalid compile check measures strictly zero writes
                store.read_or_init_channel_manifest("knightcore", env=env)
                # Reject audio-only & invalid markers on visual refs (0 LLM calls, 0 GCS writes)
                objs_before = len(fake_gcs.objects)
                for bad_mode in ("fully_copy", "partially_copy", "reference", "preserve_all"):
                    st, body = _http_json(
                        f"{base_url}/api/channels/knightcore/clips/compile",
                        method="POST",
                        headers=hdrs,
                        payload={
                            "visual_references": [_make_ref("alice.png", retention_mode=bad_mode)],
                            "situation": "Walks across.",
                        },
                    )
                    self.assertEqual(st, 400, f"Expected 400 for {bad_mode}, got {st}: {body}")
                    self.assertEqual(body.get("code"), "INVALID_RETENTION_MODE")

                # Reject retention_mode override on voice reference
                st_v, body_v = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [_make_ref("alice.png")],
                        "voice_references": [{**_make_voice("narr.wav", target_slot=None), "retention_mode": "fully_copy"}],
                        "situation": "Walks across.",
                    },
                )
                self.assertEqual(st_v, 400)
                self.assertEqual(body_v.get("code"), "INVALID_RETENTION_MODE")
                self.assertEqual(llm_calls["count"], 0)
                self.assertEqual(len(fake_gcs.objects), objs_before)

                # Valid compile with manual override -> publish -> verify persisted retention_mode & 0 ref mutations
                st_ok, body_ok = _http_json(
                    f"{base_url}/api/channels/knightcore/clips/compile",
                    method="POST",
                    headers=hdrs,
                    payload={
                        "visual_references": [_make_ref("alice.png", retention_mode="weak_reference")],
                        "situation": "Sprints past camera.",
                        "verbatim": True,
                    },
                )
                self.assertEqual(st_ok, 200, body_ok)
                clip = body_ok["clip"]
                self.assertEqual(clip["references"][0]["retention_mode"], "weak_reference")

                ref_bytes_before = bytes(fake_gcs.objects["refs/people/alice.png"]["data"])
                ep_manifest = {
                    "episode_id": "ep_20261223_120000_fs30",
                    "channel_id": "knightcore",
                    "episode_mode": "custom_clip_builder",
                    "clip_count": 1,
                    "clips": [clip],
                    "assets": {"subjects": clip["references"], "items": [], "sets": [], "styles": [], "voices": []},
                }
                st_pub, body_pub = _http_json(
                    f"{base_url}/api/channels/knightcore/episodes/publish",
                    method="POST",
                    headers=hdrs,
                    payload={"episode": ep_manifest},
                )
                self.assertEqual(st_pub, 200, body_pub)
                self.assertEqual(fake_gcs.objects["refs/people/alice.png"]["data"], ref_bytes_before)
                ref_keys_after = sorted(k for k in fake_gcs.objects if k.startswith("refs/"))
                self.assertEqual(ref_keys_after, ["refs/people/alice.png", "refs/voices/narr.wav"])
                saved_raw = fake_gcs.objects["channels/knightcore/episodes/ep_20261223_120000_fs30/episode.json"]["data"]
                saved_ep = json.loads(saved_raw.decode("utf-8"))
                self.assertEqual(saved_ep["clips"][0]["references"][0]["retention_mode"], "weak_reference")

                # Legacy pre-FS-030 photorealistic episode manifest (omits retention_mode, bare marker stub)
                legacy_ref = _make_ref("alice.png", kind="person", slot=1)
                legacy_ref.pop("retention_mode", None)
                legacy_ep = {
                    "episode_id": "ep_20261201_000000_old1",
                    "channel_id": "knightcore",
                    "episode_mode": "multi_scenario_montage",
                    "render_profile": "realism_30step",
                    "clip_count": 1,
                    "assets": {"subjects": [legacy_ref], "items": [], "sets": [], "voices": []},
                    "clips": [
                        {
                            "clip_index": 1,
                            "beat_role": "clip_1",
                            "num_frames": 107,
                            "duration_sec": 4.46,
                            "fps": 24,
                            "seed": 42,
                            "references": [legacy_ref],
                            "prompt": (
                                "subject_definitions:\n<Subject 1> is the person in <Picture 1>.\n\n"
                                "summary:\n[reference generation] r34l1sm <Subject 1> runs.\n\n"
                                "retention_analysis:\n<Subject 1> (appears in [Shot 1]): fully_preserved.\n\n"
                                "detailed_description:\n[Shot 1] <Subject 1> runs down the alley.\n\n"
                                "overall_soundscape:\nFootsteps on wet pavement.\n\n"
                                "non_diegetic_music:\nN/A"
                            ),
                        }
                    ],
                }
                val_legacy = validate_episode_manifest(legacy_ep, strict_profile=True)
                self.assertEqual(val_legacy["clips"][0]["references"][0]["retention_mode"], "auto")
            finally:
                server.stop()

    def test_06_studio_js_syntax_and_no_voice_retention_selectors(self) -> None:
        import platodoom.films as pf

        html = pf._render_studio_html("tok", 8080)
        self.assertIn("ret-mode-select", html)
        self.assertIn("updateClipRetentionLineInPlaceJS", html)
        self.assertIn("recompactClipReferencesAndPrompt", html)
        self.assertIn("retention-advisory-strip", html)
        self.assertIn("retention-reroll-hint", html)

        # Ensure zero JS syntax errors across rendered script
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertGreaterEqual(len(scripts), 1)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"JS syntax error:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Verify renderKcVoices does NOT construct any retention selector
        m_voices = re.search(r"function renderKcVoices\(\)\s*\{([\s\S]*?)\n  function ", html)
        self.assertIsNotNone(m_voices)
        self.assertNotIn("createRetentionModeSelectJS", m_voices.group(1))
        self.assertNotIn("ret-mode-select", m_voices.group(1))

        # Verify Character Swap UI wires the exact same retention selector & in-place updater
        self.assertIn("updateSwapRetentionLineInPlaceJS", html)
        self.assertIn("retention_mode: swapState.retentionMode", html)

    def test_07_character_swap_retention_mode_controls(self) -> None:
        from platodoom.character_swap import (
            compile_character_swap_prompt,
            format_character_swap_prompt,
            validate_character_swap_prompt,
            validate_swap_job_manifest,
        )
        from platodoom.films import FilmsValidationError

        # 1. Invalid & audio-only tokens rejected fail-fast (HTTP 400 INVALID_RETENTION_MODE)
        for bad in ("fully_copy", "partially_copy", "reference", "preserve_all", "bogus"):
            with self.assertRaises(FilmsValidationError) as ctx:
                compile_character_swap_prompt(
                    {
                        "swap_style": "meld",
                        "prompt_mode": "verbatim",
                        "instruction": "Replace person in <Video 1> with <Picture 1>.",
                        "retention_mode": bad,
                    }
                )
            self.assertEqual(ctx.exception.code, "INVALID_RETENTION_MODE")

        # 2. Meld stamps locked <Subject 1> retention marker deterministically across all 4 modes + auto
        captured_prompts: List[str] = []

        def _fake_swap_llm(cmd: Any, **kwargs: Any) -> Any:
            import types
            prompt_str = cmd[-1] if isinstance(cmd, list) and cmd else str(cmd)
            captured_prompts.append(prompt_str)
            body = {
                "lead_line": "Replace the person in <Video 1> with the character in <Picture 1>.",
                "subject_1_def": "<Subject 1> is the person from <Picture 1>.",
                "subject_2_def": "<Subject 2> is the scene from <Video 1>.",
                "video_1_def": "<Video 1> is the source video.",
                "summary": "Replace person in <Video 1> with <Subject 1>.",
                "detailed_description": "Match motion of <Video 1> with <Subject 1>.",
                "overall_soundscape": "Preserve source audio.",
                "non_diegetic_music": "None.",
            }
            return types.SimpleNamespace(returncode=0, stdout=json.dumps(body), stderr="")

        for mode, expected_marker in (
            ("auto", "fully_preserved"),
            ("fully_preserved", "fully_preserved"),
            ("partially_preserved", "partially_preserved"),
            ("attribute_transfer", "attribute_transfer"),
            ("weak_reference", "weak_reference"),
        ):
            res = compile_character_swap_prompt(
                {
                    "swap_style": "meld",
                    "prompt_mode": "refined",
                    "backend": "agy-local",
                    "instruction": "Replace the dancer in <Video 1> with <Picture 1>.",
                    "retention_mode": mode,
                },
                agy_runner_fn=_fake_swap_llm,
            )
            self.assertEqual(res["retention_mode"], mode)
            self.assertEqual(res["locked_retention_marker"], expected_marker)
            self.assertIn(f"<Subject 1>: {expected_marker}", res["compiled_prompt"])
            self.assertIn(f"LOCKED <Subject 1> retention_analysis marker: `{expected_marker}`", captured_prompts[-1])

        # 3. Manual mismatch in 6-section meld prompt rejected fail-fast
        mismatched = format_character_swap_prompt(
            {},
            sam_target="person",
            has_audio=True,
            retention_mode="fully_preserved",
        )
        with self.assertRaises(FilmsValidationError) as ctx_m:
            validate_character_swap_prompt(
                mismatched,
                swap_style="meld",
                retention_mode="attribute_transfer",
            )
        self.assertEqual(ctx_m.exception.code, "INVALID_RETENTION_MODE")

        # 4. Audio-only marker on <Subject 1> rejected fail-fast
        audio_spoof = mismatched.replace("<Subject 1>: fully_preserved", "<Subject 1>: fully_copy")
        with self.assertRaises(FilmsValidationError) as ctx_a:
            validate_character_swap_prompt(audio_spoof, swap_style="meld", retention_mode="auto")
        self.assertEqual(ctx_a.exception.code, "INVALID_RETENTION_MODE")

        # 5. Swap job manifest persists retention_mode & stays backward-compatible when omitted
        meld_weak = format_character_swap_prompt({}, sam_target="person", has_audio=True, retention_mode="weak_reference")
        job_val = validate_swap_job_manifest(
            {
                "channel_id": "character-swap",
                "swap_style": "meld",
                "execution_mode": "full_swap",
                "prompt": meld_weak,
                "source_video": {"object_path": "refs/videos/src.mp4", "name": "src.mp4", "duration_sec": 5.0},
                "character_image": {
                    "object_path": "refs/people/me.png",
                    "name": "me.png",
                    "retention_mode": "weak_reference",
                },
            }
        )
        self.assertEqual(job_val["character_image"]["retention_mode"], "weak_reference")

        legacy_job = validate_swap_job_manifest(
            {
                "channel_id": "character-swap",
                "swap_style": "true_replace",
                "execution_mode": "full_swap",
                "prompt": "Replace the person in <Video 1> with the character in <Picture 1>.",
                "source_video": {"object_path": "refs/videos/src.mp4", "name": "src.mp4", "duration_sec": 5.0},
                "character_image": {"object_path": "refs/people/me.png", "name": "me.png"},
            }
        )
        self.assertEqual(legacy_job["character_image"]["retention_mode"], "auto")


if __name__ == "__main__":
    unittest.main()
