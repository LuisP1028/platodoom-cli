"""
Comprehensive End-to-End Integration & Runtime Verification Suite for Spec 005
SSH Server Mac Public Backend API (`platodoom/web_api.py`, `server/*`, `scripts/web_api_server.py`,
`platodoom web-api` CLI, `FilmsGCSStore.ensure_public_read_iam`).

Tests execute over real loopback TCP sockets (`WebApiHTTPServer` + linearizable GCS v1 HTTP server),
real `ffmpeg`/`ffprobe` media probes, real `person_ortho` 1024x1024 RGB topology & chroma gates,
and real `0o600` streaming temp files.
"""

from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, Optional, Tuple
import unittest
import urllib.error
import urllib.parse
import urllib.request

from platodoom.batch_queue import claim_next_fifo_job, complete_batch_job, record_job_progress
from platodoom.channels import ChannelGCSStore
from platodoom.gcs_storage import FilmsGCSStore
from platodoom.web_api import (
    WebApiHTTPServer,
    WebApiService,
    WebOrthoPreviewStore,
    create_web_api_server,
    enrich_public_gcs_item,
    is_origin_allowed,
    resolve_web_api_config,
    stream_multipart_file_to_temp,
)
from server.cloudflare_tunnel import (
    build_cloudflared_command,
    build_launchd_plists,
    extract_trycloudflare_url,
)
from server.seed_starter_assets import (
    STARTER_CHARACTER_SPECS,
    seed_starter_gcs_assets,
    synthesize_starter_character_png,
    synthesize_starter_video_mp4,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FullGCSServerState:
    """Linearizable GCS v1 server state supporting bucket metadata, CORS, IAM, multipart & resumable uploads."""

    def __init__(self, bucket: str) -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.bucket_exists = True
        self.cors: list[dict] = []
        self.iam_policy: dict = {
            "kind": "storage#policy",
            "version": 1,
            "bindings": [],
        }
        self.iam_configuration: dict = {
            "uniformBucketLevelAccess": {"enabled": True},
            "publicAccessPrevention": "enforced",
        }
        self.objects: dict[str, dict] = {}
        self.resumable_sessions: dict[str, dict] = {}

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
                return 412, {"error": {"code": 412, "message": f"Precondition Failed: expected {if_gen_match}, got {cur_gen}"}}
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


def _make_full_gcs_handler(state: _FullGCSServerState, server_url_fn):
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any, extra_headers: Optional[Dict[str, str]] = None) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for hk, hv in (extra_headers or {}).items():
                self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            b_base = f"/storage/v1/b/{state.bucket}"
            o_base = f"{b_base}/o"

            if parsed.path == b_base:
                with state.lock:
                    if not state.bucket_exists:
                        self._send_json(404, {"error": {"code": 404, "message": "Bucket not found"}})
                        return
                    self._send_json(
                        200,
                        {
                            "kind": "storage#bucket",
                            "name": state.bucket,
                            "cors": list(state.cors),
                            "iamConfiguration": dict(state.iam_configuration),
                        },
                    )
                return

            if parsed.path == f"{b_base}/iam":
                with state.lock:
                    self._send_json(200, dict(state.iam_policy))
                return

            if parsed.path == o_base:
                pfx = qs.get("prefix", [""])[0]
                delim = qs.get("delimiter", [None])[0]
                max_res = int(qs.get("maxResults", ["1000"])[0])
                with state.lock:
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
                with state.lock:
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if qs.get("alt", [""])[0] == "media":
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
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

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {self.path}"}})

        def do_PATCH(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            b_base = f"/storage/v1/b/{state.bucket}"
            length = int(self.headers.get("Content-Length") or "0")
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if parsed.path == b_base:
                with state.lock:
                    if "cors" in body:
                        state.cors = list(body["cors"])
                    if "iamConfiguration" in body and isinstance(body["iamConfiguration"], dict):
                        state.iam_configuration.update(body["iamConfiguration"])
                    self._send_json(
                        200,
                        {
                            "kind": "storage#bucket",
                            "name": state.bucket,
                            "cors": list(state.cors),
                            "iamConfiguration": dict(state.iam_configuration),
                        },
                    )
                return
            self._send_json(404, {"error": {"code": 404, "message": "Unknown PATCH"}})

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            b_base = f"/storage/v1/b/{state.bucket}"
            length = int(self.headers.get("Content-Length") or "0")
            raw_body = self.rfile.read(length) if length > 0 else b""

            if parsed.path == f"{b_base}/iam":
                policy = json.loads(raw_body.decode("utf-8"))
                with state.lock:
                    state.iam_policy = policy
                self._send_json(200, policy)
                return

            if parsed.path.startswith("/resumable/"):
                sid = parsed.path[len("/resumable/") :]
                with state.lock:
                    sess = state.resumable_sessions.get(sid)
                if sess is None:
                    self._send_json(404, {"error": {"code": 404, "message": "Session not found"}})
                    return
                sess["buf"].extend(raw_body)
                if len(sess["buf"]) >= sess["total"]:
                    code, out = state.put_object(
                        sess["name"],
                        bytes(sess["buf"]),
                        sess["content_type"],
                        sess["metadata"],
                        sess["if_gen"],
                    )
                    self._send_json(code, out)
                else:
                    self.send_response(308)
                    self.send_header("Range", f"bytes=0-{len(sess['buf']) - 1}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                return

            self._send_json(404, {"error": {"code": 404, "message": "Unknown PUT"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            length = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(length) if length > 0 else b""

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path == upload_base:
                up_type = qs.get("uploadType", ["multipart"])[0]
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                obj_name = qs.get("name", [""])[0]
                ctype_hdr = self.headers.get("Content-Type") or ""

                if up_type == "resumable":
                    meta_json = json.loads(body.decode("utf-8")) if body else {}
                    sid = f"s_{len(state.resumable_sessions) + 1}"
                    total_b = int(self.headers.get("X-Upload-Content-Length") or "0")
                    up_ct = str(self.headers.get("X-Upload-Content-Type") or meta_json.get("contentType") or "application/octet-stream")
                    with state.lock:
                        state.resumable_sessions[sid] = {
                            "name": str(meta_json.get("name") or obj_name),
                            "content_type": up_ct,
                            "metadata": meta_json.get("metadata") if isinstance(meta_json.get("metadata"), dict) else {},
                            "if_gen": if_gen,
                            "total": total_b,
                            "buf": bytearray(),
                        }
                    self.send_response(200)
                    self.send_header("Location", f"{server_url_fn()}/resumable/{sid}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return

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

            self._send_json(400, {"error": {"code": 400, "message": f"Unsupported POST {self.path}"}})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if parsed.path.startswith(o_base):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) :])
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


def _build_multipart_body(
    fields: Dict[str, str],
    files: Dict[str, Tuple[str, str, bytes]],
    boundary: str = "----PlatoWebTestBoundary987654",
) -> Tuple[str, bytes]:
    chunks: list[bytes] = []
    for k, v in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        chunks.append(f"{v}\r\n".encode("utf-8"))
    for field_name, (filename, mime_type, file_bytes) in files.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        chunks.append(f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"))
        chunks.append(file_bytes)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return f"multipart/form-data; boundary={boundary}", b"".join(chunks)


def _http_request(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    body: Optional[bytes] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), resp_headers, resp.read()
    except urllib.error.HTTPError as err:
        try:
            err_body = err.read()
            err_headers = {k.lower(): v for k, v in err.headers.items()}
            return int(err.code), err_headers, err_body
        finally:
            err.close()


class WebApiArchitectureAndDagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bucket = "platodoom-web-spec005-test"
        cls.gcs_state = _FullGCSServerState(cls.bucket)
        cls.gcs_httpd: Optional[ThreadingHTTPServer] = None
        cls.gcs_httpd = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            _make_full_gcs_handler(
                cls.gcs_state,
                lambda: f"http://127.0.0.1:{cls.gcs_httpd.server_address[1]}",
            ),
        )
        cls.gcs_thread = threading.Thread(target=cls.gcs_httpd.serve_forever, daemon=True)
        cls.gcs_thread.start()
        gcs_port = cls.gcs_httpd.server_address[1]
        cls.gcs_base = f"http://127.0.0.1:{gcs_port}"

        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_test_web_api_"))
        cls.env = {
            "PLATODOOM_CONFIG_DIR": str(cls.tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": cls.bucket,
            "PLATODOOM_GCS_ACCESS_TOKEN": "local-test-bearer-token",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyTestFakeKeyForUnitIntegration000123",
        }
        cls.gcs = FilmsGCSStore(
            bucket=cls.bucket,
            project_id="986841091516",
            api_base=f"{cls.gcs_base}/storage/v1",
            upload_api_base=f"{cls.gcs_base}/upload/storage/v1",
            env=cls.env,
            http_opener=urllib.request.urlopen,
        )

        # Deterministic valid 1024x1024 full-color single-person PNG for ortho synthesis tests
        cls.valid_ortho_png = synthesize_starter_character_png(STARTER_CHARACTER_SPECS[0])

        cls.compiler_fail_next = False

        def _fake_genai_compiler(**kwargs: Any) -> Dict[str, Any]:
            if cls.compiler_fail_next:
                raise TimeoutError("Simulated transient Gemini compiler timeout")
            schema = kwargs.get("response_schema") or {}
            props = schema.get("properties") or {}
            if "lead_line" in props:
                # Character Swap 6-section meld schema
                return {
                    "lead_line": "Replace the targeted performer in <Video 1> with the character in <Picture 1>.",
                    "subject_1_def": "<Subject 1> is the replacement character from <Picture 1>.",
                    "subject_2_def": "<Subject 2> is the surrounding stage and secondary characters in <Video 1>.",
                    "video_1_def": "<Video 1> is the source performance video.",
                    "summary": "Replace the central performer in <Video 1> with <Subject 1> from <Picture 1>.",
                    "detailed_description": "Preserve original lighting, motion, and framing while replacing the target with <Subject 1>.",
                    "overall_soundscape": "Preserve ambient room sound from <Video 1>.",
                    "non_diegetic_music": "Preserve music from <Video 1>.",
                }
            # Ref2VA Custom Scene schema
            user_prompt = str(kwargs.get("user_prompt") or "")
            has_subj_2 = "Subject 2" in user_prompt or "<Picture 2>" in user_prompt
            s2_line = " <Subject 2> stands across the stone courtyard." if has_subj_2 else ""
            return {
                "subject_definitions": [
                    "<Subject 1> is the armored paladin from <Picture 1>.",
                    *(["<Subject 2> is the temple oracle from <Picture 2>."] if has_subj_2 else []),
                ],
                "summary": f"<Subject 1> advances under moonlit Greco-Roman arches.{s2_line}",
                "detailed_description": (
                    f"[0-2s] Medium vertical tracking shot as <Subject 1> steps across mossy marble.{s2_line} "
                    "[2-5s] Torchlight glints off brushed pewter armor as mist drifts past fluted columns."
                ),
                "overall_soundscape": "Crisp footsteps on wet stone and distant nocturnal wind.",
                "non_diegetic_music": "None.",
            }

        cls.triggered_queues: List[str] = []

        def _fake_trigger(*, queue_kind: Optional[str] = None, **_kwargs: Any) -> Dict[str, Any]:
            if queue_kind:
                cls.triggered_queues.append(str(queue_kind))
            return {"ok": True, "triggered": True, "reason": "test_stub", "queue_kind": queue_kind}

        cls.service = WebApiService(
            gcs_store=cls.gcs,
            config={
                "bucket": cls.bucket,
                "allowed_origins": ["https://*.github.io", "https://custom.platodoom.example"],
                "gcs_public_host": "https://storage.googleapis.com",
            },
            env=cls.env,
            ortho_generator_fn=lambda prompt, refs, view: cls.valid_ortho_png,
            genai_client_fn=_fake_genai_compiler,
            orchestrator_trigger_fn=_fake_trigger,
        )
        cls.api_httpd = WebApiHTTPServer(
            ("127.0.0.1", 0),
            cls.service,
            allowed_origins=["https://*.github.io", "https://custom.platodoom.example"],
            quiet=True,
        )
        cls.api_thread = threading.Thread(target=cls.api_httpd.serve_forever, daemon=True)
        cls.api_thread.start()
        cls.api_base = f"http://127.0.0.1:{cls.api_httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.api_httpd.shutdown()
        cls.api_httpd.server_close()
        if cls.gcs_httpd is not None:
            cls.gcs_httpd.shutdown()
            cls.gcs_httpd.server_close()
        import shutil

        shutil.rmtree(str(cls.tmp_root), ignore_errors=True)

    def test_01_public_read_iam_and_starter_seeder(self) -> None:
        """Verifies bucket CORS, public-read `allUsers` IAM binding, and starter character/video seeding."""
        seed_res = seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        self.assertTrue(seed_res["ok"])
        self.assertTrue(seed_res["backbone"]["cors_configured"])
        self.assertTrue(seed_res["backbone"]["public_read_configured"])
        self.assertEqual(self.gcs_state.iam_configuration["publicAccessPrevention"], "inherited")
        self.assertTrue(
            any(
                b.get("role") == "roles/storage.objectViewer" and "allUsers" in b.get("members", [])
                for b in self.gcs_state.iam_policy.get("bindings", [])
            )
        )
        self.assertEqual(len(seed_res["people"]), 2)
        self.assertEqual(len(seed_res["videos"]), 2)
        for v in seed_res["videos"]:
            self.assertLessEqual(float(v["duration_sec"]), 15.0)
            self.assertTrue(v["default_target_description"])

        # Re-running without --force is idempotent ("existing")
        second_res = seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        self.assertTrue(all(p["mode"] == "existing" for p in second_res["people"]))
        self.assertTrue(all(v["mode"] == "existing" for v in second_res["videos"]))

    def test_02_cors_allowlist_and_disallowed_origin_rejection(self) -> None:
        """Verifies HTTPS GitHub Pages + localhost CORS allowlist and 403 rejection on unknown origins."""
        self.assertTrue(is_origin_allowed("https://luisp1028.github.io", ["https://*.github.io"]))
        self.assertTrue(is_origin_allowed("http://localhost:5173", ["https://*.github.io"]))
        self.assertTrue(is_origin_allowed("http://127.0.0.1:8080", ["https://*.github.io"]))
        self.assertFalse(is_origin_allowed("http://luisp1028.github.io", ["https://*.github.io"]))  # HTTP rejected
        self.assertFalse(is_origin_allowed("https://github.io.attacker.com", ["https://*.github.io"]))
        self.assertFalse(is_origin_allowed("https://evil.example.org", ["https://*.github.io"]))

        # Allowed preflight
        code, hdrs, _ = _http_request(
            f"{self.api_base}/api/web/health",
            method="OPTIONS",
            headers={"Origin": "https://luisp1028.github.io"},
        )
        self.assertEqual(code, 204)
        self.assertEqual(hdrs.get("access-control-allow-origin"), "https://luisp1028.github.io")

        # Disallowed preflight -> 403 fail-fast with zero ACAO header
        bad_code, bad_hdrs, bad_body = _http_request(
            f"{self.api_base}/api/web/health",
            method="OPTIONS",
            headers={"Origin": "https://attacker.example.com"},
        )
        self.assertEqual(bad_code, 403)
        self.assertIsNone(bad_hdrs.get("access-control-allow-origin"))
        err_json = json.loads(bad_body.decode("utf-8"))
        self.assertEqual(err_json["error"], "ORIGIN_NOT_ALLOWED")

        # Allowed GET /api/web/health
        h_code, h_hdrs, h_body = _http_request(
            f"{self.api_base}/api/web/health",
            headers={"Origin": "https://luisp1028.github.io"},
        )
        self.assertEqual(h_code, 200)
        self.assertEqual(h_hdrs.get("access-control-allow-origin"), "https://luisp1028.github.io")
        health = json.loads(h_body.decode("utf-8"))
        self.assertTrue(health["ok"])
        self.assertEqual(health["status"], "ready")
        self.assertEqual(health["max_swap_video_sec"], 15.0)

    def test_03_channels_and_library_public_gcs_urls(self) -> None:
        """Verifies GET /api/web/channels and GET /api/web/library enrich items with direct GCS URLs."""
        seed_starter_gcs_assets(self.gcs, ensure_public_read=True)

        c_code, _, c_body = _http_request(f"{self.api_base}/api/web/channels")
        self.assertEqual(c_code, 200)
        c_data = json.loads(c_body.decode("utf-8"))
        c_ids = [c["channel_id"] for c in c_data["channels"]]
        self.assertIn("knightcore", c_ids)
        self.assertIn("character-swap", c_ids)

        l_code, _, l_body = _http_request(f"{self.api_base}/api/web/library?channel_id=knightcore")
        self.assertEqual(l_code, 200)
        lib = json.loads(l_body.decode("utf-8"))
        self.assertGreaterEqual(len(lib["people"]), 2)
        self.assertGreaterEqual(len(lib["sets"]), 1)
        self.assertGreaterEqual(len(lib["videos"]), 2)

        person0 = lib["people"][0]
        self.assertTrue(person0["public_url"].startswith(f"https://storage.googleapis.com/{self.bucket}/refs/people/"))
        self.assertEqual(person0["public_thumbnail_url"], person0["public_url"])

        vid0 = lib["videos"][0]
        self.assertTrue(vid0["public_media_url"].startswith(f"https://storage.googleapis.com/{self.bucket}/refs/videos/"))
        self.assertIsNone(vid0["public_thumbnail_url"])  # Never put .mp4 in public_thumbnail_url!
        self.assertTrue(vid0["default_target_description"])

    def test_04_selfie_ortho_preview_cancel_approve_and_ttl_eviction(self) -> None:
        """Verifies selfie ortho preview stays staged out of GCS on Retry/Cancel and saves to refs/people/ on Approve."""
        before_people = set(k for k in self.gcs_state.objects if k.startswith("refs/people/"))

        # 1. Preview + Cancel (Retry) -> refs/people/ MUST remain untouched
        ctype, mp_body = _build_multipart_body(
            {"pose": "standing_neutral"},
            {"front_image": ("visitor_raw.png", "image/png", self.valid_ortho_png)},
        )
        p_code, _, p_raw = _http_request(
            f"{self.api_base}/api/web/ortho/preview",
            method="POST",
            headers={"Content-Type": ctype, "Content-Length": str(len(mp_body)), "Origin": "https://luisp1028.github.io"},
            body=mp_body,
        )
        self.assertEqual(p_code, 200)
        prev = json.loads(p_raw.decode("utf-8"))
        self.assertTrue(prev["ok"])
        pid = prev["preview_id"]
        self.assertEqual(prev["resolution"], [1024, 1024])
        self.assertEqual(set(k for k in self.gcs_state.objects if k.startswith("refs/people/")), before_people)

        # Fetch staged PNG bytes over GET /api/web/ortho/preview/<id>
        img_code, img_hdrs, img_bytes = _http_request(f"{self.api_base}{prev['preview_url']}")
        self.assertEqual(img_code, 200)
        self.assertEqual(img_hdrs.get("content-type"), "image/png")
        self.assertEqual(img_bytes[:8], b"\x89PNG\r\n\x1a\n")

        # Cancel preview -> cleans up temp directory and returns 404 afterwards
        can_body = json.dumps({"preview_id": pid}).encode("utf-8")
        c_code, _, c_raw = _http_request(
            f"{self.api_base}/api/web/ortho/cancel",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(can_body))},
            body=can_body,
        )
        self.assertEqual(c_code, 200)
        self.assertTrue(json.loads(c_raw.decode("utf-8"))["discarded"])
        gone_code, _, _ = _http_request(f"{self.api_base}{prev['preview_url']}")
        self.assertEqual(gone_code, 404)

        # 2. Preview + Approve -> persists 1024x1024 PNG to refs/people/ and returns public_url
        p2_code, _, p2_raw = _http_request(
            f"{self.api_base}/api/web/ortho/preview",
            method="POST",
            headers={"Content-Type": ctype, "Content-Length": str(len(mp_body))},
            body=mp_body,
        )
        self.assertEqual(p2_code, 200)
        pid2 = json.loads(p2_raw.decode("utf-8"))["preview_id"]

        app_body = json.dumps({"preview_id": pid2, "filename": "hero_visitor.png"}).encode("utf-8")
        a_code, _, a_raw = _http_request(
            f"{self.api_base}/api/web/ortho/approve",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(app_body))},
            body=app_body,
        )
        self.assertEqual(a_code, 200)
        approved = json.loads(a_raw.decode("utf-8"))
        self.assertTrue(approved["approved"])
        self.assertEqual(approved["item"]["object_path"], "refs/people/hero_visitor.png")
        self.assertIn("refs/people/hero_visitor.png", self.gcs_state.objects)
        self.assertTrue(approved["item"]["public_url"].endswith("/refs/people/hero_visitor.png"))

        # 3. Verify TTL eviction in WebOrthoPreviewStore
        short_store = WebOrthoPreviewStore(ttl_sec=30.0, max_items=4)
        try:
            created = short_store.create_preview(
                raw_filename="ttl_test.png",
                front_image_bytes=self.valid_ortho_png,
                generator_fn=lambda prompt, refs, view: self.valid_ortho_png,
            )
            evicted = short_store.sweep_expired(now_monotonic=time.monotonic() + 60.0)
            self.assertEqual(evicted, 1)
            self.assertIsNone(short_store.pop_preview(created["preview_id"]))
        finally:
            short_store.close()

    def test_05_streaming_multipart_chunk_split_and_video_15s_cap(self) -> None:
        """Verifies streaming boundary split safety (`0o600` temp file) and authoritative `ffprobe` 15.0s cap."""
        vid_dir = self.tmp_root / "videos"
        vid_dir.mkdir(parents=True, exist_ok=True)
        valid_mp4 = vid_dir / "valid_4s.mp4"
        over_mp4 = vid_dir / "too_long_16s.mp4"

        synthesize_starter_video_mp4(
            {"filename": "valid_4s.mp4", "width": 768, "height": 1344, "duration_sec": 4.0, "fps": 24},
            valid_mp4,
        )
        synthesize_starter_video_mp4(
            {"filename": "too_long_16s.mp4", "width": 768, "height": 1344, "duration_sec": 16.4, "fps": 24},
            over_mp4,
            enforce_cap=False,
        )

        # Test tiny 4096-byte chunk_size boundary split in stream_multipart_file_to_temp + 0o600 mode
        ctype_split, body_split = _build_multipart_body(
            {"default_target_description": "dancer in center"},
            {"video": ("valid_4s.mp4", "video/mp4", valid_mp4.read_bytes())},
        )
        temp_p, fn_out, fields_out, sz_out = stream_multipart_file_to_temp(
            BytesIO(body_split),
            ctype_split,
            len(body_split),
            max_bytes=50 * 1024 * 1024,
            chunk_size=4096,
            expected_file_fields=("video",),
        )
        try:
            mode_bits = temp_p.stat().st_mode & 0o777
            self.assertEqual(mode_bits, 0o600)
            self.assertEqual(fn_out, "valid_4s.mp4")
            self.assertEqual(fields_out.get("default_target_description"), "dancer in center")
            self.assertEqual(sz_out, valid_mp4.stat().st_size)
        finally:
            temp_p.unlink(missing_ok=True)

        # Reject > 15.0s clip via POST /api/web/upload/video -> HTTP 400 SWAP_DURATION_EXCEEDED
        ctype_over, body_over = _build_multipart_body(
            {},
            {"video": ("too_long_16s.mp4", "video/mp4", over_mp4.read_bytes())},
        )
        over_code, _, over_raw = _http_request(
            f"{self.api_base}/api/web/upload/video",
            method="POST",
            headers={"Content-Type": ctype_over, "Content-Length": str(len(body_over))},
            body=body_over,
        )
        self.assertEqual(over_code, 400)
        over_err = json.loads(over_raw.decode("utf-8"))
        self.assertEqual(over_err["error"], "SWAP_DURATION_EXCEEDED")
        self.assertIn("15 seconds or shorter", over_err["message"])
        self.assertNotIn("refs/videos/too_long_16s.mp4", self.gcs_state.objects)

        # Accept <= 15.0s clip via POST /api/web/upload/video -> saved to refs/videos/
        ok_code, _, ok_raw = _http_request(
            f"{self.api_base}/api/web/upload/video",
            method="POST",
            headers={"Content-Type": ctype_split, "Content-Length": str(len(body_split))},
            body=body_split,
        )
        self.assertEqual(ok_code, 200)
        ok_json = json.loads(ok_raw.decode("utf-8"))
        self.assertTrue(ok_json["ok"])
        self.assertEqual(ok_json["item"]["object_path"], "refs/videos/valid_4s.mp4")
        self.assertEqual(ok_json["item"]["aspect_ratio"], "9:16")
        self.assertLessEqual(ok_json["item"]["duration_sec"], 15.0)

    def _wait_for_job_state(
        self,
        batch_job_id: str,
        target_states: Sequence[str],
        *,
        timeout_sec: float = 10.0,
    ) -> Dict[str, Any]:
        targets = {str(s).upper() for s in target_states}
        deadline = time.monotonic() + float(timeout_sec)
        last_view: Dict[str, Any] = {}
        while time.monotonic() < deadline:
            code, _, raw = _http_request(f"{self.api_base}/api/web/jobs/{batch_job_id}")
            self.assertEqual(code, 200)
            last_view = json.loads(raw.decode("utf-8"))
            if str(last_view.get("state") or "").upper() in targets:
                return last_view
            time.sleep(0.05)
        self.fail(f"Job '{batch_job_id}' did not reach {sorted(targets)} within {timeout_sec}s; last={last_view}")

    def test_06_custom_scene_caps_auto_seed_and_closed_loop_status(self) -> None:
        """Verifies Custom Scene pure-native caps (400 RETIRED_VOICE_MODE), HTTP 202 async compile, and closed-loop status."""
        seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        people_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png", "kind": "person", "category": "people"}

        # 0 visual refs -> HTTP 400
        b0 = json.dumps({"channel_id": "knightcore", "visual_refs": [], "aspect_ratio": "9:16"}).encode("utf-8")
        c0, _, _ = _http_request(
            f"{self.api_base}/api/web/submit/scene",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b0))},
            body=b0,
        )
        self.assertEqual(c0, 400)

        # > 9 visual refs (10 refs) -> HTTP 400
        b10 = json.dumps({"channel_id": "knightcore", "visual_refs": [people_ref] * 10}).encode("utf-8")
        c10, _, _ = _http_request(
            f"{self.api_base}/api/web/submit/scene",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b10))},
            body=b10,
        )
        self.assertEqual(c10, 400)

        # Any legacy voice_refs (1, 4, or >15s) -> HTTP 400 RETIRED_VOICE_MODE (FS-050 §3.4)
        v_ref = {"name": "v1.wav", "object_path": "refs/voices/v1.wav", "duration_sec": 3.0}
        v_long = {"name": "v2.wav", "object_path": "refs/voices/v2.wav", "duration_sec": 6.0}
        for bad_voices in ([v_ref], [v_ref] * 4, [v_long] * 3):
            bv = json.dumps({"channel_id": "knightcore", "visual_refs": [people_ref], "voice_refs": bad_voices}).encode("utf-8")
            cv, _, rv = _http_request(
                f"{self.api_base}/api/web/submit/scene",
                method="POST",
                headers={"Content-Type": "application/json", "Content-Length": str(len(bv))},
                body=bv,
            )
            self.assertEqual(cv, 400)
            self.assertEqual(json.loads(rv.decode("utf-8"))["error"], "RETIRED_VOICE_MODE")

        # Valid Custom Scene with blank scenario (auto Seed Bank draw) + 16:9 toggle + FS-035 turbo_8step profile & locked 1 clip
        valid_scene = json.dumps(
            {
                "channel_id": "knightcore",
                "visual_refs": [people_ref],
                "scenario": "",
                "aspect_ratio": "16:9",
                "clip_count": 5,  # Must be ignored -> locked to 1
                "render_profile": "turbo_8step",  # FS-035 honors 3-way profile selection
                "rng_seed": 7,
            }
        ).encode("utf-8")
        t_sub = time.perf_counter()
        sc_code, _, sc_raw = _http_request(
            f"{self.api_base}/api/web/submit/scene",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(valid_scene)),
                "CF-Connecting-IP": "198.51.100.11",
            },
            body=valid_scene,
        )
        self.assertLessEqual(time.perf_counter() - t_sub, 2.0)
        self.assertEqual(sc_code, 202)
        sc_res = json.loads(sc_raw.decode("utf-8"))
        self.assertEqual(sc_res["state"], "PENDING_COMPILE")
        self.assertEqual(sc_res["status_label"], "Preparing Prompt")
        self.assertEqual(sc_res["queue_kind"], "episodes")
        self.assertTrue(str(sc_res.get("gcs_prefix") or "").startswith("platodoomsocial/"))
        self.assertIn(sc_res["metadata_path"], self.gcs_state.objects)

        # Background compile pool transitions PENDING_COMPILE -> QUEUED asynchronously
        jid = sc_res["batch_job_id"]
        queued_view = self._wait_for_job_state(jid, ("QUEUED",))
        self.assertGreaterEqual(queued_view["queue_position"], 1)
        self.assertIn("Queued — #", queued_view["status_label"])
        self.assertEqual(queued_view["job"]["render_profile_id"], "turbo_8step")
        self.assertEqual(queued_view["job"]["aspect_ratio"], "16:9")

        # Simulate Colab FIFO worker claiming, rendering, and completing job -> verify GET /api/web/jobs/<id>
        claimed_res = claim_next_fifo_job(self.gcs, "episodes", worker_id="test-colab-worker")
        self.assertIsNotNone(claimed_res)
        assert claimed_res is not None
        claimed_doc, job_path = claimed_res
        self.assertEqual(job_path, f"platodoomsocial/queue/{jid}.json")
        lease_token = claimed_doc["lease"]["lease_token"]

        record_job_progress(
            self.gcs,
            job_path,
            lease_token=lease_token,
            state="RENDERING",
            stage="rendering",
            label="Rendering clip 1/1",
        )
        r_code, _, r_raw = _http_request(f"{self.api_base}/api/web/jobs/{jid}")
        self.assertEqual(r_code, 200)
        self.assertEqual(json.loads(r_raw.decode("utf-8"))["status_label"], "Rendering")

        ep_prefix = sc_res["gcs_prefix"]
        ep_id = sc_res["episode_id"]
        complete_batch_job(
            self.gcs,
            job_path,
            lease_token=lease_token,
            outputs={
                "video_id": ep_id,
                "channel_id": "knightcore",
                "web_video_path": f"{ep_prefix}/web_{ep_id}.mp4",
                "poster_path": f"{ep_prefix}/poster_{ep_id}.jpg",
            },
        )
        done_code, _, done_raw = _http_request(f"{self.api_base}/api/web/jobs/{jid}")
        self.assertEqual(done_code, 200)
        done_view = json.loads(done_raw.decode("utf-8"))
        self.assertEqual(done_view["state"], "COMPLETED")
        self.assertEqual(done_view["status_label"], "Live in Feed!")
        self.assertTrue(done_view["outputs"]["public_web_video_url"].endswith(f"/web_{ep_id}.mp4"))
        self.assertTrue(done_view["outputs"]["public_poster_url"].endswith(f"/poster_{ep_id}.jpg"))

    def test_07_character_swap_validation_and_async_compile_lifecycle(self) -> None:
        """Verifies Character Swap single-character, <=15s, required target_description, HTTP 202 async compile, and failure refund."""
        seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        char_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png"}
        vid_ref = {"name": "starter_stage_solo_9x16.mp4", "object_path": "refs/videos/starter_stage_solo_9x16.mp4", "duration_sec": 4.0}

        # Reject 2 characters -> HTTP 400 SINGLE_CHARACTER_PASS_ONLY
        b_multi = json.dumps(
            {
                "character_image": char_ref,
                "characters": [char_ref, char_ref],
                "source_video": vid_ref,
                "target_description": "the performer",
            }
        ).encode("utf-8")
        cm_code, _, cm_raw = _http_request(
            f"{self.api_base}/api/web/submit/swap",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b_multi))},
            body=b_multi,
        )
        self.assertEqual(cm_code, 400)
        self.assertEqual(json.loads(cm_raw.decode("utf-8"))["error"], "SINGLE_CHARACTER_PASS_ONLY")

        # Reject empty target_description -> HTTP 400 MISSING_SAM_TARGET_DESCRIPTION
        b_notarget = json.dumps(
            {
                "character_image": char_ref,
                "source_video": vid_ref,
                "target_description": "   ",
            }
        ).encode("utf-8")
        nt_code, _, nt_raw = _http_request(
            f"{self.api_base}/api/web/submit/swap",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b_notarget))},
            body=b_notarget,
        )
        self.assertEqual(nt_code, 400)
        self.assertEqual(json.loads(nt_raw.decode("utf-8"))["error"], "MISSING_SAM_TARGET_DESCRIPTION")

        # Valid Character Swap submission -> returns HTTP 202 PENDING_COMPILE, compiles asynchronously to QUEUED swap_hero_30step
        b_ok = json.dumps(
            {
                "character_image": char_ref,
                "source_video": vid_ref,
                "target_description": "the central performer standing in the foreground",
            }
        ).encode("utf-8")
        sw_code, _, sw_raw = _http_request(
            f"{self.api_base}/api/web/submit/swap",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(b_ok)),
                "CF-Connecting-IP": "198.51.100.12",
            },
            body=b_ok,
        )
        self.assertEqual(sw_code, 202)
        sw_res = json.loads(sw_raw.decode("utf-8"))
        self.assertEqual(sw_res["state"], "PENDING_COMPILE")
        self.assertEqual(sw_res["status_label"], "Preparing Prompt")
        self.assertEqual(sw_res["queue_kind"], "swap")
        sw_queued = self._wait_for_job_state(sw_res["batch_job_id"], ("QUEUED",))
        self.assertEqual(sw_queued["job"]["render_profile_id"], "swap_hero_30step")

        # Induced background provider failure -> HTTP 202 -> FAILED with redacted error & refunded SQLite quota!
        type(self).compiler_fail_next = True
        try:
            sw2_code, _, sw2_raw = _http_request(
                f"{self.api_base}/api/web/submit/swap",
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(b_ok)),
                    "CF-Connecting-IP": "198.51.100.13",
                },
                body=b_ok,
            )
            self.assertEqual(sw2_code, 202)
            sw2_res = json.loads(sw2_raw.decode("utf-8"))
            self.assertEqual(sw2_res["state"], "PENDING_COMPILE")
            self.assertEqual(sw2_res["status_label"], "Preparing Prompt")
            sw2_failed = self._wait_for_job_state(sw2_res["batch_job_id"], ("FAILED",))
            self.assertEqual(sw2_failed["state"], "FAILED")
            self.assertTrue((sw2_failed.get("error") or {}).get("message"))
        finally:
            type(self).compiler_fail_next = False

        # Visitor's refunded anonymous quota immediately allows a fresh submission from the same IP!
        sw3_code, _, sw3_raw = _http_request(
            f"{self.api_base}/api/web/submit/swap",
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(b_ok)),
                "CF-Connecting-IP": "198.51.100.13",
            },
            body=b_ok,
        )
        self.assertEqual(sw3_code, 202)
        sw3_res = json.loads(sw3_raw.decode("utf-8"))
        sw3_queued = self._wait_for_job_state(sw3_res["batch_job_id"], ("QUEUED",))
        self.assertEqual(sw3_queued["state"], "QUEUED")

    def test_08_cloudflare_tunnel_helpers_and_cli_entrypoints(self) -> None:
        """Verifies Cloudflare Tunnel URL parser, launchd plist generation, and `platodoom web-api` CLI."""
        sample_log = "2026-12-05T01:00:00Z INF |  https://ancient-ruins-deck.trycloudflare.com  |"
        self.assertEqual(
            extract_trycloudflare_url(sample_log),
            "https://ancient-ruins-deck.trycloudflare.com",
        )
        cmd_quick = build_cloudflared_command(local_url="http://127.0.0.1:8787")
        self.assertIn("--url", cmd_quick)
        self.assertIn("http://127.0.0.1:8787", cmd_quick)

        plists = build_launchd_plists(
            host="127.0.0.1",
            port=8787,
            bucket=self.bucket,
            cors_origins=["https://luisp1028.github.io"],
            tunnel_name="platodoom-web-api",
        )
        self.assertIn("com.platodoom.web-api.plist", plists)
        self.assertIn("com.platodoom.cloudflared.plist", plists)
        self.assertIn("com.platodoom.social-safety-check.plist", plists)
        api_plist_xml = plists["com.platodoom.web-api.plist"].decode("utf-8")
        self.assertIn("<string>com.platodoom.web-api</string>", api_plist_xml)
        self.assertIn("<string>https://luisp1028.github.io</string>", api_plist_xml)
        self.assertTrue(api_plist_xml.startswith('<?xml version="1.0" encoding="UTF-8"?>'))
        safety_plist_xml = plists["com.platodoom.social-safety-check.plist"].decode("utf-8")
        self.assertIn("<string>com.platodoom.social-safety-check</string>", safety_plist_xml)
        self.assertIn("<key>StartInterval</key>", safety_plist_xml)
        self.assertIn("<integer>300</integer>", safety_plist_xml)
        self.assertIn("<string>--social-safety-check</string>", safety_plist_xml)

        # Verify CLI entrypoints (`platodoom/cli.py web-api --help` & `server/app.py --help`) cold-boot cleanly
        for script_args in (
            [sys.executable, "-m", "platodoom.cli", "web-api", "--help"],
            [sys.executable, str(REPO_ROOT / "scripts" / "web_api_server.py"), "--help"],
            [sys.executable, str(REPO_ROOT / "server" / "app.py"), "--help"],
        ):
            proc = subprocess.run(script_args, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=10.0, check=False)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertIn("--cors-origin", proc.stdout)


if __name__ == "__main__":
    unittest.main()
