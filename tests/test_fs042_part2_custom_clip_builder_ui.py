"""
Comprehensive Verification Suite for FS-042 Part 2 of 4:
  - Removal of Arbitrary 24-Clip & 1-Minute (1,440f) Chain Caps in `{Custom Clip Builder}` UI & HTTP API
  - Exact Choice A `39f`/`51m` Relay Continuation Grid Parity Between Python (`platodoom/channels.py`) & Embedded JS (`platodoom/films.py`)
  - IEEE-754 Round-Half-to-Even Parity Across All 16 Valid Frame Counts (`56..362`) + Optional `153f`/`255f` Extensions
  - Fail-Fast EC-03 Preservation (HTTP 400 on `overlap_frames=22`, non-`51m`, `> 362f`, invalid `clip_index`; JS Guard Error Without Silent Mutation)
  - 16 MiB Episode Manifest Payload Limit (`MAX_EPISODE_JSON_BODY_BYTES`) for `105+`-Clip Episodes (`> 256 KiB`, EC-10 & EC-12)
  - Live Headless Chromium Playwright E2E Verification Against Real Loopback `FilmsLocalServer` + Isolated Fake GCS Store (`0` JS Console/Page Errors)
"""

from __future__ import annotations

import http.cookiejar
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import unittest
import urllib.error
import urllib.request

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
_TESTS_DIR = str(_REPO_ROOT / "tests")
try:
    import tests as _tests_pkg
    if hasattr(_tests_pkg, "__path__") and _TESTS_DIR not in list(_tests_pkg.__path__):
        _tests_pkg.__path__.insert(0, _TESTS_DIR)
except Exception:
    pass

from platodoom.channels import (
    CANONICAL_CLIP_NUM_FRAMES,
    CHAIN_CONTINUATION_PRESETS,
    CONTINUATION_OVERLAP_AUDIO_TOKENS,
    CONTINUATION_OVERLAP_FRAMES,
    CONTINUATION_OVERLAP_VIDEO_TOKENS,
    CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES,
    VALID_CHAIN_EXTENSION_FRAMES,
    ChannelGCSStore,
    clip_duration_for_frames,
    default_middle_keyframe_sec,
    effective_clip_visible_duration_sec,
    effective_clip_visible_frames,
    effective_clip_window_duration_sec,
    resolve_clip_continuation,
)
from platodoom.films import (
    MAX_EPISODE_JSON_BODY_BYTES,
    MAX_JSON_BODY_BYTES,
    FilmsLocalServer,
    _SESSION_COOKIE_NAME,
    _render_studio_html,
)
from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES
from tests.test_fs030_visual_retention_controls import _http_json
from tests.test_fs034_studio_declutter_and_previews import (
    _FS034GCSState,
    _start_fs034_gcs_server,
)

try:
    from playwright.sync_api import sync_playwright  # type: ignore
except Exception:  # pragma: no cover - optional under bare system Python without Playwright
    sync_playwright = None


def _launch_playwright_chromium(pw: Any) -> Any:
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        cache_root = Path.home() / "Library" / "Caches" / "ms-playwright"
        if cache_root.is_dir():
            for pattern in (
                "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
                "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            ):
                for cand in sorted(cache_root.glob(pattern), reverse=True):
                    if cand.is_file() and os.access(cand, os.X_OK):
                        return pw.chromium.launch(headless=True, executable_path=str(cand))
        raise


def _bootstrap_films_session(server: FilmsLocalServer) -> Tuple[Dict[str, str], str]:
    """Bootstraps loopback session cookie + CSRF header from `server.launch_url` via real HTTP 302 cookie exchange."""
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    with opener.open(server.launch_url, timeout=10.0) as resp:
        html_body = resp.read().decode("utf-8", errors="replace")
    sid_val = ""
    for c in jar:
        if c.name == _SESSION_COOKIE_NAME:
            sid_val = c.value
            break
    assert sid_val, f"Missing {_SESSION_COOKIE_NAME} cookie after launch_url bootstrap"
    m_csrf = re.search(r'const CSRF_TOKEN = "([^"]+)"', html_body)
    csrf_tok = m_csrf.group(1) if m_csrf else server.csrf_token
    headers = {
        "Cookie": f"{_SESSION_COOKIE_NAME}={sid_val}",
        "X-Platodoom-CSRF": csrf_tok,
        "Origin": server.base_url,
    }
    return headers, html_body


def _make_valid_ref2va_prompt(
    *,
    chained: bool = False,
    shot_desc: Optional[str] = None,
    extra_padding: str = "",
) -> str:
    prefix = "[video continuation + reference generation]" if chained else "[reference generation]"
    desc = shot_desc or (
        "[Shot 1] Continuing smoothly out of the preceding latent tail, <Subject 1> strides across the wet neon plaza "
        "carrying a matte titanium briefcase under drifting rain mist."
        if chained
        else "[Shot 1] <Subject 1> strides across the wet neon plaza under steady rain with crisp reflections."
    )
    if extra_padding:
        desc = f"{desc} {extra_padding}"
    return "\n".join(
        [
            "subject_definitions:",
            "<Subject 1> is the armored knight from <Picture 1>.",
            "",
            "summary:",
            f"{prefix} r34l1sm <Subject 1> moves through the rain-slick plaza.",
            "",
            "retention_analysis:",
            "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face, armor finish, and silhouette intact.",
            "",
            "detailed_description:",
            desc,
            "",
            "overall_soundscape:",
            "Steady rain patter on asphalt, heavy armored footsteps, and distant city hum.",
            "",
            "non_diegetic_music:",
            "N/A",
        ]
    )


def _make_clip_dict(
    clip_index: int,
    *,
    num_frames: int = 362,
    chain_from_previous: bool = False,
    seed: int = 424242,
    continuation: Optional[Dict[str, Any]] = None,
    shot_desc: Optional[str] = None,
    extra_padding: str = "",
) -> Dict[str, Any]:
    ref_obj = {
        "picture_slot": 1,
        "id": "refs/people/sir_todd.png",
        "drive_file_id": "refs/people/sir_todd.png",
        "name": "sir_todd.png",
        "drive_name": "sir_todd.png",
        "label": "Sir Todd",
        "kind": "person",
        "category": "people",
        "frame_role": "reference",
        "retention_mode": "auto",
        "object_path": "refs/people/sir_todd.png",
        "gcs_uri": "gs://platodoom-films/refs/people/sir_todd.png",
        "drive_rel_path": "refs/people/sir_todd.png",
    }
    cont = (
        dict(continuation)
        if continuation is not None
        else resolve_clip_continuation(num_frames, chain_from_previous=chain_from_previous)
    )
    vis_dur = effective_clip_visible_duration_sec(
        num_frames,
        chain_from_previous=chain_from_previous,
        continuation=cont,
    )
    return {
        "clip_index": clip_index,
        "clip_id": f"clip_{clip_index:02d}",
        "num_frames": num_frames,
        "duration_sec": vis_dur,
        "chain_from_previous": chain_from_previous,
        "continuation": cont,
        "seed": seed,
        "dialogue_mode": "non_verbal_only",
        "music_mode": "external_bed_only",
        "references": [ref_obj],
        "voice_references": [],
        "prompt": _make_valid_ref2va_prompt(
            chained=chain_from_previous,
            shot_desc=shot_desc,
            extra_padding=extra_padding,
        ),
    }


def _build_large_mixed_episode_draft(clip_count: int = 105, *, pad_bytes_per_clip: int = 2600) -> Dict[str, Any]:
    """
    Builds a valid `clip_count`-clip Custom Clip Builder manifest mixing:
      - Clip 1: unchained 15s (362f)
      - Clips 2..15: continuous 14-clip chained run (15s = 306f ext each -> > 190s continuous!)
      - Clip 16: unchained 5s (124f)
      - Clips 17..30: continuous 14-clip chained run (10s = 204f ext + 5s = 102f ext)
      - Clips 31..clip_count: alternating unchained cuts and multi-clip chains (EC-10 + EC-12)
    With `pad_bytes_per_clip=2600`, a 105-clip manifest serializes to > 320 KiB (> 256 KiB MAX_JSON_BODY_BYTES).
    """
    pad_chunk = ("Rainwater glints across brushed steel pauldrons beneath flickering sodium lamps. " * 40)[:pad_bytes_per_clip]
    clips: List[Dict[str, Any]] = []
    cur_seed = 777001
    for idx in range(1, clip_count + 1):
        if idx == 1:
            chained = False
            nf = 362
        elif 2 <= idx <= 15:
            chained = True
            nf = 362
        elif idx == 16:
            chained = False
            nf = 124
            cur_seed = 777016
        elif 17 <= idx <= 30:
            chained = True
            nf = 243 if idx % 2 == 1 else 124
        else:
            if idx % 7 == 0:
                chained = False
                nf = 124
                cur_seed = 777000 + idx
            else:
                chained = True
                nf = (124, 243, 362)[idx % 3]
        clips.append(
            _make_clip_dict(
                idx,
                num_frames=nf,
                chain_from_previous=chained,
                seed=cur_seed,
                extra_padding=pad_chunk,
            )
        )
    return {
        "episode_id": f"ep_fs042_{clip_count}clips",
        "channel_id": "knightcore",
        "episode_mode": "custom_clip_builder",
        "title": f"FS-042 Unlimited {clip_count}-Clip Relay Stress Test",
        "creator": "FS042Tester",
        "description": "Mixed unchained + multi-chain unlimited episode stress test.",
        "dialogue_mode": "non_verbal_only",
        "music_mode": "external_bed_only",
        "watermark_enabled": False,
        "video_spec": {
            "aspect_ratio": "9:16",
            "width": 768,
            "height": 1344,
            "draft_width": 544,
            "draft_height": 960,
            "fps": 24,
        },
        "assets": {
            "subjects": [
                {
                    "id": "refs/people/sir_todd.png",
                    "name": "sir_todd.png",
                    "kind": "person",
                    "object_path": "refs/people/sir_todd.png",
                    "gcs_uri": "gs://platodoom-films/refs/people/sir_todd.png",
                }
            ],
            "items": [],
            "sets": [],
            "styles": [],
            "voices": [],
            "music": None,
        },
        "clips": clips,
        "clip_count": len(clips),
    }


def _seed_studio_gcs(state: _FS034GCSState) -> None:
    state.seed("refs/people/sir_todd.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/people/lady_vera.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/sets/neon_plaza.png", TINY_PNG_BYTES, "image/png")
    state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})


class TestFS042Part2StaticAndJsParity(unittest.TestCase):
    """Static HTML/CSS/V8 syntax audit + exhaustive Node-vs-Python math & guard parity."""

    def test_01_static_html_css_v8_syntax_and_zero_stale_caps(self) -> None:
        html = _render_studio_html("tok-fs042-p2", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1)
        js_src = scripts[0]

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(js_src)
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Studio JS syntax error:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Zero stale 24-clip / 60s / 1,440f / 22f UI strings or dead cap symbols
        banned = [
            "Max 24 Clips Reached",
            "/24 Clips",
            "1&ndash;24",
            "1–24",
            "KC_MAX_CHAIN_RUN_FRAMES",
            "kcComputeTrailingChainFrames",
            "kcComputeChainRunFramesIfEnabled",
            "Chain limit 60s",
            "22-frame latent tail",
            "overlap=22f",
            "1,440f",
            "allClipsHealthy",
            "Maximum 24 clips",
        ]
        for token in banned:
            self.assertNotIn(token, html, f"Stale FS-036/FS-038 cap token still present: {token!r}")

        # Required CSS containment & bounded scroll rules for 30-105+ clip responsiveness
        self.assertRegex(html, r"\.panel\s*\{[^}]*min-width:\s*0")
        self.assertRegex(html, r"\.arc-strip\s*\{[^}]*overflow-x:\s*auto[^}]*max-width:\s*100%")
        self.assertRegex(html, r"\.clip-list\s*\{[^}]*max-height:\s*min\(72vh,\s*860px\)[^}]*overflow-y:\s*auto")
        self.assertRegex(html, r"\.clip-card\s*\{[^}]*flex-shrink:\s*0")

        # Required untouched surfaces preserved: Voice Studio 60s LoRA meter & Seed Bank Montage 3..8 buttons
        self.assertIn("60s min", html)
        for n in range(3, 9):
            self.assertIn(f'data-clips="{n}"', html)
        self.assertEqual(MAX_JSON_BODY_BYTES, 256 * 1024)
        self.assertEqual(MAX_EPISODE_JSON_BODY_BYTES, 16 * 1024 * 1024)

    def test_02_node_vs_python_exhaustive_math_guards_and_reindex_parity(self) -> None:
        html = _render_studio_html("tok-fs042-parity", 8765)
        js_src = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)[0]

        def _extract_const(name: str) -> str:
            m = re.search(rf"const {name}\s*=\s*[\s\S]*?;", js_src)
            self.assertIsNotNone(m, f"Missing JS const {name}")
            assert m is not None
            return m.group(0)

        def _extract_fn(name: str) -> str:
            m = re.search(rf"function {name}\([^)]*\)\s*\{{[\s\S]*?\n  \}}", js_src)
            self.assertIsNotNone(m, f"Missing JS function {name}")
            assert m is not None
            return m.group(0)

        harness = "\n".join(
            [
                "const kcState = { castProvenanceOverrides: {}, profileId: 'realism_30step', draft: null, builderMode: 'custom', visualStylePreset: 'photorealistic', visualStylePrompt: '', selectedStyleIds: [], customClip: { visualRefs: [] } };",
                "const _pill = { textContent: '' };",
                "const $ = (id) => (id === 'kcModePill' ? _pill : null);",
                "const KC_PROFILES = { realism_30step: { loraOn: true } };",
                "const KC_VISUAL_STYLE_PRESETS = { photorealistic: { is_stylized: false, label: 'Photorealistic', prompt: '', short_tags: [] } };",
                "const DIALOGUE_TAG_RE = /<\\s*\\/?\\s*d\\b/i;",
                "const REALISM_TOKEN_RE = /\\br34l1sm\\b/i;",
                "const SPEAKER_ID_RE_JS = /\\(\\s*S[1-9]\\d*(?:\\s*,\\s*S[1-9]\\d*)*\\s*\\)/i;",
                "function effectiveKcDialogueMode(clip) { return (clip && clip.dialogue_mode) || 'non_verbal_only'; }",
                "function validateDialogueTagsSyntaxJS() { return []; }",
                _extract_const("VALID_VISUAL_RETENTION_MARKERS_JS"),
                _extract_const("FORBIDDEN_AUDIO_RETENTION_MARKERS_JS"),
                _extract_const("VISUAL_RETENTION_SHORT_LABELS_JS"),
                _extract_const("KC_CUSTOM_FRAME_PRESETS"),
                _extract_const("KC_CONTINUATION_OVERLAP_FRAMES"),
                _extract_const("KC_LEGACY_CONTINUATION_OVERLAP_FRAMES"),
                _extract_const("KC_CONTINUATION_OVERLAP_VIDEO_TOKENS"),
                _extract_const("KC_CONTINUATION_OVERLAP_AUDIO_TOKENS"),
                _extract_const("KC_CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES"),
                _extract_const("KC_VALID_CHAIN_EXTENSION_FRAMES"),
                _extract_const("KC_CHAIN_CONTINUATION"),
                _extract_const("REF2VA_HEADERS"),
                _extract_fn("cleanStyleWsJS"),
                _extract_fn("sanitizeStylePromptJS"),
                _extract_fn("computeStyleSignatureJS"),
                _extract_fn("hasActiveStyleReferenceJS"),
                _extract_fn("getActiveEpisodeVisualStyleJS"),
                _extract_fn("styleLabelMatchesVisualStyleJS"),
                _extract_fn("inferRefKindJS"),
                _extract_fn("normalizeVisualRetentionModeJS"),
                _extract_fn("resolveEffectiveClipProvenanceJS"),
                _extract_fn("resolveEffectiveVisualRetentionJS"),
                _extract_fn("kcRoundHalfToEven"),
                _extract_fn("kcDurationForFrames"),
                _extract_fn("kcNormalizeFrameRole"),
                _extract_fn("kcIsLegacyContinuation"),
                _extract_fn("kcResolveContinuation"),
                _extract_fn("kcVisibleFramesForClip"),
                _extract_fn("kcVisibleDurationForClip"),
                _extract_fn("kcWindowDurationForClip"),
                _extract_fn("kcMaxMiddleSecForClip"),
                _extract_fn("kcDefaultMiddleSec"),
                _extract_fn("kcClampMiddleFramesForClip"),
                _extract_fn("kcCustomFrameOptionLabel"),
                _extract_fn("kcFormatCustomModePill"),
                _extract_fn("kcFormatRuntimeSummary"),
                _extract_fn("kcComputeVisualSlotLayout"),
                _extract_fn("kcExpectedSummaryTaskTags"),
                _extract_fn("parseRef2vaSections"),
                _extract_fn("parseRetentionAnalysisLineJS"),
                _extract_fn("checkRef2vaTechnicalGuards"),
                _extract_fn("reindexKcDraftClips"),
                """
const all16 = [56, 73, 90, 102, 107, 124, 141, 153, 192, 204, 243, 255, 294, 306, 345, 362];
const durations = {};
for (const f of all16) durations[f] = kcDurationForFrames(f);

const unchained = {};
const chained = {};
for (const f of [124, 243, 362]) {
  unchained[f] = {
    visFrames: kcVisibleFramesForClip(f, false),
    visDur: kcVisibleDurationForClip(f, false),
    winDur: kcWindowDurationForClip(f, false),
    maxMid: kcMaxMiddleSecForClip(f, false),
    defMid: kcDefaultMiddleSec(f, false),
    optLabel: kcCustomFrameOptionLabel(f, false),
  };
  const cont = kcResolveContinuation(f, true);
  chained[f] = {
    cont,
    visFrames: kcVisibleFramesForClip(f, true, cont),
    visDur: kcVisibleDurationForClip(f, true, cont),
    winDur: kcWindowDurationForClip(f, true, cont),
    maxMid: kcMaxMiddleSecForClip(f, true, cont),
    defMid: kcDefaultMiddleSec(f, true, cont),
    optLabel: kcCustomFrameOptionLabel(f, true, cont),
  };
}
for (const ext of [153, 255]) {
  const raw = { overlap_frames: 39, extension_frames: ext, window_frames: 39 + ext };
  const cont = kcResolveContinuation(243, true, raw);
  chained['ext_' + ext] = {
    cont,
    visFrames: kcVisibleFramesForClip(243, true, cont),
    visDur: kcVisibleDurationForClip(243, true, cont),
    winDur: kcWindowDurationForClip(243, true, cont),
    maxMid: kcMaxMiddleSecForClip(243, true, cont),
    defMid: kcDefaultMiddleSec(243, true, cont),
    optLabel: kcCustomFrameOptionLabel(243, true, cont),
  };
}

// Verify clamp precision (never rounds 3.75 -> 3.8 or 12.25 -> 12.3!)
const clampResults = {};
for (const [key, frames, isCh, cont] of [
  ['c124', 124, true, null],
  ['c243', 243, true, null],
  ['c362', 362, true, null],
  ['c153', 243, true, { overlap_frames: 39, extension_frames: 153, window_frames: 192 }],
  ['c255', 243, true, { overlap_frames: 39, extension_frames: 255, window_frames: 294 }],
  ['u243', 243, false, null],
]) {
  const refs = [{ frame_role: 'middle_frame', keyframe_time_sec: 99.9, _middleTimeTouched: true }];
  kcClampMiddleFramesForClip(refs, frames, isCh, cont);
  clampResults[key] = refs[0].keyframe_time_sec;
}

// Shot timecode guard boundary checks across all 5 chained windows + legacy 22f EC-03 fail-fast
const baseRef = [{ id: 'p1', name: 'sir_todd.png', kind: 'person', picture_slot: 1, frame_role: 'reference' }];
const mkChainedPrompt = (desc) => [
  'subject_definitions:',
  '<Subject 1> is the armored knight from <Picture 1>.',
  '',
  'summary:',
  '[video continuation + reference generation] <Subject 1> moves forward.',
  '',
  'retention_analysis:',
  '<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face and armor.',
  '',
  'detailed_description:',
  desc,
  '',
  'overall_soundscape:',
  'Footsteps on stone.',
  '',
  'non_diegetic_music:',
  'N/A',
].join('\\n');

const guardChecks = {};
for (const [k, nf, cont, maxOk, overTick] of [
  ['141', 124, null, '00:05.380', '00:05.390'],
  ['192', 243, { overlap_frames: 39, extension_frames: 153, window_frames: 192 }, '00:07.500', '00:07.510'],
  ['243', 243, null, '00:09.620', '00:09.630'],
  ['294', 243, { overlap_frames: 39, extension_frames: 255, window_frames: 294 }, '00:11.750', '00:11.760'],
  ['345', 362, null, '00:13.880', '00:13.890'],
]) {
  const gLowBad = checkRef2vaTechnicalGuards({ num_frames: nf, chain_from_previous: true, continuation: cont, references: baseRef, prompt: mkChainedPrompt('[Shot 1] Cont. [Shot 2] At 00:02.124 TooEarly.') });
  const gBoundsOk = checkRef2vaTechnicalGuards({ num_frames: nf, chain_from_previous: true, continuation: cont, references: baseRef, prompt: mkChainedPrompt(`[Shot 1] Cont. [Shot 2] At 00:02.125 MinOk. [Shot 3] At ${maxOk} MaxOk.`) });
  const gHighBad = checkRef2vaTechnicalGuards({ num_frames: nf, chain_from_previous: true, continuation: cont, references: baseRef, prompt: mkChainedPrompt(`[Shot 1] Cont. [Shot 2] At ${overTick} TooLate.`) });
  guardChecks[k] = {
    lowBad: gLowBad.timecodesValid,
    lowErr: gLowBad.shotTimecodeErrors[0] || '',
    boundsOk: gBoundsOk.timecodesValid && gBoundsOk.allOk,
    highBad: gHighBad.timecodesValid,
  };
}

// EC-03 legacy 22f fail-fast guard (no silent mutation in reindex)
const gLegacy = checkRef2vaTechnicalGuards({
  num_frames: 124,
  chain_from_previous: true,
  continuation: { overlap_frames: 22, extension_frames: 119, window_frames: 141 },
  references: baseRef,
  prompt: mkChainedPrompt('[Shot 1] Cont. [Shot 2] At 00:02.500 Cut.'),
});

// 105-clip continuous chain + Clip #1 auto-unchain + seed sync + EC-03 legacy preservation
const chainClips = [];
for (let i = 0; i < 105; i++) {
  chainClips.push({
    clip_index: i + 1,
    num_frames: 362,
    chain_from_previous: true, // even Clip #1 starts true to test forced auto-unchain!
    seed: 1000 + i,
    continuation: i === 2 ? { overlap_frames: 22, extension_frames: 119, window_frames: 141 }
      : (i === 3 ? { overlap_frames: 39, extension_frames: 153, window_frames: 192 } : null),
  });
}
kcState.draft = { episode_mode: 'custom_clip_builder', clips: chainClips };
reindexKcDraftClips();

console.log(JSON.stringify({
  durations,
  unchained,
  chained,
  clampResults,
  guardChecks,
  legacyError: gLegacy.legacyOverlapError,
  legacyAllOk: gLegacy.allOk,
  reindexedCount: kcState.draft.clips.length,
  firstChained: kcState.draft.clips[0].chain_from_previous,
  firstCont: kcState.draft.clips[0].continuation,
  chainedCount: kcState.draft.clips.filter(c => c.chain_from_previous).length,
  allSeedsSynced: kcState.draft.clips.every(c => c.seed === 1000),
  legacyPreservedOverlap: kcState.draft.clips[2].continuation.overlap_frames,
  opt153PreservedExt: kcState.draft.clips[3].continuation.extension_frames,
  lastClipId: kcState.draft.clips[104].clip_id,
  modePillText: _pill.textContent,
  pill1: kcFormatCustomModePill(1),
  pill37: kcFormatCustomModePill(37),
  rt42: kcFormatRuntimeSummary(42.5),
  rt135: kcFormatRuntimeSummary(135.8),
  rt4324: kcFormatRuntimeSummary(4324),
}));
""",
            ]
        )

        out = subprocess.check_output(["node", "-e", harness], text=True)
        res = json.loads(out)

        # Verify 100% bit-exact parity across all 16 frame counts
        for f in (56, 73, 90, 102, 107, 124, 141, 153, 192, 204, 243, 255, 294, 306, 345, 362):
            self.assertEqual(res["durations"][str(f)], clip_duration_for_frames(f), f"Frame {f} duration drift")

        # Canonical unchained & chained presets
        for f in CANONICAL_CLIP_NUM_FRAMES:
            u = res["unchained"][str(f)]
            py_u_vis = effective_clip_visible_duration_sec(f, chain_from_previous=False)
            self.assertEqual(u["visFrames"], f)
            self.assertEqual(u["visDur"], py_u_vis)
            self.assertEqual(u["defMid"], default_middle_keyframe_sec(f, chain_from_previous=False))
            self.assertEqual(u["maxMid"], round(max(0.5, py_u_vis - 0.5), 2))
            self.assertNotIn("chained", u["optLabel"])

            c = res["chained"][str(f)]
            py_cont = resolve_clip_continuation(f, chain_from_previous=True)
            py_c_vis = effective_clip_visible_duration_sec(f, chain_from_previous=True, continuation=py_cont)
            py_c_win = effective_clip_window_duration_sec(f, chain_from_previous=True, continuation=py_cont)
            self.assertEqual(c["cont"], py_cont)
            self.assertEqual(c["visFrames"], effective_clip_visible_frames(f, chain_from_previous=True, continuation=py_cont))
            self.assertEqual(c["visDur"], py_c_vis)
            self.assertEqual(c["winDur"], py_c_win)
            self.assertEqual(c["defMid"], default_middle_keyframe_sec(f, chain_from_previous=True, continuation=py_cont))
            self.assertEqual(c["maxMid"], round(max(0.5, py_c_vis - 0.5), 2))

        self.assertIn("5s (4.25s chained)", res["chained"]["124"]["optLabel"])
        self.assertIn("10s (8.50s chained)", res["chained"]["243"]["optLabel"])
        self.assertIn("15s (12.75s chained)", res["chained"]["362"]["optLabel"])

        # Optional 153f and 255f extensions preserved with exact 6-key structure
        for ext in (153, 255):
            c = res["chained"][f"ext_{ext}"]
            py_cont = resolve_clip_continuation(243, chain_from_previous=True, raw_continuation={"overlap_frames": 39, "extension_frames": ext, "window_frames": 39 + ext})
            self.assertEqual(c["cont"], py_cont)
            self.assertEqual(c["visDur"], effective_clip_visible_duration_sec(243, chain_from_previous=True, continuation=py_cont))
            self.assertEqual(c["winDur"], effective_clip_window_duration_sec(243, chain_from_previous=True, continuation=py_cont))
            self.assertEqual(c["defMid"], default_middle_keyframe_sec(243, chain_from_previous=True, continuation=py_cont))

        # Exact 2-decimal middle-frame clamping (never 3.8 or 12.3!)
        self.assertEqual(res["clampResults"], {
            "c124": 3.75,
            "c243": 8.0,
            "c362": 12.25,
            "c153": 5.88,
            "c255": 10.12,
            "u243": 9.62,
        })

        # All 5 chained [Shot N] windows enforce [2.125s, win - 0.50s] with 0.001s precision
        for k, row in res["guardChecks"].items():
            self.assertFalse(row["lowBad"], f"Window {k} accepted 00:02.124")
            self.assertIn("2.125s", row["lowErr"], f"Window {k} low error missing 2.125s: {row['lowErr']}")
            self.assertTrue(row["boundsOk"], f"Window {k} rejected valid bounds")
            self.assertFalse(row["highBad"], f"Window {k} accepted over-max tick")

        # EC-03 fail-fast legacy 22f guard & reindex preservation
        self.assertIn("LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED", res["legacyError"])
        self.assertFalse(res["legacyAllOk"])
        self.assertEqual(res["reindexedCount"], 105)
        self.assertFalse(res["firstChained"])
        self.assertIsNone(res["firstCont"])
        self.assertEqual(res["chainedCount"], 104)
        self.assertTrue(res["allSeedsSynced"])
        self.assertEqual(res["legacyPreservedOverlap"], 22)
        self.assertEqual(res["opt153PreservedExt"], 153)
        self.assertEqual(res["lastClipId"], "clip_105")
        self.assertEqual(res["modePillText"], "Custom Clip Builder · 105 Clips")
        self.assertEqual(res["pill1"], "Custom Clip Builder · 1 Clip")
        self.assertEqual(res["pill37"], "Custom Clip Builder · 37 Clips")
        self.assertEqual(res["rt42"], "42.5s")
        self.assertEqual(res["rt135"], "2m 15.8s")
        self.assertEqual(res["rt4324"], "1h 12m 04s")


class TestFS042Part2LoopbackHTTPAPI(unittest.TestCase):
    """Live loopback `FilmsLocalServer` HTTP integration tests with isolated fake GCS store."""

    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_fs042_p2_http_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir, ignore_errors=True))
        self.gcs_state = _FS034GCSState()
        _seed_studio_gcs(self.gcs_state)
        self.gcs_srv, _, self.gcs = _start_fs034_gcs_server(self.gcs_state)
        self.addCleanup(self.gcs_srv.shutdown)
        self.addCleanup(self.gcs_srv.server_close)
        self.env = {
            **os.environ,
            "PLATODOOM_CONFIG_DIR": str(self.tmp_dir / "cfg"),
            "PLATODOOM_GCS_BUCKET": self.gcs.bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "test-fs042-tok",
        }
        self.ch_store = ChannelGCSStore(gcs_store=self.gcs, env=self.env)
        self.ch_store.read_or_init_channel_manifest("knightcore", env=self.env)
        self.server = FilmsLocalServer(port=0, gcs_store=self.gcs, env=self.env)
        self.server.start()
        self.addCleanup(self.server.stop)
        self.headers, _ = _bootstrap_films_session(self.server)

    def _ref_payload(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "refs/people/sir_todd.png",
                "name": "sir_todd.png",
                "kind": "person",
                "category": "people",
                "frame_role": "reference",
                "object_path": "refs/people/sir_todd.png",
                "gcs_uri": "gs://platodoom-films/refs/people/sir_todd.png",
            }
        ]

    def test_01_compile_unlimited_clip_index_optional_extensions_and_ec03_fail_fast(self) -> None:
        prev_clip = _make_clip_dict(24, num_frames=362, chain_from_previous=True, seed=555111)
        # 1) clip_index 25, 40, 105 chained succeed on canonical 39f/51m presets
        for idx, nf, expected_ext, expected_win in (
            (25, 124, 102, 141),
            (40, 243, 204, 243),
            (105, 362, 306, 345),
        ):
            status, body = _http_json(
                f"{self.server.base_url}/api/channels/knightcore/clips/compile",
                method="POST",
                headers=self.headers,
                payload={
                    "visual_references": self._ref_payload(),
                    "situation": f"Clip {idx} continuous relay beat.",
                    "verbatim": True,
                    "num_frames": nf,
                    "chain_from_previous": True,
                    "previous_clip": prev_clip,
                    "clip_index": idx,
                },
            )
            self.assertEqual(status, 200, f"clip_index={idx} failed: {body}")
            clip = body["clip"]
            self.assertEqual(clip["clip_index"], idx)
            self.assertTrue(clip["chain_from_previous"])
            self.assertEqual(
                clip["continuation"],
                {
                    "overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                    "extension_frames": expected_ext,
                    "window_frames": expected_win,
                    "overlap_video_tokens": CONTINUATION_OVERLAP_VIDEO_TOKENS,
                    "overlap_audio_tokens": CONTINUATION_OVERLAP_AUDIO_TOKENS,
                    "seam_video_holdback_frames": CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES,
                },
            )

        # 2) Optional valid 51m extensions (153f and 255f) forwarded & preserved
        for opt_ext in (153, 255):
            status, body = _http_json(
                f"{self.server.base_url}/api/channels/knightcore/clips/compile",
                method="POST",
                headers=self.headers,
                payload={
                    "visual_references": self._ref_payload(),
                    "situation": f"Optional {opt_ext}f extension beat.",
                    "verbatim": True,
                    "num_frames": 243,
                    "chain_from_previous": True,
                    "previous_clip": prev_clip,
                    "continuation": {
                        "overlap_frames": 39,
                        "extension_frames": opt_ext,
                        "window_frames": 39 + opt_ext,
                    },
                    "clip_index": 26,
                },
            )
            self.assertEqual(status, 200, f"Optional ext {opt_ext}f failed: {body}")
            self.assertEqual(body["clip"]["continuation"]["extension_frames"], opt_ext)
            self.assertEqual(body["clip"]["continuation"]["window_frames"], 39 + opt_ext)

        # 3) EC-03 fail-fast rejections on /clips/compile
        bad_continuations = [
            (
                {"overlap_frames": 22, "extension_frames": 119, "window_frames": 141},
                "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED",
            ),
            (
                {"overlap_frames": 39, "extension_frames": 119, "window_frames": 158},
                "INVALID_RELAY_CONTINUATION_GRID",
            ),
            (
                {"overlap_frames": 39, "extension_frames": 357, "window_frames": 396},
                "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT",
            ),
        ]
        for bad_cont, expected_code in bad_continuations:
            status, body = _http_json(
                f"{self.server.base_url}/api/channels/knightcore/clips/compile",
                method="POST",
                headers=self.headers,
                payload={
                    "visual_references": self._ref_payload(),
                    "situation": "Should fail fast.",
                    "verbatim": True,
                    "num_frames": 124,
                    "chain_from_previous": True,
                    "previous_clip": prev_clip,
                    "continuation": bad_cont,
                    "clip_index": 2,
                },
            )
            self.assertEqual(status, 400, f"Expected 400 for {bad_cont}, got {status}: {body}")
            self.assertEqual(body.get("code"), expected_code, f"Wrong error code for {bad_cont}: {body}")

        # 4) Fail-fast clip_index validation (no silent 0 -> 1 coercion or HTTP 500 ValueError)
        for bad_idx in (0, -3, "abc", True, 2.5):
            status, body = _http_json(
                f"{self.server.base_url}/api/channels/knightcore/clips/compile",
                method="POST",
                headers=self.headers,
                payload={
                    "visual_references": self._ref_payload(),
                    "situation": "Bad clip index.",
                    "verbatim": True,
                    "num_frames": 124,
                    "clip_index": bad_idx,
                },
            )
            self.assertEqual(status, 400, f"Expected 400 for clip_index={bad_idx!r}, got {status}: {body}")
            self.assertEqual(body.get("code"), "INVALID_CLIP_INDEX")

    def test_02_105_clip_payload_exceeding_256kib_publishes_rerolls_and_enqueues(self) -> None:
        draft = _build_large_mixed_episode_draft(105, pad_bytes_per_clip=2800)
        raw_bytes = json.dumps({"episode": draft}).encode("utf-8")
        self.assertGreater(
            len(raw_bytes),
            MAX_JSON_BODY_BYTES,
            f"Test payload ({len(raw_bytes)} B) must exceed 256 KiB to prove 16 MiB episode body ceiling",
        )

        # 1) Publish 105-clip >256 KiB manifest -> HTTP 200 OK
        st_pub, res_pub = _http_json(
            f"{self.server.base_url}/api/channels/knightcore/episodes/publish",
            method="POST",
            headers=self.headers,
            payload={"episode": draft},
        )
        self.assertEqual(st_pub, 200, f"105-clip publish failed: {res_pub}")
        self.assertTrue(res_pub.get("ok"))
        stored_obj = self.gcs_state.objects.get("channels/knightcore/episodes/ep_fs042_105clips/episode.json")
        self.assertIsNotNone(stored_obj)
        assert stored_obj is not None
        persisted = json.loads(stored_obj["_bytes"].decode("utf-8"))
        self.assertEqual(persisted["clip_count"], 105)
        self.assertEqual(len(persisted["clips"]), 105)

        # 2) Re-Roll Clip #105 on the same >256 KiB draft -> HTTP 200 OK
        st_rr, res_rr = _http_json(
            f"{self.server.base_url}/api/channels/knightcore/reroll-clip",
            method="POST",
            headers=self.headers,
            payload={
                "draft": draft,
                "clip_index": 105,
                "num_frames": 362,
                "chain_from_previous": True,
                "level2_enabled": False,
            },
        )
        self.assertEqual(st_rr, 200, f"105-clip reroll failed: {res_rr}")
        self.assertEqual(len(res_rr["draft"]["clips"]), 105)
        self.assertEqual(res_rr["draft"]["clips"][104]["continuation"]["overlap_frames"], 39)

        # 3) Batch enqueue 105-clip >256 KiB manifest -> HTTP 200 OK
        st_bq, res_bq = _http_json(
            f"{self.server.base_url}/api/channels/knightcore/batch/enqueue",
            method="POST",
            headers=self.headers,
            payload={"episode": draft},
        )
        self.assertEqual(st_bq, 200, f"105-clip batch enqueue failed: {res_bq}")
        self.assertTrue(res_bq.get("ok"))

        # 4) Small metadata route (/settings) still enforces tight 256 KiB ceiling (HTTP 413)
        st_413, res_413 = _http_json(
            f"{self.server.base_url}/api/channels/knightcore/settings",
            method="POST",
            headers=self.headers,
            payload={"aesthetics_markdown": "x" * (MAX_JSON_BODY_BYTES + 4096)},
        )
        self.assertEqual(st_413, 413, f"Expected 413 on oversized settings payload, got {st_413}: {res_413}")
        self.assertEqual(res_413.get("code"), "PAYLOAD_TOO_LARGE")


@unittest.skipIf(sync_playwright is None, "playwright Python package not installed in this interpreter")
class TestFS042Part2PlaywrightE2E(unittest.TestCase):
    """Live Headless Chromium E2E against real loopback `FilmsLocalServer` + isolated fake GCS."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.pw = sync_playwright().start()
        cls.browser = _launch_playwright_chromium(cls.pw)

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.browser.close()
        finally:
            cls.pw.stop()

    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_fs042_p2_pw_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir, ignore_errors=True))
        self.gcs_state = _FS034GCSState()
        _seed_studio_gcs(self.gcs_state)
        self.gcs_srv, _, self.gcs = _start_fs034_gcs_server(self.gcs_state)
        self.addCleanup(self.gcs_srv.shutdown)
        self.addCleanup(self.gcs_srv.server_close)
        self.env = {
            **os.environ,
            "PLATODOOM_CONFIG_DIR": str(self.tmp_dir / "cfg"),
            "PLATODOOM_GCS_BUCKET": self.gcs.bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "test-fs042-pw",
        }
        self.ch_store = ChannelGCSStore(gcs_store=self.gcs, env=self.env)
        self.ch_store.read_or_init_channel_manifest("knightcore", env=self.env)
        self.server = FilmsLocalServer(port=0, gcs_store=self.gcs, env=self.env)
        self.server.start()
        self.addCleanup(self.server.stop)

    def test_live_custom_clip_builder_unlimited_clips_chains_scrolling_and_tabs(self) -> None:
        context = self.browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        self.addCleanup(context.close)

        console_errors: List[str] = []
        page_errors: List[str] = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(self.server.launch_url, wait_until="networkidle")
        page.click("#wsTabKnightcore")
        page.wait_for_selector("#kcBuilderModeCustomBtn", state="visible")
        page.click("#kcBuilderModeCustomBtn")
        page.wait_for_selector("#kcCustomClipComposer", state="visible")

        # 1) Zero stale 24-clip / 60s copy on initial load
        body_text = page.locator("body").inner_text()
        for stale in ("1–24", "1-24", "/24 Clips", "Max 24 Clips Reached", "Chain limit 60s"):
            self.assertNotIn(stale, body_text)
        self.assertEqual(page.locator("#kcModePill").inner_text().strip(), "Custom Clip Builder · 0 Clips")

        # 2) Author 28 real clips live in Custom Clip Builder via Verbatim + HTTP POST /clips/compile
        #    Clips 1..10: continuous 10-clip chained 15s run (15.08 + 9*12.75 = 129.83s / 3,116f > 60s / 1,440f!)
        #    Clips 11..28: mixed unchained + chained 5s/10s/15s clips crossing past old 24-clip cap!
        page.check("#ccVerbatimCheck")
        for clip_num in range(1, 29):
            page.locator("#ccRefPickerGrid button.cc-ref-chip").first.click()
            if clip_num <= 10:
                frames_val = "362"
                want_chain = clip_num >= 2
            elif clip_num == 11:
                frames_val = "124"
                want_chain = False
            else:
                frames_val = ("124", "243", "362")[clip_num % 3]
                want_chain = (clip_num % 6 != 0)
            if want_chain:
                self.assertTrue(page.locator("#ccChainCheck").is_enabled(), f"Chain unexpectedly disabled at clip #{clip_num}")
                page.check("#ccChainCheck")
            page.select_option("#ccFramesSelect", frames_val)
            page.fill("#ccSituationInput", f"Live Clip #{clip_num} action beat in neon plaza.")
            with page.expect_response(lambda r: "/clips/compile" in r.url and r.request.method == "POST") as c_resp:
                page.click("#ccCompileAddBtn")
            self.assertEqual(c_resp.value.status, 200, f"Live compile failed at clip #{clip_num}")
            page.wait_for_function("(n) => document.querySelectorAll('#kcClipList .clip-card').length === n", arg=clip_num)

        self.assertEqual(page.locator("#kcModePill").inner_text().strip(), "Custom Clip Builder · 28 Clips")
        self.assertNotIn("Max 24 Clips Reached", page.locator("#ccCompileAddBtn").inner_text())
        self.assertTrue(page.locator("#ccChainCheck").is_enabled())
        self.assertEqual(page.locator("#ccChainLimitNote").inner_text().strip(), "")
        # Verify at least 8+ consecutive 15s chained clips are Chain ON with zero cap disablement
        chained_card_toggles = page.eval_on_selector_all(
            "#kcClipList input[data-clip-chain-toggle]",
            "els => els.slice(0, 9).map(e => ({ checked: e.checked, disabled: e.disabled }))",
        )
        self.assertEqual(len(chained_card_toggles), 9)
        self.assertTrue(all(t["checked"] and not t["disabled"] for t in chained_card_toggles))

        # 3) Toggle Chain ON -> transparent chained duration labels; verify start_frame mutual exclusion & Middle Frame step/bounds
        page.check("#ccChainCheck")
        chained_opts = page.eval_on_selector_all("#ccFramesSelect option", "els => els.map(e => ({v: e.value, t: e.textContent}))")
        self.assertEqual([o["v"] for o in chained_opts], ["124", "243", "362"])
        self.assertIn("5s (4.25s chained)", chained_opts[0]["t"])
        self.assertIn("10s (8.50s chained)", chained_opts[1]["t"])
        self.assertIn("15s (12.75s chained)", chained_opts[2]["t"])

        # Select visual ref -> verify start_frame disabled while Chain ON, and Middle Frame defaults/clamps/step=0.01
        page.locator("#ccRefPickerGrid button.cc-ref-chip").first.click()
        start_disabled = page.eval_on_selector(
            "#ccSelectedSlotsStrip select.cc-role-select option[value='start_frame']",
            "el => el.disabled",
        )
        self.assertTrue(start_disabled)

        # Switch role to middle_frame -> check chained 5s (2.00 / max 3.75), 10s (4.00 / max 8.00), 15s (6.50 / max 12.25)
        page.select_option("#ccSelectedSlotsStrip select.cc-role-select", "middle_frame")
        for frames_val, exp_def, exp_max in (("124", "2.00", "3.75"), ("243", "4.00", "8.00"), ("362", "6.50", "12.25")):
            page.select_option("#ccFramesSelect", frames_val)
            kf_info = page.eval_on_selector(
                "#ccSelectedSlotsStrip input.cc-kf-time-input",
                "el => ({ step: el.step, max: el.max, value: el.value, valid: el.checkValidity() })",
            )
            self.assertEqual(kf_info["step"], "0.01")
            self.assertEqual(kf_info["max"], exp_max)
            self.assertEqual(kf_info["value"], exp_def)
            self.assertTrue(kf_info["valid"])

        # Author Clip #29 live through HTTP POST /api/channels/knightcore/clips/compile (Verbatim + Chained 15s)
        page.fill("#ccSituationInput", "Clip 29 continues smoothly past 28 clips and 1440 frames.")
        with page.expect_response(lambda r: "/clips/compile" in r.url and r.request.method == "POST") as resp_info:
            page.click("#ccCompileAddBtn")
        resp_29 = resp_info.value
        self.assertEqual(resp_29.status, 200)
        req_29_json = json.loads(resp_29.request.post_data or "{}")
        self.assertNotIn("chain_run_prior_frames", req_29_json)
        self.assertEqual(req_29_json.get("clip_index"), 29)
        self.assertTrue(req_29_json.get("chain_from_previous"))

        page.wait_for_function("() => document.querySelectorAll('#kcClipList .clip-card').length === 29")
        self.assertEqual(page.locator("#kcModePill").inner_text().strip(), "Custom Clip Builder · 29 Clips")
        # Composer resets Chain OFF and restores unchained labels after add
        self.assertFalse(page.locator("#ccChainCheck").is_checked())
        unchained_opts = page.eval_on_selector_all("#ccFramesSelect option", "els => els.map(e => e.textContent)")
        self.assertEqual(unchained_opts, ["5s (124f)", "10s (243f)", "15s (362f)"])

        # Verify card #2 displays transparent chained labels and 39f/345f footer spec
        clip2_card = page.locator("#kcClipList .clip-card").nth(1)
        clip2_opts = clip2_card.locator("select.clip-frames-select option").all_text_contents()
        self.assertIn("5s (4.25s chained)", clip2_opts[0])
        self.assertIn("10s (8.50s chained)", clip2_opts[1])
        self.assertIn("15s (12.75s chained)", clip2_opts[2])
        self.assertIn("+306f (12.75s chained · 345f win)", clip2_card.locator(".clip-card-foot").inner_text())

        # 4) Verify chained [Shot N] live guard chips on Clip #2 (chained 15s, 345f window = 14.38s -> [2.125s, 13.88s])
        clip2_textarea = clip2_card.locator("textarea.clip-prompt")
        clip2_guards = clip2_card.locator(".guard-chips")
        for shot_desc, expect_err in (
            ("[Shot 1] Cont. [Shot 2] At 00:01.800 TooEarly.", True),
            ("[Shot 1] Cont. [Shot 2] At 00:02.125 ValidMin. [Shot 3] At 00:13.880 ValidMax.", False),
            ("[Shot 1] Cont. [Shot 2] At 00:14.100 TooLate.", True),
        ):
            clip2_textarea.fill(_make_valid_ref2va_prompt(chained=True, shot_desc=shot_desc))
            guard_txt = clip2_guards.inner_text()
            if expect_err:
                self.assertIn("Shot Timecode:", guard_txt, f"Expected shot error for {shot_desc}, got {guard_txt}")
            else:
                self.assertNotIn("Shot Timecode:", guard_txt, f"Unexpected shot error for {shot_desc}, got {guard_txt}")

        # 5) Reorder: Move Clip #2 (chained) up to position #1 -> auto-flips chain_from_previous OFF (no CHAIN pill, no chain toggle on Clip #1)
        clip2_card.locator("button[title='Move clip up']").click()
        clip1_card = page.locator("#kcClipList .clip-card").nth(0)
        self.assertEqual(clip1_card.locator(".clip-chain-pill").count(), 0)
        self.assertEqual(clip1_card.locator("input[data-clip-chain-toggle]").count(), 0)
        self.assertIn("362f @ 24fps", clip1_card.locator(".clip-card-foot").inner_text())

        # Delete Clip #1 while Clip #2 is chained -> new Clip #1 auto-unchains & propagates its seed to Clip #2
        # First ensure Clip #2 is chained ON and set distinct seed on Clip #1 before deleting Clip #1
        clip2_after = page.locator("#kcClipList .clip-card").nth(1)
        clip2_cb = clip2_after.locator("input[data-clip-chain-toggle]")
        if not clip2_cb.is_checked():
            clip2_cb.check()
        page.locator("#kcClipList .clip-card").nth(0).locator("button[title^='Remove clip']").click()
        page.wait_for_function("() => document.querySelectorAll('#kcClipList .clip-card').length === 28")
        new_c1 = page.locator("#kcClipList .clip-card").nth(0)
        new_c2 = page.locator("#kcClipList .clip-card").nth(1)
        self.assertEqual(new_c1.locator(".clip-chain-pill").count(), 0)
        self.assertEqual(new_c1.locator("input[data-clip-chain-toggle]").count(), 0)
        # Verify seed sync between new Clip #1 and chained Clip #2
        c1_seed = new_c1.locator(".seed-box input").input_value()
        c2_seed = new_c2.locator(".seed-box input").input_value()
        self.assertEqual(c1_seed, c2_seed)

        # 6) Stress-load 105 clips (> 256 KiB payload) via single reroll-clip response hydration,
        #    then unroute and click real #kcPublishBtn against real loopback FilmsLocalServer!
        draft_105 = _build_large_mixed_episode_draft(105, pad_bytes_per_clip=2700)

        def _fulfill_105_draft(route: Any) -> None:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"ok": True, "latency_ms": 12.0, "draft": draft_105}),
            )

        page.route("**/api/channels/knightcore/reroll-clip", _fulfill_105_draft)
        page.locator("#kcClipList .clip-card").nth(0).locator("button:has-text('Re-Roll Clip')").click()
        page.wait_for_function("() => document.querySelectorAll('#kcClipList .clip-card').length === 105")
        page.unroute("**/api/channels/knightcore/reroll-clip")

        self.assertEqual(page.locator("#kcModePill").inner_text().strip(), "Custom Clip Builder · 105 Clips")
        self.assertIn("105 clips", page.locator("#kcDraftEpisodeId").inner_text())

        layout_metrics = page.evaluate(
            """() => {
                const list = document.getElementById('kcClipList');
                const strip = document.getElementById('kcArcStrip');
                const pubBtn = document.getElementById('kcPublishBtn');
                const firstCard = list.querySelector('.clip-card');
                return {
                    docScrollW: document.documentElement.scrollWidth,
                    winInnerW: window.innerWidth,
                    listScrollH: list.scrollHeight,
                    listClientH: list.clientHeight,
                    stripScrollW: strip.scrollWidth,
                    stripClientW: strip.clientWidth,
                    firstCardH: firstCard ? firstCard.getBoundingClientRect().height : 0,
                    pubDisabled: pubBtn.disabled,
                };
            }"""
        )
        self.assertLessEqual(
            layout_metrics["docScrollW"],
            layout_metrics["winInnerW"],
            f"Page horizontal overflow detected at 105 clips: {layout_metrics}",
        )
        self.assertGreater(layout_metrics["listScrollH"], layout_metrics["listClientH"])
        self.assertGreater(layout_metrics["stripScrollW"], layout_metrics["stripClientW"])
        self.assertGreater(layout_metrics["firstCardH"], 150)
        self.assertFalse(layout_metrics["pubDisabled"])

        with page.expect_response(lambda r: "/episodes/publish" in r.url and r.request.method == "POST") as pub_resp_info:
            page.click("#kcPublishBtn")
        self.assertEqual(pub_resp_info.value.status, 200)
        self.assertIn("channels/knightcore/episodes/ep_fs042_105clips/episode.json", self.gcs_state.objects)
        persisted_105 = json.loads(self.gcs_state.objects["channels/knightcore/episodes/ep_fs042_105clips/episode.json"]["_bytes"].decode("utf-8"))
        self.assertEqual(persisted_105["clip_count"], 105)

        # Verify Reset Draft cleanly resets mode pill to 0 Clips and hides Chain toggle
        page.click("#kcResetDraftBtn")
        self.assertEqual(page.locator("#kcModePill").inner_text().strip(), "Custom Clip Builder · 0 Clips")
        self.assertFalse(page.locator("#ccChainLabel").is_visible())

        # 7) Adjacent tabs render cleanly (Seed Bank Montage 3..8, Reference Library, Image Studio, Voice Studio)
        page.evaluate("() => { window.confirm = () => true; }")
        page.click("#kcBuilderModeMontageBtn")
        page.wait_for_selector("#kcClipCountGroup", state="visible")
        montage_btns = page.eval_on_selector_all("#kcClipCountGroup button[data-clips]", "els => els.map(e => e.dataset.clips)")
        self.assertEqual(montage_btns, ["3", "4", "5", "6", "7", "8"])

        for tab_sel, view_sel in (
            ("#wsTabRefs", "#referenceLibraryView"),
            ("#wsTabImageStudio", "#imageStudioView"),
            ("#wsTabVoiceStudio", "#voiceStudioView"),
            ("#wsTabKnightcore", "#knightcoreChannelView"),
        ):
            page.click(tab_sel)
            page.wait_for_selector(view_sel, state="visible")

        self.assertEqual(console_errors, [], f"Console errors observed: {console_errors}")
        self.assertEqual(page_errors, [], f"Page errors observed: {page_errors}")


if __name__ == "__main__":
    unittest.main()
