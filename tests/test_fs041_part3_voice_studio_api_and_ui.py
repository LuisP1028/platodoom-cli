"""
Comprehensive Part 3 Verification Suite for FS-041:
Local `platodoom films` Voice Studio Loopback HTTP API (all 18 `/api/voice-studio/*` routes),
Loopback Security / CSRF / Traversal Isolation, Complete Fail-Fast HTTP 400/409 Error Matrix
(0 GCS writes on invalid payloads), GPU Tier Vocabulary Bridge (`t4_fp16_infer_only` /
`l4_bf16_lora` / `a100_bf16_full`), RFC 9110 Range `206` Audio Streaming, Backward-Compatible
Structured + Legacy Flat `refs/voices/` Discovery, Audition-to-Lock + Default Character Ref,
Root-Cause Structured Voice Deletion via `/api/files/<id>`, Mode Registry / CLI / REPL
(`/films voice`), Fresh Subprocess `<= 200 MiB` RSS & `0` ML Imports Budget, and Embedded
Studio HTML/JS Contract.
"""

from __future__ import annotations

from datetime import datetime, timezone
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.parse
from typing import Any, Dict, List, Mapping, Optional, Tuple

from platodoom.films import (
    CANONICAL_MODE_ORDER,
    FILMS_MODES_REGISTRY,
    FilmsLocalServer,
    _CSRF_HEADER_NAME,
    _SESSION_COOKIE_NAME,
    _render_studio_html,
    format_films_modes_text,
    format_films_status_text,
    list_films_modes,
    resolve_films_mode,
    run_films_cli,
    stop_films_server,
)
from platodoom.gcs_storage import FilmsGCSStore, encode_object_id
from platodoom.session import PlatoSession
from platodoom.voice_studio import (
    VOICE_INBOX_PREFIX,
    VOICE_JOBS_PREFIX,
    VOICE_SESSION_ACTIVE_PATH,
    VOICE_SESSION_CONTROL_PATH,
    SESSION_STALE_AFTER_SEC,
)
from tests.test_fs041_part1_voice_studio_contracts_and_store import (
    _LoopbackGCSState,
    _make_wav_bytes,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Range-Capable Linearizable Loopback Fake GCS HTTP Server (200 / 206 / 416)
# ---------------------------------------------------------------------------
def _start_range_capable_gcs_server(
    state: _LoopbackGCSState,
) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    rewrite_re = re.compile(
        rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$"
    )
    range_re = re.compile(r"^bytes=(\d*)-(\d*)$")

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

            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1 :])
                is_media = qs.get("alt", [""])[0] == "media"
                with state.lock:
                    if not is_media:
                        state.head_calls += 1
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
                            suf = int(e_p)
                            start = max(0, total - suf)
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
                        chunk = raw[start : end + 1]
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
                    dst_existing = state.objects.get(dst_name)
                    cur_dst_gen = str(dst_existing["generation"]) if dst_existing else "0"
                    if if_gen is not None and str(if_gen) != cur_dst_gen:
                        state.op_log.append(("REWRITE_412", dst_name, {"src": src_name, "if_gen": if_gen}))
                        self._send_json(412, {"error": {"code": 412, "message": "Destination already exists"}})
                        return
                    state.next_gen += 1
                    gen = str(state.next_gen)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    new_rec = {
                        "bucket": state.bucket,
                        "name": dst_name,
                        "generation": gen,
                        "etag": f'"{gen}"',
                        "size": str(len(src_rec["_bytes"])),
                        "contentType": src_rec["contentType"],
                        "timeCreated": now,
                        "updated": now,
                        "metadata": dict(src_rec.get("metadata") or {}),
                        "_bytes": bytes(src_rec["_bytes"]),
                    }
                    state.objects[dst_name] = new_rec
                    state.op_log.append(("REWRITE", dst_name, {"src": src_name}))
                    resource = {k: v for k, v in new_rec.items() if k != "_bytes"}
                self._send_json(200, {"done": True, "resource": resource})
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
                    self._send_json(412, {"error": {"code": 412, "message": f"Precondition Failed {if_gen} != {cur_gen}"}})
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
                state.op_log.append(("PUT", name, {"generation": gen, "if_gen": if_gen}))
                resource = {k: v for k, v in rec.items() if k != "_bytes"}
            self._send_json(200, resource)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if not parsed.path.startswith(o_base):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            obj_name = urllib.parse.unquote(parsed.path[len(o_base) :])
            with state.lock:
                existed = obj_name in state.objects
                state.objects.pop(obj_name, None)
                state.op_log.append(("DELETE", obj_name, {"existed": existed}))
            if not existed:
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-token"},
    )
    gcs._get_token = lambda force_refresh=False: "fake-token"  # type: ignore[method-assign]
    return httpd, base_url, gcs


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    body: Optional[bytes] = None,
    json_body: Optional[Mapping[str, Any]] = None,
    headers: Optional[Mapping[str, str]] = None,
    cookie: Optional[str] = None,
    csrf: Optional[str] = None,
    host: Optional[str] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    hdrs: Dict[str, str] = {"Host": host or f"127.0.0.1:{port}"}
    if headers:
        hdrs.update(dict(headers))
    if cookie:
        hdrs["Cookie"] = f"{_SESSION_COOKIE_NAME}={cookie}"
    if csrf:
        hdrs[_CSRF_HEADER_NAME] = csrf
    payload = body
    if json_body is not None:
        payload = json.dumps(json_body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_hdrs, data
    finally:
        conn.close()


def _multipart_upload_body(
    filename: str,
    data: bytes,
    *,
    content_type: str = "audio/wav",
    fields: Optional[Mapping[str, str]] = None,
) -> Tuple[str, bytes]:
    boundary = "----PlatoDoomVoiceStudioTestBoundary41"
    chunks: List[bytes] = []
    for k, v in (fields or {}).items():
        chunks.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
                f"{v}\r\n"
            ).encode("utf-8")
        )
    chunks.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(data)
    chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return f"multipart/form-data; boundary={boundary}", b"".join(chunks)


def _write_ops_count(state: _LoopbackGCSState) -> int:
    with state.lock:
        return sum(1 for op, _path, _meta in state.op_log if op in ("PUT", "REWRITE", "DELETE"))


class TestFS041Part3ModeRegistryCliReplAndBudget(unittest.TestCase):
    def tearDown(self) -> None:
        stop_films_server()

    def test_01_mode_registry_includes_voice_mode(self) -> None:
        self.assertEqual(CANONICAL_MODE_ORDER, ("default", "swap", "image", "voice"))
        self.assertIn("voice", FILMS_MODES_REGISTRY)

        modes = list_films_modes()
        self.assertEqual([m["mode"] for m in modes], ["default", "swap", "image", "voice"])

        v_mode = resolve_films_mode("voice")
        self.assertTrue(v_mode["ok"])
        self.assertEqual(v_mode["command"], "/films voice")
        self.assertEqual(v_mode["cli_command"], "platodoom films voice")
        self.assertEqual(v_mode["backing_notebook"], "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")
        self.assertEqual(v_mode["notebook_name"], "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")
        self.assertTrue(v_mode["notebook_exists"])
        self.assertFalse(v_mode["sam_verification_required"])

        txt = format_films_modes_text(modes)
        self.assertIn("/films voice", txt)
        self.assertIn("platodoom films voice", txt)
        self.assertIn("Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", txt)

    def test_02_cli_voice_subcommand_and_repl_under_500ms(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs041_p3_cli_") as td:
            env = {**os.environ, "PLATODOOM_HOME": td, "PLATODOOM_FILMS_DETACH": "1"}
            buf = io.StringIO()
            t0 = time.perf_counter()
            with mock.patch("sys.stdout", buf):
                rc = run_films_cli(["voice", "--no-open", "--json", "--port", "0"], env=env)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertTrue(parsed["ok"])
            self.assertTrue(parsed["running"])
            self.assertEqual(parsed["workspace"], "voice")
            self.assertIn("?workspace=voice", parsed["launch_url"])
            self.assertEqual(parsed["voice_studio_notebook"], "notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")
            self.assertLessEqual(elapsed_ms, 500.0, f"CLI voice launch took {elapsed_ms:.1f}ms > 500ms")
            self.assertIn("Workspace   : voice (VoxCPM2 + Qwen3-TTS Colab Voice Studio)", format_films_status_text(parsed))

            sess = PlatoSession(workspace_dir=td, config={}, env=env)
            help_res = sess.handle_slash_command("/help")
            self.assertTrue(help_res["handled"])
            self.assertIn("/films [open|swap|image|voice|status|stop|modes]", help_res["output"])

            fake_status = {
                "ok": True,
                "running": True,
                "port": 18889,
                "launch_url": "http://127.0.0.1:18889/launch?workspace=voice&token=xyz",
                "workspace": "voice",
                "gcs_bucket": None,
                "gcs_ready": False,
            }
            with mock.patch("platodoom.films.ensure_films_server", return_value=fake_status):
                res = sess.handle_slash_command("/films voice --no-open")
            self.assertTrue(res["ok"])
            self.assertEqual(res["action"], "voice")
            self.assertEqual(res["workspace"], "voice")
            self.assertIn("?workspace=voice", res["films"]["launch_url"])

    def test_03_fresh_subprocess_local_mac_rss_and_zero_ml_imports(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs041_p3_subproc_") as td:
            probe_code = """
import json, resource, sys, time
t0 = time.perf_counter()
import platodoom.films as films
rc = films.run_films_cli(["voice", "--no-open", "--json", "--port", "0"])
elapsed_ms = (time.perf_counter() - t0) * 1000.0
films.stop_films_server()
rss_raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
rss_mib = rss_raw / (1024.0 * 1024.0) if sys.platform == "darwin" else rss_raw / 1024.0
forbidden = [
    "torch", "transformers", "voxcpm", "qwen_tts", "librosa", "soundfile",
    "numpy", "scipy", "PIL", "selenium", "yaml", "google",
]
leaked = [m for m in forbidden if any(k == m or k.startswith(m + ".") for k in sys.modules)]
print("PROBE_RESULT:" + json.dumps({"rc": rc, "elapsed_ms": round(elapsed_ms, 2), "rss_mib": round(rss_mib, 2), "leaked": leaked}))
"""
            env = {**os.environ, "PLATODOOM_HOME": td, "PLATODOOM_FILMS_DETACH": "1"}
            proc = subprocess.run(
                [sys.executable, "-c", probe_code],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(proc.returncode, 0, f"Subprocess failed:\n{proc.stderr}")
            marker = next((line for line in proc.stdout.splitlines() if line.startswith("PROBE_RESULT:")), None)
            self.assertIsNotNone(marker, f"Missing PROBE_RESULT in stdout:\n{proc.stdout}")
            info = json.loads(marker.split("PROBE_RESULT:", 1)[1])
            self.assertEqual(info["rc"], 0)
            self.assertEqual(info["leaked"], [], f"Forbidden eager imports detected: {info['leaked']}")
            self.assertLessEqual(info["rss_mib"], 200.0, f"RSS {info['rss_mib']} MiB exceeded 200 MiB ceiling")
            self.assertLessEqual(info["elapsed_ms"], 1500.0)


class TestFS041Part3ApiSecurityValidationAndFlows(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="fs041_p3_api_")
        self.home_dir = Path(self._td.name)
        self.env = {**os.environ, "PLATODOOM_HOME": str(self.home_dir)}
        self.now_holder = {"t": 1_760_000_000.0}
        self.gcs_state = _LoopbackGCSState(bucket="platodoom-voice-p3-test")
        self.gcs_httpd, self.gcs_base, self.gcs = _start_range_capable_gcs_server(self.gcs_state)

        # Seed a legacy flat voice and a character image
        self.flat_wav = _make_wav_bytes(duration_sec=5.0, sample_rate=48000)
        self.gcs_state.seed(
            "refs/voices/narrator_flat.wav",
            self.flat_wav,
            content_type="audio/wav",
            metadata={"category": "voices", "format": "WAV", "duration_sec": "5.0", "sample_rate": "48000"},
        )
        self.gcs_state.seed(
            "refs/people/hero_knight.png",
            b"\x89PNG\r\n\x1a\n" + b"\x00" * 64,
            content_type="image/png",
            metadata={"category": "people", "width": "1024", "height": "1024"},
        )
        self.gcs_state.seed_json(
            "channels/knightcore/channel.json",
            {"channel_id": "knightcore", "channel_kind": "ref2va", "display_title": "Knightcore"},
        )

        self.booted_autorun_calls: List[Dict[str, Any]] = []
        self.drive_sync_calls: List[Dict[str, Any]] = []

        def _fake_drive_sync(nb_bytes: bytes, *, drive_filename: str, **_kw: Any) -> Dict[str, Any]:
            self.drive_sync_calls.append({"drive_filename": drive_filename, "size": len(nb_bytes)})
            return {
                "file_id": "fake-drive-voice-nb-id",
                "name": drive_filename,
                "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                "colab_url": "https://colab.research.google.com/drive/fake-drive-voice-nb-id",
                "mode": "create",
            }

        def _fake_voice_worker(run_id: str, cancel_evt: threading.Event, staged: Mapping[str, Any], **_kw: Any) -> None:
            self.booted_autorun_calls.append({"run_id": run_id, "session_id": staged.get("session_id")})
            cancel_evt.wait(0.05)

        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs,
            drive_sync_fn=_fake_drive_sync,
            voice_studio_worker_fn=_fake_voice_worker,
            voice_studio_now_fn=lambda: self.now_holder["t"],
        )
        self.server.start()
        self.port = self.server.port
        self.cookie = self.server.session_cookie_token
        self.csrf = self.server.csrf_token

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_httpd.shutdown()
        self.gcs_httpd.server_close()
        self._td.cleanup()

    def _seed_heartbeat(
        self,
        *,
        session_id: str = "voc_sess_live_001",
        state: str = "ready",
        gpu_name: str = "NVIDIA L4",
        gpu_vram_gib: float = 22.5,
        gpu_tier: str = "l4",
        active_engine: str = "voxcpm2",
        active_job_id: Optional[str] = None,
        allow_lora: bool = True,
        age_sec: float = 2.0,
    ) -> None:
        ts_iso = datetime.fromtimestamp(self.now_holder["t"] - age_sec, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.gcs_state.seed_json(
            VOICE_SESSION_ACTIVE_PATH,
            {
                "schema_version": "1.0",
                "session_id": session_id,
                "state": state,
                "gpu_name": gpu_name,
                "gpu_vram_gib": gpu_vram_gib,
                "gpu_tier": gpu_tier,
                "active_engine": active_engine,
                "active_job_id": active_job_id,
                "details": {"allow_lora": allow_lora},
                "started_at": ts_iso,
                "updated_at": ts_iso,
            },
        )

    def test_01_launch_deep_link_and_loopback_csrf_security(self) -> None:
        # Deep-link launch preserves ?workspace=voice and sets HttpOnly SameSite=Strict cookie
        st, hdrs, _ = _http_req(
            self.port,
            "GET",
            f"/launch?workspace=voice&token={self.server.bootstrap_token}",
        )
        self.assertEqual(st, 302)
        self.assertEqual(hdrs.get("location"), "/?workspace=voice")
        self.assertIn(f"{_SESSION_COOKIE_NAME}=", hdrs.get("set-cookie", ""))
        self.assertIn("HttpOnly", hdrs.get("set-cookie", ""))
        self.assertIn("SameSite=Strict", hdrs.get("set-cookie", ""))

        # Missing session cookie -> 403 SESSION_REQUIRED
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status")
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "SESSION_REQUIRED")

        # Bad Host -> 403 FORBIDDEN_HOST
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie, host="evil.com:80")
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "FORBIDDEN_HOST")

        # Cross-origin Origin header -> 403 FORBIDDEN_ORIGIN
        st, _, raw = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/status",
            cookie=self.cookie,
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "FORBIDDEN_ORIGIN")

        # Cross-site Sec-Fetch-Site -> 403 FORBIDDEN_CROSS_SITE
        st, _, raw = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/status",
            cookie=self.cookie,
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "FORBIDDEN_CROSS_SITE")

        # Every mutating /api/voice-studio/* route requires X-Platodoom-CSRF -> 403 CSRF_MISMATCH
        mutating_routes = [
            ("POST", "/api/voice-studio/session/boot"),
            ("POST", "/api/voice-studio/session/shutdown"),
            ("POST", "/api/voice-studio/validate"),
            ("POST", "/api/voice-studio/check-clip-duration"),
            ("POST", "/api/voice-studio/uploads"),
            ("POST", "/api/voice-studio/jobs"),
            ("POST", "/api/voice-studio/jobs/voc_20261226_120000_001aaa/cancel"),
            ("POST", "/api/voice-studio/jobs/voc_20261226_120000_001aaa/lock-voice"),
            ("DELETE", "/api/voice-studio/jobs/voc_20261226_120000_001aaa"),
            ("POST", "/api/voice-studio/voices/knight_voice/lock"),
            ("PATCH", "/api/voice-studio/voices/knight_voice"),
            ("DELETE", "/api/voice-studio/voices/knight_voice"),
        ]
        for method, route in mutating_routes:
            st, _, raw = _http_req(self.port, method, route, cookie=self.cookie, json_body={})
            self.assertEqual(st, 403, f"{method} {route} allowed without CSRF")
            self.assertEqual(json.loads(raw)["code"], "CSRF_MISMATCH")

    def test_02_status_gpu_tier_bridge_boot_notebook_and_shutdown(self) -> None:
        # 1) Offline status
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        self.assertEqual(st, 200)
        d = json.loads(raw)
        self.assertTrue(d["ok"])
        self.assertTrue(d["configured"])
        self.assertEqual(d["state"], "offline")
        self.assertIsNone(d["gpu_tier"])
        self.assertFalse(d["lora_training_available"])
        self.assertIn("queue_summary", d)
        self.assertIn("contracts", d)
        self.assertEqual(len(d["contracts"]["qwen3_languages"]), 11)
        self.assertEqual(len(d["contracts"]["voxcpm2_inline_tags"]), 11)

        # 2) Live T4 -> t4_fp16_infer_only, lora_training_available=False, session unmodified
        self._seed_heartbeat(
            gpu_name="Tesla T4",
            gpu_vram_gib=15.0,
            gpu_tier="t4",
            active_engine="voxcpm2",
            allow_lora=False,
        )
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        self.assertEqual(st, 200)
        d = json.loads(raw)
        self.assertTrue(d["is_live"])
        self.assertEqual(d["gpu_tier"], "t4_fp16_infer_only")
        self.assertEqual(d["gpu_tier_short"], "t4")
        self.assertEqual(d["session"]["gpu_tier"], "t4")
        self.assertEqual(d["active_engine"], "voxcpm2")
        self.assertFalse(d["lora_training_available"])
        self.assertTrue(d["lora_unavailable_reason"])

        # 3) Live L4 -> l4_bf16_lora, lora_training_available=True
        self._seed_heartbeat(
            gpu_name="NVIDIA L4",
            gpu_vram_gib=22.5,
            gpu_tier="l4",
            active_engine="qwen3_tts_voice_design",
            allow_lora=True,
        )
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        d = json.loads(raw)
        self.assertEqual(d["gpu_tier"], "l4_bf16_lora")
        self.assertEqual(d["gpu_tier_short"], "l4")
        self.assertEqual(d["active_engine"], "qwen3_tts_voice_design")
        self.assertTrue(d["lora_training_available"])
        self.assertIsNone(d["lora_unavailable_reason"])

        # 4) Live A100 -> a100_bf16_full, lora_training_available=True
        self._seed_heartbeat(
            gpu_name="NVIDIA A100-SXM4-40GB",
            gpu_vram_gib=40.0,
            gpu_tier="a100_h100",
            active_engine="voxcpm2",
            allow_lora=True,
        )
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        d = json.loads(raw)
        self.assertEqual(d["gpu_tier"], "a100_bf16_full")
        self.assertEqual(d["gpu_tier_short"], "a100_h100")
        self.assertTrue(d["lora_training_available"])

        # 5) Boot open_tab + download staged notebook + shutdown control.json
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/session/boot",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"mode": "open_tab", "idle_timeout_min": 45, "enable_lora_training": True},
        )
        self.assertEqual(st, 200, raw.decode("utf-8", "replace"))
        boot_res = json.loads(raw)
        self.assertTrue(boot_res["ok"])
        self.assertIn("colab.research.google.com/drive/", boot_res["colab_url"])
        self.assertEqual(boot_res["download_url"], "/api/voice-studio/notebook/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")

        st, hdrs, nb_bytes = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/notebook/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
            cookie=self.cookie,
        )
        self.assertEqual(st, 200)
        self.assertIn("application/x-ipynb+json", hdrs.get("content-type", ""))
        self.assertIn("Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", hdrs.get("content-disposition", ""))
        nb_parsed = json.loads(nb_bytes.decode("utf-8"))
        self.assertIn("cells", nb_parsed)

        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/session/shutdown",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"session_id": "voc_sess_live_001"},
        )
        self.assertEqual(st, 200)
        ctrl = self.gcs_state.read_json(VOICE_SESSION_CONTROL_PATH)
        self.assertIsNotNone(ctrl)
        self.assertEqual(ctrl["action"], "shutdown")
        self.assertEqual(ctrl["session_id"], "voc_sess_live_001")

        # 6) Stale >45s heartbeat flips to stale & clears top-level gpu_tier
        self._seed_heartbeat(age_sec=SESSION_STALE_AFTER_SEC + 15.0)
        st, _, raw = _http_req(self.port, "GET", "/api/voice-studio/status", cookie=self.cookie)
        d = json.loads(raw)
        self.assertTrue(d["is_stale"])
        self.assertFalse(d["is_live"])
        self.assertEqual(d["state"], "stale")
        self.assertIsNone(d["gpu_tier"])
        self.assertFalse(d["lora_training_available"])

    def test_03_fail_fast_validation_error_matrix_zero_gcs_writes(self) -> None:
        writes_before = _write_ops_count(self.gcs_state)

        bad_cases: List[Tuple[str, Dict[str, Any]]] = [
            (
                "INVALID_VOXCPM_MODE_CONFLICT",
                {
                    "job_type": "voice_synthesize",
                    "engine": "voxcpm2",
                    "synthesis_mode": "ultimate_clone",
                    "text": "Hold the line.",
                    "control": "whispering softly",
                    "reference_wav_path": "refs/voices/narrator_flat.wav",
                    "prompt_wav_path": "refs/voices/narrator_flat.wav",
                    "prompt_text": "Original reference text.",
                },
            ),
            (
                "QWEN_BASE_INSTRUCT_UNSUPPORTED",
                {
                    "job_type": "voice_synthesize",
                    "engine": "qwen3_tts",
                    "synthesis_mode": "voice_clone",
                    "text": "Hold the line.",
                    "language": "English",
                    "instruct": "speak angrily",
                    "ref_audio_gcs_path": "refs/voices/narrator_flat.wav",
                    "ref_text": "Original reference text.",
                },
            ),
            (
                "INVALID_QWEN_LANGUAGE",
                {
                    "job_type": "voice_design",
                    "engine": "qwen3_tts",
                    "text": "Hello world.",
                    "language": "Cantonese",
                    "instruct": "Warm middle-aged male narrator, steady pace.",
                },
            ),
            (
                "MISSING_VOICE_DESIGN_INSTRUCT",
                {
                    "job_type": "voice_design",
                    "engine": "qwen3_tts",
                    "text": "Hello world.",
                    "language": "English",
                    "instruct": "   ",
                },
            ),
            (
                "INVALID_VOICE_DESIGN_INSTRUCT",
                {
                    "job_type": "voice_design",
                    "engine": "qwen3_tts",
                    "text": "Hello world.",
                    "language": "English",
                    "instruct": "A" * 501,
                },
            ),
            (
                "INVALID_VOICE_DESIGN_INSTRUCT",
                {
                    "job_type": "voice_design",
                    "engine": "qwen3_tts",
                    "text": "Hello world.",
                    "language": "English",
                    "instruct": "Sound like Morgan Freeman narrating.",
                },
            ),
            (
                "MISSING_REF_TEXT_FOR_ICL",
                {
                    "job_type": "voice_synthesize",
                    "engine": "qwen3_tts",
                    "synthesis_mode": "voice_clone",
                    "text": "Hold the line.",
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/narrator_flat.wav",
                    "x_vector_only_mode": False,
                },
            ),
            (
                "QWEN_SFT_PROHIBITED",
                {
                    "job_type": "voice_lora_train",
                    "engine": "qwen3_tts",
                    "train_rows": [],
                },
            ),
            (
                "INSUFFICIENT_LORA_AUDIO",
                {
                    "job_type": "voice_lora_train",
                    "engine": "voxcpm2",
                    "auto_split_val": True,
                    "train_rows": [
                        {"audio": "refs/voices/narrator_flat.wav", "text": "Clip one.", "duration": 10.0},
                        {"audio": "refs/voices/narrator_flat.wav", "text": "Clip two.", "duration": 10.0},
                        {"audio": "refs/voices/narrator_flat.wav", "text": "Clip three.", "duration": 10.0},
                    ],
                },
            ),
        ]

        for expected_code, payload in bad_cases:
            # Verify via /api/voice-studio/validate
            st_v, _, raw_v = _http_req(
                self.port,
                "POST",
                "/api/voice-studio/validate",
                cookie=self.cookie,
                csrf=self.csrf,
                json_body=payload,
            )
            self.assertEqual(st_v, 400, f"/validate expected 400 for {expected_code}, got {st_v}: {raw_v!r}")
            self.assertEqual(json.loads(raw_v)["code"], expected_code)

            # Verify via /api/voice-studio/jobs
            st_j, _, raw_j = _http_req(
                self.port,
                "POST",
                "/api/voice-studio/jobs",
                cookie=self.cookie,
                csrf=self.csrf,
                json_body=payload,
            )
            self.assertEqual(st_j, 400, f"/jobs expected 400 for {expected_code}, got {st_j}: {raw_j!r}")
            self.assertEqual(json.loads(raw_j)["code"], expected_code)

        # Clip duration overflow gate (4.854s > 4.85s ceiling for 5s/124f; exact 4.85s passes)
        st_ok, _, raw_ok = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/check-clip-duration",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"audio_duration_sec": 4.85, "target_clip_duration_sec": 5.0},
        )
        self.assertEqual(st_ok, 200)
        self.assertTrue(json.loads(raw_ok)["fits"])

        st_ov, _, raw_ov = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/check-clip-duration",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"audio_duration_sec": 4.854, "target_clip_duration_sec": 5.0},
        )
        self.assertEqual(st_ov, 400)
        ov_doc = json.loads(raw_ov)
        self.assertEqual(ov_doc["code"], "DIALOGUE_EXCEEDS_CLIP_DURATION")
        self.assertEqual(ov_doc["details"]["recommended_clip_duration_sec"], 10.0)
        self.assertEqual(ov_doc["details"]["recommended_num_frames"], 243)

        # Pre-enqueue T4 VRAM LoRA guard (0 GCS writes on T4 reject)
        self._seed_heartbeat(gpu_name="Tesla T4", gpu_vram_gib=15.0, gpu_tier="t4", allow_lora=False)
        writes_after_hb = _write_ops_count(self.gcs_state)
        valid_lora_rows = [
            {"audio": "refs/voices/narrator_flat.wav", "text": f"Sentence number {i} spoken clearly.", "duration": 10.0}
            for i in range(8)
        ]
        st_t4, _, raw_t4 = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/jobs",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_lora_train",
                "engine": "voxcpm2",
                "auto_split_val": True,
                "auto_populate_ref_pairs": True,
                "train_rows": valid_lora_rows,
            },
        )
        self.assertEqual(st_t4, 400)
        self.assertEqual(json.loads(raw_t4)["code"], "INSUFFICIENT_VRAM_FOR_LORA")
        self.assertEqual(_write_ops_count(self.gcs_state), writes_after_hb)
        self.assertEqual(writes_before, writes_after_hb)

    def test_04_uploads_audition_to_lock_discovery_range_media_and_structured_delete(self) -> None:
        # 1) Upload raw 4s WAV clip via multipart /api/voice-studio/uploads
        wav_4s = _make_wav_bytes(duration_sec=4.0, sample_rate=48000)
        ct, mp_body = _multipart_upload_body("hero_raw.wav", wav_4s, fields={"purpose": "clone_ref"})
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/uploads",
            cookie=self.cookie,
            csrf=self.csrf,
            headers={"Content-Type": ct},
            body=mp_body,
        )
        self.assertEqual(st, 200, raw.decode("utf-8", "replace"))
        up_res = json.loads(raw)
        self.assertTrue(up_res["ok"])
        self.assertTrue(up_res["gcs_object_path"].startswith("voice_studio/uploads/"))
        self.assertIn("/api/voice-studio/media?path=", up_res["preview_url"])

        # Short 1.5s upload fails fast with 400 INVALID_VOICE_DURATION
        wav_short = _make_wav_bytes(duration_sec=1.5, sample_rate=48000)
        ct_s, mp_short = _multipart_upload_body("too_short.wav", wav_short, fields={"purpose": "clone_ref"})
        st_s, _, raw_s = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/uploads",
            cookie=self.cookie,
            csrf=self.csrf,
            headers={"Content-Type": ct_s},
            body=mp_short,
        )
        self.assertEqual(st_s, 400)
        self.assertEqual(json.loads(raw_s)["code"], "INVALID_VOICE_DURATION")

        # 2) Enqueue Qwen3-TTS VoiceDesign 2-take audition job
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/jobs",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_design",
                "engine": "qwen3_tts",
                "language": "English",
                "instruct": "Middle-aged male, gravelly baritone, measured pace, calm commanding tone without laughing",
                "text": "Hold the gate until dawn breaks over the ridge.",
                "audition_count": 2,
                "target_clip_duration_sec": 5.0,
            },
        )
        self.assertEqual(st, 200, raw.decode("utf-8", "replace"))
        job = json.loads(raw)["job"]
        jid = job["job_id"]

        # Simulate Colab completing 2 takes (take 0 = 4.2s fits 5s; take 1 = 6.2s overflows 5s)
        take0_path = f"{VOICE_JOBS_PREFIX}{jid}/outputs/take_00.wav"
        take1_path = f"{VOICE_JOBS_PREFIX}{jid}/outputs/take_01.wav"
        take0_wav = _make_wav_bytes(duration_sec=4.2, sample_rate=24000)
        take1_wav = _make_wav_bytes(duration_sec=6.2, sample_rate=24000)
        self.gcs_state.seed(take0_path, take0_wav, content_type="audio/wav")
        self.gcs_state.seed(take1_path, take1_wav, content_type="audio/wav")
        job_doc = self.gcs_state.read_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json")
        job_doc["status"] = "completed"
        job_doc["outputs"] = [
            {
                "index": 0,
                "filename": "take_00.wav",
                "gcs_object_path": take0_path,
                "sample_rate": 24000,
                "duration_sec": 4.2,
                "ref_text": "Hold the gate until dawn breaks over the ridge.",
                "language": "English",
            },
            {
                "index": 1,
                "filename": "take_01.wav",
                "gcs_object_path": take1_path,
                "sample_rate": 24000,
                "duration_sec": 6.2,
                "ref_text": "Hold the gate until dawn breaks over the ridge.",
                "language": "English",
            },
        ]
        self.gcs_state.seed_json(f"{VOICE_JOBS_PREFIX}{jid}/job.json", job_doc)

        # GET job verifies enriched preview_url + clip_duration_check fit & overflow
        st, _, raw = _http_req(self.port, "GET", f"/api/voice-studio/jobs/{jid}", cookie=self.cookie)
        self.assertEqual(st, 200)
        got_job = json.loads(raw)["job"]
        self.assertTrue(got_job["outputs"][0]["clip_duration_check"]["fits"])
        self.assertFalse(got_job["outputs"][1]["clip_duration_check"]["fits"])
        self.assertEqual(got_job["outputs"][1]["clip_duration_check"]["code"], "DIALOGUE_EXCEEDS_CLIP_DURATION")
        self.assertEqual(got_job["outputs"][1]["clip_duration_check"]["recommended_clip_duration_sec"], 10.0)

        # Cancelling completed job -> 409 JOB_ALREADY_TERMINAL
        st_c, _, raw_c = _http_req(
            self.port,
            "POST",
            f"/api/voice-studio/jobs/{jid}/cancel",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={},
        )
        self.assertEqual(st_c, 409)
        self.assertEqual(json.loads(raw_c)["code"], "JOB_ALREADY_TERMINAL")

        # 3) Lock take 0 via primary route POST /api/voice-studio/voices/<voice_id>/lock
        st_l, _, raw_l = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/voices/gravelly_knight/lock",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_id": jid,
                "output_index": 0,
                "display_name": "Gravelly Knight",
                "default_character_ref": "refs/people/hero_knight.png",
                "raw_upload_gcs_path": up_res["gcs_object_path"],
            },
        )
        self.assertEqual(st_l, 200, raw_l.decode("utf-8", "replace"))
        lock_res = json.loads(raw_l)
        self.assertEqual(lock_res["voice_id"], "gravelly_knight")
        self.assertEqual(lock_res["master_ref_object_path"], "refs/voices/gravelly_knight/master_ref.wav")
        self.assertEqual(lock_res["voice_meta"]["default_character_ref"], "refs/people/hero_knight.png")
        self.assertIn("raw_upload", lock_res["sidecars"])

        # Duplicate lock without overwrite -> 409 VOICE_ALREADY_EXISTS
        st_dup, _, raw_dup = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/voices/gravelly_knight/lock",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"job_id": jid, "output_index": 0},
        )
        self.assertEqual(st_dup, 409)
        self.assertEqual(json.loads(raw_dup)["code"], "VOICE_ALREADY_EXISTS")

        # Parity alias POST /api/voice-studio/jobs/<job_id>/lock-voice locks take 1 as second voice
        st_alias, _, raw_alias = _http_req(
            self.port,
            "POST",
            f"/api/voice-studio/jobs/{jid}/lock-voice",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"voice_id": "knight_alt", "output_index": 1, "display_name": "Knight Alt"},
        )
        self.assertEqual(st_alias, 200, raw_alias.decode("utf-8", "replace"))
        self.assertEqual(json.loads(raw_alias)["voice_id"], "knight_alt")

        # 4) Backward-compatible discovery in BOTH /api/voice-studio/voices AND /api/files?include_voices=1
        st_vs, _, raw_vs = _http_req(self.port, "GET", "/api/voice-studio/voices", cookie=self.cookie)
        self.assertEqual(st_vs, 200)
        vs_doc = json.loads(raw_vs)
        self.assertEqual(vs_doc["structured_count"], 2)
        self.assertEqual(vs_doc["flat_count"], 1)
        by_path_vs = {v["object_path"]: v for v in vs_doc["voices"]}
        self.assertIn("refs/voices/narrator_flat.wav", by_path_vs)
        self.assertFalse(by_path_vs["refs/voices/narrator_flat.wav"]["structured"])
        self.assertIn("refs/voices/gravelly_knight/master_ref.wav", by_path_vs)
        gk = by_path_vs["refs/voices/gravelly_knight/master_ref.wav"]
        self.assertTrue(gk["structured"])
        self.assertEqual(gk["display_name"], "Gravelly Knight")
        self.assertEqual(gk["default_character_ref"], "refs/people/hero_knight.png")

        st_files, _, raw_files = _http_req(self.port, "GET", "/api/files?include_voices=1", cookie=self.cookie)
        self.assertEqual(st_files, 200)
        files_voices = json.loads(raw_files)["categories"]["voices"]
        self.assertEqual(len(files_voices), 3)
        self.assertIn("refs/voices/narrator_flat.wav", {v["object_path"] for v in files_voices})
        self.assertIn("refs/voices/gravelly_knight/master_ref.wav", {v["object_path"] for v in files_voices})

        # 5) PATCH metadata update
        st_p, _, raw_p = _http_req(
            self.port,
            "PATCH",
            "/api/voice-studio/voices/gravelly_knight",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={"display_name": "Commander Knight"},
        )
        self.assertEqual(st_p, 200)
        self.assertEqual(json.loads(raw_p)["voice_meta"]["display_name"], "Commander Knight")

        # 6) Media proxy 200, Range 206, HEAD, download=1, 416, 400 traversal, 403 forbidden prefix
        enc_take0 = urllib.parse.quote(take0_path, safe="")
        st_m200, hdrs_200, body_200 = _http_req(self.port, "GET", f"/api/voice-studio/media?path={enc_take0}", cookie=self.cookie)
        self.assertEqual(st_m200, 200)
        self.assertEqual(body_200, take0_wav)
        self.assertEqual(hdrs_200.get("accept-ranges"), "bytes")
        self.assertEqual(hdrs_200.get("x-content-type-options"), "nosniff")
        self.assertIn("audio/wav", hdrs_200.get("content-type", ""))

        st_m206, hdrs_206, body_206 = _http_req(
            self.port,
            "GET",
            f"/api/voice-studio/media?path={enc_take0}",
            cookie=self.cookie,
            headers={"Range": "bytes=0-63"},
        )
        self.assertEqual(st_m206, 206)
        self.assertEqual(len(body_206), 64)
        self.assertEqual(body_206, take0_wav[:64])
        self.assertEqual(hdrs_206.get("content-range"), f"bytes 0-63/{len(take0_wav)}")

        st_head, hdrs_head, body_head = _http_req(
            self.port,
            "HEAD",
            f"/api/voice-studio/media?path={enc_take0}&download=1",
            cookie=self.cookie,
        )
        self.assertEqual(st_head, 200)
        self.assertEqual(body_head, b"")
        self.assertIn("attachment;", hdrs_head.get("content-disposition", ""))

        st_416, _, _ = _http_req(
            self.port,
            "GET",
            f"/api/voice-studio/media?path={enc_take0}",
            cookie=self.cookie,
            headers={"Range": "bytes=99999999-"},
        )
        self.assertEqual(st_416, 416)

        st_trav, _, raw_trav = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/media?path=voice_studio/../refs/people/hero_knight.png",
            cookie=self.cookie,
        )
        self.assertEqual(st_trav, 400)
        self.assertEqual(json.loads(raw_trav)["code"], "INVALID_MEDIA_PATH")

        st_forb, _, raw_forb = _http_req(
            self.port,
            "GET",
            "/api/voice-studio/media?path=refs/people/hero_knight.png",
            cookie=self.cookie,
        )
        self.assertEqual(st_forb, 403)
        self.assertEqual(json.loads(raw_forb)["code"], "FORBIDDEN_MEDIA_PATH")

        # 7) Root-cause fix: DELETE /api/files/<encoded_id> on structured voice cleans entire folder (0 orphans)
        enc_gk_id = encode_object_id("refs/voices/gravelly_knight/master_ref.wav")
        st_del, _, raw_del = _http_req(
            self.port,
            "DELETE",
            f"/api/files/{urllib.parse.quote(enc_gk_id, safe='')}",
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_del, 200, raw_del.decode("utf-8", "replace"))
        del_doc = json.loads(raw_del)
        self.assertTrue(del_doc["structured"])
        self.assertGreaterEqual(del_doc["deleted_count"], 3)
        leftover = [k for k in self.gcs_state.objects.keys() if k.startswith("refs/voices/gravelly_knight/")]
        self.assertEqual(leftover, [], f"Orphaned structured voice artifacts remain: {leftover}")

        # Legacy flat voice untouched until explicitly deleted
        self.assertIn("refs/voices/narrator_flat.wav", self.gcs_state.objects)

        # 8) use_lora=True fails fast when voice lacks LoRA, succeeds & injects lora_gcs_prefix when present
        st_nolora, _, raw_nolora = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/jobs",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "synthesis_mode": "controllable_clone",
                "voice_id": "knight_alt",
                "text": "Forward!",
                "use_lora": True,
            },
        )
        self.assertEqual(st_nolora, 400)
        self.assertEqual(json.loads(raw_nolora)["code"], "LORA_NOT_AVAILABLE")

        # Add LoRA adapter to knight_alt and verify auto-hydration
        meta_alt = self.gcs_state.read_json("refs/voices/knight_alt/voice_meta.json")
        meta_alt["has_lora"] = True
        meta_alt["lora_gcs_prefix"] = "refs/voices/knight_alt/lora/"
        self.gcs_state.seed_json("refs/voices/knight_alt/voice_meta.json", meta_alt)
        self.gcs_state.seed("refs/voices/knight_alt/lora/lora_weights.safetensors", b"fake-lora")
        self.gcs_state.seed_json("refs/voices/knight_alt/lora/lora_config.json", {"r": 32})

        st_lora_ok, _, raw_lora_ok = _http_req(
            self.port,
            "POST",
            "/api/voice-studio/jobs",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={
                "job_type": "voice_synthesize",
                "engine": "voxcpm2",
                "synthesis_mode": "controllable_clone",
                "voice_id": "knight_alt",
                "text": "Forward into the storm!",
                "control": "determined, firm",
                "use_lora": True,
            },
        )
        self.assertEqual(st_lora_ok, 200, raw_lora_ok.decode("utf-8", "replace"))
        synth_job = json.loads(raw_lora_ok)["job"]
        self.assertEqual(synth_job["params"]["lora_gcs_prefix"], "refs/voices/knight_alt/lora/")

        # Cancel queued synth job + delete job
        st_can, _, raw_can = _http_req(
            self.port,
            "POST",
            f"/api/voice-studio/jobs/{synth_job['job_id']}/cancel",
            cookie=self.cookie,
            csrf=self.csrf,
            json_body={},
        )
        self.assertEqual(st_can, 200)
        self.assertEqual(json.loads(raw_can)["job"]["status"], "cancelled")

        st_dj, _, raw_dj = _http_req(
            self.port,
            "DELETE",
            f"/api/voice-studio/jobs/{synth_job['job_id']}",
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_dj, 200)
        self.assertTrue(json.loads(raw_dj)["ok"])


class TestFS041Part3EmbeddedStudioHtmlAndJsContract(unittest.TestCase):
    def test_01_voice_studio_tab_dom_and_valid_single_script(self) -> None:
        html = _render_studio_html("tok-fs041-p3", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1)

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"Studio JS syntax error:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        required_dom_ids = [
            'id="wsTabVoiceStudio"',
            'id="voiceStudioView"',
            'id="vocSessionBar"',
            'id="vocGpuTierBadge"',
            'id="vocActiveEngineBadge"',
            'id="vocLoraAvailBadge"',
            'id="vocEnableLoraCheck"',
            'id="vocBootOpenColabBtn"',
            'id="vocBootAutorunBtn"',
            'id="vocShutdownGpuBtn"',
            'id="vocModeDesignBtn"',
            'id="vocModeSynthBtn"',
            'id="vocModeCleanLoraBtn"',
            'id="vocDesignEngineQwenBtn"',
            'id="vocDesignEngineVoxBtn"',
            'id="vocDesignLangSelect"',
            'id="vocDesignInstructInput"',
            'id="vocDesignCharCounter"',
            'id="vocNoLaughHelperBtn"',
            'id="vocDesignTakesSelect"',
            'id="vocDesignSubmitBtn"',
            'id="vocSynthVoiceSelect"',
            'id="vocSynthModeUltimateBtn"',
            'id="vocSynthModeControllableBtn"',
            'id="vocSynthModeQwenBaseBtn"',
            'id="vocSynthControlInput"',
            'id="vocSynthControlGuardNote"',
            'id="vocSynthClipTierSelect"',
            'id="vocSynthClipFitPreview"',
            'id="vocSynthSubmitBtn"',
            'id="vocCleanupUploadZone"',
            'id="vocCleanupRunBtn"',
            'id="vocLoraT4GuardBanner"',
            'id="vocLoraClipUploadZone"',
            'id="vocLoraDurationMeter"',
            'id="vocLoraSubmitBtn"',
            'id="vocJobsList"',
            'id="vocVoicesList"',
            'id="vocLockModal"',
            'id="vocLockVoiceIdInput"',
            'id="vocLockCharRefSelect"',
            'id="vocEditVoiceModal"',
        ]
        for marker in required_dom_ids:
            self.assertIn(marker, html, f"Missing required Voice Studio DOM marker: {marker}")

        # Zero Qwen3-TTS SFT UI option allowed anywhere in Studio markup
        self.assertNotIn("sft_12hz", html.lower())
        self.assertNotIn("train qwen", html.lower())


if __name__ == "__main__":
    unittest.main()
