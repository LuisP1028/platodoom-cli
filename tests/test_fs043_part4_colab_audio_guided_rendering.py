"""
Dedicated Verification Suite for FS-043 Part 4 of 4
(Colab MiniMax-H3 Audio-Guided Video Engine, Preflight Sample Gate, Realism LoRA Bypass,
`dialogue_track_hash` Relay Invalidation & Pristine 48 kHz Re-Mux).

Covers `functional_specification_043.md` §6.1–§6.3, §8.1 (Colab & assembly budgets),
EC-09..EC-12, EC-14..EC-15, §9 #3 across all 3 MiniMax-H3 episode notebooks
(`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`,
`MiniMax_H3_Episode_Batch.ipynb`):
  - T1: Static notebook parity, cell counts (7/6/6), empty outputs, valid AST, zero secrets,
        Cell 4 exact 29 nodes + `--cache-none`, zero `amix` / `resampler=soxr` / raw inline
        `-filter_complex` in stitchers, every `alimiter=` includes `:level=false`, 5-notebook
        byte-identical `_apply_platodoom_watermark_standalone`, Engine Cell 3 boot-skip, and
        `relay_checkpoint_paths` parity with `platodoom/channels.py`.
  - T2: Preflight staging & exact sample integrity gate (§6.1, EC-14, same-size WAV cache
        hazard M-02) across Engine, Turbo8, and Batch on real synthesized PCM WAVs.
  - T3: ComfyUI audio-guided graph contract across all 3 notebooks & all 4 relay roles
        (`unchained`, `chain_root`, `chain_interior`, `chain_terminal`) verifying EC-09 zero
        `ref_audios`, EC-10 `frame_idx=39` BEFORE `MiniMaxH3LatentTailGuide` + visual keyframe
        coexistence, EC-15 Realism LoRA bypass + `simple` scheduler, and 65-token audio tail
        preservation.
  - T4: `relay_meta.json` & `dialogue_track_hash` selective invalidation state machine (§6.3 #3,
        EC-12) using minimal `_InMemoryGCSClient` (zero `get_json`/`put_json`) across standalone
        clips and 5-clip continuous chains, plus transparent 32 kHz -> 48 kHz non-dialogue
        upgrade and EC-07 corrupt-audio backward recovery.
  - T5: Real local `ffmpeg`/`ffprobe` pristine 48 kHz substitution (FFT proves zero blending
        with BigVGAN 32 kHz audio), mixed dialogue + non-verbal 39f/51m chained relay assembly
        at uniform 48 kHz stereo (0.000 ms drift), and Turbo8 uniform draft concat.
  - T6: Real local `ffmpeg`/`ffprobe` mixed-episode stitching on BOTH Engine Cell 6 and Batch
        Cell 5 (AST-isolated) combining 48 kHz dialogue-locked clip + 32 kHz non-verbal clip +
        chained 48 kHz dialogue-locked clip + channel music bed (+ watermark ON & OFF), proving
        uniform 48 kHz stereo, zero A/V drift, `-16.0 LUFS` ± 1.0 LU, true peak `<= -1.5 dBFS`,
        `10–14 dB` speech-aware music ducking, and Colab-parity FFmpeg 6.1.1 execution.
"""

from __future__ import annotations

import ast
from contextlib import contextmanager, redirect_stdout
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import types
from typing import Any, Dict, Iterator, List, Optional, Tuple
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import (
    CHAINED_AUDIO_TOKENS_BY_FRAMES as DOMAIN_CHAINED_TOK,
    STANDALONE_AUDIO_TOKENS_BY_FRAMES as DOMAIN_STANDALONE_TOK,
    relay_checkpoint_paths as domain_relay_checkpoint_paths,
)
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

FF61_BIN = Path(
    "/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/"
    "scratch/agent5_audio/ff61_env/bin/ffmpeg"
)
FF61_PROBE = Path(
    "/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/"
    "scratch/agent5_audio/ff61_env/bin/ffprobe"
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


def _extract_c5_fs043_ns(
    nb_name: str,
    *,
    extra_globals: Optional[Dict[str, Any]] = None,
    vram_gb: float = 40.0,
) -> Dict[str, Any]:
    """AST-extracts all FS-042 + FS-043 Part 4 constants & functions from Cell 5."""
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
        "DIALOGUE_GUIDE_SAMPLE_RATE",
        "DIALOGUE_GUIDE_SAMPLES_PER_TOKEN",
        "DIALOGUE_MASTER_SAMPLE_RATE",
        "DIALOGUE_MASTER_SAMPLES_PER_TOKEN",
        "STANDALONE_AUDIO_TOKENS_BY_FRAMES",
        "CHAINED_AUDIO_TOKENS_BY_FRAMES",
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
        "encode_master_wav_to_relay_flac",
        "resample_relay_flac_to_48k",
        "remux_standalone_clip_with_master_audio",
        "resample_standalone_clip_audio_to_48k",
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
    }
    if nb_name == "batch":
        c1_src = _cell_src(nb, 1)
        c1_tree = ast.parse(c1_src, filename="batch:cell1")
        c1_classes = [
            n
            for n in c1_tree.body
            if isinstance(n, ast.ClassDef) and n.name in {"StructuralJobError", "JobAbortedByFenceOrCancel"}
        ]
        exec(compile(ast.Module(body=c1_classes, type_ignores=[]), "batch:cell1", "exec"), ns)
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
    truncate_bytes: int = 0,
) -> Path:
    """Writes a real 16-bit PCM RIFF WAV directly using numpy + struct."""
    t = np.arange(num_samples, dtype=np.float64) / float(sample_rate)
    wave_1d = np.clip(amplitude * np.sin(2.0 * math.pi * freq_hz * t), -0.99, 0.99)
    pcm_i16 = (wave_1d * 32767.0).astype(np.int16)
    if channels > 1:
        interleaved = np.repeat(pcm_i16[:, None], channels, axis=1).reshape(-1)
    else:
        interleaved = pcm_i16
    data_bytes = interleaved.tobytes()
    block_align = channels * 2
    byte_rate = sample_rate * block_align
    fmt_chunk = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, channels, sample_rate, byte_rate, block_align, 16)
    data_hdr = struct.pack("<4sI", b"data", len(data_bytes))
    riff_size = 4 + len(fmt_chunk) + len(data_hdr) + len(data_bytes)
    payload = struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE") + fmt_chunk + data_hdr + data_bytes
    if truncate_bytes > 0:
        payload = payload[:-truncate_bytes]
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
    audio_sr: int = 48000,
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
    """
    Minimal GCS stub implementing ONLY `head_object`, `download_to_path`, and `upload_file`
    (NO `get_json` / `put_json` — mirrors test_fs042_part3 `_InMemoryGCSClient`), PLUS Cell 1's
    exact `st_size == expected_size` short-circuit in `download_to_path` to prove M-02 safety!
    """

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


@contextmanager
def _prepend_path(bin_dir: Path) -> Iterator[None]:
    old_path = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{old_path}"
    try:
        yield
    finally:
        os.environ["PATH"] = old_path


def _write_executable(path: Path, script: str) -> Path:
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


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

        # Episode notebooks Cell 4 exact 29 nodes + --cache-none, Engine Cell 3 boot-skip, stitcher AST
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

            ns = _extract_c5_fs043_ns(nb_name)
            self.assertEqual(ns["STANDALONE_AUDIO_TOKENS_BY_FRAMES"], DOMAIN_STANDALONE_TOK)
            self.assertEqual(ns["CHAINED_AUDIO_TOKENS_BY_FRAMES"], DOMAIN_CHAINED_TOK)
            for idx in (1, 10, 105):
                for is_term in (False, True):
                    for draft in (False, True):
                        self.assertEqual(
                            ns["relay_checkpoint_paths"](idx, is_terminal=is_term, draft=draft),
                            domain_relay_checkpoint_paths(idx, is_terminal=is_term, draft=draft),
                        )

        eng_c3 = _cell_src(_load_nb("engine"), 3)
        self.assertIn("all_clips_dialogue_locked", eng_c3)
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
    # T2. Preflight Staging & Exact Sample Integrity Gate (§6.1, EC-14, M-02)
    # ------------------------------------------------------------------
    def test_t2_preflight_sample_gate_and_same_size_cache_bust(self) -> None:
        wav_dir = self.tmp_root / "t2_wavs"
        h1 = "a" * 64
        h2 = "b" * 64

        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs043_ns(nb_name)
                expected_exc = ns["StructuralJobError"] if nb_name == "batch" else RuntimeError

                def _assert_mismatch(fn, *args, **kwargs) -> None:
                    with self.assertRaises(expected_exc) as ctx:
                        fn(*args, **kwargs)
                    if nb_name == "batch":
                        self.assertEqual(ctx.exception.code, "DIALOGUE_GUIDE_SAMPLE_MISMATCH")
                    else:
                        self.assertIn("DIALOGUE_GUIDE_SAMPLE_MISMATCH", str(ctx.exception))

                # Exact pass on every standalone tier (124/243/362) and chained tier (102/153/204/255/306)
                for nf, tok in DOMAIN_STANDALONE_TOK.items():
                    g_p = _write_pcm_wav(wav_dir / f"s_{nf}_g.wav", sample_rate=32000, channels=2, num_samples=tok * 800)
                    m_p = _write_pcm_wav(wav_dir / f"s_{nf}_m.wav", sample_rate=48000, channels=2, num_samples=tok * 1200)
                    clip = {
                        "clip_index": 1,
                        "num_frames": nf,
                        "dialogue_track": {
                            "mode": "voice_studio_locked",
                            "target_frame_count": nf,
                            "target_audio_tokens": tok,
                            "assembled_guide_32k_gcs_path": f"channels/c/episodes/e/dialogue/s_{nf}_g.wav",
                            "assembled_master_48k_gcs_path": f"channels/c/episodes/e/dialogue/s_{nf}_m.wav",
                            "assembled_guide_sample_count": tok * 800,
                            "assembled_master_sample_count": tok * 1200,
                            "dialogue_track_hash": h1,
                        },
                    }
                    spec = ns["resolve_clip_dialogue_spec"](clip, num_frames=nf, chain_from_previous=False)
                    self.assertEqual(spec["guide_frame_idx"], 0)
                    self.assertEqual(spec["expected_guide_samples"], tok * 800)
                    self.assertEqual(spec["expected_master_samples"], tok * 1200)
                    verified = ns["verify_dialogue_wav_pair"](g_p, m_p, expected_audio_tokens=tok, clip_index=1)
                    self.assertEqual(verified["guide"]["sample_count"], tok * 800)
                    self.assertEqual(verified["master"]["sample_count"], tok * 1200)

                for ext, tok in DOMAIN_CHAINED_TOK.items():
                    g_p = _write_pcm_wav(wav_dir / f"c_{ext}_g.wav", sample_rate=32000, channels=2, num_samples=tok * 800)
                    m_p = _write_pcm_wav(wav_dir / f"c_{ext}_m.wav", sample_rate=48000, channels=2, num_samples=tok * 1200)
                    cont = {"overlap_frames": 39, "extension_frames": ext, "window_frames": 39 + ext}
                    clip = {
                        "clip_index": 2,
                        "num_frames": 243,
                        "chain_from_previous": True,
                        "continuation": cont,
                        "dialogue_track": {
                            "mode": "voice_studio_locked",
                            "target_frame_count": ext,
                            "target_audio_tokens": tok,
                            "assembled_guide_32k_gcs_path": f"channels/c/episodes/e/dialogue/c_{ext}_g.wav",
                            "assembled_master_48k_gcs_path": f"channels/c/episodes/e/dialogue/c_{ext}_m.wav",
                            "dialogue_track_hash": h1,
                        },
                    }
                    spec = ns["resolve_clip_dialogue_spec"](clip, num_frames=243, chain_from_previous=True, continuation=cont)
                    self.assertEqual(spec["guide_frame_idx"], 39)
                    verified = ns["verify_dialogue_wav_pair"](g_p, m_p, expected_audio_tokens=tok, clip_index=2)
                    self.assertEqual(verified["guide"]["sample_count"], tok * 800)

                # Fail-fast EC-14 cases on 124f (207 tokens -> 165,600 guide / 248,400 master)
                good_g = wav_dir / "s_124_g.wav"
                good_m = wav_dir / "s_124_m.wav"
                bad_sr_g = _write_pcm_wav(wav_dir / "bad_sr_g.wav", sample_rate=48000, channels=2, num_samples=207 * 800)
                bad_ch_g = _write_pcm_wav(wav_dir / "bad_ch_g.wav", sample_rate=32000, channels=1, num_samples=207 * 800)
                bad_off1_g = _write_pcm_wav(wav_dir / "bad_off1_g.wav", sample_rate=32000, channels=2, num_samples=207 * 800 + 1)
                bad_m_len = _write_pcm_wav(wav_dir / "bad_m_len.wav", sample_rate=48000, channels=2, num_samples=207 * 1200 - 12)
                trunc_g = _write_pcm_wav(wav_dir / "trunc_g.wav", sample_rate=32000, channels=2, num_samples=207 * 800, truncate_bytes=64)

                _assert_mismatch(ns["verify_dialogue_wav_pair"], bad_sr_g, good_m, expected_audio_tokens=207, clip_index=1)
                _assert_mismatch(ns["verify_dialogue_wav_pair"], bad_ch_g, good_m, expected_audio_tokens=207, clip_index=1)
                _assert_mismatch(ns["verify_dialogue_wav_pair"], bad_off1_g, good_m, expected_audio_tokens=207, clip_index=1)
                _assert_mismatch(ns["verify_dialogue_wav_pair"], good_g, bad_m_len, expected_audio_tokens=207, clip_index=1)
                _assert_mismatch(ns["verify_dialogue_wav_pair"], trunc_g, good_m, expected_audio_tokens=207, clip_index=1)

                # Missing GCS object fail-fast
                gcs = _SizeCachingInMemoryGCSClient()
                cache_dir = self.tmp_root / f"t2_cache_{nb_name}"
                spec_h1 = {
                    "target_audio_tokens": 405,
                    "guide_gcs_path": "channels/c/episodes/e/dialogue/clip_01_guide_32k.wav",
                    "master_gcs_path": "channels/c/episodes/e/dialogue/clip_01_master_48k.wav",
                    "dialogue_track_hash": h1,
                }
                _assert_mismatch(ns["download_dialogue_wav_pair_hash_scoped"], gcs, spec_h1, cache_root=cache_dir, clip_index=1)

                # M-02 Same-size edited WAV cache-busting proof (bit-identical 1,296,044 B / 1,944,044 B files!)
                g_v1 = _write_pcm_wav(wav_dir / f"{nb_name}_243_g1.wav", sample_rate=32000, channels=2, num_samples=405 * 800, freq_hz=440.0)
                m_v1 = _write_pcm_wav(wav_dir / f"{nb_name}_243_m1.wav", sample_rate=48000, channels=2, num_samples=405 * 1200, freq_hz=440.0)
                g_v2 = _write_pcm_wav(wav_dir / f"{nb_name}_243_g2.wav", sample_rate=32000, channels=2, num_samples=405 * 800, freq_hz=990.0)
                m_v2 = _write_pcm_wav(wav_dir / f"{nb_name}_243_m2.wav", sample_rate=48000, channels=2, num_samples=405 * 1200, freq_hz=990.0)
                self.assertEqual(g_v1.stat().st_size, 1296044)
                self.assertEqual(g_v2.stat().st_size, 1296044)
                self.assertEqual(m_v1.stat().st_size, 1944044)
                self.assertEqual(m_v2.stat().st_size, 1944044)

                gcs.put_file(spec_h1["guide_gcs_path"], g_v1)
                gcs.put_file(spec_h1["master_gcs_path"], m_v1)
                lg1, lm1 = ns["download_dialogue_wav_pair_hash_scoped"](gcs, spec_h1, cache_root=cache_dir, clip_index=1)

                # Operator edits dialogue -> SAME GCS path & SAME byte size, NEW dialogue_track_hash H2
                gcs.put_file(spec_h1["guide_gcs_path"], g_v2)
                gcs.put_file(spec_h1["master_gcs_path"], m_v2)
                spec_h2 = dict(spec_h1, dialogue_track_hash=h2)
                lg2, lm2 = ns["download_dialogue_wav_pair_hash_scoped"](gcs, spec_h2, cache_root=cache_dir, clip_index=1)

                self.assertNotEqual(lg1, lg2)
                self.assertNotEqual(lm1, lm2)
                self.assertEqual(lg1.read_bytes(), g_v1.read_bytes())
                self.assertEqual(lg2.read_bytes(), g_v2.read_bytes())
                self.assertNotEqual(lg1.read_bytes(), lg2.read_bytes())
                self.assertEqual(lm2.read_bytes(), m_v2.read_bytes())

    # ------------------------------------------------------------------
    # T3. ComfyUI Audio-Guided Graph Contract (All 3 Notebooks, 4 Roles)
    # ------------------------------------------------------------------
    def test_t3_audio_guided_graphs_all_notebooks_and_roles(self) -> None:
        base_prompt = (
            "subject_definitions:\n<Subject 1> from <Picture 1>.\n\n"
            "summary:\n[reference generation] r34l1sm Hero speaks clearly.\n\n"
            "detailed_description:\n[Shot 1] <Subject 1> (S1): <d>[English] Hello world.</d>"
        )
        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                dl_calls: List[tuple] = []

                def _track_dl(*args, **kwargs):
                    dl_calls.append(args)
                    return "/tmp/mock.safetensors"

                ns = _extract_c5_fs043_ns(nb_name, extra_globals={"download_hf_weight": _track_dl})
                relay_fn = ns[{
                    "engine": "build_realism_relay_clip_graph",
                    "turbo8": "build_turbo8_relay_clip_graph",
                    "batch": "build_episode_relay_clip_graph",
                }[nb_name]]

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
                        kwargs.update(steps=20, realism_strength=0.75, video_crf=14.0, use_realism_lora=use_realism_lora)
                    elif nb_name == "batch":
                        kwargs.update(
                            use_turbo=use_turbo,
                            steps=8 if use_turbo else 20,
                            realism_strength=0.75,
                            video_crf=14.0,
                            use_realism_lora=use_realism_lora,
                        )
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        g, out_nodes = relay_fn(**kwargs)
                    return g, out_nodes, buf.getvalue()

                # 1. Standalone (`unchained`) with legacy ref_audios + start/end visual guides + Realism requested
                dl_calls.clear()
                standalone_clip = {
                    "clip_index": 1,
                    "prompt": base_prompt,
                    "ref_image_names": ["pic1.jpg", "pic2.jpg"],
                    "ref_audio_names": ["legacy_voice_1.wav"],  # MUST be omitted (EC-09)
                    "num_frames": 243,
                    "seed": 4242,
                    "ref_guides": [(0, 0), (1, -1)],
                    "dialogue_guide_audio_name": "guide_c01.wav",
                    "hard_audio_mask_image_name": "hard_mask_c01.png",
                    "dialogue_guide_frame_idx": 0,
                }
                g_s, out_s, logs_s = _build(standalone_clip, "unchained", use_turbo=False, use_realism_lora=True)
                self.assertEqual(out_s["video"], "15")
                # EC-09: zero ref_audios on node "6" and no legacy LoadAudio "200"
                self.assertFalse(any(k.startswith("ref_audios.") for k in g_s["6"]["inputs"]))
                self.assertNotIn("200", g_s)
                # FS-046 §4: Hard Audio Latent Lock (ZERO soft MiniMaxH3AddGuide(audio=...))
                self.assertEqual(
                    [n for n in g_s.values() if n.get("class_type") == "MiniMaxH3AddGuide" and "audio" in n.get("inputs", {})],
                    [],
                )
                self.assertEqual(g_s["250"]["class_type"], "LoadAudio")
                self.assertEqual(g_s["250"]["inputs"]["audio"], "guide_c01.wav")
                self.assertEqual(g_s["251"]["class_type"], "VAEEncodeAudio")
                self.assertEqual(g_s["251"]["inputs"]["audio"], ["250", 0])
                self.assertEqual(g_s["251"]["inputs"]["vae"], ["4", 0])
                self.assertEqual(g_s["252"]["class_type"], "LoadImage")
                self.assertEqual(g_s["252"]["inputs"]["image"], "hard_mask_c01.png")
                self.assertEqual(g_s["253"]["class_type"], "ImageToMask")
                self.assertEqual(g_s["253"]["inputs"]["channel"], "red")
                self.assertEqual(g_s["254"]["class_type"], "SetLatentNoiseMask")
                self.assertEqual(g_s["254"]["inputs"]["samples"], ["251", 0])
                self.assertEqual(g_s["254"]["inputs"]["mask"], ["253", 0])
                self.assertEqual(g_s["255"]["class_type"], "LTXVSeparateAVLatent")
                self.assertEqual(g_s["255"]["inputs"]["av_latent"], ["6", 1])
                self.assertEqual(g_s["256"]["class_type"], "LTXVConcatAVLatent")
                self.assertEqual(g_s["256"]["inputs"]["video_latent"], ["255", 0])
                self.assertEqual(g_s["256"]["inputs"]["audio_latent"], ["254", 0])
                self.assertEqual(g_s["11"]["inputs"]["latent_image"], ["256", 0])
                # Visual guides "300" and "301" preserved cleanly on positive conditioning
                self.assertEqual(g_s["300"]["inputs"]["frame_idx"], 0)
                self.assertEqual(g_s["301"]["inputs"]["frame_idx"], -1)
                self.assertEqual(g_s["7"]["inputs"]["conditioning"], ["301", 0])
                # EC-15 & scheduler checks
                self.assertNotIn("17", g_s)
                self.assertEqual(g_s["18"]["class_type"], "MiniMaxH3SigmaShift")
                self.assertNotIn("r34l1sm", g_s["6"]["inputs"]["prompt"].lower())
                self.assertEqual(g_s["9"]["inputs"]["scheduler"], "simple")
                if nb_name in ("engine", "batch"):
                    self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", logs_s)
                    self.assertEqual(dl_calls, [])
                    self.assertEqual(g_s["18"]["inputs"]["shift_video"], 12.0)
                    self.assertEqual(g_s["18"]["inputs"]["shift_audio"], 3.0)
                else:
                    self.assertIn("5", g_s)
                    self.assertEqual(g_s["5"]["class_type"], "LoraLoaderModelOnly")

                # Batch Turbo8 mode keeps Turbo8 LoRA + 8 steps + simple scheduler + zero Realism + Hard Lock
                if nb_name == "batch":
                    dl_calls.clear()
                    g_bt, _, _ = _build(standalone_clip, "unchained", use_turbo=True, use_realism_lora=True)
                    self.assertIn("5", g_bt)
                    self.assertNotIn("17", g_bt)
                    self.assertEqual(g_bt["9"]["inputs"]["steps"], 8)
                    self.assertEqual(g_bt["9"]["inputs"]["scheduler"], "simple")
                    self.assertEqual(g_bt["254"]["class_type"], "SetLatentNoiseMask")
                    self.assertEqual(g_bt["11"]["inputs"]["latent_image"], ["256", 0])

                # 2. Chained roles (`chain_root`, `chain_interior`, `chain_terminal`) — FS-046 Hard Lock + 65-token tail
                for role, exp_fidx, has_tail in (
                    ("chain_root", 0, True),
                    ("chain_interior", 39, True),
                    ("chain_terminal", 39, False),
                ):
                    dl_calls.clear()
                    cont = None if role == "chain_root" else {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}
                    guides = [(0, 0), (1, -1)] if role == "chain_root" else [(0, 87), (1, -1)]
                    cl = {
                        "clip_index": 1 if role == "chain_root" else (2 if role == "chain_interior" else 3),
                        "prompt": base_prompt,
                        "ref_image_names": ["pic1.jpg", "pic2.jpg"],
                        "ref_audio_names": ["legacy_ref.wav"],
                        "num_frames": 124,
                        "seed": 4242,
                        "continuation": cont,
                        "ref_guides": guides,
                        "dialogue_guide_audio_name": f"guide_{role}.wav",
                        "hard_audio_mask_image_name": f"mask_{role}.png",
                        "dialogue_guide_frame_idx": exp_fidx,
                    }
                    g_r, out_r, logs_r = _build(cl, role, use_turbo=False, use_realism_lora=True)

                    ref2va = next(n for n in g_r.values() if n["class_type"] == "MiniMaxH3ReferenceToVideo")
                    self.assertFalse(any(k.startswith("ref_audios.") for k in ref2va["inputs"]))
                    self.assertNotIn("17", g_r)
                    self.assertNotIn("r34l1sm", ref2va["inputs"]["prompt"].lower())
                    sched = next(n for n in g_r.values() if n["class_type"] == "BasicScheduler")
                    self.assertEqual(sched["inputs"]["scheduler"], "simple")
                    if nb_name in ("engine", "batch"):
                        self.assertIn("DIALOGUE_LOCK_REALISM_LORA_BYPASSED", logs_r)
                        self.assertEqual(dl_calls, [])

                    # ZERO soft MiniMaxH3AddGuide(audio=...) — replaced by Hard Audio Latent Lock!
                    aud_guides = [
                        (nid, n)
                        for nid, n in g_r.items()
                        if n["class_type"] == "MiniMaxH3AddGuide" and "audio" in n["inputs"]
                    ]
                    self.assertEqual(aud_guides, [])

                    enc_nodes = [(nid, n) for nid, n in g_r.items() if n["class_type"] == "VAEEncodeAudio"]
                    set_msk_nodes = [(nid, n) for nid, n in g_r.items() if n["class_type"] == "SetLatentNoiseMask"]
                    self.assertEqual(len(enc_nodes), 1)
                    self.assertEqual(len(set_msk_nodes), 1)
                    enc_id, enc_node = enc_nodes[0]
                    msk_id, msk_node = set_msk_nodes[0]
                    self.assertEqual(enc_node["inputs"]["vae"], ["4", 0])
                    self.assertEqual(msk_node["inputs"]["samples"], [enc_id, 0])
                    sampler_node = next(n for n in g_r.values() if n["class_type"] == "SamplerCustomAdvanced")
                    cat_id = sampler_node["inputs"]["latent_image"][0]
                    self.assertEqual(g_r[cat_id]["class_type"], "LTXVConcatAVLatent")
                    self.assertEqual(g_r[cat_id]["inputs"]["audio_latent"], [msk_id, 0])

                    guider = next(n for n in g_r.values() if n["class_type"] == "BasicGuider")
                    if role != "chain_root":
                        tail_id, _ = next(
                            (nid, n) for nid, n in g_r.items() if n["class_type"] == "MiniMaxH3LatentTailGuide"
                        )
                        self.assertEqual(guider["inputs"]["conditioning"], [tail_id, 0])

                    # §6.2 #4: 65-token latent audio tail preserved on chain_root & chain_interior
                    if has_tail:
                        self.assertIsNotNone(out_r["tail_audio"])
                        ta_save = g_r[out_r["tail_audio"]]
                        self.assertEqual(ta_save["class_type"], "SaveLatent")
                        ta_cut = g_r[ta_save["inputs"]["samples"][0]]
                        self.assertEqual(ta_cut["class_type"], "LatentCut")
                        self.assertEqual(ta_cut["inputs"]["dim"], "x")
                        self.assertEqual(ta_cut["inputs"]["index"], -65)
                        self.assertEqual(ta_cut["inputs"]["amount"], 65)
                    else:
                        self.assertIsNone(out_r["tail_audio"])

                # Fail-fast on conflicting frame_idx < 39 on continuation or != 0 on chain_root/unchained
                bad_cont_clip = {
                    "clip_index": 2,
                    "prompt": base_prompt,
                    "ref_image_names": ["pic1.jpg"],
                    "num_frames": 124,
                    "seed": 4242,
                    "continuation": {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141},
                    "dialogue_guide_audio_name": "guide.wav",
                    "hard_audio_mask_image_name": "mask.png",
                    "dialogue_guide_frame_idx": 12,
                }
                with self.assertRaises(ValueError) as bad_ctx:
                    _build(bad_cont_clip, "chain_interior", use_turbo=False, use_realism_lora=False)
                self.assertIn("DIALOGUE_GUIDE_FRAME_IDX_CONFLICT", str(bad_ctx.exception))

    # ------------------------------------------------------------------
    # T4. relay_meta.json & dialogue_track_hash Selective Invalidation (EC-12)
    # ------------------------------------------------------------------
    def test_t4_relay_meta_and_hash_invalidation_state_machine(self) -> None:
        h_a = "1" * 64
        h_b = "2" * 64
        h_c_old = "3" * 64
        h_c_new = "4" * 64

        # Pre-synthesize shared small fixtures once
        fix_dir = self.tmp_root / "t4_fixtures"
        mp4_48 = _synth_av_mp4(fix_dir / "c_48k.mp4", num_frames=124, width=128, height=96, audio_sr=48000)
        mp4_32 = _synth_av_mp4(fix_dir / "c_32k.mp4", num_frames=124, width=128, height=96, audio_sr=32000)
        vid_root = _synth_video_only_mp4(fix_dir / "v_root.mp4", num_frames=119, width=128, height=96)
        vid_int = _synth_video_only_mp4(fix_dir / "v_int.mp4", num_frames=102, width=128, height=96)
        vid_term = _synth_video_only_mp4(fix_dir / "v_term.mp4", num_frames=107, width=128, height=96)
        flac_root_48 = _synth_flac_audio(fix_dir / "a_root_48.flac", num_samples=207 * 1200, sample_rate=48000)
        flac_ext_48 = _synth_flac_audio(fix_dir / "a_ext_48.flac", num_samples=170 * 1200, sample_rate=48000)
        flac_root_32 = _synth_flac_audio(fix_dir / "a_root_32.flac", num_samples=207 * 800, sample_rate=32000)
        flac_ext_32 = _synth_flac_audio(fix_dir / "a_ext_32.flac", num_samples=170 * 800, sample_rate=32000)
        lat_v = _write_fake_safetensors_latent(fix_dir / "tv.latent", shape=(1, 24, 12, 96 // 16, 128 // 16))
        lat_a = _write_fake_safetensors_latent(fix_dir / "ta.latent", shape=(1, 32, 2, 65))

        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs043_ns(nb_name)
                draft = (nb_name == "turbo8")
                ep_prefix = f"channels/test/episodes/ep_t4_{nb_name}"
                ep_dir = self.tmp_root / f"t4_run_{nb_name}"
                gcs = _SizeCachingInMemoryGCSClient()

                # --- Part A: Standalone clip hash matching, invalidation, and 32k -> 48k upgrade ---
                s_fname = "draft_clip_01.mp4" if draft else "clip_01.mp4"
                s_gcs = f"{ep_prefix}/{s_fname}"
                s_local = ep_dir / s_fname
                gcs.put_file(s_gcs, mp4_48)
                meta = {"schema_version": "1.0", "clips": {}}
                ns["record_clip_relay_meta"](
                    meta,
                    clip_index=1,
                    segment_kind="single",
                    relay_role="unchained",
                    dialogue_track_hash=h_a,
                    audio_sample_rate=48000,
                    target_audio_tokens=207,
                    episode_dir=ep_dir,
                    ep_gcs_prefix=ep_prefix,
                    gcs_client=gcs,
                    draft=draft,
                )
                clip_dlg_a = {"clip_index": 1, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_a}}
                ok1, reason1 = ns["should_reuse_standalone_clip_checkpoint"](
                    clip_dlg_a,
                    clip_index=1,
                    target_path=s_local,
                    seg_gcs_path=s_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=True,
                    draft=draft,
                    reroll_clip=0,
                    expected_width=128 if draft else None,
                    expected_height=96 if draft else None,
                )
                self.assertTrue(ok1)
                self.assertEqual(reason1, "crash_resume")

                # Changed hash invalidates clip and unlinks local
                clip_dlg_b = {"clip_index": 1, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_b}}
                ok2, reason2 = ns["should_reuse_standalone_clip_checkpoint"](
                    clip_dlg_b,
                    clip_index=1,
                    target_path=s_local,
                    seg_gcs_path=s_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=True,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertFalse(ok2)
                self.assertIn("dialogue_hash_mismatch", reason2)
                self.assertFalse(s_local.exists())

                # Removed dialogue lock invalidates clip
                ok3, reason3 = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 1},
                    clip_index=1,
                    target_path=s_local,
                    seg_gcs_path=s_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=True,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertFalse(ok3)
                self.assertIn("dialogue_lock_removed", reason3)

                # Cached 32 kHz non-dialogue clip inside a mixed episode transparently upgrades to 48 kHz
                s2_fname = "draft_clip_02.mp4" if draft else "clip_02.mp4"
                s2_gcs = f"{ep_prefix}/{s2_fname}"
                s2_local = ep_dir / s2_fname
                gcs.put_file(s2_gcs, mp4_32)
                ok4, reason4 = ns["should_reuse_standalone_clip_checkpoint"](
                    {"clip_index": 2},
                    clip_index=2,
                    target_path=s2_local,
                    seg_gcs_path=s2_gcs,
                    relay_meta=meta,
                    gcs_client=gcs,
                    episode_has_dialogue_lock=True,
                    draft=draft,
                    reroll_clip=0,
                    ep_gcs_prefix=ep_prefix,
                    episode_dir=ep_dir,
                )
                self.assertTrue(ok4)
                self.assertEqual(reason4, "crash_resume_upsampled_48k")
                pr_up = _ffprobe_streams(s2_local)
                self.assertEqual(int(pr_up["audio"]["sample_rate"]), 48000)

                # --- Part B: 5-clip continuous chain (C1..C5) selective invalidation (EC-12) ---
                def _make_chain_seg(c3_hash: str) -> dict:
                    c_list = [
                        {"clip_index": 1, "num_frames": 124, "chain_from_previous": False, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_a}},
                        {"clip_index": 2, "num_frames": 124, "chain_from_previous": True, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_b}},
                        {"clip_index": 3, "num_frames": 124, "chain_from_previous": True, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": c3_hash}},
                        {"clip_index": 4, "num_frames": 124, "chain_from_previous": True},
                        {"clip_index": 5, "num_frames": 124, "chain_from_previous": True},
                    ]
                    return ns["partition_episode_render_segments"](c_list, allow_legacy_overlap=False)[0]

                chain_dir = self.tmp_root / f"t4_chain_{nb_name}"
                chain_prefix = f"channels/test/episodes/ep_chain_{nb_name}"
                gcs_c = _SizeCachingInMemoryGCSClient()
                seg_orig = _make_chain_seg(h_c_old)
                seg_fname = seg_orig["draft_checkpoint_filename"] if draft else seg_orig["checkpoint_filename"]
                gcs_c.put_file(f"{chain_prefix}/{seg_fname}", mp4_48)

                meta_c = {"schema_version": "1.0", "clips": {}}
                for idx, (vh, ah, dh, is_term) in enumerate(
                    [
                        (vid_root, flac_root_48, h_a, False),
                        (vid_int, flac_ext_48, h_b, False),
                        (vid_int, flac_ext_48, h_c_old, False),
                        (vid_int, flac_ext_48, None, False),
                        (vid_term, flac_ext_48, None, True),
                    ],
                    start=1,
                ):
                    rp = ns["relay_checkpoint_paths"](idx, is_terminal=is_term, draft=draft)
                    gcs_c.put_file(f"{chain_prefix}/{rp['video']}", vh)
                    gcs_c.put_file(f"{chain_prefix}/{rp['audio']}", ah)
                    if not is_term:
                        gcs_c.put_file(f"{chain_prefix}/{rp['tail_video']}", lat_v)
                        gcs_c.put_file(f"{chain_prefix}/{rp['tail_audio']}", lat_a)
                    ns["record_clip_relay_meta"](
                        meta_c,
                        clip_index=idx,
                        segment_kind="chain",
                        relay_role="chain_root" if idx == 1 else ("chain_terminal" if is_term else "chain_interior"),
                        dialogue_track_hash=dh,
                        audio_sample_rate=48000,
                        episode_dir=chain_dir,
                        ep_gcs_prefix=chain_prefix,
                        gcs_client=gcs_c,
                        draft=draft,
                    )

                # All 5 match -> skip_assembled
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
                self.assertEqual(p_skip["audio_sample_rate"], 48000)

                # Edit C3 hash -> invalidates C3..C5 while preserving C1..C2 (both reroll=0 and reroll=3 and reroll=4!)
                seg_edited = _make_chain_seg(h_c_new)
                for rr in (0, 3, 4):
                    p_inv = ns["resolve_relay_chain_execution_plan"](
                        seg_edited,
                        episode_dir=chain_dir,
                        ep_gcs_prefix=chain_prefix,
                        gcs_client=gcs_c,
                        width=128,
                        height=96,
                        draft=draft,
                        reroll_clip=rr,
                    )
                    self.assertEqual(p_inv["action"], "render_from")
                    self.assertEqual(p_inv["resume_pos"], 2)
                    self.assertEqual([vp["clip_index"] for vp in p_inv["verified_parts"]], [1, 2])
                    if rr == 3:
                        self.assertEqual(p_inv["reason"], "reroll_clip_3")
                    else:
                        self.assertIn("dialogue_track_hash_changed", p_inv["reason"])

                # --- Part C: Mixed chain transparent 32k -> 48k upgrade for cached non-dialogue C1..C2 + EC-07 ---
                mix_dir = self.tmp_root / f"t4_mix_{nb_name}"
                mix_prefix = f"channels/test/episodes/ep_mix_{nb_name}"
                gcs_m = _SizeCachingInMemoryGCSClient()
                mix_clips = [
                    {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                    {"clip_index": 2, "num_frames": 124, "chain_from_previous": True},
                    {"clip_index": 3, "num_frames": 124, "chain_from_previous": True, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_c_new}},
                ]
                seg_mix = ns["partition_episode_render_segments"](mix_clips, allow_legacy_overlap=False)[0]
                for idx, (vh, ah) in ((1, (vid_root, flac_root_32)), (2, (vid_int, flac_ext_32))):
                    rp = ns["relay_checkpoint_paths"](idx, is_terminal=False, draft=draft)
                    gcs_m.put_file(f"{mix_prefix}/{rp['video']}", vh)
                    gcs_m.put_file(f"{mix_prefix}/{rp['audio']}", ah)
                    gcs_m.put_file(f"{mix_prefix}/{rp['tail_video']}", lat_v)
                    gcs_m.put_file(f"{mix_prefix}/{rp['tail_audio']}", lat_a)

                p_mix = ns["resolve_relay_chain_execution_plan"](
                    seg_mix,
                    episode_dir=mix_dir,
                    ep_gcs_prefix=mix_prefix,
                    gcs_client=gcs_m,
                    width=128,
                    height=96,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertEqual(p_mix["action"], "render_from")
                self.assertEqual(p_mix["resume_pos"], 2)
                self.assertEqual([vp["clip_index"] for vp in p_mix["verified_parts"]], [1, 2])
                for vp in p_mix["verified_parts"]:
                    ok48, meta48 = ns["verify_relay_audio_part"](
                        vp["audio_path"],
                        expected_samples=vp["expected_samples_48k"],
                        sample_rate=48000,
                        channels=2,
                        sample_tolerance=0,
                    )
                    self.assertTrue(ok48, f"Expected transparent 48 kHz upgrade: {meta48}")

                # Corrupt C2 audio triggers EC-07 backward recovery to pos=1 (never silently upgraded!)
                rp2 = ns["relay_checkpoint_paths"](2, is_terminal=False, draft=draft)
                gcs_m.put_bytes(f"{mix_prefix}/{rp2['audio']}", b"not-a-valid-flac")
                if (mix_dir / rp2["audio"]).exists():
                    (mix_dir / rp2["audio"]).unlink()
                p_corrupt = ns["resolve_relay_chain_execution_plan"](
                    seg_mix,
                    episode_dir=mix_dir,
                    ep_gcs_prefix=mix_prefix,
                    gcs_client=gcs_m,
                    width=128,
                    height=96,
                    draft=draft,
                    reroll_clip=0,
                )
                self.assertEqual(p_corrupt["resume_pos"], 1)
                self.assertEqual([vp["clip_index"] for vp in p_corrupt["verified_parts"]], [1])

    # ------------------------------------------------------------------
    # T5. Real FFmpeg Pristine 48 kHz Substitution, Chained Relay & Turbo8 Concat
    # ------------------------------------------------------------------
    def test_t5_real_ffmpeg_48k_substitution_relay_and_turbo8_concat(self) -> None:
        t5_dir = self.tmp_root / "t5_dsp"
        # Fake ComfyUI 32 kHz BigVGAN clip with 440 Hz tone
        raw_comfy_mp4 = _synth_av_mp4(t5_dir / "comfy_raw_32k.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=440.0, amplitude=0.25)
        # Pristine 48 kHz Voice Studio master WAV with 1000 Hz tone (207 * 1200 = 248,400 samples)
        master_wav = _write_pcm_wav(t5_dir / "master_48k.wav", sample_rate=48000, channels=2, num_samples=207 * 1200, freq_hz=1000.0, amplitude=0.25)

        for nb_name in EPISODE_NBS:
            with self.subTest(notebook=nb_name):
                ns = _extract_c5_fs043_ns(nb_name)
                remux_out = t5_dir / f"{nb_name}_remuxed.mp4"
                rcpt = ns["remux_standalone_clip_with_master_audio"](
                    raw_comfy_mp4,
                    master_wav,
                    remux_out,
                    expected_audio_samples=207 * 1200,
                )
                self.assertEqual(rcpt["sample_rate"], 48000)
                self.assertEqual(rcpt["channels"], 2)
                self.assertLessEqual(rcpt["av_duration_delta_sec"], 0.10)

                # FFT proof: 1000 Hz pristine master present, 440 Hz fake BigVGAN completely gone (ZERO blending!)
                pcm = _decode_stereo_f32_pcm(remux_out, sr=48000)
                p_1000 = _band_power_db(pcm, 0.5, 4.5, 1000.0)
                p_440 = _band_power_db(pcm, 0.5, 4.5, 440.0)
                self.assertGreater(p_1000, -20.0)
                self.assertLess(p_440, p_1000 - 40.0, f"Detected BigVGAN bleed! p1000={p_1000:.2f}dB, p440={p_440:.2f}dB")

                # 3-clip mixed 39f/51m relay chain (124f dialogue root + 102f non-verbal 32k->48k + 102f dialogue terminal = 328f)
                v1 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v1.mp4", num_frames=119, width=160, height=120)
                v2 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v2.mp4", num_frames=102, width=160, height=120)
                v3 = _synth_video_only_mp4(t5_dir / f"{nb_name}_v3.mp4", num_frames=107, width=160, height=120)
                f1 = t5_dir / f"{nb_name}_f1.flac"
                ns["encode_master_wav_to_relay_flac"](master_wav, f1, expected_samples=207 * 1200)
                raw_32_c2 = _synth_flac_audio(t5_dir / f"{nb_name}_raw32_c2.flac", num_samples=170 * 800, freq_hz=330, sample_rate=32000)
                f2 = t5_dir / f"{nb_name}_f2.flac"
                ns["resample_relay_flac_to_48k"](raw_32_c2, f2, expected_samples_48k=170 * 1200)
                m3_wav = _write_pcm_wav(t5_dir / f"{nb_name}_m3.wav", sample_rate=48000, channels=2, num_samples=170 * 1200, freq_hz=1200.0)
                f3 = t5_dir / f"{nb_name}_f3.flac"
                ns["encode_master_wav_to_relay_flac"](m3_wav, f3, expected_samples=170 * 1200)

                chain_out = t5_dir / f"{nb_name}_chain_01_to_03.mp4"
                asm = ns["assemble_relay_chain_segment"](
                    [
                        {"clip_index": 1, "video_path": str(v1), "audio_path": str(f1), "expected_frames": 119, "expected_samples": 207 * 1200, "dialogue_locked": True, "audio_sample_rate": 48000},
                        {"clip_index": 2, "video_path": str(v2), "audio_path": str(f2), "expected_frames": 102, "expected_samples": 170 * 1200, "dialogue_locked": False, "audio_sample_rate": 48000},
                        {"clip_index": 3, "video_path": str(v3), "audio_path": str(f3), "expected_frames": 107, "expected_samples": 170 * 1200, "dialogue_locked": True, "audio_sample_rate": 48000},
                    ],
                    chain_out,
                    expected_width=160,
                    expected_height=120,
                    expected_total_frames=328,
                    audio_sample_rate=48000,
                )
                self.assertEqual(asm["total_video_frames"], 328)
                self.assertEqual(asm["total_audio_samples_flac"], (207 + 170 + 170) * 1200)
                self.assertEqual(asm["expected_audio_samples"], 547 * 1200)
                self.assertEqual(asm["audio_sample_rate"], 48000)
                self.assertLessEqual(asm["av_duration_delta_sec"], 0.10)

        # Turbo8 uniform draft concat: 48k dialogue clip + cached 32k non-dialogue clip + 48k chained clip
        t8_ns = _extract_c5_fs043_ns("turbo8")
        draft_48_single = t5_dir / "turbo8_remuxed.mp4"
        draft_32_cached = _synth_av_mp4(t5_dir / "t8_cached_32k.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=520.0)
        draft_48_chain = t5_dir / "turbo8_chain_01_to_03.mp4"
        t8_concat_out = t5_dir / "t8_draft_master.mp4"
        c_res = t8_ns["concat_draft_clips_uniform"](
            [str(draft_48_single), str(draft_32_cached), str(draft_48_chain)],
            str(t8_concat_out),
            target_audio_sample_rate=48000,
        )
        self.assertEqual(c_res["sample_rate"], 48000)
        self.assertEqual(c_res["channels"], 2)
        self.assertEqual(c_res["normalized_count"], 1)
        self.assertLessEqual(c_res["av_duration_delta_sec"], 0.10)
        pr_t8 = _ffprobe_streams(t8_concat_out)
        self.assertEqual(int(pr_t8["audio"]["sample_rate"]), 48000)
        self.assertLessEqual(abs(pr_t8["a_dur"] - pr_t8["v_dur"]), 0.10)

    # ------------------------------------------------------------------
    # T6. Real Mixed-Episode Stitching, Ducking & -16.0 LUFS Mastering
    # ------------------------------------------------------------------
    def test_t6_mixed_episode_stitching_ducking_and_loudness_mastering(self) -> None:
        t6_dir = self.tmp_root / "t6_stitch"
        # Clip 1 (0.00..5.17s): standalone pristine 48 kHz dialogue-locked (~ -17 LUFS, 1000 Hz)
        c1_src = _synth_av_mp4(t6_dir / "clip_01.mp4", num_frames=124, width=160, height=120, audio_sr=48000, freq_hz=1000.0, amplitude=0.20, color="navy")
        # Clip 2 (5.17..10.33s): non-verbal 32 kHz quiet ambient (~ -56 dBFS) so music recovers to unducked level!
        c2_src = _synth_av_mp4(t6_dir / "clip_02.mp4", num_frames=124, width=160, height=120, audio_sr=32000, freq_hz=660.0, amplitude=0.001, color="darkgreen")
        # Clip 3..4 (10.33..19.75s): chained 39f/51m dialogue-locked 48 kHz (124+102 = 226f, ~ -17 LUFS, 1000 Hz)
        c34_src = _synth_av_mp4(t6_dir / "chain_03_to_04.mp4", num_frames=226, width=160, height=120, audio_sr=48000, freq_hz=1000.0, amplitude=0.20, color="maroon")
        # Continuous 220 Hz channel music bed (amplitude 0.35 -> ~ -12 dBFS before -13 dB music_gain_db)
        music_wav = _write_pcm_wav(t6_dir / "music_bed.wav", sample_rate=48000, channels=2, num_samples=48000 * 5, freq_hz=220.0, amplitude=0.35)

        h_lock = "f" * 64
        base_ep = {
            "episode_id": "ep_fs043_mixed",
            "channel_id": "knightcore",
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
                {"clip_index": 1, "num_frames": 124, "chain_from_previous": False, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_lock}},
                {"clip_index": 2, "num_frames": 124, "chain_from_previous": False},
                {"clip_index": 3, "num_frames": 124, "chain_from_previous": False, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_lock}},
                {"clip_index": 4, "num_frames": 124, "chain_from_previous": True, "continuation": {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}, "dialogue_track": {"mode": "voice_studio_locked", "dialogue_track_hash": h_lock}},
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

                    # Filtergraph & temp cleanup checks (exclude _wm_generate_bundle tail-frame pipe extraction)
                    for call in calls:
                        self.assertFalse(call["has_inline_fc"], "Inline -filter_complex is forbidden!")
                    script_calls = [c for c in calls if not c["is_probe"] and c["script_flag"] is not None]
                    self.assertEqual(len(script_calls), 2, f"Expected Pass 1 loudness + Pass 2 encode; got {len(script_calls)}")
                    for call in script_calls:
                        self.assertNotIn("amix", (call["filter_text"] or "").lower())
                        self.assertFalse(Path(call["script_path"]).exists(), "Temp ffscript leaked!")
                    final_fc = script_calls[-1]["filter_text"]
                    self.assertEqual(
                        re.findall(r"alimiter=[^;,\[]+", final_fc),
                        ["alimiter=limit=0.812831:level=false"],
                    )

                    # Final MP4 probe + real EBU R128 loudness & true-peak measurement
                    master_p = Path(res["master_path"])
                    pr = _ffprobe_streams(master_p)
                    self.assertEqual(int(pr["audio"]["sample_rate"]), 48000)
                    self.assertEqual(int(pr["audio"]["channels"]), 2)
                    self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)

                    meas_i, meas_tp = _measure_ebur128(master_p)
                    self.assertGreaterEqual(meas_i, -17.0, f"Master too quiet: {meas_i:.2f} LUFS")
                    self.assertLessEqual(meas_i, -15.0, f"Master too loud: {meas_i:.2f} LUFS")
                    self.assertLessEqual(meas_tp, -1.5, f"True peak exceeded -1.5 dBFS: {meas_tp:.2f} dBFS")

                    # Music-band (220 Hz) ducking measurement: unducked (Clip 2: 6.2..9.2s) vs ducked (Clip 1: 1.2..4.2s)
                    pcm = _decode_stereo_f32_pcm(master_p, sr=48000)
                    unducked_220 = _band_power_db(pcm, 6.2, 9.2, 220.0)
                    ducked_220 = _band_power_db(pcm, 1.2, 4.2, 220.0)
                    attenuation_db = unducked_220 - ducked_220
                    self.assertGreaterEqual(
                        attenuation_db,
                        10.0,
                        f"Speech-aware music ducking too weak ({attenuation_db:.2f} dB; expected 10-14 dB)",
                    )
                    self.assertLessEqual(
                        attenuation_db,
                        14.0,
                        f"Speech-aware music ducking too deep ({attenuation_db:.2f} dB; expected 10-14 dB)",
                    )

        # Optional Colab-parity FFmpeg 6.1.1 live test when binary is installed on host
        if FF61_BIN.is_file() and FF61_PROBE.is_file():
            with self.subTest(ffmpeg_parity="6.1.1"):
                wrap_dir = t6_dir / "ff61_bin"
                wrap_dir.mkdir(parents=True, exist_ok=True)
                _write_executable(wrap_dir / "ffmpeg", f"#!/usr/bin/env python3\nimport os, sys\nos.execv({str(FF61_BIN)!r}, [{str(FF61_BIN)!r}] + sys.argv[1:])\n")
                _write_executable(wrap_dir / "ffprobe", f"#!/usr/bin/env python3\nimport os, sys\nos.execv({str(FF61_PROBE)!r}, [{str(FF61_PROBE)!r}] + sys.argv[1:])\n")
                calls61: List[Dict[str, Any]] = []
                ns61 = _extract_stitch_isolated_ns("engine", logo_path=self.logo_path, ffmpeg_calls=calls61)
                ep61_dir = t6_dir / "run_ff61"
                ep61_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(c1_src, ep61_dir / "clip_01.mp4")
                shutil.copy2(c2_src, ep61_dir / "clip_02.mp4")
                shutil.copy2(c34_src, ep61_dir / "chain_03_to_04.mp4")
                ep61_doc = json.loads(json.dumps(base_ep))
                ep61_doc["watermark"] = {"enabled": False}
                ep61_doc["watermark_enabled"] = False
                with _prepend_path(wrap_dir):
                    res61 = ns61["stitch_episode_with_music_bed"](str(ep61_dir), ep61_doc, music_path=str(music_wav))
                self.assertEqual(res61["filter_script_flag"], "-filter_complex_script")
                meas_i61, meas_tp61 = _measure_ebur128(res61["master_path"], ffmpeg_bin=str(FF61_BIN))
                self.assertGreaterEqual(meas_i61, -17.0)
                self.assertLessEqual(meas_i61, -15.0)
                self.assertLessEqual(meas_tp61, -1.5)
                pcm61 = _decode_stereo_f32_pcm(res61["master_path"], sr=48000, ffmpeg_bin=str(FF61_BIN))
                atten61 = _band_power_db(pcm61, 6.2, 9.2, 220.0) - _band_power_db(pcm61, 1.2, 4.2, 220.0)
                self.assertGreaterEqual(atten61, 10.0)
                self.assertLessEqual(atten61, 14.0)


if __name__ == "__main__":
    unittest.main()
