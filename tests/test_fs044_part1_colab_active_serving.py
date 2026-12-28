#!/usr/bin/env python3
"""
Live runtime & integration verification suite for FS-044 Part 1 of 6:
- Port-8000 Supervisor live inference telemetry (`last_inference_activity_at`, `total_inference_requests`,
  `input_modalities`, `backend_alive`, `tunnel_alive`, `shutdown_requested` / `shutting_down`).
- Cell 6 immediate `PLATODOOM_COLAB_READY_JSON` flush (`<= 5.0s`), active foreground supervision loop,
  strictly bounded DOM output (`O(1)` IPython DisplayHandle & capped stdout fallback), and all 4
  deterministic `<= 5.0s` exits (`KeyboardInterrupt`, remote `/v1/internal/shutdown`, permanent backend
  death, optional operator idle ceiling) + single-shot opt-out.
- Policy compliance (`P-01` zero `MouseEvent`/DOM spoofing), non-blocking headless Selenium readiness (`P-03`),
  and structured terminal cold-boot error classification (`COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`,
  `COLAB_AUTH_EXPIRED`).
- Setup-time standard `vLLM` `--max-model-len auto / -1` verification & alignment (Cell 2 + supervisor).
- Manual Launch operator guidance (Cell 6 + Colab Pro+ Background execution) & live `input_modalities` persistence.
- Canonical `notebooks/serve_sandcastle_vllm.ipynb` byte-identity & AST validity.
"""

from __future__ import annotations

import ast
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation import colab_server as cs
from platodoom import catalog as plato_catalog
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from scripts import provision_colab_serving as pcs


class _ThreadSafeCaptureStream:
    """Thread-safe stdout capture buffer allowing live polling while Cell 6 runs in a worker thread."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._chunks: List[str] = []

    def write(self, s: str) -> int:
        with self._lock:
            self._chunks.append(str(s))
        return len(s)

    def flush(self) -> None:
        return None

    def getvalue(self) -> str:
        with self._lock:
            return "".join(self._chunks)


def _write_fake_vllm_script(path: Path, *, supports_auto: bool) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if supports_auto:
        help_body = (
            "usage: vllm serve model_tag [options]\n"
            "  --max-model-len MAX_MODEL_LEN\n"
            "                        Model context length. Pass 'auto' or -1 to auto-derive from available KV cache.\n"
            "  --gpu-memory-utilization GPU_MEMORY_UTILIZATION\n"
            "                        Fraction of GPU memory.\n"
        )
    else:
        help_body = (
            "usage: vllm serve model_tag [options]\n"
            "  --max-model-len MAX_MODEL_LEN\n"
            "                        Model context length integer value.\n"
            "  --gpu-memory-utilization GPU_MEMORY_UTILIZATION\n"
            "                        Fraction of GPU memory.\n"
        )
    script = (
        "#!/bin/sh\n"
        'if [ "$1" = "serve" ] && [ "$2" = "--help" ]; then\n'
        f"cat <<'EOF'\n{help_body}EOF\n"
        "exit 0\n"
        "fi\n"
        'if [ "$1" = "download-kernels" ]; then\n'
        "echo downloaded-kernels\n"
        "exit 0\n"
        "fi\n"
        "exit 0\n"
    )
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class _MockUpstreamOpenAIHandler(BaseHTTPRequestHandler):
    """Minimal loopback OpenAI upstream supporting non-streaming and SSE streaming chat completions."""

    def log_message(self, *args: Any) -> None:
        pass

    def do_GET(self) -> None:
        if self.path.startswith("/health"):
            body = b'{"status":"ok"}'
            self.send_response(200)
        elif self.path.startswith("/v1/models"):
            body = json.dumps({"object": "list", "data": [{"id": "qwen3.8-27b", "max_model_len": 65536}]}).encode("utf-8")
            self.send_response(200)
        else:
            body = b"{}"
            self.send_response(404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        cl = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(cl) if cl > 0 else b"{}"
        payload = json.loads(raw.decode("utf-8"))
        if payload.get("stream"):
            chunk = {
                "id": "chatcmpl-stream-1",
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": {"content": "OK"}, "finish_reason": "stop"}],
            }
            sse = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(sse)))
            self.end_headers()
            self.wfile.write(sse)
            return
        resp = {
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "model": payload.get("model", "qwen3.8-27b"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "OK"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 4, "completion_tokens": 1, "total_tokens": 5},
        }
        body = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _start_live_supervisor_pair(
    *,
    bearer_token: str = "sk-plato-fs044-test",
    vision: bool = False,
    shutdown_hook: Optional[Any] = None,
) -> Tuple[ThreadingHTTPServer, ThreadingHTTPServer, cs.BatchedQwen35ServingEngine, str]:
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), _MockUpstreamOpenAIHandler)
    up_port = int(upstream.server_address[1])
    threading.Thread(target=upstream.serve_forever, daemon=True).start()

    engine = cs.BatchedQwen35ServingEngine(
        total_vram_gb=24.0,
        gpu_tier="L4",
        accelerator_name="NVIDIA L4",
        use_vllm_subprocess=True,
    )
    e_slot = cs.EngineProcessSlot(
        alias="qwen3.8-27b",
        hf_repo_id="Qwen/Qwen3.8-27B",
        checkpoint_target="/tmp/fake-gguf",
        checkpoint_id="/tmp/fake-gguf",
        engine="llama.cpp",
        memory_placement="hybrid_gpu_cpu_offload",
        precision="Q4_K_M",
        weights_gb=16.5,
        port=up_port,
        host="127.0.0.1",
        max_model_len=65536,
        active_context_length=65536,
        max_num_seqs=8,
        agent_count=1,
        process=None,
        healthy=True,
        resolved_flags={"vision": bool(vision)},
    )
    engine._bind_engine_process_slot(e_slot)

    sup_srv = cs.create_openai_http_server(
        engine=engine,
        host="127.0.0.1",
        port=0,
        bearer_token=bearer_token,
        require_auth=True,
        shutdown_hook=shutdown_hook,
    )
    sup_port = int(sup_srv.server_address[1])
    threading.Thread(target=sup_srv.serve_forever, daemon=True).start()
    return upstream, sup_srv, engine, f"http://127.0.0.1:{sup_port}"


class TestFS044Part1SupervisorTelemetryAndShutdown(unittest.TestCase):
    """Verifies live Port-8000 /health inference telemetry, tunnel liveness, input_modalities, and clean shutdown."""

    def test_health_inference_activity_tunnel_modalities_and_shutdown(self) -> None:
        token = "sk-plato-fs044-sup"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        hook_calls: List[Tuple[bool, str]] = []
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(
            bearer_token=token,
            vision=False,
            shutdown_hook=lambda unassign_rt, reason: hook_calls.append((unassign_rt, reason)),
        )
        try:
            # 1. Initial /health after _bind_engine_process_slot: zero inference requests, last_inference_activity_at=None
            r0 = requests.get(f"{origin}/health", headers=headers, timeout=5.0)
            self.assertEqual(r0.status_code, 200)
            h0 = r0.json()
            self.assertEqual(h0["status"], "ok")
            self.assertTrue(h0["loaded"])
            self.assertTrue(h0["backend_alive"])
            self.assertFalse(h0["vision"])
            self.assertEqual(h0["input_modalities"], ["text"])
            self.assertEqual(h0["total_inference_requests"], 0)
            self.assertIsNone(h0["last_inference_activity_at"])
            self.assertFalse(h0["shutdown_requested"])
            self.assertIsNone(h0["tunnel_alive"])

            # 2. Tunnel state registration reflects live O(1) probe state
            tun_state = {"alive": True}
            engine.set_tunnel_state(
                public_url="https://fs044-demo.trycloudflare.com",
                provider="cloudflared",
                probe_fn=lambda: tun_state["alive"],
            )
            h_t1 = requests.get(f"{origin}/health", headers=headers, timeout=5.0).json()
            self.assertTrue(h_t1["tunnel_alive"])
            self.assertEqual(h_t1["tunnel_url"], "https://fs044-demo.trycloudflare.com")
            self.assertEqual(h_t1["tunnel_provider"], "cloudflared")

            tun_state["alive"] = False
            h_t2 = requests.get(f"{origin}/health", headers=headers, timeout=5.0).json()
            self.assertFalse(h_t2["tunnel_alive"])

            # 3. Vision truthfulness propagates into /health input_modalities
            engine.loaded_models["qwen3.8-27b"].vllm_slot.resolved_flags["vision"] = True
            h_v = requests.get(f"{origin}/health", headers=headers, timeout=5.0).json()
            self.assertTrue(h_v["vision"])
            self.assertEqual(h_v["input_modalities"], ["text", "image"])

            # 4. Non-streaming chat completion increments total_inference_requests & advances last_inference_activity_at
            r_chat1 = requests.post(
                f"{origin}/v1/chat/completions",
                headers=headers,
                json={"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}], "stream": False},
                timeout=5.0,
            )
            self.assertEqual(r_chat1.status_code, 200)
            h1 = requests.get(f"{origin}/health", headers=headers, timeout=5.0).json()
            self.assertEqual(h1["total_inference_requests"], 1)
            self.assertEqual(h1["total_requests_served"], 1)
            self.assertIsInstance(h1["last_inference_activity_at"], float)
            t_inf_1 = float(h1["last_inference_activity_at"])

            # 5. Streaming SSE chat completion also increments total_inference_requests & advances timestamp
            time.sleep(0.02)
            r_chat2 = requests.post(
                f"{origin}/v1/chat/completions",
                headers=headers,
                json={"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}], "stream": True},
                timeout=5.0,
            )
            self.assertEqual(r_chat2.status_code, 200)
            self.assertIn("[DONE]", r_chat2.text)
            h2 = requests.get(f"{origin}/health", headers=headers, timeout=5.0).json()
            self.assertEqual(h2["total_inference_requests"], 2)
            self.assertGreaterEqual(float(h2["last_inference_activity_at"]), t_inf_1)

            # 6. Remote POST /v1/internal/shutdown signals _shutdown_event immediately & /health reports shutting_down (503)
            t_sd0 = time.monotonic()
            r_sd = requests.post(
                f"{origin}/v1/internal/shutdown",
                headers=headers,
                json={"reason": "operator_unassign", "unassign_runtime": False},
                timeout=5.0,
            )
            self.assertEqual(r_sd.status_code, 200)
            self.assertTrue(engine._shutdown_event.is_set())
            self.assertLess(time.monotonic() - t_sd0, 0.5)
            self.assertTrue(engine._shutdown_requested)
            self.assertEqual(engine._shutdown_reason, "operator_unassign")

            # Immediately inspect /health during the 0.3s shutdown grace window
            r_h_sd = requests.get(f"{origin}/health", headers=headers, timeout=2.0)
            self.assertEqual(r_h_sd.status_code, 503)
            h_sd = r_h_sd.json()
            self.assertEqual(h_sd["status"], "shutting_down")
            self.assertFalse(h_sd["loaded"])
            self.assertFalse(h_sd["backend_alive"])
            self.assertTrue(h_sd["shutdown_requested"])
            self.assertEqual(h_sd["shutdown_reason"], "operator_unassign")

            # Wait briefly for deferred shutdown_hook invocation
            deadline = time.monotonic() + 2.0
            while not hook_calls and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(hook_calls, [(False, "operator_unassign")])
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()


class TestFS044Part1Cell6SupervisionAndExits(unittest.TestCase):
    """Verifies Cell 6 readiness sentinel flush, O(1) bounded DOM output, and all 4 deterministic <= 5s exits."""

    def test_cell6_readiness_sentinel_flush_and_ipython_display_handle_bounded_dom(self) -> None:
        token = "sk-plato-c6-ipy"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)
        cell6_src = pcs._build_cell6_verification_code("")
        cap = _ThreadSafeCaptureStream()

        display_calls: List[Any] = []
        update_calls: List[Any] = []
        clear_output_calls: List[Any] = []

        class _FakeDisplayHandle:
            def update(self, obj: Any) -> None:
                update_calls.append(getattr(obj, "text", obj))

        class _FakePretty:
            def __init__(self, text: str) -> None:
                self.text = text

        fake_ipy_pkg = types.ModuleType("IPython")
        fake_ipy_disp = types.ModuleType("IPython.display")
        fake_ipy_disp.Pretty = _FakePretty  # type: ignore[attr-defined]
        fake_ipy_disp.display = lambda obj, **kw: (display_calls.append((getattr(obj, "text", obj), kw)), _FakeDisplayHandle())[1]  # type: ignore[attr-defined]
        fake_ipy_disp.clear_output = lambda *a, **kw: clear_output_calls.append((a, kw))  # type: ignore[attr-defined]
        fake_ipy_pkg.display = fake_ipy_disp  # type: ignore[attr-defined]

        ns: Dict[str, Any] = {
            "public_url": origin,
            "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
            "_engine": engine,
        }
        exc_box: List[BaseException] = []

        def _worker() -> None:
            try:
                with mock.patch.dict(sys.modules, {"IPython": fake_ipy_pkg, "IPython.display": fake_ipy_disp}), \
                     mock.patch.dict(
                         os.environ,
                         {
                             "SANDCASTLE_HEADLESS_SERVING": "1",
                             "PLATODOOM_TUNNEL_TOKEN": token,
                             "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                             "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                             "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "0.06",
                             "PLATODOOM_CELL6_HEARTBEAT_LOG_INTERVAL_SEC": "0.06",
                         },
                         clear=False,
                     ), \
                     mock.patch.object(sys, "stdout", cap):
                    exec(compile(cell6_src, "<cell6_ipy_test>", "exec"), ns)
            except BaseException as exc:  # pragma: no cover - surfaced via assertion
                exc_box.append(exc)

        try:
            t0 = time.monotonic()
            th = threading.Thread(target=_worker, daemon=True)
            th.start()

            # Sentinel MUST flush within <= 5.0s BEFORE the supervision loop finishes
            sentinel: Optional[Dict[str, Any]] = None
            while time.monotonic() - t0 < 5.0:
                sentinel = pcs.parse_readiness_sentinel(cap.getvalue())
                if sentinel is not None:
                    break
                time.sleep(0.02)
            flush_elapsed = time.monotonic() - t0
            self.assertIsNotNone(sentinel, f"Cell 6 did not flush PLATODOOM_COLAB_READY_JSON; stdout={cap.getvalue()!r}")
            self.assertLess(flush_elapsed, 5.0)
            assert sentinel is not None
            self.assertTrue(sentinel["ok"])
            self.assertEqual(sentinel["endpoint_url"], f"{origin}/v1")
            self.assertEqual(sentinel["model"], "qwen3.8-27b")
            self.assertEqual(sentinel["engine"], "llama.cpp")
            self.assertEqual(sentinel["gpu_tier"], "L4")
            self.assertEqual(sentinel["active_context_length"], 65536)
            self.assertFalse(sentinel["vision"])
            self.assertEqual(sentinel["input_modalities"], ["text"])
            self.assertTrue(sentinel["monitor_loop_starting"])

            # Wait for multiple monitor ticks + DisplayHandle updates
            wait_ticks_end = time.monotonic() + 3.0
            while time.monotonic() < wait_ticks_end:
                st = ns.get("cell6_monitor_state")
                if isinstance(st, dict) and st.get("ticks", 0) >= 4 and len(update_calls) >= 2:
                    break
                time.sleep(0.03)

            self.assertTrue(th.is_alive(), "Cell 6 monitor loop exited prematurely while server is healthy")
            self.assertEqual(len(display_calls), 1, f"Expected strictly 1 DisplayHandle creation, got {len(display_calls)}")
            self.assertEqual(display_calls[0][1].get("display_id"), True)
            self.assertGreaterEqual(len(update_calls), 2)
            self.assertEqual(clear_output_calls, [], "clear_output() must never be called (would wipe READY sentinel)")

            # Stop cleanly via remote shutdown on engine
            engine.close(reason="test_done")
            th.join(timeout=3.0)
            self.assertFalse(th.is_alive())
            self.assertEqual(exc_box, [])
            self.assertEqual(ns["cell6_monitor_state"]["exit_reason"], "remote_shutdown")
            # Readiness sentinel remains intact in stdout
            self.assertIsNotNone(pcs.parse_readiness_sentinel(cap.getvalue()))
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()

    def test_cell6_plain_stdout_fallback_caps_output_lines(self) -> None:
        token = "sk-plato-c6-plain"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)
        cell6_src = pcs._build_cell6_verification_code("")
        cap = _ThreadSafeCaptureStream()
        ns: Dict[str, Any] = {"public_url": origin, "ACTIVE_MODEL_ALIAS": "qwen3.8-27b", "_engine": engine}
        exc_box: List[BaseException] = []

        def _worker() -> None:
            try:
                with mock.patch.dict(sys.modules, {"IPython": None, "IPython.display": None}), \
                     mock.patch.dict(
                         os.environ,
                         {
                             "SANDCASTLE_HEADLESS_SERVING": "1",
                             "PLATODOOM_TUNNEL_TOKEN": token,
                             "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                             "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                             "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "0.05",
                             "PLATODOOM_CELL6_HEARTBEAT_LOG_INTERVAL_SEC": "0.05",
                             "PLATODOOM_CELL6_MAX_OUTPUT_LINES": "6",
                         },
                         clear=False,
                     ), \
                     mock.patch.object(sys, "stdout", cap):
                    exec(compile(cell6_src, "<cell6_plain_test>", "exec"), ns)
            except BaseException as exc:
                exc_box.append(exc)

        try:
            th = threading.Thread(target=_worker, daemon=True)
            th.start()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                st = ns.get("cell6_monitor_state")
                if isinstance(st, dict) and st.get("ticks", 0) >= 15:
                    break
                time.sleep(0.03)
            engine.close(reason="plain_cap_test_done")
            th.join(timeout=3.0)
            self.assertFalse(th.is_alive())
            self.assertEqual(exc_box, [])
            st = ns["cell6_monitor_state"]
            self.assertGreaterEqual(st["ticks"], 15)
            self.assertLessEqual(st["emitted_lines"], 6)
            self.assertLessEqual(len(st["recent_lines"]), 6)
            status_lines = [ln for ln in cap.getvalue().splitlines() if ln.startswith("[Cell 6 Monitor] status=")]
            self.assertLessEqual(len(status_lines), 6)
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()

    def test_cell6_exit_1_keyboard_interrupt_clean_zero_traceback_zero_unassign(self) -> None:
        token = "sk-plato-c6-ki"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)
        cell6_src = pcs._build_cell6_verification_code("")
        unassign_calls: List[Any] = []
        cap = io.StringIO()

        # Raise KeyboardInterrupt on the first interruptible wait inside the monitor loop
        orig_wait = engine._shutdown_event.wait
        wait_hits = {"n": 0}

        def _interrupt_wait(timeout: Optional[float] = None) -> bool:
            wait_hits["n"] += 1
            if wait_hits["n"] >= 1:
                raise KeyboardInterrupt()
            return orig_wait(timeout=timeout)

        ns: Dict[str, Any] = {
            "public_url": origin,
            "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
            "_engine": engine,
            "_invoke_colab_runtime_unassign": lambda **kw: unassign_calls.append(kw),
        }
        try:
            t0 = time.monotonic()
            with mock.patch.object(engine._shutdown_event, "wait", side_effect=_interrupt_wait), \
                 mock.patch.dict(
                     os.environ,
                     {
                         "SANDCASTLE_HEADLESS_SERVING": "1",
                         "PLATODOOM_TUNNEL_TOKEN": token,
                         "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                         "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                         "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "25.0",
                     },
                     clear=False,
                 ), \
                 mock.patch.object(sys, "stdout", cap):
                exec(compile(cell6_src, "<cell6_ki_test>", "exec"), ns)
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 2.0)
            self.assertEqual(ns["cell6_monitor_state"]["exit_reason"], "keyboard_interrupt")
            self.assertEqual(unassign_calls, [])
            self.assertIn("Stopped cleanly by operator (KeyboardInterrupt)", cap.getvalue())
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()

    def test_cell6_exit_2_remote_http_shutdown_under_5s_with_25s_poll_interval(self) -> None:
        token = "sk-plato-c6-sd"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)
        cell6_src = pcs._build_cell6_verification_code("")
        cap = _ThreadSafeCaptureStream()
        ns: Dict[str, Any] = {"public_url": origin, "ACTIVE_MODEL_ALIAS": "qwen3.8-27b", "_engine": engine}
        exc_box: List[BaseException] = []

        def _worker() -> None:
            try:
                with mock.patch.dict(
                    os.environ,
                    {
                        "SANDCASTLE_HEADLESS_SERVING": "1",
                        "PLATODOOM_TUNNEL_TOKEN": token,
                        "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                        "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                        "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "25.0",
                    },
                    clear=False,
                ), mock.patch.object(sys, "stdout", cap):
                    exec(compile(cell6_src, "<cell6_sd_test>", "exec"), ns)
            except BaseException as exc:
                exc_box.append(exc)

        try:
            th = threading.Thread(target=_worker, daemon=True)
            th.start()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                st = ns.get("cell6_monitor_state")
                if isinstance(st, dict) and st.get("ticks", 0) >= 1:
                    break
                time.sleep(0.02)
            self.assertTrue(th.is_alive())

            # Issue live HTTP POST /v1/internal/shutdown while poll interval is 25.0s -> MUST exit in < 2.0s (<< 5.0s)
            t_sd = time.monotonic()
            r_sd = requests.post(
                f"{origin}/v1/internal/shutdown",
                headers=headers,
                json={"reason": "remote_operator_exit", "unassign_runtime": False},
                timeout=5.0,
            )
            self.assertEqual(r_sd.status_code, 200)
            th.join(timeout=3.0)
            exit_dt = time.monotonic() - t_sd
            self.assertFalse(th.is_alive())
            self.assertEqual(exc_box, [])
            self.assertLess(exit_dt, 2.0)
            self.assertEqual(ns["cell6_monitor_state"]["exit_reason"], "remote_shutdown")
            self.assertIn("remote_operator_exit", cap.getvalue())
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()

    def test_cell6_exit_3_permanent_backend_death_crashed_and_unreachable(self) -> None:
        state = {"mode": "ok", "health_hits": 0}

        class _MutableHealthHandler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/health":
                    state["health_hits"] += 1
                    if state["mode"] == "ok":
                        code, body = 200, {
                            "status": "ok",
                            "loaded": True,
                            "backend_alive": True,
                            "engine": "vllm",
                            "gpu_tier": "L4",
                            "active_context_length": 32768,
                            "vision": False,
                            "input_modalities": ["text"],
                            "total_inference_requests": 1,
                            "inflight_requests": 0,
                            "active_lease_count": 0,
                            "idle_inference_seconds": 0.1,
                        }
                    else:
                        code, body = 503, {
                            "status": "crashed",
                            "loaded": False,
                            "backend_alive": False,
                            "last_error_excerpt": "CUDA illegal memory access at layer 42",
                        }
                elif self.path == "/v1/models":
                    code, body = 200, {"object": "list", "data": [{"id": "qwen3.8-27b", "root": "Qwen/Qwen3.8-27B", "vision": False}]}
                else:
                    code, body = 404, {}
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self) -> None:
                cl = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(cl) if cl > 0 else b""
                raw = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _MutableHealthHandler)
        origin = f"http://127.0.0.1:{srv.server_address[1]}"
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cell6_src = pcs._build_cell6_verification_code("")

        try:
            # Case A: /health reports status == "crashed"
            cap_a = _ThreadSafeCaptureStream()
            unassign_a: List[Dict[str, Any]] = []
            ns_a: Dict[str, Any] = {
                "public_url": origin,
                "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
                "_invoke_colab_runtime_unassign": lambda **kw: unassign_a.append(kw) or True,
            }

            def _worker_a() -> None:
                with mock.patch.dict(
                    os.environ,
                    {
                        "SANDCASTLE_HEADLESS_SERVING": "1",
                        "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                        "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                        "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "0.05",
                    },
                    clear=False,
                ), mock.patch.object(sys, "stdout", cap_a):
                    exec(compile(cell6_src, "<cell6_crash_test>", "exec"), ns_a)

            th_a = threading.Thread(target=_worker_a, daemon=True)
            th_a.start()
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline and not (isinstance(ns_a.get("cell6_monitor_state"), dict) and ns_a["cell6_monitor_state"].get("ticks", 0) >= 1):
                time.sleep(0.02)
            t_cr = time.monotonic()
            state["mode"] = "crashed"
            th_a.join(timeout=3.0)
            self.assertFalse(th_a.is_alive())
            self.assertLess(time.monotonic() - t_cr, 2.0)
            self.assertEqual(ns_a["cell6_monitor_state"]["exit_reason"], "backend_dead")
            self.assertIn("CUDA illegal memory access at layer 42", ns_a["cell6_monitor_state"]["last_diagnostic"])
            self.assertIn("CUDA illegal memory access at layer 42", cap_a.getvalue())
            self.assertEqual(len(unassign_a), 1)
            self.assertTrue(unassign_a[0]["emit_fatal"])

            # Case B: Port-8000 server dies completely (3 consecutive connection refusals)
            state["mode"] = "ok"
            cap_b = _ThreadSafeCaptureStream()
            unassign_b: List[Dict[str, Any]] = []
            ns_b: Dict[str, Any] = {
                "public_url": origin,
                "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
                "_invoke_colab_runtime_unassign": lambda **kw: unassign_b.append(kw) or True,
            }

            def _worker_b() -> None:
                with mock.patch.dict(
                    os.environ,
                    {
                        "SANDCASTLE_HEADLESS_SERVING": "1",
                        "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                        "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                        "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "0.05",
                        "PLATODOOM_CELL6_FAILURE_THRESHOLD": "3",
                    },
                    clear=False,
                ), mock.patch.object(sys, "stdout", cap_b):
                    exec(compile(cell6_src, "<cell6_connrefused_test>", "exec"), ns_b)

            th_b = threading.Thread(target=_worker_b, daemon=True)
            th_b.start()
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline and not (isinstance(ns_b.get("cell6_monitor_state"), dict) and ns_b["cell6_monitor_state"].get("ticks", 0) >= 1):
                time.sleep(0.02)
            t_kill = time.monotonic()
            srv.shutdown()
            srv.server_close()
            th_b.join(timeout=3.0)
            self.assertFalse(th_b.is_alive())
            self.assertLess(time.monotonic() - t_kill, 2.5)
            self.assertEqual(ns_b["cell6_monitor_state"]["exit_reason"], "backend_dead")
            self.assertEqual(len(unassign_b), 1)
            self.assertTrue(unassign_b[0]["emit_fatal"])
        finally:
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass

    def test_cell6_exit_4_optional_idle_ceiling_respects_active_requests_and_leases(self) -> None:
        health_state = {"inflight": 1, "leases": 0, "idle_inf": 0.0}

        class _IdleHealthHandler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path == "/health":
                    body = {
                        "status": "ok",
                        "loaded": True,
                        "backend_alive": True,
                        "engine": "llama.cpp",
                        "gpu_tier": "L4",
                        "vision": False,
                        "input_modalities": ["text"],
                        "total_inference_requests": 2,
                        "inflight_requests": health_state["inflight"],
                        "active_lease_count": health_state["leases"],
                        "idle_inference_seconds": health_state["idle_inf"],
                    }
                    code = 200
                elif self.path == "/v1/models":
                    body = {"object": "list", "data": [{"id": "qwen3.8-27b", "root": "Qwen/Qwen3.8-27B", "vision": False}]}
                    code = 200
                else:
                    body, code = {}, 404
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self) -> None:
                cl = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(cl) if cl > 0 else b""
                raw = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _IdleHealthHandler)
        origin = f"http://127.0.0.1:{srv.server_address[1]}"
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cell6_src = pcs._build_cell6_verification_code("")

        closed_flag = {"closed": False}

        class _FakeEng:
            _shutdown_requested = False
            _shutdown_event = threading.Event()
            def close(self) -> None:
                closed_flag["closed"] = True

        unassign_calls: List[Dict[str, Any]] = []
        cap = _ThreadSafeCaptureStream()
        ns: Dict[str, Any] = {
            "public_url": origin,
            "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
            "_engine": _FakeEng(),
            "_invoke_colab_runtime_unassign": lambda **kw: unassign_calls.append(kw) or True,
        }

        def _worker() -> None:
            with mock.patch.dict(
                os.environ,
                {
                    "SANDCASTLE_HEADLESS_SERVING": "1",
                    "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                    "PLATODOOM_CELL6_KEEPALIVE_LOOP": "1",
                    "PLATODOOM_CELL6_MONITOR_INTERVAL_SEC": "0.05",
                    "PLATODOOM_CELL6_MAX_IDLE_SEC": "0.25",
                },
                clear=False,
            ), mock.patch.object(sys, "stdout", cap):
                exec(compile(cell6_src, "<cell6_idle_test>", "exec"), ns)

        try:
            th = threading.Thread(target=_worker, daemon=True)
            th.start()
            # While inflight > 0, MUST stay alive even when idle_inf >= threshold
            health_state["idle_inf"] = 5.0
            time.sleep(0.35)
            self.assertTrue(th.is_alive())
            self.assertIsNone(ns["cell6_monitor_state"]["exit_reason"])

            # While active_lease_count > 0, MUST stay alive even when inflight == 0
            health_state["inflight"] = 0
            health_state["leases"] = 1
            time.sleep(0.25)
            self.assertTrue(th.is_alive())
            self.assertIsNone(ns["cell6_monitor_state"]["exit_reason"])

            # Once inflight == 0 AND leases == 0 AND idle_inf >= 0.25 -> clean idle exit + unassign(emit_fatal=False)
            t_rel = time.monotonic()
            health_state["leases"] = 0
            th.join(timeout=3.0)
            self.assertFalse(th.is_alive())
            self.assertLess(time.monotonic() - t_rel, 2.0)
            self.assertEqual(ns["cell6_monitor_state"]["exit_reason"], "idle_ceiling_exceeded")
            self.assertTrue(closed_flag["closed"])
            self.assertEqual(len(unassign_calls), 1)
            self.assertFalse(unassign_calls[0]["emit_fatal"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cell6_single_shot_opt_out_returns_immediately_inside_colab(self) -> None:
        token = "sk-plato-c6-ss"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)
        cell6_src = pcs._build_cell6_verification_code("")
        try:
            for env_override in ({"PLATODOOM_CELL6_SINGLE_SHOT": "1"}, {"PLATODOOM_CELL6_KEEPALIVE_LOOP": "0"}):
                cap = io.StringIO()
                ns: Dict[str, Any] = {"public_url": origin, "ACTIVE_MODEL_ALIAS": "qwen3.8-27b", "_engine": engine}
                with mock.patch.dict(
                    os.environ,
                    {
                        "COLAB_GPU": "1",
                        "SANDCASTLE_HEADLESS_SERVING": "1",
                        "PLATODOOM_TUNNEL_TOKEN": token,
                        "PLATODOOM_CELL6_LOOPBACK_URL": f"{origin}/v1",
                        **env_override,
                    },
                    clear=False,
                ), mock.patch.object(sys, "stdout", cap):
                    exec(compile(cell6_src, "<cell6_ss_test>", "exec"), ns)
                sentinel = pcs.parse_readiness_sentinel(cap.getvalue())
                self.assertIsNotNone(sentinel)
                assert sentinel is not None
                self.assertFalse(sentinel["monitor_loop_starting"])
                self.assertEqual(ns["cell6_monitor_state"]["ticks"], 0)
        finally:
            try:
                sup_srv.shutdown()
            except Exception:
                pass
            sup_srv.server_close()
            upstream.shutdown()
            upstream.server_close()


class TestFS044Part1PolicyHeadlessReadinessAndClassification(unittest.TestCase):
    """Verifies P-01 policy compliance, non-blocking headless readiness (P-03), and terminal cold-boot error classification."""

    def test_p01_zero_dom_input_spoofing_in_keepalive_and_provisioner(self) -> None:
        for forbidden in ("MouseEvent", "KeyboardEvent", "dispatchEvent"):
            self.assertNotIn(forbidden, pcs.COLAB_KEEPALIVE_PING_JS)
        prov_src = (REPO_ROOT / "scripts" / "provision_colab_serving.py").read_text(encoding="utf-8")
        for forbidden in ("MouseEvent", "KeyboardEvent", "dispatchEvent"):
            self.assertNotIn(forbidden, prov_src)

    def test_dom_inspect_and_rerun_cell5_js_contracts(self) -> None:
        # Both dialogErrors and sessionLimitDialogs regexes cover live Colab session-limit text
        self.assertIn("too many sessions", pcs.COLAB_DOM_INSPECT_JS.lower())
        self.assertIn("terminate an existing session", pcs.COLAB_DOM_INSPECT_JS.lower())
        # COLAB_RERUN_CELL5_JS interrupts busy Cell 6 cleanly and re-queues Cell 6 after Cell 5
        self.assertIn("k.interrupt", pcs.COLAB_RERUN_CELL5_JS)
        self.assertIn("codeCells[5]", pcs.COLAB_RERUN_CELL5_JS)
        self.assertIn("cell6.run()", pcs.COLAB_RERUN_CELL5_JS)

    def test_non_blocking_headless_readiness_while_cell6_stays_busy(self) -> None:
        token = "sk-plato-headless-p03"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)

        ready_sentinel_line = "PLATODOOM_COLAB_READY_JSON:" + json.dumps({
            "ok": True,
            "endpoint_url": f"{origin}/v1",
            "public_url": origin,
            "verified_base": f"{origin}/v1",
            "model": "qwen3.8-27b",
            "models": ["qwen3.8-27b"],
            "engine": "llama.cpp",
            "gpu_tier": "L4",
            "active_context_length": 65536,
            "memory_placement": "hybrid_gpu_cpu_offload",
            "vision": False,
            "input_modalities": ["text"],
            "monitor_loop_starting": True,
        })

        class _FakeDriver:
            current_url = "https://colab.research.google.com/drive/fake-notebook-id"
            def set_page_load_timeout(self, t: float) -> None:
                pass
            def set_script_timeout(self, t: float) -> None:
                pass
            def get(self, url: str) -> None:
                pass
            def execute_script(self, script: str) -> Any:
                if script == pcs.COLAB_DOM_INSPECT_JS:
                    # Cell 6 is actively running (busy, completedCount=5, activeIdx=5) forever!
                    return {
                        "kernelState": "busy",
                        "activeIdx": 5,
                        "completedCount": 5,
                        "cellErrors": [],
                        "dialogErrors": [],
                        "outageBanners": [],
                        "sessionLimitDialogs": [],
                        "combinedOutput": ready_sentinel_line,
                    }
                return True
            def quit(self) -> None:
                pass

        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td)
            slug = "platodoom-chat-fs044-p03"
            with mock.patch("selenium.webdriver.Chrome", return_value=_FakeDriver()), \
                 mock.patch.object(pcs, "_resolve_chromedriver_executable", return_value="/usr/bin/chromedriver"), \
                 mock.patch.object(pcs, "_sync_headless_browser_profile", return_value=repo_dir / "prof"), \
                 mock.patch.object(pcs, "_persist_headless_browser_auth_state", return_value=None), \
                 mock.patch.object(pcs, "_cleanup_headless_chrome_profile", return_value=None), \
                 mock.patch.object(pcs, "try_acquire_directory_lock", return_value=999), \
                 mock.patch.object(pcs, "release_directory_lock", return_value=None), \
                 mock.patch.object(pcs.time, "sleep", return_value=None):
                t0 = time.monotonic()
                rec = pcs.run_headless_colab_session(
                    colab_url="https://colab.research.google.com/drive/fake-notebook-id",
                    repo_dir=repo_dir,
                    keep_alive=False,
                    verify_inference=True,
                    session_slug=slug,
                    model_alias="qwen3.8-27b",
                    bearer_token=token,
                )
                elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 5.0)
            self.assertIsNotNone(rec)
            assert rec is not None
            self.assertEqual(rec["status"], "Online")
            self.assertEqual(rec["endpoint_url"], f"{origin}/v1")
            self.assertTrue(rec.get("cell6_ready_sentinel"))
            self.assertEqual(rec.get("input_modalities"), ["text"])
            self.assertFalse(rec.get("vision"))
            self.assertIsNone(rec.get("error_code"))
            self.assertFalse(rec.get("terminal_cold_boot"))

        try:
            sup_srv.shutdown()
        except Exception:
            pass
        sup_srv.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_auth_mismatch_fails_fast_in_3_ticks_while_cell6_stays_busy(self) -> None:
        ep_line = 'SANDCASTLE_COLAB_ENDPOINT_JSON:{"endpoint_url":"https://fake-auth.trycloudflare.com/v1"}'

        class _FakeDriver:
            current_url = "https://colab.research.google.com/drive/fake-auth-mismatch"
            def set_page_load_timeout(self, t: float) -> None:
                pass
            def set_script_timeout(self, t: float) -> None:
                pass
            def get(self, url: str) -> None:
                pass
            def execute_script(self, script: str) -> Any:
                if script == pcs.COLAB_DOM_INSPECT_JS:
                    return {
                        "kernelState": "busy",
                        "activeIdx": 5,
                        "completedCount": 5,
                        "cellErrors": [],
                        "dialogErrors": [],
                        "outageBanners": [],
                        "sessionLimitDialogs": [],
                        "combinedOutput": ep_line,
                    }
                return True
            def quit(self) -> None:
                pass

        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td)
            slug = "platodoom-chat-fs044-auth401"
            with mock.patch("selenium.webdriver.Chrome", return_value=_FakeDriver()), \
                 mock.patch.object(pcs, "_resolve_chromedriver_executable", return_value="/usr/bin/chromedriver"), \
                 mock.patch.object(pcs, "_sync_headless_browser_profile", return_value=repo_dir / "prof"), \
                 mock.patch.object(pcs, "_persist_headless_browser_auth_state", return_value=None), \
                 mock.patch.object(pcs, "_cleanup_headless_chrome_profile", return_value=None), \
                 mock.patch.object(pcs, "try_acquire_directory_lock", return_value=999), \
                 mock.patch.object(pcs, "release_directory_lock", return_value=None), \
                 mock.patch.object(pcs, "fetch_gcs_published_endpoint", return_value=None), \
                 mock.patch.object(pcs, "probe_colab_qwen_endpoint", return_value={"online": False, "auth_error": True, "status_code": 401, "error": "HTTP 401"}), \
                 mock.patch.object(pcs.time, "sleep", return_value=None):
                with self.assertRaises(pcs.ColabColdBootError) as ctx:
                    pcs.run_headless_colab_session(
                        colab_url="https://colab.research.google.com/drive/fake-auth-mismatch",
                        repo_dir=repo_dir,
                        keep_alive=False,
                        session_slug=slug,
                        bearer_token="sk-wrong",
                    )
            self.assertEqual(ctx.exception.error_code, "COLAB_AUTH_MISMATCH")
            self.assertFalse(ctx.exception.terminal_cold_boot)

    def test_terminal_cold_boot_classification_headless_registry_and_follower(self) -> None:
        # 1. Pure classifier checks
        c_sess = pcs.classify_colab_cold_boot_error("Too many sessions. Terminate an existing session to continue.")
        self.assertEqual(c_sess["error_code"], pcs.COLAB_COLD_BOOT_ERROR_SESSION_LIMIT)
        self.assertTrue(c_sess["terminal_cold_boot"])

        c_vllm = pcs.classify_colab_cold_boot_error(
            fatal_unassign={"stage": "cell2", "reason": "lacks auto ctx", "error_code": "unsupported_vllm_auto_context"}
        )
        self.assertEqual(c_vllm["error_code"], pcs.COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE)
        self.assertTrue(c_vllm["terminal_cold_boot"])

        c_auth = pcs.classify_colab_cold_boot_error("redirected", current_url="https://accounts.google.com/v3/signin")
        self.assertEqual(c_auth["error_code"], pcs.COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED)
        self.assertTrue(c_auth["terminal_cold_boot"])

        # 2. End-to-end run_headless_colab_session -> endpoint.json persistence -> wait_for_directory_daemon_endpoint
        scenarios = [
            (
                "session_limit",
                "https://colab.research.google.com/drive/sess-lim",
                {
                    "kernelState": "idle",
                    "activeIdx": -1,
                    "completedCount": 0,
                    "cellErrors": [],
                    "dialogErrors": ["Too many sessions. Terminate an existing session to continue."],
                    "outageBanners": [],
                    "sessionLimitDialogs": ["Too many sessions. Terminate an existing session to continue."],
                    "combinedOutput": "",
                },
                pcs.COLAB_COLD_BOOT_ERROR_SESSION_LIMIT,
            ),
            (
                "vllm_incompat",
                "https://colab.research.google.com/drive/vllm-bad",
                {
                    "kernelState": "idle",
                    "activeIdx": -1,
                    "completedCount": 1,
                    "cellErrors": [],
                    "dialogErrors": ["Runtime disconnected"],
                    "outageBanners": [],
                    "sessionLimitDialogs": [],
                    "combinedOutput": (
                        'PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{"stage":"cell2","reason":"unsupported_vllm_auto_context: '
                        'vllm==0.35.0 lacks --max-model-len auto","error_code":"unsupported_vllm_auto_context","unassign_invoked":true}'
                    ),
                },
                pcs.COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE,
            ),
            (
                "auth_expired",
                "https://accounts.google.com/v3/signin?continue=https://colab.research.google.com/",
                {},
                pcs.COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED,
            ),
        ]

        for label, drv_url, dom_payload, expected_code in scenarios:
            with self.subTest(scenario=label), tempfile.TemporaryDirectory() as td:
                repo_dir = Path(td)
                slug = f"platodoom-chat-fs044-{label}"

                class _ScenarioDriver:
                    current_url = drv_url
                    def set_page_load_timeout(self, t: float) -> None:
                        pass
                    def set_script_timeout(self, t: float) -> None:
                        pass
                    def get(self, url: str) -> None:
                        pass
                    def execute_script(self, script: str) -> Any:
                        if script == pcs.COLAB_DOM_INSPECT_JS:
                            return dict(dom_payload)
                        return True
                    def quit(self) -> None:
                        pass

                with mock.patch("selenium.webdriver.Chrome", return_value=_ScenarioDriver()), \
                     mock.patch.object(pcs, "_resolve_chromedriver_executable", return_value="/usr/bin/chromedriver"), \
                     mock.patch.object(pcs, "_sync_headless_browser_profile", return_value=repo_dir / "prof"), \
                     mock.patch.object(pcs, "_persist_headless_browser_auth_state", return_value=None), \
                     mock.patch.object(pcs, "_cleanup_headless_chrome_profile", return_value=None), \
                     mock.patch.object(pcs, "try_acquire_directory_lock", return_value=999), \
                     mock.patch.object(pcs, "release_directory_lock", return_value=None), \
                     mock.patch.object(pcs.time, "sleep", return_value=None):
                    with self.assertRaises(pcs.ColabColdBootError) as ctx:
                        pcs.run_headless_colab_session(
                            colab_url="https://colab.research.google.com/drive/test",
                            repo_dir=repo_dir,
                            keep_alive=False,
                            session_slug=slug,
                        )
                self.assertEqual(ctx.exception.error_code, expected_code)
                self.assertTrue(ctx.exception.terminal_cold_boot)

                # Verify persisted in endpoint.json
                reg = pcs.read_registered_endpoint(repo_dir, include_global=False, session_slug=slug)
                self.assertIsNotNone(reg)
                assert reg is not None
                self.assertEqual(reg["status"], "Offline")
                self.assertEqual(reg["error_code"], expected_code)
                self.assertTrue(reg["terminal_cold_boot"])

                # Verify follower wait_for_directory_daemon_endpoint re-raises structured ColabColdBootError
                # (advance time past 10s spawn_grace_until via monotonic/time mock)
                real_time = time.time()
                t_seq = iter([real_time - 20.0, real_time, real_time, real_time])
                with mock.patch.object(pcs.time, "time", side_effect=lambda: next(t_seq, real_time)):
                    with self.assertRaises(pcs.ColabColdBootError) as fctx:
                        pcs.wait_for_directory_daemon_endpoint(
                            repo_dir=repo_dir,
                            session_slug=slug,
                            poll_interval_sec=0.05,
                        )
                self.assertEqual(fctx.exception.error_code, expected_code)
                self.assertTrue(fctx.exception.terminal_cold_boot)


class TestFS044Part1VllmAutoContextSetupAndAlignment(unittest.TestCase):
    """Verifies setup-time standard vLLM auto-context probing, sentinel hardening, and Cell 2 alignment / fail-fast."""

    def test_ensure_target_vllm_venv_installed_rejects_unsupported_before_download_kernels(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            venv_dir = Path(td) / "vllm-venv"
            py_bin = venv_dir / "bin" / "python"
            vllm_bin = venv_dir / "bin" / "vllm"
            py_bin.parent.mkdir(parents=True, exist_ok=True)
            py_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            py_bin.chmod(0o755)
            _write_fake_vllm_script(vllm_bin, supports_auto=False)

            real_run = subprocess.run
            invoked_cmds: List[List[str]] = []

            def _selective_run(cmd: List[str], *a: Any, **kw: Any) -> Any:
                invoked_cmds.append(list(cmd))
                if cmd and cmd[0] == "uv":
                    return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")
                return real_run(cmd, *a, **kw)

            with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_VENV": str(venv_dir)}, clear=False), \
                 mock.patch.object(cs.subprocess, "run", side_effect=_selective_run):
                os.environ.pop("PLATODOOM_MAX_MODEL_LEN", None)
                with self.assertRaises(cs.VLLMStartupError) as ctx:
                    cs._ensure_target_vllm_venv_installed(is_qwen4=False)
            self.assertEqual(ctx.exception.error_code, "unsupported_vllm_auto_context")
            self.assertFalse(any("download-kernels" in c for c in invoked_cmds), f"download-kernels must not run: {invoked_cmds}")
            self.assertFalse((venv_dir / ".platodoom_vllm_ready.json").exists())

    def test_ensure_target_vllm_venv_installed_writes_verified_sentinel_and_rejects_legacy_sentinel(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            venv_dir = Path(td) / "vllm-venv-ok"
            py_bin = venv_dir / "bin" / "python"
            vllm_bin = venv_dir / "bin" / "vllm"
            sentinel_path = venv_dir / ".platodoom_vllm_ready.json"
            py_bin.parent.mkdir(parents=True, exist_ok=True)
            py_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            py_bin.chmod(0o755)
            _write_fake_vllm_script(vllm_bin, supports_auto=True)

            # Legacy sentinel without supports_max_model_len_auto MUST be rejected when auto-context is required
            sentinel_path.write_text(json.dumps({"vllm_spec": cs.DEFAULT_VLLM_SPEC, "ts": time.time()}), encoding="utf-8")
            self.assertFalse(cs._is_standard_vllm_venv_sentinel_ready(venv_dir, require_auto_context=True))
            self.assertTrue(cs._is_standard_vllm_venv_sentinel_ready(venv_dir, require_auto_context=False))

            real_run = subprocess.run
            invoked_cmds: List[List[str]] = []

            def _selective_run(cmd: List[str], *a: Any, **kw: Any) -> Any:
                invoked_cmds.append(list(cmd))
                if cmd and cmd[0] == "uv":
                    return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")
                return real_run(cmd, *a, **kw)

            with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_VENV": str(venv_dir)}, clear=False), \
                 mock.patch.object(cs.subprocess, "run", side_effect=_selective_run):
                os.environ.pop("PLATODOOM_MAX_MODEL_LEN", None)
                resolved = cs._ensure_target_vllm_venv_installed(is_qwen4=False)
            self.assertEqual(resolved, str(vllm_bin))
            self.assertTrue(any("download-kernels" in c for c in invoked_cmds))
            sdata = json.loads(sentinel_path.read_text(encoding="utf-8"))
            self.assertTrue(sdata["supports_max_model_len_auto"])
            self.assertEqual(sdata["max_model_len_auto_token"], "auto")
            self.assertTrue(cs._is_standard_vllm_venv_sentinel_ready(venv_dir, require_auto_context=True))

    def test_cell2_unsupported_vllm_fails_fast_when_pinned_and_aligns_to_llamacpp_when_auto(self) -> None:
        cat = plato_catalog.export_colab_catalog_payload()
        cell2_src = pcs._build_cell2_hardware_code("", expected_tier="A100-80GB", expected_mem_gb=80.0)

        # Build a fake torch module simulating an A100-80GB GPU
        fake_torch = types.ModuleType("torch")
        fake_cuda = types.SimpleNamespace(
            is_available=lambda: True,
            get_device_name=lambda idx=0: "NVIDIA A100-SXM4-80GB",
            get_device_properties=lambda idx=0: types.SimpleNamespace(total_memory=int(79.25 * (1024 ** 3))),
            mem_get_info=lambda idx=0: (int(78.0 * (1024 ** 3)), int(79.25 * (1024 ** 3))),
            get_device_capability=lambda idx=0: (8, 0),
        )
        fake_torch.cuda = fake_cuda  # type: ignore[attr-defined]
        fake_torch.float16 = "float16"  # type: ignore[attr-defined]
        fake_torch.bfloat16 = "bfloat16"  # type: ignore[attr-defined]
        fake_torch.version = types.SimpleNamespace(cuda="12.4")  # type: ignore[attr-defined]

        with tempfile.TemporaryDirectory() as td:
            v_venv = Path(td) / "vllm-venv"
            py_bin = v_venv / "bin" / "python"
            v_bin = v_venv / "bin" / "vllm"
            py_bin.parent.mkdir(parents=True, exist_ok=True)
            py_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            py_bin.chmod(0o755)
            _write_fake_vllm_script(v_bin, supports_auto=False)

            # Pre-install a verified fake llama-cpp sentinel so Cell 2 alignment completes instantly without network
            lc_dir = Path(td) / "llama-cpp"
            lc_bin = lc_dir / "bin" / "llama-server"
            lc_bin.parent.mkdir(parents=True, exist_ok=True)
            lc_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            lc_bin.chmod(0o755)
            (lc_dir / ".platodoom_llama_cpp_ready.json").write_text(
                json.dumps({"cuda_verified": True, "server_bin": str(lc_bin)}),
                encoding="utf-8",
            )

            # Subcase 1: Explicit engine_preference="vllm" -> fail fast in Cell 2 with unsupported_vllm_auto_context
            run_cmds_1: List[List[str]] = []
            fatal_calls_1: List[Tuple[str, str, str]] = []

            def _fake_c1_fail(stage: str, reason: str, error_code: str = "") -> None:
                fatal_calls_1.append((stage, reason, error_code))
                print(
                    "PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:"
                    + json.dumps({"stage": stage, "reason": reason, "error_code": error_code, "unassign_invoked": True}),
                    flush=True,
                )
                raise RuntimeError(f"[{stage}] {reason}")

            cap_1 = io.StringIO()
            ns_1: Dict[str, Any] = {
                "PLATODOOM_CATALOG_PAYLOAD": cat,
                "_colab_fail_and_unassign": _fake_c1_fail,
                "_run_checked": lambda cmd, env=None: run_cmds_1.append(list(cmd)) or "",
                "_pip_install": lambda *a: None,
            }
            with mock.patch.dict(sys.modules, {"torch": fake_torch}), \
                 mock.patch.dict(
                     os.environ,
                     {
                         "COLAB_GPU": "1",
                         "PLATODOOM_MODEL": "qwen3.8-27b",
                         "PLATODOOM_ENGINE": "vllm",
                         "PLATODOOM_GPU": "A100-80GB",
                         "PLATODOOM_VLLM_STANDARD_VENV": str(v_venv),
                         "PLATODOOM_LLAMA_CPP_DIR": str(lc_dir),
                     },
                     clear=False,
                 ), \
                 mock.patch.object(sys, "stdout", cap_1):
                os.environ.pop("PLATODOOM_MAX_MODEL_LEN", None)
                with self.assertRaises(RuntimeError):
                    exec(compile(cell2_src, "<cell2_vllm_failfast>", "exec"), ns_1)
            self.assertEqual(len(fatal_calls_1), 1)
            self.assertEqual(fatal_calls_1[0][0], "cell2")
            self.assertEqual(fatal_calls_1[0][2], "unsupported_vllm_auto_context")
            parsed_fatal = pcs.parse_fatal_unassign_sentinel(cap_1.getvalue())
            self.assertIsNotNone(parsed_fatal)
            assert parsed_fatal is not None
            self.assertEqual(parsed_fatal.get("error_code"), "unsupported_vllm_auto_context")
            self.assertFalse(any("download-kernels" in c for c in run_cmds_1))

            # Subcase 2: engine_preference="auto" -> aligns cleanly to llama.cpp inside Cell 2 BEFORE Cell 3!
            run_cmds_2: List[List[str]] = []
            cap_2 = io.StringIO()
            ns_2: Dict[str, Any] = {
                "PLATODOOM_CATALOG_PAYLOAD": cat,
                "_colab_fail_and_unassign": _fake_c1_fail,
                "_run_checked": lambda cmd, env=None: run_cmds_2.append(list(cmd)) or "",
                "_pip_install": lambda *a: None,
            }
            with mock.patch.dict(sys.modules, {"torch": fake_torch}), \
                 mock.patch.dict(
                     os.environ,
                     {
                         "COLAB_GPU": "1",
                         "PLATODOOM_MODEL": "qwen3.8-27b",
                         "PLATODOOM_ENGINE": "auto",
                         "PLATODOOM_GPU": "A100-80GB",
                         "PLATODOOM_VLLM_STANDARD_VENV": str(v_venv),
                         "PLATODOOM_LLAMA_CPP_DIR": str(lc_dir),
                     },
                     clear=False,
                 ), \
                 mock.patch.object(sys, "stdout", cap_2):
                os.environ.pop("PLATODOOM_MAX_MODEL_LEN", None)
                exec(compile(cell2_src, "<cell2_auto_align>", "exec"), ns_2)
                self.assertEqual(ns_2["ACTIVE_ENGINE"], "llama.cpp")
                self.assertEqual(ns_2["ACTIVE_ARTIFACT"]["engine"], "llama.cpp")
                self.assertEqual(os.environ.get("PLATODOOM_ACTIVE_ENGINE"), "llama.cpp")
                self.assertEqual(os.environ.get("PLATODOOM_LLAMA_SERVER_BIN"), str(lc_bin))
            self.assertFalse(any("download-kernels" in c for c in run_cmds_2))

    def test_extract_vllm_root_cause_diagnostic_classifies_auto_context_rejection(self) -> None:
        log = (
            "usage: vllm serve [options]\n"
            "vllm serve: error: argument --max-model-len: invalid int value: 'auto'\n"
        )
        diag = cs.extract_vllm_root_cause_diagnostic(log)
        self.assertEqual(diag["error_code"], "unsupported_vllm_auto_context")
        self.assertEqual(diag["http_status"], 500)
        self.assertFalse(diag["is_oom"])


class TestFS044Part1ManualLaunchAndNotebookParity(unittest.TestCase):
    """Verifies Manual Launch Cell-6/Background-execution operator guidance, input_modalities persistence & canonical notebook parity."""

    def test_manual_launch_operator_guidance_and_input_modalities_persistence(self) -> None:
        token = "sk-plato-manual-fs044"
        upstream, sup_srv, engine, origin = _start_live_supervisor_pair(bearer_token=token, vision=False)

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            home_dir = ws / "home"
            home_dir.mkdir()
            env = {**os.environ, "HOME": str(home_dir)}
            nb_path = ws / "manual_serve.ipynb"
            nb_path.write_text("{}", encoding="utf-8")

            rendered_lines: List[str] = []
            inputs = iter([origin])

            with mock.patch.dict(os.environ, {"HOME": str(home_dir)}, clear=False):
                sess = plato_session.PlatoSession(
                    workspace_dir=ws,
                    model_alias="qwen3.8-27b",
                    colab_launch_mode="manual",
                    env=env,
                )
                sess.session_bearer_token = token
                with mock.patch.object(
                    pcs,
                    "prepare_manual_colab_notebook",
                    return_value={
                        "ok": True,
                        "local_notebook_path": str(nb_path),
                        "colab_url": "https://colab.research.google.com/drive/manual-demo",
                        "drive_synced": True,
                        "drive_error": None,
                        "bearer_token": token,
                        "model_alias": "qwen3.8-27b",
                        "gpu_tier": "L4",
                        "engine_preference": "auto",
                        "session_slug": sess.session_slug,
                        "gcs_discovery_enabled": False,
                        "gcs_bucket": None,
                    },
                ):
                    res = plato_repl.run_manual_colab_launch_flow(
                        sess,
                        input_fn=lambda _p: next(inputs),
                        output_fn=rendered_lines.append,
                    )

                self.assertTrue(res["ok"])
                self.assertEqual(res["input_modalities"], ["text"])
                self.assertFalse(res["vision"])

                # Verify concise Colab Pro+ operator guidance in terminal handoff
                joined = "\n".join(rendered_lines)
                self.assertIn("Leave Cell 6 running", joined)
                self.assertIn("Background execution", joined)

                # Verify session endpoint registry persisted authoritative input_modalities
                reg = pcs.read_registered_endpoint(ws, include_global=False, session_slug=sess.session_slug)
                self.assertIsNotNone(reg)
                assert reg is not None
                self.assertEqual(reg.get("input_modalities"), ["text"])
                self.assertFalse(reg.get("vision"))

            # Verify CLI non-interactive manual guidance also mentions Cell 6 & Background execution
            cli_src = (REPO_ROOT / "platodoom" / "cli.py").read_text(encoding="utf-8")
            self.assertIn("leave Cell 6 running", cli_src)
            self.assertIn("Background execution", cli_src)

        try:
            sup_srv.shutdown()
        except Exception:
            pass
        sup_srv.server_close()
        upstream.shutdown()
        upstream.server_close()

    def test_canonical_notebook_parity_ast_and_part1_markers(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"
        disk_bytes = nb_path.read_bytes()
        rendered_bytes = pcs.render_checked_in_serve_notebook_bytes(notebook_path=nb_path)
        self.assertEqual(disk_bytes, rendered_bytes)

        nb = json.loads(disk_bytes.decode("utf-8"))
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        sources = ["".join(c.get("source") or []) for c in code_cells]
        for idx, src in enumerate(sources, 1):
            ast.parse(src, filename=f"serve_sandcastle_vllm_cell_{idx}.py")
            compile(src, f"serve_sandcastle_vllm_cell_{idx}.py", "exec")

        # Cell 2 embeds setup-time vLLM auto-context probe
        self.assertIn("_c2_probe_vllm_auto_context", sources[1])
        self.assertIn("unsupported_vllm_auto_context", sources[1])
        # Cell 4 embeds live inference telemetry & shutdown_requested
        self.assertIn("last_inference_activity_at", sources[3])
        self.assertIn("total_inference_requests", sources[3])
        self.assertIn("shutting_down", sources[3])
        # Cell 5 registers live tunnel state on _engine
        self.assertIn("set_tunnel_state", sources[4])
        # Cell 6 flushes readiness sentinel & enters foreground supervision loop
        self.assertIn("PLATODOOM_COLAB_READY_JSON", sources[5])
        self.assertIn("cell6_monitor_state", sources[5])
        # Zero real secrets embedded
        raw_text = disk_bytes.decode("utf-8")
        self.assertIsNone(re.search(r"sk-plato-[0-9a-f]{16,}", raw_text))
        self.assertNotIn("MouseEvent", raw_text)


if __name__ == "__main__":
    unittest.main()
