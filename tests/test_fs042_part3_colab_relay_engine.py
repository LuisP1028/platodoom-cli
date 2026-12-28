"""
Dedicated Verification Suite for FS-042 Part 3 of 4 (Official Choice A Latent-Space Relay Race
Execution Across All 3 Episode Notebooks: Engine, Turbo8, and Warm FIFO Batch).

Covers `functional_specification_042.md` Part 3 scope:
  - T1: Static notebook integrity, `--cache-none`, ZERO `POST /free`, exact 29 official nodes,
        zero custom ComfyUI node files, zero forbidden tokens, `films_colab.py` `REROLL_CLIP`
        auto-stamping parity on Engine & Turbo8, and Batch `--cache-none` zero-network no-op.
  - T2: Exact `39f`/`51m` relay grid parity with `platodoom/channels.py`, 3-level fail-fast
        precedence, unlimited `105`-clip & `30`-clip continuous chain partitioning, EC-12 mixed
        multi-chain partitioning, natural-width naming, L4 `53 GiB` host-RAM pass, and EC-05
        `39 + round(t*24)` guide mapping.
  - T3: Official Choice A 4-role per-clip relay graph verification (`unchained`, `chain_root`
        incl. EC-02 `362f`, `chain_interior`, `chain_terminal`) across all 3 notebooks, all
        render modes (Realism, Base Zero-LoRA, Turbo8), and all VRAM tiers (24 / 40 / 80 GiB).
  - T4: Pure-Python `verify_safetensors_latent_file` integrity tests + live local HTTP
        multi-output `submit_comfyui_relay_pass` / `submit_comfyui_relay_pass_fenced` tests.
  - T5: Deterministic `resolve_relay_chain_execution_plan` state machine across all 3 notebooks:
        EC-03 legacy `22f` reuse vs. unrendered fail-fast, EC-06 15-clip crash-resume,
        EC-07 corrupt `.latent` / audio backward recovery, EC-08 surgical `REROLL_CLIP = 6`
        + missing-baton fail-fast, and post-render-pre-assembly crash recovery.
  - T6: Real local `ffmpeg`/`ffprobe` synthetic `10`-clip (`> 2 min`, EC-02 `362f` root) and
        `30`-clip (`> 6 min`, `9,000f`) dual-stream `-f concat -safe 0` relay assembly tests
        across all 3 notebooks verifying exact video frame count, exact 32 kHz FLAC sample sum
        (`0.000 ms` drift), FS-038 `|a_dur - v_dur| <= 0.10s`, and negative fail-fast gates.
"""

from __future__ import annotations

import ast
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
import types
from typing import Any, Dict, List, Optional, Tuple
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import (
    CHAIN_CONTINUATION_PRESETS as DOMAIN_CHAIN_PRESETS,
    CONTINUATION_OVERLAP_AUDIO_TOKENS as DOMAIN_OV_A_TOK,
    CONTINUATION_OVERLAP_FRAMES as DOMAIN_OV_FRAMES,
    CONTINUATION_OVERLAP_VIDEO_TOKENS as DOMAIN_OV_V_TOK,
    CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES as DOMAIN_HOLDBACK,
    VALID_CHAIN_EXTENSION_FRAMES as DOMAIN_VALID_EXTS,
    relay_checkpoint_paths as domain_relay_checkpoint_paths,
)
from platodoom.films_colab import build_configured_episode_notebook_dict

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

EXPECTED_29_OFFICIAL_NODES: Tuple[str, ...] = (
    "MiniMaxH3ReferenceToVideo",
    "MiniMaxH3SigmaShift",
    "MiniMaxH3AddGuide",
    "MiniMaxH3GuidedContinuationWindow",
    "MiniMaxH3LatentTailGuide",
    "MiniMaxH3AppendContinuation",
    "LTXVSeparateAVLatent",
    "LTXVConcatAVLatent",
    "LatentCut",
    "SaveLatent",
    "LoadLatent",
    "LTXVAudioVAEDecode",
    "ImageFromBatch",
    "TrimAudioDuration",
    "SaveAudioAdvanced",
    "CreateVideo",
    "SaveVideo",
    "UNETLoader",
    "CLIPLoader",
    "VAELoader",
    "LoraLoaderModelOnly",
    "LoadImage",
    "LoadAudio",
    "BasicGuider",
    "KSamplerSelect",
    "BasicScheduler",
    "RandomNoise",
    "SamplerCustomAdvanced",
    "VAEDecode",
)

SECRET_RE = re.compile(
    r"(AIzaSy[0-9A-Za-z_-]{20,}|hf_[0-9A-Za-z]{20,}|ya29\.[0-9A-Za-z._-]{20,}|-----BEGIN PRIVATE KEY-----)"
)


def _load_nb(name: str) -> dict:
    return json.loads(NOTEBOOK_PATHS[name].read_text(encoding="utf-8"))


def _cell_src(nb: dict, cell_idx: int) -> str:
    return "".join(nb["cells"][cell_idx].get("source") or [])


def _extract_c5_ns(
    nb_name: str,
    *,
    extra_globals: Optional[Dict[str, Any]] = None,
    include_vram_global: bool = True,
    vram_global_value: Any = 40.0,
) -> Dict[str, Any]:
    """AST-extracts all Choice A relay constants & functions from Cell 5 of the target notebook."""
    nb = _load_nb(nb_name)
    src = _cell_src(nb, 5)
    tree = ast.parse(src, filename=f"{nb_name}:cell5")

    wanted_assigns = {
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
        "CHAIN_CONTINUATION_PRESETS",
    }
    builder_single = {
        "engine": "build_realism_production_graph",
        "turbo8": "build_turbo8_clip_graph",
        "batch": "build_episode_clip_graph",
    }[nb_name]
    builder_relay = {
        "engine": "build_realism_relay_clip_graph",
        "turbo8": "build_turbo8_relay_clip_graph",
        "batch": "build_episode_relay_clip_graph",
    }[nb_name]
    wanted_funcs = {
        "format_clip_index_token",
        "relay_checkpoint_paths",
        "expected_relay_clip_counts",
        "resolve_clip_continuation_nb",
        "partition_episode_render_segments",
        "should_enable_context_windows",
        "require_probed_vram_gb",
        "check_host_ram_preflight",
        "extract_clip_ref_guides",
        "find_save_video_node_id",
        "strip_realism_trigger_from_prompt",
        "ensure_realism_trigger_in_prompt",
        "submit_comfyui_clip",
        "submit_comfyui_clip_fenced",
        "submit_comfyui_relay_pass",
        "submit_comfyui_relay_pass_fenced",
        "verify_safetensors_latent_file",
        "verify_relay_video_part",
        "verify_relay_audio_part",
        "assemble_relay_chain_segment",
        "resolve_relay_chain_execution_plan",
        "_clear_comfy_execution_cache",
        builder_single,
        builder_relay,
    }

    selected: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_funcs:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted_assigns for t in targets):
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
    if nb_name == "batch":
        c1_src = _cell_src(nb, 1)
        c1_tree = ast.parse(c1_src, filename="batch:cell1")
        c1_classes = [n for n in c1_tree.body if isinstance(n, ast.ClassDef) and n.name in {"StructuralJobError", "JobAbortedByFenceOrCancel"}]
        exec(compile(ast.Module(body=c1_classes, type_ignores=[]), "batch:cell1", "exec"), ns)
    if include_vram_global:
        ns["VRAM_GB"] = vram_global_value
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell5", "exec"), ns)
    return ns


def _write_fake_safetensors_latent(
    path: Path,
    *,
    shape: Tuple[int, ...],
    dtype: str = "F32",
    include_version_key: bool = True,
    truncate_bytes: int = 0,
) -> Path:
    dtype_bytes = {"F32": 4, "BF16": 2, "F16": 2}[dtype]
    nbytes = int(math.prod(shape)) * dtype_bytes
    header: Dict[str, Any] = {}
    if include_version_key:
        header["latent_format_version_0"] = {"dtype": "F32", "shape": [], "data_offsets": [0, 0]}
    header["latent_tensor"] = {"dtype": dtype, "shape": list(shape), "data_offsets": [0, nbytes]}
    hdr_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    payload = struct.pack("<Q", len(hdr_bytes)) + hdr_bytes + (b"\x00" * nbytes)
    if truncate_bytes > 0:
        payload = payload[:-truncate_bytes]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _synth_video_only_mp4(path: Path, *, num_frames: int, width: int = 128, height: int = 96, color: str = "0x204080") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:r=24",
            "-frames:v", str(int(num_frames)),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p",
            "-an", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return path


def _synth_flac_audio(path: Path, *, num_samples: int, freq_hz: int = 440, sample_rate: int = 32000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"sine=frequency={freq_hz}:sample_rate={sample_rate}",
            "-af", f"atrim=end_sample={int(num_samples)},aformat=channel_layouts=stereo",
            "-c:a", "flac", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return path


def _synth_av_mp4(path: Path, *, duration_sec: float = 2.0, width: int = 128, height: int = 96) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c=navy:s={width}x{height}:r=24:d={duration_sec:.3f}",
            "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=32000:duration={duration_sec:.3f}",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "32000", "-ac", "2",
            "-shortest", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return path


class _InMemoryGCSClient:
    """Minimal GCS stub mirroring HeadlessGCSColabClient methods used in Cell 5."""

    def __init__(self) -> None:
        self.bucket = "test-relay-bucket"
        self.objects: Dict[str, bytes] = {}
        self.download_calls: List[str] = []

    def put_bytes(self, object_path: str, data: bytes) -> None:
        self.objects[object_path] = bytes(data)

    def put_file(self, object_path: str, src_path: Path) -> None:
        self.objects[object_path] = src_path.read_bytes()

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        if object_path not in self.objects:
            return None
        return {"name": object_path, "size": str(len(self.objects[object_path]))}

    def download_to_path(self, object_path: str, dest_path: str) -> str:
        if object_path not in self.objects:
            raise FileNotFoundError(object_path)
        self.download_calls.append(object_path)
        dp = Path(dest_path)
        dp.parent.mkdir(parents=True, exist_ok=True)
        dp.write_bytes(self.objects[object_path])
        return str(dp)

    def upload_file(self, object_path: str, local_path: str, content_type: str = "application/octet-stream", custom_metadata=None) -> Dict[str, Any]:
        self.objects[object_path] = Path(local_path).read_bytes()
        return {"name": object_path, "size": str(len(self.objects[object_path]))}


def _call_relay_builder(
    nb_name: str,
    ns: Dict[str, Any],
    *,
    clip: dict,
    relay_role: str,
    width: int = 768,
    height: int = 1344,
    output_prefix: str = "relay_01",
    chain_root_seed: Optional[int] = None,
    prev_tail_video_latent: Optional[str] = None,
    prev_tail_audio_latent: Optional[str] = None,
    vram_gb: Any = 40.0,
    mode: str = "realism",
) -> Tuple[dict, dict]:
    builder_name = {
        "engine": "build_realism_relay_clip_graph",
        "turbo8": "build_turbo8_relay_clip_graph",
        "batch": "build_episode_relay_clip_graph",
    }[nb_name]
    kwargs: Dict[str, Any] = {
        "clip": clip,
        "relay_role": relay_role,
        "width": width,
        "height": height,
        "output_prefix": output_prefix,
        "chain_root_seed": chain_root_seed,
        "prev_tail_video_latent": prev_tail_video_latent,
        "prev_tail_audio_latent": prev_tail_audio_latent,
        "vram_gb": vram_gb,
    }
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
    return ns[builder_name](**kwargs)


class TestFS042Part3ColabRelayEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH for live Part 3 tests.")
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs042_p3_"))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # T1. Static Integrity, --cache-none, Zero POST /free, 29 Official Nodes
    # ------------------------------------------------------------------
    def test_t1_static_cache_none_29_nodes_zero_free_and_reroll_stamping(self) -> None:
        # Zero hand-rolled custom ComfyUI node files exist in repo
        self.assertEqual(list(REPO_ROOT.rglob("*custom_nodes*")), [])

        for name, nb_path in NOTEBOOK_PATHS.items():
            raw = nb_path.read_text(encoding="utf-8")
            self.assertIsNone(SECRET_RE.search(raw), f"Secret token leaked in {name}")
            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), EXPECTED_CELL_COUNTS[name])
            for ci, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    self.assertEqual(cell.get("outputs"), [], f"{name} cell {ci} has non-empty outputs")
                    ast.parse(_cell_src(nb, ci), filename=f"{name}:cell{ci}")

            # Cell 0: no stale 1..24 cap copy
            c0 = _cell_src(nb, 0)
            self.assertNotIn("1..24", c0)

            # Cell 4: --cache-none + exact 29 official nodes
            c4 = _cell_src(nb, 4)
            self.assertIn("--cache-none", c4, f"{name} Cell 4 missing --cache-none flag")
            c4_ns: Dict[str, Any] = {}
            for node in ast.parse(c4).body:
                if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "REQUIRED_EPISODE_NODES" for t in node.targets
                ):
                    exec(compile(ast.Module(body=[node], type_ignores=[]), f"{name}:cell4", "exec"), c4_ns)
            req_nodes = tuple(c4_ns["REQUIRED_EPISODE_NODES"])
            self.assertEqual(len(req_nodes), 29, f"{name} Cell 4 expected 29 nodes, got {len(req_nodes)}")
            self.assertEqual(set(req_nodes), set(EXPECTED_29_OFFICIAL_NODES))
            self.assertNotIn("VAEDecodeAudio", req_nodes)
            self.assertNotIn("MiniMaxH3ContextWindows", req_nodes)

            # Cells 4 & 5: zero forbidden tokens (FS-046 Part 3 scopes /free, free_memory, unload_models
            # strictly inside `offload_minimax_vram_for_voice_swap` for L4 cross-model voice-swap handoff)
            c5 = _cell_src(nb, 5)
            c5_lines = c5.splitlines()
            c5_tree = ast.parse(c5, filename=f"{name}:cell5")
            offload_fn_nodes = [
                n for n in c5_tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "offload_minimax_vram_for_voice_swap"
            ]
            self.assertEqual(len(offload_fn_nodes), 1, f"{name} Cell 5 must define exactly 1 offload_minimax_vram_for_voice_swap")
            offload_span = set(range(offload_fn_nodes[0].lineno, offload_fn_nodes[0].end_lineno + 1))
            c5_without_offload = "\n".join(
                line for idx, line in enumerate(c5_lines, start=1) if idx not in offload_span
            )
            for label, src in (("cell4", c4), ("cell5", c5)):
                for tok in (
                    "VAEDecodeAudio",
                    "MiniMaxH3ContextWindows",
                    "MAX_CHAIN_RUN_FRAMES",
                    "INSUFFICIENT_HOST_RAM_FOR_LONG_CHAIN",
                    "or 80.0",
                    "1..24",
                ):
                    self.assertNotIn(tok, src, f"{name} {label} contains forbidden token {tok!r}")
                self.assertEqual(re.findall(r"amix", src, flags=re.IGNORECASE), [])
            for label, src in (("cell4", c4), ("cell5_outside_voice_swap_offload", c5_without_offload)):
                for tok in ("/free", "free_memory", "unload_models"):
                    self.assertNotIn(tok, src, f"{name} {label} contains forbidden token {tok!r}")

            # Monolithic segment graph builders are fully removed
            for dead_fn in ("build_realism_segment_graph", "build_turbo8_segment_graph", "build_episode_segment_graph"):
                self.assertNotIn(dead_fn, c5, f"{name} Cell 5 must not retain dead monolithic {dead_fn}")

        # Batch _clear_comfy_execution_cache is a pure zero-network no-op
        def _forbid_network(*args, **kwargs):
            raise AssertionError("Network call forbidden inside _clear_comfy_execution_cache under --cache-none!")

        bat_ns = _extract_c5_ns(
            "batch",
            extra_globals={"urllib": types.SimpleNamespace(request=types.SimpleNamespace(urlopen=_forbid_network))},
        )
        self.assertTrue(bat_ns["_clear_comfy_execution_cache"]("http://127.0.0.1:8188"))

        # films_colab.py auto-stamps REROLL_CLIP=75 cleanly into BOTH Engine and Turbo8 without touching platodoom/*.py
        for prof_id, exp_fname in (("realism_30step", "MiniMax_H3_Episode_Engine.ipynb"), ("turbo_8step", "MiniMax_H3_Prompt_Lab_Turbo8.ipynb")):
            stamped, _, fname, _ = build_configured_episode_notebook_dict(
                channel_id="knightcore",
                episode_id="ep_fs042_reroll75",
                gcs_bucket="platodoom-test",
                render_profile=prof_id,
                reroll_clip=75,
                repo_dir=REPO_ROOT,
            )
            self.assertEqual(fname, exp_fname)
            c5_stamped = "".join(stamped["cells"][5]["source"])
            ast.parse(c5_stamped, filename=f"stamped:{prof_id}:cell5")
            self.assertIn("REROLL_CLIP = 75", c5_stamped)

    # ------------------------------------------------------------------
    # T2. 39f/51m Grid Parity, 105-Clip & 30-Clip Caps, L4 RAM & Guides
    # ------------------------------------------------------------------
    def test_t2_relay_grid_parity_unlimited_caps_ram_and_guides(self) -> None:
        for name in NOTEBOOK_PATHS:
            ns = _extract_c5_ns(name)
            expected_exc = ns.get("StructuralJobError", RuntimeError)

            # Constants match platodoom/channels.py Part 1 parity anchor 100%
            self.assertEqual(ns["CONTINUATION_OVERLAP_FRAMES"], DOMAIN_OV_FRAMES)
            self.assertEqual(ns["CONTINUATION_OVERLAP_VIDEO_TOKENS"], DOMAIN_OV_V_TOK)
            self.assertEqual(ns["CONTINUATION_OVERLAP_AUDIO_TOKENS"], DOMAIN_OV_A_TOK)
            self.assertEqual(ns["CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES"], DOMAIN_HOLDBACK)
            self.assertEqual(ns["VALID_CHAIN_EXTENSION_FRAMES"], DOMAIN_VALID_EXTS)
            self.assertEqual(ns["CHAIN_CONTINUATION_PRESETS"], DOMAIN_CHAIN_PRESETS)

            # Natural-width naming & relay_checkpoint_paths parity
            fmt = ns["format_clip_index_token"]
            self.assertEqual(fmt(1), "01")
            self.assertEqual(fmt(99), "99")
            self.assertEqual(fmt(100), "100")
            self.assertEqual(fmt(105), "105")
            for bad_idx in (0, -1, True, False, "1"):
                with self.assertRaises((ValueError, expected_exc)):
                    fmt(bad_idx)
            for idx in (1, 10, 105):
                for is_term in (False, True):
                    for draft in (False, True):
                        self.assertEqual(
                            ns["relay_checkpoint_paths"](idx, is_terminal=is_term, draft=draft),
                            domain_relay_checkpoint_paths(idx, is_terminal=is_term, draft=draft),
                        )

            # 3-level fail-fast precedence in resolve_clip_continuation_nb
            res_fn = ns["resolve_clip_continuation_nb"]
            self.assertIsNone(res_fn(362, chain_from_previous=False))
            for preset_n, exp_ext, exp_win in ((124, 102, 141), (243, 204, 243), (362, 306, 345)):
                got = res_fn(preset_n, chain_from_previous=True)
                self.assertEqual(got["overlap_frames"], 39)
                self.assertEqual(got["extension_frames"], exp_ext)
                self.assertEqual(got["window_frames"], exp_win)
                self.assertEqual(got["overlap_video_tokens"], 12)
                self.assertEqual(got["overlap_audio_tokens"], 65)
                self.assertEqual(got["seam_video_holdback_frames"], 5)

            # Optional 153f & 255f valid 51m manifest extensions accepted cleanly
            got_153 = res_fn(124, chain_from_previous=True, raw_continuation={"overlap_frames": 39, "extension_frames": 153, "window_frames": 192})
            self.assertEqual((got_153["extension_frames"], got_153["window_frames"]), (153, 192))
            got_255 = res_fn(243, chain_from_previous=True, raw_continuation={"overlap_frames": 39, "extension_frames": 255, "window_frames": 294})
            self.assertEqual((got_255["extension_frames"], got_255["window_frames"]), (255, 294))

            def _assert_err_code(exc: BaseException, code: str) -> None:
                if hasattr(exc, "code"):
                    self.assertEqual(getattr(exc, "code"), code)
                else:
                    self.assertIn(code, str(exc))

            # Precedence #1: > 362f -> CLIP_DURATION_EXCEEDS_TRAINED_LIMIT
            with self.assertRaises(expected_exc) as ctx1:
                res_fn(362, chain_from_previous=True, raw_continuation={"overlap_frames": 39, "extension_frames": 357, "window_frames": 396})
            _assert_err_code(ctx1.exception, "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT")

            # Precedence #2: overlap_frames=22 -> LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED (strict default)
            with self.assertRaises(expected_exc) as ctx2:
                res_fn(243, chain_from_previous=True, raw_continuation={"overlap_frames": 22, "extension_frames": 238, "window_frames": 260})
            _assert_err_code(ctx2.exception, "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")

            # Precedence #3: malformed / non-51m / mismatched window or tokens -> INVALID_RELAY_CONTINUATION_GRID
            for bad_cont in (
                "not-a-dict",
                {"overlap_frames": 39, "extension_frames": 119, "window_frames": 158},
                {"overlap_frames": 30, "extension_frames": 102, "window_frames": 132},
                {"overlap_frames": 39, "extension_frames": 102, "window_frames": 150},
                {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141, "overlap_audio_tokens": 64},
                {"overlap_frames": True, "extension_frames": 102, "window_frames": 141},
            ):
                with self.assertRaises(expected_exc) as ctx3:
                    res_fn(124, chain_from_previous=True, raw_continuation=bad_cont)
                _assert_err_code(ctx3.exception, "INVALID_RELAY_CONTINUATION_GRID")

            # Unlimited 30-clip continuous chain (> 6 min / 9,000f) + 105-clip mixed episode
            part_fn = ns["partition_episode_render_segments"]
            chain30 = [{"clip_index": 1, "num_frames": 124, "chain_from_previous": False}] + [
                {"clip_index": i, "num_frames": 362, "chain_from_previous": True} for i in range(2, 31)
            ]
            segs30 = part_fn(chain30, allow_legacy_overlap=False)
            self.assertEqual(len(segs30), 1)
            self.assertEqual(segs30[0]["checkpoint_filename"], "chain_01_to_30.mp4")
            self.assertEqual(segs30[0]["total_visible_frames"], 124 + 29 * 306)  # 8,998f (> 6 min)

            # EC-10: 105-clip episode with natural-width naming past 100
            clips105 = [{"clip_index": i, "num_frames": 124, "chain_from_previous": (i >= 99)} for i in range(1, 106)]
            segs105 = part_fn(clips105, allow_legacy_overlap=False)
            self.assertEqual(segs105[0]["checkpoint_filename"], "clip_01.mp4")
            self.assertEqual(segs105[-1]["checkpoint_filename"], "chain_98_to_105.mp4")
            self.assertEqual(segs105[-1]["draft_checkpoint_filename"], "draft_chain_98_to_105.mp4")

            # EC-12: Mixed multi-chain episode [C1], [C2..C6], [C7], [C8..C15]
            mixed15 = [
                {"clip_index": i, "num_frames": 124, "chain_from_previous": i in {3, 4, 5, 6, 9, 10, 11, 12, 13, 14, 15}}
                for i in range(1, 16)
            ]
            segs_mix = part_fn(mixed15, allow_legacy_overlap=False)
            self.assertEqual(
                [s["checkpoint_filename"] for s in segs_mix],
                ["clip_01.mp4", "chain_02_to_06.mp4", "clip_07.mp4", "chain_08_to_15.mp4"],
            )

            # L4 53 GiB RAM passes cleanly for 30-clip 768x1344 chain; < 12 GiB fails fast
            ram_fn = ns["check_host_ram_preflight"]
            ram_fn(segs30, width=768, height=1344, ram_gb=53.0)
            ram_fn(segs30, width=768, height=1344, ram_gb=83.5)
            with self.assertRaises(expected_exc) as ctx_ram:
                ram_fn(segs30, width=768, height=1344, ram_gb=8.0)
            _assert_err_code(ctx_ram.exception, "INSUFFICIENT_HOST_RAM_FOR_SINGLE_CLIP")

            # EC-05: Chained Middle Frame at t=2.0s -> 39 + 48 = 87, End Frame -> -1; Start Frame -> fail fast
            guides = ns["extract_clip_ref_guides"](
                [
                    {"frame_role": "reference"},
                    {"frame_role": "middle_frame", "keyframe_time_sec": 2.0},
                    {"frame_role": "end_frame"},
                ],
                num_frames=243,
                chain_from_previous=True,
            )
            self.assertEqual(guides, [(1, 87), (2, -1)])
            with self.assertRaises(expected_exc) as ctx_sf:
                ns["extract_clip_ref_guides"]([{"frame_role": "start_frame"}], num_frames=124, chain_from_previous=True)
            _assert_err_code(ctx_sf.exception, "CHAIN_START_FRAME_CONFLICT")

    # ------------------------------------------------------------------
    # T3. 4-Role Official Choice A Per-Clip Relay Graph Verification
    # ------------------------------------------------------------------
    def test_t3_four_role_choice_a_graphs_across_all_notebooks_modes_and_gpus(self) -> None:
        clip_root_362 = {
            "clip_index": 1,
            "prompt": "subject_definitions:\n<Subject 1> from <Picture 1>.\n\nsummary:\n[reference generation] Walk.",
            "ref_image_names": ["start.png", "char.png"],
            "ref_audio_names": ["v1.wav"],
            "num_frames": 362,
            "seed": 2097670040,
            "chain_from_previous": False,
            "continuation": None,
            "ref_guides": [(0, 0)],
        }
        clip_mid_243 = {
            "clip_index": 2,
            "prompt": "subject_definitions:\n<Subject 1> from <Picture 1>.\n\nsummary:\n[video continuation] Continue.",
            "ref_image_names": ["char.png", "mid.png", "end.png"],
            "ref_audio_names": ["v1.wav"],
            "num_frames": 243,
            "seed": 506627515,
            "chain_from_previous": True,
            "continuation": dict(DOMAIN_CHAIN_PRESETS[243]),
            "ref_guides": [(1, 39 + round(2.0 * 24)), (2, -1)],
        }
        clip_term_362 = {
            "clip_index": 3,
            "prompt": "subject_definitions:\n<Subject 1> from <Picture 1>.\n\nsummary:\n[video continuation] Finish.",
            "ref_image_names": ["char.png", "end.png"],
            "ref_audio_names": [],
            "num_frames": 362,
            "seed": 999999,
            "chain_from_previous": True,
            "continuation": dict(DOMAIN_CHAIN_PRESETS[362]),
            "ref_guides": [(1, -1)],
        }

        for name in NOTEBOOK_PATHS:
            ns = _extract_c5_ns(name)
            modes = {"engine": ("realism", "base"), "turbo8": ("turbo",), "batch": ("turbo", "realism", "base")}[name]

            for mode in modes:
                for vgb in (24.0, 40.0, 80.0):
                    # Role 1: unchained
                    g1, out1 = _call_relay_builder(name, ns, clip=clip_root_362, relay_role="unchained", vram_gb=vgb, mode=mode)
                    self.assertEqual(out1, {"video": "15", "audio": None, "tail_video": None, "tail_audio": None})
                    self.assertEqual(g1["13"]["class_type"], "LTXVAudioVAEDecode")
                    self.assertEqual(g1["13"]["inputs"]["audio_vae"], ["4", 0])
                    self.assertNotIn("vae", g1["13"]["inputs"])
                    self.assertIn("audio", g1["14"]["inputs"])
                    types1 = {n["class_type"] for n in g1.values()}
                    self.assertNotIn("VAEDecodeAudio", types1)
                    self.assertNotIn("MiniMaxH3ContextWindows", types1)

                    # Role 2: chain_root (EC-02: 362f root -> 357f video holdback + full FLAC + 12v/65a batons)
                    g2, out2 = _call_relay_builder(
                        name, ns, clip=clip_root_362, relay_role="chain_root", chain_root_seed=2097670040, vram_gb=vgb, mode=mode
                    )
                    self.assertTrue(all(out2[k] in g2 for k in ("video", "audio", "tail_video", "tail_audio")))
                    by_t2: Dict[str, List[dict]] = {}
                    for nd in g2.values():
                        by_t2.setdefault(nd["class_type"], []).append(nd)
                    self.assertNotIn("VAEDecodeAudio", by_t2)
                    self.assertNotIn("MiniMaxH3ContextWindows", by_t2)
                    self.assertNotIn("LoadLatent", by_t2)
                    self.assertNotIn("TrimAudioDuration", by_t2)
                    self.assertEqual(by_t2["ImageFromBatch"][0]["inputs"]["batch_index"], 0)
                    self.assertEqual(by_t2["ImageFromBatch"][0]["inputs"]["length"], 357)
                    self.assertNotIn("audio", by_t2["CreateVideo"][0]["inputs"])
                    self.assertLessEqual(by_t2["SaveVideo"][0]["inputs"]["format.codec.encoding.crf"], 12.0)
                    self.assertEqual(by_t2["LTXVAudioVAEDecode"][0]["inputs"]["audio_vae"], ["4", 0])
                    self.assertEqual(by_t2["SaveAudioAdvanced"][0]["inputs"]["format"], "flac")
                    self.assertEqual(len(by_t2["LTXVSeparateAVLatent"]), 1)
                    cuts2 = {(c["inputs"]["dim"], c["inputs"]["index"], c["inputs"]["amount"]) for c in by_t2["LatentCut"]}
                    self.assertEqual(cuts2, {("t", -12, 12), ("x", -65, 65)})
                    self.assertEqual(len(by_t2["SaveLatent"]), 2)
                    self.assertEqual(by_t2["RandomNoise"][0]["inputs"]["noise_seed"], 2097670040)

                    # Role 3: chain_interior (204f ext, 243f window, ImageFromBatch(34, 204), TrimAudio(1.625, 8.5), next batons)
                    g3, out3 = _call_relay_builder(
                        name,
                        ns,
                        clip=clip_mid_243,
                        relay_role="chain_interior",
                        chain_root_seed=2097670040,
                        prev_tail_video_latent="prev_v.latent",
                        prev_tail_audio_latent="prev_a.latent",
                        vram_gb=vgb,
                        mode=mode,
                    )
                    self.assertTrue(all(out3[k] in g3 for k in ("video", "audio", "tail_video", "tail_audio")))
                    by_t3: Dict[str, List[Tuple[str, dict]]] = {}
                    for nid, nd in g3.items():
                        by_t3.setdefault(nd["class_type"], []).append((nid, nd))
                    self.assertNotIn("VAEDecodeAudio", by_t3)
                    self.assertNotIn("MiniMaxH3ContextWindows", by_t3)
                    self.assertEqual(len(by_t3["LoadLatent"]), 2)
                    self.assertEqual(len(by_t3["LTXVConcatAVLatent"]), 1)
                    win3_id, win3_nd = by_t3["MiniMaxH3GuidedContinuationWindow"][0]
                    self.assertEqual(win3_nd["inputs"]["overlap_frames"], 39)
                    self.assertEqual(win3_nd["inputs"]["extension_frames"], 204)
                    self.assertEqual(by_t3["MiniMaxH3ReferenceToVideo"][0][1]["inputs"]["length"], [win3_id, 1])
                    tail_id, _ = by_t3["MiniMaxH3LatentTailGuide"][0]
                    self.assertEqual(by_t3["BasicGuider"][0][1]["inputs"]["conditioning"], [tail_id, 0])
                    self.assertEqual(len(by_t3["MiniMaxH3AppendContinuation"]), 1)
                    self.assertEqual(by_t3["RandomNoise"][0][1]["inputs"]["noise_seed"], 2097670040)
                    # AddGuide shares LoadImage node IDs and maps frame_idx = 87 & -1 on [win3_id, 0]
                    r2v3 = by_t3["MiniMaxH3ReferenceToVideo"][0][1]["inputs"]
                    guides3 = [nd for _, nd in by_t3["MiniMaxH3AddGuide"]]
                    self.assertEqual({g["inputs"]["frame_idx"] for g in guides3}, {87, -1})
                    for g in guides3:
                        self.assertEqual(g["inputs"]["latent"], [win3_id, 0])
                    self.assertEqual(guides3[0]["inputs"]["image"], r2v3["ref_images.ref_image_1"])
                    self.assertEqual(guides3[1]["inputs"]["image"], r2v3["ref_images.ref_image_2"])
                    # Video & audio streams + next baton export
                    self.assertEqual(by_t3["ImageFromBatch"][0][1]["inputs"]["batch_index"], 34)
                    self.assertEqual(by_t3["ImageFromBatch"][0][1]["inputs"]["length"], 204)
                    self.assertNotIn("audio", by_t3["CreateVideo"][0][1]["inputs"])
                    self.assertEqual(by_t3["TrimAudioDuration"][0][1]["inputs"]["start_index"], 1.625)
                    self.assertEqual(by_t3["TrimAudioDuration"][0][1]["inputs"]["duration"], 8.5)
                    self.assertEqual(by_t3["SaveAudioAdvanced"][0][1]["inputs"]["format"], "flac")
                    self.assertEqual(len(by_t3["SaveLatent"]), 2)

                    # Role 4: chain_terminal (306f ext -> ImageFromBatch(34, 311), TrimAudio(1.625, 12.75), ZERO baton export!)
                    g4, out4 = _call_relay_builder(
                        name,
                        ns,
                        clip=clip_term_362,
                        relay_role="chain_terminal",
                        chain_root_seed=2097670040,
                        prev_tail_video_latent="prev2_v.latent",
                        prev_tail_audio_latent="prev2_a.latent",
                        vram_gb=vgb,
                        mode=mode,
                    )
                    self.assertIsNotNone(out4["video"])
                    self.assertIsNotNone(out4["audio"])
                    self.assertIsNone(out4["tail_video"])
                    self.assertIsNone(out4["tail_audio"])
                    by_t4: Dict[str, List[dict]] = {}
                    for nd in g4.values():
                        by_t4.setdefault(nd["class_type"], []).append(nd)
                    self.assertNotIn("LTXVSeparateAVLatent", by_t4)
                    self.assertNotIn("LatentCut", by_t4)
                    self.assertNotIn("SaveLatent", by_t4)
                    self.assertNotIn("VAEDecodeAudio", by_t4)
                    self.assertNotIn("MiniMaxH3ContextWindows", by_t4)
                    self.assertEqual(by_t4["ImageFromBatch"][0]["inputs"]["batch_index"], 34)
                    self.assertEqual(by_t4["ImageFromBatch"][0]["inputs"]["length"], 311)  # 306 + 5
                    self.assertEqual(by_t4["TrimAudioDuration"][0]["inputs"]["start_index"], 1.625)
                    self.assertEqual(by_t4["TrimAudioDuration"][0]["inputs"]["duration"], 12.75)
                    self.assertEqual(by_t4["RandomNoise"][0]["inputs"]["noise_seed"], 2097670040)

            # Fail-fast guards: missing baton filename, invalid role, legacy 22f continuation
            with self.assertRaises(ValueError):
                _call_relay_builder(name, ns, clip=clip_mid_243, relay_role="chain_interior", chain_root_seed=101, prev_tail_video_latent=None, prev_tail_audio_latent="a.latent")
            with self.assertRaises(ValueError):
                _call_relay_builder(name, ns, clip=clip_root_362, relay_role="bogus_role", chain_root_seed=101)
            legacy_clip = copy.deepcopy(clip_mid_243)
            legacy_clip["continuation"] = {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}
            with self.assertRaises(ns.get("StructuralJobError", RuntimeError)) as ctx_leg:
                _call_relay_builder(
                    name, ns, clip=legacy_clip, relay_role="chain_interior", chain_root_seed=101, prev_tail_video_latent="v.latent", prev_tail_audio_latent="a.latent"
                )
            if hasattr(ctx_leg.exception, "code"):
                self.assertEqual(getattr(ctx_leg.exception, "code"), "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")
            else:
                self.assertIn("LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED", str(ctx_leg.exception))

    # ------------------------------------------------------------------
    # T4. Pure-Python Safetensors Verifier & HTTP Multi-Output Stub
    # ------------------------------------------------------------------
    def test_t4_safetensors_verifier_and_multi_output_comfy_http_stub(self) -> None:
        sat_dir = self.tmp_root / "t4_safetensors"
        v_ok_768 = _write_fake_safetensors_latent(sat_dir / "v_768.latent", shape=(1, 24, 12, 84, 48))
        a_ok = _write_fake_safetensors_latent(sat_dir / "a_65.latent", shape=(1, 32, 2, 65))
        v_trunc = _write_fake_safetensors_latent(sat_dir / "v_trunc.latent", shape=(1, 24, 12, 84, 48), truncate_bytes=1)
        v_nover = _write_fake_safetensors_latent(sat_dir / "v_nover.latent", shape=(1, 24, 12, 84, 48), include_version_key=False)
        v_bad_shape = _write_fake_safetensors_latent(sat_dir / "v_badshape.latent", shape=(1, 24, 11, 84, 48))

        for name in NOTEBOOK_PATHS:
            ns = _extract_c5_ns(name)
            ver = ns["verify_safetensors_latent_file"]
            ok, meta = ver(v_ok_768, expected_shape=(1, 24, 12, 84, 48))
            self.assertTrue(ok, meta)
            self.assertEqual(meta["dtype"], "F32")
            ok_a, meta_a = ver(a_ok, expected_shape=(1, 32, 2, 65))
            self.assertTrue(ok_a, meta_a)

            ok_t, meta_t = ver(v_trunc, expected_shape=(1, 24, 12, 84, 48))
            self.assertFalse(ok_t)
            self.assertIn("size_mismatch", meta_t["reason"])

            ok_nv, meta_nv = ver(v_nover, expected_shape=(1, 24, 12, 84, 48))
            self.assertFalse(ok_nv)
            self.assertIn("missing_latent_format_version_0", meta_nv["reason"])

            ok_bs, meta_bs = ver(v_bad_shape, expected_shape=(1, 24, 12, 84, 48))
            self.assertFalse(ok_bs)
            self.assertIn("shape_mismatch", meta_bs["reason"])

        # Real local HTTP ComfyUI multi-output stub
        comfy_dir = self.tmp_root / "t4_comfy"
        out_dir = comfy_dir / "output" / "platodoom_episodes"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "r01_video_00001_.mp4").write_bytes(b"mp4-ok")
        (out_dir / "r01_audio_00001.flac").write_bytes(b"flac-ok")
        (out_dir / "r01_tail_v_00001_.latent").write_bytes(b"tv-ok")
        (out_dir / "r01_tail_a_00001_.latent").write_bytes(b"ta-ok")

        state = {"calls": 0, "fail_until": 2, "omit_audio": False}

        class _RelayStub(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length") or "0")
                _ = self.rfile.read(ln)
                body = json.dumps({"prompt_id": "relay-pid-1"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                state["calls"] += 1
                if state["calls"] <= state["fail_until"]:
                    self.send_response(502)
                    self.end_headers()
                    return
                outs: Dict[str, Any] = {
                    "1010": {"images": [{"filename": "r01_video_00001_.mp4", "subfolder": "platodoom_episodes", "type": "output"}]},
                    "1020": {"latents": [{"filename": "r01_tail_v_00001_.latent", "subfolder": "platodoom_episodes", "type": "output"}]},
                    "1021": {"latents": [{"filename": "r01_tail_a_00001_.latent", "subfolder": "platodoom_episodes", "type": "output"}]},
                }
                if not state["omit_audio"]:
                    outs["1011"] = {"audio": [{"filename": "r01_audio_00001.flac", "subfolder": "platodoom_episodes", "type": "output"}]}
                body = json.dumps({"relay-pid-1": {"status": {"status_str": "success"}, "outputs": outs}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _RelayStub)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        comfy_url = f"http://127.0.0.1:{httpd.server_address[1]}"
        fast_time = types.SimpleNamespace(sleep=lambda _s: None, time=time.time, monotonic=time.monotonic)
        out_nodes = {"video": "1010", "audio": "1011", "tail_video": "1020", "tail_audio": "1021"}

        for name in ("engine", "turbo8"):
            ns = _extract_c5_ns(name, extra_globals={"time": fast_time})
            state["calls"], state["fail_until"], state["omit_audio"] = 0, 2, False
            res = ns["submit_comfyui_relay_pass"](
                {"1010": {}}, output_nodes=out_nodes, comfy_url=comfy_url, comfy_dir=str(comfy_dir), poll_interval_sec=0.0
            )
            self.assertEqual(state["calls"], 3)
            self.assertTrue(res["video"].endswith("r01_video_00001_.mp4"))
            self.assertTrue(res["audio"].endswith("r01_audio_00001.flac"))
            self.assertTrue(res["tail_video"].endswith("r01_tail_v_00001_.latent"))
            self.assertTrue(res["tail_audio"].endswith("r01_tail_a_00001_.latent"))

            # Missing expected audio output fails fast
            state["calls"], state["fail_until"], state["omit_audio"] = 0, 0, True
            with self.assertRaises(RuntimeError):
                ns["submit_comfyui_relay_pass"](
                    {"1010": {}}, output_nodes=out_nodes, comfy_url=comfy_url, comfy_dir=str(comfy_dir), poll_interval_sec=0.0
                )

        # Batch fenced relay submission + abort test
        interrupted = []
        bat_ns = _extract_c5_ns(
            "batch",
            extra_globals={
                "COMFY_URL": comfy_url,
                "COMFY_DIR": str(comfy_dir),
                "time": fast_time,
                "interrupt_comfyui_prompt": lambda url: interrupted.append(url),
            },
        )
        ok_hb = types.SimpleNamespace(is_cancelled=False, lease_lost=False, raise_if_aborted=lambda: None)
        state["calls"], state["fail_until"], state["omit_audio"] = 0, 1, False
        res_b = bat_ns["submit_comfyui_relay_pass_fenced"]({"1010": {}}, ok_hb, output_nodes=out_nodes, poll_interval_sec=0.0)
        self.assertTrue(res_b["tail_audio"].endswith("r01_tail_a_00001_.latent"))

        def _abort_raise():
            raise bat_ns["JobAbortedByFenceOrCancel"]("JOB_CANCELLED", "cancelled")

        cancel_hb = types.SimpleNamespace(is_cancelled=True, lease_lost=False, raise_if_aborted=_abort_raise)
        with self.assertRaises(bat_ns["JobAbortedByFenceOrCancel"]):
            bat_ns["submit_comfyui_relay_pass_fenced"]({"1010": {}}, cancel_hb, output_nodes=out_nodes, poll_interval_sec=0.0)
        self.assertEqual(len(interrupted), 1)

    # ------------------------------------------------------------------
    # T5. Deterministic Relay State Machine: EC-03, EC-06, EC-07, EC-08
    # ------------------------------------------------------------------
    def test_t5_state_machine_ec03_ec06_ec07_ec08_across_all_notebooks(self) -> None:
        w, h = 128, 96
        asset_dir = self.tmp_root / "t5_assets"
        # Pre-synthesize reusable exact parts (root 124f -> 119f / 165600 samp; interior 102f -> 102f / 136000; terminal -> 107f / 136000)
        v_root = _synth_video_only_mp4(asset_dir / "v_root.mp4", num_frames=119, width=w, height=h)
        a_root = _synth_flac_audio(asset_dir / "a_root.flac", num_samples=165600)
        v_int = _synth_video_only_mp4(asset_dir / "v_int.mp4", num_frames=102, width=w, height=h)
        a_int = _synth_flac_audio(asset_dir / "a_int.flac", num_samples=136000)
        v_term = _synth_video_only_mp4(asset_dir / "v_term.mp4", num_frames=107, width=w, height=h)
        tv_ok = _write_fake_safetensors_latent(asset_dir / "tv.latent", shape=(1, 24, 12, h // 16, w // 16))
        ta_ok = _write_fake_safetensors_latent(asset_dir / "ta.latent", shape=(1, 32, 2, 65))
        tv_corrupt = _write_fake_safetensors_latent(asset_dir / "tv_corrupt.latent", shape=(1, 24, 12, h // 16, w // 16), truncate_bytes=1)
        assembled_mp4 = _synth_av_mp4(asset_dir / "assembled.mp4", duration_sec=2.0, width=w, height=h)

        def _seed_relay_clip(gcs: _InMemoryGCSClient, prefix: str, idx: int, *, is_root: bool, is_terminal: bool, draft: bool) -> Dict[str, Optional[str]]:
            rels = domain_relay_checkpoint_paths(idx, is_terminal=is_terminal, draft=draft)
            gcs.put_file(f"{prefix}/{rels['video']}", v_root if is_root else (v_term if is_terminal else v_int))
            gcs.put_file(f"{prefix}/{rels['audio']}", a_root if is_root else a_int)
            if not is_terminal:
                gcs.put_file(f"{prefix}/{rels['tail_video']}", tv_ok)
                gcs.put_file(f"{prefix}/{rels['tail_audio']}", ta_ok)
            return rels

        for name in NOTEBOOK_PATHS:
            ns = _extract_c5_ns(name)
            plan_fn = ns["resolve_relay_chain_execution_plan"]
            part_fn = ns["partition_episode_render_segments"]
            is_draft = (name == "turbo8")
            prefix = f"channels/knightcore/episodes/ep_t5_{name}"

            # --- EC-03: Legacy 22f reuse when assembled MP4 exists vs fail-fast when unrendered ---
            legacy_clips = [
                {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                {"clip_index": 2, "num_frames": 243, "chain_from_previous": True, "continuation": {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}},
            ]
            leg_seg = part_fn(legacy_clips, allow_legacy_overlap=True)[0]
            self.assertTrue(leg_seg["legacy_overlap_22"])

            gcs_ec03_hit = _InMemoryGCSClient()
            seg_fname_leg = leg_seg["draft_checkpoint_filename"] if is_draft else leg_seg["checkpoint_filename"]
            gcs_ec03_hit.put_file(f"{prefix}/{seg_fname_leg}", assembled_mp4)
            p_hit = plan_fn(leg_seg, episode_dir=self.tmp_root / f"t5_{name}_ec03_hit", ep_gcs_prefix=prefix, gcs_client=gcs_ec03_hit, width=w, height=h, draft=is_draft)
            self.assertEqual(p_hit["action"], "skip_assembled")
            self.assertEqual(p_hit["reason"], "assembled_checkpoint_verified")

            gcs_ec03_miss = _InMemoryGCSClient()
            with self.assertRaises(ns.get("StructuralJobError", RuntimeError)) as ctx_leg:
                plan_fn(leg_seg, episode_dir=self.tmp_root / f"t5_{name}_ec03_miss", ep_gcs_prefix=prefix, gcs_client=gcs_ec03_miss, width=w, height=h, draft=is_draft)
            if hasattr(ctx_leg.exception, "code"):
                self.assertEqual(getattr(ctx_leg.exception, "code"), "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED")
            else:
                self.assertIn("LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED", str(ctx_leg.exception))

            # --- EC-06: 15-clip continuous chain crash-resume after Clip 8 ---
            clips15 = [{"clip_index": 1, "num_frames": 124, "chain_from_previous": False, "seed": 777}] + [
                {"clip_index": i, "num_frames": 124, "chain_from_previous": True, "seed": 777} for i in range(2, 16)
            ]
            seg15 = part_fn(clips15, allow_legacy_overlap=False)[0]
            gcs_ec06 = _InMemoryGCSClient()
            for ci in range(1, 9):
                _seed_relay_clip(gcs_ec06, prefix, ci, is_root=(ci == 1), is_terminal=False, draft=is_draft)
            ep_dir_ec06 = self.tmp_root / f"t5_{name}_ec06"
            p6 = plan_fn(seg15, episode_dir=ep_dir_ec06, ep_gcs_prefix=prefix, gcs_client=gcs_ec06, width=w, height=h, draft=is_draft)
            self.assertEqual(p6["action"], "render_from")
            self.assertEqual(p6["resume_pos"], 8)  # 0-based index 8 == Clip 9!
            self.assertEqual(len(p6["verified_parts"]), 8)
            self.assertTrue(Path(p6["verified_parts"][7]["tail_video_path"]).is_file())
            self.assertTrue(Path(p6["verified_parts"][7]["tail_audio_path"]).is_file())

            # --- EC-07a: Corrupt Clip 8 `.latent` baton -> backward recovery to Clip 8 (using Clip 7 intact baton) ---
            gcs_ec07a = _InMemoryGCSClient()
            for ci in range(1, 9):
                rels = _seed_relay_clip(gcs_ec07a, prefix, ci, is_root=(ci == 1), is_terminal=False, draft=is_draft)
                if ci == 8:
                    gcs_ec07a.put_file(f"{prefix}/{rels['tail_video']}", tv_corrupt)
            ep_dir_ec07a = self.tmp_root / f"t5_{name}_ec07a"
            p7a = plan_fn(seg15, episode_dir=ep_dir_ec07a, ep_gcs_prefix=prefix, gcs_client=gcs_ec07a, width=w, height=h, draft=is_draft)
            self.assertEqual(p7a["action"], "render_from")
            self.assertEqual(p7a["resume_pos"], 7)  # 0-based index 7 == Clip 8
            self.assertEqual(len(p7a["verified_parts"]), 7)
            self.assertIn("corrupt_tail_video", p7a["reason"])
            self.assertFalse(Path(p7a["plan_clips"][7]["local_paths"]["tail_video"]).exists())

            # --- EC-07b: Cascading corrupt Clip 7 audio when Clip 8 is intact -> backs up to Clip 7 ---
            gcs_ec07b = _InMemoryGCSClient()
            for ci in range(1, 9):
                rels = _seed_relay_clip(gcs_ec07b, prefix, ci, is_root=(ci == 1), is_terminal=False, draft=is_draft)
                if ci == 7:
                    gcs_ec07b.put_bytes(f"{prefix}/{rels['audio']}", b"not-a-valid-flac")
            p7b = plan_fn(seg15, episode_dir=self.tmp_root / f"t5_{name}_ec07b", ep_gcs_prefix=prefix, gcs_client=gcs_ec07b, width=w, height=h, draft=is_draft)
            self.assertEqual(p7b["resume_pos"], 6)  # Clip 7
            self.assertEqual(len(p7b["verified_parts"]), 6)

            # --- EC-08a: Surgical mid-chain REROLL_CLIP = 6 on 10-clip chain preserves Clips 1..5 ---
            clips10 = [{"clip_index": 1, "num_frames": 124, "chain_from_previous": False, "seed": 888}] + [
                {"clip_index": i, "num_frames": 124, "chain_from_previous": True, "seed": 888} for i in range(2, 11)
            ]
            seg10 = part_fn(clips10, allow_legacy_overlap=False)[0]
            gcs_ec08 = _InMemoryGCSClient()
            seg10_fname = seg10["draft_checkpoint_filename"] if is_draft else seg10["checkpoint_filename"]
            gcs_ec08.put_file(f"{prefix}/{seg10_fname}", assembled_mp4)
            for ci in range(1, 11):
                _seed_relay_clip(gcs_ec08, prefix, ci, is_root=(ci == 1), is_terminal=(ci == 10), draft=is_draft)
            ep_dir_ec08 = self.tmp_root / f"t5_{name}_ec08"
            p8 = plan_fn(seg10, episode_dir=ep_dir_ec08, ep_gcs_prefix=prefix, gcs_client=gcs_ec08, width=w, height=h, draft=is_draft, reroll_clip=6)
            self.assertEqual(p8["action"], "render_from")
            self.assertEqual(p8["resume_pos"], 5)  # 0-based index 5 == Clip 6
            self.assertEqual(len(p8["verified_parts"]), 5)
            self.assertEqual(p8["reason"], "reroll_clip_6")

            # --- EC-08b: Missing Clip 5 baton fails fast on REROLL_CLIP = 6 ---
            c5_rels = domain_relay_checkpoint_paths(5, is_terminal=False, draft=is_draft)
            gcs_ec08.objects.pop(f"{prefix}/{c5_rels['tail_audio']}")
            # Also remove local copy so GCS miss triggers immediately
            local_c5_ta = ep_dir_ec08 / c5_rels["tail_audio"]
            if local_c5_ta.exists():
                local_c5_ta.unlink()
            with self.assertRaises(RuntimeError) as ctx_rr:
                plan_fn(seg10, episode_dir=ep_dir_ec08, ep_gcs_prefix=prefix, gcs_client=gcs_ec08, width=w, height=h, draft=is_draft, reroll_clip=6)
            self.assertIn("REROLL_PREREQUISITE_MISSING", str(ctx_rr.exception))
            self.assertIn("Clip 5", str(ctx_rr.exception))

            # --- Post-render pre-assembly crash recovery (all 10 clips verified -> resume_pos == 10, 0 wasted GPU passes) ---
            gcs_all = _InMemoryGCSClient()
            for ci in range(1, 11):
                _seed_relay_clip(gcs_all, prefix, ci, is_root=(ci == 1), is_terminal=(ci == 10), draft=is_draft)
            p_all = plan_fn(seg10, episode_dir=self.tmp_root / f"t5_{name}_all10", ep_gcs_prefix=prefix, gcs_client=gcs_all, width=w, height=h, draft=is_draft)
            self.assertEqual(p_all["action"], "render_from")
            self.assertEqual(p_all["resume_pos"], 10)
            self.assertEqual(len(p_all["verified_parts"]), 10)

    # ------------------------------------------------------------------
    # T6. Real FFmpeg 10-Clip (> 2 min) & 30-Clip (> 6 min) Relay Assembly
    # ------------------------------------------------------------------
    def test_t6_real_ffmpeg_10clip_and_30clip_relay_assembly_and_fail_fast(self) -> None:
        w, h = 128, 96
        t6_dir = self.tmp_root / "t6_synth"

        # Pre-synthesize cached exact parts for every valid 39f/51m duration (fast!)
        cache_v: Dict[int, Path] = {}
        cache_a: Dict[int, Path] = {}

        def _get_v(nf: int) -> Path:
            if nf not in cache_v:
                cache_v[nf] = _synth_video_only_mp4(t6_dir / f"v_{nf}f.mp4", num_frames=nf, width=w, height=h)
            return cache_v[nf]

        def _get_a(nsamp: int) -> Path:
            if nsamp not in cache_a:
                cache_a[nsamp] = _synth_flac_audio(t6_dir / f"a_{nsamp}s.flac", num_samples=nsamp)
            return cache_a[nsamp]

        # Build 10-clip chain: EC-02 362f root + mixed 51m extensions (102, 153, 204, 255, 306, 306, 306, 306, 306)
        # Total frames = 362 + 2244 = 2606f -> wait, let's make it > 2 min (> 2880f): 362 + 8*306 + 255 = 3065f (127.7s > 2 min!)
        exts_10 = [306, 255, 306, 204, 306, 306, 306, 306, 306]
        total_10 = 362 + sum(exts_10)  # 2963f = 123.46s (> 2 min!)
        parts_10: List[Dict[str, Any]] = [
            {
                "clip_index": 1,
                "video_path": str(_get_v(362 - 5)),
                "audio_path": str(_get_a(round(362 * 40 / 24) * 800)),
                "expected_frames": 357,
                "expected_samples": 482400,
            }
        ]
        for idx_offset, ext in enumerate(exts_10, start=2):
            is_term = (idx_offset == 10)
            vf = ext + 5 if is_term else ext
            asamp = (ext // 51) * 68000
            parts_10.append({
                "clip_index": idx_offset,
                "video_path": str(_get_v(vf)),
                "audio_path": str(_get_a(asamp)),
                "expected_frames": vf,
                "expected_samples": asamp,
            })

        # Build 30-clip chain: 124f root + 29 x 306f = 8,998f (374.92s = 6 min 15 sec!)
        total_30 = 124 + 29 * 306  # 8998f (> 6 min!)
        parts_30: List[Dict[str, Any]] = [
            {
                "clip_index": 1,
                "video_path": str(_get_v(124 - 5)),
                "audio_path": str(_get_a(round(124 * 40 / 24) * 800)),
                "expected_frames": 119,
                "expected_samples": 165600,
            }
        ]
        for ci in range(2, 31):
            is_term = (ci == 30)
            vf = 306 + 5 if is_term else 306
            parts_30.append({
                "clip_index": ci,
                "video_path": str(_get_v(vf)),
                "audio_path": str(_get_a((306 // 51) * 68000)),
                "expected_frames": vf,
                "expected_samples": 408000,
            })

        for name in NOTEBOOK_PATHS:
            ns = _extract_c5_ns(name)
            asm_fn = ns["assemble_relay_chain_segment"]

            # 10-clip (> 2 min) assembly across ALL 3 notebooks
            out10 = self.tmp_root / f"t6_{name}_chain_01_to_10.mp4"
            rec10 = asm_fn(parts_10, out10, expected_width=w, expected_height=h, expected_total_frames=total_10, video_crf=24.0)
            self.assertTrue(out10.is_file())
            self.assertEqual(rec10["total_video_frames"], total_10)
            self.assertEqual(rec10["total_audio_samples_flac"], round(total_10 * 40 / 24) * 800)
            self.assertLessEqual(rec10["av_duration_delta_sec"], 0.10)

            # Independent ffprobe verification on assembled 10-clip MP4
            pr10 = json.loads(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,nb_frames,width,height,sample_rate,channels,duration", "-of", "json", str(out10)],
                    text=True,
                )
            )
            vs10 = next(s for s in pr10["streams"] if s["codec_type"] == "video")
            as10 = next(s for s in pr10["streams"] if s["codec_type"] == "audio")
            self.assertEqual(int(vs10["nb_frames"]), total_10)
            self.assertEqual((int(vs10["width"]), int(vs10["height"])), (w, h))
            self.assertEqual((int(as10["sample_rate"]), int(as10["channels"])), (32000, 2))
            self.assertLessEqual(abs(float(as10["duration"]) - float(vs10["duration"])), 0.10)

            # 30-clip (> 6 min) assembly across ALL 3 notebooks
            out30 = self.tmp_root / f"t6_{name}_chain_01_to_30.mp4"
            rec30 = asm_fn(parts_30, out30, expected_width=w, expected_height=h, expected_total_frames=total_30, video_crf=24.0)
            self.assertTrue(out30.is_file())
            self.assertEqual(rec30["total_video_frames"], total_30)
            self.assertEqual(rec30["total_audio_samples_flac"], round(total_30 * 40 / 24) * 800)
            self.assertLessEqual(rec30["av_duration_delta_sec"], 0.10)

            # Negative fail-fast: 1 missing video frame in Clip 2 -> aborts cleanly without writing output
            bad_v_parts = copy.deepcopy(parts_10[:3])
            bad_v_parts[1]["video_path"] = str(_get_v(305))  # 1 frame short!
            bad_out_v = self.tmp_root / f"t6_{name}_bad_v.mp4"
            with self.assertRaises(RuntimeError):
                asm_fn(bad_v_parts, bad_out_v, expected_width=w, expected_height=h, expected_total_frames=362 + 306 + 255)
            self.assertFalse(bad_out_v.exists())

            # Negative fail-fast: wrong audio sample count in Clip 2 -> aborts cleanly without writing output
            bad_a_parts = copy.deepcopy(parts_10[:3])
            bad_a_parts[1]["audio_path"] = str(_get_a(100000))
            bad_out_a = self.tmp_root / f"t6_{name}_bad_a.mp4"
            with self.assertRaises(RuntimeError):
                asm_fn(bad_a_parts, bad_out_a, expected_width=w, expected_height=h, expected_total_frames=362 + 306 + 255)
            self.assertFalse(bad_out_a.exists())


if __name__ == "__main__":
    unittest.main()
