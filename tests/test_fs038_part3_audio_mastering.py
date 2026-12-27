"""
Dedicated Verification Suite for FS-038 Part 3 of 3 (Lossless FFmpeg 6.1.1 Audio Mastering,
amerge+pan Unity-Gain Summing, Single Unity-Gain Limiter & Fail-Fast A/V Duration Parity Gate):

  - T1: Static codebase & notebook integrity audit across all 6 production surfaces:
        zero `amix` occurrences, every `alimiter` has `:level=false`, 100% byte-for-byte
        identical `_apply_platodoom_watermark_standalone` across all 5 Colab notebooks,
        valid JSON / AST / cell counts / zero leaked secrets, post-sidechaincompress `apad`.
  - T2: Live `platodoom/watermark.py` execution on 24 fps + 32 kHz AAC, silent, and
        audio-longer-than-video inputs verifying `|a_dur - v_dur| <= 0.10s`, end-of-clip
        audio energy preservation, CRT shutdown SFX presence, and zero limiter makeup boost.
  - T3: Live AST-extracted `_apply_platodoom_watermark_standalone` execution across all 5
        Colab notebooks (real audio + silent inputs).
  - T4: Live AST-extracted `stitch_episode_with_music_bed` execution (Engine Cell[6] &
        Batch Cell[5]) across all 6 `(has_music, ducking_enabled, wm_enabled)` matrix
        branches + 2-segment `acrossfade` mixed audio/silent episode, asserting emitted
        `-filter_complex` invariants (0 `amix`, strictly 1 `alimiter=limit=0.95:level=false`,
        post-`sidechaincompress` `apad`) and real encoded output parity & RMS fidelity.
  - T5: Live empirical FFmpeg 6.1.1 (`-threads 13`) regression proof on real
        `chain_01_to_02.mp4` (when FFmpeg 6.1.1 is present on host) proving zero early-EOF
        truncation, `"cards"` (`14.50..14.70s`) RMS preserved (NOT muted to `-240 dB`),
        CRT shutdown SFX intact, and zero unintended gain boost.
  - T6: Real-binary negative fail-fast parity gate tests across `apply_platodoom_watermark`,
        `_apply_platodoom_watermark_standalone`, Engine `stitch_episode_with_music_bed`,
        and Batch `stitch_episode_with_music_bed` for both `> 0.10s` short audio and
        missing audio stream, verifying clean error raising, temp file cleanup, and untouched
        final destination path.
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
from typing import Any, Dict, Iterator, List, Optional, Tuple
import unittest

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.watermark import (
    MAX_AV_DURATION_DELTA_SEC,
    WatermarkError,
    apply_platodoom_watermark,
    probe_video_for_watermark,
    resolve_logo_asset_path,
)

WATERMARK_PY = REPO_ROOT / "platodoom" / "watermark.py"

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
REAL_CHAIN_CLIP = Path(
    "/Users/diesel/.gemini/antigravity-cli/brain/f228aea7-86a5-43d4-9695-c6b608768e0f/"
    "scratch/ep_20261226042703/chain_01_to_02.mp4"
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


def _extract_wm_namespace(
    nb_name: str,
    *,
    extra_defs_from_stitch_cell: Optional[List[str]] = None,
    extra_globals: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """AST-extract the full watermark block (and optional stitcher defs) into an isolated namespace."""
    spec = NOTEBOOK_SPECS[nb_name]
    nb = _load_nb(nb_name)
    wm_ci = spec["wm_cell"]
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

    ns: Dict[str, Any] = {
        "os": os,
        "re": re,
        "json": json,
        "time": time,
        "subprocess": subprocess,
        "Path": Path,
        "shutil": shutil,
    }
    if extra_globals:
        ns.update(extra_globals)

    mod_wm = ast.Module(body=selected_wm, type_ignores=[])
    ast.fix_missing_locations(mod_wm)
    exec(compile(mod_wm, f"{nb_name}:cell{wm_ci}", "exec"), ns)

    if extra_defs_from_stitch_cell:
        st_ci = spec["stitch_cell"]
        assert st_ci is not None
        st_src = _cell_src(nb, st_ci)
        st_tree = ast.parse(st_src, filename=f"{nb_name}:cell{st_ci}")
        wanted = set(extra_defs_from_stitch_cell)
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


def _synth_h264_aac_mp4(
    out_path: Path,
    *,
    video_dur: float = 5.0,
    audio_dur: Optional[float] = 4.992,
    width: int = 320,
    height: int = 240,
    fps: int = 24,
    audio_sr: int = 32000,
    mid_freq: float = 440.0,
    tail_burst_start: Optional[float] = None,
    tail_burst_end: Optional[float] = None,
    color: str = "navy",
) -> Path:
    """Synthesize a real H.264 (+ optional 32 kHz AAC) MP4 using real ffmpeg."""
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={color}:s={width}x{height}:r={fps}:d={video_dur:.6f}",
    ]
    if audio_dur is not None:
        if tail_burst_start is not None and tail_burst_end is not None:
            # Moderate mid-clip tone (-18 dBFS) + strong end-of-clip speech-band burst (-12 dBFS)
            expr = (
                f"0.12*sin(2*PI*{mid_freq:.1f}*t)"
                f"+0.22*between(t,{tail_burst_start:.4f},{tail_burst_end:.4f})*sin(2*PI*880*t)"
            )
        else:
            expr = f"0.15*sin(2*PI*{mid_freq:.1f}*t)"
        cmd.extend(
            [
                "-f",
                "lavfi",
                "-i",
                f"aevalsrc='{expr}|{expr}':s={audio_sr}:d={audio_dur:.6f}",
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
                "128k",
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
            f"aevalsrc='0.18*sin(2*PI*220*t)+0.10*sin(2*PI*330*t)|0.18*sin(2*PI*220*t)+0.10*sin(2*PI*330*t)':s=48000:d={duration_sec:.6f}",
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


class TestFS038Part3AudioMastering(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise unittest.SkipTest("ffmpeg and ffprobe are required on PATH for live Part 3 tests.")
        cls.logo_path = resolve_logo_asset_path()
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs038_p3_"))
        cls.music_wav = _synth_music_wav(cls.tmp_root / "music_bed.wav", duration_sec=3.0)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp_root, ignore_errors=True)

    # ------------------------------------------------------------------
    # T1. Static Codebase & Notebook Integrity Audit
    # ------------------------------------------------------------------
    def test_t1_static_codebase_and_notebook_integrity(self) -> None:
        # 1. All 5 notebooks parse cleanly as JSON with exact cell counts, valid AST, zero secrets
        wm_hashes: Dict[str, str] = {}
        for name, spec in NOTEBOOK_SPECS.items():
            raw = spec["path"].read_text(encoding="utf-8")
            self.assertIsNone(SECRET_RE.search(raw), f"Secret-like token found in {spec['path'].name}")
            nb = json.loads(raw)
            self.assertEqual(
                len(nb["cells"]),
                spec["expected_cells"],
                f"{spec['path'].name} cell count drifted",
            )
            for ci, cell in enumerate(nb["cells"]):
                if cell.get("cell_type") == "code":
                    ast.parse("".join(cell.get("source") or []), filename=f"{name}:cell{ci}")

            wm_func_src = _extract_func_source(name, spec["wm_cell"], "_apply_platodoom_watermark_standalone")
            wm_hashes[name] = hashlib.sha256(wm_func_src.encode("utf-8")).hexdigest()

        # 2. All 5 notebook standalone watermarkers are 100% byte-for-byte identical
        self.assertEqual(
            len(set(wm_hashes.values())),
            1,
            f"_apply_platodoom_watermark_standalone drifted across notebooks: {wm_hashes}",
        )

        # 3. Zero case-insensitive `amix` occurrences & zero bare `alimiter` without `:level=false`
        #    across all 6 production surfaces
        all_six = [WATERMARK_PY] + [spec["path"] for spec in NOTEBOOK_SPECS.values()]
        for fp in all_six:
            txt = fp.read_text(encoding="utf-8")
            amix_hits = re.findall(r"amix", txt, flags=re.IGNORECASE)
            self.assertEqual(amix_hits, [], f"Forbidden 'amix' occurrence found in {fp.name}")
            alimiter_hits = re.findall(r"alimiter=[^\"'\n\]]+", txt)
            self.assertGreater(len(alimiter_hits), 0, f"Expected alimiter in {fp.name}")
            for hit in alimiter_hits:
                self.assertIn(
                    ":level=false",
                    hit,
                    f"alimiter missing :level=false in {fp.name}: {hit}",
                )
            self.assertIn("amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c3", txt, f"Missing amerge+pan in {fp.name}")
            self.assertNotIn(r"pan=stereo\|", txt, f"Escaped vertical bar found in subprocess argv in {fp.name}")

        # 4. Episode stitcher structural audit (Engine Cell[6] & Batch Cell[5])
        for name in ("engine", "batch"):
            st_src = _extract_func_source(name, NOTEBOOK_SPECS[name]["stitch_cell"], "stitch_episode_with_music_bed")
            self.assertIn("apre_wm", st_src, f"{name} stitcher missing apre_wm stage-1 target")
            self.assertNotIn("amix_pre_wm", st_src)
            self.assertIn("sidechaincompress=threshold=0.05", st_src)
            self.assertRegex(
                st_src,
                r"sidechaincompress=[^\n]+\n\s+f\"aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,\"\n\s+f\"apad=whole_dur=\{total_video_dur:\.6f\},atrim=0:\{total_video_dur:\.6f\},asetpts=PTS-STARTPTS\[mduck\]\"",
                f"{name} stitcher missing mandatory post-sidechaincompress apad alignment",
            )

    # ------------------------------------------------------------------
    # T2. Live platodoom/watermark.py Execution (Audio, Silent, Long-Audio)
    # ------------------------------------------------------------------
    def test_t2_live_platodoom_watermark_py(self) -> None:
        # 2a. 24fps H.264 + 32 kHz stereo AAC (audio 8ms shorter than video, with end-of-clip burst)
        src_av = _synth_h264_aac_mp4(
            self.tmp_root / "t2_src_av.mp4",
            video_dur=5.0,
            audio_dur=4.992,
            tail_burst_start=4.35,
            tail_burst_end=4.68,
        )
        out_av = self.tmp_root / "t2_out_av.mp4"
        res_av = apply_platodoom_watermark(src_av, out_av, logo_path=self.logo_path, duration_sec=3.0, crf=22.0)
        self.assertTrue(res_av["ok"])
        self.assertLessEqual(res_av["av_duration_delta_sec"], MAX_AV_DURATION_DELTA_SEC)
        self.assertIsNotNone(res_av["video_duration_sec"])
        self.assertIsNotNone(res_av["audio_duration_sec"])

        pr = _ffprobe_streams(out_av)
        self.assertIsNotNone(pr["v_dur"])
        self.assertIsNotNone(pr["a_dur"])
        self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), MAX_AV_DURATION_DELTA_SEC)

        raw_pcm = _decode_stereo_f32_pcm(src_av)
        out_pcm = _decode_stereo_f32_pcm(out_av)
        # Mid-clip (0.6..1.6s, prior to watermark window [2.0..5.0s]): zero unintended makeup gain boost
        mid_raw_db = _window_rms_db(raw_pcm, 0.60, 1.60)
        mid_out_db = _window_rms_db(out_pcm, 0.60, 1.60)
        self.assertLessEqual(
            abs(mid_out_db - mid_raw_db),
            0.10,
            f"Unintended limiter gain shift detected: raw={mid_raw_db:.3f}dB, out={mid_out_db:.3f}dB",
        )
        # End-of-clip speech-band burst (4.40..4.65s): preserved (not muted!)
        tail_raw_db = _window_rms_db(raw_pcm, 4.40, 4.65)
        tail_out_db = _window_rms_db(out_pcm, 4.40, 4.65)
        self.assertLessEqual(
            abs(tail_out_db - tail_raw_db),
            0.50,
            f"End-of-clip audio energy degraded: raw={tail_raw_db:.2f}dB, out={tail_out_db:.2f}dB",
        )
        # CRT shutdown SFX in final 0.25s (4.74..4.98s) present
        sfx_db = _window_rms_db(out_pcm, 4.74, 4.98)
        self.assertGreater(sfx_db, -45.0, f"CRT shutdown SFX missing in final tail: {sfx_db:.2f}dB")

        # 2b. Silent video (-an)
        src_silent = _synth_h264_aac_mp4(self.tmp_root / "t2_src_silent.mp4", video_dur=4.0, audio_dur=None)
        out_silent = self.tmp_root / "t2_out_silent.mp4"
        res_s = apply_platodoom_watermark(src_silent, out_silent, logo_path=self.logo_path, duration_sec=2.0, crf=22.0)
        self.assertTrue(res_s["ok"])
        self.assertLessEqual(res_s["av_duration_delta_sec"], MAX_AV_DURATION_DELTA_SEC)
        pr_s = _ffprobe_streams(out_silent)
        self.assertLessEqual(abs(pr_s["a_dur"] - pr_s["v_dur"]), MAX_AV_DURATION_DELTA_SEC)
        self.assertAlmostEqual(pr_s["v_dur"], 4.0, delta=0.10)
        self.assertGreater(_window_rms_db(_decode_stereo_f32_pcm(out_silent), 3.78, 3.98), -45.0)

        # 2c. Audio-longer-than-video (v=4.0s, a=4.6s) — must anchor to video duration (4.0s), NOT format.duration (4.6s)!
        src_long_a = _synth_h264_aac_mp4(self.tmp_root / "t2_src_long_audio.mp4", video_dur=4.0, audio_dur=4.6)
        in_probe = probe_video_for_watermark(src_long_a)
        self.assertAlmostEqual(in_probe["video_duration_sec"], 4.0, delta=0.08)
        self.assertAlmostEqual(in_probe["audio_duration_sec"], 4.6, delta=0.08)
        self.assertAlmostEqual(in_probe["duration_sec"], 4.0, delta=0.08)
        out_long_a = self.tmp_root / "t2_out_long_audio.mp4"
        res_la = apply_platodoom_watermark(src_long_a, out_long_a, logo_path=self.logo_path, duration_sec=2.0, crf=22.0)
        self.assertTrue(res_la["ok"])
        self.assertLessEqual(res_la["av_duration_delta_sec"], MAX_AV_DURATION_DELTA_SEC)
        self.assertAlmostEqual(res_la["video_duration_sec"], 4.0, delta=0.10)
        self.assertAlmostEqual(res_la["audio_duration_sec"], 4.0, delta=0.10)

    # ------------------------------------------------------------------
    # T3. Live AST-Extracted _apply_platodoom_watermark_standalone (All 5 Notebooks)
    # ------------------------------------------------------------------
    def test_t3_live_standalone_watermarker_all_five_notebooks(self) -> None:
        src_av = _synth_h264_aac_mp4(
            self.tmp_root / "t3_src_av.mp4",
            video_dur=4.5,
            audio_dur=4.492,
            tail_burst_start=3.85,
            tail_burst_end=4.18,
        )
        src_silent = _synth_h264_aac_mp4(self.tmp_root / "t3_src_silent.mp4", video_dur=3.5, audio_dur=None)
        raw_pcm = _decode_stereo_f32_pcm(src_av)
        mid_raw_db = _window_rms_db(raw_pcm, 0.50, 1.30)
        tail_raw_db = _window_rms_db(raw_pcm, 3.90, 4.15)

        for nb_name in NOTEBOOK_SPECS:
            with self.subTest(notebook=nb_name):
                ns = _extract_wm_namespace(nb_name)
                fn = ns["_apply_platodoom_watermark_standalone"]
                out_av = self.tmp_root / f"t3_{nb_name}_av.mp4"
                res = fn(str(src_av), str(out_av), logo_path=str(self.logo_path), duration_sec=2.5, crf=22.0)
                self.assertTrue(res["applied"])
                self.assertLessEqual(res["av_duration_delta_sec"], 0.10)
                pr = _ffprobe_streams(out_av)
                self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)
                out_pcm = _decode_stereo_f32_pcm(out_av)
                self.assertLessEqual(abs(_window_rms_db(out_pcm, 0.50, 1.30) - mid_raw_db), 0.10)
                self.assertLessEqual(abs(_window_rms_db(out_pcm, 3.90, 4.15) - tail_raw_db), 0.50)
                self.assertGreater(_window_rms_db(out_pcm, 4.26, 4.48), -45.0)

        # Silent input check via Turbo8 & Swap standalone watermarkers
        for nb_name in ("turbo8", "swap"):
            ns = _extract_wm_namespace(nb_name)
            out_s = self.tmp_root / f"t3_{nb_name}_silent.mp4"
            res_s = ns["_apply_platodoom_watermark_standalone"](
                str(src_silent), str(out_s), logo_path=str(self.logo_path), duration_sec=2.0, crf=22.0
            )
            self.assertTrue(res_s["applied"])
            self.assertLessEqual(res_s["av_duration_delta_sec"], 0.10)
            pr_s = _ffprobe_streams(out_s)
            self.assertLessEqual(abs(pr_s["a_dur"] - pr_s["v_dur"]), 0.10)

    # ------------------------------------------------------------------
    # T4. Live AST-Extracted stitch_episode_with_music_bed (Engine & Batch)
    #     All 6 Matrix Branches + 2-Clip acrossfade Mixed Audio/Silent
    # ------------------------------------------------------------------
    def _build_stitch_ns(self, nb_name: str, captured_filters: List[str]) -> Dict[str, Any]:
        real_run = subprocess.run

        def _capturing_run(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) == "ffmpeg":
                if "-filter_complex" in cmd:
                    idx = cmd.index("-filter_complex")
                    captured_filters.append(str(cmd[idx + 1]))
                else:
                    for flag in ("-filter_complex_script", "-/filter_complex"):
                        if flag in cmd:
                            idx = cmd.index(flag)
                            captured_filters.append(Path(str(cmd[idx + 1])).read_text(encoding="utf-8"))
                            break
            return real_run(cmd, *args, **kwargs)

        sub_proxy = types.SimpleNamespace(
            run=_capturing_run,
            CalledProcessError=subprocess.CalledProcessError,
        )
        stitch_defs = ["_probe_media_info", "_resolve_episode_segment_paths", "stitch_episode_with_music_bed"]
        if nb_name == "batch":
            stitch_defs = [
                "MAX_CLIP_NUM_FRAMES",
                "MAX_CHAIN_RUN_FRAMES",
                "CONTINUATION_OVERLAP_FRAMES",
                "CHAIN_CONTINUATION_PRESETS",
                "resolve_clip_continuation_nb",
                "partition_episode_render_segments",
            ] + stitch_defs

        return _extract_wm_namespace(
            nb_name,
            extra_defs_from_stitch_cell=stitch_defs,
            extra_globals={
                "subprocess": sub_proxy,
                "GCS_CLIENT": types.SimpleNamespace(download_cached=lambda _p: str(self.logo_path)),
                "STUDIO_LOGO_OBJECT_PATH": "studio_assets/platodoom_logo.png",
            },
        )

    def test_t4_live_episode_stitcher_six_branch_matrix_and_acrossfade(self) -> None:
        clip1_src = _synth_h264_aac_mp4(
            self.tmp_root / "t4_clip1.mp4",
            video_dur=4.5,
            audio_dur=4.492,
            tail_burst_start=3.85,
            tail_burst_end=4.18,
        )
        raw_pcm = _decode_stereo_f32_pcm(clip1_src)
        mid_raw_db = _window_rms_db(raw_pcm, 0.50, 1.30)
        tail_raw_db = _window_rms_db(raw_pcm, 3.90, 4.15)

        matrix = [
            (False, False, False),  # Case 1: no music, no WM
            (False, False, True),   # Case 2: no music, WM
            (True, False, False),   # Case 3: music (no duck), no WM
            (True, False, True),    # Case 4: music (no duck), WM
            (True, True, False),    # Case 5: music (duck), no WM
            (True, True, True),     # Case 6: music (duck), WM
        ]

        for nb_name in ("engine", "batch"):
            captured: List[str] = []
            ns = self._build_stitch_ns(nb_name, captured)
            stitch_fn = ns["stitch_episode_with_music_bed"]

            for case_idx, (has_music, duck_en, wm_en) in enumerate(matrix, start=1):
                with self.subTest(notebook=nb_name, case=case_idx, music=has_music, duck=duck_en, wm=wm_en):
                    ep_dir = self.tmp_root / f"t4_{nb_name}_c{case_idx}"
                    ep_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(clip1_src, ep_dir / "clip_01.mp4")

                    ep_doc = {
                        "episode_id": f"ep_{nb_name}_c{case_idx}",
                        "channel_id": "testchan",
                        "video_spec": {"width": 320, "height": 240, "fps": 24, "video_crf": 22.0},
                        "watermark": {"enabled": wm_en, "duration_sec": 2.5},
                        "watermark_enabled": wm_en,
                        "assets": {
                            "music": {
                                "mix_config": {
                                    "music_gain_db": -14.0,
                                    "ducking_enabled": duck_en,
                                    "ducking_ratio": 4.0,
                                    "fade_out_sec": 0.8,
                                }
                            }
                        },
                        "clips": [{"clip_index": 1, "num_frames": 108, "chain_from_previous": False}],
                    }
                    captured.clear()
                    kwargs: Dict[str, Any] = {"music_path": str(self.music_wav) if has_music else None}
                    if nb_name == "batch":
                        kwargs["watermark_override"] = wm_en
                    res = stitch_fn(str(ep_dir), ep_doc, **kwargs)

                    # Filtergraph assertions
                    self.assertEqual(len(captured), 1, "Expected exactly 1 stitch ffmpeg filter_complex")
                    fc = captured[0]
                    self.assertNotIn("amix", fc.lower())
                    lim_matches = re.findall(r"alimiter=[^;,\[]+", fc)
                    self.assertEqual(
                        lim_matches,
                        ["alimiter=limit=0.95:level=false"],
                        f"Expected strictly ONE unity-gain alimiter pass; got {lim_matches}",
                    )
                    if has_music and duck_en:
                        self.assertIn("sidechaincompress=", fc)
                        self.assertRegex(
                            fc,
                            r"sidechaincompress=[^;]+,aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur=[0-9.]+,atrim=0:[0-9.]+,asetpts=PTS-STARTPTS\[mduck\]",
                        )

                    # Encoded MP4 parity & RMS assertions
                    master = Path(res["master_path"])
                    self.assertTrue(master.is_file())
                    self.assertLessEqual(res["av_duration_delta_sec"], 0.10)
                    pr = _ffprobe_streams(master)
                    self.assertLessEqual(abs(pr["a_dur"] - pr["v_dur"]), 0.10)

                    out_pcm = _decode_stereo_f32_pcm(master)
                    tail_out_db = _window_rms_db(out_pcm, 3.90, 4.15)
                    self.assertGreater(
                        tail_out_db,
                        tail_raw_db - 0.60,
                        f"End-of-clip audio muted/dropped: raw={tail_raw_db:.2f}dB, out={tail_out_db:.2f}dB",
                    )
                    if not has_music:
                        mid_out_db = _window_rms_db(out_pcm, 0.50, 1.30)
                        self.assertLessEqual(
                            abs(mid_out_db - mid_raw_db),
                            0.10,
                            f"Unintended gain shift without music: raw={mid_raw_db:.3f}dB, out={mid_out_db:.3f}dB",
                        )
                    if wm_en:
                        self.assertGreater(_window_rms_db(out_pcm, 4.26, 4.48), -45.0)

            # 2-segment acrossfade test: 3.0s audio + 2.0s silent + ducked music + watermark
            with self.subTest(notebook=nb_name, case="2seg_acrossfade_mixed_silent"):
                ep_dir = self.tmp_root / f"t4_{nb_name}_2seg"
                ep_dir.mkdir(parents=True, exist_ok=True)
                _synth_h264_aac_mp4(ep_dir / "clip_01.mp4", video_dur=3.0, audio_dur=3.0, color="navy")
                _synth_h264_aac_mp4(ep_dir / "clip_02.mp4", video_dur=2.0, audio_dur=None, color="crimson")
                ep_doc = {
                    "episode_id": f"ep_{nb_name}_2seg",
                    "channel_id": "testchan",
                    "video_spec": {"width": 320, "height": 240, "fps": 24, "video_crf": 22.0},
                    "watermark": {"enabled": True, "duration_sec": 2.5},
                    "watermark_enabled": True,
                    "assets": {"music": {"mix_config": {"ducking_enabled": True, "cut_audio_crossfade_sec": 0.15}}},
                    "clips": [
                        {"clip_index": 1, "num_frames": 72, "chain_from_previous": False},
                        {"clip_index": 2, "num_frames": 48, "chain_from_previous": False},
                    ],
                }
                captured.clear()
                kwargs = {"music_path": str(self.music_wav)}
                if nb_name == "batch":
                    kwargs["watermark_override"] = True
                res2 = stitch_fn(str(ep_dir), ep_doc, **kwargs)
                self.assertEqual(len(captured), 1)
                self.assertIn("acrossfade=", captured[0])
                self.assertNotIn("amix", captured[0].lower())
                self.assertEqual(
                    re.findall(r"alimiter=[^;,\[]+", captured[0]),
                    ["alimiter=limit=0.95:level=false"],
                )
                pr2 = _ffprobe_streams(res2["master_path"])
                self.assertAlmostEqual(pr2["v_dur"], 5.0, delta=0.10)
                self.assertAlmostEqual(pr2["a_dur"], 5.0, delta=0.10)
                self.assertLessEqual(abs(pr2["a_dur"] - pr2["v_dur"]), 0.10)

    # ------------------------------------------------------------------
    # T5. Empirical FFmpeg 6.1.1 (-threads 13) + Real chain_01_to_02.mp4 Proof
    # ------------------------------------------------------------------
    def test_t5_empirical_ffmpeg_611_threads_13_regression(self) -> None:
        if not (FF61_BIN.is_file() and FF61_PROBE.is_file()):
            self.skipTest(f"FFmpeg 6.1.1 binary not installed on host at {FF61_BIN}")

        wrap_dir = self.tmp_root / "ff61_threads13_bin"
        wrap_dir.mkdir(parents=True, exist_ok=True)
        # Wrapper injects `-threads 13` before the first `-i` (matching Colab 12-vCPU VM)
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

        # Verify wrapper actually runs FFmpeg 6.1.1
        ver_out = subprocess.run([str(wrap_dir / "ffmpeg"), "-version"], capture_output=True, text=True, check=True).stdout
        self.assertIn("6.1.1", ver_out)

        if REAL_CHAIN_CLIP.is_file():
            src_clip = REAL_CHAIN_CLIP
            src_meta = _ffprobe_streams(src_clip, ffprobe_bin=str(FF61_PROBE))
            src_w = int(src_meta["video"].get("width") or 768) if "width" in (src_meta["video"] or {}) else 768
            # Probe width/height cleanly
            p_dim = json.loads(
                subprocess.run(
                    [str(FF61_PROBE), "-v", "error", "-show_entries", "stream=width,height", "-select_streams", "v:0", "-of", "json", str(src_clip)],
                    capture_output=True, text=True, check=True,
                ).stdout
            )["streams"][0]
            src_w, src_h = int(p_dim["width"]), int(p_dim["height"])
        else:
            src_w, src_h = 320, 240
            src_clip = _synth_h264_aac_mp4(
                self.tmp_root / "t5_synth_chain.mp4",
                video_dur=15.083333,
                audio_dur=15.075000,
                width=src_w,
                height=src_h,
                fps=24,
                audio_sr=32000,
                tail_burst_start=14.48,
                tail_burst_end=14.74,
            )

        raw_pcm = _decode_stereo_f32_pcm(src_clip, ffmpeg_bin=str(FF61_BIN))
        raw_mid_db = _window_rms_db(raw_pcm, 5.00, 9.00)
        raw_cards_db = _window_rms_db(raw_pcm, 14.50, 14.70)
        self.assertGreater(raw_cards_db, -30.0, f"Baseline 14.50..14.70s audio expected active; got {raw_cards_db:.2f}dB")

        with _prepend_path(wrap_dir):
            # 5a. platodoom/watermark.py on FFmpeg 6.1.1 (-threads 13)
            out_wm = self.tmp_root / "t5_ff61_watermark_py.mp4"
            res_wm = apply_platodoom_watermark(src_clip, out_wm, logo_path=self.logo_path, duration_sec=3.0, crf=24.0)
            self.assertLessEqual(res_wm["av_duration_delta_sec"], 0.10)
            pr_wm = _ffprobe_streams(out_wm, ffprobe_bin=str(FF61_PROBE))
            self.assertLessEqual(abs(pr_wm["a_dur"] - pr_wm["v_dur"]), 0.10)
            pcm_wm = _decode_stereo_f32_pcm(out_wm, ffmpeg_bin=str(FF61_BIN))
            self.assertLessEqual(abs(_window_rms_db(pcm_wm, 5.00, 9.00) - raw_mid_db), 0.10)
            self.assertLessEqual(abs(_window_rms_db(pcm_wm, 14.50, 14.70) - raw_cards_db), 0.50)
            self.assertGreater(_window_rms_db(pcm_wm, 14.80, 15.05), -38.0)

            # 5b. AST-extracted _apply_platodoom_watermark_standalone (Engine Cell[6]) on FFmpeg 6.1.1
            eng_wm_ns = _extract_wm_namespace("engine")
            out_nb_wm = self.tmp_root / "t5_ff61_nb_standalone.mp4"
            res_nb = eng_wm_ns["_apply_platodoom_watermark_standalone"](
                str(src_clip), str(out_nb_wm), logo_path=str(self.logo_path), duration_sec=3.0, crf=24.0
            )
            self.assertLessEqual(res_nb["av_duration_delta_sec"], 0.10)
            pcm_nb = _decode_stereo_f32_pcm(out_nb_wm, ffmpeg_bin=str(FF61_BIN))
            self.assertLessEqual(abs(_window_rms_db(pcm_nb, 5.00, 9.00) - raw_mid_db), 0.10)
            self.assertLessEqual(abs(_window_rms_db(pcm_nb, 14.50, 14.70) - raw_cards_db), 0.50)
            self.assertGreater(_window_rms_db(pcm_nb, 14.80, 15.05), -38.0)

            # 5c. Engine Cell[6] stitch_episode_with_music_bed on FFmpeg 6.1.1:
            #     (i) watermark only, (ii) ducked music + watermark, (iii) ducked music WITHOUT watermark
            captured: List[str] = []
            eng_st_ns = self._build_stitch_ns("engine", captured)
            for label, use_music, use_wm in [
                ("wm_only", False, True),
                ("duck_and_wm", True, True),
                ("duck_no_wm", True, False),
            ]:
                with self.subTest(ff61_engine_scenario=label):
                    ep_dir = self.tmp_root / f"t5_ff61_eng_{label}"
                    ep_dir.mkdir(parents=True, exist_ok=True)
                    os.symlink(src_clip, ep_dir / "chain_01_to_02.mp4")
                    ep_doc = {
                        "episode_id": f"ep_ff61_{label}",
                        "channel_id": "testchan",
                        "video_spec": {"width": src_w, "height": src_h, "fps": 24, "video_crf": 24.0},
                        "watermark": {"enabled": use_wm, "duration_sec": 3.0},
                        "watermark_enabled": use_wm,
                        "assets": {"music": {"mix_config": {"ducking_enabled": True, "ducking_ratio": 4.0, "music_gain_db": -16.0}}},
                        "clips": [
                            {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                            {"clip_index": 2, "num_frames": 243, "chain_from_previous": True, "continuation": {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}},
                        ],
                    }
                    captured.clear()
                    res_st = eng_st_ns["stitch_episode_with_music_bed"](
                        str(ep_dir),
                        ep_doc,
                        music_path=str(self.music_wav) if use_music else None,
                    )
                    self.assertEqual(len(captured), 1)
                    self.assertNotIn("amix", captured[0].lower())
                    self.assertEqual(
                        re.findall(r"alimiter=[^;,\[]+", captured[0]),
                        ["alimiter=limit=0.95:level=false"],
                    )
                    pr_st = _ffprobe_streams(res_st["master_path"], ffprobe_bin=str(FF61_PROBE))
                    self.assertLessEqual(abs(pr_st["a_dur"] - pr_st["v_dur"]), 0.10)
                    pcm_st = _decode_stereo_f32_pcm(res_st["master_path"], ffmpeg_bin=str(FF61_BIN))
                    cards_db = _window_rms_db(pcm_st, 14.50, 14.70)
                    self.assertLessEqual(
                        abs(cards_db - raw_cards_db),
                        0.50,
                        f"FFmpeg 6.1.1 {label} dropped/muted final dialogue: raw={raw_cards_db:.2f}dB, out={cards_db:.2f}dB",
                    )
                    if not use_music:
                        self.assertLessEqual(abs(_window_rms_db(pcm_st, 5.00, 9.00) - raw_mid_db), 0.10)
                    if use_wm:
                        self.assertGreater(_window_rms_db(pcm_st, 14.80, 15.05), -38.0)

            # 5d. Batch Cell[5] stitch_episode_with_music_bed — ducked music + watermark on FFmpeg 6.1.1
            bat_captured: List[str] = []
            bat_st_ns = self._build_stitch_ns("batch", bat_captured)
            ep_dir = self.tmp_root / "t5_ff61_bat_duck_wm"
            ep_dir.mkdir(parents=True, exist_ok=True)
            os.symlink(src_clip, ep_dir / "chain_01_to_02.mp4")
            ep_doc = {
                "episode_id": "ep_ff61_bat_duck_wm",
                "channel_id": "testchan",
                "video_spec": {"width": src_w, "height": src_h, "fps": 24, "video_crf": 24.0},
                "watermark": {"enabled": True, "duration_sec": 3.0},
                "watermark_enabled": True,
                "assets": {"music": {"mix_config": {"ducking_enabled": True, "ducking_ratio": 4.0, "music_gain_db": -16.0}}},
                "clips": [
                    {"clip_index": 1, "num_frames": 124, "chain_from_previous": False},
                    {"clip_index": 2, "num_frames": 243, "chain_from_previous": True, "continuation": {"overlap_frames": 22, "extension_frames": 238, "window_frames": 260}},
                ],
            }
            res_b = bat_st_ns["stitch_episode_with_music_bed"](
                str(ep_dir), ep_doc, music_path=str(self.music_wav), watermark_override=True
            )
            pr_b = _ffprobe_streams(res_b["master_path"], ffprobe_bin=str(FF61_PROBE))
            self.assertLessEqual(abs(pr_b["a_dur"] - pr_b["v_dur"]), 0.10)
            pcm_b = _decode_stereo_f32_pcm(res_b["master_path"], ffmpeg_bin=str(FF61_BIN))
            self.assertLessEqual(abs(_window_rms_db(pcm_b, 14.50, 14.70) - raw_cards_db), 0.50)
            self.assertGreater(_window_rms_db(pcm_b, 14.80, 15.05), -38.0)

    # ------------------------------------------------------------------
    # T6. Real-Binary Negative Fail-Fast Parity Gate Tests (All 3 Engines)
    # ------------------------------------------------------------------
    def _make_fault_ffmpeg_shim(self, mode: str) -> Path:
        """
        Creates a PATH dir containing an `ffmpeg` wrapper that passes helper calls through to real
        ffmpeg, but when encoding a `.part.mp4` temp output emits a REAL MP4 violating A/V parity:
          - mode='short_audio': 4.00s video + 3.50s audio (delta = 0.50s > 0.10s)
          - mode='no_audio':    4.00s video only (-an)
        `ffprobe` stays the real system ffprobe binary.
        """
        real_ffmpeg = shutil.which("ffmpeg")
        assert real_ffmpeg is not None
        shim_dir = self.tmp_root / f"t6_shim_{mode}"
        shim_dir.mkdir(parents=True, exist_ok=True)
        _write_executable(
            shim_dir / "ffmpeg",
            f"""#!/usr/bin/env python3
import os, subprocess, sys
real_ff = {real_ffmpeg!r}
args = sys.argv[1:]
out_arg = args[-1] if args else ""
if out_arg.endswith(".part.mp4"):
    mode = {mode!r}
    if mode == "short_audio":
        cmd = [
            real_ff, "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=navy:s=320x240:r=24:d=4.0",
            "-f", "lavfi", "-i", "aevalsrc=0.15*sin(2*PI*440*t)|0.15*sin(2*PI*440*t):s=48000:d=3.5",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", out_arg,
        ]
    else:
        cmd = [
            real_ff, "-y", "-v", "error",
            "-f", "lavfi", "-i", "color=c=navy:s=320x240:r=24:d=4.0",
            "-map", "0:v:0", "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            "-movflags", "+faststart", out_arg,
        ]
    sys.exit(subprocess.call(cmd))
os.execv(real_ff, [real_ff] + args)
""",
        )
        return shim_dir

    def test_t6_negative_fail_fast_parity_gate_all_engines(self) -> None:
        src_clip = _synth_h264_aac_mp4(self.tmp_root / "t6_src.mp4", video_dur=4.0, audio_dur=4.0)

        for mode in ("short_audio", "no_audio"):
            shim_dir = self._make_fault_ffmpeg_shim(mode)
            with _prepend_path(shim_dir):
                # 6a. platodoom/watermark.py
                with self.subTest(engine="watermark_py", mode=mode):
                    out_dir = self.tmp_root / f"t6_wmpy_{mode}"
                    out_dir.mkdir(parents=True, exist_ok=True)
                    target = out_dir / "final_wm.mp4"
                    with self.assertRaises(WatermarkError) as ctx:
                        apply_platodoom_watermark(src_clip, target, logo_path=self.logo_path, duration_sec=2.0)
                    self.assertIsInstance(ctx.exception, RuntimeError)
                    if mode == "short_audio":
                        self.assertEqual(ctx.exception.code, "WATERMARK_AV_DURATION_MISMATCH")
                        self.assertIn("parity gate", str(ctx.exception).lower())
                    else:
                        self.assertEqual(ctx.exception.code, "WATERMARK_OUTPUT_INVALID")
                    self.assertFalse(target.exists(), "Corrupt output must NOT replace target")
                    self.assertEqual(list(out_dir.glob("*.part.mp4")), [], "Temp .part.mp4 must be unlinked on failure")

                # 6b. Notebook _apply_platodoom_watermark_standalone (Turbo8 Cell[5])
                with self.subTest(engine="nb_standalone", mode=mode):
                    out_dir = self.tmp_root / f"t6_nbwm_{mode}"
                    out_dir.mkdir(parents=True, exist_ok=True)
                    target = out_dir / "final_nb_wm.mp4"
                    ns = _extract_wm_namespace("turbo8")
                    with self.assertRaises(RuntimeError) as ctx:
                        ns["_apply_platodoom_watermark_standalone"](
                            str(src_clip), str(target), logo_path=str(self.logo_path), duration_sec=2.0
                        )
                    if mode == "short_audio":
                        self.assertIn("parity gate", str(ctx.exception).lower())
                    else:
                        self.assertIn("missing", str(ctx.exception).lower())
                    self.assertFalse(target.exists())
                    self.assertEqual(list(out_dir.glob("*.part.mp4")), [])

                # 6c. Engine Cell[6] & Batch Cell[5] stitch_episode_with_music_bed
                for nb_name in ("engine", "batch"):
                    with self.subTest(engine=f"{nb_name}_stitch", mode=mode):
                        ep_dir = self.tmp_root / f"t6_{nb_name}_{mode}"
                        ep_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_clip, ep_dir / "clip_01.mp4")
                        ep_doc = {
                            "episode_id": f"ep_neg_{nb_name}_{mode}",
                            "channel_id": "testchan",
                            "video_spec": {"width": 320, "height": 240, "fps": 24},
                            "watermark": {"enabled": False},
                            "watermark_enabled": False,
                            "clips": [{"clip_index": 1, "num_frames": 96, "chain_from_previous": False}],
                        }
                        captured: List[str] = []
                        ns = self._build_stitch_ns(nb_name, captured)
                        kwargs: Dict[str, Any] = {"music_path": None}
                        if nb_name == "batch":
                            kwargs["watermark_override"] = False
                        with self.assertRaises(RuntimeError) as ctx:
                            ns["stitch_episode_with_music_bed"](str(ep_dir), ep_doc, **kwargs)
                        if mode == "short_audio":
                            self.assertIn("parity gate", str(ctx.exception).lower())
                        else:
                            self.assertIn("missing", str(ctx.exception).lower())
                        self.assertFalse((ep_dir / f"master_ep_neg_{nb_name}_{mode}.mp4").exists())
                        self.assertEqual(list(ep_dir.glob("*.part.mp4")), [])


if __name__ == "__main__":
    unittest.main()
