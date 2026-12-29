"""
Dedicated Verification Suite for FS-046 Part 3 of 3
(All 3 Colab Episode Notebooks — Fail-Fast ComfyUI >= v0.49.1 Preflight, L4 <= 1536 px Reference Cap,
20-Step Stock Base Parity, 4-Stage ComfyUI Voice Swap Pipeline, Opt-In Precision Override Hard Audio
Latent Lock + Ambient Bed, FS-042 Chained Relay & FS-045 Batch Cross-Channel Isolation, and
`platodoom/films_colab.py` Staging Alignment).

Covers every group V1..V6 in `architecture-and-dag.md` §5 and `functional_specification_046.md`
Part 3 scope (§1.3 F-01..F-08, §2.2 #2, §3.2–§3.4, §4, §5.3, §6 EC-03/04/06/07/09/10/12..16, §7.1 #3).
"""

from __future__ import annotations

import ast
from contextlib import redirect_stdout
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
import unittest

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import ChannelGCSStore, validate_episode_manifest
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.films_colab import (
    _align_manifest_for_target_profile,
    _queue_requires_turbo_preload,
    _queue_requires_realism_preload,
    build_configured_episode_notebook_dict,
    stage_episode_colab_notebook,
)

NOTEBOOK_PATHS: Dict[str, Path] = {
    "engine": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
    "turbo8": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "batch": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb",
}
ALL_5_NOTEBOOKS: Dict[str, Tuple[Path, int, int]] = {
    "engine": (REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb", 7, 6),
    "turbo8": (REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb", 6, 5),
    "batch": (REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb", 6, 1),
    "swap": (REPO_ROOT / "notebooks" / "MiniMax_H3_Character_Swap.ipynb", 6, 5),
    "swap_batch": (REPO_ROOT / "notebooks" / "MiniMax_H3_Character_Swap_Batch.ipynb", 6, 1),
}


def _load_nb(name: str) -> dict:
    return json.loads(NOTEBOOK_PATHS[name].read_text(encoding="utf-8"))


def _cell_src(nb: dict, idx: int) -> str:
    return "".join(nb["cells"][idx].get("source") or [])


def _extract_defs_from_cell(
    nb_name: str,
    cell_idx: int,
    *,
    func_names: set[str] = frozenset(),
    assign_names: set[str] = frozenset(),
    extra_globals: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    nb = _load_nb(nb_name)
    src = _cell_src(nb, cell_idx)
    tree = ast.parse(src, filename=f"{nb_name}:cell{cell_idx}")
    selected: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in func_names:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            t_names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in assign_names for t in t_names):
                selected.append(node)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            # Skip Colab/torch/IPython imports during lightweight helper extraction
            raw_mod = getattr(node, "module", "") or ""
            names_imp = [a.name for a in node.names]
            if any(x in raw_mod for x in ("torch", "IPython", "google.colab", "huggingface_hub")):
                continue
            if any(n in ("torch", "psutil") for n in names_imp):
                continue
            selected.append(node)

    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
        "json": json,
        "math": math,
        "struct": struct,
        "time": time,
        "shutil": shutil,
        "subprocess": subprocess,
        "urllib": __import__("urllib.request"),
        "http": __import__("http.client"),
        "Path": Path,
        "COMFY_DIR": "/content/ComfyUI",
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
        "VRAM_GB": 24.0,
        "download_hf_weight": lambda *a, **k: "/tmp/mock.safetensors",
    }
    if nb_name == "batch":
        c1_tree = ast.parse(_cell_src(nb, 1), filename="batch:cell1")
        c1_cls = [n for n in c1_tree.body if isinstance(n, ast.ClassDef) and n.name in {"StructuralJobError", "JobAbortedByFenceOrCancel"}]
        exec(compile(ast.Module(body=c1_cls, type_ignores=[]), "batch:cell1", "exec"), ns)
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell{cell_idx}", "exec"), ns)
    return ns


def _extract_c5_full_fs046_ns(nb_name: str, *, extra_globals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    single_fn = {
        "engine": "build_realism_production_graph",
        "turbo8": "build_turbo8_clip_graph",
        "batch": "build_episode_clip_graph",
    }[nb_name]
    relay_fn = {
        "engine": "build_realism_relay_clip_graph",
        "turbo8": "build_turbo8_relay_clip_graph",
        "batch": "build_episode_relay_clip_graph",
    }[nb_name]
    funcs = {
        "format_clip_index_token",
        "relay_checkpoint_paths",
        "expected_relay_clip_counts",
        "_raise_dialogue_preflight_error",
        "is_dialogue_track_locked",
        "clip_dialogue_hash",
        "resolve_clip_dialogue_spec",
        "probe_wav_exact_samples",
        "verify_dialogue_wav_pair",
        "download_dialogue_wav_pair_hash_scoped",
        "relay_meta_checkpoint_path",
        "load_relay_meta",
        "save_relay_meta",
        "check_clip_dialogue_hash_match",
        "record_clip_relay_meta",
        "should_reuse_standalone_clip_checkpoint",
        "resolve_clip_continuation_nb",
        "partition_episode_render_segments",
        "should_enable_context_windows",
        "require_probed_vram_gb",
        "extract_clip_ref_guides",
        "find_save_video_node_id",
        "stage_reference_image_for_comfy",
        "strip_realism_trigger_from_prompt",
        "ensure_realism_trigger_in_prompt",
        "verify_safetensors_latent_file",
        "verify_relay_video_part",
        "verify_relay_audio_part",
        "resolve_relay_chain_execution_plan",
        "_raise_voice_swap_error",
        "resolve_ref_image_max_edge_px",
        "resolve_clip_voice_mode_nb",
        "resolve_room_acoustics_nb",
        "_evaluate_voice_ref_hygiene_nb",
        "resolve_clip_voice_swap_spec",
        "compute_voice_swap_spec_hash",
        "verify_and_stage_voice_swap_assets",
        "align_wav_32k_to_800_samples_nb",
        "build_chained_guide_32k_window_wav",
        "compute_hard_audio_mask_tokens",
        "write_hard_audio_denoise_mask_png",
        "offload_minimax_vram_for_voice_swap",
        "ensure_seed_vc_v2_weights_downloaded",
        "run_seed_vc_v2_conversion",
        "align_converted_vocal_to_source_stem",
        "build_room_acoustics_reverb_inputs",
        "build_voice_swap_stage1_separation_graph",
        "_probe_audio_metrics_ffmpeg",
        "assert_vocal_stem_audible",
        "build_voice_swap_stage3_to_4_graph",
        "build_voice_swap_stage2_to_4_graph",
        "build_precision_override_acoustic_mix_graph",
        "prepare_precision_override_ambient_bed",
        "verify_output_audio_quality_and_parity",
        "apply_headroom_limiter_and_package_clip_audio",
        "submit_comfyui_audio_graph",
        "_extract_lossless_clip_audio",
        "execute_post_render_voice_swap_clip",
        "execute_post_render_precision_override_audio",
        "mux_standalone_clip_with_audio_lossless_video",
        "check_clip_audio_fingerprint_match",
        single_fn,
        relay_fn,
    }
    assigns = {
        "MIN_VOICE_DURATION_SEC",
        "MAX_VOICE_DURATION_SEC",
        "MAX_TOTAL_VOICE_DURATION_SEC",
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
        "DIALOGUE_GUIDE_SAMPLE_RATE",
        "DIALOGUE_GUIDE_SAMPLES_PER_TOKEN",
        "DIALOGUE_MASTER_SAMPLE_RATE",
        "DIALOGUE_MASTER_SAMPLES_PER_TOKEN",
        "STANDALONE_AUDIO_TOKENS_BY_FRAMES",
        "CHAINED_AUDIO_TOKENS_BY_FRAMES",
        "CHAIN_CONTINUATION_PRESETS",
        "REF_IMAGE_MAX_EDGE_PX",
        "VOICE_SWAP_LATENCY_BUDGET_SEC",
        "VOICE_SWAP_PEAK_VRAM_BUDGET_GB",
        "VOICE_SWAP_MIN_VOCAL_RMS_DBFS",
        "VOICE_SWAP_MIN_VOCAL_PEAK_DBFS",
        "VOICE_SWAP_MAX_TRUE_PEAK_DBFS",
        "VOICE_SWAP_MAX_AV_DELTA_SEC",
        "DEFAULT_ROFORMER_MODEL",
        "SEED_VC_V2_REPO",
        "SEED_VC_V2_DIR",
        "SEED_VC_V2_DEFAULT_STEPS",
        "SEED_VC_V2_DEFAULT_LENGTH_ADJUST",
        "SEED_VC_V2_DEFAULT_INTELLIGIBILITY_CFG",
        "SEED_VC_V2_DEFAULT_SIMILARITY_CFG",
        "SEED_VC_V2_DEFAULT_CONVERT_STYLE",
        "SEED_VC_V2_DEFAULT_TOP_P",
        "SEED_VC_V2_DEFAULT_TEMPERATURE",
        "SEED_VC_V2_DEFAULT_REPETITION_PENALTY",
        "SEED_VC_V2_MIN_DURATION_RATIO",
        "SEED_VC_V2_MAX_DURATION_RATIO",
        "RECOMMENDED_VOICE_SWAP_MIN_DURATION_SEC",
        "SEED_VC_V2_REQUIRED_WEIGHTS",
        "VALID_CLIP_VOICE_MODES",
        "VALID_ROOM_ACOUSTICS_PRESETS",
        "ROOM_ACOUSTICS_PRESET_SPECS",
        "_HALLWAY_SCENE_ACOUSTICS_RE",
        "_OUTDOOR_SCENE_ACOUSTICS_RE",
    }
    return _extract_defs_from_cell(nb_name, 5, func_names=funcs, assign_names=assigns, extra_globals=extra_globals)


def _write_pcm_wav(
    path: Path,
    *,
    sample_rate: int = 32000,
    channels: int = 2,
    num_samples: int = 32000,
    amplitude: float = 0.25,
    freq_hz: float = 440.0,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for i in range(int(num_samples)):
        val = int(round(32767.0 * amplitude * math.sin(2.0 * math.pi * freq_hz * i / float(sample_rate))))
        val = max(-32768, min(32767, val))
        s = struct.pack("<h", val)
        frames.extend(s * channels)
    block_align = channels * 2
    hdr = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(frames),
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        sample_rate * block_align,
        block_align,
        16,
        b"data",
        len(frames),
    )
    path.write_bytes(hdr + bytes(frames))
    return path


def _synth_flac(
    path: Path,
    *,
    duration_sec: float = 2.0,
    sample_rate: int = 48000,
    amplitude: float = 0.25,
    freq_hz: float = 440.0,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wav_tmp = path.with_suffix(".tmp.wav")
    _write_pcm_wav(
        wav_tmp,
        sample_rate=sample_rate,
        channels=2,
        num_samples=max(1, int(round(duration_sec * sample_rate))),
        amplitude=amplitude,
        freq_hz=freq_hz,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(wav_tmp), "-c:a", "flac", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    wav_tmp.unlink()
    return path


def _synth_av_mp4(path: Path, *, duration_sec: float = 2.0, amplitude: float = 0.25) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wav_tmp = path.with_suffix(".src.wav")
    _write_pcm_wav(
        wav_tmp,
        sample_rate=32000,
        channels=2,
        num_samples=int(round(duration_sec * 32000)),
        amplitude=amplitude,
        freq_hz=440.0,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c=navy:s=128x96:r=24:d={duration_sec:.3f}",
            "-i", str(wav_tmp),
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "32000", "-ac", "2",
            "-shortest", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    wav_tmp.unlink()
    return path


class _MockGCSClient:
    """Minimal GCS client stub compatible with notebook helpers and ChannelGCSStore."""

    def __init__(self, bucket: str = "test-fs046-bucket") -> None:
        self.bucket = bucket
        self.project_id = "986841091516"
        self.objects: Dict[str, bytes] = {}
        self.generations: Dict[str, str] = {}

    def require_bucket(self) -> str:
        return self.bucket

    def put_bytes(self, object_path: str, data: bytes, **kwargs) -> Dict[str, Any]:
        _ = kwargs
        key = str(object_path).lstrip("/")
        gen = str(int(self.generations.get(key, "0")) + 1)
        self.objects[key] = bytes(data)
        self.generations[key] = gen
        return {
            "name": key,
            "size": str(len(data)),
            "generation": gen,
            "gcs_uri": f"gs://{self.bucket}/{key}",
        }

    def put_json(self, object_path: str, payload: Any, **kwargs) -> Dict[str, Any]:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        return self.put_bytes(object_path, raw, **kwargs)

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        key = str(object_path).lstrip("/")
        if key not in self.objects:
            return None
        return {
            "name": key,
            "size": str(len(self.objects[key])),
            "generation": self.generations.get(key, "1"),
        }

    def get_json(self, object_path: str, default=None):
        key = str(object_path).lstrip("/")
        if key not in self.objects:
            return default, None
        return json.loads(self.objects[key].decode("utf-8")), self.generations.get(key, "1")

    def download_to_path(self, object_path: str, dest_path: str) -> str:
        key = str(object_path).lstrip("/")
        if key not in self.objects:
            raise FileNotFoundError(key)
        dp = Path(dest_path)
        dp.parent.mkdir(parents=True, exist_ok=True)
        dp.write_bytes(self.objects[key])
        return str(dp)

    def upload_file(self, object_path: str, local_path: str, content_type: str = "application/octet-stream", custom_metadata=None) -> Dict[str, Any]:
        _ = (content_type, custom_metadata)
        return self.put_bytes(object_path, Path(local_path).read_bytes())

    def list_objects(self, prefix: str = "", delimiter: Optional[str] = None) -> Dict[str, Any]:
        _ = delimiter
        pfx = str(prefix or "").lstrip("/")
        items = [
            {"name": k, "size": str(len(v)), "generation": self.generations.get(k, "1")}
            for k, v in self.objects.items()
            if k.startswith(pfx)
        ]
        return {"items": items, "prefixes": []}


class TestFS046Part3ColabVoiceSwapAndHardLock(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH.")
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs046_p3_"))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # V1. Startup Preflight & ComfyUI >= 0.49.1 (EC-12)
    # ------------------------------------------------------------------
    def test_v1_preflight_comfyui_version_and_node_packs_ec12(self) -> None:
        def _make_fake_comfy_tree(root: Path, version_str: str, *, omit_pack: Optional[str] = None) -> Path:
            if root.exists():
                shutil.rmtree(root)
            comfy_root = root / "ComfyUI"
            seed_root = root / "seed-vc"
            (comfy_root / "comfy_extras").mkdir(parents=True)
            (comfy_root / "custom_nodes" / "ComfyUI-Minimax-H3-Continuation").mkdir(parents=True)
            (comfy_root / "custom_nodes" / "TTS-Audio-Suite" / "nodes" / "audio").mkdir(parents=True)
            (comfy_root / "custom_nodes" / "was-node-suite-comfyui").mkdir(parents=True)
            (comfy_root / "comfyui_version.py").write_text(f'__version__ = "{version_str}"\n', encoding="utf-8")
            files = {
                "nodes_minimax_h3": comfy_root / "comfy_extras" / "nodes_minimax_h3.py",
                "nodes_audio": comfy_root / "comfy_extras" / "nodes_audio.py",
                "continuation": comfy_root / "custom_nodes" / "ComfyUI-Minimax-H3-Continuation" / "continuation_nodes.py",
                "tts_audio_suite": comfy_root / "custom_nodes" / "TTS-Audio-Suite" / "nodes" / "audio" / "vocal_removal_node.py",
                "was_suite": comfy_root / "custom_nodes" / "was-node-suite-comfyui" / "__init__.py",
            }
            for k, p in files.items():
                if k != omit_pack:
                    p.write_text("# stub\n", encoding="utf-8")
            if omit_pack != "seed_vc":
                (seed_root / "configs" / "v2").mkdir(parents=True)
                (seed_root / "modules" / "v2").mkdir(parents=True)
                (seed_root / "modules" / "bigvgan").mkdir(parents=True)
                (seed_root / "modules" / "astral_quantization").mkdir(parents=True)
                (seed_root / "configs" / "v2" / "vc_wrapper.yaml").write_text(
                    "sr: 22050\ncfm_length_regulator:\n  f0_condition: false\nar_length_regulator:\n  f0_condition: false\n",
                    encoding="utf-8",
                )
                (seed_root / "modules" / "v2" / "vc_wrapper.py").write_text(
                    'DEFAULT_CFM = "v2/cfm_small.pth"\nDEFAULT_AR = "v2/ar_base.pth"\n'
                    'ASTRAL = "Plachta/ASTRAL-quantization"\nCAMP = "funasr/campplus"\n',
                    encoding="utf-8",
                )
                (seed_root / "modules" / "bigvgan" / "bigvgan.py").write_text("# stub\n", encoding="utf-8")
                (seed_root / "modules" / "astral_quantization" / "default_model.py").write_text("# stub\n", encoding="utf-8")
            return comfy_root

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                c2_ns = _extract_defs_from_cell(
                    nb_name,
                    2,
                    func_names={
                        "parse_comfyui_semver",
                        "_detect_installed_comfyui_version",
                        "_check_seed_vc_v2_yaml_speech_mode",
                        "verify_seed_vc_v2_repo_on_disk",
                        "verify_comfyui_and_node_packs_preflight",
                    },
                    assign_names={"MIN_COMFYUI_VERSION", "SEED_VC_V2_REPO", "SEED_VC_V2_DIR"},
                )
                parse_ver = c2_ns["parse_comfyui_semver"]
                verify_disk = c2_ns["verify_comfyui_and_node_packs_preflight"]
                self.assertEqual(c2_ns["MIN_COMFYUI_VERSION"], (0, 49, 1))
                self.assertEqual(parse_ver("0.49.1"), (0, 49, 1))
                self.assertEqual(parse_ver("v0.50.2-rc1"), (0, 50, 2))
                with self.assertRaises(ValueError):
                    parse_ver("not-a-version")

                # Fail fast on ComfyUI < 0.49.1
                for bad_v in ("0.48.0", "0.49.0"):
                    tree_bad = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_{bad_v}", bad_v)
                    with self.assertRaises(RuntimeError) as ctx:
                        verify_disk(str(tree_bad))
                    self.assertIn("COMFYUI_VERSION_TOO_OLD", str(ctx.exception))

                # Pass on 0.49.1 and 0.50.2 in << 5s (5 ComfyUI packs + authentic Plachtaa/seed-vc v2.0)
                for good_v in ("0.49.1", "0.50.2"):
                    tree_ok = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_{good_v}", good_v)
                    res = verify_disk(str(tree_ok))
                    self.assertEqual(res["comfyui_version"], good_v)
                    self.assertLessEqual(res["elapsed_sec"], 5.0)
                    self.assertEqual(len(res["verified_packs"]), 6)
                    self.assertIn("seed-vc-v2", res["verified_packs"])
                    self.assertFalse(res["seed_vc_v2"]["config_f0_condition"])

                # Fail fast on any missing pack (ComfyUI packs or authentic Seed-VC v2.0 repo)
                for miss_key, exp_code in (
                    ("nodes_minimax_h3", "COMFYUI_MISSING_NODE_PACK"),
                    ("tts_audio_suite", "COMFYUI_MISSING_NODE_PACK"),
                    ("was_suite", "COMFYUI_MISSING_NODE_PACK"),
                    ("seed_vc", "SEED_VC_V2_MISSING_REPO"),
                ):
                    tree_miss = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_miss_{miss_key}", "0.49.1", omit_pack=miss_key)
                    with self.assertRaises(RuntimeError) as ctx_m:
                        verify_disk(str(tree_miss))
                    self.assertIn(exp_code, str(ctx_m.exception))

                # AST ordering proof: Cell 2 runs preflight before Cell 3 downloads weights, and Cell 3 re-asserts before HF download
                nb = _load_nb(nb_name)
                c2_src = _cell_src(nb, 2)
                c3_src = _cell_src(nb, 3)
                self.assertIn("PREFLIGHT_PACKS_STATUS = verify_comfyui_and_node_packs_preflight(", c2_src)
                self.assertIn("verify_comfyui_and_node_packs_preflight(COMFY_DIR)", c3_src)
                self.assertLess(c3_src.index("verify_comfyui_and_node_packs_preflight"), c3_src.index("hf_hub_download"))

                # Cell 4 live HTTP preflight test via real loopback server (7 ComfyUI Voice-Swap nodes; no v1.0 wrapper)
                c4_ns = _extract_defs_from_cell(
                    nb_name,
                    4,
                    func_names={"parse_comfyui_semver", "verify_seed_vc_v2_runtime_preflight", "verify_comfyui_server_preflight"},
                    assign_names={
                        "MIN_COMFYUI_VERSION",
                        "SEED_VC_V2_DIR",
                        "SEED_VC_V2_REQUIRED_MODULES",
                        "REQUIRED_EPISODE_NODES",
                        "REQUIRED_VOICE_SWAP_NODES",
                        "REQUIRED_HARD_AUDIO_LOCK_NODES",
                    },
                )
                self.assertEqual(len(c4_ns["REQUIRED_EPISODE_NODES"]), 29)
                self.assertEqual(len(c4_ns["REQUIRED_VOICE_SWAP_NODES"]), 7)
                self.assertEqual(len(c4_ns["REQUIRED_HARD_AUDIO_LOCK_NODES"]), 3)

                all_nodes = set(c4_ns["REQUIRED_EPISODE_NODES"]) | set(c4_ns["REQUIRED_VOICE_SWAP_NODES"]) | set(c4_ns["REQUIRED_HARD_AUDIO_LOCK_NODES"])
                state = {"version": "0.49.1", "missing": set(), "empty_200": set()}

                class _Handler(BaseHTTPRequestHandler):
                    def log_message(self, fmt, *args):
                        pass

                    def do_GET(self):
                        if self.path == "/system_stats":
                            body = json.dumps({"system": {"comfyui_version": state["version"]}}).encode("utf-8")
                            self.send_response(200)
                            self.send_header("Content-Type", "application/json")
                            self.end_headers()
                            self.wfile.write(body)
                            return
                        if self.path.startswith("/object_info/"):
                            node_cls = self.path.split("/object_info/", 1)[1]
                            if node_cls in state["missing"]:
                                self.send_response(404)
                                self.end_headers()
                                return
                            if node_cls in state["empty_200"]:
                                self.send_response(200)
                                self.end_headers()
                                self.wfile.write(b"{}")
                                return
                            if node_cls in all_nodes:
                                self.send_response(200)
                                self.end_headers()
                                self.wfile.write(json.dumps({node_cls: {"input": {}}}).encode("utf-8"))
                                return
                        self.send_response(404)
                        self.end_headers()

                srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    url = f"http://127.0.0.1:{srv.server_address[1]}"
                    ok_res = c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertTrue(ok_res["ok"])
                    self.assertEqual(ok_res["verified_core"], 29)
                    self.assertEqual(ok_res["verified_voice_swap"], 7)
                    self.assertEqual(ok_res["verified_hard_lock"], 3)
                    self.assertLessEqual(ok_res["elapsed_sec"], 5.0)

                    # Version < 0.49.1 aborts
                    state["version"] = "0.48.0"
                    with self.assertRaises(RuntimeError) as ctx_v:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("COMFYUI_VERSION_TOO_OLD", str(ctx_v.exception))
                    state["version"] = "0.49.1"

                    # Missing voice-swap node (HTTP 200 {} unregistered) aborts with exact class name
                    state["empty_200"] = {"VocalRemovalNode", "WASAudioReverb"}
                    with self.assertRaises(RuntimeError) as ctx_n:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("COMFYUI_MISSING_REQUIRED_NODES", str(ctx_n.exception))
                    self.assertIn("VocalRemovalNode", str(ctx_n.exception))
                    self.assertIn("WASAudioReverb", str(ctx_n.exception))
                    state["empty_200"] = set()

                    # Missing hard-lock node (HTTP 404) aborts with exact class name
                    state["missing"] = {"SetLatentNoiseMask"}
                    with self.assertRaises(RuntimeError) as ctx_h:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("SetLatentNoiseMask", str(ctx_h.exception))
                finally:
                    srv.shutdown()
                    srv.server_close()

    # ------------------------------------------------------------------
    # V2. L4 <= 1536 px Reference Image Resolution Cap (F-07, EC-13)
    # ------------------------------------------------------------------
    def test_v2_l4_reference_image_max_edge_cap_ec13(self) -> None:
        img_dir = self.tmp_root / "v2_imgs"
        out_dir = self.tmp_root / "v2_out"
        img_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)

        p_4096 = img_dir / "ref_4096.png"
        Image.new("RGB", (4096, 4096), (50, 120, 200)).save(p_4096, format="PNG")
        p_3000 = img_dir / "ref_3000x2000.jpg"
        Image.new("RGB", (3000, 2000), (180, 90, 40)).save(p_3000, format="JPEG", quality=92)
        p_1170 = img_dir / "ref_1170x1511.jpg"
        Image.new("RGB", (1170, 1511), (90, 180, 90)).save(p_1170, format="JPEG", quality=95)
        sha_1170 = hashlib.sha256(p_1170.read_bytes()).hexdigest()
        p_small = img_dir / "ref_800x600.jpg"
        Image.new("RGB", (800, 600), (120, 60, 180)).save(p_small, format="JPEG", quality=95)
        p_4000_kf = img_dir / "kf_4000x3000.jpg"
        Image.new("RGB", (4000, 3000), (200, 180, 50)).save(p_4000_kf, format="JPEG", quality=92)

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_full_fs046_ns(nb_name)
                stage_fn = ns["stage_reference_image_for_comfy"]
                resolve_cap = ns["resolve_ref_image_max_edge_px"]

                self.assertEqual(resolve_cap({}), 1536)
                self.assertEqual(resolve_cap({"ref_image_max_edge_px": 1024}), 1024)
                for bad_cap in (2048, 0, -10, True):
                    with self.assertRaises(ValueError) as ctx_cap:
                        resolve_cap({"ref_image_max_edge_px": bad_cap})
                    self.assertIn("INVALID_REF_IMAGE_MAX_EDGE_PX", str(ctx_cap.exception))
                    with self.assertRaises(ValueError):
                        stage_fn(p_4096, out_dir / f"{nb_name}_bad.png", target_width=768, target_height=1344, max_edge_px=bad_cap)

                # 4096x4096 -> 1536x1536
                d_4096 = out_dir / f"{nb_name}_4096.png"
                r1 = stage_fn(p_4096, d_4096, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r1["cropped"])
                self.assertTrue(r1["resized"])
                self.assertEqual(r1["reason"], "downscaled_max_edge_cap")
                self.assertEqual(r1["staged_size"], (1536, 1536))
                with Image.open(d_4096) as im:
                    self.assertEqual(im.size, (1536, 1536))

                # 3000x2000 -> 1536x1024 (exact 3:2 preserved)
                d_3000 = out_dir / f"{nb_name}_3000.jpg"
                r2 = stage_fn(p_3000, d_3000, frame_role="reference", target_width=768, target_height=1344)
                self.assertTrue(r2["resized"])
                self.assertEqual(r2["staged_size"], (1536, 1024))

                # 1170x1511 -> verbatim copy (exact SHA-256)
                d_1170 = out_dir / f"{nb_name}_1170.jpg"
                r3 = stage_fn(p_1170, d_1170, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r3["resized"])
                self.assertEqual(r3["reason"], "unpinned_reference")
                self.assertEqual(hashlib.sha256(d_1170.read_bytes()).hexdigest(), sha_1170)

                # 800x600 -> NEVER upscaled
                d_small = out_dir / f"{nb_name}_small.jpg"
                r4 = stage_fn(p_small, d_small, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r4["resized"])
                self.assertEqual(r4["staged_size"], (800, 600))

                # 4000x3000 pinned start_frame on 9:16 -> cropped AND capped <= 1536 px
                d_kf = out_dir / f"{nb_name}_kf.jpg"
                r5 = stage_fn(p_4000_kf, d_kf, frame_role="start_frame", target_width=768, target_height=1344)
                self.assertTrue(r5["cropped"])
                self.assertTrue(r5["resized"])
                self.assertEqual(r5["reason"], "aspect_ratio_center_crop_and_cap")
                self.assertLessEqual(max(r5["staged_size"]), 1536)
                w, h = r5["staged_size"]
                self.assertLess(abs((w / h) - (768 / 1344)) / (768 / 1344), 0.01)

    # ------------------------------------------------------------------
    # V3. 20-Step Stock Base Parity, Talking-Clip Realism Guard & films_colab.py
    # ------------------------------------------------------------------
    def test_v3_base_20step_parity_talking_lora_guard_and_films_colab(self) -> None:
        talking_prompt = (
            "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
            "summary:\n[reference generation] r34l1sm Hero speaks calmly.\n\n"
            "detailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Keep moving forward.</d>"
        )

        # 1. Engine & Batch graph builders: base_20step + talking-clip Realism LoRA guard
        for nb_name in ("engine", "batch"):
            dl_calls: List[tuple] = []
            ns = _extract_c5_full_fs046_ns(nb_name, extra_globals={"download_hf_weight": lambda *a, **k: dl_calls.append(a) or "/tmp/m.safetensors"})
            relay_fn = ns["build_realism_relay_clip_graph" if nb_name == "engine" else "build_episode_relay_clip_graph"]

            clip_base20 = {
                "clip_index": 1,
                "prompt": talking_prompt,
                "ref_image_names": ["pic1.jpg"],
                "ref_audio_names": ["should_ignore.wav"],
                "num_frames": 124,
                "seed": 12345,
                "voice_mode": "voice_swap",
                "dialogue_mode": "dialogue_allowed",
            }
            kwargs = dict(
                clip=clip_base20,
                relay_role="unchained",
                width=768,
                height=1344,
                steps=20,
                realism_strength=0.0,
                video_crf=14.0,
                output_prefix="test_base20",
                use_realism_lora=False,
                shift_video=12.0,
                shift_audio=3.0,
                vram_gb=24.0,
            )
            if nb_name == "batch":
                kwargs["use_turbo"] = False
            g_b20, _ = relay_fn(**kwargs)
            self.assertEqual(g_b20["8"]["inputs"]["sampler_name"], "res_multistep")
            self.assertEqual(g_b20["9"]["inputs"]["scheduler"], "simple")
            self.assertEqual(g_b20["9"]["inputs"]["steps"], 20)
            self.assertEqual(g_b20["18"]["inputs"]["shift_video"], 12.0)
            self.assertEqual(g_b20["18"]["inputs"]["shift_audio"], 3.0)
            self.assertNotIn("17", g_b20)
            self.assertNotIn("5", g_b20)
            self.assertFalse(any(k.startswith("ref_audios.") for k in g_b20["6"]["inputs"]))
            self.assertNotIn("r34l1sm", g_b20["6"]["inputs"]["prompt"].lower())

            # Under realism_30step, talking voice_swap clip MUST STILL bypass node "17" and download 0 LoRA!
            dl_calls.clear()
            kwargs_r = dict(kwargs, steps=30, realism_strength=0.75, use_realism_lora=True)
            buf = io.StringIO()
            with redirect_stdout(buf):
                g_talk, _ = relay_fn(**kwargs_r)
            self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", buf.getvalue())
            self.assertNotIn("17", g_talk)
            self.assertEqual(g_talk["18"]["class_type"], "MiniMaxH3SigmaShift")
            self.assertNotIn("r34l1sm", g_talk["6"]["inputs"]["prompt"].lower())
            self.assertEqual(dl_calls, [])

        # 2. platodoom/films_colab.py: _align_manifest_for_target_profile, stamping & staging
        manifest = {
            "channel_id": "knightcore",
            "episode_id": "ep_fs046_test",
            "ref_image_size": "max",
            "ref_image_max_edge_px": 1536,
            "video_spec": {"width": 768, "height": 1344, "aspect_ratio": "9:16", "fps": 24, "num_frames": 124},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "seed": 11111,
                    "voice_mode": "voice_swap",
                    "dialogue_mode": "dialogue_allowed",
                    "voice_swap": {
                        "voice_id": "hero_v1",
                        "master_ref_gcs_path": "refs/voices/hero_v1/master_ref.wav",
                    },
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                    "prompt": talking_prompt,
                },
                {
                    "clip_index": 2,
                    "num_frames": 124,
                    "seed": 22222,
                    "voice_mode": "native",
                    "dialogue_mode": "non_verbal_only",
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                    "prompt": (
                        "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
                        "summary:\n[reference generation] Silent walk.\n\n"
                        "detailed_description:\n[Shot 1] <Subject 1> walks silently."
                    ),
                },
            ],
        }
        # Aligning for realism_30step strips r34l1sm on talking Clip 1, keeps <d>...</d> untouched, injects on non-verbal Clip 2
        aligned = _align_manifest_for_target_profile(
            manifest,
            {"profile_id": "realism_30step", "workflow_mode": "final_30step_realism", "use_realism_lora": True, "steps": 30},
        )
        self.assertNotIn("r34l1sm", aligned["clips"][0]["prompt"].lower())
        self.assertIn("<d>[English] Keep moving forward.</d>", aligned["clips"][0]["prompt"])
        self.assertEqual(aligned["clips"][0]["voice_references"], [])
        self.assertIn("r34l1sm", aligned["clips"][1]["prompt"].lower())

        # Notebook stamping for base_20step vs turbo_8step
        nb_b20, prof_b20, fn_b20, _ = build_configured_episode_notebook_dict(
            channel_id="knightcore",
            episode_id="ep_b20",
            gcs_bucket="test-bucket",
            render_profile="base_20step",
            repo_dir=REPO_ROOT,
        )
        self.assertEqual(fn_b20, "MiniMax_H3_Episode_Engine.ipynb")
        self.assertEqual(prof_b20["scheduler"], "simple")
        c1_b20 = "".join(nb_b20["cells"][1]["source"])
        c5_b20 = "".join(nb_b20["cells"][5]["source"])
        self.assertIn("USE_REALISM_LORA = False", c1_b20)
        self.assertIn("PRODUCTION_STEPS = 20", c5_b20)
        self.assertIn("REALISM_LORA_STRENGTH = 0", c5_b20)
        self.assertIn('SCHEDULER = "simple"', c5_b20)

        nb_t8, prof_t8, fn_t8, _ = build_configured_episode_notebook_dict(
            channel_id="knightcore",
            episode_id="ep_t8",
            gcs_bucket="test-bucket",
            render_profile="turbo_8step",
            repo_dir=REPO_ROOT,
        )
        self.assertEqual(fn_t8, "MiniMax_H3_Prompt_Lab_Turbo8.ipynb")
        self.assertEqual(prof_t8["steps"], 8)
        self.assertIn('SCHEDULER = "simple"', "".join(nb_t8["cells"][5]["source"]))

        # Batch preload alias parity
        self.assertTrue(_queue_requires_turbo_preload("episodes", {"required_profiles": ["draft_turbo_8step"]}))
        self.assertTrue(_queue_requires_turbo_preload("episodes", {"required_profiles": ["turbo_8step"]}))
        self.assertFalse(_queue_requires_realism_preload("episodes", {"required_profiles": ["base_20step", "turbo_8step"]}))

        # stage_episode_colab_notebook summary fields + EC-06 fail-fast on missing voice ref
        gcs = _MockGCSClient("test-fs046-bucket")
        gcs.put_bytes("refs/people/hero.png", b"\x89PNG\r\n\x1a\n" + b"0" * 128)
        ep_obj_path = "channels/knightcore/episodes/ep_stage_ec06/episode.json"
        ep_doc = copy.deepcopy(manifest)
        ep_doc["episode_id"] = "ep_stage_ec06"
        ep_doc["render_profile"] = prof_b20
        ep_doc["clips"][0]["prompt"] = aligned["clips"][0]["prompt"]
        ep_doc["clips"][1]["prompt"] = manifest["clips"][1]["prompt"]
        gcs.put_json(ep_obj_path, ep_doc)
        store = ChannelGCSStore(gcs, env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")})

        # Missing voice ref in GCS -> EC-06 fail fast
        with self.assertRaises((FilmsError, FilmsValidationError)) as ctx_ec06:
            stage_episode_colab_notebook(
                store,
                "knightcore",
                episode_id="ep_stage_ec06",
                render_profile="base_20step",
                publish_first=False,
                sync_to_drive=False,
                repo_dir=REPO_ROOT,
                env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")},
            )
        self.assertEqual(ctx_ec06.exception.code, "MISSING_VOICE_STUDIO_REFERENCE")

        # Upload master_ref.wav -> succeeds and returns FS-046 summary keys
        ref_wav = _write_pcm_wav(self.tmp_root / "stage_master_ref.wav", sample_rate=48000, num_samples=48000)
        gcs.put_bytes("refs/voices/hero_v1/master_ref.wav", ref_wav.read_bytes())
        staged = stage_episode_colab_notebook(
            store,
            "knightcore",
            episode_id="ep_stage_ec06",
            render_profile="base_20step",
            publish_first=False,
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")},
        )
        self.assertTrue(staged["ok"])
        self.assertEqual(staged["voice_modes_summary"]["voice_swap"], 1)
        self.assertEqual(staged["voice_modes_summary"]["native"], 1)
        self.assertEqual(staged["ref_image_max_edge_px"], 1536)
        self.assertFalse(staged["precision_override_turbo_advisory"])

    # ------------------------------------------------------------------
    # V4. 4-Stage Voice-Swap Pipeline (EC-03, EC-04, EC-06, EC-16, Live HTTP+FFmpeg)
    # ------------------------------------------------------------------
    def test_v4_four_stage_voice_swap_pipeline_all_notebooks(self) -> None:
        fix = self.tmp_root / "v4_fix"
        mp4_src = _synth_av_mp4(fix / "clip_src.mp4", duration_sec=2.0, amplitude=0.25)
        vocal_audible = _synth_flac(fix / "vocal_audible.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.20, freq_hz=320.0)
        vocal_silent = _synth_flac(fix / "vocal_silent.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.0001, freq_hz=320.0)
        residual_foley = _synth_flac(fix / "residual_foley.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.03, freq_hz=120.0)
        mixed_hot = _synth_flac(fix / "mixed_hot.flac", duration_sec=2.0, sample_rate=48000, amplitude=0.98, freq_hz=440.0)
        clipped_flac = _synth_flac(fix / "clipped.flac", duration_sec=2.0, sample_rate=48000, amplitude=0.99, freq_hz=440.0)
        drifted_flac = _synth_flac(fix / "drifted.flac", duration_sec=2.45, sample_rate=48000, amplitude=0.20, freq_hz=440.0)
        master_ref_wav = _write_pcm_wav(fix / "master_ref.wav", sample_rate=48000, num_samples=48000)

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_full_fs046_ns(nb_name)
                expected_err = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError

                def _assert_err_code(exc: BaseException, expected_code: str) -> None:
                    if nb_name == "batch":
                        self.assertEqual(getattr(exc, "code", None), expected_code)
                    else:
                        self.assertIn(expected_code, str(exc))

                # EC-03: silent/native clip bypasses voice swap completely
                self.assertIsNone(ns["resolve_clip_voice_swap_spec"]({"clip_index": 1, "voice_mode": "native"}))
                self.assertIsNone(ns["resolve_clip_voice_swap_spec"]({"clip_index": 1, "dialogue_mode": "non_verbal_only"}))

                # EC-06: missing/empty GCS master_ref.wav or RVC .pth fails fast
                gcs = _MockGCSClient()
                vs_spec = ns["resolve_clip_voice_swap_spec"](
                    {
                        "clip_index": 1,
                        "voice_mode": "voice_swap",
                        "voice_swap": {"voice_id": "v_hero", "master_ref_gcs_path": "refs/voices/v_hero/master_ref.wav"},
                    }
                )
                with self.assertRaises(expected_err) as ctx_miss:
                    ns["verify_and_stage_voice_swap_assets"](
                        gcs,
                        vs_spec,
                        comfy_input_dir=fix / f"in_{nb_name}",
                        comfy_models_dir=fix / f"models_{nb_name}",
                        cache_root=fix / f"cache_{nb_name}",
                        ep_id="ep1",
                        clip_token="01",
                    )
                _assert_err_code(ctx_miss.exception, "MISSING_VOICE_STUDIO_REFERENCE")

                # Upload master_ref.wav + voice_meta.json (with pitch_shift_semitones=3.0)
                gcs.put_bytes("refs/voices/v_hero/master_ref.wav", master_ref_wav.read_bytes())
                gcs.put_json(
                    "refs/voices/v_hero/voice_meta.json",
                    {"voice_id": "v_hero", "ref_text": "Stand ready.", "pitch_shift_semitones": 3.0},
                )
                staged_vs = ns["verify_and_stage_voice_swap_assets"](
                    gcs,
                    vs_spec,
                    comfy_input_dir=fix / f"in_{nb_name}",
                    comfy_models_dir=fix / f"models_{nb_name}",
                    cache_root=fix / f"cache_{nb_name}",
                    ep_id="ep1",
                    clip_token="01",
                )
                self.assertEqual(staged_vs["ref_text"], "Stand ready.")
                self.assertEqual(staged_vs["pitch_shift_semitones"], 3.0)
                self.assertEqual(len(staged_vs["voice_swap_hash"]), 64)

                # Sub-graph A (Stage 1 Mel-Band RoFormer FP16)
                g1, o1 = ns["build_voice_swap_stage1_separation_graph"](source_audio_name="src.flac", output_prefix="p1")
                self.assertEqual(g1["2"]["class_type"], "VocalRemovalNode")
                self.assertEqual(g1["2"]["inputs"]["model"], "MELBAND/MelBandRoformer_fp16.safetensors")
                self.assertEqual(g1[o1["vocal"]]["inputs"]["audio"], ["2", 0])
                self.assertEqual(g1[o1["residual"]]["inputs"]["audio"], ["2", 1])

                # EC-04 Energy Gate: real FFmpeg audible passes, silent fails fast
                aud_ok = ns["assert_vocal_stem_audible"](vocal_audible)
                self.assertTrue(aud_ok["audible"])
                with self.assertRaises(expected_err) as ctx_empty:
                    ns["assert_vocal_stem_audible"](vocal_silent)
                _assert_err_code(ctx_empty.exception, "VOICE_SWAP_EMPTY_VOCAL_STEM")

                # Sub-graph B (Zero-shot Seed-VC v2.0 official -> Stage 3-4 ComfyUI Reverb + Merge) AND RVC v2 (Stage 2-4)
                g_s34_hall, m_s34_hall = ns["build_voice_swap_stage3_to_4_graph"](
                    converted_vocal_name="conv_v.flac",
                    residual_foley_name="r.flac",
                    output_prefix="s34_hall",
                    room_acoustics_resolved={"resolved_preset": "hallway"},
                )
                self.assertEqual(m_s34_hall["engine"], "seed_vc_v2_official")
                self.assertEqual(g_s34_hall["6"]["class_type"], "WASAudioReverb")
                self.assertEqual(g_s34_hall["6"]["inputs"]["audio"], ["1", 0])
                self.assertEqual(g_s34_hall["6"]["inputs"]["room"], "hall")
                self.assertEqual(g_s34_hall["6"]["inputs"]["tail"], 0.0)
                self.assertEqual(g_s34_hall["7"]["class_type"], "AudioMerge")
                self.assertEqual(g_s34_hall["7"]["inputs"]["merge_method"], "add")
                self.assertEqual(g_s34_hall["8"]["class_type"], "AudioAdjustVolume")
                self.assertEqual(g_s34_hall["8"]["inputs"]["volume"], -1)

                g_s34_out, _ = ns["build_voice_swap_stage3_to_4_graph"](
                    converted_vocal_name="conv_v.flac",
                    residual_foley_name="r.flac",
                    output_prefix="s34_out",
                    room_acoustics_resolved={"resolved_preset": "outdoor"},
                )
                self.assertEqual(g_s34_out["6"]["inputs"]["room"], "room")
                self.assertAlmostEqual(g_s34_out["6"]["inputs"]["mix"], 0.05)

                # build_voice_swap_stage2_to_4_graph is strictly RVC v2 only (fails fast if rvc_model_filename is None)
                with self.assertRaises(expected_err) as ctx_no_rvc:
                    ns["build_voice_swap_stage2_to_4_graph"](
                        isolated_vocal_name="v.flac",
                        residual_foley_name="r.flac",
                        output_prefix="s24_no_rvc",
                        rvc_model_filename=None,
                    )
                _assert_err_code(ctx_no_rvc.exception, "MISSING_RVC_MODEL_FILENAME")

                g_rvc, m_rvc = ns["build_voice_swap_stage2_to_4_graph"](
                    isolated_vocal_name="v.flac",
                    residual_foley_name="r.flac",
                    master_ref_audio_name="ref.wav",
                    output_prefix="s24_rvc",
                    room_acoustics_resolved={"resolved_preset": "dry"},
                    rvc_model_filename="hero_rvc.pth",
                    pitch_shift_semitones=-2.0,
                )
                self.assertEqual(m_rvc["engine"], "rvc_v2")
                self.assertEqual(g_rvc["3"]["class_type"], "LoadRVCModelNode")
                self.assertEqual(g_rvc["3"]["inputs"]["model"], "hero_rvc.pth")
                self.assertEqual(g_rvc["4"]["class_type"], "RVCEngineNode")
                self.assertEqual(g_rvc["4"]["inputs"]["pitch"], -2)
                self.assertEqual(g_rvc["5"]["class_type"], "UnifiedVoiceChangerNode")
                self.assertEqual(g_rvc["5"]["inputs"]["refinement_passes"], 1)
                self.assertEqual(g_rvc["6"]["inputs"]["room"], "room")
                self.assertAlmostEqual(g_rvc["6"]["inputs"]["mix"], 0.0)

                # Negative quality gates: clipping (> -1.0 dBFS) & A/V parity (> 0.10 s)
                with self.assertRaises(expected_err) as ctx_clip:
                    ns["verify_output_audio_quality_and_parity"](clipped_flac, video_duration_sec=2.0)
                _assert_err_code(ctx_clip.exception, "AUDIO_CLIPPING_BREACH")
                with self.assertRaises(expected_err) as ctx_drift:
                    ns["verify_output_audio_quality_and_parity"](drifted_flac, video_duration_sec=2.0)
                _assert_err_code(ctx_drift.exception, "AUDIO_VIDEO_PARITY_BREACH")

                # End-to-end live loopback HTTP + authentic Seed-VC v2.0 runner + real FFmpeg execution
                comfy_dir = self.tmp_root / f"comfy_v4_{nb_name}"
                (comfy_dir / "input").mkdir(parents=True, exist_ok=True)
                (comfy_dir / "output").mkdir(parents=True, exist_ok=True)
                events: List[str] = []
                prompt_counter = {"n": 0}
                history_map: Dict[str, dict] = {}

                class _ComfyAudioStub(BaseHTTPRequestHandler):
                    def log_message(self, fmt, *args):
                        pass

                    def do_POST(self):
                        length = int(self.headers.get("Content-Length") or 0)
                        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                        if self.path == "/free":
                            assert body == {"unload_models": True, "free_memory": True}
                            events.append("POST /free")
                            self.send_response(200)
                            self.end_headers()
                            self.wfile.write(b"{}")
                            return
                        if self.path == "/prompt":
                            prompt_counter["n"] += 1
                            pid = f"p_{prompt_counter['n']}"
                            g = body["prompt"]
                            classes = {n["class_type"] for n in g.values()}
                            if "VocalRemovalNode" in classes:
                                events.append("STAGE1_ROFORMER")
                                vf = comfy_dir / "output" / f"{pid}_vocal.flac"
                                rf = comfy_dir / "output" / f"{pid}_residual.flac"
                                shutil.copy2(vocal_audible, vf)
                                shutil.copy2(residual_foley, rf)
                                history_map[pid] = {
                                    "status": {"status_str": "success"},
                                    "outputs": {
                                        "3": {"audio": [{"filename": vf.name, "subfolder": "", "type": "output"}]},
                                        "4": {"audio": [{"filename": rf.name, "subfolder": "", "type": "output"}]},
                                    },
                                }
                            else:
                                events.append("STAGE3_4_REVERB_MERGE")
                                mf = comfy_dir / "output" / f"{pid}_mix.flac"
                                shutil.copy2(mixed_hot, mf)  # Deliberately hot 0.98 amp -> limiter MUST clamp <= -1.0 dBFS!
                                history_map[pid] = {
                                    "status": {"status_str": "success"},
                                    "outputs": {
                                        "9": {"audio": [{"filename": mf.name, "subfolder": "", "type": "output"}]},
                                    },
                                }
                            self.send_response(200)
                            self.end_headers()
                            self.wfile.write(json.dumps({"prompt_id": pid}).encode("utf-8"))
                            return
                        self.send_response(404)
                        self.end_headers()

                    def do_GET(self):
                        if self.path.startswith("/history/"):
                            pid = self.path.split("/history/", 1)[1]
                            self.send_response(200)
                            self.end_headers()
                            self.wfile.write(json.dumps({pid: history_map[pid]}).encode("utf-8"))
                            return
                        self.send_response(404)
                        self.end_headers()

                def _mock_seed_vc_v2_runner(**kw):
                    self.assertFalse(kw["f0_condition"])
                    self.assertTrue(kw["convert_style"])
                    self.assertEqual(kw["pitch_shift_semitones"], 3.0)
                    events.append("STAGE2_SEED_VC_V2_OFFICIAL")
                    out_p = Path(kw["output_wav_path"])
                    _write_pcm_wav(out_p, sample_rate=22050, channels=1, num_samples=44100, amplitude=0.25, freq_hz=330.0)
                    return {
                        "output_wav_path": str(out_p),
                        "engine": "seed_vc_v2_official",
                        "backend_repo": "https://github.com/Plachtaa/seed-vc.git",
                        "checkpoints": ["v2/cfm_small.pth", "v2/ar_base.pth"],
                        "supporting_checkpoints": ["bsq32/bsq32_light.pth", "bsq2048/bsq2048_light.pth", "campplus_cn_common.bin"],
                        "f0_condition": False,
                        "convert_style": True,
                        "diffusion_steps": 30,
                        "length_adjust": 1.0,
                        "intelligibility_cfg_rate": 0.7,
                        "similarity_cfg_rate": 0.7,
                        "pitch_shift_semitones": 3.0,
                        "sample_rate": 22050,
                        "stage2_elapsed_sec": 1.25,
                        "peak_vram_gb": 2.95,
                    }

                srv = ThreadingHTTPServer(("127.0.0.1", 0), _ComfyAudioStub)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    url = f"http://127.0.0.1:{srv.server_address[1]}"
                    out_flac = self.tmp_root / f"v4_out_{nb_name}.flac"
                    seed_vc_checks: List[str] = []
                    vs_res = ns["execute_post_render_voice_swap_clip"](
                        source_media_path=mp4_src,
                        target_audio_path=out_flac,
                        voice_swap_staged=staged_vs,
                        video_duration_sec=2.0,
                        target_sample_rate=48000,
                        expected_samples=96000,
                        ensure_seed_vc_weights_fn=lambda d: (
                            seed_vc_checks.append(str(d)) or {"downloaded": [], "cached": ["ok"], "total": 17, "paths": {}}
                        ),
                        seed_vc_v2_runner_fn=_mock_seed_vc_v2_runner,
                        output_prefix=f"vs_e2e_{nb_name}",
                        comfy_url=url,
                        comfy_dir=str(comfy_dir),
                        work_dir=self.tmp_root / f"v4_work_{nb_name}",
                    )
                    # Strict sequential order: offload VRAM -> Stage 1 -> Stage 2 Seed-VC v2.0 -> Stage 3-4 Reverb & Merge
                    self.assertEqual(events, ["POST /free", "STAGE1_ROFORMER", "STAGE2_SEED_VC_V2_OFFICIAL", "STAGE3_4_REVERB_MERGE"])
                    self.assertEqual(vs_res["engine"], "seed_vc_v2_official")
                    self.assertEqual(vs_res["voice_swap_engine"], "seed_vc_v2_official")
                    self.assertEqual(vs_res["voice_swap_checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
                    self.assertFalse(vs_res["f0_condition"])
                    self.assertTrue(vs_res["convert_style"])
                    self.assertEqual(vs_res["perceptual_verification_status"], "pending_live_operator_audit")
                    self.assertLessEqual(vs_res["true_peak_dbfs"], -1.0)
                    self.assertLessEqual(vs_res["av_delta_sec"], 0.10)
                    self.assertTrue(out_flac.is_file())
                    # Verify lossless video copy mux
                    muxed = self.tmp_root / f"v4_muxed_{nb_name}.mp4"
                    ns["mux_standalone_clip_with_audio_lossless_video"](mp4_src, out_flac, muxed, audio_sample_rate=48000)
                    self.assertTrue(muxed.is_file() and muxed.stat().st_size > 1024)
                finally:
                    srv.shutdown()
                    srv.server_close()

    # ------------------------------------------------------------------
    # V5. Opt-In Precision Override Hard Audio Lock (EC-09, EC-10)
    # ------------------------------------------------------------------
    def test_v5_precision_override_hard_audio_lock_and_ambient_bed(self) -> None:
        fix = self.tmp_root / "v5_fix"
        unaligned_wav = _write_pcm_wav(fix / "unaligned_1000.wav", sample_rate=32000, channels=2, num_samples=1000, amplitude=0.25)
        raw_unaligned_pcm = unaligned_wav.read_bytes()[44:]
        master_48k = _write_pcm_wav(fix / "master_48k.wav", sample_rate=48000, channels=2, num_samples=96000, amplitude=0.25)
        silent_res = _synth_flac(fix / "silent_res.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.00001)
        audible_res = _synth_flac(fix / "audible_res.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.02, freq_hz=150.0)

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_full_fs046_ns(nb_name)

                # EC-10: 1000 samples -> 1600 samples (% 800 == 0, crop_input=False, 0 leading samples dropped!)
                aligned_wav = fix / f"aligned_{nb_name}.wav"
                al_info = ns["align_wav_32k_to_800_samples_nb"](unaligned_wav, aligned_wav)
                self.assertEqual(al_info["original_samples"], 1000)
                self.assertEqual(al_info["aligned_samples"], 1600)
                self.assertEqual(al_info["padded_samples"], 600)
                self.assertEqual(al_info["audio_tokens"], 2)
                self.assertFalse(al_info["crop_input"])
                aligned_pcm = aligned_wav.read_bytes()[44:]
                self.assertEqual(aligned_pcm[: len(raw_unaligned_pcm)], raw_unaligned_pcm)
                self.assertEqual(aligned_pcm[len(raw_unaligned_pcm) :], b"\x00" * (600 * 4))

                # Chained continuation prepends 65*800 = 52,000 silent samples
                cont_wav = fix / f"cont_{nb_name}.wav"
                c_info = ns["build_chained_guide_32k_window_wav"](unaligned_wav, cont_wav, overlap_audio_tokens=65)
                self.assertEqual(c_info["total_audio_tokens"], 67)
                self.assertEqual(c_info["total_samples"], 67 * 800)

                # EC-09: Mask PNG exact (W=T_40, H=2), pixel 0 on speech spans, 255 on silent & overlap [0, 65)
                dlg_spec = {"target_audio_tokens": 170, "speech_token_spans": [[20, 60], [100, 140]]}
                m_plan = ns["compute_hard_audio_mask_tokens"](dlg_spec, relay_role="chain_interior", overlap_audio_tokens=65)
                self.assertEqual(m_plan["total_tokens"], 235)
                self.assertEqual(m_plan["locked_intervals"], [(85, 125), (165, 205)])
                mask_png = fix / f"mask_{nb_name}.png"
                w_info = ns["write_hard_audio_denoise_mask_png"](
                    mask_png,
                    total_tokens=m_plan["total_tokens"],
                    locked_intervals=m_plan["locked_intervals"],
                )
                self.assertEqual((w_info["width"], w_info["height"]), (235, 2))
                self.assertEqual(w_info["locked_tokens"], 80)
                with Image.open(mask_png) as mim:
                    self.assertEqual(mim.mode, "RGB")
                    self.assertEqual(mim.size, (235, 2))
                    # [0, 65) overlap MUST be (255, 255, 255) (free for MiniMaxH3LatentTailGuide)
                    self.assertEqual(mim.getpixel((0, 0)), (255, 255, 255))
                    self.assertEqual(mim.getpixel((64, 1)), (255, 255, 255))
                    # Silent beat [65, 85) MUST be (255, 255, 255) (free for footsteps/ambience)
                    self.assertEqual(mim.getpixel((70, 0)), (255, 255, 255))
                    # Speech span [85, 125) MUST be (0, 0, 0) (HARD LOCK speech!)
                    self.assertEqual(mim.getpixel((85, 0)), (0, 0, 0))
                    self.assertEqual(mim.getpixel((124, 1)), (0, 0, 0))
                    self.assertEqual(mim.getpixel((125, 0)), (255, 255, 255))

                # Missing hard mask fails fast on Precision Override graph build
                relay_fn = ns[{
                    "engine": "build_realism_relay_clip_graph",
                    "turbo8": "build_turbo8_relay_clip_graph",
                    "batch": "build_episode_relay_clip_graph",
                }[nb_name]]
                po_clip_no_mask = {
                    "clip_index": 1,
                    "prompt": "summary:\n[reference generation] Speak.",
                    "ref_image_names": ["pic1.jpg"],
                    "num_frames": 124,
                    "seed": 42,
                    "voice_mode": "precision_override",
                    "dialogue_guide_audio_name": "guide.wav",
                    "dialogue_guide_frame_idx": 0,
                }
                kw = dict(clip=po_clip_no_mask, relay_role="unchained", width=768, height=1344, output_prefix="po_err", vram_gb=24.0)
                if nb_name == "engine":
                    kw.update(steps=20, realism_strength=0.0, video_crf=14.0, use_realism_lora=False)
                elif nb_name == "batch":
                    kw.update(use_turbo=False, steps=20, realism_strength=0.0, video_crf=14.0, use_realism_lora=False)
                with self.assertRaises(ValueError) as ctx_nomask:
                    relay_fn(**kw)
                self.assertIn("MISSING_HARD_AUDIO_LOCK_MASK", str(ctx_nomask.exception))

                # EC-09 Ambient bed: preserves audible residual AND synthesizes room tone on digital vacuum
                bed_nat = ns["prepare_precision_override_ambient_bed"](
                    audible_res, fix / f"bed_nat_{nb_name}.flac", duration_sec=2.0, sample_rate=48000
                )
                self.assertEqual(bed_nat["source"], "native_residual")
                self.assertGreaterEqual(bed_nat["rms_dbfs"], -58.0)

                bed_floor = ns["prepare_precision_override_ambient_bed"](
                    silent_res, fix / f"bed_floor_{nb_name}.flac", duration_sec=2.0, sample_rate=48000
                )
                self.assertEqual(bed_floor["source"], "room_tone_floor")
                self.assertGreaterEqual(bed_floor["rms_dbfs"], -58.0)

                # Precision Override Stage 3 + Ambient graph
                g_po, o_po = ns["build_precision_override_acoustic_mix_graph"](
                    master_speech_audio_name="master_48k.wav",
                    ambient_bed_audio_name="bed.flac",
                    output_prefix="po_mix",
                    room_acoustics_resolved={"resolved_preset": "subtle_room"},
                    ambient_bed_enabled=True,
                )
                self.assertEqual(g_po["2"]["class_type"], "WASAudioReverb")
                self.assertEqual(g_po["2"]["inputs"]["room"], "room")
                self.assertEqual(g_po["2"]["inputs"]["tail"], 0.0)
                self.assertEqual(g_po["4"]["class_type"], "AudioMerge")
                self.assertEqual(g_po["5"]["class_type"], "AudioAdjustVolume")
                self.assertEqual(o_po["audio"], "6")

                # Execute full post-render Precision Override helper (offload -> Stage 1 residual -> Stage 3 AudioReverb+AudioMerge)
                calls: List[str] = []

                def _fake_offload(url, *, reason=""):
                    calls.append(f"offload:{reason}")
                    return {"ok": True, "reason": reason, "status_code": 200}

                def _fake_submit(graph, *, output_nodes, comfy_url, comfy_dir, heartbeat=None):
                    classes = {n["class_type"] for n in graph.values()}
                    if "VocalRemovalNode" in classes:
                        calls.append("stage1_residual")
                        v_out = fix / f"po_v_{nb_name}.flac"
                        r_out = fix / f"po_r_{nb_name}.flac"
                        shutil.copy2(audible_res, v_out)
                        shutil.copy2(silent_res, r_out)
                        return {"vocal": str(v_out), "residual": str(r_out)}
                    calls.append("stage3_reverb_merge")
                    m_out = fix / f"po_m_{nb_name}.flac"
                    shutil.copy2(master_48k, m_out)
                    return {"audio": str(m_out)}

                po_out = fix / f"po_final_{nb_name}.flac"
                po_res = ns["execute_post_render_precision_override_audio"](
                    rendered_media_path=audible_res,
                    master_speech_wav_path=master_48k,
                    target_audio_path=po_out,
                    room_acoustics_resolved={"resolved_preset": "subtle_room"},
                    ambient_bed_enabled=True,
                    video_duration_sec=2.0,
                    target_sample_rate=48000,
                    expected_samples=96000,
                    output_prefix=f"po_{nb_name}",
                    comfy_url="http://127.0.0.1:8188",
                    comfy_dir=str(fix / f"po_comfy_{nb_name}"),
                    work_dir=fix / f"po_work_{nb_name}",
                    offload_vram_fn=_fake_offload,
                    submit_audio_graph_fn=_fake_submit,
                )
                self.assertEqual(calls[0].split(":")[0], "offload")
                self.assertEqual(calls[1:], ["stage1_residual", "stage3_reverb_merge"])
                self.assertEqual(po_res["ambient_source"], "room_tone_floor")
                self.assertLessEqual(po_res["true_peak_dbfs"], -1.0)
                self.assertLessEqual(po_res["av_delta_sec"], 0.10)

    # ------------------------------------------------------------------
    # V6. Chained Relay Hash Invalidation (EC-14), Batch Isolation (EC-15),
    #     Music Ducking & Repo Hygiene
    # ------------------------------------------------------------------
    def test_v6_relay_voice_swap_invalidation_batch_isolation_ducking_and_hygiene(self) -> None:
        # 1. Repo & 5-notebook hygiene
        self.assertEqual(list(REPO_ROOT.rglob("*custom_nodes*")), [])
        wm_hashes = {}
        for name, (path, exp_cells, wm_cell) in ALL_5_NOTEBOOKS.items():
            raw = path.read_text(encoding="utf-8")
            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), exp_cells)
            self.assertEqual(re.findall(r"amix", raw, flags=re.IGNORECASE), [])
            self.assertNotIn("resampler=soxr", raw)
            wm_src = "".join(nb["cells"][wm_cell].get("source") or [])
            lines = wm_src.splitlines()
            for node in ast.parse(wm_src).body:
                if isinstance(node, ast.FunctionDef) and node.name == "_apply_platodoom_watermark_standalone":
                    fn_txt = "\n".join(lines[node.lineno - 1 : node.end_lineno])
                    wm_hashes[name] = hashlib.sha256(fn_txt.encode("utf-8")).hexdigest()
                    break
        self.assertEqual(len(set(wm_hashes.values())), 1, f"Watermarker drifted: {wm_hashes}")

        # 2. Voice-swap hash invalidation on standalone & chained relay checkpoints (EC-14)
        fix = self.tmp_root / "v6_fix"
        mp4 = _synth_av_mp4(fix / "c01.mp4", duration_sec=2.0)
        h_v1 = "a" * 64
        h_v2 = "b" * 64
        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_full_fs046_ns(nb_name)
                gcs = _MockGCSClient()
                ep_dir = fix / f"ep_{nb_name}"
                ep_prefix = f"channels/test/episodes/ep_{nb_name}"
                seg_gcs = f"{ep_prefix}/clip_01.mp4"
                gcs.put_bytes(seg_gcs, mp4.read_bytes())

                meta = {"schema_version": "1.0", "clips": {}}
                ns["record_clip_relay_meta"](
                    meta,
                    clip_index=1,
                    segment_kind="single",
                    relay_role="unchained",
                    dialogue_track_hash=None,
                    audio_sample_rate=32000,
                    episode_dir=ep_dir,
                    ep_gcs_prefix=ep_prefix,
                    gcs_client=gcs,
                    draft=False,
                    voice_mode="voice_swap",
                    voice_swap_hash=h_v1,
                )
                self.assertEqual(meta["clips"]["01"]["voice_mode"], "voice_swap")
                self.assertEqual(meta["clips"]["01"]["voice_swap_hash"], h_v1)

                # Matching voice_swap_hash reuses checkpoint
                ok_same, r_same = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 1, "voice_mode": "voice_swap", "voice_swap_hash": h_v1},
                    clip_index=1,
                    target_path=ep_dir / "clip_01.mp4",
                    seg_gcs_path=seg_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=False,
                    draft=False,
                    reroll_clip=0,
                )
                self.assertTrue(ok_same)
                self.assertEqual(r_same, "crash_resume")

                # Changed voice_swap_hash deterministically invalidates checkpoint
                ok_diff, r_diff = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 1, "voice_mode": "voice_swap", "voice_swap_hash": h_v2},
                    clip_index=1,
                    target_path=ep_dir / "clip_01.mp4",
                    seg_gcs_path=seg_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=False,
                    draft=False,
                    reroll_clip=0,
                )
                self.assertFalse(ok_diff)
                self.assertIn("voice_swap_hash_mismatch", r_diff)

                # Relay chain plan also invalidates when Clip 2's voice_swap_hash changes
                seg = {
                    "kind": "chain",
                    "checkpoint_filename": "chain_01_to_02.mp4",
                    "draft_checkpoint_filename": "draft_chain_01_to_02.mp4",
                    "clip_indices": [1, 2],
                    "total_visible_frames": 226,
                    "clips": [
                        {"clip_index": 1, "num_frames": 124, "seed": 111},
                        {
                            "clip_index": 2,
                            "num_frames": 124,
                            "chain_from_previous": True,
                            "continuation": {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141},
                            "voice_mode": "voice_swap",
                            "voice_swap_hash": h_v2,
                        },
                    ],
                }
                gcs.put_bytes(f"{ep_prefix}/chain_01_to_02.mp4", mp4.read_bytes())
                plan = ns["resolve_relay_chain_execution_plan"](
                    seg,
                    episode_dir=ep_dir,
                    ep_gcs_prefix=ep_prefix,
                    gcs_client=gcs,
                    width=128,
                    height=96,
                    draft=False,
                    reroll_clip=0,
                )
                self.assertEqual(plan["action"], "render_from")

        # 3. Batch EC-15 cross-channel isolation & finally cleanup assertions
        batch_c5 = _cell_src(_load_nb("batch"), 5)
        self.assertIn('or job_doc.get("render_profile_id") or "turbo_8step"', batch_c5)
        self.assertIn("staged_rvc_files: list[Path] = []", batch_c5)
        self.assertIn("for sf in staged_comfy_files + staged_rvc_files:", batch_c5)
        self.assertIn("eff_ref_image_max_edge_px = resolve_ref_image_max_edge_px(episode_doc)", batch_c5)

        # 4. Music ducking activates for voice_swap & dialogue_allowed clips in Engine C6 & Batch C5
        for nb_name, cell_idx in (("engine", 6), ("batch", 5)):
            src = _cell_src(_load_nb(nb_name), cell_idx)
            self.assertIn('str(cl.get("voice_mode") or "").strip().lower() in ("voice_swap", "precision_override")', src)
            self.assertIn('str(cl.get("dialogue_mode") or "").strip().lower() == "dialogue_allowed"', src)


if __name__ == "__main__":
    unittest.main()
