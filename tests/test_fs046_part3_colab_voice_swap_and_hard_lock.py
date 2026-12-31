"""
Verification Suite for FS-046 Part 3 (Aligned to FS-050 §3.4 Pure Native MiniMax-H3 Audio):
All 3 Colab Episode Notebooks — Fail-Fast ComfyUI >= v0.49.1 & 29 Core Nodes Preflight,
L4 <= 1536 px Reference Cap, 20-Step Stock Base Parity, Per-Clip Realism LoRA Router,
Retired Voice-Swap / Hard-Audio-Lock Fail-Fast & Zero Remnants, Batch Cross-Channel
Isolation, and `platodoom/films_colab.py` Pure-Native Staging Alignment.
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

from platodoom.channels import ChannelGCSStore
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.films_colab import (
    _align_manifest_for_target_profile,
    _queue_requires_realism_preload,
    _queue_requires_turbo_preload,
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


def _extract_c1_pure_ns(nb_name: str) -> Dict[str, Any]:
    src = _cell_src(_load_nb(nb_name), 1)
    head = src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]
    filtered = [
        ln
        for ln in head.splitlines()
        if not ln.startswith(("import psutil", "import torch", "import numpy", "from PIL "))
    ]
    ns: Dict[str, Any] = {"__name__": f"__fs046_c1_{nb_name}__"}
    exec(compile("\n".join(filtered), f"{nb_name}:cell1_pure", "exec"), ns)
    return ns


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
        c1_ns = _extract_c1_pure_ns("batch")
        ns["StructuralJobError"] = c1_ns["StructuralJobError"]
        ns["JobAbortedByFenceOrCancel"] = c1_ns["JobAbortedByFenceOrCancel"]
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell{cell_idx}", "exec"), ns)
    return ns


def _extract_c5_native_ns(nb_name: str, *, extra_globals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    c1_ns = _extract_c1_pure_ns(nb_name)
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
        "relay_meta_checkpoint_path",
        "load_relay_meta",
        "save_relay_meta",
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
        "resolve_ref_image_max_edge_px",
        single_fn,
        relay_fn,
    }
    assigns = {
        "MAX_VISUAL_REFS_PER_CLIP",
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
        "REF_IMAGE_MAX_EDGE_PX",
    }
    merged_extra = {
        "assert_pure_native_video_audio_nb": c1_ns["assert_pure_native_video_audio_nb"],
        "is_talking_clip_nb": c1_ns["is_talking_clip_nb"],
        "resolve_clip_realism_lora_active_nb": c1_ns["resolve_clip_realism_lora_active_nb"],
    }
    if extra_globals:
        merged_extra.update(extra_globals)
    return _extract_defs_from_cell(nb_name, 5, func_names=funcs, assign_names=assigns, extra_globals=merged_extra)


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
    # V1. Startup Preflight & ComfyUI >= 0.49.1 + Exact 29 Core Nodes (EC-12)
    # ------------------------------------------------------------------
    def test_v1_preflight_comfyui_version_and_core_nodes_ec12(self) -> None:
        def _make_fake_comfy_tree(root: Path, version_str: str, *, omit_pack: Optional[str] = None) -> Path:
            if root.exists():
                shutil.rmtree(root)
            comfy_root = root / "ComfyUI"
            (comfy_root / "comfy_extras").mkdir(parents=True)
            (comfy_root / "custom_nodes" / "ComfyUI-Minimax-H3-Continuation").mkdir(parents=True)
            (comfy_root / "comfyui_version.py").write_text(f'__version__ = "{version_str}"\n', encoding="utf-8")
            files = {
                "nodes_minimax_h3": comfy_root / "comfy_extras" / "nodes_minimax_h3.py",
                "nodes_audio": comfy_root / "comfy_extras" / "nodes_audio.py",
                "continuation": comfy_root / "custom_nodes" / "ComfyUI-Minimax-H3-Continuation" / "continuation_nodes.py",
            }
            for k, p in files.items():
                if k != omit_pack:
                    p.write_text("# stub\n", encoding="utf-8")
            return comfy_root

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                c2_ns = _extract_defs_from_cell(
                    nb_name,
                    2,
                    func_names={
                        "parse_comfyui_semver",
                        "_detect_installed_comfyui_version",
                        "verify_comfyui_and_node_packs_preflight",
                    },
                    assign_names={"MIN_COMFYUI_VERSION"},
                )
                parse_ver = c2_ns["parse_comfyui_semver"]
                verify_disk = c2_ns["verify_comfyui_and_node_packs_preflight"]
                self.assertEqual(c2_ns["MIN_COMFYUI_VERSION"], (0, 49, 1))
                self.assertEqual(parse_ver("0.49.1"), (0, 49, 1))
                self.assertEqual(parse_ver("v0.50.2-rc1"), (0, 50, 2))
                with self.assertRaises(ValueError):
                    parse_ver("not-a-version")

                for bad_v in ("0.48.0", "0.49.0"):
                    tree_bad = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_{bad_v}", bad_v)
                    with self.assertRaises(RuntimeError) as ctx:
                        verify_disk(str(tree_bad))
                    self.assertIn("COMFYUI_VERSION_TOO_OLD", str(ctx.exception))

                for good_v in ("0.49.1", "0.50.2"):
                    tree_ok = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_{good_v}", good_v)
                    res = verify_disk(str(tree_ok))
                    self.assertEqual(res["comfyui_version"], good_v)
                    self.assertLessEqual(res["elapsed_sec"], 5.0)
                    # Pure-native FS-050: strictly core stock ComfyUI + Continuation pack (zero TTS-Audio-Suite/was/seed-vc)
                    self.assertEqual(len(res["verified_packs"]), 3)

                for miss_key in ("nodes_minimax_h3", "continuation"):
                    tree_miss = _make_fake_comfy_tree(self.tmp_root / f"c2_{nb_name}_miss_{miss_key}", "0.49.1", omit_pack=miss_key)
                    with self.assertRaises(RuntimeError) as ctx_m:
                        verify_disk(str(tree_miss))
                    self.assertIn("COMFYUI_MISSING_NODE_PACK", str(ctx_m.exception))

                nb = _load_nb(nb_name)
                c2_src = _cell_src(nb, 2)
                c3_src = _cell_src(nb, 3)
                self.assertIn("PREFLIGHT_PACKS_STATUS = verify_comfyui_and_node_packs_preflight(", c2_src)
                self.assertIn("verify_comfyui_and_node_packs_preflight(COMFY_DIR)", c3_src)
                self.assertLess(c3_src.index("verify_comfyui_and_node_packs_preflight"), c3_src.index("hf_hub_download"))

                # Cell 4 live HTTP preflight against loopback server: strictly 29 core official nodes
                c4_ns = _extract_defs_from_cell(
                    nb_name,
                    4,
                    func_names={"parse_comfyui_semver", "verify_comfyui_server_preflight"},
                    assign_names={"MIN_COMFYUI_VERSION", "REQUIRED_EPISODE_NODES"},
                )
                self.assertEqual(len(c4_ns["REQUIRED_EPISODE_NODES"]), 29)
                all_nodes = set(c4_ns["REQUIRED_EPISODE_NODES"])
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
                    self.assertLessEqual(ok_res["elapsed_sec"], 5.0)

                    state["version"] = "0.48.0"
                    with self.assertRaises(RuntimeError) as ctx_v:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("COMFYUI_VERSION_TOO_OLD", str(ctx_v.exception))
                    state["version"] = "0.49.1"

                    state["empty_200"] = {"MiniMaxH3ReferenceToVideo"}
                    with self.assertRaises(RuntimeError) as ctx_n:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("COMFYUI_MISSING_REQUIRED_NODES", str(ctx_n.exception))
                    self.assertIn("MiniMaxH3ReferenceToVideo", str(ctx_n.exception))
                    state["empty_200"] = set()

                    state["missing"] = {"LTXVAudioVAEDecode"}
                    with self.assertRaises(RuntimeError) as ctx_h:
                        c4_ns["verify_comfyui_server_preflight"](url)
                    self.assertIn("LTXVAudioVAEDecode", str(ctx_h.exception))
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
                ns = _extract_c5_native_ns(nb_name)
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

                d_4096 = out_dir / f"{nb_name}_4096.png"
                r1 = stage_fn(p_4096, d_4096, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r1["cropped"])
                self.assertTrue(r1["resized"])
                self.assertEqual(r1["reason"], "downscaled_max_edge_cap")
                self.assertEqual(r1["staged_size"], (1536, 1536))
                with Image.open(d_4096) as im:
                    self.assertEqual(im.size, (1536, 1536))

                d_3000 = out_dir / f"{nb_name}_3000.jpg"
                r2 = stage_fn(p_3000, d_3000, frame_role="reference", target_width=768, target_height=1344)
                self.assertTrue(r2["resized"])
                self.assertEqual(r2["staged_size"], (1536, 1024))

                d_1170 = out_dir / f"{nb_name}_1170.jpg"
                r3 = stage_fn(p_1170, d_1170, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r3["resized"])
                self.assertEqual(r3["reason"], "unpinned_reference")
                self.assertEqual(hashlib.sha256(d_1170.read_bytes()).hexdigest(), sha_1170)

                d_small = out_dir / f"{nb_name}_small.jpg"
                r4 = stage_fn(p_small, d_small, frame_role="reference", target_width=768, target_height=1344)
                self.assertFalse(r4["resized"])
                self.assertEqual(r4["staged_size"], (800, 600))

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

        for nb_name in ("engine", "batch"):
            dl_calls: List[tuple] = []
            ns = _extract_c5_native_ns(
                nb_name,
                extra_globals={"download_hf_weight": lambda *a, **k: dl_calls.append(a) or "/tmp/m.safetensors"},
            )
            relay_fn = ns["build_realism_relay_clip_graph" if nb_name == "engine" else "build_episode_relay_clip_graph"]

            clip_base20 = {
                "clip_index": 1,
                "prompt": talking_prompt,
                "ref_image_names": ["pic1.jpg"],
                "num_frames": 124,
                "seed": 12345,
                "voice_mode": "native",
                "dialogue_mode": "dialogue_allowed",
            }
            kwargs: Dict[str, Any] = dict(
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

            # Under realism_30step, talking clip MUST bypass node "17" and download 0 LoRA!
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

        # platodoom/films_colab.py pure-native profile alignment, stamping & staging
        manifest = {
            "channel_id": "knightcore",
            "episode_id": "ep_fs046_native",
            "voice_mode": "native",
            "ref_image_size": "max",
            "ref_image_max_edge_px": 1536,
            "video_spec": {"width": 768, "height": 1344, "aspect_ratio": "9:16", "fps": 24, "num_frames": 124},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "seed": 11111,
                    "voice_mode": "native",
                    "dialogue_mode": "dialogue_allowed",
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
        aligned = _align_manifest_for_target_profile(
            manifest,
            {"profile_id": "realism_30step", "workflow_mode": "final_30step_realism", "use_realism_lora": True, "steps": 30},
        )
        self.assertNotIn("r34l1sm", aligned["clips"][0]["prompt"].lower())
        self.assertIn("<d>[English] Keep moving forward.</d>", aligned["clips"][0]["prompt"])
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

        self.assertTrue(_queue_requires_turbo_preload("episodes", {"required_profiles": ["draft_turbo_8step"]}))
        self.assertTrue(_queue_requires_turbo_preload("episodes", {"required_profiles": ["turbo_8step"]}))
        self.assertFalse(_queue_requires_realism_preload("episodes", {"required_profiles": ["base_20step", "turbo_8step"]}))

        gcs = _MockGCSClient("test-fs046-bucket")
        gcs.put_bytes("refs/people/hero.png", b"\x89PNG\r\n\x1a\n" + b"0" * 128)
        ep_doc = copy.deepcopy(manifest)
        ep_doc["episode_id"] = "ep_stage_native"
        ep_doc["render_profile"] = prof_b20
        ep_doc["clips"][0]["prompt"] = aligned["clips"][0]["prompt"]
        gcs.put_json("channels/knightcore/episodes/ep_stage_native/episode.json", ep_doc)
        store = ChannelGCSStore(gcs, env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")})

        staged = stage_episode_colab_notebook(
            store,
            "knightcore",
            episode_id="ep_stage_native",
            render_profile="base_20step",
            publish_first=False,
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")},
        )
        self.assertTrue(staged["ok"])

        # Retired voice_swap episode fails fast at staging with RETIRED_VOICE_MODE
        ep_retired = copy.deepcopy(ep_doc)
        ep_retired["episode_id"] = "ep_stage_retired"
        ep_retired["clips"][0]["voice_mode"] = "voice_swap"
        gcs.put_json("channels/knightcore/episodes/ep_stage_retired/episode.json", ep_retired)
        with self.assertRaises((FilmsError, FilmsValidationError)) as ctx_ret:
            stage_episode_colab_notebook(
                store,
                "knightcore",
                episode_id="ep_stage_retired",
                render_profile="base_20step",
                publish_first=False,
                sync_to_drive=False,
                repo_dir=REPO_ROOT,
                env={"PLATODOOM_HOME": str(self.tmp_root / "plato_home")},
            )
        self.assertEqual(ctx_ret.exception.code, "RETIRED_VOICE_MODE")

    # ------------------------------------------------------------------
    # V4. Retired Voice-Swap & Hard-Audio-Lock Zero Remnants + Fail-Fast
    # ------------------------------------------------------------------
    def test_v4_retired_voice_swap_and_hard_lock_zero_remnants_and_fail_fast(self) -> None:
        forbidden = (
            "TTS-Audio-Suite",
            "was-node-suite",
            "MelBandRoFormer",
            "WASAudioReverb",
            "RVCEngineNode",
            "LoadRVCModelNode",
            "UnifiedVoiceChangerNode",
            "VocalRemovalNode",
            "VAEEncodeAudio",
            "ImageToMask",
            "SetLatentNoiseMask",
            "offload_minimax_vram_for_voice_swap",
            "precision_override",
            "legacy_timbre",
            "seed-vc",
            "Seed-VC",
        )
        for nb_name, path in NOTEBOOK_PATHS.items():
            with self.subTest(notebook=nb_name):
                raw = path.read_text(encoding="utf-8")
                for tok in forbidden:
                    self.assertNotIn(tok, raw, f"Retired token {tok!r} still present in {nb_name}")
                c4 = _cell_src(_load_nb(nb_name), 4)
                c5 = _cell_src(_load_nb(nb_name), 5)
                for free_tok in ("/free", "free_memory", "unload_models"):
                    self.assertNotIn(free_tok, c4)
                    self.assertNotIn(free_tok, c5)

                c1_ns = _extract_c1_pure_ns(nb_name)
                is_batch = nb_name == "batch"
                err_cls = c1_ns["StructuralJobError"] if is_batch else None
                exp_exc = c1_ns["StructuralJobError"] if is_batch else ValueError
                for bad in (
                    {"voice_mode": "voice_swap", "clips": []},
                    {"voice_mode": "precision_override", "clips": []},
                    {"clips": [{"clip_index": 1, "voice_swap": {"voice_id": "v1"}}]},
                    {"clips": [{"clip_index": 1, "prompt": "<Audio 1> speaks."}]},
                ):
                    with self.assertRaises(exp_exc) as ctx:
                        c1_ns["assert_pure_native_video_audio_nb"](bad, error_cls=err_cls)
                    if is_batch:
                        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
                    else:
                        self.assertIn("RETIRED_VOICE_MODE", str(ctx.exception))

    # ------------------------------------------------------------------
    # V5. Repo Hygiene, Batch Cross-Channel Isolation & Native Music Ducking
    # ------------------------------------------------------------------
    def test_v5_native_relay_checkpoint_batch_isolation_ducking_and_hygiene(self) -> None:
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

        batch_c5 = _cell_src(_load_nb("batch"), 5)
        self.assertIn('or job_doc.get("render_profile_id") or "turbo_8step"', batch_c5)
        self.assertNotIn("staged_rvc_files", batch_c5)
        self.assertIn("eff_ref_image_max_edge_px = resolve_ref_image_max_edge_px(episode_doc)", batch_c5)
        self.assertIn("assert_pure_native_video_audio_nb(episode_doc, error_cls=StructuralJobError)", batch_c5)

        for nb_name, cell_idx in (("engine", 6), ("batch", 5)):
            src = _cell_src(_load_nb(nb_name), cell_idx)
            self.assertIn("is_talking_clip_nb", src)


if __name__ == "__main__":
    unittest.main()
