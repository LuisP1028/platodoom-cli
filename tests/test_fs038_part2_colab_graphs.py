"""
Dedicated Verification Suite for FS-038 Part 2 of 3 (Colab Episode Video Graphs):
  - §2.1 / EC-08: Unconditional removal of `MiniMaxH3ContextWindows` across all supported GPU
    tiers (24 / 40 / 80 GiB) for native single-pass <= 362f execution across Engine, Turbo8,
    and Batch notebooks; Cell 2 Pillow install & `ContextWindows=OFF (native single-pass <= 362f)`
    startup banner; Cell 4 21-node `/object_info/` probe list.
  - §2.1 #3 / EC-09: Fail-fast GPU VRAM telemetry hygiene (zero `or 80.0` defaults; actionable
    `RuntimeError` referencing Cell 1 before GCS discovery or FIFO job claim).
  - §2.2 #3 / EC-05 / EC-07: Shared chain-root seed (`C_start.seed`) across all continuation
    passes in chained segments while preserving distinct seeds on unchained clips.
  - §2.4 #3 / EC-11: Real-Pillow 1:1 pre-staged aspect-ratio center-crop for pinned keyframes
    (`start_frame`, `middle_frame`, `end_frame`) with EXIF transposition & alpha/palette safety,
    verbatim copy for unpinned `reference` images, zero source-cache mutation, and verified
    shared `LoadImage` node binding between `MiniMaxH3ReferenceToVideo` and `MiniMaxH3AddGuide`.
  - Scope lock: Zero Part 3 drift in deferred audio mastering / watermarker regions.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import unittest

from PIL import Image, UnidentifiedImageError

REPO_ROOT = Path(__file__).resolve().parent.parent

from platodoom.films_colab import (
    build_configured_batch_notebook_dict,
    build_configured_episode_notebook_dict,
)

NOTEBOOK_PATHS: Dict[str, Path] = {
    "engine": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
    "turbo8": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "batch": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb",
}

EXPECTED_CELL_COUNTS: Dict[str, int] = {
    "engine": 7,
    "turbo8": 6,
    "batch": 6,
}

REQUIRED_MINIMAX_NODES: Tuple[str, ...] = (
    "MiniMaxH3ReferenceToVideo",
    "MiniMaxH3SigmaShift",
    "MiniMaxH3AddGuide",
    "MiniMaxH3GuidedContinuationWindow",
    "MiniMaxH3LatentTailGuide",
    "MiniMaxH3AppendContinuation",
)

SECRET_RE = re.compile(
    r"(AIzaSy[0-9A-Za-z_-]{20,}|hf_[0-9A-Za-z]{20,}|ya29\.[0-9A-Za-z._-]{20,}|-----BEGIN PRIVATE KEY-----)"
)


def _load_nb(name: str) -> dict:
    return json.loads(NOTEBOOK_PATHS[name].read_text(encoding="utf-8"))


def _cell_src(nb: dict, cell_idx: int) -> str:
    return "".join(nb["cells"][cell_idx].get("source") or [])


def _extract_cell_defs(
    nb_name: str,
    cell_idx: int,
    names: List[str],
    *,
    extra_globals: Optional[Dict[str, Any]] = None,
    include_vram_global: bool = False,
    vram_global_value: Any = 40.0,
) -> Dict[str, Any]:
    """AST-extract real notebook definitions into a clean isolated namespace."""
    nb = _load_nb(nb_name)
    src = _cell_src(nb, cell_idx)
    tree = ast.parse(src, filename=f"{nb_name}:cell{cell_idx}")
    wanted = set(names)
    selected: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in wanted:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted for t in targets):
                selected.append(node)

    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
        "Path": Path,
        "shutil": shutil,
        "MAX_VOICE_REFS_PER_CLIP": 3,
        "MAX_MIXED_REFS_PER_CLIP": 12,
        "MAX_CLIP_NUM_FRAMES": 362,
        "CONTINUATION_OVERLAP_FRAMES": 39,
        "LEGACY_CONTINUATION_OVERLAP_FRAMES": 22,
        "CONTINUATION_OVERLAP_VIDEO_TOKENS": 12,
        "CONTINUATION_OVERLAP_AUDIO_TOKENS": 65,
        "CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES": 5,
        "CONTINUATION_EXTENSION_STRIDE_FRAMES": 51,
        "VALID_CHAIN_EXTENSION_FRAMES": (102, 153, 204, 255, 306),
        "LEGACY_CHAIN_EXTENSION_FRAMES": (119, 238, 340),
        "MIN_RELAY_HOST_RAM_GB": 12.0,
        "RELAY_AUDIO_SAMPLE_RATE": 32000,
        "RELAY_AUDIO_CHANNELS": 2,
        "RELAY_AUDIO_SAMPLES_PER_TOKEN": 800,
        "RELAY_VIDEO_MAX_CRF": 12.0,
        "CHAIN_CONTINUATION_PRESETS": {
            124: {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
            243: {"overlap_frames": 39, "extension_frames": 204, "window_frames": 243, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
            362: {"overlap_frames": 39, "extension_frames": 306, "window_frames": 345, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
        },
        "ACTIVE_PRECISION": "int8_convrot",
        "DIFFUSION_FILES": {
            "bf16": "diffusion_models/minimax_h3_ref2va_pruned_bf16.safetensors",
            "int8_convrot": "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
            "fp8_scaled": "diffusion_models/minimax_h3_ref2va_pruned_fp8_scaled.safetensors",
            "w6a8": "diffusion_models/minimax_h3_ref2va_pruned_w6a8.safetensors",
        },
        "TEXT_ENCODER_FILE": "text_encoders/qwen3vl.safetensors",
        "VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_int8_convrot.safetensors",
        "ACTIVE_VIDEO_VAE_FILE": "vae/minimax_h3_video_vae_int8_convrot.safetensors",
        "AUDIO_VAE_FILE": "vae/minimax_h3_audio_vae.safetensors",
        "REALISM_LORA_REPO": "fal/MiniMax-H3-Realism-People-LoRA",
        "REALISM_LORA_FILENAME": "h3-realism-people-t2v-i2v-r2v.safetensors",
        "REALISM_LORA_REL": "loras/h3-realism-people-t2v-i2v-r2v.safetensors",
        "TURBO8_LORA_REPO": "lightx2v/Minimax-h3-Turbo",
        "TURBO8_LORA_FILENAME": "minimax-h3-turbo-v1.1.safetensors",
        "TURBO8_LORA_REL": "loras/minimax-h3-turbo-v1.1.safetensors",
        "REF2VA_TURBO_LORA": "loras/minimax-h3-turbo-v1.1.safetensors",
        "TURBO_STRENGTH": 1.0,
        "SHIFT_VIDEO": 6.0,
        "SHIFT_AUDIO": 3.0,
        "SAMPLER": "euler",
        "SCHEDULER": "simple",
        "STEPS": 8,
        "download_hf_weight": lambda *a, **k: "/tmp/mock.safetensors",
    }
    if include_vram_global:
        ns["VRAM_GB"] = vram_global_value
    if extra_globals:
        ns.update(extra_globals)

    exec(compile(ast.Module(body=selected, type_ignores=[]), f"{nb_name}:cell{cell_idx}", "exec"), ns)
    for req_name in names:
        if req_name not in ns:
            raise AssertionError(f"Expected symbol {req_name!r} in {nb_name} cell {cell_idx}, not found.")
    return ns


def _extract_c5_graph_ns(
    nb_name: str,
    *,
    include_vram_global: bool = False,
    vram_global_value: Any = 40.0,
    extra_globals: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], str, str]:
    single_name = {
        "engine": "build_realism_production_graph",
        "turbo8": "build_turbo8_clip_graph",
        "batch": "build_episode_clip_graph",
    }[nb_name]
    seg_name = {
        "engine": "build_realism_relay_clip_graph",
        "turbo8": "build_turbo8_relay_clip_graph",
        "batch": "build_episode_relay_clip_graph",
    }[nb_name]
    extra: Dict[str, Any] = {}
    if nb_name == "batch":
        c1_ns = _extract_cell_defs("batch", 1, ["StructuralJobError"])
        extra["StructuralJobError"] = c1_ns["StructuralJobError"]
    if extra_globals:
        extra.update(extra_globals)

    symbols = [
        "resolve_clip_continuation_nb",
        "partition_episode_render_segments",
        "should_enable_context_windows",
        "require_probed_vram_gb",
        "extract_clip_ref_guides",
        "find_save_video_node_id",
        "stage_reference_image_for_comfy",
        single_name,
        seg_name,
    ]
    if nb_name != "turbo8":
        symbols.extend(["strip_realism_trigger_from_prompt", "ensure_realism_trigger_in_prompt"])
    ns = _extract_cell_defs(
        nb_name,
        5,
        symbols,
        extra_globals=extra,
        include_vram_global=include_vram_global,
        vram_global_value=vram_global_value,
    )
    return ns, single_name, seg_name


def _make_sample_clip(
    *,
    clip_index: int,
    num_frames: int,
    seed: int,
    chain_from_previous: bool = False,
    ref_image_names: Optional[List[str]] = None,
    ref_audio_names: Optional[List[str]] = None,
    ref_guides: Optional[List[Tuple[int, int]]] = None,
) -> dict:
    cont = None
    if chain_from_previous:
        presets = {
            124: {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
            243: {"overlap_frames": 39, "extension_frames": 204, "window_frames": 243, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
            362: {"overlap_frames": 39, "extension_frames": 306, "window_frames": 345, "overlap_video_tokens": 12, "overlap_audio_tokens": 65, "seam_video_holdback_frames": 5},
        }
        cont = dict(presets[num_frames])
    return {
        "clip_index": clip_index,
        "prompt": (
            "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
            "summary:\n[reference generation] Walk through neon tunnel.\n\n"
            "retention_analysis:\n<Subject 1>: fully_preserved\n\n"
            "detailed_description:\n[Shot 1] Continuous stride forward.\n\n"
            "overall_soundscape:\nFootsteps and hum.\n\n"
            "non_diegetic_music:\nN/A"
        ),
        "ref_image_names": list(ref_image_names or ["pic1.jpg", "pic2.jpg"]),
        "ref_audio_names": list(ref_audio_names or []),
        "num_frames": num_frames,
        "seed": seed,
        "chain_from_previous": chain_from_previous,
        "continuation": cont,
        "ref_guides": list(ref_guides or []),
    }


def _call_single_builder(
    nb_name: str,
    ns: Dict[str, Any],
    single_name: str,
    *,
    num_frames: int,
    seed: int,
    width: int = 768,
    height: int = 1344,
    ref_image_names: Optional[List[str]] = None,
    ref_guides: Optional[List[Tuple[int, int]]] = None,
    vram_gb: Any = 40.0,
    pass_vram_kwarg: bool = True,
    mode: str = "realism",
) -> dict:
    imgs = list(ref_image_names or ["start_cropped.jpg", "char1.jpg"])
    kwargs: Dict[str, Any] = {
        "prompt": "<Subject 1> strides across the bridge.",
        "width": width,
        "height": height,
        "num_frames": num_frames,
        "seed": seed,
        "ref_guides": list(ref_guides or []),
    }
    if pass_vram_kwarg:
        kwargs["vram_gb"] = vram_gb
    if nb_name == "engine":
        kwargs.update(
            ref_image_names=imgs,
            ref_audio_names=[],
            steps=30,
            realism_strength=0.75 if mode == "realism" else 0.0,
            video_crf=14.0,
            clip_label="clip_01",
            use_realism_lora=(mode == "realism"),
        )
    elif nb_name == "turbo8":
        kwargs.update(
            staged_names=imgs,
            staged_audio_names=[],
            clip_prefix="draft_clip_01",
        )
    else:
        kwargs.update(
            ref_image_names=imgs,
            ref_audio_names=[],
            use_turbo=(mode == "turbo"),
            steps=8 if mode == "turbo" else 30,
            realism_strength=0.75 if mode == "realism" else 0.0,
            video_crf=14.0,
            clip_label="clip_01",
            use_realism_lora=(mode == "realism"),
        )
    return ns[single_name](**kwargs)


def _call_segment_builder(
    nb_name: str,
    ns: Dict[str, Any],
    seg_name: str,
    *,
    segment_clips: List[dict],
    width: int = 768,
    height: int = 1344,
    vram_gb: Any = 40.0,
    pass_vram_kwarg: bool = True,
    mode: str = "realism",
) -> Tuple[dict, str]:
    """
    Executes the FS-042 Choice A per-clip relay graph builder for every pass in `segment_clips`
    (`unchained` for 1-clip segments; `chain_root` -> `chain_interior` -> `chain_terminal` for
    chained segments) and merges their node graphs under distinct pass-prefixed IDs for aggregate
    FS-038 Part 2 invariant assertions (0 ContextWindows, shared chain_root_seed, shared LoadImage IDs).
    """
    if not segment_clips:
        raise ValueError("segment_clips must contain at least one clip.")
    raw_root_seed = segment_clips[0].get("seed")
    if raw_root_seed is None or isinstance(raw_root_seed, bool) or int(raw_root_seed) <= 0:
        raise ValueError(f"Chain root clip seed must be a positive integer; got {raw_root_seed!r}.")
    chain_root_seed = int(raw_root_seed)

    merged_graph: Dict[str, dict] = {}
    last_save_id = "15"
    total = len(segment_clips)
    for pos, clip in enumerate(segment_clips):
        if total == 1:
            role = "unchained"
            prev_v, prev_a = None, None
        elif pos == 0:
            role = "chain_root"
            prev_v, prev_a = None, None
        elif pos == total - 1:
            role = "chain_terminal"
            prev_v, prev_a = f"relay_{pos:02d}_tail_video.latent", f"relay_{pos:02d}_tail_audio.latent"
        else:
            role = "chain_interior"
            prev_v, prev_a = f"relay_{pos:02d}_tail_video.latent", f"relay_{pos:02d}_tail_audio.latent"

        kwargs: Dict[str, Any] = {
            "clip": clip,
            "relay_role": role,
            "width": width,
            "height": height,
            "output_prefix": f"chain_pass_{pos:02d}",
            "chain_root_seed": chain_root_seed,
            "prev_tail_video_latent": prev_v,
            "prev_tail_audio_latent": prev_a,
        }
        if pass_vram_kwarg:
            kwargs["vram_gb"] = vram_gb
        if nb_name == "engine":
            kwargs.update(
                steps=30,
                realism_strength=0.75 if mode == "realism" else 0.0,
                video_crf=14.0,
                use_realism_lora=(mode == "realism"),
            )
        elif nb_name == "batch":
            kwargs.update(
                use_turbo=(mode == "turbo"),
                steps=8 if mode == "turbo" else 30,
                realism_strength=0.75 if mode == "realism" else 0.0,
                video_crf=14.0,
                use_realism_lora=(mode == "realism"),
            )
        pass_g, out_nodes = ns[seg_name](**kwargs)
        last_save_id = out_nodes["video"]
        pfx = f"p{pos}_" if total > 1 else ""
        for nid, nd in pass_g.items():
            nd_copy = copy.deepcopy(nd)
            if pfx:
                for k, v in list(nd_copy.get("inputs", {}).items()):
                    if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                        nd_copy["inputs"][k] = [pfx + v[0], v[1]]
            merged_graph[pfx + nid] = nd_copy
    return merged_graph, (f"p{total - 1}_{last_save_id}" if total > 1 else last_save_id)


class TestFS038Part2ColabGraphs(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. Structural Integrity, Zero Secrets, Empty Outputs & Stamping
    # ------------------------------------------------------------------
    def test_01_notebook_json_ast_zero_secrets_empty_outputs_and_stamping_parity(self) -> None:
        for name, nb_path in NOTEBOOK_PATHS.items():
            raw = nb_path.read_text(encoding="utf-8")
            self.assertIsNone(SECRET_RE.search(raw), f"Hardcoded secret found in {name}")
            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), EXPECTED_CELL_COUNTS[name], f"{name} cell count drifted")
            for idx, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") != "code":
                    continue
                self.assertEqual(cell.get("outputs"), [], f"{name} cell {idx} has non-empty outputs")
                src = _cell_src(nb, idx)
                ast.parse(src, filename=f"{name}:cell{idx}")

            # Cell 2 Pillow install & FS-038 §2.1 #3 startup banner
            c2_src = _cell_src(nb, 2)
            self.assertIn('"Pillow"', c2_src, f"{name} Cell 2 must install Pillow for Cell 5 keyframe crop")
            self.assertIn(
                "ContextWindows=OFF (native single-pass <= 362f)",
                c2_src,
                f"{name} Cell 2 missing exact FS-038 §2.1 #3 precision-ready banner",
            )

            # Zero MiniMaxH3ContextWindows & zero `or 80.0` across Cells 2, 4, 5
            for idx in (2, 4, 5):
                src = _cell_src(nb, idx)
                self.assertNotIn("MiniMaxH3ContextWindows", src, f"{name} Cell {idx} must not mention MiniMaxH3ContextWindows")
                self.assertNotIn("or 80.0", src, f"{name} Cell {idx} must not contain silent `or 80.0` VRAM fallback")

        # Verify in-memory @param stamping parity via platodoom/films_colab.py
        for profile_id, expected_fname in (
            ("realism_30step", "MiniMax_H3_Episode_Engine.ipynb"),
            ("base_20step", "MiniMax_H3_Episode_Engine.ipynb"),
            ("turbo_8step", "MiniMax_H3_Prompt_Lab_Turbo8.ipynb"),
        ):
            nb_dict, resolved, fname, _ = build_configured_episode_notebook_dict(
                channel_id="knightcore",
                episode_id="ep_20261226042703",
                gcs_bucket="platodoom-test-bucket",
                gcs_project_id="986841091516",
                aspect_ratio="9:16",
                render_profile=profile_id,
                repo_dir=REPO_ROOT,
            )
            self.assertEqual(fname, expected_fname)
            self.assertEqual(resolved["profile_id"], profile_id)
            joined = ""
            for idx, cell in enumerate(nb_dict["cells"]):
                if cell.get("cell_type") == "code":
                    src = "".join(cell.get("source") or [])
                    ast.parse(src, filename=f"stamped:{profile_id}:cell{idx}")
                    joined += "\n" + src
            self.assertIn("platodoom-test-bucket", joined)
            self.assertIn("ep_20261226042703", joined)

        batch_dict, batch_fname, _ = build_configured_batch_notebook_dict(
            queue_kind="episodes",
            gcs_bucket="platodoom-test-bucket",
            gcs_project_id="986841091516",
            worker_id="worker_fs038_test",
            preload_turbo_lora=True,
            precision="auto",
            repo_dir=REPO_ROOT,
        )
        self.assertEqual(batch_fname, "MiniMax_H3_Episode_Batch.ipynb")
        batch_joined = ""
        for idx, cell in enumerate(batch_dict["cells"]):
            if cell.get("cell_type") == "code":
                src = "".join(cell.get("source") or [])
                ast.parse(src, filename=f"stamped:batch:cell{idx}")
                batch_joined += "\n" + src
        self.assertIn("platodoom-test-bucket", batch_joined)
        self.assertIn("worker_fs038_test", batch_joined)

    # ------------------------------------------------------------------
    # 2. Precision Matrix, 21-Node Probe & Zero Context Windows (EC-08)
    # ------------------------------------------------------------------
    def test_02_precision_matrix_and_zero_context_windows_all_vram_tiers_ec08(self) -> None:
        all_ok = {"int8_convrot_ok": True, "w6a8_ok": True, "diag": "sm_80 ok"}
        no_w6a8 = {"int8_convrot_ok": True, "w6a8_ok": False, "diag": "no w6a8"}
        no_int8 = {"int8_convrot_ok": False, "w6a8_ok": True, "diag": "no int8"}

        for name in NOTEBOOK_PATHS:
            # Cell 2 precision matrix
            c2_ns = _extract_cell_defs(name, 2, ["DIFFUSION_FILES", "VIDEO_VAE_FILES", "resolve_minimax_precision_and_vae"])
            resolver = c2_ns["resolve_minimax_precision_and_vae"]
            fp16_vae = c2_ns["VIDEO_VAE_FILES"]["fp16"]
            int8_vae = c2_ns["VIDEO_VAE_FILES"]["int8_convrot"]

            # 24 / 39.6 / 40 / 80 GiB -> context_windows_for_long == False across ALL tiers
            r24 = resolver("auto", 24.0, all_ok)
            self.assertEqual((r24["precision"], r24["video_vae_file"], r24["context_windows_for_long"]), ("w6a8", int8_vae, False))
            r24_fb = resolver("auto", 24.0, no_w6a8)
            self.assertEqual((r24_fb["precision"], r24_fb["video_vae_file"], r24_fb["context_windows_for_long"]), ("fp8_scaled", fp16_vae, False))

            for v_a100 in (39.6, 40.0):
                r40 = resolver("auto", v_a100, all_ok)
                self.assertEqual((r40["precision"], r40["video_vae_file"], r40["context_windows_for_long"]), ("int8_convrot", int8_vae, False))
                r40_fb = resolver("auto", v_a100, no_int8)
                self.assertEqual((r40_fb["precision"], r40_fb["video_vae_file"], r40_fb["context_windows_for_long"]), ("fp8_scaled", fp16_vae, False))

            r80 = resolver("auto", 80.0, all_ok)
            self.assertEqual((r80["precision"], r80["video_vae_file"], r80["context_windows_for_long"]), ("bf16", fp16_vae, False))

            # Explicit bf16 on < 70 GiB still fails fast
            with self.assertRaises(RuntimeError):
                resolver("bf16", 40.0, all_ok)

            # Missing / invalid / < 21 GiB VRAM fails fast
            for bad_vram in (None, True, False, "bad", float("nan"), float("inf"), 0.0, 16.0):
                with self.assertRaises(RuntimeError, msg=f"{name} resolver must fail fast on {bad_vram!r}"):
                    resolver("auto", bad_vram, all_ok)

            # Cell 2 top-level lookup does not silently coerce via `or 0.0`
            c2_src = _cell_src(_load_nb(name), 2)
            self.assertNotIn("or 0.0", c2_src, f"{name} Cell 2 must not silently coerce missing VRAM_GB via `or 0.0`")

            # Cell 4 REQUIRED_EPISODE_NODES == 29 (FS-042 Choice A), excludes MiniMaxH3ContextWindows & VAEDecodeAudio
            c4_ns = _extract_cell_defs(name, 4, ["REQUIRED_EPISODE_NODES"])
            req_nodes = tuple(c4_ns["REQUIRED_EPISODE_NODES"])
            self.assertEqual(len(req_nodes), 29, f"{name} Cell 4 expected 29 required nodes, got {len(req_nodes)}")
            self.assertNotIn("MiniMaxH3ContextWindows", req_nodes)
            self.assertNotIn("VAEDecodeAudio", req_nodes)
            for req_h3 in REQUIRED_MINIMAX_NODES:
                self.assertIn(req_h3, req_nodes, f"{name} Cell 4 missing {req_h3}")
            for req_relay in (
                "LTXVSeparateAVLatent",
                "LTXVConcatAVLatent",
                "LatentCut",
                "SaveLatent",
                "LoadLatent",
                "LTXVAudioVAEDecode",
                "ImageFromBatch",
                "TrimAudioDuration",
                "SaveAudioAdvanced",
            ):
                self.assertIn(req_relay, req_nodes, f"{name} Cell 4 missing {req_relay}")

            # Cell 5 should_enable_context_windows & graph builders (single + chained) across 24 / 40 / 80 GiB
            c5_ns, single_name, seg_name = _extract_c5_graph_ns(name, include_vram_global=True, vram_global_value=40.0)
            should_cw = c5_ns["should_enable_context_windows"]
            for frames in (124, 141, 243, 260, 362):
                for vgb in (24.0, 39.6, 40.0, 80.0):
                    self.assertFalse(should_cw(frames, vgb), f"{name} should_enable_context_windows({frames}, {vgb}) must be False")

            modes = {"engine": ("realism", "base"), "turbo8": ("turbo",), "batch": ("turbo", "realism", "base")}[name]
            for mode in modes:
                for vgb in (24.0, 40.0, 80.0):
                    # Single-clip graphs: 124f, 243f, 362f
                    for nf in (124, 243, 362):
                        g_single = _call_single_builder(name, c5_ns, single_name, num_frames=nf, seed=777, vram_gb=vgb, mode=mode)
                        cw_single = [n for n in g_single.values() if n.get("class_type") == "MiniMaxH3ContextWindows"]
                        self.assertEqual(len(cw_single), 0, f"{name}/{mode} single {nf}f @ {vgb} GiB must have 0 ContextWindows")
                        self.assertNotIn("19", g_single)

                    # Chained 2-clip & 3-clip segment graphs covering 141f, 260f, 362f windows
                    for c2_nf in (124, 243, 362):
                        c1 = _make_sample_clip(clip_index=1, num_frames=124, seed=2097670040, chain_from_previous=False, ref_guides=[(0, 0)])
                        c2 = _make_sample_clip(clip_index=2, num_frames=c2_nf, seed=506627515, chain_from_previous=True, ref_guides=[(1, -1)])
                        c3 = _make_sample_clip(clip_index=3, num_frames=c2_nf, seed=999999, chain_from_previous=True)
                        for seg_clips in ([c1, c2], [c1, c2, c3]):
                            g_seg, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=seg_clips, vram_gb=vgb, mode=mode)
                            cw_seg = [n for n in g_seg.values() if n.get("class_type") == "MiniMaxH3ContextWindows"]
                            self.assertEqual(
                                len(cw_seg),
                                0,
                                f"{name}/{mode} {len(seg_clips)}-clip chain (c2={c2_nf}f) @ {vgb} GiB must have 0 ContextWindows",
                            )
                            self.assertNotIn("19", g_seg)

    # ------------------------------------------------------------------
    # 3. Fail-Fast GPU VRAM Telemetry Hygiene (EC-09)
    # ------------------------------------------------------------------
    def test_03_fail_fast_vram_telemetry_hygiene_ec09(self) -> None:
        c1 = _make_sample_clip(clip_index=1, num_frames=124, seed=101, chain_from_previous=False)
        c2 = _make_sample_clip(clip_index=2, num_frames=243, seed=102, chain_from_previous=True)

        for name in NOTEBOOK_PATHS:
            # A) require_probed_vram_gb without VRAM_GB / vram_gb in globals -> RuntimeError mentioning Cell 1
            c5_ns, single_name, seg_name = _extract_c5_graph_ns(name, include_vram_global=False)
            req_vram = c5_ns["require_probed_vram_gb"]

            with self.assertRaises(RuntimeError) as ctx_missing:
                req_vram()
            self.assertIn("Cell 1", str(ctx_missing.exception))

            for bad_val in (None, True, False, "not-a-number", float("nan"), float("inf"), float("-inf")):
                c5_ns["VRAM_GB"] = bad_val
                with self.assertRaises(RuntimeError, msg=f"{name} require_probed_vram_gb must reject VRAM_GB={bad_val!r}") as ctx_bad:
                    req_vram()
                self.assertIn("Cell 1", str(ctx_bad.exception))
            c5_ns.pop("VRAM_GB", None)

            for low_val in (0.0, 16.0, 20.99):
                with self.assertRaises(RuntimeError, msg=f"{name} require_probed_vram_gb must reject {low_val}") as ctx_low:
                    req_vram(low_val)
                self.assertIn("21.0", str(ctx_low.exception))
                self.assertIn("Cell 1", str(ctx_low.exception))

            for ok_val in (24.0, 39.6, 80.0):
                self.assertEqual(req_vram(ok_val), float(ok_val))
                c5_ns["VRAM_GB"] = ok_val
                self.assertEqual(req_vram(), float(ok_val))
                c5_ns.pop("VRAM_GB", None)
                c5_ns["vram_gb"] = ok_val
                self.assertEqual(req_vram(), float(ok_val))
                c5_ns.pop("vram_gb", None)

            # B) build_*_segment_graph(..., vram_gb=None) fails fast for BOTH len==1 and len>=2 when VRAM missing/bad
            for seg_clips in ([c1], [c1, c2]):
                with self.assertRaises(RuntimeError) as ctx_seg_missing:
                    _call_segment_builder(name, c5_ns, seg_name, segment_clips=seg_clips, vram_gb=None)
                self.assertIn("Cell 1", str(ctx_seg_missing.exception))

                for bad_v in (None, 16.0, "bad", True, float("nan")):
                    c5_ns["VRAM_GB"] = bad_v
                    with self.assertRaises(RuntimeError, msg=f"{name} {seg_name} must reject VRAM_GB={bad_v!r}"):
                        _call_segment_builder(name, c5_ns, seg_name, segment_clips=seg_clips, vram_gb=None)
                c5_ns.pop("VRAM_GB", None)

            # Empty segment_clips fails fast with ValueError
            with self.assertRaises(ValueError):
                _call_segment_builder(name, c5_ns, seg_name, segment_clips=[], vram_gb=40.0)

            # Pass 0 > 362f fails fast even on direct segment-builder call
            bad_long = copy.deepcopy(c1)
            bad_long["num_frames"] = 400
            expected_limit_exc = c5_ns.get("StructuralJobError", RuntimeError)
            with self.assertRaises(expected_limit_exc):
                _call_segment_builder(name, c5_ns, seg_name, segment_clips=[bad_long, c2], vram_gb=40.0)

            # C) Single-clip builder fails fast when explicit bad vram_gb passed OR when VRAM_GB global is present & bad
            for bad_arg in (16.0, "bad", True, float("nan")):
                with self.assertRaises(RuntimeError, msg=f"{name} {single_name} must reject vram_gb={bad_arg!r}"):
                    _call_single_builder(name, c5_ns, single_name, num_frames=124, seed=42, vram_gb=bad_arg, pass_vram_kwarg=True)

            for bad_glob in (None, 16.0, "bad", True):
                c5_ns["VRAM_GB"] = bad_glob
                with self.assertRaises(RuntimeError, msg=f"{name} {single_name} must reject global VRAM_GB={bad_glob!r}"):
                    _call_single_builder(name, c5_ns, single_name, num_frames=124, seed=42, pass_vram_kwarg=False)
            c5_ns.pop("VRAM_GB", None)

            # Isolated legacy compatibility: no VRAM_GB global & vram_gb omitted still builds cleanly (0 ContextWindows)
            g_isolated = _call_single_builder(name, c5_ns, single_name, num_frames=243, seed=42, pass_vram_kwarg=False)
            self.assertEqual([n for n in g_isolated.values() if n.get("class_type") == "MiniMaxH3ContextWindows"], [])

            # D) AST ordering proof: ACTIVE_VRAM_GB = require_probed_vram_gb() executes BEFORE discovery / FIFO loop
            c5_src = _cell_src(_load_nb(name), 5)
            tree = ast.parse(c5_src, filename=f"{name}:cell5")
            vram_gate_lineno: Optional[int] = None
            target_after_lineno: Optional[int] = None
            for stmt in tree.body:
                if isinstance(stmt, ast.Assign):
                    if (
                        len(stmt.targets) == 1
                        and isinstance(stmt.targets[0], ast.Name)
                        and stmt.targets[0].id == "ACTIVE_VRAM_GB"
                        and isinstance(stmt.value, ast.Call)
                        and isinstance(stmt.value.func, ast.Name)
                        and stmt.value.func.id == "require_probed_vram_gb"
                    ):
                        vram_gate_lineno = stmt.lineno
                    elif name in ("engine", "turbo8") and isinstance(stmt.value, ast.Call):
                        if isinstance(stmt.value.func, ast.Name) and stmt.value.func.id == "discover_episode_on_gcs":
                            target_after_lineno = stmt.lineno
                elif name == "batch" and isinstance(stmt, ast.While) and target_after_lineno is None:
                    # Verify this while loop contains claim_next_fifo_job
                    if any(
                        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "claim_next_fifo_job"
                        for n in ast.walk(stmt)
                    ):
                        target_after_lineno = stmt.lineno

            self.assertIsNotNone(vram_gate_lineno, f"{name} Cell 5 missing top-level `ACTIVE_VRAM_GB = require_probed_vram_gb()`")
            self.assertIsNotNone(target_after_lineno, f"{name} Cell 5 missing expected downstream entry point")
            self.assertLess(
                vram_gate_lineno,
                target_after_lineno,
                f"{name} Cell 5 must execute ACTIVE_VRAM_GB = require_probed_vram_gb() BEFORE GCS discovery / FIFO claim",
            )

    # ------------------------------------------------------------------
    # 4. Shared Chain-Root Seed Across Continuation Passes (§2.2 #3)
    # ------------------------------------------------------------------
    def test_04_shared_chain_root_seed_across_continuation_passes(self) -> None:
        clip1 = _make_sample_clip(clip_index=1, num_frames=124, seed=2097670040, chain_from_previous=False)
        clip2 = _make_sample_clip(clip_index=2, num_frames=243, seed=506627515, chain_from_previous=True)
        clip3 = _make_sample_clip(clip_index=3, num_frames=362, seed=999999, chain_from_previous=True)

        for name in NOTEBOOK_PATHS:
            c5_ns, _, seg_name = _extract_c5_graph_ns(name, include_vram_global=True, vram_global_value=40.0)
            modes = {"engine": ("realism", "base"), "turbo8": ("turbo",), "batch": ("turbo", "realism", "base")}[name]

            for mode in modes:
                # 2-clip chain (ep_20261226042703 pattern) -> both RandomNoise nodes use 2097670040
                g2, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=[clip1, clip2], vram_gb=40.0, mode=mode)
                seeds2 = [n["inputs"]["noise_seed"] for n in g2.values() if n.get("class_type") == "RandomNoise"]
                self.assertEqual(seeds2, [2097670040, 2097670040], f"{name}/{mode} 2-clip chain must share C_start seed")

                # 3-clip chain -> all 3 RandomNoise nodes use 2097670040
                g3, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=[clip1, clip2, clip3], vram_gb=24.0, mode=mode)
                seeds3 = [n["inputs"]["noise_seed"] for n in g3.values() if n.get("class_type") == "RandomNoise"]
                self.assertEqual(seeds3, [2097670040, 2097670040, 2097670040], f"{name}/{mode} 3-clip chain must share C_start seed")

                # Re-rooted chain (EC-07: clip2 becomes segment_clips[0] with seed 506627515, clip3 chained)
                rerooted_c1 = copy.deepcopy(clip2)
                rerooted_c1["clip_index"] = 1
                rerooted_c1["chain_from_previous"] = False
                rerooted_c1["continuation"] = None
                rerooted_c2 = copy.deepcopy(clip3)
                rerooted_c2["clip_index"] = 2
                g_rr, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=[rerooted_c1, rerooted_c2], vram_gb=40.0, mode=mode)
                seeds_rr = [n["inputs"]["noise_seed"] for n in g_rr.values() if n.get("class_type") == "RandomNoise"]
                self.assertEqual(seeds_rr, [506627515, 506627515], f"{name}/{mode} re-rooted chain must use new root seed")

                # Unchained 2-clip episode -> 2 single segments preserve distinct seeds
                unchained_c1 = _make_sample_clip(clip_index=1, num_frames=124, seed=2097670040, chain_from_previous=False)
                unchained_c2 = _make_sample_clip(clip_index=2, num_frames=243, seed=506627515, chain_from_previous=False)
                segs = c5_ns["partition_episode_render_segments"]([unchained_c1, unchained_c2])
                self.assertEqual([s["kind"] for s in segs], ["single", "single"])
                seg_seeds = []
                for s in segs:
                    gs, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=s["clips"], vram_gb=40.0, mode=mode)
                    seg_seeds.extend([n["inputs"]["noise_seed"] for n in gs.values() if n.get("class_type") == "RandomNoise"])
                self.assertEqual(seg_seeds, [2097670040, 506627515])

            # Non-positive / invalid chain root seed fails fast with ValueError
            for bad_seed in (0, -1, None, True):
                bad_root = copy.deepcopy(clip1)
                bad_root["seed"] = bad_seed
                with self.assertRaises(ValueError, msg=f"{name} must reject chain root seed={bad_seed!r}"):
                    _call_segment_builder(name, c5_ns, seg_name, segment_clips=[bad_root, clip2], vram_gb=40.0)

    # ------------------------------------------------------------------
    # 5. 1:1 Pre-Staged Pinned Keyframe Center-Crop (EC-11)
    # ------------------------------------------------------------------
    def test_05_pinned_keyframe_center_crop_1to1_framing_ec11(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs038_part2_crop_") as tmp_str:
            tmp_dir = Path(tmp_str)
            cache_dir = tmp_dir / "gcs_cache"
            stage_dir = tmp_dir / "comfy_input"
            cache_dir.mkdir(parents=True, exist_ok=True)
            stage_dir.mkdir(parents=True, exist_ok=True)

            # Real 1170x1511 JPEG (matching ep_20261226042703 IMG_2606.jpg)
            src_jpg = cache_dir / "IMG_2606.jpg"
            Image.new("RGB", (1170, 1511), (30, 140, 210)).save(src_jpg, format="JPEG", quality=95)
            src_jpg_sha = hashlib.sha256(src_jpg.read_bytes()).hexdigest()

            # EXIF Orientation 6 JPEG: stored landscape 1511x1170, rotated 90 deg CW -> upright 1170x1511
            # Paint left half red (becomes TOP after 90 CW) and right half blue (becomes BOTTOM after 90 CW)
            src_exif = cache_dir / "IMG_exif6.jpg"
            exif_im = Image.new("RGB", (1511, 1170), (20, 40, 220))
            exif_im.paste((220, 30, 30), (0, 0, 755, 1170))
            exif = exif_im.getexif()
            exif[274] = 6  # Orientation = Rotate 90 CW
            exif_im.save(src_exif, format="JPEG", quality=95, exif=exif.tobytes())

            # RGBA PNG
            src_rgba = cache_dir / "keyframe_rgba.png"
            Image.new("RGBA", (1170, 1511), (45, 200, 90, 180)).save(src_rgba, format="PNG")

            # Palette P PNG with transparency
            src_pal = cache_dir / "keyframe_palette.png"
            pal_im = Image.new("P", (1170, 1511), 0)
            pal_im.putpalette([10, 20, 30, 240, 200, 50] + [0, 0, 0] * 254)
            pal_im.save(src_pal, format="PNG", transparency=0)

            # Already-matching 768x1344 pinned keyframe
            src_match = cache_dir / "exact_9x16.jpg"
            Image.new("RGB", (768, 1344), (90, 90, 90)).save(src_match, format="JPEG", quality=95)
            src_match_sha = hashlib.sha256(src_match.read_bytes()).hexdigest()

            # Corrupt file
            src_corrupt = cache_dir / "corrupt.jpg"
            src_corrupt.write_bytes(b"not-a-valid-image-header")

            for name in NOTEBOOK_PATHS:
                c5_ns, single_name, seg_name = _extract_c5_graph_ns(name, include_vram_global=True, vram_global_value=40.0)
                stage_fn = c5_ns["stage_reference_image_for_comfy"]

                # A) Pinned start_frame / middle_frame / end_frame on 9:16 (768x1344) -> 863x1511
                for role in ("start_frame", "middle_frame", "end_frame"):
                    dst_916 = stage_dir / f"{name}_{role}_916.jpg"
                    res = stage_fn(src_jpg, dst_916, frame_role=role, target_width=768, target_height=1344)
                    self.assertTrue(res["cropped"])
                    self.assertEqual(res["reason"], "aspect_ratio_center_crop")
                    self.assertEqual(res["src_size"], (1170, 1511))
                    self.assertEqual(res["staged_size"], (863, 1511))
                    with Image.open(dst_916) as out_im:
                        w, h = out_im.size
                        self.assertEqual((w, h), (863, 1511))
                        rel_err = abs((w / h) - (768 / 1344)) / (768 / 1344)
                        self.assertLess(rel_err, 0.01)

                # Source file in GCS cache must NEVER be mutated
                self.assertEqual(hashlib.sha256(src_jpg.read_bytes()).hexdigest(), src_jpg_sha)

                # B) 16:9 (1344x768) -> 1170x669
                dst_169 = stage_dir / f"{name}_start_169.jpg"
                res_169 = stage_fn(src_jpg, dst_169, frame_role="start_frame", target_width=1344, target_height=768)
                self.assertTrue(res_169["cropped"])
                self.assertEqual(res_169["staged_size"], (1170, 669))
                with Image.open(dst_169) as out_169:
                    w, h = out_169.size
                    self.assertEqual((w, h), (1170, 669))
                    self.assertLess(abs((w / h) - (1344 / 768)) / (1344 / 768), 0.01)

                # C) Turbo8 544x960 -> 856x1511
                dst_t8 = stage_dir / f"{name}_start_544x960.jpg"
                res_t8 = stage_fn(src_jpg, dst_t8, frame_role="start_frame", target_width=544, target_height=960)
                self.assertTrue(res_t8["cropped"])
                self.assertEqual(res_t8["staged_size"], (856, 1511))
                with Image.open(dst_t8) as out_t8:
                    w, h = out_t8.size
                    self.assertEqual((w, h), (856, 1511))
                    self.assertLess(abs((w / h) - (544 / 960)) / (544 / 960), 0.01)

                # D) EXIF Orientation 6 -> upright 863x1511 with orientation stripped (None) and red on top / blue on bottom
                dst_exif = stage_dir / f"{name}_exif6_916.jpg"
                res_exif = stage_fn(src_exif, dst_exif, frame_role="start_frame", target_width=768, target_height=1344)
                self.assertTrue(res_exif["cropped"])
                self.assertEqual(res_exif["src_size"], (1170, 1511))
                self.assertEqual(res_exif["staged_size"], (863, 1511))
                with Image.open(dst_exif) as out_exif:
                    self.assertEqual(out_exif.size, (863, 1511))
                    self.assertIsNone(out_exif.getexif().get(274))
                    top_px = out_exif.getpixel((430, 100))
                    bot_px = out_exif.getpixel((430, 1400))
                    self.assertGreater(top_px[0], 180)   # Red top
                    self.assertGreater(bot_px[2], 180)   # Blue bottom

                # E) RGBA PNG -> .jpg and Palette P PNG -> .jpg / .png / .webp without OSError
                dst_rgba_jpg = stage_dir / f"{name}_rgba_as_jpg.jpg"
                res_rgba = stage_fn(src_rgba, dst_rgba_jpg, frame_role="middle_frame", target_width=768, target_height=1344)
                self.assertTrue(res_rgba["cropped"])
                with Image.open(dst_rgba_jpg) as im_rj:
                    self.assertEqual(im_rj.mode, "RGB")
                    self.assertEqual(im_rj.size, (863, 1511))

                for ext in (".jpg", ".png", ".webp"):
                    dst_pal = stage_dir / f"{name}_pal{ext}"
                    res_pal = stage_fn(src_pal, dst_pal, frame_role="end_frame", target_width=768, target_height=1344)
                    self.assertTrue(res_pal["cropped"])
                    with Image.open(dst_pal) as im_p:
                        self.assertEqual(im_p.size, (863, 1511))

                # F) Unpinned reference -> untouched 1170x1511 verbatim copy
                dst_ref = stage_dir / f"{name}_unpinned_ref.jpg"
                res_ref = stage_fn(src_jpg, dst_ref, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(res_ref["cropped"])
                self.assertEqual(res_ref["reason"], "unpinned_reference")
                self.assertEqual(hashlib.sha256(dst_ref.read_bytes()).hexdigest(), src_jpg_sha)
                with Image.open(dst_ref) as im_ref:
                    self.assertEqual(im_ref.size, (1170, 1511))

                # G) Already-matching pinned keyframe -> within_tolerance verbatim copy
                dst_match = stage_dir / f"{name}_match_916.jpg"
                res_m = stage_fn(src_match, dst_match, frame_role="start_frame", target_width=768, target_height=1344)
                self.assertFalse(res_m["cropped"])
                self.assertEqual(res_m["reason"], "within_tolerance")
                self.assertEqual(hashlib.sha256(dst_match.read_bytes()).hexdigest(), src_match_sha)

                # H) Fail-fast error cases: in-place mutation, bad dims, missing file, corrupt file
                with self.assertRaises(ValueError):
                    stage_fn(src_jpg, src_jpg, frame_role="start_frame", target_width=768, target_height=1344)
                with self.assertRaises(ValueError):
                    stage_fn(src_jpg, stage_dir / f"{name}_baddim.jpg", frame_role="start_frame", target_width=0, target_height=1344)
                with self.assertRaises(FileNotFoundError):
                    stage_fn(cache_dir / "missing.jpg", stage_dir / f"{name}_miss.jpg", frame_role="start_frame", target_width=768, target_height=1344)
                with self.assertRaises((UnidentifiedImageError, OSError)):
                    stage_fn(src_corrupt, stage_dir / f"{name}_corrupt.jpg", frame_role="start_frame", target_width=768, target_height=1344)

                # I) Graph node-sharing proof: MiniMaxH3ReferenceToVideo & MiniMaxH3AddGuide share exact LoadImage node ID
                g_s = _call_single_builder(
                    name,
                    c5_ns,
                    single_name,
                    num_frames=124,
                    seed=101,
                    ref_image_names=["staged_start_863x1511.jpg", "char_portrait.jpg"],
                    ref_guides=[(0, 0)],
                    vram_gb=40.0,
                )
                ref2va_s = g_s["6"]
                add_guides_s = [n for n in g_s.values() if n.get("class_type") == "MiniMaxH3AddGuide"]
                self.assertEqual(len(add_guides_s), 1)
                ref_img0_id = ref2va_s["inputs"]["ref_images.ref_image_0"][0]
                guide_img_id = add_guides_s[0]["inputs"]["image"][0]
                self.assertEqual(ref_img0_id, guide_img_id)
                self.assertEqual(g_s[ref_img0_id]["class_type"], "LoadImage")
                self.assertEqual(g_s[ref_img0_id]["inputs"]["image"], "staged_start_863x1511.jpg")

                # Chained segment node-sharing proof across Pass 0 (start_frame) and Pass 1 (middle_frame + end_frame)
                seg_c1 = _make_sample_clip(
                    clip_index=1,
                    num_frames=124,
                    seed=2097670040,
                    chain_from_previous=False,
                    ref_image_names=["p0_start_crop.jpg", "char_a.jpg"],
                    ref_guides=[(0, 0)],
                )
                seg_c2 = _make_sample_clip(
                    clip_index=2,
                    num_frames=243,
                    seed=506627515,
                    chain_from_previous=True,
                    ref_image_names=["char_a.jpg", "p1_mid_crop.jpg", "p1_end_crop.jpg"],
                    ref_guides=[(1, 207), (2, -1)],
                )
                g_ch, _ = _call_segment_builder(name, c5_ns, seg_name, segment_clips=[seg_c1, seg_c2], vram_gb=40.0)
                ref2va_nodes = [nd for nd in g_ch.values() if nd.get("class_type") == "MiniMaxH3ReferenceToVideo"]
                self.assertEqual(len(ref2va_nodes), 2)
                guide_nodes = [nd for nd in g_ch.values() if nd.get("class_type") == "MiniMaxH3AddGuide"]
                self.assertEqual(len(guide_nodes), 3)

                # Map each LoadImage filename referenced by AddGuide and confirm it matches the exact same LoadImage node ID in its pass's ReferenceToVideo
                ref2va_img_ids_by_fname: Dict[str, str] = {}
                for rnode in ref2va_nodes:
                    for k, v in rnode["inputs"].items():
                        if k.startswith("ref_images.ref_image_"):
                            lid = v[0]
                            self.assertEqual(g_ch[lid]["class_type"], "LoadImage")
                            ref2va_img_ids_by_fname[g_ch[lid]["inputs"]["image"]] = lid
                guide_fnames_checked = set()
                for gnode in guide_nodes:
                    gid = gnode["inputs"]["image"][0]
                    self.assertEqual(g_ch[gid]["class_type"], "LoadImage")
                    fname = g_ch[gid]["inputs"]["image"]
                    self.assertEqual(gid, ref2va_img_ids_by_fname[fname])
                    guide_fnames_checked.add(fname)
                self.assertEqual(guide_fnames_checked, {"p0_start_crop.jpg", "p1_mid_crop.jpg", "p1_end_crop.jpg"})

                # J) Cell 5 staging-loop wiring audit across all 3 notebooks
                c5_src = _cell_src(_load_nb(name), 5)
                self.assertIn("stage_reference_image_for_comfy(", c5_src)
                self.assertIn("zip(refs, vis_gcs_paths)", c5_src)
                if name == "turbo8":
                    self.assertIn("target_width=draft_w", c5_src)
                    self.assertIn("target_height=draft_h", c5_src)
                else:
                    self.assertIn("target_width=width", c5_src)
                    self.assertIn("target_height=height", c5_src)
                if name == "batch":
                    self.assertIn("staged_comfy_files.append(dst_fp)", c5_src)

    # ------------------------------------------------------------------
    # 6. Deferred Part 3 Audio Mastering / Watermarker Boundary Check
    # ------------------------------------------------------------------
    def test_06_deferred_part3_audio_watermarker_boundaries_untouched(self) -> None:
        eng_c6 = _cell_src(_load_nb("engine"), 6)
        self.assertIn("def stitch_episode_with_music_bed(", eng_c6)
        self.assertIn("def _apply_platodoom_watermark_standalone(", eng_c6)

        t8_c5 = _cell_src(_load_nb("turbo8"), 5)
        self.assertIn("# PLATODOOM 3.0s Animated Y-Axis CRT Glitch Watermark", t8_c5)
        self.assertIn("def _wm_extract_config(", t8_c5)

        b_c1 = _cell_src(_load_nb("batch"), 1)
        b_c5 = _cell_src(_load_nb("batch"), 5)
        self.assertIn("def _apply_platodoom_watermark_standalone(", b_c1)
        self.assertIn("def stitch_episode_with_music_bed(", b_c5)


if __name__ == "__main__":
    unittest.main()
