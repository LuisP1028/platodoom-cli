"""
Comprehensive Runtime-Reality Verification Suite for Functional Specification 025
(AGY-Style Multimodal Vision Context, Attachment UX & Serving Contract Across All 8 Vision Models).

Covers acceptance criteria V-1 through V-11 in isolated temporary homes with:
- Real Retina (2880x1800) images normalized via BOTH Pillow AND native macOS /usr/bin/sips,
- Real magic-byte, EXIF orientation, RGBA alpha, animated GIF, and HEIC validation,
- Real POSIX PTY tests for REPL paste/badges/Tab completion/Vision-OFF 3-way guardrails,
- Real loopback OpenAI-compatible /v1/chat/completions server & LocalVisionTransportProxy,
- Real live `omp` RPC end-to-end multimodal verification (when `omp` binary is present),
- Zero mutations to ~/.platodoom/, ~/.rsi/, or /Users/diesel/desktop/mycastle,
- Zero lingering background processes or open sockets.
"""

from __future__ import annotations

import base64
import contextlib
import http.client
import io
import json
import os
import platform
import pty
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation import api_client as plato_api_client
from curation import colab_server as plato_colab_server
from platodoom import catalog as plato_catalog
from platodoom import cli as plato_cli
from platodoom import config as plato_config
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from platodoom import terminal_ui as plato_tui
from platodoom import vision as plato_vision
from scripts import omp_qwen_adapter
from scripts import provision_colab_serving as pcs


# ---------------------------------------------------------------------------
# Real Image Fixture Helpers
# ---------------------------------------------------------------------------

def _make_retina_png(
    path: Path,
    *,
    size: Tuple[int, int] = (2880, 1800),
    color: Tuple[int, int, int, int] = (24, 92, 168, 255),
    label_stripe: int = 0,
) -> Path:
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", size, color)
    draw = ImageDraw.Draw(img)
    step = max(20, size[0] // 40)
    for x in range(0, size[0], step):
        draw.line([(x, 0), (x, size[1])], fill=((x + label_stripe * 37) % 255, 220, 90, 255), width=3)
    draw.rectangle([100, 100, min(size[0] - 100, 900), min(size[1] - 100, 500)], fill=(250, 250, 250, 180))
    img.save(path, format="PNG")
    return path


def _make_animated_gif(path: Path) -> Path:
    from PIL import Image

    f0 = Image.new("RGB", (320, 200), (220, 40, 40))
    f1 = Image.new("RGB", (320, 200), (40, 40, 220))
    f0.save(path, format="GIF", save_all=True, append_images=[f1], duration=100, loop=0)
    return path


def _make_exif_rotated_jpeg(path: Path, *, orientation: int = 6) -> Path:
    """Creates a 400x200 landscape JPEG with EXIF Orientation=6 (90 deg CW -> should normalize to portrait 200x400)."""
    from PIL import Image

    img = Image.new("RGB", (400, 200), (80, 160, 200))
    exif = img.getexif()
    exif[0x0112] = orientation
    img.save(path, format="JPEG", exif=exif.tobytes(), quality=90)
    return path


# ---------------------------------------------------------------------------
# Real Loopback Multimodal OpenAI-Compatible Mock Server
# ---------------------------------------------------------------------------

class LoopbackMultimodalServer:
    """Real loopback HTTP server recording every /v1/chat/completions payload, supporting switch-model & SSE."""

    def __init__(
        self,
        *,
        model_id: str = "qwen3.8-27b",
        vision: bool = True,
        engine: str = "vllm",
        tool_read_target: Optional[str] = None,
    ) -> None:
        self.model_id = model_id
        self.vision = bool(vision)
        self.engine = engine
        self.tool_read_target = tool_read_target
        self.recorded_requests: List[Dict[str, Any]] = []
        self.switch_requests: List[Dict[str, Any]] = []
        self._tool_call_emitted = 0
        self._srv: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: int = 0

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    def start(self) -> str:
        owner = self

        class _Srv(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        class _H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(raw)
                self.wfile.flush()

            def do_GET(self) -> None:
                if self.path.startswith("/v1/models") or self.path.startswith("/models"):
                    self._send_json(
                        200,
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": owner.model_id,
                                    "object": "model",
                                    "root": owner.model_id,
                                    "max_model_len": 32768,
                                    "active_context_length": 32768,
                                    "vision": owner.vision,
                                    "input_modalities": ["text", "image"] if owner.vision else ["text"],
                                    "engine": owner.engine,
                                }
                            ],
                        },
                    )
                    return
                if self.path.startswith("/health") or self.path.startswith("/v1/health"):
                    self._send_json(
                        200,
                        {
                            "status": "ok",
                            "loaded": True,
                            "model": owner.model_id,
                            "engine": owner.engine,
                            "vision": owner.vision,
                        },
                    )
                    return
                self._send_json(404, {"error": "not found"})

            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(n) if n > 0 else b"{}"
                body = json.loads(raw.decode("utf-8")) if raw else {}

                if "/internal/switch-model" in self.path:
                    owner.switch_requests.append(body)
                    if "model_alias" in body:
                        owner.model_id = str(body["model_alias"])
                    if "enable_vision" in body and body["enable_vision"] is not None:
                        owner.vision = bool(body["enable_vision"])
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "http_status": 200,
                            "model": owner.model_id,
                            "active_model": owner.model_id,
                            "engine": owner.engine,
                            "vision": owner.vision,
                            "input_modalities": ["text", "image"] if owner.vision else ["text"],
                            "active_context_length": 32768,
                        },
                    )
                    return

                if "/chat/completions" in self.path:
                    owner.recorded_requests.append(body)
                    # Reject images if server vision is OFF
                    has_imgs = False
                    img_count = 0
                    for m in body.get("messages") or []:
                        c = m.get("content")
                        if isinstance(c, list):
                            for p in c:
                                if isinstance(p, dict) and p.get("type") in ("image_url", "image", "input_image"):
                                    has_imgs = True
                                    img_count += 1
                    if has_imgs and not owner.vision:
                        self._send_json(
                            400,
                            {"error": {"code": "vision_disabled", "message": "Vision is OFF on this server."}},
                        )
                        return

                    # Optional agentic tool-call trigger for V-5 testing
                    has_tool_result = any(
                        isinstance(m, dict) and m.get("role") == "tool"
                        for m in (body.get("messages") or [])
                    )
                    if owner.tool_read_target and not has_tool_result and owner._tool_call_emitted == 0:
                        owner._tool_call_emitted += 1
                        if body.get("stream"):
                            self._send_sse_tool_call("call_read_1", "read", {"path": owner.tool_read_target})
                        else:
                            self._send_json(
                                200,
                                {
                                    "id": "chatcmpl-tool-1",
                                    "object": "chat.completion",
                                    "choices": [
                                        {
                                            "index": 0,
                                            "finish_reason": "tool_calls",
                                            "message": {
                                                "role": "assistant",
                                                "content": "",
                                                "tool_calls": [
                                                    {
                                                        "id": "call_read_1",
                                                        "type": "function",
                                                        "function": {
                                                            "name": "read",
                                                            "arguments": json.dumps({"path": owner.tool_read_target}),
                                                        },
                                                    }
                                                ],
                                            },
                                        }
                                    ],
                                },
                            )
                        return

                    reply_text = f"OBSERVED_IMAGES={img_count} OK"
                    if body.get("stream"):
                        self._send_sse_text(reply_text)
                    else:
                        self._send_json(
                            200,
                            {
                                "id": f"chatcmpl-{len(owner.recorded_requests)}",
                                "object": "chat.completion",
                                "model": owner.model_id,
                                "choices": [
                                    {
                                        "index": 0,
                                        "finish_reason": "stop",
                                        "message": {"role": "assistant", "content": reply_text},
                                    }
                                ],
                                "usage": {"prompt_tokens": 100, "completion_tokens": 12, "total_tokens": 112},
                            },
                        )
                    return

                self._send_json(404, {"error": "not found"})

            def _send_sse_text(self, text: str) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                chunks = [
                    {
                        "id": "chatcmpl-sse",
                        "object": "chat.completion.chunk",
                        "model": owner.model_id,
                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}],
                    },
                    {
                        "id": "chatcmpl-sse",
                        "object": "chat.completion.chunk",
                        "model": owner.model_id,
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                    },
                ]
                for ch in chunks:
                    self.wfile.write(f"data: {json.dumps(ch)}\n\n".encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

            def _send_sse_tool_call(self, tc_id: str, name: str, args: Dict[str, Any]) -> None:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                chunks = [
                    {
                        "id": "chatcmpl-sse-tc",
                        "object": "chat.completion.chunk",
                        "model": owner.model_id,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {
                                    "role": "assistant",
                                    "tool_calls": [
                                        {
                                            "index": 0,
                                            "id": tc_id,
                                            "type": "function",
                                            "function": {"name": name, "arguments": json.dumps(args)},
                                        }
                                    ],
                                },
                                "finish_reason": None,
                            }
                        ],
                    },
                    {
                        "id": "chatcmpl-sse-tc",
                        "object": "chat.completion.chunk",
                        "model": owner.model_id,
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
                    },
                ]
                for ch in chunks:
                    self.wfile.write(f"data: {json.dumps(ch)}\n\n".encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        srv = _Srv(("127.0.0.1", 0), _H)
        self._srv = srv
        self.port = int(srv.server_address[1])
        self._thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self._thread.start()
        return self.base_url

    def close(self) -> None:
        if self._srv is not None:
            try:
                self._srv.shutdown()
            except Exception:
                pass
            try:
                self._srv.server_close()
            except Exception:
                pass
            self._srv = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
            self._thread = None


# ---------------------------------------------------------------------------
# V-1 & V-2: Startup Activation, Truthful Mode Reporting & Mid-Session Toggling
# ---------------------------------------------------------------------------

class TestFS025VisionLifecycleV1V2(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.home),
                "PLATODOOM_CONFIG_DIR": str(self.home),
                "PLATODOOM_RESPONSE_CACHE": "0",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_v1_startup_prompt_truthful_ui_and_omp_registration(self) -> None:
        srv = LoopbackMultimodalServer(model_id="qwen3.8-27b", vision=True, engine="vllm")
        srv.start()
        try:
            # Verify live PNG multimodal readiness probe via api_client
            probe = plato_api_client.probe_colab_qwen_endpoint(
                srv.base_url,
                api_key="test-key",
                expected_model="qwen3.8-27b",
                verify_vision_inference=True,
            )
            self.assertTrue(probe["ok"])
            self.assertTrue(probe["vision_inference_verified"])
            self.assertGreaterEqual(len(srv.recorded_requests), 1)
            # Confirm probe actually sent an image_url data URI
            probe_msg = srv.recorded_requests[0]["messages"][0]["content"]
            self.assertIsInstance(probe_msg, list)
            self.assertTrue(any(p.get("type") == "image_url" for p in probe_msg))

            # Verify banner, compact welcome, /status, /vision, and omp registration agree 100%
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=self.ws,
                endpoint_url=srv.base_url,
                bearer_token="test-key",
                enable_vision=True,
                auto_attach_warm=False,
                no_colab=True,
            )
            sess.warm_vision_enabled = True

            banner = plato_repl.render_session_banner(sess)
            welcome = plato_repl.render_compact_top_left_welcome(sess)
            st = sess.handle_slash_command("/status")
            vis = sess.handle_slash_command("/vision")
            self.assertIn("Vision: ON", banner)
            self.assertIn("Vision: ON", welcome)
            self.assertIn("Vision: ON", st["output"])
            self.assertIn("Vision: ON", vis["output"])
            self.assertTrue(vis["vision"])

            reg = omp_qwen_adapter.resolve_omp_model_registration(
                "qwen3.8-27b",
                base_url=srv.base_url,
                live_model_record=probe["model_details"]["qwen3.8-27b"],
                vision_override=True,
            )
            self.assertEqual(reg["input"], ["text", "image"])
            self.assertEqual(reg["imageCountBudget"], 4)
        finally:
            srv.close()

    def test_v2_mid_session_vision_toggle_and_active_model_reselect_prompt(self) -> None:
        srv = LoopbackMultimodalServer(model_id="qwen3.8-27b", vision=False, engine="vllm")
        srv.start()
        try:
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=self.ws,
                endpoint_url=srv.base_url,
                bearer_token="test-key",
                gpu_tier="A100",
                vram_total_gb=39.5,
                enable_vision=False,
                auto_attach_warm=False,
                no_colab=True,
            )
            sess.warm_vision_enabled = False
            sess.resident_models = ["qwen3.8-27b"]

            # 1. /vision on reloads slot with enable_vision=True and verifies live PNG probe
            r_on = sess.handle_slash_command("/vision on")
            self.assertTrue(r_on["ok"])
            self.assertTrue(r_on["vision"])
            self.assertTrue(sess.warm_vision_enabled)
            self.assertTrue(sess.get_effective_vision_state()[0])
            self.assertTrue(any(sw.get("enable_vision") is True for sw in srv.switch_requests))
            self.assertTrue(any(
                isinstance(m.get("content"), list) and any(p.get("type") == "image_url" for p in m["content"])
                for req in srv.recorded_requests for m in req.get("messages", [])
            ))

            # 2. /vision detail high updates in 0 ms without slot reload
            sw_before = len(srv.switch_requests)
            r_det = sess.handle_slash_command("/vision detail high")
            self.assertTrue(r_det["ok"])
            self.assertEqual(sess.vision_detail_tier, "high")
            self.assertEqual(len(srv.switch_requests), sw_before)

            # 3. /vision off reloads back to text-only and clears pending attachments
            img_p = _make_retina_png(self.ws / "temp_badge.png", size=(400, 300))
            sess.attach_image(img_p)
            self.assertEqual(len(sess.pending_attachments), 1)
            r_off = sess.handle_slash_command("/vision off")
            self.assertTrue(r_off["ok"])
            self.assertFalse(r_off["vision"])
            self.assertFalse(sess.warm_vision_enabled)
            self.assertEqual(len(sess.pending_attachments), 0)

            # 4. Re-selecting currently active model in `/model qwen3.8-27b` MUST prompt Vision? [y/N]:
            sess._no_colab = False
            sess._explicit_endpoint_requested = False
            self.assertTrue(sess.will_model_switch_require_boot_or_reload("qwen3.8-27b", allow_vision_reload=True))
            inputs = iter(["/model qwen3.8-27b", "y", "/exit"])
            outputs: List[str] = []
            rc = plato_repl.run_interactive_repl(
                sess,
                input_fn=lambda _p: next(inputs),
                output_fn=outputs.append,
            )
            self.assertEqual(rc, 0)
            self.assertTrue(sess.warm_vision_enabled)
            self.assertIn("Vision: ON", plato_repl.render_session_banner(sess))
        finally:
            srv.close()


# ---------------------------------------------------------------------------
# V-3 & V-4: Retina Normalization (Pillow + macOS sips), EXIF, GIF, Alpha, HEIC,
#            Drag-and-Drop, Clipboard Paste & Real POSIX PTY UX
# ---------------------------------------------------------------------------

class TestFS025MediaNormalizationAndPtyUXV3V4(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.home),
                "PLATODOOM_CONFIG_DIR": str(self.home),
                "PLATODOOM_RESPONSE_CACHE": "0",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        os.environ.pop("PLATODOOM_VISION_DISABLE_PILLOW", None)
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_v4_retina_all_tiers_pillow_and_sips_plus_edge_invariants(self) -> None:
        retina_path = _make_retina_png(self.ws / "retina_2880x1800.png", size=(2880, 1800))
        small_path = _make_retina_png(self.ws / "small_300x200.png", size=(300, 200))
        gif_path = _make_animated_gif(self.ws / "anim.gif")
        exif_path = _make_exif_rotated_jpeg(self.ws / "rotated.jpg", orientation=6)

        backends = [("pillow", "0")]
        if platform.system() == "Darwin" and shutil.which("sips"):
            backends.append(("sips", "1"))

        for bname, disable_pil in backends:
            with mock.patch.dict(os.environ, {"PLATODOOM_VISION_DISABLE_PILLOW": disable_pil}):
                # 3 detail tiers on real 2880x1800 Retina image
                for tier, max_edge, max_b64 in (
                    ("low", 672, 100 * 1024),
                    ("medium", 1120, 250 * 1024),
                    ("high", 1568, 500 * 1024),
                ):
                    att = plato_vision.normalize_image_file(retina_path, detail_tier=tier)
                    self.assertEqual((att.orig_width, att.orig_height), (2880, 1800), bname)
                    self.assertLessEqual(max(att.norm_width, att.norm_height), max_edge, f"{bname}/{tier}")
                    self.assertLessEqual(att.b64_bytes, max_b64, f"{bname}/{tier}")
                    self.assertLessEqual(att.normalized_ms, 1500.0, f"{bname}/{tier}")

                # Never upscale small 300x200 image
                att_small = plato_vision.normalize_image_file(small_path, detail_tier="high")
                self.assertEqual((att_small.norm_width, att_small.norm_height), (300, 200), bname)
                self.assertFalse(att_small.was_resized, bname)

                # Animated GIF -> Frame 0 deterministic extraction
                att_gif = plato_vision.normalize_image_file(gif_path, detail_tier="medium")
                self.assertTrue(att_gif.animated_gif, bname)
                self.assertIn("frame 0", att_gif.badge(1))

                # EXIF orientation=6 (400x200 stored -> upright 200x400)
                att_exif = plato_vision.normalize_image_file(exif_path, detail_tier="medium")
                self.assertEqual((att_exif.norm_width, att_exif.norm_height), (200, 400), bname)

        # Transparent alpha compositing to JPEG (force large noisy RGBA image so JPEG path is exercised)
        from PIL import Image

        noisy = Image.new("RGBA", (1400, 1400), (0, 0, 0, 0))
        px = noisy.load()
        for y in range(1400):
            for x in range(1400):
                if y >= 700:
                    px[x, y] = ((x * 73 + y * 19) % 255, (x * 31 + y * 41) % 255, (x * 13 + y * 97) % 255, 255)
        alpha_p = self.ws / "alpha_noisy.png"
        noisy.save(alpha_p, format="PNG")
        att_alpha = plato_vision.normalize_image_file(alpha_p, detail_tier="low")
        self.assertEqual(att_alpha.mime_type, "image/jpeg")
        decoded_alpha = Image.open(io.BytesIO(base64.b64decode(att_alpha.b64_data)))
        # Top-left transparent pixel MUST composite over neutral light background (not black 0,0,0)
        r, g, b = decoded_alpha.getpixel((10, 10))
        self.assertGreater(r, 200)
        self.assertGreater(g, 200)
        self.assertGreater(b, 200)

        # HEIC normalization on macOS if sips can create HEIC fixture
        if platform.system() == "Darwin" and shutil.which("sips"):
            heic_p = self.ws / "photo.heic"
            conv = subprocess.run(
                ["sips", "-s", "format", "heic", str(small_path), "--out", str(heic_p)],
                capture_output=True,
                timeout=5.0,
            )
            if conv.returncode == 0 and heic_p.is_file() and heic_p.stat().st_size > 0:
                att_heic = plato_vision.normalize_image_file(heic_p, detail_tier="medium")
                self.assertIn(att_heic.original_format, ("heic", "heif"))
                self.assertIn(att_heic.mime_type, ("image/png", "image/jpeg"))
                self.assertEqual((att_heic.norm_width, att_heic.norm_height), (300, 200))

    def test_v3_pty_ctrl_v_empty_cmd_v_drag_drop_and_at_tab_completion(self) -> None:
        space_img = _make_retina_png(self.ws / "My Screenshot 2026.png", size=(640, 400))
        clip_img = _make_retina_png(self.ws / "clipboard_src.png", size=(800, 500))
        uri_img = f"file://{str(space_img).replace(' ', '%20')}"

        # Verify path unescaping + drag-and-drop extraction directly
        self.assertEqual(plato_vision.extract_drag_and_drop_paths(uri_img, self.ws), [space_img.resolve()])
        escaped_path = str(space_img).replace(" ", "\\ ")
        self.assertEqual(plato_vision.extract_drag_and_drop_paths(escaped_path, self.ws), [space_img.resolve()])
        self.assertEqual(plato_vision.extract_drag_and_drop_paths("just plain pasted prose", self.ws), [])

        # Verify @ Tab completion ignores emails and completes workspace files
        new_b, new_c, matches = plato_vision.complete_at_path_token("check @My", 9, self.ws)
        self.assertIn("My Screenshot 2026.png", matches)
        self.assertIn("@My\\ Screenshot\\ 2026.png", new_b)
        em_b, em_c, em_m = plato_vision.complete_at_path_token("email alice@ex", 14, self.ws)
        self.assertEqual(em_m, [])
        self.assertEqual((em_b, em_c), ("email alice@ex", 14))

        # Real POSIX PTY InteractiveLineEditor test for Ctrl+V, empty Cmd+V paste, DnD paste, Tab, and header badges
        master_fd, slave_fd = pty.openpty()
        out_stream = io.StringIO()
        badges_state: List[str] = []
        paste_events: List[str] = []

        def _on_ctrl_v() -> Dict[str, Any]:
            att = plato_vision.normalize_image_file(clip_img, detail_tier="medium", source_kind="clipboard")
            b = att.badge(len(badges_state) + 1)
            badges_state.append(b)
            return {"notice": f"[clipboard] {b}"}

        def _on_paste(p_txt: str) -> Dict[str, Any]:
            paste_events.append(p_txt)
            if p_txt == "":
                return {"handled": True, **_on_ctrl_v()}
            paths = plato_vision.extract_drag_and_drop_paths(p_txt, self.ws)
            if paths:
                att = plato_vision.normalize_image_file(paths[0], detail_tier="medium", source_kind="drag_drop")
                b = att.badge(len(badges_state) + 1)
                badges_state.append(b)
                return {"handled": True, "notice": f"[dnd] {b}"}
            return {"handled": False}

        def _on_tab(buf: str, cur: int) -> Optional[Dict[str, Any]]:
            nb, nc, ms = plato_vision.complete_at_path_token(buf, cur, self.ws)
            return {"buf": nb, "cursor": nc} if ms else None

        editor = plato_tui.InteractiveLineEditor(fd=slave_fd, stream=out_stream)
        result_holder: List[str] = []

        def _run_ed() -> None:
            result_holder.append(
                editor.readline(
                    "> ",
                    on_ctrl_v=_on_ctrl_v,
                    on_paste=_on_paste,
                    on_tab=_on_tab,
                    get_header_lines=lambda: ["  ".join(badges_state)] if badges_state else [],
                )
            )

        t = threading.Thread(target=_run_ed, daemon=True)
        t.start()
        try:
            # Wait for RawTerminalGuard + initial prompt render before typing
            deadline_ready = time.monotonic() + 2.0
            while "> " not in out_stream.getvalue() and time.monotonic() < deadline_ready:
                time.sleep(0.01)
            # 1) Ctrl+V (0x16) -> clipboard badge #1
            os.write(master_fd, b"\x16")
            time.sleep(0.15)
            # 2) Empty bracketed paste (Cmd+V image) -> clipboard badge #2
            os.write(master_fd, b"\x1b[200~\x1b[201~")
            time.sleep(0.15)
            # 3) Bracketed paste drag-and-drop file:// URI -> DnD badge #3 (no shell clutter in prompt!)
            os.write(master_fd, f"\x1b[200~{uri_img}\x1b[201~".encode("utf-8"))
            time.sleep(0.15)
            # 4) Plain text bracketed paste -> inserted verbatim!
            os.write(master_fd, b"\x1b[200~describe @clip\x1b[201~")
            time.sleep(0.15)
            # 5) Tab completion on @clip -> @clipboard_src.png + Enter
            os.write(master_fd, b"\x09")
            time.sleep(0.10)
            os.write(master_fd, b"\r")
            t.join(timeout=5.0)
        finally:
            os.close(master_fd)
            os.close(slave_fd)

        self.assertFalse(t.is_alive())
        self.assertEqual(len(badges_state), 3)
        self.assertEqual(result_holder[0], "describe @clipboard_src.png")
        rendered_pty = out_stream.getvalue()
        self.assertIn("[Image #1:", rendered_pty)
        self.assertIn("[Image #3: My Screenshot 2026.png", rendered_pty)


# ---------------------------------------------------------------------------
# V-5, V-6, V-7: Wire Transport Proxy, Agent Tool Reads, 4-Image Eviction,
#                2.0 MiB Cap, llama.cpp Separators, Esc, /clear, /resume
# ---------------------------------------------------------------------------

class TestFS025TransportEvictionToolReadsV5V6V7(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.home),
                "PLATODOOM_CONFIG_DIR": str(self.home),
                "PLATODOOM_RESPONSE_CACHE": "0",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_v5_agent_read_tool_tier_alignment_and_repeat_read_high_upgrade(self) -> None:
        ui_img = _make_retina_png(self.ws / "ui_check.png", size=(2400, 1500))
        high_att = plato_vision.normalize_image_file(ui_img, detail_tier="high")
        ledger = plato_vision.VisionImageLedger()

        # Simulate omp's first `read` tool result (omp resizes at 1568px; proxy aligns to session 'low' = 672px)
        payload_1 = {
            "model": "qwen3.8-27b",
            "messages": [
                {"role": "user", "content": "Inspect ./ui_check.png"},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"id": "call_1", "type": "function", "function": {"name": "read", "arguments": json.dumps({"path": str(ui_img)})}}
                    ],
                },
                {"role": "tool", "tool_call_id": "call_1", "content": "Read image file [image/png]"},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Attached image(s) from tool result:"},
                        {"type": "image_url", "image_url": {"url": high_att.to_data_url()}},
                    ],
                },
            ],
        }
        rewritten_1, _ = plato_vision.enforce_outbound_multimodal_policy(
            payload_1,
            vision_enabled=True,
            detail_tier="low",
            image_ledger=ledger,
        )
        url_1 = rewritten_1["messages"][3]["content"][1]["image_url"]["url"]
        _, b64_1 = url_1.split(",", 1)
        w1, h1 = plato_vision.read_raster_header_dimensions(base64.b64decode(b64_1))
        self.assertLessEqual(max(w1, h1), 672)

        # Second read (`call_2`) of the SAME image path auto-upgrades to `high` (1568 px) for fine text!
        payload_2 = {
            "model": "qwen3.8-27b",
            "messages": [
                *payload_1["messages"],
                {
                    "role": "assistant",
                    "content": "Text is small; re-reading for high detail.",
                    "tool_calls": [
                        {"id": "call_2", "type": "function", "function": {"name": "read", "arguments": json.dumps({"path": str(ui_img)})}}
                    ],
                },
                {"role": "tool", "tool_call_id": "call_2", "content": "Read image file [image/png]"},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Attached image(s) from tool result:"},
                        {"type": "image_url", "image_url": {"url": high_att.to_data_url()}},
                    ],
                },
            ],
        }
        rewritten_2, _ = plato_vision.enforce_outbound_multimodal_policy(
            payload_2,
            vision_enabled=True,
            detail_tier="low",
            image_ledger=ledger,
        )
        url_2 = rewritten_2["messages"][6]["content"][1]["image_url"]["url"]
        _, b64_2 = url_2.split(",", 1)
        w2, h2 = plato_vision.read_raster_header_dimensions(base64.b64decode(b64_2))
        self.assertGreater(max(w2, h2), 672)
        self.assertLessEqual(max(w2, h2), 1568)

    def test_v6_six_turn_eviction_stubs_proxy_roundtrip_clear_and_resume(self) -> None:
        srv = LoopbackMultimodalServer(model_id="qwen3.8-27b", vision=True, engine="vllm")
        srv.start()
        ledger = plato_vision.VisionImageLedger()
        proxy = plato_vision.LocalVisionTransportProxy(
            srv.base_url,
            api_key="test-key",
            vision_enabled=True,
            detail_tier="medium",
            active_image_budget=4,
            image_ledger=ledger,
        )
        proxy_url = proxy.start()
        try:
            msgs: List[Dict[str, Any]] = []
            atts: List[plato_vision.NormalizedImageAttachment] = []
            for turn in range(1, 7):
                p = _make_retina_png(
                    self.ws / f"screen_{turn:02d}.png",
                    size=(2880, 1800),
                    color=((turn * 35) % 255, (turn * 55) % 255, 140, 255),
                    label_stripe=turn,
                )
                att = plato_vision.normalize_image_file(p, detail_tier="medium")
                atts.append(att)
                ledger.register(att.to_history_record(turn_index=turn))
                msgs.append(
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"Inspect turn {turn} screenshot"},
                            {"type": "image_url", "image_url": {"url": att.to_data_url()}},
                        ],
                    }
                )
                req = urllib.request.Request(
                    f"{proxy_url}/chat/completions",
                    data=json.dumps({"model": "qwen3.8-27b", "messages": msgs, "stream": False}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer test-key"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10.0) as resp:
                    self.assertEqual(resp.status, 200)
                    r_json = json.loads(resp.read().decode("utf-8"))
                msgs.append({"role": "assistant", "content": f"Finding from turn {turn}: {r_json['choices'][0]['message']['content']}"})

            # Inspect Turn 5 and Turn 6 payloads received by upstream loopback server
            for turn_idx, expected_evicted in ((4, ["screen_01.png"]), (5, ["screen_01.png", "screen_02.png"])):
                upstream_payload = srv.recorded_requests[turn_idx]
                live_imgs = []
                total_b64 = 0
                all_texts = []
                for m in upstream_payload["messages"]:
                    c = m.get("content")
                    if isinstance(c, str):
                        all_texts.append(c)
                    elif isinstance(c, list):
                        for p in c:
                            if p.get("type") == "image_url":
                                live_imgs.append(p)
                                total_b64 += len(p["image_url"]["url"].split(",", 1)[1])
                            elif p.get("type") == "text":
                                all_texts.append(p.get("text", ""))
                self.assertLessEqual(len(live_imgs), 4)
                self.assertEqual(len(live_imgs), 4)
                self.assertLessEqual(total_b64, plato_vision.MAX_REQUEST_IMAGE_B64_BYTES)
                joined = "\n".join(all_texts)
                for ev_name in expected_evicted:
                    self.assertIn("[Image previously inspected and evicted from active pixel buffer:", joined)
                    self.assertIn(ev_name, joined)
                    self.assertIn("2880×1800 ->", joined)
                # 100% of prior assistant findings remain intact
                for prev_t in range(1, turn_idx + 1):
                    self.assertIn(f"Finding from turn {prev_t}:", joined)

            # Verify byte-cap eviction when images exceed max_request_image_b64_bytes even with <= 4 images
            three_imgs_b64 = sum(a.b64_bytes for a in atts[-3:])
            tight_cap = max(2048, three_imgs_b64 - 512)
            tiny_cap_payload, tiny_stats = plato_vision.enforce_outbound_multimodal_policy(
                {"model": "qwen3.8-27b", "messages": msgs[-6:]},
                vision_enabled=True,
                detail_tier="medium",
                active_image_budget=4,
                max_request_image_b64_bytes=tight_cap,
                image_ledger=ledger,
            )
            self.assertLessEqual(tiny_stats["total_b64_bytes"], tight_cap)
            self.assertGreaterEqual(tiny_stats["evicted_images"], 1)

            # Verify session persistence (zero raw base64 on disk!), /clear, and /resume after temp file deletion
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=self.ws,
                endpoint_url=srv.base_url,
                bearer_token="test-key",
                enable_vision=True,
                auto_attach_warm=False,
                no_colab=True,
            )
            sess.warm_vision_enabled = True
            temp_clip = sess.vision_cache_dir / "clipboard_001.png"
            shutil.copy2(self.ws / "screen_01.png", temp_clip)
            att_c = sess.attach_image(temp_clip, source_kind="clipboard")
            rec_c = att_c.to_history_record(turn_index=1)
            sess._vision_image_ledger.register(rec_c)
            sess.messages.append({"role": "user", "content": "Inspect clipboard screenshot", "attachments": [rec_c.to_dict()]})
            sess.messages.append({"role": "assistant", "content": "Saw blue grid."})
            sess.save_state()

            # Zero raw base64 bloat in messages.json or session.json
            raw_msgs_disk = (sess.session_dir / "messages.json").read_text(encoding="utf-8")
            raw_sess_disk = (sess.session_dir / "session.json").read_text(encoding="utf-8")
            self.assertNotIn("data:image/", raw_msgs_disk)
            self.assertNotIn(att_c.b64_data[:64], raw_msgs_disk)
            self.assertIn("image_history_index", raw_sess_disk)
            saved_slug = sess.session_slug

            # /clear clears pending attachments, temp cache, ledger, while preserving warm Vision-ON GPU!
            clr = sess.clear_conversation()
            self.assertTrue(clr["ok"])
            self.assertEqual(len(sess.pending_attachments), 0)
            self.assertEqual(len(sess._vision_image_ledger.records), 0)
            self.assertFalse(temp_clip.exists())
            self.assertEqual(sess.endpoint_url, srv.base_url)
            self.assertTrue(sess.warm_vision_enabled)

            # /resume loads saved conversation cleanly EVEN AFTER temporary clipboard file was deleted!
            resumed = sess.resume_conversation(saved_slug, human_only=False)
            self.assertTrue(resumed["ok"])
            self.assertEqual(len(sess._vision_image_ledger.records), 1)
            hist_text = plato_vision.extract_message_text_for_history(sess.messages[1])
            self.assertIn("clipboard_001.png", hist_text)
        finally:
            proxy.close()
            srv.close()

    def test_v7_llama_cpp_multi_image_separators_idempotency_tool_array_and_vision_off_400(self) -> None:
        imgs = [
            plato_vision.normalize_image_file(_make_retina_png(self.ws / f"view_{i}.png", size=(500, 400), label_stripe=i))
            for i in range(1, 4)
        ]
        ledger = plato_vision.VisionImageLedger()
        for idx, att in enumerate(imgs, 1):
            ledger.register(att.to_history_record(turn_index=1))

        payload = {
            "model": "qwen3.8-27b",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Count and compare all 3 views"},
                        {"type": "image_url", "image_url": {"url": imgs[0].to_data_url()}},
                        {"type": "image_url", "image_url": {"url": imgs[1].to_data_url()}},
                        {"type": "image_url", "image_url": {"url": imgs[2].to_data_url()}},
                    ],
                },
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{"id": "tc_1", "type": "function", "function": {"name": "read", "arguments": "{}"}}],
                },
                {
                    "role": "tool",
                    "tool_call_id": "tc_1",
                    "content": [
                        {"type": "text", "text": "Tool screenshot:"},
                        {"type": "image_url", "image_url": {"url": imgs[0].to_data_url()}},
                        {"type": "image_url", "image_url": {"url": imgs[1].to_data_url()}},
                    ],
                },
            ],
        }
        # 1) Local proxy enforcer inserts ordinal+filename separators
        rewritten, stats = plato_vision.enforce_outbound_multimodal_policy(
            payload,
            vision_enabled=True,
            active_image_budget=6,
            image_ledger=ledger,
            engine="llama.cpp",
        )
        self.assertEqual(stats["separators_inserted"], 5)
        user_parts = rewritten["messages"][0]["content"]
        sep_texts = [p["text"] for p in user_parts if p.get("type") == "text"]
        self.assertIn("Image 1 (view_1.png):", sep_texts)
        self.assertIn("Image 2 (view_2.png):", sep_texts)
        self.assertIn("Image 3 (view_3.png):", sep_texts)

        # 2) Passing through colab_server normalizer for llama.cpp is idempotent (zero double-labeling!)
        #    AND preserves structured multimodal role: "tool" array (no json.dumps corruption!)
        norm_msgs = plato_colab_server._normalize_chat_messages_roles_and_content(
            rewritten["messages"],
            max_images_per_prompt=8,
            engine="llama.cpp",
        )
        norm_user_seps = [p["text"] for p in norm_msgs[0]["content"] if p.get("type") == "text" and p["text"].startswith("Image ")]
        self.assertEqual(norm_user_seps, ["Image 1 (view_1.png):", "Image 2 (view_2.png):", "Image 3 (view_3.png):"])
        self.assertIsInstance(norm_msgs[2]["content"], list)
        self.assertEqual(sum(1 for p in norm_msgs[2]["content"] if p.get("type") == "image_url"), 2)

        # 3) Colab supervisor fails fast HTTP 400 when image arrives on a vision=False slot
        eng = plato_colab_server.BatchedQwen35ServingEngine(gpu_tier="A100", total_vram_gb=39.5)
        v_off_slot = plato_colab_server.EngineProcessSlot(
            alias="qwen3.8-27b",
            hf_repo_id="Qwen/Qwen3.8-27B",
            checkpoint_target="Qwen/Qwen3.8-27B",
            engine="vllm",
            port=19999,
            resolved_flags={"vision": False},
        )
        eng.loaded_models["qwen3.8-27b"] = plato_colab_server.LoadedModelSlot(
            alias="qwen3.8-27b",
            hf_repo_id="Qwen/Qwen3.8-27B",
            checkpoint_id="Qwen/Qwen3.8-27B",
            engine="vllm",
            vllm_slot=v_off_slot,
            upstream_host="127.0.0.1",
            upstream_port=19999,
        )
        eng.active_model_alias = "qwen3.8-27b"
        with self.assertRaises(plato_colab_server._UpstreamHTTPStatusError) as cm:
            eng.handle_chat_completion(payload)
        self.assertEqual(cm.exception.status_code, 400)
        self.assertEqual(cm.exception.payload["error"]["code"], "vision_disabled")

    def test_v5_live_omp_rpc_multimodal_roundtrip(self) -> None:
        if not shutil.which("omp"):
            self.skipTest("omp binary not installed on PATH")
        ui_img = _make_retina_png(self.ws / "live_omp_check.png", size=(640, 400))
        att = plato_vision.normalize_image_file(ui_img, detail_tier="medium")
        srv = LoopbackMultimodalServer(model_id="qwen3.8-27b", vision=True, engine="vllm")
        srv.start()
        try:
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=self.ws,
                endpoint_url=srv.base_url,
                bearer_token="test-key",
                enable_vision=True,
                auto_attach_warm=False,
                no_colab=True,
            )
            sess.warm_vision_enabled = True
            res = sess.run_turn(
                "Describe the attached image briefly.",
                images=[att],
                max_time_sec=30.0,
            )
            self.assertTrue(res["ok"], f"Live omp multimodal turn failed: {res}")
            self.assertIn("OBSERVED_IMAGES=1", res["response"])
            # Confirm loopback server received a genuine structured image_url data URI!
            self.assertGreaterEqual(len(srv.recorded_requests), 1)
            found_img = False
            for req in srv.recorded_requests:
                for m in req.get("messages") or []:
                    if isinstance(m.get("content"), list):
                        for p in m["content"]:
                            if isinstance(p, dict) and p.get("type") == "image_url" and str((p.get("image_url") or {}).get("url", "")).startswith("data:image/"):
                                found_img = True
            self.assertTrue(found_img, f"Expected structured image_url data URI in upstream request: {srv.recorded_requests}")
        finally:
            try:
                sess.close_omp_rpc_session()
            except Exception:
                pass
            srv.close()


# ---------------------------------------------------------------------------
# V-8, V-9, V-10, V-11: Guardrails, Cache Parity, All 8 Models & Invalid Inputs
# ---------------------------------------------------------------------------

class TestFS025GuardrailsCacheAndAll8ModelsV8V9V10V11(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.home),
                "PLATODOOM_CONFIG_DIR": str(self.home),
                "PLATODOOM_RESPONSE_CACHE": "0",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_v8_guardrails_interactive_3way_oneshot_and_text_only_model(self) -> None:
        img_p = _make_retina_png(self.ws / "bug.png", size=(480, 320))

        # 1) Text-only model with --vision or --image rejects locally in < 1.0 s
        t0 = time.perf_counter()
        err_buf = io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=self.ws), contextlib.redirect_stderr(err_buf):
            rc = plato_cli.main(["-m", "qwen-14b", "--vision", "-p", "hi"])
        self.assertEqual(rc, 1)
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertIn("qwen3.8-27b", err_buf.getvalue())
        self.assertIn("qwen4-obliteratus-35b", err_buf.getvalue())

        # 2) Non-interactive -p with --image while Vision OFF fails fast < 1.0 s (zero silent image drops!)
        t1 = time.perf_counter()
        out_json = io.StringIO()
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws),
            mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
            contextlib.redirect_stdout(out_json),
        ):
            rc2 = plato_cli.main(["-m", "qwen3.8-27b", "--no-vision", "-i", str(img_p), "-p", "describe", "--json"])
        self.assertEqual(rc2, 1)
        self.assertLess(time.perf_counter() - t1, 1.0)
        parsed_err = json.loads(out_json.getvalue())
        self.assertEqual(parsed_err["code"], "vision_disabled")

        # 3) Interactive REPL Vision-OFF 3-way guardrail: option 2 (cancel keeping attachments), option 3 (text-only), option 1 (enable & send)
        srv = LoopbackMultimodalServer(model_id="qwen3.8-27b", vision=False, engine="vllm")
        srv.start()
        try:
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=self.ws,
                endpoint_url=srv.base_url,
                bearer_token="test-key",
                gpu_tier="A100",
                vram_total_gb=39.5,
                enable_vision=False,
                auto_attach_warm=False,
                no_colab=True,
            )
            sess.warm_vision_enabled = False
            sess.attach_image(img_p)

            turn_calls: List[Dict[str, Any]] = []

            def _fake_turn(user_prompt: str, **kw: Any) -> Dict[str, Any]:
                turn_calls.append({"prompt": user_prompt, "images": kw.get("images")})
                return {"ok": True, "response": "DONE"}

            # Option 2 (Cancel) -> keeps pending attachment, 0 turns run
            with mock.patch.object(sess, "run_turn", side_effect=_fake_turn):
                in_cancel = iter(["inspect attached", "2", "/exit"])
                plato_repl.run_interactive_repl(sess, input_fn=lambda _p: next(in_cancel), output_fn=lambda _s: None)
            self.assertEqual(len(turn_calls), 0)
            self.assertEqual(len(sess.pending_attachments), 1)

            # Option 3 (Send text-only) -> strips images and runs text-only
            with mock.patch.object(sess, "run_turn", side_effect=_fake_turn):
                in_txt = iter(["inspect attached", "3", "/exit"])
                plato_repl.run_interactive_repl(sess, input_fn=lambda _p: next(in_txt), output_fn=lambda _s: None)
            self.assertEqual(len(turn_calls), 1)
            self.assertIsNone(turn_calls[0]["images"])
            self.assertEqual(len(sess.pending_attachments), 0)

            # Option 1 (Enable Vision ON & send) -> reloads Vision ON, sends turn WITH image!
            sess.attach_image(img_p)
            with mock.patch.object(sess, "run_turn", side_effect=_fake_turn):
                in_en = iter(["inspect attached", "1", "/exit"])
                plato_repl.run_interactive_repl(sess, input_fn=lambda _p: next(in_en), output_fn=lambda _s: None)
            self.assertEqual(len(turn_calls), 2)
            self.assertTrue(sess.warm_vision_enabled)
            self.assertEqual(len(turn_calls[1]["images"]), 1)
        finally:
            srv.close()

    def test_v9_cache_validation_parity_relative_mmproj_and_stack_vision_forwarding(self) -> None:
        # 1) Text-only GGUF cache (missing mmproj*.gguf) fails fast when require_mmproj=True
        gguf_dir = self.ws / "cached_gguf"
        gguf_dir.mkdir()
        (gguf_dir / "Qwen3.8-27B-Q4_K_M.gguf").write_bytes(b"GGUF" + b"\x00" * 1024)
        ok_txt, _ = plato_colab_server._verify_checkpoint_files_fast(gguf_dir, expected_engine="llama.cpp", require_mmproj=False)
        ok_vis, reason_vis = plato_colab_server._verify_checkpoint_files_fast(gguf_dir, expected_engine="llama.cpp", require_mmproj=True)
        self.assertTrue(ok_txt)
        self.assertFalse(ok_vis)
        self.assertIn("mmproj", str(reason_vis))

        # 2) Text-only vLLM cache (missing preprocessor_config.json) fails when require_preprocessor_config=True
        vllm_dir = self.ws / "cached_vllm"
        vllm_dir.mkdir()
        (vllm_dir / "config.json").write_text('{"model_type": "qwen3_5"}', encoding="utf-8")
        (vllm_dir / "tokenizer.json").write_text("{}", encoding="utf-8")
        (vllm_dir / "model.safetensors").write_bytes(b"ST" * 64)
        ok_v_txt, _ = plato_colab_server._verify_checkpoint_files_fast(vllm_dir, expected_engine="vllm", require_preprocessor_config=False)
        ok_v_vis, reason_v = plato_colab_server._verify_checkpoint_files_fast(vllm_dir, expected_engine="vllm", require_preprocessor_config=True)
        self.assertTrue(ok_v_txt)
        self.assertFalse(ok_v_vis)
        self.assertIn("preprocessor_config.json", str(reason_v))

        # 3) Cell 3 fast Drive upgrade: text-only Drive GGUF + Vision ON fetches ONLY missing mmproj without redownloading GGUF!
        c3_src = pcs._build_cell3_dual_source_code("testslug", "")
        c3_ns: Dict[str, Any] = {}
        exec(compile(c3_src, "cell3_test.py", "exec"), c3_ns)
        drive_root = self.ws / "fake_drive"
        drive_repo = drive_root / "unsloth--Qwen3.8-27B-GGUF"
        drive_repo.mkdir(parents=True)
        drv_gguf = drive_repo / "Qwen3.8-27B-Q4_K_M.gguf"
        drv_gguf.write_bytes(b"GGUF" + b"\x00" * 1024)
        c3_ns["GDRIVE_MODELS_DIR"] = str(drive_root)
        dl_calls: List[Dict[str, Any]] = []

        def _fake_snap(**kw: Any) -> str:
            dl_calls.append(kw)
            ld = Path(kw["local_dir"])
            ld.mkdir(parents=True, exist_ok=True)
            (ld / "mmproj-F16.gguf").write_bytes(b"GGUF" + b"\x00" * 512)
            return str(ld)

        local_base = self.ws / "content_models"
        with mock.patch.dict(os.environ, {"SANDCASTLE_VLLM_ENABLE_VISION": "1"}):
            res_ckpt = c3_ns["download_model_for_colab_cell3"](
                "qwen3.8-27b",
                base_dir=str(local_base),
                snapshot_download_fn=_fake_snap,
                hf_repo_id_override="unsloth/Qwen3.8-27B-GGUF",
                engine="llama.cpp",
                gguf_file="Qwen3.8-27B-Q4_K_M.gguf",
                mmproj_file="mmproj-F16.gguf",
            )
        self.assertEqual(Path(res_ckpt).resolve(), drv_gguf.resolve())
        self.assertEqual(len(dl_calls), 1)
        self.assertIn("mmproj-F16.gguf", dl_calls[0]["allow_patterns"])
        self.assertNotIn("Qwen3.8-27B-Q4_K_M.gguf", dl_calls[0]["allow_patterns"])
        self.assertTrue(Path(c3_ns["ACTIVE_MMPROJ_PATH"]).is_file())

        # 4) build_llama_server_args resolves relative bare mmproj filename cleanly
        (gguf_dir / "mmproj-F16.gguf").write_bytes(b"GGUF" + b"\x00" * 512)
        built = plato_colab_server.build_llama_server_args(
            model_alias="qwen3.8-27b",
            checkpoint_target=str(gguf_dir),
            enable_vision=True,
            mmproj_path="mmproj-F16.gguf",
            llama_server_bin="/usr/bin/true",
        )
        self.assertIn("--mmproj", built["argv"])
        mm_idx = built["argv"].index("--mmproj")
        self.assertTrue(Path(built["argv"][mm_idx + 1]).is_file())

        # 5) Multi-model stack load propagates per-slot vision=True into LoadedModelSlot!
        spawned_slots: List[Dict[str, Any]] = []

        def _fake_spawner(**kw: Any) -> plato_colab_server.EngineProcessSlot:
            spawned_slots.append(kw)
            return plato_colab_server.EngineProcessSlot(
                alias=kw["model_alias"],
                hf_repo_id=kw["hf_repo_id"],
                checkpoint_target=kw["checkpoint_target"],
                engine="vllm",
                port=int(kw["port"]),
                resolved_flags={"vision": bool(kw.get("enable_vision"))},
                max_model_len=32768,
                active_context_length=32768,
            )

        eng = plato_colab_server.BatchedQwen35ServingEngine(
            gpu_tier="A100-80GB",
            total_vram_gb=79.25,
            vllm_spawner=_fake_spawner,
            catalog_payload=plato_catalog.export_colab_catalog_payload(),
        )
        stack_res = eng.load_model_stack(
            [
                {"alias": "qwen-9b", "agent_count": 1, "enable_vision": True},
                {"alias": "qwen-14b", "agent_count": 1, "enable_vision": False},
            ],
            hardware_tier="A100-80GB",
        )
        self.assertTrue(stack_res["ok"], stack_res)
        self.assertTrue(eng.loaded_models["qwen-9b"].vision)
        self.assertFalse(eng.loaded_models["qwen-14b"].vision)

    def test_v10_all_8_vision_models_routing_and_obliteratus_mmproj_truth(self) -> None:
        cat_payload = plato_catalog.export_colab_catalog_payload()
        hw_a100 = {"gpu_tier": "A100", "vram_total_gib": 39.5, "host_ram_available_gib": 77.8, "disk_free_gib": 180.0}
        hw_t4 = {"gpu_tier": "T4", "vram_total_gib": 15.0, "host_ram_available_gib": 45.0, "disk_free_gib": 100.0}

        # qwen4-obliteratus-35b on A100-40GB:
        #   - auto + vision=True -> vllm MXFP4_ONLINE (NEVER projector-less GGUF!)
        #   - llama.cpp + vision=True -> fail fast < 1.0 s code="missing_mmproj"
        #   - auto + vision=False -> llama.cpp Q4_K_M preserved
        t0 = time.perf_counter()
        c_auto_vis = plato_catalog.select_engine_and_artifact("qwen4-obliteratus-35b", gpu_tier="A100", enable_vision=True)
        c_llama_vis = plato_catalog.select_engine_and_artifact("qwen4-obliteratus-35b", gpu_tier="A100", engine_preference="llama.cpp", enable_vision=True)
        c_auto_txt = plato_catalog.select_engine_and_artifact("qwen4-obliteratus-35b", gpu_tier="A100", enable_vision=False)
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertTrue(c_auto_vis["compatible"])
        self.assertEqual(c_auto_vis["engine"], "vllm")
        self.assertEqual(c_auto_vis["selected_precision"], "MXFP4_ONLINE")
        self.assertFalse(c_llama_vis["compatible"])
        self.assertEqual(c_llama_vis["code"], "missing_mmproj")
        self.assertTrue(c_auto_txt["compatible"])
        self.assertEqual(c_auto_txt["engine"], "llama.cpp")

        # Colab server router agrees 100%
        s_auto_vis = plato_colab_server.select_colab_engine_and_artifact("qwen4-obliteratus-35b", hardware=hw_a100, enable_vision=True, catalog_payload=cat_payload)
        s_llama_vis = plato_colab_server.select_colab_engine_and_artifact("qwen4-obliteratus-35b", hardware=hw_a100, engine_preference="llama.cpp", enable_vision=True, catalog_payload=cat_payload)
        s_text_only = plato_colab_server.select_colab_engine_and_artifact("qwen-14b", hardware=hw_t4, enable_vision=True, catalog_payload=cat_payload)
        self.assertTrue(s_auto_vis["ok"])
        self.assertEqual(s_auto_vis["engine"], "vllm")
        self.assertEqual(s_auto_vis["precision"], "MXFP4_ONLINE")
        self.assertFalse(s_llama_vis["ok"])
        self.assertEqual(s_llama_vis["code"], "missing_mmproj")
        self.assertEqual(s_llama_vis["http_status"], 400)
        self.assertFalse(s_text_only["ok"])
        self.assertEqual(s_text_only["code"], "vision_unsupported_model")

        # Spec 024 Issue #7 consistency: T4 hybrid llama.cpp Vision for models with verified mmproj
        for t4_vis_model in ("qwen3.8-27b", "qwen-27b", "qwen-35b-moe"):
            r = plato_catalog.select_engine_and_artifact(t4_vis_model, gpu_tier="T4", enable_vision=True)
            self.assertTrue(r["compatible"], f"{t4_vis_model} on T4: {r}")
            self.assertEqual(r["engine"], "llama.cpp")
            self.assertTrue(bool((r.get("gguf_artifact") or {}).get("mmproj_filename")))
        r_122 = plato_catalog.select_engine_and_artifact("qwen-122b-moe", gpu_tier="A100", enable_vision=True)
        self.assertTrue(r_122["compatible"])
        self.assertEqual(r_122["engine"], "llama.cpp")
        self.assertTrue(bool((r_122.get("gguf_artifact") or {}).get("mmproj_filename")))

        # CLI pre-boot < 1.0 s rejection on --engine llama.cpp --vision for qwen4-obliteratus-35b
        t_cli = time.perf_counter()
        err_cli = io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=self.ws), contextlib.redirect_stderr(err_cli):
            rc_cli = plato_cli.main(["-m", "qwen4-obliteratus-35b", "-g", "A100", "--engine", "llama.cpp", "--vision", "-p", "hi"])
        self.assertEqual(rc_cli, 1)
        self.assertLess(time.perf_counter() - t_cli, 1.0)
        self.assertIn("mmproj", err_cli.getvalue().lower())

    def test_v11_magic_byte_rejections_and_non_file_at_token_hygiene(self) -> None:
        spoof_png = self.ws / "spoof.png"
        spoof_png.write_text("actually plain text, not png", encoding="utf-8")
        empty_png = self.ws / "empty.png"
        empty_png.write_bytes(b"")
        trunc_png = self.ws / "trunc.png"
        trunc_png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
        pdf_f = self.ws / "doc.pdf"
        pdf_f.write_bytes(b"%PDF-1.7\n...")
        svg_f = self.ws / "vec.svg"
        svg_f.write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
        mp4_f = self.ws / "clip.mp4"
        mp4_f.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
        oversize_png = self.ws / "huge.png"
        with oversize_png.open("wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n")
            fh.seek(51 * 1024 * 1024)
            fh.write(b"\x00")

        for bad_path in (spoof_png, empty_png, trunc_png, pdf_f, svg_f, mp4_f, oversize_png, self.ws / "missing.png"):
            t0 = time.perf_counter()
            with self.assertRaises(plato_vision.VisionImageValidationError, msg=f"Expected failure for {bad_path.name}"):
                plato_vision.normalize_image_file(bad_path)
            self.assertLess(time.perf_counter() - t0, 0.2)

        # Non-file @ tokens (emails, handles, decorators) produce 0 errors & 0 attachments
        readme = self.ws / "notes.md"
        readme.write_text("# Notes\n", encoding="utf-8")
        parsed = plato_vision.parse_at_mentions(
            "Email user@example.com, cc @poteto, check @dataclass and @pytest.mark.skip plus @notes.md",
            self.ws,
        )
        self.assertEqual(parsed.rejected_errors, [])
        self.assertEqual(parsed.image_paths, [])
        self.assertEqual(parsed.text_file_refs, [readme.resolve()])

        # Missing/spoofed @ mentions fail fast in < 100 ms
        t_m = time.perf_counter()
        parsed_bad = plato_vision.parse_at_mentions("Look at @missing.png and @spoof.png and @doc.pdf", self.ws)
        self.assertLess(time.perf_counter() - t_m, 0.1)
        self.assertEqual(len(parsed_bad.rejected_errors), 3)


if __name__ == "__main__":
    unittest.main()
