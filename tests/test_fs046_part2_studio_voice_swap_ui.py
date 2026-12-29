"""
FS-046 Part 2 Verification Suite — Episode Studio Simplified Voice-Swap UI,
Opt-In Precision Override, Zero Regex Prompt Surgery, `Needs Re-Compile` State Machine
& Per-Episode `8-Step Turbo <-> 20-Step Base` Toggle.

Test Groups:
  1. Static V8 Syntax (`node --check`), DOM Declutter & Zero Regex Surgery Audit
  2. Node-vs-Python SSOT Mirror Parity (`fully_preserved` character default, appearance-neutral
     retention explanations, `resolveClipVoiceModeJS`, `analyzeClipVoiceSwapJS`,
     `resolveRoomAcousticsPresetJS`)
  3. Live Loopback HTTP API & Fake GCS Enforcement (`FilmsLocalServer`: `GET /api/channels/<cid>`,
     `POST /clips/compile`, `POST /reroll-clip`, `POST /dialogue/assemble`, `POST /episodes/publish`,
     `POST /colab/launch` [publish_first=True/False], `POST /channels/<cid>/batch/enqueue`,
     `POST /api/batch/enqueue` enforcing EC-05, EC-06, EC-07, EC-08, EC-11)
  4. Live Headless Playwright Chromium E2E against real local `FilmsLocalServer` + fake GCS
     with 0 browser console errors and 0 uncaught page errors
"""

from __future__ import annotations

import http.cookiejar
import http.server
import io
import json
import math
import os
import re
import socketserver
import struct
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None  # type: ignore[assignment]

from platodoom.channels import (
    DEFAULT_RENDER_PROFILE_ID,
    ROOM_ACOUSTICS_PRESET_SPECS,
    VALID_CLIP_VOICE_MODES,
    VALID_ROOM_ACOUSTICS_PRESETS,
    ChannelGCSStore,
    find_fabricated_anatomy_terms,
    resolve_clip_voice_mode,
    resolve_room_acoustics_preset,
)
from platodoom.films import FilmsLocalServer, _render_studio_html
from platodoom.gcs_storage import FilmsGCSStore
from platodoom.visual_styles import (
    DEFAULT_BASE_STEPS,
    REF_IMAGE_MAX_EDGE_PX,
    build_default_retention_explanation,
    resolve_effective_visual_retention,
    resolve_visual_style,
)

TINY_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _make_pcm_wav_bytes(duration_sec: float = 2.0, sample_rate: int = 48000, freq_hz: float = 220.0) -> bytes:
    """Generate a real RIFF PCM16 mono WAV file in memory (no external network)."""
    n_samples = max(1, int(round(duration_sec * sample_rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        amp = 12000.0
        two_pi_f = 2.0 * math.pi * freq_hz / float(sample_rate)
        for i in range(n_samples):
            val = int(amp * math.sin(two_pi_f * i))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _launch_playwright_chromium(pw: Any) -> Any:
    """Launch headless Chromium robustly on macOS/CI."""
    env_exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or ""
    launch_kwargs: Dict[str, Any] = {"headless": True}
    if env_exe and Path(env_exe).is_file():
        launch_kwargs["executable_path"] = env_exe
    try:
        return pw.chromium.launch(**launch_kwargs)
    except Exception:
        for cand in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ):
            if Path(cand).is_file():
                return pw.chromium.launch(headless=True, executable_path=cand)
        raise


class _FakeGCSState:
    """In-memory GCS JSON/XML API server backing real FilmsGCSStore over 127.0.0.1."""

    def __init__(self, bucket: str = "platodoom-fs046-p2-test") -> None:
        self.bucket = bucket
        self._lock = threading.Lock()
        self.objects: Dict[str, Dict[str, Any]] = {}
        self._gen_seq = 100

    def seed(
        self,
        name: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            self._gen_seq += 1
            rec = {
                "name": name,
                "bucket": self.bucket,
                "contentType": content_type,
                "size": str(len(data)),
                "generation": str(self._gen_seq),
                "metageneration": "1",
                "timeCreated": "2026-12-28T05:00:00Z",
                "updated": "2026-12-28T05:00:00Z",
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            self.objects[name] = rec
            return {k: v for k, v in rec.items() if k != "_bytes"}

    def seed_json(self, name: str, payload: Any, metadata: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        return self.seed(name, raw, content_type="application/json", metadata=metadata)

    def delete(self, name: str) -> bool:
        with self._lock:
            return self.objects.pop(name, None) is not None

    def get_json(self, name: str) -> Any:
        with self._lock:
            rec = self.objects.get(name)
            if not rec:
                return None
            return json.loads(rec["_bytes"].decode("utf-8"))

    def get_record(self, name: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self.objects.get(name)
            return dict(rec) if rec else None

    def list_objects(self, prefix: str = "") -> List[Dict[str, Any]]:
        with self._lock:
            return [
                {k: v for k, v in rec.items() if k != "_bytes"}
                for nm, rec in sorted(self.objects.items())
                if nm.startswith(prefix)
            ]


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _start_fake_gcs_server(state: _FakeGCSState) -> Tuple[_ThreadedHTTPServer, FilmsGCSStore]:
    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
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
                    new_meta.update(patch["metadata"])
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
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs046-token"},
    )
    gcs_store._get_token = lambda force_refresh=False: "fake-fs046-token"  # type: ignore[method-assign]
    return srv, gcs_store


def _seed_fs046_studio_fixture(state: _FakeGCSState) -> Dict[str, str]:
    """Seeds tuxedo cat (`tiniman_ortho.jpeg`), second character (`lady_vera.png`),
    two Voice Studio voices (`dev_homo` linked to tiniman, `vera_voice` linked to lady_vera),
    and synthesized takes on fake GCS."""
    state.seed("refs/people/tiniman_ortho.jpeg", TINY_PNG_BYTES, "image/jpeg")
    state.seed("refs/people/lady_vera.png", TINY_PNG_BYTES, "image/png")
    state.seed("refs/scenes/hallway_set.png", TINY_PNG_BYTES, "image/png")

    wav_dev = _make_pcm_wav_bytes(duration_sec=3.0, sample_rate=48000, freq_hz=210.0)
    wav_vera = _make_pcm_wav_bytes(duration_sec=2.6, sample_rate=48000, freq_hz=330.0)
    wav_take1 = _make_pcm_wav_bytes(duration_sec=2.4, sample_rate=48000, freq_hz=240.0)

    state.seed("refs/voices/dev_homo/master_ref.wav", wav_dev, "audio/wav")
    state.seed_json(
        "refs/voices/dev_homo/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "dev_homo",
            "display_name": "Dev Homo",
            "language": "English",
            "duration_sec": 3.0,
            "sample_rate": 48000,
            "ref_text": "We never back down in this alley.",
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
            "updated_at": "2026-12-28T05:00:00Z",
        },
    )

    state.seed("refs/voices/vera_voice/master_ref.wav", wav_vera, "audio/wav")
    state.seed_json(
        "refs/voices/vera_voice/voice_meta.json",
        {
            "schema_version": "1.0",
            "voice_id": "vera_voice",
            "display_name": "Lady Vera",
            "language": "English",
            "duration_sec": 2.6,
            "sample_rate": 48000,
            "ref_text": "Watch the flank on the left.",
            "default_character_ref": "refs/people/lady_vera.png",
            "master_ref_gcs_path": "refs/voices/vera_voice/master_ref.wav",
            "updated_at": "2026-12-28T05:00:00Z",
        },
    )

    take1_path = "voice_studio/jobs/job_fs046_dev_01/outputs/take_00.wav"
    state.seed(take1_path, wav_take1, "audio/wav")
    state.seed_json(
        "voice_studio/jobs/job_fs046_dev_01/job.json",
        {
            "schema_version": "1.0",
            "job_id": "job_fs046_dev_01",
            "job_type": "voice_synthesize",
            "status": "completed",
            "engine": "voxcpm2",
            "voice_id": "dev_homo",
            "voice_display_name": "Dev Homo",
            "default_character_ref": "refs/people/tiniman_ortho.jpeg",
            "text": "Yo check out this hallway!",
            "language": "English",
            "created_at": "2026-12-28T05:01:00Z",
            "updated_at": "2026-12-28T05:01:05Z",
            "outputs": [
                {
                    "take_id": "job_fs046_dev_01:take_00",
                    "index": 0,
                    "gcs_object_path": take1_path,
                    "duration_sec": 2.4,
                    "sample_rate": 48000,
                    "spoken_text": "Yo check out this hallway!",
                    "language": "English",
                }
            ],
        },
    )

    # Seed channels: knightcore (photorealistic) + red-blue-surrealism (stylized)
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
            "base_steps": 20,
            "sticky_render_profile": {
                "profile_id": "turbo_8step",
                "workflow_mode": "draft_turbo_8step",
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": 8,
            },
        },
    )
    state.seed_json(
        "channels/red-blue-surrealism/channel.json",
        {
            "schema_version": 2,
            "channel_id": "red-blue-surrealism",
            "channel_kind": "ref2va",
            "display_title": "red-blue-surrealism — Stylized Liminal Dreams",
            "dialogue_mode": "non_verbal_only",
            "music_mode": "external_bed_only",
            "episode_mode": "custom_clip_builder",
            "aspect_ratio": "9:16",
            "base_steps": 20,
            "default_visual_style": {
                "preset": "custom",
                "label": "Red-Blue Surrealism",
                "prompt": "Stylized red and blue surrealist animation with bold color-blocked lighting.",
                "is_stylized": True,
            },
            "sticky_render_profile": {
                "profile_id": "turbo_8step",
                "workflow_mode": "draft_turbo_8step",
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": 8,
            },
        },
    )
    state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})
    return {"take1_path": take1_path}


class _StudioClient:
    """Authenticated local Studio HTTP client with real cookie jar and CSRF header."""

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
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                return exc.code, json.loads(raw)
            except Exception:
                return exc.code, {"raw": raw}


# ===========================================================================
# Group 1 — Static V8 Syntax, DOM Declutter & Zero Regex Surgery Audit
# ===========================================================================
class TestGroup1StaticSyntaxAndZeroRegexSurgery(unittest.TestCase):
    def test_single_script_passes_v8_node_check_and_zero_regex_surgery(self) -> None:
        films_src = Path("platodoom/films.py").read_text(encoding="utf-8")
        self.assertNotIn("syncClipPromptToDialogueTrackJS", films_src)
        self.assertNotIn("sync-dialogue-prompt", films_src)

        html = _render_studio_html("tok-fs046-p2", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1, f"Expected strictly 1 <script> block, got {len(scripts)}")

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"V8 node --check failed:\n{proc.stderr}")
        finally:
            os.unlink(js_path)

        # Render profile defaults & FS-046 UI anchors
        self.assertIn('class="profile-card active" data-profile="turbo_8step"', html)
        self.assertIn('class="profile-card" data-profile="base_20step"', html)
        self.assertIn("8-Step Turbo (Default)", html)
        self.assertIn("20-Step Base (Max Detail)", html)
        self.assertIn('id="kcPrecisionOverrideTurboAdvisory"', html)
        self.assertIn('id="kcSwitchToBaseFromPrecisionBtn"', html)
        self.assertIn('id="ccMultiSpeakerVoiceSwapWarn"', html)
        self.assertIn('id="ccRoomAcousticsSelect"', html)
        self.assertIn('id="ccPrecisionOverrideCheck"', html)
        self.assertIn('id="kcApproveBlockBanner"', html)
        # Legacy Voices tab & cap pill default hidden
        self.assertIn('id="ccVoiceCapPill" class="cc-cap-pill" style="display:none;"', html)
        self.assertIn('data-cctab="voices" style="display:none;"', html)


# ===========================================================================
# Group 2 — Node-vs-Python SSOT Mirror Parity
# ===========================================================================
class TestGroup2NodeVsPythonSSOTParity(unittest.TestCase):
    def test_retention_neutrality_voice_mode_and_acoustics_parity(self) -> None:
        html = _render_studio_html("tok-parity", 8765)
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
                "const kcState = { castProvenanceOverrides: {}, voices: [] };",
                _extract_const("KC_VISUAL_STYLE_PRESETS"),
                _extract_const("VALID_VISUAL_RETENTION_MARKERS_JS"),
                _extract_const("VISUAL_RETENTION_SHORT_LABELS_JS"),
                _extract_const("VALID_CLIP_VOICE_MODES_JS"),
                _extract_const("VALID_ROOM_ACOUSTICS_PRESETS_JS"),
                _extract_const("ROOM_ACOUSTICS_PRESET_SPECS_JS"),
                _extract_const("HALLWAY_SCENE_ACOUSTICS_RE_JS"),
                _extract_const("OUTDOOR_SCENE_ACOUSTICS_RE_JS"),
                _extract_fn("cleanStyleWsJS"),
                _extract_fn("styleLabelMatchesVisualStyleJS"),
                _extract_fn("inferRefKindJS"),
                _extract_fn("normalizeVisualRetentionModeJS"),
                _extract_fn("resolveEffectiveClipProvenanceJS"),
                _extract_fn("resolveEffectiveVisualRetentionJS"),
                _extract_fn("buildDefaultRetentionExplanationJS"),
                _extract_fn("normalizeRoomAcousticsPresetJS"),
                _extract_fn("resolveRoomAcousticsPresetJS"),
                _extract_fn("resolveClipVoiceModeJS"),
                _extract_fn("analyzeClipVoiceSwapJS"),
                """
const stylizedVs = { preset: "custom", label: "Red-Blue Surrealism", prompt: "Stylized surreal animation", is_stylized: true };
const photoVs = { preset: "photorealistic", label: "Photorealistic", prompt: "", is_stylized: false };

const catAutoStylized = resolveEffectiveVisualRetentionJS(
  { id: "c1", name: "tiniman_ortho.jpeg", kind: "person", provenance: "raw_photo", retention_mode: "auto" },
  stylizedVs
);
const catManualPartial = resolveEffectiveVisualRetentionJS(
  { id: "c1", name: "tiniman_ortho.jpeg", kind: "person", provenance: "raw_photo", retention_mode: "partially_preserved" },
  stylizedVs
);
const setAutoStylized = resolveEffectiveVisualRetentionJS(
  { id: "s1", name: "hallway_set.png", kind: "set", provenance: "raw_photo", retention_mode: "auto" },
  stylizedVs
);
const setManualFullStylized = resolveEffectiveVisualRetentionJS(
  { id: "s1", name: "hallway_set.png", kind: "set", provenance: "raw_photo", retention_mode: "fully_preserved" },
  stylizedVs
);
const propAutoStylized = resolveEffectiveVisualRetentionJS(
  { id: "pr1", name: "green_tube.png", kind: "prop", provenance: "raw_photo", retention_mode: "auto" },
  stylizedVs
);
const propManualFullStylized = resolveEffectiveVisualRetentionJS(
  { id: "pr1", name: "green_tube.png", kind: "prop", provenance: "raw_photo", retention_mode: "fully_preserved" },
  stylizedVs
);

const neutralExplanations = [];
for (const mk of VALID_VISUAL_RETENTION_MARKERS_JS) {
  neutralExplanations.push(buildDefaultRetentionExplanationJS("person", mk, { effective_provenance: "raw_photo" }, false, "reference"));
  neutralExplanations.push(buildDefaultRetentionExplanationJS("person", mk, { effective_provenance: "raw_photo" }, true, "reference"));
  neutralExplanations.push(buildDefaultRetentionExplanationJS("person", mk, { effective_provenance: "stylized" }, true, "reference"));
}

const vmVoiceSwap = resolveClipVoiceModeJS({
  references: [{ kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: "dev_homo", speaking: true }],
  voice_references: [],
});
const vmPrecision = resolveClipVoiceModeJS({
  references: [{ kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: "dev_homo" }],
  dialogue_track: { mode: "voice_studio_locked", lines: [{ line_id: "line_01" }] },
});
const vmNative = resolveClipVoiceModeJS({
  references: [{ kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: null }],
  voice_references: [],
});
const vmLegacy = resolveClipVoiceModeJS({
  references: [{ kind: "person", object_path: "refs/people/tiniman_ortho.jpeg" }],
  voice_references: [{ id: "v1" }],
});

const vsSingle = analyzeClipVoiceSwapJS(
  [{ kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: "dev_homo", speaking: true }],
  "voice_swap"
);
const vsConflict = analyzeClipVoiceSwapJS(
  [
    { kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: "dev_homo", speaking: true },
    { kind: "person", object_path: "refs/people/lady_vera.png", voice_id: "vera_voice", speaking: true },
  ],
  "voice_swap"
);
const vsNonSpeakingSecond = analyzeClipVoiceSwapJS(
  [
    { kind: "person", object_path: "refs/people/tiniman_ortho.jpeg", voice_id: "dev_homo", speaking: true },
    { kind: "person", object_path: "refs/people/lady_vera.png", voice_id: "vera_voice", speaking: false },
  ],
  "voice_swap"
);

const acAutoDefault = resolveRoomAcousticsPresetJS("auto", "Two characters chat in a bedroom.");
const acAutoHallway = resolveRoomAcousticsPresetJS("auto", "Walking down a concrete hallway.");
const acAutoOutdoor = resolveRoomAcousticsPresetJS("auto", "Standing in a rainy street alley.");
const acDry = resolveRoomAcousticsPresetJS("dry", "Echoing cathedral");

console.log(JSON.stringify({
  catAutoStylized,
  catManualPartial,
  setAutoStylized,
  setManualFullStylized,
  propAutoStylized,
  propManualFullStylized,
  neutralExplanations,
  vmVoiceSwap,
  vmPrecision,
  vmNative,
  vmLegacy,
  vsSingle,
  vsConflict,
  vsNonSpeakingSecond,
  acAutoDefault,
  acAutoHallway,
  acAutoOutdoor,
  acDry,
}));
""",
            ]
        )

        res = json.loads(subprocess.check_output(["node", "-e", harness], text=True))

        # Retention parity vs Python Part 1 SSOT
        py_stylized = resolve_visual_style(episode_style={"preset": "custom", "prompt": "Stylized surreal animation"})
        py_cat_auto = resolve_effective_visual_retention(
            {"name": "tiniman_ortho.jpeg", "kind": "person", "provenance": "raw_photo", "retention_mode": "auto"},
            py_stylized,
        )
        self.assertEqual(res["catAutoStylized"]["locked_marker"], py_cat_auto["locked_marker"])
        self.assertEqual(res["catAutoStylized"]["locked_marker"], "fully_preserved")
        self.assertIsNone(res["catAutoStylized"]["advisory_code"])
        self.assertIsNone(py_cat_auto["high_conflict_advisory"])

        self.assertEqual(res["catManualPartial"]["locked_marker"], "partially_preserved")
        self.assertEqual(res["setAutoStylized"]["locked_marker"], "fully_preserved")
        self.assertIsNone(res["setManualFullStylized"]["advisory_code"])
        self.assertEqual(res["propAutoStylized"]["locked_marker"], "partially_preserved")
        self.assertEqual(res["propManualFullStylized"]["advisory_code"], "RAW_PHOTO_FULLY_PRESERVED_STYLIZED")

        # Appearance-neutral character explanations: zero fabricated anatomy terms
        for expl in res["neutralExplanations"]:
            self.assertEqual(
                find_fabricated_anatomy_terms(expl),
                [],
                f"Fabricated anatomy term found in JS retention explanation: {expl!r}",
            )

        # Voice-mode & EC-05 parity vs Python Part 1 SSOT
        self.assertEqual(res["vmVoiceSwap"], resolve_clip_voice_mode(visual_references=[{"kind": "person", "voice_id": "dev_homo"}]))
        self.assertEqual(res["vmPrecision"], "precision_override")
        self.assertEqual(res["vmNative"], "native")
        self.assertEqual(res["vmLegacy"], "legacy_timbre")
        self.assertFalse(res["vsSingle"]["conflict"])
        self.assertEqual(res["vsSingle"]["activeCount"], 1)
        self.assertTrue(res["vsConflict"]["conflict"])
        self.assertEqual(res["vsConflict"]["distinctVoiceIds"], ["dev_homo", "vera_voice"])
        self.assertFalse(res["vsNonSpeakingSecond"]["conflict"])

        # Room Acoustics parity vs Python Part 1 SSOT
        for js_ac, py_ac in (
            (res["acAutoDefault"], resolve_room_acoustics_preset("auto", scene_text="Two characters chat in a bedroom.")),
            (res["acAutoHallway"], resolve_room_acoustics_preset("auto", scene_text="Walking down a concrete hallway.")),
            (res["acAutoOutdoor"], resolve_room_acoustics_preset("auto", scene_text="Standing in a rainy street alley.")),
            (res["acDry"], resolve_room_acoustics_preset("dry", scene_text="Echoing cathedral")),
        ):
            self.assertEqual(js_ac["resolved_preset"], py_ac["resolved_preset"])
            self.assertEqual(js_ac["wet_mix"], py_ac["wet_mix"])
            self.assertEqual(js_ac["decay_sec"], py_ac["decay_sec"])


# ===========================================================================
# Group 3 — Live Loopback HTTP API & Fake GCS Enforcement
# ===========================================================================
class TestGroup3LoopbackHttpApiAndGcsEnforcement(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs046_p2_http_")
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs046-p2-test",
        }
        self.gcs_state = _FakeGCSState()
        self.seeded = _seed_fs046_studio_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)
        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            drive_sync_fn=lambda *_a, **_kw: {
                "file_id": "fake_drive_nb_fs046",
                "colab_url": "https://colab.research.google.com/drive/fake_drive_nb_fs046",
            },
        )
        self.server.start()
        self.client = _StudioClient(self.server)

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def _tiniman_ref(self, voice_id: Optional[str] = "dev_homo") -> Dict[str, Any]:
        return {
            "picture_slot": 1,
            "id": "refs/people/tiniman_ortho.jpeg",
            "drive_file_id": "refs/people/tiniman_ortho.jpeg",
            "name": "tiniman_ortho.jpeg",
            "drive_name": "tiniman_ortho.jpeg",
            "label": "tiniman",
            "kind": "person",
            "category": "people",
            "object_path": "refs/people/tiniman_ortho.jpeg",
            "gcs_uri": f"gs://{self.gcs_state.bucket}/refs/people/tiniman_ortho.jpeg",
            "retention_mode": "auto",
            "voice_id": voice_id,
            "speaking": bool(voice_id),
        }

    def test_01_channel_defaults_compile_voice_swap_and_ec05_conflict(self) -> None:
        st, ch = self.client.req("GET", "/api/channels/knightcore")
        self.assertEqual(st, 200, ch)
        self.assertEqual(ch["sticky_render_profile"]["profile_id"], DEFAULT_RENDER_PROFILE_ID)
        self.assertEqual(ch["preferences"]["base_steps"], DEFAULT_BASE_STEPS)
        self.assertEqual([p["id"] for p in ch["room_acoustics_presets"]], list(VALID_ROOM_ACOUSTICS_PRESETS))
        self.assertEqual(ch["valid_voice_modes"], list(VALID_CLIP_VOICE_MODES))

        # Compile Voice-Swap clip with hallway acoustics + 1536 cap
        st_c, comp = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "visual_references": [self._tiniman_ref("dev_homo")],
                "voice_references": [{"id": "stale_legacy_should_be_dropped"}],
                "voice_mode": "voice_swap",
                "voice_swap": {
                    "voice_id": "dev_homo",
                    "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
                    "character_ref": "refs/people/tiniman_ortho.jpeg",
                    "subject_slot": 1,
                },
                "room_acoustics_preset": "hallway",
                "ref_image_max_edge_px": REF_IMAGE_MAX_EDGE_PX,
                "situation": '<Subject 1> trots through a neon corridor and says, "Yo check out this hallway!"',
                "verbatim": True,
                "num_frames": 124,
                "render_profile": "turbo_8step",
            },
        )
        self.assertEqual(st_c, 200, comp)
        clip = comp["clip"]
        self.assertEqual(clip["voice_mode"], "voice_swap")
        self.assertEqual(clip["voice_references"], [])
        self.assertEqual(clip["room_acoustics_preset"], "hallway")
        self.assertEqual(clip["room_acoustics_resolved"]["resolved_preset"], "hallway")
        self.assertFalse(clip["needs_recompile"])
        self.assertEqual(len(clip["compiled_input_hash"]), 64)
        self.assertEqual(comp["ref_image_max_edge_px"], 1536)
        self.assertNotIn("<Audio", clip["prompt"])
        self.assertNotIn("r34l1sm", clip["prompt"].lower())
        self.assertEqual(find_fabricated_anatomy_terms(clip["prompt"], allowed_source_text=clip["situation"]), [])

        # EC-05: 2 distinct speaking swapped voices -> HTTP 400 MULTI_SPEAKER_VOICE_SWAP_CONFLICT
        vera_ref = {
            "picture_slot": 2,
            "id": "refs/people/lady_vera.png",
            "drive_file_id": "refs/people/lady_vera.png",
            "name": "lady_vera.png",
            "drive_name": "lady_vera.png",
            "label": "lady vera",
            "kind": "person",
            "category": "people",
            "object_path": "refs/people/lady_vera.png",
            "gcs_uri": f"gs://{self.gcs_state.bucket}/refs/people/lady_vera.png",
            "retention_mode": "auto",
            "voice_id": "vera_voice",
            "speaking": True,
        }
        st_ec05, err_ec05 = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "visual_references": [self._tiniman_ref("dev_homo"), vera_ref],
                "voice_mode": "voice_swap",
                "situation": "<Subject 1> and <Subject 2> argue in the hallway.",
                "verbatim": True,
                "num_frames": 124,
            },
        )
        self.assertEqual(st_ec05, 400, err_ec05)
        self.assertEqual(err_ec05.get("code"), "MULTI_SPEAKER_VOICE_SWAP_CONFLICT")

    def test_02_ec11_stale_blocking_ec06_missing_ref_reroll_and_profile_routing_all_routes(self) -> None:
        st_c, comp = self.client.req(
            "POST",
            "/api/channels/knightcore/clips/compile",
            {
                "visual_references": [self._tiniman_ref("dev_homo")],
                "voice_mode": "voice_swap",
                "room_acoustics_preset": "auto",
                "situation": '<Subject 1> steps forward in the concrete hallway and says, "Hold the line!"',
                "verbatim": True,
                "num_frames": 124,
                "render_profile": "base_20step",
            },
        )
        self.assertEqual(st_c, 200, comp)
        clean_clip = comp["clip"]

        def _make_ep(ep_id: str, clip_obj: Dict[str, Any], rp_id: str = "base_20step") -> Dict[str, Any]:
            return {
                "episode_id": ep_id,
                "channel_id": "knightcore",
                "episode_mode": "custom_clip_builder",
                "dialogue_mode": "dialogue_allowed",
                "music_mode": "external_bed_only",
                "watermark_enabled": False,
                "render_profile": {"profile_id": rp_id},
                "video_spec": {"aspect_ratio": "9:16", "width": 768, "height": 1344, "fps": 24},
                "assets": {"subjects": [self._tiniman_ref("dev_homo")], "items": [], "sets": [], "styles": [], "voices": [], "music": None},
                "clips": [json.loads(json.dumps(clip_obj))],
                "clip_count": 1,
            }

        # EC-11: Stale clip (edited situation -> hash drift + needs_recompile=True) blocked on ALL 4 output routes
        stale_clip = json.loads(json.dumps(clean_clip))
        stale_clip["situation"] = "Edited post-compile wording without re-compiling!"
        stale_clip["needs_recompile"] = True
        stale_clip["recompile_reason"] = "spoken_wording_edited"
        stale_ep = _make_ep("ep_stale_ec11", stale_clip)

        for route_path, payload in (
            ("/api/channels/knightcore/episodes/publish", {"episode": stale_ep}),
            ("/api/channels/knightcore/colab/launch", {"episode": stale_ep, "mode": "open_tab", "publish_first": True}),
            ("/api/channels/knightcore/batch/enqueue", {"episode": stale_ep, "render_profile": "base_20step"}),
            ("/api/batch/enqueue", {"channel_id": "knightcore", "episode": stale_ep, "render_profile": "base_20step"}),
        ):
            st_blk, body_blk = self.client.req("POST", route_path, payload)
            self.assertEqual(st_blk, 400, f"Expected 400 CLIP_NEEDS_RECOMPILE on {route_path}, got {st_blk}: {body_blk}")
            self.assertEqual(body_blk.get("code"), "CLIP_NEEDS_RECOMPILE", route_path)

        # Also verify publish_first=False Colab launch blocks stale GCS episode.json!
        self.gcs_state.seed_json("channels/knightcore/episodes/ep_stale_gcs_01/episode.json", stale_ep)
        st_pf, body_pf = self.client.req(
            "POST",
            "/api/channels/knightcore/colab/launch",
            {"mode": "open_tab", "publish_first": False, "episode_id": "ep_stale_gcs_01"},
        )
        self.assertEqual(st_pf, 400, body_pf)
        self.assertEqual(body_pf.get("code"), "CLIP_NEEDS_RECOMPILE")

        # /reroll-clip accepts dirty stale clip, regenerates clean prompt & clears needs_recompile
        st_rr, body_rr = self.client.req(
            "POST",
            "/api/channels/knightcore/reroll-clip",
            {
                "draft": stale_ep,
                "clip_index": 1,
                "voice_mode": "voice_swap",
                "room_acoustics_preset": "outdoor",
                "situation": '<Subject 1> yells, "Updated rooftop speech for clean re-compile!"',
                "level2_enabled": False,
                "render_profile": "base_20step",
            },
        )
        self.assertEqual(st_rr, 200, body_rr)
        refreshed = body_rr["draft"]["clips"][0]
        self.assertFalse(refreshed["needs_recompile"])
        self.assertEqual(refreshed["room_acoustics_preset"], "outdoor")
        self.assertEqual(refreshed["voice_mode"], "voice_swap")

        # Clean publish, Colab launch & batch enqueue EVEN when legacy realism_30step requested:
        # zero r34l1sm injected and talking clips route cleanly to base_20step!
        clean_ep = _make_ep("ep_clean_voice_swap_01", clean_clip, rp_id="base_20step")
        st_pub, body_pub = self.client.req("POST", "/api/channels/knightcore/episodes/publish", {"episode": clean_ep})
        self.assertEqual(st_pub, 200, body_pub)

        st_col, body_col = self.client.req(
            "POST",
            "/api/channels/knightcore/colab/launch",
            {"episode": clean_ep, "mode": "open_tab", "publish_first": True, "render_profile": "realism_30step"},
        )
        self.assertEqual(st_col, 200, body_col)
        stored_col = self.gcs_state.get_json("channels/knightcore/episodes/ep_clean_voice_swap_01/episode.json")
        self.assertEqual(stored_col["render_profile"]["profile_id"], "base_20step")
        self.assertFalse(stored_col["render_profile"]["use_realism_lora"])
        self.assertNotIn("r34l1sm", stored_col["clips"][0]["prompt"].lower())

        clean_ep_b = _make_ep("ep_clean_batch_02", clean_clip, rp_id="turbo_8step")
        st_b, body_b = self.client.req(
            "POST",
            "/api/channels/knightcore/batch/enqueue",
            {"episode": clean_ep_b, "render_profile": "realism_30step"},
        )
        self.assertEqual(st_b, 200, body_b)
        stored_b = self.gcs_state.get_json("channels/knightcore/episodes/ep_clean_batch_02/episode.json")
        self.assertEqual(stored_b["render_profile"]["profile_id"], "base_20step")
        self.assertNotIn("r34l1sm", stored_b["clips"][0]["prompt"].lower())

        # EC-06: Deleting master_ref.wav on GCS -> HTTP 400 MISSING_VOICE_STUDIO_REFERENCE on publish/enqueue
        self.gcs_state.delete("refs/voices/dev_homo/master_ref.wav")
        ep_missing_ref = _make_ep("ep_missing_voice_ref_ec06", clean_clip)
        st_ec06, body_ec06 = self.client.req(
            "POST",
            "/api/channels/knightcore/episodes/publish",
            {"episode": ep_missing_ref},
        )
        self.assertEqual(st_ec06, 400, body_ec06)
        self.assertEqual(body_ec06.get("code"), "MISSING_VOICE_STUDIO_REFERENCE")

    def test_03_dialogue_assemble_forwards_room_acoustics_and_800_sample_alignment(self) -> None:
        st_a, res_a = self.client.req(
            "POST",
            "/api/channels/knightcore/dialogue/assemble",
            {
                "episode_id": "ep_fs046_asm_01",
                "clip_index": 1,
                "visual_references": [self._tiniman_ref("dev_homo")],
                "lines": [
                    {
                        "line_id": "line_01",
                        "speaker_type": "character",
                        "character_ref": "refs/people/tiniman_ortho.jpeg",
                        "voice_id": "dev_homo",
                        "audio_gcs_path": self.seeded["take1_path"],
                        "spoken_text": "Yo check out this hallway!",
                        "language": "English",
                        "start_offset_sec": 0.25,
                        "duration_sec": 2.4,
                        "gain_db": 0.0,
                    }
                ],
                "target_frame_count": 124,
                "num_frames": 124,
                "room_acoustics_preset": "hallway",
                "scene_text": "Concrete hallway beat",
            },
        )
        self.assertEqual(st_a, 200, res_a)
        dt_out = res_a["dialogue_track"]
        guide_path = dt_out["assembled_guide_32k_gcs_path"]
        self.assertEqual(dt_out["assembled_guide_sample_count"] % 800, 0)
        self.assertEqual(dt_out["assembled_guide_sample_count"], 207 * 800)
        rec = self.gcs_state.get_record(guide_path)
        self.assertIsNotNone(rec)
        assert rec is not None
        self.assertEqual(rec["metadata"].get("room_acoustics_preset"), "hallway")
        self.assertEqual(rec["metadata"].get("audio_vae_crop_input"), "false")


# ===========================================================================
# Group 4 — Live Headless Playwright Chromium E2E
# ===========================================================================
@unittest.skipIf(sync_playwright is None, "playwright python package not installed")
class TestGroup4PlaywrightStudioVoiceSwapE2E(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory(prefix="fs046_p2_e2e_")
        self.env = {
            "PLATODOOM_HOME": self.tmp_dir.name,
            "HOME": self.tmp_dir.name,
            "PLATODOOM_GCS_BUCKET": "platodoom-fs046-p2-test",
        }
        self.gcs_state = _FakeGCSState()
        self.seeded = _seed_fs046_studio_fixture(self.gcs_state)
        self.gcs_srv, self.gcs_store = _start_fake_gcs_server(self.gcs_state)
        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            drive_sync_fn=lambda *_a, **_kw: {
                "file_id": "fake_drive_nb_e2e",
                "colab_url": "https://colab.research.google.com/drive/fake_drive_nb_e2e",
            },
        )
        self.server.start()
        self.console_errors: List[str] = []
        self.page_errors: List[str] = []

    def tearDown(self) -> None:
        self.server.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_dir.cleanup()

    def test_end_to_end_decluttered_voice_swap_ec05_precision_ec08_ec11_and_profile_persistence(self) -> None:
        assert sync_playwright is not None
        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            context = browser.new_context(viewport={"width": 1360, "height": 940})
            page = context.new_page()
            page.on("console", lambda m: self.console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: self.page_errors.append(str(e)))
            try:
                page.goto(
                    self.server.build_launch_url(workspace="channels", channel_id="red-blue-surrealism"),
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=10000)
                page.wait_for_selector("#kcCustomClipComposer", state="visible", timeout=10000)
                page.wait_for_selector("#ccRefPickerGrid .cc-ref-chip", timeout=10000)

                # 1. Default profile is 8-Step Turbo (Default)
                self.assertTrue(
                    page.locator('#kcProfileGrid .profile-card[data-profile="turbo_8step"]').evaluate(
                        "el => el.classList.contains('active')"
                    )
                )

                # 2. Attach tiniman_ortho.jpeg (tuxedo cat with linked dev_homo voice) on stylized channel
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="tiniman_ortho.jpeg").click()
                chip_voice_sels = page.locator("#ccSelectedSlotsStrip select.kc-char-voice-select")
                self.assertEqual(chip_voice_sels.count(), 1)
                self.assertEqual(chip_voice_sels.first.input_value(), "dev_homo")

                # EC-01 & EC-02: Auto retention defaults to fully_preserved (Auto · Full) with 0 false advisory; manual override works
                ret_sel = page.locator("#ccSelectedSlotsStrip select.ret-mode-select").first
                self.assertIn("Auto · Full", ret_sel.locator('option[value="auto"]').inner_text())
                self.assertFalse(page.locator("#ccRetentionAdvisoryStrip").is_visible())
                ret_sel.select_option("partially_preserved")
                self.assertEqual(ret_sel.input_value(), "partially_preserved")
                ret_sel.select_option("auto")

                # Decluttered composer: legacy <Audio> tab, cap pill, and disclosure MUST be hidden while Voice Swap is active
                self.assertFalse(page.locator('#ccRefPickerTabs button[data-cctab="voices"]').is_visible())
                self.assertFalse(page.locator("#ccVoiceCapPill").is_visible())
                self.assertFalse(page.locator("#ccLegacyTimbreDisclosure").is_visible())
                self.assertFalse(page.locator("#ccPrecisionOverridePanel").is_visible())
                self.assertIn("Voice Swap", page.locator("#ccVoiceModeBadge").inner_text())

                # Room Acoustics selector visible in Voice Swap mode; switch to hallway
                ac_sel = page.locator("#ccRoomAcousticsSelect")
                ac_sel.wait_for(state="visible", timeout=5000)
                self.assertEqual(ac_sel.input_value(), "auto")
                ac_sel.select_option("hallway")

                # 3. EC-05: Attach second character (lady_vera.png with linked vera_voice) -> immediate warning + disabled compile
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="lady_vera.png").click()
                page.fill("#ccSituationInput", '<Subject 1> says, "Yo check out this hallway!"')
                ec05_warn = page.locator('[data-multi-speaker-voice-swap-warn="composer"]')
                ec05_warn.wait_for(state="visible", timeout=5000)
                self.assertIn("1 shot = 1 beat", ec05_warn.inner_text())
                self.assertTrue(page.locator("#ccCompileAddBtn").is_disabled())

                # Clicking 1-click Switch to Precision Override switches cleanly + shows EC-08 20-Step Base advisory on Turbo!
                page.click("#ccSwitchToPrecisionBtn")
                page.locator("#ccPrecisionOverridePanel").wait_for(state="visible", timeout=5000)
                self.assertFalse(ec05_warn.is_visible())
                page.locator("#kcPrecisionOverrideTurboAdvisory").wait_for(state="visible", timeout=5000)

                # Turn Precision Override back OFF and remove lady_vera.png -> back to single-speaker Voice Swap
                page.uncheck("#ccPrecisionOverrideCheck")
                self.assertFalse(page.locator("#ccPrecisionOverridePanel").is_visible())
                page.locator("#ccRefPickerGrid .cc-ref-chip", has_text="lady_vera.png").click()
                self.assertFalse(ec05_warn.is_visible())
                self.assertFalse(page.locator("#ccCompileAddBtn").is_disabled())

                # 4. Compile Clip #1 (Verbatim) -> Decluttered Default Voice Swap Clip Card
                page.check("#ccVerbatimCheck")
                page.click("#ccCompileAddBtn")
                page.wait_for_selector("#kcClipList .clip-card", timeout=10000)

                card = page.locator("#kcClipList .clip-card").first
                self.assertEqual(card.locator("select.kc-char-voice-select").count(), 1)
                self.assertEqual(card.locator("select.kc-char-voice-select").first.input_value(), "dev_homo")
                self.assertIn("Voice Swap · Auto Timing", card.locator('[data-clip-voice-bar="1"]').inner_text())
                # Heavy Dialogue Track, Legacy Timbre, and deleted Sync Prompt button MUST be completely absent!
                self.assertEqual(card.locator('details[data-clip-dialogue-editor="1"]').count(), 0)
                self.assertEqual(card.locator('details[data-legacy-timbre-disclosure="1"]').count(), 0)
                self.assertEqual(card.locator('button[data-action="sync-dialogue-prompt"]').count(), 0)
                self.assertFalse(card.locator('[data-needs-recompile-badge="1"]').is_visible())

                # Room Acoustics change on compiled clip MUST NOT falsely mark Needs Re-Compile!
                card_ac = card.locator('select[data-clip-room-acoustics="1"]')
                self.assertEqual(card_ac.input_value(), "hallway")
                card_ac.select_option("outdoor")
                self.assertFalse(card.locator('[data-needs-recompile-badge="1"]').is_visible())
                self.assertFalse(page.locator("#kcPublishBtn").is_disabled())

                # Verify neutral compiled prompt (zero anatomy fabrication, zero <Audio, zero r34l1sm)
                compiled_prompt_v1 = card.locator("textarea.clip-prompt").input_value()
                self.assertNotIn("<Audio", compiled_prompt_v1)
                self.assertNotIn("r34l1sm", compiled_prompt_v1.lower())
                self.assertEqual(
                    find_fabricated_anatomy_terms(compiled_prompt_v1, allowed_source_text='Yo check out this hallway!'),
                    [],
                )

                # 5. Opt-In Precision Override + EC-08 20-Step Base Advisory + 1-Click Switch
                card.locator('input[data-action="toggle-precision-override"]').check()
                card.locator('details[data-clip-dialogue-editor="1"]').wait_for(state="visible", timeout=5000)
                self.assertEqual(card.locator('button[data-action="sync-dialogue-prompt"]').count(), 0)
                adv_el = page.locator("#kcPrecisionOverrideTurboAdvisory")
                adv_el.wait_for(state="visible", timeout=5000)
                self.assertIn("20-Step Base", adv_el.inner_text())

                # 1-click switch to 20-Step Base (Max Detail)
                page.click("#kcSwitchToBaseFromPrecisionBtn")
                page.wait_for_function(
                    "() => document.querySelector('#kcProfileGrid .profile-card[data-profile=\"base_20step\"]').classList.contains('active')",
                    timeout=5000,
                )
                self.assertFalse(adv_el.is_visible())

                # Toggle Precision Override back OFF -> back to Voice Swap, Dialogue Track hidden again
                card.locator('input[data-action="toggle-precision-override"]').uncheck()
                self.assertEqual(card.locator('details[data-clip-dialogue-editor="1"]').count(), 0)

                # 6. EC-11: Zero Regex Surgery & Needs Re-Compile -> Re-Compile Clip
                prompt_before_edit = card.locator("textarea.clip-prompt").input_value()
                sit_inp = card.locator('textarea[data-clip-situation-input="1"]')
                sit_inp.fill('<Subject 1> grins at the camera and says, "Brand new outdoor line!"')
                # Prompt MUST stay 100% verbatim untouched (ZERO regex patching!)
                self.assertEqual(card.locator("textarea.clip-prompt").input_value(), prompt_before_edit)
                # Needs Re-Compile badge & Re-Compile Clip button visible; ALL publish/render/batch buttons disabled!
                card.locator('[data-needs-recompile-badge="1"]').wait_for(state="visible", timeout=5000)
                recompile_btn = card.locator('button[data-action="recompile-clip"]')
                recompile_btn.wait_for(state="visible", timeout=5000)
                page.locator("#kcApproveBlockBanner").wait_for(state="visible", timeout=5000)
                self.assertTrue(page.locator("#kcPublishBtn").is_disabled())
                self.assertTrue(page.locator("#kcPublishQueueBtn").is_disabled())
                self.assertTrue(page.locator("#kcOpenColabTabBtn").is_disabled())
                self.assertTrue(page.locator("#kcAutorunColabBtn").is_disabled())

                # Click Re-Compile Clip -> clean full regeneration, clears Needs Re-Compile, re-enables Publish & Batch!
                recompile_btn.click()
                page.wait_for_function(
                    "() => { const b = document.querySelector('[data-needs-recompile-badge=\"1\"]'); return !b || b.style.display === 'none'; }",
                    timeout=10000,
                )
                recompiled_prompt = page.locator("#kcClipList .clip-card textarea.clip-prompt").first.input_value()
                self.assertIn("Brand new outdoor line!", recompiled_prompt)
                self.assertNotIn("<Audio", recompiled_prompt)
                self.assertFalse(page.locator("#kcPublishBtn").is_disabled())
                self.assertFalse(page.locator("#kcPublishQueueBtn").is_disabled())

                # 7. Publish & Add to Batch Queue -> verify 20-Step Base + Voice Swap + outdoor acoustics persisted on GCS
                page.click("#kcPublishQueueBtn")
                page.wait_for_function(
                    "() => document.getElementById('alertText') && document.getElementById('alertText').textContent.includes('Queued #1 in Batch Backlog')",
                    timeout=15000,
                )
                ep_keys = [
                    k for k in self.gcs_state.objects.keys()
                    if k.startswith("channels/red-blue-surrealism/episodes/") and k.endswith("/episode.json")
                ]
                self.assertGreaterEqual(len(ep_keys), 1)
                pub_ep = self.gcs_state.get_json(ep_keys[-1])
                self.assertEqual(pub_ep["render_profile"]["profile_id"], "base_20step")
                self.assertEqual(pub_ep["ref_image_max_edge_px"], 1536)
                self.assertEqual(pub_ep["clips"][0]["voice_mode"], "voice_swap")
                self.assertEqual(pub_ep["clips"][0]["room_acoustics_preset"], "outdoor")
                self.assertFalse(pub_ep["clips"][0]["needs_recompile"])

                # 8. Per-episode 8-Step Turbo <-> 20-Step Base persistence across reload
                page.reload(wait_until="domcontentloaded", timeout=15000)
                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=10000)
                page.wait_for_function(
                    "() => document.querySelector('#kcProfileGrid .profile-card[data-profile=\"base_20step\"]').classList.contains('active')",
                    timeout=8000,
                )
                page.click('#kcProfileGrid .profile-card[data-profile="turbo_8step"]')
                page.wait_for_timeout(400)
                page.reload(wait_until="domcontentloaded", timeout=15000)
                page.wait_for_selector("#knightcoreChannelView", state="visible", timeout=10000)
                page.wait_for_function(
                    "() => document.querySelector('#kcProfileGrid .profile-card[data-profile=\"turbo_8step\"]').classList.contains('active')",
                    timeout=8000,
                )
            finally:
                context.close()
                browser.close()

        self.assertEqual(self.console_errors, [], f"Browser console errors: {self.console_errors}")
        self.assertEqual(self.page_errors, [], f"Uncaught page errors: {self.page_errors}")


if __name__ == "__main__":
    unittest.main()
