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

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            for idx, (frames, chained, t_aud, clip_dur, n32, n48, max_end, f_idx) in enumerate(expected_rows, start=1):
                spec = resolve_dialogue_timeline_spec(frames, chain_from_previous=chained)
                self.assertEqual(spec["target_audio_tokens"], t_aud)
                self.assertAlmostEqual(spec["clip_duration_sec"], clip_dur, places=4)
                self.assertEqual(spec["guide_sample_count"], n32)
                self.assertEqual(spec["master_sample_count"], n48)
                self.assertEqual(spec["guide_sample_count"] % 800, 0)
                self.assertAlmostEqual(spec["max_spoken_end_sec"], max_end, places=4)
                self.assertEqual(spec["guide_frame_idx"], f_idx)

                res = assemble_clip_dialogue_track(
                    self.gcs,
                    channel_id="knightcore",
                    episode_id=f"ep_tier_{idx}",
                    clip_index=idx,
                    target_frame_count=frames,
                    chain_from_previous=chained,
                    visual_references=self.refs,
                    lines=[
                        {
                            "line_id": "line_01",
                            "speaker_type": "character",
                            "character_ref": "refs/people/sir_aldric.png",
                            "voice_id": "aldric_v1",
                            "take_id": "job_grid:take_01",
                            "audio_gcs_path": "voice_studio/jobs/job_grid/outputs/take_01.wav",
                            "spoken_text": "Hold the line.",
                            "language": "English",
                            "start_offset_sec": 0.25,
                            "duration_sec": 1.0,
                        },
                        {
                            "line_id": "line_02",
                            "speaker_type": "character",
                            "character_ref": "refs/people/dame_isolde.png",
                            "voice_id": "isolde_v1",
                            "take_id": "job_grid:take_02",
                            "audio_gcs_path": "voice_studio/jobs/job_grid/outputs/take_02.wav",
                            "spoken_text": "Right behind you!",
                            "language": "English",
                            "start_offset_sec": 1.55,
                            "duration_sec": 1.0,
                        },
                    ],
                )
                self.assertTrue(res["ok"])
                self.assertFalse(res["cache_hit"])
                # §8.1 Local Clip Dialogue Assembly compute budget <= 500 ms
                self.assertLessEqual(res["assembly_ms"], 500.0, f"Tier {frames}f (chained={chained}) took {res['assembly_ms']}ms")

                dt = res["dialogue_track"]
                self.assertEqual(dt["target_audio_tokens"], t_aud)
                self.assertEqual(dt["assembled_guide_sample_count"], n32)
                self.assertEqual(dt["assembled_master_sample_count"], n48)
                self.assertEqual(dt["assembled_guide_sample_count"] % 800, 0)

                master_bytes = self.state.read_bytes(dt["assembled_master_48k_gcs_path"])
                guide_bytes = self.state.read_bytes(dt["assembled_guide_32k_gcs_path"])
                self.assertIsNotNone(master_bytes)
                self.assertIsNotNone(guide_bytes)

                m_fp = td_path / f"m_{idx}.wav"
                g_fp = td_path / f"g_{idx}.wav"
                m_fp.write_bytes(master_bytes)
                g_fp.write_bytes(guide_bytes)

                # Pure-Python RIFF AND real ffprobe verification
                for probe_fn in (probe_audio_file_exact, _ffprobe_wav):
                    mp = probe_fn(m_fp)
                    gp = probe_fn(g_fp)
                    self.assertEqual(mp["sample_rate"], 48000)
                    self.assertEqual(mp["channels"], 2)
                    self.assertEqual(mp["bits_per_sample"], 16)
                    self.assertEqual(mp["sample_count"], n48)

                    self.assertEqual(gp["sample_rate"], 32000)
                    self.assertEqual(gp["channels"], 2)
                    self.assertEqual(gp["bits_per_sample"], 16)
                    self.assertEqual(gp["sample_count"], n32)
                    self.assertEqual(gp["sample_count"] % 800, 0)

    def test_worst_case_16_line_15s_clip_under_500ms_budget(self) -> None:
        wav_short_24k = _make_tone_wav_bytes(duration_sec=0.65, sample_rate=24000, channels=1, freq_hz=230.0)
        wav_short_48k = _make_tone_wav_bytes(duration_sec=0.65, sample_rate=48000, channels=2, freq_hz=330.0)
        self.state.seed("voice_studio/jobs/job_16/outputs/take_01.wav", wav_short_24k, content_type="audio/wav")
        self.state.seed("voice_studio/jobs/job_16/outputs/take_02.wav", wav_short_48k, content_type="audio/wav")

        lines = []
        for i in range(16):
            is_even = (i % 2 == 0)
            lines.append(
                {
                    "line_id": f"line_{i + 1:02d}",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png" if is_even else "refs/people/dame_isolde.png",
                    "voice_id": "aldric_v1" if is_even else "isolde_v1",
                    "audio_gcs_path": f"voice_studio/jobs/job_16/outputs/take_{'01' if is_even else '02'}.wav",
                    "spoken_text": f"Turn number {i + 1}.",
                    "language": "English",
                    "start_offset_sec": round(0.15 + i * 0.85, 3),
                    "duration_sec": 0.65,
                    "gain_db": 1.5 if is_even else -1.5,
                }
            )
        res = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_16_lines",
            clip_index=1,
            target_frame_count=362,
            chain_from_previous=False,
            visual_references=self.refs,
            lines=lines,
        )
        self.assertTrue(res["ok"])
        self.assertLessEqual(res["assembly_ms"], 500.0, f"16-line 15s mix took {res['assembly_ms']}ms > 500ms")
        self.assertEqual(res["dialogue_track"]["assembled_master_sample_count"], 723600)
        self.assertEqual(res["dialogue_track"]["assembled_guide_sample_count"], 482400)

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
        # 24 kHz mono Qwen3 take + 48 kHz stereo VoxCPM2 take with distinct gains and simultaneous overlap
        wav_24k = _make_tone_wav_bytes(duration_sec=2.0, sample_rate=24000, channels=1, freq_hz=220.0, amplitude=0.18)
        wav_48k = _make_tone_wav_bytes(duration_sec=2.0, sample_rate=48000, channels=2, freq_hz=330.0, amplitude=0.22)
        self.state.seed("voice_studio/jobs/job_mix/outputs/take_01.wav", wav_24k, content_type="audio/wav")
        self.state.seed("voice_studio/jobs/job_mix/outputs/take_02.wav", wav_48k, content_type="audio/wav")

        res = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_overlap",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "voice_id": "aldric_qwen",
                    "audio_gcs_path": "voice_studio/jobs/job_mix/outputs/take_01.wav",
                    "spoken_text": "Watch the flank!",
                    "language": "English",
                    "start_offset_sec": 0.40,
                    "duration_sec": 2.0,
                    "gain_db": 3.0,
                },
                {
                    "line_id": "line_02",
                    "speaker_type": "character",
                    "character_ref": "refs/people/dame_isolde.png",
                    "voice_id": "isolde_vox",
                    "audio_gcs_path": "voice_studio/jobs/job_mix/outputs/take_02.wav",
                    "spoken_text": "Already on it!",
                    "language": "English",
                    "start_offset_sec": 1.40,  # Overlaps line_01 on [1.40, 2.40]
                    "duration_sec": 2.0,
                    "gain_db": -2.0,
                },
            ],
        )
        dt = res["dialogue_track"]
        master_bytes = self.state.read_bytes(dt["assembled_master_48k_gcs_path"])
        guide_bytes = self.state.read_bytes(dt["assembled_guide_32k_gcs_path"])
        assert master_bytes is not None and guide_bytes is not None

        with tempfile.TemporaryDirectory() as td:
            m_fp = Path(td) / "master_48k.wav"
            g_fp = Path(td) / "guide_32k.wav"
            m_fp.write_bytes(master_bytes)
            g_fp.write_bytes(guide_bytes)

            m_lufs, m_tp = _measure_ebur128_real(m_fp)
            g_lufs, g_tp = _measure_ebur128_real(g_fp)
            self.assertIsNotNone(m_lufs)
            self.assertIsNotNone(m_tp)
            self.assertIsNotNone(g_lufs)
            self.assertIsNotNone(g_tp)
            self.assertGreaterEqual(m_lufs, -18.0)
            self.assertLessEqual(m_lufs, -16.0)
            self.assertGreaterEqual(g_lufs, -18.0)
            self.assertLessEqual(g_lufs, -16.0)
            self.assertLessEqual(m_tp, -1.5)
            self.assertLessEqual(g_tp, -1.5)

        # Sample-exact onset verification: silence before 0.38s, strong energy at 0.50..1.00s
        pre_rms = _read_pcm16_stereo_window_rms(master_bytes, sample_rate=48000, start_sec=0.0, end_sec=0.38)
        post_rms = _read_pcm16_stereo_window_rms(master_bytes, sample_rate=48000, start_sec=0.50, end_sec=1.00)
        self.assertLess(pre_rms, 1e-4)
        self.assertGreater(post_rms, 0.05)

    def test_high_crest_transient_limiter_holds_true_peak_ceiling_on_48k_and_32k(self) -> None:
        # High-crest spike forces active limiting -> verify TRAP-02 (-1.8 dBFS limiter -> <= -1.5 dBFS TP on BOTH rates!)
        wav_spike = _make_tone_wav_bytes(
            duration_sec=2.5,
            sample_rate=48000,
            channels=2,
            freq_hz=260.0,
            amplitude=0.08,
            transient_spike=True,
        )
        self.state.seed("voice_studio/jobs/job_spike/outputs/take_01.wav", wav_spike, content_type="audio/wav")

        res = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_spike",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "audio_gcs_path": "voice_studio/jobs/job_spike/outputs/take_01.wav",
                    "spoken_text": "Watch out!",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 2.5,
                    "gain_db": 6.0,
                }
            ],
        )
        dt = res["dialogue_track"]
        with tempfile.TemporaryDirectory() as td:
            m_fp = Path(td) / "master_48k.wav"
            g_fp = Path(td) / "guide_32k.wav"
            m_fp.write_bytes(self.state.read_bytes(dt["assembled_master_48k_gcs_path"]))  # type: ignore[arg-type]
            g_fp.write_bytes(self.state.read_bytes(dt["assembled_guide_32k_gcs_path"]))  # type: ignore[arg-type]

            _m_lufs, m_tp = _measure_ebur128_real(m_fp)
            _g_lufs, g_tp = _measure_ebur128_real(g_fp)
            self.assertIsNotNone(m_tp)
            self.assertIsNotNone(g_tp)
            self.assertLessEqual(m_tp, -1.5, f"48k master true peak breached -1.5 dBFS: {m_tp}")
            self.assertLessEqual(g_tp, -1.5, f"32k guide true peak breached -1.5 dBFS: {g_tp}")

    def test_unity_sum_non_attenuated_overlap_and_silence_guard(self) -> None:
        # Line 1 spans [0.20..2.20], Line 2 (identical phase/freq) spans [1.20..3.20]
        # With amix normalize=0, overlap region [1.30..2.10] MUST have ~2x RMS of solo region [0.30..1.10]!
        wav_a = _make_tone_wav_bytes(duration_sec=2.0, sample_rate=48000, channels=2, freq_hz=250.0, amplitude=0.12)
        self.state.seed("voice_studio/jobs/job_sum/outputs/take_01.wav", wav_a, content_type="audio/wav")

        res = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_unity_sum",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "audio_gcs_path": "voice_studio/jobs/job_sum/outputs/take_01.wav",
                    "spoken_text": "Now!",
                    "language": "English",
                    "start_offset_sec": 0.20,
                    "duration_sec": 2.0,
                },
                {
                    "line_id": "line_02",
                    "speaker_type": "character",
                    "character_ref": "refs/people/dame_isolde.png",
                    "audio_gcs_path": "voice_studio/jobs/job_sum/outputs/take_01.wav",
                    "spoken_text": "Now!",
                    "language": "English",
                    "start_offset_sec": 1.20,
                    "duration_sec": 2.0,
                },
            ],
        )
        m_bytes = self.state.read_bytes(res["dialogue_track"]["assembled_master_48k_gcs_path"])
        assert m_bytes is not None
        solo_rms = _read_pcm16_stereo_window_rms(m_bytes, sample_rate=48000, start_sec=0.35, end_sec=1.05)
        ov_rms = _read_pcm16_stereo_window_rms(m_bytes, sample_rate=48000, start_sec=1.35, end_sec=2.05)
        self.assertGreater(solo_rms, 0.01)
        # In-phase identical waveforms at 1.0s offset (exact multiple of 250 Hz period): overlap RMS ~= 2.0 * solo_rms
        self.assertGreater(ov_rms / solo_rms, 1.75, f"Expected unity sum ratio > 1.75, got {ov_rms / solo_rms:.3f}")

        # Digital silence guard (TRAP-04): zero gain explosion
        wav_sil = _make_tone_wav_bytes(duration_sec=1.0, sample_rate=48000, channels=1, silence=True)
        self.state.seed("voice_studio/jobs/job_sil/outputs/take_01.wav", wav_sil, content_type="audio/wav")
        res_sil = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_silence",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[
                {
                    "line_id": "line_01",
                    "speaker_type": "off_screen_narrator",
                    "character_ref": None,
                    "audio_gcs_path": "voice_studio/jobs/job_sil/outputs/take_01.wav",
                    "spoken_text": "Whisper.",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 1.0,
                }
            ],
        )
        self.assertEqual(res_sil["dialogue_track"]["assembled_master_sample_count"], 248400)
        self.assertEqual(res_sil["dialogue_track"]["assembled_guide_sample_count"], 165600)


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

        # Missing GCS audio
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_missing_audio",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[
                    {
                        "line_id": "l1",
                        "speaker_type": "character",
                        "character_ref": "refs/people/sir_aldric.png",
                        "audio_gcs_path": "voice_studio/jobs/job_404/outputs/take_99.wav",
                        "spoken_text": "Missing file.",
                        "language": "English",
                        "start_offset_sec": 0.25,
                        "duration_sec": 1.0,
                    }
                ],
            )
        self.assertEqual(ctx.exception.code, "DIALOGUE_AUDIO_MISSING")

        # Duration mismatch (> 50 ms): actual WAV is 2.0s, declared is 1.5s
        with self.assertRaises(FilmsValidationError) as ctx:
            assemble_clip_dialogue_track(
                self.gcs,
                channel_id="knightcore",
                episode_id="ep_dur_mismatch",
                clip_index=1,
                target_frame_count=124,
                visual_references=self.refs,
                lines=[
                    {
                        "line_id": "l1",
                        "speaker_type": "character",
                        "character_ref": "refs/people/sir_aldric.png",
                        "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
                        "spoken_text": "Mismatch.",
                        "language": "English",
                        "start_offset_sec": 0.25,
                        "duration_sec": 1.50,
                    }
                ],
            )
        self.assertEqual(ctx.exception.code, "DIALOGUE_DURATION_MISMATCH")

    def test_gcs_hash_cache_hit_and_ec12_invalidation_on_edit_or_new_generation(self) -> None:
        base_line = {
            "line_id": "line_01",
            "speaker_type": "character",
            "character_ref": "refs/people/sir_aldric.png",
            "audio_gcs_path": "voice_studio/jobs/job_val/outputs/take_01.wav",
            "spoken_text": "Forward!",
            "language": "English",
            "start_offset_sec": 0.25,
            "duration_sec": 2.0,
            "gain_db": 0.0,
        }
        r1 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[base_line],
        )
        self.assertFalse(r1["cache_hit"])
        puts_after_1 = self.state.count_ops("PUT", "/dialogue/")
        gets_after_1 = self.state.count_ops("GET_MEDIA", "voice_studio/")
        self.assertEqual(puts_after_1, 2)
        self.assertEqual(gets_after_1, 1)

        # Second identical call -> strict GCS cache hit (0 downloads, 0 uploads)
        r2 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[base_line],
        )
        self.assertTrue(r2["cache_hit"])
        self.assertEqual(r2["dialogue_track_hash"], r1["dialogue_track_hash"])
        self.assertEqual(self.state.count_ops("PUT", "/dialogue/"), puts_after_1)
        self.assertEqual(self.state.count_ops("GET_MEDIA", "voice_studio/"), gets_after_1)

        # Edit spoken_text -> hash changes -> re-assembles
        edited_text = dict(base_line, spoken_text="Charge now!")
        r3 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[edited_text],
        )
        self.assertFalse(r3["cache_hit"])
        self.assertNotEqual(r3["dialogue_track_hash"], r1["dialogue_track_hash"])

        # Edit start_offset_sec -> hash changes
        edited_offset = dict(edited_text, start_offset_sec=0.50)
        r4 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[edited_offset],
        )
        self.assertFalse(r4["cache_hit"])
        self.assertNotEqual(r4["dialogue_track_hash"], r3["dialogue_track_hash"])

        # Edit gain_db -> hash changes
        edited_gain = dict(edited_offset, gain_db=2.5)
        r5 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[edited_gain],
        )
        self.assertFalse(r5["cache_hit"])
        self.assertNotEqual(r5["dialogue_track_hash"], r4["dialogue_track_hash"])

        # Overwrite source WAV in GCS (same path, new generation!) -> EC-12 invalidates cache!
        self.state.seed("voice_studio/jobs/job_val/outputs/take_01.wav", self.wav_2s, content_type="audio/wav")
        r6 = assemble_clip_dialogue_track(
            self.gcs,
            channel_id="knightcore",
            episode_id="ep_cache",
            clip_index=1,
            target_frame_count=124,
            visual_references=self.refs,
            lines=[edited_gain],
        )
        self.assertFalse(r6["cache_hit"])
        self.assertNotEqual(r6["dialogue_track_hash"], r5["dialogue_track_hash"])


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

        # 1. Verbatim mode with legacy voice_references ALSO supplied -> EC-09 strips voices, suppresses r34l1sm!
        res_verb = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=self.refs,
            voice_references=self.legacy_voices,
            situation="<Subject 1> and <Subject 2> brace inside <Subject 3> as dust drifts.",
            verbatim=True,
            num_frames=243,
            dialogue_mode="non_verbal_only",  # Tier 0 overrides to dialogue_allowed
            dialogue_track=dt,
            render_profile={"profile_id": "realism_30step", "use_realism_lora": True},
        )
        clip_v = res_verb["clip"]
        self.assertEqual(clip_v["voice_references"], [])
        self.assertEqual(clip_v["dialogue_mode"], "dialogue_allowed")
        self.assertEqual(clip_v["dialogue_track"]["mode"], "voice_studio_locked")
        self.assertEqual(clip_v["dialogue_track"]["target_audio_tokens"], 405)

        p_v = clip_v["prompt"]
        self.assertIn("summary:\n[reference generation]", p_v)
        self.assertNotIn("audio reference", p_v.lower())
        self.assertNotIn("<Audio", p_v)
        self.assertNotIn("r34l1sm", p_v.lower())
        self.assertIn("<Subject 1> (S1)", p_v)
        self.assertIn("<Subject 2> (S2)", p_v)
        self.assertIn("(S1,S2)", p_v)
        self.assertIn("The off-screen narrator (S3) says in an off-screen voiceover:", p_v)
        self.assertIn("<d>[English] Hold the gate.</d>", p_v)
        self.assertIn("<d>[English] Watch it with no subtitles!</d>", p_v)
        self.assertIn("<d>[English] Steel clashed across the courtyard.</d>", p_v)
        self.assertIn("mouths closed", p_v.lower())
        self.assertIn("close their lips", p_v.lower())
        self.assertIsNone(find_negative_subtitle_phrasing(p_v))

        # 2. LLM mode (mock agy_runner_fn): verify Branch 0 instructions + sanitization of LLM "no subtitles" outside <d>
        captured_prompts: List[str] = []

        def _good_llm(**kwargs: Any) -> Dict[str, Any]:
            captured_prompts.append(str(kwargs["prompt"]))
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "subject_definitions": [
                        "<Subject 1> is the armored knight from <Picture 1>.",
                        "<Subject 2> is the warrior from <Picture 2>.",
                        "<Subject 3> is the stone courtyard from <Picture 3>.",
                    ],
                    "summary": "[reference generation] <Subject 1> and <Subject 2> exchange urgent lines in <Subject 3> with no subtitles.",
                    "retention_analysis": [
                        "<Subject 1>: fully_preserved - retain armor and likeness across [Shot 1].",
                        "<Subject 2>: fully_preserved - retain facial features and armor across [Shot 1].",
                        "<Subject 3>: partially_preserved - retain stone courtyard architecture across [Shot 1].",
                    ],
                    "style_opening": "Candid handheld live-action footage without captions.",
                    "detailed_description": (
                        "[Shot 1] [t=0.00..0.60s] <Subject 1> and <Subject 2> keep their mouths closed in <Subject 3>. "
                        "[t=0.60..2.20s] <Subject 1> (S1), speaking in overlapping dialogue (S1,S2), says, "
                        "<d>[English] Hold the gate.</d> "
                        "[t=1.80..3.30s] <Subject 2> (S2), speaking in overlapping dialogue (S1,S2), replies, "
                        "<d>[English] Watch it with no subtitles!</d> "
                        "[t=3.30..4.20s] Both close their lips naturally during the pause. "
                        "[t=4.20..5.40s] The off-screen narrator (S3) says in an off-screen voiceover: "
                        "<d>[English] Steel clashed across the courtyard.</d> while on-screen characters' lips remain closed. "
                        "[t=5.40..10.12s] Clean framing with no subtitles as both close their lips."
                    ),
                    "overall_soundscape": "Heavy armor clanks and courtyard wind without subtitles.",
                }
            }

        res_llm = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=self.refs,
            voice_references=self.legacy_voices,
            situation="Urgent defense in the courtyard.",
            verbatim=False,
            num_frames=243,
            dialogue_track=dt,
            render_profile={"profile_id": "realism_30step", "use_realism_lora": True},
            agy_runner_fn=_good_llm,
        )
        self.assertEqual(len(captured_prompts), 1)
        inst_prompt = captured_prompts[0]
        self.assertIn("AUDIO-GUIDED DIALOGUE LOCK ACTIVE", inst_prompt)
        self.assertIn("[t=0.60..2.20s]", inst_prompt)
        self.assertIn("(S1,S2)", inst_prompt)
        self.assertIn("<d>[English] Hold the gate.</d>", inst_prompt)
        self.assertIn("Opening silence [t=0.00..0.60s]", inst_prompt)
        self.assertIn("Silent pause [t=3.30..4.20s]", inst_prompt)

        p_llm = res_llm["clip"]["prompt"]
        self.assertIn("summary:\n[reference generation]", p_llm)
        self.assertNotIn("audio reference", p_llm.lower())
        self.assertNotIn("<Audio", p_llm)
        self.assertNotIn("r34l1sm", p_llm.lower())
        self.assertIn("clean unobstructed frame", p_llm)
        # Spoken line mentioning "no subtitles" MUST survive intact inside <d>...</d>!
        self.assertIn("<d>[English] Watch it with no subtitles!</d>", p_llm)
        self.assertIsNone(find_negative_subtitle_phrasing(p_llm))

        # Direct validate_ref2va_prompt MUST reject un-sanitized "no subtitles" outside <d>...</d>
        bad_sub_prompt = p_llm.replace("clean unobstructed frame", "no subtitles", 1)
        with self.assertRaises(FilmsValidationError) as ctx_sub:
            validate_ref2va_prompt(bad_sub_prompt, self.refs, dialogue_track=res_llm["clip"]["dialogue_track"])
        self.assertEqual(ctx_sub.exception.code, "FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING")

        # 3. FS-042 Chained continuation (m=2, +102f, T_aud=170) dialogue-locked clip:
        #    MUST emit `[video continuation + reference generation]` (ZERO `+ audio reference`, ZERO `r34l1sm`)
        chained_dt = {
            "mode": "voice_studio_locked",
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_01.wav",
                    "spoken_text": "Press the advance!",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 1.6,
                }
            ],
        }
        res_chain = compile_single_custom_clip(
            channel_id="knightcore",
            visual_references=self.refs,
            voice_references=self.legacy_voices,
            situation="<Subject 1> and <Subject 2> charge across <Subject 3>.",
            verbatim=True,
            num_frames=124,
            clip_index=2,
            chain_from_previous=True,
            continuation={"overlap_frames": 39, "extension_frames": 102, "window_frames": 141},
            dialogue_track=chained_dt,
            render_profile={"profile_id": "realism_30step", "use_realism_lora": True},
        )
        c_ch = res_chain["clip"]
        self.assertEqual(c_ch["voice_references"], [])
        self.assertEqual(c_ch["dialogue_track"]["target_frame_count"], 102)
        self.assertEqual(c_ch["dialogue_track"]["target_audio_tokens"], 170)
        self.assertIn("summary:\n[video continuation + reference generation]", c_ch["prompt"])
        self.assertNotIn("audio reference", c_ch["prompt"].lower())
        self.assertNotIn("<Audio", c_ch["prompt"])
        self.assertNotIn("r34l1sm", c_ch["prompt"].lower())

    def test_llm_verbatim_mismatch_audio_leak_and_pre_llm_fail_fast(self) -> None:
        dt = self._sample_locked_dialogue_track(overlap=False, opening_silence=False)

        # 1. LLM paraphrases line 1 -> DIALOGUE_VERBATIM_MISMATCH
        def _paraphrasing_llm(**kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "summary": "[reference generation] <Subject 1> and <Subject 2> in <Subject 3>.",
                    "detailed_description": (
                        "[Shot 1] <Subject 1> (S1) says, <d>[English] Defend the doorway!</d> "
                        "<Subject 2> (S2) says, <d>[English] Watch it with no subtitles!</d> "
                        "The off-screen narrator (S3) says in an off-screen voiceover: <d>[English] Steel clashed across the courtyard.</d>"
                    ),
                    "overall_soundscape": "Armor clanking.",
                }
            }

        with self.assertRaises(FilmsValidationError) as ctx_para:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="Defend the gate.",
                num_frames=243,
                dialogue_track=dt,
                agy_runner_fn=_paraphrasing_llm,
            )
        self.assertEqual(ctx_para.exception.code, "DIALOGUE_VERBATIM_MISMATCH")

        # 2. LLM leaks <Audio 1> -> INVALID_AUDIO_SLOT
        def _audio_leak_llm(**kwargs: Any) -> Dict[str, Any]:
            return {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 243,
                    "summary": "[reference generation] <Subject 1> and <Subject 2> in <Subject 3>.",
                    "detailed_description": (
                        "[Shot 1] <Subject 1> (S1) using <Audio 1> says, <d>[English] Hold the gate.</d> "
                        "<Subject 2> (S2) says, <d>[English] Watch it with no subtitles!</d> "
                        "The off-screen narrator (S3) says in an off-screen voiceover: <d>[English] Steel clashed across the courtyard.</d>"
                    ),
                    "overall_soundscape": "Armor clanking.",
                }
            }

        with self.assertRaises(FilmsValidationError) as ctx_leak:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="Defend the gate.",
                num_frames=243,
                dialogue_track=dt,
                agy_runner_fn=_audio_leak_llm,
            )
        self.assertEqual(ctx_leak.exception.code, "INVALID_AUDIO_SLOT")

        # 3. Pre-LLM fail-fast: overflowing track NEVER invokes agy_runner_fn
        calls = {"n": 0}

        def _should_not_run(**kwargs: Any) -> Dict[str, Any]:
            calls["n"] += 1
            return {}

        with self.assertRaises(FilmsValidationError) as ctx_ov:
            compile_single_custom_clip(
                channel_id="knightcore",
                visual_references=self.refs,
                situation="Overflow test.",
                num_frames=124,  # max 5.0167s, while dt ends at 5.90s!
                dialogue_track=dt,
                agy_runner_fn=_should_not_run,
            )
        self.assertEqual(ctx_ov.exception.code, "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertEqual(calls["n"], 0)

    def test_mixed_episode_compile_reroll_reindex_and_gcs_publish_auto_assembly(self) -> None:
        dt_clip1 = {
            "mode": "voice_studio_locked",
            "target_frame_count": 124,
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_aldric.png",
                    "voice_id": "aldric_v1",
                    "audio_gcs_path": "voice_studio/jobs/job_pub/outputs/take_01.wav",
                    "spoken_text": "Hold the line.",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 1.6,
                }
            ],
        }

        # 1. Mixed 2-clip episode via compile_verbatim_episode:
        #    Clip 1 = voice_studio_locked (NO r34l1sm, NO <Audio N>), Clip 2 = non-verbal (KEEPS r34l1sm!)
        ep = compile_verbatim_episode(
            {
                "channel_id": "knightcore",
                "episode_id": "ep_fs043_mixed_01",
                "creator": "Sir Tester",
                "title": "Mixed Dialogue Episode",
                "description": "Clip 1 locked dialogue, Clip 2 silent.",
                "episode_mode": "custom_clip_builder",
                "clip_count": 2,
                "subjects": [self.refs[0], self.refs[1]],
                "sets": [self.refs[2]],
                "voices": self.legacy_voices,
                "render_profile": {"profile_id": "realism_30step", "use_realism_lora": True},
                "clip_dialogue_tracks": [dt_clip1, None],
                "clip_dialogue_modes": ["dialogue_allowed", "non_verbal_only"],
            }
        )
        c1, c2 = ep["clips"][0], ep["clips"][1]
        self.assertEqual(c1["voice_references"], [])
        self.assertNotIn("r34l1sm", c1["prompt"].lower())
        self.assertIn("<d>[English] Hold the line.</d>", c1["prompt"])
        # Clip 2 has no dialogue_track -> retains backward-compatible legacy <Audio 1>,
        # while suppressing r34l1sm on talking clips per FS-046 §3.2!
        self.assertNotIn("dialogue_track", c2)
        self.assertEqual(len(c2["voice_references"]), 1)
        self.assertIn("<Audio 1>", c2["prompt"])
        self.assertNotIn("r34l1sm", c2["prompt"].lower())

        # 2. Publish via ChannelGCSStore -> auto-assembles & uploads 48k master + 32k guide + episode.json
        store = ChannelGCSStore(gcs_store=self.gcs)
        pub = store.publish_episode_manifest("knightcore", ep)
        self.assertTrue(pub["ok"])
        saved_ep = self.state.read_json("channels/knightcore/episodes/ep_fs043_mixed_01/episode.json")
        self.assertIsNotNone(saved_ep)
        saved_dt = saved_ep["clips"][0]["dialogue_track"]
        self.assertEqual(
            saved_dt["assembled_master_48k_gcs_path"],
            "channels/knightcore/episodes/ep_fs043_mixed_01/dialogue/clip_01_master_48k.wav",
        )
        self.assertEqual(
            saved_dt["assembled_guide_32k_gcs_path"],
            "channels/knightcore/episodes/ep_fs043_mixed_01/dialogue/clip_01_guide_32k.wav",
        )
        self.assertEqual(saved_dt["assembled_master_sample_count"], 248400)
        self.assertEqual(saved_dt["assembled_guide_sample_count"], 165600)
        self.assertEqual(saved_ep["clips"][0]["voice_references"], [])

        # Re-publishing unchanged manifest hits GCS cache (0 extra WAV uploads!)
        wav_puts_before = self.state.count_ops("PUT", "/dialogue/")
        pub2 = store.publish_episode_manifest("knightcore", saved_ep)
        self.assertTrue(pub2["ok"])
        self.assertEqual(self.state.count_ops("PUT", "/dialogue/"), wav_puts_before)

        # 3. reroll_single_clip with edited dialogue_track on Clip 1:
        #    Tolerates stale outgoing prompt, updates hash, clears stale assembled paths, keeps Clip 2 identical!
        edited_dt = copy.deepcopy(saved_dt)
        edited_dt["lines"][0]["spoken_text"] = "Stand fast now!"
        draft_with_stale_prompt = copy.deepcopy(saved_ep)
        draft_with_stale_prompt["clips"][0]["dialogue_track"] = edited_dt  # stale prompt still has "Hold the line."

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
                        "<Subject 1>: fully_preserved - keep likeness.",
                        "<Subject 2>: fully_preserved - keep likeness.",
                        "<Subject 3>: partially_preserved - keep courtyard.",
                    ],
                    "style_opening": "Candid handheld live-action shot in natural overcast light.",
                    "detailed_description": (
                        "[Shot 1] [t=0.25..1.85s] <Subject 1> (S1) grips his sword beside <Subject 2> in <Subject 3> "
                        "and says, <d>[English] Stand fast now!</d> "
                        "[t=1.85..5.17s] <Subject 1> closes his lips naturally in a clean unobstructed frame."
                    ),
                    "overall_soundscape": "Armor shifts and wind blows through stone arches.",
                }
            }

        # Stale verbatim reroll carrying old `<d>[English] Hold the line.</d>` MUST fail fast with DIALOGUE_VERBATIM_MISMATCH
        with self.assertRaises(FilmsValidationError) as ctx_stale:
            reroll_single_clip(
                {
                    "draft": draft_with_stale_prompt,
                    "clip_index": 1,
                    "level2_enabled": False,
                    "backend": "verbatim",
                }
            )
        self.assertEqual(ctx_stale.exception.code, "DIALOGUE_VERBATIM_MISMATCH")

        rerolled = reroll_single_clip(
            {
                "draft": draft_with_stale_prompt,
                "clip_index": 1,
                "level2_enabled": True,
                "backend": "agy-local",
                "instruction": "Deliver the updated line firmly.",
            },
            agy_runner_fn=_reroll_llm,
        )
        self.assertTrue(rerolled["ok"])
        new_c1 = rerolled["clip"]
        self.assertIn("<d>[English] Stand fast now!</d>", new_c1["prompt"])
        self.assertNotEqual(new_c1["dialogue_track"]["dialogue_track_hash"], saved_dt["dialogue_track_hash"])
        # EC-12 stale assembled GCS paths MUST be cleared on hash change
        self.assertIsNone(new_c1["dialogue_track"]["assembled_master_48k_gcs_path"])
        self.assertIsNone(new_c1["dialogue_track"]["assembled_guide_32k_gcs_path"])
        self.assertEqual(rerolled["draft"]["clips"][1], saved_ep["clips"][1])

        # 4. reindex_custom_clips: moving a chained clip #2 to position #1 unchains & clears stale paths
        chained_c2 = copy.deepcopy(saved_ep["clips"][0])
        chained_c2["clip_index"] = 2
        chained_c2["chain_from_previous"] = True
        chained_c2["num_frames"] = 124
        chained_c2["continuation"] = {"overlap_frames": 39, "extension_frames": 102, "window_frames": 141}
        chained_c2["dialogue_track"]["target_frame_count"] = 102
        chained_c2["dialogue_track"]["target_audio_tokens"] = 170
        chained_c2["dialogue_track"]["clip_duration_sec"] = 4.25
        reindexed = reindex_custom_clips([chained_c2])
        self.assertEqual(reindexed[0]["clip_index"], 1)
        self.assertFalse(reindexed[0]["chain_from_previous"])
        self.assertEqual(reindexed[0]["dialogue_track"]["target_frame_count"], 124)
        self.assertEqual(reindexed[0]["dialogue_track"]["target_audio_tokens"], 207)
        self.assertIsNone(reindexed[0]["dialogue_track"]["assembled_master_48k_gcs_path"])
        self.assertIsNone(reindexed[0]["dialogue_track"]["assembled_guide_32k_gcs_path"])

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
                        "detailed_description": (
                            "[Shot 1] [t=0.25..1.85s] <Subject 1> (S1) yells beside <Subject 2> in <Subject 3>, "
                            "<d>[English] Raise shields!</d> "
                            "[t=1.85..5.17s] <Subject 1> closes his lips in a clean unobstructed frame."
                        ),
                        "overall_soundscape": "Shields clatter in the courtyard.",
                    }
                ]
            }

        ep = compile_episode_prompts(
            {
                "channel_id": "knightcore",
                "episode_id": "ep_llm_locked_01",
                "creator": "Sir Tester",
                "title": "Shield Wall",
                "description": "Single locked clip",
                "clip_count": 1,
                "subjects": [self.refs[0], self.refs[1]],
                "sets": [self.refs[2]],
                "voices": self.legacy_voices,
                "premise": "Knights form a shield wall.",
                "clip_dialogue_tracks": [dt],
            },
            agy_runner_fn=_ep_llm,
        )
        self.assertEqual(len(seen_prompts), 1)
        self.assertIn("AUDIO-GUIDED DIALOGUE LOCK ACTIVE", seen_prompts[0])
        self.assertEqual(ep["clips"][0]["voice_references"], [])
        self.assertIn("<d>[English] Raise shields!</d>", ep["clips"][0]["prompt"])

        # Publish with missing source audio MUST fail fast BEFORE writing episode.json
        bad_ep = copy.deepcopy(ep)
        bad_ep["episode_id"] = "ep_missing_fail"
        bad_ep["clips"][0]["dialogue_track"]["lines"][0]["audio_gcs_path"] = "voice_studio/jobs/job_missing/outputs/take_01.wav"
        store = ChannelGCSStore(gcs_store=self.gcs)
        with self.assertRaises(FilmsValidationError) as ctx_miss:
            store.publish_episode_manifest("knightcore", bad_ep)
        self.assertEqual(ctx_miss.exception.code, "DIALOGUE_AUDIO_MISSING")
        self.assertIsNone(self.state.read_json("channels/knightcore/episodes/ep_missing_fail/episode.json"))


# ---------------------------------------------------------------------------
# Group 5: 183-Entry Bundle Parity & Pure-Stdlib Cold-Import Hygiene
# ---------------------------------------------------------------------------
class TestGroup5BundleParityAndColdImportHygiene(unittest.TestCase):
    def test_183_entry_bundle_lockstep_parity_and_module_registration(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 183)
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
