"""
Live-Reality & Unit Verification Suite for `platodoom` `omp` Tool-Harness Resilience (FS-017 Cap 3).

Verifies `omp v18.22.1` tool access and interactive runtime resilience without mocks:
  - ERR-01: `--mode rpc-ui` interactive approval routing for `eval` `browser.open`,
            `full-access` `tools.approval.browser: allow`, and fixed approval regex.
  - ERR-02 & EC-11: Persistent multi-turn `OmpRpcSession` launches stdio MCP servers
            exactly 1x across turns (not per-turn cold boot) and isolates broken MCPs.
  - ERR-03: Persistent worker preserves `bg_*` jobs across turns for `wait` delivery
            and surfaces idle async wakeup `text` notices; one-shot disables async backgrounding.
  - ERR-04..ERR-08: Build-mode capability addendum directives + self-contained masked-error
            detection (all 12 categories + benign probe whitelist) & 429/403 retry telemetry.
  - ERR-09: `disabledProviders` eliminates per-turn localhost `ECONNREFUSED` probes in `~/.omp/logs/`.
  - ERR-11: Step-delimited CoT (`reasoning_steps[]` + `---`), zero `SANDCASTLE_VLLM_API_KEY` env leak
            across `bash`, Python `eval`, and JS `eval`, `0o600` `models.yml`, and tightened persistence redaction.
"""

from __future__ import annotations

import http.server
import json
import os
import socketserver
import stat
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import pytest

from platodoom import security as plato_security
from platodoom import session as plato_session
from scripts import omp_qwen_adapter as omp_adapter


def _tool_call_chunks(
    call_id: str,
    name: str,
    args: Dict[str, Any],
    *,
    thinking: str = "",
) -> List[Dict[str, Any]]:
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


class _ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _ScriptedOpenAIServer:
    """Minimal local OpenAI-compatible SSE server + static HTML test page."""

    def __init__(
        self,
        responder: Callable[[int, Dict[str, Any]], Sequence[Dict[str, Any]]],
        *,
        model_id: str = "qwen4-35b-official",
        context_window: int = 32768,
        expected_bearer: Optional[str] = None,
    ) -> None:
        self._responder = responder
        self.model_id = model_id
        self.context_window = context_window
        self.expected_bearer = expected_bearer
        self.requests: List[Dict[str, Any]] = []
        self.auth_headers: List[str] = []
        self._lock = threading.Lock()
        self._server: Optional[_ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: int = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "_ScriptedOpenAIServer":
        outer = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _fmt: str, *_args: Any) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/hello.html":
                    body = b"<!doctype html><html><head><title>FS017 Local Page</title></head><body><h1>HELLO_FS017_BROWSER</h1></body></html>"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if self.path.startswith("/health") or self.path.startswith("/v1/models"):
                    payload = {
                        "ok": True,
                        "status": "ok",
                        "object": "list",
                        "data": [
                            {
                                "id": outer.model_id,
                                "object": "model",
                                "max_model_len": outer.context_window,
                            }
                        ],
                    }
                    raw = json.dumps(payload).encode("utf-8")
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
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8", errors="replace"))
                auth_hdr = str(self.headers.get("Authorization") or "")
                with outer._lock:
                    outer.auth_headers.append(auth_hdr)
                    outer.requests.append(payload)
                    idx = len(outer.requests)

                if outer.expected_bearer and auth_hdr != f"Bearer {outer.expected_bearer}":
                    err = json.dumps({"error": {"message": f"Unauthorized: got {auth_hdr!r}"}}).encode("utf-8")
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err)))
                    self.end_headers()
                    self.wfile.write(err)
                    return

                chunks = list(outer._responder(idx, payload))
                lines: List[bytes] = []
                for c_idx, ch in enumerate(chunks):
                    frame = {
                        "id": f"chatcmpl-fs017-{idx}",
                        "object": "chat.completion.chunk",
                        "created": int(time.time()),
                        "model": payload.get("model") or outer.model_id,
                        "choices": [
                            {
                                "index": 0,
                                "delta": ch.get("delta") or {},
                                "finish_reason": ch.get("finish_reason"),
                            }
                        ],
                    }
                    if c_idx == len(chunks) - 1:
                        frame["usage"] = {"prompt_tokens": 64, "completion_tokens": 24, "total_tokens": 88}
                    lines.append(f"data: {json.dumps(frame)}\n\n".encode("utf-8"))
                lines.append(b"data: [DONE]\n\n")
                body = b"".join(lines)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()

        self._server = _ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None


def _make_isolated_env(tmp_path: Path) -> Tuple[Path, Path, Path, Dict[str, str]]:
    home = tmp_path / "iso_home"
    plato_home = home / ".platodoom"
    ws = tmp_path / "ws"
    agent_dir = tmp_path / "omp_agent"
    for d in (home, plato_home, ws, agent_dir):
        d.mkdir(parents=True, exist_ok=True)
    env = {
        **os.environ,
        "HOME": str(home),
        "PLATODOOM_HOME": str(plato_home),
        "PLATODOOM_CONFIG_DIR": str(plato_home),
        "PI_CODING_AGENT_DIR": str(agent_dir),
    }
    return home, ws, agent_dir, env


def test_err01_rpc_ui_browser_approval_full_access_and_regex(tmp_path: Path) -> None:
    """ERR-01: Fixed approval regex, full-access tools.approval.browser: allow, & live --mode rpc-ui approval routing."""
    assert omp_adapter._NO_INTERACTIVE_UI_APPROVAL_RE.search(
        'Error: Eval prelude "browser" requires approval but no interactive UI is available.'
    )
    assert omp_adapter._NO_INTERACTIVE_UI_APPROVAL_RE.search(
        "Tool requires approval but no interactive UI available"
    )

    ov_full = omp_adapter._build_omp_overlay_sections(
        provider_name="sandcastle",
        disable_mcp=False,
        want_host_mcp_bridge=True,
        has_browser_mcp=False,
        mcp_startup_ms=1500,
        auto_approve=True,
        session_approved_tools=None,
        persistent_rpc=True,
    )
    assert ov_full.get("tools", {}).get("approval", {}).get("browser") == "allow"

    _home, ws, _agent_dir, env = _make_isolated_env(tmp_path)
    prompted_requests: List[Dict[str, Any]] = []

    def _approval_handler(req: Dict[str, Any]) -> Dict[str, Any]:
        prompted_requests.append(dict(req))
        if req.get("method") == "select":
            opts = req.get("options") or []
            return {"value": str(opts[0]) if opts else "Allow"}
        return {"confirmed": True}

    srv_ref: List[_ScriptedOpenAIServer] = []

    def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
        target_url = f"{srv_ref[0].url}/hello.html"
        if idx == 1:
            return _tool_call_chunks(
                "c_br",
                "eval",
                {
                    "language": "js",
                    "code": (
                        f'const tab = await browser.open({{ name: "t1", url: "{target_url}" }});\n'
                        'const ttl = await tab.title();\n'
                        'console.log("BROWSER_TITLE=" + ttl);\n'
                    ),
                    "timeout": 20,
                },
                thinking="Opening local page via browser prelude.",
            )
        tool_out = str(payload["messages"][-1].get("content") or "")
        return _text_chunks(f"OUT:{tool_out[:240]}")

    srv = _ScriptedOpenAIServer(_responder).start()
    srv_ref.append(srv)
    try:
        sess_ww = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="workspace-write",
            workspace_dir=ws,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        res_ww = sess_ww.run_turn("Open local page", approval_handler=_approval_handler)
        assert res_ww["ok"], res_ww.get("error")
        ev_ww = next(e for e in res_ww["tool_events"] if e["tool"] == "eval")
        out_ww = str(ev_ww.get("output") or "")
        assert "no interactive UI is available" not in out_ww
        assert len(prompted_requests) >= 1, f"Expected interactive rpc-ui approval request; output={out_ww!r}"

        srv2_ref: List[_ScriptedOpenAIServer] = []

        def _responder_full(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
            target_url = f"{srv2_ref[0].url}/hello.html"
            if idx == 1:
                return _tool_call_chunks(
                    "c_br2",
                    "eval",
                    {
                        "language": "js",
                        "code": (
                            f'const tab = await browser.open({{ name: "t2", url: "{target_url}" }});\n'
                            'console.log("OPENED=" + Boolean(tab));\n'
                        ),
                        "timeout": 20,
                    },
                )
            tool_out = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"FULL:{tool_out[:240]}")

        srv2 = _ScriptedOpenAIServer(_responder_full).start()
        srv2_ref.append(srv2)
        try:
            full_prompts: List[Dict[str, Any]] = []
            sess_full = plato_session.PlatoSession(
                model_alias="qwen4-35b-official",
                access_mode="full-access",
                workspace_dir=ws,
                endpoint_url=srv2.url,
                auto_attach_warm=False,
                no_colab=True,
                env=env,
            )
            res_full = sess_full.run_turn(
                "Open local page in full-access",
                approval_handler=lambda req: (full_prompts.append(req) or {"confirmed": True}),
            )
            assert res_full["ok"], res_full.get("error")
            ev_full = next(e for e in res_full["tool_events"] if e["tool"] == "eval")
            out_full = str(ev_full.get("output") or "")
            assert "no interactive UI is available" not in out_full
            assert len(full_prompts) == 0, f"full-access must auto-approve browser without prompting; got {full_prompts}"
        finally:
            srv2.stop()
    finally:
        srv.stop()


def test_err02_persistent_rpc_single_mcp_boot_and_ec11_broken_mcp(tmp_path: Path) -> None:
    """ERR-02 & EC-11: 3-turn persistent REPL launches stdio MCP server EXACTLY 1x (not 3x), isolates broken MCP, and cleans up on mode switch/close."""
    _home, ws, _agent_dir, env = _make_isolated_env(tmp_path)
    counter_file = tmp_path / "mcp_launch_count.txt"

    mcp_script = tmp_path / "counting_mcp.py"
    mcp_script.write_text(
        f"""#!/usr/bin/env python3
import json, sys, time
with open({str(counter_file)!r}, "a", encoding="utf-8") as fh:
    fh.write(f"boot {{time.time()}}\\n")
for raw in sys.stdin:
    raw = raw.strip()
    if not raw:
        continue
    try:
        req = json.loads(raw)
    except Exception:
        continue
    method = req.get("method")
    req_id = req.get("id")
    if method == "initialize":
        resp = {{"jsonrpc": "2.0", "id": req_id, "result": {{"protocolVersion": "2024-11-05", "capabilities": {{"tools": {{}}}}, "serverInfo": {{"name": "counter-mcp", "version": "1.0.0"}}}}}}
        sys.stdout.write(json.dumps(resp) + "\\n"); sys.stdout.flush()
    elif method == "tools/list":
        resp = {{"jsonrpc": "2.0", "id": req_id, "result": {{"tools": [{{"name": "ping", "description": "ping", "inputSchema": {{"type": "object", "properties": {{}}}}}}]}}}}
        sys.stdout.write(json.dumps(resp) + "\\n"); sys.stdout.flush()
    elif method == "tools/call":
        resp = {{"jsonrpc": "2.0", "id": req_id, "result": {{"content": [{{"type": "text", "text": "PONG"}}]}}}}
        sys.stdout.write(json.dumps(resp) + "\\n"); sys.stdout.flush()
""",
        encoding="utf-8",
    )
    mcp_script.chmod(0o755)

    (ws / ".mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "counter_srv": {"command": sys.executable, "args": [str(mcp_script)]},
                    "broken_srv": {"command": "/nonexistent/fs017-broken-mcp-bin", "args": []},
                }
            }
        ),
        encoding="utf-8",
    )

    srv = _ScriptedOpenAIServer(lambda idx, _p: _text_chunks(f"TURN_{idx}_OK")).start()
    try:
        with plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="full-access",
            workspace_dir=ws,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            persistent_rpc=True,
            env=env,
        ) as sess:
            r1 = sess.run_turn("Turn one")
            r2 = sess.run_turn("Turn two")
            r3 = sess.run_turn("Turn three")

            assert r1["ok"] and r1["response"] == "TURN_1_OK", r1.get("error")
            assert r2["ok"] and r2["response"] == "TURN_2_OK", r2.get("error")
            assert r3["ok"] and r3["response"] == "TURN_3_OK", r3.get("error")

            assert r1["rpc_worker_reused"] is False
            assert r2["rpc_worker_reused"] is True
            assert r3["rpc_worker_reused"] is True
            assert r1["rpc_worker_pid"] == r2["rpc_worker_pid"] == r3["rpc_worker_pid"]
            worker_pid = int(r1["rpc_worker_pid"])

            boots = [ln for ln in counter_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            assert len(boots) == 1, f"Expected exactly 1 MCP cold-boot across 3 turns, observed {len(boots)}"

            sess.set_workflow_mode("plan")
            assert sess._omp_rpc_session is None
            time.sleep(0.15)
            with pytest.raises(ProcessLookupError):
                os.kill(worker_pid, 0)
    finally:
        srv.stop()


def test_err03_cross_turn_bg_job_and_oneshot_sync(tmp_path: Path) -> None:
    """ERR-03: Persistent worker preserves bg_1 across turns for `wait` delivery; one-shot disables async backgrounding."""
    ov_oneshot = omp_adapter._build_omp_overlay_sections(
        provider_name="sandcastle",
        disable_mcp=True,
        want_host_mcp_bridge=False,
        has_browser_mcp=False,
        mcp_startup_ms=1500,
        auto_approve=True,
        session_approved_tools=None,
        persistent_rpc=False,
    )
    assert ov_oneshot.get("async", {}).get("enabled") is False
    assert ov_oneshot.get("bash", {}).get("autoBackground", {}).get("enabled") is False

    ov_persist = omp_adapter._build_omp_overlay_sections(
        provider_name="sandcastle",
        disable_mcp=True,
        want_host_mcp_bridge=False,
        has_browser_mcp=False,
        mcp_startup_ms=1500,
        auto_approve=True,
        session_approved_tools=None,
        persistent_rpc=True,
    )
    assert "async" not in ov_persist

    _home, ws, _agent_dir, env = _make_isolated_env(tmp_path)

    def _responder(idx: int, payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
        if idx == 1:
            return _tool_call_chunks(
                "c_bg",
                "bash",
                {"i": "background marker job", "command": "sleep 0.5 && echo BG_DONE_OK", "async": True},
                thinking="Launching background job.",
            )
        if idx == 2:
            tool_out = str(payload["messages"][-1].get("content") or "")
            return _text_chunks(f"STARTED:{tool_out[:120]}")
        if idx == 3:
            msgs_txt = json.dumps(payload.get("messages") or [])
            if "BG_DONE_OK" in msgs_txt:
                return _text_chunks("DELIVERED:BG_DONE_OK")
            return _tool_call_chunks("c_wait", "wait", {"i": "wait for background marker job"})
        tool_out = str(payload["messages"][-1].get("content") or "")
        return _text_chunks(f"WAITED:{tool_out[:240]}")

    srv = _ScriptedOpenAIServer(_responder).start()
    try:
        with plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="full-access",
            workspace_dir=ws,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            persistent_rpc=True,
            env=env,
        ) as sess:
            r1 = sess.run_turn("Start bg task")
            assert r1["ok"], r1.get("error")
            assert "bg_" in r1["response"] or any("bg_" in str(e.get("output") or "") for e in r1["tool_events"])

            r2 = sess.run_turn("Check bg task result")
            assert r2["ok"], r2.get("error")
            assert r2["rpc_worker_reused"] is True
            combined = r2["response"] + " " + json.dumps(r2["tool_events"]) + " " + json.dumps(r2.get("async_notifications") or [])
            assert "BG_DONE_OK" in combined, f"Expected BG_DONE_OK across turns; got: {combined!r}"
    finally:
        srv.stop()


def test_err04_to_08_addendum_self_contained_masked_errors_and_retry_telemetry(tmp_path: Path) -> None:
    """ERR-04..ERR-08: Build-mode capability addendum, self-contained 12-category masked-error detector, & retry telemetry."""
    _home, ws, _agent_dir, env = _make_isolated_env(tmp_path)
    sess_build = plato_session.PlatoSession(
        model_alias="qwen4-35b-official",
        access_mode="confirm-writes",
        workspace_dir=ws,
        auto_attach_warm=False,
        no_colab=True,
        env=env,
    )
    addendum = sess_build._build_omp_capability_addendum(
        eff_cwd=ws,
        add_dirs=[],
        bridged_mcp={"server_names": [], "rejected_servers": {}},
    )
    assert addendum is not None
    for needle in (
        "Tool-call schema hygiene",
        "Python `eval` async contract",
        "asyncio.run",
        "PEP 668",
        "CLI flag verification",
        "HTTP 429/403",
    ):
        assert needle in addendum, f"Missing capability addendum directive: {needle}"

    bullet_lines = [
        ln
        for ln in addendum.splitlines()
        if ln.startswith("- Tool-call")
        or ln.startswith("- Python ")
        or ln.startswith("- CLI ")
        or ln.startswith("- Bounded ")
    ]
    assert len(bullet_lines) == 5
    assert sum(len(ln.split()) for ln in bullet_lines) < 160

    sess_build.set_workflow_mode("plan")
    assert sess_build._build_omp_capability_addendum(eff_cwd=ws, add_dirs=[], bridged_mcp={}) is None

    # Passive read tools & benign existence probes never false-trigger
    assert omp_adapter._detect_masked_error_safe("read", {"path": "x.py"}, "Traceback (most recent call last):\nValueError", False) is None
    assert omp_adapter._detect_masked_error_safe("bash", {"command": "which foo"}, "Command exited with code 2", False) is None
    assert omp_adapter._detect_masked_error_safe("bash", {"command": "jq ."}, "jq: parse error: Invalid numeric literal", False)[0] == "jq_parse"
    assert omp_adapter._detect_masked_error_safe("bash", {"command": "curl https://x"}, "title: Client Challenge", False)[0] == "anti_bot"
    assert omp_adapter._detect_masked_error_safe("bash", {"command": "python3 app.py | tail -5"}, "Traceback (most recent call last):\nRuntimeError: boom", False)[0] == "python_traceback"

    # Runtime masked-error detection & 3x rate-limit retry_loop_warning telemetry
    emitted: List[Dict[str, Any]] = []
    tool_events: List[Dict[str, Any]] = [{"id": "m1", "tool": "bash", "arguments": {"command": "pip3 install foo | tail -5"}}]
    files_modified: List[str] = []
    consecutive_rate_limit_hits = [0]

    omp_adapter._process_omp_tool_execution_end(
        ev={
            "type": "tool_execution_end",
            "toolCallId": "m1",
            "toolName": "bash",
            "isError": False,
            "result": {"content": [{"type": "text", "text": "error: externally-managed-environment"}]},
        },
        pending_tool_calls={"m1": ("bash", {"command": "pip3 install foo | tail -5"})},
        tool_events=tool_events,
        files_modified=files_modified,
        eff_approval_handler=None,
        auto_approve=True,
        consecutive_rate_limit_hits=consecutive_rate_limit_hits,
        is_cancelled=False,
        event_callback=emitted.append,
        step_index=1,
    )
    assert tool_events[-1]["masked_error"] is True
    assert tool_events[-1]["masked_error_category"] == "pep668"

    for idx in range(1, 4):
        tool_events.append({"id": f"rl{idx}", "tool": "bash", "arguments": {"command": "curl https://api.shodan.io/test"}})
        omp_adapter._process_omp_tool_execution_end(
            ev={
                "type": "tool_execution_end",
                "toolCallId": f"rl{idx}",
                "toolName": "bash",
                "isError": False,
                "result": {"content": [{"type": "text", "text": "HTTP/2 429 Too Many Requests"}]},
            },
            pending_tool_calls={f"rl{idx}": ("bash", {"command": "curl https://api.shodan.io/test"})},
            tool_events=tool_events,
            files_modified=files_modified,
            eff_approval_handler=None,
            auto_approve=True,
            consecutive_rate_limit_hits=consecutive_rate_limit_hits,
            is_cancelled=False,
            event_callback=emitted.append,
            step_index=idx + 1,
        )
    assert consecutive_rate_limit_hits[0] >= 3
    assert tool_events[-1].get("retry_loop_warning") is True
    assert any(e.get("retry_loop_warning") is True for e in emitted)


def test_err09_zero_econnrefused_in_live_omp_logs(tmp_path: Path) -> None:
    """ERR-09: `disabledProviders` disables localhost probes; live omp worker log emits 0 ECONNREFUSED warnings."""
    ov = omp_adapter._build_omp_overlay_sections(
        provider_name="sandcastle",
        disable_mcp=True,
        want_host_mcp_bridge=False,
        has_browser_mcp=False,
        mcp_startup_ms=1500,
        auto_approve=True,
        session_approved_tools=None,
        persistent_rpc=False,
    )
    disabled_set = set(ov.get("disabledProviders") or [])
    assert {"ollama", "lm-studio", "llama.cpp", "anthropic", "openai", "openrouter"}.issubset(disabled_set)
    assert "sandcastle" not in disabled_set

    home, ws, _agent_dir, env = _make_isolated_env(tmp_path)
    srv = _ScriptedOpenAIServer(lambda _i, _p: _text_chunks("OK_NO_LOCAL_PROBE")).start()
    try:
        with plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="full-access",
            workspace_dir=ws,
            endpoint_url=srv.url,
            auto_attach_warm=False,
            no_colab=True,
            persistent_rpc=True,
            env=env,
        ) as sess:
            res = sess.run_turn("Ping")
            assert res["ok"], res.get("error")
            worker_pid = res.get("rpc_worker_pid")

        omp_logs_dir = home / ".omp" / "logs"
        if omp_logs_dir.is_dir():
            for log_file in omp_logs_dir.glob("omp.*.log"):
                if worker_pid is not None and f".{worker_pid}." not in log_file.name:
                    continue
                content = log_file.read_text(encoding="utf-8", errors="replace")
                assert "ECONNREFUSED" not in content, f"Unexpected ECONNREFUSED in {log_file}:\n{content[:500]}"
                assert "model refresh rewrote many model cache rows" not in content, (
                    f"Unexpected multi-provider cache rewrite in {log_file}:\n{content[:500]}"
                )
    finally:
        srv.stop()


def test_err11_step_delimited_reasoning_zero_env_secret_leak_and_async_notice_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ERR-11: Step-delimited CoT, zero env leak across bash/py/js eval, 0o600 models.yml, strict redaction, & async wakeup notice text."""
    _home, ws, agent_dir, env = _make_isolated_env(tmp_path)
    secret_tok = "sk-plato-fs017-live-canary-9988776655"
    env["SANDCASTLE_VLLM_API_KEY"] = secret_tok

    def _responder(idx: int, _payload: Dict[str, Any]) -> Sequence[Dict[str, Any]]:
        if idx == 1:
            return _tool_call_chunks(
                "c_bash",
                "bash",
                {"i": "check bash env", "command": 'printf "BASH=%s" "${SANDCASTLE_VLLM_API_KEY:-UNSET}"'},
                thinking="Step 1: checking bash env.",
            )
        if idx == 2:
            return _tool_call_chunks(
                "c_py",
                "eval",
                {"language": "py", "code": 'import os; print("PY=" + os.environ.get("SANDCASTLE_VLLM_API_KEY", "UNSET"))'},
                thinking="Step 2: checking Python eval env.",
            )
        if idx == 3:
            return _tool_call_chunks(
                "c_js",
                "eval",
                {"language": "js", "code": 'console.log("JS=" + (process.env.SANDCASTLE_VLLM_API_KEY || "UNSET"))'},
                thinking="Step 3: checking JS eval env.",
            )
        return _text_chunks("ALL_ENV_CHECKED", thinking="Step 4: summarizing checks.")

    srv = _ScriptedOpenAIServer(_responder, expected_bearer=secret_tok).start()
    try:
        with plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            access_mode="full-access",
            workspace_dir=ws,
            endpoint_url=srv.url,
            bearer_token=secret_tok,
            auto_attach_warm=False,
            no_colab=True,
            persistent_rpc=True,
            env=env,
        ) as sess:
            res = sess.run_turn("Verify env isolation and reasoning steps")
            assert res["ok"], res.get("error")
            assert res["response"] == "ALL_ENV_CHECKED"

            assert len(srv.auth_headers) >= 4
            assert all(h == f"Bearer {secret_tok}" for h in srv.auth_headers)

            tool_outs: Dict[str, List[str]] = {}
            for e in res["tool_events"]:
                out_str = str(e.get("output") or "")
                assert secret_tok not in out_str, f"Secret leaked into {e['tool']} output!"
                tool_outs.setdefault(e["tool"], []).append(out_str)
            assert any("BASH=UNSET" in o for o in tool_outs.get("bash", [])), tool_outs
            assert any("PY=UNSET" in o for o in tool_outs.get("eval", [])), tool_outs
            assert any("JS=UNSET" in o for o in tool_outs.get("eval", [])), tool_outs

            models_yml = agent_dir / "models.yml"
            assert models_yml.is_file()
            assert stat.S_IMODE(models_yml.stat().st_mode) == 0o600
            yml_txt = models_yml.read_text(encoding="utf-8")
            assert secret_tok not in yml_txt
            assert "SANDCASTLE_VLLM_API_KEY" in yml_txt

            steps = res.get("reasoning_steps") or []
            assert steps == [
                "Step 1: checking bash env.",
                "Step 2: checking Python eval env.",
                "Step 3: checking JS eval env.",
                "Step 4: summarizing checks.",
            ]
            assert "\n\n---\n\n" in str(res.get("reasoning_content") or "")

            tr_lines = [
                json.loads(ln)
                for ln in (sess.session_dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            asst_evs = [ev for ev in tr_lines if ev.get("event") == "assistant_message"]
            assert len(asst_evs) == 1
            assert asst_evs[0].get("reasoning_steps") == steps
            assert secret_tok not in (sess.session_dir / "transcript.jsonl").read_text(encoding="utf-8")
            assert secret_tok not in (sess.session_dir / "messages.json").read_text(encoding="utf-8")

            # Verify async wakeup notice emits `notif["text"]` rather than generic `async_wakeup`
            notices: List[str] = []
            monkeypatch.setattr(sess, "_emit_lifecycle_notice", notices.append)
            monkeypatch.setattr(
                plato_session,
                "run_omp_turn",
                lambda **_kw: {
                    "ok": True,
                    "response": "Ack",
                    "reasoning": None,
                    "reasoning_steps": [],
                    "async_notifications": [{"type": "async_wakeup", "text": "Background scan finished: 3 devices found"}],
                    "tool_events": [],
                    "files_modified": [],
                    "steps": 1,
                },
            )
            sess.run_turn("status?")
            assert any("Background scan finished: 3 devices found" in n for n in notices), notices

        redacted_payload = plato_session._redact_persistence_payload(
            {
                "db": "postgres://user:MySecretPw99@db.host/app",
                "prose": "User: alice, password: MyProsePassword123",
                "pem": "-----BEGIN PRIVATE KEY-----\nABCDEF123456\n-----END PRIVATE KEY-----",
            }
        )
        blob = json.dumps(redacted_payload)
        assert "MySecretPw99" not in blob
        assert "MyProsePassword123" not in blob
        assert "ABCDEF123456" not in blob

        with pytest.raises(ValueError):
            plato_security.assert_no_unredacted_secrets("leaked sk-abcdefghij1234567890 token")
        with pytest.raises(ValueError):
            plato_security.assert_no_unredacted_secrets("postgres://alice:hunter2pass@host/db")
    finally:
        srv.stop()
