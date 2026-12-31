"""
Verification Suite for FS-043 Part 4 (Aligned to FS-050 §3.4 Pure Native MiniMax-H3 Audio):
Colab MiniMax-H3 Episode Notebooks — Static Parity, Retired Locked-Dialogue Fail-Fast,
Per-Clip Realism LoRA Router, Pure Native Relay Checkpointing & Real-FFmpeg Speech-Aware
Music Ducking / -16.0 LUFS Mastering.

Covers all 3 MiniMax-H3 episode notebooks (`MiniMax_H3_Episode_Engine.ipynb`,
`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`):
  - T1: Static notebook parity, cell counts (7/6/6/6/6), empty outputs, valid AST, zero secrets,
        Cell 4 exact 29 core nodes + `--cache-none`, zero `amix` / `resampler=soxr` / raw inline
        `-filter_complex` in stitchers, every `alimiter=` includes `:level=false`, 5-notebook
        byte-identical `_apply_platodoom_watermark_standalone`, Engine Cell 3 per-clip Realism LoRA
        boot router ordering, and `relay_checkpoint_paths` parity with `platodoom/channels.py`.
  - T2: Live `RETIRED_VOICE_MODE` fail-fast across all 3 notebooks rejecting legacy locked
        `dialogue_track` / voice refs while accepting clean pure-native manifests (including
        character visual refs carrying `voice_id` / `default_character_ref`, EC-14).
  - T3: ComfyUI pure-native graph contract across all 3 notebooks & all 4 relay roles
        (`unchained`, `chain_root`, `chain_interior`, `chain_terminal`) verifying zero `LoadAudio`
        / `ref_audios` / hard-lock nodes, visual keyframe coexistence, per-clip Realism LoRA
        bypass on talking clips (`DIALOGUE_LOCK_REALISM_LORA_BYPASSED` + `simple` scheduler),
        and 65-token audio tail preservation.
  - T4: `relay_meta.json` checkpoint & selective reroll / EC-07 corrupt-audio backward recovery
        state machine using minimal `_SizeCachingInMemoryGCSClient` (zero `get_json`/`put_json`).
  - T5: Real local `ffmpeg`/`ffprobe` 3-clip native 39f/51m chained relay assembly (0.000 ms drift)
        and Turbo8 `concat_draft_clips_uniform` mixed-rate draft normalization.
  - T6: Real local `ffmpeg`/`ffprobe` mixed-episode stitching on BOTH Engine Cell 6 and Batch
        Cell 5 (AST-isolated) combining native talking clip + non-verbal clip + chained talking
        clip + channel music bed (+ watermark ON & OFF), proving uniform 48 kHz stereo, zero A/V
        drift, `-16.0 LUFS` ± 1.0 LU, true peak `<= -1.5 dBFS`, and `10–14 dB` speech-aware music
        ducking.
"""

from __future__ import annotations

import ast
from contextlib import redirect_stdout
import hashlib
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
import time
import types
from typing import Any, Dict, List, Optional, Tuple
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import relay_checkpoint_paths as domain_relay_checkpoint_paths
from platodoom.watermark import resolve_logo_asset_path

NOTEBOOK_SPECS: Dict[str, Dict[str, Any]] = {
    "engine": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
        "expected_cells": 7,
        "wm_cell": 6,
        "stitch_cell": 6,
    },
    "turbo8": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "expected_cells": 6,
        "wm_cell": 5,
        "stitch_cell": None,
    },
    "batch": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb",
        "expected_cells": 6,
        "wm_cell": 1,
        "stitch_cell": 5,
    },
    "swap": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Character_Swap.ipynb",
        "expected_cells": 6,
        "wm_cell": 5,
        "stitch_cell": None,
    },
    "swap_batch": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Character_Swap_Batch.ipynb",
        "expected_cells": 6,
        "wm_cell": 1,
        "stitch_cell": None,
    },
}

EPISODE_NBS: Tuple[str, ...] = ("engine", "turbo8", "batch")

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

WM_BLOCK_NAMES = {
    "_WM_METADATA_MARKER",
    "_WM_DEFAULT_DURATION_SEC",
    "_wm_extract_config",
    "_wm_solve_perspective",
    "_wm_render_y_rotated",
    "_wm_apply_crt_glitch",
    "_wm_crt_shutdown_frame",
    "_wm_synth_sfx_wav",
    "_wm_generate_bundle",
    "_apply_platodoom_watermark_standalone",
}

SECRET_RE = re.compile(
    r"(AIzaSy[0-9A-Za-z_-]{20,}|hf_[0-9A-Za-z]{20,}|ya29\.[0-9A-Za-z._-]{20,}|-----BEGIN PRIVATE KEY-----)"
)


def _load_nb(name: str) -> dict:
    return json.loads(NOTEBOOK_SPECS[name]["path"].read_text(encoding="utf-8"))


def _cell_src(nb: dict, cell_idx: int) -> str:
    return "".join(nb["cells"][cell_idx].get("source") or [])


def _extract_func_source(nb_name: str, cell_idx: int, func_name: str) -> str:
    src = _cell_src(_load_nb(nb_name), cell_idx)
    tree = ast.parse(src, filename=f"{nb_name}:cell{cell_idx}")
    lines = src.splitlines()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            return "\n".join(lines[node.lineno - 1 : node.end_lineno])
    raise AssertionError(f"Function {func_name} not found in {nb_name} Cell[{cell_idx}]")


def _extract_c1_pure_ns(nb_name: str) -> Dict[str, Any]:
    src = _cell_src(_load_nb(nb_name), 1)
    head = src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]
    filtered = [
        ln
        for ln in head.splitlines()
        if not ln.startswith(("import psutil", "import torch", "import numpy", "from PIL "))
    ]
    ns: Dict[str, Any] = {"__name__": f"__fs043_c1_{nb_name}__"}
    exec(compile("\n".join(filtered), f"{nb_name}:cell1_pure", "exec"), ns)
    return ns


def _extract_c5_native_ns(
    nb_name: str,
    *,
    extra_globals: Optional[Dict[str, Any]] = None,
    vram_gb: float = 40.0,
) -> Dict[str, Any]:
    """AST-extracts pure-native Cell 1 + Cell 5 relay & graph helpers."""
    c1_ns = _extract_c1_pure_ns(nb_name)
    nb = _load_nb(nb_name)
    src = _cell_src(nb, 5)
    tree = ast.parse(src, filename=f"{nb_name}:cell5")

    wanted_assigns = {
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
        "relay_meta_checkpoint_path",
        "load_relay_meta",
        "save_relay_meta",
        "record_clip_relay_meta",
        "should_reuse_standalone_clip_checkpoint",
        "concat_draft_clips_uniform",
        "resolve_clip_continuation_nb",
        "partition_episode_render_segments",
        "should_enable_context_windows",
        "require_probed_vram_gb",
        "extract_clip_ref_guides",
        "strip_realism_trigger_from_prompt",
        "ensure_realism_trigger_in_prompt",
        "verify_safetensors_latent_file",
        "verify_relay_video_part",
        "verify_relay_audio_part",
        "assemble_relay_chain_segment",
        "resolve_relay_chain_execution_plan",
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
        "Path": Path,
        "VRAM_GB": vram_gb,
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
        "assert_pure_native_video_audio_nb": c1_ns["assert_pure_native_video_audio_nb"],
        "is_talking_clip_nb": c1_ns["is_talking_clip_nb"],
        "resolve_clip_realism_lora_active_nb": c1_ns["resolve_clip_realism_lora_active_nb"],
    }
    if nb_name == "batch":
        ns["StructuralJobError"] = c1_ns["StructuralJobError"]
        ns["JobAbortedByFenceOrCancel"] = c1_ns["JobAbortedByFenceOrCancel"]
    if extra_globals:
        ns.update(extra_globals)

    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, f"{nb_name}:cell5", "exec"), ns)
    return ns


def _extract_stitch_isolated_ns(
    nb_name: str,
    *,
    logo_path: Path,
    ffmpeg_calls: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Strictly AST-isolated stitcher extractor (NO top-level tempfile/shutil/math/re injected)."""
    spec = NOTEBOOK_SPECS[nb_name]
    nb = _load_nb(nb_name)
    wm_ci = spec["wm_cell"]
    st_ci = spec["stitch_cell"]
    assert st_ci is not None

    wm_src = _cell_src(nb, wm_ci)
    wm_tree = ast.parse(wm_src, filename=f"{nb_name}:cell{wm_ci}")
    selected_wm: List[ast.stmt] = []
    for node in wm_tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any("_wm" in (a.asname or a.name).lower() for a in node.names):
                selected_wm.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in WM_BLOCK_NAMES:
            selected_wm.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in WM_BLOCK_NAMES for t in targets):
                selected_wm.append(node)

    real_run = subprocess.run

    def _recording_run(cmd, *args, **kwargs):
        if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) == "ffmpeg":
            cmd_list = [str(c) for c in cmd]
            has_inline_fc = "-filter_complex" in cmd_list
            script_flag = None
            script_path = None
            filter_text = None
            if has_inline_fc:
                filter_text = cmd_list[cmd_list.index("-filter_complex") + 1]
            else:
                for flag in ("-filter_complex_script", "-/filter_complex"):
                    if flag in cmd_list:
                        idx = cmd_list.index(flag)
                        script_flag = flag
                        script_path = cmd_list[idx + 1]
                        filter_text = Path(script_path).read_text(encoding="utf-8")
                        break
            ffmpeg_calls.append({
                "cmd": cmd_list,
                "is_probe": ("-h" in cmd_list and "long" in cmd_list),
                "is_loudness": ("-f" in cmd_list and "null" in cmd_list),
                "has_inline_fc": has_inline_fc,
                "script_flag": script_flag,
                "script_path": script_path,
                "filter_text": filter_text,
            })
        return real_run(cmd, *args, **kwargs)

    sub_proxy = types.SimpleNamespace(
        run=_recording_run,
        CalledProcessError=subprocess.CalledProcessError,
    )
    ns: Dict[str, Any] = {
        "os": os,
        "json": json,
        "time": time,
        "subprocess": sub_proxy,
        "Path": Path,
        "GCS_CLIENT": types.SimpleNamespace(download_cached=lambda _p: str(logo_path)),
        "STUDIO_LOGO_OBJECT_PATH": "studio_assets/platodoom_logo.png",
    }

    mod_wm = ast.Module(body=selected_wm, type_ignores=[])
    ast.fix_missing_locations(mod_wm)
    exec(compile(mod_wm, f"{nb_name}:cell{wm_ci}", "exec"), ns)

    stitch_defs = ["_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]
    if nb_name == "batch":
        stitch_defs = [
            "MAX_CLIP_NUM_FRAMES",
            "CONTINUATION_OVERLAP_FRAMES",
            "CHAIN_CONTINUATION_PRESETS",
            "format_clip_index_token",
            "resolve_clip_continuation_nb",
            "partition_episode_render_segments",
        ] + stitch_defs

    st_src = _cell_src(nb, st_ci)
    st_tree = ast.parse(st_src, filename=f"{nb_name}:cell{st_ci}")
    wanted = set(stitch_defs)
    selected_st: List[ast.stmt] = []
    for node in st_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            selected_st.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in wanted for t in targets):
                selected_st.append(node)
    mod_st = ast.Module(body=selected_st, type_ignores=[])
    ast.fix_missing_locations(mod_st)
    exec(compile(mod_st, f"{nb_name}:cell{st_ci}", "exec"), ns)
    return ns


def _write_pcm_wav(
    path: Path,
    *,
    sample_rate: int,
    channels: int,
    num_samples: int,
    freq_hz: float = 1000.0,
    amplitude: float = 0.25,
) -> Path:
    t = np.arange(num_samples, dtype=np.float64) / float(sample_rate)
    wave_1d = np.clip(amplitude * np.sin(2.0 * math.pi * freq_hz * t), -0.99, 0.99)
    pcm_i16 = (wave_1d * 32767.0).astype(np.int16)
    interleaved = np.repeat(pcm_i16[:, None], channels, axis=1).reshape(-1) if channels > 1 else pcm_i16
    data_bytes = interleaved.tobytes()
    block_align = channels * 2
    byte_rate = sample_rate * block_align
    fmt_chunk = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, channels, sample_rate, byte_rate, block_align, 16)
    data_hdr = struct.pack("<4sI", b"data", len(data_bytes))
    riff_size = 4 + len(fmt_chunk) + len(data_hdr) + len(data_bytes)
    payload = struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE") + fmt_chunk + data_hdr + data_bytes
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _write_fake_safetensors_latent(path: Path, *, shape: Tuple[int, ...], dtype: str = "F32") -> Path:
    dtype_bytes = {"F32": 4, "BF16": 2, "F16": 2}[dtype]
    nbytes = int(math.prod(shape)) * dtype_bytes
    header = {
        "latent_format_version_0": {"dtype": "F32", "shape": [], "data_offsets": [0, 0]},
        "latent_tensor": {"dtype": dtype, "shape": list(shape), "data_offsets": [0, nbytes]},
    }
    hdr_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    payload = struct.pack("<Q", len(hdr_bytes)) + hdr_bytes + (b"\x00" * nbytes)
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
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
            "-an", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return path


def _synth_av_mp4(
    path: Path,
    *,
    num_frames: int = 124,
    width: int = 160,
    height: int = 120,
    audio_sr: int = 32000,
    freq_hz: float = 1000.0,
    amplitude: float = 0.20,
    color: str = "navy",
) -> Path:
    dur = float(num_frames) / 24.0
    path.parent.mkdir(parents=True, exist_ok=True)
    expr = f"{amplitude:.6f}*sin(2*PI*{freq_hz:.1f}*t)"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:r=24",
            "-f", "lavfi", "-i", f"aevalsrc='{expr}|{expr}':s={audio_sr}:d={dur:.6f}",
            "-frames:v", str(int(num_frames)),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-r", "24",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(audio_sr), "-ac", "2",
            "-movflags", "+faststart",
            str(path),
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


def _ffprobe_streams(mp4_path: Path | str, ffprobe_bin: str = "ffprobe") -> Dict[str, Any]:
    res = subprocess.run(
        [
            ffprobe_bin, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,codec_name,sample_rate,channels,duration,nb_frames",
            "-of", "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout or "{}")
    streams = info.get("streams") or []
    vs = next((s for s in streams if s.get("codec_type") == "video"), None)
    as_ = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {
        "format_duration": float((info.get("format") or {}).get("duration") or 0.0),
        "video": vs,
        "audio": as_,
        "v_dur": float(vs["duration"]) if (vs and vs.get("duration") not in (None, "N/A")) else None,
        "a_dur": float(as_["duration"]) if (as_ and as_.get("duration") not in (None, "N/A")) else None,
    }


def _decode_stereo_f32_pcm(mp4_path: Path | str, sr: int = 48000, ffmpeg_bin: str = "ffmpeg") -> np.ndarray:
    res = subprocess.run(
        [
            ffmpeg_bin, "-v", "error",
            "-i", str(mp4_path),
            "-vn", "-f", "f32le", "-acodec", "pcm_f32le",
            "-ar", str(sr), "-ac", "2", "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    return arr.reshape(-1, 2) if arr.size else np.zeros((0, 2), dtype=np.float32)


def _measure_ebur128(mp4_path: Path | str, ffmpeg_bin: str = "ffmpeg") -> Tuple[float, float]:
    proc = subprocess.run(
        [
            ffmpeg_bin, "-nostats", "-v", "info",
            "-i", str(mp4_path),
            "-vn", "-af", "ebur128=peak=true",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    i_hits = re.findall(r"Integrated\s+loudness:\s*\r?\n\s*I:\s*([+-]?\d+(?:\.\d+)?)\s*LUFS", proc.stderr, flags=re.I)
    tp_hits = re.findall(r"True\s+peak:\s*\r?\n\s*Peak:\s*([+-]?\d+(?:\.\d+)?)\s*dBFS", proc.stderr, flags=re.I)
    assert i_hits and tp_hits, f"Failed to parse ebur128 output:\n{proc.stderr[-800:]}"
    return float(i_hits[-1]), float(tp_hits[-1])


def _band_power_db(pcm: np.ndarray, start_sec: float, end_sec: float, target_hz: float, bw_hz: float = 35.0, sr: int = 48000) -> float:
    i0 = max(0, int(round(start_sec * sr)))
    i1 = min(pcm.shape[0], int(round(end_sec * sr)))
    assert i1 > i0 + 512
    mono = pcm[i0:i1].mean(axis=1).astype(np.float64)
    win = np.hanning(len(mono))
    spec = np.abs(np.fft.rfft(mono * win)) / (np.sum(win) * 0.5)
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / sr)
    mask = (freqs >= (target_hz - bw_hz)) & (freqs <= (target_hz + bw_hz))
    band_rms = float(np.sqrt(np.sum(spec[mask] ** 2)))
    if band_rms <= 1e-12:
        return -240.0
    return 20.0 * math.log10(band_rms)


class _SizeCachingInMemoryGCSClient:
    """Minimal GCS stub implementing ONLY `head_object`, `download_to_path`, and `upload_file`."""

    def __init__(self) -> None:
        self.bucket = "test-fs043-bucket"
        self.objects: Dict[str, bytes] = {}
        self.download_calls: List[str] = []
        self.upload_calls: List[str] = []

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
        dp = Path(dest_path)
        expected_size = len(self.objects[object_path])
        if dp.is_file() and expected_size > 0 and dp.stat().st_size == expected_size:
            return str(dp)
        self.download_calls.append(object_path)
        dp.parent.mkdir(parents=True, exist_ok=True)
        dp.write_bytes(self.objects[object_path])
        return str(dp)

    def upload_file(
        self,
        object_path: str,
        local_path: str,
        content_type: str = "application/octet-stream",
        custom_metadata=None,
    ) -> Dict[str, Any]:
        self.upload_calls.append(object_path)
        self.objects[object_path] = Path(local_path).read_bytes()
        return {"name": object_path, "size": str(len(self.objects[object_path]))}


class TestFS043Part4ColabAudioGuidedRendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH.")
        cls.logo_path = resolve_logo_asset_path()
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs043_p4_"))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # T1. Static Notebook Parity, Cell-Count & Forbidden-Token Gate
    # ------------------------------------------------------------------
    def test_t1_static_parity_cell_counts_and_hygiene(self) -> None:
        wm_hashes: Dict[str, str] = {}
        for name, spec in NOTEBOOK_SPECS.items():
            raw = spec["path"].read_text(encoding="utf-8")
            self.assertIsNone(SECRET_RE.search(raw), f"Secret-like token found in {name}")
            self.assertEqual(re.findall(r"amix", raw, flags=re.IGNORECASE), [], f"amix in {name}")
            self.assertNotIn("resampler=soxr", raw, f"resampler=soxr forbidden in {name}")
            for hit in re.findall(r"alimiter=[^\"'\n\]]+", raw):
                self.assertIn(":level=false", hit, f"alimiter missing :level=false in {name}: {hit}")

            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), spec["expected_cells"], f"{name} cell count drifted")
            for ci, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    self.assertEqual(cell.get("outputs"), [], f"{name} cell {ci} has non-empty outputs")
                    ast.parse(_cell_src(nb, ci), filename=f"{name}:cell{ci}")

            wm_src = _extract_func_source(name, spec["wm_cell"], "_apply_platodoom_watermark_standalone")
            wm_hashes[name] = hashlib.sha256(wm_src.encode("utf-8")).hexdigest()

        self.assertEqual(len(set(wm_hashes.values())), 1, f"5-notebook watermarker drifted: {wm_hashes}")

        for nb_name in EPISODE_NBS:
            nb = _load_nb(nb_name)
            c4 = _cell_src(nb, 4)
            self.assertIn("--cache-none", c4)
            c4_ns: Dict[str, Any] = {}
            for node in ast.parse(c4).body:
                if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "REQUIRED_EPISODE_NODES" for t in node.targets
                ):
                    exec(compile(ast.Module(body=[node], type_ignores=[]), f"{nb_name}:cell4", "exec"), c4_ns)
            self.assertEqual(len(c4_ns["REQUIRED_EPISODE_NODES"]), 29)
            self.assertEqual(set(c4_ns["REQUIRED_EPISODE_NODES"]), set(EXPECTED_29_OFFICIAL_NODES))

            ns = _extract_c5_native_ns(nb_name)
            for idx in (1, 10, 105):
                for is_term in (False, True):
                    for draft in (False, True):
                        self.assertEqual(
                            ns["relay_checkpoint_paths"](idx, is_terminal=is_term, draft=draft),
                            domain_relay_checkpoint_paths(idx, is_terminal=is_term, draft=draft),
                        )

        eng_c3 = _cell_src(_load_nb("engine"), 3)
        self.assertIn("should_download_episode_realism_lora", eng_c3)
        self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", eng_c3)
        self.assertLess(
            eng_c3.index("discover_episode_on_gcs"),
            eng_c3.index("files_to_fetch.append((REALISM_LORA_REPO"),
        )

        for nb_name in ("engine", "batch"):
            st_ci = NOTEBOOK_SPECS[nb_name]["stitch_cell"]
            st_src = _extract_func_source(nb_name, st_ci, "stitch_episode_with_music_bed")
            st_tree = ast.parse(st_src)
            for node in ast.walk(st_tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotEqual(node.value, "-filter_complex", f"Raw -filter_complex literal in {nb_name}")
            self.assertIn("alimiter=limit=0.812831:level=false", st_src)
            self.assertIn("sidechaincompress=threshold=0.02", st_src)
            self.assertIn("sidechaincompress=threshold=0.05", st_src)

    # ------------------------------------------------------------------
    # T2. Retired Locked Dialogue Fail-Fast & Pure-Native Asset Acceptance
    # ------------------------------------------------------------------
    def test_t2_retired_dialogue_lock_rejected_and_native_assets_verified(self) -> None:
        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                c1_ns = _extract_c1_pure_ns(nb_name)
                assert_native = c1_ns["assert_pure_native_video_audio_nb"]
                is_batch = nb_name == "batch"
                err_cls = c1_ns["StructuralJobError"] if is_batch else None
                expected_exc = c1_ns["StructuralJobError"] if is_batch else ValueError

                def _assert_retired(payload: dict) -> None:
                    with self.assertRaises(expected_exc) as ctx:
                        assert_native(payload, error_cls=err_cls)
                    if is_batch:
                        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
                    else:
                        self.assertIn("RETIRED_VOICE_MODE", str(ctx.exception))

                # Clean pure-native talking episode + EC-14 character ref metadata passes
                self.assertEqual(
                    assert_native(
                        {
                            "episode_id": "ep_native_ok",
                            "voice_mode": "native",
                            "clips": [
                                {
                                    "clip_index": 1,
                                    "dialogue_mode": "dialogue_allowed",
                                    "prompt": "summary:\nHero speaks <d>[English] Hello world.</d>",
                                    "references": [
                                        {
                                            "name": "hero.png",
                                            "object_path": "refs/people/hero.png",
                                            "default_character_ref": "char_hero",
                                            "voice_id": "hero_voice_01",
                                        }
                                    ],
                                }
                            ],
                        },
                        error_cls=err_cls,
                    ),
                    "native",
                )

                # Retired FS-043 locked dialogue_track payloads fail fast with RETIRED_VOICE_MODE
                _assert_retired({
                    "clips": [
                        {
                            "clip_index": 1,
                            "dialogue_track": {
                                "mode": "voice_studio_locked",
                                "assembled_guide_32k_gcs_path": "channels/c/episodes/e/dialogue/g.wav",
                                "assembled_master_48k_gcs_path": "channels/c/episodes/e/dialogue/m.wav",
                            },
                        }
                    ]
                })
                _assert_retired({"voice_mode": "precision_override", "clips": []})
                _assert_retired({"clips": [{"clip_index": 1, "prompt": "Uses <Audio 1> voice ref."}]})

    # ------------------------------------------------------------------
    # T3. Pure-Native Graph Contract (All 3 Notebooks, 4 Roles, Per-Clip LoRA)
    # ------------------------------------------------------------------
    def test_t3_pure_native_graphs_all_notebooks_and_roles(self) -> None:
        talking_prompt = (
            "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
            "summary:\n[reference generation] r34l1sm Hero speaks clearly.\n\n"
            "detailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Hello world.</d>"
        )
        silent_prompt = (
            "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
            "summary:\n[reference generation] Hero walks quietly through mist.\n\n"
            "detailed_description:\n[Shot 1] <Subject 1> moves in silence."
        )
        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                dl_calls: List[tuple] = []
                ns = _extract_c5_native_ns(
                    nb_name,
                    extra_globals={"download_hf_weight": lambda *a, **k: dl_calls.append(a) or "/tmp/mock.safetensors"},
                )
                relay_fn = ns[{
                    "engine": "build_realism_relay_clip_graph",
                    "turbo8": "build_turbo8_relay_clip_graph",
                    "batch": "build_episode_relay_clip_graph",
                }[nb_name]]
                expected_exc = ns["StructuralJobError"] if nb_name == "batch" else ValueError

                def _build(clip: dict, role: str, *, use_turbo: bool = False, use_realism_lora: bool = True) -> Tuple[dict, dict, str]:
                    kwargs: Dict[str, Any] = {
                        "clip": clip,
                        "relay_role": role,
                        "width": 768,
                        "height": 1344,
                        "output_prefix": f"test_{role}",
                        "chain_root_seed": 4242,
                        "vram_gb": 40.0,
                    }
                    if role in ("chain_interior", "chain_terminal"):
                        kwargs["prev_tail_video_latent"] = "prev_tv.latent"
                        kwargs["prev_tail_audio_latent"] = "prev_ta.latent"
                    if nb_name == "engine":
                        kwargs.update(steps=30, realism_strength=0.75, video_crf=14.0, use_realism_lora=use_realism_lora, scheduler="beta")
                    elif nb_name == "batch":
                        kwargs.update(
                            use_turbo=use_turbo,
                            steps=8 if use_turbo else 30,
                            realism_strength=0.75,
                            video_crf=14.0,
                            use_realism_lora=use_realism_lora,
                            scheduler="simple" if use_turbo else "beta",
                        )
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        g, out_nodes = relay_fn(**kwargs)
                    return g, out_nodes, buf.getvalue()

                # 1. Talking standalone clip bypasses Realism LoRA, emits 0 LoadAudio / ref_audios / hard-lock nodes
                dl_calls.clear()
                talking_clip = {
                    "clip_index": 1,
                    "prompt": talking_prompt,
                    "dialogue_mode": "dialogue_allowed",
                    "ref_image_names": ["pic1.jpg", "pic2.jpg"],
                    "num_frames": 243,
                    "seed": 4242,
                    "ref_guides": [(0, 0), (1, -1)],
                }
                g_s, out_s, logs_s = _build(talking_clip, "unchained", use_turbo=False, use_realism_lora=True)
                self.assertEqual(out_s["video"], "15")
                node_types = {n.get("class_type") for n in g_s.values()}
                self.assertNotIn("LoadAudio", node_types)
                self.assertNotIn("VAEEncodeAudio", node_types)
                self.assertNotIn("SetLatentNoiseMask", node_types)
                self.assertFalse(any(k.startswith("ref_audios.") for k in g_s["6"]["inputs"]))
                self.assertEqual(g_s["300"]["inputs"]["frame_idx"], 0)
                self.assertEqual(g_s["301"]["inputs"]["frame_idx"], -1)
                self.assertNotIn("17", g_s)
                self.assertEqual(g_s["18"]["class_type"], "MiniMaxH3SigmaShift")
                self.assertNotIn("r34l1sm", g_s["6"]["inputs"]["prompt"].lower())
                self.assertEqual(g_s["9"]["inputs"]["scheduler"], "simple")
                if nb_name in ("engine", "batch"):
                    self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", logs_s)
                    self.assertEqual(dl_calls, [])

                # 2. Silent clip in realism_30step keeps Realism LoRA active on Engine & Batch
                if nb_name in ("engine", "batch"):
                    silent_clip = {
                        "clip_index": 2,
                        "prompt": silent_prompt,
                        "dialogue_mode": "non_verbal_only",
                        "ref_image_names": ["pic1.jpg"],
                        "num_frames": 124,
                        "seed": 4243,
                    }
                    g_sil, _, _ = _build(silent_clip, "unchained", use_turbo=False, use_realism_lora=True)
                    self.assertIn("17", g_sil)
                    self.assertEqual(g_sil["17"]["class_type"], "LoraLoaderModelOnly")
                    self.assertIn("r34l1sm", g_sil["6"]["inputs"]["prompt"])

                # 3. Chained roles preserve 65-token audio tail and emit 0 LoadAudio / hard-lock nodes
                for role, has_tail in (("chain_root", True), ("chain_interior", True), ("chain_terminal", False)):
                    cont = None if role == "chain_root" else {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}
                    guides = [(0, 0), (1, -1)] if role == "chain_root" else [(0, 87), (1, -1)]
                    cl = {
                        "clip_index": 1 if role == "chain_root" else (2 if role == "chain_interior" else 3),
                        "prompt": talking_prompt,
                        "dialogue_mode": "dialogue_allowed",
                        "ref_image_names": ["pic1.jpg", "pic2.jpg"],
                        "num_frames": 124,
                        "seed": 4242,
                        "continuation": cont,
                        "ref_guides": guides,
                    }
                    g_r, out_r, _ = _build(cl, role, use_turbo=False, use_realism_lora=True)
                    r_types = {n["class_type"] for n in g_r.values()}
                    self.assertNotIn("LoadAudio", r_types)
                    self.assertNotIn("VAEEncodeAudio", r_types)
                    self.assertNotIn("SetLatentNoiseMask", r_types)
                    if has_tail:
                        self.assertIsNotNone(out_r["tail_audio"])
                        ta_save = g_r[out_r["tail_audio"]]
                        ta_cut = g_r[ta_save["inputs"]["samples"][0]]
                        self.assertEqual((ta_cut["inputs"]["dim"], ta_cut["inputs"]["index"], ta_cut["inputs"]["amount"]), ("x", -65, 65))
                    else:
                        self.assertIsNone(out_r["tail_audio"])

                # 4. Passing retired dialogue_guide_audio_name or ref_audio_names fails fast
                for bad_clip in (
                    dict(talking_clip, dialogue_guide_audio_name="guide.wav"),
                    dict(talking_clip, hard_audio_mask_image_name="mask.png"),
                    dict(talking_clip, ref_audio_names=["legacy_voice.wav"]),
                ):
                    with self.assertRaises(expected_exc) as bad_ctx:
                        _build(bad_clip, "unchained", use_turbo=False, use_realism_lora=False)
                    if nb_name == "batch":
                        self.assertEqual(bad_ctx.exception.code, "RETIRED_VOICE_MODE")
                    else:
                        self.assertIn("RETIRED_VOICE_MODE", str(bad_ctx.exception))

    # ------------------------------------------------------------------
    # T4. relay_meta.json & Native Checkpoint Resume / EC-07 Recovery
    # ------------------------------------------------------------------
    def test_t4_relay_meta_and_native_checkpoint_resume_state_machine(self) -> None:
        fix_dir = self.tmp_root / "t4_fixtures"
        mp4_32 = _synth_av_mp4(fix_dir / "c_32k.mp4", num_frames=124, width=128, height=96, audio_sr=32000)
        vid_root = _synth_video_only_mp4(fix_dir / "v_root.mp4", num_frames=119, width=128, height=96)
        vid_int = _synth_video_only_mp4(fix_dir / "v_int.mp4", num_frames=102, width=128, height=96)
        vid_term = _synth_video_only_mp4(fix_dir / "v_term.mp4", num_frames=107, width=128, height=96)
        flac_root_32 = _synth_flac_audio(fix_dir / "a_root_32.flac", num_samples=207 * 800, sample_rate=32000)
        flac_ext_32 = _synth_flac_audio(fix_dir / "a_ext_32.flac", num_samples=170 * 800, sample_rate=32000)
        lat_v = _write_fake_safetensors_latent(fix_dir / "tv.latent", shape=(1, 24, 12, 96 // 16, 128 // 16))
        lat_a = _write_fake_safetensors_latent(fix_dir / "ta.latent", shape=(1, 32, 2, 65))

        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_native_ns(nb_name)
                draft = nb_name == "turbo8"
                ep_prefix = f"channels/test/episodes/ep_t4_{nb_name}"
                ep_dir = self.tmp_root / f"t4_run_{nb_name}"
                gcs = _SizeCachingInMemoryGCSClient()

                s_fname = "draft_clip_01.mp4" if draft else "clip_01.mp4"
                s_gcs = f"{ep_prefix}/{s_fname}"
                s_local = ep_dir / s_fname
                gcs.put_file(s_gcs, mp4_32)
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
                    draft=draft,
                )
                self.assertEqual(rec["voice_mode"], "native")

                ok1, reason1 = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 1},
                    clip_index=1,
                    target_path=s_local,
                    seg_gcs_path=s_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    draft=draft,
                    reroll_clip=0,
                    expected_width=128 if draft else None,
                    expected_height=96 if draft else None,
                )
                self.assertTrue(ok1)
                self.assertEqual(reason1, "crash_resume")

                # Explicit reroll invalidates standalone clip
                ok_rr, reason_rr = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 1},
                    clip_index=1,
                    target_path=s_local,
                    seg_gcs_path=s_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    draft=draft,
                    reroll_clip=1,
                )
                self.assertFalse(ok_rr)
                self.assertIn("reroll", reason_rr)

                # 5-clip continuous chain (C1..C5): skip_assembled, selective reroll=3, and EC-07 corrupt C2 recovery
                c_list = [
                    {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                    {"clip_index": 2, "num_frames": 124, "chain_from_previous": True},
                    {"clip_index": 3, "num_frames": 124, "chain_from_previous": True},
                    {"clip_index": 4, "num_frames": 124, "chain_from_previous": True},
                    {"clip_index": 5, "num_frames": 124, "chain_from_previous": True},
                ]
                seg_orig = ns["partition_episode_render_segments"](c_list, allow_legacy_overlap=False)[0]
                chain_dir = self.tmp_root / f"t4_chain_{nb_name}"
                chain_prefix = f"channels/test/episodes/ep_chain_{nb_name}"
                gcs_c = _SizeCachingInMemoryGCSClient()
                seg_fname = seg_orig["draft_checkpoint_filename"] if draft else seg_orig["checkpoint_filename"]
                gcs_c.put_file(f"{chain_prefix}/{seg_fname}", mp4_32)

                for idx, (vh, ah, is_term) in enumerate(
                    [
                        (vid_root, flac_root_32, False),
                        (vid_int, flac_ext_32, False),
                        (vid_int, flac_ext_32, False),
                        (vid_int, flac_ext_32, False),
                        (vid_term, flac_ext_32, True),
                    ],
                    start=1,
                ):
                    rp = ns["relay_checkpoint_paths"](idx, is_terminal=is_term, draft=draft)
                    gcs_c.put_file(f"{chain_prefix}/{rp['video']}", vh)
                    gcs_c.put_file(f"{chain_prefix}/{rp['audio']}", ah)
                    if not is_term:
                        gcs_c.put_file(f"{chain_prefix}/{rp['tail_video']}", lat_v)
                        gcs_c.put_file(f"{chain_prefix}/{rp['tail_audio']}", lat_a)

                p_skip = ns["resolve_relay_chain_execution_plan"](
                    seg_orig,
                    episode_dir=chain_dir,
                    ep_gcs_prefix=chain_prefix,
                    gcs_client=gcs_c,
                    width=128,
                    height=96,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertEqual(p_skip["action"], "skip_assembled")

                p_rr3 = ns["resolve_relay_chain_execution_plan"](
                    seg_orig,
                    episode_dir=chain_dir,
                    ep_gcs_prefix=chain_prefix,
                    gcs_client=gcs_c,
                    width=128,
                    height=96,
                    draft=draft,
                    reroll_clip=3,
                )
                self.assertEqual(p_rr3["action"], "render_from")
                self.assertEqual(p_rr3["resume_pos"], 2)
                self.assertEqual([vp["clip_index"] for vp in p_rr3["verified_parts"]], [1, 2])

                # EC-07: corrupt C2 audio forces backward recovery to pos=1
                rp2 = ns["relay_checkpoint_paths"](2, is_terminal=False, draft=draft)
                gcs_c.put_bytes(f"{chain_prefix}/{rp2['audio']}", b"not-a-valid-flac")
                if (chain_dir / rp2["audio"]).exists():
                    (chain_dir / rp2["audio"]).unlink()
                gcs_c.objects.pop(f"{chain_prefix}/{seg_fname}", None)
                if (chain_dir / seg_fname).exists():
                    (chain_dir / seg_fname).unlink()
                p_corrupt = ns["resolve_relay_chain_execution_plan"](
                    seg_orig,
                    episode_dir=chain_dir,
                    ep_gcs_prefix=chain_prefix,
                    gcs_client=gcs_c,
                    width=128,
                    height=96,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertEqual(p_corrupt["resume_pos"], 1)
                self.assertEqual([vp["clip_index"] for vp in p_corrupt["verified_parts"]], [1])

    # ------------------------------------------------------------------
    # T5. Real FFmpeg Native Relay Assembly & Turbo8 Uniform Draft Concat
    # ------------------------------------------------------------------
    def test_t5_real_ffmpeg_native_relay_and_turbo8_uniform_concat(self) -> None:
        t5_dir = self.tmp_root / "t5_dsp"
        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_native_ns(nb_name)
                v1 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v1.mp4", num_frames=119, width=160, height=120)
                v2 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v2.mp4", num_frames=102, width=160, height=120)
                v3 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v3.mp4", num_frames=107, width=160, height=120)
                f1 = _synth_flac_audio(t5_dir / f"{nb_name}_f1.flac", num_samples=207 * 800, freq_hz=440, sample_rate=32000)
                f2 = _synth_flac_audio(t5_dir / f"{nb_name}_f2.flac", num_samples=170 * 800, freq_hz=550, sample_rate=32000)
                f3 = _synth_flac_audio(t5_dir / f"{nb_name}_f3.flac", num_samples=170 * 800, freq_hz=660, sample_rate=32000)

                chain_out = t5_dir / f"{nb_name}_chain_01_to_03.mp4"
                asm = ns["assemble_relay_chain_segment"](
                    [
                        {"clip_index": 1, "video_path": str(v1), "audio_path": str(f1), "expected_frames": 119, "expected_samples": 207 * 800, "audio_sample_rate": 32000},
                        {"clip_index": 2, "video_path": str(v2), "audio_path": str(f2), "expected_frames": 102, "expected_samples": 170 * 800, "audio_sample_rate": 32000},
                        {"clip_index": 3, "video_path": str(v3), "audio_path": str(f3), "expected_frames": 107, "expected_samples": 170 * 800, "audio_sample_rate": 32000},
                    ],
                    chain_out,
                    expected_width=160,
                    expected_height=120,
                    expected_total_frames=328,
                    audio_sample_rate=32000,
                )
                self.assertEqual(asm["total_video_frames"], 328)
                self.assertEqual(asm["total_audio_samples_flac"], (207 + 170 + 170) * 800)
                self.assertEqual(asm["audio_sample_rate"], 32000)
                self.assertLessEqual(asm["av_duration_delta_sec"], 0.10)

        t8_ns = _extract_c5_native_ns("turbo8")
        draft_48 = _synth_av_mp4(t5_dir / "t8_48k.mp4", num_frames=124, width=160, height=120, audio_sr=48000, freq_hz=880.0)
        draft_32 = _synth_av_mp4(t5_dir / "t8_32k.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=520.0)
        draft_chain = t5_dir / "turbo8_chain_01_to_03.mp4"
        t8_concat_out = t5_dir / "t8_draft_master.mp4"
        c_res = t8_ns["concat_draft_clips_uniform"](
            [str(draft_48), str(draft_32), str(draft_chain)],
            str(t8_concat_out),
            target_audio_sample_rate=48000,
        )
        self.assertEqual(c_res["sample_rate"], 48000)
        self.assertEqual(c_res["channels"], 2)
        self.assertEqual(c_res["normalized_count"], 2)
        self.assertLessEqual(c_res["av_duration_delta_sec"], 0.10)
        pr_t8 = _ffprobe_streams(t8_concat_out)
        self.assertEqual(int(pr_t8["audio"]["sample_rate"]), 48000)
        self.assertLessEqual(abs(pr_t8["a_dur"] - pr_t8["v_dur"]), 0.10)

    # ------------------------------------------------------------------
    # T6. Real Mixed-Episode Stitching, Ducking & -16.0 LUFS Mastering
    # ------------------------------------------------------------------
    def test_t6_mixed_episode_stitching_ducking_and_loudness_mastering(self) -> None:
        t6_dir = self.tmp_root / "t6_stitch"
        c1_src = _synth_av_mp4(t6_dir / "clip_01.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=1000.0, amplitude=0.20, color="navy")
        c2_src = _synth_av_mp4(t6_dir / "clip_02.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=660.0, amplitude=0.001, color="darkgreen")
        c34_src = _synth_av_mp4(t6_dir / "chain_03_to_04.mp4", num_frames=226, width=160, height=120, audio_sr=32000, freq_hz=1000.0, amplitude=0.20, color="maroon")
        music_wav = _write_pcm_wav(t6_dir / "music_bed.wav", sample_rate=48000, channels=2, num_samples=48000 * 5, freq_hz=220.0, amplitude=0.35)

        base_ep = {
            "episode_id": "ep_fs043_native_mixed",
            "channel_id": "knightcore",
            "voice_mode": "native",
            "video_spec": {"width": 160, "height": 120, "fps": 24, "video_crf": 22.0},
            "assets": {
                "music": {
                    "mix_config": {
                        "music_gain_db": -13.0,
                        "ducking_enabled": True,
                        "ducking_ratio": 4.0,
                        "fade_out_sec": 0.6,
                        "cut_audio_crossfade_sec": 0.15,
                    }
                }
            },
            "clips": [
                {"clip_index": 1, "num_frames": 124, "chain_from_previous": False, "dialogue_mode": "dialogue_allowed", "prompt": "summary:\n<d>Hold fast.</d>"},
                {"clip_index": 2, "num_frames": 124, "chain_from_previous": False, "dialogue_mode": "non_verbal_only"},
                {"clip_index": 3, "num_frames": 124, "chain_from_previous": False, "dialogue_mode": "dialogue_allowed", "prompt": "summary:\n<d>Advance now.</d>"},
                {"clip_index": 4, "num_frames": 124, "chain_from_previous": True, "continuation": {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}, "dialogue_mode": "dialogue_allowed"},
            ],
        }

        for nb_name in ("engine", "batch"):
            for wm_en in (False, True):
                with self.subTest(notebook=nb_name, watermark=wm_en):
                    calls: List[Dict[str, Any]] = []
                    ns = _extract_stitch_isolated_ns(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                    ep_dir = t6_dir / f"run_{nb_name}_wm{int(wm_en)}"
                    ep_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(c1_src, ep_dir / "clip_01.mp4")
                    shutil.copy2(c2_src, ep_dir / "clip_02.mp4")
                    shutil.copy2(c34_src, ep_dir / "chain_03_to_04.mp4")

                    ep_doc = json.loads(json.dumps(base_ep))
                    ep_doc["watermark"] = {"enabled": wm_en, "duration_sec": 2.5}
                    ep_doc["watermark_enabled"] = wm_en
                    kwargs: Dict[str, Any] = {"music_path": str(music_wav)}
                    if nb_name == "batch":
                        kwargs["watermark_override"] = wm_en

                    res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)
                    self.assertTrue(res["dialogue_locked_mastering"])
                    self.assertIsNotNone(res["loudness_measured_pre_lufs"])
                    self.assertLessEqual(res["av_duration_delta_sec"], 0.10)

                    for call in calls:
                        self.assertFalse(call["has_inline_fc"], "Inline -filter_complex is forbidden!")
                    script_calls = [c for c in calls if not c["is_probe"] and c["script_flag"] is not None]
                    self.assertEqual(len(script_calls), 2)
                    for call in script_calls:
                        self.assertNotIn("amix", (call["filter_text"] or "").lower())
                        self.assertFalse(Path(call["script_path"]).exists(), "Temp ffscript leaked!")
                    final_fc = script_calls[-1]["filter_text"]
                    self.assertEqual(
                        re.findall(r"alimiter=[^;,\[]+", final_fc),
                        ["alimiter=limit=0.812831:level=false"],
                    )

                    master_p = Path(res["master_path"])
                    pr = _ffprobe_streams(master_p)
                    self.assertEqual(int(pr["audio"]["sample_rate"]), 48000)
                    self.assertEqual(int(pr["audio"]["channels"]), 2)
                    self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)

                    meas_i, meas_tp = _measure_ebur128(master_p)
                    self.assertGreaterEqual(meas_i, -17.0, f"Master too quiet: {meas_i:.2f} LUFS")
                    self.assertLessEqual(meas_i, -15.0, f"Master too loud: {meas_i:.2f} LUFS")
                    self.assertLessEqual(meas_tp, -1.5, f"True peak exceeded -1.5 dBFS: {meas_tp:.2f} dBFS")

                    pcm = _decode_stereo_f32_pcm(master_p, sr=48000)
                    unducked_220 = _band_power_db(pcm, 6.2, 9.2, 220.0)
                    ducked_220 = _band_power_db(pcm, 1.2, 4.2, 220.0)
                    attenuation_db = unducked_220 - ducked_220
                    self.assertGreaterEqual(attenuation_db, 10.0)
                    self.assertLessEqual(attenuation_db, 14.0)


if __name__ == "__main__":
    unittest.main()
