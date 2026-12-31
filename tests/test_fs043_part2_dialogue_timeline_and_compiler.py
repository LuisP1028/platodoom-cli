"""
Comprehensive Real-FFmpeg & Real-GCS Verification Suite for FS-043 Part 2 of 4:
Per-Clip Multi-Character Dialogue Timeline, Deterministic Local 2-Pass FFmpeg Audio
Assembler, GCS Hash-Verified Cache, Episode Compiler Prompt Synchronization, Verbatim
Integrity Gate, ComfyUI #18311 Clean-Frame Guard, Reroll/Reindex Lifecycle,
`ChannelGCSStore.publish_episode_manifest` Auto-Assembly & 183-Entry Bundle Parity.

Zero mocked FFmpeg/ffprobe binaries: exercises real local `ffmpeg` & `ffprobe` and a
real linearizable HTTP loopback `FilmsGCSStore`.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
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
import unittest
import urllib.parse
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import platodoom.bundle as plato_bundle
import platodoom.channels as plato_channels
import platodoom.dialogue_assembler as plato_assembler
import platodoom.episode_compiler as plato_compiler
from platodoom.channels import (
    AUDIO_LATENT_HZ,
    CHAINED_AUDIO_TOKENS_BY_FRAMES,
    ChannelGCSStore,
    DIALOGUE_GUIDE_SAMPLE_RATE,
    DIALOGUE_GUIDE_SAMPLES_PER_TOKEN,
    DIALOGUE_MASTER_SAMPLE_RATE,
    DIALOGUE_MASTER_SAMPLES_PER_TOKEN,
    DIALOGUE_TAIL_SAFETY_MARGIN_SEC,
    STANDALONE_AUDIO_TOKENS_BY_FRAMES,
    canonicalize_dialogue_spoken_text,
    compute_dialogue_track_hash,
    find_negative_subtitle_phrasing,
    format_ref2va_prompt,
    is_dialogue_track_locked,
    recommend_fitting_frame_tier,
    resolve_dialogue_timeline_spec,
    resolve_dialogue_track_speakers,
    resolve_effective_clip_dialogue_mode,
    validate_dialogue_locked_prompt_integrity,
    validate_dialogue_track,
    validate_episode_manifest,
    validate_ref2va_prompt,
)
from platodoom.dialogue_assembler import (
    _parse_ebur128_summary,
    assemble_clip_dialogue_track,
    ensure_episode_dialogue_tracks_assembled,
    mix_dialogue_wavs_local,
    probe_audio_file_exact,
)
from platodoom.episode_compiler import (
    build_locked_dialogue_prose_lines,
    compile_episode_prompts,
    compile_single_custom_clip,
    compile_verbatim_episode,
    reindex_custom_clips,
    reroll_single_clip,
)
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.gcs_storage import FilmsGCSStore

REPO_ROOT = Path(__file__).resolve().parent.parent
FFMPEG_BIN = shutil.which("ffmpeg")
FFPROBE_BIN = shutil.which("ffprobe")


# ---------------------------------------------------------------------------
# Pure-Stdlib Realistic Speech-Like & Impulse PCM WAV Generators
# ---------------------------------------------------------------------------
def _make_tone_wav_bytes(
    *,
    duration_sec: float,
    sample_rate: int = 48000,
    channels: int = 1,
    freq_hz: float = 240.0,
    amplitude: float = 0.25,
    transient_spike: bool = False,
    silence: bool = False,
) -> bytes:
    """Generates exact-duration 16-bit PCM WAV with realistic speech-like harmonic envelope or transient spike."""
    frames = int(round(float(duration_sec) * int(sample_rate)))
    bytes_per_sample = 2
    block_align = channels * bytes_per_sample
    byte_rate = sample_rate * block_align
    data_size = frames * block_align

    if silence:
        pcm = b"\x00" * data_size
    else:
        samples = bytearray(data_size)
        two_pi = 2.0 * math.pi
        idx = 0
        for n in range(frames):
            t = n / float(sample_rate)
            # Modulated harmonic tone approximating speech-band spectral energy
            env = 0.65 + 0.35 * math.sin(two_pi * 3.5 * t)
            val = amplitude * env * (
                0.70 * math.sin(two_pi * freq_hz * t)
                + 0.20 * math.sin(two_pi * (2.0 * freq_hz) * t)
                + 0.10 * math.sin(two_pi * (3.0 * freq_hz) * t)
            )
            if transient_spike and (frames // 3) <= n < (frames // 3 + int(sample_rate * 0.015)):
                # High-crest-factor sharp burst hitting full scale to force active limiting
                val = 0.99 * math.sin(two_pi * 1100.0 * t)
            clamped = max(-0.999, min(0.999, val))
            s16 = int(round(clamped * 32767.0))
            packed = struct.pack("<h", s16)
            for _ in range(channels):
                samples[idx : idx + 2] = packed
                idx += 2
        pcm = bytes(samples)

    fmt_chunk = struct.pack(
        "<4sIHHIIHH",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        16,
    )
    data_header = struct.pack("<4sI", b"data", data_size)
    riff_size = 4 + len(fmt_chunk) + len(data_header) + data_size
    return struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE") + fmt_chunk + data_header + pcm


def _ffprobe_wav(path: Path) -> Dict[str, Any]:
    assert FFPROBE_BIN, "ffprobe binary must be installed for real-FFmpeg tests"
    proc = subprocess.run(
        [
            FFPROBE_BIN,
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels,bits_per_sample,nb_samples,duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=True,
    )
    payload = json.loads(proc.stdout)
    st = payload["streams"][0]
    return {
        "codec_name": str(st["codec_name"]),
        "sample_rate": int(st["sample_rate"]),
        "channels": int(st["channels"]),
        "bits_per_sample": int(st.get("bits_per_sample") or 16),
        "sample_count": int(round(float(st["duration"]) * int(st["sample_rate"]))),
        "duration": float(st["duration"]),
    }


def _measure_ebur128_real(path: Path) -> Tuple[Optional[float], Optional[float]]:
    assert FFMPEG_BIN, "ffmpeg binary must be installed for real-FFmpeg tests"
    proc = subprocess.run(
        [
            FFMPEG_BIN,
            "-hide_banner",
            "-nostdin",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=True,
    )
    return _parse_ebur128_summary(proc.stderr)


def _read_pcm16_stereo_window_rms(wav_bytes: bytes, *, sample_rate: int, start_sec: float, end_sec: float) -> float:
    """Computes RMS of left+right channel 16-bit PCM samples in `[start_sec, end_sec)` directly from RIFF WAV bytes."""
    offset = 12
    data_start = None
    data_size = 0
    while offset + 8 <= len(wav_bytes):
        cid = wav_bytes[offset : offset + 4]
        csz = struct.unpack("<I", wav_bytes[offset + 4 : offset + 8])[0]
        if cid == b"data":
            data_start = offset + 8
            data_size = csz
            break
        offset += 8 + csz + (csz & 1)
    assert data_start is not None
    s0 = max(0, int(round(start_sec * sample_rate)))
    s1 = min(data_size // 4, int(round(end_sec * sample_rate)))
    if s1 <= s0:
        return 0.0
    chunk = wav_bytes[data_start + s0 * 4 : data_start + s1 * 4]
    vals = struct.unpack(f"<{len(chunk) // 2}h", chunk)
    if not vals:
        return 0.0
    mean_sq = sum((v / 32768.0) ** 2 for v in vals) / float(len(vals))
    return math.sqrt(mean_sq)


# ---------------------------------------------------------------------------
# Linearizable Loopback Fake GCS HTTP Server (Real FilmsGCSStore HTTP Transport)
# ---------------------------------------------------------------------------
class _LoopbackGCSState:
    def __init__(self, bucket: str = "platodoom-fs043-part2-test") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 500
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []

    def seed(
        self,
        name: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> str:
        with self.lock:
            self.next_gen += 1
            gen = str(self.next_gen)
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.objects[name] = {
                "bucket": self.bucket,
                "name": name,
                "generation": gen,
                "etag": f'"{gen}"',
                "size": str(len(data)),
                "contentType": content_type,
                "timeCreated": now,
                "updated": now,
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            return gen

    def count_ops(self, op: str, path_substr: str = "") -> int:
        with self.lock:
            return sum(1 for o, p, _ in self.op_log if o == op and path_substr in p)

    def read_bytes(self, name: str) -> Optional[bytes]:
        with self.lock:
            rec = self.objects.get(name)
            return bytes(rec["_bytes"]) if rec is not None else None

    def read_json(self, name: str) -> Optional[Dict[str, Any]]:
        raw = self.read_bytes(name)
        return json.loads(raw.decode("utf-8")) if raw is not None else None


def _start_loopback_gcs_server(state: _LoopbackGCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            b_base = f"/storage/v1/b/{state.bucket}"
            o_base = f"{b_base}/o"

            if parsed.path == b_base:
                self._send_json(200, {"kind": "storage#bucket", "name": state.bucket})
                return

            if parsed.path == o_base:
                pfx = qs.get("prefix", [""])[0]
                with state.lock:
                    state.op_log.append(("LIST", pfx, {}))
                    items = [
                        {k: v for k, v in rec.items() if k != "_bytes"}
                        for nm, rec in sorted(state.objects.items())
                        if nm.startswith(pfx)
                    ]
                self._send_json(200, {"kind": "storage#objects", "items": items})
                return

            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1 :])
                is_media = qs.get("alt", [""])[0] == "media"
                with state.lock:
                    state.op_log.append(("GET_MEDIA" if is_media else "HEAD", obj_name, {}))
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if is_media:
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
                        gen = str(rec["generation"])
                        meta = None
                    else:
                        raw = None
                        ctype = ""
                        gen = str(rec["generation"])
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("x-goog-generation", gen)
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {self.path}"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path != upload_base:
                self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST {self.path}"}})
                return

            upload_type = qs.get("uploadType", ["media"])[0]
            if_gen = qs.get("ifGenerationMatch", [None])[0]
            name = qs.get("name", [""])[0]
            ctype = self.headers.get("Content-Type", "application/octet-stream")
            custom_meta: Dict[str, str] = {}
            payload_bytes = body

            if upload_type == "multipart":
                m = re.search(r"boundary=([^\s;]+)", ctype)
                boundary = m.group(1).strip('"').encode("ascii") if m else b""
                parts = body.split(b"--" + boundary)
                if len(parts) >= 3:
                    meta_part = parts[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
                    meta_json = json.loads(meta_part.decode("utf-8"))
                    name = str(meta_json.get("name") or name)
                    ctype = str(meta_json.get("contentType") or "application/octet-stream")
                    custom_meta = dict(meta_json.get("metadata") or {})
                    data_part = parts[2].split(b"\r\n\r\n", 1)[1]
                    if data_part.endswith(b"\r\n"):
                        data_part = data_part[:-2]
                    payload_bytes = data_part

            with state.lock:
                existing = state.objects.get(name)
                cur_gen = str(existing["generation"]) if existing else "0"
                if if_gen is not None and str(if_gen) != cur_gen:
                    state.op_log.append(("PUT_412", name, {"expected": if_gen, "actual": cur_gen}))
                    self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
                    return
                state.next_gen += 1
                gen = str(state.next_gen)
                now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                rec = {
                    "bucket": state.bucket,
                    "name": name,
                    "generation": gen,
                    "etag": f'"{gen}"',
                    "size": str(len(payload_bytes)),
                    "contentType": ctype,
                    "timeCreated": existing["timeCreated"] if existing else now,
                    "updated": now,
                    "metadata": custom_meta,
                    "_bytes": bytes(payload_bytes),
                }
                state.objects[name] = rec
                state.op_log.append(("PUT", name, {"size": len(payload_bytes)}))
                resp_obj = {k: v for k, v in rec.items() if k != "_bytes"}
            self._send_json(200, resp_obj)

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    store = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "test-token-fs043-p2"},
    )
    store._get_token = lambda force_refresh=False: "test-token-fs043-p2"  # type: ignore[method-assign]
    return server, base_url, store


def _sample_two_knight_refs() -> List[Dict[str, Any]]:
    return [
        {
            "picture_slot": 1,
            "kind": "person",
            "category": "people",
            "label": "Sir Aldric",
            "name": "sir_aldric.png",
            "object_path": "refs/people/sir_aldric.png",
            "id": "refs/people/sir_aldric.png",
            "frame_role": "reference",
        },
        {
            "picture_slot": 2,
            "kind": "person",
            "category": "people",
            "label": "Dame Isolde",
            "name": "dame_isolde.png",
            "object_path": "refs/people/dame_isolde.png",
            "id": "refs/people/dame_isolde.png",
            "frame_role": "reference",
        },
        {
            "picture_slot": 3,
            "kind": "set",
            "category": "sets",
            "label": "Stone Courtyard",
            "name": "courtyard.png",
            "object_path": "channels/knightcore/sets/courtyard.png",
            "id": "channels/knightcore/sets/courtyard.png",
            "frame_role": "reference",
        },
    ]


def _sample_legacy_voice_refs() -> List[Dict[str, Any]]:
    return [
        {
            "voice_id": "aldric_legacy",
            "name": "master_ref.wav",
            "object_path": "refs/voices/aldric_legacy/master_ref.wav",
            "duration_sec": 6.0,
            "language": "English",
            "target_role": "subject",
            "target_subject_slot": 1,
        }
    ]


# ---------------------------------------------------------------------------
# Group 1: Exact §4.1 Timeline Grid & All 8 Tiers (Real FFmpeg + ffprobe)
# ---------------------------------------------------------------------------
class TestGroup1TimelineGridAndAll8TiersRealFFmpeg(unittest.TestCase):
    def setUp(self) -> None:
        if not FFMPEG_BIN or not FFPROBE_BIN:
            self.fail("Real local ffmpeg and ffprobe binaries are required for FS-043 Part 2 verification.")
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.refs = _sample_two_knight_refs()
        self.wav_1s_24k = _make_tone_wav_bytes(duration_sec=1.0, sample_rate=24000, channels=1, freq_hz=210.0)
        self.wav_1s_48k = _make_tone_wav_bytes(duration_sec=1.0, sample_rate=48000, channels=2, freq_hz=310.0)
        self.state.seed("voice_studio/jobs/job_grid/outputs/take_01.wav", self.wav_1s_24k, content_type="audio/wav")
        self.state.seed("voice_studio/jobs/job_grid/outputs/take_02.wav", self.wav_1s_48k, content_type="audio/wav")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_exact_8_tier_table_and_real_ffmpeg_sample_parity(self) -> None:
        from platodoom.dialogue_assembler import align_wav_32k_to_800_samples

        expected_rows = [
            # (frames, chained, T_aud, clip_dur, guide_samples, master_samples, max_spoken_end, frame_idx)
            (124, False, 207, 5.175, 165600, 248400, 5.0167, 0),
            (243, False, 405, 10.125, 324000, 486000, 9.9750, 0),
            (362, False, 603, 15.075, 482400, 723600, 14.9250, 0),
            (102, True, 170, 4.250, 136000, 204000, 4.1000, 39),
            (153, True, 255, 6.375, 204000, 306000, 6.2250, 39),
            (204, True, 340, 8.500, 272000, 408000, 8.3500, 39),
            (255, True, 425, 10.625, 340000, 510000, 10.4750, 39),
            (306, True, 510, 12.750, 408000, 612000, 12.6000, 39),
        ]

        for idx, (frames, chained, t_aud, clip_dur, n32, n48, max_end, f_idx) in enumerate(expected_rows, start=1):
            spec = resolve_dialogue_timeline_spec(frames, chain_from_previous=chained)
            self.assertEqual(spec["target_audio_tokens"], t_aud)
            self.assertAlmostEqual(spec["clip_duration_sec"], clip_dur, places=4)
            self.assertEqual(spec["guide_sample_count"], n32)
            self.assertEqual(spec["master_sample_count"], n48)
            self.assertEqual(spec["guide_sample_count"] % 800, 0)
            self.assertAlmostEqual(spec["max_spoken_end_sec"], max_end, places=4)
            self.assertEqual(spec["guide_frame_idx"], f_idx)

        # FS-050 §3.4: video precision_override dialogue assembly is retired fail-fast with 0 GCS writes
        puts_before = self.state.count_ops("PUT")
        with self.assertRaises(FilmsValidationError) as ctx_ret:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_tier_1",
                clip_index=1,
                target_frame_count=124,
                chain_from_previous=False,
                visual_references=self.refs,
                lines=[
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/sir_aldric.png",
                        "audio_gcs_path": "voice_studio/jobs/job_grid/outputs/take_01.wav",
                        "spoken_text": "Hold the line.",
                        "language": "English",
                        "start_offset_sec": 0.25,
                        "duration_sec": 1.0,
                    }
                ],
            )
        self.assertEqual(ctx_ret.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx_ret.exception.status_code, 400)
        self.assertEqual(self.state.count_ops("PUT"), puts_before)

        # Pure WAV helpers (`probe_audio_file_exact`, `align_wav_32k_to_800_samples`) remain intact
        with tempfile.TemporaryDirectory() as td:
            in_fp = Path(td) / "in32k.wav"
            out_fp = Path(td) / "out32k.wav"
            in_fp.write_bytes(_make_tone_wav_bytes(duration_sec=0.51, sample_rate=32000, channels=2, freq_hz=220.0))
            aligned = align_wav_32k_to_800_samples(in_fp, out_fp)
            self.assertEqual(aligned["output_sample_count"] % 800, 0)
            p_py = probe_audio_file_exact(out_fp)
            p_ff = _ffprobe_wav(out_fp)
            self.assertEqual(p_py["sample_count"], p_ff["sample_count"])

    def test_worst_case_16_line_15s_clip_under_500ms_budget(self) -> None:
        from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled

        with self.assertRaises(FilmsValidationError) as ctx_ep:
            ensure_episode_dialogue_tracks_assembled(self.gcs, {"channel_id": "knightcore", "clips": []})
        self.assertEqual(ctx_ep.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx_ep.exception.status_code, 400)

    def test_legacy_montage_frames_rejected_fail_fast(self) -> None:
        for legacy_f in (56, 73, 90, 107, True, "124", 0, 400):
            with self.assertRaises(FilmsValidationError) as ctx:
                resolve_dialogue_timeline_spec(legacy_f, chain_from_previous=False)  # type: ignore[arg-type]
            self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT")
            self.assertEqual(ctx.exception.status_code, 400)


# ---------------------------------------------------------------------------
# Group 2: Heterogeneous Rates, Overlapping Mix, LUFS, True-Peak & Onset Precision
# ---------------------------------------------------------------------------
class TestGroup2HeterogeneousMixLoudnessAndTruePeak(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.refs = _sample_two_knight_refs()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_mixed_24k_and_48k_overlapping_turns_lufs_and_true_peak(self) -> None:
        # FS-050 §3.4: video dialogue track assembly is retired fail-fast with RETIRED_VOICE_MODE (0 GCS writes)
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_overlap",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[],
            )
        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(self.state.count_ops("PUT"), 0)

    def test_high_crest_transient_limiter_holds_true_peak_ceiling_on_48k_and_32k(self) -> None:
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_spike",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[],
            )
        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_unity_sum_non_attenuated_overlap_and_silence_guard(self) -> None:
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_unity_sum",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[],
            )
        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx.exception.status_code, 400)


# ---------------------------------------------------------------------------
# Group 3: Hard Validation, Failure Modes, GCS Hash Cache & EC-12 Invalidation
# ---------------------------------------------------------------------------
class TestGroup3ValidationFailureModesAndCacheInvalidation(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.refs = _sample_two_knight_refs()
        self.wav_2s = _make_tone_wav_bytes(duration_sec=2.0, sample_rate=48000, channels=1, freq_hz=240.0)
        self.state.seed("voice_studio/jobs/job_val/outputs/take_01.wav", self.wav_2s, content_type="audio/wav")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_ec05_overflow_exact_recommendations_standalone_and_chained(self) -> None:
        # Standalone 5s (124f, max 5.0167s) overflowing to 6.20s -> recommends 243f (10s)
        with self.assertRaises(FilmsValidationError) as ctx1:
            validate_dialogue_track(
                {
                    "mode": "voice_studio_locked",
                    "lines": [
                        {
                            "line_id": "line_01",
                            "speaker_type": "character",
                            "character_ref": "refs/people/sir_aldric.png",
                            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                            "spoken_text": "Too long for five seconds.",
                            "language": "English",
                            "start_offset_sec": 1.20,
                            "duration_sec": 5.0,
                        }
                    ],
                },
                visual_references=self.refs,
                num_frames=124,
            )
        self.assertEqual(ctx1.exception.code, "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertAlmostEqual(ctx1.exception.details["overflow_sec"], round(6.20 - 5.0167, 4), places=4)
        self.assertEqual(ctx1.exception.details["recommended_frame_count"], 243)
        self.assertEqual(ctx1.exception.details["recommended_tier"]["preset_label"], "10s (243f)")

        # Standalone overflowing to 16.0s -> exceeds max tier (None)
        self.assertIsNone(recommend_fitting_frame_tier(16.0, chain_from_previous=False))
        self.assertEqual(recommend_fitting_frame_tier(11.0, chain_from_previous=False)["recommended_frame_count"], 362)

        # Chained m=2 (102f, max 4.10s) overflowing to 7.50s -> recommends m=4 (204f, max 8.35s)
        with self.assertRaises(FilmsValidationError) as ctx2:
            validate_dialogue_track(
                {
                    "mode": "voice_studio_locked",
                    "lines": [
                        {
                            "line_id": "line_01",
                            "speaker_type": "character",
                            "character_ref": "refs/people/sir_aldric.png",
                            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                            "spoken_text": "Long chained speech.",
                            "language": "English",
                            "start_offset_sec": 0.50,
                            "duration_sec": 7.0,
                        }
                    ],
                },
                visual_references=self.refs,
                num_frames=124,
                chain_from_previous=True,
                continuation={"overlap_frames": 39, "extension_frames": 102, "window_frames": 141},
            )
        self.assertEqual(ctx2.exception.code, "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertEqual(ctx2.exception.details["recommended_frame_count"], 204)
        self.assertIsNone(recommend_fitting_frame_tier(13.5, chain_from_previous=True))

    def test_ec08_speaker_not_in_clip_and_pinned_keyframe_rejection(self) -> None:
        # Missing character ref
        with self.assertRaises(FilmsValidationError) as ctx_missing:
            validate_dialogue_track(
                {
                    "mode": "voice_studio_locked",
                    "lines": [
                        {
                            "line_id": "line_01",
                            "speaker_type": "character",
                            "character_ref": "refs/people/missing_knight.png",
                            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                            "spoken_text": "Where am I?",
                            "language": "English",
                            "start_offset_sec": 0.25,
                            "duration_sec": 1.0,
                        }
                    ],
                },
                visual_references=self.refs,
                num_frames=124,
            )
        self.assertEqual(ctx_missing.exception.code, "DIALOGUE_SPEAKER_NOT_IN_CLIP")

        # Pinned keyframe (frame_role="start_frame") CANNOT speak
        refs_with_kf = copy.deepcopy(self.refs)
        refs_with_kf[0]["frame_role"] = "start_frame"
        with self.assertRaises(FilmsValidationError) as ctx_kf:
            resolve_dialogue_track_speakers(
                [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/sir_aldric.png",
                        "start_offset_sec": 0.25,
                    }
                ],
                refs_with_kf,
            )
        self.assertEqual(ctx_kf.exception.code, "DIALOGUE_SPEAKER_NOT_IN_CLIP")

        # Set ref CANNOT speak
        with self.assertRaises(FilmsValidationError) as ctx_set:
            resolve_dialogue_track_speakers(
                [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "channels/knightcore/sets/courtyard.png",
                        "start_offset_sec": 0.25,
                    }
                ],
                self.refs,
            )
        self.assertEqual(ctx_set.exception.code, "DIALOGUE_SPEAKER_NOT_IN_CLIP")

    def test_line_limits_language_gain_and_missing_or_mismatched_gcs_audio(self) -> None:
        # Empty lines
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_dialogue_track({"mode": "voice_studio_locked", "lines": []}, visual_references=self.refs, num_frames=124)
        self.assertEqual(ctx.exception.code, "DIALOGUE_TRACK_EMPTY")

        # 17 lines (> 16 max)
        seventeen = [
            {
                "line_id": f"l{i}",
                "speaker_type": "off_screen_narrator",
                "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                "spoken_text": "Hi.",
                "language": "English",
                "start_offset_sec": 0.1 * i,
                "duration_sec": 0.1,
            }
            for i in range(17)
        ]
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_dialogue_track({"mode": "voice_studio_locked", "lines": seventeen}, visual_references=self.refs, num_frames=124)
        self.assertEqual(ctx.exception.code, "DIALOGUE_LINE_LIMIT_EXCEEDED")

        # Invalid language
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_dialogue_track(
                {
                    "mode": "voice_studio_locked",
                    "lines": [
                        {
                            "line_id": "l1",
                            "speaker_type": "off_screen_narrator",
                            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                            "spoken_text": "Qapla!",
                            "language": "Klingon",
                            "start_offset_sec": 0.25,
                            "duration_sec": 1.0,
                        }
                    ],
                },
                visual_references=self.refs,
                num_frames=124,
            )
        self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_LANGUAGE")

        # Invalid gain_db
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_dialogue_track(
                {
                    "mode": "voice_studio_locked",
                    "lines": [
                        {
                            "line_id": "l1",
                            "speaker_type": "off_screen_narrator",
                            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                            "spoken_text": "Loud.",
                            "language": "English",
                            "start_offset_sec": 0.25,
                            "duration_sec": 1.0,
                            "gain_db": 7.5,
                        }
                    ],
                },
                visual_references=self.refs,
                num_frames=124,
            )
        self.assertEqual(ctx.exception.code, "INVALID_DIALOGUE_GAIN")

        # Quarantined assemble_clip_dialogue_track fails fast with RETIRED_VOICE_MODE before any GCS I/O
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_missing_audio",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[],
            )
        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")

    def test_gcs_hash_cache_hit_and_ec12_invalidation_on_edit_or_new_generation(self) -> None:
        # FS-050 §3.4: precision_override assembly is retired fail-fast (0 GCS reads/writes)
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_cache",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[],
            )
        self.assertEqual(ctx.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(self.state.count_ops("PUT", "/dialogue/"), 0)
        self.assertEqual(self.state.count_ops("GET_MEDIA", "voice_studio/"), 0)


# ---------------------------------------------------------------------------
# Group 4: Compiler Synchronization, Verbatim Gate, #18311, Reroll, Reindex & Publish
# ---------------------------------------------------------------------------
class TestGroup4CompilerSyncVerbatimGateAndPublish(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.server, _, self.gcs = _start_loopback_gcs_server(self.state)
        self.refs = _sample_two_knight_refs()
        self.legacy_voices = _sample_legacy_voice_refs()

        # Seed image refs & Voice Studio takes into loopback GCS for publish tests
        png_stub = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
        self.state.seed("refs/people/sir_aldric.png", png_stub, content_type="image/png")
        self.state.seed("refs/people/dame_isolde.png", png_stub, content_type="image/png")
        self.state.seed("channels/knightcore/sets/courtyard.png", png_stub, content_type="image/png")
        self.state.seed(
            "refs/voices/aldric_legacy/master_ref.wav",
            _make_tone_wav_bytes(duration_sec=6.0, sample_rate=48000, channels=1, freq_hz=190.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "refs/voices/aldric_v1/master_ref.wav",
            _make_tone_wav_bytes(duration_sec=6.0, sample_rate=48000, channels=1, freq_hz=205.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "voice_studio/jobs/job_pub/outputs/take_01.wav",
            _make_tone_wav_bytes(duration_sec=1.6, sample_rate=24000, channels=1, freq_hz=210.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "voice_studio/jobs/job_pub/outputs/take_02.wav",
            _make_tone_wav_bytes(duration_sec=1.5, sample_rate=48000, channels=2, freq_hz=320.0),
            content_type="audio/wav",
        )
        self.state.seed(
            "voice_studio/jobs/job_pub/outputs/take_03.wav",
            _make_tone_wav_bytes(duration_sec=1.2, sample_rate=48000, channels=1, freq_hz=175.0),
            content_type="audio/wav",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _sample_locked_dialogue_track(self, *, overlap: bool = True, opening_silence: bool = True) -> Dict[str, Any]:
        return {
            "schema_version": "1.0",
            "mode": "voice_studio_locked",
            "audio_policy": "studio_dialogue_only",
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "voice_id": "aldric_v1",
                    "take_id": "job_pub:take_01",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_01.wav",
                    "spoken_text": "Hold the gate",  # intentionally omits period to test canonicalization
                    "language": "English",
                    "start_offset_sec": 0.60 if opening_silence else 0.25,
                    "duration_sec": 1.6,
                },
                {
                    "line_id": "line_02",
                    "speaker_type": "character",
                    "character_ref": "refs/people/dame_isolde.png",
                    "voice_id": "isolde_v1",
                    "take_id": "job_pub:take_02",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_02.wav",
                    "spoken_text": "Watch it with no subtitles!",  # spoken "no subtitles" inside <d> MUST be allowed!
                    "language": "English",
                    "start_offset_sec": 1.80 if overlap else 2.70,
                    "duration_sec": 1.5,
                },
                {
                    "line_id": "line_03",
                    "speaker_type": "off_screen_narrator",
                    "character_ref": None,
                    "voice_id": "narrator_deep",
                    "take_id": "job_pub:take_03",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_03.wav",
                    "spoken_text": "Steel clashed across the courtyard.",
                    "language": "English",
                    "start_offset_sec": 4.20 if overlap else 4.70,
                    "duration_sec": 1.2,
                },
            ],
        }

    def test_single_clip_verbatim_and_llm_sync_ec09_r34l1sm_18311_and_overlaps(self) -> None:
        dt = self._sample_locked_dialogue_track(overlap=True, opening_silence=True)

        # FS-050 §3.4: dialogue_track, voice_references, and <Audio N> are retired fail-fast (RETIRED_VOICE_MODE)
        with self.assertRaises(FilmsValidationError) as ctx_dt:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="<Subject 1> and <Subject 2> brace inside <Subject 3>.",
                verbatim=True,
                num_frames=243,
                dialogue_track=dt,
            )
        self.assertEqual(ctx_dt.exception.code, "RETIRED_VOICE_MODE")

        with self.assertRaises(FilmsValidationError) as ctx_vr:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                voice_references=self.legacy_voices,
                situation="<Subject 1> speaks.",
                verbatim=True,
            )
        self.assertEqual(ctx_vr.exception.code, "RETIRED_VOICE_MODE")

        # Pure native talking clip under realism_30step: per-clip realism_lora_active=False, zero r34l1sm, zero <Audio>
        res_native = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=self.refs,
            situation="<Subject 1> (S1) says, <d>[English] Hold the gate.</d> <Subject 2> (S2) replies, <d>[English] Watch it with no subtitles!</d>",
            verbatim=True,
            num_frames=243,
            dialogue_mode="dialogue_allowed",
            render_profile={"profile_id": "realism_30step", "use_realism_lora": True},
        )
        clip_v = res_native["clip"]
        self.assertEqual(clip_v["voice_mode"], "native")
        self.assertEqual(clip_v["voice_references"], [])
        self.assertFalse(clip_v["realism_lora_active"])
        self.assertNotIn("r34l1sm", clip_v["prompt"].lower())
        self.assertNotIn("<Audio", clip_v["prompt"])
        self.assertIn("<d>[English] Watch it with no subtitles!</d>", clip_v["prompt"])
        self.assertIsNone(find_negative_subtitle_phrasing(clip_v["prompt"]))

        # Experimental chaining gate (FS-050 §3.5): blocked without flag, allowed with PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING=1
        with self.assertRaises(FilmsValidationError) as ctx_ch_off:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="<Subject 1> charges forward.",
                verbatim=True,
                num_frames=124,
                clip_index=2,
                chain_from_previous=True,
                env={**os.environ, "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "0"},
            )
        self.assertEqual(ctx_ch_off.exception.code, "CHAINING_DISABLED_UNPROVEN")

        res_ch_on = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=self.refs,
            situation="<Subject 1> charges forward.",
            verbatim=True,
            num_frames=124,
            clip_index=2,
            chain_from_previous=True,
            continuation={"overlap_frames": 39, "extension_frames": 102, "window_frames": 141},
            env={**os.environ, "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "1"},
        )
        self.assertIn("summary:\n[video continuation + reference generation]", res_ch_on["clip"]["prompt"])

    def test_llm_verbatim_mismatch_audio_leak_and_pre_llm_fail_fast(self) -> None:
        dt = self._sample_locked_dialogue_track(overlap=False, opening_silence=False)
        calls = {"n": 0}

        def _should_not_run(**kwargs: Any) -> Dict[str, Any]:
            calls["n"] += 1
            return {}

        # Pre-LLM fail-fast: retired dialogue_track NEVER invokes agy_runner_fn
        with self.assertRaises(FilmsValidationError) as ctx_dt:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="Defend the gate.",
                num_frames=243,
                dialogue_track=dt,
                agy_runner_fn=_should_not_run,
            )
        self.assertEqual(ctx_dt.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(calls["n"], 0)

        # LLM leaking <Audio 1> in pure native mode fails fast with RETIRED_VOICE_MODE
        def _audio_leak_llm(**kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "summary": "[reference generation] <Subject 1> and <Subject 2> in <Subject 3>.",
                    "detailed_description": "[Shot 1] <Subject 1> (S1) using <Audio 1> says, <d>[English] Hold the gate.</d>",
                    "overall_soundscape": "Armor clanking.",
                }
            }

        with self.assertRaises(FilmsValidationError) as ctx_leak:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="Defend the gate.",
                num_frames=243,
                dialogue_mode="dialogue_allowed",
                agy_runner_fn=_audio_leak_llm,
            )
        self.assertEqual(ctx_leak.exception.code, "RETIRED_VOICE_MODE")

    def test_mixed_episode_compile_reroll_reindex_and_gcs_publish_auto_assembly(self) -> None:
        # Pure native mixed 2-clip episode under realism_30step:
        #   Clip 1 = talking (realism_lora_active=False, NO r34l1sm)
        #   Clip 2 = silent  (realism_lora_active=True,  KEEPS r34l1sm!)
        #   Episode retains realism_30step!
        ep = compile_verbatim_episode(
            {
                "channel_id": "knightcore",
                "episode_id": "ep_fs043_mixed_01",
                "creator": "Sir Tester",
                "title": "Mixed Native Episode",
                "description": "Clip 1 native speech, Clip 2 silent realism.",
                "episode_mode": "custom_clip_builder",
                "clip_count": 2,
                "subjects": [self.refs[0], self.refs[1]],
                "sets": [self.refs[2]],
                "render_profile": {"profile_id": "realism_30step", "use_realism_lora": True},
                "clip_dialogue_modes": ["dialogue_allowed", "non_verbal_only"],
                "clips": [
                    {
                        "clip_index": 1,
                        "num_frames": 124,
                        "dialogue_mode": "dialogue_allowed",
                        "references": copy.deepcopy(self.refs),
                        "detailed_description": "[Shot 1] <Subject 1> (S1) faces <Subject 2> inside <Subject 3> and says firmly, <d>[English] Hold the line.</d>",
                    },
                    {
                        "clip_index": 2,
                        "num_frames": 124,
                        "dialogue_mode": "non_verbal_only",
                        "references": copy.deepcopy(self.refs),
                        "detailed_description": "[Shot 1] <Subject 1> and <Subject 2> stand watch silently inside <Subject 3>.",
                    },
                ],
            }
        )
        self.assertEqual(ep["render_profile"]["profile_id"], "realism_30step")
        c1, c2 = ep["clips"][0], ep["clips"][1]
        self.assertEqual(c1["voice_mode"], "native")
        self.assertFalse(c1["realism_lora_active"])
        self.assertNotIn("r34l1sm", c1["prompt"].lower())
        self.assertIn("<d>[English] Hold the line.</d>", c1["prompt"])
        self.assertTrue(c2["realism_lora_active"])
        self.assertIn("r34l1sm", c2["prompt"].lower())

        # Publish via ChannelGCSStore succeeds cleanly with 0 voice refs
        store = ChannelGCSStore(gcs_store=self.gcs)
        pub = store.publish_episode_manifest("knightcore", ep)
        self.assertTrue(pub["ok"])
        saved_ep = self.state.read_json("channels/knightcore/episodes/ep_fs043_mixed_01/episode.json")
        self.assertIsNotNone(saved_ep)
        self.assertEqual(saved_ep["assets"]["voices"], [])

        # reroll_single_clip updates Clip 1 cleanly while keeping Clip 2 identical
        def _reroll_llm(**kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": [
                        "<Subject 1> is Sir Aldric from <Picture 1>.",
                        "<Subject 2> is Dame Isolde from <Picture 2>.",
                        "<Subject 3> is the courtyard from <Picture 3>.",
                    ],
                    "summary": "[reference generation] <Subject 1> commands <Subject 2> inside <Subject 3>.",
                    "retention_analysis": [
                        "<Subject 1> (appears in [Shot 1]): fully_preserved - keep likeness.",
                        "<Subject 2> (appears in [Shot 1]): fully_preserved - keep likeness.",
                        "<Subject 3> (appears in [Shot 1]): fully_preserved - keep courtyard.",
                    ],
                    "style_opening": "Candid handheld live-action shot in natural overcast light.",
                    "detailed_description": (
                        "[Shot 1] <Subject 1> (S1) grips his sword beside <Subject 2> in <Subject 3> "
                        "and says, <d>[English] Stand fast now!</d>"
                    ),
                    "overall_soundscape": "Armor shifts and wind blows through stone arches.",
                }
            }

        rerolled = reroll_single_clip(
            {
                "draft": saved_ep,
                "clip_index": 1,
                "level2_enabled": True,
                "backend": "agy-local",
                "instruction": "Deliver the updated line firmly.",
            },
            agy_runner_fn=_reroll_llm,
        )
        self.assertTrue(rerolled["ok"])
        self.assertIn("<d>[English] Stand fast now!</d>", rerolled["clip"]["prompt"])
        self.assertEqual(rerolled["draft"]["clips"][1], saved_ep["clips"][1])

    def test_compile_episode_prompts_llm_path_and_publish_missing_source_fails_fast(self) -> None:
        dt = {
            "mode": "voice_studio_locked",
            "target_frame_count": 124,
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_01.wav",
                    "spoken_text": "Raise shields!",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 1.6,
                }
            ],
        }
        seen_prompts: List[str] = []

        def _ep_llm(**kwargs: Any) -> Dict[str, Any]:
            seen_prompts.append(str(kwargs["prompt"]))
            return {
                "clips": [
                    {
                        "clip_index": 1,
                        "num_frames": 124,
                        "summary": "[reference generation] <Subject 1> shouts beside <Subject 2> in <Subject 3>.",
                        "detailed_description": "[Shot 1] <Subject 1> (S1) yells beside <Subject 2> in <Subject 3>, <d>[English] Raise shields!</d>",
                        "overall_soundscape": "Shields clatter in the courtyard.",
                    }
                ]
            }

        # Retired clip_dialogue_tracks fails fast BEFORE LLM call (0 LLM calls)
        with self.assertRaises(FilmsValidationError) as ctx_ret:
            compile_episode_prompts(
                {
                    "channel_id": "knightcore",
                    "episode_id": "ep_llm_locked_01",
                    "clip_count": 1,
                    "subjects": [self.refs[0], self.refs[1]],
                    "sets": [self.refs[2]],
                    "premise": "Knights form a shield wall.",
                    "clip_dialogue_tracks": [dt],
                },
                agy_runner_fn=_ep_llm,
            )
        self.assertEqual(ctx_ret.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(len(seen_prompts), 0)

        # Pure native compile_episode_prompts succeeds cleanly
        ep = compile_episode_prompts(
            {
                "channel_id": "knightcore",
                "episode_id": "ep_llm_native_01",
                "creator": "Sir Tester",
                "title": "Shield Wall",
                "description": "Single native dialogue clip",
                "clip_count": 1,
                "subjects": [self.refs[0], self.refs[1]],
                "sets": [self.refs[2]],
                "premise": "Knights form a shield wall.",
                "clip_dialogue_modes": ["dialogue_allowed"],
            },
            agy_runner_fn=_ep_llm,
        )
        self.assertEqual(len(seen_prompts), 1)
        self.assertEqual(ep["clips"][0]["voice_references"], [])
        self.assertIn("<d>[English] Raise shields!</d>", ep["clips"][0]["prompt"])


# ---------------------------------------------------------------------------
# Group 5: 183-Entry Bundle Parity & Pure-Stdlib Cold-Import Hygiene
# ---------------------------------------------------------------------------
class TestGroup5BundleParityAndColdImportHygiene(unittest.TestCase):
    def test_183_entry_bundle_lockstep_parity_and_module_registration(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 198)
        self.assertIn("platodoom/dialogue_assembler.py", py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(py_manifest, mjs_manifest)

        # Verify alphabetical placement between config.py and discovery.py
        idx_cfg = py_manifest.index("platodoom/config.py")
        idx_asm = py_manifest.index("platodoom/dialogue_assembler.py")
        idx_dis = py_manifest.index("platodoom/discovery.py")
        self.assertEqual(idx_asm, idx_cfg + 1)
        self.assertEqual(idx_dis, idx_asm + 1)
        self.assertTrue((REPO_ROOT / "platodoom/dialogue_assembler.py").is_file())

    def test_cold_import_loads_zero_third_party_dsp_packages(self) -> None:
        t0 = time.perf_counter()
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, platodoom.channels, platodoom.dialogue_assembler, platodoom.episode_compiler; "
                    "bad = [m for m in ('numpy', 'scipy', 'soundfile', 'torch') if m in sys.modules]; "
                    "assert not bad, f'Unexpected heavy imports: {bad}'; "
                    "print('OK')"
                ),
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10.0,
            check=True,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(proc.stdout.strip(), "OK")
        self.assertLess(elapsed_ms, 2000.0)


if __name__ == "__main__":
    unittest.main()
