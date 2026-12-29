"""
Dedicated Verification Suite for FS-047 Part 3 of 3
(Authentic Official `Plachtaa/seed-vc` v2.0 Speech Mode Across All 3 Colab Episode Notebooks,
Zero Legacy Seed-VC v1.0 / `f0_condition=True`, Idempotent Compatibility Patcher & Preflight,
Stage 2->3 Real-FFmpeg Duration & Stereo Alignment, End-to-End 4-Stage Voice Swap Loopback
for Both `seed_vc_v2_official` and `rvc_v2`, Stage 3 Room-Acoustics Parity & v2 Cache-Key
Invalidation, Truthful `relay_meta.json` Provenance, and `platodoom/films_colab.py` Staging).

Covers every verification group T1..T7 in `architecture-and-dag.md` §7 and FS-047 Part 3 scope
(`ERR-01`, `ERR-02`, `ERR-04` [Stage 3 acoustics parity], `ERR-06` [fail-fast preflight & truthful
telemetry], `R-01..R-03`, `R-06`, `FM-01`, `FM-06`).
"""

from __future__ import annotations

import ast
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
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
    summarize_episode_voice_swap_staging,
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
        "secrets": secrets,
        "struct": struct,
        "sys": sys,
        "time": time,
        "shutil": shutil,
        "subprocess": subprocess,
        "urllib": __import__("urllib.request"),
        "http": __import__("http.client"),
        "Path": Path,
        "COMFY_DIR": "/content/ComfyUI",
    }
    if nb_name == "batch":
        c1_tree = ast.parse(_cell_src(nb, 1), filename="batch:cell1")
        c1_cls = [
            n
            for n in c1_tree.body
            if isinstance(n, ast.ClassDef) and n.name in {"StructuralJobError", "JobAbortedByFenceOrCancel"}
        ]
        exec(compile(ast.Module(body=c1_cls, type_ignores=[]), "batch:cell1", "exec"), ns)
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell{cell_idx}", "exec"), ns)
    return ns


def _extract_c5_fs047_ns(nb_name: str, *, extra_globals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    funcs = {
        "format_clip_index_token",
        "is_dialogue_track_locked",
        "relay_meta_checkpoint_path",
        "load_relay_meta",
        "save_relay_meta",
        "record_clip_relay_meta",
        "_raise_voice_swap_error",
        "resolve_clip_voice_mode_nb",
        "resolve_room_acoustics_nb",
        "_evaluate_voice_ref_hygiene_nb",
        "resolve_clip_voice_swap_spec",
        "compute_voice_swap_spec_hash",
        "verify_and_stage_voice_swap_assets",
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
    }
    assigns = {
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
    sample_rate: int = 32000,
    channels: int = 2,
    amplitude: float = 0.25,
    freq_hz: float = 440.0,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wav_tmp = path.with_suffix(".tmp.wav")
    _write_pcm_wav(
        wav_tmp,
        sample_rate=sample_rate,
        channels=channels,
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


def _make_synthetic_seed_vc_v2_repo(root: Path, *, f0_cfm: bool = False, f0_ar: bool = False, include_markers: bool = True) -> Path:
    if root.exists():
        shutil.rmtree(root)
    (root / "configs" / "v2").mkdir(parents=True)
    (root / "modules" / "v2").mkdir(parents=True)
    (root / "modules" / "bigvgan").mkdir(parents=True)
    (root / "modules" / "astral_quantization").mkdir(parents=True)

    (root / "configs" / "v2" / "vc_wrapper.yaml").write_text(
        "\n".join([
            "_target_: modules.v2.vc_wrapper.VoiceConversionWrapper",
            "sr: 22050",
            "hop_size: 256",
            "num_mels: 80",
            "cfm_length_regulator:",
            f"  f0_condition: {'true' if f0_cfm else 'false'}",
            "ar_length_regulator:",
            f"  f0_condition: {'true' if f0_ar else 'false'}",
            "vocoder:",
            "  pretrained_model_name_or_path: nvidia/bigvgan_v2_22khz_80band_256x",
            "content_extractor_narrow:",
            "  ssl_model_name: facebook/hubert-large-ll60k",
            "  tokenizer_name: openai/whisper-small",
            "content_extractor_wide:",
            "  ssl_model_name: facebook/hubert-large-ll60k",
            "  tokenizer_name: openai/whisper-small",
            "",
        ]),
        encoding="utf-8",
    )

    markers_block = (
        'DEFAULT_CFM_CHECKPOINT = "v2/cfm_small.pth"\n'
        'DEFAULT_AR_CHECKPOINT = "v2/ar_base.pth"\n'
        'ASTRAL_REPO = "Plachta/ASTRAL-quantization"\n'
        'CAMPPLUS_REPO = "funasr/campplus"\n'
        if include_markers
        else "# non-v2 stub\n"
    )
    (root / "modules" / "v2" / "vc_wrapper.py").write_text(
        "from pydub import AudioSegment\n"
        "import numpy as np\n"
        "import torch\n"
        + markers_block
        + "\n"
        "class FakeWrapper:\n"
        "    sr = 22050\n"
        "    def load_checkpoints(self, cfm_checkpoint_path, ar_checkpoint_path, narrow_p, wide_p, style_p):\n"
        '        a = torch.load(cfm_checkpoint_path, map_location="cpu")\n'
        '        b = torch.load(ar_checkpoint_path, map_location="cpu")\n'
        '        c = torch.load(narrow_p, map_location="cpu")\n'
        '        d = torch.load(wide_p, map_location="cpu")\n'
        '        e = torch.load(style_p, map_location="cpu")\n'
        "        return a, b, c, d, e\n"
        "    def convert_voice_with_streaming(self, stream_output=False, convert_style=True):\n"
        "        chunkar_out_mel_len = 10\n"
        "        device = 'cpu'\n"
        "        _kw = dict(ylens=torch.LongTensor([chunkar_out_mel_len]).to(device))\n"
        "        vc_mel = None\n"
        "        if False:\n"
        "            vc_wave = self.vocoder(vc_mel).squeeze()[None]\n"
        "        mp3_bytes = None\n"
        "        full_audio = np.zeros(2205, dtype=np.float32)\n"
        "        if convert_style:\n"
        "            if stream_output and mp3_bytes is not None:\n"
        "                yield mp3_bytes, full_audio\n"
        "        else:\n"
        "            if stream_output and mp3_bytes is not None:\n"
        "                yield mp3_bytes, full_audio\n",
        encoding="utf-8",
    )

    (root / "modules" / "bigvgan" / "bigvgan.py").write_text(
        "from typing import Dict, Optional\n"
        "def _from_pretrained(\n"
        "    cls,\n"
        "    *,\n"
        "    proxies: Optional[Dict],\n"
        "    resume_download: bool,\n"
        "    model_file: str = 'bigvgan_generator.pt',\n"
        "    map_location: str = 'cpu',\n"
        "):\n"
        "    p = hf_hub_download(\n"
        "        repo_id='nvidia/bigvgan_v2_22khz_80band_256x',\n"
        "        proxies=proxies,\n"
        "        resume_download=resume_download,\n"
        "    )\n"
        "    checkpoint_dict = torch.load(model_file, map_location=map_location)\n"
        "    return p, checkpoint_dict\n",
        encoding="utf-8",
    )

    (root / "modules" / "commons.py").write_text(
        'def load_ckpt(path):\n    return torch.load(path, map_location="cpu")\n',
        encoding="utf-8",
    )
    (root / "modules" / "astral_quantization" / "default_model.py").write_text(
        "def load_q(path):\n    return torch.load(path, map_location='cpu')\n",
        encoding="utf-8",
    )
    (root / "hf_utils.py").write_text(
        "from huggingface_hub import hf_hub_download\n"
        "def load_custom_model_from_hf(repo_id, model_filename='pytorch_model.bin', config_filename=None):\n"
        "    return hf_hub_download(repo_id=repo_id, filename=model_filename, cache_dir='./checkpoints')\n",
        encoding="utf-8",
    )
    return root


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
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH.")
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs047_p3_"))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    def _assert_err_code(self, nb_name: str, exc: BaseException, expected_code: str) -> None:
        if nb_name == "batch":
            self.assertEqual(getattr(exc, "code", None), expected_code)
        else:
            self.assertIn(expected_code, str(exc))

    # ------------------------------------------------------------------
    # T1. Zero Legacy v1.0, Authentic Seed-VC v2.0 Wiring & Hygiene (All 3 Notebooks)
    # ------------------------------------------------------------------
    def test_t1_zero_v1_tokens_authentic_v2_wiring_and_non_destructive_pip_all_3_notebooks(self) -> None:
        self.assertEqual(list(REPO_ROOT.rglob("*custom_nodes*")), [])

        forbidden_v1 = (
            "billwuhao/ComfyUI_Seed-VC",
            "ComfyUI_Seed-VC",
            "DiT_seed_v2_uvit_whisper_",
            "SeedVCRun",
            "rmvpe.pt",
            "bigvgan_v2_44khz_128band_512x",
        )
        f0_true_re = re.compile(r"""(?:\bf0_condition\s*=\s*True\b|["']f0_condition["']\s*:\s*True\b)""")

        required_v2_tokens = (
            "https://github.com/Plachtaa/seed-vc.git",
            "configs/v2/vc_wrapper.yaml",
            "v2/cfm_small.pth",
            "v2/ar_base.pth",
            "bsq32/bsq32_light.pth",
            "bsq2048/bsq2048_light.pth",
            "campplus_cn_common.bin",
            "nvidia/bigvgan_v2_22khz_80band_256x",
            "facebook/hubert-large-ll60k",
            "f0_condition=False",
            "SEED_VC_V2_DEFAULT_CONVERT_STYLE = True",
            "intelligebility_cfg_rate",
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
            wm_src = _cell_src(nb, wm_cell)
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

                for tok in forbidden_v1:
                    self.assertNotIn(tok, raw, f"Legacy v1.0 token {tok!r} found in {nb_name}")
                self.assertIsNone(f0_true_re.search(raw), f"Forbidden f0_condition=True found in {nb_name}")
                self.assertEqual(re.findall(r"amix", raw, flags=re.IGNORECASE), [])
                self.assertNotIn("resampler=soxr", raw)

                for tok in required_v2_tokens:
                    self.assertIn(tok, raw, f"Missing authentic Seed-VC v2.0 token {tok!r} in {nb_name}")

                # Cell 2 non-destructive 5-package pip constraints & zero raw seed-vc requirements.txt install
                c2 = _cell_src(nb, 2)
                self.assertNotIn("or 0.0", c2)
                self.assertIn("Pillow", c2)
                self.assertIn("[precision-ready]", c2)
                self.assertIn('("torch", "torchaudio", "torchvision", "transformers", "numpy")', c2)
                self.assertIn("SEED_VC_V2_MINIMAL_PIP_PACKAGES", c2)
                self.assertIn("for _pack_dir in (TTS_AUDIO_SUITE_DIR, WAS_SUITE_DIR):", c2)
                self.assertNotIn("SEED_VC_V2_DIR, WAS_SUITE_DIR", c2)
                self.assertNotIn("seed-vc/requirements.txt", c2)

                # Cell 4: 29 core, 7 voice-swap, 3 hard-lock, --cache-none, verify_seed_vc_v2=True
                c4 = _cell_src(nb, 4)
                self.assertIn("--cache-none", c4)
                self.assertIn("verify_seed_vc_v2=True", c4)
                # Scoped /free isolation in C4 & C5 outside offload_minimax_vram_for_voice_swap
                for ci in (4, 5):
                    src = _cell_src(nb, ci)
                    lines = src.splitlines()
                    scrub = list(lines)
                    for node in ast.parse(src).body:
                        if isinstance(node, ast.FunctionDef) and node.name == "offload_minimax_vram_for_voice_swap":
                            for k in range(node.lineno - 1, node.end_lineno):
                                scrub[k] = ""
                    scrubbed = "\n".join(scrub)
                    for tok in ("/free", "free_memory", "unload_models"):
                        self.assertNotIn(tok, scrubbed, f"Forbidden token {tok!r} in {nb_name} C{ci}")

    # ------------------------------------------------------------------
    # T2. Idempotent `patch_seed_vc_v2_compat` & Fail-Fast Preflights (C2 & C4)
    # ------------------------------------------------------------------
    def test_t2_idempotent_patch_seed_vc_v2_compat_and_preflight_fail_fast(self) -> None:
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
                        "patch_seed_vc_v2_compat",
                    },
                    assign_names={"MIN_COMFYUI_VERSION", "SEED_VC_V2_REPO", "SEED_VC_V2_DIR"},
                )

                # 1. Patch realistic synthetic upstream Plachtaa/seed-vc tree
                repo_dir = _make_synthetic_seed_vc_v2_repo(self.tmp_root / f"t2_patch_{nb_name}")
                r1 = c2_ns["patch_seed_vc_v2_compat"](str(repo_dir))
                self.assertFalse(r1["already_patched"])
                self.assertEqual(
                    set(r1["patched"]),
                    {
                        "modules/v2/vc_wrapper.py",
                        "modules/bigvgan/bigvgan.py",
                        "modules/commons.py",
                        "modules/astral_quantization/default_model.py",
                        "hf_utils.py",
                    },
                )
                # Strict idempotency on 2nd pass
                r2 = c2_ns["patch_seed_vc_v2_compat"](str(repo_dir))
                self.assertTrue(r2["already_patched"])
                self.assertEqual(r2["patched"], [])

                # Verify all 5 patches took effect cleanly & syntactically valid
                vc_src = (repo_dir / "modules" / "v2" / "vc_wrapper.py").read_text(encoding="utf-8")
                ast.parse(vc_src)
                self.assertEqual(vc_src.count("weights_only=False"), 5)
                self.assertIn("ylens=chunkar_out_mel_len", vc_src)
                self.assertIn("self.vocoder(vc_mel.float()).squeeze()[None]", vc_src)
                self.assertEqual(vc_src.count("elif not stream_output and full_audio is not None:"), 2)
                self.assertIn("AudioSegment = None", vc_src)

                bv_src = (repo_dir / "modules" / "bigvgan" / "bigvgan.py").read_text(encoding="utf-8")
                ast.parse(bv_src)
                self.assertIn("proxies: Optional[Dict] = None,", bv_src)
                self.assertIn("resume_download: bool = False,", bv_src)
                self.assertNotIn("proxies=proxies", bv_src)
                self.assertNotIn("resume_download=resume_download", bv_src)
                self.assertIn("weights_only=False", bv_src)

                # Execute patched vc_wrapper.py WITHOUT pydub -> stream_output=False yields (None, (22050, array))!
                prev_pydub = sys.modules.get("pydub", ...)
                prev_torch = sys.modules.get("torch", ...)
                sys.modules["pydub"] = None  # type: ignore[assignment]
                sys.modules["torch"] = type(sys)("torch")
                try:
                    spec = importlib.util.spec_from_file_location(f"vc_wrap_test_{nb_name}", repo_dir / "modules" / "v2" / "vc_wrapper.py")
                    assert spec and spec.loader
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    self.assertIsNone(mod.AudioSegment)
                    w = mod.FakeWrapper()
                    out_cs = list(w.convert_voice_with_streaming(stream_output=False, convert_style=True))
                    self.assertEqual(len(out_cs), 1)
                    self.assertIsNone(out_cs[0][0])
                    self.assertEqual(out_cs[0][1][0], 22050)
                    self.assertEqual(len(out_cs[0][1][1]), 2205)
                finally:
                    if prev_pydub is ...:
                        sys.modules.pop("pydub", None)
                    else:
                        sys.modules["pydub"] = prev_pydub
                    if prev_torch is ...:
                        sys.modules.pop("torch", None)
                    else:
                        sys.modules["torch"] = prev_torch

                # Execute patched hf_utils.py -> resolves local SEED_VC_V2_WEIGHTS_DIR with ZERO network/hf_hub call!
                local_w_dir = self.tmp_root / f"t2_weights_{nb_name}"
                local_ckpt = local_w_dir / "Plachta__Seed-VC" / "v2" / "cfm_small.pth"
                local_ckpt.parent.mkdir(parents=True, exist_ok=True)
                local_ckpt.write_bytes(b"v2-cfm-bytes")
                prev_env_w = os.environ.get("SEED_VC_V2_WEIGHTS_DIR")
                prev_hf = sys.modules.get("huggingface_hub", ...)
                fake_hf = type(sys)("huggingface_hub")
                fake_hf.hf_hub_download = lambda **kw: (_ for _ in ()).throw(AssertionError("Should not hit network"))
                sys.modules["huggingface_hub"] = fake_hf
                os.environ["SEED_VC_V2_WEIGHTS_DIR"] = str(local_w_dir)
                try:
                    hspec = importlib.util.spec_from_file_location(f"hf_utils_test_{nb_name}", repo_dir / "hf_utils.py")
                    assert hspec and hspec.loader
                    hmod = importlib.util.module_from_spec(hspec)
                    hspec.loader.exec_module(hmod)
                    resolved_local = hmod.load_custom_model_from_hf("Plachta/Seed-VC", "v2/cfm_small.pth")
                    self.assertEqual(Path(resolved_local), local_ckpt)
                finally:
                    if prev_env_w is None:
                        os.environ.pop("SEED_VC_V2_WEIGHTS_DIR", None)
                    else:
                        os.environ["SEED_VC_V2_WEIGHTS_DIR"] = prev_env_w
                    if prev_hf is ...:
                        sys.modules.pop("huggingface_hub", None)
                    else:
                        sys.modules["huggingface_hub"] = prev_hf

                # 2. Preflight negative cases (C2 + C4)
                verify_repo = c2_ns["verify_seed_vc_v2_repo_on_disk"]
                ok_repo = verify_repo(str(repo_dir))
                self.assertTrue(ok_repo["ok"])
                self.assertFalse(ok_repo["config_f0_condition"])

                # Missing repo -> SEED_VC_V2_MISSING_REPO
                with self.assertRaises(RuntimeError) as ctx_miss:
                    verify_repo(str(self.tmp_root / f"does_not_exist_{nb_name}"))
                self.assertIn("SEED_VC_V2_MISSING_REPO", str(ctx_miss.exception))

                # Tampered YAML (f0_condition: true) -> SEED_VC_V2_INVALID_CONFIG
                bad_yaml_dir = _make_synthetic_seed_vc_v2_repo(self.tmp_root / f"t2_bad_yaml_{nb_name}", f0_cfm=True)
                with self.assertRaises(RuntimeError) as ctx_cfg:
                    verify_repo(str(bad_yaml_dir))
                self.assertIn("SEED_VC_V2_INVALID_CONFIG", str(ctx_cfg.exception))

                # Non-v2 wrapper (missing v2 markers) -> SEED_VC_V2_INVALID_REPO
                bad_mark_dir = _make_synthetic_seed_vc_v2_repo(self.tmp_root / f"t2_bad_mark_{nb_name}", include_markers=False)
                with self.assertRaises(RuntimeError) as ctx_mk:
                    verify_repo(str(bad_mark_dir))
                self.assertIn("SEED_VC_V2_INVALID_REPO", str(ctx_mk.exception))

                # Cell 4 runtime preflight with verify_seed_vc_v2=True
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
                self.assertEqual(len(c4_ns["REQUIRED_VOICE_SWAP_NODES"]), 7)
                c4_rt = c4_ns["verify_seed_vc_v2_runtime_preflight"](str(repo_dir), check_imports=False)
                self.assertTrue(c4_rt["ok"])
                self.assertFalse(c4_rt["config_f0_condition"])
                with self.assertRaises(RuntimeError) as ctx_c4_bad:
                    c4_ns["verify_seed_vc_v2_runtime_preflight"](str(bad_yaml_dir), check_imports=False)
                self.assertIn("SEED_VC_V2_INVALID_CONFIG", str(ctx_c4_bad.exception))

    # ------------------------------------------------------------------
    # T3. Authentic Seed-VC v2.0 Weight Manifest & Isolated Subprocess Runner
    # ------------------------------------------------------------------
    def test_t3_seed_vc_v2_weight_manifest_no_double_nesting_and_runner_guards(self) -> None:
        fix = self.tmp_root / "t3_fix"
        src_vocal = _synth_flac(fix / "src_vocal.flac", duration_sec=1.0, sample_rate=32000)
        ref_wav = _write_pcm_wav(fix / "ref.wav", sample_rate=32000, channels=1, num_samples=32000)

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs047_ns(nb_name)
                expected_err = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError

                # Verify exact 17-entry weight manifest (zero whisper model.safetensors, zero v1.0 files)
                weights_tbl = ns["SEED_VC_V2_REQUIRED_WEIGHTS"]
                self.assertEqual(len(weights_tbl), 17)
                all_remote = [fn for _, fn, _ in weights_tbl]
                self.assertIn("v2/cfm_small.pth", all_remote)
                self.assertIn("v2/ar_base.pth", all_remote)
                self.assertIn("bsq32/bsq32_light.pth", all_remote)
                self.assertIn("bsq2048/bsq2048_light.pth", all_remote)
                self.assertIn("campplus_cn_common.bin", all_remote)
                self.assertNotIn("model.safetensors", all_remote)

                comfy_dir = fix / f"comfy_{nb_name}"
                dl_calls: List[Tuple[str, str, str]] = []

                def _fake_hf_dl(*, repo_id, filename, local_dir, token=None):
                    _ = token
                    dl_calls.append((repo_id, filename, local_dir))
                    dst = Path(local_dir) / filename
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(f"weights:{repo_id}:{filename}".encode("utf-8"))
                    return str(dst)

                w_res = ns["ensure_seed_vc_v2_weights_downloaded"](str(comfy_dir), download_fn=_fake_hf_dl)
                self.assertEqual(w_res["total"], 17)
                self.assertEqual(len(w_res["downloaded"]), 17)
                self.assertEqual(len(w_res["cached"]), 0)
                self.assertEqual(w_res["checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
                # Verify nested files landed at exact path with ZERO v2/v2/ or bsq32/bsq32/ double nesting!
                self.assertTrue(Path(w_res["paths"]["cfm_checkpoint"]).is_file())
                self.assertTrue(Path(w_res["paths"]["bsq32_checkpoint"]).is_file())
                self.assertNotIn("v2/v2/", w_res["paths"]["cfm_checkpoint"])
                self.assertNotIn("bsq32/bsq32/", w_res["paths"]["bsq32_checkpoint"])
                self.assertTrue(w_res["paths"]["cfm_checkpoint"].endswith("Plachta__Seed-VC/v2/cfm_small.pth"))
                self.assertTrue(w_res["paths"]["bsq32_checkpoint"].endswith("Plachta__ASTRAL-quantization/bsq32/bsq32_light.pth"))

                # Second call hits cache 100%
                w_res2 = ns["ensure_seed_vc_v2_weights_downloaded"](str(comfy_dir), download_fn=_fake_hf_dl)
                self.assertEqual(len(w_res2["downloaded"]), 0)
                self.assertEqual(len(w_res2["cached"]), 17)

                # Missing weight -> fail fast SEED_VC_V2_WEIGHT_MISSING
                Path(w_res["paths"]["cfm_checkpoint"]).unlink()
                with self.assertRaises(expected_err) as ctx_w:
                    ns["ensure_seed_vc_v2_weights_downloaded"](
                        str(comfy_dir),
                        download_fn=lambda **kw: None,  # leaves file missing
                    )
                self._assert_err_code(nb_name, ctx_w.exception, "SEED_VC_V2_WEIGHT_MISSING")

                # Restore cfm_checkpoint for runner checks
                Path(w_res["paths"]["cfm_checkpoint"]).write_bytes(b"restored-cfm")

                # Runner guard 1: f0_condition=True forbidden!
                with self.assertRaises(expected_err) as ctx_f0:
                    ns["run_seed_vc_v2_conversion"](
                        source_vocal_path=src_vocal,
                        target_ref_path=ref_wav,
                        output_wav_path=fix / f"out_bad_{nb_name}.wav",
                        weights_info=w_res,
                        seed_vc_v2_dir=str(fix / "dummy_repo"),
                        work_dir=fix / f"work_{nb_name}",
                        f0_condition=True,
                    )
                self._assert_err_code(nb_name, ctx_f0.exception, "SEED_VC_V2_SINGING_MODE_FORBIDDEN")

                # Runner guard 2: real isolated subprocess execution against stubbed local Plachtaa/seed-vc runtime
                stub_repo = _make_synthetic_seed_vc_v2_repo(fix / f"stub_subproc_{nb_name}")
                # Create lightweight stub packages inside stub_repo so isolated subprocess executes without GPU/torch
                (stub_repo / "omegaconf.py").write_text(
                    "import types, yaml\n"
                    "class _Node(types.SimpleNamespace):\n"
                    "    pass\n"
                    "def _wrap(d):\n"
                    "    if isinstance(d, dict):\n"
                    "        return _Node(**{k: _wrap(v) for k, v in d.items()})\n"
                    "    return d\n"
                    "class OmegaConf:\n"
                    "    @staticmethod\n"
                    "    def load(p):\n"
                    "        return _wrap(yaml.safe_load(open(p)))\n",
                    encoding="utf-8",
                )
                (stub_repo / "torch.py").write_text(
                    "float16 = 'fp16'\nfloat32 = 'fp32'\n"
                    "class device:\n"
                    "    def __init__(self, t): self.type = t\n"
                    "class cuda:\n"
                    "    @staticmethod\n"
                    "    def is_available(): return False\n"
                    "    @staticmethod\n"
                    "    def empty_cache(): pass\n",
                    encoding="utf-8",
                )
                (stub_repo / "soundfile.py").write_text(
                    "import struct, numpy as np\n"
                    "def write(path, arr, sr, subtype='FLOAT'):\n"
                    "    arr = np.clip(np.asarray(arr, dtype=np.float32), -1.0, 1.0)\n"
                    "    pcm = (arr * 32767.0).astype('<i2').tobytes()\n"
                    "    hdr = struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+len(pcm), b'WAVE', b'fmt ', 16, 1, 1, int(sr), int(sr)*2, 2, 16, b'data', len(pcm))\n"
                    "    open(path, 'wb').write(hdr + pcm)\n",
                    encoding="utf-8",
                )
                (stub_repo / "hydra" / "__init__.py").parent.mkdir(parents=True, exist_ok=True)
                (stub_repo / "hydra" / "__init__.py").write_text("", encoding="utf-8")
                (stub_repo / "hydra" / "utils.py").write_text(
                    "import numpy as np\n"
                    "class _StubVC:\n"
                    "    sr = 22050\n"
                    "    def load_checkpoints(self, *, cfm_checkpoint_path, ar_checkpoint_path):\n"
                    "        assert cfm_checkpoint_path.endswith('v2/cfm_small.pth')\n"
                    "        assert ar_checkpoint_path.endswith('v2/ar_base.pth')\n"
                    "    def to(self, device): return self\n"
                    "    def eval(self): return self\n"
                    "    def setup_ar_caches(self, **kw): pass\n"
                    "    def convert_voice_with_streaming(self, **kw):\n"
                    "        assert 'intelligebility_cfg_rate' in kw\n"
                    "        assert kw['stream_output'] is False\n"
                    "        assert kw['convert_style'] is True\n"
                    "        t = np.linspace(0, 1.0, 22050, endpoint=False, dtype=np.float32)\n"
                    "        yield None, (22050, 0.25 * np.sin(2.0 * np.pi * 330.0 * t).astype(np.float32))\n"
                    "def instantiate(cfg):\n"
                    "    assert cfg.vocoder.pretrained_model_name_or_path.endswith('bigvgan_v2_22khz_80band_256x')\n"
                    "    return _StubVC()\n",
                    encoding="utf-8",
                )
                out_sub_wav = fix / f"subproc_out_{nb_name}.wav"
                work_sub = fix / f"work_sub_{nb_name}"
                sub_res = ns["run_seed_vc_v2_conversion"](
                    source_vocal_path=src_vocal,
                    target_ref_path=ref_wav,
                    output_wav_path=out_sub_wav,
                    weights_info=w_res,
                    seed_vc_v2_dir=str(stub_repo),
                    work_dir=work_sub,
                    f0_condition=False,
                    convert_style=True,
                )
                self.assertTrue(out_sub_wav.is_file() and out_sub_wav.stat().st_size > 1000)
                self.assertEqual(sub_res["engine"], "seed_vc_v2_official")
                self.assertEqual(sub_res["checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
                self.assertFalse(sub_res["f0_condition"])
                self.assertTrue(sub_res["convert_style"])
                self.assertEqual(sub_res["sample_rate"], 22050)
                # Ephemeral runner script & cfg json cleaned up cleanly
                self.assertEqual(list(work_sub.glob(".seed_vc_v2_*")), [])

    # ------------------------------------------------------------------
    # T4. Stage 2 -> Stage 3 Real-FFmpeg Duration Parity & Stereo Alignment
    # ------------------------------------------------------------------
    def test_t4_stage2_to_3_real_ffmpeg_duration_parity_and_stereo_alignment(self) -> None:
        fix = self.tmp_root / "t4_fix"
        src_2s = _synth_flac(fix / "src_2s_32k_stereo.flac", duration_sec=2.0, sample_rate=32000, channels=2)
        conv_216s = _write_pcm_wav(fix / "conv_216s_22k_mono.wav", sample_rate=22050, channels=1, num_samples=int(round(2.16 * 22050)))
        conv_185s = _write_pcm_wav(fix / "conv_185s_22k_mono.wav", sample_rate=22050, channels=1, num_samples=int(round(1.85 * 22050)))
        conv_200s = _write_pcm_wav(fix / "conv_200s_22k_mono.wav", sample_rate=22050, channels=1, num_samples=int(round(2.00 * 22050)))
        conv_collapse = _write_pcm_wav(fix / "conv_080s_collapse.wav", sample_rate=22050, channels=1, num_samples=int(round(0.80 * 22050)))
        conv_runaway = _write_pcm_wav(fix / "conv_380s_runaway.wav", sample_rate=22050, channels=1, num_samples=int(round(3.80 * 22050)))

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs047_ns(nb_name)
                expected_err = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError
                align_fn = ns["align_converted_vocal_to_source_stem"]

                # (a) Longer drift (2.16s vs 2.00s) -> time-scaled to exact 2.000s 32 kHz stereo
                r_long = align_fn(conv_216s, src_2s, fix / f"aligned_long_{nb_name}.flac", target_sample_rate=32000)
                self.assertTrue(r_long["time_scaled"])
                self.assertAlmostEqual(r_long["aligned_duration_sec"], 2.0, delta=0.005)
                self.assertEqual(r_long["sample_rate"], 32000)
                self.assertEqual(r_long["channels"], 2)

                # (b) Shorter drift (1.85s vs 2.00s) -> time-scaled to exact 2.000s 32 kHz stereo
                r_short = align_fn(conv_185s, src_2s, fix / f"aligned_short_{nb_name}.flac", target_sample_rate=32000)
                self.assertTrue(r_short["time_scaled"])
                self.assertAlmostEqual(r_short["aligned_duration_sec"], 2.0, delta=0.005)
                self.assertEqual(r_short["sample_rate"], 32000)
                self.assertEqual(r_short["channels"], 2)

                # (c) Exact duration (2.00s vs 2.00s) -> stereo upsample only (no atempo needed)
                r_eq = align_fn(conv_200s, src_2s, fix / f"aligned_eq_{nb_name}.flac", target_sample_rate=32000)
                self.assertFalse(r_eq["time_scaled"])
                self.assertAlmostEqual(r_eq["aligned_duration_sec"], 2.0, delta=0.005)
                self.assertEqual(r_eq["channels"], 2)

                # (d) Extreme collapse (0.80s) & runaway (3.80s) -> fail fast SEED_VC_V2_DURATION_DIVERGENCE
                for bad_wav in (conv_collapse, conv_runaway):
                    with self.assertRaises(expected_err) as ctx_div:
                        align_fn(bad_wav, src_2s, fix / f"aligned_bad_{nb_name}.flac")
                    self._assert_err_code(nb_name, ctx_div.exception, "SEED_VC_V2_DURATION_DIVERGENCE")

    # ------------------------------------------------------------------
    # T5. End-to-End 4-Stage Voice Swap Loopback (Both `seed_vc_v2_official` & `rvc_v2`)
    # ------------------------------------------------------------------
    def test_t5_end_to_end_4stage_voice_swap_loopback_both_seed_vc_v2_and_rvc_v2(self) -> None:
        fix = self.tmp_root / "t5_fix"
        mp4_src = _synth_av_mp4(fix / "clip_src.mp4", duration_sec=2.0, amplitude=0.25)
        vocal_aud = _synth_flac(fix / "vocal_aud.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.20, freq_hz=320.0)
        res_foley = _synth_flac(fix / "res_foley.flac", duration_sec=2.0, sample_rate=32000, amplitude=0.03, freq_hz=120.0)
        mixed_hot = _synth_flac(fix / "mixed_hot.flac", duration_sec=2.0, sample_rate=48000, amplitude=0.98, freq_hz=440.0)
        ref_wav = _write_pcm_wav(fix / "trump_master_ref.wav", sample_rate=32000, channels=1, num_samples=int(5.44 * 32000))

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs047_ns(nb_name)
                expected_err = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError
                comfy_dir = fix / f"comfy_{nb_name}"
                (comfy_dir / "input").mkdir(parents=True, exist_ok=True)
                (comfy_dir / "output").mkdir(parents=True, exist_ok=True)

                events: List[str] = []
                submitted_graphs: List[dict] = []
                prompt_counter = {"n": 0}
                history_map: Dict[str, dict] = {}

                class _ComfyStub(BaseHTTPRequestHandler):
                    def log_message(self, fmt, *args):
                        pass

                    def do_POST(self):
                        length = int(self.headers.get("Content-Length") or 0)
                        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                        if self.path == "/free":
                            events.append("POST /free")
                            self.send_response(200)
                            self.end_headers()
                            self.wfile.write(b"{}")
                            return
                        if self.path == "/prompt":
                            prompt_counter["n"] += 1
                            pid = f"p_{prompt_counter['n']}"
                            g = body["prompt"]
                            submitted_graphs.append(g)
                            classes = {n["class_type"] for n in g.values()}
                            if "VocalRemovalNode" in classes:
                                events.append("STAGE1_ROFORMER")
                                vf = comfy_dir / "output" / f"{pid}_v.flac"
                                rf = comfy_dir / "output" / f"{pid}_r.flac"
                                shutil.copy2(vocal_aud, vf)
                                shutil.copy2(res_foley, rf)
                                history_map[pid] = {
                                    "status": {"status_str": "success"},
                                    "outputs": {
                                        "3": {"audio": [{"filename": vf.name, "subfolder": "", "type": "output"}]},
                                        "4": {"audio": [{"filename": rf.name, "subfolder": "", "type": "output"}]},
                                    },
                                }
                            elif "UnifiedVoiceChangerNode" in classes:
                                events.append("STAGE2_4_RVC_V2_CONVERT_GLUE_MERGE")
                                mf = comfy_dir / "output" / f"{pid}_rvc_mix.flac"
                                shutil.copy2(mixed_hot, mf)
                                history_map[pid] = {
                                    "status": {"status_str": "success"},
                                    "outputs": {"9": {"audio": [{"filename": mf.name, "subfolder": "", "type": "output"}]}},
                                }
                            else:
                                events.append("STAGE3_4_REVERB_MERGE")
                                mf = comfy_dir / "output" / f"{pid}_s34_mix.flac"
                                shutil.copy2(mixed_hot, mf)
                                history_map[pid] = {
                                    "status": {"status_str": "success"},
                                    "outputs": {"9": {"audio": [{"filename": mf.name, "subfolder": "", "type": "output"}]}},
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

                srv = ThreadingHTTPServer(("127.0.0.1", 0), _ComfyStub)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    url = f"http://127.0.0.1:{srv.server_address[1]}"

                    # A. Zero-Shot Default Path (`seed_vc_v2_official`)
                    staged_zero_shot = {
                        "voice_id": "trump",
                        "master_ref_local_path": str(ref_wav),
                        "rvc_model_filename": None,
                        "convert_style": True,
                        "pitch_shift_semitones": None,
                        "room_acoustics_resolved": dict(ns["ROOM_ACOUSTICS_PRESET_SPECS"]["outdoor"]),
                        "voice_ref_duration_sec": 5.44,
                        "voice_ref_cleanup_applied": False,
                        "voice_ref_origin": "designed_voxcpm2",
                        "voice_ref_advisories": [{"code": "VOICE_REF_SHORT_DURATION", "severity": "warning"}],
                    }

                    def _mock_runner(**kw):
                        self.assertFalse(kw["f0_condition"])
                        self.assertTrue(kw["convert_style"])
                        self.assertEqual(kw["diffusion_steps"], 30)
                        events.append("STAGE2_SEED_VC_V2_OFFICIAL")
                        out_w = Path(kw["output_wav_path"])
                        # Slightly shifted 2.10s mono 22.05 kHz to prove align_converted_vocal_to_source_stem runs!
                        _write_pcm_wav(out_w, sample_rate=22050, channels=1, num_samples=int(round(2.10 * 22050)), amplitude=0.25)
                        return {
                            "output_wav_path": str(out_w),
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
                            "pitch_shift_semitones": None,
                            "sample_rate": 22050,
                            "stage2_elapsed_sec": 1.4,
                            "peak_vram_gb": 3.12,
                        }

                    out_zs = fix / f"out_zs_{nb_name}.flac"
                    res_zs = ns["execute_post_render_voice_swap_clip"](
                        source_media_path=mp4_src,
                        target_audio_path=out_zs,
                        voice_swap_staged=staged_zero_shot,
                        video_duration_sec=2.0,
                        target_sample_rate=48000,
                        expected_samples=96000,
                        output_prefix=f"t5_zs_{nb_name}",
                        comfy_url=url,
                        comfy_dir=str(comfy_dir),
                        work_dir=fix / f"work_zs_{nb_name}",
                        ensure_seed_vc_weights_fn=lambda d: {"downloaded": [], "cached": ["ok"], "total": 17, "paths": {}},
                        seed_vc_v2_runner_fn=_mock_runner,
                    )
                    self.assertEqual(
                        events,
                        ["POST /free", "STAGE1_ROFORMER", "STAGE2_SEED_VC_V2_OFFICIAL", "STAGE3_4_REVERB_MERGE"],
                    )
                    # Stage 3-4 graph uses WASAudioReverb(tail=0.0, outdoor mix=0.05) + AudioMerge(add)
                    s34_g = submitted_graphs[-1]
                    self.assertEqual(s34_g["6"]["class_type"], "WASAudioReverb")
                    self.assertEqual(s34_g["6"]["inputs"]["tail"], 0.0)
                    self.assertAlmostEqual(s34_g["6"]["inputs"]["mix"], 0.05)
                    self.assertEqual(s34_g["7"]["class_type"], "AudioMerge")
                    self.assertEqual(s34_g["7"]["inputs"]["merge_method"], "add")
                    self.assertEqual(res_zs["voice_swap_engine"], "seed_vc_v2_official")
                    self.assertEqual(res_zs["voice_swap_checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
                    self.assertFalse(res_zs["f0_condition"])
                    self.assertTrue(res_zs["convert_style"])
                    self.assertTrue(res_zs["time_scaled"])
                    self.assertEqual(res_zs["room_acoustics_preset"], "outdoor")
                    self.assertEqual(res_zs["voice_ref_duration_sec"], 5.44)
                    self.assertFalse(res_zs["voice_ref_cleanup_applied"])
                    self.assertEqual(res_zs["perceptual_verification_status"], "pending_live_operator_audit")
                    self.assertLessEqual(res_zs["true_peak_dbfs"], -1.0)
                    self.assertLessEqual(res_zs["av_delta_sec"], 0.10)

                    # B. Trained RVC v2 Path (`rvc_v2`)
                    events.clear()
                    staged_rvc = {
                        "voice_id": "trump_rvc",
                        "master_ref_local_path": str(ref_wav),
                        "rvc_model_filename": "trump_rvc_v2.pth",
                        "pitch_shift_semitones": -1.0,
                        "room_acoustics_resolved": dict(ns["ROOM_ACOUSTICS_PRESET_SPECS"]["subtle_room"]),
                    }
                    out_rvc = fix / f"out_rvc_{nb_name}.flac"
                    res_rvc = ns["execute_post_render_voice_swap_clip"](
                        source_media_path=mp4_src,
                        target_audio_path=out_rvc,
                        voice_swap_staged=staged_rvc,
                        video_duration_sec=2.0,
                        target_sample_rate=48000,
                        expected_samples=96000,
                        output_prefix=f"t5_rvc_{nb_name}",
                        comfy_url=url,
                        comfy_dir=str(comfy_dir),
                        work_dir=fix / f"work_rvc_{nb_name}",
                    )
                    self.assertEqual(
                        events,
                        ["POST /free", "STAGE1_ROFORMER", "STAGE2_4_RVC_V2_CONVERT_GLUE_MERGE"],
                    )
                    self.assertEqual(res_rvc["voice_swap_engine"], "rvc_v2")
                    self.assertEqual(res_rvc["voice_swap_checkpoints"], ["trump_rvc_v2.pth"])
                    self.assertFalse(res_rvc["f0_condition"])
                    self.assertIsNone(res_rvc["convert_style"])
                    self.assertEqual(res_rvc["perceptual_verification_status"], "pending_live_operator_audit")

                    # build_voice_swap_stage2_to_4_graph rejects None rvc_model_filename
                    with self.assertRaises(expected_err) as ctx_nr:
                        ns["build_voice_swap_stage2_to_4_graph"](
                            isolated_vocal_name="v.flac",
                            residual_foley_name="r.flac",
                            output_prefix="no_rvc",
                            rvc_model_filename=None,
                        )
                    self._assert_err_code(nb_name, ctx_nr.exception, "MISSING_RVC_MODEL_FILENAME")
                finally:
                    srv.shutdown()
                    srv.server_close()

    # ------------------------------------------------------------------
    # T6. Stage 3 Room-Acoustics Parity (ERR-04) & v2 Cache-Key Invalidation
    # ------------------------------------------------------------------
    def test_t6_stage3_room_acoustics_parity_and_v2_cache_key_invalidation(self) -> None:
        fix = self.tmp_root / "t6_fix"
        short_ref_wav = _write_pcm_wav(fix / "trump_544s.wav", sample_rate=16000, channels=1, num_samples=int(5.44 * 16000))

        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs047_ns(nb_name)
                expected_err = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError

                # ERR-04 regression: compiled prompt says "sterile backrooms corridor", situation says "outdoor flower field"
                clip_err04 = {
                    "clip_index": 1,
                    "room_acoustics_preset": "auto",
                    "situation": "<Subject 1> runs through a bright flower field under a blue sky.",
                    "prompt": "summary:\nA sterile backrooms corridor with overhead fluorescent panels and hallway walls.",
                }
                ra = ns["resolve_room_acoustics_nb"](clip_err04)
                self.assertEqual(ra["resolved_preset"], "outdoor")
                self.assertAlmostEqual(ra["wet_mix"], 0.05)
                self.assertAlmostEqual(ra["decay_sec"], 0.18)

                # Explicit singing-mode f0_condition=True in voice_swap spec fails fast
                with self.assertRaises(expected_err) as ctx_f0:
                    ns["resolve_clip_voice_swap_spec"](
                        {
                            "clip_index": 1,
                            "voice_mode": "voice_swap",
                            "voice_swap": {
                                "voice_id": "trump",
                                "master_ref_gcs_path": "refs/voices/trump/master_ref.wav",
                                "f0_condition": True,
                            },
                        }
                    )
                self._assert_err_code(nb_name, ctx_f0.exception, "SEED_VC_V2_SINGING_MODE_FORBIDDEN")

                # Legacy FS-046 v1.0 hash vs FS-047 v2.0 hash MUST differ -> automatic stale checkpoint invalidation!
                vs_spec = ns["resolve_clip_voice_swap_spec"](
                    {
                        "clip_index": 1,
                        "voice_mode": "voice_swap",
                        "room_acoustics_preset": "outdoor",
                        "voice_swap": {"voice_id": "trump", "master_ref_gcs_path": "refs/voices/trump/master_ref.wav"},
                    }
                )
                legacy_v1_payload = {
                    "voice_mode": "voice_swap",
                    "voice_id": vs_spec["voice_id"],
                    "master_ref_gcs_path": vs_spec["master_ref_gcs_path"],
                    "master_generation": "1",
                    "master_size": 1000,
                    "rvc_model_gcs_path": "",
                    "rvc_generation": "",
                    "rvc_size": 0,
                    "pitch_shift_semitones": None,
                    "room_acoustics_resolved": vs_spec["room_acoustics_resolved"],
                }
                legacy_hash = hashlib.sha256(
                    json.dumps(legacy_v1_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest()
                v2_hash = ns["compute_voice_swap_spec_hash"](vs_spec, master_generation="1", master_size=1000)
                self.assertNotEqual(v2_hash, legacy_hash)

                # Reference hygiene hydration during verify_and_stage_voice_swap_assets (non-blocking Part 1 parity)
                gcs = _MockGCSClient()
                gcs.put_bytes("refs/voices/trump/master_ref.wav", short_ref_wav.read_bytes())
                gcs.put_json(
                    "refs/voices/trump/voice_meta.json",
                    {
                        "voice_id": "trump",
                        "duration_sec": 5.44,
                        "cleanup_applied": False,
                        "origin": "designed_voxcpm2",
                    },
                )
                staged = ns["verify_and_stage_voice_swap_assets"](
                    gcs,
                    vs_spec,
                    comfy_input_dir=fix / f"in_{nb_name}",
                    comfy_models_dir=fix / f"models_{nb_name}",
                    cache_root=fix / f"cache_{nb_name}",
                    ep_id="ep_err04",
                    clip_token="01",
                )
                self.assertAlmostEqual(staged["voice_ref_duration_sec"], 5.44, places=2)
                self.assertFalse(staged["voice_ref_cleanup_applied"])
                self.assertEqual(staged["voice_ref_origin"], "designed_voxcpm2")
                adv_codes = {a["code"] for a in staged["voice_ref_advisories"]}
                self.assertEqual(
                    adv_codes,
                    {"VOICE_REF_SHORT_DURATION", "VOICE_REF_NOT_CLEANED", "VOICE_REF_SYNTHETIC_ORIGIN"},
                )

    # ------------------------------------------------------------------
    # T7. Truthful `relay_meta.json` Telemetry & `platodoom/films_colab.py` Preflight
    # ------------------------------------------------------------------
    def test_t7_truthful_relay_meta_telemetry_and_films_colab_staging_preflight(self) -> None:
        fix = self.tmp_root / "t7_fix"

        # 1. Truthful relay_meta.json persistence & backwards compatibility across all 3 notebooks
        for nb_name in NOTEBOOK_PATHS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs047_ns(nb_name)
                gcs = _MockGCSClient()
                ep_dir = fix / f"ep_{nb_name}"
                ep_prefix = f"channels/red-blue-surrealism/episodes/ep_{nb_name}"
                meta = {"schema_version": "1.0", "clips": {}}

                # Legacy invocation (no telemetry kwargs) still works identically
                legacy_rec = ns["record_clip_relay_meta"](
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
                    voice_mode="native",
                )
                self.assertNotIn("voice_swap_engine", legacy_rec)

                # Truthful Voice-Swap v2.0 telemetry invocation
                vs_telem = {
                    "engine": "seed_vc_v2_official",
                    "voice_swap_engine": "seed_vc_v2_official",
                    "backend_repo": "https://github.com/Plachtaa/seed-vc.git",
                    "voice_swap_checkpoints": ["v2/cfm_small.pth", "v2/ar_base.pth"],
                    "supporting_checkpoints": ["bsq32/bsq32_light.pth", "bsq2048/bsq2048_light.pth", "campplus_cn_common.bin"],
                    "f0_condition": False,
                    "convert_style": True,
                    "room_acoustics_preset": "outdoor",
                    "room_acoustics_resolved": dict(ns["ROOM_ACOUSTICS_PRESET_SPECS"]["outdoor"]),
                    "reverb_inputs": {"room": "room", "mix": 0.05, "decay": 0.18, "tail": 0.0},
                    "voice_ref_duration_sec": 5.44,
                    "voice_ref_cleanup_applied": False,
                    "voice_ref_origin": "designed_voxcpm2",
                    "voice_ref_advisories": [{"code": "VOICE_REF_SHORT_DURATION", "severity": "warning"}],
                    "elapsed_sec": 6.4,
                    "stage2_elapsed_sec": 3.2,
                    "peak_vram_gb": 3.1,
                    "true_peak_dbfs": -1.25,
                    "av_delta_sec": 0.002,
                    "vocal_rms_dbfs": -19.5,
                    "duration_ratio": 1.03,
                    "time_scaled": True,
                    "perceptual_verification_status": "pending_live_operator_audit",
                }
                rec_vs = ns["record_clip_relay_meta"](
                    meta,
                    clip_index=2,
                    segment_kind="single",
                    relay_role="unchained",
                    dialogue_track_hash=None,
                    audio_sample_rate=32000,
                    episode_dir=ep_dir,
                    ep_gcs_prefix=ep_prefix,
                    gcs_client=gcs,
                    draft=False,
                    voice_mode="voice_swap",
                    voice_swap_hash="c" * 64,
                    voice_swap_telemetry=vs_telem,
                )
                self.assertEqual(rec_vs["voice_swap_engine"], "seed_vc_v2_official")
                self.assertEqual(rec_vs["voice_swap_checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
                self.assertFalse(rec_vs["f0_condition"])
                self.assertTrue(rec_vs["convert_style"])
                self.assertEqual(rec_vs["room_acoustics_preset"], "outdoor")
                self.assertEqual(rec_vs["voice_ref_duration_sec"], 5.44)
                self.assertFalse(rec_vs["voice_ref_cleanup_applied"])
                self.assertEqual(rec_vs["perceptual_verification_status"], "pending_live_operator_audit")
                self.assertEqual(rec_vs["voice_swap_metrics"]["peak_vram_gb"], 3.1)

                # Confirm persisted JSON in GCS matches
                stored_meta, _ = gcs.get_json(f"{ep_prefix}/relay/relay_meta.json")
                self.assertEqual(stored_meta["clips"]["02"]["voice_swap_engine"], "seed_vc_v2_official")
                self.assertEqual(stored_meta["clips"]["02"]["perceptual_verification_status"], "pending_live_operator_audit")

        # 2. platodoom/films_colab.py template guard accepts all 3 tracked notebooks and rejects tampered v1.0 templates
        for prof_id in ("turbo_8step", "base_20step"):
            nb_d, _, _, _ = build_configured_episode_notebook_dict(
                channel_id="knightcore",
                episode_id="ep_t7_ok",
                gcs_bucket="test-fs047-bucket",
                render_profile=prof_id,
                repo_dir=REPO_ROOT,
            )
            self.assertIsInstance(nb_d, dict)
        nb_b, _, _ = build_configured_batch_notebook_dict(
            queue_kind="episodes",
            gcs_bucket="test-fs047-bucket",
            worker_id="w_t7",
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

        # 3. summarize_episode_voice_swap_staging & stage_episode_colab_notebook preflight
        manifest_ok = {
            "channel_id": "knightcore",
            "episode_id": "ep_t7_stage",
            "ref_image_max_edge_px": 1536,
            "video_spec": {"width": 768, "height": 1344, "aspect_ratio": "9:16", "fps": 24, "num_frames": 124},
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "seed": 101,
                    "voice_mode": "voice_swap",
                    "dialogue_mode": "dialogue_allowed",
                    "situation": "<Subject 1> stands in an outdoor flower field and says \"Look at this sky!\"",
                    "room_acoustics_preset": "auto",
                    "prompt": "summary:\nA sterile backrooms corridor.\ndetailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Look at this sky!</d>",
                    "voice_swap": {
                        "voice_id": "trump",
                        "master_ref_gcs_path": "refs/voices/trump/master_ref.wav",
                        "voice_ref_advisories": [{"code": "VOICE_REF_SHORT_DURATION", "severity": "warning"}],
                    },
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                },
                {
                    "clip_index": 2,
                    "num_frames": 124,
                    "seed": 202,
                    "voice_mode": "voice_swap",
                    "dialogue_mode": "dialogue_allowed",
                    "situation": "<Subject 1> says: \"Move out now!\"",
                    "room_acoustics_preset": "dry",
                    "prompt": "detailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Move out now!</d>",
                    "voice_swap": {
                        "voice_id": "hero_rvc",
                        "master_ref_gcs_path": "refs/voices/hero_rvc/master_ref.wav",
                        "rvc_model_gcs_path": "refs/voices/hero_rvc/hero_v2.pth",
                    },
                    "references": [{"kind": "person", "object_path": "refs/people/hero.png", "frame_role": "reference"}],
                },
            ],
        }
        summary = summarize_episode_voice_swap_staging(manifest_ok)
        self.assertEqual(summary["voice_modes_summary"]["voice_swap"], 2)
        self.assertEqual(summary["stage2_voice_swap_backends"][0]["engine"], "seed_vc_v2_official")
        self.assertEqual(summary["stage2_voice_swap_backends"][0]["checkpoints"], ["v2/cfm_small.pth", "v2/ar_base.pth"])
        self.assertFalse(summary["stage2_voice_swap_backends"][0]["f0_condition"])
        self.assertTrue(summary["stage2_voice_swap_backends"][0]["convert_style"])
        self.assertEqual(summary["stage2_voice_swap_backends"][1]["engine"], "rvc_v2")
        self.assertEqual(summary["stage2_voice_swap_backends"][1]["checkpoints"], ["hero_v2.pth"])
        self.assertIsNone(summary["stage2_voice_swap_backends"][1]["convert_style"])
        # Clip 1 acoustics fallback MUST ignore "corridor" in compiled prompt and resolve "outdoor" from situation!
        self.assertEqual(summary["room_acoustics_summary"][0]["resolved_preset"], "outdoor")
        self.assertEqual(summary["room_acoustics_summary"][1]["resolved_preset"], "dry")
        self.assertEqual(len(summary["voice_ref_advisories"]), 1)
        self.assertTrue(summary["perceptual_verification_required"])
        self.assertEqual(summary["perceptual_verification_status"], "pending_live_operator_audit")

        # Stage via stage_episode_colab_notebook(publish_first=False)
        gcs = _MockGCSClient("test-fs047-bucket")
        gcs.put_bytes("refs/people/hero.png", b"\x89PNG\r\n\x1a\n" + b"0" * 128)
        ref_bytes = _write_pcm_wav(fix / "stage_ref.wav", sample_rate=32000, num_samples=32000).read_bytes()
        gcs.put_bytes("refs/voices/trump/master_ref.wav", ref_bytes)
        gcs.put_bytes("refs/voices/hero_rvc/master_ref.wav", ref_bytes)
        gcs.put_bytes("refs/voices/hero_rvc/hero_v2.pth", b"rvc-model-bytes")
        gcs.put_json("channels/knightcore/episodes/ep_t7_stage/episode.json", manifest_ok)

        plato_home = fix / "plato_home"
        store = ChannelGCSStore(gcs, env={"PLATODOOM_HOME": str(plato_home)})
        staged = stage_episode_colab_notebook(
            store,
            "knightcore",
            episode_id="ep_t7_stage",
            render_profile="base_20step",
            publish_first=False,
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env={"PLATODOOM_HOME": str(plato_home)},
        )
        self.assertTrue(staged["ok"])
        self.assertEqual(staged["stage2_voice_swap_backends"][0]["engine"], "seed_vc_v2_official")
        self.assertEqual(staged["room_acoustics_summary"][0]["resolved_preset"], "outdoor")
        self.assertTrue(staged["perceptual_verification_required"])
        self.assertEqual(staged["perceptual_verification_status"], "pending_live_operator_audit")

        # Empty-dialogue voice_swap manifest MUST fail fast with VOICE_SWAP_EMPTY_DIALOGUE
        manifest_empty_dlg = copy.deepcopy(manifest_ok)
        manifest_empty_dlg["episode_id"] = "ep_t7_empty_dlg"
        manifest_empty_dlg["clips"] = [copy.deepcopy(manifest_ok["clips"][0])]
        manifest_empty_dlg["clips"][0]["situation"] = "<Subject 1> runs at the camera on his hind legs."
        manifest_empty_dlg["clips"][0]["prompt"] = "summary:\n<Subject 1> runs silently across the field."
        gcs.put_json("channels/knightcore/episodes/ep_t7_empty_dlg/episode.json", manifest_empty_dlg)
        with self.assertRaises(FilmsValidationError) as ctx_empty:
            stage_episode_colab_notebook(
                store,
                "knightcore",
                episode_id="ep_t7_empty_dlg",
                render_profile="base_20step",
                publish_first=False,
                sync_to_drive=False,
                repo_dir=REPO_ROOT,
                env={"PLATODOOM_HOME": str(plato_home)},
            )
        self.assertEqual(ctx_empty.exception.code, "VOICE_SWAP_EMPTY_DIALOGUE")


if __name__ == "__main__":
    unittest.main()
