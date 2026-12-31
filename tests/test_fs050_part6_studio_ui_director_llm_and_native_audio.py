"""
FS-050 Part 6 of 7 — Comprehensive Verification Suite:
  Local `platodoom films` Studio UI, Loopback HTTP API, Live Parallel Director Production
  Room & Phase 2 Warm Re-Roll, Universal Provider-Agnostic LLM Settings + 3-Tier Dynamic
  Thinking Controls + Cancellable Async Compiles, Pure Native MiniMax-H3 Audio Cleanup +
  Per-Clip `realism_lora_active`, Gate 1/Gate 3 Media & Promote, and 4-Plane `COLAB_GPU_BUSY`
  (HTTP 409) Surface.

Strictly self-contained (zero `from tests.*` imports) so it executes cleanly under
`/opt/anaconda3/bin/python3 -m pytest` even when site-packages has an unrelated `tests` pkg.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import http.cookiejar
import http.server
import io
import json
import math
import os
from pathlib import Path
import re
import socketserver
import stat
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
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from playwright.sync_api import sync_playwright

from platodoom import director_tools as dt
from platodoom import leases
from platodoom import world_deltas as wd
from platodoom.films import FILMS_MODES_REGISTRY, FilmsLocalServer, _render_studio_html
from platodoom.gcs_storage import FilmsGCSStore

TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _make_pcm_wav_bytes(duration_sec: float = 2.0, sample_rate: int = 48000, freq_hz: float = 220.0) -> bytes:
    n_samples = max(1, int(round(duration_sec * sample_rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        step = 2.0 * math.pi * freq_hz / float(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            frames.extend(struct.pack("<h", int(10000.0 * math.sin(step * i))))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _launch_playwright_chromium(pw: Any) -> Any:
    env_exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or ""
    if env_exe and Path(env_exe).is_file():
        return pw.chromium.launch(headless=True, executable_path=env_exe)
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        for cand in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ):
            if Path(cand).is_file():
                return pw.chromium.launch(headless=True, executable_path=cand)
        raise


def _valid_voice_profile(
    *,
    language: str = "English",
    pitch: str = "low baritone",
    timbre: str = "weathered and resonant",
    pace: str = "measured",
    cadence: str = "deliberate and even",
    accent: str = "subtle northern",
) -> Dict[str, str]:
    return {
        "language": language,
        "pitch": pitch,
        "timbre": timbre,
        "pace": pace,
        "cadence": cadence,
        "accent": accent,
    }


def _openai_chat_ok(content: str) -> Tuple[int, Dict[str, str], Dict[str, Any]]:
    return (
        200,
        {"content-type": "application/json"},
        {
            "id": "chatcmpl_part6_mock",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": content},
                }
            ],
            "usage": {"prompt_tokens": 100, "completion_tokens": 60, "total_tokens": 160},
        },
    )


def _valid_ref2va_prompt(
    *,
    with_realism: bool = True,
    dialogue_line: Optional[str] = None,
) -> str:
    r_tok = "r34l1sm " if with_realism else ""
    det = (
        f"[Shot 1] Wide shot. <Subject 1> stands on the wet bridge and says, <d>[English] {dialogue_line}</d>"
        if dialogue_line
        else "[Shot 1] Wide shot. <Subject 1> steps carefully across the rain-slick stone bridge."
    )
    return "\n\n".join(
        [
            "subject_definitions:\n<Subject 1> is the armored knight from <Picture 1>.",
            f"summary:\n[reference generation] {r_tok}<Subject 1> crosses the wet bridge at twilight.",
            "retention_analysis:\n<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face, silhouette, and armor consistent.",
            f"detailed_description:\n{det}",
            "overall_soundscape:\nRaindrops hitting wet cobblestone and distant wind.",
            "non_diegetic_music:\nN/A",
        ]
    )


class _Part6FakeGCSState:
    """In-memory GCS JSON/XML API server with rewriteTo, multipart, Range 206, and metadata."""

    def __init__(self, bucket: str = "platodoom-fs050-part6-test") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.gen_seq = 100
        self.op_log: List[Tuple[str, str]] = []

    def seed(
        self,
        name: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        with self.lock:
            self.gen_seq += 1
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            rec = {
                "name": name,
                "bucket": self.bucket,
                "contentType": content_type,
                "size": str(len(data)),
                "generation": str(self.gen_seq),
                "metageneration": "1",
                "etag": f'"{self.gen_seq}"',
                "timeCreated": now,
                "updated": now,
                "metadata": {str(k): str(v) for k, v in (metadata or {}).items()},
                "_bytes": bytes(data),
            }
            self.objects[name] = rec
            return {k: v for k, v in rec.items() if k != "_bytes"}

    def seed_json(self, name: str, payload: Any, metadata: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
        return self.seed(
            name,
            json.dumps(payload, indent=2).encode("utf-8"),
            content_type="application/json",
            metadata=metadata,
        )

    def delete(self, name: str) -> bool:
        with self.lock:
            return self.objects.pop(name, None) is not None

    def get_record(self, name: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            rec = self.objects.get(name)
            return dict(rec) if rec else None

    def get_json(self, name: str) -> Any:
        rec = self.get_record(name)
        return json.loads(rec["_bytes"].decode("utf-8")) if rec else None

    def list_objects(self, prefix: str = "") -> List[Dict[str, Any]]:
        with self.lock:
            return [
                {k: v for k, v in rec.items() if k != "_bytes"}
                for nm, rec in sorted(self.objects.items())
                if nm.startswith(prefix)
            ]


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _start_fake_gcs_server(state: _Part6FakeGCSState) -> Tuple[_ThreadedHTTPServer, FilmsGCSStore]:
    rewrite_re = re.compile(
        rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$"
    )

    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_body(self) -> bytes:
            cl = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(cl) if cl > 0 else b""

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            path = parsed.path

            if path == f"/storage/v1/b/{state.bucket}":
                self._send_json(200, {"name": state.bucket, "location": "US"})
                return

            if path == f"/storage/v1/b/{state.bucket}/o":
                prefix = (qs.get("prefix") or [""])[0]
                with state.lock:
                    state.op_log.append(("LIST", prefix))
                self._send_json(200, {"items": state.list_objects(prefix)})
                return

            m_obj = re.fullmatch(rf"/storage/v1/b/{re.escape(state.bucket)}/o/(.+)", path)
            if m_obj:
                obj_name = urllib.parse.unquote(m_obj.group(1))
                rec = state.get_record(obj_name)
                if not rec:
                    self._send_json(404, {"error": {"code": 404, "message": f"Not found: {obj_name}"}})
                    return
                if (qs.get("alt") or [""])[0] == "media":
                    raw = rec["_bytes"]
                    self.send_response(200)
                    self.send_header("Content-Type", rec["contentType"])
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("x-goog-generation", str(rec["generation"]))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                self._send_json(200, {k: v for k, v in rec.items() if k != "_bytes"})
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {path}"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            path = parsed.path
            raw = self._read_body()

            m_rw = rewrite_re.match(path)
            if m_rw:
                src_name = urllib.parse.unquote(m_rw.group(1))
                dst_name = urllib.parse.unquote(m_rw.group(2))
                src_rec = state.get_record(src_name)
                if not src_rec:
                    self._send_json(404, {"error": {"code": 404, "message": f"Source not found: {src_name}"}})
                    return
                override_meta = dict(src_rec.get("metadata") or {})
                if raw:
                    try:
                        body_doc = json.loads(raw.decode("utf-8"))
                        if isinstance(body_doc.get("metadata"), dict):
                            override_meta.update({str(k): str(v) for k, v in body_doc["metadata"].items() if v is not None})
                    except Exception:
                        pass
                res = state.seed(dst_name, src_rec["_bytes"], content_type=src_rec["contentType"], metadata=override_meta)
                self._send_json(200, {"done": True, "resource": res})
                return

            if path == f"/upload/storage/v1/b/{state.bucket}/o":
                upload_type = (qs.get("uploadType") or ["media"])[0]
                if upload_type == "multipart":
                    ctype = self.headers.get("Content-Type") or ""
                    bm = re.search(r"boundary=([^\s;]+)", ctype)
                    boundary = (bm.group(1).strip('"') if bm else "").encode("utf-8")
                    parts = raw.split(b"--" + boundary)
                    meta_obj: Dict[str, Any] = {}
                    media_bytes = b""
                    media_ctype = "application/octet-stream"
                    idx_part = 0
                    for part in parts:
                        if not part or part in (b"--\r\n", b"--", b"\r\n"):
                            continue
                        if part.startswith(b"\r\n"):
                            part = part[2:]
                        if part.endswith(b"\r\n"):
                            part = part[:-2]
                        sep = part.find(b"\r\n\r\n")
                        if sep < 0:
                            continue
                        hdr_block = part[:sep].decode("utf-8", errors="replace")
                        body_part = part[sep + 4 :]
                        if idx_part == 0:
                            meta_obj = json.loads(body_part.decode("utf-8"))
                        else:
                            media_bytes = body_part
                            cm = re.search(r"(?im)^Content-Type:\s*(.+)$", hdr_block)
                            if cm:
                                media_ctype = cm.group(1).strip()
                        idx_part += 1
                    obj_name = str(meta_obj.get("name") or "")
                    rec = state.seed(
                        obj_name,
                        media_bytes,
                        content_type=str(meta_obj.get("contentType") or media_ctype),
                        metadata=meta_obj.get("metadata") if isinstance(meta_obj.get("metadata"), dict) else {},
                    )
                    self._send_json(200, rec)
                    return

                obj_name = urllib.parse.unquote((qs.get("name") or [""])[0])
                ctype = self.headers.get("Content-Type") or "application/octet-stream"
                rec = state.seed(obj_name, raw, content_type=ctype)
                self._send_json(200, rec)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST {path}"}})

        def do_PATCH(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            raw = self._read_body()
            m_obj = re.fullmatch(rf"/storage/v1/b/{re.escape(state.bucket)}/o/(.+)", path)
            if m_obj:
                obj_name = urllib.parse.unquote(m_obj.group(1))
                rec = state.get_record(obj_name)
                if not rec:
                    self._send_json(404, {"error": {"code": 404, "message": "Not found"}})
                    return
                patch = json.loads(raw.decode("utf-8")) if raw else {}
                new_meta = dict(rec.get("metadata") or {})
                if isinstance(patch.get("metadata"), dict):
                    new_meta.update({str(k): str(v) for k, v in patch["metadata"].items() if v is not None})
                updated = state.seed(obj_name, rec["_bytes"], content_type=rec["contentType"], metadata=new_meta)
                self._send_json(200, updated)
                return
            self._send_json(404, {"error": {"code": 404, "message": f"Unknown PATCH {path}"}})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            m_obj = re.fullmatch(rf"/storage/v1/b/{re.escape(state.bucket)}/o/(.+)", path)
            if m_obj:
                obj_name = urllib.parse.unquote(m_obj.group(1))
                if state.delete(obj_name):
                    self.send_response(204)
                    self.end_headers()
                    return
                self._send_json(404, {"error": {"code": 404, "message": "Not found"}})
                return
            self._send_json(404, {"error": {"code": 404, "message": f"Unknown DELETE {path}"}})

    srv = _ThreadedHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    gcs_store = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs050-p6-token"},
    )
    gcs_store._get_token = lambda force_refresh=False: "fake-fs050-p6-token"  # type: ignore[method-assign]
    return srv, gcs_store


def _seed_part6_fixture(state: _Part6FakeGCSState) -> None:
    state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, "image/jpeg")
    state.seed("refs/people/sir_todd.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/scenes/plaza.png", TINY_PNG_BYTES, "image/png")
    state.seed("channels/knightcore/sets/neon_plaza.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/state_variants/subj_aldric/sv_001.png", TINY_PNG_BYTES, "image/png")

    # Standalone Voice Studio voice referencing tiniman_ortho.jpeg via default_character_ref!
    state.seed("refs/voices/dev_homo/master_ref.wav", _make_pcm_wav_bytes(3.0), "audio/wav")
    state.seed_json(
        "refs/voices/dev_homo/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "dev_homo",
            "display_name": "Dev Homo",
            "language": "English",
            "duration_sec": 3.0,
            "sample_rate": 48000,
            "ref_text": "Standalone voice studio reference only.",
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
            "updated_at": "2026-12-31T10:00:00Z",
        },
    )

    state.seed_json(
        "channels/knightcore/channel.json",
        {
            "schema_version": 2,
            "channel_id": "knightcore",
            "channel_kind": "ref2va",
            "display_title": "knightcore — Late-Night Physical Comedy",
            "dialogue_mode": "non_verbal_only",
            "music_mode": "external_bed_only",
            "episode_mode": "custom_clip_builder",
            "aspect_ratio": "9:16",
            "sticky_render_profile": {
                "profile_id": "realism_30step",
                "workflow_mode": "final_30step_realism",
                "use_realism_lora": True,
                "realism_lora_strength": 0.75,
                "realism_trigger_token": "r34l1sm",
                "steps": 30,
            },
        },
    )
    state.seed_json(
        "channels/character-swap/channel.json",
        {
            "schema_version": 2,
            "channel_id": "character-swap",
            "channel_kind": "character_swap",
            "display_title": "character-swap — Video Character Replacement",
            "compiler_backend": "auto",
        },
    )
    state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})


class _StudioClient:
    """Authenticated local Studio HTTP client with real session cookie + CSRF header."""

    def __init__(self, server: FilmsLocalServer) -> None:
        self.server = server
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))
        resp = self.opener.open(server.build_launch_url(workspace="channels"), timeout=10)
        html = resp.read().decode("utf-8")
        m_csrf = re.search(r'const CSRF_TOKEN = "([^"]+)"', html)
        assert m_csrf is not None, "Missing CSRF_TOKEN in Studio HTML"
        self.csrf = m_csrf.group(1)

    def req(
        self,
        method: str,
        path: str,
        body: Optional[Mapping[str, Any]] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        url = f"{self.server.base_url}{path}"
        headers = {
            "X-Platodoom-CSRF": self.csrf,
            "Origin": self.server.base_url,
        }
        data: Optional[bytes] = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=20) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw.decode("utf-8"))
                return resp.status, {"_raw_bytes_len": len(raw), "content_type": ctype}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                return exc.code, json.loads(raw)
            except Exception:
                return exc.code, {"raw": raw}


# ===========================================================================
# Group 1 — Static & JS V8 Gate
# ===========================================================================
class TestGroup1StaticAndJsGate(unittest.TestCase):
    def test_single_script_v8_check_zero_dialogue_assembler_and_auto_defaults(self) -> None:
        films_src = (REPO_ROOT / "platodoom" / "films.py").read_text(encoding="utf-8")
        self.assertIsNone(
            re.search(r"^\s*(?:from\s+platodoom\.dialogue_assembler|import\s+[^\n]*dialogue_assembler)", films_src, re.M),
            "platodoom/films.py must have zero dialogue_assembler imports.",
        )
        self.assertNotIn("assemble_clip_dialogue_track", films_src)

        # Pure native mode registry
        req_inputs = " ".join(FILMS_MODES_REGISTRY["default"]["required_inputs"])
        self.assertNotIn("<Audio", req_inputs)
        self.assertIn("Pure native MiniMax-H3 audio", req_inputs)

        html = _render_studio_html("tok-part6-static", 8765)
        scripts = re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1, f"Expected strictly 1 <script> block, found {len(scripts)}")

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"node --check failed:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # All 4 backend selectors default strictly to "auto" (zero hardcoded agy-local selected)
        for sel_id in ("kcBackendSelect", "swapBackendSelect", "imgCompilerBackendSelect", "dirBackendSelect"):
            m_sel = re.search(rf'<select[^>]+id="{sel_id}"[^>]*>([\s\S]*?)</select>', html)
            self.assertIsNotNone(m_sel, f"Missing backend selector #{sel_id}")
            assert m_sel is not None
            self.assertIn('<option value="auto" selected>', m_sel.group(1))
            self.assertNotIn('value="agy-local" selected', m_sel.group(1))

        # All Part 6 UI anchors present
        for anchor in (
            'id="llmProvidersDrawerBtn"',
            'id="llmProvidersDrawer"',
            'id="kcThinkingWrap"',
            'id="dirThinkingWrap"',
            'id="imgThinkingWrap"',
            'id="swapThinkingWrap"',
            'id="ccCancelCompileBtn"',
            'id="kcCancelCompileBtn"',
            'id="swapCancelCompileBtn"',
            'id="imgCancelCompileBtn"',
            'id="kcBuilderModeDirectorBtn"',
            'id="kcDirectorRoomPanel"',
            'id="imgPromoteStateVariantWrap"',
            'id="imgPromoteProvenanceSelect"',
            'id="imgPromoteStyleLabelInput"',
        ):
            self.assertIn(anchor, html, f"Missing Part 6 UI anchor: {anchor}")

        # All retired video voice controls removed from Episode Studio HTML
        for retired in (
            'id="kcPrecisionOverrideTurboAdvisory"',
            'id="vocSendToClipModal"',
            'id="kcPickTakeModal"',
            'id="ccRoomAcousticsSelect"',
            'id="ccPrecisionOverrideCheck"',
            'id="ccVoiceModeBar"',
            'id="ccVoiceCapPill"',
            'id="ccLegacyTimbreDisclosure"',
            'data-cctab="voices"',
            "4. Voice References",
        ):
            self.assertNotIn(retired, html, f"Retired legacy video voice anchor still present: {retired}")


# ===========================================================================
# Group 2 — Universal LLM Providers (0o600, Zero Leak) & 3-Tier Dynamic Thinking
# ===========================================================================
class TestGroup2UniversalLlmProvidersAndThreeTierThinking(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs050_p6_llm_")
        self.cfg_path = Path(self.tmp_dir.name) / "config.json"
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs050-p6-llm",
            "PATH": "/usr/bin:/bin",
        }
        self.gcs_state = _Part6FakeGCSState(bucket="platodoom-fs050-p6-llm")
        _seed_part6_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)

        def _cap_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
            if url.rstrip("/").endswith("/v1/models"):
                return (
                    200,
                    {},
                    {
                        "data": [
                            {
                                "id": "Qwen/Qwen4-35B-A3B",
                                "architecture": {"input_modalities": ["text", "image"]},
                                "providers": [
                                    {
                                        "provider": "novita",
                                        "status": "live",
                                        "supports_tools": True,
                                        "supported_parameters": ["tools", "reasoning_effort"],
                                        "reasoning_efforts": ["xhigh", "high", "low", "none"],
                                        "default_reasoning_effort": "high",
                                        "thinking_mandatory": False,
                                    }
                                ],
                            },
                            {
                                "id": "acme/NonReasoning-7B",
                                "providers": [
                                    {
                                        "provider": "together",
                                        "status": "live",
                                        "supports_tools": True,
                                        "supported_parameters": ["tools"],
                                    }
                                ],
                            },
                            {
                                "id": "deepseek-ai/DeepSeek-R1",
                                "providers": [
                                    {
                                        "provider": "together",
                                        "status": "live",
                                        "supports_tools": True,
                                        "supported_parameters": ["tools", "reasoning_effort"],
                                        "mandatory_reasoning": True,
                                        "reasoning_efforts": ["low", "medium", "high"],
                                    }
                                ],
                            },
                        ]
                    },
                )
            if "/api/show" in url:
                body = kwargs.get("json_body") or {}
                m_name = str(body.get("model") or body.get("name") or "")
                if "deepseek-r1" in m_name.lower():
                    return 200, {}, {"capabilities": ["thinking", "tools"], "thinking": {"mandatory": True}}
                return 200, {}, {"capabilities": ["thinking", "tools"]}
            if "Qwen4-35B-A3B" in url:
                return (
                    200,
                    {},
                    {
                        "id": "Qwen/Qwen4-35B-A3B",
                        "architecture": {"input_modalities": ["text", "image"]},
                        "providers": [
                            {
                                "provider": "novita",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["tools", "reasoning_effort"],
                                "reasoning_efforts": ["xhigh", "high", "low", "none"],
                                "default_reasoning_effort": "high",
                                "thinking_mandatory": False,
                            }
                        ],
                    },
                )
            if "NonReasoning-7B" in url:
                return (
                    200,
                    {},
                    {
                        "id": "acme/NonReasoning-7B",
                        "providers": [
                            {
                                "provider": "together",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["tools"],
                            }
                        ],
                    },
                )
            if "DeepSeek-R1" in url:
                return (
                    200,
                    {},
                    {
                        "id": "deepseek-ai/DeepSeek-R1",
                        "providers": [
                            {
                                "provider": "together",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["tools", "reasoning_effort"],
                                "mandatory_reasoning": True,
                                "reasoning_efforts": ["low", "medium", "high"],
                            }
                        ],
                    },
                )
            raise RuntimeError("offline custom endpoint")

        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            transport_fn=_cap_transport,
        )
        self.server.start()
        self.client = _StudioClient(self.server)

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def test_provider_config_0600_secret_hygiene_and_playwright_3tier_thinking_controls(self) -> None:
        secret_hf = "hf_SuperSecretTokenValue987654321"
        secret_ant = "sk-ant-SuperSecretAnthropicKey123456"

        # 1. Save HF Router & Anthropic keys -> persisted 0o600, synced to _config_override, ZERO raw secret echo!
        st_save, body_save = self.client.req(
            "POST",
            "/api/llm/providers/config",
            {"provider_id": "hf_router", "api_key": secret_hf, "model_id": "Qwen/Qwen4-35B-A3B"},
        )
        self.assertEqual(st_save, 200, body_save)
        self.assertNotIn(secret_hf, json.dumps(body_save))
        self.assertTrue(body_save["status"]["auto_resolution"]["ok"])
        self.assertEqual(body_save["status"]["auto_resolution"]["provider_id"], "hf_router")
        self.assertTrue(self.cfg_path.is_file())
        self.assertEqual(stat.S_IMODE(self.cfg_path.stat().st_mode), 0o600)

        st_ant, body_ant = self.client.req(
            "POST",
            "/api/llm/providers/config",
            {"provider_id": "anthropic", "api_key": secret_ant},
        )
        self.assertEqual(st_ant, 200, body_ant)
        self.assertNotIn(secret_ant, json.dumps(body_ant))

        # Status & providers endpoints never leak raw keys
        st_s, body_s = self.client.req("GET", "/api/status")
        self.assertEqual(st_s, 200)
        self.assertNotIn(secret_hf, json.dumps(body_s))
        self.assertNotIn(secret_ant, json.dumps(body_s))
        self.assertIn("llm_providers", body_s)

        # 2. Capability probe API checks
        st_q4, body_q4 = self.client.req(
            "POST",
            "/api/llm/capabilities",
            {"provider_id": "hf_router", "model_id": "Qwen/Qwen4-35B-A3B", "refresh": True},
        )
        self.assertEqual(st_q4, 200, body_q4)
        q4_cap = body_q4["capabilities"]
        self.assertEqual(q4_cap["supported_efforts"], ["xhigh", "high", "low", "none"])
        self.assertEqual(q4_cap["default_effort"], "high")
        self.assertFalse(q4_cap["mandatory"])

        # 3. Live Headless Playwright Chromium: Verify all 5 thinking control modes + DOM zero-secret hygiene!
        console_errors: List[str] = []
        page_errors: List[str] = []
        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            context = browser.new_context(viewport={"width": 1440, "height": 960})
            page = context.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            try:
                page.goto(self.server.build_launch_url(workspace="channels"), wait_until="networkidle", timeout=20000)
                page.wait_for_selector("#llmProvidersDrawerBtn", state="visible", timeout=10000)

                # Open LLM Providers drawer & verify zero raw secrets anywhere in DOM
                page.click("#llmProvidersDrawerBtn")
                page.wait_for_selector("#llmProvidersDrawer.open", state="visible", timeout=5000)
                dom_html = page.content()
                self.assertNotIn(secret_hf, dom_html)
                self.assertNotIn(secret_ant, dom_html)

                # Save a new key via drawer -> password input clears immediately!
                page.select_option("#llmProviderSelect", "gemini")
                page.fill("#llmApiKeyInput", "AIzaSyFakeKeyPart6ShouldNeverEcho999")
                page.click("#llmSaveProviderBtn")
                page.wait_for_function("() => document.getElementById('llmApiKeyInput').value === ''", timeout=5000)
                self.assertNotIn("AIzaSyFakeKeyPart6ShouldNeverEcho999", page.content())

                # Case A: HF Router Qwen/Qwen4-35B-A3B -> strictly [default, xhigh, high, low, none] (ZERO medium, ZERO off!)
                page.select_option("#llmProviderSelect", "hf_router")
                page.fill("#llmModelIdInput", "Qwen/Qwen4-35B-A3B")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_selector("#drawerThinkingWrap", state="visible", timeout=5000)
                q4_opts = page.locator("#drawerThinkingSelect option").evaluate_all(
                    "els => els.map(e => ({value: e.value, text: e.textContent}))"
                )
                self.assertEqual([o["value"] for o in q4_opts], ["default", "xhigh", "high", "low", "none"])
                self.assertIn("Model Default (high)", q4_opts[0]["text"])
                self.assertNotIn("medium", [o["value"] for o in q4_opts])
                self.assertNotIn("off", [o["value"] for o in q4_opts])

                # Case B: Non-reasoning model -> thinking control completely HIDDEN!
                page.fill("#llmModelIdInput", "acme/NonReasoning-7B")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_function(
                    "() => document.getElementById('drawerThinkingWrap').style.display === 'none'",
                    timeout=5000,
                )
                self.assertTrue(page.locator("#drawerThinkingWrap").is_hidden())

                # Case C: Toggle-only Ollama model -> binary toggle shown, OFF enabled
                page.select_option("#llmProviderSelect", "openai_compat")
                page.select_option("#llmPresetSelect", "ollama")
                page.fill("#llmModelIdInput", "qwen3:8b")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_selector("#drawerThinkingToggle", state="visible", timeout=5000)
                self.assertFalse(page.locator('#drawerThinkingToggle option[value="off"]').is_disabled())

                # Case D: Mandatory thinking model -> OFF disabled + "Thinking required by model" note visible!
                page.fill("#llmModelIdInput", "deepseek-r1:32b")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_selector("#drawerThinkingMandatoryNote", state="visible", timeout=5000)
                self.assertIn("Thinking required by model", page.locator("#drawerThinkingMandatoryNote").inner_text())
                self.assertTrue(page.locator('#drawerThinkingToggle option[value="off"]').is_disabled())

                # Also verify mandatory effort model omits "off" / "none"
                page.select_option("#llmProviderSelect", "hf_router")
                page.fill("#llmModelIdInput", "deepseek-ai/DeepSeek-R1")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_selector("#drawerThinkingSelect", state="visible", timeout=5000)
                r1_vals = page.locator("#drawerThinkingSelect option").evaluate_all("els => els.map(e => e.value)")
                self.assertNotIn("off", r1_vals)
                self.assertNotIn("none", r1_vals)
                self.assertIn("Thinking required by model", page.locator("#drawerThinkingMandatoryNote").inner_text())

                # Case E: Tier 3 custom unprobed OpenAI-compat URL -> Model Default + opt-in manual_wire_protocol select!
                page.select_option("#llmProviderSelect", "openai_compat")
                page.select_option("#llmPresetSelect", "custom")
                page.fill("#llmBaseUrlInput", "http://127.0.0.1:19991/v1")
                page.fill("#llmModelIdInput", "local-custom-model")
                page.click("#llmProbeCapabilitiesBtn")
                page.wait_for_selector("#drawerManualWireWrap", state="visible", timeout=5000)
                self.assertEqual(page.locator("#drawerThinkingSelect").input_value(), "default")
                self.assertEqual(page.locator("#drawerManualWireSelect").input_value(), "omit")
            finally:
                context.close()
                browser.close()

        self.assertEqual(console_errors, [], f"Browser console errors: {console_errors}")
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")


# ===========================================================================
# Group 3 — Cancellable Async Compiles (202 + compile_job_id + Cancel)
# ===========================================================================
class TestGroup3CancellableAsyncCompiles(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs050_p6_async_")
        self.cfg_path = Path(self.tmp_dir.name) / "config.json"
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs050-p6-async",
            "HF_TOKEN": "hf_AsyncCompileToken1234567890",
        }
        self.gcs_state = _Part6FakeGCSState(bucket="platodoom-fs050-p6-async")
        _seed_part6_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)

        self.block_event = threading.Event()
        self.hold_in_transport = False

        def _async_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
            cancel_token = kwargs.get("cancel_token")
            if method == "GET":
                return (
                    200,
                    {},
                    {
                        "id": "Qwen/Qwen4-35B-A3B",
                        "architecture": {"input_modalities": ["text", "image"]},
                        "providers": [
                            {
                                "provider": "novita",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["tools", "reasoning_effort"],
                                "reasoning_efforts": ["xhigh", "high", "low", "none"],
                                "default_reasoning_effort": "high",
                            }
                        ],
                    },
                )
            if self.hold_in_transport:
                # Poll cancel_token cooperatively just like a real socket abort handler
                deadline = time.monotonic() + 10.0
                while time.monotonic() < deadline and not self.block_event.is_set():
                    if cancel_token is not None:
                        cancel_token.raise_if_cancelled()
                    time.sleep(0.05)
            body = kwargs.get("json_body") or {}
            text_blob = json.dumps(body)
            if "rewritten_prompt" in text_blob or "Qwen-Image" in text_blob or "wh_ratio" in text_blob:
                return _openai_chat_ok(
                    json.dumps(
                        {
                            "rewritten_prompt": "Isolated frontal portrait of knight on solid white backdrop.",
                            "wh_ratio": "1:1",
                            "ratio_follow": "",
                        }
                    )
                )
            if "Character Swap" in text_blob or "True Replace" in text_blob or "<Video 1>" in text_blob:
                return _openai_chat_ok(
                    json.dumps(
                        {
                            "prompt": "Replace the selected person in <Video 1> with the character in <Picture 1>, preserving camera motion and lighting."
                        }
                    )
                )
            return _openai_chat_ok(
                json.dumps(
                    {
                        "clip": {
                            "clip_index": 1,
                            "subject_definitions": ["<Subject 1> is the armored knight from <Picture 1>."],
                            "summary": "[reference generation] r34l1sm <Subject 1> crosses the wet bridge at twilight.",
                            "retention_analysis": [
                                "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps face, silhouette, and armor consistent."
                            ],
                            "style_opening": "Gritty twilight live-action cinema.",
                            "detailed_description": "[Shot 1] Wide shot. <Subject 1> steps carefully across the rain-slick stone bridge.",
                            "overall_soundscape": "Raindrops hitting wet cobblestone and distant wind.",
                            "non_diegetic_music": "N/A",
                        }
                    }
                )
            )

        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            transport_fn=_async_transport,
        )
        self.server.start()
        self.client = _StudioClient(self.server)

    def tearDown(self) -> None:
        self.block_event.set()
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def _poll_until_terminal(self, jid: str, timeout_sec: float = 10.0) -> Dict[str, Any]:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            st, body = self.client.req("GET", f"/api/compile-jobs/{jid}")
            self.assertEqual(st, 200, body)
            job = body["job"]
            if job["state"] in ("completed", "failed", "cancelled"):
                return job
            time.sleep(0.05)
        self.fail(f"Compile job {jid} did not reach terminal state within {timeout_sec}s")

    def test_async_compile_routes_and_live_playwright_cancel_button(self) -> None:
        # 1. Completed async compiles across clips/compile, compile, swap/compile, image-studio/compile-prompt
        self.hold_in_transport = False
        vis_ref = {
            "picture_slot": 1,
            "id": "refs/people/sir_todd.png",
            "name": "sir_todd.png",
            "drive_name": "sir_todd.png",
            "label": "Sir Todd",
            "kind": "person",
            "category": "people",
            "object_path": "refs/people/sir_todd.png",
            "gcs_uri": f"gs://{self.gcs_state.bucket}/refs/people/sir_todd.png",
        }
        st1, r1 = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "async": True,
                "visual_references": [vis_ref],
                "situation": "<Subject 1> walks across the rain-slick stone bridge.",
                "verbatim": False,
                "num_frames": 124,
                "render_profile": "realism_30step",
                "backend": "hf_router",
                "model_id": "Qwen/Qwen4-35B-A3B",
                "thinking": "low",
            },
        )
        self.assertEqual(st1, 202, r1)
        j1 = self._poll_until_terminal(r1["compile_job_id"])
        self.assertEqual(j1["state"], "completed", j1)
        self.assertTrue(j1["result"]["clip"]["realism_lora_active"])

        st2, r2 = self.client.req(
            "POST",
            "/api/image-studio/compile-prompt",
            {
                "async": True,
                "prompt": "knight portrait",
                "references": [],
                "backend": "hf_router",
                "model_id": "Qwen/Qwen4-35B-A3B",
            },
        )
        self.assertEqual(st2, 202, r2)
        j2 = self._poll_until_terminal(r2["compile_job_id"])
        self.assertEqual(j2["state"], "completed", j2)
        self.assertIn("portrait", j2["result"]["compiled_prompt"].lower())

        st3, r3 = self.client.req(
            "POST",
            "/api/channels/character-swap/swap/compile",
            {
                "async": True,
                "swap_style": "true_replace",
                "prompt_mode": "refined",
                "prompt_refiner_enabled": True,
                "backend": "hf_router",
                "model_id": "Qwen/Qwen4-35B-A3B",
                "instruction": "Replace the person in <Video 1> with <Picture 1>.",
            },
        )
        self.assertEqual(st3, 202, r3)
        j3 = self._poll_until_terminal(r3["compile_job_id"])
        self.assertEqual(j3["state"], "completed", j3)
        self.assertIn("<Video 1>", j3["result"]["compiled_prompt"])

        st_list, r_list = self.client.req("GET", "/api/compile-jobs")
        self.assertEqual(st_list, 200)
        self.assertGreaterEqual(r_list["count"], 3)

        # 2. Live Playwright Cancel button on slow async Custom Clip Builder compile -> clean cancellation <= 5s!
        self.hold_in_transport = True
        self.block_event.clear()
        console_errors: List[str] = []
        page_errors: List[str] = []
        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            context = browser.new_context(viewport={"width": 1440, "height": 960})
            page = context.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            try:
                page.goto(self.server.build_launch_url(workspace="channels"), wait_until="networkidle", timeout=20000)
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=10000)
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="sir_todd.png").click()
                page.fill("#ccSituationInput", "<Subject 1> dashes across the rain-slick bridge.")
                page.uncheck("#ccVerbatimCheck")

                t0 = time.monotonic()
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#ccCancelCompileBtn", state="visible", timeout=5000)
                with page.expect_response(lambda r: "/api/compile-jobs/" in r.url and r.url.endswith("/cancel")) as cancel_resp:
                    page.click("#ccCancelCompileBtn")
                self.assertEqual(cancel_resp.value.status, 200)
                page.wait_for_function(
                    "() => document.getElementById('ccAsyncCompileStatus').textContent.toLowerCase().includes('cancelled')",
                    timeout=5000,
                )
                self.assertLess(time.monotonic() - t0, 5.0)
            finally:
                context.close()
                browser.close()

        self.assertEqual(console_errors, [], f"Browser console errors: {console_errors}")
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")


# ===========================================================================
# Group 4 — Live Director Production Room, OCC Edit, Cancel, Continuity,
#           Gate 1/Gate 3 Media & Promote, Phase 2 Warm Re-Roll & Phase 3 Lock
# ===========================================================================
class TestGroup4DirectorProductionRoomAndWarmReroll(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs050_p6_dir_")
        self.cfg_path = Path(self.tmp_dir.name) / "config.json"
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs050-p6-dir",
            "HF_TOKEN": "hf_DirectorRoomToken1234567890",
        }
        self.gcs_state = _Part6FakeGCSState(bucket="platodoom-fs050-p6-dir")
        _seed_part6_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)

        self.jobs_rendered: List[str] = []

        def _dir_transport(method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, str], Any]:
            if method == "GET":
                return (
                    200,
                    {},
                    {
                        "id": "Qwen/Qwen4-35B-A3B",
                        "architecture": {"input_modalities": ["text", "image"]},
                        "providers": [
                            {
                                "provider": "novita",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["tools", "reasoning_effort"],
                                "reasoning_efforts": ["xhigh", "high", "low", "none"],
                                "default_reasoning_effort": "high",
                            }
                        ],
                    },
                )
            body = kwargs.get("json_body") or {}
            msgs = body.get("messages") or []
            full_blob = json.dumps(msgs)
            if "subject_definitions" in full_blob and "retention_analysis" in full_blob:
                m_idx = re.search(r"clip_index[^0-9]*([0-9]+)", full_blob, flags=re.I)
                c_idx = int(m_idx.group(1)) if m_idx else 1
                return _openai_chat_ok(
                    json.dumps(
                        {
                            "clip": {
                                "clip_index": c_idx,
                                "subject_definitions": [
                                    "<Subject 1> is Aldric from <Picture 1>.",
                                    "<Subject 2> is Iron Golem from <Picture 2>.",
                                    "<Subject 3> is Stone Bridge from <Picture 3>.",
                                ],
                                "summary": "[reference generation] Impasto oil painting style. <Subject 1> confronts <Subject 2> on <Subject 3>.",
                                "retention_analysis": [
                                    "<Subject 1> (appears in [Shot 1]): fully_preserved - keeps silhouette and armor consistent.",
                                    "<Subject 2> (appears in [Shot 1]): fully_preserved - keeps bronze frame consistent.",
                                    "<Subject 3> (appears in [Shot 1]): fully_preserved - keeps arched stone bridge intact.",
                                ],
                                "style_opening": "Impasto oil painting style with misty twilight palette.",
                                "detailed_description": "[Shot 1] Medium wide shot on <Subject 3>. <Subject 1> faces <Subject 2> as slow wind moves across the stones.",
                                "overall_soundscape": "Wind across wet stone and heavy metal creak.",
                                "non_diegetic_music": "N/A",
                            }
                        }
                    )
                )
            user_c = msgs[-1].get("content") if msgs else ""
            n_imgs = sum(1 for p in user_c if isinstance(p, dict) and p.get("type") == "image_url") if isinstance(user_c, list) else 0
            if n_imgs >= 2:
                return _openai_chat_ok(
                    json.dumps(
                        {
                            "rewritten_prompt": "Place the broadsword from <image2> into the right hand of the knight in <image1> while keeping pose and neutral studio backdrop unchanged.",
                            "wh_ratio": "",
                            "ratio_follow": "<image1>",
                        }
                    )
                )
            if n_imgs == 1:
                return _openai_chat_ok(
                    json.dumps(
                        {
                            "rewritten_prompt": "Add wet green moss across the bronze plating of <image1> while keeping pose and studio backdrop unchanged.",
                            "wh_ratio": "",
                            "ratio_follow": "<image1>",
                        }
                    )
                )
            return _openai_chat_ok(
                json.dumps(
                    {
                        "rewritten_prompt": "Oil painting isolated broadsword centered on solid neutral studio backdrop.",
                        "wh_ratio": "1:1",
                        "ratio_follow": "",
                    }
                )
            )

        def _wait_for_job(job_id: str) -> Dict[str, Any]:
            self.jobs_rendered.append(job_id)
            out_path = f"image_studio/jobs/{job_id}/outputs/out_01.png"
            self.gcs_state.seed(out_path, TINY_PNG_BYTES, "image/png")
            jdoc = self.gcs_state.get_json(f"image_studio/jobs/{job_id}/job.json") or {"job_id": job_id}
            jdoc["status"] = "completed"
            jdoc["outputs"] = [
                {
                    "index": 0,
                    "filename": "out_01.png",
                    "gcs_object_path": out_path,
                    "size_bytes": len(TINY_PNG_BYTES),
                    "has_alpha": False,
                }
            ]
            self.gcs_state.seed_json(f"image_studio/jobs/{job_id}/job.json", jdoc)
            return jdoc

        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            transport_fn=_dir_transport,
            director_wait_for_job_fn=_wait_for_job,
        )
        self.server.start()
        self.client = _StudioClient(self.server)

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def _seed_director_chapter(self, chap_id: str = "ch01_bridge") -> dt.ChapterWorkspace:
        ws = dt.ChapterWorkspace("knightcore", chap_id, user_home=Path(self.tmp_dir.name), env=self.env)
        ws.init_chapter(
            {
                "episode_title": "Chapter 1: Bridge of Runes",
                "status": "completed",
                "paragraph_count": 2,
                "scene_boundaries": [
                    {"scene_index": 1, "scene_id": "scene_01", "start_paragraph": 1, "end_paragraph": 2, "label": "Stone Bridge"}
                ],
                "visual_style": {
                    "mode": "custom",
                    "is_stylized": True,
                    "label": "Oil Painting",
                    "prompt": "Impasto oil painting style",
                    "style_label": "oil painting",
                },
                "aspect_ratio": "9:16",
            }
        )
        ws.write_record(
            "scenes",
            {
                "scene_id": "scene_01",
                "title": "Stone Bridge Encounter",
                "beats": [{"beat_id": "b1", "summary": "Aldric draws the rune blade on the stone bridge."}],
            },
            record_id="scene_01",
        )
        ws.write_record(
            "entities",
            {
                "subjects": {
                    "subj_aldric": {
                        "entity_id": "subj_aldric",
                        "entity_kind": "subject",
                        "ref_kind": "person",
                        "display_name": "Aldric",
                        "aliases": [],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "voice_profile": _valid_voice_profile(),
                        "base_ref_id": "ref:subj_aldric:v0_base",
                        "base_object_path": "refs/people/subj_aldric.png",
                    },
                    "subj_iron_golem": {
                        "entity_id": "subj_iron_golem",
                        "entity_kind": "subject",
                        "ref_kind": "person",
                        "display_name": "Iron Golem",
                        "aliases": [],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "voice_profile": None,
                        "base_ref_id": "ref:subj_iron_golem:v0_base",
                        "base_object_path": "refs/people/subj_iron_golem.png",
                    },
                },
                "settings": {
                    "set_bridge": {
                        "entity_id": "set_bridge",
                        "entity_kind": "setting",
                        "ref_kind": "set",
                        "display_name": "Stone Bridge",
                        "aliases": [],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "base_ref_id": "ref:set_bridge:v0_base",
                        "base_object_path": "refs/scenes/set_bridge.png",
                    }
                },
                "assets": {
                    "asset_rune_blade": {
                        "entity_id": "asset_rune_blade",
                        "entity_kind": "asset",
                        "ref_kind": "weapon",
                        "asset_kind": "weapon",
                        "display_name": "Rune Blade",
                        "aliases": [],
                        "matched_roster_id": None,
                        "user_uploaded": False,
                        "appears_visually": True,
                        "base_ref_id": "ref:asset_rune_blade:v0_base",
                        "base_object_path": "refs/assets/weapons/asset_rune_blade.png",
                    }
                },
            },
        )
        for eid, text in (
            ("subj_aldric", "Oil painting frontal orthographic portrait of knight Aldric on solid white backdrop."),
            ("subj_iron_golem", "Oil painting frontal orthographic view of bronze Iron Golem on solid white backdrop."),
            ("set_bridge", "Oil painting establishing plate of an arched stone bridge in misty twilight."),
            ("asset_rune_blade", "Oil painting isolated broadsword centered on neutral studio backdrop."),
        ):
            ws.write_record("visual_briefs", {"entity_id": eid, "visual_brief": text}, record_id=eid)
        ws.write_record(
            "shots",
            {
                "scene_id": "scene_01",
                "shots": [
                    {
                        "shot_id": "sh1",
                        "beat_ids": ["b1"],
                        "sequence_id": "",
                        "transition_from_previous": "cut",
                        "pacing": "brief",
                        "num_frames": 124,
                        "fps": 24,
                        "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"],
                        "framing": "Medium wide",
                        "motion": "Slow push in",
                        "dialogue": [],
                        "world_deltas": [
                            {"entity_id": "subj_aldric", "delta_key": "blade", "operation": "SET", "visual_state": "holding asset_rune_blade"},
                            {"entity_id": "subj_iron_golem", "delta_key": "moss", "operation": "SET", "visual_state": "covered in wet green moss"},
                        ],
                        "sound": "wind across wet stone",
                    },
                    {
                        "shot_id": "sh2",
                        "beat_ids": ["b1"],
                        "sequence_id": "",
                        "transition_from_previous": "cut",
                        "pacing": "brief",
                        "num_frames": 124,
                        "fps": 24,
                        "visible_asset_ids": ["subj_aldric", "subj_iron_golem", "set_bridge"],
                        "framing": "Close up",
                        "motion": "Static",
                        "dialogue": [],
                        "world_deltas": [],
                        "sound": "metal creak",
                    },
                ],
                "scene_end_state": [],
            },
            record_id="scene_01",
        )
        dt.films_message(
            ws,
            from_role="shot_director",
            to_role="visual_designer",
            body="Please render the rune blade engraving crisply for Shot 1.",
            needs_reply=True,
            artifact_refs=["shots/scene_01", "visual_briefs/asset_rune_blade"],
        )
        ws.save_channel_continuity(
            {
                "canonical_entities": {"subj_aldric": {"display_name": "Aldric"}},
                "locked_voice_profiles": {"subj_aldric": _valid_voice_profile()},
                "v0_base_refs": {"subj_aldric": "refs/people/subj_aldric.png"},
                "surviving_world_deltas": {},
                "chapters": ["ch00_prologue"],
            }
        )
        return ws

    def test_gate1_media_gate3_promote_director_occ_cancel_reroll_phase3_and_playwright_ui(self) -> None:
        # 1. Gate 1: /api/image-studio/media allowlist & fail-fast guards
        st_set, _ = self.client.req("GET", "/api/image-studio/media?path=channels/knightcore/sets/neon_plaza.png")
        self.assertEqual(st_set, 200)
        st_sv, _ = self.client.req("GET", "/api/image-studio/media?path=refs/state_variants/subj_aldric/sv_001.png")
        self.assertEqual(st_sv, 200)
        st_forb, b_forb = self.client.req("GET", "/api/image-studio/media?path=channels/knightcore/channel.json")
        self.assertEqual(st_forb, 403, b_forb)
        self.assertEqual(b_forb.get("code"), "FORBIDDEN_MEDIA_PATH")
        st_trav, b_trav = self.client.req("GET", "/api/image-studio/media?path=refs/../secret.png")
        self.assertEqual(st_trav, 400, b_trav)
        self.assertEqual(b_trav.get("code"), "INVALID_MEDIA_PATH")

        # 2. Gate 3: POST /api/image-studio/jobs/<jid>/promote supports state_variants & dual stylized provenance!
        out_p = "image_studio/jobs/job_p6_prom/outputs/out_01.png"
        self.gcs_state.seed(out_p, TINY_PNG_BYTES, "image/png")
        self.gcs_state.seed_json(
            "image_studio/jobs/job_p6_prom/job.json",
            {
                "job_id": "job_p6_prom",
                "status": "completed",
                "outputs": [{"index": 0, "filename": "out_01.png", "gcs_object_path": out_p, "size_bytes": len(TINY_PNG_BYTES)}],
            },
        )
        # Missing style_label on stylized provenance -> fail fast 400 MISSING_STYLE_LABEL!
        st_msl, b_msl = self.client.req(
            "POST",
            "/api/image-studio/jobs/job_p6_prom/promote",
            {
                "output_index": 0,
                "category": "state_variants",
                "entity_id": "subj_aldric",
                "state_hash": "a1b2c3d4e5f60708",
                "provenance": "stylized",
                "style_label": "",
            },
        )
        self.assertEqual(st_msl, 400, b_msl)
        self.assertEqual(b_msl.get("code"), "MISSING_STYLE_LABEL")

        # Valid state_variants + stylized provenance -> 200 OK promoted to refs/state_variants/<eid>/<hash>.png
        st_okp, b_okp = self.client.req(
            "POST",
            "/api/image-studio/jobs/job_p6_prom/promote",
            {
                "output_index": 0,
                "category": "state_variants",
                "entity_id": "subj_aldric",
                "state_hash": "a1b2c3d4e5f60708",
                "provenance": "stylized",
                "style_label": "oil painting",
            },
        )
        self.assertEqual(st_okp, 200, b_okp)
        self.assertEqual(b_okp["destination_gcs_path"], "refs/state_variants/subj_aldric/a1b2c3d4e5f60708.png")
        promoted_rec = self.gcs_state.get_record("refs/state_variants/subj_aldric/a1b2c3d4e5f60708.png")
        self.assertIsNotNone(promoted_rec)
        assert promoted_rec is not None
        self.assertEqual(promoted_rec["metadata"].get("provenance"), "stylized")
        self.assertEqual(promoted_rec["metadata"].get("style_label"), "oil painting")

        # 3. Seed chapter workspace & verify Director API (chapters, continuity, inspect, OCC edit, 409 conflict, cancel)
        self._seed_director_chapter("ch01_bridge")
        st_ch, b_ch = self.client.req("GET", "/api/channels/knightcore/director/chapters")
        self.assertEqual(st_ch, 200, b_ch)
        self.assertTrue(any(c["chapter_id"] == "ch01_bridge" for c in b_ch["chapters"]))

        st_cont, b_cont = self.client.req("GET", "/api/channels/knightcore/director/continuity")
        self.assertEqual(st_cont, 200, b_cont)
        self.assertIn("subj_aldric", b_cont["continuity"]["locked_voice_profiles"])

        st_room, b_room = self.client.req("GET", "/api/channels/knightcore/director/rooms/ch01_bridge?kind=scenes&record_id=scene_01")
        self.assertEqual(st_room, 200, b_room)
        cur_ver = b_room["workspace"]["record"]["version"]
        self.assertEqual(len(b_room["messages"]), 1)

        # Stale expected_version -> HTTP 409 WORKSPACE_VERSION_CONFLICT!
        st_409, b_409 = self.client.req(
            "POST",
            "/api/channels/knightcore/director/rooms/ch01_bridge/edit",
            {"kind": "scenes", "record_id": "scene_01", "payload": b_room["workspace"]["record"], "expected_version": cur_ver + 99},
        )
        self.assertEqual(st_409, 409, b_409)
        self.assertEqual(b_409.get("code"), "WORKSPACE_VERSION_CONFLICT")

        # Cancel preserves committed checkpoints
        st_can, b_can = self.client.req(
            "POST",
            "/api/channels/knightcore/director/rooms/ch01_bridge/cancel",
            {"reason": "operator_test_cancel"},
        )
        self.assertEqual(st_can, 200, b_can)
        self.assertEqual(b_can["status"], "cancelled")

        # 4. Phase 2 Manifest + WORKER_LOST GCS Reconciliation + Warm Re-Roll Cascade
        st_p2, b_p2 = self.client.req("POST", "/api/channels/knightcore/director/rooms/ch01_bridge/phase2/manifest", {})
        self.assertEqual(st_p2, 200, b_p2)
        p2_manifest = b_p2["phase2_manifest"]
        self.assertEqual(len(p2_manifest["subbatch_1"]), 4)
        self.assertEqual(len(p2_manifest["subbatch_2"]), 2)
        # Seed all 4 Sub-Batch 1 + 2 Sub-Batch 2 targets in fake GCS (simulating completed Phase 2 + WORKER_LOST)
        for t in p2_manifest["subbatch_1"] + p2_manifest["subbatch_2"]:
            self.gcs_state.seed(
                t["destination_object_path"],
                TINY_PNG_BYTES,
                "image/png",
                metadata={"provenance": "stylized", "style_label": "oil painting"},
            )
        st_rec, b_rec = self.client.req("POST", "/api/channels/knightcore/director/rooms/ch01_bridge/phase2/reconcile", {})
        self.assertEqual(st_rec, 200, b_rec)
        self.assertEqual(len(b_rec["already_promoted"]), 4)
        self.assertEqual(b_rec["pending_subbatch_1"], [])

        # 5. Live Headless Playwright Chromium: Director Production Room UI — OCC Edit, Warm Re-Roll Cascade & Phase 3 Fail-Fast!
        console_errors: List[str] = []
        page_errors: List[str] = []
        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            context = browser.new_context(viewport={"width": 1440, "height": 980})
            page = context.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            try:
                page.goto(self.server.build_launch_url(workspace="channels"), wait_until="networkidle", timeout=20000)
                page.wait_for_selector("#kcBuilderModeDirectorBtn", state="visible", timeout=10000)
                page.click("#kcBuilderModeDirectorBtn")
                page.wait_for_selector("#kcDirectorRoomPanel", state="visible", timeout=10000)
                page.wait_for_function(
                    "() => document.getElementById('dirChapterSelect').value === 'ch01_bridge'",
                    timeout=10000,
                )
                page.wait_for_selector("#dirWorkersStrip .dir-worker-pill", state="visible", timeout=10000)

                # Verify live workers strip, films_message stream, and continuity drawer rendered
                self.assertEqual(page.locator("#dirWorkersStrip .dir-worker-pill").count(), 7)
                self.assertIn("rune blade engraving", page.locator("#dirMessagesList").inner_text())
                self.assertIn("subj_aldric", page.locator("#dirContinuityBody").inner_text())

                # Inspect `entities` tab -> verify locked 6-key voice_profile highlight
                page.click('#dirInspectorTabs button[data-dirkind="entities"]')
                page.wait_for_selector("#dirEntityVoiceHighlights", state="visible", timeout=5000)
                self.assertIn("weathered and resonant", page.locator("#dirEntityVoiceHighlights").inner_text())

                # Inline OCC Edit on `visual_briefs/asset_rune_blade` -> bumps version & displays invalidated summary
                page.click('#dirInspectorTabs button[data-dirkind="visual_briefs"]')
                page.wait_for_function(
                    "() => document.getElementById('dirArtifactRecordSelect').options.length >= 4",
                    timeout=5000,
                )
                page.select_option("#dirArtifactRecordSelect", "asset_rune_blade")
                page.wait_for_function(
                    "() => document.getElementById('dirArtifactEditorInput').value.includes('asset_rune_blade')",
                    timeout=5000,
                )
                vb_json = json.loads(page.locator("#dirArtifactEditorInput").input_value())
                vb_json["visual_brief"] = "Oil painting ornate rune broadsword with sapphire pommel on neutral backdrop."
                page.fill("#dirArtifactEditorInput", json.dumps(vb_json, indent=2))
                page.click("#dirSaveArtifactEditBtn")
                page.wait_for_selector("#dirInvalidatedBanner.show", state="visible", timeout=8000)
                self.assertIn("Committed v2", page.locator("#dirInvalidatedBanner").inner_text())

                # Phase 2 Warm Re-Roll on `ref:asset_rune_blade:v0_base` via live card button -> selective cascade!
                self.jobs_rendered.clear()
                reroll_btn = page.locator('#dirPhase2Subbatch1Grid button[data-action="dir-reroll-asset"][data-ref-id="ref:asset_rune_blade:v0_base"]')
                reroll_btn.wait_for(state="visible", timeout=8000)
                reroll_btn.click()
                page.wait_for_function(
                    "() => document.getElementById('dirRerollCascadeSummary').textContent.includes('Warm Re-Roll')",
                    timeout=15000,
                )
                rr_text = page.locator("#dirRerollCascadeSummary").inner_text()
                self.assertIn("ref:asset_rune_blade:v0_base", rr_text)
                self.assertIn("ref:subj_aldric:sv_", rr_text)
                self.assertIn("unaffected_variant_ids=[ref:subj_iron_golem:sv_", rr_text)
                self.assertEqual(len(self.jobs_rendered), 2)

                # Phase 3 Pre-Flight Lock: delete a required GCS PNG -> MISSING_PREREQUISITE_IMAGES banner rendered cleanly!
                self.gcs_state.delete("refs/scenes/set_bridge.png")
                page.click("#dirPhase3CompileBtn")
                page.wait_for_selector("#dirPhase3DiagnosticBanner.show.error", state="visible", timeout=10000)
                p3_err = page.locator("#dirPhase3DiagnosticBanner").inner_text()
                self.assertIn("MISSING_PREREQUISITE_IMAGES", p3_err)
                self.assertIn("set_bridge.png", p3_err)
                self.assertEqual(page.locator("#alertBanner").get_attribute("data-error-code"), "MISSING_PREREQUISITE_IMAGES")
            finally:
                context.close()
                browser.close()

        unexpected_console = [
            e for e in console_errors
            if "status of 400" not in e and "status of 422" not in e
        ]
        self.assertEqual(unexpected_console, [], f"Browser console errors: {unexpected_console}")
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")


# ===========================================================================
# Group 5 — Pure Native Audio, default_character_ref Decoupling, Per-Clip
#           realism_lora_active & 4-Plane COLAB_GPU_BUSY (HTTP 409) Surface
# ===========================================================================
class TestGroup5PureNativeAudioPerClipLoraAndGpuBusy(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs050_p6_native_")
        self.cfg_path = Path(self.tmp_dir.name) / "config.json"
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "PLATODOOM_CONFIG_PATH": str(self.cfg_path),
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs050-p6-native",
        }
        self.gcs_state = _Part6FakeGCSState(bucket="platodoom-fs050-p6-native")
        _seed_part6_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)
        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            drive_sync_fn=lambda *_a, **_kw: {
                "file_id": "fake_drive_nb_p6",
                "colab_url": "https://colab.research.google.com/drive/fake_drive_nb_p6",
            },
        )
        self.server.start()
        self.client = _StudioClient(self.server)

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def test_retired_voice_modes_fail_fast_mixed_per_clip_lora_and_colab_gpu_busy_ui(self) -> None:
        # 1. GET /api/channels/knightcore has pure native voice modes and ZERO room_acoustics_presets
        st_ch, ch_doc = self.client.req("GET", "/api/channels/knightcore")
        self.assertEqual(st_ch, 200, ch_doc)
        self.assertEqual(ch_doc["valid_voice_modes"], ["native"])
        self.assertNotIn("room_acoustics_presets", ch_doc)

        # 2. Retired /dialogue/assemble & ALL legacy voice payloads fail fast HTTP 400 RETIRED_VOICE_MODE
        st_asm, b_asm = self.client.req("POST", "/api/channels/knightcore/dialogue/assemble", {"lines": []})
        self.assertEqual(st_asm, 400, b_asm)
        self.assertEqual(b_asm.get("code"), "RETIRED_VOICE_MODE")

        vis_ref = {
            "picture_slot": 1,
            "id": "refs/people/tiniman_ortho.jpeg",
            "name": "tiniman_ortho.jpeg",
            "drive_name": "tiniman_ortho.jpeg",
            "label": "tiniman",
            "kind": "person",
            "category": "people",
            "object_path": "refs/people/tiniman_ortho.jpeg",
            "gcs_uri": f"gs://{self.gcs_state.bucket}/refs/people/tiniman_ortho.jpeg",
        }
        for bad_payload in (
            {"visual_references": [vis_ref], "voice_mode": "voice_swap", "situation": "Walks.", "verbatim": True},
            {"visual_references": [vis_ref], "voice_swap": {"voice_id": "dev_homo"}, "situation": "Walks.", "verbatim": True},
            {"visual_references": [vis_ref], "dialogue_track": {"mode": "voice_studio_locked", "lines": []}, "situation": "Walks.", "verbatim": True},
            {"visual_references": [vis_ref], "voice_references": [{"id": "v1"}], "situation": "Walks.", "verbatim": True},
            {"visual_references": [vis_ref], "situation": "<Subject 1> speaks with <Audio 1>.", "verbatim": True},
        ):
            st_bad, b_bad = self.client.req("POST", "/api/channels/knightcore/clips/compile", bad_payload)
            self.assertEqual(st_bad, 400, f"Expected 400 RETIRED_VOICE_MODE for {bad_payload}: {b_bad}")
            self.assertEqual(b_bad.get("code"), "RETIRED_VOICE_MODE")

        # /compile must NOT hydrate GCS refs/voices/ and rejects explicit voices!
        st_comp_bad, b_comp_bad = self.client.req(
            "POST",
            "/api/channels/knightcore/compile",
            {"level2_enabled": False, "clip_count": 3, "subjects": [vis_ref], "voices": [{"id": "dev_homo"}]},
        )
        self.assertEqual(st_comp_bad, 400, b_comp_bad)
        self.assertEqual(b_comp_bad.get("code"), "RETIRED_VOICE_MODE")

        # 3. Mixed silent + talking photorealistic episode under realism_30step preserves episode realism_30step
        #    with per-clip realism_lora_active: True (silent) vs False (talking) across compile, publish, colab & batch!
        st_s, c_silent = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "visual_references": [vis_ref],
                "situation": "<Subject 1> sprints silently across the rain-slick bridge.",
                "verbatim": True,
                "num_frames": 124,
                "dialogue_mode": "non_verbal_only",
                "render_profile": "realism_30step",
                "clip_index": 1,
            },
        )
        self.assertEqual(st_s, 200, c_silent)
        self.assertTrue(c_silent["clip"]["realism_lora_active"])
        self.assertIn("r34l1sm", c_silent["clip"]["prompt"].lower())

        st_t, c_talk = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "visual_references": [vis_ref],
                "situation": '<Subject 1> looks at the camera and says, "Hold the bridge!"',
                "verbatim": True,
                "num_frames": 124,
                "dialogue_mode": "dialogue_allowed",
                "render_profile": "realism_30step",
                "clip_index": 2,
            },
        )
        self.assertEqual(st_t, 200, c_talk)
        self.assertFalse(c_talk["clip"]["realism_lora_active"])
        self.assertNotIn("r34l1sm", c_talk["clip"]["prompt"].lower())

        mixed_ep = {
            "episode_id": "ep_part6_mixed_lora",
            "channel_id": "knightcore",
            "episode_mode": "custom_clip_builder",
            "dialogue_mode": "dialogue_allowed",
            "music_mode": "external_bed_only",
            "watermark_enabled": False,
            "render_profile": {"profile_id": "realism_30step"},
            "video_spec": {"aspect_ratio": "9:16", "width": 768, "height": 1344, "fps": 24},
            "assets": {"subjects": [vis_ref], "items": [], "sets": [], "styles": [], "music": None},
            "clips": [c_silent["clip"], c_talk["clip"]],
            "clip_count": 2,
        }
        st_pub, b_pub = self.client.req("POST", "/api/channels/knightcore/episodes/publish", {"episode": mixed_ep})
        self.assertEqual(st_pub, 200, b_pub)
        stored_pub = self.gcs_state.get_json("channels/knightcore/episodes/ep_part6_mixed_lora/episode.json")
        self.assertEqual(stored_pub["render_profile"]["profile_id"], "realism_30step")
        self.assertTrue(stored_pub["clips"][0]["realism_lora_active"])
        self.assertFalse(stored_pub["clips"][1]["realism_lora_active"])

        st_bat, b_bat = self.client.req(
            "POST",
            "/api/channels/knightcore/batch/enqueue",
            {"episode": mixed_ep, "render_profile": "realism_30step"},
        )
        self.assertEqual(st_bat, 200, b_bat)
        stored_bat = self.gcs_state.get_json("channels/knightcore/episodes/ep_part6_mixed_lora/episode.json")
        self.assertEqual(stored_bat["render_profile"]["profile_id"], "realism_30step")
        self.assertTrue(stored_bat["clips"][0]["realism_lora_active"])
        self.assertFalse(stored_bat["clips"][1]["realism_lora_active"])

        # 4. 4-Plane COLAB_GPU_BUSY (HTTP 409) with top-level blocking_plane, holder, remediation + GET /api/colab/gpu-lock
        st_clr, b_clr = self.client.req("GET", "/api/colab/gpu-lock")
        self.assertEqual(st_clr, 200, b_clr)
        self.assertTrue(b_clr["clear"])

        # Seed active Plane 1 GCS heartbeat on image_studio/session/active.json
        self.gcs_state.seed_json(
            "image_studio/session/active.json",
            {
                "session_id": "sess_active_img_gpu",
                "state": "rendering",
                "notebook_name": "qwen_image_studio.ipynb",
                "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        )
        st_busy_probe, b_busy_probe = self.client.req("GET", "/api/colab/gpu-lock")
        self.assertEqual(st_busy_probe, 200, b_busy_probe)
        self.assertFalse(b_busy_probe["clear"])
        self.assertTrue(b_busy_probe["busy"])
        self.assertTrue(b_busy_probe["blocking_plane"])

        for route_path, payload in (
            ("/api/channels/knightcore/colab/launch", {"episode": mixed_ep, "mode": "open_tab", "publish_first": True, "render_profile": "realism_30step"}),
            ("/api/image-studio/session/boot", {"mode": "open_tab", "idle_timeout_min": 30}),
            ("/api/batch/launch", {"mode": "open_tab", "render_profile": "realism_30step"}),
        ):
            st_409, b_409 = self.client.req("POST", route_path, payload)
            self.assertEqual(st_409, 409, f"Expected 409 COLAB_GPU_BUSY on {route_path}, got {st_409}: {b_409}")
            self.assertEqual(b_409.get("code"), "COLAB_GPU_BUSY")
            self.assertTrue(b_409.get("blocking_plane"), b_409)
            self.assertIsNotNone(b_409.get("holder"), b_409)
            self.assertTrue(b_409.get("remediation"), b_409)

        # 5. Live Headless Playwright Chromium: default_character_ref decoupling, manual keyframes preserved,
        #    mixed per-clip r34l1sm badges, standalone Voice Studio intact, and COLAB_GPU_BUSY UI banner!
        console_errors: List[str] = []
        page_errors: List[str] = []
        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            context = browser.new_context(viewport={"width": 1440, "height": 980})
            page = context.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            try:
                page.goto(self.server.build_launch_url(workspace="channels"), wait_until="networkidle", timeout=20000)
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=10000)

                # Attach tiniman_ortho.jpeg (which has default_character_ref in Voice Studio!) -> pure visual ref, ZERO voice badge/promotion!
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="tiniman_ortho.jpeg").click()
                self.assertEqual(page.locator("#ccSelectedSlotsStrip select.kc-char-voice-select").count(), 0)
                self.assertEqual(page.locator("#ccSelectedSlotsStrip [data-char-voice-badge]").count(), 0)
                # Manual keyframe role selector (reference / start_frame / middle_frame / end_frame) preserved!
                role_sel = page.locator("#ccSelectedSlotsStrip select.cc-role-select").first
                role_sel.wait_for(state="visible", timeout=5000)
                role_sel.select_option("start_frame")
                self.assertEqual(role_sel.input_value(), "start_frame")
                role_sel.select_option("reference")

                # Select 30-Step Realism LoRA for mixed silent + talking photorealistic chapter!
                page.click('#kcProfileGrid .profile-card[data-profile="realism_30step"]')
                page.wait_for_function(
                    "() => document.querySelector('#kcProfileGrid .profile-card[data-profile=\"realism_30step\"]').classList.contains('active')",
                    timeout=5000,
                )

                # Author Clip 1 (Silent photorealistic realism_30step) -> r34l1sm ON
                page.check("#ccVerbatimCheck")
                page.uncheck("#ccDialogueCheck")
                page.fill("#ccSituationInput", "<Subject 1> leaps across the cobblestone alley.")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)

                # Author Clip 2 (Talking photorealistic realism_30step) -> r34l1sm OFF (Talking Clip)
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="tiniman_ortho.jpeg").click()
                page.check("#ccDialogueCheck")
                page.fill("#ccSituationInput", '<Subject 1> yells, "Look out ahead!"')
                page.click("#ccCompileAddBtn")
                page.wait_for_function("() => document.querySelectorAll('#kcClipList .clip-card').length === 2", timeout=10000)

                badges = page.locator('#kcClipList .clip-card [data-realism-lora-badge="1"]').all_inner_texts()
                self.assertEqual(badges, ["r34l1sm ON", "r34l1sm OFF (Talking Clip)"])

                # Click Open in Colab while Plane 1 lock is active -> persistent COLAB_GPU_BUSY banner + Check 4-Plane Lock button!
                page.click("#kcOpenColabTabBtn")
                page.wait_for_selector('#alertBanner[data-error-code="COLAB_GPU_BUSY"]', state="visible", timeout=10000)
                alert_txt = page.locator("#alertText").inner_text()
                self.assertIn("COLAB_GPU_BUSY", alert_txt)
                self.assertIn("plane1_gcs_active", alert_txt)
                self.assertIn("qwen_image_studio.ipynb", alert_txt)
                self.assertIn("Remediation:", alert_txt)
                check_lock_btn = page.locator("#alertActions button", has_text="Check 4-Plane Lock")
                check_lock_btn.wait_for(state="visible", timeout=5000)
                with page.expect_response(lambda r: "/api/colab/gpu-lock" in r.url) as lk_resp:
                    check_lock_btn.click()
                self.assertEqual(lk_resp.value.status, 200)
                # Clear Plane 1 lock & re-check -> confirms live 4-plane lock probe turns green!
                self.gcs_state.delete("image_studio/session/active.json")
                page.locator("#alertActions button", has_text="Check 4-Plane Lock").click()
                page.wait_for_function(
                    "() => document.getElementById('alertText').textContent.includes('All 4 Colab GPU exclusivity planes are clear')",
                    timeout=8000,
                )

                # Standalone Voice Studio tab remains 100% functional (and shows dev_homo without Send-to-Clip modal)
                page.click("#wsTabVoiceStudio")
                page.wait_for_selector("#voiceStudioView", state="visible", timeout=10000)
                page.wait_for_selector("#vocVoicesList .voc-voice-card", timeout=10000)
                self.assertIn("Dev Homo", page.locator("#vocVoicesList").inner_text())
                self.assertEqual(page.locator("#vocSendToClipModal").count(), 0)
            finally:
                context.close()
                browser.close()

        unexpected_console = [e for e in console_errors if "status of 409" not in e]
        self.assertEqual(unexpected_console, [], f"Browser console errors: {unexpected_console}")
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")


if __name__ == "__main__":
    unittest.main()
