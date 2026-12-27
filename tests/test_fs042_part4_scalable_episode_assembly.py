"""
Dedicated Real-FFmpeg Verification Suite for FS-042 Part 4 of 4
(Scalable 1..N Final Episode FFmpeg Assembly — §3.2 #4, §4.2, EC-10, EC-12, §7 #2):

  - T1: Static Integrity, Cap Removal & Scope Hygiene across Engine Cell[6] and Batch Cell[5]
        (valid JSON/AST, exact cell counts, empty outputs, 1..N title, zero 1..24 / amix,
        zero inline -filter_complex invocation in stitch_episode_with_music_bed, local
        tempfile/shutil imports, identical standalone watermarker across all 5 notebooks).
  - T2: 105-Clip Strict Integer Ordering (EC-10 & EC-12) & Fail-Fast Guards on Engine & Batch
        (shuffled manifests with clip_100 placed before clip_20, chain_02_to_06, chain_08_to_15,
        chain_98_to_105 / chain_101_to_105, empty clips + clip_count=105, legacy overlap_frames=22,
        and fail-fast rejections for bad/duplicate/non-contiguous indices and bad clip_count).
  - T3: Direct Single-Stage Mode (25 Unchained Segments > 24 Cap, <= 32 Threshold) Real FFmpeg
        Execution on Engine & Batch (proves cap removal, 1 FFmpeg pass, file-backed filtergraph,
        zero raw -filter_complex, |a_dur - v_dur| <= 0.10s, zero temp leaks).
  - T4: Live 36-Segment (> 32) Bounded Hierarchical Batching with Ducked Music + CRT Watermark +
        FFT Segment Ordering Proof across the 24 -> 25 Inter-Batch Boundary on Engine & Batch.
  - T5: Live 49-Segment Singleton Pass-Through ([24, 24, 1]) & Live 105-Clip Shuffled Mixed
        Episode (39 Resolved Segments, EC-10 + EC-12) with FFT Ordering Proof on Engine & Batch.
  - T6: Colab-Parity FFmpeg 6.1.1 (-threads 13, -filter_complex_script) Live 36-Segment
        Hierarchical Run + Mid-Hierarchical & Final Fail-Fast Error-Path Cleanup Verification.
"""

from __future__ import annotations

import ast
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import types
from typing import Any, Dict, Iterator, List, Optional
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.watermark import resolve_logo_asset_path

NOTEBOOK_SPECS: Dict[str, Dict[str, Any]] = {
    "engine": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Engine.ipynb",
        "expected_cells": 7,
        "wm_cell": 6,
        "stitch_cell": 6,
    },
    "batch": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb",
        "expected_cells": 6,
        "wm_cell": 1,
        "stitch_cell": 5,
    },
    "turbo8": {
        "path": REPO_ROOT / "notebooks" / "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "expected_cells": 6,
        "wm_cell": 5,
        "stitch_cell": None,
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


def _extract_func_node(nb_name: str, cell_idx: int, func_name: str) -> tuple[ast.FunctionDef, str]:
    src = _cell_src(_load_nb(nb_name), cell_idx)
    tree = ast.parse(src, filename=f"{nb_name}:cell{cell_idx}")
    lines = src.splitlines()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            return node, "\n".join(lines[node.lineno - 1 : node.end_lineno])
    raise AssertionError(f"Function {func_name} not found in {nb_name} Cell[{cell_idx}]")


def _extract_stitch_namespace(
    nb_name: str,
    *,
    logo_path: Path,
    ffmpeg_calls: List[Dict[str, Any]],
    fail_on_output_basename: Optional[str] = None,
) -> Dict[str, Any]:
    """
    AST-extract the watermark block and stitcher defs from Engine Cell[6] or Batch Cell[5]
    into a strictly isolated namespace (NO top-level tempfile/shutil injected to prove
    self-contained local imports) with a subprocess proxy recording every ffmpeg call.
    """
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
            script_flag = None
            script_path = None
            filter_text = None
            has_inline_fc = "-filter_complex" in cmd_list
            if has_inline_fc:
                idx = cmd_list.index("-filter_complex")
                filter_text = cmd_list[idx + 1]
            else:
                for flag in ("-filter_complex_script", "-/filter_complex"):
                    if flag in cmd_list:
                        idx = cmd_list.index(flag)
                        script_flag = flag
                        script_path = cmd_list[idx + 1]
                        filter_text = Path(script_path).read_text(encoding="utf-8")
                        break
            inputs: List[str] = []
            for j, tok in enumerate(cmd_list):
                if tok == "-i" and j + 1 < len(cmd_list):
                    inputs.append(cmd_list[j + 1])
            is_probe = "-h" in cmd_list and "long" in cmd_list
            out_path = cmd_list[-1] if (not is_probe and len(cmd_list) > 1) else None
            record = {
                "cmd": cmd_list,
                "is_probe": is_probe,
                "has_inline_fc": has_inline_fc,
                "script_flag": script_flag,
                "script_path": script_path,
                "filter_text": filter_text,
                "inputs": inputs,
                "output": out_path,
            }
            ffmpeg_calls.append(record)
            if fail_on_output_basename and out_path and os.path.basename(out_path) == fail_on_output_basename:
                raise subprocess.CalledProcessError(
                    returncode=1,
                    cmd=cmd_list,
                    output="",
                    stderr=f"Injected failure on {fail_on_output_basename}",
                )
        return real_run(cmd, *args, **kwargs)

    sub_proxy = types.SimpleNamespace(
        run=_recording_run,
        CalledProcessError=subprocess.CalledProcessError,
    )

    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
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


def _ffprobe_streams(mp4_path: Path | str, ffprobe_bin: str = "ffprobe") -> Dict[str, Any]:
    res = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,codec_name,sample_rate,channels,duration,nb_frames",
            "-of",
            "json",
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
            ffmpeg_bin,
            "-v",
            "error",
            "-i",
            str(mp4_path),
            "-vn",
            "-f",
            "f32le",
            "-acodec",
            "pcm_f32le",
            "-ar",
            str(sr),
            "-ac",
            "2",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    arr = np.frombuffer(res.stdout, dtype=np.float32)
    if arr.size == 0:
        return np.zeros((0, 2), dtype=np.float32)
    return arr.reshape(-1, 2)


def _window_rms_db(pcm: np.ndarray, start_sec: float, end_sec: float, sr: int = 48000) -> float:
    i0 = max(0, int(round(start_sec * sr)))
    i1 = min(pcm.shape[0], int(round(end_sec * sr)))
    if i1 <= i0:
        return -999.0
    seg = pcm[i0:i1]
    rms = float(np.sqrt(np.mean(seg.astype(np.float64) ** 2)))
    if rms <= 1e-12:
        return -240.0
    return 20.0 * math.log10(rms)


def _dominant_freq_hz(pcm: np.ndarray, start_sec: float, end_sec: float, sr: int = 48000) -> float:
    i0 = max(0, int(round(start_sec * sr)))
    i1 = min(pcm.shape[0], int(round(end_sec * sr)))
    assert i1 > i0 + 64, f"Window [{start_sec}, {end_sec}] too short"
    mono = pcm[i0:i1].mean(axis=1).astype(np.float64)
    win = np.hanning(len(mono))
    spec = np.abs(np.fft.rfft(mono * win))
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / sr)
    # Restrict search to speech/tone band (>= 250 Hz) to ignore low music harmonics
    mask = freqs >= 250.0
    sub_freqs = freqs[mask]
    sub_spec = spec[mask]
    return float(sub_freqs[int(np.argmax(sub_spec))])


def _synth_segment_mp4(
    out_path: Path,
    *,
    duration_sec: float = 1.0,
    freq_hz: Optional[float] = 440.0,
    width: int = 160,
    height: int = 120,
    fps: int = 24,
    audio_sr: int = 32000,
    color: str = "navy",
) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s={width}x{height}:r={fps}:d={duration_sec:.6f}",
    ]
    if freq_hz is not None:
        expr = f"0.24*sin(2*PI*{freq_hz:.1f}*t)"
        cmd.extend(
            [
                "-f",
                "lavfi",
                "-i",
                f"aevalsrc='{expr}|{expr}':s={audio_sr}:d={duration_sec:.6f}",
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "ultrafast",
                "-r",
                str(fps),
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-ar",
                str(audio_sr),
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )
    else:
        cmd.extend(
            [
                "-map",
                "0:v:0",
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "ultrafast",
                "-r",
                str(fps),
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return out_path


def _synth_music_wav(out_path: Path, *, duration_sec: float = 3.0) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc='0.14*sin(2*PI*180*t)|0.14*sin(2*PI*180*t)':s=48000:d={duration_sec:.6f}",
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return out_path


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


def _collect_temp_paths_from_calls(ffmpeg_calls: List[Dict[str, Any]]) -> List[Path]:
    paths: List[Path] = []
    seen = set()
    for call in ffmpeg_calls:
        if call["is_probe"]:
            continue
        sp = call.get("script_path")
        if sp:
            p = Path(sp)
            for cand in (p, p.parent):
                if str(cand) not in seen:
                    seen.add(str(cand))
                    paths.append(cand)
        out = call.get("output")
        if out and os.path.basename(out).startswith("stage") and out.endswith(".mp4"):
            p = Path(out)
            if str(p) not in seen:
                seen.add(str(p))
                paths.append(p)
        for inp in call.get("inputs") or []:
            if "/wm/" in inp or os.sep + "wm" + os.sep in inp:
                p = Path(inp)
                for cand in (p, p.parent):
                    if str(cand) not in seen:
                        seen.add(str(cand))
                        paths.append(cand)
    return paths


class TestFS042Part4ScalableEpisodeAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH for live Part 4 tests.")
        cls.logo_path = resolve_logo_asset_path()
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs042_p4_"))
        cls.music_wav = _synth_music_wav(cls.tmp_root / "music_bed.wav", duration_sec=3.0)

        # Reusable synthetic media templates for fast, deterministic multi-segment tests
        # Note: 0.5s = exact 12 frames @ 24 fps (zero fractional-frame rounding drift)
        cls.tpl_1s_base = _synth_segment_mp4(cls.tmp_root / "tpl_1s_base.mp4", duration_sec=1.0, freq_hz=420.0, color="navy")
        cls.tpl_1s_silent = _synth_segment_mp4(cls.tmp_root / "tpl_1s_silent.mp4", duration_sec=1.0, freq_hz=None, color="black")
        cls.tpl_05s_base = _synth_segment_mp4(cls.tmp_root / "tpl_05s_base.mp4", duration_sec=0.5, freq_hz=440.0, color="darkgreen")
        cls.tpl_05s_tail = _synth_segment_mp4(cls.tmp_root / "tpl_05s_tail.mp4", duration_sec=0.5, freq_hz=1400.0, color="maroon")

        # Distinct marker frequencies for proving exact temporal ordering across batch seams
        cls.marker_clips = {
            350: _synth_segment_mp4(cls.tmp_root / "m_350.mp4", duration_sec=1.0, freq_hz=350.0, color="blue"),
            450: _synth_segment_mp4(cls.tmp_root / "m_450.mp4", duration_sec=1.0, freq_hz=450.0, color="teal"),
            650: _synth_segment_mp4(cls.tmp_root / "m_650.mp4", duration_sec=1.0, freq_hz=650.0, color="green"),
            950: _synth_segment_mp4(cls.tmp_root / "m_950.mp4", duration_sec=1.0, freq_hz=950.0, color="orange"),
            1150: _synth_segment_mp4(cls.tmp_root / "m_1150.mp4", duration_sec=1.0, freq_hz=1150.0, color="purple"),
            1350: _synth_segment_mp4(cls.tmp_root / "m_1350.mp4", duration_sec=1.0, freq_hz=1350.0, color="crimson"),
            1550: _synth_segment_mp4(cls.tmp_root / "m_1550.mp4", duration_sec=1.0, freq_hz=1550.0, color="yellow"),
            1750: _synth_segment_mp4(cls.tmp_root / "m_1750.mp4", duration_sec=1.0, freq_hz=1750.0, color="white"),
        }

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # T1. Static Integrity, Cap Removal & Scope Hygiene
    # ------------------------------------------------------------------
    def test_t1_static_integrity_cap_removal_and_scope_hygiene(self) -> None:
        wm_hashes: Dict[str, str] = {}
        for name, spec in NOTEBOOK_SPECS.items():
            raw = spec["path"].read_text(encoding="utf-8")
            nb = json.loads(raw)
            self.assertEqual(len(nb["cells"]), spec["expected_cells"], f"{name} cell count drifted")
            for ci, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    self.assertEqual(cell.get("outputs"), [], f"{name} cell {ci} has non-empty outputs")
                    ast.parse(_cell_src(nb, ci), filename=f"{name}:cell{ci}")
            _, wm_src = _extract_func_node(name, spec["wm_cell"], "_apply_platodoom_watermark_standalone")
            wm_hashes[name] = hashlib.sha256(wm_src.encode("utf-8")).hexdigest()

        self.assertEqual(len(set(wm_hashes.values())), 1, f"Standalone watermarker drifted across notebooks: {wm_hashes}")

        # Engine Cell[6] title updated to 1..N Clips
        eng_c6 = _cell_src(_load_nb("engine"), 6)
        self.assertIn("(1..N Clips,", eng_c6.splitlines()[0])
        self.assertNotIn("1..24", eng_c6)

        bat_c5 = _cell_src(_load_nb("batch"), 5)
        self.assertNotIn("1..24", bat_c5)

        for name in ("engine", "batch"):
            spec = NOTEBOOK_SPECS[name]
            raw = spec["path"].read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"amix", raw, flags=re.IGNORECASE), [], f"amix found in {name}")
            for hit in re.findall(r"alimiter=[^\"'\n\]]+", raw):
                self.assertIn(":level=false", hit)
            self.assertNotIn(r"pan=stereo\|", raw)

            fn_node, fn_src = _extract_func_node(name, spec["stitch_cell"], "stitch_episode_with_music_bed")
            # Zero raw inline "-filter_complex" literal inside stitch_episode_with_music_bed
            str_constants = [
                n.value
                for n in ast.walk(fn_node)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            ]
            self.assertNotIn(
                "-filter_complex",
                str_constants,
                f"{name} stitch_episode_with_music_bed still embeds raw inline '-filter_complex' flag",
            )
            self.assertIn("-filter_complex_script", str_constants)
            self.assertIn("-/filter_complex", str_constants)

            # Local tempfile and shutil imports inside stitch_episode_with_music_bed for AST isolation
            local_imports = {
                alias.name
                for n in ast.walk(fn_node)
                if isinstance(n, ast.Import)
                for alias in n.names
            }
            self.assertIn("tempfile", local_imports, f"{name} stitcher missing local import tempfile")
            self.assertIn("shutil", local_imports, f"{name} stitcher missing local import shutil")

    # ------------------------------------------------------------------
    # T2. 105-Clip Strict Integer Ordering (EC-10 & EC-12) & Fail-Fast Guards
    # ------------------------------------------------------------------
    def test_t2_105_clip_strict_integer_ordering_and_fail_fast_guards(self) -> None:
        for nb_name in ("engine", "batch"):
            with self.subTest(notebook=nb_name):
                calls: List[Dict[str, Any]] = []
                ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                resolve_fn = ns["_resolve_episode_segment_paths"]
                stitch_fn = ns["stitch_episode_with_music_bed"]

                # 2a. Shuffled 105-clip manifest: EC-12 [clip_01, chain_02_to_06, clip_07, chain_08_to_15],
                #     unchained 16..97 (incl. clip_20), chain_98_to_105 — with 100..105 listed BEFORE 20!
                #     (Chain roots 2, 8, 98 have chain_from_previous=False; continuations 3..6, 9..15, 99..105 have True.)
                clips_a: List[Dict[str, Any]] = []
                for idx in range(1, 106):
                    chained = (3 <= idx <= 6) or (9 <= idx <= 15) or (99 <= idx <= 105)
                    clips_a.append({"clip_index": idx, "num_frames": 124, "chain_from_previous": chained})
                shuffled_a = clips_a[95:] + clips_a[15:40] + list(reversed(clips_a[:15])) + clips_a[40:95]
                paths_a = resolve_fn("/tmp/ep_105_a", {"clip_count": 105, "clips": shuffled_a})
                names_a = [os.path.basename(p) for p in paths_a]

                expected_a = (
                    ["clip_01.mp4", "chain_02_to_06.mp4", "clip_07.mp4", "chain_08_to_15.mp4"]
                    + [f"clip_{i:02d}.mp4" for i in range(16, 98)]
                    + ["chain_98_to_105.mp4"]
                )
                self.assertEqual(names_a, expected_a)

                # 2b. Shuffled 105-clip manifest with unchained clip_99, clip_100, and chain_101_to_105
                clips_b = [
                    {"clip_index": i, "num_frames": 124, "chain_from_previous": (102 <= i <= 105)}
                    for i in range(1, 106)
                ]
                shuffled_b = list(reversed(clips_b))
                names_b = [os.path.basename(p) for p in resolve_fn("/tmp/ep_105_b", {"clips": shuffled_b})]
                expected_b = [f"clip_{i:02d}.mp4" for i in range(1, 101)] + ["chain_101_to_105.mp4"]
                self.assertEqual(names_b, expected_b)
                self.assertLess(names_b.index("clip_20.mp4"), names_b.index("clip_99.mp4"))
                self.assertLess(names_b.index("clip_99.mp4"), names_b.index("clip_100.mp4"))

                # 2c. Empty clips list with clip_count=105
                names_c = [os.path.basename(p) for p in resolve_fn("/tmp/ep_105_c", {"clip_count": 105, "clips": []})]
                self.assertEqual(names_c, [f"clip_{i:02d}.mp4" for i in range(1, 106)])
                self.assertEqual(names_c[0], "clip_01.mp4")
                self.assertEqual(names_c[98], "clip_99.mp4")
                self.assertEqual(names_c[99], "clip_100.mp4")
                self.assertEqual(names_c[104], "clip_105.mp4")

                # 2d. Legacy overlap_frames=22 chain resolves cleanly (EC-03)
                legacy_ep = {
                    "clips": [
                        {"clip_index": 2, "num_frames": 243, "chain_from_previous": True, "continuation": {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}},
                        {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                    ]
                }
                self.assertEqual(
                    [os.path.basename(p) for p in resolve_fn("/tmp/ep_leg", legacy_ep)],
                    ["chain_01_to_02.mp4"],
                )

                # 2e. Fail-fast rejections
                for bad_idx in (0, -1, True, False, "1"):
                    with self.assertRaises(ValueError):
                        resolve_fn("/tmp/ep_bad", {"clips": [{"clip_index": bad_idx, "chain_from_previous": False}]})

                # Duplicate clip_index
                with self.assertRaises(ValueError):
                    resolve_fn(
                        "/tmp/ep_dup",
                        {"clips": [{"clip_index": 1}, {"clip_index": 1}]},
                    )

                # Non-dict clip entry
                with self.assertRaises(ValueError):
                    resolve_fn("/tmp/ep_nondict", {"clips": ["clip_01"]})

                # INVALID_CHAIN_ON_FIRST_CLIP (even when shuffled)
                with self.assertRaises(ValueError) as ctx_first:
                    resolve_fn(
                        "/tmp/ep_chain1",
                        {"clips": [{"clip_index": 2, "chain_from_previous": False}, {"clip_index": 1, "chain_from_previous": True}]},
                    )
                self.assertIn("INVALID_CHAIN_ON_FIRST_CLIP", str(ctx_first.exception))

                # Non-contiguous chained clip_index (1 -> 3)
                with self.assertRaises(ValueError) as ctx_gap:
                    resolve_fn(
                        "/tmp/ep_gap",
                        {"clips": [{"clip_index": 1, "chain_from_previous": False}, {"clip_index": 3, "chain_from_previous": True}]},
                    )
                self.assertIn("INVALID_CLIP_INDEX", str(ctx_gap.exception))

                # Bad clip_count with empty clips
                for bad_cc in (0, -3, False, True, None):
                    with self.assertRaises(ValueError):
                        resolve_fn("/tmp/ep_cc", {"clip_count": bad_cc, "clips": []})
                    with self.assertRaises(ValueError):
                        stitch_fn("/tmp/ep_cc", {"clip_count": bad_cc, "clips": []})

                # Missing segment file fails fast before FFmpeg
                missing_dir = self.tmp_root / f"t2_missing_{nb_name}"
                missing_dir.mkdir(parents=True, exist_ok=True)
                with self.assertRaises(FileNotFoundError):
                    stitch_fn(str(missing_dir), {"episode_id": "ep_miss", "clip_count": 1, "clips": [{"clip_index": 1}]})
                self.assertEqual(calls, [])

    # ------------------------------------------------------------------
    # T3. Direct Mode (25 Unchained Segments > 24 Cap, <= 32 Threshold)
    # ------------------------------------------------------------------
    def test_t3_direct_mode_25_segments_above_24_cap(self) -> None:
        for nb_name in ("engine", "batch"):
            with self.subTest(notebook=nb_name):
                ep_dir = self.tmp_root / f"t3_direct25_{nb_name}"
                ep_dir.mkdir(parents=True, exist_ok=True)
                for idx in range(1, 26):
                    src = self.tpl_05s_tail if idx == 25 else self.tpl_05s_base
                    os.symlink(src, ep_dir / f"clip_{idx:02d}.mp4")

                ep_doc = {
                    "episode_id": f"ep_direct25_{nb_name}",
                    "channel_id": "testchan",
                    "clip_count": 25,
                    "video_spec": {"width": 160, "height": 120, "fps": 24, "video_crf": 24.0},
                    "watermark": {"enabled": False},
                    "watermark_enabled": False,
                    "assets": {"music": {"mix_config": {"cut_audio_crossfade_sec": 0.15}}},
                    "clips": [{"clip_index": i, "num_frames": 12, "chain_from_previous": False} for i in range(1, 26)],
                }

                calls: List[Dict[str, Any]] = []
                ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                kwargs: Dict[str, Any] = {"music_path": None}
                if nb_name == "batch":
                    kwargs["watermark_override"] = False
                res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)

                self.assertEqual(res["clip_count"], 25)
                self.assertEqual(res["segment_count"], 25)
                self.assertFalse(res["hierarchical_batching_used"])
                self.assertEqual(res["hierarchical_stages"], 0)
                self.assertIn(res["filter_script_flag"], ("-filter_complex_script", "-/filter_complex"))

                stitch_calls = [c for c in calls if (not c["is_probe"]) and c["output"] != "pipe:1"]
                self.assertEqual(len(stitch_calls), 1, f"Expected strictly 1 direct FFmpeg pass; got {len(stitch_calls)}")
                sc = stitch_calls[0]
                self.assertFalse(sc["has_inline_fc"], "Direct pass must NEVER use raw inline -filter_complex")
                self.assertEqual(sc["script_flag"], res["filter_script_flag"])
                self.assertEqual(len(sc["inputs"]), 25)
                fc = sc["filter_text"] or ""
                self.assertNotIn("amix", fc.lower())
                self.assertEqual(re.findall(r"alimiter=[^;,\[]+", fc), ["alimiter=limit=0.95:level=false"])
                self.assertEqual(fc.count("acrossfade="), 24)

                pr = _ffprobe_streams(res["master_path"])
                self.assertIsNotNone(pr["v_dur"])
                self.assertIsNotNone(pr["a_dur"])
                self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)
                self.assertAlmostEqual(pr["v_dur"], 25 * 0.5, delta=0.20)

                # Zero leaked temp script files or stitch temp dirs
                temp_paths = _collect_temp_paths_from_calls(calls)
                self.assertGreater(len(temp_paths), 0)
                for tp in temp_paths:
                    self.assertFalse(tp.exists(), f"Temp artifact leaked after direct stitch: {tp}")

    # ------------------------------------------------------------------
    # T4. Live 36-Segment (> 32) Hierarchical Batching + Ducked Music +
    #     CRT Watermark + FFT Segment Order Proof Across 24 -> 25 Seam
    # ------------------------------------------------------------------
    def _build_36_segment_dir(self, ep_dir: Path) -> Dict[str, Any]:
        ep_dir.mkdir(parents=True, exist_ok=True)
        marker_by_idx = {1: 350, 24: 650, 25: 1150, 36: 1550}
        silent_indices = {5, 17, 29}
        for idx in range(1, 37):
            if idx in marker_by_idx:
                src = self.marker_clips[marker_by_idx[idx]]
            elif idx in silent_indices:
                src = self.tpl_1s_silent
            else:
                src = self.tpl_1s_base
            os.symlink(src, ep_dir / f"clip_{idx:02d}.mp4")
        return {
            "episode_id": ep_dir.name,
            "channel_id": "testchan",
            "clip_count": 36,
            "video_spec": {"width": 160, "height": 120, "fps": 24, "video_crf": 24.0},
            "watermark": {"enabled": True, "duration_sec": 2.5},
            "watermark_enabled": True,
            "assets": {
                "music": {
                    "mix_config": {
                        "cut_audio_crossfade_sec": 0.15,
                        "music_gain_db": -16.0,
                        "ducking_enabled": True,
                        "ducking_ratio": 4.0,
                        "fade_out_sec": 1.0,
                    }
                }
            },
            "clips": [{"clip_index": i, "num_frames": 24, "chain_from_previous": False} for i in range(1, 37)],
        }

    def _assert_36_segment_hierarchical_result(
        self,
        res: Dict[str, Any],
        calls: List[Dict[str, Any]],
        *,
        expected_flag: Optional[str] = None,
        ffmpeg_bin: str = "ffmpeg",
        ffprobe_bin: str = "ffprobe",
    ) -> None:
        self.assertEqual(res["clip_count"], 36)
        self.assertEqual(res["segment_count"], 36)
        self.assertTrue(res["hierarchical_batching_used"])
        self.assertEqual(res["hierarchical_stages"], 1)
        self.assertTrue(res["music_mixed"])
        self.assertTrue(res["watermark_applied"])
        if expected_flag is not None:
            self.assertEqual(res["filter_script_flag"], expected_flag)

        stitch_calls = [c for c in calls if (not c["is_probe"]) and c["output"] != "pipe:1"]
        wm_extract_calls = [c for c in calls if (not c["is_probe"]) and c["output"] == "pipe:1"]
        self.assertEqual(len(wm_extract_calls), 1, "Expected 1 CRT watermark tail-frame extract pass")
        self.assertEqual(os.path.basename(wm_extract_calls[0]["inputs"][0]), "clip_36.mp4")
        self.assertEqual(len(stitch_calls), 3, f"Expected [Batch0, Batch1, Final] = 3 FFmpeg passes; got {len(stitch_calls)}")

        # Every pass uses file-backed filtergraph (zero inline -filter_complex)
        for idx, sc in enumerate(stitch_calls):
            self.assertFalse(sc["has_inline_fc"], f"Pass {idx} must not use inline -filter_complex")
            self.assertEqual(sc["script_flag"], res["filter_script_flag"])
            self.assertNotIn("amix", (sc["filter_text"] or "").lower())

        # Pass 0 (Batch 0: 24 inputs) & Pass 1 (Batch 1: 12 inputs)
        b0, b1, final_pass = stitch_calls
        self.assertEqual(len(b0["inputs"]), 24)
        self.assertEqual(len(b1["inputs"]), 12)
        for bi, bcall in enumerate((b0, b1)):
            self.assertEqual(os.path.basename(bcall["output"]), f"stage01_batch{bi:03d}.mp4")
            self.assertIn("-c:a", bcall["cmd"])
            self.assertEqual(bcall["cmd"][bcall["cmd"].index("-c:a") + 1], "flac")
            bfc = bcall["filter_text"] or ""
            self.assertNotIn("alimiter=", bfc)
            self.assertNotIn("sidechaincompress=", bfc)

        # Pass 2 (Final: 2 batches + 1 music + 3 WM = 6 inputs)
        self.assertEqual(len(final_pass["inputs"]), 6)
        self.assertTrue(final_pass["output"].endswith(".part.mp4"))
        ffc = final_pass["filter_text"] or ""
        self.assertIn("amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3", ffc)
        self.assertRegex(
            ffc,
            r"sidechaincompress=[^;]+,aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur=[0-9.]+,atrim=0:[0-9.]+,asetpts=PTS-STARTPTS\[mduck\]",
        )
        self.assertEqual(re.findall(r"alimiter=[^;,\[]+", ffc), ["alimiter=limit=0.95:level=false"])

        # Encoded master duration & A/V parity
        master = Path(res["master_path"])
        self.assertTrue(master.is_file())
        self.assertLessEqual(res["av_duration_delta_sec"], 0.10)
        pr = _ffprobe_streams(master, ffprobe_bin=ffprobe_bin)
        self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)
        self.assertAlmostEqual(pr["v_dur"], 36.0, delta=0.20)

        # Mathematical FFT proof of segment order across Batch 0 -> Batch 1 boundary (24 -> 25) + CRT SFX
        pcm = _decode_stereo_f32_pcm(master, ffmpeg_bin=ffmpeg_bin)
        self.assertAlmostEqual(_dominant_freq_hz(pcm, 0.25, 0.75), 350.0, delta=15.0, msg="Segment 1 tone mismatch")
        self.assertAlmostEqual(_dominant_freq_hz(pcm, 23.25, 23.75), 650.0, delta=15.0, msg="Segment 24 tone mismatch")
        self.assertAlmostEqual(_dominant_freq_hz(pcm, 24.25, 24.75), 1150.0, delta=15.0, msg="Segment 25 tone mismatch across batch seam")
        self.assertAlmostEqual(_dominant_freq_hz(pcm, 35.15, 35.55), 1550.0, delta=15.0, msg="Segment 36 tone mismatch")
        self.assertGreater(_window_rms_db(pcm, 35.74, 35.98), -45.0, "CRT shutdown SFX missing in final tail")

        # Zero leaked temp scripts, intermediate batch MP4s, wm/ subdirs, or stitch_tmp_dir
        temp_paths = _collect_temp_paths_from_calls(calls)
        self.assertGreaterEqual(len(temp_paths), 6)
        for tp in temp_paths:
            self.assertFalse(tp.exists(), f"Temp artifact leaked after hierarchical stitch: {tp}")
        self.assertEqual(list(master.parent.glob("*.part.mp4")), [])

    def test_t4_live_36_segment_hierarchical_with_ducked_music_and_watermark(self) -> None:
        for nb_name in ("engine", "batch"):
            with self.subTest(notebook=nb_name):
                ep_dir = self.tmp_root / f"t4_hier36_{nb_name}"
                ep_doc = self._build_36_segment_dir(ep_dir)
                calls: List[Dict[str, Any]] = []
                ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                kwargs: Dict[str, Any] = {"music_path": str(self.music_wav)}
                if nb_name == "batch":
                    kwargs["watermark_override"] = True
                res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)
                self._assert_36_segment_hierarchical_result(res, calls)

    # ------------------------------------------------------------------
    # T5. 49-Segment Singleton Pass-Through ([24, 24, 1]) &
    #     105-Clip Shuffled Mixed Episode (39 Resolved Segments, EC-10 + EC-12)
    # ------------------------------------------------------------------
    def test_t5_49_segment_singleton_and_105_clip_shuffled_live_stitch(self) -> None:
        # 5a. 49 unchained segments -> [24, 24, 1*] singleton pass-through
        for nb_name in ("engine", "batch"):
            with self.subTest(case="singleton_49", notebook=nb_name):
                ep_dir = self.tmp_root / f"t5_49_{nb_name}"
                ep_dir.mkdir(parents=True, exist_ok=True)
                for idx in range(1, 50):
                    src = self.tpl_05s_tail if idx == 49 else self.tpl_05s_base
                    os.symlink(src, ep_dir / f"clip_{idx:02d}.mp4")

                ep_doc = {
                    "episode_id": f"ep_49_{nb_name}",
                    "clip_count": 49,
                    "video_spec": {"width": 160, "height": 120, "fps": 24, "video_crf": 24.0},
                    "watermark": {"enabled": False},
                    "watermark_enabled": False,
                    "clips": [{"clip_index": i, "num_frames": 12, "chain_from_previous": False} for i in range(1, 50)],
                }
                calls: List[Dict[str, Any]] = []
                ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                kwargs: Dict[str, Any] = {"music_path": None}
                if nb_name == "batch":
                    kwargs["watermark_override"] = False
                res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)

                self.assertEqual(res["clip_count"], 49)
                self.assertEqual(res["segment_count"], 49)
                self.assertTrue(res["hierarchical_batching_used"])
                self.assertEqual(res["hierarchical_stages"], 1)

                stitch_calls = [c for c in calls if (not c["is_probe"]) and c["output"] != "pipe:1"]
                # Strictly 2 intermediate batches [24, 24] + 1 final pass (NOT 3 intermediate batches!)
                self.assertEqual(len(stitch_calls), 3)
                self.assertEqual(len(stitch_calls[0]["inputs"]), 24)
                self.assertEqual(len(stitch_calls[1]["inputs"]), 24)
                # Final pass receives [stage01_batch000.mp4, stage01_batch001.mp4, original clip_49.mp4]
                self.assertEqual(len(stitch_calls[2]["inputs"]), 3)
                self.assertEqual(os.path.basename(stitch_calls[2]["inputs"][2]), "clip_49.mp4")

                pr = _ffprobe_streams(res["master_path"])
                self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)
                self.assertAlmostEqual(pr["v_dur"], 49 * 0.5, delta=0.25)
                # Original passed-through clip_49.mp4 MUST remain untouched in episode_dir!
                self.assertTrue((ep_dir / "clip_49.mp4").exists())
                for tp in _collect_temp_paths_from_calls(calls):
                    self.assertFalse(tp.exists(), f"Temp artifact leaked in 49-seg test: {tp}")

        # 5b. 105-clip shuffled mixed episode (EC-10 + EC-12) -> 39 resolved segments -> [24, 15]
        for nb_name in ("engine", "batch"):
            with self.subTest(case="mixed_105_clips_39_segs", notebook=nb_name):
                ep_dir = self.tmp_root / f"t5_105_{nb_name}"
                ep_dir.mkdir(parents=True, exist_ok=True)

                # Logical layout (105 clips -> 39 resolved segments):
                # seg 1:  clip_01.mp4          (350 Hz)
                # seg 2:  chain_02_to_06.mp4   (5 clips)
                # seg 3:  clip_07.mp4
                # seg 4:  chain_08_to_15.mp4   (8 clips)
                # seg 5:  chain_16_to_19.mp4   (4 clips)
                # seg 6:  clip_20.mp4          (450 Hz) -> time [5.0..6.0s]
                # seg 7:  chain_21_to_69.mp4   (49 clips)
                # seg 8..37: clip_70..clip_99  (30 clips; clip_99 = 950 Hz -> time [36.0..37.0s])
                # seg 38: clip_100.mp4         (1350 Hz -> time [37.0..38.0s])
                # seg 39: chain_101_to_105.mp4 (1750 Hz -> time [38.0..39.0s])
                seg_files = [
                    ("clip_01.mp4", self.marker_clips[350]),
                    ("chain_02_to_06.mp4", self.tpl_1s_base),
                    ("clip_07.mp4", self.tpl_1s_base),
                    ("chain_08_to_15.mp4", self.tpl_1s_base),
                    ("chain_16_to_19.mp4", self.tpl_1s_base),
                    ("clip_20.mp4", self.marker_clips[450]),
                    ("chain_21_to_69.mp4", self.tpl_1s_base),
                ]
                for i in range(70, 99):
                    seg_files.append((f"clip_{i:02d}.mp4", self.tpl_1s_base))
                seg_files.extend(
                    [
                        ("clip_99.mp4", self.marker_clips[950]),
                        ("clip_100.mp4", self.marker_clips[1350]),
                        ("chain_101_to_105.mp4", self.marker_clips[1750]),
                    ]
                )
                for fname, src in seg_files:
                    os.symlink(src, ep_dir / fname)

                clips_ordered: List[Dict[str, Any]] = []
                for idx in range(1, 106):
                    chained = (
                        (3 <= idx <= 6)
                        or (9 <= idx <= 15)
                        or (17 <= idx <= 19)
                        or (22 <= idx <= 69)
                        or (102 <= idx <= 105)
                    )
                    clips_ordered.append({"clip_index": idx, "num_frames": 124, "chain_from_previous": chained})
                # Deliberately place clip_100..105 BEFORE clip_20 to catch any non-integer ordering bug
                clips_shuffled = clips_ordered[99:] + clips_ordered[19:99] + list(reversed(clips_ordered[:19]))

                ep_doc = {
                    "episode_id": f"ep_105_{nb_name}",
                    "clip_count": 105,
                    "video_spec": {"width": 160, "height": 120, "fps": 24, "video_crf": 24.0},
                    "watermark": {"enabled": False},
                    "watermark_enabled": False,
                    "clips": clips_shuffled,
                }
                calls: List[Dict[str, Any]] = []
                ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                kwargs = {"music_path": None}
                if nb_name == "batch":
                    kwargs["watermark_override"] = False
                res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)

                self.assertEqual(res["clip_count"], 105)
                self.assertEqual(res["segment_count"], 39)
                self.assertTrue(res["hierarchical_batching_used"])
                self.assertEqual(res["hierarchical_stages"], 1)

                stitch_calls = [c for c in calls if not c["is_probe"]]
                self.assertEqual(len(stitch_calls), 3)
                self.assertEqual(len(stitch_calls[0]["inputs"]), 24)
                self.assertEqual(len(stitch_calls[1]["inputs"]), 15)
                self.assertEqual(len(stitch_calls[2]["inputs"]), 2)

                pr = _ffprobe_streams(res["master_path"])
                self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)
                self.assertAlmostEqual(pr["v_dur"], 39.0, delta=0.20)

                # FFT proof that clip_20 precedes clip_99 precedes clip_100 precedes chain_101_to_105
                pcm = _decode_stereo_f32_pcm(res["master_path"])
                self.assertAlmostEqual(_dominant_freq_hz(pcm, 0.25, 0.75), 350.0, delta=15.0)
                self.assertAlmostEqual(_dominant_freq_hz(pcm, 5.25, 5.75), 450.0, delta=15.0)
                self.assertAlmostEqual(_dominant_freq_hz(pcm, 36.25, 36.75), 950.0, delta=15.0)
                self.assertAlmostEqual(_dominant_freq_hz(pcm, 37.25, 37.75), 1350.0, delta=15.0)
                self.assertAlmostEqual(_dominant_freq_hz(pcm, 38.25, 38.75), 1750.0, delta=15.0)

                for tp in _collect_temp_paths_from_calls(calls):
                    self.assertFalse(tp.exists(), f"Temp artifact leaked in 105-clip test: {tp}")

    # ------------------------------------------------------------------
    # T6. Colab-Parity FFmpeg 6.1.1 (-threads 13, -filter_complex_script)
    #     36-Segment Live Hierarchical Run & Fail-Fast Error-Path Cleanup
    # ------------------------------------------------------------------
    def test_t6_ffmpeg_611_threads_13_hierarchical_and_error_path_cleanup(self) -> None:
        # 6a. Mid-hierarchical and final-pass error injection -> zero temp leaks, untouched master
        for nb_name in ("engine", "batch"):
            for fail_target, exp_passes in (
                ("stage01_batch001.mp4", 2),
                (f"master_ep_err_{nb_name}_final.mp4.part.mp4", 3),
            ):
                label = "mid_batch" if fail_target.startswith("stage") else "final"
                with self.subTest(case=f"error_cleanup_{label}", notebook=nb_name):
                    ep_dir = self.tmp_root / f"t6_err_{nb_name}_{label}"
                    ep_doc = self._build_36_segment_dir(ep_dir)
                    ep_doc["episode_id"] = f"ep_err_{nb_name}_{label}"
                    calls: List[Dict[str, Any]] = []
                    ns = _extract_stitch_namespace(
                        nb_name,
                        logo_path=self.logo_path,
                        ffmpeg_calls=calls,
                        fail_on_output_basename=fail_target,
                    )
                    kwargs: Dict[str, Any] = {"music_path": str(self.music_wav)}
                    if nb_name == "batch":
                        kwargs["watermark_override"] = True
                    with self.assertRaises(RuntimeError):
                        ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)

                    stitch_calls = [c for c in calls if (not c["is_probe"]) and c["output"] != "pipe:1"]
                    self.assertEqual(len(stitch_calls), exp_passes)
                    self.assertFalse((ep_dir / f"master_ep_err_{nb_name}_{label}.mp4").exists())
                    self.assertEqual(list(ep_dir.glob("*.part.mp4")), [])
                    temp_paths = _collect_temp_paths_from_calls(calls)
                    self.assertGreater(len(temp_paths), 0)
                    for tp in temp_paths:
                        self.assertFalse(tp.exists(), f"Temp artifact leaked on error path ({label}): {tp}")

        # 6b. Live FFmpeg 6.1.1 (-threads 13) 36-segment hierarchical stitch with ducked music + CRT WM
        if not (FF61_BIN.is_file() and FF61_PROBE.is_file()):
            self.skipTest(f"FFmpeg 6.1.1 binary not installed on host at {FF61_BIN}")

        wrap_dir = self.tmp_root / "ff61_threads13_p4_bin"
        wrap_dir.mkdir(parents=True, exist_ok=True)
        _write_executable(
            wrap_dir / "ffmpeg",
            f"""#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
try:
    idx = args.index("-i")
    args = args[:idx] + ["-threads", "13"] + args[idx:]
except ValueError:
    pass
os.execv({str(FF61_BIN)!r}, [{str(FF61_BIN)!r}] + args)
""",
        )
        _write_executable(
            wrap_dir / "ffprobe",
            f"""#!/usr/bin/env python3
import os, sys
os.execv({str(FF61_PROBE)!r}, [{str(FF61_PROBE)!r}] + sys.argv[1:])
""",
        )
        ver_out = subprocess.run([str(wrap_dir / "ffmpeg"), "-version"], capture_output=True, text=True, check=True).stdout
        self.assertIn("6.1.1", ver_out)

        with _prepend_path(wrap_dir):
            for nb_name in ("engine", "batch"):
                with self.subTest(case="ff61_threads13_36seg", notebook=nb_name):
                    ep_dir = self.tmp_root / f"t6_ff61_36_{nb_name}"
                    ep_doc = self._build_36_segment_dir(ep_dir)
                    calls: List[Dict[str, Any]] = []
                    ns = _extract_stitch_namespace(nb_name, logo_path=self.logo_path, ffmpeg_calls=calls)
                    kwargs = {"music_path": str(self.music_wav)}
                    if nb_name == "batch":
                        kwargs["watermark_override"] = True
                    res = ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)
                    self._assert_36_segment_hierarchical_result(
                        res,
                        calls,
                        expected_flag="-filter_complex_script",
                        ffmpeg_bin=str(FF61_BIN),
                        ffprobe_bin=str(FF61_PROBE),
                    )


if __name__ == "__main__":
    unittest.main()
