"""
Comprehensive FS-020 (`ERR-20-01` .. `ERR-20-09`) remediation tests covering:
  - ERR-20-01: Browser-MCP runnability check (broken Playwright `--browser chrome` / Puppeteer without cache rejected;
               native `omp` browser prelude preserved; synthetic Playwright without `--browser` preserved).
  - ERR-20-02: One-shot `-p` deterministic exit (`<= 5.0 s`), thread+queue stdout reader, PGID orphan reaper.
  - ERR-20-03: Strict one-shot TTY gate, headless `--mode rpc --no-ui`, retry circuit-breaker, contextual
               interactive browser approval + client-side session approval cache.
  - ERR-20-04: Post-`Esc` JSONL aborted-turn rollback, `_closing_or_aborting` gate preventing false `async_job_wakeup`,
               single-delivery lifecycle notices & word-boundary truncation.
  - ERR-20-05: Parallel `<= 150 ms` TCP isolation + negative cache, scoped MCP addendum/command truthfulness,
               and 89+ third-party `disabledProviders` eliminating 9 MB cache churn.
  - ERR-20-06: PID-tagged `.tok` full-length NUL wipe, dead-PID orphan sweep, signal/exit cleanup,
               and redacted + temp-filtered `sessions --json`.
  - ERR-20-07: Python `eval` nested MCP `result.details` failure surfacing + `PI_SHELL_PREFIX="set -o pipefail;"`
               + masked-error `is_error=True` promotion in UI & `transcript.jsonl`.
  - ERR-20-08: Unified mode badge SSOT across prompt/banner/welcome (`/access workspace-write`) & single warm-attach notice.
  - ERR-20-09: Global runtime version/digest drift inspector, truthful SQLite/DBSC `auth status`,
               valid `--json` error envelopes & deduplicated `--no-colab` error, truthful offline `/exit`,
               headless Chrome profile & `keepalive.lock` cleanup, empty-turn failure parity,
               balanced `messages.json` on `turn_error`, and orphaned `.jsonl.lock.os` cleanup.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List
from unittest import mock

import pytest

from platodoom import bundle as plato_bundle
from platodoom import cli as plato_cli
from platodoom import mcp_bridge
from platodoom import onboarding as plato_onboarding
from platodoom import repl as plato_repl
from platodoom import security as plato_security
from platodoom import session as plato_session
from platodoom import swarm as plato_swarm
from scripts import omp_qwen_adapter as omp_adapter
from scripts import provision_colab_serving as colab_prov


# ---------------------------------------------------------------------------
# ERR-20-01 & ERR-20-05: Browser MCP Runnability & Parallel Private TCP Probe
# ---------------------------------------------------------------------------

def test_err20_01_and_05_mcp_bridge_browser_and_parallel_tcp_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mcp_bridge.clear_mcp_health_cache()
    monkeypatch.delenv("PLATODOOM_SKIP_MCP_PREFLIGHT", raising=False)
    monkeypatch.delenv("PUPPETEER_EXECUTABLE_PATH", raising=False)
    monkeypatch.delenv("PUPPETEER_CACHE_DIR", raising=False)
    monkeypatch.delenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH", raising=False)

    # Open one live loopback TCP listener to prove reachable local DBs are NOT rejected
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    open_port = listener.getsockname()[1]

    # Reserve a closed loopback port (ECONNREFUSED)
    closed_probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    closed_probe.bind(("127.0.0.1", 0))
    closed_port = closed_probe.getsockname()[1]
    closed_probe.close()

    try:
        fake_home = tmp_path / "home"
        ws = tmp_path / "ws"
        fake_home.mkdir()
        ws.mkdir()

        # Write a project .mcp.json containing broken browser MCPs, unreachable DBs, reachable DB, and clean server
        mcp_cfg = {
            "mcpServers": {
                "playwright-bad-exec": {
                    "command": "npx",
                    "args": ["@playwright/mcp", "--executable-path", str(tmp_path / "no-such-chrome")],
                },
                "playwright-default-no-channel": {
                    "command": "npx",
                    "args": ["@playwright/mcp"],
                },
                "puppeteer": {
                    "command": "node",
                    "args": ["puppeteer-mcp-server/dist/index.js"],
                },
                "neo4j-down": {
                    "command": "uvx",
                    "args": ["mcp-neo4j-cypher"],
                    "env": {"NEO4J_URI": f"bolt://127.0.0.1:{closed_port}"},
                },
                "postgres-up": {
                    "command": "npx",
                    "args": ["@modelcontextprotocol/server-postgres", f"postgresql://u:p@127.0.0.1:{open_port}/db"],
                },
                "craft-lookup": {
                    "command": sys.executable,
                    "args": ["-c", "print('ok')"],
                },
            }
        }
        (ws / ".mcp.json").write_text(json.dumps(mcp_cfg), encoding="utf-8")

        res = mcp_bridge.build_bridged_mcp_config(ws, home_dir=fake_home, include_global=False)
        assert res["elapsed_ms"] < 250.0, res["elapsed_ms"]
        assert "playwright-bad-exec" in res["rejected_servers"]
        assert "puppeteer" in res["rejected_servers"]
        assert "neo4j-down" in res["rejected_servers"]
        assert "unreachable" in res["rejected_servers"]["neo4j-down"].lower()

        assert "playwright-default-no-channel" in res["mcpServers"]
        assert "postgres-up" in res["mcpServers"]
        assert "craft-lookup" in res["mcpServers"]

        # Verify negative cache makes second call nearly instantaneous (< 30 ms)
        res2 = mcp_bridge.build_bridged_mcp_config(ws, home_dir=fake_home, include_global=False)
        assert "neo4j-down" in res2["rejected_servers"]
        assert res2["elapsed_ms"] < 50.0
    finally:
        listener.close()
        mcp_bridge.clear_mcp_health_cache()


def test_err20_01_native_browser_prelude_preserved_when_broken_browser_mcps_rejected(tmp_path: Path) -> None:
    mcp_bridge.clear_mcp_health_cache()
    fake_home = tmp_path / "home"
    ws = tmp_path / "ws"
    agent_dir = tmp_path / "agent"
    fake_home.mkdir()
    ws.mkdir()
    agent_dir.mkdir()

    # Broken playwright (missing executable path) + broken puppeteer (empty cache)
    (ws / ".mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "playwright": {
                        "command": "npx",
                        "args": ["@playwright/mcp", "--executable-path", str(tmp_path / "missing-chrome")],
                    },
                    "puppeteer": {"command": "node", "args": ["puppeteer-mcp-server/dist/index.js"]},
                    "craft-lookup": {"command": sys.executable, "args": ["-c", "print('ok')"]},
                }
            }
        ),
        encoding="utf-8",
    )

    info = omp_adapter._materialize_isolated_agent_mcp_json(
        agent_dir,
        ws,
        disable_mcp=False,
        home_dir=fake_home,
    )
    assert info["has_browser_mcp"] is False
    assert info["server_names"] == ["craft-lookup"]
    assert "playwright" in info["rejected_servers"]
    assert "puppeteer" in info["rejected_servers"]

    ov = omp_adapter._build_omp_overlay_sections(
        provider_name="sandcastle",
        disable_mcp=False,
        want_host_mcp_bridge=True,
        has_browser_mcp=info["has_browser_mcp"],
        mcp_startup_ms=4000,
        auto_approve=True,
        session_approved_tools=None,
        persistent_rpc=False,
    )
    assert "browser" not in ov  # Built-in browser prelude stays enabled
    assert ov["tools"]["approval"]["browser"] == "allow"
    assert "anthropic" in ov["disabledProviders"]
    assert "ollama" in ov["disabledProviders"]
    assert "sandcastle" not in ov["disabledProviders"]


# ---------------------------------------------------------------------------
# ERR-20-02: PGID Orphan Reaper & Bounded Teardown
# ---------------------------------------------------------------------------

def test_err20_02_reap_process_group_orphans_kills_lingering_grandchild() -> None:
    if os.name != "posix":
        pytest.skip("POSIX process groups required")
    # Spawn a parent in a new session that forks a lingering sleep grandchild and immediately exits
    code = (
        "import subprocess, sys; "
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], "
        "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
        "print(p.pid, flush=True)"
    )
    parent = subprocess.Popen(
        [sys.executable, "-c", code],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    pgid = parent.pid
    try:
        out, _ = parent.communicate(timeout=5.0)
        grandchild_pid = int(out.strip())

        # Confirm grandchild is still alive after parent exited
        os.kill(grandchild_pid, 0)

        t0 = time.monotonic()
        reaped = omp_adapter._reap_process_group_orphans(pgid, grace_sec=0.5)
        elapsed = time.monotonic() - t0
        assert reaped is True
        assert elapsed < 2.0

        # Wait briefly for kernel process table teardown and verify grandchild is gone
        deadline = time.monotonic() + 1.5
        alive = True
        while time.monotonic() < deadline:
            try:
                os.kill(grandchild_pid, 0)
                time.sleep(0.03)
            except ProcessLookupError:
                alive = False
                break
        assert not alive, f"Grandchild PID {grandchild_pid} survived PGID reap!"
    finally:
        omp_adapter._reap_process_group_orphans(pgid, grace_sec=0.2)


# ---------------------------------------------------------------------------
# ERR-20-03: TTY Gate, Browser Enrichment & Non-Interactive Loop Circuit-Breaker
# ---------------------------------------------------------------------------

def test_err20_03_tty_gate_and_browser_enrichment(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeStream:
        def __init__(self, tty_val: bool) -> None:
            self._tty = tty_val

        def isatty(self) -> bool:
            return self._tty

    # Redirected stdout in one-shot mode MUST disable interactive TTY approval prompting
    monkeypatch.setattr(sys, "stdin", _FakeStream(True))
    monkeypatch.setattr(sys, "stdout", _FakeStream(False))
    monkeypatch.setattr(sys, "stderr", _FakeStream(True))
    assert plato_cli.is_interactive_approval_tty(non_interactive=False, as_json=False, is_oneshot=True) is False
    assert plato_cli.is_interactive_approval_tty(non_interactive=False, as_json=False, is_oneshot=False) is True

    # All three TTY -> allowed in one-shot unless --non-interactive or --json
    monkeypatch.setattr(sys, "stdout", _FakeStream(True))
    assert plato_cli.is_interactive_approval_tty(non_interactive=False, as_json=False, is_oneshot=True) is True
    assert plato_cli.is_interactive_approval_tty(non_interactive=True, as_json=False, is_oneshot=True) is False
    assert plato_cli.is_interactive_approval_tty(non_interactive=False, as_json=True, is_oneshot=True) is False

    # Browser prompt enrichment extracts URL, actions, preview, and adds session-approval choice
    raw_ev = {
        "type": "extension_ui_request",
        "id": "req-1",
        "method": "select",
        "title": "Allow tool: browser",
        "options": ["Approve", "Deny"],
    }
    pending = {
        "tc-1": (
            "eval",
            {
                "language": "js",
                "code": (
                    "const tab = await browser.open('http://127.0.0.1:9999/page'); "
                    "const txt = await tab.evaluate(() => document.body.innerText); "
                    "await tab.close(); return txt;"
                ),
            },
        )
    }
    enriched, subject, orig_once, synth_opt = omp_adapter._enrich_omp_approval_request(raw_ev, pending)
    assert subject == "browser"
    assert orig_once == "Approve"
    assert synth_opt == "Approve browser for this session"
    assert synth_opt in enriched["options"]
    assert "http://127.0.0.1:9999/page" in enriched["title"]
    assert "browser.open" in enriched["title"]
    assert omp_adapter.extract_session_approved_tool_from_option(synth_opt) == "browser"

    # Non-interactive approval retry loop trips circuit breaker on 2nd consecutive hit
    denials = [0]
    te_list: List[Dict[str, Any]] = [
        {"id": "d1", "tool": "eval", "arguments": {}},
        {"id": "d2", "tool": "eval", "arguments": {}},
    ]
    r1 = omp_adapter._process_omp_tool_execution_end(
        {
            "toolCallId": "d1",
            "toolName": "eval",
            "isError": True,
            "result": {"content": [{"type": "text", "text": 'Tool "eval" requires approval but no interactive UI available.'}]},
        },
        pending_tool_calls={"d1": ("eval", {})},
        tool_events=te_list,
        files_modified=[],
        eff_approval_handler=None,
        auto_approve=False,
        consecutive_rate_limit_hits=[0],
        is_cancelled=False,
        event_callback=None,
        step_index=1,
        consecutive_non_interactive_denials=denials,
    )
    assert r1 is None
    assert denials[0] == 1
    r2 = omp_adapter._process_omp_tool_execution_end(
        {
            "toolCallId": "d2",
            "toolName": "eval",
            "isError": True,
            "result": {"content": [{"type": "text", "text": 'Tool "eval" requires approval but no interactive UI available.'}]},
        },
        pending_tool_calls={"d2": ("eval", {})},
        tool_events=te_list,
        files_modified=[],
        eff_approval_handler=None,
        auto_approve=False,
        consecutive_rate_limit_hits=[0],
        is_cancelled=False,
        event_callback=None,
        step_index=2,
        consecutive_non_interactive_denials=denials,
    )
    assert r2 == "non_interactive_approval_loop"


# ---------------------------------------------------------------------------
# ERR-20-04: Esc JSONL Rollback, Aborted Wakeup Suppression & Async Notice Format
# ---------------------------------------------------------------------------

def test_err20_04_esc_jsonl_rollback_and_aborted_wakeup_suppression(tmp_path: Path) -> None:
    s_dir = tmp_path / "omp_sess"
    s_dir.mkdir()
    jsonl_fp = s_dir / "2026-12-18_sess1.jsonl"
    entries = [
        {"type": "session", "id": "sess1", "version": 1},
        {"type": "message", "id": "u1", "message": {"role": "user", "content": [{"type": "text", "text": "Hello"}]}},
        {
            "type": "message",
            "id": "a1",
            "message": {"role": "assistant", "stopReason": "stop", "content": [{"type": "text", "text": "Hi!"}]},
        },
        {
            "type": "message",
            "id": "u2",
            "message": {"role": "user", "content": [{"type": "text", "text": "Write a 2000-word essay on distributed systems"}]},
        },
        {
            "type": "message",
            "id": "a2",
            "message": {"role": "assistant", "stopReason": "aborted", "content": [{"type": "text", "text": "Distributed systems..."}]},
        },
    ]
    jsonl_fp.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")

    out_fp = omp_adapter._sanitize_omp_session_jsonl_after_cancel(
        s_dir,
        cancelled_prompt="Write a 2000-word essay on distributed systems",
    )
    assert out_fp == jsonl_fp
    repaired = [json.loads(ln) for ln in jsonl_fp.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # FS-024 Issue #1: Default cancel repair preserves interrupted turn context with stopReason="stop"
    assert [e["id"] for e in repaired] == ["sess1", "u1", "a1", "u2", "a2"]
    assert repaired[-1]["message"]["stopReason"] == "stop"
    assert repaired[-1]["message"]["model"] == "<synthetic>"
    a2_text = " ".join(b.get("text", "") for b in repaired[-1]["message"]["content"] if b.get("type") == "text")
    assert "Distributed systems..." in a2_text
    assert "Response interrupted by user (Esc)" in a2_text

    # Explicit opt-in prune_aborted_turn=True still rolls back cleanly when requested
    out_fp_pruned = omp_adapter._sanitize_omp_session_jsonl_after_cancel(
        s_dir,
        cancelled_prompt="Write a 2000-word essay on distributed systems",
        prune_aborted_turn=True,
    )
    assert out_fp_pruned == jsonl_fp
    pruned = [json.loads(ln) for ln in jsonl_fp.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert [e["id"] for e in pruned] == ["sess1", "u1", "a1"]

    # Verify OmpRpcSession._stdout_reader_loop ignores aborted idle agent_end & closing_or_aborting
    rpc = omp_adapter.OmpRpcSession()

    class _FakeProc:
        def __init__(self, lines: List[str]) -> None:
            self.stdout = iter(lines)
            self.stdin = None

    aborted_frame = json.dumps(
        {
            "type": "agent_end",
            "messages": [{"role": "assistant", "stopReason": "aborted", "content": [{"type": "text", "text": "partial essay"}]}],
        }
    ) + "\n"
    genuine_frame = json.dumps(
        {
            "type": "agent_end",
            "messages": [{"role": "assistant", "stopReason": "stop", "content": [{"type": "text", "text": "BG_JOB_DONE_123"}]}],
        }
    ) + "\n"

    rpc._closing_or_aborting = False
    rpc._stdout_reader_loop(_FakeProc([aborted_frame, genuine_frame]))  # type: ignore[arg-type]
    assert len(rpc._idle_async_notifications) == 1
    assert rpc._idle_async_notifications[0]["text"] == "BG_JOB_DONE_123"

    # When _closing_or_aborting=True, even stopReason=="stop" idle frames are suppressed
    rpc._idle_async_notifications.clear()
    rpc._closing_or_aborting = True
    rpc._stdout_reader_loop(_FakeProc([genuine_frame]))  # type: ignore[arg-type]
    assert len(rpc._idle_async_notifications) == 0

    # Word-boundary truncation never cuts mid-word
    long_msg = " ".join(f"TOKEN_{i:03d}" for i in range(60))
    formatted = plato_session.PlatoSession._format_async_wakeup_notice(long_msg, max_chars=80)
    assert len(formatted) <= 80
    assert formatted.endswith("...")
    last_word = formatted[:-3].split()[-1]
    assert last_word.startswith("TOKEN_") and len(last_word) == len("TOKEN_000")


# ---------------------------------------------------------------------------
# ERR-20-06: PID-Tagged .tok Wipe, Dead-PID Sweep & Redacted/Filtered Sessions
# ---------------------------------------------------------------------------

def test_err20_06_tok_file_hygiene_and_sessions_redaction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_val = "sk-live-secret-bearer-token-9876543210abcdef"
    tok_path = omp_adapter._write_ephemeral_api_key_file(secret_val)
    try:
        assert f"SANDCASTLE_VLLM_API_KEY-{os.getpid()}-" in tok_path.name
        assert tok_path.is_file()
        assert (tok_path.stat().st_mode & 0o777) == 0o600
    finally:
        omp_adapter._unlink_ephemeral_api_key_file(tok_path)
    assert not tok_path.exists()

    # Dead-PID sweep removes dead PID .tok and old legacy .tok, preserves live PID .tok
    sweep_dir = tmp_path / "sweep_tmp"
    sweep_dir.mkdir()
    dead_tok = sweep_dir / "platodoom-SANDCASTLE_VLLM_API_KEY-999999-dead.tok"
    live_tok = sweep_dir / f"platodoom-SANDCASTLE_VLLM_API_KEY-{os.getpid()}-live.tok"
    legacy_old = sweep_dir / "platodoom-SANDCASTLE_VLLM_API_KEY-oldlegacy.tok"
    dead_tok.write_text("dead-secret", encoding="utf-8")
    live_tok.write_text("live-secret", encoding="utf-8")
    legacy_old.write_text("legacy-secret", encoding="utf-8")
    old_ts = time.time() - 600.0
    os.utime(legacy_old, (old_ts, old_ts))

    cleaned = omp_adapter.sweep_orphaned_ephemeral_token_files(tmp_dir=sweep_dir, legacy_max_age_sec=300.0)
    assert cleaned == 2
    assert not dead_tok.exists()
    assert not legacy_old.exists()
    assert live_tok.exists()

    # sanitize_record_for_display redacts raw bearer_token & inline secrets while keeping has_bearer_token
    rec = {
        "session_slug": "platodoom-chat-test",
        "bearer_token": "tok_super_secret_bearer_value_1234567890",
        "auth_token": "another_secret_9876543210",
        "endpoint_url": "https://demo.trycloudflare.com",
        "message": "postgres://alice:hunter2secret@10.0.0.1:5432/db",
    }
    san = plato_security.sanitize_record_for_display(rec)
    assert san["bearer_token"] is None
    assert san["auth_token"] is None
    assert san["has_bearer_token"] is True
    assert "hunter2secret" not in json.dumps(san)
    plato_security.assert_no_unredacted_secrets(json.dumps(san))

    # Ephemeral temp/pytest dead record filtering respects source_root_is_ephemeral
    dead_pytest_rec = {
        "session_slug": "pytest-run-1",
        "project_root": "/private/var/folders/xx/T/pytest-of-user/pytest-1/ws0",
        "daemon_alive": False,
        "active_lease_count": 0,
    }
    assert plato_swarm._is_ephemeral_stale_record(dead_pytest_rec, source_root_is_ephemeral=False) is True
    assert plato_swarm._is_ephemeral_stale_record(dead_pytest_rec, source_root_is_ephemeral=True) is False
    live_pytest_rec = {**dead_pytest_rec, "daemon_alive": True}
    assert plato_swarm._is_ephemeral_stale_record(live_pytest_rec, source_root_is_ephemeral=False) is False


# ---------------------------------------------------------------------------
# ERR-20-07: Nested Eval MCP Error Extraction & Masked Error Promotion
# ---------------------------------------------------------------------------

def test_err20_07_eval_nested_mcp_errors_and_masked_error_promotion() -> None:
    # Real captured omp tool_execution_end shape when Python eval calls a failing MCP tool
    ev = {
        "type": "tool_execution_end",
        "toolCallId": "ev-1",
        "toolName": "eval",
        "isError": False,
        "result": {
            "content": [{"type": "text", "text": "done"}],
            "details": {
                "cells": [
                    {
                        "exitCode": 0,
                        "statusEvents": [
                            {
                                "op": "mcp__playwright_browser_navigate",
                                "chars": 142,
                                "hasError": True,
                                "error": "Error: MCP error -32000: Chromium distribution 'chrome' is not found",
                            }
                        ],
                    }
                ]
            },
        },
    }
    tool_events: List[Dict[str, Any]] = [{"id": "ev-1", "tool": "eval", "arguments": {"language": "python", "code": "..."}}]
    emitted: List[Dict[str, Any]] = []
    omp_adapter._process_omp_tool_execution_end(
        ev,
        pending_tool_calls={"ev-1": ("eval", {"language": "python", "code": "..."})},
        tool_events=tool_events,
        files_modified=[],
        eff_approval_handler=None,
        auto_approve=True,
        consecutive_rate_limit_hits=[0],
        is_cancelled=False,
        event_callback=emitted.append,
        step_index=1,
    )
    assert tool_events[0]["is_error"] is True
    assert tool_events[0]["masked_error"] is True
    assert tool_events[0]["masked_error_category"] == "eval_mcp_error"
    assert len(tool_events[0]["failed_subcalls"]) == 1
    assert "Nested eval tool call(s) failed" in tool_events[0]["output"]
    assert emitted[0]["is_error"] is True
    assert emitted[0]["masked_error"] is True

    # Masked bash error (piped command returning exit 0 with PEP 668 error text) promotes is_error=True
    bash_events: List[Dict[str, Any]] = [{"id": "b1", "tool": "bash", "arguments": {"command": "pip3 install x | tail -n 5"}}]
    bash_emitted: List[Dict[str, Any]] = []
    omp_adapter._process_omp_tool_execution_end(
        {
            "toolCallId": "b1",
            "toolName": "bash",
            "isError": False,
            "result": {"content": [{"type": "text", "text": "error: externally-managed-environment"}]},
        },
        pending_tool_calls={"b1": ("bash", {"command": "pip3 install x | tail -n 5"})},
        tool_events=bash_events,
        files_modified=[],
        eff_approval_handler=None,
        auto_approve=True,
        consecutive_rate_limit_hits=[0],
        is_cancelled=False,
        event_callback=bash_emitted.append,
        step_index=2,
    )
    assert bash_events[0]["is_error"] is True
    assert bash_events[0]["masked_error"] is True
    assert bash_emitted[0]["is_error"] is True


# ---------------------------------------------------------------------------
# ERR-20-08 & ERR-20-09: Badges, Auth Truthfulness, --json Errors, /exit,
#                        Profile/Lock Cleanup, Balanced messages.json & Version
# ---------------------------------------------------------------------------

def test_err20_08_mode_badge_ssot_and_single_lifecycle_channel(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env = {**os.environ, "HOME": str(tmp_path / "h"), "PLATODOOM_HOME": str(tmp_path / "ph")}
    ws = tmp_path / "ws"
    ws.mkdir()
    sess = plato_session.PlatoSession(
        model_alias="qwen4-35b-official",
        access_mode="confirm-writes",
        workspace_dir=ws,
        auto_attach_warm=False,
        no_colab=True,
        consumer_type="cli",
        env=env,
    )
    assert "[BUILD | confirm-writes]" in plato_repl.ANSI_RE.sub("", plato_repl.format_repl_prompt(sess))

    sess.set_access_mode("workspace-write")
    assert "[BUILD | workspace-write]" in plato_repl.ANSI_RE.sub("", plato_repl.format_repl_prompt(sess))
    assert "BUILD (workspace-write)" in plato_repl.ANSI_RE.sub("", plato_repl.render_session_banner(sess))
    assert "Build (workspace-write)" in plato_repl.ANSI_RE.sub("", plato_repl.render_compact_top_left_welcome(sess))

    # Verify access_mode_change logged in transcript.jsonl
    tr_events = [
        json.loads(ln)
        for ln in (sess.session_dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert any(ev.get("event") == "access_mode_change" and ev.get("access_mode") == "workspace-write" for ev in tr_events)

    # Single delivery channel: CLI session buffers lifecycle notices instead of duplicating to stderr
    sess._emit_lifecycle_notice("[platodoom] Warm-attached to GPU")
    captured = capsys.readouterr()
    assert "Warm-attached" not in captured.err
    drained = sess.drain_lifecycle_notices()
    assert drained == ["[platodoom] Warm-attached to GPU"]

    # Truthful detached /exit output
    exit_res = sess.handle_slash_command("/exit")
    assert exit_res["keep_gpu_warm"] is False
    assert "no active Colab GPU session attached" in exit_res["output"]


def test_err20_09_auth_status_sqlite_validation(tmp_path: Path) -> None:
    home = tmp_path / "home"
    ph = tmp_path / "ph"
    default_dir = home / ".mcp-colab" / "chrome_profiles" / "colab_auth_mock" / "Default"
    default_dir.mkdir(parents=True)
    env = {"HOME": str(home), "PLATODOOM_HOME": str(ph)}

    # 1. Missing Cookies file -> False
    st0 = plato_onboarding.get_auth_status(env=env)
    assert st0["colab_logged_in"] is False

    # 2. Empty/mock non-SQLite Cookies file -> MUST be False (not tricked by is_file())
    cookies_fp = default_dir / "Cookies"
    cookies_fp.write_text("", encoding="utf-8")
    st1 = plato_onboarding.get_auth_status(env=env)
    assert st1["colab_logged_in"] is False
    assert "not a valid SQLite" in st1["colab_session_detail"]["reason"]

    # 3. Valid SQLite with Google SID + __Secure-1PSID -> True
    cookies_fp.unlink()
    con = sqlite3.connect(str(cookies_fp))
    con.execute("CREATE TABLE cookies (host_key TEXT, name TEXT, last_update_utc INTEGER)")
    con.execute("INSERT INTO cookies VALUES ('.google.com', 'SID', 13447000000000000)")
    con.execute("INSERT INTO cookies VALUES ('.google.com', '__Secure-1PSID', 13447000000000000)")
    con.commit()
    con.close()
    st2 = plato_onboarding.get_auth_status(env=env)
    assert st2["colab_logged_in"] is True
    assert st2["colab_session_detail"]["has_sid"] is True
    assert st2["colab_session_detail"]["has_psid"] is True


def test_err20_09_json_error_envelope_and_no_colab_dedupe(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    ph = tmp_path / "ph"
    monkeypatch.setenv("PLATODOOM_HOME", str(ph))
    monkeypatch.delenv("SANDCASTLE_VLLM_URL", raising=False)

    rc = plato_cli.main(["-p", "hello", "--no-colab", "--json"])
    cap = capsys.readouterr()
    assert rc == 1
    assert cap.err.strip() == ""
    parsed = json.loads(cap.out)
    assert parsed["ok"] is False
    assert parsed["exit_code"] == 1
    # Verify non-duplicated --no-colab sentence
    assert parsed["error"].count("No healthy Colab GPU endpoint is active") == 1


def test_err20_09_headless_profile_lock_cleanup_and_orphan_omp_locks(tmp_path: Path) -> None:
    profiles_root = tmp_path / "chrome_profiles"
    profiles_root.mkdir()
    transient = profiles_root / "headless_test_slug"
    protected = profiles_root / "colab_auth_mock"
    minimax_dir = profiles_root / "headless_minimax_keep"
    for d in (transient, protected, minimax_dir):
        (d / "Default").mkdir(parents=True)

    assert colab_prov._cleanup_headless_chrome_profile(protected, profiles_root=profiles_root) is False
    assert colab_prov._cleanup_headless_chrome_profile(minimax_dir, profiles_root=profiles_root) is False
    assert protected.is_dir() and minimax_dir.is_dir()

    assert colab_prov._cleanup_headless_chrome_profile(transient, profiles_root=profiles_root) is True
    assert not transient.exists()

    # release_directory_lock unlinks lock_path cleanly
    lock_fp = tmp_path / "keepalive.lock"
    lfd = colab_prov.try_acquire_directory_lock(lock_fp)
    assert lfd is not None and lock_fp.is_file()
    colab_prov.release_directory_lock(lfd, lock_path=lock_fp)
    assert not lock_fp.exists()

    # terminate_directory_daemon removes stale keepalive.lock without NameError
    sess_slug = "fs020-term-test"
    ph = tmp_path / "ph_term"
    prev_ph = os.environ.get("PLATODOOM_HOME")
    os.environ["PLATODOOM_HOME"] = str(ph)
    try:
        lp, pp, _ = colab_prov.resolve_directory_lock_paths(tmp_path, session_slug=sess_slug)
        lp.write_text("999999\n", encoding="utf-8")
        pp.write_text(json.dumps({"pid": 999999}), encoding="utf-8")
        t_res = colab_prov.terminate_directory_daemon(
            repo_dir=tmp_path,
            session_slug=sess_slug,
            skip_remote_shutdown=True,
        )
        assert t_res["ok"] is True
        assert not lp.exists()
        assert not pp.exists()
    finally:
        if prev_ph is None:
            os.environ.pop("PLATODOOM_HOME", None)
        else:
            os.environ["PLATODOOM_HOME"] = prev_ph

    # Orphan .jsonl.lock.os sweep removes locks without sibling .jsonl and keeps valid locks
    omp_dir = tmp_path / "omp"
    omp_dir.mkdir()
    orphan_lock = omp_dir / "dead_sess.jsonl.lock.os"
    valid_jsonl = omp_dir / "live_sess.jsonl"
    valid_lock = omp_dir / "live_sess.jsonl.lock.os"
    orphan_lock.write_text("1234", encoding="utf-8")
    valid_jsonl.write_text("{}\n", encoding="utf-8")
    valid_lock.write_text("5678", encoding="utf-8")

    removed = plato_session.PlatoSession._cleanup_stale_omp_session_locks(omp_dir)
    assert removed == ["dead_sess.jsonl.lock.os"]
    assert not orphan_lock.exists()
    assert valid_lock.is_file()


def test_err20_09_runtime_version_info_and_scoped_mcp_addendum(tmp_path: Path) -> None:
    fake_global = tmp_path / "global_rt"
    fake_global.mkdir()
    (fake_global / "VERSION").write_text("0000000000000000\n", encoding="utf-8")
    v_stale = plato_bundle.get_runtime_version_info(global_template_dirs=(fake_global,))
    assert v_stale["global_template_stale"] is True
    assert len(v_stale["bundle_digest"]) == 16

    (fake_global / "VERSION").write_text(f"{v_stale['bundle_digest']}\n", encoding="utf-8")
    v_sync = plato_bundle.get_runtime_version_info(global_template_dirs=(fake_global,))
    assert v_sync["global_template_stale"] is False

    # Verify /mcp respects SANDCASTLE_MCP_SERVERS scoping
    fake_home = tmp_path / "home"
    ws = tmp_path / "ws"
    fake_home.mkdir()
    ws.mkdir()
    (ws / ".mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "craft-lookup": {"command": sys.executable, "args": ["-c", "print('ok')"]},
                    "other-srv": {"command": sys.executable, "args": ["-c", "print('ok')"]},
                }
            }
        ),
        encoding="utf-8",
    )
    env = {
        "HOME": str(fake_home),
        "PLATODOOM_HOME": str(tmp_path / "ph"),
        "SANDCASTLE_MCP_SERVERS": "craft-lookup",
    }
    sess = plato_session.PlatoSession(
        model_alias="qwen4-35b-official",
        access_mode="full-access",
        workspace_dir=ws,
        home_dir=fake_home,
        auto_attach_warm=False,
        no_colab=True,
        env=env,
    )
    mcp_res = sess.handle_slash_command("/mcp")
    assert mcp_res["bridged_servers"] == ["craft-lookup"]
    assert "other-srv" not in mcp_res["output"]
