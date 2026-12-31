"""
Verification Suite for FS-047 Part 3 (Aligned to FS-050 §3.4 Pure Native MiniMax-H3 Audio):
Zero Seed-VC v1.0 / v2.0 / RVC / RoFormer / WASAudioReverb Remnants Across All 3 Colab Episode
Notebooks, Clean Core ComfyUI Preflight, Pure-Native `relay_meta.json` Provenance,
`RETIRED_VOICE_MODE` Fail-Fast Enforcement, and `platodoom/films_colab.py` Template Guards.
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
import sys
import tempfile
import time
from typing import Any, Dict, Optional, Tuple
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import ChannelGCSStore
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.films_colab import (
    _assert_episode_notebook_has_no_legacy_seed_vc_v1,
    build_configured_batch_notebook_dict,
    build_configured_episode_notebook_dict,
    stage_episode_colab_notebook,
)

NOTEBOOK_PATHS: Dict[str, Path] = {
    "turbo8": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "engine": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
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
    ns: Dict[str, Any] = {"__name__": f"__fs047_c1_{nb_name}__"}
    exec(compile("\n".join(filtered), f"{nb_name}:cell1_pure", "exec"), ns)
    return ns


def _extract_c5_relay_meta_ns(nb_name: str) -> Dict[str, Any]:
    nb = _load_nb(nb_name)
    src = _cell_src(nb, 5)
    tree = ast.parse(src, filename=f"{nb_name}:cell5")
    wanted = {
        "format_clip_index_token",
        "relay_meta_checkpoint_path",
        "load_relay_meta",
        "save_relay_meta",
        "record_clip_relay_meta",
    }
    selected = [
        n
        for n in tree.body
        if (isinstance(n, ast.FunctionDef) and n.name in wanted)
        or (
            isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "RELAY_AUDIO_SAMPLE_RATE" for t in n.targets)
        )
    ]
    ns: Dict[str, Any] = {"os": os, "json": json, "time": time, "Path": Path}
    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell5_meta", "exec"), ns)
    return ns


class _MockGCSClient:
    def __init__(self, bucket: str = "test-fs047-bucket") -> None:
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
        return self.put_bytes(object_path, json.dumps(payload, indent=2).encode("utf-8"), **kwargs)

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


class TestFS047Part3ColabSeedVCV2AndTelemetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs047_p3_"))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # T1. Zero Seed-VC v1/v2, RVC, RoFormer, WASAudioReverb Remnants & Hygiene
    # ------------------------------------------------------------------
    def test_t1_zero_seed_vc_v1_v2_rvc_remnants_and_hygiene_all_3_notebooks(self) -> None:
        self.assertEqual(list(REPO_ROOT.rglob("*custom_nodes*")), [])

        forbidden_retired = (
            "billwuhao/ComfyUI_Seed-VC",
            "ComfyUI_Seed-VC",
            "Plachtaa/seed-vc",
            "DiT_seed_v2_uvit_whisper_",
            "SeedVCRun",
            "rmvpe.pt",
            "bigvgan_v2_44khz_128band_512x",
            "bigvgan_v2_22khz_80band_256x",
            "vc_wrapper.yaml",
            "cfm_small.pth",
            "ar_base.pth",
            "bsq32_light.pth",
            "campplus_cn_common.bin",
            "hubert-large-ll60k",
            "f0_condition",
            "intelligebility_cfg_rate",
            "TTS-Audio-Suite",
            "was-node-suite",
            "MelBandRoFormer",
            "WASAudioReverb",
            "RVCEngineNode",
            "LoadRVCModelNode",
            "offload_minimax_vram_for_voice_swap",
        )

        wm_hashes: Dict[str, str] = {}
        for nb_name, (path, exp_cells, wm_cell) in ALL_5_NOTEBOOKS.items():
            raw = path.read_text(encoding="utf-8")
            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), exp_cells, f"{nb_name} cell count drifted")
            for ci, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    self.assertEqual(cell.get("outputs"), [], f"{nb_name} C{ci} has non-empty outputs")
                    ast.parse("".join(cell.get("source") or []), filename=f"{nb_name}:C{ci}")
            wm_src = "".join(nb["cells"][wm_cell].get("source") or [])
            lines = wm_src.splitlines()
            for node in ast.parse(wm_src).body:
                if isinstance(node, ast.FunctionDef) and node.name == "_apply_platodoom_watermark_standalone":
                    fn_txt = "\n".join(lines[node.lineno - 1 : node.end_lineno])
                    wm_hashes[nb_name] = hashlib.sha256(fn_txt.encode("utf-8")).hexdigest()
                    break
        self.assertEqual(len(set(wm_hashes.values())), 1, f"Watermarker SHA-256 drifted: {wm_hashes}")

        for nb_name, path in NOTEBOOK_PATHS.items():
            with self.subTest(notebook=nb_name):
                raw = path.read_text(encoding="utf-8")
                nb = json.loads(raw)
                for tok in forbidden_retired:
                    self.assertNotIn(tok, raw, f"Retired legacy token {tok!r} found in {nb_name}")
                self.assertEqual(re.findall(r"amix", raw, flags=re.IGNORECASE), [])
                self.assertNotIn("resampler=soxr", raw)

                c2 = _cell_src(nb, 2)
                self.assertNotIn("or 0.0", c2)
                self.assertIn("Pillow", c2)
                self.assertIn("[precision-ready]", c2)

                c4 = _cell_src(nb, 4)
                c5 = _cell_src(nb, 5)
                self.assertIn("--cache-none", c4)
                for free_tok in ("/free", "free_memory", "unload_models"):
                    self.assertNotIn(free_tok, c4)
                    self.assertNotIn(free_tok, c5)

    # ------------------------------------------------------------------
    # T2. Pure-Native `relay_meta.json` Provenance & `RETIRED_VOICE_MODE` Guard
    # ------------------------------------------------------------------
    def test_t2_native_relay_meta_provenance_and_retired_payload_fail_fast(self) -> None:
        fix = self.tmp_root / "t2_fix"
        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_relay_meta_ns(nb_name)
                c1_ns = _extract_c1_pure_ns(nb_name)
                gcs = _MockGCSClient()
                ep_dir = fix / f"ep_{nb_name}"
                ep_prefix = f"channels/red-blue-surrealism/episodes/ep_{nb_name}"
                meta = {"schema_version": "1.0", "clips": {}}

                rec = ns["record_clip_relay_meta"](
                    meta,
                    clip_index=1,
                    segment_kind="single",
                    relay_role="unchained",
                    audio_sample_rate=32000,
                    episode_dir=ep_dir,
                    ep_gcs_prefix=ep_prefix,
                    gcs_client=gcs,
                    draft=False,
                )
                self.assertEqual(rec["voice_mode"], "native")
                self.assertNotIn("voice_swap_engine", rec)
                self.assertNotIn("voice_swap_checkpoints", rec)
                stored_meta, _ = gcs.get_json(f"{ep_prefix}/relay/relay_meta.json")
                self.assertEqual(stored_meta["clips"]["01"]["voice_mode"], "native")

                is_batch = nb_name == "batch"
                err_cls = c1_ns["StructuralJobError"] if is_batch else None
                exp_exc = c1_ns["StructuralJobError"] if is_batch else ValueError
                for retired_doc in (
                    {"voice_mode": "voice_swap", "clips": []},
                    {"voice_mode": "precision_override", "clips": []},
                    {"clips": [{"clip_index": 1, "voice_swap": {"voice_id": "trump"}}]},
                    {"clips": [{"clip_index": 1, "dialogue_track": {"mode": "voice_studio_locked"}}]},
                ):
                    with self.assertRaises(exp_exc) as ctx:
                        c1_ns["assert_pure_native_video_audio_nb"](retired_doc, error_cls=err_cls)
                    if is_batch:
                        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
                    else:
                        self.assertIn("RETIRED_VOICE_MODE", str(ctx.exception))

    # ------------------------------------------------------------------
    # T3. `platodoom/films_colab.py` Template Guard & Pure-Native Staging Preflight
    # ------------------------------------------------------------------
    def test_t3_films_colab_template_guard_and_pure_native_staging_preflight(self) -> None:
        fix = self.tmp_root / "t3_fix"

        for prof_id in ("turbo_8step", "base_20step", "realism_30step"):
            nb_d, _, _, _ = build_configured_episode_notebook_dict(
                channel_id="knightcore",
                episode_id="ep_t3_ok",
                gcs_bucket="test-fs047-bucket",
                render_profile=prof_id,
                repo_dir=REPO_ROOT,
            )
            self.assertIsInstance(nb_d, dict)
        nb_b, _, _ = build_configured_batch_notebook_dict(
            queue_kind="episodes",
            gcs_bucket="test-fs047-bucket",
            worker_id="w_t3",
            repo_dir=REPO_ROOT,
        )
        self.assertIsInstance(nb_b, dict)

        for bad_snippet in (
            'SEED_VC = "https://github.com/billwuhao/ComfyUI_Seed-VC.git"',
            'ckpt = "DiT_seed_v2_uvit_whisper_small.pth"',
            'node = {"class_type": "SeedVCRun"}',
            'cfg = {"f0_condition": True}',
        ):
            with self.assertRaises(FilmsError) as ctx_v1:
                _assert_episode_notebook_has_no_legacy_seed_vc_v1(
                    {"cells": [{"cell_type": "code", "source": [bad_snippet]}]},
                    "bad_template.ipynb",
                )
            self.assertEqual(ctx_v1.exception.code, "LEGACY_SEED_VC_V1_DETECTED")

        manifest_ok = {
            "channel_id": "knightcore",
            "episode_id": "ep_t3_native_stage",
            "voice_mode": "native",
            "ref_image_max_edge_px": 1536,
            "video_spec": {"width": 768, "height": 1344, "aspect_ratio": "9:16", "fps": 24, "num_frames": 124},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "seed": 101,
                    "voice_mode": "native",
                    "dialogue_mode": "dialogue_allowed",
                    "prompt": "summary:\n<Subject 1> speaks.\ndetailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Look at this sky!</d>",
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                },
                {
                    "clip_index": 2,
                    "num_frames": 124,
                    "seed": 202,
                    "voice_mode": "native",
                    "dialogue_mode": "non_verbal_only",
                    "prompt": "summary:\n<Subject 1> walks quietly.",
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                },
            ],
        }

        gcs = _MockGCSClient("test-fs047-bucket")
        gcs.put_bytes("refs/people/hero.png", b"\x89PNG\r\n\x1a\n" + b"0" * 128)
        gcs.put_json("channels/knightcore/episodes/ep_t3_native_stage/episode.json", manifest_ok)

        plato_home = fix / "plato_home"
        store = ChannelGCSStore(gcs, env={"PLATODOOM_HOME": str(plato_home)})
        staged = stage_episode_colab_notebook(
            store,
            "knightcore",
            episode_id="ep_t3_native_stage",
            render_profile="base_20step",
            publish_first=False,
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env={"PLATODOOM_HOME": str(plato_home)},
        )
        self.assertTrue(staged["ok"])

        manifest_retired = copy.deepcopy(manifest_ok)
        manifest_retired["episode_id"] = "ep_t3_retired_vs"
        manifest_retired["clips"][0]["voice_mode"] = "voice_swap"
        gcs.put_json("channels/knightcore/episodes/ep_t3_retired_vs/episode.json", manifest_retired)
        with self.assertRaises(FilmsValidationError) as ctx_ret:
            stage_episode_colab_notebook(
                store,
                "knightcore",
                episode_id="ep_t3_retired_vs",
                render_profile="base_20step",
                publish_first=False,
                sync_to_drive=False,
                repo_dir=REPO_ROOT,
                env={"PLATODOOM_HOME": str(plato_home)},
            )
        self.assertEqual(ctx_ret.exception.code, "RETIRED_VOICE_MODE")


if __name__ == "__main__":
    unittest.main()
