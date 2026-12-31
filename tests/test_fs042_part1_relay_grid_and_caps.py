"""
FS-042 Part 1 of 4 — Authoritative Domain Engine, Exact 39f/51m Choice A Relay Grid,
Unlimited Clip & Continuous Chain Validators, Compilers, Checkpoint Sorting, Queue/Staging
Contracts & Protected Surface Regression Suite.

Covers `functional_specification_042.md` Part 1 scope:
  - §1, §2.1–§2.2, §3.1 (domain/validators/compilers/queue), §4.1, §4.2 (checkpoint naming/sorting),
    §5 (local <= 25 ms 50-clip validation budget, <= 200 ms Verbatim compile),
    EC-01..EC-05, EC-09..EC-10, EC-12, §7 #1 (local domain assertions).
"""

from __future__ import annotations

import copy
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional
import unittest
import unittest.mock
import urllib.request

import platodoom.channels as channels_mod
from platodoom.channels import (
    CANONICAL_CLIP_NUM_FRAMES,
    CHAIN_CONTINUATION_PRESETS,
    CLIP_FPS,
    CONTINUATION_EXTENSION_STRIDE_FRAMES,
    CONTINUATION_OVERLAP_AUDIO_TOKENS,
    CONTINUATION_OVERLAP_FRAMES,
    CONTINUATION_OVERLAP_VIDEO_TOKENS,
    CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES,
    DEFAULT_EPISODE_CLIPS,
    LEGACY_CONTINUATION_OVERLAP_FRAMES,
    LEGACY_MONTAGE_CLIP_NUM_FRAMES,
    MAX_CLIP_NUM_FRAMES,
    MIN_EPISODE_CLIPS,
    SEED_BANK_MONTAGE_MAX_CLIPS,
    SEED_BANK_MONTAGE_MIN_CLIPS,
    VALID_CHAIN_EXTENSION_FRAMES,
    ChannelGCSStore,
    build_default_channel_manifest,
    chain_checkpoint_filename,
    clip_checkpoint_filename,
    clip_duration_for_frames,
    count_covered_clips_from_checkpoints,
    default_middle_keyframe_sec,
    effective_clip_visible_duration_sec,
    effective_clip_visible_frames,
    effective_clip_window_duration_sec,
    format_clip_index_token,
    format_ref2va_prompt,
    get_channel_preferences,
    keyframe_time_to_frame_index,
    parse_checkpoint_segment_sort_key,
    partition_episode_render_segments,
    relay_checkpoint_paths,
    resolve_clip_continuation,
    save_channel_preferences,
    sort_rendered_checkpoint_filenames,
    validate_clip_frame_roles,
    validate_clip_num_frames,
    validate_detailed_description_shot_timecodes,
    validate_episode_manifest,
)
from platodoom.batch_queue import (
    claim_next_fifo_job,
    complete_batch_job,
    enqueue_studio_episode_job,
    record_job_progress,
)
from platodoom.episode_compiler import (
    EPISODE_COMPILE_JSON_SCHEMA,
    _CLIP_ITEM_SCHEMA,
    _dialogue_word_pacing_hint,
    compile_episode_prompts,
    compile_single_custom_clip,
    compile_verbatim_episode,
    reindex_custom_clips,
    reroll_single_clip,
)
from platodoom.prompt_loader import load_prompt
from platodoom.films import FilmsValidationError
from platodoom.films_colab import build_configured_episode_notebook_dict
from platodoom.gcs_storage import FilmsGCSStore
from platodoom.gemini_compiler import compile_website_custom_scene_submission
from platodoom.web_api import WebApiHTTPServer, WebApiService
from server.seed_starter_assets import seed_starter_gcs_assets

from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient
from tests.test_fs030_visual_retention_controls import _make_ref
from tests.test_web_api import _FullGCSServerState, _http_request, _make_full_gcs_handler

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_valid_clip(
    idx: int,
    *,
    num_frames: int = 362,
    chained: bool = False,
    continuation: Optional[Dict[str, int]] = None,
    seed: Optional[int] = None,
    shot2_tc: Optional[str] = None,
    middle_sec: Optional[float] = None,
) -> Dict[str, Any]:
    ref = _make_ref("hero_knight.png", kind="person")
    refs: List[Dict[str, Any]] = [ref]
    subj_defs = ["<Subject 1> is the armored knight from <Picture 1>."]
    ret_lines = ["<Subject 1> (appears in [Shot 1]): fully_preserved - retains likeness."]
    desc_extra = ""
    if middle_sec is not None:
        mid_ref = _make_ref("courtyard_mid.png", kind="set")
        mid_ref["frame_role"] = "middle_frame"
        mid_ref["keyframe_time_sec"] = middle_sec
        refs.append(mid_ref)
        subj_defs.append("<Picture 2> is the keyframe of [Shot 1], showing the sunlit courtyard.")
        ret_lines.append("<Picture 2> ([Shot 1] keyframe): fully_preserved - anchors mid-clip pose.")
        desc_extra = " The shot's keyframe corresponds to <Picture 2> mid-stride."

    cont = resolve_clip_continuation(
        num_frames,
        chain_from_previous=chained,
        raw_continuation=continuation,
    )
    vis_dur = effective_clip_visible_duration_sec(
        num_frames,
        chain_from_previous=chained,
        continuation=cont,
    )
    desc = (
        f"[Shot 1] Continuing smoothly out of the preceding clip across the overlap, <Subject 1> strides forward.{desc_extra}"
        if chained
        else f"[Shot 1] Medium shot of <Subject 1> striding forward across the stone courtyard.{desc_extra}"
    )
    if shot2_tc:
        desc += f" [Shot 2] At {shot2_tc} Close-up reaction as <Subject 1> raises a hand toward the archway."
    prompt = format_ref2va_prompt(
        references=refs,
        voice_references=[],
        subject_definitions=subj_defs,
        summary="<Subject 1> advances through the courtyard.",
        retention_analysis=ret_lines,
        style_opening="A candid live-action video in crisp daylight.",
        detailed_description=desc,
        overall_soundscape="Footsteps on stone and light breeze.",
        non_diegetic_music="N/A",
        chain_from_previous=chained,
        visible_duration_sec=vis_dur,
    )
    return {
        "clip_index": idx,
        "num_frames": num_frames,
        "duration_sec": vis_dur,
        "seed": seed if seed is not None else (1000 + idx),
        "dialogue_mode": "non_verbal_only",
        "chain_from_previous": chained,
        "continuation": cont,
        "prompt": prompt,
        "references": refs,
        "voice_references": [],
    }


def _make_manifest(
    clips: List[Dict[str, Any]],
    *,
    episode_id: str = "ep_fs042_test",
    mode: str = "custom_clip_builder",
) -> Dict[str, Any]:
    return {
        "episode_id": episode_id,
        "channel_id": "knightcore",
        "episode_mode": mode,
        "clip_count": len(clips),
        "video_spec": {
            "width": 768,
            "height": 1344,
            "fps": 24,
            "num_frames": clips[0]["num_frames"],
        },
        "clips": clips,
    }


class TestFS042Part1RelayGridAndUnlimitedCaps(unittest.TestCase):
    def setUp(self) -> None:
        # FS-050 §3.5 gates experimental clip chaining behind PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1.
        # Also isolate PLATODOOM_HOME so host ~/.platodoom/config.json sticky profiles never skew tests.
        self._tmp_home = tempfile.TemporaryDirectory(prefix="fs042_p1_home_")
        self._chaining_patch = unittest.mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "1",
                "PLATODOOM_HOME": self._tmp_home.name,
            },
        )
        self._chaining_patch.start()

    def tearDown(self) -> None:
        self._chaining_patch.stop()
        self._tmp_home.cleanup()

    # ------------------------------------------------------------------
    # 1. Unlimited Episode Clip Count, Unlimited Continuous Chains, EC-01 / EC-12 & <= 25ms Budget
    # ------------------------------------------------------------------
    def test_01_removed_caps_unlimited_episodes_chains_and_50_clip_latency_budget(self) -> None:
        # Verify FS-050 default fail-fast gate when PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING is unset
        with unittest.mock.patch.dict(os.environ, {"PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "0"}):
            with self.assertRaises(FilmsValidationError) as ctx_gate:
                validate_episode_manifest(
                    _make_manifest(
                        [_make_valid_clip(1, num_frames=124, chained=False), _make_valid_clip(2, num_frames=124, chained=True)],
                        episode_id="ep_chaining_disabled",
                    )
                )
            self.assertEqual(ctx_gate.exception.code, "CHAINING_DISABLED_UNPROVEN")

        # Removed module-level cap symbols
        self.assertFalse(hasattr(channels_mod, "MAX_EPISODE_CLIPS"))
        self.assertFalse(hasattr(channels_mod, "MAX_CHAIN_RUN_FRAMES"))

        # Schema caps removed
        self.assertNotIn("maximum", _CLIP_ITEM_SCHEMA["properties"]["clip_index"])
        self.assertEqual(_CLIP_ITEM_SCHEMA["properties"]["clip_index"]["minimum"], 1)
        self.assertNotIn("maxItems", EPISODE_COMPILE_JSON_SCHEMA["properties"]["clips"])
        self.assertEqual(EPISODE_COMPILE_JSON_SCHEMA["properties"]["clips"]["minItems"], MIN_EPISODE_CLIPS)

        # Reject invalid clip_count (< 1 or bool) fail-fast
        for bad_cc in (0, -3, True, False, "not-an-int"):
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_episode_manifest(
                    {
                        "episode_id": "ep_bad_cc",
                        "channel_id": "knightcore",
                        "episode_mode": "custom_clip_builder",
                        "clip_count": bad_cc,
                        "clips": [_make_valid_clip(1)],
                    }
                )
            self.assertEqual(ctx.exception.code, "CLIP_LIMIT_EXCEEDED")

        # 25-clip, 40-clip, and 105-clip episode manifests validate and partition cleanly
        for n_clips in (25, 40, 105):
            clips = [_make_valid_clip(i, num_frames=124, chained=(i > 1 and i % 10 != 1)) for i in range(1, n_clips + 1)]
            validated = validate_episode_manifest(_make_manifest(clips, episode_id=f"ep_{n_clips}_clips"))
            self.assertEqual(validated["clip_count"], n_clips)
            self.assertEqual(len(validated["clips"]), n_clips)
            segs = partition_episode_render_segments(validated["clips"])
            self.assertEqual(sum(len(s["clip_indices"]) for s in segs), n_clips)
            if n_clips == 105:
                self.assertEqual(segs[-1]["checkpoint_filename"], "chain_101_to_105.mp4")

        # EC-01: 10-clip (> 2 min) and 30-clip (> 6 min) continuous chains validate, partition & sync seed
        for chain_len in (10, 30):
            root_seed = 424242
            chain_clips = [
                _make_valid_clip(1, num_frames=362, chained=False, seed=root_seed),
                *[_make_valid_clip(i, num_frames=362, chained=True, seed=9000 + i) for i in range(2, chain_len + 1)],
            ]
            val_chain = validate_episode_manifest(_make_manifest(chain_clips, episode_id=f"ep_chain_{chain_len}"))
            self.assertEqual([c["seed"] for c in val_chain["clips"]], [root_seed] * chain_len)
            segs = partition_episode_render_segments(val_chain["clips"])
            self.assertEqual(len(segs), 1)
            self.assertEqual(segs[0]["kind"], "chain")
            self.assertEqual(segs[0]["checkpoint_filename"], f"chain_01_to_{chain_len:02d}.mp4")
            expected_frames = 362 + 306 * (chain_len - 1)
            self.assertEqual(segs[0]["total_visible_frames"], expected_frames)
            self.assertGreater(expected_frames / float(CLIP_FPS), 120.0 if chain_len == 10 else 360.0)

        # EC-12: Mixed multi-chain & unchained episode partitions strictly into 4 segments with independent seeds
        mixed_clips = [
            _make_valid_clip(1, num_frames=124, chained=False, seed=111),
            _make_valid_clip(2, num_frames=243, chained=False, seed=222),
            *[_make_valid_clip(i, num_frames=243, chained=True, seed=500 + i) for i in range(3, 7)],
            _make_valid_clip(7, num_frames=124, chained=False, seed=777),
            _make_valid_clip(8, num_frames=362, chained=False, seed=888),
            *[_make_valid_clip(i, num_frames=362, chained=True, seed=900 + i) for i in range(9, 16)],
        ]
        val_mixed = validate_episode_manifest(_make_manifest(mixed_clips, episode_id="ep_ec12_mixed"))
        segs_mixed = partition_episode_render_segments(val_mixed["clips"])
        self.assertEqual(
            [s["checkpoint_filename"] for s in segs_mixed],
            ["clip_01.mp4", "chain_02_to_06.mp4", "clip_07.mp4", "chain_08_to_15.mp4"],
        )
        self.assertEqual(val_mixed["clips"][0]["seed"], 111)
        self.assertEqual([c["seed"] for c in val_mixed["clips"][1:6]], [222] * 5)
        self.assertEqual(val_mixed["clips"][6]["seed"], 777)
        self.assertEqual([c["seed"] for c in val_mixed["clips"][7:15]], [888] * 8)

        # §5 Operational Budget: 50-clip manifest validation + partitioning <= 25 ms (post-warmup)
        clips_50 = [
            _make_valid_clip(1, num_frames=362, chained=False, seed=5050),
            *[_make_valid_clip(i, num_frames=362, chained=True, seed=5050) for i in range(2, 51)],
        ]
        m50 = _make_manifest(clips_50, episode_id="ep_50_bench")
        validate_episode_manifest(m50)  # warmup
        t0 = time.perf_counter()
        v50 = validate_episode_manifest(m50)
        p50 = partition_episode_render_segments(v50["clips"])
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(len(p50), 1)
        self.assertEqual(p50[0]["checkpoint_filename"], "chain_01_to_50.mp4")
        self.assertLessEqual(
            elapsed_ms,
            25.0,
            f"50-clip manifest validation + partitioning took {elapsed_ms:.2f}ms (budget <= 25.0ms)",
        )

    # ------------------------------------------------------------------
    # 2. Exact 39f / 51m Relay Grid Math & Fail-Fast Error Precedence (EC-02, EC-03)
    # ------------------------------------------------------------------
    def test_02_exact_39f_51m_relay_grid_and_fail_fast_precedence(self) -> None:
        self.assertEqual(CONTINUATION_OVERLAP_FRAMES, 39)
        self.assertEqual(LEGACY_CONTINUATION_OVERLAP_FRAMES, 22)
        self.assertEqual(CONTINUATION_OVERLAP_VIDEO_TOKENS, 12)
        self.assertEqual(CONTINUATION_OVERLAP_AUDIO_TOKENS, 65)
        self.assertEqual(CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES, 5)
        self.assertEqual(CONTINUATION_EXTENSION_STRIDE_FRAMES, 51)
        self.assertEqual(VALID_CHAIN_EXTENSION_FRAMES, (102, 153, 204, 255, 306))

        # Canonical presets -> exact 6-key continuation dicts & visible/window durations
        expected_presets = {
            124: (102, 141, 4.25, 5.88, 2.0),
            243: (204, 243, 8.50, 10.12, 4.0),
            362: (306, 345, 12.75, 14.38, 6.5),
        }
        for nf, (ext, win, vis_s, win_s, mid_s) in expected_presets.items():
            expected_dict = {
                "overlap_frames": 39,
                "extension_frames": ext,
                "window_frames": win,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            }
            self.assertEqual(CHAIN_CONTINUATION_PRESETS[nf], expected_dict)
            self.assertEqual(resolve_clip_continuation(nf, chain_from_previous=True), expected_dict)
            self.assertEqual(effective_clip_visible_frames(nf, chain_from_previous=True), ext)
            self.assertAlmostEqual(effective_clip_visible_duration_sec(nf, chain_from_previous=True), vis_s, places=2)
            self.assertAlmostEqual(effective_clip_window_duration_sec(nf, chain_from_previous=True), win_s, places=2)
            self.assertAlmostEqual(default_middle_keyframe_sec(nf, chain_from_previous=True), mid_s, places=2)

        # EC-02: Exact 65 audio-token invariant holds for ALL valid preceding lengths including 362f (362 % 3 == 2)
        for prev_n in (124, 243, 362, 141, 192, 294, 345):
            audio_tail_tokens = round(prev_n * 5 / 3) - round((prev_n - 39) * 5 / 3)
            self.assertEqual(audio_tail_tokens, 65, msg=f"Audio tail drift on N={prev_n}")

        # Optional 51m manifest extensions (153f -> 192f / 6.38s vis / 8.00s win; 255f -> 294f / 10.62s vis / 12.25s win)
        for opt_nf, opt_ext, opt_win, opt_vis, opt_win_s, opt_mid in (
            (124, 153, 192, 6.38, 8.00, 3.0),
            (243, 255, 294, 10.62, 12.25, 5.5),
        ):
            resolved = resolve_clip_continuation(
                opt_nf,
                chain_from_previous=True,
                raw_continuation={"overlap_frames": 39, "extension_frames": opt_ext, "window_frames": opt_win},
            )
            self.assertEqual(
                resolved,
                {
                    "overlap_frames": 39,
                    "extension_frames": opt_ext,
                    "window_frames": opt_win,
                    "overlap_video_tokens": 12,
                    "overlap_audio_tokens": 65,
                    "seam_video_holdback_frames": 5,
                },
            )
            self.assertAlmostEqual(
                effective_clip_visible_duration_sec(opt_nf, chain_from_previous=True, continuation=resolved),
                opt_vis,
                places=2,
            )
            self.assertAlmostEqual(
                effective_clip_window_duration_sec(opt_nf, chain_from_previous=True, continuation=resolved),
                opt_win_s,
                places=2,
            )
            self.assertAlmostEqual(
                default_middle_keyframe_sec(opt_nf, chain_from_previous=True, continuation=resolved),
                opt_mid,
                places=2,
            )
            # Survives full manifest validation, single-clip compile, reroll, and reindex
            c1 = _make_valid_clip(1, num_frames=362, chained=False, seed=700)
            c2 = _make_valid_clip(2, num_frames=opt_nf, chained=True, continuation=resolved, seed=700)
            vm = validate_episode_manifest(_make_manifest([c1, c2], episode_id=f"ep_opt_{opt_ext}"))
            self.assertEqual(vm["clips"][1]["continuation"]["extension_frames"], opt_ext)
            self.assertAlmostEqual(vm["clips"][1]["duration_sec"], opt_vis, places=2)

            reindexed = reindex_custom_clips([c1, c2])
            self.assertEqual(reindexed[1]["continuation"]["extension_frames"], opt_ext)
            self.assertAlmostEqual(reindexed[1]["duration_sec"], opt_vis, places=2)

            rr = reroll_single_clip(
                {"draft": vm, "clip_index": 2, "level2_enabled": False},
            )
            self.assertEqual(rr["clip"]["continuation"]["extension_frames"], opt_ext)
            self.assertAlmostEqual(rr["clip"]["duration_sec"], opt_vis, places=2)

        # EC-03 Fail-Fast Precedence #1: Trained pass ceiling (> 362) ALWAYS wins first
        for bad_over in (
            {"overlap_frames": 39, "extension_frames": 357, "window_frames": 396},
            {"overlap_frames": 22, "extension_frames": 357, "window_frames": 379},
            {"overlap_frames": 39, "extension_frames": 306, "window_frames": 363},
        ):
            with self.assertRaises(FilmsValidationError, msg=str(bad_over)) as ctx:
                resolve_clip_continuation(362, chain_from_previous=True, raw_continuation=bad_over)
            self.assertEqual(ctx.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")
            self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(FilmsValidationError) as ctx_nf:
            validate_clip_num_frames(363, allowed_frames=CANONICAL_CLIP_NUM_FRAMES)
        self.assertEqual(ctx_nf.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

        # EC-03 Fail-Fast Precedence #2: Legacy 22f overlap -> LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED (zero silent mutation!)
        for legacy_cont in (
            {"overlap_frames": 22, "extension_frames": 119, "window_frames": 141},
            {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260},
            {"overlap_frames": 22, "extension_frames": 340, "window_frames": 362},
            {"overlap_frames": 22},
        ):
            with self.assertRaises(FilmsValidationError, msg=str(legacy_cont)) as ctx:
                resolve_clip_continuation(362, chain_from_previous=True, raw_continuation=legacy_cont)
            self.assertEqual(ctx.exception.code, "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")
            self.assertEqual(ctx.exception.status_code, 400)

        # Legacy 22f inside validate_episode_manifest, reindex_custom_clips, and compile_single_custom_clip fails fast
        c1_ok = _make_valid_clip(1, num_frames=362, chained=False)
        c2_legacy = copy.deepcopy(_make_valid_clip(2, num_frames=362, chained=True))
        c2_legacy["continuation"] = {"overlap_frames": 22, "extension_frames": 340, "window_frames": 362}
        with self.assertRaises(FilmsValidationError) as ctx_m:
            validate_episode_manifest(_make_manifest([c1_ok, c2_legacy]))
        self.assertEqual(ctx_m.exception.code, "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")

        with self.assertRaises(FilmsValidationError) as ctx_r:
            reindex_custom_clips([c1_ok, c2_legacy])
        self.assertEqual(ctx_r.exception.code, "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")

        with self.assertRaises(FilmsValidationError) as ctx_sc:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[_make_ref("hero_knight.png", kind="person")],
                situation="Walk forward.",
                num_frames=362,
                clip_index=2,
                chain_from_previous=True,
                continuation={"overlap_frames": 22, "extension_frames": 340, "window_frames": 362},
                verbatim=True,
            )
        self.assertEqual(ctx_sc.exception.code, "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")

        # EC-03 Fail-Fast Precedence #3: Non-51m extensions, bad overlap, mismatched window/tokens/types -> INVALID_RELAY_CONTINUATION_GRID
        invalid_grids: List[Any] = [
            {"overlap_frames": 39, "extension_frames": 119, "window_frames": 158},
            {"overlap_frames": 39, "extension_frames": 238, "window_frames": 277},
            {"overlap_frames": 39, "extension_frames": 340, "window_frames": 379},  # caught by #1 (>362), tested separately below
            {"overlap_frames": 40, "extension_frames": 102, "window_frames": 142},
            {"overlap_frames": 39, "extension_frames": 102, "window_frames": 142},
            {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_video_tokens": 11},
            {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_audio_tokens": 64},
            {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "seam_video_holdback_frames": 4},
            {"overlap_frames": True, "extension_frames": 102, "window_frames": 141},
            {"overlap_frames": 39, "extension_frames": 102.5, "window_frames": 141},
            "not-a-dict",
            12345,
        ]
        for bad_grid in invalid_grids:
            expected_code = (
                "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT"
                if isinstance(bad_grid, dict) and bad_grid.get("window_frames") == 379
                else "INVALID_RELAY_CONTINUATION_GRID"
            )
            with self.assertRaises(FilmsValidationError, msg=repr(bad_grid)) as ctx:
                resolve_clip_continuation(124, chain_from_previous=True, raw_continuation=bad_grid)
            self.assertEqual(ctx.exception.code, expected_code)
            self.assertEqual(ctx.exception.status_code, 400)

        # Non-Mapping non-None continuation inside manifest MUST NOT be silently dropped!
        c2_bad_type = copy.deepcopy(_make_valid_clip(2, num_frames=124, chained=True))
        c2_bad_type["continuation"] = "corrupted-string"
        with self.assertRaises(FilmsValidationError) as ctx_nt:
            validate_episode_manifest(_make_manifest([c1_ok, c2_bad_type]))
        self.assertEqual(ctx_nt.exception.code, "INVALID_RELAY_CONTINUATION_GRID")

    # ------------------------------------------------------------------
    # 3. Overlap-Aligned Chained Prompting, Exact 2.125s Cut Bounds & Middle Frame Mapping (EC-04, EC-05)
    # ------------------------------------------------------------------
    def test_03_exact_2_125s_cut_bounds_prompts_and_middle_frame_mapping(self) -> None:
        # Externalized minimax_h3_ref2va.md contains zero legacy 22f / 00:00.917 / 00:01.420 hints
        minimax_sys_prompt = load_prompt("minimax_h3_ref2va.md")
        self.assertIn("[Shot 1]", minimax_sys_prompt)
        self.assertIn("[Shot 2] At MM:SS.mmm", minimax_sys_prompt)
        self.assertNotIn("00:00.917", minimax_sys_prompt)
        self.assertNotIn("00:01.420", minimax_sys_prompt)

        # EC-04: Exact [2.125s, window_dur - 0.50s] across all 5 valid 51m extensions (including banker's-rounding trap 00:02.120!)
        for ext_f, vis_s, win_s, max_ok, max_bad in (
            (102, 4.25, 5.88, "00:05.380", "00:05.390"),
            (153, 6.38, 8.00, "00:07.500", "00:07.510"),
            (204, 8.50, 10.12, "00:09.620", "00:09.630"),
            (255, 10.62, 12.25, "00:11.750", "00:11.760"),
            (306, 12.75, 14.38, "00:13.880", "00:13.890"),
        ):
            # Exact lower boundary 00:02.125 and upper boundary pass
            validate_detailed_description_shot_timecodes(
                f"[Shot 1] Seamless continuation. [Shot 2] At 00:02.125 Action shift. [Shot 3] At {max_ok} Closing angle.",
                visible_duration_sec=vis_s,
                window_duration_sec=win_s,
                chain_from_previous=True,
                overlap_frames=39,
            )
            # Also verify canonical_vis_to_win fallback when window_duration_sec is omitted
            validate_detailed_description_shot_timecodes(
                f"[Shot 1] Seamless continuation. [Shot 2] At 00:02.125 Beat. [Shot 3] At {max_ok} End.",
                visible_duration_sec=vis_s,
                chain_from_previous=True,
                overlap_frames=39,
            )
            for bad_tc in ("00:01.800", "00:02.120", "00:02.124", max_bad, "00:14.100" if ext_f == 306 else max_bad):
                with self.assertRaises(FilmsValidationError, msg=f"ext={ext_f} bad_tc={bad_tc}") as ctx:
                    validate_detailed_description_shot_timecodes(
                        f"[Shot 1] Continue. [Shot 2] At {bad_tc} Invalid.",
                        visible_duration_sec=vis_s,
                        window_duration_sec=win_s,
                        chain_from_previous=True,
                        overlap_frames=39,
                    )
                self.assertEqual(ctx.exception.code, "INVALID_SHOT_TIMECODE")
                if bad_tc in ("00:01.800", "00:02.120", "00:02.124"):
                    self.assertIn("2.125s", str(ctx.exception))

        # Unchained [0.50s, vis_dur - 0.50s] preserved identically
        validate_detailed_description_shot_timecodes(
            "[Shot 1] Open. [Shot 2] At 00:00.500 Beat. [Shot 3] At 00:04.500 End.",
            visible_duration_sec=5.0,
            chain_from_previous=False,
        )

        # Dialogue word pacing hints scale across all 5 chained 51m extensions
        pacing_results = []
        for ext_f, nf in ((102, 124), (153, 124), (204, 243), (255, 243), (306, 362)):
            cont = resolve_clip_continuation(
                nf,
                chain_from_previous=True,
                raw_continuation={"overlap_frames": 39, "extension_frames": ext_f},
            )
            vf, dur, hint = _dialogue_word_pacing_hint(nf, chain_from_previous=True, continuation=cont)
            self.assertEqual(vf, ext_f)
            self.assertAlmostEqual(dur, clip_duration_for_frames(ext_f), places=2)
            pacing_results.append(hint)
        self.assertEqual(len(set(pacing_results)), 5, f"Expected 5 distinct pacing brackets: {pacing_results}")

        # Chained LLM prompts (compile_single_custom_clip & reroll_single_clip) emit exact 00:00.000–00:01.625 & 00:02.125
        captured: List[str] = []

        def _fake_runner(*, prompt: str, clip_index: int = 2, **_kwargs: Any) -> Dict[str, Any]:
            captured.append(prompt)
            return {
                "clip": {
                    "clip_index": clip_index,
                    "num_frames": 362,
                    "subject_definitions": ["<Subject 1> is the armored knight from <Picture 1>."],
                    "summary": "<Subject 1> continues walking down the corridor.",
                    "retention_analysis": ["<Subject 1> (appears in [Shot 1]): fully_preserved - retains likeness."],
                    "style_opening": "A candid live-action video in crisp daylight.",
                    "detailed_description": (
                        "[Shot 1] Continuing smoothly from the prior clip across the opening overlap, <Subject 1> moves forward. "
                        "[Shot 2] At 00:02.125 Medium close-up as <Subject 1> turns toward the hall."
                    ),
                    "overall_soundscape": "Boots echoing along the stone corridor.",
                    "non_diegetic_music": "N/A",
                }
            }

        prev_clip = _make_valid_clip(1, num_frames=362, chained=False, seed=8080)
        res = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[_make_ref("hero_knight.png", kind="person")],
            situation="Continue walking and look right.",
            num_frames=362,
            clip_index=2,
            chain_from_previous=True,
            previous_clip=prev_clip,
            compiler_backend="agy-local",
            agy_runner_fn=_fake_runner,
        )
        self.assertEqual(len(captured), 1)
        self.assertIn("00:00.000–00:01.625", captured[0])
        self.assertIn("00:02.125", captured[0])
        self.assertIn("13.88s", captured[0])
        self.assertNotIn("00:02.120", captured[0])
        self.assertAlmostEqual(res["clip"]["duration_sec"], 12.75, places=2)

        # reroll_single_clip LLM prompt also emits exact 00:01.625 & 00:02.125
        captured.clear()
        draft_2 = _make_manifest([prev_clip, res["clip"]], episode_id="ep_reroll_prompt_check")
        reroll_single_clip(
            {"draft": draft_2, "clip_index": 2, "backend": "agy-local", "instruction": "Tighter turn."},
            agy_runner_fn=_fake_runner,
        )
        self.assertIn("00:00.000–00:01.625", captured[0])
        self.assertIn("00:02.125", captured[0])
        self.assertIn("13.88s", captured[0])
        self.assertNotIn("00:02.120", captured[0])

        # EC-05: Middle Frame bounds [0.5, ext_vis_dur - 0.5] & exact frame_idx >= 51 mapping
        self.assertEqual(keyframe_time_to_frame_index(2.0, chain_from_previous=True), 87)
        self.assertEqual(keyframe_time_to_frame_index(0.5, chain_from_previous=True), 51)
        self.assertEqual(keyframe_time_to_frame_index(2.0, chain_from_previous=False), 48)

        for ext_f, nf, max_mid, bad_mid, exp_default in (
            (102, 124, 3.75, 3.80, 2.0),
            (153, 124, 5.88, 5.95, 3.0),
            (204, 243, 8.00, 8.05, 4.0),
            (255, 243, 10.12, 10.20, 5.5),
            (306, 362, 12.25, 12.30, 6.5),
        ):
            cont = resolve_clip_continuation(
                nf,
                chain_from_previous=True,
                raw_continuation={"overlap_frames": 39, "extension_frames": ext_f},
            )
            vis_dur = effective_clip_visible_duration_sec(nf, chain_from_previous=True, continuation=cont)
            mid_omitted = _make_ref("courtyard_mid.png", kind="set")
            mid_omitted["frame_role"] = "middle_frame"
            validated_roles = validate_clip_frame_roles(
                [mid_omitted],
                visible_duration_sec=vis_dur,
                num_frames=nf,
                chain_from_previous=True,
                continuation=cont,
            )
            self.assertAlmostEqual(validated_roles[0]["keyframe_time_sec"], exp_default, places=2)
            self.assertGreaterEqual(
                keyframe_time_to_frame_index(validated_roles[0]["keyframe_time_sec"], chain_from_previous=True),
                51,
            )

            mid_at_max = _make_ref("courtyard_mid.png", kind="set")
            mid_at_max["frame_role"] = "middle_frame"
            mid_at_max["keyframe_time_sec"] = max_mid
            validate_clip_frame_roles(
                [mid_at_max],
                visible_duration_sec=vis_dur,
                num_frames=nf,
                chain_from_previous=True,
                continuation=cont,
            )

            mid_over = _make_ref("courtyard_mid.png", kind="set")
            mid_over["frame_role"] = "middle_frame"
            mid_over["keyframe_time_sec"] = bad_mid
            with self.assertRaises(FilmsValidationError) as ctx_mid:
                validate_clip_frame_roles(
                    [mid_over],
                    visible_duration_sec=vis_dur,
                    num_frames=nf,
                    chain_from_previous=True,
                    continuation=cont,
                )
            self.assertEqual(ctx_mid.exception.code, "INVALID_KEYFRAME_TIMESTAMP")

    # ------------------------------------------------------------------
    # 4. Preserved Chaining Invariants & Unlimited Compilers
    # ------------------------------------------------------------------
    def test_04_preserved_invariants_and_unlimited_compilers(self) -> None:
        person = _make_ref("hero_knight.png", kind="person")
        start_ref = _make_ref("gate_start.png", kind="set")
        start_ref["frame_role"] = "start_frame"

        # Clip #1 chaining ban
        with self.assertRaises(FilmsValidationError) as ctx1:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[person],
                situation="Start.",
                num_frames=124,
                clip_index=1,
                chain_from_previous=True,
                verbatim=True,
            )
        self.assertEqual(ctx1.exception.code, "INVALID_CHAIN_ON_FIRST_CLIP")

        # CHAIN_START_FRAME_CONFLICT cites 39-frame latent tail
        with self.assertRaises(FilmsValidationError) as ctx_sf:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=[start_ref, person],
                situation="Continue.",
                num_frames=124,
                clip_index=2,
                chain_from_previous=True,
                verbatim=True,
            )
        self.assertEqual(ctx_sf.exception.code, "CHAIN_START_FRAME_CONFLICT")
        self.assertIn("39-frame latent tail", str(ctx_sf.exception))

        # compile_single_custom_clip preserves clip_index=30 (zero clamp to 24!) and ignores chain_run_prior_frames
        prev_29 = _make_valid_clip(29, num_frames=362, chained=True, seed=987654)
        prev_29["camera_style_id"] = "handheld_34"
        prev_29["camera_style_label"] = "Handheld 3/4"
        res_30 = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=[person],
            situation="Clip 30 continues smoothly.",
            num_frames=362,
            clip_index=30,
            chain_from_previous=True,
            previous_clip=prev_29,
            chain_run_prior_frames=5000,
            camera_style_id=None,
            camera_styles_bank=[{"id": "handheld_34", "label": "Handheld 3/4", "text": "Front 3/4 handheld view"}],
            verbatim=True,
        )
        self.assertEqual(res_30["clip"]["clip_index"], 30)
        self.assertEqual(res_30["clip"]["seed"], 987654)
        self.assertEqual(res_30["clip"]["camera_style_id"], "handheld_34")
        self.assertEqual(res_30["clip"]["continuation"]["overlap_frames"], 39)
        self.assertEqual(res_30["clip"]["continuation"]["extension_frames"], 306)
        self.assertEqual(res_30["clip"]["continuation"]["window_frames"], 345)

        # compile_verbatim_episode succeeds for 25 and 40 clips (including chained custom_clip_builder)
        subj_input = {
            "id": "refs/people/hero_knight.png",
            "object_path": "refs/people/hero_knight.png",
            "name": "hero_knight.png",
            "label": "Hero Knight",
        }
        v25 = compile_verbatim_episode(
            {
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 25,
                "subjects": [subj_input],
                "premise": "Long castle tour.",
            }
        )
        self.assertEqual(v25["clip_count"], 25)
        self.assertEqual(len(v25["clips"]), 25)

        chained_40_inputs = []
        for idx in range(1, 41):
            chained_40_inputs.append(
                {
                    "clip_index": idx,
                    "num_frames": 243,
                    "chain_from_previous": idx > 1,
                    "detailed_description": f"[Shot 1] <Subject 1> continues beat {idx} across the hall.",
                    "overall_soundscape": "Footsteps on stone.",
                    "references": [_make_ref("hero_knight.png", kind="person")],
                }
            )
        v40 = compile_verbatim_episode(
            {
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 40,
                "subjects": [subj_input],
                "clips": chained_40_inputs,
            }
        )
        self.assertEqual(v40["clip_count"], 40)
        self.assertFalse(v40["clips"][0]["chain_from_previous"])
        self.assertTrue(all(c["chain_from_previous"] for c in v40["clips"][1:]))
        self.assertEqual(len(partition_episode_render_segments(v40["clips"])), 1)

        # compile_episode_prompts succeeds for 25 clips with fake runner
        def _fake_ep_runner(*, prompt: str, **_kwargs: Any) -> Dict[str, Any]:
            return {
                "premise_summary": "25-clip continuous journey.",
                "clips": [
                    {
                        "clip_index": i,
                        "num_frames": 124,
                        "subject_definitions": ["<Subject 1> is the armored knight from <Picture 1>."],
                        "summary": f"<Subject 1> performs beat {i}.",
                        "retention_analysis": ["<Subject 1> (appears in [Shot 1]): fully_preserved - retains likeness."],
                        "style_opening": "A candid live-action video in crisp daylight.",
                        "detailed_description": f"[Shot 1] <Subject 1> moves through beat {i}.",
                        "overall_soundscape": "Boots on stone.",
                        "non_diegetic_music": "N/A",
                    }
                    for i in range(1, 26)
                ],
            }

        ep25 = compile_episode_prompts(
            {
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "clip_count": 25,
                "subjects": [subj_input],
                "premise": "25-clip adventure.",
                "backend": "agy-local",
            },
            agy_runner_fn=_fake_ep_runner,
        )
        self.assertEqual(ep25["clip_count"], 25)
        self.assertEqual(len(ep25["clips"]), 25)

        # reindex_custom_clips preserves 30-clip continuous chain without 1,440f reset, while auto-unchaining Clip #1
        raw_30 = [
            {
                "clip_index": i + 1,
                "num_frames": 362,
                "chain_from_previous": True,
                "seed": 31337 if i == 0 else (500 + i),
                "references": [copy.deepcopy(person)],
            }
            for i in range(30)
        ]
        re30 = reindex_custom_clips(raw_30)
        self.assertFalse(re30[0]["chain_from_previous"])
        self.assertIsNone(re30[0]["continuation"])
        self.assertTrue(all(c["chain_from_previous"] for c in re30[1:]))
        self.assertEqual([c["seed"] for c in re30], [31337] * 30)
        self.assertEqual([c["clip_index"] for c in re30], list(range(1, 31)))

    # ------------------------------------------------------------------
    # 5. Natural-Width >= 100 Checkpoints, Integer Sorting, Channel Prefs & GCS Store (EC-10, §4.2)
    # ------------------------------------------------------------------
    def test_05_checkpoint_helpers_integer_sorting_and_channel_manifest_upgrade(self) -> None:
        self.assertEqual(format_clip_index_token(1), "01")
        self.assertEqual(format_clip_index_token(99), "99")
        self.assertEqual(format_clip_index_token(100), "100")
        self.assertEqual(format_clip_index_token(105), "105")

        for bad_idx in (0, -1, True, False, "1"):
            with self.assertRaises(FilmsValidationError) as ctx:
                format_clip_index_token(bad_idx)  # type: ignore[arg-type]
            self.assertEqual(ctx.exception.code, "INVALID_CLIP_INDEX")

        self.assertEqual(clip_checkpoint_filename(1), "clip_01.mp4")
        self.assertEqual(clip_checkpoint_filename(99), "clip_99.mp4")
        self.assertEqual(clip_checkpoint_filename(100), "clip_100.mp4")
        self.assertEqual(clip_checkpoint_filename(100, draft=True), "draft_clip_100.mp4")
        self.assertEqual(chain_checkpoint_filename(2, 6), "chain_02_to_06.mp4")
        self.assertEqual(chain_checkpoint_filename(98, 105), "chain_98_to_105.mp4")
        self.assertEqual(chain_checkpoint_filename(98, 105, draft=True), "draft_chain_98_to_105.mp4")

        with self.assertRaises(FilmsValidationError) as ctx_ch:
            chain_checkpoint_filename(5, 5)
        self.assertEqual(ctx_ch.exception.code, "INVALID_CLIP_INDEX")

        self.assertEqual(
            relay_checkpoint_paths(105, is_terminal=False, draft=False),
            {
                "video": "relay/relay_105_video.mp4",
                "audio": "relay/relay_105_audio.flac",
                "tail_video": "relay/relay_105_tail_video.latent",
                "tail_audio": "relay/relay_105_tail_audio.latent",
            },
        )
        self.assertEqual(
            relay_checkpoint_paths(105, is_terminal=True, draft=True),
            {
                "video": "draft_relay/relay_105_video.mp4",
                "audio": "draft_relay/relay_105_audio.flac",
                "tail_video": None,
                "tail_audio": None,
            },
        )

        # Invalid/ignored filenames parse to None
        self.assertIsNone(parse_checkpoint_segment_sort_key("clip_00.mp4"))
        self.assertIsNone(parse_checkpoint_segment_sort_key("chain_05_to_03.mp4"))
        self.assertIsNone(parse_checkpoint_segment_sort_key("relay/relay_01_video.mp4"))
        self.assertIsNone(parse_checkpoint_segment_sort_key("master_ep1.mp4"))

        # EC-10: Strict numeric sorting (clip_100 after clip_99, never before clip_20)
        unsorted = [
            "clip_100.mp4",
            "clip_20.mp4",
            "clip_02.mp4",
            "chain_98_to_105.mp4",
            "clip_99.mp4",
            "master_ep_105.mp4",
            "relay/relay_01_video.mp4",
        ]
        self.assertEqual(
            sort_rendered_checkpoint_filenames(unsorted),
            ["clip_02.mp4", "clip_20.mp4", "chain_98_to_105.mp4", "clip_99.mp4", "clip_100.mp4"],
        )
        # count_covered_clips_from_checkpoints handles mixed chains + single clips accurately
        self.assertEqual(
            count_covered_clips_from_checkpoints(["clip_01.mp4", "chain_02_to_06.mp4", "clip_07.mp4", "chain_08_to_15.mp4"]),
            15,
        )

        # ChannelGCSStore.list_episodes sorts clip_100.mp4 after clip_20.mp4 and ignores relay/* subfolder
        gcs = _FakeGCSClient()
        ch_store = ChannelGCSStore(gcs)
        ep_prefix = "channels/knightcore/episodes/ep_105_list/"
        gcs.put_json(f"{ep_prefix}episode.json", {"episode_id": "ep_105_list", "channel_id": "knightcore", "clip_count": 105})
        for fname in (
            "clip_01.mp4",
            "clip_20.mp4",
            "clip_99.mp4",
            "clip_100.mp4",
            "chain_101_to_105.mp4",
            "relay/relay_101_video.mp4",
            "relay/relay_101_audio.flac",
            "relay/relay_101_tail_video.latent",
            "draft_relay/relay_101_video.mp4",
        ):
            gcs.put_bytes(f"{ep_prefix}{fname}", b"fake-bytes", content_type="application/octet-stream")
        listed = ch_store.list_episodes("knightcore")
        ep_row = next(e for e in listed if e["episode_id"] == "ep_105_list")
        self.assertEqual(
            ep_row["rendered_clips"],
            ["clip_01.mp4", "clip_20.mp4", "clip_99.mp4", "clip_100.mp4", "chain_101_to_105.mp4"],
        )
        self.assertEqual(ep_row["rendered_clip_count"], 9)  # 1, 20, 99, 100 + 101..105 (5) = 9 covered clips

        # channel.json default max_clips=None & automatic upgrade of legacy max_clips=24
        tmp_home = tempfile.mkdtemp(prefix="platodoom_fs042_prefs_")
        env = {**os.environ, "PLATODOOM_HOME": tmp_home}
        default_ch = build_default_channel_manifest("knightcore", env=env)
        self.assertEqual(default_ch["min_clips"], MIN_EPISODE_CLIPS)
        self.assertIsNone(default_ch["max_clips"])
        self.assertEqual(default_ch["seed_bank_montage_min_clips"], SEED_BANK_MONTAGE_MIN_CLIPS)
        self.assertEqual(default_ch["seed_bank_montage_max_clips"], SEED_BANK_MONTAGE_MAX_CLIPS)

        # Legacy channel.json with max_clips=24 upgrades cleanly to max_clips=None
        legacy_ch = copy.deepcopy(default_ch)
        legacy_ch["max_clips"] = 24
        legacy_ch.pop("seed_bank_montage_min_clips", None)
        legacy_ch.pop("seed_bank_montage_max_clips", None)
        gcs.put_json("channels/knightcore/channel.json", legacy_ch)
        upgraded = ch_store.read_or_init_channel_manifest("knightcore", env=env)
        self.assertIsNone(upgraded["manifest"]["max_clips"])
        self.assertEqual(upgraded["manifest"]["seed_bank_montage_min_clips"], 3)
        self.assertEqual(upgraded["manifest"]["seed_bank_montage_max_clips"], 8)

        # Seed Bank Montage preferences bounded strictly to 1..8
        saved_ok = save_channel_preferences({"default_clip_count": 8}, channel_id="knightcore", env=env)
        self.assertEqual(saved_ok["default_clip_count"], 8)
        self.assertEqual(get_channel_preferences("knightcore", env=env)["default_clip_count"], 8)
        for bad_pref in (0, 9, 25, True):
            with self.assertRaises(FilmsValidationError, msg=repr(bad_pref)) as ctx_p:
                save_channel_preferences({"default_clip_count": bad_pref}, channel_id="knightcore", env=env)
            self.assertEqual(ctx_p.exception.code, "CLIP_LIMIT_EXCEEDED")

    # ------------------------------------------------------------------
    # 6. Batch Queue & Colab Staging Unlimited Contracts (batch_queue.py, films_colab.py)
    # ------------------------------------------------------------------
    def test_06_batch_queue_105_clips_and_colab_reroll_75_contracts(self) -> None:
        bucket = "platodoom-fs042-batch-105"
        state = _FullGCSServerState(bucket)
        gcs_httpd: Optional[ThreadingHTTPServer] = None
        gcs_httpd = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            _make_full_gcs_handler(state, lambda: f"http://127.0.0.1:{gcs_httpd.server_address[1]}"),
        )
        gcs_thread = threading.Thread(target=gcs_httpd.serve_forever, daemon=True)
        gcs_thread.start()
        self.addCleanup(lambda: (gcs_httpd.shutdown(), gcs_httpd.server_close()))
        gcs_base = f"http://127.0.0.1:{gcs_httpd.server_address[1]}"

        tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs042_batch_"))
        env = {
            "PLATODOOM_CONFIG_DIR": str(tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "local-test-token",
        }
        gcs = FilmsGCSStore(
            bucket=bucket,
            project_id="986841091516",
            api_base=f"{gcs_base}/storage/v1",
            upload_api_base=f"{gcs_base}/upload/storage/v1",
            env=env,
            http_opener=urllib.request.urlopen,
        )
        ch_store = ChannelGCSStore(gcs)
        ch_store.read_or_init_channel_manifest("knightcore", env=env)
        gcs.put_bytes("refs/people/hero_knight.png", TINY_PNG_BYTES, content_type="image/png")

        clips_105 = [_make_valid_clip(i, num_frames=124, chained=(i > 1 and i % 15 != 1)) for i in range(1, 106)]
        m105 = _make_manifest(clips_105, episode_id="ep_batch_105")
        m105["watermark_enabled"] = False
        m105["post_processing"] = {"watermark": {"enabled": False}}

        enq = enqueue_studio_episode_job(ch_store, "knightcore", m105, batch_job_id="job_ep_105")
        job_doc = enq["job"]
        job_path = enq["object_path"]
        self.assertEqual(job_doc["clip_count"], 105)
        self.assertEqual(job_doc["progress"]["clip_total"], 105)

        claimed_pair = claim_next_fifo_job(gcs, "episodes", worker_id="colab-worker-fs042")
        self.assertIsNotNone(claimed_pair)
        assert claimed_pair is not None
        claimed, claimed_path = claimed_pair
        self.assertEqual(claimed_path, job_path)
        lease_token = claimed["lease"]["lease_token"]

        progressed = record_job_progress(
            gcs,
            job_path,
            lease_token=lease_token,
            state="RENDERING",
            stage="rendering",
            label="Rendering clip 105/105",
            completed_clips=[100, 20, 1, 105, 99],
            clip_current=105,
            clip_total=105,
        )
        self.assertEqual(progressed["completed_clips"], [1, 20, 99, 100, 105])
        self.assertEqual(progressed["clip_count"], 105)

        done = complete_batch_job(
            gcs,
            job_path,
            lease_token=lease_token,
            outputs={"master_object_path": "channels/knightcore/episodes/ep_batch_105/master_ep_batch_105.mp4"},
        )
        self.assertEqual(done["state"], "COMPLETED")
        self.assertEqual(done["completed_clips"], list(range(1, 106)))

        # films_colab.py stamps REROLL_CLIP = 75 cleanly without capping at 24
        nb, _, _, _ = build_configured_episode_notebook_dict(
            channel_id="knightcore",
            episode_id="ep_batch_105",
            gcs_bucket=bucket,
            render_profile="realism_30step",
            reroll_clip=75,
            repo_dir=REPO_ROOT,
        )
        all_code = "\n".join("".join(c.get("source") or []) for c in nb["cells"] if c.get("cell_type") == "code")
        self.assertIn("REROLL_CLIP = 75", all_code)

    # ------------------------------------------------------------------
    # 7. PLATODOOM WORLD & Seed Bank Montage Hard Caps Preserved (EC-09, §2.2)
    # ------------------------------------------------------------------
    def test_07_public_website_hard_lock_and_seed_bank_montage_preserved(self) -> None:
        # 1. gemini_compiler.compile_website_custom_scene_submission hard-rejects chaining, multi-clip, >362f
        person = _make_ref("hero_knight.png", kind="person")
        gcs_pub = _FakeGCSClient()
        ch_store_pub = ChannelGCSStore(gcs_pub)
        ch_store_pub.read_or_init_channel_manifest("knightcore")
        gcs_pub.put_bytes("refs/people/hero_knight.png", TINY_PNG_BYTES, content_type="image/png")

        with self.assertRaises(FilmsValidationError) as ctx_ch:
            compile_website_custom_scene_submission(
                ch_store_pub,
                {
                    "channel_id": "knightcore",
                    "visual_references": [person],
                    "situation": "Walk forward.",
                    "num_frames": 124,
                    "chain_from_previous": True,
                },
            )
        self.assertEqual(ctx_ch.exception.code, "PUBLIC_CHAINING_NOT_SUPPORTED")

        with self.assertRaises(FilmsValidationError) as ctx_mc:
            compile_website_custom_scene_submission(
                ch_store_pub,
                {
                    "channel_id": "knightcore",
                    "visual_references": [person],
                    "situation": "Walk forward.",
                    "num_frames": 124,
                    "clips": [{"situation": "Clip 1"}, {"situation": "Clip 2"}],
                },
            )
        self.assertEqual(ctx_mc.exception.code, "PUBLIC_CHAINING_NOT_SUPPORTED")

        with self.assertRaises(FilmsValidationError) as ctx_over:
            compile_website_custom_scene_submission(
                ch_store_pub,
                {
                    "channel_id": "knightcore",
                    "visual_references": [person],
                    "situation": "Walk forward.",
                    "num_frames": 363,
                },
            )
        self.assertEqual(ctx_over.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

        # 2. Live WebApiHTTPServer POST /api/submissions/scene hard-rejects EC-09 payloads
        bucket = "platodoom-fs042-webapi-lock"
        state = _FullGCSServerState(bucket)
        gcs_httpd: Optional[ThreadingHTTPServer] = None
        gcs_httpd = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            _make_full_gcs_handler(state, lambda: f"http://127.0.0.1:{gcs_httpd.server_address[1]}"),
        )
        gcs_thread = threading.Thread(target=gcs_httpd.serve_forever, daemon=True)
        gcs_thread.start()
        self.addCleanup(lambda: (gcs_httpd.shutdown(), gcs_httpd.server_close()))
        gcs_base = f"http://127.0.0.1:{gcs_httpd.server_address[1]}"

        tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs042_web_"))
        env = {
            "PLATODOOM_CONFIG_DIR": str(tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "local-test-token",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyFakeWebApiKey000123",
        }
        gcs_web = FilmsGCSStore(
            bucket=bucket,
            project_id="986841091516",
            api_base=f"{gcs_base}/storage/v1",
            upload_api_base=f"{gcs_base}/upload/storage/v1",
            env=env,
            http_opener=urllib.request.urlopen,
        )
        ch_store_web = ChannelGCSStore(gcs_web)
        seed_starter_gcs_assets(gcs_web, ensure_public_read=True)
        service = WebApiService(
            gcs_store=gcs_web,
            channel_store=ch_store_web,
            config={"bucket": bucket, "allowed_origins": ["https://platodoom.world"]},
            env=env,
            orchestrator_trigger_fn=lambda *, queue_kind=None: {"ok": True, "triggered": True, "queue_kind": queue_kind},
        )
        web_srv = WebApiHTTPServer(("127.0.0.1", 0), service, allowed_origins=["https://platodoom.world"], quiet=True)
        web_thread = threading.Thread(target=web_srv.serve_forever, daemon=True)
        web_thread.start()
        self.addCleanup(lambda: (web_srv.shutdown(), web_srv.server_close()))
        web_base = f"http://127.0.0.1:{web_srv.server_address[1]}"

        for bad_payload, exp_code in (
            (
                {
                    "channel_id": "knightcore",
                    "situation": "Chain attempt",
                    "num_frames": 243,
                    "chain_from_previous": True,
                    "visual_references": [person],
                },
                "PUBLIC_CHAINING_NOT_SUPPORTED",
            ),
            (
                {
                    "channel_id": "knightcore",
                    "situation": "Multi-clip attempt",
                    "num_frames": 124,
                    "clips": [{"situation": "A"}, {"situation": "B"}],
                    "visual_references": [person],
                },
                "PUBLIC_CHAINING_NOT_SUPPORTED",
            ),
            (
                {
                    "channel_id": "knightcore",
                    "situation": "Over 15s attempt",
                    "num_frames": 480,
                    "visual_references": [person],
                },
                "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT",
            ),
        ):
            status, _, raw_body = _http_request(
                f"{web_base}/api/submissions/scene",
                method="POST",
                body=json.dumps(bad_payload).encode("utf-8"),
                headers={"Origin": "https://platodoom.world", "Content-Type": "application/json"},
            )
            self.assertEqual(status, 400, msg=raw_body)
            self.assertEqual(json.loads(raw_body.decode("utf-8"))["code"], exp_code)

        # 3. Seed Bank Montage bounds & legacy frame grid untouched
        self.assertEqual(SEED_BANK_MONTAGE_MIN_CLIPS, 3)
        self.assertEqual(SEED_BANK_MONTAGE_MAX_CLIPS, 8)
        self.assertEqual(DEFAULT_EPISODE_CLIPS, 6)
        self.assertEqual(LEGACY_MONTAGE_CLIP_NUM_FRAMES, (56, 73, 90, 107, 124))
        self.assertEqual(MAX_CLIP_NUM_FRAMES, 362)
        montage_clips = [_make_valid_clip(i, num_frames=73, chained=False) for i in range(1, 7)]
        val_montage = validate_episode_manifest(
            _make_manifest(montage_clips, episode_id="ep_montage_ok", mode="multi_scenario_montage")
        )
        self.assertEqual(val_montage["clip_count"], 6)


if __name__ == "__main__":
    unittest.main()
