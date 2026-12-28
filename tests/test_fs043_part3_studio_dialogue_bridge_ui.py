"""
Comprehensive Part 3 Verification Suite for FS-043:
  1. Static `node --check` on single embedded Studio `<script>`, Voice Studio HTML defaults,
     and Node-vs-Python exact parity for Transcript Sanity Guard (EC-01 Latin, EC-02 CJK)
     and §4.1 Timeline Fit & 8-tier Resize math (including FS-042 `51m` chained tiers).
  2. Live loopback `FilmsLocalServer` HTTP API + real `/opt/homebrew/bin/ffmpeg` & `ffprobe`
     verification: `GET /api/voice-studio/dialogue-takes`, `voice_transcribe`, speaking-rate
     guard (`TRANSCRIPT_DURATION_MISMATCH`), non-destructive `clip_fit` overflow (EC-04),
     real FFmpeg lock trim (`trim_start_sec`/`trim_end_sec`) & atomic `clear_previous_owner`,
     EC-16 `>15s` voice enrichment, `POST /api/channels/<cid>/dialogue/assemble` (heterogeneous
     24 kHz + 48 kHz mix EC-06, overlap EC-07, Range 206 playback, cache hit, fail-fast 400
     for EC-05 overflow / EC-08 detached speaker / missing audio), `/clips/compile` &
     `/reroll-clip` with `dialogue_track` (EC-09), and `/episodes/publish`, `/colab/launch`
     (`publish_first=True` and `False`), `/batch/enqueue` under default `realism_30step`
     (verifying root-cause `_align_manifest_for_target_profile` fix).
  3. Live Headless Chromium Playwright E2E against real `FilmsLocalServer` asserting zero
     browser console errors and zero uncaught page errors across Voice Studio hardening &
     Episode Studio `{Custom Clip Builder}` Character<->Voice + Dialogue Track + Resize +
     Assemble + Publish flows.

Self-contained (zero `from tests.*` imports) so it runs cleanly under `/opt/anaconda3/bin/python3`
even when site-packages contains an unrelated `tests` package.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import http.client
import http.cookiejar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
import threading
import unittest
import urllib.parse
import urllib.request
import wave
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom.channels import (
    canonicalize_dialogue_spoken_text,
    recommend_fitting_frame_tier,
    resolve_dialogue_timeline_spec,
)
from platodoom.films import (
    FilmsLocalServer,
    _CSRF_HEADER_NAME,
    _SESSION_COOKIE_NAME,
    _render_studio_html,
)
from platodoom.gcs_storage import FilmsGCSStore
from platodoom.voice_studio import evaluate_transcript_duration_sanity

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None


TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _make_sine_wav_bytes(
    *,
    duration_sec: float,
    sample_rate: int = 48000,
    channels: int = 1,
    freq_hz: float = 220.0,
    amplitude: float = 0.28,
) -> bytes:
    """Generates a valid PCM-16 RIFF WAV with a clean voiced-level sine waveform."""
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
            if channels == 1:
                chunk.extend(packed)
            else:
                chunk.extend(packed * channels)
        wf.writeframes(bytes(chunk))
    return buf.getvalue()


def _ffprobe_wav_bytes(wav_bytes: bytes) -> Dict[str, Any]:
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tf.write(wav_bytes)
        tmp_p = tf.name
    try:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=sample_rate,channels,duration,duration_ts,nb_samples",
                "-of",
                "json",
                tmp_p,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        info = json.loads(proc.stdout)["streams"][0]
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            nframes = wf.getnframes()
            sr = wf.getframerate()
            ch = wf.getnchannels()
        return {
            "sample_rate": int(info["sample_rate"]),
            "channels": int(info["channels"]),
            "duration": float(info["duration"]),
            "nframes": int(nframes),
            "wave_sr": int(sr),
            "wave_ch": int(ch),
        }
    finally:
        try:
            os.unlink(tmp_p)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Self-Contained Range-Capable Loopback Fake GCS HTTP Server (200 / 206 / 416)
# ---------------------------------------------------------------------------
class _FS043GCSState:
    def __init__(self, bucket: str = "platodoom-films-fs043") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.resumable: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []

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

    def get_bytes(self, name: str) -> Optional[bytes]:
        with self.lock:
            rec = self.objects.get(name)
            return bytes(rec["_bytes"]) if rec is not None else None

    def get_json(self, name: str) -> Any:
        raw = self.get_bytes(name)
        return json.loads(raw.decode("utf-8")) if raw is not None else None

    def write_count(self, prefix: str = "") -> int:
        with self.lock:
            return sum(1 for op, nm, _ in self.op_log if op == "PUT" and nm.startswith(prefix))


def _start_gcs_server(state: _FS043GCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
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
                if code == 200:
                    self._send_json(200, {"done": True, "resource": res})
                else:
                    self._send_json(code, res)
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
            if not parsed.path.startswith("/resumable/"):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            sid = parsed.path[len("/resumable/"):]
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""
            with state.lock:
                sess = state.resumable.get(sid)
                if sess is None:
                    self._send_json(404, {"error": {"code": 404, "message": "Session Not Found"}})
                    return
                sess["buf"].extend(body)
                cr = self.headers.get("Content-Range", "")
                done = True
                m_cr = re.match(r"bytes (\d+)-(\d+)/(\d+)", cr)
                if m_cr and int(m_cr.group(2)) + 1 < int(m_cr.group(3)):
                    done = False
                if done:
                    state.resumable.pop(sid, None)
                    name = sess["name"]
                    ctype = sess["ctype"]
                    meta = sess["meta"]
                    if_gen = sess["if_gen"]
                    final_bytes = bytes(sess["buf"])
            if not done:
                self.send_response(308)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code, res = self._commit_object(name, final_bytes, ctype, meta, if_gen)
            self._send_json(code, res)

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
            if not parsed.path.startswith(o_base):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            obj_name = urllib.parse.unquote(parsed.path[len(o_base):])
            with state.lock:
                existed = state.objects.pop(obj_name, None) is not None
                state.op_log.append(("DELETE", obj_name, {"existed": existed}))
            if not existed:
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            self.send_response(204)
            self.end_headers()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base}/storage/v1",
        upload_api_base=f"{base}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs043-token"},
    )
    gcs._get_token = lambda force_refresh=False: "fake-fs043-token"  # type: ignore[method-assign]
    return httpd, base, gcs


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    cookie: Optional[str] = None,
    csrf: Optional[str] = None,
    origin: Optional[str] = None,
    json_body: Optional[Any] = None,
    extra_headers: Optional[Mapping[str, str]] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30.0)
    headers: Dict[str, str] = {"Host": f"127.0.0.1:{port}"}
    if cookie:
        headers["Cookie"] = f"{_SESSION_COOKIE_NAME}={cookie}"
    if csrf:
        headers[_CSRF_HEADER_NAME] = csrf
    if origin:
        headers["Origin"] = origin
    elif method in ("POST", "PATCH", "PUT", "DELETE"):
        headers["Origin"] = f"http://127.0.0.1:{port}"
    body_bytes: Optional[bytes] = None
    if json_body is not None:
        body_bytes = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    try:
        conn.request(method, path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_hdrs, raw
    finally:
        conn.close()


def _bootstrap_session(server: FilmsLocalServer) -> Tuple[str, str]:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    with opener.open(server.launch_url, timeout=10.0) as resp:
        html_body = resp.read().decode("utf-8", errors="replace")
    sid = next((c.value for c in jar if c.name == _SESSION_COOKIE_NAME), "")
    assert sid, "Missing loopback session cookie after launch_url exchange"
    m_csrf = re.search(r'const CSRF_TOKEN = "([^"]+)"', html_body)
    csrf = m_csrf.group(1) if m_csrf else server.csrf_token
    return sid, csrf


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


def _seed_fs043_world(state: _FS043GCSState) -> Dict[str, Any]:
    """Seeds characters, structured voices (including >15s EC-16 voice), cleanup jobs, and synth takes."""
    state.seed("refs/people/sir_todd.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/people/lady_vera.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/sets/neon_plaza.png", TINY_PNG_BYTES, "image/png")
    state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})

    # Voice 1: knight_voice (12.0s, initially unbound or bound to sir_todd)
    wav_knight_ref = _make_sine_wav_bytes(duration_sec=12.0, sample_rate=48000, freq_hz=180.0)
    state.seed("refs/voices/knight_voice/master_ref.wav", wav_knight_ref, "audio/wav")
    state.seed_json(
        "refs/voices/knight_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "knight_voice",
            "display_name": "Sir Todd Baritone",
            "origin": "cloned_recording",
            "language": "English",
            "ref_text": "Hold the gate until dawn when the signal flares over the ridge and nobody moves before my word is given.",
            "duration_sec": 12.0,
            "sample_rate": 48000,
            "has_lora": False,
            "cleanup_applied": True,
            "default_character_ref": None,
            "created_at": "2026-12-27T10:00:00Z",
            "updated_at": "2026-12-27T10:00:00Z",
        },
    )

    # Voice 2: vera_voice (8.0s, bound to lady_vera.png)
    wav_vera_ref = _make_sine_wav_bytes(duration_sec=8.0, sample_rate=24000, freq_hz=310.0)
    state.seed("refs/voices/vera_voice/master_ref.wav", wav_vera_ref, "audio/wav")
    state.seed_json(
        "refs/voices/vera_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "vera_voice",
            "display_name": "Lady Vera Crisp",
            "origin": "designed_qwen3",
            "language": "English",
            "ref_text": "Keep your lantern low along the rain slick alley and listen closely for footsteps.",
            "duration_sec": 8.0,
            "sample_rate": 24000,
            "has_lora": False,
            "cleanup_applied": False,
            "default_character_ref": "refs/people/lady_vera.png",
            "created_at": "2026-12-27T10:05:00Z",
            "updated_at": "2026-12-27T10:05:00Z",
        },
    )

    # Voice 3 (EC-16): narrator_long (20.0s > 15.0s legacy cap!)
    wav_long_ref = _make_sine_wav_bytes(duration_sec=20.0, sample_rate=48000, freq_hz=150.0)
    state.seed("refs/voices/narrator_long/master_ref.wav", wav_long_ref, "audio/wav")
    state.seed_json(
        "refs/voices/narrator_long/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "narrator_long",
            "display_name": "Epic Long Narrator",
            "origin": "cloned_recording",
            "language": "English",
            "ref_text": "In the shadow of the neon citadel every knight remembers the oath spoken beneath the storm clouds before dawn broke across the iron bridge.",
            "duration_sec": 20.0,
            "sample_rate": 48000,
            "has_lora": False,
            "cleanup_applied": True,
            "default_character_ref": None,
            "created_at": "2026-12-27T10:06:00Z",
            "updated_at": "2026-12-27T10:06:00Z",
        },
    )

    # Completed voice_synthesize take 1 (48 kHz VoxCPM2, 2.8s)
    take1_wav = _make_sine_wav_bytes(duration_sec=2.8, sample_rate=48000, freq_hz=200.0)
    take1_path = "voice_studio/jobs/job_synth_todd/outputs/take_00.wav"
    state.seed(take1_path, take1_wav, "audio/wav")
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
            "target_clip_duration_sec": None,
            "target_num_frames": None,
            "params": {
                "voice_id": "knight_voice",
                "text": "Hold the line right here!",
                "language": "English",
            },
            "outputs": [
                {
                    "index": 0,
                    "filename": "take_00.wav",
                    "gcs_object_path": take1_path,
                    "duration_sec": 2.8,
                    "sample_rate": 48000,
                    "measured_lufs": -17.0,
                    "measured_true_peak_dbfs": -2.1,
                }
            ],
            "created_at": "2026-12-27T11:00:00Z",
            "updated_at": "2026-12-27T11:00:05Z",
        },
    )

    # Completed voice_synthesize take 2 (24 kHz Qwen3-TTS, 2.6s — heterogeneous sample rate EC-06!)
    take2_wav = _make_sine_wav_bytes(duration_sec=2.6, sample_rate=24000, freq_hz=330.0)
    take2_path = "voice_studio/jobs/job_synth_vera/outputs/take_00.wav"
    state.seed(take2_path, take2_wav, "audio/wav")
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
            "target_clip_duration_sec": 5.0,
            "target_num_frames": 124,
            "params": {
                "voice_id": "vera_voice",
                "text": "Right behind you, Sir Todd!",
                "language": "English",
            },
            "outputs": [
                {
                    "index": 0,
                    "filename": "take_00.wav",
                    "gcs_object_path": take2_path,
                    "duration_sec": 2.6,
                    "sample_rate": 24000,
                    "measured_lufs": -16.8,
                    "measured_true_peak_dbfs": -1.9,
                }
            ],
            "created_at": "2026-12-27T11:01:00Z",
            "updated_at": "2026-12-27T11:01:05Z",
        },
    )

    # Completed overflowing synth take (5.4s against 5s target window — EC-04 non-destructive!)
    take3_wav = _make_sine_wav_bytes(duration_sec=5.4, sample_rate=48000, freq_hz=260.0)
    take3_path = "voice_studio/jobs/job_synth_overflow/outputs/take_00.wav"
    state.seed(take3_path, take3_wav, "audio/wav")
    state.seed_json(
        "voice_studio/jobs/job_synth_overflow/job.json",
        {
            "schema_version": "1.0",
            "job_id": "job_synth_overflow",
            "job_type": "voice_synthesize",
            "engine": "voxcpm2",
            "synthesis_mode": "controllable_clone",
            "voice_id": "knight_voice",
            "status": "completed",
            "target_clip_duration_sec": 5.0,
            "target_num_frames": 124,
            "params": {
                "voice_id": "knight_voice",
                "text": "We stand together beneath the iron bridge until the morning light breaks.",
                "language": "English",
            },
            "outputs": [
                {
                    "index": 0,
                    "filename": "take_00.wav",
                    "gcs_object_path": take3_path,
                    "duration_sec": 5.4,
                    "sample_rate": 48000,
                }
            ],
            "created_at": "2026-12-27T11:02:00Z",
            "updated_at": "2026-12-27T11:02:05Z",
        },
    )

    # Completed voice_cleanup job (10.0s with auto-ASR transcript — for trim lock & ASR prefill tests)
    clean_wav = _make_sine_wav_bytes(duration_sec=10.0, sample_rate=48000, freq_hz=210.0)
    clean_path = "voice_studio/jobs/job_cleanup_asr/outputs/cleaned.wav"
    state.seed(clean_path, clean_wav, "audio/wav")
    state.seed_json(
        "voice_studio/jobs/job_cleanup_asr/job.json",
        {
            "schema_version": "1.0",
            "job_id": "job_cleanup_asr",
            "job_type": "voice_cleanup",
            "engine": "audio_hygiene",
            "status": "completed",
            "params": {"source_gcs_path": "voice_studio/uploads/raw_01.wav"},
            "outputs": [
                {
                    "index": 0,
                    "filename": "cleaned.wav",
                    "gcs_object_path": clean_path,
                    "duration_sec": 10.0,
                    "sample_rate": 48000,
                    "detected_transcript": "This is a clean whispered studio voice test recorded for cloning accuracy.",
                    "detected_language": "English",
                    "detected_word_count": 12,
                    "asr_model_id": "openai/whisper-large-v3-turbo",
                    "audio_metrics": {
                        "measured_lufs": -17.0,
                        "measured_true_peak_dbfs": -1.8,
                        "measured_trailing_silence_sec": 0.15,
                    },
                }
            ],
            "created_at": "2026-12-27T11:03:00Z",
            "updated_at": "2026-12-27T11:03:05Z",
        },
    )

    return {
        "take1_path": take1_path,
        "take2_path": take2_path,
        "take3_path": take3_path,
        "clean_path": clean_path,
    }


class TestFS043Part3StaticSyntaxAndJsParity(unittest.TestCase):
    """Static `node --check`, Voice Studio HTML defaults, and JS-vs-Python math/sanity parity."""

    def test_01_single_script_node_check_and_voice_studio_defaults(self) -> None:
        html = _render_studio_html("tok-fs043-p3-static", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1, "Studio HTML must contain exactly one <script> block.")

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Studio JS syntax error:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Default cloning mode is VoxCPM2 Controllable, NOT Ultimate
        m_ctrl = re.search(r'<button[^>]+id="vocSynthModeControllableBtn"[^>]*>', html)
        m_ult = re.search(r'<button[^>]+id="vocSynthModeUltimateBtn"[^>]*>', html)
        self.assertIsNotNone(m_ctrl)
        self.assertIsNotNone(m_ult)
        self.assertIn("active", m_ctrl.group(0))
        self.assertNotIn("active", m_ult.group(0))

        # Default clip window is None (value="" selected) + all 8 tiers present
        m_sel = re.search(r'<select[^>]+id="vocSynthClipTierSelect"[^>]*>([\s\S]*?)</select>', html)
        self.assertIsNotNone(m_sel)
        sel_html = m_sel.group(1)
        self.assertIn('<option value="" selected>None (No clip gate)</option>', sel_html)
        for val in ("5", "10", "15", "4.25", "6.375", "8.5", "10.625", "12.75"):
            self.assertIn(f'value="{val}"', sel_html, f"Missing clip tier option value={val}")
        self.assertNotIn('value="5" selected', sel_html)

        # Separated Quick Voice Clone vs Optional Own-Voice LoRA cards (zero sequential 1./2. headings)
        self.assertIn('id="vocQuickCloneCard"', html)
        self.assertIn('id="vocOptionalLoraCard"', html)
        self.assertIn("Quick Voice Clone (No LoRA Needed)", html)
        self.assertIn("Optional Own-Voice LoRA Fine-Tuning", html)
        self.assertNotIn("1. Pre-Clone Audio Hygiene Cleanup", html)
        self.assertNotIn("2. Train VoxCPM2 Own-Voice LoRA", html)

        # New bridge modals + controls present
        for marker in (
            'id="vocSendToClipModal"',
            'id="kcPickTakeModal"',
            'id="vocCleanupAsrStatusBanner"',
            'id="vocSynthRefRatePill"',
            'id="vocEditAutoTranscribeBtn"',
            'id="vocLockTrimStartInput"',
            'id="vocLockTrimEndInput"',
            'id="vocLockClearPrevOwnerCheck"',
        ):
            self.assertIn(marker, html, f"Missing FS-043 Part 3 DOM marker: {marker}")

        # Forbidden Qwen SFT strings and FS-042 banned cap strings remain absent
        self.assertNotIn("sft_12hz", html.lower())
        self.assertNotIn("train qwen", html.lower())
        self.assertNotIn("Max 24 Clips Reached", html)

    def test_02_node_vs_python_transcript_sanity_and_timeline_fit_parity(self) -> None:
        html = _render_studio_html("tok-fs043-p3-parity", 8765)
        js_src = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)[0]

        def _extract_const(name: str) -> str:
            m = re.search(rf"const {name}\s*=\s*[\s\S]*?;", js_src)
            self.assertIsNotNone(m, f"Missing JS const {name}")
            assert m is not None
            return m.group(0)

        def _extract_fn(name: str) -> str:
            m = re.search(rf"function {name}\([^)]*\)\s*\{{[\s\S]*?\n  \}}", js_src)
            self.assertIsNotNone(m, f"Missing JS function {name}")
            assert m is not None
            return m.group(0)

        harness = "\n".join(
            [
                _extract_const("KC_CONTINUATION_OVERLAP_FRAMES"),
                _extract_const("KC_CONTINUATION_OVERLAP_VIDEO_TOKENS"),
                _extract_const("KC_CONTINUATION_OVERLAP_AUDIO_TOKENS"),
                _extract_const("KC_CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES"),
                _extract_const("KC_VALID_CHAIN_EXTENSION_FRAMES"),
                _extract_const("KC_CHAIN_CONTINUATION"),
                _extract_const("KC_DIALOGUE_STANDALONE_TOKENS"),
                _extract_const("KC_DIALOGUE_CHAINED_TOKENS"),
                _extract_const("KC_DIALOGUE_CHAINED_CANONICAL_NUM_FRAMES"),
                _extract_const("KC_DIALOGUE_TAIL_MARGIN_SEC"),
                _extract_fn("kcIsLegacyContinuation"),
                _extract_fn("kcResolveContinuation"),
                _extract_fn("kcVisibleFramesForClip"),
                _extract_fn("evaluateTranscriptSanityJS"),
                _extract_fn("canonicalizeDialogueSpokenTextJS"),
                _extract_fn("resolveDialogueTimelineSpecJS"),
                _extract_fn("recommendFittingFrameTierJS"),
                """
const sanityCases = [
  ["Hello world", 12.0],
  ["Hold the gate until dawn when the signal flares over the ridge and nobody moves before my word is given.", 10.0],
  ["你好世界欢迎来到语音工作室测试", 8.0],
  ["你好", 10.0],
  ["Short clip.", 4.5],
];
const sanityOut = sanityCases.map(([t, d]) => evaluateTranscriptSanityJS(t, d));

const canonCases = [
  "Hold the line",
  "Hold the line!",
  "Hold ~~the~~ line",
  "\\"Move now\\"",
];
const canonOut = canonCases.map((t) => canonicalizeDialogueSpokenTextJS(t));

const standaloneSpecs = [124, 243, 362].map((nf) => resolveDialogueTimelineSpecJS({ num_frames: nf, chain_from_previous: false }));
const chainedSpecs = [102, 153, 204, 255, 306].map((ext) =>
  resolveDialogueTimelineSpecJS({
    num_frames: KC_DIALOGUE_CHAINED_CANONICAL_NUM_FRAMES[ext],
    chain_from_previous: true,
    continuation: { overlap_frames: 39, extension_frames: ext, window_frames: 39 + ext },
  })
);
const recStandalone = [3.5, 5.2, 11.0, 16.0].map((s) => recommendFittingFrameTierJS(s, false));
const recChained = [3.8, 5.5, 7.8, 9.9, 12.0, 13.5].map((s) => recommendFittingFrameTierJS(s, true));

console.log(JSON.stringify({ sanityOut, canonOut, standaloneSpecs, chainedSpecs, recStandalone, recChained }));
""",
            ]
        )

        proc = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"Node parity harness failed:\n{proc.stderr}")
        js_res = json.loads(proc.stdout)

        # 1. Transcript sanity parity (EC-01 Latin, EC-02 CJK)
        sanity_cases = [
            ("Hello world", 12.0),
            ("Hold the gate until dawn when the signal flares over the ridge and nobody moves before my word is given.", 10.0),
            ("你好世界欢迎来到语音工作室测试", 8.0),
            ("你好", 10.0),
            ("Short clip.", 4.5),
        ]
        for (txt, dur), js_ev in zip(sanity_cases, js_res["sanityOut"]):
            py_ev = evaluate_transcript_duration_sanity(txt, dur)
            self.assertEqual(js_ev["ok"], py_ev["ok"], f"ok mismatch for {txt!r}/{dur}")
            self.assertEqual(js_ev["enforced"], py_ev["enforced"])
            self.assertEqual(js_ev["code"], py_ev["code"])
            self.assertEqual(js_ev["script_class"], py_ev["script_class"])
            self.assertEqual(js_ev["unit"], py_ev["unit"])
            self.assertEqual(js_ev["count"], py_ev["count"])

        # 2. Canonicalize spoken text parity
        for raw_t, js_ct in zip(["Hold the line", "Hold the line!", "Hold ~~the~~ line", '"Move now"'], js_res["canonOut"]):
            self.assertEqual(js_ct, canonicalize_dialogue_spoken_text(raw_t))

        # 3. All 8 standalone + FS-042 51m chained timeline specs parity
        for nf, js_sp in zip([124, 243, 362], js_res["standaloneSpecs"]):
            py_sp = resolve_dialogue_timeline_spec(nf, chain_from_previous=False)
            self.assertEqual(js_sp["target_audio_tokens"], py_sp["target_audio_tokens"])
            self.assertAlmostEqual(js_sp["clip_duration_sec"], py_sp["clip_duration_sec"], places=4)
            self.assertAlmostEqual(js_sp["max_spoken_end_sec"], py_sp["max_spoken_end_sec"], places=4)

        for ext, js_sp in zip([102, 153, 204, 255, 306], js_res["chainedSpecs"]):
            py_sp = resolve_dialogue_timeline_spec(ext, chain_from_previous=True)
            self.assertEqual(js_sp["target_audio_tokens"], py_sp["target_audio_tokens"])
            self.assertAlmostEqual(js_sp["clip_duration_sec"], py_sp["clip_duration_sec"], places=4)
            self.assertAlmostEqual(js_sp["max_spoken_end_sec"], py_sp["max_spoken_end_sec"], places=4)

        # 4. Resize recommendation parity (including canonical num_frames mapping on 153f & 255f!)
        for req_s, js_rec in zip([3.5, 5.2, 11.0, 16.0], js_res["recStandalone"]):
            py_rec = recommend_fitting_frame_tier(req_s, chain_from_previous=False)
            if py_rec is None:
                self.assertIsNone(js_rec)
            else:
                self.assertEqual(js_rec["recommended_frame_count"], py_rec["recommended_frame_count"])
                self.assertEqual(js_rec["canonical_num_frames"], py_rec["recommended_frame_count"])

        expected_canonical_chained = {102: 124, 153: 243, 204: 243, 255: 362, 306: 362}
        for req_s, js_rec in zip([3.8, 5.5, 7.8, 9.9, 12.0, 13.5], js_res["recChained"]):
            py_rec = recommend_fitting_frame_tier(req_s, chain_from_previous=True)
            if py_rec is None:
                self.assertIsNone(js_rec)
            else:
                self.assertEqual(js_rec["recommended_frame_count"], py_rec["recommended_frame_count"])
                self.assertEqual(
                    js_rec["canonical_num_frames"],
                    expected_canonical_chained[py_rec["recommended_frame_count"]],
                )


class TestFS043Part3HttpApiAndRealFfmpeg(unittest.TestCase):
    """Live loopback `FilmsLocalServer` HTTP API + real FFmpeg/FFprobe roundtrip verification."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="platodoom_fs043_p3_api_")
        self.cfg_path = Path(self._tmp_dir.name) / "config.json"
        self.gcs_state = _FS043GCSState(bucket="platodoom-films-fs043-api")
        self.seeded = _seed_fs043_world(self.gcs_state)
        self.gcs_httpd, self.gcs_base, self.gcs_store = _start_gcs_server(self.gcs_state)
        self.env = {
            **os.environ,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "PLATODOOM_FILMS_GCS_BUCKET": self.gcs_state.bucket,
        }
        self.server = FilmsLocalServer(env=self.env, gcs_store=self.gcs_store)
        self.server.start()
        self.port = self.server.port
        self.cookie, self.csrf = _bootstrap_session(self.server)

    def tearDown(self) -> None:
        try:
            self.server.stop()
        finally:
            self.gcs_httpd.shutdown()
            self.gcs_httpd.server_close()
            self._tmp_dir.cleanup()

    def test_01_voice_studio_takes_transcribe_sanity_guard_trim_lock_and_ec16(self) -> None:
        # 1. Status contracts + transcribing busy state
        self.gcs_state.seed_json(
            "voice_studio/session/active.json",
            {
                "session_id": "vs_sess_01",
                "state": "transcribing",
                "gpu_name": "NVIDIA L4",
                "gpu_vram_gib": 24.0,
                "gpu_tier": "l4",
                "active_engine": "whisper_asr",
                "active_job_id": "job_asr_live",
                "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        )
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        self.assertEqual(st, 200)
        st_doc = json.loads(raw)
        self.assertTrue(st_doc["queue_summary"]["is_busy"])
        self.assertEqual(len(st_doc["contracts"]["minimax_all_clip_tiers"]), 8)
        self.assertEqual(st_doc["contracts"]["legacy_h3_max_voice_ref_sec"], 15.0)
        self.assertEqual(st_doc["contracts"]["transcript_sanity"]["min_duration_sec"], 6.0)

        # 2. GET /api/voice-studio/dialogue-takes (filters + invalid limit)
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/dialogue-takes?limit=50", cookie=self.cookie)
        self.assertEqual(st, 200)
        takes_all = json.loads(raw)
        self.assertTrue(takes_all["ok"])
        self.assertEqual(takes_all["count"], 3)
        self.assertTrue(all(t["preview_url"].startswith("/api/voice-studio/media?path=") for t in takes_all["takes"]))

        st, _, raw = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/dialogue-takes?character_ref=" + urllib.parse.quote("refs/people/lady_vera.png", safe=""),
            cookie=self.cookie,
        )
        self.assertEqual(st, 200)
        takes_vera = json.loads(raw)
        self.assertEqual(takes_vera["count"], 1)
        self.assertEqual(takes_vera["takes"][0]["voice_id"], "vera_voice")

        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/dialogue-takes?q=iron+bridge", cookie=self.cookie)
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["count"], 1)

        st_bad_lim, _, _ = _http_req(self.port, "GET", "/api/voice-studio/dialogue-takes?limit=999", cookie=self.cookie)
        self.assertEqual(st_bad_lim, 400)

        # 3. EC-01 Latin mismatch rejected with HTTP 400 on BOTH /validate and /jobs with 0 GCS writes
        writes_before = self.gcs_state.write_count("voice_studio/jobs/")
        for endpoint in ("/api/voice-studio/validate", "/api/voice-studio/jobs"):
            st_e, _, raw_e = _http_req(
                self.port,
                "POST",
                endpoint,
                cookie=self.cookie,
                csrf=self.csrf,
                json_body={
                    "job_type": "voice_synthesize",
                    "engine": "voxcpm2",
                    "synthesis_mode": "ultimate_clone",
                    "voice_id": "knight_voice",
                    "text": "Hello knight.",
                    "prompt_text": "Too short.",
                },
            )
            self.assertEqual(st_e, 400, f"{endpoint} failed: {raw_e.decode('utf-8', 'replace')}")
            self.assertEqual(json.loads(raw_e)["code"], "TRANSCRIPT_DURATION_MISMATCH")
        self.assertEqual(self.gcs_state.write_count("voice_studio/jobs/"), writes_before)

        # 4. EC-02 CJK valid transcript passes /validate cleanly
        st_cjk, _, raw_cjk = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/validate",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "synthesis_mode": "ultimate_clone",
                "voice_id": "vera_voice",
                "text": "你好世界！",
                "prompt_text": "你好世界欢迎来到语音工作室测试声音样本",
            },
        )
        self.assertEqual(st_cjk, 200, raw_cjk.decode("utf-8", "replace"))
        self.assertTrue(json.loads(raw_cjk)["transcript_sanity"]["ok"])

        # 5. voice_transcribe job creation
        st_tr, _, raw_tr = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/jobs",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_transcribe",
                "engine": "whisper_asr",
                "voice_id": "knight_voice",
                "apply_to_voice_meta": True,
            },
        )
        self.assertEqual(st_tr, 200, raw_tr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(raw_tr)["job"]["job_type"], "voice_transcribe")

        # 6. EC-04 non-destructive overflow returns BOTH clip_fit AND backward-compatible clip_duration_check
        st_ov, _, raw_ov = _http_req(
            self.port, "GET", "/api/voice-studio/jobs/job_synth_overflow", cookie=self.cookie
        )
        self.assertEqual(st_ov, 200)
        ov_out0 = json.loads(raw_ov)["job"]["outputs"][0]
        self.assertFalse(ov_out0["clip_fit"]["fits"])
        self.assertEqual(ov_out0["clip_fit"]["warning_code"], "DIALOGUE_EXCEEDS_TARGET_WINDOW")
        self.assertEqual(ov_out0["clip_fit"]["recommended_num_frames"], 243)
        self.assertEqual(ov_out0["clip_duration_check"]["code"], "DIALOGUE_EXCEEDS_CLIP_DURATION")

        # 7. Real FFmpeg trim_start_sec/trim_end_sec + atomic clear_previous_owner on lock-voice
        st_lk, _, raw_lk = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/voices/vera_trimmed/lock",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_id": "job_cleanup_asr",
                "output_index": 0,
                "display_name": "Vera Trimmed",
                "ref_text": "This is a clean whispered studio voice test.",
                "language": "English",
                "default_character_ref": "refs/people/lady_vera.png",
                "trim_start_sec": 1.0,
                "trim_end_sec": 7.0,
                "clear_previous_owner": True,
            },
        )
        self.assertEqual(st_lk, 200, raw_lk.decode("utf-8", "replace"))
        lk_doc = json.loads(raw_lk)
        self.assertTrue(lk_doc["trimmed"])
        self.assertIn("vera_voice", lk_doc["cleared_previous_owner_voice_ids"])
        trimmed_wav = self.gcs_state.get_bytes("refs/voices/vera_trimmed/master_ref.wav")
        self.assertIsNotNone(trimmed_wav)
        probe = _ffprobe_wav_bytes(trimmed_wav)
        self.assertAlmostEqual(probe["duration"], 6.0, delta=0.15)
        self.assertIsNone(self.gcs_state.get_json("refs/voices/vera_voice/voice_meta.json")["default_character_ref"])

        # 8. PATCH /api/voice-studio/voices/<id> one-to-one reassignment back to vera_voice
        st_p, _, raw_p = _http_req(
            self.port,
            "PATCH",
            "/api/voice-studio/voices/vera_voice",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"default_character_ref": "refs/people/lady_vera.png", "clear_previous_owner": True},
        )
        self.assertEqual(st_p, 200, raw_p.decode("utf-8", "replace"))
        self.assertIsNone(self.gcs_state.get_json("refs/voices/vera_trimmed/voice_meta.json")["default_character_ref"])

        # 9. GET /api/channels/knightcore enriches voices with EC-16 metadata
        st_ch, _, raw_ch = _http_req(self.port, "GET", "/api/channels/knightcore", cookie=self.cookie)
        self.assertEqual(st_ch, 200)
        voices_by_id = {v.get("voice_id"): v for v in json.loads(raw_ch)["voices"]}
        self.assertTrue(voices_by_id["narrator_long"]["exceeds_legacy_h3_voice_ref_cap"])
        self.assertTrue(voices_by_id["narrator_long"]["valid_for_voice_studio_dialogue"])
        self.assertFalse(voices_by_id["knight_voice"]["exceeds_legacy_h3_voice_ref_cap"])

    def test_02_dialogue_assemble_real_ffmpeg_mix_overlap_and_fail_fast_errors(self) -> None:
        vis_refs = [
            {"picture_slot": 1, "kind": "person", "object_path": "refs/people/sir_todd.png", "drive_name": "sir_todd.png"},
            {"picture_slot": 2, "kind": "person", "object_path": "refs/people/lady_vera.png", "drive_name": "lady_vera.png"},
        ]
        # 1. Heterogeneous 24 kHz + 48 kHz 2-character mix on 10s (243f -> T_aud=405)
        lines = [
            {
                "line_id": "line_01",
                "speaker_type": "character",
                "character_ref": "refs/people/sir_todd.png",
                "voice_id": "knight_voice",
                "audio_gcs_path": self.seeded["take1_path"],
                "spoken_text": "Hold the line right here!",
                "language": "English",
                "start_offset_sec": 0.25,
                "duration_sec": 2.8,
                "gain_db": 0.0,
            },
            {
                "line_id": "line_02",
                "speaker_type": "character",
                "character_ref": "refs/people/lady_vera.png",
                "voice_id": "vera_voice",
                "audio_gcs_path": self.seeded["take2_path"],
                "spoken_text": "Right behind you, Sir Todd!",
                "language": "English",
                "start_offset_sec": 3.35,
                "duration_sec": 2.6,
                "gain_db": 0.0,
            },
        ]
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_mix",
                "clip_index": 1,
                "visual_references": vis_refs,
                "lines": lines,
                "num_frames": 243,
                "target_frame_count": 243,
            },
        )
        self.assertEqual(st, 200, raw.decode("utf-8", "replace"))
        asm = json.loads(raw)
        self.assertTrue(asm["ok"])
        self.assertFalse(asm["cache_hit"])
        self.assertTrue(asm["preview_url"].startswith("/api/channels/knightcore/assets/"))

        dt = asm["dialogue_track"]
        master_bytes = self.gcs_state.get_bytes(dt["assembled_master_48k_gcs_path"])
        guide_bytes = self.gcs_state.get_bytes(dt["assembled_guide_32k_gcs_path"])
        self.assertIsNotNone(master_bytes)
        self.assertIsNotNone(guide_bytes)
        m_probe = _ffprobe_wav_bytes(master_bytes)
        g_probe = _ffprobe_wav_bytes(guide_bytes)
        self.assertEqual(m_probe["sample_rate"], 48000)
        self.assertEqual(m_probe["channels"], 2)
        self.assertEqual(m_probe["nframes"], 405 * 1200)
        self.assertEqual(g_probe["sample_rate"], 32000)
        self.assertEqual(g_probe["channels"], 2)
        self.assertEqual(g_probe["nframes"], 405 * 800)
        self.assertEqual(g_probe["nframes"] % 800, 0)

        # Range 206 streaming on preview_url
        st_r, hdrs_r, chunk_r = _http_req(
            self.port,
            "GET",
            asm["preview_url"],
            cookie=self.cookie,
            extra_headers={"Range": "bytes=0-1023"},
        )
        self.assertEqual(st_r, 206)
        self.assertEqual(len(chunk_r), 1024)
        self.assertTrue(chunk_r.startswith(b"RIFF"))
        self.assertIn("content-range", hdrs_r)

        # Second identical call hits GCS hash cache
        st2, _, raw2 = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_mix",
                "clip_index": 1,
                "visual_references": vis_refs,
                "lines": lines,
                "num_frames": 243,
                "target_frame_count": 243,
            },
        )
        self.assertEqual(st2, 200)
        self.assertTrue(json.loads(raw2)["cache_hit"])

        # 2. EC-07 deliberate overlap assembles cleanly on 5s (124f)
        overlap_lines = [
            {**lines[0], "start_offset_sec": 0.25},
            {**lines[1], "start_offset_sec": 1.20},
        ]
        st_ovl, _, raw_ovl = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_ovl",
                "clip_index": 1,
                "visual_references": vis_refs,
                "lines": overlap_lines,
                "num_frames": 124,
                "target_frame_count": 124,
            },
        )
        self.assertEqual(st_ovl, 200, raw_ovl.decode("utf-8", "replace"))

        # 3. EC-05 overflow -> HTTP 400 DIALOGUE_EXCEEDS_CLIP_WINDOW with recommended tier 243f
        st_ec05, _, raw_ec05 = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_ec05",
                "clip_index": 1,
                "visual_references": vis_refs,
                "lines": lines,
                "num_frames": 124,
                "target_frame_count": 124,
            },
        )
        self.assertEqual(st_ec05, 400)
        ec05_doc = json.loads(raw_ec05)
        self.assertEqual(ec05_doc["code"], "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertEqual(ec05_doc["details"]["recommended_frame_count"], 243)

        # 4. EC-08 detached character -> HTTP 400 DIALOGUE_SPEAKER_NOT_IN_CLIP
        st_ec08, _, raw_ec08 = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_ec08",
                "clip_index": 1,
                "visual_references": [vis_refs[0]],
                "lines": lines,
                "num_frames": 243,
                "target_frame_count": 243,
            },
        )
        self.assertEqual(st_ec08, 400)
        self.assertEqual(json.loads(raw_ec08)["code"], "DIALOGUE_SPEAKER_NOT_IN_CLIP")

        # 5. Missing source take -> HTTP 400 DIALOGUE_AUDIO_MISSING
        st_miss, _, raw_miss = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "episode_id": "ep_fs043_miss",
                "clip_index": 1,
                "visual_references": vis_refs,
                "lines": [{**lines[0], "audio_gcs_path": "voice_studio/jobs/missing/outputs/take_00.wav"}],
                "num_frames": 124,
                "target_frame_count": 124,
            },
        )
        self.assertEqual(st_miss, 400)
        self.assertEqual(json.loads(raw_miss)["code"], "DIALOGUE_AUDIO_MISSING")

    def test_03_compile_reroll_publish_colab_launch_and_batch_enqueue_under_realism_30step(self) -> None:
        vis_refs = [
            {
                "picture_slot": 1,
                "id": "refs/people/sir_todd.png",
                "drive_file_id": "refs/people/sir_todd.png",
                "name": "sir_todd.png",
                "drive_name": "sir_todd.png",
                "label": "Sir Todd",
                "kind": "person",
                "category": "people",
                "object_path": "refs/people/sir_todd.png",
                "gcs_uri": f"gs://{self.gcs_state.bucket}/refs/people/sir_todd.png",
            }
        ]
        dt_payload = {
            "schema_version": "1.0",
            "mode": "voice_studio_locked",
            "audio_policy": "studio_dialogue_only",
            "target_frame_count": 124,
            "lines": [
                {
                    "line_id": "line_01",
                    "speaker_type": "character",
                    "character_ref": "refs/people/sir_todd.png",
                    "voice_id": "knight_voice",
                    "audio_gcs_path": self.seeded["take1_path"],
                    "spoken_text": "Hold the line right here!",
                    "language": "English",
                    "start_offset_sec": 0.25,
                    "duration_sec": 2.8,
                    "gain_db": 0.0,
                }
            ],
        }

        # 1. /clips/compile with dialogue_track enforces EC-09 (0 <Audio>, 0 r34l1sm, exact <d>)
        st_c, _, raw_c = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/clips/compile",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "visual_references": vis_refs,
                "voice_references": [{"id": "legacy_should_be_cleared"}],
                "situation": "<Subject 1> braces his shield beneath the neon overpass.",
                "verbatim": True,
                "num_frames": 124,
                "render_profile": "realism_30step",
                "dialogue_track": dt_payload,
            },
        )
        self.assertEqual(st_c, 200, raw_c.decode("utf-8", "replace"))
        compiled_clip = json.loads(raw_c)["clip"]
        self.assertEqual(compiled_clip["voice_references"], [])
        self.assertEqual(compiled_clip["dialogue_mode"], "dialogue_allowed")
        self.assertNotIn("r34l1sm", compiled_clip["prompt"].lower())
        self.assertNotIn("<Audio", compiled_clip["prompt"])
        self.assertIn("<d>[English] Hold the line right here!</d>", compiled_clip["prompt"])

        # 2. Build draft episode with dirty (unassembled) dialogue_track under default realism_30step
        draft = {
            "episode_id": "ep_fs043_realism_bridge",
            "channel_id": "knightcore",
            "episode_mode": "custom_clip_builder",
            "dialogue_mode": "dialogue_allowed",
            "music_mode": "external_bed_only",
            "watermark_enabled": False,
            "render_profile": {
                "profile_id": "realism_30step",
                "workflow_mode": "final_30step_realism",
                "use_realism_lora": True,
                "realism_lora_strength": 0.75,
                "realism_trigger_token": "r34l1sm",
                "steps": 30,
            },
            "video_spec": {
                "aspect_ratio": "9:16",
                "width": 768,
                "height": 1344,
                "draft_width": 544,
                "draft_height": 960,
                "fps": 24,
            },
            "assets": {"subjects": vis_refs, "items": [], "sets": [], "styles": [], "voices": [], "music": None},
            "clips": [compiled_clip],
            "clip_count": 1,
        }

        # 3. /reroll-clip preserves dialogue_track and skips fallback voices
        st_rr, _, raw_rr = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/reroll-clip",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "draft": draft,
                "clip_index": 1,
                "render_profile": "realism_30step",
                "level2_enabled": False,
            },
        )
        self.assertEqual(st_rr, 200, raw_rr.decode("utf-8", "replace"))
        rr_clip = json.loads(raw_rr)["draft"]["clips"][0]
        self.assertEqual(rr_clip["dialogue_track"]["mode"], "voice_studio_locked")
        self.assertEqual(rr_clip["voice_references"], [])
        self.assertNotIn("r34l1sm", rr_clip["prompt"].lower())

        # 4. /episodes/publish auto-assembles dirty dialogue_track & writes episode.json
        st_pub, _, raw_pub = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/episodes/publish",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"episode": draft},
        )
        self.assertEqual(st_pub, 200, raw_pub.decode("utf-8", "replace"))
        pub_ep = json.loads(raw_pub)["episode"]
        self.assertTrue(pub_ep["clips"][0]["dialogue_track"]["assembled_master_48k_gcs_path"].endswith("_master_48k.wav"))
        self.assertEqual(pub_ep["clips"][0]["dialogue_track"]["assembled_guide_sample_count"], 207 * 800)

        # 5. /colab/launch under realism_30step (publish_first=True) must NOT inject r34l1sm!
        self.server._drive_sync_fn = lambda *_a, **_kw: {
            "file_id": "fake_drive_nb_id",
            "colab_url": "https://colab.research.google.com/drive/fake_drive_nb_id",
        }
        st_col, _, raw_col = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/colab/launch",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "mode": "open_tab",
                "render_profile": "realism_30step",
                "publish_first": True,
                "episode": draft,
            },
        )
        self.assertEqual(st_col, 200, raw_col.decode("utf-8", "replace"))
        stored_ep = self.gcs_state.get_json("channels/knightcore/episodes/ep_fs043_realism_bridge/episode.json")
        self.assertNotIn("r34l1sm", stored_ep["clips"][0]["prompt"].lower())

        # 6. /colab/launch with publish_first=False verifies/assembles dirty episode.json before staging
        dirty_ep = json.loads(json.dumps(stored_ep))
        dirty_ep["clips"][0]["dialogue_track"]["dialogue_track_hash"] = None
        dirty_ep["clips"][0]["dialogue_track"]["assembled_master_48k_gcs_path"] = None
        dirty_ep["clips"][0]["dialogue_track"]["assembled_guide_32k_gcs_path"] = None
        self.gcs_state.seed_json("channels/knightcore/episodes/ep_fs043_realism_bridge/episode.json", dirty_ep)
        st_col2, _, raw_col2 = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/colab/launch",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "mode": "open_tab",
                "render_profile": "realism_30step",
                "publish_first": False,
                "episode_id": "ep_fs043_realism_bridge",
            },
        )
        self.assertEqual(st_col2, 200, raw_col2.decode("utf-8", "replace"))
        repaired_ep = self.gcs_state.get_json("channels/knightcore/episodes/ep_fs043_realism_bridge/episode.json")
        self.assertTrue(repaired_ep["clips"][0]["dialogue_track"]["assembled_master_48k_gcs_path"])

        # 7. /channels/<cid>/batch/enqueue & /api/batch/enqueue under realism_30step succeed without r34l1sm crash
        for b_ep, ep_name in (
            ("/api/channels/knightcore/batch/enqueue", "ep_fs043_batch_1"),
            ("/api/batch/enqueue", "ep_fs043_batch_2"),
        ):
            b_draft = json.loads(json.dumps(draft))
            b_draft["episode_id"] = ep_name
            st_b, _, raw_b = _http_req(
                self.port,
                "POST",
                b_ep,
                cookie=self.cookie,
                csrf=self.csrf,
                json_body={
                    "channel_id": "knightcore",
                    "render_profile": "realism_30step",
                    "episode": b_draft,
                },
            )
            self.assertEqual(st_b, 200, f"{b_ep} failed: {raw_b.decode('utf-8', 'replace')}")

        # 8. Overflowing clip in /episodes/publish fails fast HTTP 400 before writing episode.json
        bad_draft = json.loads(json.dumps(draft))
        bad_draft["episode_id"] = "ep_fs043_overflow_failfast"
        bad_draft["clips"][0]["dialogue_track"]["lines"][0]["start_offset_sec"] = 3.0
        bad_draft["clips"][0]["dialogue_track"]["lines"][0]["duration_sec"] = 2.8
        st_fail, _, raw_fail = _http_req(
            self.port,
            "POST",
            "/api/channels/knightcore/episodes/publish",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"episode": bad_draft},
        )
        self.assertEqual(st_fail, 400)
        self.assertEqual(json.loads(raw_fail)["code"], "DIALOGUE_EXCEEDS_CLIP_WINDOW")
        self.assertIsNone(
            self.gcs_state.get_json("channels/knightcore/episodes/ep_fs043_overflow_failfast/episode.json")
        )


class TestFS043Part3PlaywrightChromiumE2E(unittest.TestCase):
    """Live Headless Chromium E2E across Voice Studio Hardening and Episode Studio Dialogue Bridge."""

    def setUp(self) -> None:
        self.assertIsNotNone(
            sync_playwright,
            "Playwright is required for FS-043 Part 3 E2E — run under /opt/anaconda3/bin/python3.",
        )
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="platodoom_fs043_p3_pw_")
        self.cfg_path = Path(self._tmp_dir.name) / "config.json"
        self.gcs_state = _FS043GCSState(bucket="platodoom-films-fs043-pw")
        self.seeded = _seed_fs043_world(self.gcs_state)
        self.gcs_httpd, self.gcs_base, self.gcs_store = _start_gcs_server(self.gcs_state)
        self.env = {
            **os.environ,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "PLATODOOM_FILMS_GCS_BUCKET": self.gcs_state.bucket,
        }
        self.server = FilmsLocalServer(env=self.env, gcs_store=self.gcs_store)
        self.server.start()
        self.console_errors: List[str] = []
        self.page_errors: List[str] = []

    def tearDown(self) -> None:
        try:
            self.server.stop()
        finally:
            self.gcs_httpd.shutdown()
            self.gcs_httpd.server_close()
            self._tmp_dir.cleanup()

    def _open_studio_page(self, pw: Any, *, workspace: str = "voice") -> Tuple[Any, Any, Any]:
        browser = _launch_playwright_chromium(pw)
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        page = context.new_page()
        page.on("console", lambda msg: self.console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: self.page_errors.append(str(err)))
        launch = self.server.build_launch_url(workspace=workspace)
        page.goto(launch, wait_until="networkidle", timeout=20000)
        return browser, context, page

    def test_01_voice_studio_defaults_asr_rate_pill_ec16_and_send_to_clip(self) -> None:
        assert sync_playwright is not None
        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="voice")
            try:
                page.wait_for_selector("#voiceStudioView", state="visible", timeout=10000)
                page.wait_for_selector("#vocVoicesList .voc-voice-card", timeout=10000)

                # 1. Switch to Synthesize tab -> default Controllable active & None clip gate selected
                page.click("#vocModeSynthBtn")
                page.wait_for_selector("#vocPanelSynthesize", state="visible")
                self.assertIn("active", page.locator("#vocSynthModeControllableBtn").get_attribute("class") or "")
                self.assertNotIn("active", page.locator("#vocSynthModeUltimateBtn").get_attribute("class") or "")
                self.assertEqual(page.locator("#vocSynthClipTierSelect").input_value(), "")
                self.assertTrue(page.locator("#vocSynthControlInput").is_visible())

                # 2. Switch to Ultimate -> live speaking-rate pill turns red on EC-01 mismatch (2 words / 12.0s)
                page.select_option("#vocSynthVoiceSelect", "knight_voice")
                page.click("#vocSynthModeUltimateBtn")
                page.fill("#vocSynthRefTextInput", "Hello there")
                pill = page.locator("#vocSynthRefRatePill")
                pill.wait_for(state="visible", timeout=5000)
                self.assertIn("error", pill.get_attribute("class") or "")
                self.assertIn("TRANSCRIPT_DURATION_MISMATCH", pill.inner_text())

                # 3. Clone, Clean & LoRA tab -> separated Quick Clone vs Optional LoRA + Whisper auto-ASR prefill
                page.click("#vocModeCleanLoraBtn")
                page.wait_for_selector("#vocQuickCloneCard", state="visible")
                page.wait_for_selector("#vocOptionalLoraCard", state="visible")
                self.assertIn(
                    "clean whispered studio voice test",
                    page.locator("#vocCleanupRefTextInput").input_value(),
                )
                asr_banner = page.locator("#vocCleanupAsrStatusBanner")
                self.assertIn("Auto-transcribed (Whisper", asr_banner.inner_text())

                # 4. EC-03: newer cleanup job with ASR_EMPTY_TRANSCRIPT clears stale text & displays warning
                empty_path = "voice_studio/jobs/job_cleanup_empty/outputs/cleaned.wav"
                self.gcs_state.seed(empty_path, _make_sine_wav_bytes(duration_sec=6.0), "audio/wav")
                self.gcs_state.seed_json(
                    "voice_studio/jobs/job_cleanup_empty/job.json",
                    {
                        "schema_version": "1.0",
                        "job_id": "job_cleanup_empty",
                        "job_type": "voice_cleanup",
                        "engine": "audio_hygiene",
                        "status": "completed",
                        "params": {"source_gcs_path": "voice_studio/uploads/silent.wav"},
                        "outputs": [
                            {
                                "index": 0,
                                "filename": "cleaned.wav",
                                "gcs_object_path": empty_path,
                                "duration_sec": 6.0,
                                "sample_rate": 48000,
                                "detected_transcript": "",
                                "asr_warning_code": "ASR_EMPTY_TRANSCRIPT",
                                "asr_warning_message": "No speech detected in audio; enter ref_text manually or switch to Controllable.",
                            }
                        ],
                        "created_at": "2026-12-27T12:00:00Z",
                        "updated_at": "2026-12-27T12:00:05Z",
                    },
                )
                page.click("#vocRefreshJobsBtn")
                page.wait_for_function(
                    "() => document.getElementById('vocCleanupAsrStatusBanner').textContent.includes('ASR_EMPTY_TRANSCRIPT')",
                    timeout=8000,
                )
                self.assertEqual(page.locator("#vocCleanupRefTextInput").input_value(), "")

                # 5. Voice Library: 1-click Auto-Transcribe button + EC-16 >15s non-blocking badge
                self.assertGreaterEqual(page.locator('#vocVoicesList button[data-action="auto-transcribe"]').count(), 3)
                self.assertGreaterEqual(page.locator("#vocVoicesList .voc-ec16-badge").count(), 1)
                self.assertIn("exceeds legacy 15s", page.locator("#vocVoicesList .voc-ec16-badge").first.inner_text())

                # 6. Audition Deck: voice_synthesize takes have primary Send to Episode Clip + secondary Save Take as New Voice Ref
                synth_card = page.locator('#vocJobsList article[data-voc-job-id="job_synth_todd"]')
                self.assertEqual(synth_card.locator('button[data-action="send-to-episode-clip"]').count(), 1)
                self.assertEqual(
                    synth_card.locator('button[data-action="lock-voice"]').inner_text().strip(),
                    "Save Take as New Voice Ref",
                )

                # Overflow take keeps audio playable and shows non-blocking Overflow badge
                ov_card = page.locator('#vocJobsList article[data-voc-job-id="job_synth_overflow"]')
                self.assertIn("Overflow", ov_card.inner_text())
                self.assertEqual(ov_card.locator("audio[controls]").count(), 1)
            finally:
                context.close()
                browser.close()

        self.assertEqual(self.console_errors, [], f"Browser console errors: {self.console_errors}")
        self.assertEqual(self.page_errors, [], f"Uncaught page errors: {self.page_errors}")

    def test_02_episode_studio_char_voice_dialogue_resize_assemble_and_publish(self) -> None:
        assert sync_playwright is not None
        with sync_playwright() as pw:
            browser, context, page = self._open_studio_page(pw, workspace="channels")
            try:
                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=10000)
                page.click("#kcBuilderModeCustomBtn")
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=10000)

                # 1. Attach sir_todd.png & lady_vera.png in Custom Clip Composer
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="lady_vera.png").click()

                # 2. Inline Character <-> Voice quick-assign on sir_todd.png -> persists to GCS voice_meta.json!
                todd_sel = page.locator('#ccSelectedSlotsStrip select.kc-char-voice-select[data-char-ref="refs/people/sir_todd.png"]')
                todd_sel.wait_for(state="visible", timeout=5000)
                todd_sel.select_option("narrator_long")
                page.wait_for_function(
                    "() => true",
                    timeout=3000,
                )
                # Give PATCH a brief settle and verify GCS persistence directly
                page.wait_for_timeout(400)
                self.assertEqual(
                    self.gcs_state.get_json("refs/voices/narrator_long/voice_meta.json")["default_character_ref"],
                    "refs/people/sir_todd.png",
                )

                # Re-select sir_todd.png in composer to verify EC-16 non-blocking notice (>15s linked voice)
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                ec16_notice = page.locator("#ccLegacyVoiceCapNotice")
                ec16_notice.wait_for(state="visible", timeout=5000)
                self.assertIn("exceeds the legacy 15.0s", ec16_notice.inner_text())

                # Now assign knight_voice to sir_todd.png via inline badge
                page.locator('#ccSelectedSlotsStrip select.kc-char-voice-select[data-char-ref="refs/people/sir_todd.png"]').select_option("knight_voice")
                page.wait_for_timeout(400)
                self.assertEqual(
                    self.gcs_state.get_json("refs/voices/knight_voice/voice_meta.json")["default_character_ref"],
                    "refs/people/sir_todd.png",
                )
                self.assertIsNone(
                    self.gcs_state.get_json("refs/voices/narrator_long/voice_meta.json")["default_character_ref"]
                )

                # 3. Compile Clip #1 (5s / 124f, Verbatim)
                page.check("#ccVerbatimCheck")
                page.fill("#ccSituationInput", "<Subject 1> and <Subject 2> brace behind the neon barricade.")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)

                # 4. Expand collapsible Dialogue Track (Voice Studio) editor
                dt_box = page.locator('details[data-clip-dialogue-editor="1"]')
                dt_box.locator("summary").click()

                # 5. EC-13: Click Generate Line Inline while Colab worker is offline -> non-crashing offline prompt
                dt_box.locator('button[data-action="toggle-inline-gen"]').click()
                off_banner = page.locator('[data-inline-offline-banner="1"]')
                off_banner.wait_for(state="visible", timeout=8000)
                self.assertIn("offline", off_banner.inner_text().lower())

                # 6. Select Sir Todd (auto-selects knight_voice!) & Pick Existing Take (100% offline!) -> attach Line 1 (2.8s)
                dt_box = page.locator('details[data-clip-dialogue-editor="1"]')
                dt_box.locator(".kc-dt-add-bar select").first.select_option("character:refs/people/sir_todd.png")
                self.assertEqual(dt_box.locator(".kc-dt-add-bar select").nth(1).input_value(), "knight_voice")
                dt_box.locator('button[data-action="pick-existing-take"]').click()
                page.wait_for_selector('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_todd:take_00"]', timeout=8000)
                page.locator('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_todd:take_00"] button[data-action="attach-existing-take"]').click()

                # Verify Audio-Guided Dialogue Lock Active badge & complete hiding of legacy voice controls (FS-044 §7.4 / EC-15)
                page.wait_for_selector('[data-audio-guided-lock-badge="1"]', state="visible", timeout=5000)
                self.assertEqual(page.locator('#kcClipList .clip-card button[data-action="attach-legacy-voice"]').count(), 0)
                self.assertEqual(page.locator('#kcClipList .clip-card [data-legacy-timbre-disclosure="1"]').count(), 0)
                self.assertEqual(page.locator('#kcClipList .clip-card button[data-action="attach-legacy-voice-submit"]').count(), 0)

                # 7. Select Lady Vera as speaker & Pick Existing Take -> attach Line 2 (2.6s -> ends at 5.95s > 4.85s -> OVERFLOW!)
                dt_box = page.locator('details[data-clip-dialogue-editor="1"]')
                dt_box.locator(".kc-dt-add-bar select").first.select_option("character:refs/people/lady_vera.png")
                dt_box.locator('button[data-action="pick-existing-take"]').click()
                page.wait_for_selector('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_vera:take_00"]', timeout=8000)
                page.locator('#kcPickTakeList .kc-pick-take-card[data-take-id="job_synth_vera:take_00"] button[data-action="attach-existing-take"]').click()

                # 8. EC-05: Visual Timeline Fit Bar shows OVERFLOW + 1-click Resize Clip to Fit (10s (243f))
                tl_el = page.locator('[data-dialogue-timeline="1"]')
                self.assertIn("OVERFLOW", tl_el.inner_text())
                rsz_btn = tl_el.locator('button[data-action="resize-clip-to-fit"]')
                rsz_btn.wait_for(state="visible", timeout=5000)
                self.assertIn("10s (243f)", rsz_btn.inner_text())
                rsz_btn.click()

                page.wait_for_function(
                    "() => document.querySelector('[data-dialogue-timeline=\"1\"]').textContent.includes('Fits 243f')",
                    timeout=5000,
                )

                # 9. Click Assemble & Preview Clip Dialogue -> real FFmpeg assembly & playable <audio>
                page.locator('details[data-clip-dialogue-editor="1"] button[data-action="assemble-dialogue"]').click()
                mix_audio = page.locator('audio[data-assembled-dialogue-audio="1"]')
                mix_audio.wait_for(state="visible", timeout=15000)
                audio_src = mix_audio.get_attribute("src") or ""
                self.assertTrue(audio_src.startswith("/api/channels/knightcore/assets/"), f"Unexpected audio src: {audio_src}")

                # Verify synced prompt has zero r34l1sm and both exact <d> blocks
                prompt_val = page.locator("#kcClipList .clip-card textarea.clip-prompt").input_value()
                self.assertNotIn("r34l1sm", prompt_val.lower())
                self.assertIn("<d>[English] Hold the line right here!</d>", prompt_val)
                self.assertIn("<d>[English] Right behind you, Sir Todd!</d>", prompt_val)

                # Regression check: stylized prompt where [Shot 1] shares a line with stale inline <d>...</d>
                # MUST preserve BOTH the style opening line and [Shot 1] (never triggering missing [Shot 1] error!)
                from platodoom.channels import validate_ref2va_prompt

                stylized_inline_prompt = (
                    "subject_definitions:\n"
                    "<Subject 1> is the person referenced from <Picture 1>.\n"
                    "<Subject 2> is the person referenced from <Picture 2>.\n\n"
                    "summary:\n"
                    "[reference generation] Stylized liminal hallway confrontation.\n\n"
                    "retention_analysis:\n"
                    "<Subject 1>: partially_preserved - identity retained under stylized lighting.\n"
                    "<Subject 2>: partially_preserved - identity retained under stylized lighting.\n\n"
                    "detailed_description:\n"
                    "Liminal, fever-dream backrooms aesthetic with cold off-kilter lighting and hard-edged shadows.\n"
                    "[Shot 1] <Subject 1> (S1) emerges from the green pipe, runs at the screen, and shouts, <d>[English] Old placeholder line!</d>\n\n"
                    "overall_soundscape:\n"
                    "Echoing concrete footsteps and tense room tone.\n\n"
                    "non_diegetic_music:\n"
                    "None."
                )
                page.locator("#kcClipList .clip-card textarea.clip-prompt").fill(stylized_inline_prompt)
                page.locator("#kcClipList .clip-card textarea.clip-prompt").dispatch_event("input")
                page.locator('details[data-clip-dialogue-editor="1"] button[data-action="sync-dialogue-prompt"]').click()
                synced_prompt = page.locator("#kcClipList .clip-card textarea.clip-prompt").input_value()
                self.assertIn("Liminal, fever-dream backrooms aesthetic", synced_prompt)
                self.assertIn("[Shot 1]", synced_prompt)
                self.assertIn("emerges from the green pipe, runs at the screen", synced_prompt)
                self.assertNotIn("Old placeholder line!", synced_prompt)
                self.assertIn("<d>[English] Hold the line right here!</d>", synced_prompt)
                self.assertIn("<d>[English] Right behind you, Sir Todd!</d>", synced_prompt)
                validate_ref2va_prompt(
                    synced_prompt,
                    references=[
                        {"slot": 1, "kind": "person", "retention_mode": "auto"},
                        {"slot": 2, "kind": "person", "retention_mode": "auto"},
                    ],
                    dialogue_mode="dialogue_allowed",
                    strict_style_sections=True,
                )
                # Restore original non-stylized knightcore prompt before publishing Step 10
                page.locator("#kcClipList .clip-card textarea.clip-prompt").fill(prompt_val)
                page.locator("#kcClipList .clip-card textarea.clip-prompt").dispatch_event("input")

                # 10. Publish to GCS -> verify episode.json written cleanly with assembled dialogue_track
                page.click("#kcPublishBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertBanner') && document.getElementById('alertBanner').textContent.includes('Published')",
                    timeout=15000,
                )
                ep_keys = [
                    k for k in self.gcs_state.objects.keys()
                    if k.startswith("channels/knightcore/episodes/") and k.endswith("/episode.json")
                ]
                self.assertGreaterEqual(len(ep_keys), 1, "Expected published episode.json in GCS")
                pub_ep = self.gcs_state.get_json(ep_keys[-1])
                self.assertEqual(pub_ep["clips"][0]["num_frames"], 243)
                self.assertEqual(pub_ep["clips"][0]["dialogue_track"]["mode"], "voice_studio_locked")
                self.assertEqual(pub_ep["clips"][0]["dialogue_track"]["assembled_guide_sample_count"], 405 * 800)
            finally:
                context.close()
                browser.close()

        self.assertEqual(self.console_errors, [], f"Browser console errors: {self.console_errors}")
        self.assertEqual(self.page_errors, [], f"Uncaught page errors: {self.page_errors}")


if __name__ == "__main__":
    unittest.main()
