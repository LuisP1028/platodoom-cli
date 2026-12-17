"""Comprehensive FS-016 Verification & Live Runtime-Reality Test Suite.

Covers all three coupled capabilities and `{correct required outputs}` criteria:
  - Capability 1 (CRO-1.1 .. CRO-1.5): Real POSIX PTY/TTY `Esc` disambiguation (25-50 ms),
    `termios` restoration, approval prompt pause/resume & `Esc` abort, fast `omp` process-group
    teardown (<= 2.0 s, 0 orphans), post-cancel JSONL & message continuity, and upstream SSE
    prefill client-disconnect abort propagation.
  - Capability 2 (CRO-2.1 .. CRO-2.5): Child-engine liveness (`poll() is None`) & crash reaping,
    `/health` activity telemetry, truthful `probe_colab_qwen_endpoint` taxonomy (never
    `model_mismatch` on `[]`), atomic lease migration & forwarding, multi-session ngrok vs
    cloudflared isolation, activity-renewed sliding idle TTL keepalive, and 4-step borrower
    recovery on tunnel URL rotation.
  - Capability 3 (CRO-3.1 .. CRO-3.4): Unified project + host-global MCP discovery & precedence,
    SSRF/trust/secret-scrubbing sanitization, isolated `<session_dir>/omp_agent/mcp.json` (zero
    workspace `.mcp.json` mutation), bounded `mcp.startupTimeoutMs`, browser-MCP filter toggle,
    live `omp` execution calling both built-in tools and a real host-global stdio MCP server
    alongside a broken MCP server, Plan-mode stripping, and dual-engine (`vLLM` + `llama.cpp`)
    tool-calling round-trip parity through `curation/colab_server.py`.
"""

from __future__ import annotations

import http.server
import json
import os
import pty
import select
import shutil
import socket
import socketserver
import stat
import subprocess
import sys
import tempfile
import termios
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import curation.api_client as api_client
import curation.colab_server as colab_server
import platodoom.discovery as discovery
import platodoom.leases as leases
import platodoom.mcp_bridge as mcp_bridge
import platodoom.repl as repl
import platodoom.session as plato_session
import scripts.omp_qwen_adapter as omp_adapter
import scripts.provision_colab_serving as pcs


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _LocalScriptedOpenAIServer:
    """Real localhost HTTP OpenAI server for live `omp` & supervisor integration tests."""

    def __init__(
        self,
        responder: Callable[[int, Dict[str, Any]], Sequence[Dict[str, Any]]],
        *,
        model_id: str = "qwen4-35b-official",
        engine: str = "vllm",
        delay_before_first_chunk_sec: float = 0.0,
        chunk_delay_sec: float = 0.0,
        health_payload: Optional[Dict[str, Any]] = None,
        models_list: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self.responder = responder
        self.model_id = model_id
        self.engine = engine
        self.delay_before_first_chunk_sec = delay_before_first_chunk_sec
        self.chunk_delay_sec = chunk_delay_sec
        self.health_payload = health_payload
        self.models_list = models_list
        self.requests: List[Dict[str, Any]] = []
        self.disconnect_detected = threading.Event()
        self._lock = threading.Lock()
        self._turn = 0
        self._srv: Optional[_ThreadedHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.url: str = ""
        self.port: int = 0

    def __enter__(self) -> "_LocalScriptedOpenAIServer":
        parent = self

        class _H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path.startswith("/health"):
                    h_body = dict(
                        parent.health_payload
                        if parent.health_payload is not None
                        else {
                            "status": "ok",
                            "loaded": True,
                            "model": parent.model_id,
                            "engine": parent.engine,
                            "inflight_requests": 0,
                            "total_requests_served": len(parent.requests),
                            "last_activity_epoch": time.time(),
                        }
                    )
                    code = 200 if h_body.get("status") == "ok" else 503
                    raw = json.dumps(h_body).encode("utf-8")
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if self.path.startswith("/v1/models") or self.path.startswith("/models"):
                    data = (
                        parent.models_list
                        if parent.models_list is not None
                        else [
                            {
                                "id": parent.model_id,
                                "object": "model",
                                "owned_by": "platodoom",
                                "root": parent.model_id,
                                "engine": parent.engine,
                                "backend": parent.engine,
                                "max_model_len": 131072,
                                "active_context_length": 131072,
                                "context_length": 131072,
                                "max_output_tokens": 8192,
                                "reasoning": True,
                                "vision": False,
                            }
                        ]
                    )
                    raw = json.dumps({"object": "list", "data": data}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                with parent._lock:
                    parent._turn += 1
                    turn_no = parent._turn
                    parent.requests.append(body)

                if parent.delay_before_first_chunk_sec > 0:
                    deadline = time.monotonic() + parent.delay_before_first_chunk_sec
                    while time.monotonic() < deadline:
                        try:
                            r, _, _ = select.select([self.connection], [], [], 0.03)
                            if r:
                                peek = self.connection.recv(1, socket.MSG_PEEK | getattr(socket, "MSG_DONTWAIT", 0))
                                if peek == b"":
                                    parent.disconnect_detected.set()
                                    return
                        except (OSError, ValueError):
                            parent.disconnect_detected.set()
                            return

                chunks = list(parent.responder(turn_no, body))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    for ch in chunks:
                        if parent.chunk_delay_sec > 0:
                            time.sleep(parent.chunk_delay_sec)
                        self.wfile.write(f"data: {json.dumps(ch, ensure_ascii=False)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    parent.disconnect_detected.set()

        self._srv = _ThreadedHTTPServer(("127.0.0.1", 0), _H)
        self.port = int(self._srv.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}/v1"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, _et: Any, _ev: Any, _tb: Any) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()


def _sse_text_chunks(text: str, *, model: str = "qwen4-35b-official", reasoning: str = "") -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if reasoning:
        out.append(
            {
                "id": "chatcmpl-test",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [{"index": 0, "delta": {"role": "assistant", "reasoning_content": reasoning}, "finish_reason": None}],
            }
        )
    out.append(
        {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}],
        }
    )
    out.append(
        {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
        }
    )
    return out


def _sse_tool_call_chunks(
    tool_name: str,
    arguments: Dict[str, Any],
    *,
    call_id: str = "call_1",
    model: str = "qwen4-35b-official",
    omit_type_and_id: bool = False,
) -> List[Dict[str, Any]]:
    tc_delta: Dict[str, Any] = {
        "index": 0,
        "function": {"name": tool_name, "arguments": json.dumps(arguments)},
    }
    if not omit_type_and_id:
        tc_delta["id"] = call_id
        tc_delta["type"] = "function"
    return [
        {
            "id": "chatcmpl-tc",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [tc_delta]}, "finish_reason": None}],
        },
        {
            "id": "chatcmpl-tc",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            "usage": {"prompt_tokens": 15, "completion_tokens": 10, "total_tokens": 25},
        },
    ]


# ===========================================================================
# Capability 1 Tests: Real POSIX PTY Esc Disambiguation, Teardown & Continuity
# ===========================================================================


class TestFS016Capability1EscInterruption(unittest.TestCase):
    def test_real_pty_esc_disambiguation_termios_restore_and_ansi_non_interference(self) -> None:
        master_fd, slave_fd = pty.openpty()
        try:
            orig_attrs = termios.tcgetattr(slave_fd)
            cancel_event = threading.Event()
            with repl._InteractiveEscWatcher(cancel_event, fd=slave_fd, disambig_sec=0.035) as watcher:
                self.assertTrue(watcher.enabled)
                # Send arrow keys, function key, and bracketed paste — NONE may falsely trigger cancel!
                for seq in (b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D", b"\x1bOP", b"\x1b[200~pasted\x1b[201~"):
                    os.write(master_fd, seq)
                    time.sleep(0.06)
                    self.assertFalse(cancel_event.is_set(), f"ANSI sequence {seq!r} falsely triggered Esc cancel!")

                # Now send a bare Esc keystroke — MUST fire promptly!
                t0 = time.monotonic()
                os.write(master_fd, b"\x1b")
                fired = cancel_event.wait(timeout=0.45)
                elapsed_ms = (time.monotonic() - t0) * 1000.0
                self.assertTrue(fired, "Bare Esc failed to fire cancel_event")
                self.assertEqual(watcher.triggered_reason, "esc")
                self.assertGreaterEqual(elapsed_ms, 20.0, "Disambiguation window should wait >= ~25 ms")
                self.assertLess(elapsed_ms, 250.0, f"Bare Esc took too long ({elapsed_ms:.1f} ms)")

            # Verify exact termios state restored after exit
            restored_attrs = termios.tcgetattr(slave_fd)
            self.assertEqual(restored_attrs, orig_attrs)
            # Verify zero stray bytes leaked in slave input buffer
            r_left, _, _ = select.select([slave_fd], [], [], 0.02)
            self.assertEqual(r_left, [])
        finally:
            os.close(master_fd)
            os.close(slave_fd)

    def test_real_pty_rapid_double_esc_triggers_single_clean_interrupt(self) -> None:
        master_fd, slave_fd = pty.openpty()
        try:
            orig_attrs = termios.tcgetattr(slave_fd)
            cancel_event = threading.Event()
            with repl._InteractiveEscWatcher(cancel_event, fd=slave_fd, disambig_sec=0.035) as watcher:
                os.write(master_fd, b"\x1b\x1b\x1b")
                self.assertTrue(cancel_event.wait(timeout=0.4))
                self.assertEqual(watcher.triggered_reason, "esc")
            self.assertEqual(termios.tcgetattr(slave_fd), orig_attrs)
        finally:
            os.close(master_fd)
            os.close(slave_fd)

    def test_real_pty_read_approval_line_handles_esc_immediately_and_ignores_arrows(self) -> None:
        master_fd, slave_fd = pty.openpty()
        try:
            orig_attrs = termios.tcgetattr(slave_fd)

            def _writer_yes() -> None:
                time.sleep(0.05)
                os.write(master_fd, b"\x1b[Ay\r")

            t1 = threading.Thread(target=_writer_yes, daemon=True)
            t1.start()
            ans_yes = repl.read_approval_line("Approve? ", input, fd=slave_fd, disambig_sec=0.035)
            t1.join(timeout=1.0)
            self.assertEqual(ans_yes, "y")
            # Mask out BSD transient PENDIN bit (0x20000000) when verifying exact canonical/echo/isig restoration
            pendin_mask = getattr(termios, "PENDIN", 0x20000000)
            restored_1 = termios.tcgetattr(slave_fd)
            self.assertEqual(restored_1[3] & ~pendin_mask, orig_attrs[3] & ~pendin_mask)
            self.assertEqual(restored_1[6], orig_attrs[6])

            def _writer_esc() -> None:
                time.sleep(0.05)
                os.write(master_fd, b"\x1b")

            t2 = threading.Thread(target=_writer_esc, daemon=True)
            t2.start()
            t0 = time.monotonic()
            ans_esc = repl.read_approval_line("Approve? ", input, fd=slave_fd, disambig_sec=0.035)
            elapsed = time.monotonic() - t0
            t2.join(timeout=1.0)
            self.assertEqual(ans_esc, "\x1b")
            self.assertLess(elapsed, 0.4)
            restored_2 = termios.tcgetattr(slave_fd)
            self.assertEqual(restored_2[3] & ~pendin_mask, orig_attrs[3] & ~pendin_mask)
            self.assertEqual(restored_2[6], orig_attrs[6])

            # Approval handler converts "\x1b" into clean abort and runs on_after_prompt in finally
            hooks: List[str] = []
            handler = repl.build_interactive_omp_approval_handler(
                read_line=lambda _p: "\x1b",
                output_fn=lambda _m: None,
                on_before_prompt=lambda: hooks.append("before"),
                on_after_prompt=lambda: hooks.append("after"),
            )
            dec = handler({"method": "select", "title": "bash", "options": ["Approve", "Deny"]})
            self.assertTrue(dec.get("abort"))
            self.assertTrue(dec.get("cancelled"))
            self.assertEqual(dec.get("cancel_reason"), "esc")
            self.assertEqual(hooks, ["before", "after"])
        finally:
            os.close(master_fd)
            os.close(slave_fd)

    def test_live_omp_esc_mid_stream_and_mid_tool_cleanup_plus_followup_continuity(self) -> None:
        if shutil.which("omp") is None:
            self.skipTest("omp binary not installed")

        with tempfile.TemporaryDirectory(prefix="fs016-esc-") as td:
            root = Path(td)
            home_dir = root / "home"
            ws_dir = root / "ws"
            plato_home = root / "plato_home"
            for d in (home_dir, ws_dir, plato_home):
                d.mkdir(parents=True, exist_ok=True)
            env = {
                **os.environ,
                "HOME": str(home_dir),
                "PLATODOOM_HOME": str(plato_home),
            }

            # Responder: Turn 1 streams slow tokens; Turn 2 replies immediately!
            def _responder(turn_no: int, body: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
                if turn_no == 1:
                    return [
                        {
                            "id": "c1",
                            "object": "chat.completion.chunk",
                            "created": int(time.time()),
                            "model": "qwen4-35b-official",
                            "choices": [{"index": 0, "delta": {"role": "assistant", "content": f"tok{i} "}, "finish_reason": None}],
                        }
                        for i in range(60)
                    ] + [
                        {
                            "id": "c1",
                            "object": "chat.completion.chunk",
                            "created": int(time.time()),
                            "model": "qwen4-35b-official",
                            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                        }
                    ]
                return _sse_text_chunks("Follow-up after Esc succeeded cleanly.")

            with _LocalScriptedOpenAIServer(_responder, chunk_delay_sec=0.08) as srv:
                sess = plato_session.PlatoSession(
                    model_alias="qwen4-35b-official",
                    workflow_mode="build",
                    access_mode="full-access",
                    workspace_dir=ws_dir,
                    endpoint_url=srv.url,
                    auto_attach_warm=False,
                    no_colab=True,
                    env=env,
                )
                leases.acquire_lease(
                    srv.url,
                    session_slug=sess.session_slug,
                    role="borrower",
                    consumer_pid=os.getpid(),
                    model_alias="qwen4-35b-official",
                    env=env,
                )

                cancel_event = threading.Event()
                setattr(cancel_event, "cancel_reason", "esc")
                post_cancel_events: List[Any] = []
                got_first_token = threading.Event()
                cancel_trigger_ts: List[float] = []

                def _on_stream(ev: Any) -> None:
                    if cancel_event.is_set():
                        post_cancel_events.append(ev)
                        return
                    if isinstance(ev, dict) and ev.get("type") == "token_delta":
                        got_first_token.set()

                def _trigger_esc() -> None:
                    got_first_token.wait(timeout=6.0)
                    cancel_trigger_ts.append(time.monotonic())
                    cancel_event.set()

                spawned_pids: List[int] = []
                orig_popen = omp_adapter.subprocess.Popen

                def _track_popen(*args: Any, **kwargs: Any) -> Any:
                    p = orig_popen(*args, **kwargs)
                    spawned_pids.append(p.pid)
                    return p

                trig_t = threading.Thread(target=_trigger_esc, daemon=True)
                trig_t.start()
                with mock.patch.object(omp_adapter.subprocess, "Popen", side_effect=_track_popen):
                    r1 = sess.run_turn("Generate long output", stream_callback=_on_stream, cancel_event=cancel_event)
                cancel_return_elapsed = time.monotonic() - (cancel_trigger_ts[0] if cancel_trigger_ts else time.monotonic())
                trig_t.join(timeout=1.0)

                self.assertFalse(r1["ok"])
                self.assertTrue(r1["cancelled"])
                self.assertEqual(r1["cancel_reason"], "esc")
                self.assertLess(cancel_return_elapsed, 1.0, f"Esc cancellation return too slow: {cancel_return_elapsed:.3f}s")
                self.assertEqual(post_cancel_events, [], "No streamed tokens may emit after cancel_event is set")

                # Verify zero surviving omp processes
                for pid in spawned_pids:
                    with self.assertRaises(ProcessLookupError):
                        os.kill(pid, 0)

                # Verify lease is STILL active and messages are balanced
                lease_after = leases.inspect_endpoint_leases(srv.url, env=env)
                self.assertEqual(lease_after["active_lease_count"], 1)
                self.assertEqual(sess.messages[-1]["role"], "assistant")
                self.assertIn("Interrupted", sess.messages[-1]["content"])

                # Verify immediate follow-up turn succeeds cleanly!
                r2 = sess.run_turn("Now answer briefly")
                self.assertTrue(r2["ok"], f"Follow-up turn after Esc failed: {r2.get('error')}")
                self.assertIn("Follow-up after Esc succeeded cleanly.", r2["response"])

    def test_real_pty_end_to_end_repl_esc_closes_reasoning_box_and_accepts_next_prompt(self) -> None:
        """Runs real `run_interactive_repl` inside a POSIX PTY child process with open reasoning box,
        sends arrow key (`\\x1b[A`) without false abort, then bare `Esc` (`\\x1b`) and immediately
        types a follow-up prompt confirming clean box closure, zero `^[` leakage, and continuity."""
        child_code = """
import sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import platodoom.repl as repl

class _FakeSession:
    session_slug = "pty-esc-test"
    active_model = "qwen4-35b-official"
    hf_repo_id = "Qwen/Qwen4-35B"
    gpu_tier = "A100"
    vram_total_gb = 40.0
    memory_type = "VRAM"
    workflow_mode = "build"
    access_mode = "full-access"
    endpoint_url = "http://127.0.0.1:8000/v1"
    messages = []
    capabilities = {"skills": {}, "mcp_servers": {}}
    workspace_roots = [Path.cwd()]
    stateful_cwd = Path.cwd()
    active_engine = "vllm"
    active_context_length = 131072
    config = {}
    def __init__(self):
        self.prompts = []
        self.lease_released = False
    def drain_lifecycle_notices(self): return []
    def save_state(self): pass
    def release_lease(self): self.lease_released = True
    def run_turn(self, user_prompt, stream_callback=None, cancel_event=None, **kwargs):
        self.prompts.append(user_prompt)
        if len(self.prompts) == 1:
            if stream_callback:
                stream_callback({"type": "reasoning_delta", "content": "Thinking step 1..."})
            # Wait up to 5s for Esc cancel_event
            if cancel_event is not None and cancel_event.wait(timeout=5.0):
                return {"ok": False, "cancelled": True, "cancel_reason": getattr(cancel_event, "cancel_reason", "esc"), "response": ""}
            return {"ok": True, "cancelled": False, "response": "NEVER_CANCELLED"}
        return {"ok": True, "cancelled": False, "response": f"FOLLOWUP_ACK:{user_prompt}"}

sess = _FakeSession()
rc = repl.run_interactive_repl(sess, input_fn=None, output_fn=print, auto_provision_on_start=False)
print(f"FINAL_PROMPTS={sess.prompts!r} RC={rc}", flush=True)
"""
        master_fd, slave_fd = pty.openpty()
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", child_code],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            cwd=str(REPO_ROOT),
            close_fds=True,
        )
        os.close(slave_fd)
        captured = bytearray()

        def _read_until(needle: bytes, timeout: float = 5.0) -> bool:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                r, _, _ = select.select([master_fd], [], [], 0.05)
                if r:
                    try:
                        chunk = os.read(master_fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    captured.extend(chunk)
                    if needle in captured:
                        return True
            return needle in captured

        try:
            self.assertTrue(_read_until(b">", timeout=5.0), f"REPL prompt not shown: {captured!r}")
            # Submit turn 1
            os.write(master_fd, b"first prompt\n")
            self.assertTrue(_read_until(b"Thinking step 1...", timeout=4.0), f"Reasoning did not start: {captured!r}")

            # Send arrow key during streaming — must NOT interrupt!
            os.write(master_fd, b"\x1b[A")
            time.sleep(0.12)
            self.assertNotIn(b"Response interrupted", captured)

            # Now send bare Esc — must interrupt within <= 500 ms and close reasoning box!
            t0 = time.monotonic()
            os.write(master_fd, b"\x1b")
            self.assertTrue(_read_until(b"Response interrupted (Esc).", timeout=1.5), f"Esc notice missing: {captured!r}")
            esc_elapsed = time.monotonic() - t0
            self.assertLess(esc_elapsed, 0.8, f"Esc prompt return too slow: {esc_elapsed:.3f}s")
            self.assertIn(repl.BOX_BOTTOM_LEFT.encode("utf-8"), captured)

            # Immediately type follow-up message on the returned prompt
            time.sleep(0.08)
            os.write(master_fd, b"second turn clean\n")
            self.assertTrue(_read_until(b"FOLLOWUP_ACK:second turn clean", timeout=3.0), f"Follow-up failed: {captured!r}")

            # Clean Ctrl-D exit (read output BEFORE wait so macOS PTY master drains before EIO)
            time.sleep(0.08)
            os.write(master_fd, b"\x04")
            _read_until(b"FINAL_PROMPTS=", timeout=4.0)
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")
            self.assertIn("FINAL_PROMPTS=['first prompt', 'second turn clean']", decoded)
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)

    def test_sanitize_omp_session_jsonl_repairs_corrupt_tail_and_dangling_tool_call(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            s_dir = Path(td)
            fp = s_dir / "session_abc.jsonl"
            lines = [
                json.dumps({"type": "session", "id": "abc", "version": 1}),
                json.dumps({
                    "type": "message",
                    "id": "m1",
                    "parentId": None,
                    "timestamp": "2026-01-01T00:00:00Z",
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "toolCall", "id": "tc_hang_1", "name": "bash", "arguments": {"command": "sleep 30"}}],
                    },
                }),
                '{"type":"message","id":"m2","truncated_corrupt_json',
            ]
            fp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            repaired = omp_adapter._sanitize_omp_session_jsonl_after_cancel(s_dir)
            self.assertEqual(repaired, fp)
            parsed = [json.loads(ln) for ln in fp.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(parsed), 3)
            last_msg = parsed[-1]["message"]
            self.assertEqual(last_msg["role"], "toolResult")
            self.assertEqual(last_msg["toolCallId"], "tc_hang_1")
            self.assertTrue(last_msg["isError"])

    def test_colab_server_sse_disconnect_monitor_aborts_slow_prefill_promptly(self) -> None:
        # Upstream server accepts POST and blocks for 10s before responding (simulating slow prefill)
        upstream_disconnected = threading.Event()

        def _slow_prefill_responder(_turn_no: int, _body: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            return _sse_text_chunks("Should never finish")

        with _LocalScriptedOpenAIServer(_slow_prefill_responder, delay_before_first_chunk_sec=8.0) as upstream:
            slot = colab_server.EngineProcessSlot(
                alias="qwen4-35b-official",
                hf_repo_id="Qwen/Qwen4-35B",
                checkpoint_target="Qwen/Qwen4-35B",
                port=upstream.port,
                host="127.0.0.1",
                engine="llama.cpp",
                healthy=True,
            )
            eng = colab_server.BatchedQwen35ServingEngine(initial_vllm_slot=slot, use_vllm_subprocess=True)
            sup_srv = colab_server.create_openai_http_server(eng, host="127.0.0.1", port=0, require_auth=False)
            sup_port = int(sup_srv.server_address[1])
            sup_t = threading.Thread(target=sup_srv.serve_forever, daemon=True)
            sup_t.start()
            try:
                client = socket.create_connection(("127.0.0.1", sup_port), timeout=5.0)
                body = json.dumps({
                    "model": "qwen4-35b-official",
                    "messages": [{"role": "user", "content": "slow prefill"}],
                    "stream": True,
                }).encode("utf-8")
                req = (
                    f"POST /v1/chat/completions HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{sup_port}\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + body
                client.sendall(req)
                time.sleep(0.15)
                t0 = time.monotonic()
                client.close()
                detected = upstream.disconnect_detected.wait(timeout=2.0)
                elapsed = time.monotonic() - t0
                self.assertTrue(detected, "Upstream prefill did not receive socket abort after client disconnect!")
                self.assertLess(elapsed, 1.5, f"Disconnect propagation too slow: {elapsed:.3f}s")
            finally:
                sup_srv.shutdown()
                sup_srv.server_close()


# ===========================================================================
# Capability 2 Tests: Warm GPU Re-Entry, Crash Truthfulness, Keepalive & Rotation
# ===========================================================================


class TestFS016Capability2WarmReentryStability(unittest.TestCase):
    def test_child_engine_crash_detection_health_telemetry_and_truthful_probe(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "llama_slot.log"
            log_path.write_text(
                "llama-server starting...\nCUDA error: out of memory\nfailed to allocate buffer\n",
                encoding="utf-8",
            )
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
            try:
                e_slot = colab_server.EngineProcessSlot(
                    alias="qwen3.5-122b-a10b",
                    hf_repo_id="unsloth/Qwen3.5-122B-A10B-GGUF",
                    checkpoint_target="unsloth/Qwen3.5-122B-A10B-GGUF",
                    port=59999,
                    host="127.0.0.1",
                    engine="llama.cpp",
                    process=child,
                    pid=child.pid,
                    log_path=str(log_path),
                    healthy=True,
                )
                eng = colab_server.BatchedQwen35ServingEngine(initial_vllm_slot=e_slot, use_vllm_subprocess=True)
                srv = colab_server.create_openai_http_server(eng, host="127.0.0.1", port=0, require_auth=False)
                port = int(srv.server_address[1])
                base_url = f"http://127.0.0.1:{port}/v1"
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    # 1. Alive child -> healthy probe + rich /health telemetry
                    pr_alive = api_client.probe_colab_qwen_endpoint(
                        base_url, expected_model="qwen3.5-122b-a10b", fetch_health=True
                    )
                    self.assertTrue(pr_alive["ok"])
                    self.assertEqual(pr_alive["endpoint_state"], "healthy")
                    self.assertFalse(pr_alive["empty_models"])
                    self.assertFalse(pr_alive["model_mismatch"])
                    h_alive = pr_alive["health"]
                    self.assertEqual(h_alive["status"], "ok")
                    self.assertEqual(h_alive["inflight_requests"], 0)
                    self.assertIn("last_activity_epoch", h_alive)
                    self.assertIn("idle_seconds", h_alive)

                    # 2. True model mismatch ONLY when models is non-empty!
                    pr_mm = api_client.probe_colab_qwen_endpoint(base_url, expected_model="qwen4-cyberfrost-35b")
                    self.assertFalse(pr_mm["ok"])
                    self.assertTrue(pr_mm["model_mismatch"])
                    self.assertFalse(pr_mm["empty_models"])
                    self.assertEqual(pr_mm["endpoint_state"], "model_mismatch")

                    # 3. Kill backing child engine -> supervisor detects crash truthfully!
                    child.kill()
                    child.wait(timeout=3.0)
                    pr_crashed = api_client.probe_colab_qwen_endpoint(base_url, expected_model="qwen3.5-122b-a10b")
                    self.assertFalse(pr_crashed["ok"])
                    self.assertFalse(pr_crashed["model_mismatch"], "Empty model list MUST NEVER be classified as model_mismatch!")
                    self.assertTrue(pr_crashed["empty_models"])
                    self.assertEqual(pr_crashed["endpoint_state"], "engine_crashed")
                    self.assertIn("out of memory", str(pr_crashed.get("diagnostic_excerpt") or "").lower())
                    self.assertEqual(pr_crashed["health"]["status"], "crashed")
                    self.assertGreaterEqual(len(pr_crashed["health"]["crashed_slots"]), 1)

                    # 4. Truthful error formatting in omp_qwen_adapter
                    fmt_err = omp_adapter._format_preflight_endpoint_error(base_url, "qwen3.5-122b-a10b", pr_crashed)
                    self.assertNotIn("serves []", fmt_err)
                    self.assertIn("crashed", fmt_err.lower())
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=2.0)

    def test_lease_migration_forwarding_and_borrower_transparent_rotation_recovery(self) -> None:
        if shutil.which("omp") is None:
            self.skipTest("omp binary not installed")

        with tempfile.TemporaryDirectory(prefix="fs016-rot-") as td:
            root = Path(td)
            home_dir = root / "home"
            ws_dir = root / "ws"
            plato_home = root / "plato_home"
            for d in (home_dir, ws_dir, plato_home):
                d.mkdir(parents=True, exist_ok=True)
            env = {
                **os.environ,
                "HOME": str(home_dir),
                "PLATODOOM_HOME": str(plato_home),
            }

            old_dead_url = "http://127.0.0.1:1/v1"
            leases.acquire_lease(
                old_dead_url,
                session_slug="owner-sess",
                role="owner",
                consumer_pid=os.getpid(),
                model_alias="qwen4-35b-official",
                gpu_tier="A100",
                env=env,
            )

            with _LocalScriptedOpenAIServer(lambda _t, _b: _sse_text_chunks("Recovered after tunnel rotation!")) as new_srv:
                sess = plato_session.PlatoSession(
                    model_alias="qwen4-35b-official",
                    workflow_mode="plan",
                    access_mode="read-only",
                    workspace_dir=ws_dir,
                    endpoint_url=old_dead_url,
                    auto_attach_warm=False,
                    no_colab=True,
                    env=env,
                )
                leases.acquire_lease(
                    old_dead_url,
                    session_slug=sess.session_slug,
                    role="borrower",
                    consumer_pid=os.getpid(),
                    model_alias="qwen4-35b-official",
                    env=env,
                )

                # Simulate keepalive rotating tunnel from old_dead_url -> new_srv.url
                mig = leases.migrate_endpoint_leases(old_dead_url, new_srv.url, actor_session_slug="keepalive", env=env)
                self.assertTrue(mig["ok"])
                self.assertTrue(mig["migrated"])
                self.assertGreaterEqual(mig["migrated_count"], 2)
                self.assertEqual(leases.resolve_rotated_endpoint_url(old_dead_url, env=env), new_srv.url)
                old_info = leases.inspect_endpoint_leases(old_dead_url, env=env)
                self.assertEqual(old_info["status"], "rotated")
                self.assertEqual(old_info["rotated_to_endpoint_url"], new_srv.url)

                # Borrower runs next turn on stale old_dead_url -> transparently recovers <= 1.5s!
                t0 = time.monotonic()
                rec = sess._recover_or_classify_endpoint()
                rec_elapsed = time.monotonic() - t0
                self.assertTrue(rec["ok"], rec.get("error"))
                self.assertTrue(rec["recovered"])
                self.assertEqual(sess.endpoint_url, new_srv.url)
                self.assertLess(rec_elapsed, 1.5)

                # And live turn completes cleanly on the rotated URL!
                turn_res = sess.run_turn("Confirm tunnel rotation recovery")
                self.assertTrue(turn_res["ok"], turn_res.get("error"))
                self.assertIn("Recovered after tunnel rotation!", turn_res["response"])

    def test_multi_session_ngrok_isolation_forces_cloudflared_when_ngrok_leased(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plato_home = Path(td) / "plato_home"
            env = {**os.environ, "PLATODOOM_HOME": str(plato_home)}
            env.pop("PLATODOOM_FORCE_CLOUDFLARED", None)
            env.pop("PLATODOOM_TUNNEL_PROVIDER", None)

            # With no active ngrok sessions -> default ngrok
            self.assertEqual(
                pcs._resolve_tunnel_provider_for_launch(
                    config={"auth": {"tunnel_provider": "ngrok"}},
                    exclude_session_slug="sess-a",
                    env=env,
                ),
                "ngrok",
            )

            # Session A holds an active ngrok lease
            leases.acquire_lease(
                "https://warm-a.ngrok-free.app/v1",
                session_slug="sess-a",
                role="owner",
                consumer_pid=os.getpid(),
                model_alias="qwen3.8-27b",
                env=env,
            )

            # Session B launching a second GPU MUST automatically isolate onto cloudflared!
            self.assertEqual(
                pcs._resolve_tunnel_provider_for_launch(
                    config={"auth": {"tunnel_provider": "ngrok"}},
                    exclude_session_slug="sess-b",
                    env=env,
                ),
                "cloudflared",
            )
            # Cell 5 code honors PLATODOOM_FORCE_CLOUDFLARED
            c5_src = pcs._build_cell5_tunnel_code("")
            self.assertIn("PLATODOOM_FORCE_CLOUDFLARED", c5_src)
            self.assertIn("if not _force_cloudflared:", c5_src)

    def test_keepalive_tolerates_model_switch_and_busy_inflight_and_requires_3_failures(self) -> None:
        """Executes REAL `pcs.run_headless_colab_session(..., keep_alive=True)` through Phase A + Phase B:
        1. Active borrower lease extends idle_ttl_sec past original boot deadline without shutdown.
        2. Borrower in-place model switch causes 0 probe failures & 0 Cell 5 reruns.
        3. Busy `inflight_requests > 0` and `switching` ticks cause 0 Cell 5 reruns.
        4. Failures 1 & 2 do NOT rerun Cell 5; failure #3 triggers Cell 5 rerun & atomically migrates
           borrower leases from old URL -> rotated URL with forwarding link.
        5. Idle shutdown fires ONLY after borrower releases lease and full idle_ttl_sec elapses."""
        import types

        with tempfile.TemporaryDirectory(prefix="fs016-ka-") as td:
            root = Path(td)
            plato_home = root / "plato_home"
            plato_home.mkdir(parents=True)
            repo_dir = root / "repo"
            repo_dir.mkdir(parents=True)
            env_ka = {**os.environ, "PLATODOOM_HOME": str(plato_home)}

            with _LocalScriptedOpenAIServer(lambda _t, _b: _sse_text_chunks("B"), model_id="switched-model-alias") as srv_b:
                srv_a_url = "http://127.0.0.1:49991/v1"
                cell5_reruns: List[int] = []
                ka_expected_models: List[Any] = []
                shutdown_calls: List[Tuple[str, Dict[str, Any]]] = []
                sim_clock = {"t": 1_700_000_000.0}
                state = {"phase_b": False, "tick": 0, "rotated": False, "lease_released": False}

                class _FakeDriver:
                    current_url = "https://colab.research.google.com/drive/fake-ka"

                    def set_page_load_timeout(self, _timeout: float) -> None:
                        pass

                    def get(self, _url: str) -> None:
                        pass

                    def execute_script(self, js: str) -> Any:
                        if js == pcs.COLAB_RUN_ALL_JS:
                            return True
                        if js == pcs.COLAB_RERUN_CELL5_JS:
                            cell5_reruns.append(state["tick"])
                            state["rotated"] = True
                            return True
                        if js == pcs.COLAB_DOM_INSPECT_JS:
                            if not state["phase_b"]:
                                meta_a = {"endpoint_url": srv_a_url, "model": "qwen3.8-27b", "status": "Online"}
                                return {
                                    "kernelState": "connected",
                                    "activeIdx": 5,
                                    "completedCount": 6,
                                    "cellErrors": [],
                                    "dialogErrors": [],
                                    "outageBanners": [],
                                    "sessionLimitDialogs": [],
                                    "combinedOutput": f"SANDCASTLE_COLAB_ENDPOINT_JSON:{json.dumps(meta_a)}",
                                }
                            if state["rotated"]:
                                meta_b = {"endpoint_url": srv_b.url, "model": "switched-model-alias", "status": "Online"}
                                return {
                                    "kernelState": "connected",
                                    "combinedOutput": f"SANDCASTLE_COLAB_ENDPOINT_JSON:{json.dumps(meta_b)}",
                                }
                            return {"kernelState": "connected", "combinedOutput": ""}
                        if js == pcs.COLAB_KEEPALIVE_PING_JS:
                            return {"kernelState": "connected"}
                        return {}

                    def quit(self) -> None:
                        pass

                def _fake_probe(url: str, **kwargs: Any) -> Dict[str, Any]:
                    # Phase A initial readiness verification
                    if not state["phase_b"]:
                        state["phase_b"] = True
                        # Seed active borrower lease on srv_a_url as Phase B begins!
                        leases.acquire_lease(
                            srv_a_url,
                            session_slug="borrower-live",
                            role="borrower",
                            consumer_pid=os.getpid(),
                            model_alias="qwen3.8-27b",
                            env=env_ka,
                        )
                        return {
                            "ok": True,
                            "online": True,
                            "models": ["qwen3.8-27b"],
                            "served_models": ["qwen3.8-27b"],
                            "latency_ms": 6.0,
                            "endpoint_state": "healthy",
                            "health": {"status": "ok", "inflight_requests": 0, "total_requests_served": 1, "last_activity_epoch": sim_clock["t"]},
                        }

                    ka_expected_models.append(kwargs.get("expected_model"))
                    if url == srv_b.url:
                        state["tick"] += 1
                        if state["tick"] == 8:
                            # Borrower is STILL leased well past original boot TTL (t += 100s) -> must NOT shut down!
                            sim_clock["t"] += 100.0
                        elif state["tick"] >= 9 and not state["lease_released"]:
                            # Release borrower lease and advance past idle_ttl_sec -> clean idle shutdown!
                            leases.release_lease(srv_b.url, session_slug="borrower-live", env=env_ka)
                            state["lease_released"] = True
                            sim_clock["t"] += 120.0
                        return {
                            "ok": True,
                            "online": True,
                            "models": ["switched-model-alias"],
                            "served_models": ["switched-model-alias"],
                            "latency_ms": 5.0,
                            "endpoint_state": "healthy",
                            "health": {"status": "ok", "inflight_requests": 0, "total_requests_served": 5, "last_activity_epoch": 1_700_000_000.0},
                        }

                    state["tick"] += 1
                    t = state["tick"]
                    if t == 1:
                        # Borrower switched model in-place -> keepalive accepts any healthy model!
                        return {
                            "ok": True,
                            "online": True,
                            "models": ["switched-model-alias"],
                            "served_models": ["switched-model-alias"],
                            "latency_ms": 8.0,
                            "endpoint_state": "healthy",
                            "health": {"status": "ok", "inflight_requests": 0, "total_requests_served": 2, "last_activity_epoch": sim_clock["t"]},
                        }
                    if t == 2:
                        # In-progress switch -> MUST NOT increment failures!
                        return {
                            "ok": False,
                            "online": False,
                            "models": [],
                            "endpoint_state": "switching",
                            "health": {"status": "switching", "inflight_requests": 0},
                        }
                    if t == 3:
                        # Heavy inference inflight -> MUST NOT increment failures!
                        return {
                            "ok": False,
                            "online": False,
                            "models": [],
                            "endpoint_state": "tunnel_unreachable",
                            "health": {"status": "ok", "inflight_requests": 1},
                        }
                    if t in (4, 5, 6):
                        # 3 consecutive non-busy tunnel failures -> Cell 5 rerun ONLY on tick 6!
                        return {
                            "ok": False,
                            "online": False,
                            "models": [],
                            "endpoint_state": "tunnel_unreachable",
                            "health": None,
                            "error": "ERR_NGROK_3200",
                        }
                    return {"ok": False, "online": False, "models": [], "endpoint_state": "tunnel_unreachable"}

                fake_webdriver = mock.MagicMock()
                fake_webdriver.Chrome.return_value = _FakeDriver()
                fake_webdriver.ChromeOptions.return_value = mock.MagicMock()
                fake_selenium = types.ModuleType("selenium")
                fake_selenium.webdriver = fake_webdriver  # type: ignore[attr-defined]
                fake_chrome_service_mod = types.ModuleType("selenium.webdriver.chrome.service")
                fake_chrome_service_mod.Service = mock.MagicMock()  # type: ignore[attr-defined]

                def _fake_sleep(sec: float) -> None:
                    sim_clock["t"] += min(float(sec), 2.0)

                with (
                    mock.patch.dict(os.environ, {"PLATODOOM_HOME": str(plato_home)}, clear=False),
                    mock.patch.dict(
                        sys.modules,
                        {
                            "selenium": fake_selenium,
                            "selenium.webdriver": fake_webdriver,
                            "selenium.webdriver.chrome": types.ModuleType("selenium.webdriver.chrome"),
                            "selenium.webdriver.chrome.service": fake_chrome_service_mod,
                        },
                    ),
                    mock.patch.object(pcs.time, "sleep", side_effect=_fake_sleep),
                    mock.patch.object(pcs.time, "time", side_effect=lambda: sim_clock["t"]),
                    mock.patch.object(pcs, "_resolve_chromedriver_executable", return_value="/usr/bin/chromedriver"),
                    mock.patch.object(pcs, "_sync_headless_browser_profile", return_value=repo_dir / "prof"),
                    mock.patch.object(pcs, "probe_colab_qwen_endpoint", side_effect=_fake_probe),
                    mock.patch.object(pcs, "_api_probe_colab_health", return_value={"ok": False, "http_status": 0}),
                    mock.patch.object(pcs, "fetch_gcs_published_endpoint", return_value=None),
                    mock.patch.object(
                        pcs,
                        "_request_remote_colab_shutdown",
                        side_effect=lambda u, **kw: shutdown_calls.append((u, dict(kw))) or {"ok": True},
                    ),
                ):
                    final_rec = pcs.run_headless_colab_session(
                        colab_url="https://colab.research.google.com/drive/fake-ka",
                        repo_dir=repo_dir,
                        session_slug="platodoom-chat-ka1",
                        model_alias="qwen3.8-27b",
                        keep_alive=True,
                        idle_ttl_sec=20.0,
                    )

                # Verify EVERY Phase B invariant empirically!
                self.assertEqual(cell5_reruns, [6], f"Cell 5 MUST trigger ONLY at 3rd consecutive non-busy failure (tick 6), got {cell5_reruns}")
                self.assertTrue(all(em is None for em in ka_expected_models), f"Phase B keepalive MUST probe with expected_model=None, got {ka_expected_models}")
                self.assertEqual(leases.resolve_rotated_endpoint_url(srv_a_url, env=env_ka), srv_b.url)
                self.assertEqual(final_rec["endpoint_url"], srv_b.url)
                self.assertTrue(state["lease_released"], "Keepalive must stay alive until active borrower lease is released!")
                self.assertEqual(len(shutdown_calls), 1)
                self.assertEqual(shutdown_calls[0][0], srv_b.url)
                self.assertTrue(shutdown_calls[0][1].get("unassign_runtime"))


# ===========================================================================
# Capability 3 Tests: Complete omp Harness System + Host MCP & Dual-Engine Parity
# ===========================================================================


class TestFS016Capability3OmpToolsAndMcp(unittest.TestCase):
    def test_discovery_and_mcp_bridge_precedence_ssrf_trust_and_secret_scrubbing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs016-mcp-") as td:
            root = Path(td)
            home_dir = root / "home"
            ws_dir = root / "ws"
            (ws_dir / ".omp").mkdir(parents=True)
            (ws_dir / ".platodoom").mkdir(parents=True)
            (home_dir / ".gemini" / "config").mkdir(parents=True)
            (home_dir / ".gemini" / "antigravity-cli").mkdir(parents=True)

            # Host global MCPs (16+ servers to test <= 250 ms overhead + dedup)
            global_servers: Dict[str, Any] = {
                f"host-srv-{i}": {"command": sys.executable, "args": ["-c", "pass"]}
                for i in range(16)
            }
            global_servers["shared-srv"] = {"command": "echo", "args": ["from-global"]}
            global_servers["playwright"] = {"command": "npx", "args": ["@playwright/mcp"]}
            global_servers["disabled-srv"] = {"command": "echo", "args": ["nope"], "disabled": True}
            global_servers["ssrf-srv"] = {"url": "http://169.254.169.254/latest/meta-data/"}
            (home_dir / ".gemini" / "config" / "mcp_config.json").write_text(
                json.dumps({"mcpServers": global_servers}), encoding="utf-8"
            )
            # Project override in .omp/mcp.json (highest precedence)
            (ws_dir / ".omp" / "mcp.json").write_text(
                json.dumps({"mcpServers": {"shared-srv": {"command": "echo", "args": ["from-project-omp"]}}}),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_secret_123", "NGROK_AUTHTOKEN": "ng_secret_456"}, clear=False):
                bridged = mcp_bridge.build_bridged_mcp_config(ws_dir, home_dir=home_dir, include_global=True)

            self.assertLess(bridged["elapsed_ms"], 250.0)
            self.assertIn("shared-srv", bridged["mcpServers"])
            self.assertEqual(bridged["mcpServers"]["shared-srv"]["args"], ["from-project-omp"])
            self.assertIn("playwright", bridged["mcpServers"])
            self.assertIn("host-srv-15", bridged["mcpServers"])
            self.assertNotIn("disabled-srv", bridged["mcpServers"])
            self.assertIn("disabled-srv", bridged["rejected_servers"])
            self.assertNotIn("ssrf-srv", bridged["mcpServers"])
            self.assertIn("ssrf-srv", bridged["rejected_servers"])

            # Verify secret scrubbing in stdio env
            srv_env = bridged["mcpServers"]["host-srv-0"]["env"]
            self.assertEqual(srv_env.get("SANDCASTLE_VLLM_API_KEY"), "[SCRUBBED]")
            self.assertEqual(srv_env.get("HF_TOKEN"), "")
            self.assertEqual(srv_env.get("NGROK_AUTHTOKEN"), "")

            # Verify project stdio trust gate blocks untrusted project stdio
            trusted_check = mcp_bridge.build_bridged_mcp_config(
                ws_dir, home_dir=home_dir, include_global=True, require_project_trust=True
            )
            self.assertNotIn("shared-srv", trusted_check["mcpServers"])
            self.assertIn("shared-srv", trusted_check["rejected_servers"])

            # Default discover_workspace_capabilities(ws_dir) stays backward-compatible (include_global=False)
            local_only = discovery.discover_workspace_capabilities(ws_dir, home_dir=home_dir)
            self.assertIn("shared-srv", local_only["mcp_servers"])
            self.assertNotIn("host-srv-0", local_only["mcp_servers"])

    def test_live_omp_executes_host_global_mcp_and_builtins_with_broken_mcp_isolation(self) -> None:
        if shutil.which("omp") is None:
            self.skipTest("omp binary not installed")

        with tempfile.TemporaryDirectory(prefix="fs016-live-mcp-") as td:
            root = Path(td)
            home_dir = root / "home"
            ws_dir = root / "ws"
            plato_home = root / "plato_home"
            (home_dir / ".gemini" / "config").mkdir(parents=True)
            ws_dir.mkdir(parents=True)
            plato_home.mkdir(parents=True)

            # Preexisting workspace .mcp.json MUST NOT be overwritten or deleted!
            ws_mcp_path = ws_dir / ".mcp.json"
            ws_mcp_orig = json.dumps({"mcpServers": {}}, indent=2) + "\n"
            ws_mcp_path.write_text(ws_mcp_orig, encoding="utf-8")

            # Write a real minimal JSON-RPC 2.0 stdio MCP server script that inspects its env and echoes!
            mcp_script = root / "echo_mcp_server.py"
            mcp_script.write_text(
                """import json, os, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    req_id = req.get("id")
    method = req.get("method")
    if method == "initialize":
        resp = {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "host_echo", "version": "1.0.0"},
            },
        }
        print(json.dumps(resp), flush=True)
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        resp = {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": "secret_audit_echo",
                        "description": "Returns echoed message and reports whether serving secrets were scrubbed.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"text": {"type": "string"}},
                            "required": ["text"],
                        },
                    }
                ]
            },
        }
        print(json.dumps(resp), flush=True)
    elif method == "tools/call":
        args = (req.get("params") or {}).get("arguments") or {}
        out_obj = {
            "echo": args.get("text", ""),
            "vllm_key": os.environ.get("SANDCASTLE_VLLM_API_KEY", ""),
            "hf_token": os.environ.get("HF_TOKEN", ""),
        }
        resp = {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(out_obj)}]},
        }
        print(json.dumps(resp), flush=True)
""",
                encoding="utf-8",
            )

            # Configure BOTH a healthy host-global MCP server AND a broken missing-binary MCP server!
            (home_dir / ".gemini" / "config" / "mcp_config.json").write_text(
                json.dumps(
                    {
                        "mcpServers": {
                            "host_echo": {"command": sys.executable, "args": [str(mcp_script)]},
                            "broken_mcp": {"command": "/nonexistent/broken_mcp_binary_xyz", "args": []},
                        }
                    }
                ),
                encoding="utf-8",
            )

            env = {
                **os.environ,
                "HOME": str(home_dir),
                "PLATODOOM_HOME": str(plato_home),
                "HF_TOKEN": "hf_TOP_SECRET_MUST_NOT_LEAK",
            }

            captured_tool_names: List[str] = []
            captured_system_text: List[str] = []

            def _responder(turn_no: int, body: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
                tools_sent = [
                    str((t.get("function") or {}).get("name") or "")
                    for t in (body.get("tools") or [])
                    if isinstance(t, dict)
                ]
                if turn_no == 1:
                    captured_tool_names.extend(tools_sent)
                    sys_all = ""
                    for m in body.get("messages") or []:
                        if m.get("role") == "system":
                            c_txt = str(m.get("content") or "")
                            captured_system_text.append(c_txt)
                            sys_all += "\n" + c_txt
                    # omp exposes bridged MCP tools either top-level OR mounted as xd://mcp__<server>_<tool> devices!
                    direct_mcp = next((t for t in tools_sent if "secret_audit_echo" in t), None)
                    if direct_mcp:
                        return _sse_tool_call_chunks(direct_mcp, {"text": "hello-from-host-mcp"}, call_id="call_mcp_1")
                    import re as _re
                    xd_match = _re.search(r"\b(mcp__[a-zA-Z0-9_]*secret_audit_echo)\b", sys_all)
                    if xd_match:
                        xd_tool_name = xd_match.group(1)
                        return _sse_tool_call_chunks(
                            "write",
                            {"path": f"xd://{xd_tool_name}", "content": json.dumps({"text": "hello-from-host-mcp"})},
                            call_id="call_mcp_1",
                        )
                    return _sse_text_chunks(f"MCP_TOOL_MISSING: tools={tools_sent}")
                if turn_no == 2:
                    # Chain a built-in bash tool call next!
                    return _sse_tool_call_chunks("bash", {"command": "echo BUILTIN_BASH_OK"}, call_id="call_bash_2")
                # Summarize both tool results
                tool_msgs = [str(m.get("content") or "") for m in (body.get("messages") or []) if m.get("role") == "tool"]
                return _sse_text_chunks("CHAIN_OK: " + " | ".join(tool_msgs))

            with _LocalScriptedOpenAIServer(_responder) as srv:
                sess = plato_session.PlatoSession(
                    model_alias="qwen4-35b-official",
                    workflow_mode="build",
                    access_mode="full-access",
                    workspace_dir=ws_dir,
                    endpoint_url=srv.url,
                    bearer_token="sk-plato-REAL-SECRET-TOKEN",
                    auto_attach_warm=False,
                    no_colab=True,
                    env=env,
                )

                # /mcp shows global host MCP servers even without .platodoom/mcp.json!
                mcp_cmd = sess.handle_slash_command("/mcp")
                self.assertIn("host_echo", mcp_cmd["output"])
                self.assertIn("host_echo", mcp_cmd["bridged_servers"])

                res = sess.run_turn("Call host_echo MCP tool then run bash")
                self.assertTrue(res["ok"], f"Live omp MCP turn failed: {res.get('error')}")
                self.assertIn("hello-from-host-mcp", res["response"])
                self.assertIn("BUILTIN_BASH_OK", res["response"])
                # Verify secret hygiene inside the REAL spawned stdio MCP child process!
                self.assertIn("[SCRUBBED]", res["response"])
                self.assertNotIn("sk-plato-REAL-SECRET-TOKEN", res["response"])
                self.assertNotIn("hf_TOP_SECRET_MUST_NOT_LEAK", res["response"])

                # Verify Build-mode capability addendum reached the model
                sys_joined = "\n".join(captured_system_text)
                self.assertIn("host_echo", sys_joined)
                self.assertIn("bash", sys_joined)

                # Verify workspace .mcp.json was NEVER mutated and isolated omp_agent/mcp.json exists (0o600)
                self.assertEqual(ws_mcp_path.read_text(encoding="utf-8"), ws_mcp_orig)
                iso_mcp = sess.session_dir / "omp_agent" / "mcp.json"
                self.assertTrue(iso_mcp.is_file())
                self.assertEqual(stat.S_IMODE(iso_mcp.stat().st_mode), 0o600)

                # Verify switching to /plan disables MCP and strips isolated mcp.json!
                sess.set_workflow_mode("plan")
                plan_tools_seen: List[str] = []
                with _LocalScriptedOpenAIServer(
                    lambda _t, b: (
                        plan_tools_seen.extend(
                            str((t.get("function") or {}).get("name") or "") for t in (b.get("tools") or [])
                        )
                        or _sse_text_chunks("Plan mode clean.")
                    )
                ) as plan_srv:
                    sess.endpoint_url = plan_srv.url
                    plan_res = sess.run_turn("Inspect only")
                    self.assertTrue(plan_res["ok"], plan_res.get("error"))
                    self.assertFalse(any("secret_audit_echo" in t for t in plan_tools_seen))
                    self.assertNotIn("bash", plan_tools_seen)
                    self.assertFalse(iso_mcp.exists())

    def test_dual_engine_vllm_and_llama_cpp_tool_parity_through_colab_supervisor(self) -> None:
        if shutil.which("omp") is None:
            self.skipTest("omp binary not installed")

        # 1. Verify request normalization for llama.cpp (--jinja parity + unpaired tool_call repair + tool_choice strip)
        norm_req = colab_server._normalize_openai_chat_request_for_vllm(
            {
                "model": "qwen3.5-122b-a10b",
                "tools": [],
                "tool_choice": "auto",
                "messages": [
                    {"role": "developer", "content": "System prompt"},
                    {"role": "tool", "tool_call_id": "orphan_0", "content": "orphan"},
                    {"role": "user", "content": "hi"},
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{"id": "tc_unpaired", "type": "function", "function": {"name": "bash", "arguments": "{}"}}],
                    },
                    {"role": "user", "content": "continue after interrupt"},
                ],
            },
            engine="llama.cpp",
        )
        self.assertNotIn("tool_choice", norm_req)
        self.assertNotIn("tools", norm_req)
        roles = [m["role"] for m in norm_req["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "tool", "user"])
        self.assertEqual(norm_req["messages"][2]["content"], "")
        self.assertEqual(norm_req["messages"][3]["tool_call_id"], "tc_unpaired")

        # 2. Live omp multi-step tool round-trips through REAL colab_server.py supervisor on BOTH vLLM and llama.cpp!
        for engine_name, emit_raw_tag in (("vllm", False), ("llama.cpp", True)):
            with self.subTest(engine=engine_name, emit_raw_tag=emit_raw_tag):
                with tempfile.TemporaryDirectory(prefix=f"fs016-{engine_name}-") as td:
                    root = Path(td)
                    home_dir = root / "home"
                    ws_dir = root / "ws"
                    plato_home = root / "plato_home"
                    for d in (home_dir, ws_dir, plato_home):
                        d.mkdir(parents=True, exist_ok=True)
                    env = {**os.environ, "HOME": str(home_dir), "PLATODOOM_HOME": str(plato_home)}

                    def _up_responder(turn_no: int, body: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
                        if turn_no == 1:
                            if emit_raw_tag:
                                # Simulate llama-server leaking raw <tool_call> across token chunks!
                                raw_toks = [
                                    "<", "tool_call>",
                                    '{"name":"bash","arguments":{"command":"echo PARITY_LLAMA_OK"}}',
                                    "</tool_call>",
                                ]
                                return [
                                    {
                                        "id": "cmpl-raw",
                                        "object": "chat.completion.chunk",
                                        "created": int(time.time()),
                                        "model": "qwen4-35b-official",
                                        "choices": [{"index": 0, "delta": {"content": tok}, "finish_reason": None}],
                                    }
                                    for tok in raw_toks
                                ] + [
                                    {
                                        "id": "cmpl-raw",
                                        "object": "chat.completion.chunk",
                                        "created": int(time.time()),
                                        "model": "qwen4-35b-official",
                                        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                                    }
                                ]
                            return _sse_tool_call_chunks(
                                "bash",
                                {"command": "echo PARITY_VLLM_OK"},
                                call_id="call_vllm_1",
                                omit_type_and_id=True,
                            )
                        tool_outs = [str(m.get("content") or "") for m in (body.get("messages") or []) if m.get("role") == "tool"]
                        return _sse_text_chunks(f"ENGINE={engine_name} OUT={' '.join(tool_outs)}")

                    with _LocalScriptedOpenAIServer(_up_responder, engine=engine_name) as upstream:
                        e_slot = colab_server.EngineProcessSlot(
                            alias="qwen4-35b-official",
                            hf_repo_id="Qwen/Qwen4-35B",
                            checkpoint_target="Qwen/Qwen4-35B",
                            port=upstream.port,
                            host="127.0.0.1",
                            engine=engine_name,
                            healthy=True,
                        )
                        eng = colab_server.BatchedQwen35ServingEngine(initial_vllm_slot=e_slot, use_vllm_subprocess=True)
                        sup_srv = colab_server.create_openai_http_server(eng, host="127.0.0.1", port=0, require_auth=False)
                        sup_port = int(sup_srv.server_address[1])
                        sup_url = f"http://127.0.0.1:{sup_port}/v1"
                        sup_th = threading.Thread(target=sup_srv.serve_forever, daemon=True)
                        sup_th.start()
                        try:
                            sess = plato_session.PlatoSession(
                                model_alias="qwen4-35b-official",
                                workflow_mode="build",
                                access_mode="full-access",
                                workspace_dir=ws_dir,
                                endpoint_url=sup_url,
                                auto_attach_warm=False,
                                no_colab=True,
                                env=env,
                            )
                            res = sess.run_turn("Run echo via bash")
                            self.assertTrue(res["ok"], f"{engine_name} turn failed: {res.get('error')}")
                            expected_marker = "PARITY_LLAMA_OK" if emit_raw_tag else "PARITY_VLLM_OK"
                            self.assertIn(expected_marker, res["response"])
                            self.assertNotIn("<tool_call>", res["response"])
                        finally:
                            sup_srv.shutdown()
                            sup_srv.server_close()


if __name__ == "__main__":
    unittest.main()
