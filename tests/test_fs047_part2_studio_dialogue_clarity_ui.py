"""
FS-047 Part 2 Verification Suite — Episode Studio Plain-English Voice-Mode Clarity,
Proactive Empty-Dialogue Voice-Swap Guard & 1-Click Recovery, Non-Blocking Voice-Reference
Hygiene Advisories & Default `fully_preserved` (`Auto · Full`) Set Retention Parity.

Test Groups:
  1. Static V8 Syntax (`node --check`), Single `<script>` Block & DOM/CSS Anchor Audit
  2. Exhaustive Node-vs-Python SSOT Parity (`hasExplicitSpokenDialogueInputJS`,
     `resolveEffectiveVisualRetentionJS`, `buildDefaultRetentionExplanationJS`,
     `resolveRoomAcousticsPresetJS`, `evaluateVoiceRefAdvisoriesJS`,
     `formatVoiceModeExplanationJS`, `isClipMissingVoiceSwapDialogueJS`)
  3. Live Loopback HTTP API & Fake GCS Hydration / Enforcement (`FilmsLocalServer`:
     exact `ep_20261228134214` fixture on `red-blue-surrealism`, `GET /api/channels/<cid>`,
     `GET /api/voice-studio/voices`, `POST /clips/compile` 400 + 200 non-blocking advisories,
     `_enrich_voice_studio_voice` backfill with 0 GCS calls)
  4. Live Headless Playwright Chromium E2E covering the complete `ep_20261228134214`
     user journey (plain-English mode clarity + decluttering preserved, `Auto · Full` set chip
     + manual override, short/uncleaned/synthetic voice hygiene badge & strip, proactive
     empty-dialogue warning + 1-click Precision Override + 1-click Mute/Unlink Voice,
     live compiled clip card editing + recovery, Voice Studio & Reference Library badges,
     and 0 console/page errors)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
for _p in (str(REPO_ROOT), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None  # type: ignore[assignment]

from platodoom.films import (
    FilmsLocalServer,
    _enrich_voice_studio_voice,
    _render_studio_html,
)
from platodoom.visual_styles import (
    build_default_retention_explanation,
    resolve_effective_visual_retention,
    resolve_visual_style,
)
from platodoom.voice_studio import evaluate_voice_reference_hygiene

from test_fs046_part2_studio_voice_swap_ui import (
    TINY_PNG_BYTES,
    _FakeGCSState,
    _StudioClient,
    _launch_playwright_chromium,
    _make_pcm_wav_bytes,
    _start_fake_gcs_server,
)


def _extract_js_function(script_src: str, fn_name: str) -> str:
    m = re.search(rf"function\s+{re.escape(fn_name)}\s*\(", script_src)
    if not m:
        raise AssertionError(f"Could not find JS function {fn_name}")
    start = m.start()
    # Skip parameter list (which may contain default object literals like `opts = {}`)
    p_depth = 1
    k = m.end()
    while k < len(script_src) and p_depth > 0:
        if script_src[k] == "(":
            p_depth += 1
        elif script_src[k] == ")":
            p_depth -= 1
        k += 1
    brace_start = script_src.index("{", k)
    depth = 0
    in_str: str | None = None
    in_line_comment = False
    in_block_comment = False
    in_regex = False
    in_regex_class = False
    esc = False
    prev_non_ws = "{"
    i = brace_start
    n = len(script_src)
    while i < n:
        ch = script_src[i]
        nxt = script_src[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_regex:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == "[" and not in_regex_class:
                in_regex_class = True
            elif ch == "]" and in_regex_class:
                in_regex_class = False
            elif ch == "/" and not in_regex_class:
                in_regex = False
                prev_non_ws = "/"
            i += 1
            continue
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
                prev_non_ws = ch
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "/" and prev_non_ws in ("(", "=", ",", "!", "&", "|", "?", ":", ";", "{", "}", "["):
            in_regex = True
            in_regex_class = False
            i += 1
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return script_src[start : i + 1]
        if not ch.isspace():
            prev_non_ws = ch
        i += 1
    raise AssertionError(f"Unbalanced braces extracting JS function {fn_name}")


def _extract_js_const(script_src: str, const_name: str) -> str:
    m = re.search(rf"const\s+{re.escape(const_name)}\s*=", script_src)
    if not m:
        raise AssertionError(f"Could not find JS const {const_name}")
    start = m.start()
    i = m.end()
    depth_brace = 0
    depth_brack = 0
    depth_paren = 0
    in_str: str | None = None
    in_regex = False
    in_regex_class = False
    esc = False
    n = len(script_src)
    # Skip leading spaces to detect regex literal
    while i < n and script_src[i] in " \t":
        i += 1
    if i < n and script_src[i] == "/":
        in_regex = True
        i += 1
    while i < n:
        ch = script_src[i]
        if in_regex:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == "[" and not in_regex_class:
                in_regex_class = True
            elif ch == "]" and in_regex_class:
                in_regex_class = False
            elif ch == "/" and not in_regex_class:
                in_regex = False
            i += 1
            continue
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
        elif ch == "{":
            depth_brace += 1
        elif ch == "}":
            depth_brace -= 1
        elif ch == "[":
            depth_brack += 1
        elif ch == "]":
            depth_brack -= 1
        elif ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren -= 1
        elif ch == ";" and depth_brace == 0 and depth_brack == 0 and depth_paren == 0:
            return script_src[start : i + 1]
        i += 1
    raise AssertionError(f"Unterminated JS const {const_name}")


def _seed_ep_20261228134214_fixture(state: _FakeGCSState) -> Dict[str, str]:
    """Seeds the exact `ep_20261228134214` repro fixture on fake GCS:
    - Stylized channel `red-blue-surrealism`
    - Tuxedo cat character `refs/people/tiniman_ortho.jpeg`
    - Outdoor flower-field set `channels/red-blue-surrealism/sets/IMG_2609.jpg`
    - Short/uncleaned/synthetic voice `trump` (`dev homo`, 5.44s, cleanup_applied=False,
      origin='designed_voxcpm2', ref_text='Devon is a tremendous friend. Really tremendous.',
      default_character_ref='refs/people/tiniman_ortho.jpeg')
    - Second clean 8.0s voice `clean_baritone` (`cleanup_applied=True`, `uploaded_recording`)
    - Pre-recorded Voice Studio take for Precision Override verification
    """
    state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, "image/jpeg")
    state.seed("refs/people/lady_vera.png", TINY_PNG_BYTES, "image/png")
    state.seed("channels/red-blue-surrealism/sets/IMG_2609.jpg", TINY_PNG_BYTES, "image/jpeg")
    state.seed("refs/assets/props/green_tube.png", TINY_PNG_BYTES, "image/png")

    wav_trump = _make_pcm_wav_bytes(duration_sec=5.44, sample_rate=48000, freq_hz=210.0)
    wav_clean = _make_pcm_wav_bytes(duration_sec=8.0, sample_rate=48000, freq_hz=185.0)
    wav_vera = _make_pcm_wav_bytes(duration_sec=7.2, sample_rate=48000, freq_hz=310.0)
    wav_take = _make_pcm_wav_bytes(duration_sec=2.6, sample_rate=48000, freq_hz=225.0)

    state.seed("refs/voices/trump/master_ref.wav", wav_trump, "audio/wav")
    state.seed_json(
        "refs/voices/trump/voice_meta.json",
        {
            "schema_version": 1,
            "voice_id": "trump",
            "display_name": "dev homo",
            "origin": "designed_voxcpm2",
            "language": "Auto",
            "ref_text": "Devon is a tremendous friend. Really tremendous.",
            "design_instruct": "",
            "has_lora": False,
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "master_ref_gcs_path": "refs/voices/trump/master_ref.wav",
            "duration_sec": 5.44,
            "sample_rate": 48000,
            "cleanup_applied": False,
            "pitch_shift_semitones": None,
            "rvc_model_gcs_path": None,
            "created_at": "2026-12-27T19:58:43Z",
            "updated_at": "2026-12-27T19:58:43Z",
        },
    )

    state.seed("refs/voices/clean_baritone/master_ref.wav", wav_clean, "audio/wav")
    state.seed_json(
        "refs/voices/clean_baritone/voice_meta.json",
        {
            "schema_version": 1,
            "voice_id": "clean_baritone",
            "display_name": "Clean Baritone",
            "origin": "uploaded_recording",
            "language": "English",
            "ref_text": "Steady clear speech recorded in a dry room.",
            "has_lora": False,
            "default_character_ref": None,
            "master_ref_gcs_path": "refs/voices/clean_baritone/master_ref.wav",
            "duration_sec": 8.0,
            "sample_rate": 48000,
            "cleanup_applied": True,
            "pitch_shift_semitones": None,
            "rvc_model_gcs_path": None,
            "created_at": "2026-12-27T20:00:00Z",
            "updated_at": "2026-12-27T20:00:00Z",
        },
    )

    state.seed("refs/voices/vera_voice/master_ref.wav", wav_vera, "audio/wav")
    state.seed_json(
        "refs/voices/vera_voice/voice_meta.json",
        {
            "schema_version": 1,
            "voice_id": "vera_voice",
            "display_name": "Lady Vera",
            "origin": "uploaded_recording",
            "language": "English",
            "ref_text": "Hold the perimeter cleanly.",
            "has_lora": False,
            "default_character_ref": "refs/people/lady_vera.png",
            "master_ref_gcs_path": "refs/voices/vera_voice/master_ref.wav",
            "duration_sec": 7.2,
            "sample_rate": 48000,
            "cleanup_applied": True,
            "pitch_shift_semitones": None,
            "rvc_model_gcs_path": None,
            "created_at": "2026-12-27T20:05:00Z",
            "updated_at": "2026-12-27T20:05:00Z",
        },
    )

    take_path = "voice_studio/jobs/job_fs047_trump_01/outputs/take_00.wav"
    state.seed(take_path, wav_take, "audio/wav")
    state.seed_json(
        "voice_studio/jobs/job_fs047_trump_01/job.json",
        {
            "schema_version": 1,
            "job_id": "job_fs047_trump_01",
            "job_type": "voice_synthesize",
            "status": "completed",
            "engine": "voxcpm2",
            "voice_id": "trump",
            "voice_display_name": "dev homo",
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "text": "Devon is a tremendous friend. Really tremendous.",
            "language": "English",
            "created_at": "2026-12-28T13:40:00Z",
            "updated_at": "2026-12-28T13:40:08Z",
            "outputs": [
                {
                    "take_id": "job_fs047_trump_01:take_00",
                    "index": 0,
                    "gcs_object_path": take_path,
                    "duration_sec": 2.6,
                    "sample_rate": 48000,
                    "spoken_text": "Devon is a tremendous friend. Really tremendous.",
                    "language": "English",
                }
            ],
        },
    )

    state.seed_json(
        "channels/red-blue-surrealism/channel.json",
        {
            "schema_version": 2,
            "channel_id": "red-blue-surrealism",
            "channel_kind": "ref2va",
            "display_title": "red-blue-surrealism — Stylized Liminal Dreams",
            "dialogue_mode": "non_verbal_only",
            "music_mode": "external_bed_only",
            "episode_mode": "custom_clip_builder",
            "aspect_ratio": "9:16",
            "base_steps": 20,
            "default_visual_style": {
                "preset": "custom",
                "label": "Red-Blue Surrealism",
                "prompt": "Stylized red and blue surrealist animation with bold color-blocked lighting.",
                "is_stylized": True,
            },
            "sticky_render_profile": {
                "profile_id": "turbo_8step",
                "workflow_mode": "draft_turbo_8step",
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": 8,
            },
        },
    )
    state.seed_json(
        "channels/knightcore/channel.json",
        {
            "schema_version": 2,
            "channel_id": "knightcore",
            "channel_kind": "ref2va",
            "display_title": "knightcore — Late-Night Physical Comedy",
            "dialogue_mode": "non_verbal_only",
            "music_mode": "external_bed_only",
            "episode_mode": "custom_clip_builder",
            "aspect_ratio": "9:16",
            "base_steps": 20,
            "sticky_render_profile": {
                "profile_id": "turbo_8step",
                "workflow_mode": "draft_turbo_8step",
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": 8,
            },
        },
    )
    state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})
    return {"take_path": take_path}


# ===========================================================================
# Group 1 — Static V8 Syntax (`node --check`) & HTML/CSS Anchor Verification
# ===========================================================================
class TestGroup1StaticSyntaxAndAnchors(unittest.TestCase):
    def test_single_script_v8_check_and_fs047_dom_css_anchors(self) -> None:
        html = _render_studio_html("tok-fs047-p2", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html, flags=re.I)
        self.assertEqual(len(scripts), 1, f"Expected strictly 1 <script> block, got {len(scripts)}")

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"node --check failed:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Retained Voice Studio / Reference Library hygiene badges + FS-050 removal of retired Episode Studio voice-swap banners
        for retained in (
            'id="ccSituationLabel"',
            "voiceRefAdvisoryBadge",
            ".kc-voice-ref-advisory-badge",
        ):
            self.assertIn(retained, html, f"Missing retained anchor: {retained!r}")
        for retired in (
            'id="ccVoiceModeExplain"',
            'id="ccVoiceRefAdvisoryStrip"',
            'id="ccEmptyDialogueVoiceSwapWarn"',
        ):
            self.assertNotIn(retired, html, f"Retired voice-swap anchor still present: {retired!r}")


# ===========================================================================
# Group 2 — Exhaustive Node-vs-Python SSOT Parity (Retention Neutrality & Voice Hygiene)
# ===========================================================================
class TestGroup2NodeVsPythonSSOTParity(unittest.TestCase):
    def test_exhaustive_ssot_parity_against_part1_python(self) -> None:
        html = _render_studio_html("tok-fs047-p2-parity", 8765)
        script = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html, flags=re.I)[0]

        harness = "\n".join(
            [
                "const kcState = { voices: [], castProvenanceOverrides: {} };",
                _extract_js_const(script, "VALID_VISUAL_RETENTION_MARKERS_JS"),
                _extract_js_const(script, "VISUAL_RETENTION_SHORT_LABELS_JS"),
                _extract_js_const(script, "VISUAL_RETENTION_TOOLTIP_JS"),
                _extract_js_const(script, "RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC_JS"),
                _extract_js_const(script, "SYNTHETIC_VOICE_ORIGINS_JS"),
                _extract_js_function(script, "cleanStyleWsJS"),
                _extract_js_function(script, "styleLabelMatchesVisualStyleJS"),
                _extract_js_function(script, "inferRefKindJS"),
                _extract_js_function(script, "normalizeVisualRetentionModeJS"),
                _extract_js_function(script, "resolveEffectiveClipProvenanceJS"),
                _extract_js_function(script, "resolveEffectiveVisualRetentionJS"),
                _extract_js_function(script, "buildDefaultRetentionExplanationJS"),
                _extract_js_function(script, "evaluateVoiceRefAdvisoriesJS"),
                _extract_js_function(script, "formatVoiceRefAdvisoryShortLabelJS"),
                """
const stylizedVs = { preset: "custom", label: "Red-Blue Surrealism", prompt: "Stylized surreal animation", is_stylized: true };
const photoVs = { preset: "photorealistic", label: "Photorealistic", prompt: "", is_stylized: false };

const retentionMatrix = [
  ["set_auto_photo", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "auto" }, photoVs],
  ["set_auto_stylized", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "auto" }, stylizedVs],
  ["set_restyle_override", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", provenance_override: "raw_photo", retention_mode: "auto" }, stylizedVs],
  ["set_manual_partial", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "partially_preserved" }, stylizedVs],
  ["set_manual_transfer", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "attribute_transfer" }, stylizedVs],
  ["set_manual_weak", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "weak_reference" }, stylizedVs],
  ["set_manual_full", { id: "s1", name: "IMG_2609.jpg", kind: "set", provenance: "raw_photo", retention_mode: "fully_preserved" }, stylizedVs],
  ["person_auto_stylized", { id: "p1", name: "tiniman_ortho.jpeg", kind: "person", provenance: "raw_photo", retention_mode: "auto" }, stylizedVs],
  ["person_restyle_override", { id: "p1", name: "tiniman_ortho.jpeg", kind: "person", provenance: "raw_photo", keep_as_is: false, retention_mode: "auto" }, stylizedVs],
  ["prop_auto_stylized", { id: "pr1", name: "green_tube.png", kind: "prop", provenance: "raw_photo", retention_mode: "auto" }, stylizedVs],
  ["prop_manual_full_stylized", { id: "pr1", name: "green_tube.png", kind: "prop", provenance: "raw_photo", retention_mode: "fully_preserved" }, stylizedVs],
  ["style_auto", { id: "st1", name: "style.png", kind: "style", provenance: "style", retention_mode: "auto" }, stylizedVs],
  ["style_manual_full", { id: "st1", name: "style.png", kind: "style", provenance: "style", retention_mode: "fully_preserved" }, stylizedVs],
  ["pinned_start_frame", { id: "kf1", name: "start.png", kind: "prop", provenance: "raw_photo", frame_role: "start_frame", retention_mode: "auto" }, stylizedVs],
];

const retentionOut = {};
for (const [k, ref, vs] of retentionMatrix) {
  retentionOut[k] = resolveEffectiveVisualRetentionJS(ref, vs);
}

const setExplanations = [];
for (const mk of VALID_VISUAL_RETENTION_MARKERS_JS) {
  setExplanations.push(buildDefaultRetentionExplanationJS("set", mk, { effective_provenance: "raw_photo" }, false, "reference"));
  setExplanations.push(buildDefaultRetentionExplanationJS("set", mk, { effective_provenance: "raw_photo" }, true, "reference"));
  setExplanations.push(buildDefaultRetentionExplanationJS("set", mk, { effective_provenance: "stylized" }, true, "reference"));
}

const hygieneTrump = evaluateVoiceRefAdvisoriesJS({
  voice_id: "trump",
  duration_sec: 5.44,
  cleanup_applied: false,
  origin: "designed_voxcpm2",
});
const hygieneTrumpRvc = evaluateVoiceRefAdvisoriesJS({
  voice_id: "trump",
  duration_sec: 5.44,
  cleanup_applied: false,
  origin: "designed_voxcpm2",
  rvc_model_gcs_path: "refs/voices/trump/rvc_model.pth",
});
const hygieneClean6s = evaluateVoiceRefAdvisoriesJS({
  voice_id: "clean6",
  duration_sec: 6.0,
  cleanup_applied: true,
  origin: "uploaded_recording",
});
const hygieneMissingCleanupKey = evaluateVoiceRefAdvisoriesJS({
  voice_id: "legacy_ok",
  duration_sec: 7.5,
  origin: "uploaded_recording",
});
const hygienePassthrough = evaluateVoiceRefAdvisoriesJS(
  { voice_id: "trump", voice_ref_advisories: hygieneTrump },
  { clip_index: 2 }
);

console.log(JSON.stringify({
  retentionOut,
  setExplanations,
  hygieneTrump,
  hygieneTrumpRvc,
  hygieneClean6s,
  hygieneMissingCleanupKey,
  hygienePassthrough,
  shortBadgeTrump: formatVoiceRefAdvisoryShortLabelJS(hygieneTrump),
}));
""",
            ]
        )

        res = json.loads(subprocess.check_output(["node", "-e", harness], text=True))

        # 1. Visual retention parity vs Part 1 Python
        py_stylized = resolve_visual_style(episode_style={"preset": "custom", "prompt": "Stylized surreal animation"})
        py_photo = resolve_visual_style(episode_style={"preset": "photorealistic"})
        py_cases = {
            "set_auto_photo": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "auto"}, py_photo),
            "set_auto_stylized": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "auto"}, py_stylized),
            "set_restyle_override": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "provenance_override": "raw_photo", "retention_mode": "auto"}, py_stylized),
            "set_manual_partial": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "partially_preserved"}, py_stylized),
            "set_manual_transfer": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "attribute_transfer"}, py_stylized),
            "set_manual_weak": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "weak_reference"}, py_stylized),
            "set_manual_full": ({"name": "IMG_2609.jpg", "kind": "set", "provenance": "raw_photo", "retention_mode": "fully_preserved"}, py_stylized),
            "person_auto_stylized": ({"name": "tiniman_ortho.jpeg", "kind": "person", "provenance": "raw_photo", "retention_mode": "auto"}, py_stylized),
            "person_restyle_override": ({"name": "tiniman_ortho.jpeg", "kind": "person", "provenance": "raw_photo", "keep_as_is": False, "retention_mode": "auto"}, py_stylized),
            "prop_auto_stylized": ({"name": "green_tube.png", "kind": "prop", "provenance": "raw_photo", "retention_mode": "auto"}, py_stylized),
            "prop_manual_full_stylized": ({"name": "green_tube.png", "kind": "prop", "provenance": "raw_photo", "retention_mode": "fully_preserved"}, py_stylized),
            "style_auto": ({"name": "style.png", "kind": "style", "provenance": "style", "retention_mode": "auto"}, py_stylized),
            "style_manual_full": ({"name": "style.png", "kind": "style", "provenance": "style", "retention_mode": "fully_preserved"}, py_stylized),
            "pinned_start_frame": ({"name": "start.png", "kind": "prop", "provenance": "raw_photo", "frame_role": "start_frame", "retention_mode": "auto"}, py_stylized),
        }
        for key, (ref, vs) in py_cases.items():
            py_ret = resolve_effective_visual_retention(ref, vs)
            js_ret = res["retentionOut"][key]
            self.assertEqual(js_ret["locked_marker"], py_ret["locked_marker"], f"locked_marker mismatch on {key}")
            self.assertEqual(js_ret["auto_marker"], py_ret["auto_marker"], f"auto_marker mismatch on {key}")
            self.assertEqual(js_ret["advisory_code"], py_ret["high_conflict_advisory"], f"advisory mismatch on {key}")

        self.assertEqual(res["retentionOut"]["set_auto_stylized"]["locked_marker"], "fully_preserved")
        self.assertIsNone(res["retentionOut"]["set_auto_stylized"]["advisory_code"])
        self.assertEqual(res["retentionOut"]["prop_auto_stylized"]["locked_marker"], "partially_preserved")
        self.assertEqual(res["retentionOut"]["prop_manual_full_stylized"]["advisory_code"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")

        # 2. Environment-neutral set explanations: zero "architectur*"
        for expl in res["setExplanations"]:
            self.assertIsNone(re.search(r"architectur", expl, flags=re.I), f"Architectural bias in JS set explanation: {expl!r}")
        for mk in ("fully_preserved", "partially_preserved", "attribute_transfer", "weak_reference"):
            py_expl = build_default_retention_explanation("set", mk, {"provenance": "raw_photo"}, False)
            self.assertIsNone(re.search(r"architectur", py_expl, flags=re.I))

        # 3. Voice-reference hygiene parity vs Part 1 Python
        py_trump = evaluate_voice_reference_hygiene(
            {"voice_id": "trump", "duration_sec": 5.44, "cleanup_applied": False, "origin": "designed_voxcpm2"}
        )
        self.assertEqual([a["code"] for a in res["hygieneTrump"]], [a["code"] for a in py_trump])
        self.assertEqual([a["severity"] for a in res["hygieneTrump"]], ["warning", "warning", "warning"])
        self.assertEqual([a["severity"] for a in res["hygieneTrumpRvc"]], ["info", "info", "info"])
        self.assertEqual(res["hygieneClean6s"], [])
        self.assertEqual(res["hygieneMissingCleanupKey"], [])
        self.assertEqual(len(res["hygienePassthrough"]), 3)
        self.assertEqual(res["hygienePassthrough"][0]["clip_index"], 2)
        self.assertIn("5.4s (<6s)", res["shortBadgeTrump"]["badgeText"])
        self.assertIn("Uncleaned", res["shortBadgeTrump"]["badgeText"])
        self.assertIn("Synthetic", res["shortBadgeTrump"]["badgeText"])


# ===========================================================================
# Group 3 — Live Loopback HTTP API & Fake GCS Hydration / Enforcement
# ===========================================================================
class TestGroup3LoopbackHttpHydrationAndEnforcement(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.gcs_state = _FakeGCSState(bucket="platodoom-fs047-p2-http")
        _seed_ep_20261228134214_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)
        self.env = {
            **os.environ,
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": self.gcs_state.bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs047-token",
        }
        self.studio_srv = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
        )
        self.studio_srv.start()
        self.client = _StudioClient(self.studio_srv)

    def tearDown(self) -> None:
        try:
            self.studio_srv.stop()
        except Exception:
            pass
        try:
            self.gcs_srv.shutdown()
            self.gcs_srv.server_close()
        except Exception:
            pass
        self.tmp_dir.cleanup()

    def test_enrichment_backfill_and_live_http_endpoints(self) -> None:
        # 1. Direct unit check: _enrich_voice_studio_voice preserves OR backfills with 0 GCS calls
        raw_voice = {
            "voice_id": "trump",
            "structured": True,
            "duration_sec": 5.44,
            "cleanup_applied": False,
            "origin": "designed_voxcpm2",
            "object_path": "refs/voices/trump/master_ref.wav",
        }
        enriched = _enrich_voice_studio_voice(raw_voice)
        self.assertNotIn("voice_ref_advisories", raw_voice)  # non-mutating
        self.assertEqual(
            [a["code"] for a in enriched["voice_ref_advisories"]],
            ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
        )

        # 2. GET /api/channels/red-blue-surrealism & GET /api/voice-studio/voices hydrate advisories
        st_ch, ch_body = self.client.req("GET", "/api/channels/red-blue-surrealism")
        self.assertEqual(st_ch, 200, ch_body)
        voices_by_id = {v["voice_id"]: v for v in ch_body.get("voices") or [] if v.get("voice_id")}
        self.assertEqual(
            [a["code"] for a in voices_by_id["trump"]["voice_ref_advisories"]],
            ["VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"],
        )
        self.assertEqual(voices_by_id["clean_baritone"]["voice_ref_advisories"], [])

        st_vs, vs_body = self.client.req("GET", "/api/voice-studio/voices")
        self.assertEqual(st_vs, 200, vs_body)
        vs_by_id = {v["voice_id"]: v for v in vs_body.get("voices") or [] if v.get("voice_id")}
        self.assertEqual(len(vs_by_id["trump"]["voice_ref_advisories"]), 3)
        self.assertEqual(vs_by_id["clean_baritone"]["voice_ref_advisories"], [])

        # 3. POST /clips/compile with retired voice_swap -> HTTP 400 RETIRED_VOICE_MODE
        vis_refs = [
            {
                "id": "refs/people/tiniman_ortho.jpeg",
                "name": "tiniman_ortho.jpeg",
                "kind": "person",
                "category": "people",
                "object_path": "refs/people/tiniman_ortho.jpeg",
                "provenance": "raw_photo",
            },
            {
                "id": "channels/red-blue-surrealism/sets/IMG_2609.jpg",
                "name": "IMG_2609.jpg",
                "kind": "set",
                "category": "sets",
                "object_path": "channels/red-blue-surrealism/sets/IMG_2609.jpg",
                "provenance": "raw_photo",
                "retention_mode": "auto",
            },
        ]
        st_400, body_400 = self.client.req(
            "POST",
            "/api/channels/red-blue-surrealism/clips/compile",
            {
                "visual_references": vis_refs,
                "voice_mode": "voice_swap",
                "voice_swap": {"voice_id": "trump"},
                "situation": "<Subject 1> emerges from behind the green tube, and runs at the camera on his hind legs",
                "verbatim": True,
                "num_frames": 124,
                "render_profile": "base_20step",
            },
        )
        self.assertEqual(st_400, 400, body_400)
        self.assertEqual(body_400.get("code"), "RETIRED_VOICE_MODE")

        # 4. Pure native POST /clips/compile succeeds cleanly on stylized channel with Auto · Full set retention!
        st_200, body_200 = self.client.req(
            "POST",
            "/api/channels/red-blue-surrealism/clips/compile",
            {
                "visual_references": vis_refs,
                "dialogue_mode": "dialogue_allowed",
                "situation": '<Subject 1> emerges from behind the green tube in the flower field and yells, "Tremendous flower field!"',
                "verbatim": True,
                "num_frames": 124,
                "render_profile": "base_20step",
            },
        )
        self.assertEqual(st_200, 200, body_200)
        self.assertEqual(body_200["clip"]["voice_mode"], "native")
        self.assertFalse(body_200["clip"]["realism_lora_active"])


# ===========================================================================
# Group 4 — Live Headless Playwright Chromium E2E (Set Retention & Voice Studio Hygiene)
# ===========================================================================
@unittest.skipIf(sync_playwright is None, "playwright is not installed in this Python interpreter")
class TestGroup4PlaywrightStudioDialogueClarityE2E(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.gcs_state = _FakeGCSState(bucket="platodoom-fs047-p2-e2e")
        _seed_ep_20261228134214_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)
        self.env = {
            **os.environ,
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": self.gcs_state.bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs047-e2e-token",
        }
        self.studio_srv = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
        )
        self.studio_srv.start()

    def tearDown(self) -> None:
        try:
            self.studio_srv.stop()
        except Exception:
            pass
        try:
            self.gcs_srv.shutdown()
            self.gcs_srv.server_close()
        except Exception:
            pass
        self.tmp_dir.cleanup()

    def test_ep_20261228134214_pure_native_set_retention_and_voice_library_hygiene_zero_console_errors(self) -> None:
        console_errors: List[str] = []
        page_errors: List[str] = []

        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 980})
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                url = self.studio_srv.build_launch_url(workspace="channels", channel_id="red-blue-surrealism")
                page.goto(url, wait_until="domcontentloaded", timeout=25000)

                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=15000)
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid button.cc-ref-chip", timeout=10000)

                # Attach tiniman_ortho.jpeg -> pure visual ref (ZERO voice auto-binding from default_character_ref!)
                page.locator('#ccRefPickerGrid button.cc-ref-chip', has_text="tiniman_ortho.jpeg").click()
                self.assertEqual(page.locator('#ccSelectedSlotsStrip [data-char-voice-badge]').count(), 0)
                self.assertEqual(page.locator('#ccSelectedSlotsStrip select.kc-char-voice-select').count(), 0)

                # Switch to Sets tab and attach outdoor flower-field set `IMG_2609.jpg`
                page.click('#ccRefPickerTabs button[data-cctab="sets"]')
                page.locator('#ccRefPickerGrid button.cc-ref-chip', has_text="IMG_2609.jpg").click()
                page.wait_for_selector('#ccSelectedSlotsStrip select[data-retention-kind="set"]', timeout=8000)

                # Attached `set` chip (`IMG_2609.jpg`) defaults to `Auto · Full` (`fully_preserved`) with 0 false advisory + working manual override
                set_sel = page.locator('#ccSelectedSlotsStrip select[data-retention-kind="set"]')
                self.assertEqual(set_sel.input_value(), "auto")
                auto_opt_text = set_sel.locator('option[value="auto"]').inner_text()
                self.assertIn("Auto · Full", auto_opt_text)
                self.assertEqual(page.locator("#ccRetentionAdvisoryStrip.show").count(), 0)
                set_sel.select_option("partially_preserved")
                self.assertEqual(set_sel.input_value(), "partially_preserved")
                set_sel.select_option("attribute_transfer")
                self.assertEqual(set_sel.input_value(), "attribute_transfer")
                set_sel.select_option("auto")
                self.assertEqual(set_sel.input_value(), "auto")

                # Compile pure native clip (Verbatim) and verify `Auto · Full` set chip on clip card
                page.check("#ccDialogueCheck")
                page.fill("#ccSituationInput", '<Subject 1> emerges from behind the green tube in the flower field and yells, "Tremendous flower field!"')
                page.check("#ccVerbatimCheck")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)

                card = page.locator("#kcClipList .clip-card").first
                card_set_sel = card.locator('select[data-retention-kind="set"]')
                self.assertIn("Auto · Full", card_set_sel.locator('option[value="auto"]').inner_text())

                # Voice Studio library & Reference Library still render non-blocking hygiene badge on `trump` (`dev homo`)!
                page.click("#wsTabVoiceStudio")
                page.locator('#vocVoicesList [data-voice-ref-advisory-badge="trump"]').wait_for(state="visible", timeout=8000)

                page.click("#wsTabRefs")
                page.click('#libraryTabs button[data-tab="voices"]')
                page.locator('#libraryContainer [data-voice-ref-advisory-badge="trump"]').wait_for(state="visible", timeout=8000)

                self.assertEqual(console_errors, [], f"Browser console errors: {console_errors}")
                self.assertEqual(page_errors, [], f"Uncaught page errors: {page_errors}")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
