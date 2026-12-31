"""
FS-044 Part 5 Comprehensive Live-Runtime Verification Suite:
Cross-Channel Episode Batch Backlog Queue, Atomic Duplicate Protection,
Continuous Multi-Session Auto-Continue Supervisor, 3-Strike Zero-Progress
Circuit Breaker & Channel-Agnostic `{FIFO Batch Notebook}` Isolation.

Verifies against live multi-threaded HTTP GCS linearizability (`ifGenerationMatch`,
HTTP 412 CAS races, `delimiter="/"` covering metadata, real `media_get_count`),
real `ChannelGCSStore` + FS-043 Voice Studio WAV dialogue assembly, real POSIX
`fcntl.flock` locks, real supervisor threads, and live inline execution of
`notebooks/MiniMax_H3_Episode_Batch.ipynb` Cells 1 & 5.
"""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import copy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
import urllib.request
import wave

from platodoom.batch_orchestrator import (
    BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE as ORCH_CIRCUIT_OPEN_CODE,
    build_batch_cli_parser,
    run_batch_cli,
    run_batch_orchestrator_tick,
)
from platodoom.batch_queue import (
    BatchQueueError,
    BatchQueueStore,
    build_job_custom_metadata,
    cancel_batch_job,
    claim_next_fifo_job,
    complete_batch_job,
    compute_fifo_queue_position,
    compute_progress_delta,
    enqueue_studio_episode_job,
    fail_or_requeue_batch_job,
    find_active_duplicate_job,
    inspect_queues_demand,
    list_batch_queue_jobs,
    reclaim_jobs_for_dead_worker,
    record_job_progress,
    release_job_for_session_soft_limit,
    retry_batch_job,
    snapshot_queue_progress,
)
from platodoom.channels import ChannelGCSStore, FilmsValidationError
from platodoom.films import FilmsError
import platodoom.films_colab as fc
from platodoom.gcs_storage import FilmsGCSStore
from scripts import batch_cron_orchestrator

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_pcm_wav_bytes(
    *,
    duration_sec: float = 1.5,
    sample_rate: int = 48000,
    channels: int = 1,
    freq_hz: float = 330.0,
) -> bytes:
    """Synthesizes a genuine valid PCM-16 WAV file in memory for real FS-043 dialogue assembly."""
    n_frames = max(1, int(round(duration_sec * sample_rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        samples = bytearray()
        for i in range(n_frames):
            val = int(12000 * math.sin(2.0 * math.pi * freq_hz * (i / float(sample_rate))))
            packed = struct.pack("<h", val)
            for _ in range(channels):
                samples.extend(packed)
        wf.writeframes(bytes(samples))
    return buf.getvalue()


class _LinearizableHTTPGCSState:
    """Thread-safe linearizable GCS object & generation store backing a real HTTP server."""

    def __init__(self, bucket: str) -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 1000
        self.objects: dict[str, dict] = {}
        self.media_get_count = 0
        self.list_count = 0

    def reset_counters(self) -> None:
        with self.lock:
            self.media_get_count = 0
            self.list_count = 0

    def put_object(
        self,
        name: str,
        data: bytes,
        content_type: str,
        custom_meta: dict[str, str] | None,
        if_gen_match: str | None,
    ) -> tuple[int, dict]:
        with self.lock:
            existing = self.objects.get(name)
            cur_gen = str(existing["generation"]) if existing else "0"
            if if_gen_match is not None and str(if_gen_match) != cur_gen:
                return 412, {
                    "error": {
                        "code": 412,
                        "message": f"Precondition Failed: expected {if_gen_match}, actual {cur_gen}",
                    }
                }
            self.next_gen += 1
            gen = str(self.next_gen)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            rec = {
                "bucket": self.bucket,
                "name": name,
                "generation": gen,
                "etag": f'"{gen}"',
                "size": str(len(data)),
                "contentType": content_type,
                "timeCreated": existing["timeCreated"] if existing else now_iso,
                "updated": now_iso,
                "metadata": dict(custom_meta or {}),
                "_bytes": bytes(data),
            }
            self.objects[name] = rec
            return 200, {k: v for k, v in rec.items() if k != "_bytes"}


def _make_gcs_http_handler(state: _LinearizableHTTPGCSState):
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def _send_json(self, code: int, obj: dict) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            prefix_base = f"/storage/v1/b/{state.bucket}/o"

            if parsed.path == prefix_base:
                pfx = qs.get("prefix", [""])[0]
                delim = qs.get("delimiter", [None])[0]
                max_res = int(qs.get("maxResults", ["1000"])[0])
                with state.lock:
                    state.list_count += 1
                    names = sorted(k for k in state.objects.keys() if k.startswith(pfx))
                    items = []
                    prefixes = []
                    for nm in names:
                        rest = nm[len(pfx) :]
                        if delim and delim in rest:
                            sub_pfx = pfx + rest.split(delim, 1)[0] + delim
                            if sub_pfx not in prefixes:
                                prefixes.append(sub_pfx)
                            continue
                        rec = state.objects[nm]
                        items.append({k: v for k, v in rec.items() if k != "_bytes"})
                        if len(items) >= max_res:
                            break
                self._send_json(200, {"kind": "storage#objects", "items": items, "prefixes": prefixes})
                return

            if parsed.path.startswith(prefix_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(prefix_base) + 1 :])
                with state.lock:
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if qs.get("alt", [""])[0] == "media":
                        state.media_get_count += 1
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
                        meta = None
                    else:
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                        raw = None
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return

            self._send_json(404, {"error": {"code": 404, "message": "Unknown GET path"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            length = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(length) if length > 0 else b""

            m_rw = re.match(
                rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$",
                parsed.path,
            )
            if m_rw:
                src_name = urllib.parse.unquote(m_rw.group(1))
                dst_name = urllib.parse.unquote(m_rw.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                with state.lock:
                    src_rec = state.objects.get(src_name)
                if src_rec is None:
                    self._send_json(404, {"error": {"code": 404, "message": "Source not found"}})
                    return
                code, res_meta = state.put_object(
                    dst_name,
                    src_rec["_bytes"],
                    src_rec["contentType"],
                    src_rec.get("metadata"),
                    if_gen,
                )
                if code != 200:
                    self._send_json(code, res_meta)
                else:
                    self._send_json(200, {"done": True, "resource": res_meta})
                return

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path == upload_base:
                up_type = qs.get("uploadType", ["multipart"])[0]
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                obj_name = qs.get("name", [""])[0]
                ctype_hdr = self.headers.get("Content-Type") or ""

                if up_type == "multipart" and "boundary=" in ctype_hdr:
                    boundary = ctype_hdr.split("boundary=", 1)[1].strip().encode("utf-8")
                    parts = body.split(b"--" + boundary)
                    meta_json = json.loads(parts[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n").decode("utf-8"))
                    payload_part = parts[2].split(b"\r\n\r\n", 1)[1]
                    if payload_part.endswith(b"\r\n"):
                        payload_part = payload_part[:-2]
                    eff_name = str(meta_json.get("name") or obj_name)
                    eff_ct = str(meta_json.get("contentType") or "application/octet-stream")
                    custom_meta = meta_json.get("metadata") if isinstance(meta_json.get("metadata"), dict) else {}
                    code, out = state.put_object(eff_name, payload_part, eff_ct, custom_meta, if_gen)
                    self._send_json(code, out)
                    return
                if up_type == "media" and obj_name:
                    eff_ct = ctype_hdr or "application/octet-stream"
                    code, out = state.put_object(obj_name, body, eff_ct, {}, if_gen)
                    self._send_json(code, out)
                    return
                if up_type == "resumable" and obj_name:
                    eff_ct = self.headers.get("X-Upload-Content-Type") or "application/octet-stream"
                    sess_url = (
                        f"http://127.0.0.1:{self.server.server_address[1]}"
                        f"/resumable_upload?name={urllib.parse.quote(obj_name, safe='')}"
                        f"&ct={urllib.parse.quote(eff_ct, safe='')}"
                    )
                    self.send_response(200)
                    self.send_header("Location", sess_url)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return

            self._send_json(400, {"error": {"code": 400, "message": f"Unsupported POST {self.path}"}})

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            length = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            if parsed.path == "/resumable_upload":
                obj_name = qs.get("name", [""])[0]
                eff_ct = qs.get("ct", ["application/octet-stream"])[0]
                code, out = state.put_object(obj_name, body, eff_ct, {}, None)
                self._send_json(code, out)
                return
            self._send_json(400, {"error": {"code": 400, "message": f"Unsupported PUT {self.path}"}})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            prefix_base = f"/storage/v1/b/{state.bucket}/o/"
            if parsed.path.startswith(prefix_base):
                obj_name = urllib.parse.unquote(parsed.path[len(prefix_base) :])
                with state.lock:
                    existed = state.objects.pop(obj_name, None) is not None
                if not existed:
                    self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                else:
                    self.send_response(204)
                    self.end_headers()
                return
            self._send_json(404, {"error": {"code": 404, "message": "Unknown DELETE"}})

    return _Handler


def _reset_films_colab_batch_state() -> None:
    """Stops any running batch worker thread and restores clean IDLE state between tests."""
    fc.stop_batch_colab_autorun(wait_sec=3.0)
    with fc._BATCH_AUTORUN_LOCK:
        fc._BATCH_CANCEL_EVENTS.clear()
        fc._BATCH_COOLDOWN_WAKE_EVENTS.clear()
        fc._BATCH_WORKER_THREADS.clear()
        fc._BATCH_SEQUENCE_CANCEL_EVENT = None
        fc._BATCH_SEQUENCE_THREAD = None
        for qk in ("episodes", "swap"):
            fc._BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] = 0.0
            fc._BATCH_SUPERVISOR_TIMERS[qk]["cooldown_deadline_mono"] = 0.0
        fresh_ep = fc._new_batch_worker_slot("episodes")
        fresh_sw = fc._new_batch_worker_slot("swap")
        fc._BATCH_AUTORUN_STATE.clear()
        fc._BATCH_AUTORUN_STATE.update(
            {
                "active": False,
                "state": "idle",
                "supervisor_state": "IDLE",
                "auto_continue": False,
                "session_number": 0,
                "session_started_at": "",
                "session_elapsed_sec": 0.0,
                "session_soft_limit_sec": 36000,
                "episodes_completed_this_run": 0,
                "cumulative_episodes_completed": 0,
                "clips_rendered_this_run": 0,
                "cumulative_clips_rendered": 0,
                "consecutive_zero_progress": 0,
                "max_zero_progress_sessions": fc.DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS,
                "circuit_open": False,
                "circuit_breaker_open": False,
                "circuit_reason": None,
                "circuit_breaker_code": None,
                "last_failures": [],
                "last_failure_causes": [],
                "cooldown_sec": fc.DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC,
                "cooldown_remaining_sec": 0.0,
                "next_launch_at": "",
                "active_channel_id": None,
                "active_episode_id": None,
                "active_clip_index": 0,
                "active_clip_total": 0,
                "sessions_history": [],
                "mode": "",
                "noop": False,
                "message": "Idle — click Open Batch in Colab or Auto-Run Batch to drain waiting FIFO queues.",
                "last_demand_ms": 0.0,
                "updated_at": "",
                "workers": {"episodes": fresh_ep, "swap": fresh_sw},
            }
        )


def _wait_until(predicate, *, timeout_sec: float = 8.0, poll_sec: float = 0.02) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(poll_sec)
    return bool(predicate())


class TestFS044Part5BatchBacklogAndAutoContinue(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bucket = "platodoom-test-fs044-part5"
        cls.gcs_state = _LinearizableHTTPGCSState(cls.bucket)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _make_gcs_http_handler(cls.gcs_state))
        cls.port = cls.httpd.server_address[1]
        cls.server_thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self) -> None:
        _reset_films_colab_batch_state()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self._prev_allow_chain = os.environ.get("PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING")
        os.environ["PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING"] = "1"
        self.env = {
            "PLATODOOM_HOME": str(self.tmp_path / "platodoom_home"),
            "PLATODOOM_GCS_ACCESS_TOKEN": "fs044-part5-test-token",
            "PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING": "1",
        }
        with self.gcs_state.lock:
            self.gcs_state.objects.clear()
            self.gcs_state.media_get_count = 0
            self.gcs_state.list_count = 0

        self.gcs = FilmsGCSStore(
            bucket=self.bucket,
            project_id="986841091516",
            api_base=f"http://127.0.0.1:{self.port}/storage/v1",
            upload_api_base=f"http://127.0.0.1:{self.port}/upload/storage/v1",
            env=self.env,
            http_opener=urllib.request.urlopen,
        )
        self.store = ChannelGCSStore(gcs_store=self.gcs, env=self.env)

        # Seed realistic visual & Voice Studio audio assets on live HTTP GCS server
        self.png_bytes = b"\x89PNG\r\n\x1a\n" + b"P" * 2048
        self.wav_1_8s = _make_pcm_wav_bytes(duration_sec=1.8, sample_rate=48000, channels=1, freq_hz=280.0)
        self.gcs.put_bytes("studio_assets/platodoom_logo.png", self.png_bytes, content_type="image/png")
        self.gcs.put_bytes("refs/people/surreal_speaker.png", self.png_bytes, content_type="image/png")
        self.gcs.put_bytes("refs/people/sir_aldric.png", self.png_bytes, content_type="image/png")
        self.gcs.put_bytes("refs/people/ice_walker.png", self.png_bytes, content_type="image/png")
        self.gcs.put_bytes(
            "voice_studio/jobs/job_rbs/outputs/line_01.wav",
            self.wav_1_8s,
            content_type="audio/wav",
        )

    def tearDown(self) -> None:
        _reset_films_colab_batch_state()
        if self._prev_allow_chain is None:
            os.environ.pop("PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING", None)
        else:
            os.environ["PLATODOOM_ALLOW_EXPERIMENTAL_CHAINING"] = self._prev_allow_chain
        self._tmp.cleanup()

    def _make_episode_manifest(
        self,
        *,
        channel_id: str,
        episode_id: str,
        title: str = "",
        description: str = "",
        aspect: str = "9:16",
        profile: str = "base_20step",
        clips_spec: list[dict] | None = None,
        ref_path: str = "refs/people/sir_aldric.png",
        ref_name: str = "sir_aldric.png",
    ) -> dict:
        w, h = (768, 1344) if aspect == "9:16" else (1344, 768)
        trigger = "r34l1sm " if profile == "realism_30step" else ""
        if clips_spec is None:
            clips_spec = [{"num_frames": 124, "chained": False}]

        clips = []
        for idx, cs in enumerate(clips_spec, start=1):
            nf = int(cs.get("num_frames", 124))
            chained = bool(cs.get("chained", False))
            ext_f = int(cs.get("extension_frames", 102)) if chained else None
            dlg = cs.get("dialogue_track")
            is_dlg = isinstance(dlg, dict) and dlg.get("mode") == "voice_studio_locked"
            if is_dlg:
                ln0 = (dlg.get("lines") or [{}])[0]
                spoken = str(ln0.get("spoken_text") or "Hold the cobalt corridor steady.")
                lang = str(ln0.get("language") or "English")
                summary_tail = "<Subject 1> speaks calmly inside the cobalt corridor."
                detail_tail = f"<Subject 1> speaks: <d>[{lang}] {spoken}</d>"
            else:
                summary_tail = "<Subject 1> moves purposefully through the scene."
                detail_tail = "<Subject 1> moves purposefully through the scene."
            task_tag = "[video continuation + reference generation]" if chained else "[reference generation]"
            clip_obj: dict = {
                "clip_index": idx,
                "beat_role": f"clip_{idx}",
                "num_frames": nf,
                "fps": 24,
                "seed": 500 + idx,
                "prompt": (
                    "subject_definitions:\n<Subject 1>: person from <Picture 1>.\n\n"
                    f"summary:\n{task_tag} {trigger}{summary_tail}\n\n"
                    "retention_analysis:\n<Subject 1>: fully_preserved.\n\n"
                    f"detailed_description:\n[Shot 1] Wide framing of <Subject 1>. {detail_tail}\n\n"
                    "overall_soundscape:\nSubtle ambient resonance.\n\n"
                    "non_diegetic_music:\nNone."
                ),
                "references": [
                    {
                        "picture_slot": 1,
                        "kind": "person",
                        "category": "people",
                        "label": "Subject 1",
                        "id": ref_path,
                        "name": ref_name,
                        "object_path": ref_path,
                    }
                ],
                "voice_references": [],
            }
            if chained:
                clip_obj["chain_from_previous"] = True
                clip_obj["continuation"] = {
                    "overlap_frames": 39,
                    "extension_frames": ext_f,
                    "window_frames": 39 + int(ext_f or 102),
                }
            if dlg is not None:
                clip_obj["dialogue_track"] = copy.deepcopy(dlg)
            clips.append(clip_obj)

        has_chained = any(bool(cs.get("chained", False)) for cs in clips_spec)
        return {
            "schema_version": 2,
            "episode_id": episode_id,
            "channel_id": channel_id,
            "episode_mode": "custom_clip_builder" if has_chained else "custom_clip_builder",
            "title": title or f"Title for {episode_id}",
            "description": description or f"Summary for {episode_id}",
            "aspect_ratio": aspect,
            "clip_count": len(clips),
            "render_profile": profile,
            "watermark_enabled": True,
            "video_spec": {
                "aspect_ratio": aspect,
                "width": w,
                "height": h,
                "fps": 24,
                "num_frames": 124,
            },
            "assets": {
                "subjects": [
                    {
                        "id": ref_path,
                        "name": ref_name,
                        "object_path": ref_path,
                        "label": "Subject 1",
                    }
                ],
                "items": [],
                "sets": [],
                "voices": [],
                "music": None,
            },
            "clips": clips,
        }

    def _make_locked_dialogue_track(
        self,
        *,
        character_ref: str = "refs/people/surreal_speaker.png",
        audio_path: str = "voice_studio/jobs/job_rbs/outputs/line_01.wav",
        start_offset_sec: float = 0.5,
        duration_sec: float = 1.8,
        spoken_text: str = "Hold the cobalt corridor steady.",
    ) -> dict:
        return {
            "mode": "voice_studio_locked",
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": character_ref,
                    "audio_gcs_path": audio_path,
                    "spoken_text": spoken_text,
                    "language": "English",
                    "start_offset_sec": start_offset_sec,
                    "duration_sec": duration_sec,
                }
            ],
        }

    # ------------------------------------------------------------------
    # Group 1: Cross-Channel Enqueue, Enriched Metadata, 25 bj_* Keys,
    #          Global FIFO Position & Status/Channel Filtering (§10 #8)
    # ------------------------------------------------------------------
    def test_g1_cross_channel_enqueue_metadata_covering_index_and_filtering(self) -> None:
        m_rbs = self._make_episode_manifest(
            channel_id="red-blue-surrealism",
            episode_id="ep_rbs_001",
            title="Blue Corridor Monologue",
            description="Surreal corridor dialogue sequence.",
            aspect="9:16",
            profile="base_20step",
            ref_path="refs/people/surreal_speaker.png",
            ref_name="surreal_speaker.png",
            clips_spec=[
                {"num_frames": 124, "chained": False},
                {"num_frames": 124, "chained": True, "extension_frames": 102},
                {"num_frames": 124, "chained": False},
            ],
        )
        # FS-050 §3.4: Enqueueing a retired locked dialogue_track manifest MUST fail fast with RETIRED_VOICE_MODE
        m_retired_enq = self._make_episode_manifest(
            channel_id="red-blue-surrealism",
            episode_id="ep_rbs_retired",
            ref_path="refs/people/surreal_speaker.png",
            ref_name="surreal_speaker.png",
            clips_spec=[{"num_frames": 124, "dialogue_track": self._make_locked_dialogue_track()}],
        )
        with self.assertRaises(BatchQueueError) as ret_enq_ctx:
            enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_retired_enq)
        self.assertEqual(ret_enq_ctx.exception.code, "RETIRED_VOICE_MODE")
        m_kc = self._make_episode_manifest(
            channel_id="knightcore",
            episode_id="ep_kc_002",
            title="Kitchen Armor Duel",
            description="Two knights in a widescreen kitchen.",
            aspect="16:9",
            profile="realism_30step",
            ref_path="refs/people/sir_aldric.png",
            ref_name="sir_aldric.png",
            clips_spec=[{"num_frames": 124}, {"num_frames": 124}],
        )
        m_ice = self._make_episode_manifest(
            channel_id="ice",
            episode_id="ep_ice_003",
            title="Glacier Drift",
            description="Single 10-second glacial drift shot.",
            aspect="9:16",
            profile="base_20step",
            ref_path="refs/people/ice_walker.png",
            ref_name="ice_walker.png",
            clips_spec=[{"num_frames": 243}],
        )

        r1 = enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_rbs)
        r2 = enqueue_studio_episode_job(self.store, "knightcore", m_kc)
        r3 = enqueue_studio_episode_job(self.store, "ice", m_ice)

        self.assertEqual((r1["queue_position"], r2["queue_position"], r3["queue_position"]), (1, 2, 3))
        self.assertEqual((r1["fifo_position"], r2["fifo_position"], r3["fifo_position"]), (1, 2, 3))
        self.assertFalse(r1["already_queued"])
        self.assertFalse(r1["duplicate"])
        self.assertIn("Queued #1 in Batch Backlog — red-blue-surrealism", r1["message"])
        self.assertIn("Queued #2 in Batch Backlog — knightcore", r2["message"])
        self.assertIn("Queued #3 in Batch Backlog — ice", r3["message"])

        # Enriched metadata accuracy (including FS-042 visible duration & FS-043 dialogue lock)
        j1, j2, j3 = r1["job"], r2["job"], r3["job"]
        self.assertEqual(j1["channel_id"], "red-blue-surrealism")
        self.assertEqual(j1["episode_id"], "ep_rbs_001")
        self.assertEqual(j1["title"], "Blue Corridor Monologue")
        self.assertEqual(j1["clip_count"], 3)
        self.assertEqual(j1["total_clips"], 3)
        # 5.00 + 4.25 (chained 102f) + 5.00 = 14.25s (FS-050 pure native: dialogue_lock_active is False)
        self.assertAlmostEqual(j1["total_duration_sec"], 14.25, places=2)
        self.assertFalse(j1["dialogue_lock_active"])
        self.assertEqual(j1["dialogue_locked_clip_count"], 0)

        self.assertEqual(j2["channel_id"], "knightcore")
        self.assertEqual(j2["aspect_ratio"], "16:9")
        self.assertEqual(j2["render_profile"], "realism_30step")
        self.assertAlmostEqual(j2["total_duration_sec"], 10.0, places=2)
        self.assertFalse(j2["dialogue_lock_active"])

        self.assertEqual(j3["channel_id"], "ice")
        self.assertEqual(j3["clip_count"], 1)
        self.assertAlmostEqual(j3["total_duration_sec"], 10.12, places=2)
        self.assertFalse(j3["dialogue_lock_active"])

        # 25-key covering metadata compact size (< 650 B << 8 KB GCS cap)
        meta1 = build_job_custom_metadata(j1)
        self.assertEqual(len(meta1), 25)
        self.assertEqual(meta1["bj_clips"], "3")
        self.assertEqual(meta1["bj_dur_sec"], "14.25")
        self.assertEqual(meta1["bj_dlg_lock"], "0")
        self.assertEqual(meta1["bj_title"], "Blue Corridor Monologue")
        self.assertEqual(meta1["bj_done_clips"], "0")
        self.assertEqual(meta1["bj_act_clip"], "0")
        meta_bytes = sum(len(k.encode("utf-8")) + len(v.encode("utf-8")) for k, v in meta1.items())
        self.assertLess(meta_bytes, 650, f"Covering metadata exceeded 650B budget: {meta_bytes}B")

        # Covering scans incur strictly 0 media GETs!
        self.gcs_state.reset_counters()
        demand = inspect_queues_demand(self.gcs)
        snap = snapshot_queue_progress(self.gcs, "episodes")
        self.assertEqual(self.gcs_state.media_get_count, 0)
        self.assertEqual(demand["episodes"]["eligible_gpu_count"], 3)
        self.assertEqual(snap["eligible_gpu_count"], 3)

        # Channel filter MUST preserve true global queue_position (#3 for ice) AND unfiltered counts!
        ice_filtered = list_batch_queue_jobs(self.gcs, queue_kind="episodes", channel_id="ice")
        self.assertEqual(len(ice_filtered["episodes"]), 1)
        self.assertEqual(ice_filtered["episodes"][0]["batch_job_id"], r3["batch_job_id"])
        self.assertEqual(ice_filtered["episodes"][0]["queue_position"], 3)
        self.assertEqual(ice_filtered["episodes"][0]["fifo_position"], 3)
        self.assertEqual(ice_filtered["counts"]["episodes"]["queued_count"], 3)
        self.assertEqual(ice_filtered["channels"], ["ice", "knightcore", "red-blue-surrealism"])
        self.assertEqual(ice_filtered["filters"], {"status": "all", "channel_id": "ice"})

        # Claim #1 (RENDERING), complete #1, fail #2, verify status_filter partitions cleanly
        c1, p1 = claim_next_fifo_job(self.gcs, "episodes", worker_id="w_g1")
        complete_batch_job(self.gcs, p1, lease_token=c1["lease"]["lease_token"], outputs={"web_video_path": "x.mp4"})
        c2, p2 = claim_next_fifo_job(self.gcs, "episodes", worker_id="w_g1")
        fail_or_requeue_batch_job(
            self.gcs,
            p2,
            lease_token=c2["lease"]["lease_token"],
            error_code="BAD_ASSET",
            message="Forced structural failure",
            stage="rendering",
            retryable=False,
        )

        active_only = list_batch_queue_jobs(self.gcs, queue_kind="episodes", status_filter="active")
        self.assertEqual([j["batch_job_id"] for j in active_only["episodes"]], [r3["batch_job_id"]])
        self.assertEqual(active_only["episodes"][0]["queue_position"], 1)
        self.assertEqual(active_only["counts"]["episodes"]["completed_count"], 1)
        self.assertEqual(active_only["counts"]["episodes"]["failed_count"], 1)
        self.assertEqual(active_only["counts"]["episodes"]["queued_count"], 1)

        failed_only = list_batch_queue_jobs(self.gcs, queue_kind="episodes", status_filter="failed")
        self.assertEqual([j["batch_job_id"] for j in failed_only["episodes"]], [r2["batch_job_id"]])
        self.assertIsNone(failed_only["episodes"][0]["queue_position"])

        completed_only = list_batch_queue_jobs(
            self.gcs, queue_kind="episodes", include_completed=False, status_filter="completed"
        )
        self.assertEqual([j["batch_job_id"] for j in completed_only["episodes"]], [r1["batch_job_id"]])

        with self.assertRaises(BatchQueueError) as bad_f:
            list_batch_queue_jobs(self.gcs, queue_kind="episodes", status_filter="bogus_status")
        self.assertEqual(bad_f.exception.code, "INVALID_STATUS_FILTER")
        self.assertEqual(bad_f.exception.status_code, 400)

    # ------------------------------------------------------------------
    # Group 2: Duplicate Protection, Pre-Enqueue Fail-Fast, Cancel &
    #          Asset-Revalidated Retry (EC-03, EC-04, EC-10, EC-11)
    # ------------------------------------------------------------------
    def test_g2_duplicate_protection_fail_fast_cancel_and_asset_revalidated_retry(self) -> None:
        m_dup = self._make_episode_manifest(
            channel_id="red-blue-surrealism",
            episode_id="ep_dup_guard",
            title="Duplicate Protected Episode",
            ref_path="refs/people/surreal_speaker.png",
            ref_name="surreal_speaker.png",
            clips_spec=[{"num_frames": 124}],
        )
        first = enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_dup)
        ep_head_before = self.gcs.head_object(first["manifest_object_path"])
        assert ep_head_before is not None

        # 1) Duplicate enqueue on QUEUED returns idempotently with 0 GCS writes (manifest untouched!)
        dup_q = enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_dup)
        self.assertTrue(dup_q["ok"])
        self.assertTrue(dup_q["already_queued"])
        self.assertTrue(dup_q["duplicate"])
        self.assertEqual(dup_q["batch_job_id"], first["batch_job_id"])
        self.assertEqual(dup_q["queue_position"], 1)
        ep_head_after = self.gcs.head_object(first["manifest_object_path"])
        self.assertEqual(ep_head_after["generation"], ep_head_before["generation"])

        # on_duplicate="raise" raises HTTP 409 DUPLICATE_ACTIVE_JOB
        with self.assertRaises(BatchQueueError) as dup_err:
            enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_dup, on_duplicate="raise")
        self.assertEqual(dup_err.exception.code, "DUPLICATE_ACTIVE_JOB")
        self.assertEqual(dup_err.exception.status_code, 409)

        # 2) Duplicate enqueue while actively RENDERING is also rejected idempotently without touching episode.json!
        claimed, c_path = claim_next_fifo_job(self.gcs, "episodes", worker_id="w_dup")
        record_job_progress(
            self.gcs,
            c_path,
            lease_token=claimed["lease"]["lease_token"],
            state="RENDERING",
            stage="rendering",
            label="RENDERING clip 1/1",
            active_clip_index=1,
            total_clips=1,
        )
        dup_running = enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_dup)
        self.assertTrue(dup_running["already_queued"])
        self.assertEqual(dup_running["state"], "RENDERING")
        self.assertEqual(dup_running["batch_job_id"], first["batch_job_id"])
        self.assertEqual(self.gcs.head_object(first["manifest_object_path"])["generation"], ep_head_before["generation"])

        # 3) Concurrent multi-thread race for a brand-new episode leaves strictly 1 active queue ticket
        m_race = self._make_episode_manifest(
            channel_id="knightcore",
            episode_id="ep_race_single",
            profile="base_20step",
        )
        barrier = threading.Barrier(8)

        def _race_enq(_i: int):
            barrier.wait(timeout=5.0)
            return enqueue_studio_episode_job(self.store, "knightcore", m_race)

        with ThreadPoolExecutor(max_workers=8) as pool:
            race_results = list(pool.map(_race_enq, range(8)))
        self.assertEqual(len({r["batch_job_id"] for r in race_results}), 1)
        self.assertEqual(sum(1 for r in race_results if not r["already_queued"]), 1)
        self.assertEqual(sum(1 for r in race_results if r["already_queued"]), 7)

        # 4) Pre-enqueue fail-fast (EC-04 + FS-050 §3.4): retired dialogue_track & missing asset write NOTHING to GCS or queue!
        q_before_bad = inspect_queues_demand(self.gcs)["episodes"]["total_hot_objects"]
        m_overflow = self._make_episode_manifest(
            channel_id="red-blue-surrealism",
            episode_id="ep_bad_overflow",
            ref_path="refs/people/surreal_speaker.png",
            ref_name="surreal_speaker.png",
            clips_spec=[
                {
                    "num_frames": 124,
                    "dialogue_track": self._make_locked_dialogue_track(
                        start_offset_sec=1.5, duration_sec=4.5
                    ),
                }
            ],
        )
        with self.assertRaises(BatchQueueError) as ov_ctx:
            enqueue_studio_episode_job(self.store, "red-blue-surrealism", m_overflow)
        self.assertEqual(ov_ctx.exception.code, "RETIRED_VOICE_MODE")
        self.assertIsNone(self.gcs.head_object("channels/red-blue-surrealism/episodes/ep_bad_overflow/episode.json"))
        self.assertEqual(inspect_queues_demand(self.gcs)["episodes"]["total_hot_objects"], q_before_bad)

        m_missing_ref = self._make_episode_manifest(
            channel_id="ice",
            episode_id="ep_bad_missing_ref",
            ref_path="refs/people/does_not_exist.png",
            ref_name="does_not_exist.png",
        )
        with self.assertRaises(FilmsValidationError) as miss_ctx:
            enqueue_studio_episode_job(self.store, "ice", m_missing_ref)
        self.assertEqual(miss_ctx.exception.code, "MISSING_ASSET")
        self.assertIsNone(self.gcs.head_object("channels/ice/episodes/ep_bad_missing_ref/episode.json"))
        self.assertEqual(inspect_queues_demand(self.gcs)["episodes"]["total_hot_objects"], q_before_bad)

        # 5) Non-disruptive cancel on #2 (QUEUED) while #1 is RENDERING (EC-10)
        third = enqueue_studio_episode_job(
            self.store,
            "ice",
            self._make_episode_manifest(channel_id="ice", episode_id="ep_third_active", ref_path="refs/people/ice_walker.png", ref_name="ice_walker.png"),
        )
        race_jid = race_results[0]["batch_job_id"]
        cancel_res = cancel_batch_job(self.gcs, race_jid)
        self.assertEqual(cancel_res["job"]["state"], "CANCELLED")
        # Running #1 is untouched
        running_doc, _ = self.gcs.get_json(c_path)
        self.assertEqual(running_doc["state"], "RENDERING")
        # Next claim skips cancelled #2 and claims #3
        next_claimed, next_path = claim_next_fifo_job(self.gcs, "episodes", worker_id="w_next")
        self.assertEqual(next_claimed["batch_job_id"], third["batch_job_id"])
        complete_batch_job(self.gcs, next_path, lease_token=next_claimed["lease"]["lease_token"], outputs={})

        # Re-enqueueing after CANCELLED succeeds cleanly!
        re_after_cancel = enqueue_studio_episode_job(self.store, "knightcore", m_race)
        self.assertFalse(re_after_cancel["already_queued"])
        self.assertNotEqual(re_after_cancel["batch_job_id"], race_jid)

        # 6) Asset-revalidated Retry (EC-11) & duplicate-active retry rejection
        fail_or_requeue_batch_job(
            self.gcs,
            c_path,
            lease_token=claimed["lease"]["lease_token"],
            error_code="GPU_CRASH",
            message="Simulated structural crash",
            stage="rendering",
            retryable=False,
        )
        # Delete referenced character asset from GCS -> retry MUST fail fast with MISSING_ASSET!
        ref_gcs_path = "refs/people/surreal_speaker.png"
        ref_backup, _ = self.gcs.get_bytes(ref_gcs_path)
        self.gcs.delete_object(ref_gcs_path)

        with self.assertRaises(FilmsValidationError) as retry_miss:
            retry_batch_job(self.gcs, first["batch_job_id"])
        self.assertEqual(retry_miss.exception.code, "MISSING_ASSET")
        # Job remains FAILED (not corrupted into QUEUED!)
        still_failed, _ = self.gcs.get_json(c_path)
        self.assertEqual(still_failed["state"], "FAILED")

        # Restore character reference -> retry succeeds cleanly with reset attempt_count=0 & queue_position!
        self.gcs.put_bytes(ref_gcs_path, ref_backup, content_type="image/png")
        retried = retry_batch_job(self.gcs, first["batch_job_id"])
        self.assertTrue(retried["ok"])
        self.assertEqual(retried["job"]["state"], "QUEUED")
        self.assertEqual(retried["job"]["attempts"]["attempt_count"], 0)
        self.assertIsNone(retried["job"]["error"])
        self.assertIsNotNone(retried["queue_position"])

        # Attempting to retry the earlier CANCELLED race_jid while re_after_cancel is active MUST fail 409!
        with self.assertRaises(BatchQueueError) as retry_dup:
            retry_batch_job(self.gcs, race_jid)
        self.assertEqual(retry_dup.exception.code, "DUPLICATE_ACTIVE_JOB")
        self.assertEqual(retry_dup.exception.status_code, 409)

        # Re-enqueueing after COMPLETED is allowed cleanly
        c_fin, p_fin = claim_next_fifo_job(self.gcs, "episodes", worker_id="w_fin")
        complete_batch_job(self.gcs, p_fin, lease_token=c_fin["lease"]["lease_token"], outputs={})
        re_after_done = enqueue_studio_episode_job(self.store, "knightcore", m_race)
        self.assertFalse(re_after_done["already_queued"])

    # ------------------------------------------------------------------
    # Group 3: Empty-Queue Guard, Single-Supervisor Lock (Mutex + Flock),
    #          Remote Worker Awareness & Idle Determinism (EC-01, 13, 14)
    # ------------------------------------------------------------------
    def test_g3_empty_queue_single_supervisor_flock_remote_worker_and_idle_stability(self) -> None:
        # 1) Consecutive idle telemetry snapshots MUST be strictly equal (Trap T-07!)
        idle_1 = fc.get_batch_colab_autorun_status()
        time.sleep(0.05)
        idle_2 = fc.get_batch_colab_autorun_status()
        self.assertEqual(idle_1, idle_2)
        self.assertEqual(idle_1["supervisor_state"], "IDLE")
        self.assertEqual(idle_1["session_elapsed_sec"], 0.0)
        self.assertEqual(idle_1["cooldown_remaining_sec"], 0.0)

        # 2) Empty queue refusal (EC-01)
        launches = []
        noop = fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=lambda *a, **kw: launches.append(a) or {"ok": True},
        )
        self.assertTrue(noop["ok"])
        self.assertTrue(noop["noop"])
        self.assertEqual(noop["launched"], [])
        self.assertEqual(noop["message"], "Both batch queues are empty — no Colab GPU launched")
        self.assertEqual(len(launches), 0)

        # 3) Rapid concurrent double-start -> strictly 1 supervisor, 0 kills, 0 duplicate launches (EC-14)
        enq = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(channel_id="knightcore", episode_id="ep_lock_01"),
        )
        worker_started = threading.Event()
        release_worker = threading.Event()
        worker_calls = {"count": 0}
        wc_lock = threading.Lock()

        def _blocking_worker(run_id, cancel_ev, staged, **_kw):
            with wc_lock:
                worker_calls["count"] += 1
            worker_started.set()
            release_worker.wait(timeout=5.0)
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=staged["worker_id"])
            if c is not None:
                complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "stop_reason": "queue_empty"}}

        barrier = threading.Barrier(8)

        def _race_launch(_i: int):
            barrier.wait(timeout=5.0)
            try:
                return fc.launch_conditional_batch_on_colab(
                    self.store,
                    mode="autorun",
                    queue_filter="episodes",
                    repo_dir=REPO_ROOT,
                    env=self.env,
                    worker_fn=_blocking_worker,
                )
            except FilmsError as exc:
                return {"busy_error": exc.code, "status_code": exc.status_code}

        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                res_list = list(pool.map(_race_launch, range(8)))

            self.assertTrue(worker_started.wait(timeout=3.0))
            started_launches = [r for r in res_list if not r.get("busy_error") and not r.get("already_running") and r.get("launched")]
            blocked_hits = [r for r in res_list if r.get("busy_error") == "COLAB_GPU_BUSY" or r.get("already_running")]
            self.assertEqual(len(started_launches), 1, f"Expected strictly 1 launch, got {len(started_launches)}")
            self.assertEqual(len(blocked_hits), 7)
            self.assertEqual(worker_calls["count"], 1)
        finally:
            release_worker.set()

        self.assertTrue(
            _wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=5.0)
        )
        self.assertEqual(fc.get_batch_colab_autorun_status()["supervisor_state"], "COMPLETED_EMPTY")

        # 4) Cross-process advisory flock guard (FS-050 Part 4 Plane 2 fails fast with 409 COLAB_GPU_BUSY)
        enqueue_studio_episode_job(
            self.store,
            "ice",
            self._make_episode_manifest(
                channel_id="ice",
                episode_id="ep_flock_02",
                ref_path="refs/people/ice_walker.png",
                ref_name="ice_walker.png",
            ),
        )
        lock_file = Path(self.env["PLATODOOM_HOME"]) / "locks" / "batch_supervisor_episodes.lock"
        lock_file.parent.mkdir(parents=True, exist_ok=True)
        holder = subprocess.Popen(
            [
                sys.executable,
                "-c",
                (
                    "import fcntl, sys, time\n"
                    f"f = open({str(lock_file)!r}, 'w')\n"
                    "fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                    "sys.stdout.write('LOCKED\\n'); sys.stdout.flush()\n"
                    "time.sleep(10)\n"
                ),
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert holder.stdout is not None
            self.assertEqual(holder.stdout.readline().strip(), "LOCKED")
            with self.assertRaises(FilmsError) as flock_busy:
                fc.launch_conditional_batch_on_colab(
                    self.store,
                    mode="autorun",
                    queue_filter="episodes",
                    repo_dir=REPO_ROOT,
                    env=self.env,
                    worker_fn=lambda *a, **kw: self.fail("MUST NOT launch while cross-process flock is held!"),
                )
            self.assertEqual(flock_busy.exception.code, "COLAB_GPU_BUSY")
            self.assertEqual(flock_busy.exception.status_code, 409)
        finally:
            if holder.stdout is not None:
                holder.stdout.close()
            holder.terminate()
            holder.wait(timeout=5)

        # 5) Remote active Colab worker visibility after local Studio restart (EC-13 + FS-050 Part 4 409 COLAB_GPU_BUSY)
        c_rem, p_rem = claim_next_fifo_job(self.gcs, "episodes", worker_id="remote_colab_worker_99")
        record_job_progress(
            self.gcs,
            p_rem,
            lease_token=c_rem["lease"]["lease_token"],
            state="RENDERING",
            stage="rendering",
            label="RENDERING clip 4/12",
            completed_clips=[1, 2, 3],
            active_clip_index=4,
            total_clips=12,
        )
        with self.assertRaises(FilmsError) as rem_busy:
            fc.launch_conditional_batch_on_colab(
                self.store,
                mode="autorun",
                queue_filter="episodes",
                repo_dir=REPO_ROOT,
                env=self.env,
                worker_fn=lambda *a, **kw: self.fail("MUST NOT launch duplicate GPU while remote worker drains!"),
            )
        self.assertEqual(rem_busy.exception.code, "COLAB_GPU_BUSY")
        self.assertEqual(rem_busy.exception.status_code, 409)

        live_status = fc.get_batch_colab_autorun_status(gcs=self.gcs)
        self.assertEqual(live_status["active_channel_id"], "ice")
        self.assertEqual(live_status["active_episode_id"], "ep_flock_02")
        self.assertEqual(live_status["active_clip_index"], 4)
        self.assertEqual(live_status["remote_active_job"]["worker_id"], "remote_colab_worker_99")

    # ------------------------------------------------------------------
    # Group 4: Multi-Session Auto-Continue, Cooldown (30-60s), Mid-Run
    #          Growth, Dead-Worker Reclaim & Stop Disarm (EC-02,06,07,09)
    # ------------------------------------------------------------------
    def test_g4_autocontinue_multisession_midrun_growth_dead_worker_reclaim_and_stop(self) -> None:
        # (A) Multi-session soft-limit handoff + mid-run episode addition -> COMPLETED_EMPTY
        for idx, (cid, ref_p, ref_n) in enumerate(
            [
                ("red-blue-surrealism", "refs/people/surreal_speaker.png", "surreal_speaker.png"),
                ("knightcore", "refs/people/sir_aldric.png", "sir_aldric.png"),
                ("ice", "refs/people/ice_walker.png", "ice_walker.png"),
            ],
            start=1,
        ):
            enqueue_studio_episode_job(
                self.store,
                cid,
                self._make_episode_manifest(
                    channel_id=cid,
                    episode_id=f"ep_ac_{idx}",
                    ref_path=ref_p,
                    ref_name=ref_n,
                    clips_spec=[{"num_frames": 124}, {"num_frames": 124}, {"num_frames": 124}],
                ),
            )

        observed_cooldowns: list[float] = []
        session_workers: list[str] = []
        ep2_resume_seen: dict = {}

        def _multisession_worker(run_id, cancel_ev, staged, **_kw):
            wid = staged["worker_id"]
            session_workers.append(wid)
            sess_idx = len(session_workers)
            if sess_idx == 1:
                # Session 1: Complete Ep 1, render Clip 1/3 of Ep 2, then hit 10h soft limit!
                c1, p1 = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid)
                complete_batch_job(self.gcs, p1, lease_token=c1["lease"]["lease_token"], outputs={})
                c2, p2 = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid)
                record_job_progress(
                    self.gcs,
                    p2,
                    lease_token=c2["lease"]["lease_token"],
                    state="RENDERING",
                    stage="rendering",
                    label="RENDERING clip 1/3",
                    completed_clips=[1],
                    active_clip_index=1,
                    total_clips=3,
                )
                release_job_for_session_soft_limit(
                    self.gcs,
                    p2,
                    lease_token=c2["lease"]["lease_token"],
                    completed_clips=[1],
                    clip_current=1,
                    clip_total=3,
                )
                return {
                    "ok": True,
                    "state": "completed",
                    "receipt": {
                        "ok": True,
                        "jobs_completed": 1,
                        "jobs_handed_off": 1,
                        "clips_rendered": 4,
                        "stop_reason": "session_soft_limit",
                        "unassign_invoked": True,
                    },
                }

            # Session 2: Enqueue Ep 4 mid-run (EC-02!), resume Ep 2 at Clip 2, drain Ep 2, 3, 4!
            enqueue_studio_episode_job(
                self.store,
                "red-blue-surrealism",
                self._make_episode_manifest(
                    channel_id="red-blue-surrealism",
                    episode_id="ep_ac_4_midrun",
                    ref_path="refs/people/surreal_speaker.png",
                    ref_name="surreal_speaker.png",
                    clips_spec=[{"num_frames": 124}],
                ),
            )
            done_n = 0
            clips_n = 0
            while True:
                pair = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid)
                if pair is None:
                    break
                doc, path = pair
                if doc["episode_id"] == "ep_ac_2":
                    ep2_resume_seen["completed_clips"] = list(doc["completed_clips"])
                    ep2_resume_seen["attempt_count"] = int(doc["attempts"]["attempt_count"])
                complete_batch_job(self.gcs, path, lease_token=doc["lease"]["lease_token"], outputs={})
                done_n += 1
                clips_n += doc["clip_count"]
            return {
                "ok": True,
                "state": "completed",
                "receipt": {
                    "ok": True,
                    "jobs_completed": done_n,
                    "clips_rendered": clips_n,
                    "stop_reason": "queue_empty",
                    "unassign_invoked": True,
                },
            }

        launch = fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_multisession_worker,
            auto_continue=True,
            cooldown_wait_fn=lambda sec, _ev: observed_cooldowns.append(sec),
        )
        self.assertTrue(launch["ok"])
        self.assertEqual(launch["launched"], ["episodes"])
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=6.0))

        st = fc.get_batch_colab_autorun_status()
        self.assertEqual(st["supervisor_state"], "COMPLETED_EMPTY")
        self.assertEqual(st["state"], "completed")
        self.assertEqual(st["session_number"], 2)
        self.assertEqual(len(session_workers), 2)
        self.assertNotEqual(session_workers[0], session_workers[1], "Session 2 must stage a fresh worker_id")
        self.assertEqual(observed_cooldowns, [45.0], "Default cooldown must be 45.0s inside [30, 60]s")
        self.assertEqual(ep2_resume_seen["completed_clips"], [1])
        self.assertEqual(ep2_resume_seen["attempt_count"], 1, "Soft-limit handoff must NOT burn an attempt!")
        self.assertEqual(st["episodes_completed_this_run"], 4)
        self.assertEqual(st["consecutive_zero_progress"], 0)
        self.assertEqual(inspect_queues_demand(self.gcs)["episodes"]["eligible_gpu_count"], 0)

        # (B) Mid-episode VM crash with UNEXPIRED lease (EC-07 / Trap T-01):
        #     reclaim_jobs_for_dead_worker reclaims ONLY dead worker's lease, preserving remote worker!
        _reset_films_colab_batch_state()
        ep_a = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(
                channel_id="knightcore",
                episode_id="ep_crash_a",
                clips_spec=[{"num_frames": 124}] * 5,
            ),
        )
        ep_b = enqueue_studio_episode_job(
            self.store,
            "ice",
            self._make_episode_manifest(
                channel_id="ice",
                episode_id="ep_remote_b",
                ref_path="refs/people/ice_walker.png",
                ref_name="ice_walker.png",
            ),
        )
        # Separate remote worker claims ep_b (FS-050 Part 4 Plane 2 enforces 1-GPU exclusivity!)
        c_tmp_a, p_tmp_a = claim_next_fifo_job(self.gcs, "episodes", worker_id="dead_worker_probe")
        c_rem_b, p_rem_b = claim_next_fifo_job(self.gcs, "episodes", worker_id="remote_untouched_worker")
        self.assertEqual(c_rem_b["batch_job_id"], ep_b["batch_job_id"])
        # While remote_untouched_worker holds an active lease, Plane 2 strictly blocks a second Colab launch
        with self.assertRaises(FilmsError) as p2_busy:
            fc.launch_conditional_batch_on_colab(
                self.store,
                mode="autorun",
                queue_filter="episodes",
                repo_dir=REPO_ROOT,
                env=self.env,
                worker_fn=lambda *a, **kw: self.fail("Plane 2 must block second GPU while remote worker is active"),
            )
        self.assertEqual(p2_busy.exception.code, "COLAB_GPU_BUSY")
        # reclaim_jobs_for_dead_worker reclaims ONLY dead_worker_probe's unexpired lease, keeping remote_untouched_worker intact!
        reclaim_jobs_for_dead_worker(self.gcs, "dead_worker_probe", queue_kind="episodes")
        ep_a_reclaimed, _ = self.gcs.get_json(p_tmp_a)
        self.assertEqual(ep_a_reclaimed["state"], "QUEUED")
        rem_b_doc, _ = self.gcs.get_json(p_rem_b)
        self.assertEqual(rem_b_doc["state"], "CLAIMED")
        self.assertEqual(rem_b_doc["lease"]["worker_id"], "remote_untouched_worker")
        # Complete ep_b to clear Plane 2 so auto-continue crash recovery runs cleanly on ep_a
        complete_batch_job(self.gcs, p_rem_b, lease_token=c_rem_b["lease"]["lease_token"], outputs={})
        # Reset attempt_count on ep_a before full crash-and-recover run
        ep_a_reclaimed["attempts"]["attempt_count"] = 0
        self.gcs.put_json(p_tmp_a, ep_a_reclaimed)

        crash_sessions = {"count": 0, "resumed_clips": None}

        def _crash_then_recover_worker(run_id, cancel_ev, staged, **_kw):
            crash_sessions["count"] += 1
            wid = staged["worker_id"]
            if crash_sessions["count"] == 1:
                c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid, lease_ttl_sec=900)
                record_job_progress(
                    self.gcs,
                    p,
                    lease_token=c["lease"]["lease_token"],
                    state="RENDERING",
                    stage="rendering",
                    label="RENDERING clip 3/5",
                    completed_clips=[1, 2, 3],
                    active_clip_index=3,
                    total_clips=5,
                )
                # Crash abnormally with NO receipt and UNEXPIRED 900s lease!
                return {
                    "ok": False,
                    "state": "failed",
                    "error_code": "COLAB_BROWSER_DISCONNECTED",
                    "error": "VM preempted mid-episode after clip 3",
                    "receipt": None,
                }
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid, lease_ttl_sec=900)
            self.assertIsNotNone(c, "Dead worker's unexpired lease MUST have been reclaimed!")
            crash_sessions["resumed_clips"] = list(c["completed_clips"])
            complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "clips_rendered": 2, "stop_reason": "queue_empty", "unassign_invoked": True}}

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_crash_then_recover_worker,
            auto_continue=True,
            cooldown_wait_fn=lambda _s, _ev: None,
        )
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=6.0))
        st_crash = fc.get_batch_colab_autorun_status()
        # FS-050 Part 4 4-Plane safety: abnormal exit with receipt=None & active remote lease preserves
        # Plane 4 lock (halts Session #2 with COLAB_GPU_BUSY) while still reclaiming ep_a's dead lease
        # and preserving clip checkpoints [1, 2, 3] with zero-progress streak reset to 0!
        self.assertEqual(st_crash["consecutive_zero_progress"], 0, "Clip checkpoint progress MUST reset zero-progress counter!")
        self.assertEqual(st_crash["clips_rendered_this_run"], 3)
        ep_a_after_crash, _ = self.gcs.get_json(p_tmp_a)
        self.assertEqual(ep_a_after_crash["state"], "QUEUED")
        self.assertEqual(ep_a_after_crash["completed_clips"], [1, 2, 3])
        # Once operator verifies the dead crash and releases the fenced Plane 4 lock, recovery resumes from [1, 2, 3]!
        from platodoom.leases import inspect_colab_gpu_lock, release_colab_gpu_lock
        lock_rec = inspect_colab_gpu_lock(env=self.env)
        holder_sid = str((lock_rec or {}).get("session_id") or "")
        if holder_sid:
            release_colab_gpu_lock(holder_sid, terminal_verified=True, reason="operator_verified_crash_dead", env=self.env)
        _reset_films_colab_batch_state()
        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_crash_then_recover_worker,
            auto_continue=True,
            cooldown_wait_fn=lambda _s, _ev: None,
        )
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=6.0))
        st_recov = fc.get_batch_colab_autorun_status()
        self.assertEqual(st_recov["supervisor_state"], "COMPLETED_EMPTY")
        self.assertEqual(crash_sessions["count"], 2)
        self.assertEqual(crash_sessions["resumed_clips"], [1, 2, 3])
        self.assertEqual(st_recov["consecutive_zero_progress"], 0)

        # (C) Stop Runner during real 45s COOLDOWN -> interrupts in < 500ms, disarms Auto-Continue (EC-09)
        _reset_films_colab_batch_state()
        ep_s1 = enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(channel_id="knightcore", episode_id="ep_stop_1"),
        )
        ep_s2 = enqueue_studio_episode_job(
            self.store,
            "ice",
            self._make_episode_manifest(
                channel_id="ice",
                episode_id="ep_stop_2",
                ref_path="refs/people/ice_walker.png",
                ref_name="ice_walker.png",
            ),
        )
        stop_launches = {"count": 0}

        def _one_ep_worker(run_id, cancel_ev, staged, **_kw):
            stop_launches["count"] += 1
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=staged["worker_id"])
            if c:
                complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "stop_reason": "session_soft_limit"}}

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_one_ep_worker,
            auto_continue=True,
            cooldown_sec=45.0,  # Real interruptible cooldown (NO cooldown_wait_fn!)
        )
        self.assertTrue(
            _wait_until(lambda: fc.get_batch_colab_autorun_status()["supervisor_state"] == "COOLDOWN", timeout_sec=5.0)
        )
        cd_snap = fc.get_batch_colab_autorun_status()
        self.assertGreater(cd_snap["cooldown_remaining_sec"], 0.0)
        self.assertTrue(cd_snap["auto_continue"])

        t_stop = time.monotonic()
        after_stop = fc.stop_batch_colab_autorun(wait_sec=2.0)
        stop_ms = (time.monotonic() - t_stop) * 1000.0
        self.assertLess(stop_ms, 500.0, f"Stop during cooldown must wake quickly; took {stop_ms:.1f}ms")
        self.assertEqual(after_stop["supervisor_state"], "STOPPED_BY_USER")
        self.assertFalse(after_stop["active"])
        self.assertFalse(after_stop["auto_continue"])
        self.assertEqual(stop_launches["count"], 1, "0 further sessions allowed after Stop!")
        # Remaining episode stays QUEUED intact in GCS
        ep_s2_doc, _ = self.gcs.get_json(ep_s2["object_path"])
        self.assertEqual(ep_s2_doc["state"], "QUEUED")

        # (D) Disarm toggle during COOLDOWN -> PAUSED_BACKLOG_REMAINING (0 further launches)
        _reset_films_colab_batch_state()
        enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(channel_id="knightcore", episode_id="ep_disarm_3"),
        )
        disarm_launches = {"count": 0}

        def _disarm_worker(run_id, cancel_ev, staged, **_kw):
            disarm_launches["count"] += 1
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=staged["worker_id"])
            if c:
                complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "stop_reason": "session_soft_limit"}}

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_disarm_worker,
            auto_continue=True,
            cooldown_sec=45.0,
        )
        self.assertTrue(
            _wait_until(lambda: fc.get_batch_colab_autorun_status()["supervisor_state"] == "COOLDOWN", timeout_sec=5.0)
        )
        fc.set_batch_colab_auto_continue(False, queue_kind="episodes")
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=3.0))
        st_disarm = fc.get_batch_colab_autorun_status()
        self.assertEqual(st_disarm["supervisor_state"], "PAUSED_BACKLOG_REMAINING")
        self.assertFalse(st_disarm["auto_continue"])
        self.assertEqual(disarm_launches["count"], 1)

        # (E) Single-session mode (auto_continue=False) stops in PAUSED_BACKLOG_REMAINING when backlog remains
        _reset_films_colab_batch_state()
        enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(channel_id="knightcore", episode_id="ep_single_extra"),
        )
        single_launches = {"count": 0}

        def _single_sess_worker(run_id, cancel_ev, staged, **_kw):
            single_launches["count"] += 1
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=staged["worker_id"])
            if c:
                complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "stop_reason": "session_soft_limit"}}

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_single_sess_worker,
            auto_continue=False,
        )
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=5.0))
        st_single = fc.get_batch_colab_autorun_status()
        self.assertEqual(st_single["supervisor_state"], "PAUSED_BACKLOG_REMAINING")
        self.assertEqual(single_launches["count"], 1)

    # ------------------------------------------------------------------
    # Group 5: 3-Strike Zero-Progress Circuit Breaker (films_colab +
    #          batch_orchestrator) & CLI/Cron Cooldown Validation (EC-08)
    # ------------------------------------------------------------------
    def test_g5_three_strike_circuit_breaker_orchestrator_and_cli_validation(self) -> None:
        enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(
                channel_id="knightcore",
                episode_id="ep_cb_01",
                clips_spec=[{"num_frames": 124}, {"num_frames": 124}],
            ),
        )

        # 1) films_colab.py 3-strike zero-progress circuit breaker
        fail_codes = ["COLAB_SESSION_LIMIT", "COLAB_AUTH_EXPIRED", "COLAB_RUNTIME_OUTAGE"]
        fc_attempts = {"count": 0}

        def _always_zero_progress(run_id, cancel_ev, staged, **_kw):
            idx = fc_attempts["count"]
            fc_attempts["count"] += 1
            code = fail_codes[min(idx, len(fail_codes) - 1)]
            return {
                "ok": False,
                "state": "failed",
                "error_code": code,
                "error": f"Simulated {code} on attempt {idx + 1}",
                "receipt": None,
            }

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_always_zero_progress,
            auto_continue=True,
            cooldown_wait_fn=lambda _s, _ev: None,
        )
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=6.0))
        st_cb = fc.get_batch_colab_autorun_status()
        self.assertEqual(fc_attempts["count"], 3, "MUST stop strictly after 3 consecutive zero-progress attempts!")
        self.assertEqual(st_cb["supervisor_state"], "HALTED_CIRCUIT_OPEN")
        self.assertEqual(st_cb["state"], "failed")
        self.assertTrue(st_cb["circuit_open"])
        self.assertTrue(st_cb["circuit_breaker_open"])
        self.assertFalse(st_cb["auto_continue"])
        self.assertIn(fc.BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE, str(st_cb["circuit_reason"]))
        self.assertEqual(len(st_cb["last_failures"]), 3)
        self.assertEqual([f["error_code"] for f in st_cb["last_failures"]], fail_codes)

        # 2) Progress on Attempt 3 resets streak (2 failures + 1 clip progress + 2 failures + complete -> NO trip!)
        #    Also proves manual restart cleanly clears prior HALTED_CIRCUIT_OPEN!
        mix_attempts = {"count": 0}

        def _mixed_progress_worker(run_id, cancel_ev, staged, **_kw):
            mix_attempts["count"] += 1
            n = mix_attempts["count"]
            wid = staged["worker_id"]
            if n in (1, 2, 4, 5):
                return {"ok": False, "state": "failed", "error_code": "COLAB_SESSION_LIMIT", "error": f"Fail {n}", "receipt": None}
            if n == 3:
                c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid)
                record_job_progress(
                    self.gcs,
                    p,
                    lease_token=c["lease"]["lease_token"],
                    state="RENDERING",
                    stage="rendering",
                    label="Clip 1/2 checkpointed",
                    completed_clips=[1],
                    active_clip_index=1,
                    total_clips=2,
                )
                release_job_for_session_soft_limit(self.gcs, p, lease_token=c["lease"]["lease_token"], completed_clips=[1])
                return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 0, "clips_rendered": 1, "stop_reason": "session_soft_limit"}}
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=wid)
            complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "clips_rendered": 1, "stop_reason": "queue_empty"}}

        fc.launch_conditional_batch_on_colab(
            self.store,
            mode="autorun",
            queue_filter="episodes",
            repo_dir=REPO_ROOT,
            env=self.env,
            worker_fn=_mixed_progress_worker,
            auto_continue=True,
            cooldown_wait_fn=lambda _s, _ev: None,
        )
        self.assertTrue(_wait_until(lambda: not fc.get_batch_colab_autorun_status()["active"], timeout_sec=6.0))
        st_mix = fc.get_batch_colab_autorun_status()
        self.assertEqual(mix_attempts["count"], 6)
        self.assertEqual(st_mix["supervisor_state"], "COMPLETED_EMPTY")
        self.assertFalse(st_mix["circuit_open"])
        self.assertEqual(st_mix["consecutive_zero_progress"], 0)

        # 3) batch_orchestrator.py Auto-Continue 3-strike circuit breaker + clean multi-session drain
        enqueue_studio_episode_job(
            self.store,
            "knightcore",
            self._make_episode_manifest(channel_id="knightcore", episode_id="ep_orch_cb_1"),
        )
        orch_cfg = {
            "colab": {"max_concurrent_sessions": 1, "keepalive_interval_sec": 20},
            "batch": {
                "cron_lock_path": str(self.tmp_path / "locks" / "orch_cb.lock"),
                "cron_log_dir": str(self.tmp_path / "logs" / "orch_cb"),
                "cron_headless": True,
            },
        }
        orch_sleeps: list[float] = []
        orch_calls = {"n": 0}

        def _orch_zero_worker(run_id, cancel_ev, staged, **_kw):
            orch_calls["n"] += 1
            return {
                "ok": False,
                "state": "failed",
                "error_code": "COLAB_SESSION_LIMIT",
                "error": f"Quota exhausted #{orch_calls['n']}",
                "receipt": None,
            }

        cb_res = run_batch_orchestrator_tick(
            queue_filter="episodes",
            config=orch_cfg,
            env=self.env,
            repo_dir=REPO_ROOT,
            store=self.store,
            compile_sweep_fn=lambda *_a, **_k: {"ok": True, "compiled_count": 0, "failed_count": 0, "fatal_gemini_error": None},
            batch_worker_fn=_orch_zero_worker,
            auto_continue=True,
            cooldown_sec=40.0,
            sleep_fn=lambda s: orch_sleeps.append(s),
        )
        self.assertFalse(cb_res["ok"])
        self.assertEqual(cb_res["status"], "HALTED_CIRCUIT_OPEN")
        self.assertEqual(cb_res["error_code"], ORCH_CIRCUIT_OPEN_CODE)
        self.assertTrue(cb_res["circuit_open"])
        self.assertEqual(cb_res["exit_code"], 1)
        self.assertEqual(cb_res["colab_sessions_launched"], 3)
        self.assertEqual(orch_calls["n"], 3)
        self.assertEqual(len(cb_res["last_failures"]), 3)
        self.assertEqual(orch_sleeps, [40.0, 40.0])

        # Clean multi-session orchestrator drain with Auto-Continue -> COMPLETED_EMPTY
        enqueue_studio_episode_job(
            self.store,
            "ice",
            self._make_episode_manifest(
                channel_id="ice",
                episode_id="ep_orch_drain_2",
                ref_path="refs/people/ice_walker.png",
                ref_name="ice_walker.png",
            ),
        )
        drain_sleeps: list[float] = []

        def _orch_one_per_session(run_id, cancel_ev, staged, **_kw):
            c, p = claim_next_fifo_job(self.gcs, "episodes", worker_id=staged["worker_id"])
            if c:
                complete_batch_job(self.gcs, p, lease_token=c["lease"]["lease_token"], outputs={})
            return {"ok": True, "state": "completed", "receipt": {"jobs_completed": 1, "stop_reason": "session_soft_limit"}}

        ok_res = run_batch_orchestrator_tick(
            queue_filter="episodes",
            config=orch_cfg,
            env=self.env,
            repo_dir=REPO_ROOT,
            store=self.store,
            compile_sweep_fn=lambda *_a, **_k: {"ok": True, "compiled_count": 0, "failed_count": 0, "fatal_gemini_error": None},
            batch_worker_fn=_orch_one_per_session,
            auto_continue=True,
            cooldown_sec=35.0,
            sleep_fn=lambda s: drain_sleeps.append(s),
        )
        self.assertTrue(ok_res["ok"])
        self.assertEqual(ok_res["status"], "COMPLETED")
        self.assertEqual(ok_res["supervisor_state"], "COMPLETED_EMPTY")
        self.assertEqual(ok_res["exit_code"], 0)
        self.assertFalse(ok_res["circuit_open"])
        self.assertEqual(ok_res["colab_sessions_launched"], 2)
        self.assertEqual(drain_sleeps, [35.0])

        # 4) Cooldown & CLI validation (< 30 or > 60 rejected!)
        with self.assertRaises(FilmsValidationError) as low_cd:
            fc.resolve_autocontinue_cooldown_sec(15.0)
        self.assertEqual(low_cd.exception.code, "INVALID_COOLDOWN_SEC")
        with self.assertRaises(FilmsValidationError) as high_cd:
            fc.resolve_autocontinue_cooldown_sec(90.0)
        self.assertEqual(high_cd.exception.code, "INVALID_COOLDOWN_SEC")
        self.assertEqual(fc.resolve_autocontinue_cooldown_sec(45.0), 45.0)

        with self.assertRaises(SystemExit) as cli_low:
            run_batch_cli(["run", "--auto-continue", "--cooldown-sec", "15"], env=self.env)
        self.assertEqual(cli_low.exception.code, 2)

        with self.assertRaises(SystemExit) as cron_high:
            batch_cron_orchestrator.main(["run", "--auto-continue", "--cooldown-sec", "90"])
        self.assertEqual(cron_high.exception.code, 2)

        parsed_cli = build_batch_cli_parser().parse_args(["run", "--auto-continue", "--cooldown-sec", "45"])
        self.assertTrue(parsed_cli.auto_continue)
        self.assertEqual(parsed_cli.cooldown_sec, 45.0)

        parsed_cron = batch_cron_orchestrator.build_cron_parser().parse_args(
            ["run", "--auto-continue", "--cooldown-sec", "50", "--json"]
        )
        self.assertTrue(parsed_cron.auto_continue)
        self.assertEqual(parsed_cron.cooldown_sec, 50.0)

    # ------------------------------------------------------------------
    # Group 6: MiniMax_H3_Episode_Batch.ipynb Structural, Cell 1 Wire
    #          Parity, Mid-Episode Soft-Limit Handoff, Cross-Channel
    #          Isolation & Immediate runtime.unassign() (§10 #11, EC-05/06/12)
    # ------------------------------------------------------------------
    def test_g6_notebook_structural_cell1_wire_parity_and_cell5_cross_channel_execution(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "MiniMax_H3_Episode_Batch.ipynb"
        nb = json.loads(nb_path.read_text(encoding="utf-8"))

        # (A) Structural hygiene invariants
        self.assertEqual(len(nb["cells"]), 6)
        self.assertEqual(nb["cells"][0]["cell_type"], "markdown")
        fc._assert_notebook_has_no_hardcoded_secrets(nb, nb_path.name)
        for idx in range(1, 6):
            cell = nb["cells"][idx]
            self.assertEqual(cell["cell_type"], "code")
            self.assertEqual(cell.get("outputs", []), [])
            self.assertIsNone(cell.get("execution_count"))
            ast.parse("".join(cell["source"]), filename=f"{nb_path.name}:cell_{idx}")

        # (B) Execute Cell 1 inline queue engine against live HTTP GCS server
        cell1_src = "".join(nb["cells"][1]["source"])
        core_src = cell1_src.split("GCS_CLIENT = HeadlessGCSColabClient")[0]
        filtered_c1 = [
            ln
            for ln in core_src.splitlines()
            if not ln.startswith(("import psutil", "import torch", "import numpy", "from PIL "))
        ]
        ns: dict = {"__name__": "__colab_cell1_part5__"}
        exec("\n".join(filtered_c1), ns)
        ns["GCS_API_BASE"] = f"http://127.0.0.1:{self.port}/storage/v1"
        ns["GCS_UPLOAD_API_BASE"] = f"http://127.0.0.1:{self.port}/upload/storage/v1"
        ns["SESSION_SOFT_LIMIT_SEC"] = 36000

        enq_dlg = enqueue_studio_episode_job(
            self.store,
            "red-blue-surrealism",
            self._make_episode_manifest(
                channel_id="red-blue-surrealism",
                episode_id="ep_nb_wire_01",
                title="Cobalt Wire Test",
                ref_path="refs/people/surreal_speaker.png",
                ref_name="surreal_speaker.png",
                clips_spec=[
                    {"num_frames": 124},
                    {"num_frames": 124},
                    {"num_frames": 124},
                    {"num_frames": 124},
                ],
            ),
        )
        old_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "fs044-part5-test-token"
        try:
            nb_gcs = ns["HeadlessGCSColabClient"](self.bucket, "986841091516")

            # Verify 4 consecutive soft-limit handoffs NEVER exhaust max_attempts=3 and preserve all 25 bj_* keys!
            orig_queued_at = enq_dlg["job"]["queued_at"]
            for sess_k in range(1, 5):
                claimed = ns["claim_next_fifo_job"](
                    nb_gcs, "episodes", worker_id=f"colab_soft_{sess_k}", lease_ttl_sec=900
                )
                self.assertIsNotNone(claimed)
                c_doc, c_path = claimed
                self.assertEqual(c_doc["attempts"]["attempt_count"], 1, f"Session {sess_k} must stay attempt 1!")
                self.assertEqual(c_doc["queued_at"], orig_queued_at)
                tok = c_doc["lease"]["lease_token"]

                ns["update_job_progress_fenced"](
                    nb_gcs,
                    c_path,
                    lease_token=tok,
                    state="RENDERING",
                    stage="rendering",
                    label=f"RENDERING clip {sess_k}/4",
                    completed_clips=list(range(1, sess_k + 1)),
                    active_clip_index=sess_k,
                    total_clips=4,
                )
                head_meta = self.gcs.head_object(c_path)["metadata"]
                self.assertEqual(head_meta["bj_clips"], "4")
                self.assertEqual(head_meta["bj_dur_sec"], "20.00")
                self.assertEqual(head_meta["bj_dlg_lock"], "0")
                self.assertEqual(head_meta["bj_title"], "Cobalt Wire Test")
                self.assertEqual(head_meta["bj_done_clips"], str(sess_k))
                self.assertEqual(head_meta["bj_act_clip"], str(sess_k))

                if sess_k < 4:
                    handed = ns["release_job_for_session_soft_limit_fenced"](
                        nb_gcs,
                        c_path,
                        lease_token=tok,
                        completed_clips=list(range(1, sess_k + 1)),
                        clip_current=sess_k,
                        clip_total=4,
                    )
                    self.assertEqual(handed["state"], "QUEUED")
                    self.assertEqual(handed["attempts"]["attempt_count"], 0)
                    self.assertEqual(handed["queued_at"], orig_queued_at)
                    self.assertEqual(handed["completed_clips"], list(range(1, sess_k + 1)))
                    self.assertEqual(handed["attempts"]["history"][-1]["outcome"], "SESSION_SOFT_LIMIT_HANDOFF")
                else:
                    ns["mark_job_completed_fenced"](nb_gcs, c_path, lease_token=tok, outputs={"ok": True})

            # Verify emit_batch_receipt_and_unassign includes jobs_handed_off & session_soft_limit_sec and calls unassign()
            unassign_calls = {"count": 0}
            fake_google = types.ModuleType("google")
            fake_colab = types.ModuleType("google.colab")
            fake_runtime = types.ModuleType("google.colab.runtime")
            fake_runtime.unassign = lambda: unassign_calls.__setitem__("count", unassign_calls["count"] + 1)
            fake_colab.runtime = fake_runtime
            fake_google.colab = fake_colab

            orig_modules = {k: sys.modules.get(k) for k in ("google", "google.colab", "google.colab.runtime")}
            orig_sleep = ns["time"].sleep
            captured_out = io.StringIO()
            old_stdout = sys.stdout
            try:
                sys.modules["google"] = fake_google
                sys.modules["google.colab"] = fake_colab
                sys.modules["google.colab.runtime"] = fake_runtime
                ns["time"].sleep = lambda _s: None
                sys.stdout = captured_out
                ns["emit_batch_receipt_and_unassign"](
                    stop_reason="session_soft_limit",
                    jobs_completed=1,
                    jobs_failed=0,
                    jobs_requeued=0,
                    jobs_handed_off=1,
                    clips_rendered=4,
                    completed_ids=[enq_dlg["batch_job_id"]],
                    failed_ids=[],
                )
            finally:
                sys.stdout = old_stdout
                ns["time"].sleep = orig_sleep
                for k, v in orig_modules.items():
                    if v is None:
                        sys.modules.pop(k, None)
                    else:
                        sys.modules[k] = v

            self.assertEqual(unassign_calls["count"], 1, "runtime.unassign() MUST be called immediately!")
            parsed_receipt = fc.parse_batch_receipt_from_output(captured_out.getvalue())
            self.assertIsNotNone(parsed_receipt)
            self.assertEqual(parsed_receipt["stop_reason"], "session_soft_limit")
            self.assertEqual(parsed_receipt["jobs_handed_off"], 1)
            self.assertEqual(parsed_receipt["session_soft_limit_sec"], 36000)
            self.assertTrue(parsed_receipt["unassign_invoked"])

            # (C) Cell 5 AST & live multi-channel isolation + failure isolation + mid-run pickup + soft-limit loop test
            cell5_src = "".join(nb["cells"][5]["source"])
            loop_split_idx = cell5_src.index("ACTIVE_VRAM_GB = require_probed_vram_gb()")
            cell5_defs_src = cell5_src[:loop_split_idx]
            loop_tail_src = cell5_src[loop_split_idx:]
            self.assertIn("def _check_mid_episode_soft_limit(", loop_tail_src)
            self.assertIn("except SessionSoftLimitReached as soft_exc:", loop_tail_src)
            self.assertLess(
                loop_tail_src.index("except SessionSoftLimitReached as soft_exc:"),
                loop_tail_src.index("except Exception as exc:"),
                "SessionSoftLimitReached must be caught before generic Exception!",
            )
            self.assertIn("if soft_limit_triggered:\n        break", loop_tail_src)
            self.assertIn("jobs_handed_off=jobs_handed_off,", loop_tail_src)
            # Both standalone and relay-chain clip paths must invoke _check_mid_episode_soft_limit
            self.assertGreaterEqual(loop_tail_src.count("_check_mid_episode_soft_limit(c_idx)"), 2)

            # Enqueue 3 valid episodes (pure native FS-050 §3.4) + 1 bad structural ep (missing manifest)
            # + 1 retired legacy dialogue_track ep verifying RETIRED_VOICE_MODE permanent failure isolation!
            ep_c1 = enqueue_studio_episode_job(
                self.store,
                "red-blue-surrealism",
                self._make_episode_manifest(
                    channel_id="red-blue-surrealism",
                    episode_id="ep_c5_rbs",
                    aspect="9:16",
                    profile="base_20step",
                    ref_path="refs/people/surreal_speaker.png",
                    ref_name="surreal_speaker.png",
                    clips_spec=[{"num_frames": 124}],
                ),
            )
            ep_bad = enqueue_studio_episode_job(
                self.store,
                "ice",
                self._make_episode_manifest(
                    channel_id="ice",
                    episode_id="ep_c5_structural_fail",
                    ref_path="refs/people/ice_walker.png",
                    ref_name="ice_walker.png",
                ),
            )
            # Delete ep_bad's manifest so Cell 5 triggers StructuralJobError("MISSING_EPISODE_MANIFEST") mid-loop (EC-05)!
            self.gcs.delete_object(ep_bad["manifest_object_path"])

            # Enqueue pure-native ep_retired, then mutate its GCS episode.json to a legacy retired
            # dialogue_track + voice_swap manifest so Cell 5 runtime guard proves RETIRED_VOICE_MODE isolation!
            ep_retired = enqueue_studio_episode_job(
                self.store,
                "red-blue-surrealism",
                self._make_episode_manifest(
                    channel_id="red-blue-surrealism",
                    episode_id="ep_c5_retired_voice",
                    aspect="9:16",
                    profile="base_20step",
                    ref_path="refs/people/surreal_speaker.png",
                    ref_name="surreal_speaker.png",
                    clips_spec=[{"num_frames": 124}],
                ),
            )
            retired_ep_doc, _ = self.gcs.get_json(ep_retired["manifest_object_path"])
            retired_ep_doc["voice_mode"] = "voice_swap"
            retired_ep_doc["clips"][0]["dialogue_track"] = self._make_locked_dialogue_track()
            self.gcs.put_json(ep_retired["manifest_object_path"], retired_ep_doc)

            ep_c3 = enqueue_studio_episode_job(
                self.store,
                "knightcore",
                self._make_episode_manifest(
                    channel_id="knightcore",
                    episode_id="ep_c5_kc_16x9",
                    aspect="16:9",
                    profile="realism_30step",
                    ref_path="refs/people/sir_aldric.png",
                    ref_name="sir_aldric.png",
                    clips_spec=[{"num_frames": 124}],
                ),
            )

            rendered_contexts: list[dict] = []
            published_outputs: list[dict] = []
            emitted_receipts: list[dict] = []
            midrun_added = {"done": False}
            work_root = self.tmp_path / "colab_work"
            comfy_dir = self.tmp_path / "comfy"
            work_root.mkdir(parents=True, exist_ok=True)
            (comfy_dir / "input").mkdir(parents=True, exist_ok=True)
            (work_root / "g.wav").write_bytes(
                _make_pcm_wav_bytes(duration_sec=5.0, sample_rate=32000, channels=1, freq_hz=280.0)
            )
            (work_root / "m.wav").write_bytes(self.wav_1_8s)

            loop_ns = dict(ns)
            exec(cell5_defs_src, loop_ns)
            loop_ns.update(
                {
                    "GCS_CLIENT": nb_gcs,
                    "ACTIVE_BUCKET": self.bucket,
                    "ACTIVE_WORKER_ID": "colab_c5_live_01",
                    "COMFY_DIR": str(comfy_dir),
                    "COMFY_URL": "http://127.0.0.1:8188",
                    "LOCAL_WORK_ROOT": work_root,
                    "LEASE_TTL_SEC": 900,
                    "HEARTBEAT_INTERVAL_SEC": 60,
                    "SESSION_SOFT_LIMIT_SEC": 36000,
                    "NVME_MIN_FREE_GB": 0.01,
                    "SESSION_START_MONOTONIC": time.monotonic(),
                    "MAX_VOICE_REFS_PER_CLIP": 3,
                    "MAX_MIXED_REFS_PER_CLIP": 9,
                    "MAX_TOTAL_VOICE_DURATION_SEC": 30.0,
                    "DIALOGUE_MASTER_SAMPLE_RATE": 48000,
                    "RELAY_AUDIO_SAMPLE_RATE": 24000,
                    "REALISM_LORA_STRENGTH": 0.7,
                    "require_probed_vram_gb": lambda: 40.0,
                    "ensure_nvme_free_space": lambda _gb: (True, 100.0),
                    "extract_clip_ref_guides": lambda *_a, **_kw: [],
                    "partition_episode_render_segments": lambda clips, **_kw: [
                        {
                            "kind": "single",
                            "clips": [c],
                            "clip_indices": [int(c["clip_index"])],
                            "start_clip_index": int(c["clip_index"]),
                            "end_clip_index": int(c["clip_index"]),
                            "checkpoint_filename": f"clip_{int(c['clip_index']):02d}.mp4",
                        }
                        for c in clips
                    ],
                    "check_host_ram_preflight": lambda *a, **kw: None,
                    "is_dialogue_track_locked": lambda dt: isinstance(dt, dict) and dt.get("mode") == "voice_studio_locked",
                    "load_relay_meta": lambda **kw: {"clips": {}},
                    "format_clip_index_token": lambda idx: f"{int(idx):02d}",
                    "resolve_clip_dialogue_spec": lambda clip, **kw: (
                        {
                            "guide_gcs_path": clip["dialogue_track"]["assembled_guide_32k_gcs_path"],
                            "master_gcs_path": clip["dialogue_track"]["assembled_master_48k_gcs_path"],
                            "expected_guide_samples": 1000,
                            "expected_master_samples": 1500,
                            "target_audio_tokens": 200,
                            "target_frame_count": 124,
                            "dialogue_track_hash": "hash123",
                            "guide_frame_idx": 0,
                        }
                        if isinstance(clip.get("dialogue_track"), dict)
                        and clip["dialogue_track"].get("mode") == "voice_studio_locked"
                        else None
                    ),
                    "stage_reference_image_for_comfy": lambda src, dst, **kw: (
                        Path(dst).write_bytes(Path(src).read_bytes()),
                        {"cropped": False},
                    )[1],
                    "download_dialogue_wav_pair_hash_scoped": lambda *a, **kw: (
                        str(work_root / "g.wav"),
                        str(work_root / "m.wav"),
                    ),
                    "verify_dialogue_wav_pair": lambda *a, **kw: {"ok": True},
                    "build_clip_prompt": lambda clip, **kw: str(clip.get("prompt") or ""),
                    "should_reuse_standalone_clip_checkpoint": lambda *a, **kw: (False, "render"),
                    "encode_master_wav_to_relay_flac": lambda src, dst, **kw: (
                        Path(dst).parent.mkdir(parents=True, exist_ok=True),
                        Path(dst).write_bytes(b"fLaCmock"),
                    ),
                    "relay_checkpoint_paths": lambda c_idx, **kw: {"audio": f"relay/c_{c_idx}.flac"},
                    "remux_standalone_clip_with_master_audio": lambda prod, m_wav, out, **kw: Path(out).write_bytes(b"mp4-48k-master"),
                    "execute_post_render_precision_override_audio": lambda **kw: (
                        Path(kw["target_audio_path"]).parent.mkdir(parents=True, exist_ok=True),
                        Path(kw["target_audio_path"]).write_bytes(b"fLaCmock-po"),
                        {"final_audio_path": str(kw["target_audio_path"]), "mode": "precision_override"},
                    )[2],
                    "mux_standalone_clip_with_audio_lossless_video": lambda prod, audio_p, out, **kw: Path(out).write_bytes(b"mp4-48k-master"),
                    "resample_standalone_clip_audio_to_48k": lambda prod, out: Path(out).write_bytes(b"mp4-48k"),
                    "is_valid_rendered_clip": lambda p: Path(p).is_file(),
                    "record_clip_relay_meta": lambda *a, **kw: None,
                    "save_relay_meta": lambda *a, **kw: None,
                    "stitch_episode_with_music_bed": lambda work_dir, ep_doc, **kw: {
                        "master_path": str(Path(work_dir) / "master.mp4"),
                        "watermark_applied": True,
                    },
                }
            )

            def _fake_build_graph(**kw):
                rendered_contexts.append(
                    {
                        "width": kw["width"],
                        "height": kw["height"],
                        "use_turbo": kw["use_turbo"],
                        "use_realism_lora": kw["use_realism_lora"],
                        "dialogue_locked": bool(kw["clip"].get("dialogue_locked")),
                        "output_prefix": kw["output_prefix"],
                    }
                )
                return {"graph": True}, {"video": "n_vid"}

            def _fake_submit_comfy(graph, hb, save_node_id=""):
                out_f = work_root / f"comfy_out_{len(rendered_contexts)}.mp4"
                out_f.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"M" * 256)
                # Dynamically add Episode 4 mid-run during Episode 1 render (EC-02)!
                if not midrun_added["done"]:
                    midrun_added["done"] = True
                    enqueue_studio_episode_job(
                        self.store,
                        "ice",
                        self._make_episode_manifest(
                            channel_id="ice",
                            episode_id="ep_c5_midrun_ice",
                            aspect="9:16",
                            profile="turbo_8step",
                            ref_path="refs/people/ice_walker.png",
                            ref_name="ice_walker.png",
                            clips_spec=[{"num_frames": 124}],
                        ),
                    )
                return str(out_f)

            def _fake_package_web(_gcs, **kw):
                published_outputs.append(
                    {
                        "channel_id": kw["channel_id"],
                        "video_id": kw["video_id"],
                        "aspect_ratio": kw["aspect_ratio"],
                        "render_profile": kw["render_profile"],
                    }
                )
                return {
                    "web_gcs_uri": f"gs://{self.bucket}/{kw['gcs_output_prefix']}/web_{kw['video_id']}.mp4",
                    "catalog_generation": "42",
                }

            loop_ns["build_episode_relay_clip_graph"] = _fake_build_graph
            loop_ns["submit_comfyui_clip_fenced"] = _fake_submit_comfy
            loop_ns["package_and_publish_web_delivery"] = _fake_package_web
            loop_ns["emit_batch_receipt_and_unassign"] = lambda **kw: emitted_receipts.append(dict(kw))

            exec(loop_tail_src, loop_ns)

            # Verify: 3 valid pure-native episodes across 3 channels completed (including mid-run ep_c5_midrun_ice!),
            # 2 structural bad episodes (missing manifest + retired locked dialogue_track -> RETIRED_VOICE_MODE)
            # isolated as FAILED without aborting backlog, immediate queue_empty exit!
            self.assertEqual(len(emitted_receipts), 1)
            rec = emitted_receipts[0]
            self.assertEqual(rec["stop_reason"], "queue_empty")
            self.assertEqual(rec["jobs_completed"], 3)
            self.assertEqual(rec["jobs_failed"], 2)
            self.assertEqual(rec["jobs_handed_off"], 0)
            self.assertEqual(rec["failed_ids"], [ep_bad["batch_job_id"], ep_retired["batch_job_id"]])
            retired_doc, _ = self.gcs.get_json(ep_retired["object_path"])
            self.assertEqual(retired_doc["state"], "FAILED")
            self.assertEqual(retired_doc["last_error"]["code"], "RETIRED_VOICE_MODE")
            self.assertEqual(
                [p["channel_id"] for p in published_outputs],
                ["red-blue-surrealism", "knightcore", "ice"],
            )
            self.assertEqual(
                [p["video_id"] for p in published_outputs],
                ["ep_c5_rbs", "ep_c5_kc_16x9", "ep_c5_midrun_ice"],
            )
            # Cross-channel isolation verified across all 3 rendered episodes:
            self.assertEqual(rendered_contexts[0]["width"], 768)
            self.assertEqual(rendered_contexts[0]["height"], 1344)
            self.assertFalse(rendered_contexts[0]["dialogue_locked"])
            self.assertFalse(rendered_contexts[0]["use_realism_lora"])

            self.assertEqual(rendered_contexts[1]["width"], 1344)
            self.assertEqual(rendered_contexts[1]["height"], 768)
            self.assertFalse(rendered_contexts[1]["dialogue_locked"])
            self.assertTrue(rendered_contexts[1]["use_realism_lora"])

            self.assertEqual(rendered_contexts[2]["width"], 768)
            self.assertEqual(rendered_contexts[2]["height"], 1344)
            self.assertTrue(rendered_contexts[2]["use_turbo"])
            self.assertFalse(rendered_contexts[2]["dialogue_locked"])

            # Verify Cell 5 mid-episode soft-limit handoff breaks cleanly after Clip 1/2!
            ep_soft = enqueue_studio_episode_job(
                self.store,
                "knightcore",
                self._make_episode_manifest(
                    channel_id="knightcore",
                    episode_id="ep_c5_soft_mid",
                    clips_spec=[{"num_frames": 124}, {"num_frames": 124}],
                ),
            )
            soft_receipts: list[dict] = []
            soft_ns = dict(loop_ns)
            soft_ns["SESSION_SOFT_LIMIT_SEC"] = 100
            soft_ns["SESSION_START_MONOTONIC"] = time.monotonic()
            soft_ns["emit_batch_receipt_and_unassign"] = lambda **kw: soft_receipts.append(dict(kw))

            def _expire_after_clip_1(graph, hb, save_node_id=""):
                out_f = work_root / "comfy_soft_c1.mp4"
                out_f.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"S" * 256)
                # Advance clock past soft limit right after Clip 1 finishes -> Clip 2 triggers clean handoff!
                soft_ns["SESSION_START_MONOTONIC"] = time.monotonic() - 200.0
                return str(out_f)

            soft_ns["submit_comfyui_clip_fenced"] = _expire_after_clip_1
            exec(loop_tail_src, soft_ns)

            self.assertEqual(len(soft_receipts), 1)
            self.assertEqual(soft_receipts[0]["stop_reason"], "session_soft_limit")
            self.assertEqual(soft_receipts[0]["jobs_handed_off"], 1)
            self.assertEqual(soft_receipts[0]["jobs_completed"], 0)
            self.assertEqual(soft_receipts[0]["jobs_failed"], 0)
            soft_doc, _ = self.gcs.get_json(ep_soft["object_path"])
            self.assertEqual(soft_doc["state"], "QUEUED")
            self.assertEqual(soft_doc["completed_clips"], [1])
            self.assertEqual(soft_doc["attempts"]["attempt_count"], 0)
            # Clean up ep_soft before testing chained relay segment soft-limit handoff
            cancel_batch_job(self.gcs, ep_soft["batch_job_id"])

            # Verify Cell 5 mid-episode soft-limit handoff inside a relay-chain segment (pos=1 after pos=0 checkpointed!)
            ep_chain_soft = enqueue_studio_episode_job(
                self.store,
                "knightcore",
                self._make_episode_manifest(
                    channel_id="knightcore",
                    episode_id="ep_c5_chain_soft",
                    clips_spec=[
                        {"num_frames": 124, "chained": False},
                        {"num_frames": 124, "chained": True, "extension_frames": 102},
                    ],
                ),
            )
            chain_receipts: list[dict] = []
            chain_ns = dict(loop_ns)
            chain_ns["SESSION_SOFT_LIMIT_SEC"] = 100
            chain_ns["SESSION_START_MONOTONIC"] = time.monotonic()
            chain_ns["emit_batch_receipt_and_unassign"] = lambda **kw: chain_receipts.append(dict(kw))
            chain_ns["partition_episode_render_segments"] = lambda clips, **_kw: [
                {
                    "kind": "chain",
                    "clips": list(clips),
                    "clip_indices": [int(c["clip_index"]) for c in clips],
                    "start_clip_index": int(clips[0]["clip_index"]),
                    "end_clip_index": int(clips[-1]["clip_index"]),
                    "checkpoint_filename": "seg_01_02.mp4",
                }
            ]
            # Stub relay plan: clip 1 (pos=0) already verified checkpoint; pos=1 (clip 2) about to run when soft limit trips!
            def _plan_and_expire(seg, **kw):
                chain_ns["SESSION_START_MONOTONIC"] = time.monotonic() - 200.0
                return {
                    "action": "render_relay",
                    "reason": "resume_pos_1",
                    "resume_pos": 1,
                    "audio_sample_rate": 24000,
                    "expected_total_frames": 226,
                    "verified_parts": [{"clip_index": 1}],
                    "plan_clips": [
                        {
                            "clip_index": 1,
                            "clip": seg["clips"][0],
                            "relay_role": "chain_root",
                            "num_frames": 124,
                            "continuation": None,
                            "local_paths": {},
                        },
                        {
                            "clip_index": 2,
                            "clip": seg["clips"][1],
                            "relay_role": "chain_terminal",
                            "num_frames": 102,
                            "continuation": seg["clips"][1].get("continuation"),
                            "local_paths": {},
                        },
                    ],
                }

            chain_ns["resolve_relay_chain_execution_plan"] = _plan_and_expire
            exec(loop_tail_src, chain_ns)

            self.assertEqual(len(chain_receipts), 1)
            self.assertEqual(chain_receipts[0]["stop_reason"], "session_soft_limit")
            self.assertEqual(chain_receipts[0]["jobs_handed_off"], 1)
            chain_doc, _ = self.gcs.get_json(ep_chain_soft["object_path"])
            self.assertEqual(chain_doc["state"], "QUEUED")
            self.assertEqual(chain_doc["completed_clips"], [1])
            self.assertEqual(chain_doc["attempts"]["attempt_count"], 0)
        finally:
            if old_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = old_tok


if __name__ == "__main__":
    unittest.main()
