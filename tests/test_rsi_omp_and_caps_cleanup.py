"""Tests for FS-007 Wave 1 root-cause cap cleanups, config/onboarding alignment, and omp adapter extensions."""

from __future__ import annotations

import inspect
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

import platodoom.catalog as catalog
import platodoom.config as config
import platodoom.onboarding as onboarding
import platodoom.session as plato_session
import platodoom.tools as tools
import scripts.omp_qwen_adapter as omp_adapter


def _make_fake_http_response(body: str, content_type: str = "application/json") -> Any:
    raw = body.encode("utf-8")

    class _FakeResp:
        def __init__(self) -> None:
            self.status = 200
            self.headers = {"Content-Type": content_type}
            self._bio = io.BytesIO(raw)

        def read(self, n: int = -1) -> bytes:
            return self._bio.read(n)

        def readline(self, limit: int = -1) -> bytes:
            return self._bio.readline(limit)

        def close(self) -> None:
            self._bio.close()

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *args: Any) -> None:
            self.close()

    return _FakeResp()


class TestToolReadFileUncapped(unittest.TestCase):
    def test_reads_over_400_lines_and_24kb_without_truncation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "large_trace.jsonl"
            line_payload = "x" * 70
            total_lines = 750
            content = "\n".join(f"line-{i:04d}-{line_payload}" for i in range(1, total_lines + 1)) + "\n"
            self.assertGreater(len(content.encode("utf-8")), 40_000)
            target.write_text(content, encoding="utf-8")

            out = tools.tool_read_file(str(target), cwd=tmp)
            self.assertIn(f"showing lines 1-{total_lines} of {total_lines}]", out)
            self.assertNotIn("truncated at", out)
            self.assertIn(" 750: line-0750-", out)

    def test_explicit_line_slicing_binary_rejection_and_env_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            txt = Path(tmp) / "sliced.txt"
            txt.write_text("\n".join(f"row-{i}" for i in range(1, 21)), encoding="utf-8")
            sliced = tools.tool_read_file(str(txt), start_line=5, end_line=8, cwd=tmp)
            self.assertIn("showing lines 5-8 of 20]", sliced)
            self.assertIn("   5: row-5", sliced)
            self.assertIn("   8: row-8", sliced)
            self.assertNotIn("row-4", sliced)
            self.assertNotIn("row-9", sliced)

            binary_file = Path(tmp) / "bin.dat"
            binary_file.write_bytes(b"ELF\x00\x01\x02\x03")
            bin_res = tools.tool_read_file(str(binary_file), cwd=tmp)
            self.assertIn("BINARY FILE REJECTED", bin_res)

            env_file = Path(tmp) / ".env"
            env_file.write_text("SECRET_TOKEN=supersecretvalue123\n", encoding="utf-8")
            env_res = tools.tool_read_file(str(env_file), cwd=tmp)
            self.assertNotIn("supersecretvalue123", env_res)


class TestSessionCapsAndTimeoutCleanup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home_dir = Path(self._tmp.name) / "home"
        self.ws_dir = Path(self._tmp.name) / "ws"
        self.agent_dir = Path(self._tmp.name) / "omp_agent"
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
        )
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)

    def test_platodoom_session_alias_and_legacy_loop_retired(self) -> None:
        self.assertIs(plato_session.PlatodoomSession, plato_session.PlatoSession)
        sig_turn = inspect.signature(plato_session.PlatoSession.run_turn)
        self.assertIsNone(sig_turn.parameters["max_tool_steps"].default)
        self.assertIn("approval_handler", sig_turn.parameters)
        # Legacy Python tool-calling loop and direct SSE consumer must be permanently retired
        self.assertFalse(hasattr(plato_session, "_consume_chat_completion_stream"))
        self.assertFalse(hasattr(plato_session.PlatoSession, "_execute_tool_call"))
        self.assertFalse(hasattr(plato_session.PlatoSession, "_parse_response_tool_calls"))

    def test_open_session_http_request_guards_timeout_none(self) -> None:
        import urllib.request

        req = urllib.request.Request("http://127.0.0.1:9999/v1/chat/completions", method="POST")
        sentinel = object()
        with (
            mock.patch.object(plato_session, "_open_http_request", side_effect=AssertionError("must not call _open_http_request when timeout is None")),
            mock.patch.object(urllib.request, "urlopen", return_value=sentinel) as mock_urlopen,
        ):
            res = plato_session._open_session_http_request(req, timeout=None)
            self.assertIs(res, sentinel)
            mock_urlopen.assert_called_once_with(req, timeout=None)

    def test_run_turn_multi_step_live_omp_and_remote_stream_timeouts_disabled(self) -> None:
        import http.server
        import socketserver
        import threading

        target_file = self.ws_dir / "note.txt"
        target_file.write_text("hello world\n", encoding="utf-8")

        call_count = 0

        class _MultiStepHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path.endswith("/models"):
                    body = json.dumps(
                        {
                            "object": "list",
                            "data": [{"id": "qwen4-35b-official", "object": "model", "model_type": "qwen4_moe", "max_model_len": 1048576}],
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self) -> None:
                nonlocal call_count
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                call_count += 1
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()

                def _emit_chunk(delta: Dict[str, Any], fr: Any = None) -> None:
                    obj = {
                        "id": f"cmpl-{call_count}",
                        "object": "chat.completion.chunk",
                        "model": "qwen4-35b-official",
                        "choices": [{"index": 0, "delta": delta, "finish_reason": fr}],
                    }
                    self.wfile.write(f"data: {json.dumps(obj)}\n\n".encode("utf-8"))
                    self.wfile.flush()

                if call_count <= 5:
                    _emit_chunk(
                        {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": f"tc_{call_count}",
                                    "type": "function",
                                    "function": {
                                        "name": "read",
                                        "arguments": json.dumps({"path": "note.txt"}),
                                    },
                                }
                            ],
                        }
                    )
                    _emit_chunk({}, "tool_calls")
                else:
                    _emit_chunk({"role": "assistant", "content": "Completed 5 live omp read steps cleanly."})
                    _emit_chunk({}, "stop")
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        httpd = socketserver.TCPServer(("127.0.0.1", 0), _MultiStepHandler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(httpd.server_close)

        # Even if legacy env var PLATODOOM_USE_OMP=0 is set, PlatoSession MUST still route through omp
        with mock.patch.dict(os.environ, {"PLATODOOM_USE_OMP": "0"}, clear=False):
            sess = plato_session.PlatodoomSession(
                model_alias="qwen4-35b-official",
                access_mode="workspace-write",
                workspace_dir=self.ws_dir,
                endpoint_url=f"http://127.0.0.1:{port}/v1",
                auto_attach_warm=False,
                no_colab=True,
            )
            res = sess.run_turn("Read note 5 times", use_cache=False)

        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(call_count, 6)
        self.assertEqual(len(res["tool_events"]), 5)
        self.assertEqual(res["response"], "Completed 5 live omp read steps cleanly.")

        # Verify remote stream timeouts are explicitly disabled in models.yml compat
        models_yml_txt = (self.agent_dir / "models.yml").read_text(encoding="utf-8")
        self.assertIn("streamFirstEventTimeoutMs: 0", models_yml_txt)
        self.assertIn("streamIdleTimeoutMs: 0", models_yml_txt)


class TestCatalogContextScaling(unittest.TestCase):
    def test_qwen4_1m_turn0_budget_scales_above_18k_while_64k_stays_conservative(self) -> None:
        prof_1m = catalog.resolve_model_context_profile(
            "qwen4-35b-official",
            context_window=1048576,
            active_tools=["read", "grep", "glob"],
        )
        self.assertTrue(prof_1m["feasible"])
        self.assertGreater(prof_1m["max_turn0_prompt_tokens"], 450_000)

        prof_d_1m = catalog.resolve_model_context_profile(
            "r1-32b",
            context_window=262144,
        )
        self.assertGreater(prof_d_1m["max_turn0_prompt_tokens"], 100_000)

        prof_128k = catalog.resolve_model_context_profile(
            "qwen3.8-27b",
            context_window=131072,
        )
        self.assertEqual(prof_128k["max_turn0_prompt_tokens"], 18000)


class TestConfigAndOnboardingAlignment(unittest.TestCase):
    def test_schema_defaults_and_auth_status_tunnel_provider(self) -> None:
        self.assertEqual(config.DEFAULT_USER_CONFIG_SCHEMA["auth"]["tunnel_provider"], "ngrok")
        self.assertEqual(
            config.DEFAULT_USER_CONFIG_SCHEMA["rsi"],
            {"home": None, "mycastle_repo": None, "skills_repo": None},
        )

        with tempfile.TemporaryDirectory() as tmp:
            env_base = {"PLATODOOM_HOME": tmp, "PLATODOOM_CONFIG_DIR": tmp, "HOME": tmp}
            self.assertIsNone(config.get_user_config_value("rsi.home", env=env_base))
            config.set_user_config_value("rsi.home", "/tmp/custom-rsi", env=env_base)
            self.assertEqual(config.get_user_config_value("rsi.home", env=env_base), "/tmp/custom-rsi")

            status_no_token = onboarding.get_auth_status(env=env_base)
            self.assertEqual(status_no_token["tunnel_provider"], "cloudflare")

            status_with_ngrok = onboarding.get_auth_status(env={**env_base, "NGROK_AUTHTOKEN": "tok_test_123456"})
            self.assertEqual(status_with_ngrok["tunnel_provider"], "ngrok")

            config.set_user_config_value("auth.tunnel_provider", "cloudflare", env=env_base)
            status_explicit_cf = onboarding.get_auth_status(env={**env_base, "NGROK_AUTHTOKEN": "tok_test_123456"})
            self.assertEqual(status_explicit_cf["tunnel_provider"], "cloudflare")


class TestOmpQwendapterExtensions(unittest.TestCase):
    def test_run_omp_turn_isolation_add_dirs_max_time_no_offload_and_no_probe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work_dir = root / "worktree"
            extra_a = root / "skills"
            extra_b = root / "myCastle"
            missing_dir = root / "does_not_exist"
            agent_dir = root / "agent"
            session_dir = root / "internal-transcripts"
            for d in (work_dir, extra_a, extra_b, agent_dir):
                d.mkdir(parents=True, exist_ok=True)

            captured_cmds: List[List[str]] = []
            captured_prompts: List[str] = []

            class _FakeProc:
                def __init__(self, cmd: List[str]) -> None:
                    captured_cmds.append(cmd)
                    self.stdin = io.StringIO()
                    orig_close = self.stdin.close

                    def _capture_close() -> None:
                        captured_prompts.append(self.stdin.getvalue())
                        orig_close()

                    self.stdin.close = _capture_close  # type: ignore[method-assign]
                    events = [
                        json.dumps({"type": "session", "id": "omp-sess-xyz"}),
                        json.dumps(
                            {
                                "type": "agent_end",
                                "messages": [
                                    {
                                        "role": "assistant",
                                        "content": [{"type": "text", "text": '{"verdict":"PASS"}'}],
                                    }
                                ],
                            }
                        ),
                    ]
                    self.stdout = io.StringIO("\n".join(events) + "\n")
                    self.stderr = io.StringIO("")

                def wait(self) -> int:
                    return 0

            large_prompt = "Evaluate session\n" + ("A" * 60_000)

            with (
                mock.patch.dict(os.environ, {"SANDCASTLE_MCP_SERVERS": "playwright"}, clear=False),
                mock.patch.object(omp_adapter, "resolve_omp_runtime_env", return_value=("/usr/local/bin/omp", "/usr/local/bin/bun", dict(os.environ))),
                mock.patch.object(omp_adapter, "probe_colab_qwen_endpoint", side_effect=AssertionError("must not probe when verify_endpoint=False")),
                mock.patch.object(omp_adapter.subprocess, "Popen", side_effect=lambda cmd, **kw: _FakeProc(cmd)),
            ):
                res = omp_adapter.run_omp_turn(
                    prompt=large_prompt,
                    cwd=work_dir,
                    endpoint_url="https://qwen4-live.ngrok.io/v1",
                    api_key="EMPTY",
                    model_id="qwen4-35b-official",
                    context_window=1048576,
                    session_dir=session_dir,
                    tools="read,grep,glob",
                    auto_approve=True,
                    agent_dir=agent_dir,
                    verify_endpoint=False,
                    live_model_record={"id": "qwen4-35b-official", "max_model_len": 1048576, "reasoning": True},
                    enable_preflight_offload=False,
                    enable_completion_closeout=False,
                    add_dirs=[extra_a, extra_b, extra_a, missing_dir],
                    no_skills=True,
                    no_rules=True,
                    no_context_files=True,
                    no_extensions=True,
                    no_lsp=True,
                    max_time_sec=180.0,
                )

            self.assertTrue(res["ok"])
            self.assertEqual(res["session_id"], "omp-sess-xyz")
            self.assertEqual(res["response"], '{"verdict":"PASS"}')
            self.assertFalse(res["preflight"]["offloaded"])
            self.assertFalse((work_dir / ".sandcastle" / "tmp").exists())
            self.assertFalse((work_dir / ".mcp.json").exists())
            self.assertEqual(captured_prompts[0], large_prompt)

            cmd = captured_cmds[0]
            self.assertIn("--no-skills", cmd)
            self.assertIn("--no-rules", cmd)
            self.assertIn("--no-context-files", cmd)
            self.assertIn("--no-extensions", cmd)
            self.assertEqual(cmd.count("--no-lsp"), 1)
            self.assertIn("--auto-approve", cmd)
            self.assertEqual(cmd[cmd.index("--max-time") + 1], "180")
            add_dir_vals = [cmd[i + 1] for i, tok in enumerate(cmd) if tok == "--add-dir"]
            self.assertEqual(add_dir_vals, [str(extra_a.resolve()), str(extra_b.resolve())])

    def test_run_omp_turn_cancel_event_terminates_active_subprocess(self) -> None:
        import sys
        import threading
        import time

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work_dir = root / "work"
            work_dir.mkdir()
            agent_dir = root / "agent"
            session_dir = root / "sess"
            ready_marker = root / "omp_started.flag"
            fake_omp = root / "fake_omp.py"
            fake_omp.write_text(
                f"#!{sys.executable}\n"
                "import json, pathlib, time\n"
                "print(json.dumps({'type': 'session', 'id': 'omp-cancel-sess'}), flush=True)\n"
                f"pathlib.Path({str(ready_marker)!r}).write_text('ready', encoding='utf-8')\n"
                "time.sleep(30)\n",
                encoding="utf-8",
            )
            fake_omp.chmod(0o755)

            cancel_ev = threading.Event()
            stop_watcher = threading.Event()

            def _trigger_after_session_emitted() -> None:
                deadline = time.monotonic() + 10.0
                while not stop_watcher.is_set() and time.monotonic() < deadline:
                    if ready_marker.is_file():
                        # Allow parent stdout reader to consume the flushed session line
                        time.sleep(0.05)
                        cancel_ev.set()
                        return
                    time.sleep(0.02)

            watcher = threading.Thread(target=_trigger_after_session_emitted, daemon=True)
            watcher.start()
            t0 = time.monotonic()
            try:
                with (
                    mock.patch.object(
                        omp_adapter,
                        "resolve_omp_runtime_env",
                        return_value=(str(fake_omp), sys.executable, dict(os.environ)),
                    ),
                    mock.patch.object(omp_adapter, "sync_omp_models_yml", return_value=agent_dir / "models.yml"),
                ):
                    res = omp_adapter.run_omp_turn(
                        prompt="long turn",
                        cwd=work_dir,
                        endpoint_url="https://qwen4-live.ngrok.io/v1",
                        api_key="EMPTY",
                        model_id="qwen4-35b-official",
                        context_window=1048576,
                        session_dir=session_dir,
                        tools="read,grep,glob",
                        auto_approve=True,
                        agent_dir=agent_dir,
                        verify_endpoint=False,
                        live_model_record={"id": "qwen4-35b-official", "max_model_len": 1048576, "reasoning": True},
                        enable_preflight_offload=False,
                        enable_completion_closeout=False,
                        no_skills=True,
                        no_rules=True,
                        no_context_files=True,
                        no_extensions=True,
                        no_lsp=True,
                        cancel_event=cancel_ev,
                    )
            finally:
                stop_watcher.set()
                watcher.join(timeout=2.0)
            elapsed = time.monotonic() - t0
            self.assertFalse(res["ok"])
            self.assertIn("cancel", str(res.get("error") or "").lower())
            self.assertEqual(res.get("session_id"), "omp-cancel-sess")
            self.assertLess(elapsed, 5.0)

    def test_omp_tool_contract_help_parsing_and_fail_fast_validation(self) -> None:
        # Centralized defaults must never contain judge-gated or interactive-only tools
        self.assertNotIn("find", omp_adapter.OMP_DEFAULT_BUILTIN_TOOLS)
        self.assertNotIn("ask", omp_adapter.OMP_DEFAULT_BUILTIN_TOOLS)
        self.assertNotIn("find", omp_adapter.OMP_WORKTREE_CODING_TOOLS)
        self.assertEqual(omp_adapter.OMP_READ_ONLY_AUDIT_TOOLS, ("read", "grep", "glob"))
        self.assertEqual(omp_adapter.OMP_WORKTREE_CODING_TOOLS, ("read", "edit", "write", "bash", "grep", "glob"))

        sample_help = (
            "Built-in Tools (names accepted by --tools):\n"
            "  # Enabled by default\n"
            "  read          - Read files, directories, URLs, archives, and databases\n"
            "  edit          - Edit files in place\n"
            "  write         - Create or overwrite files\n"
            "  bash          - Execute shell commands\n"
            "  grep          - Search file contents by regex\n"
            "  glob          - Find files by glob pattern\n"
            "  find          - Find code by describing what it does (when a native judge model is available)\n"
            "  ask           - Ask the user questions (interactive mode only)\n"
            "  lsp           - Language server queries (code intelligence)\n"
            "\n"
            "  # Optional (off by default; enable in settings)\n"
            "  github        - Query and act on GitHub repositories, issues, and PRs\n"
            "  ast_grep      - Search code with AST patterns\n"
            "\n"
            "Plugin Options:\n"
            "  --plugin-dir <path>        Load plugin from directory\n"
        )
        caps = omp_adapter.parse_omp_help_builtin_tools(sample_help)
        self.assertTrue(caps["parsed_from_help"])
        self.assertIn("find", caps["judge_gated"])
        self.assertIn("ask", caps["interactive_only"])
        self.assertIn("github", caps["optional_disabled"])
        self.assertIn("glob", caps["default_enabled"])

        # Valid Step 2 & Step 3 profiles pass cleanly
        for profile in (omp_adapter.OMP_READ_ONLY_AUDIT_TOOLS, omp_adapter.OMP_WORKTREE_CODING_TOOLS):
            clean, errs = omp_adapter.validate_omp_session_tools(
                profile,
                headless=True,
                no_judge=True,
                no_lsp=True,
                no_extensions=True,
                capabilities=caps,
            )
            self.assertEqual(errs, [])
            self.assertEqual(tuple(clean), profile)

        # Incompatible tools fail fast with actionable diagnostics
        _, find_errs = omp_adapter.validate_omp_session_tools(
            ("read", "find"), headless=True, no_judge=True, capabilities=caps
        )
        self.assertTrue(any("find" in e and "glob" in e for e in find_errs))

        _, ask_errs = omp_adapter.validate_omp_session_tools(
            ("read", "ask"), headless=True, no_judge=True, capabilities=caps
        )
        self.assertTrue(any("ask" in e and "interactive-only" in e for e in ask_errs))

        _, lsp_errs = omp_adapter.validate_omp_session_tools(
            ("read", "lsp"), headless=True, no_judge=True, no_lsp=True, capabilities=caps
        )
        self.assertTrue(any("lsp" in e and "--no-lsp" in e for e in lsp_errs))

        _, opt_errs = omp_adapter.validate_omp_session_tools(
            ("read", "github"), headless=True, no_judge=True, capabilities=caps
        )
        self.assertTrue(any("github" in e and "optional" in e for e in opt_errs))

        _, mcp_errs = omp_adapter.validate_omp_session_tools(
            ("read", "mcp__context7_query_docs"), headless=True, no_judge=True, no_extensions=True, capabilities=caps
        )
        self.assertTrue(any("--no-extensions" in e for e in mcp_errs))
        _, mcp_ok = omp_adapter.validate_omp_session_tools(
            ("read", "mcp__context7_query_docs"), headless=True, no_judge=True, no_extensions=False, capabilities=caps
        )
        self.assertEqual(mcp_ok, [])

        # run_omp_turn fails fast (exit_code=2, zero subprocess spawns) on incompatible tools
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with (
                mock.patch.object(
                    omp_adapter,
                    "resolve_omp_runtime_env",
                    return_value=("/usr/local/bin/omp", "/usr/local/bin/bun", dict(os.environ)),
                ),
                mock.patch.object(
                    omp_adapter.subprocess,
                    "Popen",
                    side_effect=AssertionError("must fail fast before spawning omp on invalid --tools"),
                ),
            ):
                bad_res = omp_adapter.run_omp_turn(
                    prompt="test",
                    cwd=root,
                    endpoint_url="https://qwen4-live.ngrok.io/v1",
                    api_key="EMPTY",
                    model_id="qwen4-35b-official",
                    context_window=1048576,
                    tools=["read", "edit", "find"],
                    verify_endpoint=False,
                    enable_preflight_offload=False,
                    enable_completion_closeout=False,
                    no_extensions=True,
                    no_lsp=True,
                )
            self.assertFalse(bad_res["ok"])
            self.assertEqual(bad_res["exit_code"], 2)
            self.assertIn("find", str(bad_res.get("error") or ""))

    def test_sandcastle_completion_contract_does_not_hijack_rsi_or_chat_but_preserves_sandcastle(self) -> None:
        # 1. RSI Step 3 prompt quoting Sandcastle strings in FAILED_SCORES_JSON must NOT match
        rsi_prompt = (
            "<!-- RSI_INTERNAL_AGENT: self-improvement-agent -->\n"
            "# Self-Improvement Agent\n"
            '{"evidence": [{"description": "Agent forgot blackboard done, handoff/r1/arch.txt, and <promise>COMPLETE</promise>"}]}\n'
        )
        self.assertIsNone(omp_adapter.extract_sandcastle_completion_contract(rsi_prompt, env={}))

        # 2. Ordinary interactive prompt quoting <promise>COMPLETE</promise> without Sandcastle identity must NOT match
        chat_prompt = "Why did the agent fail to print <promise>COMPLETE</promise> and blackboard done?"
        self.assertIsNone(omp_adapter.extract_sandcastle_completion_contract(chat_prompt, env={}))

        # 3. Real Sandcastle agent prompt MUST still produce the full completion contract
        real_sandcastle_prompt = (
            "---\n"
            "name: architecture-implementer\n"
            "---\n"
            "Run ID: 20261208T004811-059-ljfh\n"
            "Branch: agent/architecture-implementer-20261208T004811-059-ljfh\n\n"
            "Write `handoff/20261208T004811-059-ljfh/architecture-implementer.txt`, commit, run `blackboard done`, and emit <promise>COMPLETE</promise>.\n"
        )
        contract = omp_adapter.extract_sandcastle_completion_contract(
            real_sandcastle_prompt,
            env={"SANDCASTLE_AGENT_ID": "architecture-implementer", "SANDCASTLE_RUN_ID": "20261208T004811-059-ljfh"},
        )
        self.assertIsNotNone(contract)
        assert contract is not None
        self.assertEqual(contract["agent_id"], "architecture-implementer")
        self.assertEqual(contract["handoff_paths"], ["handoff/20261208T004811-059-ljfh/architecture-implementer.txt"])
        self.assertTrue(contract["requires_blackboard_done"])
        self.assertTrue(contract["requires_commit"])

        # 4. enable_completion_closeout=False suppresses --append-system-prompt even if prompt has Sandcastle text
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            captured_cmds: list[list[str]] = []

            class _FakeProc:
                def __init__(self, cmd: list[str]) -> None:
                    captured_cmds.append(list(cmd))
                    self.stdin = io.StringIO()
                    self.stdout = io.StringIO(
                        json.dumps({"type": "session", "id": "omp-rsi-clean"}) + "\n"
                        + json.dumps({
                            "type": "agent_end",
                            "messages": [{"role": "assistant", "content": [{"type": "text", "text": "Done"}]}],
                        }) + "\n"
                    )
                    self.stderr = io.StringIO("")

                def wait(self) -> int:
                    return 0

            with (
                mock.patch.object(
                    omp_adapter,
                    "resolve_omp_runtime_env",
                    return_value=("/usr/local/bin/omp", "/usr/local/bin/bun", dict(os.environ)),
                ),
                mock.patch.object(omp_adapter, "sync_omp_models_yml", return_value=root / "models.yml"),
                mock.patch.object(omp_adapter.subprocess, "Popen", side_effect=lambda cmd, **kw: _FakeProc(cmd)),
            ):
                res = omp_adapter.run_omp_turn(
                    prompt=real_sandcastle_prompt,
                    cwd=root,
                    endpoint_url="https://qwen4-live.ngrok.io/v1",
                    api_key="EMPTY",
                    model_id="qwen4-35b-official",
                    context_window=1048576,
                    tools=list(omp_adapter.OMP_WORKTREE_CODING_TOOLS),
                    verify_endpoint=False,
                    enable_preflight_offload=False,
                    enable_completion_closeout=False,
                    no_extensions=True,
                    no_lsp=True,
                )

            self.assertTrue(res["ok"])
            self.assertIsNone(res["completion_contract"])
            cmd = captured_cmds[0]
            append_vals = [cmd[i + 1] for i, tok in enumerate(cmd) if tok == "--append-system-prompt"]
            self.assertFalse(any("SANDCASTLE COMPLETION CONTRACT" in v for v in append_vals))


if __name__ == "__main__":
    unittest.main()
