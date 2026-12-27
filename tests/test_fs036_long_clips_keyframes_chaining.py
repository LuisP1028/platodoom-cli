"""
Comprehensive Verification Suite for FS-036:
  - 15-Second Native MiniMax-H3 Clips (`5s=124f`, `10s=243f`, `15s=362f`, `<= 362f` trained ceiling)
  - Per-Image Keyframe Bridging (`reference`, `start_frame`, `middle_frame` + `keyframe_time_sec`, `end_frame`)
  - Seamless Native Latent-Tail Clip Chaining (`chain_from_previous`, `<= 1,440f` / 60s run cap, local Studio exclusive)
  - Official 6-Section Ref2VA Grammar Across All 4 Compilers (`agy-local`, `qwen3.8-27b`, `gemini`, Verbatim)
  - `[Shot N] At MM:SS.mmm` Monotonic Timecode Guard (`INVALID_SHOT_TIMECODE`)
  - Live HTTP E2E on `FilmsLocalServer` & `WebApiHTTPServer` (both `/api/web/submit/scene` and `/api/submissions/scene`)
  - Colab Episode Notebooks (Engine, Turbo8, Batch): AST, Kernel Probe, 3-Tier VRAM Precision Matrix,
    Host-RAM Pre-Flight Gate, Native Single-Graph Chaining Topology, Conditional Context Windows,
    Bounded `/history/` Poll Retry + Dynamic `SaveVideo` Lookup, Segment Crash-Resume & Live FFmpeg Stitcher.
"""

from __future__ import annotations

import ast
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
import types
from typing import Any, Dict, List, Optional, Tuple
import unittest
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent

from platodoom.channels import (
    CANONICAL_CLIP_NUM_FRAMES,
    CHAIN_CONTINUATION_PRESETS,
    CONTINUATION_OVERLAP_FRAMES,
    LEGACY_MONTAGE_CLIP_NUM_FRAMES,
    MAX_CLIP_NUM_FRAMES,
    ChannelGCSStore,
    build_expected_summary_task_tags,
    compute_visual_slot_layout,
    default_middle_keyframe_sec,
    effective_clip_visible_duration_sec,
    effective_clip_visible_frames,
    format_ref2va_prompt,
    normalize_voice_references,
    partition_episode_render_segments,
    resolve_clip_continuation,
    resolve_render_profile,
    validate_clip_frame_roles,
    validate_clip_num_frames,
    validate_detailed_description_shot_timecodes,
    validate_episode_manifest,
    validate_ref2va_prompt,
)
from platodoom.episode_compiler import (
    compile_single_custom_clip,
    reindex_custom_clips,
    reroll_single_clip,
)
from platodoom.films import FilmsLocalServer, FilmsValidationError, _SESSION_COOKIE_NAME, _render_studio_html
from platodoom.films_colab import (
    _align_manifest_for_target_profile,
    build_configured_batch_notebook_dict,
)
from platodoom.gcs_storage import FilmsGCSStore
from platodoom.visual_styles import (
    build_default_retention_explanation,
    resolve_effective_visual_retention,
)
from platodoom.web_api import WebApiHTTPServer, WebApiService
from server.seed_starter_assets import seed_starter_gcs_assets

from tests.test_fs028_visual_styles_and_zero_lora import TINY_PNG_BYTES, _FakeGCSClient
from tests.test_fs030_visual_retention_controls import _http_json, _make_ref, _make_voice
from tests.test_web_api import _FullGCSServerState, _http_request, _make_full_gcs_handler


TINY_WAV_BYTES = (
    b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
    b"\x80>\x00\x00\x00}\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
)

NOTEBOOK_PATHS = {
    "engine": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
    "turbo8": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "batch": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb",
}


def _extract_notebook_defs(nb_path: Path, cell_idx: int, names: List[str], extra_globals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """AST-extract specific FunctionDef/ClassDef/Assign symbols from a notebook code cell into an isolated namespace."""
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    src = "".join(nb["cells"][cell_idx]["source"])
    tree = ast.parse(src)
    wanted = set(names)
    selected_nodes: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in wanted:
            selected_nodes.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(
                t in wanted
                or t.startswith("_WM_")
                or t in {
                    "VIDEO_VAE_FILES",
                    "MAX_VOICE_REFS_PER_CLIP",
                    "MAX_MIXED_REFS_PER_CLIP",
                    "MAX_CLIP_NUM_FRAMES",
                    "CONTINUATION_OVERLAP_FRAMES",
                    "LEGACY_CONTINUATION_OVERLAP_FRAMES",
                    "CONTINUATION_OVERLAP_VIDEO_TOKENS",
                    "CONTINUATION_OVERLAP_AUDIO_TOKENS",
                    "CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES",
                    "CONTINUATION_EXTENSION_STRIDE_FRAMES",
                    "VALID_CHAIN_EXTENSION_FRAMES",
                    "LEGACY_CHAIN_EXTENSION_FRAMES",
                    "MIN_RELAY_HOST_RAM_GB",
                    "RELAY_AUDIO_SAMPLE_RATE",
                    "RELAY_AUDIO_CHANNELS",
                    "RELAY_AUDIO_SAMPLES_PER_TOKEN",
                    "RELAY_VIDEO_MAX_CRF",
                    "CHAIN_CONTINUATION_PRESETS",
                }
                for t in targets
            ):
                selected_nodes.append(node)
    mod = ast.Module(body=selected_nodes, type_ignores=[])
    ast.fix_missing_locations(mod)
    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
        "json": json,
        "time": time,
        "math": __import__("math"),
        "shutil": __import__("shutil"),
        "subprocess": subprocess,
        "urllib": __import__("urllib.request"),
        "http": __import__("http.client"),
        "Path": Path,
        "Any": Any,
        "Dict": Dict,
        "List": List,
        "Optional": Optional,
        "Tuple": Tuple,
        "DIFFUSION_FILES": {
            "bf16": "diffusion_models/minimax-h3-ref2va-pruned-bf16.safetensors",
            "int8_convrot": "diffusion_models/minimax-h3-ref2va-pruned-int8-convrot.safetensors",
            "w6a8": "diffusion_models/minimax-h3-ref2va-pruned-w6a8.safetensors",
            "fp8_scaled": "diffusion_models/minimax-h3-ref2va-pruned-fp8-scaled.safetensors",
        },
        "ACTIVE_PRECISION": "int8_convrot",
        "TEXT_ENCODER_FILE": "text_encoders/qwen_3_4b_minimax.safetensors",
        "VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_fp16.safetensors",
        "ACTIVE_VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_fp16.safetensors",
        "VIDEO_VAE_BF16_FILE": "vae/minimax_h3_video_vae_bf16.safetensors",
        "VIDEO_VAE_FP16_FILE": "vae/minimax_h3_video_vae_fp16.safetensors",
        "AUDIO_VAE_FILE": "vae/minimax_h3_audio_vae.safetensors",
        "REALISM_LORA_REPO": "kijai/minimax-h3-loras",
        "REALISM_LORA_FILENAME": "minimax_h3_realism_lora.safetensors",
        "REALISM_LORA_REL": "loras/minimax_h3_realism_lora.safetensors",
        "REF2VA_TURBO_LORA": "loras/minimax_h3_ref2va_turbo8.safetensors",
        "REALISM_LORA_FILE": "loras/minimax_h3_realism_lora.safetensors",
        "TURBO_LORA_FILE": "loras/minimax_h3_ref2va_turbo8.safetensors",
        "TURBO_STRENGTH": 1.0,
        "TURBO_SIGMAS": "1.0,0.9375,0.833333,0.708333,0.5625,0.416667,0.25,0.125,0.0",
        "SAMPLER": "euler",
        "SCHEDULER": "simple",
        "STEPS": 8,
        "SHIFT_VIDEO": 12.0,
        "SHIFT_AUDIO": 3.0,
        "VIDEO_CRF": 18.0,
        "COMFY_URL": "http://127.0.0.1:8188",
        "COMFY_DIR": "/tmp/comfy_fake",
        "VRAM_GB": 40.0,
    }
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(mod, str(nb_path), "exec"), ns)
    return ns


def _synthesize_mp4(path: Path, duration_sec: float, freq_hz: int = 440, color: str = "blue") -> None:
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"color=c={color}:s=320x240:r=24:d={duration_sec:.3f}",
        "-f", "lavfi", "-i", f"sine=frequency={freq_hz}:sample_rate=48000:duration={duration_sec:.3f}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ac", "2", "-ar", "48000",
        "-shortest", str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg synthesize failed: {proc.stderr}")


def _make_keyframe_ref(
    name: str,
    *,
    kind: str = "set",
    frame_role: str = "reference",
    keyframe_time_sec: Optional[float] = None,
    retention_mode: str = "auto",
) -> Dict[str, Any]:
    ref = _make_ref(name, kind=kind, retention_mode=retention_mode)
    ref["frame_role"] = frame_role
    if keyframe_time_sec is not None:
        ref["keyframe_time_sec"] = keyframe_time_sec
    return ref


def _seed_knightcore_store(gcs: _FakeGCSClient) -> Tuple[ChannelGCSStore, Dict[str, Any]]:
    ch_store = ChannelGCSStore(gcs)
    bundle = ch_store.read_or_init_channel_manifest("knightcore")
    gcs.put_bytes("refs/people/hero_knight.png", TINY_PNG_BYTES, content_type="image/png")
    gcs.put_bytes("refs/sets/gate_start.png", TINY_PNG_BYTES, content_type="image/png")
    gcs.put_bytes("refs/sets/courtyard_mid.png", TINY_PNG_BYTES, content_type="image/png")
    gcs.put_bytes("refs/sets/keep_end.png", TINY_PNG_BYTES, content_type="image/png")
    gcs.put_bytes("refs/styles/ps2_style.png", TINY_PNG_BYTES, content_type="image/png")
    gcs.put_bytes("refs/voices/knight_voice.wav", TINY_WAV_BYTES, content_type="audio/wav")
    return ch_store, bundle["manifest"]


# ==============================================================================
# §7.1 Frame Grid, Trained Ceiling (<= 362f) & Chaining Cumulative Cap (<= 1,440f)
# ==============================================================================

class TestFS036FrameGridAndChainingMath(unittest.TestCase):
    def test_canonical_and_legacy_frame_grid_and_ceiling_rejection(self) -> None:
        self.assertEqual(CANONICAL_CLIP_NUM_FRAMES, (124, 243, 362))
        self.assertEqual(LEGACY_MONTAGE_CLIP_NUM_FRAMES, (56, 73, 90, 107, 124))
        self.assertEqual(MAX_CLIP_NUM_FRAMES, 362)
        self.assertEqual(CONTINUATION_OVERLAP_FRAMES, 39)

        for f in (124, 243, 362):
            self.assertEqual(validate_clip_num_frames(f, allowed_frames=CANONICAL_CLIP_NUM_FRAMES), f)

        # Legacy montage frames accepted in manifest validation, rejected under canonical presets
        all_valid = tuple(sorted(set(CANONICAL_CLIP_NUM_FRAMES) | set(LEGACY_MONTAGE_CLIP_NUM_FRAMES)))
        for f in (56, 73, 90, 107):
            self.assertEqual(validate_clip_num_frames(f, allowed_frames=all_valid), f)
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_clip_num_frames(f, allowed_frames=CANONICAL_CLIP_NUM_FRAMES)
            self.assertEqual(ctx.exception.code, "INVALID_NUM_FRAMES")
            self.assertEqual(ctx.exception.status_code, 400)

        # Trained ceiling (> 362) MUST hard-fail with CLIP_DURATION_EXCEEDS_TRAINED_LIMIT (never silently clamp!)
        for over in (363, 379, 480, 720):
            for allowed in (all_valid, CANONICAL_CLIP_NUM_FRAMES):
                with self.assertRaises(FilmsValidationError) as ctx:
                    validate_clip_num_frames(over, allowed_frames=allowed)
                self.assertEqual(ctx.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")
                self.assertEqual(ctx.exception.status_code, 400)

    def test_continuation_window_math_and_overflow_rejection(self) -> None:
        self.assertEqual(
            resolve_clip_continuation(124, chain_from_previous=True),
            {
                "overlap_frames": 39,
                "extension_frames": 102,
                "window_frames": 141,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
        )
        self.assertEqual(
            resolve_clip_continuation(243, chain_from_previous=True),
            {
                "overlap_frames": 39,
                "extension_frames": 204,
                "window_frames": 243,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
        )
        self.assertEqual(
            resolve_clip_continuation(362, chain_from_previous=True),
            {
                "overlap_frames": 39,
                "extension_frames": 306,
                "window_frames": 345,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
        )
        self.assertIsNone(resolve_clip_continuation(362, chain_from_previous=False))

        self.assertAlmostEqual(effective_clip_visible_duration_sec(124, chain_from_previous=True), 4.25, places=2)
        self.assertAlmostEqual(effective_clip_visible_duration_sec(243, chain_from_previous=True), 8.50, places=2)
        self.assertAlmostEqual(effective_clip_visible_duration_sec(362, chain_from_previous=True), 12.75, places=2)
        self.assertEqual(effective_clip_visible_frames(362, chain_from_previous=True), 306)

        # Raw continuation with overlap + extension = 39 + 357 = 396 > 362 -> CLIP_DURATION_EXCEEDS_TRAINED_LIMIT
        with self.assertRaises(FilmsValidationError) as ctx:
            resolve_clip_continuation(
                362,
                chain_from_previous=True,
                raw_continuation={"overlap_frames": 39, "extension_frames": 357},
            )
        self.assertEqual(ctx.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

    def test_chain_run_1440f_cap_and_24_clip_manifest_validation_latency(self) -> None:
        ref = _make_ref("hero_knight.png", kind="person")

        def _make_clip(idx: int, *, num_frames: int = 362, chained: bool = False) -> Dict[str, Any]:
            cont = resolve_clip_continuation(num_frames, chain_from_previous=chained)
            vis_dur = effective_clip_visible_duration_sec(num_frames, chain_from_previous=chained, continuation=cont)
            prompt = format_ref2va_prompt(
                references=[copy.deepcopy(ref)],
                voice_references=[],
                subject_definitions=["<Subject 1> is the armored knight from <Picture 1>."],
                summary="<Subject 1> strides forward through the courtyard.",
                retention_analysis=["<Subject 1> (appears in [Shot 1]): fully_preserved - retains likeness."],
                style_opening="A candid live-action video in crisp daylight.",
                detailed_description=(
                    "[Shot 1] Continuing smoothly from the prior clip's final frame, <Subject 1> walks forward across the cobbles."
                    if chained else
                    "[Shot 1] Medium shot of <Subject 1> walking across the cobbles."
                ),
                overall_soundscape="Footsteps on wet stone and distant wind.",
                non_diegetic_music="N/A",
                chain_from_previous=chained,
                visible_duration_sec=vis_dur,
            )
            clip: Dict[str, Any] = {
                "clip_index": idx,
                "num_frames": num_frames,
                "duration_sec": vis_dur,
                "seed": 100 + idx,
                "dialogue_mode": "non_verbal_only",
                "chain_from_previous": chained,
                "continuation": cont,
                "prompt": prompt,
                "references": [copy.deepcopy(ref)],
                "voice_references": [],
            }
            return clip

        def _manifest_for(clips: List[Dict[str, Any]], *, mode: str = "custom_clip_builder") -> Dict[str, Any]:
            return {
                "episode_id": "ep_fs036_chain_test",
                "channel_id": "knightcore",
                "episode_mode": mode,
                "video_spec": {"width": 768, "height": 1344, "fps": 24, "num_frames": clips[0]["num_frames"]},
                "clips": clips,
            }

        # 4 chained 15s clips: 362 + 306*3 = 1,280f -> PASS
        clips_4 = [_make_clip(1, chained=False)] + [_make_clip(i, chained=True) for i in (2, 3, 4)]
        validate_episode_manifest(_manifest_for(clips_4))

        # FS-042: 5+ continuous chained 15s clips (362 + 306*4 = 1,586f > old 1,440f cap) now validate cleanly!
        clips_5_long = clips_4 + [_make_clip(5, chained=True)]
        validate_episode_manifest(_manifest_for(clips_5_long))
        segs_5 = partition_episode_render_segments(clips_5_long)
        self.assertEqual(len(segs_5), 1)
        self.assertEqual(segs_5[0]["checkpoint_filename"], "chain_01_to_05.mp4")
        self.assertEqual(segs_5[0]["total_visible_frames"], 1586)

        # 24 clips structured as six 4-clip continuous chain runs (each 1,280f, unchained boundary resets run)
        clips_24: List[Dict[str, Any]] = []
        for idx in range(1, 25):
            is_chained = ((idx - 1) % 4) != 0
            clips_24.append(_make_clip(idx, chained=is_chained))
        m24 = _manifest_for(clips_24)
        t0 = time.perf_counter()
        validate_episode_manifest(m24)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 20.0, f"24-clip manifest validation took {elapsed_ms:.2f}ms (budget <= 20ms)")

        segs = partition_episode_render_segments(clips_24)
        self.assertEqual(len(segs), 6)
        self.assertEqual(segs[0]["checkpoint_filename"], "chain_01_to_04.mp4")
        self.assertEqual(segs[0]["total_visible_frames"], 1280)
        self.assertEqual(segs[-1]["checkpoint_filename"], "chain_21_to_24.mp4")

        # Legacy Seed Bank Montage 73f clip still validates cleanly
        legacy_clip = _make_clip(1, num_frames=73, chained=False)
        validate_episode_manifest(_manifest_for([legacy_clip], mode="multi_scenario_montage"))


# ==============================================================================
# §7.2 Official Ref2VA Grammar Across All 4 Compilers & Timecode Guard
# ==============================================================================

class TestFS036Ref2VAGrammarAndAllFourCompilers(unittest.TestCase):
    def test_interleaved_template_a_and_pure_keyframe_bridge_and_voice_slot_decoupling(self) -> None:
        # Interleaved Template A: P1=start_frame, P2=person reference (-> <Subject 1>), P3=middle_frame @ 7.5s, P4=end_frame
        refs_a = [
            _make_keyframe_ref("gate_start.png", kind="set", frame_role="start_frame"),
            _make_keyframe_ref("hero_knight.png", kind="person", frame_role="reference"),
            _make_keyframe_ref("courtyard_mid.png", kind="set", frame_role="middle_frame", keyframe_time_sec=7.5),
            _make_keyframe_ref("keep_end.png", kind="set", frame_role="end_frame"),
        ]
        layout_a = compute_visual_slot_layout(refs_a)
        self.assertEqual(layout_a["subject_count"], 1)
        self.assertEqual(layout_a["pic_to_subject"], {2: 1})
        self.assertEqual(layout_a["keyframe_pic_slots"], [1, 3, 4])

        # Voice ref targeting person at Picture 2 MUST bind to <Subject 1> (NOT <Subject 2>!)
        v_raw = _make_voice("knight_voice.wav")
        v_raw["target_ref_path"] = "refs/people/hero_knight.png"
        vrefs = normalize_voice_references([v_raw], visual_references=refs_a)
        self.assertEqual(vrefs[0]["target_subject_slot"], 1)

        # Auto retention on pinned keyframes defaults to fully_preserved without raw-photo stylized warning
        ret_info = resolve_effective_visual_retention(
            {"kind": "set", "frame_role": "start_frame", "retention_mode": "auto", "provenance": "raw_photo"},
            {"preset_id": "low_poly_ps2", "is_stylized": True},
        )
        self.assertEqual(ret_info["locked_marker"], "fully_preserved")
        self.assertIsNone(ret_info["high_conflict_advisory"])
        expl = build_default_retention_explanation(kind="set", marker="fully_preserved", frame_role="start_frame").lower()
        self.assertIn("opening framing", expl)
        self.assertIn("first frame", expl)

        prompt_a = format_ref2va_prompt(
            references=refs_a,
            voice_references=vrefs,
            subject_definitions=[
                "<Picture 1> is the opening start frame showing the rainy castle gate.",
                "<Subject 1> is the armored knight from <Picture 2>.",
                "<Picture 3> is the middle keyframe showing the lit stone courtyard at 7.5s.",
                "<Picture 4> is the closing end frame showing the vaulted throne doors.",
                "<Audio 1> is the vocal timbre reference for <Subject 1> (S1), speaking English.",
            ],
            summary="<Subject 1> marches from the gate through the courtyard to the throne doors using <Audio 1>.",
            retention_analysis=[
                "<Picture 1> (appears in [Shot 1]): fully_preserved - anchors the exact opening frame.",
                "<Subject 1> (appears in [Shot 1]): fully_preserved - preserves facial likeness and armor.",
                "<Picture 3> (appears in [Shot 2]): fully_preserved - locks the exact mid-clip visual state.",
                "<Picture 4> (appears in [Shot 3]): fully_preserved - locks the exact closing frame.",
                "<Audio 1>: reference - guides vocal timbre of <Subject 1> without copying original audio.",
            ],
            style_opening="A candid live-action cinematic video with crisp natural lighting.",
            detailed_description=(
                "[Shot 1] Wide tracking shot where the shot begins from <Picture 1>. <Subject 1> (S1), using the voice timbre from <Audio 1>, calls out, <d>[English] Open the inner gate before the storm breaks.</d> "
                "[Shot 2] At 00:05.000 Medium dolly shot where the shot's keyframe corresponds to <Picture 3> as <Subject 1> crosses the wet courtyard. "
                "[Shot 3] At 00:10.500 Tight push-in where the shot ends on <Picture 4> as the iron doors slam open."
            ),
            overall_soundscape="Heavy rain on armor, splashing boots, and creaking iron gates.",
            non_diegetic_music="N/A",
            chain_from_previous=False,
            visible_duration_sec=15.08,
        )
        self.assertIn("[reference generation + keyframe completion + audio reference]", prompt_a)
        validate_ref2va_prompt(
            prompt_a,
            refs_a,
            voice_references=vrefs,
            dialogue_mode="dialogue_allowed",
            chain_from_previous=False,
            visible_duration_sec=15.08,
        )

        # Pure keyframe bridge (S = 0): P1=start_frame + P2=end_frame, zero <Subject N> tags, [keyframe completion]
        refs_bridge = [
            _make_keyframe_ref("gate_start.png", kind="set", frame_role="start_frame"),
            _make_keyframe_ref("keep_end.png", kind="set", frame_role="end_frame"),
        ]
        layout_bridge = compute_visual_slot_layout(refs_bridge)
        self.assertEqual(layout_bridge["subject_count"], 0)
        prompt_bridge = format_ref2va_prompt(
            references=refs_bridge,
            voice_references=[],
            subject_definitions=[
                "<Picture 1> is the opening start frame showing the foggy gate.",
                "<Picture 2> is the closing end frame showing the sunlit keep.",
            ],
            summary="Smooth camera transition from the foggy gate to the sunlit keep.",
            retention_analysis=[
                "<Picture 1> (appears in [Shot 1]): fully_preserved - anchors the exact opening frame.",
                "<Picture 2> (appears in [Shot 1]): fully_preserved - locks the exact closing frame.",
            ],
            style_opening="A crisp live-action architectural tracking shot.",
            detailed_description="[Shot 1] Continuous drone glide where the shot begins from <Picture 1>, drifts smoothly upward through clearing mist, and the shot ends on <Picture 2>.",
            overall_soundscape="Gentle wind sweeping across ancient stone towers.",
            non_diegetic_music="N/A",
            chain_from_previous=False,
            visible_duration_sec=10.12,
        )
        self.assertIn("[keyframe completion]", prompt_bridge)
        self.assertNotIn("<Subject ", prompt_bridge)
        validate_ref2va_prompt(
            prompt_bridge,
            refs_bridge,
            voice_references=[],
            dialogue_mode="non_verbal_only",
            chain_from_previous=False,
            visible_duration_sec=10.12,
        )

    def test_shot_timecode_validation_matrix(self) -> None:
        # Valid 15s (15.08s)
        validate_detailed_description_shot_timecodes(
            "[Shot 1] Opening beat. [Shot 2] At 00:05.000 Mid beat. [Shot 3] At 00:10.500 Closing beat.",
            visible_duration_sec=15.08,
        )
        bad_cases = [
            "[Shot 1] At 00:00.000 Shot 1 must not carry a timestamp.",
            "[Shot 1] Start. [Shot 3] At 00:05.000 Skipped shot 2.",
            "[Shot 1] Start. [Shot 2] At 5.0s Malformed timecode.",
            "[Shot 1] Start. [Shot 2] At 00:06.000 Mid. [Shot 3] At 00:04.000 Non-monotonic.",
            "[Shot 1] Start. [Shot 2] At 00:14.800 Less than 0.50s remaining.",
            "[Shot 1] Start. [Shot 2] At 00:16.000 Exceeds clip duration.",
        ]
        for desc in bad_cases:
            with self.assertRaises(FilmsValidationError, msg=desc) as ctx:
                validate_detailed_description_shot_timecodes(desc, visible_duration_sec=15.08)
            self.assertEqual(ctx.exception.code, "INVALID_SHOT_TIMECODE")

    def test_all_four_compilers_and_verbatim_latency_and_reroll_continuity(self) -> None:
        gcs = _FakeGCSClient()
        ch_store, ch_manifest = _seed_knightcore_store(gcs)
        prev_clip = {
            "clip_index": 1,
            "num_frames": 362,
            "prompt": (
                "subject_definitions:\n<Subject 1> is the knight from <Picture 1>.\n\n"
                "summary:\n[reference generation] <Subject 1> enters the courtyard.\n\n"
                "retention_analysis:\n<Subject 1> (appears in [Shot 1]): fully_preserved - retains armor.\n\n"
                "detailed_description:\nA candid live-action video.\n[Shot 1] <Subject 1> halts beside the fountain with torch raised.\n\n"
                "overall_soundscape:\nCrackling fire and splashing water.\n\n"
                "non_diegetic_music:\nN/A"
            ),
        }
        chained_refs = [
            _make_keyframe_ref("hero_knight.png", kind="person", frame_role="reference"),
            _make_keyframe_ref("courtyard_mid.png", kind="set", frame_role="middle_frame", keyframe_time_sec=7.0),
            _make_keyframe_ref("keep_end.png", kind="set", frame_role="end_frame"),
        ]
        vref = _make_voice("knight_voice.wav")
        vref["target_ref_path"] = "refs/people/hero_knight.png"

        # 1. Verbatim compiler (<= 200ms latency) on Template B chained 15s (14.17s visible)
        t0 = time.perf_counter()
        v_res = compile_single_custom_clip(
            channel_id="knightcore",
            channel_manifest=ch_manifest,
            clip_index=2,
            visual_references=chained_refs,
            voice_references=[vref],
            situation="Continuing directly from the fountain, <Subject 1> sprints past the brazier and reaches the keep doors.",
            num_frames=362,
            dialogue_mode="dialogue_allowed",
            chain_from_previous=True,
            previous_clip=prev_clip,
            verbatim=True,
            strict_canonical_frames=True,
        )
        v_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(v_ms, 200.0, f"Verbatim compile took {v_ms:.2f}ms (budget <= 200ms)")
        self.assertTrue(v_res["clip"]["chain_from_previous"])
        self.assertEqual(
            v_res["clip"]["continuation"],
            {
                "overlap_frames": 39,
                "extension_frames": 306,
                "window_frames": 345,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
        )
        self.assertAlmostEqual(v_res["clip"]["duration_sec"], 12.75, places=2)
        self.assertIn("[video continuation + reference generation + keyframe completion + audio reference]", v_res["clip"]["prompt"])

        # 2. All 3 LLM backends (`agy-local`, `qwen3.8-27b`, `gemini`) verify Template B + continuity injection
        captured_prompts: List[str] = []

        def _fake_clip_payload() -> Dict[str, Any]:
            return {
                "clip_index": 2,
                "num_frames": 362,
                "subject_definitions": [
                    "<Subject 1> is the armored knight from <Picture 1>.",
                    "<Picture 2> is the middle keyframe showing the lit courtyard at 7.0s.",
                    "<Picture 3> is the closing end frame showing the keep doors.",
                    "<Audio 1> is the vocal timbre reference for <Subject 1> (S1), speaking English.",
                ],
                "summary": "<Subject 1> continues from the fountain across the courtyard to the keep doors using <Audio 1>.",
                "retention_analysis": [
                    "<Subject 1> (appears in [Shot 1]): fully_preserved - retains likeness and armor.",
                    "<Picture 2> (appears in [Shot 2]): fully_preserved - locks mid-clip keyframe.",
                    "<Picture 3> (appears in [Shot 3]): fully_preserved - locks closing end frame.",
                    "<Audio 1>: reference - guides vocal timbre of <Subject 1>.",
                ],
                "style_opening": "A candid live-action video with warm torchlight.",
                "detailed_description": (
                    "[Shot 1] Continuing smoothly from the prior clip's closing frame beside the fountain, <Subject 1> (S1), using the voice timbre from <Audio 1>, shouts, <d>[English] Hold the courtyard line right now.</d> "
                    "[Shot 2] At 00:05.000 Tracking shot where the shot's keyframe corresponds to <Picture 2> as sparks swirl around <Subject 1>. "
                    "[Shot 3] At 00:10.000 Final push where the shot ends on <Picture 3> at the heavy doors."
                ),
                "overall_soundscape": "Crackling torches, heavy boots on wet stone, and wind.",
                "non_diegetic_music": "N/A",
            }

        def _fake_agy_runner(*, prompt: str, **_kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(prompt)
            return {"clip": _fake_clip_payload()}

        def _fake_qwen_client(*, messages: List[Dict[str, Any]], **_kwargs: Any) -> Dict[str, Any]:
            user_msgs = [str(m.get("content") or "") for m in messages if m.get("role") == "user"]
            captured_prompts.append("\n".join(user_msgs))
            return {"clip": _fake_clip_payload()}

        def _fake_genai_client(*, system_prompt: str, user_prompt: str, **_kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(user_prompt)
            return {"clip": _fake_clip_payload()}

        for backend, kw in (
            ("agy-local", {"agy_runner_fn": _fake_agy_runner}),
            ("qwen3.8-27b", {"qwen_client_fn": _fake_qwen_client}),
            ("gemini", {"genai_client_fn": _fake_genai_client, "env": {"PLATODOOM_GEMINI_API_KEY": "AIzaSyFakeTestKey000123"}}),
        ):
            captured_prompts.clear()
            res = compile_single_custom_clip(
                channel_id="knightcore",
                channel_manifest=ch_manifest,
                clip_index=2,
                visual_references=chained_refs,
                voice_references=[vref],
                situation="Continue from fountain to keep doors.",
                num_frames=362,
                dialogue_mode="dialogue_allowed",
                chain_from_previous=True,
                previous_clip=prev_clip,
                compiler_backend=backend,
                strict_canonical_frames=True,
                **kw,
            )
            self.assertEqual(len(captured_prompts), 1)
            self.assertIn("PRECEDING CLIP CONTINUITY CONTEXT", captured_prompts[0])
            self.assertIn("halts beside the fountain", captured_prompts[0])
            self.assertIn("[video continuation + reference generation + keyframe completion + audio reference]", res["clip"]["prompt"])
            self.assertEqual(res["clip"]["continuation"]["window_frames"], 345)

        # 3. reroll_single_clip also injects previous_clip continuity and enforces > 362 rejection
        ep_doc = {
            "episode_id": "ep_reroll_fs036",
            "channel_id": "knightcore",
            "episode_mode": "custom_clip_builder",
            "video_spec": {"width": 768, "height": 1344, "fps": 24, "num_frames": 362},
            "clips": [
                {
                    **prev_clip,
                    "seed": 11,
                    "duration_sec": 15.08,
                    "chain_from_previous": False,
                    "references": [_make_keyframe_ref("hero_knight.png", kind="person", frame_role="reference")],
                    "voice_references": [],
                },
                v_res["clip"],
            ],
        }
        captured_prompts.clear()
        rr = reroll_single_clip(
            {
                "channel_id": "knightcore",
                "draft": ep_doc,
                "clip_index": 2,
                "compiler_backend": "agy-local",
            },
            channel_manifest=ch_manifest,
            agy_runner_fn=_fake_agy_runner,
        )
        self.assertIn("PRECEDING CLIP CONTINUITY CONTEXT", captured_prompts[0])
        self.assertTrue(rr["clip"]["chain_from_previous"])
        self.assertIn("[video continuation + reference generation + keyframe completion + audio reference]", rr["clip"]["prompt"])

        # reroll with num_frames > 362 -> CLIP_DURATION_EXCEEDS_TRAINED_LIMIT
        ep_bad = copy.deepcopy(ep_doc)
        ep_bad["clips"][1]["num_frames"] = 379
        with self.assertRaises(FilmsValidationError) as ctx:
            reroll_single_clip(
                {
                    "channel_id": "knightcore",
                    "draft": ep_bad,
                    "clip_index": 2,
                    "compiler_backend": "agy-local",
                },
                channel_manifest=ch_manifest,
                agy_runner_fn=_fake_agy_runner,
            )
        self.assertEqual(ctx.exception.code, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

        # _align_manifest_for_target_profile preserves dynamic summary task brackets across realism/base toggle
        ep_aligned = _align_manifest_for_target_profile(ep_doc, target_profile=resolve_render_profile("realism_30step"))
        p2 = ep_aligned["clips"][1]["prompt"]
        self.assertIn("[video continuation + reference generation + keyframe completion + audio reference]", p2)
        self.assertIn("r34l1sm", p2.lower())
        ep_base = _align_manifest_for_target_profile(ep_aligned, target_profile=resolve_render_profile("base_30step"))
        p2_base = ep_base["clips"][1]["prompt"]
        self.assertIn("[video continuation + reference generation + keyframe completion + audio reference]", p2_base)
        self.assertNotIn("r34l1sm", p2_base.lower())


# ==============================================================================
# §7.3 Live HTTP API & Role / Chain State Transitions (Studio + Server Mac)
# ==============================================================================

class TestFS036LiveHttpApiAndStateTransitions(unittest.TestCase):
    def test_studio_local_http_validation_and_reindex_auto_reset(self) -> None:
        gcs = _FakeGCSClient()
        tmp_home = tempfile.mkdtemp(prefix="platodoom_fs036_studio_")
        env = {
            **os.environ,
            "PLATODOOM_HOME": tmp_home,
            "PLATODOOM_FILMS_GCS_BUCKET": "test-platodoom-bucket",
        }
        ch_store, _ = _seed_knightcore_store(gcs)
        srv = FilmsLocalServer(port=0, env=env)
        srv._gcs_store = gcs
        srv._channel_store = ch_store
        srv._get_gcs_store = lambda: gcs
        srv._get_channel_store = lambda: ch_store
        srv._get_gcs_status = lambda probe_remote=False: {
            "ready": True,
            "bucket": "test-platodoom-bucket",
            "configured": True,
            "message": "GCS ready (test fake)",
        }
        srv.start()
        self.addCleanup(srv.stop)
        base = f"http://127.0.0.1:{srv.port}"
        headers = {
            "X-Platodoom-CSRF": srv.csrf_token,
            "Cookie": f"{_SESSION_COOKIE_NAME}={srv.session_cookie_token}",
        }

        person = _make_keyframe_ref("hero_knight.png", kind="person", frame_role="reference")
        start_f = _make_keyframe_ref("gate_start.png", kind="set", frame_role="start_frame")
        mid_f = _make_keyframe_ref("courtyard_mid.png", kind="set", frame_role="middle_frame", keyframe_time_sec=7.0)
        end_f = _make_keyframe_ref("keep_end.png", kind="set", frame_role="end_frame")
        style_f = _make_keyframe_ref("ps2_style.png", kind="style", frame_role="end_frame")

        def _post_compile(payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
            return _http_json(f"{base}/api/channels/knightcore/clips/compile", method="POST", payload=payload, headers=headers)

        # 1. > 362 frames -> 400 CLIP_DURATION_EXCEEDS_TRAINED_LIMIT
        code, body = _post_compile({"clip_index": 1, "visual_references": [person], "situation": "Walk", "num_frames": 379, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

        # 2. Chain ON on Clip #1 -> 400 INVALID_CHAIN_ON_FIRST_CLIP
        code, body = _post_compile({"clip_index": 1, "visual_references": [person], "situation": "Walk", "num_frames": 124, "chain_from_previous": True, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "INVALID_CHAIN_ON_FIRST_CLIP")

        # 3. Chain ON + Start Frame -> 400 CHAIN_START_FRAME_CONFLICT
        code, body = _post_compile({"clip_index": 2, "visual_references": [start_f, person], "situation": "Walk", "num_frames": 124, "chain_from_previous": True, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "CHAIN_START_FRAME_CONFLICT")

        # 4. Duplicate keyframe role -> 400 DUPLICATE_KEYFRAME_ROLE
        code, body = _post_compile({"clip_index": 1, "visual_references": [start_f, copy.deepcopy(start_f)], "situation": "Walk", "num_frames": 124, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "DUPLICATE_KEYFRAME_ROLE")

        # 5. Style ref with non-reference role -> 400 INVALID_STYLE_FRAME_ROLE
        code, body = _post_compile({"clip_index": 1, "visual_references": [person, style_f], "situation": "Walk", "num_frames": 124, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "INVALID_STYLE_FRAME_ROLE")

        # 6. Out-of-range middle keyframe timestamp -> 400 INVALID_KEYFRAME_TIMESTAMP
        bad_mid = _make_keyframe_ref("courtyard_mid.png", kind="set", frame_role="middle_frame", keyframe_time_sec=14.9)
        code, body = _post_compile({"clip_index": 1, "visual_references": [person, bad_mid], "situation": "Walk", "num_frames": 362, "verbatim": True})
        self.assertEqual(code, 400, msg=body)
        self.assertEqual(body["code"], "INVALID_KEYFRAME_TIMESTAMP")

        # 7. FS-042: Unlimited clip_index (> 24) and unlimited continuous chain (> 1,440f) -> 200 OK
        code, body = _post_compile({
            "clip_index": 30, "visual_references": [person], "situation": "Keep running",
            "num_frames": 362, "chain_from_previous": True, "chain_run_prior_frames": 5000, "verbatim": True,
        })
        self.assertEqual(code, 200, msg=body)
        self.assertEqual(body["clip"]["clip_index"], 30)
        self.assertTrue(body["clip"]["chain_from_previous"])

        # 8. Valid chained 15s Verbatim compile with middle_frame + end_frame -> 200 OK
        code, body = _post_compile({
            "clip_index": 2, "visual_references": [person, mid_f, end_f], "situation": "Advance smoothly across the courtyard.",
            "num_frames": 362, "chain_from_previous": True, "chain_run_prior_frames": 362, "verbatim": True,
        })
        self.assertEqual(code, 200, msg=body)
        self.assertTrue(body["clip"]["chain_from_previous"])
        self.assertEqual(
            body["clip"]["continuation"],
            {
                "overlap_frames": 39,
                "extension_frames": 306,
                "window_frames": 345,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
        )

        # 9. reindex_custom_clips resets chain_from_previous when moved to #1 while preserving unlimited chain runs
        fs042_cont_362 = {
            "overlap_frames": 39,
            "extension_frames": 306,
            "window_frames": 345,
            "overlap_video_tokens": 12,
            "overlap_audio_tokens": 65,
            "seam_video_holdback_frames": 5,
        }
        reindexed = reindex_custom_clips([
            {"clip_index": 2, "num_frames": 362, "chain_from_previous": True, "continuation": fs042_cont_362, "references": [person]},
            {"clip_index": 3, "num_frames": 362, "chain_from_previous": True, "references": [person]},
            {"clip_index": 4, "num_frames": 362, "chain_from_previous": True, "references": [person]},
            {"clip_index": 5, "num_frames": 362, "chain_from_previous": True, "references": [person]},
            {"clip_index": 6, "num_frames": 362, "chain_from_previous": True, "references": [person]},
        ])
        self.assertFalse(reindexed[0]["chain_from_previous"])  # Clip #1 auto-reset
        self.assertIsNone(reindexed[0]["continuation"])
        self.assertTrue(reindexed[1]["chain_from_previous"])
        self.assertTrue(reindexed[2]["chain_from_previous"])
        self.assertTrue(reindexed[3]["chain_from_previous"])
        self.assertTrue(reindexed[4]["chain_from_previous"])   # FS-042: unlimited continuous chains (no 1,440f reset!)
        self.assertEqual(reindexed[4]["continuation"], fs042_cont_362)

    def test_web_api_both_routes_and_public_chaining_ban_and_keyframe_submission(self) -> None:
        bucket = "platodoom-fs036-webapi-test"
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

        tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs036_web_"))
        env = {
            "PLATODOOM_CONFIG_DIR": str(tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "local-test-token",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyFakeFS036TestKey000123",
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
        seed_starter_gcs_assets(gcs, ensure_public_read=True)
        from PIL import Image
        style_png = tmp_root / "ps2_style.png"
        Image.new("RGB", (512, 512), color=(40, 20, 90)).save(style_png, format="PNG")
        gcs.put_file_streaming("refs/styles/ps2_style.png", style_png, content_type="image/png", conflict_policy="replace")

        def _fake_gemini(**kwargs: Any) -> Dict[str, Any]:
            usr = str(kwargs.get("user_prompt") or "")
            if "<Picture 3>" in usr:
                return {
                    "subject_definitions": [
                        "<Picture 1> is the opening start frame showing the stone arch.",
                        "<Subject 1> is the armored knight from <Picture 2>.",
                        "<Picture 3> is the closing end frame showing the lit citadel.",
                    ],
                    "summary": "<Subject 1> advances from the arch toward the lit citadel.",
                    "detailed_description": (
                        "[Shot 1] Wide tracking shot where the shot begins from <Picture 1> as <Subject 1> steps forward. "
                        "[Shot 2] At 00:08.000 Dramatic reveal where the shot ends on <Picture 3>."
                    ),
                    "overall_soundscape": "Crisp boots on stone and wind.",
                    "non_diegetic_music": "N/A",
                }
            return {
                "subject_definitions": ["<Subject 1> is the armored knight from <Picture 1>."],
                "summary": "<Subject 1> walks through the courtyard.",
                "detailed_description": "[Shot 1] Medium shot of <Subject 1> walking across stone.",
                "overall_soundscape": "Boots on stone.",
                "non_diegetic_music": "N/A",
            }

        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": bucket, "allowed_origins": ["http://127.0.0.1:*"]},
            env=env,
            genai_client_fn=_fake_gemini,
            orchestrator_trigger_fn=lambda *, queue_kind=None: {"ok": True, "triggered": True, "queue_kind": queue_kind},
        )
        httpd = WebApiHTTPServer(("127.0.0.1", 0), svc, allowed_origins=["http://127.0.0.1:*"], quiet=True)
        srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        srv_thread.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        api_base = f"http://127.0.0.1:{httpd.server_address[1]}"

        # GET /api/web/library exposes [124, 243, 362] and frame_roles
        l_code, _, l_raw = _http_request(f"{api_base}/api/web/library?channel_id=knightcore")
        self.assertEqual(l_code, 200)
        lib = json.loads(l_raw.decode("utf-8"))
        self.assertEqual(lib["frame_options"], [124, 243, 362])
        self.assertEqual([r["id"] for r in lib["frame_roles"]], ["reference", "start_frame", "middle_frame", "end_frame"])

        def _post(route: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
            body = json.dumps(payload).encode("utf-8")
            c, _, r = _http_request(
                f"{api_base}{route}",
                method="POST",
                headers={"Content-Type": "application/json", "Content-Length": str(len(body))},
                body=body,
            )
            return c, json.loads(r.decode("utf-8"))

        person_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png", "kind": "person", "category": "people"}
        set_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png", "kind": "person", "category": "people"}
        style_ref = {"name": "ps2_style.png", "object_path": "refs/styles/ps2_style.png", "kind": "style", "category": "styles"}

        # Test fail-fast gates identically on BOTH `/api/web/submit/scene` AND `/api/submissions/scene`
        route_ips = {
            "/api/web/submit/scene": "203.0.113.1",
            "/api/submissions/scene": "203.0.113.2",
        }
        for route in ("/api/web/submit/scene", "/api/submissions/scene"):
            route_ip = route_ips[route]

            def _post_for_route(r_path: str, payload: Dict[str, Any], _ip: str = route_ip) -> Tuple[int, Dict[str, Any]]:
                b = json.dumps(payload).encode("utf-8")
                code, _, raw = _http_request(
                    f"{api_base}{r_path}",
                    method="POST",
                    headers={
                        "Content-Type": "application/json",
                        "Content-Length": str(len(b)),
                        "CF-Connecting-IP": _ip,
                    },
                    body=b,
                )
                return code, json.loads(raw.decode("utf-8"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [person_ref], "num_frames": 379, "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [person_ref], "chain_from_previous": True, "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "PUBLIC_CHAINING_NOT_SUPPORTED"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [person_ref], "clips": [{"scenario": "A"}, {"scenario": "B"}], "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "PUBLIC_CHAINING_NOT_SUPPORTED"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [{**person_ref, "frame_role": "end_frame"}, {**set_ref, "frame_role": "end_frame"}], "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "DUPLICATE_KEYFRAME_ROLE"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [person_ref, {**style_ref, "frame_role": "start_frame"}], "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "INVALID_STYLE_FRAME_ROLE"))

            c, r = _post_for_route(route, {"channel_id": "knightcore", "visual_refs": [{**person_ref, "frame_role": "middle_frame", "keyframe_time_sec": 4.9}], "num_frames": 124, "scenario": "Test"})
            self.assertEqual((c, r["error"]), (400, "INVALID_KEYFRAME_TIMESTAMP"))

            # Valid 15s (362f) with start_frame + reference + end_frame succeeds on BOTH routes!
            c_ok, r_ok = _post_for_route(
                route,
                {
                    "channel_id": "knightcore",
                    "visual_refs": [
                        {**set_ref, "frame_role": "start_frame"},
                        {**person_ref, "frame_role": "reference"},
                        {**set_ref, "frame_role": "end_frame"},
                    ],
                    "num_frames": 362,
                    "scenario": "Advance from stone arch to lit citadel.",
                    "creator": "BridgeCreator",
                    "title": "Citadel Bridge 15s",
                },
            )
            self.assertEqual(c_ok, 200, msg=r_ok)
            self.assertEqual(r_ok["state"], "QUEUED")
            self.assertTrue(r_ok["gcs_prefix"].startswith("platodoomsocial/"))
            ep_doc, _ = gcs.get_json(f"{r_ok['gcs_prefix']}/episode.json")
            self.assertEqual(ep_doc["video_spec"]["num_frames"], 362)
            self.assertEqual([ref["frame_role"] for ref in ep_doc["clips"][0]["references"]], ["start_frame", "reference", "end_frame"])
            self.assertIn("[reference generation + keyframe completion]", ep_doc["clips"][0]["prompt"])

    def test_studio_and_public_js_v8_syntax_and_zero_public_chaining_ui(self) -> None:
        html = _render_studio_html(port=8765, csrf_token="test-csrf")
        scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
        self.assertGreaterEqual(len(scripts), 1)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write("\n;\n".join(scripts))
            tmp_js = tf.name
        try:
            res = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, msg=f"Studio JS syntax error: {res.stderr}")
        finally:
            os.unlink(tmp_js)

        for js_path in sorted((REPO_ROOT / "web" / "js").glob("*.js")):
            res = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, msg=f"{js_path.name} syntax error: {res.stderr}")

        deck_src = (REPO_ROOT / "web" / "js" / "create-deck.js").read_text(encoding="utf-8")
        self.assertNotIn("chain_from_previous", deck_src)
        self.assertIn("data-action=\"scene-frames\"", deck_src)
        self.assertIn("data-action=\"chip-role\"", deck_src)


# ==============================================================================
# §7.4 Colab Episode Notebooks: Precision Matrix, Host-RAM Gate, Native Chaining,
#      Bounded Poll Retry, Dynamic SaveVideo & Live FFmpeg Stitcher
# ==============================================================================

class TestFS036ColabNotebooksAndLiveFFmpegStitcher(unittest.TestCase):
    def test_all_three_notebooks_ast_clone_object_info_and_zero_secrets(self) -> None:
        required_nodes = [
            "MiniMaxH3ReferenceToVideo",
            "MiniMaxH3SigmaShift",
            "MiniMaxH3AddGuide",
            "MiniMaxH3GuidedContinuationWindow",
            "MiniMaxH3LatentTailGuide",
            "MiniMaxH3AppendContinuation",
        ]
        secret_re = re.compile(r"(AIzaSy[0-9A-Za-z_-]{20,}|hf_[0-9A-Za-z]{20,}|-----BEGIN PRIVATE KEY-----)")
        for name, nb_path in NOTEBOOK_PATHS.items():
            raw = nb_path.read_text(encoding="utf-8")
            self.assertIsNone(secret_re.search(raw), f"Hardcoded secret found in {name}")
            nb = json.loads(raw)
            full_code = ""
            for idx, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") != "code":
                    continue
                src = "".join(cell.get("source") or [])
                ast.parse(src)
                full_code += "\n" + src
            self.assertIn("ComfyUI-Minimax-H3-Continuation", full_code, f"{name} missing continuation plugin clone")
            cell4_src = "".join(nb["cells"][4]["source"])
            self.assertNotIn("MiniMaxH3ContextWindows", cell4_src, f"{name} Cell 4 must not require MiniMaxH3ContextWindows")
            for node_cls in required_nodes:
                self.assertIn(node_cls, cell4_src, f"{name} Cell 4 missing /object_info/ probe for {node_cls}")

    def test_three_tier_vram_precision_matrix_and_kernel_fallbacks(self) -> None:
        for name, nb_path in NOTEBOOK_PATHS.items():
            ns = _extract_notebook_defs(nb_path, 2, ["VIDEO_VAE_FILES", "resolve_minimax_precision_and_vae"])
            resolver = ns["resolve_minimax_precision_and_vae"]
            fp16_vae = ns["VIDEO_VAE_FILES"]["fp16"]
            int8_vae = ns["VIDEO_VAE_FILES"]["int8_convrot"]

            # < 21 GiB -> hard fail
            with self.assertRaises(RuntimeError, msg=f"{name} must fail < 21 GiB"):
                resolver("auto", 16.0, {"int8_convrot_ok": True, "w6a8_ok": True})

            # 24 GiB L4 -> w6a8 + int8_convrot VAE (or fp16 if int8_ok=False); fallback fp8_scaled if w6a8_ok=False; Context Windows OFF (FS-038 §2.1)
            r24 = resolver("auto", 24.0, {"int8_convrot_ok": True, "w6a8_ok": True})
            self.assertEqual((r24["precision"], r24["video_vae_file"], r24["context_windows_for_long"]), ("w6a8", int8_vae, False))
            r24_fb = resolver("auto", 24.0, {"int8_convrot_ok": True, "w6a8_ok": False})
            self.assertEqual((r24_fb["precision"], r24_fb["video_vae_file"]), ("fp8_scaled", fp16_vae))

            # 40 GiB A100 -> int8_convrot; fallback fp8_scaled (NEVER bf16!); Context Windows OFF (FS-038 §2.1)
            r40 = resolver("auto", 40.0, {"int8_convrot_ok": True, "w6a8_ok": True})
            self.assertEqual((r40["precision"], r40["video_vae_file"], r40["context_windows_for_long"]), ("int8_convrot", int8_vae, False))
            r40_fb = resolver("auto", 40.0, {"int8_convrot_ok": False, "w6a8_ok": True})
            self.assertEqual((r40_fb["precision"], r40_fb["video_vae_file"]), ("fp8_scaled", fp16_vae))
            self.assertNotEqual(r40_fb["precision"], "bf16")

            # Explicit bf16 on 40 GiB -> fail fast
            with self.assertRaises(RuntimeError):
                resolver("bf16", 40.0, {"int8_convrot_ok": True, "w6a8_ok": True})

            # 80 GiB A100/H100 -> bf16 + fp16 VAE + Context Windows OFF
            r80 = resolver("auto", 80.0, {"int8_convrot_ok": True, "w6a8_ok": True})
            self.assertEqual((r80["precision"], r80["video_vae_file"], r80["context_windows_for_long"]), ("bf16", fp16_vae, False))

    def test_host_ram_gate_context_windows_and_native_chained_graph_topology(self) -> None:
        clip1 = {
            "clip_index": 1,
            "prompt": "subject_definitions:\n<Subject 1> from <Picture 1>.\n\nsummary:\n[reference generation + keyframe completion] Walk.\n\nretention_analysis:\n<Subject 1>: fully_preserved\n\ndetailed_description:\n[Shot 1] Shot begins from <Picture 1>.\n\noverall_soundscape:\nWind.\n\nnon_diegetic_music:\nN/A",
            "ref_image_names": ["start.png", "knight.png"],
            "ref_audio_names": [],
            "num_frames": 362,
            "seed": 101,
            "chain_from_previous": False,
            "continuation": None,
            "ref_guides": [(0, 0)],
        }
        clip2 = {
            "clip_index": 2,
            "prompt": "subject_definitions:\n<Subject 1> from <Picture 1>.\n\nsummary:\n[video continuation + reference generation + keyframe completion] Continue.\n\nretention_analysis:\n<Subject 1>: fully_preserved\n\ndetailed_description:\n[Shot 1] Continue smoothly.\n\noverall_soundscape:\nWind.\n\nnon_diegetic_music:\nN/A",
            "ref_image_names": ["knight.png", "mid.png", "end.png"],
            "ref_audio_names": ["voice.wav"],
            "num_frames": 362,
            "seed": 102,
            "chain_from_previous": True,
            "continuation": {
                "overlap_frames": 39,
                "extension_frames": 306,
                "window_frames": 345,
                "overlap_video_tokens": 12,
                "overlap_audio_tokens": 65,
                "seam_video_holdback_frames": 5,
            },
            "ref_guides": [
                (1, 39 + round(7.0 * 24)),
                (2, -1),
            ],
        }
        clip3 = copy.deepcopy(clip2)
        clip3["clip_index"] = 3
        clip3["seed"] = 103
        clip3["ref_guides"] = [(2, -1)]

        for name, nb_path in NOTEBOOK_PATHS.items():
            extra: Dict[str, Any] = {}
            if name == "batch":
                c1_ns = _extract_notebook_defs(nb_path, 1, ["StructuralJobError"])
                extra["StructuralJobError"] = c1_ns["StructuralJobError"]
            builder_single = {
                "engine": "build_realism_production_graph",
                "turbo8": "build_turbo8_clip_graph",
                "batch": "build_episode_clip_graph",
            }[name]
            builder_relay = {
                "engine": "build_realism_relay_clip_graph",
                "turbo8": "build_turbo8_relay_clip_graph",
                "batch": "build_episode_relay_clip_graph",
            }[name]
            ns = _extract_notebook_defs(
                nb_path,
                5,
                [
                    "resolve_clip_continuation_nb",
                    "partition_episode_render_segments",
                    "should_enable_context_windows",
                    "require_probed_vram_gb",
                    "check_host_ram_preflight",
                    "extract_clip_ref_guides",
                    "find_save_video_node_id",
                    builder_single,
                    builder_relay,
                    *(["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt"] if name != "turbo8" else []),
                ],
                extra_globals=extra,
            )

            # 1. Context Windows predicate (FS-038 §2.1: unconditionally OFF for <= 362f across all GPU tiers)
            should_cw = ns["should_enable_context_windows"]
            self.assertFalse(should_cw(124, 40.0))
            self.assertFalse(should_cw(141, 24.0))
            self.assertFalse(should_cw(243, 40.0))
            self.assertFalse(should_cw(345, 40.0))
            self.assertFalse(should_cw(362, 24.0))
            self.assertFalse(should_cw(362, 80.0))

            # 2. FS-042 Choice A O(1) Host-RAM pre-flight gate:
            #    53 GiB L4, 83.5 GiB A100, and 544x960 ALL pass for long chains; < 12 GiB fails fast.
            ram_gate = ns["check_host_ram_preflight"]
            clip4 = copy.deepcopy(clip3)
            clip4["clip_index"] = 4
            long_segs = ns["partition_episode_render_segments"]([clip1, clip2, clip3, clip4])
            self.assertEqual(long_segs[0]["kind"], "chain")
            self.assertEqual(long_segs[0]["total_visible_frames"], 362 + 3 * 306)
            ram_gate(long_segs, width=768, height=1344, ram_gb=53.0)
            ram_gate(long_segs, width=768, height=1344, ram_gb=83.5)
            ram_gate(long_segs, width=544, height=960, ram_gb=53.0)
            expected_exc = extra.get("StructuralJobError", RuntimeError)
            with self.assertRaises(expected_exc) as ctx:
                ram_gate(long_segs, width=768, height=1344, ram_gb=8.0)
            if name == "batch":
                self.assertEqual(getattr(ctx.exception, "code", ""), "INSUFFICIENT_HOST_RAM_FOR_SINGLE_CLIP")
            else:
                self.assertIn("INSUFFICIENT_HOST_RAM_FOR_SINGLE_CLIP", str(ctx.exception))

            # 3. extract_clip_ref_guides offset check (+39 for chained middle_frame, -1 for end_frame)
            guides_chained = ns["extract_clip_ref_guides"](
                [
                    {"frame_role": "reference"},
                    {"frame_role": "middle_frame", "keyframe_time_sec": 7.0},
                    {"frame_role": "end_frame"},
                ],
                num_frames=362,
                chain_from_previous=True,
                continuation={
                    "overlap_frames": 39,
                    "extension_frames": 306,
                    "window_frames": 345,
                    "overlap_video_tokens": 12,
                    "overlap_audio_tokens": 65,
                    "seam_video_holdback_frames": 5,
                },
            )
            self.assertEqual(guides_chained, [(1, 39 + round(7.0 * 24)), (2, -1)])

            # 4. Official Choice A 3-clip per-clip relay graphs (chain_root -> chain_interior -> chain_terminal)
            #    across 24 / 40 / 80 GiB (Context Windows OFF + LTXVAudioVAEDecode + shared chain root seed)
            for vram_gb in (24.0, 40.0, 80.0):
                relay_roles = [
                    ("chain_root", clip1, None, None),
                    ("chain_interior", clip2, "relay_01_tail_video.latent", "relay_01_tail_audio.latent"),
                    ("chain_terminal", clip3, "relay_02_tail_video.latent", "relay_02_tail_audio.latent"),
                ]
                for role, rc, prev_v, prev_a in relay_roles:
                    kwargs: Dict[str, Any] = {
                        "clip": rc,
                        "relay_role": role,
                        "width": 768,
                        "height": 1344,
                        "output_prefix": f"relay_c{rc['clip_index']:02d}",
                        "chain_root_seed": clip1["seed"],
                        "prev_tail_video_latent": prev_v,
                        "prev_tail_audio_latent": prev_a,
                        "vram_gb": vram_gb,
                    }
                    if name == "engine":
                        kwargs.update(steps=30, realism_strength=1.0, video_crf=18.0, use_realism_lora=False)
                    elif name == "batch":
                        kwargs.update(use_turbo=False, steps=30, realism_strength=1.0, video_crf=18.0, use_realism_lora=False)
                    graph, out_nodes = ns[builder_relay](**kwargs)

                    save_id = out_nodes["video"]
                    self.assertEqual(ns["find_save_video_node_id"](graph), save_id)
                    self.assertEqual(graph[save_id]["class_type"], "SaveVideo")
                    self.assertNotEqual(save_id, "15")

                    by_type: Dict[str, List[Tuple[str, dict]]] = {}
                    for nid, nd in graph.items():
                        by_type.setdefault(nd["class_type"], []).append((nid, nd))

                    self.assertEqual(len(by_type.get("SaveVideo", [])), 1)
                    self.assertEqual(len(by_type.get("VAEDecode", [])), 1)
                    self.assertEqual(len(by_type.get("LTXVAudioVAEDecode", [])), 1)
                    self.assertEqual(len(by_type.get("VAEDecodeAudio", [])), 0)
                    self.assertEqual(len(by_type.get("SaveAudioAdvanced", [])), 1)
                    self.assertEqual(len(by_type.get("SamplerCustomAdvanced", [])), 1)
                    self.assertEqual(len(by_type.get("MiniMaxH3ContextWindows", [])), 0)
                    noise_nodes = by_type.get("RandomNoise", [])
                    self.assertEqual([nd["inputs"]["noise_seed"] for _, nd in noise_nodes], [101])

                    if role == "chain_root":
                        self.assertEqual(len(by_type.get("SaveLatent", [])), 2)
                        self.assertEqual(by_type["ImageFromBatch"][0][1]["inputs"]["batch_index"], 0)
                        self.assertEqual(by_type["ImageFromBatch"][0][1]["inputs"]["length"], 357)
                    else:
                        self.assertEqual(len(by_type.get("LoadLatent", [])), 2)
                        self.assertEqual(len(by_type.get("LTXVConcatAVLatent", [])), 1)
                        self.assertEqual(len(by_type.get("MiniMaxH3GuidedContinuationWindow", [])), 1)
                        self.assertEqual(len(by_type.get("MiniMaxH3LatentTailGuide", [])), 1)
                        self.assertEqual(len(by_type.get("MiniMaxH3AppendContinuation", [])), 1)
                        self.assertEqual(len(by_type.get("TrimAudioDuration", [])), 1)
                        tail_ids = {nid for nid, _ in by_type["MiniMaxH3LatentTailGuide"]}
                        guider_cond_sources = {nd["inputs"]["conditioning"][0] for _, nd in by_type["BasicGuider"]}
                        self.assertTrue(tail_ids.issubset(guider_cond_sources))
                        win_ids = {nid for nid, _ in by_type["MiniMaxH3GuidedContinuationWindow"]}
                        chained_frame_indices = [
                            nd["inputs"]["frame_idx"] for _, nd in by_type.get("MiniMaxH3AddGuide", []) if nd["inputs"]["latent"][0] in win_ids
                        ]
                        self.assertIn(-1, chained_frame_indices)
                        if role == "chain_interior":
                            self.assertIn(207, chained_frame_indices)  # 39 + round(7.0 * 24) = 207
                            self.assertEqual(len(by_type.get("SaveLatent", [])), 2)
                            self.assertEqual(by_type["ImageFromBatch"][0][1]["inputs"]["length"], 306)
                        else:
                            self.assertEqual(len(by_type.get("SaveLatent", [])), 0)
                            self.assertEqual(by_type["ImageFromBatch"][0][1]["inputs"]["length"], 311)

            # 5. ensure_realism_trigger_in_prompt dynamic bracket preservation
            if name != "turbo8":
                fn = ns["ensure_realism_trigger_in_prompt"]
                out = fn("subject_definitions:\nX\n\nsummary:\n[video continuation + keyframe completion] A knight strides.", has_audio_refs=False)
                self.assertIn("[video continuation + keyframe completion] r34l1sm A knight strides.", out)

    def test_bounded_history_poll_retry_and_dynamic_save_node_resolution(self) -> None:
        tmp_comfy = Path(tempfile.mkdtemp(prefix="platodoom_fake_comfy_"))
        out_dir = tmp_comfy / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "chain_01_to_02_00001_.mp4").write_bytes(b"fake-mp4-bytes")

        state = {"history_calls": 0, "fail_until": 3}

        class _ComfyStub(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length") or "0")
                _ = self.rfile.read(ln)
                body = json.dumps({"prompt_id": "pid-dyn-1"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                state["history_calls"] += 1
                if state["history_calls"] <= state["fail_until"]:
                    # Simulate transient 502 error on /history/
                    self.send_response(502)
                    self.end_headers()
                    return
                body = json.dumps({
                    "pid-dyn-1": {
                        "status": {"status_str": "success"},
                        "outputs": {
                            "1042": {
                                "videos": [{"filename": "chain_01_to_02_00001_.mp4", "subfolder": ""}]
                            }
                        },
                    }
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _ComfyStub)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        comfy_url = f"http://127.0.0.1:{httpd.server_address[1]}"

        dummy_graph = {
            "1042": {"class_type": "SaveVideo", "inputs": {"filename_prefix": "chain_01_to_02"}},
        }
        sleep_calls: List[float] = []
        fast_time = types.SimpleNamespace(
            sleep=lambda s: sleep_calls.append(float(s)),
            time=time.time,
            monotonic=time.monotonic,
        )

        # Engine & Turbo8 submit_comfyui_clip
        for name in ("engine", "turbo8"):
            ns = _extract_notebook_defs(
                NOTEBOOK_PATHS[name],
                5,
                ["find_save_video_node_id", "submit_comfyui_clip"],
                extra_globals={"COMFY_URL": comfy_url, "COMFY_DIR": str(tmp_comfy), "time": fast_time},
            )
            state["history_calls"] = 0
            state["fail_until"] = 3
            sleep_calls.clear()
            res_path = ns["submit_comfyui_clip"](
                dummy_graph,
                comfy_url=comfy_url,
                comfy_dir=str(tmp_comfy),
                max_transient_poll_errors=5,
                poll_interval_sec=0.01,
            )
            self.assertTrue(res_path.endswith("chain_01_to_02_00001_.mp4"))
            self.assertEqual(state["history_calls"], 4)  # 3 transient errors + 1 success
            self.assertEqual([s for s in sleep_calls if s >= 1.0], [1.5, 3.0, 4.5])

            # 6 consecutive transient errors -> fail fast!
            state["history_calls"] = 0
            state["fail_until"] = 10
            sleep_calls.clear()
            with self.assertRaises(RuntimeError):
                ns["submit_comfyui_clip"](
                    dummy_graph,
                    comfy_url=comfy_url,
                    comfy_dir=str(tmp_comfy),
                    max_transient_poll_errors=5,
                    poll_interval_sec=0.01,
                )
            self.assertEqual(state["history_calls"], 6)

        # Batch submit_comfyui_clip_fenced
        c1_batch = _extract_notebook_defs(NOTEBOOK_PATHS["batch"], 1, ["JobAbortedByFenceOrCancel"])
        ns_batch = _extract_notebook_defs(
            NOTEBOOK_PATHS["batch"],
            5,
            ["find_save_video_node_id", "submit_comfyui_clip_fenced"],
            extra_globals={
                "COMFY_URL": comfy_url,
                "COMFY_DIR": str(tmp_comfy),
                "time": fast_time,
                "JobAbortedByFenceOrCancel": c1_batch["JobAbortedByFenceOrCancel"],
                "interrupt_comfyui_prompt": lambda: None,
            },
        )
        fake_hb = types.SimpleNamespace(is_cancelled=False, lease_lost=False)
        state["history_calls"] = 0
        state["fail_until"] = 3
        sleep_calls.clear()
        res_batch = ns_batch["submit_comfyui_clip_fenced"](
            dummy_graph,
            fake_hb,
            max_transient_poll_errors=5,
            poll_interval_sec=0.01,
        )
        self.assertTrue(res_batch.endswith("chain_01_to_02_00001_.mp4"))
        self.assertEqual(state["history_calls"], 4)
        self.assertEqual([s for s in sleep_calls if s >= 1.0], [1.5, 3.0, 4.5])

    def test_live_ffmpeg_segment_aware_stitcher_on_engine_and_batch(self) -> None:
        tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_fs036_stitch_"))
        seg1 = tmp_dir / "chain_01_to_02.mp4"
        seg2 = tmp_dir / "clip_03.mp4"
        _synthesize_mp4(seg1, duration_sec=3.0, freq_hz=440, color="navy")
        _synthesize_mp4(seg2, duration_sec=2.0, freq_hz=660, color="crimson")

        episode_doc = {
            "episode_id": "ep_stitch_fs036",
            "channel_id": "knightcore",
            "video_spec": {"width": 320, "height": 240, "fps": 24, "num_frames": 124},
            "watermark": {"enabled": False},
            "watermark_enabled": False,
            "clips": [
                {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                {"clip_index": 2, "num_frames": 124, "chain_from_previous": True, "continuation": {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}},
                {"clip_index": 3, "num_frames": 124, "chain_from_previous": False},
            ],
        }

        # 1. Engine Cell 6 stitch_episode_with_music_bed
        eng_ns = _extract_notebook_defs(
            NOTEBOOK_PATHS["engine"],
            6,
            ["_wm_extract_config", "_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"],
            extra_globals={
                "_apply_platodoom_watermark_standalone": lambda *a, **k: None,
                "GCS_CLIENT": types.SimpleNamespace(download_cached=lambda _p: ""),
                "STUDIO_LOGO_OBJECT_PATH": "",
            },
        )
        eng_paths = eng_ns["_resolve_episode_segment_paths"](str(tmp_dir), episode_doc)
        self.assertEqual([os.path.basename(p) for p in eng_paths], ["chain_01_to_02.mp4", "clip_03.mp4"])
        eng_res = eng_ns["stitch_episode_with_music_bed"](str(tmp_dir), episode_doc, music_path=None)
        self.assertTrue(eng_res["ok"])
        self.assertEqual(eng_res["clip_count"], 3)
        self.assertEqual(eng_res["segment_count"], 2)
        self.assertTrue(os.path.isfile(eng_res["master_path"]))
        info_eng = eng_ns["_probe_media_info"](eng_res["master_path"])
        self.assertTrue(info_eng["has_audio"])
        # Expected stitched duration: 3.0 + 2.0 - 0.15s acrossfade = ~4.85s (0 cuts inside chain_01_to_02.mp4!)
        self.assertAlmostEqual(info_eng["duration"], 4.85, delta=0.25)

        # 2. Batch Cell 5 stitch_episode_with_music_bed
        batch_dir = Path(tempfile.mkdtemp(prefix="platodoom_fs036_batch_stitch_"))
        (batch_dir / "chain_01_to_02.mp4").write_bytes(seg1.read_bytes())
        (batch_dir / "clip_03.mp4").write_bytes(seg2.read_bytes())
        bat_c1 = _extract_notebook_defs(NOTEBOOK_PATHS["batch"], 1, ["_wm_extract_config"])
        bat_ns = _extract_notebook_defs(
            NOTEBOOK_PATHS["batch"],
            5,
            [
                "resolve_clip_continuation_nb",
                "partition_episode_render_segments",
                "_probe_media_info",
                "_resolve_episode_segment_paths",
                "stitch_episode_with_music_bed",
            ],
            extra_globals={
                "_wm_extract_config": bat_c1["_wm_extract_config"],
                "_apply_platodoom_watermark_standalone": lambda *a, **k: None,
                "GCS_CLIENT": types.SimpleNamespace(download_cached=lambda _p: ""),
                "STUDIO_LOGO_OBJECT_PATH": "",
            },
        )
        bat_paths = bat_ns["_resolve_episode_segment_paths"](str(batch_dir), episode_doc)
        self.assertEqual([os.path.basename(p) for p in bat_paths], ["chain_01_to_02.mp4", "clip_03.mp4"])
        bat_res = bat_ns["stitch_episode_with_music_bed"](str(batch_dir), episode_doc, music_path=None, watermark_override=False)
        self.assertTrue(os.path.isfile(bat_res["master_path"]))
        self.assertAlmostEqual(float(bat_res["duration_sec"]), 4.85, delta=0.25)
        info_bat = bat_ns["_probe_media_info"](bat_res["master_path"])
        self.assertTrue(info_bat["has_audio"])
        self.assertAlmostEqual(info_bat["duration"], 4.85, delta=0.25)

    def test_films_colab_batch_staging_supports_auto_and_w6a8(self) -> None:
        nb_auto, _, _ = build_configured_batch_notebook_dict(
            queue_kind="episodes", gcs_bucket="test-bucket", worker_id="test-worker"
        )
        c1_auto = "".join(nb_auto["cells"][1]["source"])
        self.assertIn('PRECISION = "auto"', c1_auto)

        nb_w6a8, _, _ = build_configured_batch_notebook_dict(
            queue_kind="episodes", gcs_bucket="test-bucket", worker_id="test-worker", precision="w6a8"
        )
        c1_w6a8 = "".join(nb_w6a8["cells"][1]["source"])
        self.assertIn('PRECISION = "w6a8"', c1_w6a8)


if __name__ == "__main__":
    unittest.main()
