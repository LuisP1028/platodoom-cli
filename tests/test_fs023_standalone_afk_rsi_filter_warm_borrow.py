"""Comprehensive live-runtime acceptance tests for Functional Specification 023.

Verifies ALL 5 FS-023 Section 8 acceptance criteria against real isolated sandboxes,
real child process groups, and a real threaded loopback OpenAI-compatible `/v1` server
(always torn down in `finally` with zero lingering background processes and zero mutations
to host logs, `~/.rsi/`, `~/.platodoom/sessions/`, `~/.platodoom/skills/`, or `myCastle`).
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
from unittest import mock
import urllib.error
import urllib.request

import pytest

from curation import colab_server
from platodoom import cli as root_cli
from platodoom.rsi import (
    afk,
    agy_runner,
    budget,
    cli as rsi_cli,
    config as rsi_config,
    extract,
    filter as rsi_filter,
    fs_utils,
    improve,
    omp_runner,
    preflight,
    score,
    secret_guard,
    state,
)
from platodoom.security import SecretRedactionError, assert_no_unredacted_secrets
from platodoom.session import PlatodoomSession
from scripts import overnight_pipeline_watchdog as watchdog
from scripts import qwen_worktree_agent as worktree_agent


# ---------------------------------------------------------------------------
# Real threaded loopback OpenAI-compatible `/v1` HTTP server
# ---------------------------------------------------------------------------


def _build_combined_verdict_json(
    scorer_names: Sequence[str],
    *,
    fail_scorers: Sequence[str] = (),
) -> str:
    fail_set = set(fail_scorers)
    out: Dict[str, Any] = {}
    for name in scorer_names:
        spec = rsi_config.SCORER_BY_NAME[name]
        if name in fail_set:
            fail_label = next(lbl for lbl, sc in spec.labels.items() if sc is not None and sc < 0.7)
            out[name] = {
                "summary": f"Detected failure for {name}.",
                "evidence": [
                    {
                        "description": f"Concrete evidence for {name}",
                        "turn_range": "1-2",
                        "command": "pytest -q",
                        "diff_ref": "L1-L5",
                    }
                ],
                "implicated_files": ["skills/local-guide/SKILL.md"] if spec.require_implicated_files_on_fail else [],
                "label": fail_label,
            }
        else:
            pass_label = next(lbl for lbl, sc in spec.labels.items() if sc == 1.0)
            out[name] = {
                "summary": f"Passed {name}.",
                "evidence": [],
                "implicated_files": [],
                "label": pass_label,
            }
    return json.dumps(out)


class _LoopbackOpenAIServer:
    """Real multi-threaded HTTP loopback OpenAI `/v1` server recording live concurrency & payloads."""

    def __init__(
        self,
        *,
        served_models: Sequence[str] = ("Qwen/Qwen3.8-27B-FP8",),
        required_bearer: Optional[str] = None,
        max_model_len: int = 32768,
        latency_sec: float = 0.0,
        drop_after_n: Optional[int] = None,
        drop_status_code: int = 429,
        fail_scorers_on_first: Sequence[str] = (),
    ) -> None:
        self.served_models = list(served_models)
        self.required_bearer = required_bearer
        self.max_model_len = int(max_model_len)
        self.latency_sec = float(latency_sec)
        self.drop_after_n = drop_after_n
        self.drop_status_code = int(drop_status_code)
        self.fail_scorers_on_first = list(fail_scorers_on_first)

        self._lock = threading.Lock()
        self.in_flight = 0
        self.peak_concurrent = 0
        self.models_requests = 0
        self.chat_requests = 0
        self.completed_chats = 0
        self.auth_headers_seen: List[str] = []
        self.request_bodies: List[str] = []

        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _check_auth(self) -> bool:
                auth = self.headers.get("Authorization") or ""
                with parent._lock:
                    parent.auth_headers_seen.append(auth)
                if parent.required_bearer:
                    if auth != f"Bearer {parent.required_bearer}":
                        body = json.dumps({"error": {"message": "Unauthorized"}}).encode("utf-8")
                        self.send_response(401)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return False
                return True

            def do_GET(self) -> None:
                if self.path.rstrip("/") in ("/v1/models", "/models"):
                    if not self._check_auth():
                        return
                    with parent._lock:
                        parent.models_requests += 1
                    payload = {
                        "object": "list",
                        "data": [
                            {
                                "id": mid,
                                "object": "model",
                                "max_model_len": parent.max_model_len,
                            }
                            for mid in parent.served_models
                        ],
                    }
                    raw = json.dumps(payload).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                if self.path.rstrip("/") == "/health":
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"ok")
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                if self.path.rstrip("/") not in ("/v1/chat/completions", "/chat/completions"):
                    self.send_response(404)
                    self.end_headers()
                    return
                if not self._check_auth():
                    return
                length = int(self.headers.get("Content-Length") or "0")
                raw_body = self.rfile.read(length).decode("utf-8", errors="replace")

                with parent._lock:
                    parent.chat_requests += 1
                    req_idx = parent.chat_requests
                    parent.request_bodies.append(raw_body)
                    parent.in_flight += 1
                    if parent.in_flight > parent.peak_concurrent:
                        parent.peak_concurrent = parent.in_flight

                try:
                    if parent.drop_after_n is not None and req_idx > parent.drop_after_n:
                        err = json.dumps({"error": {"message": "429 Too Many Requests / upstream drop"}}).encode("utf-8")
                        self.send_response(parent.drop_status_code)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(err)))
                        self.end_headers()
                        self.wfile.write(err)
                        return

                    if parent.latency_sec > 0:
                        time.sleep(parent.latency_sec)

                    try:
                        req_json = json.loads(raw_body)
                    except json.JSONDecodeError:
                        req_json = {}
                    msgs = req_json.get("messages") or []
                    user_text = "\n".join(str(m.get("content") or "") for m in msgs if isinstance(m, dict))

                    # Determine which scorers are asked for in the combined prompt
                    requested_scorers = [
                        s.name for s in rsi_config.SCORERS if f"`{s.name}`" in user_text
                    ]
                    if requested_scorers:
                        fails = parent.fail_scorers_on_first if req_idx == 1 else ()
                        reply_text = _build_combined_verdict_json(requested_scorers, fail_scorers=fails)
                    else:
                        reply_text = "Proposed targeted local skill improvement based on filtered traces."

                    resp_obj = {
                        "id": f"chatcmpl-loopback-{req_idx}",
                        "object": "chat.completion",
                        "model": parent.served_models[0],
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": reply_text},
                                "finish_reason": "stop",
                            }
                        ],
                    }
                    raw_resp = json.dumps(resp_obj).encode("utf-8")
                    with parent._lock:
                        parent.completed_chats += 1
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw_resp)))
                    self.end_headers()
                    self.wfile.write(raw_resp)
                finally:
                    with parent._lock:
                        parent.in_flight -= 1

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/v1"

    def start(self) -> "_LoopbackOpenAIServer":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=3.0)

    def __enter__(self) -> "_LoopbackOpenAIServer":
        return self.start()

    def __exit__(self, *_exc: Any) -> None:
        self.stop()


def _write_warm_endpoint_record(
    plato_root: Path,
    *,
    session_slug: str,
    endpoint_url: str,
    model_alias: str,
    served_model_id: str,
    bearer_token: Optional[str] = None,
    gpu_tier: str = "H100",
    max_model_len: int = 32768,
) -> Path:
    ep_path = plato_root / "sessions" / session_slug / "endpoint.json"
    ep_path.parent.mkdir(parents=True, exist_ok=True)
    record: Dict[str, Any] = {
        "session_slug": session_slug,
        "owner_session_slug": session_slug,
        "endpoint_url": endpoint_url,
        "public_url": endpoint_url,
        "model_alias": model_alias,
        "served_model_id": served_model_id,
        "hf_repo_id": served_model_id,
        "gpu_tier": gpu_tier,
        "max_model_len": max_model_len,
        "status": "ready",
        "updated_at": "2026-12-22T12:00:00Z",
    }
    if bearer_token:
        record["bearer_token"] = bearer_token
    ep_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return ep_path


def _write_platodoom_chat_session(
    sessions_root: Path,
    slug: str,
    *,
    user_text: str = "Fix the broken parser in app.py",
    thinking_text: str = "Inspecting app.py to locate the parser bug before editing.",
    reply_text: str = "Fixed the parser edge case.\nAll checks pass.",
    with_tool_call: bool = True,
    mtime_offset_sec: float = -1800.0,
    extra_records: Sequence[Dict[str, Any]] = (),
    workspace_path: Optional[Path] = None,
) -> Path:
    sdir = sessions_root / slug
    omp_dir = sdir / "omp"
    omp_dir.mkdir(parents=True, exist_ok=True)

    header = {
        "type": "session",
        "id": slug,
        "cwd": str(workspace_path or sessions_root.parent.parent),
        "timestamp": "2026-12-22T10:00:00.000Z",
    }
    lines: List[str] = [json.dumps(header)]
    lines.append(
        json.dumps(
            {
                "type": "message",
                "timestamp": "2026-12-22T10:00:01.000Z",
                "message": {"role": "user", "content": [{"type": "text", "text": user_text}]},
            }
        )
    )
    assistant_content: List[Dict[str, Any]] = [
        {"type": "thinking", "thinking": thinking_text},
    ]
    if with_tool_call:
        assistant_content.append(
            {
                "type": "toolCall",
                "id": "call_read_1",
                "name": "read",
                "arguments": {"path": "app.py"},
            }
        )
    else:
        assistant_content.append({"type": "text", "text": reply_text})

    lines.append(
        json.dumps(
            {
                "type": "message",
                "timestamp": "2026-12-22T10:00:05.000Z",
                "message": {"role": "assistant", "content": assistant_content},
            }
        )
    )
    if with_tool_call:
        lines.append(
            json.dumps(
                {
                    "type": "message",
                    "timestamp": "2026-12-22T10:00:06.000Z",
                    "message": {
                        "role": "toolResult",
                        "toolCallId": "call_read_1",
                        "toolName": "read",
                        "content": [{"type": "text", "text": "def parse(x): return int(x)\n"}],
                        "isError": False,
                    },
                }
            )
        )
        lines.append(
            json.dumps(
                {
                    "type": "message",
                    "timestamp": "2026-12-22T10:00:10.000Z",
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "text", "text": reply_text}],
                    },
                }
            )
        )

    for rec in extra_records:
        lines.append(json.dumps(rec))

    jsonl_path = omp_dir / f"{slug}.jsonl"
    jsonl_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    target_ts = time.time() + mtime_offset_sec
    os.utime(jsonl_path, (target_ts, target_ts))
    os.utime(sdir, (target_ts, target_ts))
    return jsonl_path


def _http_backed_omp_turn(
    *,
    endpoint: omp_runner.EndpointContext,
    prompt: str,
    cwd: Path,
    add_dirs: Sequence[Path],
    session_dir: Path,
    tools: str,
    **kwargs: Any,
) -> omp_runner.OmpTurnResult:
    """Real HTTP OpenAI `/v1/chat/completions` client exercising concurrent loopback serving."""
    url = endpoint.endpoint_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": endpoint.served_model_id or endpoint.model_id,
        "messages": [{"role": "user", "content": prompt}],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {endpoint.api_key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = str(body["choices"][0]["message"]["content"])
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id=f"omp-live-{session_dir.name}",
            response=text,
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[],
            steps=1,
            is_endpoint_drop=False,
            is_rate_limited=False,
        )
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            return omp_runner.OmpTurnResult(
                ok=False,
                session_id=f"omp-live-{session_dir.name}",
                response="",
                reasoning=None,
                error=f"HTTP 429 Too Many Requests ({exc.reason})",
                tool_events=[],
                files_modified=[],
                steps=0,
                is_endpoint_drop=True,
                is_rate_limited=True,
            )
        raise omp_runner.EndpointUnreachableError(f"HTTP {exc.code}: {exc.reason}") from exc
    except Exception as exc:
        raise omp_runner.EndpointUnreachableError(f"Connection drop: {exc}") from exc


# ---------------------------------------------------------------------------
# AC-1: Idle-Timeout Removal, Process-Group Teardown & Warm-GPU Borrow
# ---------------------------------------------------------------------------


def test_ac1_idle_timeout_removal_pgid_kill_and_warm_gpu_borrow(tmp_path: Path) -> None:
    # 1. Idle timeout disablement invariants (`0`/`0s`/`none` -> None, never instant t=0s kill)
    assert fs_utils.parse_duration_sec("0", allow_zero=True) is None
    assert fs_utils.parse_duration_sec("0s", allow_zero=True) is None
    assert fs_utils.parse_duration_sec("none", allow_zero=True) is None
    assert fs_utils.parse_duration_sec("off", allow_zero=True) is None
    assert watchdog.DEFAULT_STALL_TIMEOUT_SECONDS == 0

    # Watchdog must NOT falsely mark a quiet/old process as stalled when stall_timeout_seconds == 0
    wd_repo = tmp_path / "wd_repo"
    wd_logs = wd_repo / ".sandcastle" / "logs"
    wd_logs.mkdir(parents=True, exist_ok=True)
    old_log = wd_logs / "run-quiet-1-agent.log"
    old_log.write_text("silent startup wait\n", encoding="utf-8")
    stale_ts = time.time() - 99999.0
    os.utime(old_log, (stale_ts, stale_ts))
    with (
        mock.patch.object(
            watchdog,
            "is_pipeline_process_running",
            return_value={"pipeline_alive": True, "matched_pids": [os.getpid()], "tmux_alive": False},
        ),
        mock.patch.object(
            watchdog,
            "inspect_run_progress",
            return_value={
                "already_merged": False,
                "current_stage": "stage-3",
                "settled_workers": [],
                "pending_workers": ["architecture-implementer"],
            },
        ),
    ):
        hc = watchdog.run_health_check_and_heal(
            wd_repo,
            run_id="run-quiet-1",
            stall_timeout_seconds=0,
            enable_ai_healer=False,
        )
    assert hc["ok"] is True
    assert hc["action"] == "HEALTHY"

    # Worktree agent & colab server boot timers eliminated completely (FS-029: zero stall or wall-clock boot deadlines)
    with mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("PLATODOOM_HTTP_TIMEOUT_SEC", None)
        assert worktree_agent._resolve_worktree_http_timeout() is None
    import inspect
    vllm_src = inspect.getsource(colab_server._default_spawn_vllm_process_slot)
    llama_src = inspect.getsource(colab_server._default_spawn_llama_server_process_slot)
    wait_src = inspect.getsource(colab_server._wait_for_vllm_slot_health)
    for forbidden_tok in ("stall_timeout_sec", "PLATODOOM_BOOT_STALL_TIMEOUT_SEC", "health_timeout_sec", "eff_health_timeout"):
        assert forbidden_tok not in vllm_src
        assert forbidden_tok not in llama_src
        assert forbidden_tok not in wait_src
    assert "timeout_sec" not in inspect.signature(colab_server._wait_for_vllm_slot_health).parameters
    assert "stall_timeout_sec" not in inspect.signature(colab_server._wait_for_vllm_slot_health).parameters

    # 2. POSIX process-group teardown kills child AND grandchild cleanly (0 zombies)
    pid_file = tmp_path / "grandchild.pid"
    child_code = (
        "import subprocess, sys, time, pathlib\n"
        "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(gc.pid), encoding='utf-8')\n"
        "time.sleep(60)\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", child_code],
        start_new_session=(os.name == "posix"),
    )
    try:
        deadline = time.monotonic() + 5.0
        while not pid_file.is_file() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.is_file(), "Child failed to spawn grandchild in time"
        gc_pid = int(pid_file.read_text(encoding="utf-8").strip())
        # Silent wait (simulating quiet startup) — must still be alive
        time.sleep(0.2)
        assert proc.poll() is None

        agy_runner._terminate_process_gracefully(proc)
        assert proc.poll() is not None

        # Verify grandchild is also completely terminated (0 surviving processes)
        time.sleep(0.15)
        with pytest.raises(ProcessLookupError):
            os.kill(gc_pid, 0)
    finally:
        if proc.poll() is None:
            agy_runner._terminate_process_gracefully(proc)

    # 3. `--warm-only` / `--no-colab` warm-GPU borrow with managed bearer auth across `<ws>/.platodoom` + `~/.platodoom`
    cli_parser = root_cli.build_arg_parser()
    ns_warm = cli_parser.parse_args(["--warm-only", "-p", "ping"])
    assert ns_warm.no_colab is True

    fake_home = tmp_path / "home"
    user_plato = fake_home / ".platodoom"
    ws_dir = tmp_path / "workspace"
    ws_plato = ws_dir / ".platodoom"
    ws_plato.mkdir(parents=True, exist_ok=True)

    bearer = "sk-plato-warm-ac1-token-999"
    with _LoopbackOpenAIServer(
        served_models=["Qwen/Qwen3.8-27B-FP8"],
        required_bearer=bearer,
    ) as srv:
        _write_warm_endpoint_record(
            user_plato,
            session_slug="interactive-warm-owner",
            endpoint_url=srv.base_url,
            model_alias="qwen3.8-27b",
            served_model_id="Qwen/Qwen3.8-27B-FP8",
            bearer_token=bearer,
            gpu_tier="H100",
        )
        env = {
            **os.environ,
            "HOME": str(fake_home),
            "PLATODOOM_USER_HOME": str(user_plato),
            "PLATODOOM_HOME": str(ws_plato),
            "PLATODOOM_HOME_IS_WORKSPACE": "1",
        }

        t0 = time.perf_counter()
        sess = PlatodoomSession(
            model_alias="active",
            workspace_dir=ws_dir,
            no_colab=True,
            env=env,
        )
        # Must borrow warm GPU from ~/.platodoom in <= 2.0 s using managed bearer token (0 boots, 0 switches)
        with (
            mock.patch("scripts.provision_colab_serving.sync_serve_notebook_to_google_drive") as mock_nb,
            mock.patch("scripts.provision_colab_serving.run_headless_colab_session") as mock_headless,
        ):
            res = sess.ensure_endpoint(auto_provision=False)
            elapsed = time.perf_counter() - t0
            assert elapsed <= 2.0, f"Warm borrow exceeded 2.0s budget: {elapsed:.3f}s"
            assert res["endpoint_url"] == srv.base_url
            assert sess.bearer_token == bearer
            assert mock_nb.call_count == 0
            assert mock_headless.call_count == 0
            assert any(h == f"Bearer {bearer}" for h in srv.auth_headers_seen)

        # Borrower release MUST NOT tear down the owner's live warm server
        sess.release_lease()
        with urllib.request.urlopen(
            urllib.request.Request(
                srv.base_url + "/models",
                headers={"Authorization": f"Bearer {bearer}"},
            ),
            timeout=2.0,
        ) as resp:
            assert resp.status == 200

    # 4. Offline warm-only fails fast cleanly with 0 notebook boots
    offline_sess = PlatodoomSession(
        model_alias="active",
        workspace_dir=ws_dir,
        no_colab=True,
        env=env,
    )
    with (
        mock.patch("scripts.provision_colab_serving.sync_serve_notebook_to_google_drive") as mock_nb,
        mock.patch("scripts.provision_colab_serving.run_headless_colab_session") as mock_headless,
    ):
        with pytest.raises(RuntimeError, match="No healthy Colab GPU endpoint is active"):
            offline_sess.ensure_endpoint(auto_provision=False)
        assert mock_nb.call_count == 0
        assert mock_headless.call_count == 0


# ---------------------------------------------------------------------------
# AC-2: Standalone Discovery (200+ dirs, <= 1.0s), `~/.platodoom/rsi/` Isolation & Empty No-Op
# ---------------------------------------------------------------------------


def test_ac2_standalone_discovery_200_dirs_isolation_and_empty_noop(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    user_plato = fake_home / ".platodoom"
    ws_dir = tmp_path / "project_ws"
    ws_plato = ws_dir / ".platodoom"
    ws_sessions = ws_plato / "sessions"
    user_sessions = user_plato / "sessions"
    ws_sessions.mkdir(parents=True, exist_ok=True)
    user_sessions.mkdir(parents=True, exist_ok=True)

    env = {
        "HOME": str(fake_home),
        "PLATODOOM_USER_HOME": str(user_plato),
        "PLATODOOM_HOME": str(ws_plato),
        "PLATODOOM_HOME_IS_WORKSPACE": "1",
    }
    paths = rsi_config.resolve_rsi_paths(env=env)
    assert paths.rsi_home == (user_plato / "rsi").resolve()
    assert not (fake_home / ".rsi").exists()

    # Populate 210 mixed dirs:
    # - 2 genuine completed platodoom chats (including 1 pure 0-tool Q&A chat!)
    _write_platodoom_chat_session(
        ws_sessions,
        "20261222-genuine-with-tools",
        user_text="Refactor helper module",
        with_tool_call=True,
        mtime_offset_sec=-3600.0,
        workspace_path=ws_dir,
    )
    _write_platodoom_chat_session(
        user_sessions,
        "20261222-genuine-zero-tool",
        user_text="Explain Python GIL in 3 bullets",
        reply_text="1. Mutex\n2. One thread executes bytecode\n3. I/O releases it",
        with_tool_call=False,
        mtime_offset_sec=-3600.0,
        workspace_path=ws_dir,
    )

    # - Duplicate symlink pointing to exact same inode (simulates macOS case-variant Desktop vs desktop)
    os.symlink(
        ws_sessions / "20261222-genuine-with-tools",
        user_sessions / "20261222-genuine-with-tools-alias",
    )

    # - Active leased session (live current PID)
    _write_platodoom_chat_session(
        ws_sessions,
        "20261222-active-leased",
        mtime_offset_sec=-3600.0,
        workspace_path=ws_dir,
    )
    leases_dir = ws_plato / "leases"
    leases_dir.mkdir(parents=True, exist_ok=True)
    (leases_dir / "active.json").write_text(
        json.dumps(
            {
                "status": "active",
                "leases": {
                    "20261222-active-leased": {
                        "consumer_pid": os.getpid(),
                        "session_slug": "20261222-active-leased",
                        "role": "owner",
                        "heartbeat_epoch": time.time(),
                        "ttl_sec": 300.0,
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    # - Recent (< 5 min) interactive session
    _write_platodoom_chat_session(
        ws_sessions,
        "20261222-recent-chat",
        mtime_offset_sec=-10.0,
        workspace_path=ws_dir,
    )

    # - RSI self-run (must be excluded)
    _write_platodoom_chat_session(
        ws_sessions,
        "20261222-rsi-self-run",
        user_text=f"{rsi_config.RSI_INTERNAL_PROMPT_MARKER}\nScore this trace",
        mtime_offset_sec=-3600.0,
        workspace_path=ws_dir,
    )

    # - 0-turn stub (no user messages)
    stub_dir = ws_sessions / "20261222-zero-turn-stub" / "omp"
    stub_dir.mkdir(parents=True, exist_ok=True)
    stub_file = stub_dir / "empty.jsonl"
    stub_file.write_text(json.dumps({"type": "session", "id": "stub"}) + "\n", encoding="utf-8")
    os.utime(stub_file, (time.time() - 3600.0, time.time() - 3600.0))

    # - 205 synthetic/non-chat dirs (fs015-*, test-*, swarm-project-*, films_colab, diag-*)
    prefixes = ("fs015", "test", "swarm-project", "films_colab", "diag", "benchmark")
    for i in range(205):
        slug = f"{prefixes[i % len(prefixes)]}-{i:03d}"
        _write_platodoom_chat_session(
            ws_sessions,
            slug,
            mtime_offset_sec=-3600.0,
            workspace_path=ws_dir,
        )

    t0 = time.perf_counter()
    disc = extract.discover_platodoom_sessions(
        scan_roots=(ws_dir,),
        include_recent=False,
        paths=paths,
        env=env,
    )
    elapsed_sec = time.perf_counter() - t0
    assert elapsed_sec <= 1.0, f"Discovery across 210+ dirs took {elapsed_sec:.3f}s (> 1.0s)"

    admitted_ids = [s["session_id"] for s in disc["sessions"]]
    assert sorted(admitted_ids) == ["20261222-genuine-with-tools", "20261222-genuine-zero-tool"]
    assert len(admitted_ids) == len(set(admitted_ids))  # 0 inode duplicates

    # Empty discovery AFK no-op (< 1.0s, 0 Colab boots, 0 LLM calls, 0 writes to ~/.rsi/)
    empty_home = tmp_path / "empty_home"
    empty_plato = empty_home / ".platodoom"
    empty_env = {"HOME": str(empty_home), "PLATODOOM_USER_HOME": str(empty_plato)}
    empty_paths = rsi_config.resolve_rsi_paths(env=empty_env)
    opts = rsi_cli.parse_rsi_args(["afk", "--once", "--warm-only"])
    cfg = afk.AfkLoopConfig(once=True, warm_only=True, sources="platodoom", scan_roots=(empty_home,))
    t_noop = time.perf_counter()
    noop_res = afk.run_afk_cycle(opts, cfg, paths=empty_paths, env=empty_env)
    assert (time.perf_counter() - t_noop) < 1.0
    assert noop_res["action"] == "idle_noop"
    assert noop_res["colab_boots"] == 0
    assert noop_res["llm_calls"] == 0
    assert not (empty_home / ".rsi").exists()


# ---------------------------------------------------------------------------
# AC-3: FS-011 Zero-LLM Filter Parity, 100% Verbatim CoT, Pipe Errors, Blackboard & 4-Tier Budget
# ---------------------------------------------------------------------------


def _generate_large_omp_jsonl(path: Path, *, target_bytes: int, cot_verbatim: str) -> None:
    """Generates a realistic multi-MB omp/*.jsonl fixture exercising every FS-011 rule."""
    records: List[Dict[str, Any]] = [
        {"type": "session", "id": path.stem, "cwd": str(path.parent), "timestamp": "2026-12-22T09:00:00Z"},
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:01Z",
            "message": {"role": "user", "content": [{"type": "text", "text": "Audit logs and fix jq pipeline bug."}]},
        },
        # Verbatim multi-paragraph CoT + passive tools with JSON-quoted error strings (MUST yield 0 FP errors!)
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:02Z",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": cot_verbatim},
                    {"type": "toolCall", "id": "c_read", "name": "read_file", "arguments": {"path": "docs/errors.md"}},
                    {
                        "type": "toolCall",
                        "id": "c_rg",
                        "name": "bash",
                        "arguments": {"command": 'rg "Traceback|Error|FAILED" src/ --json'},
                    },
                    {
                        "type": "toolCall",
                        "id": "c_gitlog",
                        "name": "bash",
                        "arguments": {"command": 'git log -n 5 --grep="fix crash Traceback"'},
                    },
                ],
            },
        },
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:03Z",
            "message": {
                "role": "toolResult",
                "toolCallId": "c_read",
                "toolName": "read_file",
                "content": [{"type": "text", "text": "Traceback (most recent call last):\nValueError: doc example\n"}],
                "isError": False,
            },
        },
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:04Z",
            "message": {
                "role": "toolResult",
                "toolCallId": "c_rg",
                "toolName": "bash",
                "content": [{"type": "text", "text": "src/err.py:10: raise RuntimeError('Traceback sample')\n"}],
                "isError": False,
            },
        },
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:05Z",
            "message": {
                "role": "toolResult",
                "toolCallId": "c_gitlog",
                "toolName": "bash",
                "content": [{"type": "text", "text": "abc1234 fix crash Traceback in parser\n"}],
                "isError": False,
            },
        },
        # Real pipe-masked error: `cat ... | jq ... | tail` (exit 0 masked by tail, MUST be detected!)
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:06Z",
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "type": "toolCall",
                        "id": "c_jq_pipe",
                        "name": "bash",
                        "arguments": {"command": "cat /tmp/out.json | jq '.items[]' | tail -n 5"},
                    }
                ],
            },
        },
        {
            "type": "message",
            "timestamp": "2026-12-22T09:00:07Z",
            "message": {
                "role": "toolResult",
                "toolCallId": "c_jq_pipe",
                "toolName": "bash",
                "content": [
                    {
                        "type": "text",
                        "text": "jq: error (at /tmp/out.json:1): Cannot iterate over null (null)\n",
                    }
                ],
                "isError": False,
            },
        },
    ]

    # 4 consecutive failing retries of the exact same command -> MUST collapse into 1 retry-loop line with raw line range!
    for r_idx in range(1, 5):
        cid = f"c_retry_{r_idx}"
        records.append(
            {
                "type": "message",
                "timestamp": f"2026-12-22T09:01:0{r_idx}Z",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "toolCall", "id": cid, "name": "bash", "arguments": {"command": "pytest -q tests/test_app.py"}}
                    ],
                },
            }
        )
        records.append(
            {
                "type": "message",
                "timestamp": f"2026-12-22T09:01:1{r_idx}Z",
                "message": {
                    "role": "toolResult",
                    "toolCallId": cid,
                    "toolName": "bash",
                    "content": [{"type": "text", "text": "FAILED tests/test_app.py::test_parse - AssertionError\n"}],
                    "isError": True,
                },
            }
        )

    # Pad bulk realistic read_file payloads up to target_bytes (tests >= 80-90% reduction + <= 250ms/600ms speed)
    chunk_text = ("def helper_fn(x):\n    return x + 1\n" * 600)  # ~21 KB per read
    blob_idx = 0
    approx_bytes = sum(len(json.dumps(r)) + 1 for r in records)
    while approx_bytes < target_bytes:
        blob_idx += 1
        cid = f"c_bulk_{blob_idx}"
        rec_call = {
            "type": "message",
            "timestamp": "2026-12-22T09:02:00Z",
            "message": {
                "role": "assistant",
                "content": [{"type": "toolCall", "id": cid, "name": "read", "arguments": {"path": f"src/mod_{blob_idx}.py"}}],
            },
        }
        rec_res = {
            "type": "message",
            "timestamp": "2026-12-22T09:02:01Z",
            "message": {
                "role": "toolResult",
                "toolCallId": cid,
                "toolName": "read",
                "content": [{"type": "text", "text": chunk_text}],
                "isError": False,
            },
        }
        records.append(rec_call)
        records.append(rec_res)
        approx_bytes += len(json.dumps(rec_call)) + len(json.dumps(rec_res)) + 2

    # Final exact multi-line reply + corrupt truncated trailing line
    records.append(
        {
            "type": "message",
            "timestamp": "2026-12-22T09:05:00Z",
            "message": {
                "role": "assistant",
                "content": [{"type": "text", "text": "Resolved jq pipeline error.\nVerified all tests."}],
            },
        }
    )

    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")
        fh.write('{"type":"message","message":{"role":"assistant","content":[{"type":"text","text":"truncated')


def test_ac3_fs011_filter_parity_cot_pipe_errors_blackboard_and_budget(tmp_path: Path) -> None:
    # 1. Pure-stdlib zero-network-import verification in fresh Python subprocess
    imp_check = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; import platodoom.rsi.filter as f; "
                "bad = [m for m in ('urllib.request', 'http.client', 'requests', 'httpx', 'openai') if m in sys.modules]; "
                "assert not bad, f'Forbidden network modules imported: {bad}'"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert imp_check.returncode == 0, imp_check.stderr

    # 2. 3.2 MB log (<= 250 ms) & 6.8 MB log (<= 600 ms) + read-only SHA-256 + verbatim CoT + pipe errors + retry collapse
    import hashlib

    cot_verbatim = (
        "Step 1: Verify passive grep/read outputs do not emit false-positive errors.\n\n"
        "Step 2: Catch real pipe-masked jq errors even when `| tail` returns exit 0.\n"
        "Step 3: Keep EVERY SINGLE CHARACTER of this reasoning block 100% verbatim!"
    )
    log_3mb = tmp_path / "sess_3mb.jsonl"
    _generate_large_omp_jsonl(log_3mb, target_bytes=3_200_000, cot_verbatim=cot_verbatim)
    sha_before = hashlib.sha256(log_3mb.read_bytes()).hexdigest()

    out_3mb = tmp_path / "filtered_3mb.md"
    t0 = time.perf_counter()
    res_3mb = rsi_filter.filter_and_persist_session(
        {"session_id": "sess_3mb", "primary_path": str(log_3mb)},
        filtered_out_path=out_3mb,
    )
    ms_3mb = (time.perf_counter() - t0) * 1000.0
    assert hashlib.sha256(log_3mb.read_bytes()).hexdigest() == sha_before  # 100% read-only
    assert ms_3mb <= 250.0, f"3.2MB filter took {ms_3mb:.1f}ms (> 250ms budget)"
    assert res_3mb["compression_stats"]["reduction_pct"] >= 80.0, f"Reduction too low: {res_3mb['compression_stats']['reduction_pct']}%"
    assert stat.S_IMODE(out_3mb.stat().st_mode) == 0o600

    md = out_3mb.read_text(encoding="utf-8")
    # 100% verbatim CoT preservation
    assert cot_verbatim in md
    # Exact reply length/lines annotation ("Resolved jq pipeline error.\nVerified all tests." -> 47 chars, 2 lines)
    assert "(chars=47, lines=2)" in md
    # Corrupt trailing JSONL line flagged cleanly
    assert "TRUNCATED_JSONL_TAIL" in md
    # Real pipe-masked jq error surfaced
    assert "MASKED_ERROR[jq_parse]" in md
    assert "jq: error" in md
    # Retry collapse (>= 3 identical failing runs collapsed into [first, REPEATED (N-2)x (N total), last] with exact raw line range)
    assert "[REPEATED 2x (4 total):" in md
    assert "raw L" in md
    assert res_3mb["compression_stats"]["collapsed_retry_groups"] == 1
    assert res_3mb["compression_stats"]["masked_errors_count"] == 1
    # Zero false-positive error flags on passive read_file / rg / git log
    assert "c_read" not in md or "ERROR" not in md.split("c_read")[1][:80]
    assert "ValueError: doc example" not in md
    assert "Traceback sample" not in md
    assert "fix crash Traceback in parser" not in md

    # 6.8 MB log (<= 600 ms budget)
    log_7mb = tmp_path / "sess_7mb.jsonl"
    _generate_large_omp_jsonl(log_7mb, target_bytes=6_800_000, cot_verbatim=cot_verbatim)
    t7 = time.perf_counter()
    res_7mb = rsi_filter.filter_session_to_ir({"session_id": "sess_7mb", "primary_path": str(log_7mb)})
    ms_7mb = (time.perf_counter() - t7) * 1000.0
    assert ms_7mb <= 600.0, f"6.8MB filter took {ms_7mb:.1f}ms (> 600ms budget)"
    assert res_7mb["transcript_format"] == "platodoom-omp-jsonl"

    # 3. Sandcastle Blackboard distillation (<= 50 ms) + redundant raw `.sandcastle/logs/*.log` suppression
    proj = tmp_path / "bb_project"
    bb_path = proj / ".sandcastle" / "blackboard" / "run-bb-1.jsonl"
    bb_path.parent.mkdir(parents=True, exist_ok=True)
    bb_entries = [
        {"seq": 1, "agent": "architect", "type": "claim", "text": "Owned platodoom/rsi/filter.py"},
        {"seq": 2, "agent": "architect", "type": "finding", "text": "Pipe error detector verified with 0 FP"},
        {"seq": 3, "agent": "architect", "type": "done", "text": "All waves complete"},
    ]
    bb_path.write_text("\n".join(json.dumps(e) for e in bb_entries) + "\n", encoding="utf-8")
    t_bb = time.perf_counter()
    bb_ir = rsi_filter.filter_session_to_ir({"session_id": "run-bb-1", "primary_path": str(bb_path)})
    bb_md = rsi_filter.render_filtered_markdown(bb_ir)["markdown"]
    ms_bb = (time.perf_counter() - t_bb) * 1000.0
    assert ms_bb <= 50.0, f"Blackboard filter took {ms_bb:.1f}ms (> 50ms budget)"
    assert "Pipe error detector verified with 0 FP" in bb_md

    # Verify extract stage attaches linked Blackboard & suppresses redundant raw `.sandcastle/logs/*.log`
    raw_sc_log = proj / ".sandcastle" / "logs" / "run-bb-1-agent-arch.log"
    raw_sc_log.parent.mkdir(parents=True, exist_ok=True)
    raw_sc_log.write_text(
        "--- Run started: 2026-12-22T09:00:00Z ---\nAgent: arch\n"
        + json.dumps({"event": "step_update", "step_update": {"step_index": 1, "step_type": "agent_response", "text_delta": "ok"}})
        + "\n",
        encoding="utf-8",
    )
    os.utime(raw_sc_log, (time.time() - 3600.0, time.time() - 3600.0))
    os.utime(bb_path, (time.time() - 3600.0, time.time() - 3600.0))

    bb_home = tmp_path / "bb_home"
    bb_env = {"HOME": str(bb_home), "PLATODOOM_USER_HOME": str(bb_home / ".platodoom")}
    bb_paths = rsi_config.resolve_rsi_paths(env=bb_env)
    manifest_bb = extract.run_extract_stage(
        run_id="run-bb-extract",
        mode="weekly",
        since="2020-01-01",
        paths=bb_paths,
        sources="sandcastle",
        scan_roots=(proj,),
        env=bb_env,
    )
    bb_sids = [s["session_id"] for s in manifest_bb["sessions"]]
    # Linked blackboard present, redundant raw `.sandcastle/logs/run-bb-1-agent-arch.log` suppressed!
    assert any("run-bb-1" in sid for sid in bb_sids)
    assert not any("agent-arch" in sid for sid in bb_sids)

    # 4. 4-tier CoT-immutable joint budgeting: normal fits inside 32,768 tokens; extreme CoT outlier isolates cleanly!
    bdir = tmp_path / "budgeted"
    ok_budget = budget.prepare_joint_budgeted_payload(
        session={"session_id": "sess_3mb"},
        prompt_text="Score this session carefully.",
        filtered_path=str(out_3mb),
        diff_path=None,
        lane_spec={"provider": "colab", "model_id": "Qwen/Qwen3.8-27B-FP8", "live_context_length": 32768, "is_combined_chat": True},
        budgeted_dir=bdir,
        persist_budgeted_files=True,
    )
    assert ok_budget["fits"] is True
    assert cot_verbatim in Path(ok_budget["effective_filtered_path"]).read_text(encoding="utf-8")

    # Extreme verbatim-CoT outlier (> 45,000 tokens of pure CoT) -> Tier 3 CONTEXT_WINDOW_EXCEEDED, 0 CoT trimmed!
    huge_cot_md = tmp_path / "huge_cot.md"
    huge_cot_body = "REASONING_BLOCK_MUST_NEVER_BE_TRIMMED " * 45000  # ~420K tokens >> 32,768
    huge_cot_raw = (
        "# Filtered Session Trace (FS-011)\n"
        "- session_id: sess_outlier\n\n"
        "## Session Timeline\n"
        "[T1 | L2] USER:\nAnalyze carefully.\n\n"
        f"[T1.S1 | L3] THINKING:\n{huge_cot_body}\n\n"
        "[T1 | L4] ASSISTANT (chars=4, lines=1):\nDone\n"
    )
    huge_cot_md.write_text(huge_cot_raw, encoding="utf-8")
    overflow_budget = budget.prepare_joint_budgeted_payload(
        session={"session_id": "sess_outlier"},
        prompt_text="Score this session carefully.",
        filtered_path=str(huge_cot_md),
        diff_path=None,
        lane_spec={"provider": "colab", "model_id": "Qwen/Qwen3.8-27B-FP8", "live_context_length": 32768, "is_combined_chat": True},
        budgeted_dir=bdir,
        persist_budgeted_files=True,
    )
    assert overflow_budget["fits"] is False
    assert overflow_budget["error_code"] == "CONTEXT_WINDOW_EXCEEDED"
    assert overflow_budget["tier"] == "overflow"
    diag = overflow_budget["budget_diagnostic"]
    assert diag["cot_tokens"] > diag["target_context_window"]
    assert diag["estimated_total_tokens"] > diag["target_context_window"]
    assert huge_cot_md.read_text(encoding="utf-8") == huge_cot_raw  # 0 CoT trimmed!

    # Verify per-session overflow isolation in run_score_stage (outlier ERROR, sibling PASS & watermarked!)
    iso_home = tmp_path / "iso_home"
    iso_env = {"HOME": str(iso_home), "PLATODOOM_USER_HOME": str(iso_home / ".platodoom")}
    iso_paths = rsi_config.resolve_rsi_paths(env=iso_env)
    iso_run = "20261222T150000-001-iso"
    iso_manifest = {
        "run_id": iso_run,
        "mode": "weekly",
        "no_watermark": False,
        "created_at": "2026-12-22T15:00:00Z",
        "sessions": [
            {
                "session_id": "sess-outlier",
                "source": "platodoom-interactive",
                "step_count": 2,
                "filtered_path": str(huge_cot_md),
                "transcript_path": str(huge_cot_md),
                "diff_path": None,
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            },
            {
                "session_id": "sess-sibling-ok",
                "source": "platodoom-interactive",
                "step_count": 2,
                "filtered_path": str(out_3mb),
                "transcript_path": str(log_3mb),
                "diff_path": None,
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            },
        ],
    }

    with _LoopbackOpenAIServer(served_models=["Qwen/Qwen3.8-27B-FP8"], max_model_len=32768) as srv:
        ep = omp_runner.EndpointContext(
            endpoint_url=srv.base_url,
            api_key="EMPTY",
            model_id="qwen3.8-27b",
            served_model_id="Qwen/Qwen3.8-27B-FP8",
            gpu_tier="H100",
            context_window=32768,
            live_model_record=None,
            session=None,
            reused_warm=True,
            lease_acquired=False,
        )

        class _StaticMgr:
            def acquire(self, cancel_event: Optional[threading.Event] = None) -> omp_runner.EndpointContext:
                return ep

            def probe_alive(self, timeout_sec: float = 3.0) -> bool:
                return True

        opts = rsi_cli.RsiCliOptions(subcommand="run", run_id=iso_run, fleet="colab", single_chat=True, concurrency=2)
        with mock.patch.object(score, "run_omp_rsi_turn", side_effect=_http_backed_omp_turn):
            idx = score.run_score_stage(opts, iso_manifest, _StaticMgr(), None, threading.Event(), paths=iso_paths, env=iso_env)  # type: ignore[arg-type]

        # Only 1 HTTP chat request sent (for sibling); outlier got 0 LLM calls!
        assert srv.chat_requests == 1
        by_sid: Dict[str, List[Dict[str, Any]]] = {}
        for e in idx["entries"]:
            by_sid.setdefault(e["session_id"], []).append(e)
        assert any(e.get("error_code") == "CONTEXT_WINDOW_EXCEEDED" for e in by_sid["sess-outlier"])
        assert all(e["status"] in ("PASS", "NOT_APPLICABLE") for e in by_sid["sess-sibling-ok"])

        wm = state.load_watermark(iso_paths)
        assert "sess-sibling-ok" in wm["scored_set"]
        assert "sess-outlier" not in wm["scored_set"]


# ---------------------------------------------------------------------------
# AC-4: Cross-Artifact Secret Scrubbing, 0600 Perms & Fail-Fast Zero-Echo Canary
# ---------------------------------------------------------------------------


def test_ac4_secret_scrubbing_and_fail_fast_canary(tmp_path: Path) -> None:
    s_api = "sk-ant-api03-AAAABBBBCCCCDDDDEEEEFFFF1111222233334444"
    s_bearer = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    s_db = "postgresql://prod_admin:UltraSecretPass987@db.example.internal:5432/appdb"
    s_pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEAnFakeKeyMaterial1234567890\n-----END RSA PRIVATE KEY-----"
    s_prose = "ghp_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
    all_secrets = [s_api, "UltraSecretPass987", "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c", "MIIEowIBAAKCAQEAnFakeKeyMaterial1234567890", s_prose]

    raw_log = tmp_path / "secret_session.jsonl"
    raw_lines = [
        {"type": "session", "id": "sec-1", "cwd": str(tmp_path)},
        {
            "type": "message",
            "message": {
                "role": "user",
                "content": [{"type": "text", "text": f"Here is my key {s_api} and prose token {s_prose}"}],
            },
        },
        {
            "type": "message",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": f"Connecting with {s_db} and {s_bearer}"},
                    {"type": "toolCall", "id": "c1", "name": "bash", "arguments": {"command": "python run.py"}},
                ],
            },
        },
        {
            "type": "message",
            "message": {
                "role": "toolResult",
                "toolCallId": "c1",
                "toolName": "bash",
                "content": [{"type": "text", "text": f"Error loading PEM:\n{s_pem}\n"}],
                "isError": True,
            },
        },
        {
            "type": "message",
            "message": {"role": "assistant", "content": [{"type": "text", "text": "Done."}]},
        },
    ]
    raw_log.write_text("\n".join(json.dumps(r) for r in raw_lines) + "\n", encoding="utf-8")
    raw_diff = f"diff --git a/cfg.py b/cfg.py\n+API_KEY = '{s_api}'\n+TOKEN = '{s_prose}'\n"

    out_md = tmp_path / "out" / "sec-1.md"
    out_patch = tmp_path / "out" / "sec-1.patch"
    res = rsi_filter.filter_and_persist_session(
        {"session_id": "sec-1", "primary_path": str(raw_log)},
        filtered_out_path=out_md,
        raw_diff_text=raw_diff,
        diff_out_path=out_patch,
    )
    assert res["compression_stats"]["secrets_redacted_chat"] >= 4
    assert res["compression_stats"]["secrets_redacted_diff"] >= 2
    assert stat.S_IMODE(out_md.stat().st_mode) == 0o600
    assert stat.S_IMODE(out_patch.stat().st_mode) == 0o600
    md_text = out_md.read_text(encoding="utf-8")
    patch_text = out_patch.read_text(encoding="utf-8")
    for sec in all_secrets:
        assert sec not in md_text
        assert sec not in patch_text
    assert "[REDACTED" in md_text
    assert "[REDACTED" in patch_text

    # Deliberate post-redaction bypass -> SecretRedactionError, 0 disk writes, 0 secret chars echoed!
    bypass_md = tmp_path / "out" / "must_not_exist.md"
    bypass_patch = tmp_path / "out" / "must_not_exist.patch"
    with pytest.raises(SecretRedactionError) as exc_info:
        rsi_filter.filter_and_persist_session(
            {"session_id": "sec-bypass", "primary_path": str(raw_log)},
            filtered_out_path=bypass_md,
            raw_diff_text=raw_diff,
            diff_out_path=bypass_patch,
            post_redact_hook=lambda pair: {"chat_text": (pair.get("chat_text") or "") + f"\nLEAK={s_api}", "diff_text": pair.get("diff_text")},
        )
    err = exc_info.value
    assert not bypass_md.exists()
    assert not bypass_patch.exists()
    assert s_api not in str(err)
    assert err.artifact_label
    assert err.pattern_label
    assert isinstance(err.offset, int) and err.offset >= 0

    # Tampered filtered file before score dispatch -> SecretRedactionError, 0 HTTP requests, 0 score writes!
    tampered_md = tmp_path / "tampered.md"
    tampered_md.write_text(f"# Filtered\n\nSecret leak: {s_api}\n", encoding="utf-8")
    sec_home = tmp_path / "sec_home"
    sec_env = {"HOME": str(sec_home), "PLATODOOM_USER_HOME": str(sec_home / ".platodoom")}
    sec_paths = rsi_config.resolve_rsi_paths(env=sec_env)
    sec_run = "20261222T151000-001-sec"
    sec_manifest = {
        "run_id": sec_run,
        "mode": "weekly",
        "no_watermark": False,
        "sessions": [
            {
                "session_id": "sess-tampered",
                "source": "platodoom-interactive",
                "step_count": 1,
                "filtered_path": str(tampered_md),
                "transcript_path": str(tampered_md),
                "diff_path": None,
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            }
        ],
    }
    with _LoopbackOpenAIServer(served_models=["Qwen/Qwen3.8-27B-FP8"]) as srv:
        ep = omp_runner.EndpointContext(
            endpoint_url=srv.base_url,
            api_key="EMPTY",
            model_id="qwen3.8-27b",
            served_model_id="Qwen/Qwen3.8-27B-FP8",
            gpu_tier="H100",
            context_window=32768,
            live_model_record=None,
            session=None,
            reused_warm=True,
            lease_acquired=False,
        )

        class _StaticMgr:
            def acquire(self, cancel_event: Optional[threading.Event] = None) -> omp_runner.EndpointContext:
                return ep

            def probe_alive(self, timeout_sec: float = 3.0) -> bool:
                return True

        opts = rsi_cli.RsiCliOptions(subcommand="run", run_id=sec_run, fleet="colab", single_chat=True)
        with mock.patch.object(score, "run_omp_rsi_turn", side_effect=_http_backed_omp_turn):
            with pytest.raises(SecretRedactionError) as score_exc:
                score.run_score_stage(opts, sec_manifest, _StaticMgr(), None, threading.Event(), paths=sec_paths, env=sec_env)  # type: ignore[arg-type]
        assert s_api not in str(score_exc.value)
        assert srv.chat_requests == 0
        assert not (sec_paths.runs_dir / sec_run / "score-index.json").exists()

    # Standalone `platodoom rsi filter` CLI exit code 0 (clean), exit code 2 (secret canary breach), exit code 1 (missing arg)
    cli_out = tmp_path / "cli_filtered.md"
    rc_ok = rsi_cli.run_rsi_cli(["filter", str(raw_log), "--out", str(cli_out)], env=sec_env)
    assert rc_ok == 0
    assert cli_out.is_file()
    assert s_api not in cli_out.read_text(encoding="utf-8")

    with mock.patch.object(
        rsi_filter,
        "filter_and_persist_session",
        side_effect=SecretRedactionError(artifact_label="filtered_chat:test", pattern_label="anthropic_api_key", offset=42),
    ):
        rc_canary = rsi_cli.run_rsi_cli(["filter", str(raw_log), "--out", str(tmp_path / "canary_out.md")], env=sec_env)
    assert rc_canary == 2

    rc_bad = rsi_cli.run_rsi_cli(["filter", str(tmp_path / "nonexistent.jsonl")], env=sec_env)
    assert rc_bad == 1


# ---------------------------------------------------------------------------
# AC-5: End-to-End Standalone AFK RSI, Parallel Serving (`peakConcurrent >= 2`),
#       Mid-Batch Drop Resume Queue, and Model Mismatch Protection
# ---------------------------------------------------------------------------


def test_ac5_end_to_end_afk_parallel_serving_drop_resume_and_model_mismatch(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    user_plato = fake_home / ".platodoom"
    ws_dir = tmp_path / "app_repo"
    ws_plato = ws_dir / ".platodoom"
    ws_sessions = ws_plato / "sessions"
    ws_sessions.mkdir(parents=True, exist_ok=True)
    skills_dir = user_plato / "skills" / "local-guide"
    skills_dir.mkdir(parents=True, exist_ok=True)
    orig_skill = "# Local Guide\nAlways verify before finishing.\n"
    (skills_dir / "SKILL.md").write_text(orig_skill, encoding="utf-8")

    env = {
        **os.environ,
        "HOME": str(fake_home),
        "PLATODOOM_USER_HOME": str(user_plato),
        "PLATODOOM_HOME": str(ws_plato),
        "PLATODOOM_HOME_IS_WORKSPACE": "1",
    }
    paths = rsi_config.resolve_rsi_paths(env=env)

    # Create 4 genuine completed platodoom chats
    for idx in range(1, 5):
        _write_platodoom_chat_session(
            ws_sessions,
            f"20261222-chat-{idx}",
            user_text=f"Task {idx}: implement feature {idx} cleanly",
            thinking_text=f"Careful reasoning for task {idx}.",
            reply_text=f"Completed feature {idx}.",
            with_tool_call=(idx % 2 == 1),
            mtime_offset_sec=-3600.0,
            workspace_path=ws_dir,
        )

    bearer = "sk-plato-afk-ac5-secret-777"
    with _LoopbackOpenAIServer(
        served_models=["Qwen/Qwen3.8-27B-FP8"],
        required_bearer=bearer,
        latency_sec=0.15,
        max_model_len=32768,
        fail_scorers_on_first=("efficiency-scorer",),
    ) as srv:
        _write_warm_endpoint_record(
            user_plato,
            session_slug="warm-interactive-owner",
            endpoint_url=srv.base_url,
            model_alias="qwen3.8-27b",
            served_model_id="Qwen/Qwen3.8-27B-FP8",
            bearer_token=bearer,
            gpu_tier="H100",
            max_model_len=32768,
        )

        opts = rsi_cli.parse_rsi_args(
            ["afk", "--once", "--warm-only", "--concurrency", "3", "--dry-run"]
        )
        cfg = afk.AfkLoopConfig(
            once=True,
            warm_only=True,
            failover="queue",
            improve_threshold=1,
            dry_run=True,
            sources="platodoom",
            scan_roots=(ws_dir,),
        )

        # Simulate a clean local skill edit during Step 3 improve inside the isolated worktree
        def _improve_agent_turn(**kwargs: Any) -> omp_runner.OmpTurnResult:
            wt_root = Path(kwargs["cwd"])
            staged_skill = wt_root / "platodoom-skills" / "local-guide" / "SKILL.md"
            if staged_skill.is_file():
                staged_skill.write_text(
                    staged_skill.read_text(encoding="utf-8") + "\nAvoid redundant retries.\n",
                    encoding="utf-8",
                )
            return _http_backed_omp_turn(**kwargs)

        with (
            mock.patch.object(score, "run_omp_rsi_turn", side_effect=_http_backed_omp_turn),
            mock.patch.object(improve, "run_omp_rsi_turn", side_effect=_improve_agent_turn),
            mock.patch.object(score, "run_agy_stream_json", side_effect=AssertionError("AGY must NOT be called")),
            mock.patch.object(improve, "run_agy_stream_json", side_effect=AssertionError("AGY must NOT be called")),
            mock.patch("platodoom.session.ensure_colab_serving_endpoint", side_effect=AssertionError("0 Colab boots allowed")),
        ):
            cycle_res = afk.run_afk_cycle(opts, cfg, paths=paths, env=env)

        assert cycle_res["action"] == "completed"
        assert cycle_res["eligible"] == 4
        assert cycle_res["scored"] == 4
        assert cycle_res["failed_entries"] == 1
        # Parallel serving proof: peakConcurrent >= 2 across the 4 chats with concurrency=3!
        assert srv.peak_concurrent >= 2, f"Expected peak_concurrent >= 2, got {srv.peak_concurrent}"
        # 4 chats * 1 scorer chat each + 1 self-improvement turn = 5 total chat calls
        assert srv.chat_requests == 5
        # Managed bearer token authenticated every request
        assert all(h == f"Bearer {bearer}" for h in srv.auth_headers_seen)

        # Verify standalone artifacts, 0600 permissions, zero ~/.rsi/ writes, zero live skill mutation
        run_id = cycle_res["run_id"]
        run_dir = paths.runs_dir / run_id
        assert (run_dir / "manifest.json").is_file()
        assert (run_dir / "score-index.json").is_file()
        assert (run_dir / "proposals.json").is_file()
        assert (run_dir / "self-improvement-notes.md").is_file()
        assert stat.S_IMODE((run_dir / "score-index.json").stat().st_mode) == 0o600
        assert stat.S_IMODE((run_dir / "proposals.json").stat().st_mode) == 0o600
        assert (run_dir / "dry-run-prs").is_dir()
        assert any((run_dir / "dry-run-prs").glob("*.patch"))
        assert not (fake_home / ".rsi").exists()
        assert (skills_dir / "SKILL.md").read_text(encoding="utf-8") == orig_skill  # live skills untouched!

        wm = state.load_watermark(paths)
        assert wm["scored_set"] == {f"20261222-chat-{i}" for i in range(1, 5)}

        # --- Explicit Model Mismatch Test (0 switches, 0 AGY calls, names BOTH requested & live models) ---
        mismatch_mgr = omp_runner.ColabEndpointManager(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            workspace_dir=ws_dir,
            env=env,
            auto_provision=False,
            model_explicit=True,
        )
        with pytest.raises(omp_runner.ColabModelMismatchError) as mm_exc:
            mismatch_mgr.acquire()
        mm_msg = str(mm_exc.value)
        assert "qwen4-35b-official" in mm_msg
        assert "Qwen/Qwen3.8-27B-FP8" in mm_msg

    # --- Mid-Batch Drop / HTTP 429 Resume Queue Test ---
    drop_home = tmp_path / "drop_home"
    drop_plato = drop_home / ".platodoom"
    drop_ws = tmp_path / "drop_ws"
    drop_sessions = drop_ws / ".platodoom" / "sessions"
    drop_sessions.mkdir(parents=True, exist_ok=True)
    drop_env = {
        **os.environ,
        "HOME": str(drop_home),
        "PLATODOOM_USER_HOME": str(drop_plato),
        "PLATODOOM_HOME": str(drop_ws / ".platodoom"),
        "PLATODOOM_HOME_IS_WORKSPACE": "1",
    }
    drop_paths = rsi_config.resolve_rsi_paths(env=drop_env)
    for idx in range(1, 4):
        _write_platodoom_chat_session(
            drop_sessions,
            f"20261222-drop-{idx}",
            mtime_offset_sec=-3600.0,
            workspace_path=drop_ws,
        )

    with _LoopbackOpenAIServer(
        served_models=["Qwen/Qwen3.8-27B-FP8"],
        drop_after_n=1,
        drop_status_code=429,
    ) as drop_srv:
        _write_warm_endpoint_record(
            drop_plato,
            session_slug="warm-drop-owner",
            endpoint_url=drop_srv.base_url,
            model_alias="qwen3.8-27b",
            served_model_id="Qwen/Qwen3.8-27B-FP8",
            gpu_tier="H100",
        )
        drop_opts = rsi_cli.parse_rsi_args(
            ["afk", "--once", "--warm-only", "--concurrency", "1", "--failover", "queue", "--dry-run"]
        )
        drop_cfg = afk.AfkLoopConfig(
            once=True,
            warm_only=True,
            failover="queue",
            dry_run=True,
            sources="platodoom",
            scan_roots=(drop_ws,),
        )
        with (
            mock.patch.object(score, "run_omp_rsi_turn", side_effect=_http_backed_omp_turn),
            mock.patch.object(score, "run_agy_stream_json", side_effect=AssertionError("0 AGY calls on default queue failover")),
        ):
            drop_res = afk.run_afk_cycle(drop_opts, drop_cfg, paths=drop_paths, env=drop_env)

        assert drop_res["action"] == "paused"
        assert drop_res["endpoint_paused"] is not None

        # Exactly 1 completed session is IMMEDIATELY watermarked; 2 unfinished sessions parked in resume-queue.json!
        drop_wm = state.load_watermark(drop_paths)
        assert len(drop_wm["scored_set"]) == 1
        rq = state.load_resume_queue(drop_paths)
        queued_sids = {item["session_id"] for item in rq.get("items") or ()}
        assert len(queued_sids) == 2
        assert queued_sids.isdisjoint(drop_wm["scored_set"])
        assert queued_sids | drop_wm["scored_set"] == {
            "20261222-drop-1",
            "20261222-drop-2",
            "20261222-drop-3",
        }
