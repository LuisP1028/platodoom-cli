"""
Comprehensive Part 6 Verification Suite for FS-044 (Domain 6):
  1. Static `node --check` on embedded Studio `<script>` + FS-034 banned-symbol audit +
     FS-044 Batch Backlog & Clip Card Declutter markup checks.
  2. Live loopback `FilmsLocalServer` + real linearizable HTTP fake GCS server + real FFmpeg
     verification:
       - `workspace=batch` / `workspace=backlog` deep-link routing (`/launch`, `build_launch_url`)
       - `POST /api/channels/<cid>/batch/enqueue` & `POST /api/batch/enqueue`:
           * automatic FFmpeg assembly of dirty `voice_studio_locked` dialogue tracks
           * fail-fast 400 (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `MISSING_ASSET`) with 0 GCS writes
           * idempotent duplicate protection (`already_queued=True`, 0 GCS writes) & `on_duplicate="raise"` (409)
           * published episode history enqueue by `episode_id` (404 on missing)
       - `GET /api/batch/queue` & `GET /api/batch/status`:
           * single-scan listing, `status` & `channel_id` filters, 400 on invalid status
           * unfiltered global `counts`, distinct `channels`, true global `queue_position`
           * playable `/api/files/<id>/media` HTTP 206 output URL enrichment on `COMPLETED` jobs
           * live GCS overlay via `get_batch_colab_autorun_status(gcs=gcs)` (`remote_active_job`)
           * graceful transient `GCSStorageError` (HTTP 503) degradation preserving live supervisor state
       - `POST /api/batch/jobs/<id>/cancel` & `/retry` (with live GCS asset re-validation via `channel_store`)
       - `POST /api/batch/launch` (`auto_continue`, empty-queue refusal, rapid duplicate idempotency)
       - `POST /api/batch/auto-continue` (live disarm waking `COOLDOWN` in `< 500 ms`)
       - `POST /api/batch/stop` & `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` circuit breaker surfacing
  3. Live Headless Chromium Playwright E2E against real `FilmsLocalServer`:
       - Zero browser console errors, zero uncaught page errors, zero horizontal overflow
       - Episode Studio Clip Card Voice & Dialogue UI Declutter (`EC-15` complete hiding when locked,
         `EC-16` collapsed "Legacy Timbre Reference (Advanced)" disclosure when unlocked,
         zero redundant locked-state chips, preserved character Voice dropdown / Assemble & Preview /
         Visual Timeline Fit Bar / 1-Click Resize Clip to Fit)
       - Cross-channel authoring + Publish & Add to Batch Queue across 2 channels + duplicate feedback +
         published episode history Add to Batch Queue + immediate global `#wsBatchBacklogBadge` updates
       - Unified Batch Backlog view: Summary Bar, 200-item / 22-channel pagination, Status/Channel
         filters, Cancel/Retry, Completed playable `<video>` preview + GCS link, empty-queue refusal,
         Auto-Continue + multi-session handoff + Stop Runner disarm, Circuit Breaker diagnostic banner,
         Studio restart mid-drain (`EC-13`), and transient GCS warning banner.

Self-contained (zero `from tests.*` imports).
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import http.cookiejar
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
import unittest
import urllib.error
import urllib.parse
import urllib.request
import wave
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom import batch_queue as bq
from platodoom import films_colab as fc
from platodoom.films import (
    FilmsLocalServer,
    _render_studio_html,
)
from platodoom.gcs_storage import FilmsGCSStore

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None


TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
TINY_MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom\x00\x00\x00\x08free"


def _make_sine_wav_bytes(
    *,
    duration_sec: float,
    sample_rate: int = 48000,
    channels: int = 1,
    freq_hz: float = 220.0,
    amplitude: float = 0.28,
) -> bytes:
    num_frames = max(1, int(round(duration_sec * sample_rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        step = 2.0 * math.pi * freq_hz / float(sample_rate)
        amp_i16 = int(32767 * amplitude)
        chunk = bytearray()
        for i in range(num_frames):
            val = int(amp_i16 * math.sin(step * i))
            packed = struct.pack("<h", max(-32768, min(32767, val)))
            chunk.extend(packed if channels == 1 else packed * channels)
        wf.writeframes(bytes(chunk))
    return buf.getvalue()


def _reset_batch_supervisor_state() -> None:
    fc.stop_batch_colab_autorun(wait_sec=1.5)
    with fc._BATCH_AUTORUN_LOCK:
        for qk in ("episodes", "swap"):
            fc._BATCH_AUTORUN_STATE["workers"][qk] = fc._new_batch_worker_slot(qk)
        fc._BATCH_AUTORUN_STATE["active"] = False
        fc._BATCH_AUTORUN_STATE["state"] = "idle"
        fc._BATCH_AUTORUN_STATE["supervisor_state"] = "IDLE"
        fc._BATCH_AUTORUN_STATE["auto_continue"] = False
        fc._BATCH_AUTORUN_STATE["noop"] = False
        fc._BATCH_AUTORUN_STATE["message"] = ""
        fc._BATCH_AUTORUN_STATE["circuit_open"] = False
        fc._BATCH_AUTORUN_STATE["circuit_breaker_open"] = False
        fc._BATCH_AUTORUN_STATE["circuit_reason"] = None
        fc._BATCH_AUTORUN_STATE["last_failures"] = []
        fc._BATCH_AUTORUN_STATE["last_failure_causes"] = []
        fc._recompute_aggregate_batch_state_locked()
    with bq._JOB_CACHE_LOCK:
        bq._JOB_DOC_CACHE.clear()


# ---------------------------------------------------------------------------
# Self-Contained Linearizable HTTP Fake GCS Server (CAS + Range 206 + Fault Injection)
# ---------------------------------------------------------------------------
class _FS044GCSState:
    def __init__(self, bucket: str = "platodoom-films-fs044-p6") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.resumable: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []
        self.fail_list_status_code: Optional[int] = None
        self.fail_list_remaining: int = 0

    def seed(
        self,
        name: str,
        raw: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Mapping[str, str]] = None,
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
                "size": str(len(raw)),
                "contentType": content_type,
                "timeCreated": now,
                "updated": now,
                "metadata": {str(k): str(v) for k, v in (metadata or {}).items()},
                "_bytes": bytes(raw),
            }
            return gen

    def seed_json(self, name: str, obj: Any, metadata: Optional[Mapping[str, str]] = None) -> str:
        return self.seed(
            name,
            json.dumps(obj, indent=2).encode("utf-8"),
            content_type="application/json",
            metadata=metadata,
        )

    def delete(self, name: str) -> bool:
        with self.lock:
            return self.objects.pop(name, None) is not None

    def get_bytes(self, name: str) -> Optional[bytes]:
        with self.lock:
            rec = self.objects.get(name)
            return bytes(rec["_bytes"]) if rec is not None else None

    def get_json(self, name: str) -> Any:
        raw = self.get_bytes(name)
        return json.loads(raw.decode("utf-8")) if raw is not None else None

    def count_ops(self, op_type: str, prefix: str = "") -> int:
        with self.lock:
            return sum(1 for op, nm, _ in self.op_log if op == op_type and nm.startswith(prefix))

    def inject_list_failure(self, status_code: int = 503, count: int = 1) -> None:
        with self.lock:
            self.fail_list_status_code = status_code
            self.fail_list_remaining = count


def _start_gcs_server(state: _FS044GCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    range_re = re.compile(r"^bytes=(\d*)-(\d*)$")
    rewrite_re = re.compile(
        rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$"
    )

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
                delim = qs.get("delimiter", [None])[0]
                max_res = int(qs.get("maxResults", ["1000"])[0])
                with state.lock:
                    if state.fail_list_remaining > 0 and state.fail_list_status_code is not None:
                        state.fail_list_remaining -= 1
                        err_code = state.fail_list_status_code
                        state.op_log.append(("LIST_ERR", pfx, {"code": err_code}))
                        self._send_json(
                            err_code,
                            {"error": {"code": err_code, "message": f"Injected transient GCS {err_code} on list"}},
                        )
                        return
                    state.op_log.append(("LIST", pfx, {"delimiter": delim}))
                    names = sorted(k for k in state.objects.keys() if k.startswith(pfx))
                    items = []
                    prefixes = []
                    for nm in names:
                        rest = nm[len(pfx):]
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

            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1:])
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
                        etag = str(rec["etag"])
                        meta = None
                    else:
                        raw = None
                        ctype = ""
                        gen = str(rec["generation"])
                        etag = str(rec["etag"])
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                if raw is not None:
                    total = len(raw)
                    rng_hdr = self.headers.get("Range")
                    if rng_hdr:
                        m = range_re.match(rng_hdr.strip())
                        if not m or total == 0:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{total}")
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                        s_p, e_p = m.group(1), m.group(2)
                        if not s_p:
                            start = max(0, total - int(e_p))
                            end = total - 1
                        else:
                            start = int(s_p)
                            end = int(e_p) if e_p else (total - 1)
                        if start >= total or start > end:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{total}")
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                        end = min(end, total - 1)
                        chunk = raw[start: end + 1]
                        self.send_response(206)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                        self.send_header("Content-Length", str(len(chunk)))
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("ETag", etag)
                        self.send_header("x-goog-generation", gen)
                        self.end_headers()
                        self.wfile.write(chunk)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(total))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("ETag", etag)
                    self.send_header("x-goog-generation", gen)
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {self.path}"}})

        def _commit_object(
            self,
            name: str,
            payload_bytes: bytes,
            ctype: str,
            custom_meta: Dict[str, str],
            if_gen: Optional[str],
        ) -> Tuple[int, Dict[str, Any]]:
            with state.lock:
                existing = state.objects.get(name)
                cur_gen = str(existing["generation"]) if existing else "0"
                if if_gen is not None and str(if_gen) != cur_gen:
                    state.op_log.append(("PUT_412", name, {"expected": if_gen, "actual": cur_gen}))
                    return 412, {"error": {"code": 412, "message": f"Precondition Failed {if_gen} != {cur_gen}"}}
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
                    "metadata": dict(custom_meta),
                    "_bytes": bytes(payload_bytes),
                }
                state.objects[name] = rec
                state.op_log.append(("PUT", name, {"generation": gen, "if_gen": if_gen}))
                return 200, {k: v for k, v in rec.items() if k != "_bytes"}

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""

            m_rw = rewrite_re.match(parsed.path)
            if m_rw is not None:
                src_name = urllib.parse.unquote(m_rw.group(1))
                dst_name = urllib.parse.unquote(m_rw.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                with state.lock:
                    src_rec = state.objects.get(src_name)
                    if src_rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Source Not Found"}})
                        return
                    src_bytes = bytes(src_rec["_bytes"])
                    src_ctype = src_rec["contentType"]
                    src_meta = dict(src_rec.get("metadata") or {})
                code, res = self._commit_object(dst_name, src_bytes, src_ctype, src_meta, if_gen)
                self._send_json(code, {"done": True, "resource": res} if code == 200 else res)
                return

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path != upload_base:
                self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST {self.path}"}})
                return

            upload_type = qs.get("uploadType", ["media"])[0]
            if_gen = qs.get("ifGenerationMatch", [None])[0]
            name = qs.get("name", [""])[0]
            ctype = self.headers.get("Content-Type", "application/octet-stream")
            custom_meta: Dict[str, str] = {}

            if upload_type == "resumable":
                meta_json = json.loads(body.decode("utf-8")) if body else {}
                obj_name = str(meta_json.get("name") or name)
                obj_ctype = str(meta_json.get("contentType") or self.headers.get("X-Upload-Content-Type") or "application/octet-stream")
                obj_meta = dict(meta_json.get("metadata") or {})
                with state.lock:
                    sid = f"res_{state.next_gen}_{len(state.resumable) + 1}"
                    state.resumable[sid] = {
                        "name": obj_name,
                        "ctype": obj_ctype,
                        "meta": obj_meta,
                        "if_gen": if_gen,
                        "buf": bytearray(),
                    }
                host_port = self.headers.get("Host") or f"127.0.0.1:{self.server.server_port}"
                self.send_response(200)
                self.send_header("Location", f"http://{host_port}/resumable/{sid}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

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

            code, res = self._commit_object(name, payload_bytes, ctype, custom_meta, if_gen)
            self._send_json(code, res)

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""
            if parsed.path.startswith("/resumable/"):
                sid = parsed.path[len("/resumable/"):]
                with state.lock:
                    sess = state.resumable.get(sid)
                    if sess is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Resumable session not found"}})
                        return
                    sess["buf"].extend(body)
                    cr = self.headers.get("Content-Range", "")
                    is_final = True
                    if cr.startswith("bytes "):
                        rng_part, _, tot_part = cr[6:].partition("/")
                        if tot_part != "*" and "-" in rng_part:
                            _, end_s = rng_part.split("-", 1)
                            if int(end_s) + 1 < int(tot_part):
                                is_final = False
                    if not is_final:
                        self.send_response(308)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    done = state.resumable.pop(sid)
                code, res = self._commit_object(done["name"], bytes(done["buf"]), done["ctype"], done["meta"], done["if_gen"])
                self._send_json(code, res)
                return
            self._send_json(404, {"error": {"code": 404, "message": f"Unknown PUT {self.path}"}})

        def do_PATCH(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if not parsed.path.startswith(o_base):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            obj_name = urllib.parse.unquote(parsed.path[len(o_base):])
            clen = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(clen).decode("utf-8")) if clen > 0 else {}
            with state.lock:
                rec = state.objects.get(obj_name)
                if rec is None:
                    self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                    return
                if isinstance(body.get("metadata"), dict):
                    rec["metadata"] = {str(k): str(v) for k, v in body["metadata"].items() if v is not None}
                resource = {k: v for k, v in rec.items() if k != "_bytes"}
            self._send_json(200, resource)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if parsed.path.startswith(o_base):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base):])
                with state.lock:
                    state.op_log.append(("DELETE", obj_name, {}))
                    if obj_name in state.objects:
                        del state.objects[obj_name]
                        self.send_response(204)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            self._send_json(404, {"error": {"code": 404, "message": f"Unknown DELETE {self.path}"}})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    base_url = f"http://127.0.0.1:{srv.server_port}"
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs044-token"},
    )
    gcs._get_token = lambda force_refresh=False: "fake-fs044-token"  # type: ignore[method-assign]
    return srv, base_url, gcs


def _launch_playwright_chromium(pw: Any) -> Any:
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        cache_root = Path.home() / "Library" / "Caches" / "ms-playwright"
        if cache_root.is_dir():
            for pattern in (
                "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
                "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            ):
                for cand in sorted(cache_root.glob(pattern), reverse=True):
                    if cand.is_file() and os.access(cand, os.X_OK):
                        return pw.chromium.launch(headless=True, executable_path=str(cand))
        raise


def _seed_studio_fixture(state: _FS044GCSState) -> None:
    """Seeds multi-channel Ref2VA channels, people, voices, and Voice Studio takes."""
    state.seed("refs/people/sir_todd.png", TINY_PNG_BYTES, "image/png", {"width": "1024", "height": "1024", "category": "people"})
    state.seed("refs/people/lady_vera.png", TINY_PNG_BYTES, "image/png", {"width": "1024", "height": "1024", "category": "people"})

    # Structured Voice Studio voices + flat voice
    todd_voice_wav = _make_sine_wav_bytes(duration_sec=5.0, sample_rate=48000, freq_hz=185.0)
    vera_voice_wav = _make_sine_wav_bytes(duration_sec=4.5, sample_rate=48000, freq_hz=310.0)
    state.seed("refs/voices/knight_voice/master_ref.wav", todd_voice_wav, "audio/wav", {"duration_sec": "5.0", "sample_rate": "48000"})
    state.seed_json(
        "refs/voices/knight_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "knight_voice",
            "display_name": "Knight Voice",
            "mode": "icl",
            "language": "English",
            "duration_sec": 5.0,
            "sample_rate": 48000,
            "master_ref_object_path": "refs/voices/knight_voice/master_ref.wav",
            "default_character_ref": "refs/people/sir_todd.png",
        },
    )
    state.seed("refs/voices/vera_voice/master_ref.wav", vera_voice_wav, "audio/wav", {"duration_sec": "4.5", "sample_rate": "48000"})
    state.seed_json(
        "refs/voices/vera_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "vera_voice",
            "display_name": "Vera Voice",
            "mode": "icl",
            "language": "English",
            "duration_sec": 4.5,
            "sample_rate": 48000,
            "master_ref_object_path": "refs/voices/vera_voice/master_ref.wav",
            "default_character_ref": "refs/people/lady_vera.png",
        },
    )
    narr_voice_wav = _make_sine_wav_bytes(duration_sec=4.0, sample_rate=48000, freq_hz=150.0)
    state.seed("refs/voices/narrator_voice/master_ref.wav", narr_voice_wav, "audio/wav", {"duration_sec": "4.0", "sample_rate": "48000"})
    state.seed_json(
        "refs/voices/narrator_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "narrator_voice",
            "display_name": "Narrator Voice",
            "mode": "icl",
            "language": "English",
            "duration_sec": 4.0,
            "sample_rate": 48000,
            "master_ref_object_path": "refs/voices/narrator_voice/master_ref.wav",
            "default_character_ref": None,
        },
    )

    # Voice Studio synthesized dialogue takes (take 1: 2.8s, take 2: 2.6s -> combined 5.95s > 4.85s triggers overflow on 124f!)
    take1_path = "voice_studio/jobs/job_synth_todd/outputs/take_00.wav"
    take2_path = "voice_studio/jobs/job_synth_vera/outputs/take_00.wav"
    state.seed(take1_path, _make_sine_wav_bytes(duration_sec=2.8, sample_rate=48000, freq_hz=210.0), "audio/wav")
    state.seed(take2_path, _make_sine_wav_bytes(duration_sec=2.6, sample_rate=48000, freq_hz=330.0), "audio/wav")
    state.seed_json(
        "voice_studio/jobs/job_synth_todd/job.json",
        {
            "schema_version": "1.0",
            "job_id": "job_synth_todd",
            "job_type": "voice_synthesize",
            "engine": "voxcpm2",
            "synthesis_mode": "controllable_clone",
            "voice_id": "knight_voice",
            "status": "completed",
            "params": {"voice_id": "knight_voice", "text": "Hold the line right here!", "language": "English"},
            "outputs": [
                {
                    "index": 0,
                    "filename": "take_00.wav",
                    "gcs_object_path": take1_path,
                    "duration_sec": 2.8,
                    "sample_rate": 48000,
                    "spoken_text": "Hold the line right here!",
                    "language": "English",
                }
            ],
            "created_at": "2026-12-27T10:00:00Z",
            "updated_at": "2026-12-27T10:00:05Z",
        },
    )
    state.seed_json(
        "voice_studio/jobs/job_synth_vera/job.json",
        {
            "schema_version": "1.0",
            "job_id": "job_synth_vera",
            "job_type": "voice_synthesize",
            "engine": "qwen3_tts",
            "synthesis_mode": "voice_clone",
            "voice_id": "vera_voice",
            "status": "completed",
            "params": {"voice_id": "vera_voice", "text": "Right behind you, Sir Todd!", "language": "English"},
            "outputs": [
                {
                    "index": 0,
                    "filename": "take_00.wav",
                    "gcs_object_path": take2_path,
                    "duration_sec": 2.6,
                    "sample_rate": 48000,
                    "spoken_text": "Right behind you, Sir Todd!",
                    "language": "English",
                }
            ],
            "created_at": "2026-12-27T10:01:00Z",
            "updated_at": "2026-12-27T10:01:05Z",
        },
    )

    # Seed two Ref2VA channels: red-blue-surrealism and knightcore
    state.seed_json(
        "channels/red-blue-surrealism/channel.json",
        {
            "schema_version": 2,
            "channel_id": "red-blue-surrealism",
            "channel_kind": "ref2va",
            "display_title": "Red Blue Surrealism",
            "aesthetic_vibe": "Crimson and cobalt surrealist cinema",
            "dialogue_mode": "dialogue_allowed",
            "music_mode": "external_bed_only",
            "aspect_ratio": "9:16",
            "episode_mode": "custom_clip_builder",
        },
    )
    state.seed_json(
        "channels/knightcore/channel.json",
        {
            "schema_version": 2,
            "channel_id": "knightcore",
            "channel_kind": "ref2va",
            "display_title": "knightcore — Late-Night Physical Comedy",
            "aesthetic_vibe": "Candid late-night handheld film",
            "dialogue_mode": "non_verbal_only",
            "music_mode": "external_bed_only",
            "aspect_ratio": "9:16",
            "episode_mode": "custom_clip_builder",
        },
    )
    # Seed a published episode in knightcore history for one-click history enqueue
    state.seed_json(
        "channels/knightcore/episodes/ep_hist_001/episode.json",
        {
            "schema_version": 2,
            "episode_id": "ep_hist_001",
            "channel_id": "knightcore",
            "channel_title": "knightcore — Late-Night Physical Comedy",
            "title": "History Knight Walk",
            "video_spec": {"aspect_ratio": "9:16", "width": 768, "height": 1344},
            "render_profile": {"profile_id": "realism_30step"},
            "dialogue_mode": "non_verbal_only",
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "duration_sec": 5.17,
                    "references": [
                        {
                            "picture_slot": 1,
                            "kind": "person",
                            "label": "Sir Todd",
                            "object_path": "refs/people/sir_todd.png",
                            "drive_rel_path": "refs/people/sir_todd.png",
                            "drive_name": "sir_todd.png",
                        }
                    ],
                    "prompt": (
                        "subject_definitions:\n<Subject 1> (<Picture 1>): Sir Todd.\n"
                        "summary:\n[reference generation] r34l1sm Sir Todd walks down a neon alley.\n"
                        "retention_analysis:\n<Subject 1>: fully_preserved.\n"
                        "detailed_description:\n[Shot 1] r34l1sm <Subject 1> strides forward under rain.\n"
                        "overall_soundscape:\nLight rain and distant city hum.\n"
                        "non_diegetic_music:\nNone."
                    ),
                }
            ],
        },
    )


def _seed_queue_job_direct(
    state: _FS044GCSState,
    *,
    batch_job_id: str,
    channel_id: str,
    episode_id: str,
    title: str,
    job_state: str = "QUEUED",
    queued_at: str = "2026-12-27T10:00:00Z",
    clip_count: int = 3,
    total_duration_sec: float = 15.5,
    render_profile_id: str = "realism_30step",
    dialogue_lock_active: bool = False,
    active_clip_index: int = 0,
    error: Optional[Dict[str, Any]] = None,
    outputs: Optional[Dict[str, Any]] = None,
    lease_expires_epoch: float = 0.0,
    manifest_object_path: Optional[str] = None,
) -> Dict[str, Any]:
    raw_doc: Dict[str, Any] = {
        "schema_version": 1,
        "batch_job_id": batch_job_id,
        "queue_kind": "episodes",
        "state": job_state,
        "source": "studio",
        "channel_id": channel_id,
        "channel_title": channel_id,
        "aspect_ratio": "9:16",
        "render_profile_id": render_profile_id,
        "execution_mode": "episode",
        "watermark_enabled": True,
        "created_at": queued_at,
        "queued_at": queued_at,
        "updated_at": queued_at,
        "completed_at": queued_at if job_state == "COMPLETED" else None,
        "target_id": episode_id,
        "episode_id": episode_id,
        "title": title,
        "summary": f"Summary for {title}",
        "total_duration_sec": total_duration_sec,
        "dialogue_lock_active": dialogue_lock_active,
        "dialogue_locked_clip_count": 1 if dialogue_lock_active else 0,
        "manifest_object_path": manifest_object_path or f"channels/{channel_id}/episodes/{episode_id}/episode.json",
        "checkpoint_prefix": f"channels/{channel_id}/episodes/{episode_id}/",
        "completed_clips": list(range(1, max(0, active_clip_index))) if job_state == "RENDERING" else [],
        "clip_count": clip_count,
        "total_clips": clip_count,
        "active_clip_index": active_clip_index,
        "progress": {
            "stage": job_state.lower(),
            "label": job_state,
            "clip_current": active_clip_index,
            "clip_total": clip_count,
            "active_clip_index": active_clip_index,
        },
        "lease": {
            "worker_id": "colab-worker-remote" if lease_expires_epoch > 0 else None,
            "lease_token": "tok-remote" if lease_expires_epoch > 0 else None,
            "lease_expires_epoch": lease_expires_epoch,
        },
        "attempts": {"attempt_count": 1 if job_state == "FAILED" else 0, "max_attempts": 3, "history": []},
        "cancel_requested": job_state == "CANCELLED",
        "error": error,
        "outputs": outputs,
    }
    norm = bq._normalize_and_sync_job_record(raw_doc)
    meta = bq.build_job_custom_metadata(norm)
    obj_path = f"queue/episodes/{batch_job_id}.json"
    state.seed_json(obj_path, norm, metadata=meta)
    return norm


# ===========================================================================
# 1. Static JS Syntax & FS-034 Non-Regression Audit
# ===========================================================================
class TestFS044Part6StaticAndSyntax(unittest.TestCase):
    def test_01_node_check_and_markup_contract(self) -> None:
        html = _render_studio_html("test-csrf-token", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertGreaterEqual(len(scripts), 1)
        js_code = scripts[-1]

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(js_code)
            js_path = tf.name
        try:
            res = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"node --check failed:\n{res.stderr}")
        finally:
            os.unlink(js_path)

        # Required FS-044 Part 6 DOM markers
        for marker in (
            'id="wsTabBatchBacklog"',
            'id="wsBatchBacklogBadge"',
            'id="kcPublishQueueBtn"',
            'id="batchBacklogView"',
            'id="bbCountQueued"',
            'id="bbCountRunning"',
            'id="bbCountFailed"',
            'id="bbCountCompleted"',
            'id="bbWorkerStatePill"',
            'id="bbGcsWarningBanner"',
            'id="batchBacklogStartBtn"',
            'id="batchBacklogAutoContinueCheck"',
            'id="batchBacklogOpenColabBtn"',
            'id="batchBacklogStopBtn"',
            'id="bbTelemetryCard"',
            'id="bbCircuitBreakerBox"',
            'id="bbStatusFilterGroup"',
            'id="bbChannelFilterSelect"',
            'id="bbJobsList"',
            'id="bbPaginationBar"',
            "Legacy Timbre Reference (Advanced)",
        ):
            self.assertIn(marker, html, f"Missing FS-044 Part 6 marker: {marker}")

        # Zero FS-034 retired IDs or symbols leaked
        for banned in (
            'id="batchQueuePanel"',
            'id="batchQueueTopBtn"',
            'id="batchQueueHeroBtn"',
            'id="kcAddToBatchBtn"',
            'id="swapAddToBatchBtn"',
            'id="batchOpenColabBtn"',
            'id="batchAutorunColabBtn"',
            "refreshBatchQueue",
            "enqueueKcEpisodeToBatch",
            "enqueueSwapJobToBatch",
        ):
            self.assertNotIn(banned, html, f"Retired FS-034 symbol leaked: {banned}")


# ===========================================================================
# 2. Live HTTP API + Real FFmpeg Assembly + Auto-Continue / Degradation Tests
# ===========================================================================
class TestFS044Part6HttpApiAndFFmpeg(unittest.TestCase):
    def setUp(self) -> None:
        _reset_batch_supervisor_state()
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs044_p6_api_")
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "HOME": self.tmp_dir.name,
        }
        self.gcs_state = _FS044GCSState()
        _seed_studio_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_base, self.gcs_store = _start_gcs_server(self.gcs_state)
        self.worker_calls: List[Dict[str, Any]] = []
        self.cooldown_calls: List[Dict[str, Any]] = []
        self.server: Optional[FilmsLocalServer] = None
        self.opener: Optional[urllib.request.OpenerDirector] = None

    def tearDown(self) -> None:
        _reset_batch_supervisor_state()
        if self.server is not None:
            self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def _boot_server(
        self,
        *,
        batch_worker_fn: Optional[Any] = None,
        batch_cooldown_wait_fn: Optional[Any] = None,
    ) -> None:
        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            batch_worker_fn=batch_worker_fn,
            batch_cooldown_wait_fn=batch_cooldown_wait_fn,
        )
        self.server.start()
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        with self.opener.open(self.server.launch_url, timeout=5.0) as resp:
            self.assertEqual(resp.status, 200)

    def _api(
        self,
        method: str,
        path: str,
        body: Optional[Mapping[str, Any]] = None,
        headers_extra: Optional[Mapping[str, str]] = None,
    ) -> Tuple[int, Any]:
        assert self.server is not None and self.opener is not None
        url = f"http://127.0.0.1:{self.server.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else (b"{}" if method == "POST" else None)
        headers = {
            "Host": f"127.0.0.1:{self.server.port}",
            "Origin": f"http://127.0.0.1:{self.server.port}",
            "X-Platodoom-CSRF": self.server.csrf_token,
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        if headers_extra:
            headers.update(headers_extra)
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=15.0) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw.decode("utf-8"))
                return resp.status, raw
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                return exc.code, json.loads(raw.decode("utf-8"))
            except Exception:
                return exc.code, raw.decode("utf-8", errors="replace")

    def test_01_deep_link_workspace_batch(self) -> None:
        self._boot_server()
        assert self.server is not None
        url_batch = self.server.build_launch_url(workspace="batch", channel_id="knightcore")
        self.assertIn("workspace=batch", url_batch)
        self.assertNotIn("channel=", url_batch)
        url_backlog = self.server.build_launch_url(workspace="backlog")
        self.assertIn("workspace=batch", url_backlog)

        # Verify /launch redirects to /?workspace=batch
        class _NoRedir(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
                return None

        no_redir = urllib.request.build_opener(_NoRedir)
        try:
            no_redir.open(url_batch, timeout=5.0)
            self.fail("Expected 302 redirect")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 302)
            self.assertEqual(exc.headers.get("Location"), "/?workspace=batch")

    def test_02_dirty_dialogue_auto_assembly_fail_fast_duplicate_and_history_enqueue(self) -> None:
        self._boot_server()

        # 1. Fail-fast EC-04: overflowing dialogue track aborts with 400 and ZERO GCS writes!
        writes_before = self.gcs_state.count_ops("PUT")
        overflow_ep = {
            "episode_id": "ep_overflow_fail",
            "title": "Overflow Episode",
            "video_spec": {"aspect_ratio": "9:16", "width": 768, "height": 1344},
            "dialogue_mode": "dialogue_allowed",
            "clips": [
                {
                    "clip_index": 1,
                    "num_frames": 124,
                    "duration_sec": 5.17,
                    "references": [
                        {"picture_slot": 1, "kind": "person", "label": "Sir Todd", "object_path": "refs/people/sir_todd.png", "drive_name": "sir_todd.png"},
                        {"picture_slot": 2, "kind": "person", "label": "Lady Vera", "object_path": "refs/people/lady_vera.png", "drive_name": "lady_vera.png"},
                    ],
                    "dialogue_track": {
                        "mode": "voice_studio_locked",
                        "lines": [
                            {
                                "line_id": "line_01",
                                "speaker_type": "character",
                                "character_ref": "refs/people/sir_todd.png",
                                "voice_id": "knight_voice",
                                "audio_gcs_path": "voice_studio/jobs/job_synth_todd/outputs/take_00.wav",
                                "spoken_text": "Hold the line right here!",
                                "language": "English",
                                "start_offset_sec": 0.2,
                                "duration_sec": 2.8,
                            },
                            {
                                "line_id": "line_02",
                                "speaker_type": "character",
                                "character_ref": "refs/people/lady_vera.png",
                                "voice_id": "vera_voice",
                                "audio_gcs_path": "voice_studio/jobs/job_synth_vera/outputs/take_00.wav",
                                "spoken_text": "Right behind you, Sir Todd!",
                                "language": "English",
                                "start_offset_sec": 3.35,
                                "duration_sec": 2.6,
                            },
                        ],
                    },
                    "prompt": (
                        "subject_definitions:\n<Subject 1> (<Picture 1>): Sir Todd.\n<Subject 2> (<Picture 2>): Lady Vera.\n"
                        "summary:\n[reference generation] Surreal stand.\n"
                        "retention_analysis:\n<Subject 1>: fully_preserved.\n<Subject 2>: fully_preserved.\n"
                        "detailed_description:\n[Shot 1] <Subject 1> says <d>[English] Hold the line right here!</d> <Subject 2> says <d>[English] Right behind you, Sir Todd!</d>\n"
                        "overall_soundscape:\nWind.\nnon_diegetic_music:\nNone."
                    ),
                }
            ],
        }
        code, ov_res = self._api("POST", "/api/channels/red-blue-surrealism/batch/enqueue", {"episode": overflow_ep})
        self.assertEqual(code, 400, f"Expected 400 overflow error, got {code}: {ov_res}")
        self.assertEqual(ov_res.get("code"), "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertEqual(self.gcs_state.count_ops("PUT"), writes_before, "Fail-fast must write 0 objects to GCS")

        # 2. Valid dirty Voice Studio episode (243f / 10s, NOT pre-assembled) -> real FFmpeg auto-assembly!
        valid_ep = json.loads(json.dumps(overflow_ep))
        valid_ep["episode_id"] = "ep_dialogue_auto_001"
        valid_ep["title"] = "Surreal Dialogue Stand"
        valid_ep["clips"][0]["num_frames"] = 243
        valid_ep["clips"][0]["duration_sec"] = 10.12
        code, enq1 = self._api(
            "POST",
            "/api/channels/red-blue-surrealism/batch/enqueue",
            {"episode": valid_ep, "render_profile": "realism_30step"},
        )
        self.assertEqual(code, 200, f"Expected 200 enqueue, got {code}: {enq1}")
        self.assertFalse(enq1["already_queued"])
        self.assertEqual(enq1["queue_position"], 1)
        self.assertTrue(enq1["job"]["dialogue_lock_active"])
        self.assertIn("demand", enq1)
        self.assertIn("batch_autorun", enq1)
        self.assertEqual(enq1["demand"]["episodes"]["eligible_gpu_count"], 1)
        # Verify real FFmpeg generated master 48k + guide 32k WAVs in GCS and recorded them in episode.json
        pub_ep_doc = self.gcs_state.get_json("channels/red-blue-surrealism/episodes/ep_dialogue_auto_001/episode.json")
        self.assertIsInstance(pub_ep_doc, dict)
        dt_pub = pub_ep_doc["clips"][0]["dialogue_track"]
        master_48k_path = dt_pub.get("assembled_master_48k_gcs_path")
        guide_32k_path = dt_pub.get("assembled_guide_32k_gcs_path")
        self.assertTrue(master_48k_path and guide_32k_path, f"Missing assembled dialogue WAV paths: {dt_pub}")
        master_wav_bytes = self.gcs_state.get_bytes(master_48k_path)
        guide_wav_bytes = self.gcs_state.get_bytes(guide_32k_path)
        self.assertIsNotNone(master_wav_bytes)
        self.assertIsNotNone(guide_wav_bytes)
        assert master_wav_bytes is not None and guide_wav_bytes is not None
        self.assertTrue(master_wav_bytes.startswith(b"RIFF"))
        self.assertTrue(guide_wav_bytes.startswith(b"RIFF"))

        # 3. Duplicate enqueue -> idempotent (0 extra GCS writes) & on_duplicate="raise" -> 409
        writes_after_first = self.gcs_state.count_ops("PUT")
        code, dup_res = self._api(
            "POST",
            "/api/channels/red-blue-surrealism/batch/enqueue",
            {"episode": valid_ep, "on_duplicate": "return"},
        )
        self.assertEqual(code, 200)
        self.assertTrue(dup_res["already_queued"])
        self.assertEqual(dup_res["queue_position"], 1)
        self.assertEqual(self.gcs_state.count_ops("PUT"), writes_after_first)

        code, dup_409 = self._api(
            "POST",
            "/api/channels/red-blue-surrealism/batch/enqueue",
            {"episode": valid_ep, "on_duplicate": "raise"},
        )
        self.assertEqual(code, 409)
        self.assertEqual(dup_409.get("code"), "DUPLICATE_ACTIVE_JOB")

        # 4. Published history enqueue via POST /api/batch/enqueue with episode_id + 404 on missing
        code, hist_enq = self._api("POST", "/api/batch/enqueue", {"channel_id": "knightcore", "episode_id": "ep_hist_001"})
        self.assertEqual(code, 200, f"History enqueue failed: {hist_enq}")
        self.assertEqual(hist_enq["queue_position"], 2)
        self.assertEqual(hist_enq["channel_id"], "knightcore")
        self.assertEqual(hist_enq["demand"]["episodes"]["queued_count"], 2)

        code, miss_res = self._api("POST", "/api/batch/enqueue", {"channel_id": "knightcore", "episode_id": "ep_does_not_exist"})
        self.assertEqual(code, 404)
        self.assertEqual(miss_res.get("code"), "EPISODE_NOT_FOUND")

    def test_03_single_scan_filters_playable_outputs_and_transient_gcs_degradation(self) -> None:
        # Seed completed MP4 + poster + multi-status jobs
        web_mp4_path = "channels/knightcore/episodes/ep_done_1/web_ep_done_1.mp4"
        poster_path = "channels/knightcore/episodes/ep_done_1/poster_ep_done_1.jpg"
        self.gcs_state.seed(web_mp4_path, TINY_MP4_BYTES, "video/mp4")
        self.gcs_state.seed(poster_path, TINY_PNG_BYTES, "image/jpeg")

        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_a1",
            channel_id="red-blue-surrealism",
            episode_id="ep_a1",
            title="Active Alpha",
            job_state="QUEUED",
            queued_at="2026-12-27T10:00:01Z",
            dialogue_lock_active=True,
        )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_b1",
            channel_id="knightcore",
            episode_id="ep_b1",
            title="Failed Beta",
            job_state="FAILED",
            queued_at="2026-12-27T09:50:00Z",
            error={"code": "COLAB_CUDA_OOM", "message": "GPU out of memory on clip 2"},
        )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_c1",
            channel_id="knightcore",
            episode_id="ep_done_1",
            title="Completed Gamma",
            job_state="COMPLETED",
            queued_at="2026-12-27T09:40:00Z",
            outputs={"web_video_path": web_mp4_path, "poster_path": poster_path},
        )
        self._boot_server()

        # 1. Invalid status filter fails fast 400
        code, bad_st = self._api("GET", "/api/batch/queue?queue_kind=episodes&status=not_a_real_status")
        self.assertEqual(code, 400)
        self.assertEqual(bad_st.get("code"), "INVALID_STATUS_FILTER")

        # 2. Lightweight /api/batch/status uses 0 get_json reads
        media_gets_before = self.gcs_state.count_ops("GET_MEDIA", "queue/")
        code, st_res = self._api("GET", "/api/batch/status?queue_kind=episodes")
        self.assertEqual(code, 200)
        self.assertEqual(st_res["episodes"], [])
        self.assertEqual(st_res["demand"]["episodes"]["queued_count"], 1)
        self.assertEqual(st_res["demand"]["episodes"]["failed_count"], 1)
        self.assertEqual(st_res["demand"]["episodes"]["completed_count"], 1)
        self.assertEqual(self.gcs_state.count_ops("GET_MEDIA", "queue/"), media_gets_before)

        # 3. Filtered /api/batch/queue returns filtered jobs, global unfiltered counts, channels, and playable URL
        code, comp_res = self._api("GET", "/api/batch/queue?queue_kind=episodes&status=completed&channel_id=knightcore")
        self.assertEqual(code, 200)
        self.assertFalse(comp_res["gcs_degraded"])
        self.assertEqual(len(comp_res["episodes"]), 1)
        self.assertEqual(comp_res["counts"]["episodes"]["queued_count"], 1)
        self.assertEqual(comp_res["counts"]["episodes"]["failed_count"], 1)
        self.assertEqual(comp_res["counts"]["episodes"]["completed_count"], 1)
        self.assertIn("red-blue-surrealism", comp_res["channels"])
        self.assertIn("knightcore", comp_res["channels"])
        play_url = comp_res["episodes"][0]["playable_url"]
        self.assertTrue(str(play_url).startswith("/api/files/"))
        self.assertTrue(str(comp_res["episodes"][0]["gcs_console_url"]).startswith("https://console.cloud.google.com/"))

        # Fetch playable MP4 via local HTTP 206 endpoint
        m_code, m_bytes = self._api("GET", play_url, headers_extra={"Range": "bytes=0-15"})
        self.assertEqual(m_code, 206)
        self.assertEqual(m_bytes, TINY_MP4_BYTES[:16])

        # 4. Transient GCS 503 degradation returns HTTP 200 + gcs_warning WITHOUT resetting batch_autorun
        self._api("POST", "/api/batch/auto-continue", {"auto_continue": True, "queue_kind": "episodes"})
        self.gcs_state.inject_list_failure(status_code=503, count=12)
        code, deg_res = self._api("GET", "/api/batch/queue?queue_kind=episodes")
        self.gcs_state.inject_list_failure(status_code=503, count=0)
        self.assertEqual(code, 200)
        self.assertTrue(deg_res["gcs_degraded"])
        self.assertIsInstance(deg_res["gcs_warning"], dict)
        self.assertTrue(deg_res["batch_autorun"]["workers"]["episodes"]["auto_continue"])

    def test_04_cancel_and_retry_asset_revalidation(self) -> None:
        self._boot_server()
        code, enq = self._api("POST", "/api/batch/enqueue", {"channel_id": "knightcore", "episode_id": "ep_hist_001"})
        self.assertEqual(code, 200)
        bj_id = enq["batch_job_id"]

        # Cancel queued job -> CANCELLED
        code, can = self._api("POST", f"/api/batch/jobs/{bj_id}/cancel", {"queue_kind": "episodes"})
        self.assertEqual(code, 200)
        self.assertEqual(can["job"]["state"], "CANCELLED")
        self.assertEqual(can["demand"]["episodes"]["eligible_gpu_count"], 0)
        self.assertIn("batch_autorun", can)

        # Delete referenced asset -> Retry MUST fail fast 400 MISSING_ASSET
        self.gcs_state.delete("refs/people/sir_todd.png")
        code, bad_retry = self._api("POST", f"/api/batch/jobs/{bj_id}/retry", {"queue_kind": "episodes"})
        self.assertEqual(code, 400)
        self.assertEqual(bad_retry.get("code"), "MISSING_ASSET")

        # Restore asset -> Retry succeeds and re-queues cleanly
        self.gcs_state.seed("refs/people/sir_todd.png", TINY_PNG_BYTES, "image/png")
        code, ok_retry = self._api("POST", f"/api/batch/jobs/{bj_id}/retry", {"queue_kind": "episodes"})
        self.assertEqual(code, 200)
        self.assertEqual(ok_retry["job"]["state"], "QUEUED")
        self.assertEqual(ok_retry["demand"]["episodes"]["eligible_gpu_count"], 1)

    def test_05_empty_refusal_live_auto_continue_disarm_and_circuit_breaker(self) -> None:
        in_cooldown = threading.Event()
        cooldown_released = threading.Event()

        def _fake_worker(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], **kwargs: Any) -> Dict[str, Any]:
            self.worker_calls.append({"queue_kind": staged.get("queue_kind"), "run_id": run_id})
            # Simulate session_soft_limit exit with progress so supervisor enters COOLDOWN
            return {
                "ok": True,
                "state": "completed",
                "receipt": {
                    "stop_reason": "session_soft_limit",
                    "episodes_completed": 1,
                    "clips_rendered": 2,
                },
            }

        def _fake_cooldown_wait(sec: float, cancel_event: threading.Event, wake_event: threading.Event) -> None:
            self.cooldown_calls.append({"sec": sec})
            in_cooldown.set()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                if cancel_event.is_set() or wake_event.is_set():
                    break
                time.sleep(0.01)
            cooldown_released.set()

        self._boot_server(batch_worker_fn=_fake_worker, batch_cooldown_wait_fn=_fake_cooldown_wait)

        # 1. Empty queue launch -> noop=True, 0 launches
        code, empty_l = self._api("POST", "/api/batch/launch", {"mode": "autorun", "queue_kind": "episodes", "auto_continue": True})
        self.assertEqual(code, 200)
        self.assertTrue(empty_l["noop"])
        self.assertEqual(len(self.worker_calls), 0)

        # 2. Enqueue 1 episode and start Auto-Continue -> enters COOLDOWN -> live disarm via POST /api/batch/auto-continue!
        self._api("POST", "/api/batch/enqueue", {"channel_id": "knightcore", "episode_id": "ep_hist_001"})
        code, start_res = self._api(
            "POST",
            "/api/batch/launch",
            {"mode": "autorun", "queue_kind": "episodes", "auto_continue": True},
        )
        self.assertEqual(code, 200)
        self.assertFalse(start_res["noop"])
        self.assertTrue(in_cooldown.wait(timeout=4.0), "Supervisor never entered COOLDOWN")

        t0 = time.monotonic()
        code, disarm_res = self._api("POST", "/api/batch/auto-continue", {"auto_continue": False, "queue_kind": "episodes"})
        self.assertEqual(code, 200)
        self.assertFalse(disarm_res["auto_continue"])
        self.assertTrue(cooldown_released.wait(timeout=1.0), "Disarming auto_continue did not wake COOLDOWN")
        self.assertLess(time.monotonic() - t0, 1.0)
        time.sleep(0.15)
        self.assertEqual(len(self.worker_calls), 1, "Disarming in COOLDOWN must prevent Session #2 launch")

        # 3. Stop + verify 3-strike zero-progress circuit breaker surfaces cleanly via /api/batch/queue
        self._api("POST", "/api/batch/stop", {"queue_kind": "episodes"})
        _reset_batch_supervisor_state()

        cb_worker_calls = 0

        def _failing_worker(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], **kwargs: Any) -> Dict[str, Any]:
            nonlocal cb_worker_calls
            cb_worker_calls += 1
            raise RuntimeError(f"COLAB_SESSION_LIMIT attempt {cb_worker_calls}")

        def _instant_cd(sec: float, cancel_event: threading.Event, wake_event: threading.Event) -> None:
            return

        assert self.server is not None
        self.server._batch_worker_fn = _failing_worker
        self.server._batch_cooldown_wait_fn = _instant_cd
        code, cb_start = self._api(
            "POST",
            "/api/batch/launch",
            {
                "mode": "autorun",
                "queue_kind": "episodes",
                "auto_continue": True,
                "max_zero_progress_sessions": 3,
            },
        )
        self.assertEqual(code, 200)
        deadline = time.monotonic() + 5.0
        snap: Dict[str, Any] = {}
        while time.monotonic() < deadline:
            _, q_poll = self._api("GET", "/api/batch/queue?queue_kind=episodes")
            snap = q_poll["batch_autorun"]["workers"]["episodes"]
            if snap.get("circuit_open"):
                break
            time.sleep(0.05)
        self.assertTrue(snap.get("circuit_open"), f"Expected circuit breaker open, got: {snap}")
        self.assertEqual(snap.get("supervisor_state"), "HALTED_CIRCUIT_OPEN")
        self.assertEqual(cb_worker_calls, 3)


# ===========================================================================
# 3. Live Headless Chromium Playwright E2E Verification
# ===========================================================================
@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class TestFS044Part6PlaywrightBrowserE2E(unittest.TestCase):
    def setUp(self) -> None:
        _reset_batch_supervisor_state()
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs044_p6_e2e_")
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "HOME": self.tmp_dir.name,
        }
        self.gcs_state = _FS044GCSState()
        _seed_studio_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_base, self.gcs_store = _start_gcs_server(self.gcs_state)
        self.console_errors: List[str] = []
        self.page_errors: List[str] = []
        self.server: Optional[FilmsLocalServer] = None

    def tearDown(self) -> None:
        _reset_batch_supervisor_state()
        if self.server is not None:
            self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def _start_server(
        self,
        *,
        batch_worker_fn: Optional[Any] = None,
        batch_cooldown_wait_fn: Optional[Any] = None,
    ) -> FilmsLocalServer:
        if self.server is not None:
            self.server.stop()
        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            batch_worker_fn=batch_worker_fn,
            batch_cooldown_wait_fn=batch_cooldown_wait_fn,
        )
        self.server.start()
        return self.server

    def _open_studio_page(self, pw: Any, *, workspace: str = "channels", channel_id: Optional[str] = None) -> Tuple[Any, Any, Any]:
        assert self.server is not None
        browser = _launch_playwright_chromium(pw)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on("console", lambda msg: self.console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: self.page_errors.append(str(err)))
        launch_url = self.server.build_launch_url(workspace=workspace, channel_id=channel_id)
        page.goto(launch_url, wait_until="domcontentloaded", timeout=15000)
        return browser, context, page

    def test_01_clip_card_declutter_ec15_ec16_and_cross_channel_publish_enqueue(self) -> None:
        assert sync_playwright is not None
        colab_launches: List[Any] = []
        self._start_server(batch_worker_fn=lambda *a, **kw: colab_launches.append(a))

        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="channels", channel_id="red-blue-surrealism")
            try:
                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=10000)
                page.click("#kcBuilderModeCustomBtn")
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=10000)

                # Compile Clip #1 (5s / 124f, Verbatim) with sir_todd & lady_vera unlinked (Native unlocked clip)
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="lady_vera.png").click()
                # Both seeded characters carry linked voices -> EC-05 conflict banner surfaces; unlink both to test unlocked Native card
                page.locator('[data-multi-speaker-voice-swap-warn="composer"]').wait_for(state="visible", timeout=5000)
                page.locator('#ccSelectedSlotsStrip select.kc-char-voice-select[data-char-ref="refs/people/sir_todd.png"]').select_option("")
                page.locator('#ccSelectedSlotsStrip select.kc-char-voice-select[data-char-ref="refs/people/lady_vera.png"]').select_option("")
                page.wait_for_timeout(300)
                page.check("#ccVerbatimCheck")
                page.fill("#ccSituationInput", "<Subject 1> and <Subject 2> brace beneath crimson neon spires.")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)

                clip_card = page.locator("#kcClipList .clip-card").first

                # --- EC-16: Unlocked Native clip card (0 Voice Studio lines) ---
                # Top-level + Attach Voice button MUST NOT exist
                self.assertEqual(clip_card.locator('button[data-action="attach-legacy-voice"]').count(), 0)
                # Discreet opt-in disclosure MUST be collapsed by default
                legacy_det = clip_card.locator('[data-legacy-timbre-disclosure="1"]')
                legacy_det.wait_for(state="visible", timeout=5000)
                self.assertIn("Legacy Timbre Reference (Advanced)", legacy_det.locator("summary").inner_text())
                self.assertFalse(legacy_det.evaluate("el => el.open"))
                self.assertFalse(clip_card.locator('button[data-action="attach-legacy-voice-submit"]').is_visible())

                # Clicking the disclosure expands backward-compatible legacy controls cleanly
                legacy_det.locator("summary").click()
                self.assertTrue(legacy_det.evaluate("el => el.open"))
                clip_card.locator('button[data-action="attach-legacy-voice-submit"]').wait_for(state="visible", timeout=3000)
                # Collapse back
                legacy_det.locator("summary").click()
                self.assertFalse(legacy_det.evaluate("el => el.open"))

                # Per-character Voice: dropdown preserved on character chip
                self.assertGreaterEqual(clip_card.locator("select.kc-char-voice-select").count(), 1)

                # --- EC-15: Opt into Precision Override & attach Voice Studio take -> legacy controls COMPLETELY HIDDEN ---
                clip_card.locator('input[data-action="toggle-precision-override"]').check()
                dt_box = page.locator('details[data-clip-dialogue-editor="1"]')
                dt_box.wait_for(state="visible", timeout=5000)
                dt_box.locator(".kc-dt-add-bar select").first.select_option("character:refs/people/sir_todd.png")
                dt_box.locator('button[data-action="pick-existing-take"]').click()
                page.wait_for_selector('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_todd:take_00"]', timeout=8000)
                page.locator('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_todd:take_00"] button[data-action="attach-existing-take"]').click()

                page.wait_for_selector('[data-audio-guided-lock-badge="1"]', state="visible", timeout=5000)
                # Legacy controls completely absent/hidden when Precision Override / Audio-Guided Dialogue Lock Active
                self.assertEqual(clip_card.locator('button[data-action="attach-legacy-voice"]').count(), 0)
                self.assertEqual(clip_card.locator('[data-legacy-timbre-disclosure="1"]').count(), 0)
                self.assertEqual(clip_card.locator('button[data-action="attach-legacy-voice-submit"]').count(), 0)
                # Zero redundant locked-state chips on card
                card_text = clip_card.inner_text()
                self.assertNotIn("Audio-Guided Dialogue Lock OK", card_text)
                self.assertNotIn("Legacy <Audio> bypassed", card_text)
                self.assertEqual(card_text.count("Audio-Guided Dialogue Lock Active"), 1)

                # Attach second take -> OVERFLOW -> 1-Click Resize Clip to Fit -> Assemble & Preview -> Re-Compile Clip (EC-11)
                dt_box = page.locator('details[data-clip-dialogue-editor="1"]')
                dt_box.locator(".kc-dt-add-bar select").first.select_option("character:refs/people/lady_vera.png")
                dt_box.locator('button[data-action="pick-existing-take"]').click()
                page.wait_for_selector('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_vera:take_00"]', timeout=8000)
                page.locator('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_vera:take_00"] button[data-action="attach-existing-take"]').click()

                tl_el = page.locator('[data-dialogue-timeline="1"]')
                self.assertIn("OVERFLOW", tl_el.inner_text())
                tl_el.locator('button[data-action="resize-clip-to-fit"]').click()
                page.wait_for_function(
                    "() => document.querySelector('[data-dialogue-timeline=\"1\"]').textContent.includes('Fits 243f')",
                    timeout=5000,
                )
                page.locator('details[data-clip-dialogue-editor="1"] button[data-action="assemble-dialogue"]').click()
                page.locator('audio[data-assembled-dialogue-audio="1"]').wait_for(state="visible", timeout=15000)
                page.locator('button[data-action="recompile-clip"]').click()
                page.wait_for_function(
                    "() => { const b = document.querySelector('[data-needs-recompile-badge=\"1\"]'); return !b || b.style.display === 'none'; }",
                    timeout=10000,
                )

                # --- §7.1: Publish & Add to Batch Queue on Channel #1 (red-blue-surrealism) ---
                page.click("#kcPublishQueueBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.includes('Queued #1 in Batch Backlog')",
                    timeout=10000,
                )
                self.assertIn("red-blue-surrealism", page.locator("#alertText").inner_text())
                # Non-blocking: still in Episode Studio, 0 Colab launches, global badge = 1
                self.assertTrue(page.locator("#knightcoreChannelView").is_visible())
                self.assertEqual(len(colab_launches), 0)
                self.assertEqual(page.locator("#wsBatchBacklogBadge").get_attribute("data-queued-count"), "1")

                # EC-03: Clicking Publish & Add to Batch Queue again reports duplicate cleanly
                page.click("#kcPublishQueueBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.includes('Already in Batch Backlog')",
                    timeout=8000,
                )
                self.assertEqual(page.locator("#wsBatchBacklogBadge").get_attribute("data-queued-count"), "1")

                # --- Switch to Channel #2 (knightcore), author & queue Episode #2 ---
                page.select_option("#channelSwitcherSelect", "knightcore")
                page.wait_for_function(
                    "() => document.getElementById('wsActiveChannelSlug').textContent.trim() === 'knightcore'",
                    timeout=8000,
                )
                page.click("#kcBuilderModeCustomBtn")
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=8000)
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                page.check("#ccVerbatimCheck")
                page.fill("#ccSituationInput", "<Subject 1> juggles flaming torches outside the tavern.")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)
                page.click("#kcPublishQueueBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.includes('Queued #2 in Batch Backlog')",
                    timeout=10000,
                )
                self.assertIn("knightcore", page.locator("#alertText").inner_text())
                self.assertEqual(page.locator("#wsBatchBacklogBadge").get_attribute("data-queued-count"), "2")

                # --- §7.1 #4: One-click enqueue from published episode history ---
                page.click("#kcEpisodesToggleBtn")
                hist_btn = page.locator('#kcEpisodesList button[data-action="enqueue-history-episode"][data-episode-id="ep_hist_001"]')
                hist_btn.wait_for(state="visible", timeout=8000)
                hist_btn.click()
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.includes('Queued #3 in Batch Backlog')",
                    timeout=10000,
                )
                self.assertEqual(page.locator("#wsBatchBacklogBadge").get_attribute("data-queued-count"), "3")

                # --- Open Unified Batch Backlog view & verify cross-channel FIFO order + badges ---
                page.click("#wsTabBatchBacklog")
                page.wait_for_selector("#batchBacklogView", state="visible", timeout=8000)
                page.wait_for_function("() => document.querySelectorAll('#bbJobsList .bb-job-row').length === 3", timeout=8000)
                self.assertEqual(page.locator("#bbCountQueued").inner_text().strip(), "3")
                rows = page.locator("#bbJobsList .bb-job-row")
                row0_txt = rows.nth(0).inner_text()
                row1_txt = rows.nth(1).inner_text()
                row2_txt = rows.nth(2).inner_text()
                self.assertIn("#1", row0_txt)
                self.assertIn("red-blue-surrealism", row0_txt)
                self.assertIn("Audio-Guided Dialogue Lock", row0_txt)
                self.assertIn("#2", row1_txt)
                self.assertIn("knightcore", row1_txt)
                self.assertIn("#3", row2_txt)
                self.assertIn("History Knight Walk", row2_txt)

                # Zero horizontal overflow check
                overflow_px = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                self.assertLessEqual(overflow_px, 0, f"Horizontal overflow detected: {overflow_px}px")
            finally:
                context.close()
                browser.close()

        self.assertEqual(self.console_errors, [], f"Console errors: {self.console_errors}")
        self.assertEqual(self.page_errors, [], f"Page errors: {self.page_errors}")

    def test_02_unified_backlog_scale_200_filters_controls_telemetry_circuit_restart_and_warning(self) -> None:
        assert sync_playwright is not None
        # Seed 200 items across 22 channels (196 QUEUED + 2 FAILED + 2 COMPLETED with playable MP4)
        web_mp4_path = "channels/ch-01/episodes/ep_comp_01/web_ep_comp_01.mp4"
        poster_path = "channels/ch-01/episodes/ep_comp_01/poster_ep_comp_01.jpg"
        self.gcs_state.seed(web_mp4_path, TINY_MP4_BYTES, "video/mp4")
        self.gcs_state.seed(poster_path, TINY_PNG_BYTES, "image/jpeg")
        self.gcs_state.seed_json(
            "channels/ch-02/episodes/ep_fail_01/episode.json",
            {
                "schema_version": 2,
                "episode_id": "ep_fail_01",
                "channel_id": "ch-02",
                "video_spec": {"aspect_ratio": "9:16"},
                "clips": [
                    {
                        "clip_index": 1,
                        "references": [{"picture_slot": 1, "kind": "person", "object_path": "refs/people/sir_todd.png"}],
                        "prompt": "summary:\n[reference generation] r34l1sm retry test",
                    }
                ],
            },
        )
        for idx in range(1, 197):
            ch_slug = f"ch-{((idx - 1) % 22) + 1:02d}"
            _seed_queue_job_direct(
                self.gcs_state,
                batch_job_id=f"bj_ep_scale_{idx:03d}",
                channel_id=ch_slug,
                episode_id=f"ep_scale_{idx:03d}",
                title=f"Scale Episode {idx:03d}",
                job_state="QUEUED",
                queued_at=f"2026-12-27T10:{idx // 60:02d}:{idx % 60:02d}Z",
                clip_count=(idx % 5) + 1,
                total_duration_sec=5.2 * ((idx % 5) + 1),
                dialogue_lock_active=(idx % 4 == 0),
            )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_fail_01",
            channel_id="ch-02",
            episode_id="ep_fail_01",
            title="Failed OOM Episode",
            job_state="FAILED",
            queued_at="2026-12-27T09:10:00Z",
            error={"code": "COLAB_CUDA_OOM", "message": "VRAM exhausted at clip 2"},
        )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_fail_02",
            channel_id="ch-03",
            episode_id="ep_fail_02",
            title="Failed Auth Episode",
            job_state="FAILED",
            queued_at="2026-12-27T09:05:00Z",
            error={"code": "HF_RATE_LIMIT", "message": "HTTP 429 from Hugging Face"},
        )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_comp_01",
            channel_id="ch-01",
            episode_id="ep_comp_01",
            title="Completed Master Episode",
            job_state="COMPLETED",
            queued_at="2026-12-27T08:00:00Z",
            outputs={"web_video_path": web_mp4_path, "poster_path": poster_path},
        )
        _seed_queue_job_direct(
            self.gcs_state,
            batch_job_id="bj_ep_comp_02",
            channel_id="ch-04",
            episode_id="ep_comp_02",
            title="Completed Second Episode",
            job_state="COMPLETED",
            queued_at="2026-12-27T07:55:00Z",
            outputs={"web_video_path": web_mp4_path, "poster_path": poster_path},
        )

        self._start_server()
        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="batch")
            try:
                page.wait_for_selector("#batchBacklogView", state="visible", timeout=10000)
                page.wait_for_function(
                    "() => document.getElementById('bbCountQueued').textContent.trim() === '196' && document.querySelectorAll('#bbJobsList .bb-job-row').length === 25",
                    timeout=10000,
                )

                # Verify Summary Bar + 200-item / 22-channel pagination + 0 horizontal overflow
                self.assertEqual(page.locator("#bbCountFailed").inner_text().strip(), "2")
                self.assertEqual(page.locator("#bbCountCompleted").inner_text().strip(), "2")
                self.assertEqual(page.locator("#bbJobsList .bb-job-row").count(), 25)
                self.assertIn("Showing 1–25 of 200 items", page.locator("#bbListCountTag").inner_text())
                self.assertIn("Page 1 / 8", page.locator("#bbPageIndicator").inner_text())
                self.assertLessEqual(page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth"), 0)

                # Page 2 navigation
                page.click("#bbPageNextBtn")
                self.assertIn("Page 2 / 8", page.locator("#bbPageIndicator").inner_text())
                self.assertIn("Showing 26–50 of 200 items", page.locator("#bbListCountTag").inner_text())

                # Status Filter: Completed -> inline playable <video> preview + GCS link
                page.locator('#bbStatusFilterGroup button[data-bb-status="completed"]').click()
                page.wait_for_function("() => document.querySelectorAll('#bbJobsList .bb-job-row').length === 2", timeout=8000)
                comp_row = page.locator('#bbJobsList .bb-job-row[data-batch-job-id="bj_ep_comp_01"]')
                comp_row.locator('button[data-action="bb-toggle-video"]').click()
                comp_row.locator("video.bb-inline-video").wait_for(state="visible", timeout=5000)
                self.assertTrue((comp_row.locator("video.bb-inline-video").get_attribute("src") or "").startswith("/api/files/"))
                self.assertEqual(comp_row.locator("a", has_text="GCS").count(), 1)

                # Status Filter: Failed -> visible diagnostics + Retry button -> click Retry!
                page.locator('#bbStatusFilterGroup button[data-bb-status="failed"]').click()
                page.wait_for_function("() => document.querySelectorAll('#bbJobsList .bb-job-row').length === 2", timeout=8000)
                fail_row = page.locator('#bbJobsList .bb-job-row[data-batch-job-id="bj_ep_fail_01"]')
                self.assertIn("COLAB_CUDA_OOM", fail_row.inner_text())
                fail_row.locator('button[data-action="bb-retry-job"]').click()
                page.wait_for_function("() => document.getElementById('bbCountQueued').textContent.trim() === '197'", timeout=8000)
                self.assertEqual(page.locator("#bbCountFailed").inner_text().strip(), "1")

                # Channel Filter: ch-05 + Cancel a queued item
                page.locator('#bbStatusFilterGroup button[data-bb-status="active"]').click()
                page.select_option("#bbChannelFilterSelect", "ch-05")
                page.wait_for_function(
                    "() => document.querySelectorAll('#bbJobsList .bb-job-row').length > 0 && Array.from(document.querySelectorAll('#bbJobsList .bb-job-row')).every(r => r.dataset.channelId === 'ch-05')",
                    timeout=8000,
                )
                first_ch5 = page.locator("#bbJobsList .bb-job-row").first
                first_ch5.locator('button[data-action="bb-cancel-job"]').click()
                page.wait_for_function("() => document.getElementById('bbCountQueued').textContent.trim() === '196'", timeout=8000)

                # Transient GCS 503 warning banner keeps last-good rows visible without crashing
                self.gcs_state.inject_list_failure(status_code=503, count=12)
                page.click("#batchBacklogRefreshBtn")
                page.locator("#bbGcsWarningBanner").wait_for(state="visible", timeout=8000)
                self.gcs_state.inject_list_failure(status_code=503, count=0)
                self.assertIn("GCS Sync Warning", page.locator("#bbGcsWarningText").inner_text())
                self.assertGreater(page.locator("#bbJobsList .bb-job-row").count(), 0)
            finally:
                context.close()
                browser.close()

        # --- Clean queue E2E: Empty refusal (EC-01), Auto-Continue + Telemetry + Stop (EC-09), Circuit Breaker (EC-08), Restart (EC-13) ---
        with self.gcs_state.lock:
            for k in list(self.gcs_state.objects.keys()):
                if k.startswith("queue/"):
                    del self.gcs_state.objects[k]
        _reset_batch_supervisor_state()

        worker_runs: List[int] = []
        session1_gate = threading.Event()
        cooldown_gate = threading.Event()
        fail_mode = {"fail": False}

        def _e2e_worker(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], **kwargs: Any) -> Dict[str, Any]:
            worker_runs.append(len(worker_runs) + 1)
            if fail_mode["fail"]:
                raise RuntimeError(f"COLAB_SESSION_LIMIT failure #{len(worker_runs)}")
            # Wait briefly so Playwright observes live Draining telemetry
            session1_gate.wait(timeout=3.0)
            return {
                "ok": True,
                "state": "completed",
                "receipt": {
                    "stop_reason": "session_soft_limit",
                    "episodes_completed": 1,
                    "clips_rendered": 3,
                },
            }

        def _e2e_cooldown(sec: float, cancel_event: threading.Event, wake_event: threading.Event) -> None:
            if fail_mode["fail"]:
                return
            cooldown_gate.set()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                if cancel_event.is_set() or wake_event.is_set():
                    break
                time.sleep(0.02)

        self._start_server(batch_worker_fn=_e2e_worker, batch_cooldown_wait_fn=_e2e_cooldown)

        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="batch")
            try:
                page.wait_for_selector("#batchBacklogView", state="visible", timeout=8000)

                # EC-01: Empty queue -> Start Backlog Auto-Run refuses cleanly with 0 launches
                page.click("#batchBacklogStartBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.toLowerCase().includes('empty')",
                    timeout=8000,
                )
                self.assertEqual(len(worker_runs), 0)

                # Seed active rendering job + queued job -> arm Auto-Continue -> start -> observe telemetry -> Stop disarms!
                _seed_queue_job_direct(
                    self.gcs_state,
                    batch_job_id="bj_ep_live_1",
                    channel_id="red-blue-surrealism",
                    episode_id="ep_live_1",
                    title="Live Draining Episode",
                    job_state="RENDERING",
                    active_clip_index=2,
                    clip_count=4,
                    lease_expires_epoch=time.time() + 1800.0,
                )
                _seed_queue_job_direct(
                    self.gcs_state,
                    batch_job_id="bj_ep_live_2",
                    channel_id="knightcore",
                    episode_id="ep_live_2",
                    title="Queued Next Episode",
                    job_state="QUEUED",
                    clip_count=3,
                )
                page.click("#batchBacklogRefreshBtn")
                page.wait_for_function("() => document.getElementById('bbCountQueued').textContent.trim() === '1'", timeout=8000)

                page.check("#batchBacklogAutoContinueCheck")
                page.click("#batchBacklogStartBtn")
                page.wait_for_function(
                    "() => document.getElementById('bbTelemetrySession').textContent.includes('Session #1')",
                    timeout=8000,
                )
                page.locator("#bbTelemetryCard").wait_for(state="visible", timeout=5000)
                self.assertEqual(page.locator("#bbWorkerStatePill").inner_text().strip(), "Draining")
                self.assertIn("Session #1", page.locator("#bbTelemetrySession").inner_text())
                self.assertIn("red-blue-surrealism", page.locator("#bbTelemetryChannel").inner_text())
                self.assertIn("Clip 2 / 4", page.locator("#bbTelemetryClip").inner_text())

                # Release session 1 -> enters COOLDOWN -> click Stop Backlog Runner (EC-09)
                session1_gate.set()
                self.assertTrue(cooldown_gate.wait(timeout=4.0))
                page.click("#batchBacklogRefreshBtn")
                page.wait_for_function(
                    "() => document.getElementById('bbWorkerStatePill').textContent.includes('Cooling Down')",
                    timeout=8000,
                )
                page.click("#batchBacklogStopBtn")
                page.wait_for_function(
                    "() => !document.getElementById('batchBacklogAutoContinueCheck').checked",
                    timeout=8000,
                )
                self.assertEqual(len(worker_runs), 1)

                # EC-08: Trigger 3-strike circuit breaker -> verify UI banner & failure causes
                _reset_batch_supervisor_state()
                fail_mode["fail"] = True
                page.click("#batchBacklogRefreshBtn")
                page.wait_for_function(
                    "() => document.getElementById('bbWorkerStatePill').textContent.trim() === 'Idle' || document.getElementById('bbWorkerStatePill').textContent.trim() === 'Draining'",
                    timeout=8000,
                )
                page.check("#batchBacklogAutoContinueCheck")
                page.click("#batchBacklogStartBtn")
                page.locator("#bbCircuitBreakerBox").wait_for(state="visible", timeout=10000)
                self.assertIn("Halted — Circuit Breaker", page.locator("#bbWorkerStatePill").inner_text())
                self.assertIn("BATCH_AUTOCONTINUE_CIRCUIT_OPEN", page.locator("#bbCircuitCode").inner_text())
                self.assertGreaterEqual(page.locator("#bbCircuitFailures li").count(), 1)
            finally:
                context.close()
                browser.close()

        # EC-13: Simulate Studio server restart while remote Colab worker holds valid lease in GCS
        _reset_batch_supervisor_state()
        self._start_server()
        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="batch")
            try:
                page.wait_for_selector("#batchBacklogView", state="visible", timeout=8000)
                page.wait_for_function("() => document.getElementById('bbCountRunning').textContent.trim() === '1'", timeout=8000)
                self.assertEqual(page.locator("#bbWorkerStatePill").inner_text().strip(), "Draining")
                self.assertTrue(page.locator("#bbWorkerRemoteTag").is_visible())
                page.locator("#bbTelemetryCard").wait_for(state="visible", timeout=5000)
                self.assertIn("ep_live_1", page.locator("#bbTelemetryEpisode").inner_text())
                self.assertIn("Clip 2 / 4", page.locator("#bbTelemetryClip").inner_text())
            finally:
                context.close()
                browser.close()

        self.assertEqual(self.console_errors, [], f"Console errors: {self.console_errors}")
        self.assertEqual(self.page_errors, [], f"Page errors: {self.page_errors}")


if __name__ == "__main__":
    unittest.main()
