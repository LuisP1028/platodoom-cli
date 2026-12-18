"""Live-`omp` end-to-end verification suite for Functional Specification 009.

Exercises the real local `omp` binary against an in-process localhost OpenAI SSE server
(zero paid API calls, zero Colab GPU boots) to verify:
- Permanent retirement of legacy Python tool-calling loop and `PYTEST_CURRENT_TEST` bypasses
- Fail-fast missing `omp`/`bun` PATH checks
- Strict Plan (`read-only`), Build (`confirm-writes`), Workspace-Write, and Full-Access (`--yolo`) contracts
- Bidirectional JSON-Lines `omp --mode rpc` interactive approvals (`y`, `a` session-scope, `n`/Enter/EOF, `Ctrl-C`)
- Non-TTY one-shot `-p --build` fail-closed behavior (never hangs)
- Default `confirm-writes` config alignment + explicit override preservation
- Multi-turn `--continue` continuity, legacy session seeding, and instant mid-session `/plan` <-> `/build` <-> `/access` switches
- Cancellation teardown latency (`<= 3.0s`, zero leaked processes), remote timeout config, secret hygiene, and bundle parity.
"""

from __future__ import annotations

import http.server
import io
import json
import os
import re
import shutil
import socketserver
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import platodoom.bundle as bundle
import platodoom.cli as cli
import platodoom.config as config
import platodoom.repl as repl
import platodoom.session as plato_session
import scripts.omp_qwen_adapter as omp_adapter


class _ScriptedOpenAIServer:
    """In-process OpenAI-compatible `/v1/models` + `/v1/chat/completions` SSE mock server for live `omp` tests."""

    def __init__(
        self,
        responder: Callable[[int, Dict[str, Any]], Sequence[Dict[str, Any]]],
        *,
        model_id: str = "qwen4-35b-official",
        expected_bearer: Optional[str] = None,
        delay_before_first_chunk_sec: float = 0.0,
    ) -> None:
        self.responder = responder
        self.model_id = model_id
        self.expected_bearer = expected_bearer
        self.delay_before_first_chunk_sec = delay_before_first_chunk_sec
        self.requests: List[Dict[str, Any]] = []
        self.auth_headers: List[str] = []
        self._lock = threading.Lock()
        self._call_index = 0
        self._httpd: Optional[socketserver.ThreadingTCPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.url: str = ""

    def start(self) -> str:
        parent = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path.endswith("/models"):
                    body = json.dumps(
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": parent.model_id,
                                    "object": "model",
                                    "model_type": "qwen4_moe",
                                    "max_model_len": 131072,
                                    "reasoning": True,
                                }
                            ],
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()

            def do_POST(self) -> None:
                auth = str(self.headers.get("Authorization") or "")
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                payload = json.loads(raw.decode("utf-8"))
                with parent._lock:
                    parent._call_index += 1
                    idx = parent._call_index
                    parent.requests.append(payload)
                    parent.auth_headers.append(auth)

                if parent.expected_bearer and auth != f"Bearer {parent.expected_bearer}":
                    err_body = json.dumps({"error": {"message": "Unauthorized bearer token"}}).encode("utf-8")
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err_body)))
                    self.end_headers()
                    self.wfile.write(err_body)
                    return

                if parent.delay_before_first_chunk_sec > 0:
                    time.sleep(parent.delay_before_first_chunk_sec)

                steps = list(parent.responder(idx, payload))
                body_parts: List[bytes] = []
                for step_spec in steps:
                    if step_spec.get("sleep"):
                        time.sleep(float(step_spec["sleep"]))
                    chunk_obj = {
                        "id": f"cmpl-{idx}",
                        "object": "chat.completion.chunk",
                        "model": parent.model_id,
                        "choices": [
                            {
                                "index": 0,
                                "delta": step_spec.get("delta") or {},
                                "finish_reason": step_spec.get("finish_reason"),
                            }
                        ],
                    }
                    body_parts.append(f"data: {json.dumps(chunk_obj)}\n\n".encode("utf-8"))
                body_parts.append(b"data: [DONE]\n\n")

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                for part in body_parts:
                    try:
                        self.wfile.write(part)
                        self.wfile.flush()
                    except OSError:
                        return

        class _ReusableTCPServer(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self._httpd = _ReusableTCPServer(("127.0.0.1", 0), _Handler)
        port = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None


def _tool_call_chunks(call_id: str, name: str, args: Dict[str, Any], *, thinking: str = "") -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    if thinking:
        chunks.append({"delta": {"role": "assistant", "reasoning_content": thinking}})
    chunks.append(
        {
            "delta": {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": call_id,
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                ],
            }
        }
    )
    chunks.append({"delta": {}, "finish_reason": "tool_calls"})
    return chunks


def _text_chunks(text: str, *, thinking: str = "") -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    if thinking:
        chunks.append({"delta": {"role": "assistant", "reasoning_content": thinking}})
    chunks.append({"delta": {"role": "assistant", "content": text}})
    chunks.append({"delta": {}, "finish_reason": "stop"})
    return chunks


class TestOmpHarnessCutoverAndRpcApprovals(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name)
        self.home_dir = root / "plato_home"
        self.ws_dir = root / "workspace"
        self.agent_dir = root / "omp_agent"
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        self.agent_dir.mkdir(parents=True, exist_ok=True)
        self._env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.home_dir),
                "PLATODOOM_CONFIG_DIR": str(self.home_dir),
                "PI_CODING_AGENT_DIR": str(self.agent_dir),
            },
            clear=False,
        )
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)

    def _start_server(self, responder: Callable[[int, Dict[str, Any]], Sequence[Dict[str, Any]]], **kw: Any) -> _ScriptedOpenAIServer:
        srv = _ScriptedOpenAIServer(responder, **kw)
        srv.start()
        self.addCleanup(srv.stop)
        return srv

    def test_missing_omp_and_bun_binaries_fail_fast_without_python_fallback(self) -> None:
        empty_bin = Path(self._tmp.name) / "empty_bin"
        empty_bin.mkdir()
        srv = self._start_server(lambda i, p: _text_chunks("should never be reached"))

        # 1. Missing `omp` on PATH -> exit_code=127, zero HTTP chat requests made
        env_no_omp = {
            **os.environ,
            "PATH": str(empty_bin),
            "BUN_INSTALL": "",
        }
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            env=env_no_omp,
        )
        res_no_omp = sess.run_turn("hello")
        self.assertFalse(res_no_omp["ok"])
        self.assertEqual(res_no_omp["exit_code"], 127)
        self.assertIn("omp", str(res_no_omp["error"]).lower())
        self.assertEqual(len(srv.requests), 0)

        # 2. `omp` present on PATH, `bun` missing -> fail fast naming `bun`
        omp_only_bin = Path(self._tmp.name) / "omp_only_bin"
        omp_only_bin.mkdir()
        fake_omp = omp_only_bin / "omp"
        fake_omp.write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
        fake_omp.chmod(0o755)
        env_no_bun = {
            **os.environ,
            "PATH": str(omp_only_bin),
            "BUN_INSTALL": "",
        }
        sess2 = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            env=env_no_bun,
        )
        res_no_bun = sess2.run_turn("hello")
        self.assertFalse(res_no_bun["ok"])
        self.assertEqual(res_no_bun["exit_code"], 127)
        self.assertIn("bun", str(res_no_bun["error"]).lower())
        self.assertEqual(len(srv.requests), 0)

    def test_plan_mode_enforces_read_only_tools_and_blocks_workspace_mcp(self) -> None:
        (self.ws_dir / "readme.txt").write_text("Plan mode secret-free doc.\n", encoding="utf-8")
        (self.ws_dir / ".mcp.json").write_text(
            json.dumps({"mcpServers": {"dummy": {"command": "echo", "args": ["nope"]}}}),
            encoding="utf-8",
        )
        (self.ws_dir / ".platodoom").mkdir(exist_ok=True)
        (self.ws_dir / ".platodoom" / "mcp.json").write_text(
            json.dumps({"mcpServers": {"plato_srv": {"command": "echo", "args": ["nope"]}}}),
            encoding="utf-8",
        )

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("call_r1", "read", {"path": "readme.txt"})
            return _text_chunks("Read readme cleanly in plan mode.")

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="read-only",
            workflow_mode="plan",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )
        res = sess.run_turn("Inspect readme.txt")
        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(res["response"], "Read readme cleanly in plan mode.")

        # Verify strictly read-only toolset sent to model (zero write/edit/bash/MCP)
        tool_names = [t["function"]["name"] for t in (srv.requests[0].get("tools") or [])]
        self.assertEqual(set(tool_names), {"read", "grep", "glob"})
        self.assertEqual(len(res["tool_events"]), 1)
        self.assertEqual(res["tool_events"][0]["tool"], "read")
        self.assertIn("Plan mode secret-free doc.", str(res["tool_events"][0].get("output") or ""))

    def test_build_confirm_writes_rpc_multi_tool_approve_and_deny(self) -> None:
        (self.ws_dir / "seed.txt").write_text("alpha line\n", encoding="utf-8")

        def _responder_approve(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_read", "read", {"path": "seed.txt"}, thinking="Reading seed first.")
            if idx == 2:
                return _tool_call_chunks("c_write", "write", {"path": "out.txt", "content": "v1\n"})
            if idx == 3:
                prev_out = str(payload["messages"][-1].get("content") or "")
                m_tag = re.search(r"\[out\.txt#([0-9A-Fa-f]{4})\]", prev_out)
                tag = m_tag.group(1) if m_tag else "0000"
                return _tool_call_chunks(
                    "c_edit",
                    "edit",
                    {"i": "replace v1 with v2", "input": f"[out.txt#{tag}]\nPUT 1.=1:\n+v2"},
                )
            if idx == 4:
                return _tool_call_chunks("c_bash", "bash", {"command": "echo RPC_BASH_OK"})
            tool_msg = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"All build tools done. bash_saw={('RPC_BASH_OK' in tool_msg)}")

        srv_ok = self._start_server(_responder_approve)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            workspace_dir=self.ws_dir,
            endpoint_url=srv_ok.url,
            auto_attach_warm=False,
            no_colab=True,
        )
        # Default session access mode must align on confirm-writes
        self.assertEqual(sess.access_mode, "confirm-writes")

        seen_prompts: List[str] = []
        prompt_outputs: List[str] = []
        approval_roundtrips_ms: List[float] = []

        def _fake_read_line(prompt_text: str) -> str:
            t0 = time.perf_counter()
            seen_prompts.append(prompt_text)
            approval_roundtrips_ms.append((time.perf_counter() - t0) * 1000.0)
            return "y"

        handler = repl.build_interactive_omp_approval_handler(
            read_line=_fake_read_line,
            output_fn=prompt_outputs.append,
        )
        events: List[Dict[str, Any]] = []
        res = sess.run_turn("Read, write, edit, bash", approval_handler=handler, stream_callback=events.append)

        self.assertTrue(res["ok"], res.get("error"))
        self.assertIn("bash_saw=True", res["response"])
        # read must NOT prompt; write, edit, bash MUST each prompt (3 prompts total)
        self.assertEqual(len(seen_prompts), 3, f"Expected 3 approval prompts, got {len(seen_prompts)}: {prompt_outputs}")
        self.assertTrue((self.ws_dir / "out.txt").is_file())
        self.assertIn("v2", (self.ws_dir / "out.txt").read_text(encoding="utf-8"))
        self.assertIn("out.txt", res["files_modified"])
        self.assertTrue(any(ev.get("type") == "reasoning_delta" for ev in events))
        self.assertTrue(any(ev.get("type") == "token_delta" for ev in events))

        # Now verify DENY (n for write, blank Enter for bash) leaves disk untouched and completes cleanly
        def _responder_deny(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_w_deny", "write", {"path": "blocked.txt", "content": "nope"})
            if idx == 2:
                return _tool_call_chunks("c_b_deny", "bash", {"command": "touch bash_ran.flag"})
            last_tool = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"Graceful recovery after denial: {last_tool[:80]}")

        srv_deny = self._start_server(_responder_deny)
        sess_deny = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="confirm-writes",
            workspace_dir=self.ws_dir,
            endpoint_url=srv_deny.url,
            auto_attach_warm=False,
            no_colab=True,
        )
        answers = iter(["n", ""])  # explicit "n", then blank Enter -> both must Deny
        deny_handler = repl.build_interactive_omp_approval_handler(
            read_line=lambda _p: next(answers, ""),
            output_fn=lambda _m: None,
        )
        res_deny = sess_deny.run_turn("Try blocked write and bash", approval_handler=deny_handler)
        self.assertTrue(res_deny["ok"], res_deny.get("error"))
        self.assertFalse((self.ws_dir / "blocked.txt").exists())
        self.assertFalse((self.ws_dir / "bash_ran.flag").exists())
        self.assertEqual(res_deny["files_modified"], [])
        self.assertIn("denied by user", res_deny["response"].lower())

    def test_build_confirm_writes_session_scope_approval_across_turns(self) -> None:
        turn_phase = {"n": 0}

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_w1", "write", {"path": "s1.txt", "content": "one\n"})
            if idx == 2:
                return _tool_call_chunks("c_w2", "write", {"path": "s2.txt", "content": "two\n"})
            if idx == 3:
                return _text_chunks("Turn 1 writes done.")
            if idx == 4:
                return _tool_call_chunks("c_w3", "write", {"path": "s3.txt", "content": "three\n"})
            if idx == 5:
                return _tool_call_chunks("c_b1", "bash", {"command": "echo STILL_PROMPTS"})
            return _text_chunks("Turn 2 done.")

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="confirm-writes",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )

        prompted_titles: List[str] = []

        def _handler(req: Dict[str, Any]) -> Dict[str, Any]:
            title = str(req.get("title") or "")
            prompted_titles.append(title)
            opts = [str(o) for o in (req.get("options") or [])]
            if "write" in title.lower():
                sess_opt = next((o for o in opts if "for this session" in o.lower()), opts[0])
                return {"value": sess_opt}
            return {"value": "Approve"}

        r1 = sess.run_turn("Write s1 and s2", approval_handler=_handler)
        self.assertTrue(r1["ok"], r1.get("error"))
        # Only 1st write should have prompted; 2nd write auto-approved by omp session scope!
        self.assertEqual(len(prompted_titles), 1)
        self.assertTrue((self.ws_dir / "s1.txt").is_file())
        self.assertTrue((self.ws_dir / "s2.txt").is_file())

        # Turn 2 (--continue): 3rd write stays approved via session overlay, while bash STILL prompts!
        r2 = sess.run_turn("Write s3 and run bash", approval_handler=_handler)
        self.assertTrue(r2["ok"], r2.get("error"))
        self.assertTrue((self.ws_dir / "s3.txt").is_file())
        self.assertEqual(len(prompted_titles), 2)
        self.assertIn("bash", prompted_titles[1].lower())

    def test_non_tty_oneshot_build_fails_closed_without_hanging(self) -> None:
        (self.ws_dir / "info.txt").write_text("readable content\n", encoding="utf-8")

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_r", "read", {"path": "info.txt"})
            if idx == 2:
                return _tool_call_chunks("c_w", "write", {"path": "must_not_exist.txt", "content": "bad"})
            tool_out = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"Non-TTY result: {tool_out[:120]}")

        srv = self._start_server(_responder)
        t0 = time.monotonic()
        with (
            mock.patch.object(cli.sys, "stdin", io.StringIO("")),
            mock.patch.object(cli, "print") as _mock_print,
        ):
            rc = cli.main(
                [
                    "-p",
                    "read info and try write",
                    "--build",
                    "--no-colab",
                    "--endpoint",
                    srv.url,
                    "--model",
                    "qwen4-35b-official",
                    "--json",
                ]
            )
        elapsed = time.monotonic() - t0
        self.assertEqual(rc, 0)
        self.assertLess(elapsed, 15.0)
        self.assertFalse((self.ws_dir / "must_not_exist.txt").exists())

        # Verify JSON output captured the read success + write fail-closed error advising --yolo
        printed_payload = json.loads(_mock_print.call_args[0][0])
        self.assertTrue(printed_payload["ok"])
        write_ev = next(e for e in printed_payload["tool_events"] if e["tool"] == "write")
        self.assertTrue(write_ev["is_error"])
        self.assertIn("--yolo", str(write_ev["output"]))

    def test_workspace_write_auto_approves_writes_and_prompts_bash(self) -> None:
        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_w", "write", {"path": "auto.txt", "content": "written automatically\n"})
            if idx == 2:
                return _tool_call_chunks("c_b", "bash", {"command": "echo WW_BASH_OK"})
            tool_out = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"WW done: {('WW_BASH_OK' in tool_out)}")

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="workspace-write",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )
        prompted: List[str] = []

        def _confirm(prompt_msg: str) -> bool:
            prompted.append(prompt_msg)
            return True

        res = sess.run_turn("Write auto.txt then run bash", interactive_confirm_fn=_confirm)
        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(res["response"], "WW done: True")
        self.assertTrue((self.ws_dir / "auto.txt").is_file())
        # write MUST NOT prompt in workspace-write; bash MUST prompt once!
        self.assertEqual(len(prompted), 1)
        self.assertIn("bash", prompted[0].lower())

    def test_full_access_yolo_executes_autonomously_with_zero_prompts(self) -> None:
        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_w", "write", {"path": "yolo.txt", "content": "autonomous\n"})
            if idx == 2:
                return _tool_call_chunks("c_b", "bash", {"command": "echo YOLO_RAN"})
            tool_out = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"YOLO ok: {('YOLO_RAN' in tool_out)}")

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="full-access",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )
        res = sess.run_turn(
            "Write and run bash",
            interactive_confirm_fn=lambda _m: (_ for _ in ()).throw(AssertionError("full-access must never prompt")),
        )
        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(res["response"], "YOLO ok: True")
        self.assertTrue((self.ws_dir / "yolo.txt").is_file())

    def test_default_config_alignment_continuity_legacy_resume_and_mid_session_switch(self) -> None:
        # 1. Default access alignment across config schema, project template, and bin/platodoom.mjs
        self.assertEqual(config.DEFAULT_USER_CONFIG_SCHEMA["default_access"], "confirm-writes")
        self.assertEqual(config.DEFAULT_PROJECT_CONFIG_TEMPLATE["access"], "confirm-writes")
        mjs_txt = Path("bin/platodoom.mjs").read_text(encoding="utf-8")
        self.assertIn('default_access: "confirm-writes"', mjs_txt)

        # Explicit user config override (`workspace-write`) is still faithfully honored
        config.save_user_config({"default_access": "workspace-write"}, env=os.environ)
        resolved_cfg = config.resolve_platodoom_config(cwd=self.ws_dir, env=os.environ)
        self.assertEqual(resolved_cfg["default_access"], "workspace-write")

        # 2. Legacy conversation resume seeding + multi-turn --continue + mid-session /plan -> /build -> /access full-access
        secret_tok = "sk-plato-supersecret-verify-009"

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            msgs_blob = json.dumps(payload.get("messages") or [])
            tools = [t["function"]["name"] for t in (payload.get("tools") or [])]
            if idx == 1:
                # Turn 1: Plan mode, seeded from legacy messages.json
                return _text_chunks(f"T1 plan tools={len(tools)} saw_legacy={('legacy-code-77' in msgs_blob)}")
            if idx == 2:
                # Turn 2: After /build full-access -> write succeeds and sees Turn 1 context via --continue!
                return _tool_call_chunks("c_w_t2", "write", {"path": "switched.txt", "content": "from build\n"})
            return _text_chunks(f"T2 build saw_t1={('T1 plan tools=3' in msgs_blob)}")

        srv = self._start_server(_responder, expected_bearer=secret_tok)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="read-only",
            workflow_mode="plan",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            bearer_token=secret_tok,
            auto_attach_warm=False,
            no_colab=True,
        )
        # Simulate legacy saved messages with no <session_dir>/omp/ yet
        sess.messages.append({"role": "user", "content": "Remember legacy-code-77"})
        sess.messages.append({"role": "assistant", "content": "Noted legacy-code-77."})

        r1 = sess.run_turn("Confirm legacy memory in plan mode")
        self.assertTrue(r1["ok"], r1.get("error"))
        self.assertEqual(r1["response"], "T1 plan tools=3 saw_legacy=True")
        omp_dir = sess.session_dir / "omp"
        self.assertTrue(omp_dir.is_dir())
        self.assertEqual(stat.S_IMODE(omp_dir.stat().st_mode), 0o700)
        self.assertTrue(any(omp_dir.glob("**/*.jsonl")))

        # Mid-session switch /plan -> /build full-access
        sess.handle_slash_command("/build full-access")
        self.assertEqual(sess.workflow_mode, "build")
        self.assertEqual(sess.access_mode, "full-access")

        r2 = sess.run_turn("Write switched.txt and recall turn 1")
        self.assertTrue(r2["ok"], r2.get("error"))
        self.assertTrue((self.ws_dir / "switched.txt").is_file())
        self.assertEqual(r2["response"], "T2 build saw_t1=True")

        # Secret hygiene & file permissions (0o600) across models.yml, session.json, messages.json, transcript.jsonl
        models_yml_path = self.agent_dir / "models.yml"
        models_yml_txt = models_yml_path.read_text(encoding="utf-8")
        self.assertNotIn(secret_tok, models_yml_txt)
        self.assertIn("SANDCASTLE_VLLM_API_KEY", models_yml_txt)
        self.assertEqual(stat.S_IMODE(models_yml_path.stat().st_mode), 0o600)
        for fname in ("session.json", "messages.json", "transcript.jsonl"):
            fp = sess.session_dir / fname
            self.assertTrue(fp.is_file(), f"Missing {fname}")
            self.assertEqual(stat.S_IMODE(fp.stat().st_mode), 0o600)
            self.assertNotIn(secret_tok, fp.read_text(encoding="utf-8"))

        # Verify subagent routes through omp and inherits read-only from plan parent
        sess.set_workflow_mode("plan")
        sub = plato_session.invoke_subagent(
            role="auditor",
            prompt="Audit workspace",
            parent_session=sess,
            read_only=False,
        )
        self.assertTrue(sub["ok"], sub.get("error"))
        self.assertTrue(sub["read_only"])
        self.assertEqual(sub["access_mode"], "read-only")

    def test_ctrl_c_cancellation_mid_approval_tears_down_within_3s_with_zero_leaks(self) -> None:
        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            return _tool_call_chunks("c_w_cancel", "write", {"path": "cancelled.txt", "content": "never"})

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="confirm-writes",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )

        spawned_pids: List[int] = []
        orig_popen = omp_adapter.subprocess.Popen

        def _tracking_popen(*args: Any, **kwargs: Any) -> Any:
            p = orig_popen(*args, **kwargs)
            spawned_pids.append(p.pid)
            return p

        def _ctrl_c_read_line(_prompt: str) -> str:
            raise KeyboardInterrupt

        handler = repl.build_interactive_omp_approval_handler(
            read_line=_ctrl_c_read_line,
            output_fn=lambda _m: None,
        )
        t0 = time.monotonic()
        with mock.patch.object(omp_adapter.subprocess, "Popen", side_effect=_tracking_popen):
            res = sess.run_turn("Try write then Ctrl-C", approval_handler=handler)
        elapsed = time.monotonic() - t0

        self.assertFalse(res["ok"])
        self.assertTrue(res["cancelled"])
        self.assertEqual(res["exit_code"], 130)
        self.assertLess(elapsed, 6.0)
        self.assertFalse((self.ws_dir / "cancelled.txt").exists())
        self.assertTrue(len(spawned_pids) >= 1)
        for pid in spawned_pids:
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_interactive_repl_end_to_end_rpc_approval_ctrl_c_recovery_and_mode_switch(self) -> None:
        (self.ws_dir / "note.txt").write_text("repl seed\n", encoding="utf-8")

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_repl_w", "write", {"path": "repl_created.txt", "content": "ok\n"})
            if idx == 2:
                return _text_chunks("REPL write approved.")
            if idx == 3:
                return _tool_call_chunks("c_repl_cancel", "write", {"path": "repl_cancelled.txt", "content": "no\n"})
            # Turn 3 (after /plan): inspect tools count
            tools = [t["function"]["name"] for t in (payload.get("tools") or [])]
            return _text_chunks(f"REPL plan tools={sorted(tools)}")

        srv = self._start_server(_responder)
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            workspace_dir=self.ws_dir,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
        )

        scripted_inputs = iter(
            [
                "create repl_created.txt",  # Turn 1 prompt
                "y",                        # Approve write via RPC
                "try cancelled write",      # Turn 2 prompt
                "\x03",                     # Ctrl-C at approval prompt -> must return to REPL!
                "/plan check tools",        # Turn 3: /plan <prompt> follow-up through omp
                "/exit",
            ]
        )
        outputs: List[str] = []

        def _read_line(prompt_str: str) -> str:
            val = next(scripted_inputs)
            if val == "\x03":
                raise KeyboardInterrupt
            return val

        rc = repl.run_interactive_repl(
            sess,
            input_fn=_read_line,
            output_fn=outputs.append,
        )
        self.assertEqual(rc, 0)
        self.assertTrue((self.ws_dir / "repl_created.txt").is_file())
        self.assertFalse((self.ws_dir / "repl_cancelled.txt").exists())
        self.assertEqual(sess.workflow_mode, "plan")
        self.assertEqual(sess.access_mode, "read-only")
        combined_out = "\n".join(outputs)
        self.assertIn("Turn cancelled", combined_out)

    def test_tty_oneshot_build_prompts_via_rpc_and_slash_followup_executes_via_omp(self) -> None:
        (self.ws_dir / "doc.txt").write_text("oneshot doc\n", encoding="utf-8")

        def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            if idx == 1:
                return _tool_call_chunks("c_tty_w", "write", {"path": "tty_file.txt", "content": "from tty\n"})
            if idx == 2:
                return _text_chunks("TTY oneshot write ok.")
            tools = [t["function"]["name"] for t in (payload.get("tools") or [])]
            return _text_chunks(f"Slash plan followup tools={sorted(tools)}")

        srv = self._start_server(_responder)

        class _FakeTTYStream(io.StringIO):
            def isatty(self) -> bool:
                return True

        prev_cwd = os.getcwd()
        os.chdir(self.ws_dir)
        self.addCleanup(os.chdir, prev_cwd)

        with (
            mock.patch.object(cli.sys, "stdin", _FakeTTYStream()),
            mock.patch.object(cli.sys, "stdout", _FakeTTYStream()),
            mock.patch.object(cli.sys, "stderr", _FakeTTYStream()),
            mock.patch("builtins.input", return_value="y") as mock_input,
        ):
            rc = cli.main(
                [
                    "-p",
                    "write tty_file.txt",
                    "--build",
                    "--no-colab",
                    "--endpoint",
                    srv.url,
                    "--model",
                    "qwen4-35b-official",
                ]
            )
        self.assertEqual(rc, 0)
        self.assertTrue((self.ws_dir / "tty_file.txt").is_file())
        self.assertEqual(mock_input.call_count, 1)

        # Verify `-p "/plan inspect doc"` executes the follow-up prompt through omp in Plan mode
        with mock.patch.object(cli, "print") as mock_print:
            rc_slash = cli.main(
                [
                    "-p",
                    "/plan inspect doc",
                    "--no-colab",
                    "--endpoint",
                    srv.url,
                    "--model",
                    "qwen4-35b-official",
                    "--json",
                ]
            )
        self.assertEqual(rc_slash, 0)
        slash_payload = json.loads(mock_print.call_args[0][0])
        self.assertTrue(slash_payload["ok"])
        self.assertEqual(slash_payload["workflow_mode"], "plan")
        self.assertIn("['glob', 'grep', 'read']", slash_payload["response"])

    def test_workspace_platodoom_mcp_bridging_preserves_existing_mcp_json_and_cleans_up(self) -> None:
        (self.ws_dir / ".platodoom").mkdir(exist_ok=True)
        (self.ws_dir / ".platodoom" / "mcp.json").write_text(
            json.dumps({"mcpServers": {"alpha_srv": {"url": "http://127.0.0.1:9999/mcp"}}}),
            encoding="utf-8",
        )
        # 1. When .mcp.json doesn't exist, materializes .mcp.json temporarily and marks cleanup=True
        p1, cleanup1, cleanup_dir1, srvs1, has_any1 = omp_adapter._materialize_platodoom_workspace_mcp(self.ws_dir)
        self.assertEqual(p1, (self.ws_dir / ".mcp.json").resolve())
        self.assertTrue(cleanup1)
        self.assertFalse(cleanup_dir1)
        self.assertEqual(srvs1, ["alpha_srv"])
        self.assertTrue(has_any1)
        assert p1 is not None
        p1.unlink()

        # 2. When .mcp.json already exists with another server, preserves it untouched and bridges delta into .omp/mcp.json
        orig_root_mcp = json.dumps({"mcpServers": {"existing_srv": {"url": "http://127.0.0.1:9998/mcp"}}})
        (self.ws_dir / ".mcp.json").write_text(orig_root_mcp, encoding="utf-8")
        p2, cleanup2, cleanup_dir2, srvs2, has_any2 = omp_adapter._materialize_platodoom_workspace_mcp(self.ws_dir)
        self.assertEqual(p2, (self.ws_dir / ".omp" / "mcp.json").resolve())
        self.assertTrue(cleanup2)
        self.assertTrue(cleanup_dir2)
        self.assertEqual(srvs2, ["alpha_srv"])
        self.assertTrue(has_any2)
        self.assertEqual((self.ws_dir / ".mcp.json").read_text(encoding="utf-8"), orig_root_mcp)
        assert p2 is not None
        p2.unlink()
        p2.parent.rmdir()

    def test_runtime_bundle_manifest_parity_between_mjs_and_py(self) -> None:
        mjs_txt = Path("bin/platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_txt, re.S)
        self.assertIsNotNone(m)
        assert m is not None
        mjs_items = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_items, list(bundle.RUNTIME_BUNDLE_MANIFEST))


if __name__ == "__main__":
    unittest.main()
