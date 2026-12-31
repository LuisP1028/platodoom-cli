"""
FS-050 Part 7 of 7 — Comprehensive Verification Suite:
  1. `platodoom/gemini_compiler.py` Gemini Thinking Fixes (`part.thought == True` exclusion,
     omitting low `temperature` on thinking, `COMPLETION_TRUNCATED_LENGTH`), Universal LLM
     Provider Wiring (`hf_router` / `HF_TOKEN` / `gemini`), and Zero Arbitrary Compile Timeouts.
  2. Single-Owner Async `HTTP 202 Accepted` Website Compilation (`POST /api/web/submit/scene`,
     `/api/submissions/scene`, `/api/web/submit/swap` <= 2.0 s p95, fake-slow provider survival
     with `timeout_sec=None`, background `PENDING_COMPILE -> QUEUED` + `trigger_ondemand_orchestrator`).
  3. Fatal Provider/Server Error Handling: `FAILED` transition, multi-provider secret redaction
     (`[REDACTED]`), and crash-safe at-most-once SQLite visitor quota refunds (anonymous & user).
  4. Simulated Server Crash/Restart -> Startup Orphan Reconciliation, Per-Job Non-Blocking
     `fcntl.flock` (zero double-compiling), Zero Visitor IP in Public GCS, Shutdown Deferral, and
     Zero `sweep_pending_compile_jobs` in `platodoom/batch_orchestrator.py`.
  5. 100% Pure Native MiniMax-H3 Audio (`HTTP 400 RETIRED_VOICE_MODE`), `GET /api/web/library`
     `voices == []` (zero `refs/voices/` list calls), EC-14 `voice_id`/`default_character_ref`
     visual tolerance, and EC-17 per-clip `realism_lora_active` (ON silent, OFF talking, 0 `r34l1sm`).
  6. `node --check` + Real Headless Playwright Chromium Verification of `web/index.html` + `web/js/`
     (zero `VOICES` tab / `.is-voice-locked`, zero `voice_refs` in outbound POST body, working
     `HTTP 202` `PENDING_COMPILE -> QUEUED -> COMPLETED` polling UI, and `0` console/page errors).

Strictly self-contained (zero `from tests.*` imports) so it executes cleanly under
`/opt/anaconda3/bin/python -m pytest`.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import unittest
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import platodoom.batch_orchestrator as batch_orch_mod
from platodoom.batch_queue import claim_next_fifo_job, complete_batch_job, enqueue_website_submission_job
from platodoom.channels import ChannelGCSStore
from platodoom.films import FilmsError
import platodoom.gemini_compiler as gc_mod
from platodoom.gcs_storage import (
    CATALOG_OBJECT_PATH,
    FilmsGCSStore,
    build_social_episode_prefix,
    generate_social_episode_id,
    write_social_metadata_json,
)
from platodoom.llm_providers import LLMProviderError, clear_capability_cache
from platodoom.person_ortho import FatalGeminiAuthOrBillingError
from platodoom.web_api import WebApiHTTPServer, WebApiService, resolve_web_api_config

TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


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


def _http_req(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Mapping[str, str]] = None,
    body: Optional[bytes] = None,
    timeout: float = 15.0,
) -> Tuple[int, Dict[str, str], bytes]:
    req_hdrs = {"X-Platodoom-Request": "1"}
    if headers:
        req_hdrs.update(dict(headers))
    req = urllib.request.Request(url, data=body, headers=req_hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), hdrs, resp.read()
    except urllib.error.HTTPError as err:
        hdrs = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
        data = err.read() if hasattr(err, "read") else b""
        try:
            err.close()
        except Exception:
            pass
        return int(err.code), hdrs, data


def _strip_all_llm_env(base_env: Mapping[str, str]) -> Dict[str, str]:
    cleaned = dict(base_env)
    for k in (
        "PLATODOOM_GEMINI_API_KEY",
        "GEMINI_API_KEY",
        "HF_TOKEN",
        "PLATODOOM_HF_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
        "ANTHROPIC_API_KEY",
        "PLATODOOM_ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "PLATODOOM_OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "PLATODOOM_OPENROUTER_API_KEY",
        "XAI_API_KEY",
        "PLATODOOM_XAI_API_KEY",
        "PLATODOOM_WEB_COMPILER_BACKEND",
        "PLATODOOM_WEB_COMPILER_PRESET",
        "PLATODOOM_WEB_COMPILER_BASE_URL",
        "PLATODOOM_WEB_COMPILER_MODEL",
        "PLATODOOM_WEB_COMPILER_THINKING",
    ):
        cleaned.pop(k, None)
    return cleaned


class _LinearizableGCSState:
    """In-memory thread-safe linearizable GCS HTTP server backend with prefix list tracking."""

    def __init__(self, bucket: str) -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.gen_seq: int = 100
        self.list_prefixes: List[str] = []

    def next_gen(self) -> int:
        self.gen_seq += 1
        return self.gen_seq


def _make_gcs_handler(state: _LinearizableGCSState, base_url_fn: Callable[[], str]) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_bytes(
            self,
            status: int,
            data: bytes,
            *,
            content_type: str = "application/json",
            extra_headers: Optional[Dict[str, str]] = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _send_json(self, status: int, obj: Any) -> None:
            self._send_bytes(status, json.dumps(obj).encode("utf-8"))

        def _meta_view(self, name: str, entry: Mapping[str, Any]) -> Dict[str, Any]:
            return {
                "kind": "storage#object",
                "id": f"{state.bucket}/{name}/{entry['generation']}",
                "bucket": state.bucket,
                "name": name,
                "generation": str(entry["generation"]),
                "contentType": entry["content_type"],
                "size": str(len(entry["data"])),
                "updated": entry["updated"],
                "metadata": dict(entry.get("metadata") or {}),
            }

        def do_OPTIONS(self) -> None:
            self._send_bytes(204, b"", extra_headers={"Access-Control-Allow-Methods": "GET, HEAD, OPTIONS"})

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            # Public bucket static streaming path: /<bucket>/<object_path>
            pub_prefix = f"/{state.bucket}/"
            if path.startswith(pub_prefix):
                obj_name = urllib.parse.unquote(path[len(pub_prefix) :])
                with state.lock:
                    entry = state.objects.get(obj_name)
                if entry is None:
                    self._send_json(404, {"error": {"code": 404, "message": f"Not found: {obj_name}"}})
                    return
                self._send_bytes(200, entry["data"], content_type=entry["content_type"])
                return

            list_path = f"/storage/v1/b/{state.bucket}/o"
            if path == list_path:
                prefix = (qs.get("prefix") or [""])[0]
                with state.lock:
                    state.list_prefixes.append(prefix)
                    items = [
                        self._meta_view(name, entry)
                        for name, entry in sorted(state.objects.items())
                        if name.startswith(prefix)
                    ]
                self._send_json(200, {"kind": "storage#objects", "items": items})
                return

            obj_prefix = f"/storage/v1/b/{state.bucket}/o/"
            if path.startswith(obj_prefix):
                obj_name = urllib.parse.unquote(path[len(obj_prefix) :])
                with state.lock:
                    entry = state.objects.get(obj_name)
                if entry is None:
                    self._send_json(404, {"error": {"code": 404, "message": f"Not found: {obj_name}"}})
                    return
                if (qs.get("alt") or [""])[0] == "media":
                    self._send_bytes(
                        200,
                        entry["data"],
                        content_type=entry["content_type"],
                        extra_headers={"x-goog-generation": str(entry["generation"])},
                    )
                    return
                self._send_json(200, self._meta_view(obj_name, entry))
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET path {path}"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)
            n = int(self.headers.get("Content-Length") or "0")
            body = self.rfile.read(n) if n > 0 else b""

            if path == f"/upload/storage/v1/b/{state.bucket}/o":
                upload_type = (qs.get("uploadType") or ["media"])[0]
                if_gen = (qs.get("ifGenerationMatch") or [None])[0]
                ctype = self.headers.get("Content-Type") or "application/octet-stream"
                obj_name = (qs.get("name") or [""])[0]
                custom_meta: Dict[str, str] = {}
                payload_bytes = body
                payload_ctype = ctype

                if upload_type == "multipart" and "boundary=" in ctype:
                    boundary = ctype.split("boundary=", 1)[1].strip().strip('"').encode("ascii")
                    parts = body.split(b"--" + boundary)
                    parsed_parts: List[Tuple[Dict[str, str], bytes]] = []
                    for p in parts:
                        p = p.strip(b"\r\n")
                        if not p or p == b"--":
                            continue
                        sep = p.find(b"\r\n\r\n")
                        if sep < 0:
                            continue
                        hdr_blob = p[:sep].decode("utf-8", errors="replace")
                        p_body = p[sep + 4 :]
                        p_hdrs: Dict[str, str] = {}
                        for line in hdr_blob.split("\r\n"):
                            if ":" in line:
                                hk, hv = line.split(":", 1)
                                p_hdrs[hk.strip().lower()] = hv.strip()
                        parsed_parts.append((p_hdrs, p_body))
                    if len(parsed_parts) >= 2:
                        meta_doc = json.loads(parsed_parts[0][1].decode("utf-8"))
                        obj_name = str(meta_doc.get("name") or obj_name)
                        payload_ctype = str(meta_doc.get("contentType") or parsed_parts[1][0].get("content-type") or "application/octet-stream")
                        custom_meta = {str(k): str(v) for k, v in (meta_doc.get("metadata") or {}).items()}
                        payload_bytes = parsed_parts[1][1]

                with state.lock:
                    existing = state.objects.get(obj_name)
                    if if_gen is not None:
                        cur_gen = int(existing["generation"]) if existing else 0
                        if cur_gen != int(if_gen):
                            self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
                            return
                    gen = state.next_gen()
                    entry = {
                        "data": payload_bytes,
                        "content_type": payload_ctype,
                        "generation": gen,
                        "metadata": custom_meta,
                        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    }
                    state.objects[obj_name] = entry
                    view = self._meta_view(obj_name, entry)
                self._send_json(200, view)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST path {path}"}})

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            obj_prefix = f"/storage/v1/b/{state.bucket}/o/"
            if parsed.path.startswith(obj_prefix):
                obj_name = urllib.parse.unquote(parsed.path[len(obj_prefix) :])
                with state.lock:
                    existed = state.objects.pop(obj_name, None) is not None
                self._send_bytes(204 if existed else 404, b"")
                return
            self._send_json(404, {"error": {"code": 404, "message": "Not found"}})

    return _Handler


def _make_static_web_server(web_dir: Path) -> Tuple[ThreadingHTTPServer, str]:
    class _QuietStaticHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(web_dir), **kwargs)

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _QuietStaticHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


class TestFS050Part7WebAsyncCompileGeminiAndNativeAudio(unittest.TestCase):
    def setUp(self) -> None:
        clear_capability_cache()

    def _make_isolated_gcs_env(self) -> Tuple[Path, _LinearizableGCSState, str, FilmsGCSStore, ChannelGCSStore, Dict[str, str]]:
        tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs050_p7_"))
        self.addCleanup(lambda: shutil.rmtree(str(tmp_root), ignore_errors=True))
        bucket = "platodoom-fs050-p7"
        state = _LinearizableGCSState(bucket)
        httpd_ref: List[Any] = [None]
        httpd = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            _make_gcs_handler(state, lambda: f"http://127.0.0.1:{httpd_ref[0].server_address[1]}"),
        )
        httpd_ref[0] = httpd
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        gcs_base = f"http://127.0.0.1:{httpd.server_address[1]}"
        json_base = f"{gcs_base}/storage/v1"
        upload_base = f"{gcs_base}/upload/storage/v1"

        env = _strip_all_llm_env(os.environ)
        env.update(
            {
                "PLATODOOM_CONFIG_DIR": str(tmp_root / "home"),
                "PLATODOOM_HOME": str(tmp_root / "home"),
                "PLATODOOM_GCS_BUCKET": bucket,
                "PLATODOOM_GCS_ACCESS_TOKEN": "ya29.fake-fs050-p7-token",
                "PLATODOOM_GCS_API_BASE": json_base,
                "PLATODOOM_GCS_UPLOAD_API_BASE": upload_base,
                "PLATODOOM_GCS_PUBLIC_HOST": gcs_base,
                "PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR": "1",
            }
        )
        gcs = FilmsGCSStore(
            bucket=bucket,
            project_id="986841091516",
            api_base=json_base,
            upload_api_base=upload_base,
            env=env,
            http_opener=urllib.request.urlopen,
        )
        ch_store = ChannelGCSStore(gcs_store=gcs, env=env)
        # Seed baseline refs & empty feed catalog
        gcs.put_bytes("refs/people/knight_hero.png", TINY_PNG_BYTES, content_type="image/png")
        gcs.put_bytes("refs/videos/stage_4s.mp4", b"\x00\x00\x00\x18ftypmp42", content_type="video/mp4")
        gcs.put_bytes("refs/voices/legacy_voice.wav", b"RIFF\x24\x00\x00\x00WAVEfmt ", content_type="audio/wav")
        gcs.put_json(CATALOG_OBJECT_PATH, {"schema_version": 2, "entries": []})
        return tmp_root, state, gcs_base, gcs, ch_store, env

    @staticmethod
    def _fake_scene_or_swap_response(**kwargs: Any) -> Dict[str, Any]:
        schema = kwargs.get("response_schema") or {}
        props = schema.get("properties") or {}
        usr_p = str(kwargs.get("user_prompt") or "")
        if "lead_line" in props:
            return {
                "lead_line": "Replace the targeted performer in <Video 1> with the character in <Picture 1>.",
                "subject_1_def": "<Subject 1> is the replacement character from <Picture 1>.",
                "subject_2_def": "<Subject 2> is the surrounding stage in <Video 1>.",
                "video_1_def": "<Video 1> is the source performance clip.",
                "summary": "Replace the performer in <Video 1> with <Subject 1>.",
                "detailed_description": "Preserve original lighting, motion, and framing while swapping in <Subject 1>.",
                "overall_soundscape": "Preserve ambient sound from <Video 1>.",
                "non_diegetic_music": "None.",
            }
        talking = (
            "NATIVE MINIMAX-H3 SPEECH ENABLED" in usr_p.upper()
            or "DIALOGUE_ALLOWED" in usr_p.upper()
            or "DIALOGUE ALLOWED" in usr_p.upper()
        )
        if talking:
            return {
                "subject_definitions": ["<Subject 1> is the knight from <Picture 1>."],
                "summary": "<Subject 1> delivers a clear spoken vow in the courtyard.",
                "detailed_description": (
                    "[0-4s] Medium shot of <Subject 1> (S1), who speaks in a steady deep voice: "
                    "<d>[English] Hold the gate until sunrise.</d>"
                ),
                "overall_soundscape": "Crisp courtyard ambience and stone echoes.",
                "non_diegetic_music": "None.",
            }
        return {
            "subject_definitions": ["<Subject 1> is the knight from <Picture 1>."],
            "summary": "<Subject 1> walks calmly beneath sunlit marble arches.",
            "detailed_description": "[0-4s] Steady tracking shot of <Subject 1> striding across wet marble flagstones.",
            "overall_soundscape": "Footsteps on stone and light breeze.",
            "non_diegetic_music": "None.",
        }

    # -----------------------------------------------------------------------
    # T1: gemini_compiler.py Thinking Fixes, Universal Provider Wiring & Zero Timeouts
    # -----------------------------------------------------------------------
    def test_01_gemini_thinking_fixes_universal_providers_and_zero_timeouts(self) -> None:
        # 1a. Legacy compile timeout constants/keys are completely gone
        self.assertFalse(hasattr(gc_mod, "HARD_COMPILE_TIMEOUT_SEC"))
        cfg = resolve_web_api_config(env=_strip_all_llm_env(os.environ))
        self.assertNotIn("compile_timeout_sec", cfg)
        self.assertFalse(hasattr(batch_orch_mod, "sweep_pending_compile_jobs"))

        # 1b. _extract_text_from_genai_response excludes part.thought == True on REST dict AND SDK objects
        rest_payload = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "INTERNAL THOUGHT: {broken json", "thought": True},
                            {"text": '{"clip": {"summary": "Visible output"}}', "thought": False},
                        ]
                    },
                    "finishReason": "STOP",
                }
            ]
        }
        extracted_rest = gc_mod._extract_text_from_genai_response(rest_payload)
        self.assertEqual(json.loads(extracted_rest), {"clip": {"summary": "Visible output"}})
        self.assertNotIn("INTERNAL THOUGHT", extracted_rest)

        # SDK object whose `.text` property is contaminated by thought prose MUST read `candidates` first!
        sdk_resp = types.SimpleNamespace(
            text='INTERNAL SDK THOUGHT {"bad": true} {"clip": {"summary": "Clean SDK JSON"}}',
            candidates=[
                types.SimpleNamespace(
                    content=types.SimpleNamespace(
                        parts=[
                            types.SimpleNamespace(text='INTERNAL SDK THOUGHT {"bad": true}', thought=True),
                            types.SimpleNamespace(text='{"clip": {"summary": "Clean SDK JSON"}}', thought=False),
                        ]
                    ),
                    finish_reason="STOP",
                )
            ],
        )
        extracted_sdk = gc_mod._extract_text_from_genai_response(sdk_resp)
        self.assertEqual(json.loads(extracted_sdk), {"clip": {"summary": "Clean SDK JSON"}})
        self.assertNotIn("INTERNAL SDK THOUGHT", extracted_sdk)

        # Fallback <think>...</think> stripping
        self.assertEqual(
            gc_mod._extract_text_from_genai_response('<think>reasoning chain</think>{"ok": true}'),
            '{"ok": true}',
        )

        # MAX_TOKENS with empty visible output fails fast with COMPLETION_TRUNCATED_LENGTH
        truncated_resp = {
            "candidates": [
                {
                    "content": {"parts": [{"text": "only thoughts consumed all tokens", "thought": True}]},
                    "finishReason": "MAX_TOKENS",
                }
            ]
        }
        with self.assertRaises(LLMProviderError) as ctx_trunc:
            gc_mod._extract_text_from_genai_response(truncated_resp)
        self.assertEqual(ctx_trunc.exception.code, "COMPLETION_TRUNCATED_LENGTH")

        # 1c. Production Gemini routing via llm_providers: omits temperature=0.4 on thinking,
        # sends thinkingBudget (2.5) vs thinkingLevel (3+), passes timeout_sec=None on POST!
        seen_posts: List[Tuple[str, Dict[str, Any], Any]] = []

        def _gemini_transport(
            method: str,
            url: str,
            *,
            headers: Optional[Dict[str, str]] = None,
            json_body: Any = None,
            timeout_sec: Any = None,
            cancel_token: Any = None,
        ) -> Tuple[int, Dict[str, str], Any]:
            if method == "GET":
                return 200, {}, {"name": "models/gemini", "thinking": True, "outputTokenLimit": 65536}
            seen_posts.append((url, dict(json_body or {}), timeout_sec))
            return (
                200,
                {},
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"text": "hidden reasoning", "thought": True},
                                    {"text": json.dumps({"ok": True, "url": url})},
                                ]
                            },
                            "finishReason": "STOP",
                        }
                    ]
                },
            )

        # Gemini 2.5 Flash with explicit thinking="high" AND caller temperature=0.4 -> MUST omit temperature & send thinkingBudget
        parsed_25, _ = gc_mod.invoke_gemini_structured_json(
            system_prompt="sys",
            user_prompt="usr",
            response_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
            api_key="AIzaSyFakeKeyForUnitTest1234567890",
            model_id="gemini-2.5-flash",
            thinking="high",
            temperature=0.4,
            transport_fn=_gemini_transport,
        )
        self.assertTrue(parsed_25["ok"])
        gen_cfg_25 = seen_posts[-1][1]["generationConfig"]
        self.assertNotIn("temperature", gen_cfg_25)
        self.assertIn("thinkingBudget", gen_cfg_25["thinkingConfig"])
        self.assertNotIn("thinkingLevel", gen_cfg_25["thinkingConfig"])
        self.assertIsNone(seen_posts[-1][2])  # Zero arbitrary LLM read timeout!

        # Gemini 3 Flash -> thinkingLevel, zero temperature
        parsed_3, _ = gc_mod.invoke_gemini_structured_json(
            system_prompt="sys",
            user_prompt="usr",
            response_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
            api_key="AIzaSyFakeKeyForUnitTest1234567890",
            model_id="gemini-3-flash-preview",
            thinking="high",
            temperature=0.4,
            transport_fn=_gemini_transport,
        )
        self.assertTrue(parsed_3["ok"])
        gen_cfg_3 = seen_posts[-1][1]["generationConfig"]
        self.assertNotIn("temperature", gen_cfg_3)
        self.assertEqual(gen_cfg_3["thinkingConfig"], {"thinkingLevel": "HIGH"})

        # Unsupported effort -> UNSUPPORTED_THINKING_EFFORT
        with self.assertRaises(FilmsError) as ctx_unsup:
            gc_mod.invoke_gemini_structured_json(
                system_prompt="sys",
                user_prompt="usr",
                response_schema={"type": "object"},
                api_key="AIzaSyFakeKeyForUnitTest1234567890",
                model_id="gemini-2.5-pro",
                thinking="off",
                transport_fn=_gemini_transport,
            )
        self.assertEqual(ctx_unsup.exception.code, "UNSUPPORTED_THINKING_EFFORT")

        # Provider HTTP 400 on thinking -> THINKING_PARAM_REJECTED_BY_PROVIDER (zero silent drop/retry)
        def _reject_thinking_transport(method: str, url: str, **kw: Any) -> Tuple[int, Dict[str, str], Any]:
            if method == "GET":
                return 200, {}, {"thinking": True}
            return 400, {}, {"error": {"message": "Invalid thinkingConfig"}}

        with self.assertRaises(FilmsError) as ctx_rej:
            gc_mod.invoke_gemini_structured_json(
                system_prompt="sys",
                user_prompt="usr",
                response_schema={"type": "object"},
                api_key="AIzaSyFakeKeyForUnitTest1234567890",
                model_id="gemini-2.5-flash",
                thinking="high",
                transport_fn=_reject_thinking_transport,
            )
        self.assertEqual(ctx_rej.exception.code, "THINKING_PARAM_REJECTED_BY_PROVIDER")

        # 1d. Unified HF Router website compilation with ONLY HF_TOKEN (zero Gemini API key!)
        _, _, _, _, ch_store, env = self._make_isolated_gcs_env()
        env_hf = {**env, "HF_TOKEN": "hf_FakeRouterToken1234567890"}
        spec_hf = gc_mod.resolve_website_compiler_spec(env=env_hf)
        self.assertTrue(spec_hf.configured)
        self.assertEqual(spec_hf.provider_id, "hf_router")
        self.assertEqual(spec_hf.model_id, "Qwen/Qwen4-35B-A3B")

        hf_calls: List[Tuple[str, str, Any]] = []

        def _hf_transport(
            method: str,
            url: str,
            *,
            headers: Optional[Dict[str, str]] = None,
            json_body: Any = None,
            timeout_sec: Any = None,
            cancel_token: Any = None,
        ) -> Tuple[int, Dict[str, str], Any]:
            hf_calls.append((method, url, timeout_sec))
            if method == "GET":
                return (
                    200,
                    {},
                    {
                        "id": "Qwen/Qwen4-35B-A3B",
                        "architecture": {"input_modalities": ["text"]},
                        "providers": [
                            {
                                "provider": "novita",
                                "status": "live",
                                "supports_tools": True,
                                "supported_parameters": ["reasoning_effort", "response_format"],
                                "max_completion_tokens": 32768,
                            }
                        ],
                    },
                )
            clip_json = {
                "clip": {
                    "clip_index": 1,
                    "num_frames": 124,
                    "subject_definitions": ["<Subject 1> is the knight from <Picture 1>."],
                    "summary": "<Subject 1> walks calmly beneath sunlit marble arches.",
                    "retention_analysis": ["<Subject 1>: fully_preserved - maintains character identity and details."],
                    "style_opening": "Photorealistic live-action film frame.",
                    "detailed_description": "[0-4s] Steady tracking shot of <Subject 1> striding across wet marble flagstones.",
                    "overall_soundscape": "Footsteps on stone and light breeze.",
                    "non_diegetic_music": "None.",
                }
            }
            return (
                200,
                {},
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "reasoning": "planning camera framing",
                                "content": json.dumps(clip_json),
                            },
                            "finish_reason": "stop",
                        }
                    ]
                },
            )

        ep_hf = gc_mod.compile_website_custom_scene_submission(
            ch_store,
            {
                "channel_id": "knightcore",
                "visual_references": [{"kind": "person", "name": "knight_hero.png", "object_path": "refs/people/knight_hero.png"}],
                "scenario": "A knight walks under sunlit arches.",
                "aspect_ratio": "9:16",
                "render_profile": "realism_30step",
            },
            env=env_hf,
            transport_fn=_hf_transport,
        )
        self.assertEqual(ep_hf["compiler_telemetry"]["backend"], "hf_router")
        self.assertEqual(ep_hf["compiler_telemetry"]["provider_id"], "hf_router")
        self.assertEqual(ep_hf["assets"]["voices"], [])
        self.assertTrue(ep_hf["clips"][0]["realism_lora_active"])
        self.assertIn("r34l1sm", ep_hf["clips"][0]["prompt"].lower())
        post_calls = [c for c in hf_calls if c[0] == "POST"]
        self.assertEqual(len(post_calls), 1)
        self.assertIsNone(post_calls[0][2])  # Zero arbitrary compile read timeout

    # -----------------------------------------------------------------------
    # T2: Single-Owner Async HTTP 202 Submit + Fake-Slow Provider Survival
    # -----------------------------------------------------------------------
    def test_02_async_http_202_all_submit_routes_and_slow_provider_survival(self) -> None:
        tmp_root, _, _, gcs, ch_store, env = self._make_isolated_gcs_env()
        triggered: List[str] = []
        slow_gate = threading.Event()
        compile_started = threading.Event()

        def _slow_compiler(**kwargs: Any) -> Dict[str, Any]:
            compile_started.set()
            # Simulate a compile exceeding the 2.0s HTTP submit SLA (and unbounded >60s/100s in prod)
            slow_gate.wait(timeout=5.0)
            return self._fake_scene_or_swap_response(**kwargs)

        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "allowed_origins": ["https://*.github.io"]},
            env=env,
            lock_dir=tmp_root / "locks",
            genai_client_fn=_slow_compiler,
            orchestrator_trigger_fn=lambda *, queue_kind=None: (triggered.append(str(queue_kind)) or {"ok": True, "triggered": True}),
        )
        httpd = WebApiHTTPServer(("127.0.0.1", 0), svc, allowed_origins=["https://*.github.io"], quiet=True)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (slow_gate.set(), httpd.shutdown(), httpd.server_close()))
        api_base = f"http://127.0.0.1:{httpd.server_address[1]}"

        person_ref = {"name": "knight_hero.png", "object_path": "refs/people/knight_hero.png", "kind": "person", "category": "people"}
        vid_ref = {"name": "stage_4s.mp4", "object_path": "refs/videos/stage_4s.mp4", "duration_sec": 4.0}

        routes_and_payloads = [
            ("/api/web/submit/scene", {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Slow scene 1"}, "198.51.100.21", "episodes"),
            ("/api/submissions/scene", {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Slow scene alias"}, "198.51.100.22", "episodes"),
            ("/api/web/submit/swap", {"character_image": person_ref, "source_video": vid_ref, "target_description": "central performer"}, "198.51.100.23", "swap"),
        ]
        submitted_jids: List[Tuple[str, str]] = []

        for route, body_obj, ip, expected_qkind in routes_and_payloads:
            raw_body = json.dumps(body_obj).encode("utf-8")
            t0 = time.perf_counter()
            code, _, resp_bytes = _http_req(
                f"{api_base}{route}",
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(raw_body)),
                    "CF-Connecting-IP": ip,
                },
                body=raw_body,
            )
            elapsed = time.perf_counter() - t0
            self.assertEqual(code, 202, msg=f"{route} returned {code}: {resp_bytes!r}")
            self.assertLessEqual(elapsed, 2.0, msg=f"{route} took {elapsed:.3f}s > 2.0s SLA!")
            res = json.loads(resp_bytes.decode("utf-8"))
            self.assertEqual(res["state"], "PENDING_COMPILE")
            self.assertEqual(res["status_label"], "Preparing Prompt")
            self.assertEqual(res["queue_kind"], expected_qkind)
            submitted_jids.append((res["batch_job_id"], res["metadata_path"]))

        # Background compile is actively running while all 3 HTTP 202 responses already returned
        self.assertTrue(compile_started.wait(timeout=3.0))
        # Release the slow provider gate and verify all 3 jobs transition cleanly to QUEUED
        slow_gate.set()
        self.assertTrue(svc.wait_for_pending_compiles(timeout_sec=10.0))

        for jid, meta_path in submitted_jids:
            st_code, _, st_raw = _http_req(f"{api_base}/api/web/jobs/{jid}")
            self.assertEqual(st_code, 200)
            st = json.loads(st_raw.decode("utf-8"))
            self.assertEqual(st["state"], "QUEUED")
            meta_doc, _ = gcs.get_json(meta_path)
            self.assertEqual(meta_doc["status"], "queued")

        self.assertIn("episodes", triggered)
        self.assertIn("swap", triggered)

    # -----------------------------------------------------------------------
    # T3: Fatal Provider Errors -> FAILED, Multi-Provider Secret Redaction & Atomic Quota Refund
    # -----------------------------------------------------------------------
    def test_03_fatal_provider_error_redacts_all_secrets_and_refunds_quota_once(self) -> None:
        tmp_root, _, _, gcs, ch_store, env = self._make_isolated_gcs_env()
        sec_gemini = "AIzaSyLeakSecretGeminiKey9876543210abcd"
        sec_hf = "hf_LeakSecretRouterToken9876543210"
        sec_ant = "sk-ant-api03-LeakSecretAnthropicToken98765"
        env_secrets = {
            **env,
            "PLATODOOM_GEMINI_API_KEY": sec_gemini,
            "HF_TOKEN": sec_hf,
            "ANTHROPIC_API_KEY": sec_ant,
        }

        def _fatal_leaky_compiler(**_kw: Any) -> Dict[str, Any]:
            raise FatalGeminiAuthOrBillingError(
                f"401 Unauthorized: rejected {sec_gemini} / {sec_hf} / {sec_ant}",
                status_code=401,
                code="GEMINI_AUTH_FAILED",
            )

        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "anon_render_limit": 1, "user_render_limit": 2},
            env=env_secrets,
            lock_dir=tmp_root / "locks",
            genai_client_fn=_fatal_leaky_compiler,
        )
        self.addCleanup(svc.close)

        person_ref = {"name": "knight_hero.png", "object_path": "refs/people/knight_hero.png", "kind": "person", "category": "people"}

        # 3a. Anonymous visitor hits fatal error -> FAILED + all secrets redacted + quota refunded!
        anon_ip = "198.51.100.77"
        res_anon = svc.submit_custom_scene(
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Fatal auth anon"},
            ip_key=anon_ip,
        )
        self.assertEqual(res_anon["http_status"], 202)
        self.assertTrue(svc.wait_for_pending_compiles(timeout_sec=10.0))

        st_anon = svc.get_job_status(res_anon["batch_job_id"])
        self.assertEqual(st_anon["state"], "FAILED")
        err_msg = str((st_anon.get("error") or {}).get("message") or "")
        for leaked in (sec_gemini, sec_hf, sec_ant):
            self.assertNotIn(leaked, err_msg)
        self.assertIn("[REDACTED]", err_msg)
        meta_anon, _ = gcs.get_json(res_anon["metadata_path"])
        self.assertEqual(meta_anon["status"], "failed")
        q_anon = svc.auth_store.get_quota_summary(user_id=None, ip_key=anon_ip)
        self.assertEqual(q_anon["remaining"], 1)
        # Idempotency guard: second refund call returns False and never over-refunds
        self.assertFalse(svc._refund_quota_for_failed_job_once(res_anon["batch_job_id"]))

        # 3b. Signed-in user hits fatal error -> FAILED + quota refunded + active_jobs returns to 0!
        _, user_rec = svc.auth_store.register_native(username="RefundTester", password="ValidPassword123!", ip_key=anon_ip)
        res_user = svc.submit_custom_scene(
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Fatal auth user"},
            user=user_rec,
            ip_key=anon_ip,
        )
        self.assertEqual(res_user["http_status"], 202)
        self.assertTrue(svc.wait_for_pending_compiles(timeout_sec=10.0))
        st_user = svc.get_job_status(res_user["batch_job_id"])
        self.assertEqual(st_user["state"], "FAILED")
        q_user = svc.auth_store.get_quota_summary(user_id=user_rec["user_id"], ip_key=anon_ip)
        self.assertEqual(q_user["remaining"], 2)
        self.assertEqual(q_user["active_jobs"], 0)

    # -----------------------------------------------------------------------
    # T4: Simulated Restart -> Startup Orphan Reconciliation, flock 0 Double-Compile & Crash Quota Refund
    # -----------------------------------------------------------------------
    def test_04_restart_orphan_reconciliation_flock_no_double_compile_and_crash_refund(self) -> None:
        tmp_root, _, _, gcs, ch_store, env = self._make_isolated_gcs_env()
        auth_db = tmp_root / "social_auth.db"
        lock_dir = tmp_root / "locks"
        person_ref = {"name": "knight_hero.png", "object_path": "refs/people/knight_hero.png", "kind": "person", "category": "people"}

        # 4a. Seed two stranded PENDING_COMPILE jobs as if Process #1 crashed right after enqueueing:
        #     Job A -> will succeed after restart
        #     Job B -> will hit fatal provider error after restart and MUST refund quota from private SQLite!
        crash_gate = threading.Event()
        svc_crashed = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "auth_db_path": str(auth_db), "anon_render_limit": 1},
            env=env,
            lock_dir=lock_dir,
            genai_client_fn=lambda **kw: (crash_gate.wait(timeout=10.0) or self._fake_scene_or_swap_response(**kw)),
        )
        # Immediately put svc_crashed into shutdown-deferred mode so jobs stay stranded in PENDING_COMPILE!
        svc_crashed._shutdown_event.set()
        res_a = svc_crashed.submit_custom_scene(
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Recover A"},
            ip_key="198.51.100.81",
        )
        res_b = svc_crashed.submit_custom_scene(
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "FAIL_RECOVER_B"},
            ip_key="198.51.100.82",
        )
        crash_gate.set()
        svc_crashed.close()

        # Verify ZERO visitor IP address leaked into public GCS queue docs!
        for jid, ip_val in ((res_a["batch_job_id"], "198.51.100.81"), (res_b["batch_job_id"], "198.51.100.82")):
            raw_doc, _ = gcs.get_json(f"platodoomsocial/queue/{jid}.json")
            self.assertEqual(raw_doc["state"], "PENDING_COMPILE")
            self.assertNotIn(ip_val, json.dumps(raw_doc))
            self.assertNotIn("anon_render:", json.dumps(raw_doc))

        # 4b. Boot fresh Process #2 (`WebApiHTTPServer` auto-reconciles on startup) AND hammer concurrent reconcilers!
        compile_counts: Dict[str, int] = {}
        count_lock = threading.Lock()

        def _counting_recovery_compiler(**kwargs: Any) -> Dict[str, Any]:
            usr_p = str(kwargs.get("user_prompt") or "")
            key = "B" if "FAIL_RECOVER_B" in usr_p else "A"
            with count_lock:
                compile_counts[key] = compile_counts.get(key, 0) + 1
            time.sleep(0.2)
            if key == "B":
                raise FatalGeminiAuthOrBillingError("Upstream 403 billing suspended", status_code=403, code="GEMINI_BILLING_SUSPENDED")
            return self._fake_scene_or_swap_response(**kwargs)

        svc_restarted = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "auth_db_path": str(auth_db), "anon_render_limit": 1},
            env=env,
            lock_dir=lock_dir,
            genai_client_fn=_counting_recovery_compiler,
        )
        httpd = WebApiHTTPServer(("127.0.0.1", 0), svc_restarted, quiet=True, auto_reconcile=True)
        self.addCleanup(lambda: httpd.server_close())

        # Concurrently invoke reconcile_pending_compile_jobs from 4 threads + a second service instance sharing lock_dir!
        svc_peer = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "auth_db_path": str(auth_db), "anon_render_limit": 1},
            env=env,
            lock_dir=lock_dir,
            genai_client_fn=_counting_recovery_compiler,
        )
        self.addCleanup(svc_peer.close)

        threads = [
            threading.Thread(target=svc_restarted.reconcile_pending_compile_jobs, kwargs={"wait": True, "timeout_sec": 10.0}),
            threading.Thread(target=svc_restarted.reconcile_pending_compile_jobs, kwargs={"wait": True, "timeout_sec": 10.0}),
            threading.Thread(target=svc_peer.reconcile_pending_compile_jobs, kwargs={"wait": True, "timeout_sec": 10.0}),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)
        self.assertTrue(svc_restarted.wait_for_pending_compiles(timeout_sec=10.0))
        self.assertTrue(svc_peer.wait_for_pending_compiles(timeout_sec=10.0))

        # Strictly 1 compile execution per job (zero double-compiling across startup + concurrent workers + flock)!
        self.assertEqual(compile_counts.get("A"), 1)
        self.assertEqual(compile_counts.get("B"), 1)
        self.assertEqual(svc_restarted.get_job_status(res_a["batch_job_id"])["state"], "QUEUED")
        self.assertEqual(svc_restarted.get_job_status(res_b["batch_job_id"])["state"], "FAILED")

        # Post-crash recovered fatal job B atomically refunded visitor 198.51.100.82's SQLite quota!
        q_b = svc_restarted.auth_store.get_quota_summary(user_id=None, ip_key="198.51.100.82")
        self.assertEqual(q_b["remaining"], 1)

    # -----------------------------------------------------------------------
    # T5: Pure Native Audio RETIRED_VOICE_MODE, Library voices==[], EC-14 & EC-17
    # -----------------------------------------------------------------------
    def test_05_pure_native_audio_retired_voice_mode_and_per_clip_realism_lora(self) -> None:
        tmp_root, state, _, gcs, ch_store, env = self._make_isolated_gcs_env()
        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "anon_render_limit": 10},
            env=env,
            lock_dir=tmp_root / "locks",
            genai_client_fn=self._fake_scene_or_swap_response,
        )
        httpd = WebApiHTTPServer(("127.0.0.1", 0), svc, quiet=True)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        api_base = f"http://127.0.0.1:{httpd.server_address[1]}"

        # 5a. GET /api/web/library returns voices == [] and performs ZERO refs/voices/ list RPCs!
        state.list_prefixes.clear()
        l_code, _, l_raw = _http_req(f"{api_base}/api/web/library?channel_id=knightcore")
        self.assertEqual(l_code, 200)
        lib = json.loads(l_raw.decode("utf-8"))
        self.assertEqual(lib["voices"], [])
        self.assertFalse(any(p.startswith("refs/voices") for p in state.list_prefixes))

        person_ref = {"name": "knight_hero.png", "object_path": "refs/people/knight_hero.png", "kind": "person", "category": "people"}
        vid_ref = {"name": "stage_4s.mp4", "object_path": "refs/videos/stage_4s.mp4", "duration_sec": 4.0}
        voice_ref = {"name": "legacy_voice.wav", "object_path": "refs/voices/legacy_voice.wav", "duration_sec": 3.0}

        # 5b. Every retired voice payload fails fast with HTTP 400 RETIRED_VOICE_MODE (0 GCS queue writes)
        before_objs = set(state.objects.keys())
        retired_scene_payloads = [
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_refs": [voice_ref]},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_references": [voice_ref]},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voices": [voice_ref]},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_mode": "voice_swap"},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_mode": "precision_override"},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_mode": "legacy_timbre"},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "voice_swap": {"enabled": True}},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "dialogue_track": {"mode": "voice_studio_locked", "lines": [{"text": "hello"}]}},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "dialogue_track": {"locked": True, "object_path": "refs/voices/legacy_voice.wav"}},
            {"channel_id": "knightcore", "visual_refs": [person_ref], "scenario": "Speak with <Audio 1> timbre"},
        ]
        for route in ("/api/web/submit/scene", "/api/submissions/scene"):
            for bad_payload in retired_scene_payloads:
                b = json.dumps(bad_payload).encode("utf-8")
                c, _, raw = _http_req(
                    f"{api_base}{route}",
                    method="POST",
                    headers={"Content-Type": "application/json", "Content-Length": str(len(b))},
                    body=b,
                )
                self.assertEqual(c, 400, msg=f"{route} {bad_payload} -> {c} {raw!r}")
                self.assertEqual(json.loads(raw.decode("utf-8"))["error"], "RETIRED_VOICE_MODE")

        # Retired voice payload on swap route also fails fast 400 RETIRED_VOICE_MODE
        b_sw_bad = json.dumps(
            {
                "character_image": person_ref,
                "source_video": vid_ref,
                "target_description": "performer using <Audio 1>",
            }
        ).encode("utf-8")
        c_swb, _, raw_swb = _http_req(
            f"{api_base}/api/web/submit/swap",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b_sw_bad))},
            body=b_sw_bad,
        )
        self.assertEqual(c_swb, 400)
        self.assertEqual(json.loads(raw_swb.decode("utf-8"))["error"], "RETIRED_VOICE_MODE")
        self.assertEqual(set(state.objects.keys()), before_objs)

        # 5c. EC-14 + EC-17: Photorealistic realism_30step silent clip -> realism_lora_active=True (r34l1sm present),
        #     Photorealistic realism_30step talking clip -> episode keeps realism_30step, clip realism_lora_active=False (0 r34l1sm)!
        ec14_person = {
            **person_ref,
            "voice_id": "vs_knight_01",
            "default_character_ref": "refs/people/knight_hero.png",
        }
        b_silent = json.dumps(
            {
                "channel_id": "knightcore",
                "visual_refs": [ec14_person],
                "render_profile": "realism_30step",
                "dialogue_mode": "non_verbal_only",
                "scenario": "Silent walk beneath stone arches.",
            }
        ).encode("utf-8")
        c_sil, _, raw_sil = _http_req(
            f"{api_base}/api/web/submit/scene",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b_silent)), "CF-Connecting-IP": "198.51.100.91"},
            body=b_silent,
        )
        self.assertEqual(c_sil, 202)
        res_sil = json.loads(raw_sil.decode("utf-8"))

        b_talk = json.dumps(
            {
                "channel_id": "knightcore",
                "visual_refs": [ec14_person],
                "render_profile": "realism_30step",
                "dialogue_mode": "dialogue_allowed",
                "scenario": "The knight speaks a battle vow.",
            }
        ).encode("utf-8")
        c_tlk, _, raw_tlk = _http_req(
            f"{api_base}/api/web/submit/scene",
            method="POST",
            headers={"Content-Type": "application/json", "Content-Length": str(len(b_talk)), "CF-Connecting-IP": "198.51.100.91"},
            body=b_talk,
        )
        self.assertEqual(c_tlk, 202)
        res_tlk = json.loads(raw_tlk.decode("utf-8"))
        self.assertTrue(svc.wait_for_pending_compiles(timeout_sec=10.0))

        ep_sil, _ = gcs.get_json(f"{res_sil['gcs_prefix']}/episode.json")
        self.assertEqual(ep_sil["render_profile"]["profile_id"], "realism_30step")
        self.assertTrue(ep_sil["clips"][0]["realism_lora_active"])
        self.assertEqual(ep_sil["clips"][0]["prompt"].lower().count("r34l1sm"), 1)
        self.assertEqual(ep_sil["assets"]["voices"], [])

        ep_tlk, _ = gcs.get_json(f"{res_tlk['gcs_prefix']}/episode.json")
        self.assertEqual(ep_tlk["render_profile"]["profile_id"], "realism_30step")
        self.assertFalse(ep_tlk["clips"][0]["realism_lora_active"])
        self.assertNotIn("r34l1sm", ep_tlk["clips"][0]["prompt"].lower())
        self.assertIn("<d>", ep_tlk["clips"][0]["prompt"])
        self.assertEqual(ep_tlk["assets"]["voices"], [])

    # -----------------------------------------------------------------------
    # T6: node --check + Real Headless Playwright Chromium Verification of web/
    # -----------------------------------------------------------------------
    def test_06_node_check_and_live_playwright_browser_async_202_polling(self) -> None:
        # 6a. Zero JS syntax errors via node --check
        for js_rel in ("web/js/api-client.js", "web/js/create-deck.js"):
            proc = subprocess.run(
                ["node", "--check", str(REPO_ROOT / js_rel)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"node --check failed on {js_rel}: {proc.stderr}")

        from playwright.sync_api import sync_playwright

        tmp_root, _, gcs_base, gcs, ch_store, env = self._make_isolated_gcs_env()
        compile_gate = threading.Event()
        compile_entered = threading.Event()

        def _gated_compiler(**kwargs: Any) -> Dict[str, Any]:
            compile_entered.set()
            compile_gate.wait(timeout=10.0)
            return self._fake_scene_or_swap_response(**kwargs)

        svc = WebApiService(
            gcs_store=gcs,
            channel_store=ch_store,
            config={"bucket": gcs.bucket, "anon_render_limit": 5},
            env=env,
            lock_dir=tmp_root / "locks",
            genai_client_fn=_gated_compiler,
        )
        api_httpd = WebApiHTTPServer(("127.0.0.1", 0), svc, quiet=True)
        threading.Thread(target=api_httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (compile_gate.set(), api_httpd.shutdown(), api_httpd.server_close()))
        api_base = f"http://127.0.0.1:{api_httpd.server_address[1]}"

        web_httpd, web_base = _make_static_web_server(REPO_ROOT / "web")
        self.addCleanup(lambda: (web_httpd.shutdown(), web_httpd.server_close()))

        page_url = (
            f"{web_base}/index.html"
            f"?api={urllib.parse.quote(api_base, safe='')}"
            f"&bucket={urllib.parse.quote(gcs.bucket, safe='')}"
            f"&gcsHost={urllib.parse.quote(gcs_base, safe='')}"
        )

        console_errors: List[str] = []
        page_errors: List[str] = []
        captured_submit_bodies: List[Dict[str, Any]] = []
        captured_submit_statuses: List[int] = []

        with sync_playwright() as pw:
            browser = _launch_playwright_chromium(pw)
            try:
                context = browser.new_context(viewport={"width": 412, "height": 915})
                page = context.new_page()
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                def _on_request(req: Any) -> None:
                    if req.method == "POST" and req.url.endswith("/api/web/submit/scene"):
                        try:
                            captured_submit_bodies.append(json.loads(req.post_data or "{}"))
                        except Exception:
                            pass

                def _on_response(resp: Any) -> None:
                    if resp.request.method == "POST" and resp.url.endswith("/api/web/submit/scene"):
                        captured_submit_statuses.append(int(resp.status))

                page.on("request", _on_request)
                page.on("response", _on_response)

                page.goto(page_url, wait_until="domcontentloaded", timeout=20000)
                page.click("#dock-btn-create")
                page.wait_for_selector(".picker-tab-btn", timeout=10000)

                # Verify exactly 5 scene tabs (PEOPLE, ITEMS, SETS, STYLES, MUSIC) and ZERO VOICES tab / voice-lock
                tab_labels = [
                    (el.inner_text() or "").strip().upper()
                    for el in page.query_selector_all('.picker-tab-btn[data-action="scene-tab"]')
                ]
                self.assertEqual(tab_labels, ["PEOPLE", "ITEMS", "SETS", "STYLES", "MUSIC"])
                self.assertEqual(page.locator('[data-tab-id="voices"]').count(), 0)
                self.assertEqual(page.locator(".is-voice-locked").count(), 0)

                # Verify pure native audio LCD bar + interactive dialogue toggle + EC-17 talking realism hint
                lcd_before = (page.locator(".lcd-cap-bar").inner_text() or "").upper()
                self.assertIn("AUDIO: NATIVE SFX", lcd_before)
                self.assertNotIn("VOICES", lcd_before)

                page.click("#create-dialogue-toggle")
                page.wait_for_timeout(100)
                lcd_after = (page.locator(".lcd-cap-bar").inner_text() or "").upper()
                self.assertIn("AUDIO: DIALOGUE", lcd_after)
                hint_txt = (page.locator("#create-realism-lock-hint").inner_text() or "").upper()
                self.assertIn("TALKING CLIP: REALISM LORA OFF", hint_txt)

                # Verify Character Swap preserves <= 15.0s cap label
                page.click('[data-action="mode-swap"]')
                page.wait_for_timeout(100)
                swap_lcd = (page.locator(".lcd-cap-bar").inner_text() or "").upper()
                self.assertIn("<=15S", swap_lcd)
                page.click('[data-action="mode-scene"]')
                page.wait_for_selector('[data-action="pick-visual"]', timeout=10000)

                # Select character, fill scenario, submit -> observe HTTP 202 PENDING_COMPILE -> QUEUED -> COMPLETED!
                page.click('[data-action="pick-visual"]')
                page.fill("#create-prompt-input", "The knight delivers a short vow at the temple gate.")
                page.click("#btn-submit-queue")

                # Queue telemetry card immediately displays PENDING_COMPILE ("Preparing Prompt") & provider-agnostic stage 0
                page.wait_for_selector(".queue-telemetry-card", timeout=10000)
                stage_badge = (page.locator(".queue-stage-badge").inner_text() or "").strip()
                self.assertEqual(stage_badge.upper(), "PREPARING PROMPT")
                stage0_txt = (page.locator(".queue-step").first.inner_text() or "").strip().upper()
                self.assertEqual(stage0_txt, "PREPARING PROMPT")
                self.assertNotIn("GEMINI", stage0_txt)

                # Verify outbound POST JSON carried ZERO voice_refs key and got HTTP 202!
                self.assertEqual(captured_submit_statuses, [202])
                self.assertEqual(len(captured_submit_bodies), 1)
                self.assertNotIn("voice_refs", captured_submit_bodies[0])
                self.assertNotIn("voice_references", captured_submit_bodies[0])
                self.assertEqual(captured_submit_bodies[0]["dialogue_mode"], "dialogue_allowed")

                # Release background compile -> browser polls PENDING_COMPILE -> QUEUED!
                self.assertTrue(compile_entered.wait(timeout=5.0))
                compile_gate.set()
                page.wait_for_function(
                    """() => {
                        const el = document.querySelector('.queue-stage-badge');
                        return el && el.textContent && el.textContent.toUpperCase().includes('QUEUED');
                    }""",
                    timeout=10000,
                )

                # Simulate Colab completing the queued job -> browser polls QUEUED -> COMPLETED ("Live in Feed!")
                claimed = claim_next_fifo_job(gcs, "episodes", worker_id="pw-colab-worker")
                self.assertIsNotNone(claimed)
                assert claimed is not None
                c_doc, c_path = claimed
                complete_batch_job(
                    gcs,
                    c_path,
                    lease_token=c_doc["lease"]["lease_token"],
                    outputs={
                        "video_id": c_doc["target_id"],
                        "channel_id": "knightcore",
                        "web_video_path": f"{c_doc['gcs_output_prefix']}/web_{c_doc['target_id']}.mp4",
                        "poster_path": f"{c_doc['gcs_output_prefix']}/poster_{c_doc['target_id']}.jpg",
                    },
                )
                page.wait_for_function(
                    """() => {
                        const btn = document.querySelector('#btn-queue-watch');
                        return btn && !btn.disabled;
                    }""",
                    timeout=12000,
                )
                final_badge = (page.locator(".queue-stage-badge").inner_text() or "").strip().upper()
                self.assertEqual(final_badge, "LIVE IN FEED!")

                self.assertEqual(console_errors, [], msg=f"Browser console errors: {console_errors}")
                self.assertEqual(page_errors, [], msg=f"Browser uncaught page errors: {page_errors}")
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
