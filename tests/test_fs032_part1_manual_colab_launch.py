"""
FS-032 Part 1 Verification Suite — Interactive Startup Colab Launch Mode Selection
(Manual vs. Background), Zero-Drive-OAuth Atomic `0o600` Notebook Handoff, Live Connection
Verification with FR-7.1 Daemon-Liveness Exemption, Leases/Warm Borrowing, Truthful Ownership,
Honest Exit/Shutdown, and Non-Interactive / Background Parity.

All tests execute in isolated temporary `PLATODOOM_HOME` workspaces using real loopback
`ThreadingHTTPServer` HTTP servers and real `pty.openpty()` interactive subprocesses,
leaving zero stray processes and never modifying `~/.platodoom/sessions/`.
"""

from __future__ import annotations

import errno
import io
import json
import os
import pty
import select
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation import api_client
from platodoom import bundle as plato_bundle
from platodoom import cli as plato_cli
from platodoom import config as plato_config
from platodoom import leases as plato_leases
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from platodoom import standby as plato_standby
from platodoom import swarm as plato_swarm
from platodoom import terminal_ui
from scripts import provision_colab_serving as pcs


class _FakeColabServerState:
    def __init__(
        self,
        *,
        expected_token: str,
        reject_status: int = 401,
        health_reject_status: Optional[int] = None,
        model_id: str = "qwen4-35b-official",
        engine: str = "llama.cpp",
        gpu_tier: str = "A100",
        vram_total_gib: float = 40.0,
        host_ram_total_gib: float = 83.5,
        memory_placement: str = "hybrid_gpu_cpu_offload",
        active_context_length: int = 131072,
        vision: bool = False,
    ) -> None:
        self.expected_token = expected_token
        self.reject_status = reject_status
        self.health_reject_status = health_reject_status
        self.model_id = model_id
        self.engine = engine
        self.gpu_tier = gpu_tier
        self.vram_total_gib = vram_total_gib
        self.host_ram_total_gib = host_ram_total_gib
        self.memory_placement = memory_placement
        self.active_context_length = active_context_length
        self.vision = vision
        self.shutdown_calls: List[Dict[str, Any]] = []
        self.switch_calls: List[Dict[str, Any]] = []
        self.chat_calls: List[Dict[str, Any]] = []


def _start_fake_colab_server(state: _FakeColabServerState) -> Tuple[ThreadingHTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _check_auth(self, reject_code: Optional[int] = None) -> bool:
            auth = self.headers.get("Authorization", "")
            expected = f"Bearer {state.expected_token}"
            if auth != expected:
                code = int(reject_code or state.reject_status)
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"HTTP {code} auth mismatch"}).encode("utf-8"))
                return False
            return True

        def do_GET(self) -> None:
            if self.path == "/health":
                if state.health_reject_status is not None:
                    code = int(state.health_reject_status)
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": f"HTTP {code} health denied"}).encode("utf-8"))
                    return
                if not self._check_auth():
                    return
                payload = {
                    "status": "ok",
                    "loaded": True,
                    "engine": state.engine,
                    "backend": state.engine,
                    "gpu_tier": state.gpu_tier,
                    "accelerator_name": "NVIDIA A100-SXM4-40GB" if state.gpu_tier == "A100" else f"NVIDIA {state.gpu_tier}",
                    "compute_capability": "8.0" if state.gpu_tier == "A100" else "7.5",
                    "vram_total_gib": state.vram_total_gib,
                    "vram_free_gib": max(1.0, state.vram_total_gib - 22.0),
                    "host_ram_total_gib": state.host_ram_total_gib,
                    "host_ram_available_gib": max(4.0, state.host_ram_total_gib - 25.0),
                    "memory_placement": state.memory_placement,
                    "active_context_length": state.active_context_length,
                    "max_model_len": state.active_context_length,
                    "vision": state.vision,
                    "models": [state.model_id],
                }
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/v1/models":
                if not self._check_auth():
                    return
                payload = {
                    "object": "list",
                    "data": [
                        {
                            "id": state.model_id,
                            "object": "model",
                            "max_model_len": state.active_context_length,
                            "vision": state.vision,
                            "engine": state.engine,
                            "gpu_tier": state.gpu_tier,
                            "vram_total_gib": state.vram_total_gib,
                            "memory_placement": state.memory_placement,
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
            self.end_headers()

        def do_POST(self) -> None:
            if not self._check_auth():
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            body_raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(body_raw.decode("utf-8"))
            except Exception:
                body = {}

            if self.path == "/v1/internal/shutdown":
                state.shutdown_calls.append(body)
                raw = json.dumps({"ok": True, "unassign_requested": bool(body.get("unassign_runtime"))}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/v1/internal/switch-model":
                state.switch_calls.append(body)
                target = str(body.get("model_alias") or body.get("model") or state.model_id)
                state.model_id = target
                state.engine = str(body.get("engine_preference") or "vllm")
                if state.engine == "auto":
                    state.engine = "vllm"
                state.memory_placement = "gpu_resident"
                state.active_context_length = 65536
                raw = json.dumps(
                    {
                        "ok": True,
                        "status": "succeeded",
                        "active_model": target,
                        "models": [target],
                        "engine": state.engine,
                        "memory_placement": state.memory_placement,
                        "active_context_length": state.active_context_length,
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/v1/chat/completions":
                state.chat_calls.append(body)
                raw = json.dumps(
                    {
                        "id": "chatcmpl-manual-test",
                        "object": "chat.completion",
                        "model": state.model_id,
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": "MANUAL_COLAB_LIVE_OK"},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 8, "completion_tokens": 4, "total_tokens": 12},
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return

            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    host, port = srv.server_address
    return srv, f"http://{host}:{port}"


def _start_fake_drive_server(
    *,
    oauth_mode: str = "invalid_grant",
    oauth_delay_sec: float = 0.0,
    uploaded_file_id: str = "manual-colab-drive-id-123",
) -> Tuple[ThreadingHTTPServer, str, List[Tuple[str, str]]]:
    calls: List[Tuple[str, str]] = []

    class DriveHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:
            calls.append(("GET", self.path))
            if self.path.startswith("/drive/v3/files"):
                raw = json.dumps({"files": []}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            calls.append(("POST", self.path))
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > 0:
                _ = self.rfile.read(length)
            if self.path == "/oauth/token":
                if oauth_delay_sec > 0:
                    time.sleep(oauth_delay_sec)
                if oauth_mode == "invalid_grant":
                    raw = json.dumps(
                        {
                            "error": "invalid_grant",
                            "error_description": "Token has been expired or revoked.",
                        }
                    ).encode("utf-8")
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                raw = json.dumps({"access_token": "ya29.test-valid-access-token"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path.startswith("/upload/drive/v3/files"):
                raw = json.dumps({"id": uploaded_file_id}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), DriveHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    host, port = srv.server_address
    return srv, f"http://{host}:{port}", calls


def _read_pty_until(master_fd: int, needle: str, timeout_sec: float = 8.0) -> str:
    buf = bytearray()
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        rem = max(0.05, deadline - time.monotonic())
        r, _, _ = select.select([master_fd], [], [], min(0.2, rem))
        if master_fd in r:
            try:
                chunk = os.read(master_fd, 4096)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    break
                raise
            if not chunk:
                break
            buf.extend(chunk)
            if needle in buf.decode("utf-8", errors="replace"):
                break
    return buf.decode("utf-8", errors="replace")


def _drain_pty(master_fd: int, proc: subprocess.Popen[Any], timeout_sec: float = 8.0) -> Tuple[int, str]:
    buf = bytearray()
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        r, _, _ = select.select([master_fd], [], [], 0.1)
        if master_fd in r:
            try:
                chunk = os.read(master_fd, 4096)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    break
                raise
            if not chunk:
                break
            buf.extend(chunk)
        if proc.poll() is not None and not r:
            break
    rc = proc.wait(timeout=3.0)
    return rc, buf.decode("utf-8", errors="replace")


class TestFS032Part1ConfigAndCliParity(unittest.TestCase):
    """AC 6 & §2.3: 5-level config hierarchy, CLI flags, Node SDK parity, and bundle manifest integrity."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.plato_home = self.root / "platodoom_home"
        self.ws_dir = self.root / "workspace"
        self.plato_home.mkdir(parents=True, exist_ok=True)
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        self.base_env = {
            **os.environ,
            "HOME": str(self.root),
            "PLATODOOM_HOME": str(self.plato_home),
            "PLATODOOM_CONFIG_DIR": str(self.plato_home),
        }
        for k in ("PLATODOOM_COLAB_LAUNCH_MODE", "PLATODOOM_COLAB_LAUNCH", "PLATODOOM_ENDPOINT_URL", "SANDCASTLE_VLLM_URL"):
            self.base_env.pop(k, None)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_five_level_config_hierarchy_and_fail_fast_validation(self) -> None:
        # Level 5 default -> ask
        cfg_default = plato_config.resolve_platodoom_config(cwd=self.ws_dir, env=self.base_env)
        self.assertEqual(cfg_default["colab"]["launch_mode"], "ask")
        self.assertEqual(cfg_default["colab_launch_mode"], "ask")

        # Level 4 user config via set_user_config_value alias
        plato_config.set_user_config_value("launch_mode", "manual", env=self.base_env)
        cfg_user = plato_config.resolve_platodoom_config(cwd=self.ws_dir, env=self.base_env)
        self.assertEqual(cfg_user["colab_launch_mode"], "manual")

        # Level 3 project .platodoom.json overrides user config
        (self.ws_dir / ".platodoom.json").write_text(
            json.dumps({"colab": {"launch_mode": "background"}}),
            encoding="utf-8",
        )
        cfg_proj = plato_config.resolve_platodoom_config(cwd=self.ws_dir, env=self.base_env)
        self.assertEqual(cfg_proj["colab_launch_mode"], "background")

        # Level 2 env overrides project config
        env_manual = {**self.base_env, "PLATODOOM_COLAB_LAUNCH_MODE": "manual"}
        cfg_env = plato_config.resolve_platodoom_config(cwd=self.ws_dir, env=env_manual)
        self.assertEqual(cfg_env["colab_launch_mode"], "manual")

        # Level 1 CLI override wins over all
        cfg_cli = plato_config.resolve_platodoom_config(
            cli_overrides={"colab_launch_mode": "ask"},
            cwd=self.ws_dir,
            env=env_manual,
        )
        self.assertEqual(cfg_cli["colab_launch_mode"], "ask")

        # Invalid value fails fast
        with self.assertRaises(ValueError):
            plato_config.normalize_colab_launch_mode("invalid-mode-xyz")
        with self.assertRaises(ValueError):
            plato_config.set_user_config_value("colab.launch_mode", "bogus", env=self.base_env)

    def test_node_sdk_config_parity_and_cli_arg_parser(self) -> None:
        parser = plato_cli.build_arg_parser()
        self.assertEqual(parser.parse_args(["--manual-colab"]).colab_launch_mode, "manual")
        self.assertEqual(parser.parse_args(["--background-colab"]).colab_launch_mode, "background")
        self.assertEqual(parser.parse_args(["--colab-launch", "ask"]).colab_launch_mode, "ask")
        self.assertEqual(parser.parse_args(["--colab-launch", "manual"]).colab_launch_mode, "manual")
        self.assertEqual(parser.parse_args(["--colab-launch", "background"]).colab_launch_mode, "background")
        self.assertIsNone(parser.parse_args([]).colab_launch_mode)

        # Verify src/index.mjs resolvePlatoConfig parity using live Node.js
        node_script = (
            "import { resolvePlatoConfig } from './src/index.mjs';\n"
            f"const baseEnv = {{ HOME: {json.dumps(str(self.root))}, PLATODOOM_HOME: {json.dumps(str(self.plato_home))} }};\n"
            f"const c1 = resolvePlatoConfig({{}}, {json.dumps(str(self.ws_dir))}, baseEnv);\n"
            f"const c2 = resolvePlatoConfig({{}}, {json.dumps(str(self.ws_dir))}, {{ ...baseEnv, PLATODOOM_COLAB_LAUNCH_MODE: 'manual' }});\n"
            f"const c3 = resolvePlatoConfig({{ colab_launch_mode: 'background' }}, {json.dumps(str(self.ws_dir))}, {{ ...baseEnv, PLATODOOM_COLAB_LAUNCH_MODE: 'manual' }});\n"
            "console.log(JSON.stringify({ d: c1.colab.launch_mode, d2: c1.colab_launch_mode, e: c2.colab_launch_mode, cli: c3.colab_launch_mode }));\n"
        )
        res = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        parsed = json.loads(res.stdout.strip())
        self.assertEqual(parsed, {"d": "ask", "d2": "ask", "e": "manual", "cli": "background"})

    def test_runtime_bundle_manifest_stays_177_and_in_sync(self) -> None:
        self.assertEqual(len(plato_bundle.RUNTIME_BUNDLE_MANIFEST), 177)
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        self.assertIn('launch_mode: "ask"', mjs_text)


class TestFS032Part1StartupPromptAndPty(unittest.TestCase):
    """AC 1 & AC 2 (§2.1–§2.2): Startup prompt warning, <= 100 ms render, Enter default, Esc/Ctrl+C clean cancel."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.plato_home = self.root / "platodoom_home"
        self.ws_dir = self.root / "workspace"
        self.plato_home.mkdir(parents=True, exist_ok=True)
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        (self.plato_home / "config.json").write_text(
            json.dumps(
                {
                    "version": 1,
                    "default_model": "r1-14b",
                    "onboarding": {"completed": True, "skipped": False},
                    "colab": {"launch_mode": "ask"},
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_prompt_renders_under_100ms_with_warning_and_enter_default(self) -> None:
        lines: List[str] = []
        t0 = time.perf_counter()
        choice = plato_repl.prompt_colab_launch_mode(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            engine_preference="auto",
            input_fn=lambda _p: "",
            output_fn=lines.append,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        rendered = "\n".join(lines)
        self.assertLess(elapsed_ms, 100.0)
        self.assertEqual(choice, "manual")
        self.assertIn("Google Colab prefers manual launches", rendered)
        self.assertIn("Manual launch (Recommended)", rendered)
        self.assertIn("Background launch (Headless Selenium)", rendered)

        # Explicit "2" selects background
        choice_bg = plato_repl.prompt_colab_launch_mode(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            input_fn=lambda _p: "2",
            output_fn=lambda _s: None,
        )
        self.assertEqual(choice_bg, "background")

        # Esc cancels cleanly
        choice_esc = plato_repl.prompt_colab_launch_mode(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            input_fn=lambda _p: "\x1b",
            output_fn=lambda _s: None,
        )
        self.assertIsNone(choice_esc)

    def test_should_prompt_bypass_conditions(self) -> None:
        # Prompts on fresh interactive ask mode
        self.assertTrue(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True))
        # Bypassed on explicit modes, endpoint, no_colab, warm_attached, non_interactive, json, dry_run, non-TTY
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="manual", is_tty=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="background", is_tty=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, has_explicit_endpoint=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, no_colab=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, warm_attached=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, non_interactive=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, as_json=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, dry_run=True))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=False))
        self.assertFalse(plato_repl.should_prompt_colab_launch_mode(launch_mode="ask", is_tty=True, backend="hf-api"))

    def _spawn_cli_pty(self, cli_args: List[str]) -> Tuple[int, subprocess.Popen[Any]]:
        master_fd, slave_fd = pty.openpty()
        env = {
            **os.environ,
            "HOME": str(self.root),
            "PLATODOOM_HOME": str(self.plato_home),
            "PLATODOOM_CONFIG_DIR": str(self.plato_home),
            "PLATODOOM_SKIP_ONBOARDING": "1",
            "PYTHONPATH": str(REPO_ROOT),
            "TERM": "xterm-256color",
        }
        for k in ("PLATODOOM_COLAB_LAUNCH_MODE", "PLATODOOM_COLAB_LAUNCH", "PLATODOOM_ENDPOINT_URL", "SANDCASTLE_VLLM_URL"):
            env.pop(k, None)
        proc = subprocess.Popen(
            [sys.executable, "-m", "platodoom.cli", *cli_args],
            cwd=str(self.ws_dir),
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            env=env,
            close_fds=True,
        )
        os.close(slave_fd)
        return master_fd, proc

    def test_real_pty_enter_selects_manual_and_esc_cancels_cleanly_offline(self) -> None:
        master_fd, proc = self._spawn_cli_pty(["-m", "r1-14b"])
        try:
            prompt_out = _read_pty_until(master_fd, "Select launch mode", timeout_sec=10.0)
            self.assertIn("Google Colab prefers manual launches", prompt_out)
            self.assertIn("Manual launch (Recommended)", prompt_out)
            self.assertIn("Background launch (Headless Selenium)", prompt_out)

            # Bare Enter MUST select Manual launch and prepare the local 0o600 notebook (NEVER Selenium)
            os.write(master_fd, b"\r")
            handoff_out = _read_pty_until(master_fd, "Colab tunnel URL", timeout_sec=10.0)
            self.assertIn("Manual Colab Launch", handoff_out)
            self.assertIn("serve_platodoom_", handoff_out)

            # Esc at URL wait cancels cleanly with exit code 0 and Offline endpoint.json
            os.write(master_fd, b"\x1b")
            rc, tail = _drain_pty(master_fd, proc, timeout_sec=8.0)
            self.assertEqual(rc, 0, f"Expected clean exit 0 on Esc, got {rc}; tail={tail!r}")
            self.assertIn("cancelled", tail.lower())
        finally:
            try:
                os.close(master_fd)
            except OSError:
                pass
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3.0)

        # Verify persisted session state is cleanly Offline and local .ipynb is 0o600
        ep_files = list((self.plato_home / "sessions").glob("*/endpoint.json"))
        self.assertTrue(ep_files, "Expected session endpoint.json to be written")
        for epf in ep_files:
            data = json.loads(epf.read_text(encoding="utf-8"))
            self.assertEqual(data.get("status"), "Offline")
            self.assertFalse(data.get("endpoint_url"))
        nb_files = list(self.plato_home.glob("sessions/*/serve_platodoom_*.ipynb"))
        self.assertTrue(nb_files, "Expected local .ipynb written under session directory")
        for nbf in nb_files:
            self.assertEqual(stat.S_IMODE(nbf.stat().st_mode), 0o600)

    def test_real_pty_esc_and_ctrl_c_at_launch_prompt_spawn_zero_processes(self) -> None:
        # Esc -> exit 0
        m1, p1 = self._spawn_cli_pty(["-m", "r1-14b"])
        try:
            out1 = _read_pty_until(m1, "Select launch mode", timeout_sec=10.0)
            self.assertIn("Google Colab prefers manual launches", out1)
            os.write(m1, b"\x1b")
            rc1, tail1 = _drain_pty(m1, p1, timeout_sec=8.0)
            self.assertEqual(rc1, 0, f"Esc exit mismatch: {rc1}, {tail1!r}")
            self.assertIn("0 browser or daemon processes spawned", tail1)
        finally:
            try:
                os.close(m1)
            except OSError:
                pass
            if p1.poll() is None:
                p1.kill()
                p1.wait(timeout=3.0)

        # Ctrl+C -> exit 130
        m2, p2 = self._spawn_cli_pty(["-m", "r1-14b"])
        try:
            out2 = _read_pty_until(m2, "Select launch mode", timeout_sec=10.0)
            self.assertIn("Google Colab prefers manual launches", out2)
            os.write(m2, b"\x03")
            rc2, _tail2 = _drain_pty(m2, p2, timeout_sec=8.0)
            self.assertEqual(rc2, 130)
        finally:
            try:
                os.close(m2)
            except OSError:
                pass
            if p2.poll() is None:
                p2.kill()
                p2.wait(timeout=3.0)


class TestFS032Part1ManualNotebookAndDriveFallback(unittest.TestCase):
    """AC 3 (§2.4 State 1, §4, §5): Atomic 0o600 .ipynb synthesis + bounded Drive fallback on invalid_grant / missing / slow."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.plato_home = self.root / "platodoom_home"
        self.ws_dir = self.root / "workspace"
        self.plato_home.mkdir(parents=True, exist_ok=True)
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "HOME": str(self.root),
                "PLATODOOM_HOME": str(self.plato_home),
                "PLATODOOM_CONFIG_DIR": str(self.plato_home),
            },
            clear=False,
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_checked_in_notebook_byte_identity_preserved(self) -> None:
        disk = (REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb").read_bytes()
        rendered = pcs.render_checked_in_serve_notebook_bytes()
        self.assertEqual(disk, rendered)

    def test_drive_invalid_grant_falls_back_cleanly_to_local_0600_notebook(self) -> None:
        drv_srv, drv_base, drv_calls = _start_fake_drive_server(oauth_mode="invalid_grant")
        tok_path = self.root / "token.json"
        tok_path.write_text(
            json.dumps(
                {
                    "token": "stale-token",
                    "refresh_token": "revoked-refresh",
                    "client_id": "cid",
                    "client_secret": "csec",
                }
            ),
            encoding="utf-8",
        )
        try:
            with (
                mock.patch.object(pcs, "MCP_COLAB_TOKEN_PATH", tok_path),
                mock.patch.object(pcs, "_GOOGLE_OAUTH_TOKEN_URL", f"{drv_base}/oauth/token"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_FILES_URL", f"{drv_base}/drive/v3/files"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_UPLOAD_BASE_URL", f"{drv_base}/upload/drive/v3/files"),
                mock.patch.dict(os.environ, {"PLATODOOM_GCS_BUCKET": "unit-test-bucket", "PLATODOOM_GCS_PROJECT": "proj-123"}),
            ):
                prep = pcs.prepare_manual_colab_notebook(
                    repo_dir=self.ws_dir,
                    session_slug="platodoom-chat-manual01",
                    model_alias="qwen3.8-27b",
                    gpu_override="A100",
                    engine_preference="llama.cpp",
                    enable_vision=True,
                    max_model_len=65536,
                    attempt_drive_sync=True,
                    drive_timeout_budget_sec=10.0,
                )
        finally:
            drv_srv.shutdown()
            drv_srv.server_close()

        self.assertTrue(prep["ok"])
        self.assertFalse(prep["drive_synced"])
        self.assertIsNone(prep["colab_url"])
        self.assertIn("invalid_grant", str(prep["drive_error"]))
        self.assertLess(prep["local_write_ms"], 2000.0)
        self.assertLess(prep["drive_sync_ms"], 10000.0)
        self.assertTrue(prep["gcs_discovery_enabled"])
        self.assertEqual(prep["gcs_bucket"], "unit-test-bucket")
        self.assertTrue(any(p == "/oauth/token" for _, p in drv_calls))

        nb_path = Path(prep["local_notebook_path"])
        self.assertTrue(nb_path.is_file())
        self.assertEqual(stat.S_IMODE(nb_path.stat().st_mode), 0o600)
        nb_text = nb_path.read_text(encoding="utf-8")
        nb_json = json.loads(nb_text)
        self.assertEqual(len(nb_json["cells"]), 7)
        self.assertIn(prep["bearer_token"], nb_text)
        self.assertIn("qwen3.8-27b", nb_text)
        self.assertIn("llama.cpp", nb_text)
        self.assertIn("65536", nb_text)
        self.assertIn("SANDCASTLE_VLLM_ENABLE_VISION", nb_text)
        self.assertIn("PLATODOOM_GCS_BUCKET", nb_text)
        self.assertIn("unit-test-bucket", nb_text)

    def test_missing_oauth_and_valid_drive_sync_and_bounded_timeout(self) -> None:
        # Missing token.json -> fast non-fatal fallback
        missing_tok = self.root / "does_not_exist_token.json"
        with mock.patch.object(pcs, "MCP_COLAB_TOKEN_PATH", missing_tok):
            prep_miss = pcs.prepare_manual_colab_notebook(
                repo_dir=self.ws_dir,
                session_slug="platodoom-chat-miss01",
                model_alias="qwen-9b",
                attempt_drive_sync=True,
                drive_timeout_budget_sec=10.0,
            )
        self.assertTrue(prep_miss["ok"])
        self.assertFalse(prep_miss["drive_synced"])
        self.assertTrue(Path(prep_miss["local_notebook_path"]).is_file())
        self.assertEqual(stat.S_IMODE(Path(prep_miss["local_notebook_path"]).stat().st_mode), 0o600)

        # Valid OAuth + Drive upload -> returns clickable Colab Drive URL + local 0o600 backup
        drv_ok, ok_base, _ = _start_fake_drive_server(oauth_mode="ok", uploaded_file_id="drive-file-999")
        tok_ok = self.root / "token_ok.json"
        tok_ok.write_text(
            json.dumps({"token": "old", "refresh_token": "rf", "client_id": "cid", "client_secret": "csec"}),
            encoding="utf-8",
        )
        try:
            with (
                mock.patch.object(pcs, "MCP_COLAB_TOKEN_PATH", tok_ok),
                mock.patch.object(pcs, "_GOOGLE_OAUTH_TOKEN_URL", f"{ok_base}/oauth/token"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_FILES_URL", f"{ok_base}/drive/v3/files"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_UPLOAD_BASE_URL", f"{ok_base}/upload/drive/v3/files"),
            ):
                prep_ok = pcs.prepare_manual_colab_notebook(
                    repo_dir=self.ws_dir,
                    session_slug="platodoom-chat-ok01",
                    model_alias="qwen-9b",
                    attempt_drive_sync=True,
                    drive_timeout_budget_sec=10.0,
                )
        finally:
            drv_ok.shutdown()
            drv_ok.server_close()
        self.assertTrue(prep_ok["drive_synced"])
        self.assertEqual(prep_ok["colab_url"], "https://colab.research.google.com/drive/drive-file-999")
        self.assertTrue(Path(prep_ok["local_notebook_path"]).is_file())

        # Slow OAuth exceeding bounded budget -> fails fast cleanly without crashing
        drv_slow, slow_base, _ = _start_fake_drive_server(oauth_mode="ok", oauth_delay_sec=2.5)
        try:
            t0 = time.perf_counter()
            with (
                mock.patch.object(pcs, "MCP_COLAB_TOKEN_PATH", tok_ok),
                mock.patch.object(pcs, "_GOOGLE_OAUTH_TOKEN_URL", f"{slow_base}/oauth/token"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_FILES_URL", f"{slow_base}/drive/v3/files"),
                mock.patch.object(pcs, "_GOOGLE_DRIVE_UPLOAD_BASE_URL", f"{slow_base}/upload/drive/v3/files"),
            ):
                prep_slow = pcs.prepare_manual_colab_notebook(
                    repo_dir=self.ws_dir,
                    session_slug="platodoom-chat-slow01",
                    model_alias="qwen-9b",
                    attempt_drive_sync=True,
                    drive_timeout_budget_sec=0.6,
                )
            elapsed = time.perf_counter() - t0
        finally:
            drv_slow.shutdown()
            drv_slow.server_close()
        self.assertTrue(prep_slow["ok"])
        self.assertFalse(prep_slow["drive_synced"])
        self.assertLess(elapsed, 2.2)


class TestFS032Part1LiveManualConnectionLeasesAndLifecycle(unittest.TestCase):
    """AC 4, AC 5, AC 6 (§2.4 States 2-4, §2.5, §5): Live loopback verification, 401/403 fail-fast,
    FR-7.1 exemption, leases/borrowing, standby, /connect, /status, /model switch, disconnect recovery,
    honest /exit & /shutdown, non-interactive parity, and background mode preservation.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.plato_home = self.root / "platodoom_home"
        self.ws_dir = self.root / "workspace"
        self.plato_home.mkdir(parents=True, exist_ok=True)
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        self.env = {
            **os.environ,
            "HOME": str(self.root),
            "PLATODOOM_HOME": str(self.plato_home),
            "PLATODOOM_CONFIG_DIR": str(self.plato_home),
            "PLATODOOM_SKIP_ONBOARDING": "1",
        }
        for k in ("PLATODOOM_COLAB_LAUNCH_MODE", "PLATODOOM_COLAB_LAUNCH", "PLATODOOM_ENDPOINT_URL", "SANDCASTLE_VLLM_URL"):
            self.env.pop(k, None)
        self.env_patch = mock.patch.dict(os.environ, self.env, clear=True)
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def test_http_401_and_403_fail_fast_in_probes(self) -> None:
        # 401 rejection
        st401 = _FakeColabServerState(expected_token="sk-plato-good", reject_status=401)
        srv401, url401 = _start_fake_colab_server(st401)
        try:
            pr401 = api_client.probe_colab_qwen_endpoint(url401, bearer_token="sk-wrong", timeout_sec=3.0, fetch_health=True)
            self.assertFalse(pr401["online"])
            self.assertTrue(pr401["auth_error"])
            self.assertEqual(pr401["http_status"], 401)
            self.assertEqual(pr401["endpoint_state"], "unauthorized")
            self.assertEqual(pr401["error_code"], "COLAB_ENDPOINT_UNAUTHORIZED")
        finally:
            srv401.shutdown()
            srv401.server_close()

        # 403 rejection on /v1/models
        st403 = _FakeColabServerState(expected_token="sk-plato-good", reject_status=403)
        srv403, url403 = _start_fake_colab_server(st403)
        try:
            pr403 = api_client.probe_colab_qwen_endpoint(url403, bearer_token="sk-wrong", timeout_sec=3.0, fetch_health=True)
            self.assertFalse(pr403["online"])
            self.assertTrue(pr403["auth_error"])
            self.assertEqual(pr403["http_status"], 403)
            self.assertEqual(pr403["endpoint_state"], "unauthorized")
            self.assertEqual(pr403["error_code"], "COLAB_ENDPOINT_UNAUTHORIZED")
        finally:
            srv403.shutdown()
            srv403.server_close()

        # 403 rejection specifically on /health after /v1/models
        st_h403 = _FakeColabServerState(expected_token="sk-plato-good", health_reject_status=403)
        srv_h403, url_h403 = _start_fake_colab_server(st_h403)
        try:
            pr_h = api_client.probe_colab_qwen_endpoint(url_h403, bearer_token="sk-plato-good", timeout_sec=3.0, fetch_health=True)
            self.assertFalse(pr_h["online"])
            self.assertTrue(pr_h["auth_error"])
            self.assertEqual(pr_h["http_status"], 403)
            self.assertEqual(pr_h["error_code"], "COLAB_ENDPOINT_UNAUTHORIZED")
        finally:
            srv_h403.shutdown()
            srv_h403.server_close()

    def test_end_to_end_manual_handoff_retry_live_chat_fr71_borrow_status_exit_and_shutdown(self) -> None:
        owner = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            colab_launch_mode="manual",
            env=self.env,
        )
        srv_state = _FakeColabServerState(
            expected_token=owner.bearer_token,
            reject_status=403,
            model_id="qwen4-35b-official",
            engine="llama.cpp",
            gpu_tier="A100",
            vram_total_gib=40.0,
            host_ram_total_gib=83.5,
            memory_placement="hybrid_gpu_cpu_offload",
            active_context_length=131072,
            vision=False,
        )
        srv, base_url = _start_fake_colab_server(srv_state)
        missing_tok = self.root / "no_drive_token.json"
        out_lines: List[str] = []

        # Interactive sequence: (1) malformed URL -> retry, (2) wrong --token -> HTTP 403 fail-fast -> retry, (3) bare origin URL -> auto-paired with owner.bearer_token!
        pasted = iter([
            "not-a-valid-url",
            f"{base_url} --token sk-wrong-token",
            base_url,
        ])
        try:
            with (
                mock.patch.object(pcs, "MCP_COLAB_TOKEN_PATH", missing_tok),
                mock.patch.object(pcs, "spawn_directory_keepalive_daemon") as spawn_spy,
            ):
                handoff = plato_repl.run_manual_colab_launch_flow(
                    owner,
                    input_fn=lambda _p: next(pasted),
                    output_fn=out_lines.append,
                )
            spawn_spy.assert_not_called()
            rendered_handoff = "\n".join(out_lines)
            self.assertTrue(handoff["ok"])
            self.assertTrue(handoff["connected"])
            self.assertFalse(handoff["cancelled"])
            self.assertIn("Invalid endpoint URL", rendered_handoff)
            self.assertIn("HTTP 403", rendered_handoff)
            self.assertIn("Online (Manual Colab)", rendered_handoff)
            self.assertNotIn(owner.bearer_token, rendered_handoff)  # Never leak secret token to terminal

            # Live telemetry & truthful manual ownership captured
            self.assertEqual(owner.endpoint_url, f"{base_url}/v1")
            self.assertEqual(owner.endpoint_launch_mode, "manual")
            self.assertEqual(owner.ownership_mode, "manual_colab")
            self.assertIsNone(owner.daemon_pid)
            self.assertIsNone(owner.owned_daemon_pid)
            self.assertEqual(owner.active_engine, "llama.cpp")
            self.assertEqual(owner.gpu_tier, "A100")
            self.assertEqual(owner.memory_placement, "hybrid_gpu_cpu_offload")
            self.assertEqual(owner.active_context_length, 131072)

            # FR-7.1 Gate: Manual endpoint with daemon_pid=None MUST be accepted; orphaned background MUST be rejected!
            ep_disk = json.loads((owner.session_dir / "endpoint.json").read_text(encoding="utf-8"))
            self.assertEqual(ep_disk["launch_mode"], "manual")
            self.assertEqual(ep_disk["ownership_mode"], "manual_colab")
            self.assertIsNone(ep_disk["daemon_pid"])
            self.assertTrue(
                pcs.is_endpoint_daemon_verified(ep_disk, repo_dir=self.ws_dir, session_slug=owner.session_slug, env=self.env)
            )
            self.assertFalse(
                pcs.is_endpoint_daemon_verified(
                    {"endpoint_url": "https://orphan.trycloudflare.com/v1", "daemon_pid": None},
                    repo_dir=self.ws_dir,
                    env=self.env,
                )
            )
            self.assertFalse(
                pcs.is_endpoint_daemon_verified(
                    {"endpoint_url": "https://orphan2.trycloudflare.com/v1", "daemon_pid": 999999, "launch_mode": "background"},
                    repo_dir=self.ws_dir,
                    env=self.env,
                )
            )
            self.assertFalse(
                pcs.is_endpoint_daemon_verified(
                    {"endpoint_url": ep_disk["endpoint_url"], "unattended": True, "launch_mode": "manual"},
                    repo_dir=self.ws_dir,
                    env=self.env,
                )
            )

            # Live chat completion works end-to-end against loopback server with baked-in bearer token
            chat_probe = api_client.probe_colab_qwen_endpoint(
                owner.endpoint_url,
                bearer_token=owner.bearer_token,
                verify_inference=True,
                fetch_health=True,
            )
            self.assertTrue(chat_probe["online"])
            self.assertTrue(chat_probe["inference_verified"])
            self.assertEqual(len(srv_state.chat_calls), 1)

            # Truthful ownership across banner, welcome card, /status, and `platodoom sessions`
            banner_txt = plato_repl.render_session_banner(owner)
            welcome_txt = plato_repl.render_compact_top_left_welcome(owner)
            status_res = owner.handle_slash_command("/status")
            self.assertIn("Manual Colab", banner_txt)
            self.assertIn("Manual Colab", welcome_txt)
            self.assertEqual(status_res["launch_mode"], "manual")
            self.assertEqual(status_res["ownership_mode"], "manual_colab")
            self.assertIn("Launch: Manual Colab", status_res["output"])
            self.assertIn("llama.cpp", status_res["output"])
            self.assertIn("hybrid_gpu_cpu_offload", status_res["output"])
            self.assertIn("131,072", status_res["output"])

            listed_sessions = plato_swarm.list_active_sessions()
            owner_listed = next((s for s in listed_sessions if s.get("session_slug") == owner.session_slug), None)
            self.assertIsNotNone(owner_listed)
            assert owner_listed is not None
            self.assertEqual(owner_listed["launch_mode"], "manual")
            self.assertEqual(owner_listed["ownership_mode"], "manual_colab")
            self.assertEqual(owner_listed["liveness_status"], "manual_colab")

            # Sibling warm borrowing & active-lease protection
            borrower = plato_session.PlatoSession(
                model_alias="qwen4-35b-official",
                workspace_dir=self.ws_dir,
                auto_attach_warm=True,
                env=self.env,
            )
            self.assertEqual(borrower.endpoint_url, owner.endpoint_url)
            self.assertEqual(borrower.gpu_role, "borrower")
            self.assertEqual(borrower.endpoint_launch_mode, "manual")
            self.assertEqual(borrower.ownership_mode, "manual_colab")

            # Owner /shutdown refused while borrower holds active lease
            refused = owner.shutdown(force=False)
            self.assertFalse(refused["ok"])
            self.assertEqual(refused["action"], "refused_active_borrowers")

            # Borrower detaches cleanly (leaves manual GPU Online)
            b_det = borrower.shutdown(force=False)
            self.assertTrue(b_det["ok"])
            self.assertEqual(b_det["action"], "detached")

            # Model hot-switch on Manual Colab refreshes live /health + preserves Manual Colab ownership
            sw_res = owner.switch_model("qwen3.8-27b", engine_preference="vllm")
            self.assertTrue(sw_res["ok"])
            self.assertEqual(owner.endpoint_launch_mode, "manual")
            self.assertEqual(owner.active_engine, "vllm")
            self.assertEqual(owner.memory_placement, "gpu_resident")
            self.assertEqual(owner.active_context_length, 65536)

            # Honest /exit notice reminds user their Manual Colab browser tab remains running
            exit_notice = plato_repl.format_repl_exit_notice(owner)
            self.assertIn("Manual Colab browser tab is still running", exit_notice)
            exit_res = owner.handle_slash_command("/exit")
            self.assertTrue(exit_res["exit_repl"])
            self.assertIn("Manual Colab browser tab is still running", exit_res["output"])

            # Re-acquire via /connect and test Manual owner /shutdown (issues remote unassign, skips Selenium daemon kill)
            conn_slash = owner.handle_slash_command(f"/connect {base_url}")
            self.assertTrue(conn_slash["ok"])
            self.assertEqual(owner.endpoint_launch_mode, "manual")
            with mock.patch.object(plato_session, "terminate_directory_daemon") as term_spy:
                sd_res = owner.shutdown(force=False)
            term_spy.assert_not_called()
            self.assertTrue(sd_res["ok"])
            self.assertEqual(sd_res["launch_mode"], "manual")
            self.assertEqual(len(srv_state.shutdown_calls), 1)
            self.assertTrue(srv_state.shutdown_calls[0].get("unassign_runtime"))
            self.assertIn("browser tab", sd_res["output"].lower())
        finally:
            srv.shutdown()
            srv.server_close()

    def test_small_tier_manual_standby_never_fabricates_daemon_pid(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen-9b",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            sync_standby=True,
            colab_launch_mode="manual",
            env=self.env,
        )
        st_t4 = _FakeColabServerState(
            expected_token=sess.bearer_token,
            model_id="qwen-9b",
            engine="vllm",
            gpu_tier="T4",
            vram_total_gib=15.0,
            host_ram_total_gib=12.7,
            memory_placement="gpu_resident",
            active_context_length=32768,
        )
        srv_t4, t4_url = _start_fake_colab_server(st_t4)
        try:
            conn = sess.connect_manual_endpoint(t4_url)
            self.assertTrue(conn["ok"])
            standby_rec = plato_standby.read_standby_endpoint(env=self.env)
            self.assertIsNotNone(standby_rec)
            assert standby_rec is not None
            self.assertEqual(standby_rec["launch_mode"], "manual")
            self.assertEqual(standby_rec["ownership_mode"], "manual_colab")
            self.assertTrue(standby_rec["manual_launch"])
            self.assertIsNone(standby_rec["daemon_pid"])
        finally:
            srv_t4.shutdown()
            srv_t4.server_close()

    def test_mid_session_manual_tab_disconnect_marks_offline_accurately(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen-9b",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            colab_launch_mode="manual",
            env=self.env,
        )
        st = _FakeColabServerState(expected_token=sess.bearer_token, model_id="qwen-9b", gpu_tier="T4", vram_total_gib=15.0)
        srv, url = _start_fake_colab_server(st)
        conn = sess.connect_manual_endpoint(url)
        self.assertTrue(conn["ok"])
        self.assertIsNone(sess._is_bound_daemon_alive())
        # Simulate user closing Colab browser tab -> tunnel dies
        srv.shutdown()
        srv.server_close()

        recov = sess._recover_or_classify_endpoint(wait_budget_sec=0.5)
        self.assertFalse(recov["ok"])
        self.assertEqual(recov["error_code"], "COLAB_RUNTIME_OFFLINE")
        self.assertIsNone(sess.endpoint_url)
        self.assertIn("Manual Colab endpoint", recov["error"])
        self.assertIn("browser tab closed", recov["error"])
        self.assertNotIn("daemon", recov["error"].lower())

    def test_non_interactive_non_blocking_and_background_mode_preserved(self) -> None:
        # 1. Non-interactive -p "/help" never invokes launch prompt
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("platodoom.repl.prompt_colab_launch_mode") as prompt_spy,
        ):
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                rc = plato_cli.main(["-p", "/help"])
        self.assertEqual(rc, 0)
        prompt_spy.assert_not_called()
        self.assertIn("/connect", buf.getvalue())

        # 2. Non-interactive --manual-colab without --endpoint fails fast (exit 1, clean JSON) and spawns 0 Selenium daemons
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=False),
            mock.patch.object(pcs, "spawn_directory_keepalive_daemon") as spawn_spy,
        ):
            jbuf = io.StringIO()
            with mock.patch("sys.stdout", jbuf):
                rc_ni = plato_cli.main(["--manual-colab", "--json"])
        self.assertEqual(rc_ni, 1)
        spawn_spy.assert_not_called()
        jdata = json.loads(jbuf.getvalue())
        self.assertFalse(jdata["ok"])
        self.assertIn("--endpoint", jdata["error"])

        # 3. Background launch mode (--background-colab) bypasses prompt and preserves headless Selenium provisioning
        captured: List[plato_session.PlatoSession] = []
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.repl.prompt_colab_launch_mode") as prompt_spy,
            mock.patch("platodoom.repl.run_manual_colab_launch_flow") as manual_spy,
            mock.patch("platodoom.repl.run_interactive_repl", side_effect=lambda s, **_kw: (captured.append(s), 0)[1]),
        ):
            rc_bg = plato_cli.main(["-m", "r1-14b", "--background-colab"])
        self.assertEqual(rc_bg, 0)
        prompt_spy.assert_not_called()
        manual_spy.assert_not_called()
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].colab_launch_mode, "background")

        # Verify ensure_endpoint in background mode delegates directly to headless Selenium provisioner
        with mock.patch.object(
            plato_session,
            "ensure_colab_serving_endpoint",
            return_value={
                "endpoint_url": "https://bg-selenium.trycloudflare.com/v1",
                "bearer_token": "sk-bg-tok",
                "gpu_tier": "A100",
                "vram_total_gb": 40.0,
                "daemon_pid": os.getpid(),
                "owned_daemon_pid": os.getpid(),
                "launch_mode": "background",
                "served_models": ["r1-14b"],
            },
        ) as ens_spy:
            bg_rec = captured[0].ensure_endpoint(auto_provision=True, headless_launch=True)
        ens_spy.assert_called_once()
        self.assertEqual(bg_rec["endpoint_url"], "https://bg-selenium.trycloudflare.com/v1")
        self.assertEqual(captured[0].endpoint_launch_mode, "background")
        self.assertEqual(captured[0].ownership_mode, "background_colab")

        # 4. Warm GPU attached bypasses launch prompt unless --new-gpu is passed (§2.1)
        warm_owner = plato_session.PlatoSession(
            model_alias="r1-14b",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            colab_launch_mode="manual",
            env=self.env,
        )
        warm_st = _FakeColabServerState(
            expected_token=warm_owner.bearer_token,
            model_id="r1-14b",
            engine="vllm",
            gpu_tier="A100",
            vram_total_gib=40.0,
        )
        warm_srv, warm_url = _start_fake_colab_server(warm_st)
        try:
            self.assertTrue(warm_owner.connect_manual_endpoint(warm_url)["ok"])

            # Without --new-gpu: adopts warm Manual Colab endpoint with 0 prompt
            with (
                mock.patch.object(Path, "cwd", return_value=self.ws_dir),
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("platodoom.repl.prompt_colab_launch_mode") as prompt_spy,
                mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
            ):
                rc_warm = plato_cli.main(["-m", "r1-14b"])
            self.assertEqual(rc_warm, 0)
            prompt_spy.assert_not_called()

            # With --new-gpu: ignores warm GPU and DOES prompt for launch mode!
            with (
                mock.patch.object(Path, "cwd", return_value=self.ws_dir),
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("platodoom.repl.prompt_colab_launch_mode", return_value="background") as prompt_spy,
                mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
            ):
                rc_new = plato_cli.main(["-m", "r1-14b", "--new-gpu"])
            self.assertEqual(rc_new, 0)
            prompt_spy.assert_called_once()
        finally:
            warm_srv.shutdown()
            warm_srv.server_close()

    def test_terminal_ui_readline_self_pipe_wakeup_and_cancel_on_esc(self) -> None:
        master_fd, slave_fd = pty.openpty()
        wake_r, wake_w = os.pipe()
        out_stream = io.StringIO()
        editor = terminal_ui.InteractiveLineEditor(fd=slave_fd, stream=out_stream)
        try:
            # 1. Self-pipe wakeup returns auto-discovered URL without keyboard input
            def _signal_pipe() -> None:
                time.sleep(0.08)
                os.write(wake_w, b"1")

            t = threading.Thread(target=_signal_pipe, daemon=True)
            t.start()
            res_url = editor.readline(
                "URL: ",
                cancel_on_esc=True,
                save_history=False,
                wakeup_fd=wake_r,
                on_wakeup=lambda: "https://gcs-auto.trycloudflare.com/v1",
            )
            t.join(timeout=1.0)
            self.assertEqual(res_url, "https://gcs-auto.trycloudflare.com/v1")

            # 2. Esc raises EscapeCancelError when cancel_on_esc=True (written after RawTerminalGuard enters raw mode)
            def _send_esc() -> None:
                time.sleep(0.08)
                os.write(master_fd, b"\x1b")

            t_esc = threading.Thread(target=_send_esc, daemon=True)
            t_esc.start()
            with self.assertRaises(terminal_ui.EscapeCancelError):
                editor.readline("URL: ", cancel_on_esc=True, save_history=False)
            t_esc.join(timeout=1.0)
        finally:
            for fd in (master_fd, slave_fd, wake_r, wake_w):
                try:
                    os.close(fd)
                except OSError:
                    pass

    def test_startup_model_selection_before_vision_and_manual_colab_launch(self) -> None:
        # 1. should_prompt_startup_model truth table
        self.assertTrue(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=True, is_tty=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, warm_attached=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, has_resume_target=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, non_interactive=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, as_json=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, dry_run=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, no_colab=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, has_explicit_endpoint=True))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=False))
        self.assertFalse(plato_repl.should_prompt_startup_model(model_explicit=False, is_tty=True, backend="hf-api"))

        # 2. prompt_startup_model_choice: re-prompts on invalid text, selects numeric index, alias, HF repo, and Esc cancel
        out_lines: List[str] = []
        answers = iter(["not-a-model", "2"])
        picked_num = plato_repl.prompt_startup_model_choice(
            input_fn=lambda _p: next(answers),
            output_fn=out_lines.append,
        )
        self.assertEqual(picked_num, "qwen4-35b-official")
        self.assertTrue(any("Unknown model" in ln for ln in out_lines))

        picked_alias = plato_repl.prompt_startup_model_choice(
            input_fn=lambda _p: "qwen4-obliteratus-35b",
            output_fn=lambda _s: None,
        )
        self.assertEqual(picked_alias, "qwen4-obliteratus-35b")

        picked_hf = plato_repl.prompt_startup_model_choice(
            input_fn=lambda _p: "Qwen/Qwen3-32B",
            output_fn=lambda _s: None,
        )
        self.assertEqual(picked_hf, "Qwen/Qwen3-32B")

        cancelled_pick = plato_repl.prompt_startup_model_choice(
            input_fn=lambda _p: "\x1b",
            output_fn=lambda _s: None,
        )
        self.assertIsNone(cancelled_pick)

        # 3. Bare `platodoom` (no -m) prompts Model FIRST -> Vision (for chosen model) -> Colab Launch Mode (with chosen model)
        call_order: List[Tuple[str, Any]] = []
        captured_sessions: List[plato_session.PlatoSession] = []

        def _fake_model_prompt(**_kw: Any) -> str:
            call_order.append(("model", None))
            return "qwen4-35b-official"

        def _fake_vision_prompt(**kw: Any) -> bool:
            call_order.append(("vision", kw.get("model_alias")))
            return False

        def _fake_launch_prompt(**kw: Any) -> str:
            call_order.append(("launch_mode", kw.get("model_alias"), kw.get("gpu_tier")))
            return "manual"

        def _fake_manual_flow(sess: plato_session.PlatoSession, **_kw: Any) -> Dict[str, Any]:
            call_order.append(("manual_flow", sess.active_model, sess.hf_repo_id, sess.gpu_tier))
            captured_sessions.append(sess)
            return {"ok": True, "cancelled": False}

        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch("platodoom.repl.prompt_startup_model_choice", side_effect=_fake_model_prompt),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice", side_effect=_fake_vision_prompt),
            mock.patch("platodoom.repl.prompt_colab_launch_mode", side_effect=_fake_launch_prompt),
            mock.patch("platodoom.repl.run_manual_colab_launch_flow", side_effect=_fake_manual_flow),
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            rc = plato_cli.main([])

        self.assertEqual(rc, 0)
        self.assertEqual([c[0] for c in call_order], ["model", "vision", "launch_mode", "manual_flow"])
        self.assertEqual(call_order[1][1], "qwen4-35b-official")
        self.assertEqual(call_order[2][1], "qwen4-35b-official")
        self.assertEqual(call_order[3][1], "qwen4-35b-official")
        self.assertEqual(len(captured_sessions), 1)
        self.assertEqual(captured_sessions[0].active_model, "qwen4-35b-official")
        self.assertNotEqual(captured_sessions[0].active_model, "qwen3.8-27b")

        # 4. Choosing a text-only model at startup (r1-14b) skips Vision? automatically and passes chosen model to Colab Launch Mode
        call_order_text: List[Tuple[str, Any]] = []
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch("platodoom.repl.prompt_startup_model_choice", return_value="r1-14b"),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as vis_spy,
            mock.patch(
                "platodoom.repl.prompt_colab_launch_mode",
                side_effect=lambda **kw: (call_order_text.append(("launch_mode", kw.get("model_alias"))), "background")[1],
            ),
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            rc_txt = plato_cli.main([])
        self.assertEqual(rc_txt, 0)
        vis_spy.assert_not_called()
        self.assertEqual(call_order_text, [("launch_mode", "r1-14b")])

        # 5. Cancelling (Esc) at startup model picker exits 0 without prompting Vision or Colab Launch Mode
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch("platodoom.repl.prompt_startup_model_choice", return_value=None),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as vis_spy,
            mock.patch("platodoom.repl.prompt_colab_launch_mode") as lm_spy,
            mock.patch("platodoom.repl.run_manual_colab_launch_flow") as mf_spy,
            mock.patch("platodoom.repl.run_interactive_repl") as repl_spy,
        ):
            rc_cancel = plato_cli.main([])
        self.assertEqual(rc_cancel, 0)
        vis_spy.assert_not_called()
        lm_spy.assert_not_called()
        mf_spy.assert_not_called()
        repl_spy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
