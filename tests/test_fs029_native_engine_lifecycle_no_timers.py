"""
FS-029 Verification Suite — Elimination of Hardcoded Boot, Warmup, Readiness, Proxy & Switch Timers
in Favor of Native `vLLM` / `llama.cpp` Lifecycle Ownership.

Combines:
1. Static anti-regression audits, signature verification, notebook sync parity, and RUNTIME_BUNDLE_MANIFEST checks.
2. Real spawned-subprocess tests (`subprocess.Popen`, `start_new_session=True`):
   - Slow quiet startup survival with zero stall/boot timeout kills.
   - Immediate non-zero child crash fail-fast (<= 10.0s) with verbatim root-cause diagnostic & 0 orphan grandchildren.
   - Operator cancellation mid-boot (`cancel_event`) with clean process-group teardown.
3. Real loopback HTTP server tests (`ThreadingHTTPServer` on `127.0.0.1:0`):
   - Cell 4 loopback warmup & multimodal readiness probe (slow completion + child-crash/HTTP-500 fail-fast).
   - Port-8000 proxy JSON/SSE streaming & `LocalVisionTransportProxy` without read cutoff + immediate `Esc` client-disconnect abort.
   - Async `/v1/internal/switch-model` and `/v1/internal/load-stack` via `BatchedQwen35ServingEngine`, `PlatoSession`, and
     `scripts/provision_colab_serving.py` (live `/switch-status` progression, 409 double-launch guard, remote failure fail-fast,
     dead-server & dead-daemon fail-fast).
   - Generated Cell 6 Cloudflare HTTP 524 / ngrok ERR_NGROK_3004 loopback fallback (zero false `runtime.unassign`) vs real 401/500 fail-fast.
   - Pooled `_open_http_request(timeout=None)` (`httpx.Timeout(None, connect=10.0)`) and fast warm `/v1/models` discovery (<= 1.0s).
"""

from __future__ import annotations

import ast
import http.client
import inspect
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation import api_client, colab_server
from platodoom import bundle as plato_bundle
from platodoom import catalog as plato_catalog
from platodoom import session as plato_session
from platodoom import standby as plato_standby
from platodoom import swarm as plato_swarm
from platodoom import vision as plato_vision
from scripts import provision_colab_serving as pcs


def _find_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _pid_exists(pid: int) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _make_local_v2_catalog() -> Dict[str, Any]:
    return plato_catalog.export_colab_catalog_payload()


class TestFS029StaticAndArtifactAudit(unittest.TestCase):
    """Defect 6 Gate 1: Zero hardcoded boot/warmup/Cell-6/proxy/switch kill clocks + 100% notebook & bundle sync."""

    def test_zero_forbidden_kill_timers_across_serving_stack(self) -> None:
        files = {
            "colab_server.py": REPO_ROOT / "curation" / "colab_server.py",
            "serve_sandcastle_vllm.ipynb": REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb",
            "provision_colab_serving.py": REPO_ROOT / "scripts" / "provision_colab_serving.py",
            "session.py": REPO_ROOT / "platodoom" / "session.py",
            "vision.py": REPO_ROOT / "platodoom" / "vision.py",
            "swarm.py": REPO_ROOT / "platodoom" / "swarm.py",
            "standby.py": REPO_ROOT / "platodoom" / "standby.py",
            "api_client.py": REPO_ROOT / "curation" / "api_client.py",
        }
        global_forbidden_patterns = [
            r"\bPLATODOOM_BOOT_STALL_TIMEOUT_SEC\b",
            r"\bhealth_timeout_sec\b",
            r"\b_warmup_timeout\b",
            r"\bchat_timeout\b",
            r"\bswitch_timeout_sec\b",
            r"120\.0\s*\+[^\n]*weights_gb\s*\*\s*5\.0",
            r"\beff_health_timeout\b",
            r"max\(\s*float\(timeout_sec\)\s*,\s*600\.0\s*\)",
            r"inference_timeout_sec\s*=\s*15\.0",
            r"eff_inf_timeout\s*=\s*max\(\s*eff_inf_timeout\s*,\s*60\.0\s*\)",
            r"inf_timeout\s*=\s*max\(\s*inf_timeout\s*,\s*60\.0\s*\)",
            r"timeout_sec\s*:\s*float\s*=\s*420\.0",
        ]
        for name, path in files.items():
            text = path.read_text(encoding="utf-8")
            for pat in global_forbidden_patterns:
                m = re.search(pat, text)
                self.assertIsNone(m, f"Forbidden FS-029 timer pattern {pat!r} found in {name}: {m.group(0) if m else ''}")

        # `stall_timeout_sec` must be completely absent from colab_server.py and serve_sandcastle_vllm.ipynb
        for name in ("colab_server.py", "serve_sandcastle_vllm.ipynb"):
            text = files[name].read_text(encoding="utf-8")
            self.assertNotIn("stall_timeout_sec", text, f"Residual stall_timeout_sec found in {name}")

        # Custom provision command runner must NOT pass timeout=300
        prov_text = files["provision_colab_serving.py"].read_text(encoding="utf-8")
        cmd_idx = prov_text.find("SANDCASTLE_COLAB_PROVISION_CMD")
        self.assertGreater(cmd_idx, 0)
        cmd_snippet = prov_text[cmd_idx : cmd_idx + 700]
        self.assertNotIn("timeout=300", cmd_snippet)

    def test_canonical_function_signatures_have_no_wall_clock_kill_defaults(self) -> None:
        wait_params = inspect.signature(colab_server._wait_for_vllm_slot_health).parameters
        self.assertNotIn("timeout_sec", wait_params)
        self.assertNotIn("stall_timeout_sec", wait_params)
        self.assertIn("cancel_event", wait_params)
        self.assertIsNone(wait_params["cancel_event"].default)

        for spawner in (
            colab_server._default_spawn_vllm_process_slot,
            colab_server._default_spawn_llama_server_process_slot,
        ):
            params = inspect.signature(spawner).parameters
            self.assertNotIn("health_timeout_sec", params)
            self.assertIn("cancel_event", params)
            self.assertIsNone(params["cancel_event"].default)

        mm_params = inspect.signature(colab_server._verify_slot_multimodal_readiness).parameters
        self.assertNotIn("timeout_sec", mm_params)
        self.assertIn("process", mm_params)
        self.assertIn("log_path", mm_params)

        for proxy_fn in (
            colab_server._proxy_chat_completion_to_vllm_slot,
            colab_server._proxy_sse_chat_completion_to_vllm_slot,
            colab_server._proxy_stream_to_token_queue,
        ):
            params = inspect.signature(proxy_fn).parameters
            self.assertIsNone(params["timeout_sec"].default)
            self.assertEqual(params["connect_timeout_sec"].default, 10.0)

        vis_params = inspect.signature(plato_vision.LocalVisionTransportProxy.__init__).parameters
        self.assertIsNone(vis_params["timeout_sec"].default)
        self.assertEqual(vis_params["connect_timeout_sec"].default, 10.0)

        self.assertIsNone(inspect.signature(api_client.probe_colab_qwen_endpoint).parameters["inference_timeout_sec"].default)
        self.assertIsNone(inspect.signature(pcs.probe_colab_qwen_endpoint).parameters["inference_timeout_sec"].default)
        self.assertNotIn("timeout_sec", inspect.signature(pcs._attempt_inplace_endpoint_model_switch).parameters)
        self.assertNotIn("timeout_sec", inspect.signature(pcs._attempt_inplace_endpoint_stack_load).parameters)
        self.assertNotIn("deadline", inspect.signature(plato_session.PlatoSession._poll_inflight_model_switch).parameters)
        self.assertIsNone(inspect.signature(plato_standby.provision_standby_small_instance).parameters["timeout_sec"].default)

    def test_checked_in_notebook_matches_single_source_renderer_and_has_zero_secrets(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"
        disk_bytes = nb_path.read_bytes()
        rendered_bytes = pcs.render_checked_in_serve_notebook_bytes(notebook_path=nb_path)
        self.assertEqual(
            disk_bytes,
            rendered_bytes,
            "notebooks/serve_sandcastle_vllm.ipynb drifted from render_checked_in_serve_notebook_bytes()",
        )

        nb_text = disk_bytes.decode("utf-8")
        nb = json.loads(nb_text)
        self.assertEqual(len(nb["cells"]), 7)
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        sources = []
        for idx, cell in enumerate(code_cells, 1):
            src = "".join(cell.get("source") or [])
            ast.parse(src, filename=f"serve_sandcastle_vllm_cell_{idx}.py")
            sources.append(src)

        # Cell 1 SSOT parity
        nb_cat = None
        for ln in sources[0].splitlines():
            if "_PLATODOOM_CATALOG_JSON_STR" in ln and "=" in ln:
                nb_cat = json.loads(ast.literal_eval(ln.split("=", 1)[1].strip()))
                break
        self.assertEqual(nb_cat, _make_local_v2_catalog())

        # Cell 4 contains FS-029 helpers and zero boot/warmup timers
        self.assertIn("def _post_loopback_warmup_json", sources[3])
        self.assertIn("def _connect_upstream_http", sources[3])
        self.assertIn("def start_load_model_stack_async", sources[3])
        self.assertNotIn("_warmup_timeout", sources[3])

        # Cell 6 uses connect-only timeout=(10, None) and gateway loopback fallback
        self.assertIn("timeout=(10, None)", sources[5])
        self.assertIn("_is_tunnel_gateway_timeout_response", sources[5])
        self.assertNotIn("chat_timeout", sources[5])

        # Zero secrets
        for secret_key in (
            "NGROK_AUTHTOKEN",
            "PLATODOOM_HF_TOKEN",
            "SANDCASTLE_SERVING_TOKEN",
            "HF_TOKEN",
            "PLATODOOM_TUNNEL_TOKEN",
            "application_default_credentials",
        ):
            self.assertNotIn(f"['{secret_key}'] =", nb_text)
            self.assertNotIn(f'["{secret_key}"] =', nb_text)

    def test_runtime_bundle_manifest_parity_and_isolated_materialization(self) -> None:
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const\s+RUNTIME_BUNDLE_MANIFEST\s*=\s*\[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m, "RUNTIME_BUNDLE_MANIFEST not found in bin/platodoom.mjs")
        mjs_entries = re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))
        py_entries = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(py_entries, mjs_entries, "RUNTIME_BUNDLE_MANIFEST mismatch between platodoom/bundle.py and bin/platodoom.mjs")

        digest = plato_bundle.compute_bundle_digest(REPO_ROOT)
        self.assertTrue(digest and len(digest) >= 16)

        with tempfile.TemporaryDirectory() as td:
            dest_ws = Path(td) / "isolated_workspace"
            dest_ws.mkdir(parents=True, exist_ok=True)
            res = plato_bundle.bootstrap_directory_platodoom_runtime(
                dest_ws,
                source_root=REPO_ROOT,
                force=True,
            )
            self.assertTrue((dest_ws / ".platodoom" / "runtime" / "curation" / "colab_server.py").is_file())
            self.assertTrue((dest_ws / ".platodoom" / "runtime" / "notebooks" / "serve_sandcastle_vllm.ipynb").is_file())
            self.assertEqual((dest_ws / ".platodoom" / "runtime" / "VERSION").read_text(encoding="utf-8").strip(), digest)
            self.assertTrue(res.get("ok"))


class TestFS029RealSubprocessLifecycle(unittest.TestCase):
    """Defect 1 & Edge Cases 1, 2, 3, 7 verified with REAL spawned OS subprocesses."""

    def test_slow_quiet_child_startup_completes_without_timeout(self) -> None:
        port = _find_free_loopback_port()
        with tempfile.TemporaryDirectory() as td:
            log_file = Path(td) / "slow_boot.log"
            child_script = (
                "import http.server, sys, time\n"
                "time.sleep(1.5)\n"
                "print('INFO [model_runner.py] Graph capturing finished in 1 secs', flush=True)\n"
                "class H(http.server.BaseHTTPRequestHandler):\n"
                "    def do_GET(self):\n"
                "        self.send_response(200)\n"
                "        self.end_headers()\n"
                "        self.wfile.write(b'ok')\n"
                "    def log_message(self, *a): pass\n"
                f"http.server.HTTPServer(('127.0.0.1', {port}), H).serve_forever()\n"
            )
            with open(log_file, "w", encoding="utf-8") as lfp:
                proc = subprocess.Popen(
                    [sys.executable, "-c", child_script],
                    stdout=lfp,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            slot = colab_server.EngineProcessSlot(
                alias="qwen3.8-27b",
                hf_repo_id="Qwen/Qwen3.8-27B",
                checkpoint_target="/tmp/fake",
                port=port,
                host="127.0.0.1",
                process=proc,
                pid=proc.pid,
                pgid=os.getpgid(proc.pid),
                log_path=str(log_file),
            )
            try:
                t0 = time.monotonic()
                ok = colab_server._wait_for_vllm_slot_health(
                    host="127.0.0.1",
                    port=port,
                    process=proc,
                    poll_interval_sec=0.05,
                    log_path=str(log_file),
                    emit_progress=True,
                    progress_interval_sec=1.0,
                    engine_label="vllm",
                )
                elapsed = time.monotonic() - t0
                self.assertTrue(ok)
                self.assertGreaterEqual(elapsed, 1.4)
            finally:
                colab_server._terminate_slot_process_group(slot, timeout_sec=5.0, poll_vram=False)
                self.assertIsNotNone(proc.poll())

    def test_crashing_child_fails_fast_with_root_cause_and_cleans_grandchild(self) -> None:
        port = _find_free_loopback_port()
        with tempfile.TemporaryDirectory() as td:
            log_file = Path(td) / "crash_boot.log"
            gc_pid_file = Path(td) / "grandchild.pid"
            child_script = (
                "import pathlib, subprocess, sys, time\n"
                "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                f"pathlib.Path({str(gc_pid_file)!r}).write_text(str(gc.pid), encoding='utf-8')\n"
                "time.sleep(0.2)\n"
                "print('RuntimeError: CUDA error: cudaErrorUnsupportedPtxVersion on Blackwell runtime', flush=True)\n"
                "sys.exit(1)\n"
            )
            with open(log_file, "w", encoding="utf-8") as lfp:
                proc = subprocess.Popen(
                    [sys.executable, "-c", child_script],
                    stdout=lfp,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            slot = colab_server.EngineProcessSlot(
                alias="qwen3.8-27b",
                hf_repo_id="Qwen/Qwen3.8-27B",
                checkpoint_target="/tmp/fake",
                port=port,
                host="127.0.0.1",
                process=proc,
                pid=proc.pid,
                pgid=os.getpgid(proc.pid),
                log_path=str(log_file),
            )
            try:
                t0 = time.monotonic()
                with self.assertRaises(colab_server.VLLMStartupError) as ctx:
                    colab_server._wait_for_vllm_slot_health(
                        host="127.0.0.1",
                        port=port,
                        process=proc,
                        poll_interval_sec=0.05,
                        log_path=str(log_file),
                        engine_label="vllm",
                    )
                elapsed = time.monotonic() - t0
                # FS-029 §6 budget: <= 10.0s crash fail-fast (real target <= 2.0s)
                self.assertLess(elapsed, 2.0)
                self.assertEqual(ctx.exception.returncode, 1)
                self.assertIn("cudaErrorUnsupportedPtxVersion", str(ctx.exception))
            finally:
                colab_server._terminate_slot_process_group(slot, timeout_sec=5.0, poll_vram=False)
                if gc_pid_file.is_file():
                    gc_pid = int(gc_pid_file.read_text(encoding="utf-8").strip())
                    time.sleep(0.15)
                    self.assertFalse(_pid_exists(gc_pid), f"Grandchild pid {gc_pid} leaked after process-group teardown")

    def test_operator_cancel_event_aborts_boot_wait_immediately(self) -> None:
        port = _find_free_loopback_port()
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            start_new_session=True,
        )
        slot = colab_server.EngineProcessSlot(
            alias="qwen3.8-27b",
            hf_repo_id="Qwen/Qwen3.8-27B",
            checkpoint_target="/tmp/fake",
            port=port,
            host="127.0.0.1",
            process=proc,
            pid=proc.pid,
            pgid=os.getpgid(proc.pid),
        )
        cancel_ev = threading.Event()
        timer = threading.Timer(0.25, cancel_ev.set)
        timer.start()
        try:
            t0 = time.monotonic()
            with self.assertRaises(RuntimeError) as ctx:
                colab_server._wait_for_vllm_slot_health(
                    host="127.0.0.1",
                    port=port,
                    process=proc,
                    poll_interval_sec=0.05,
                    engine_label="vllm",
                    cancel_event=cancel_ev,
                )
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 1.5)
            self.assertIn("cancelled", str(ctx.exception).lower())
        finally:
            timer.cancel()
            colab_server._terminate_slot_process_group(slot, timeout_sec=5.0, poll_vram=False)
            self.assertIsNotNone(proc.poll())


class TestFS029RealLoopbackHTTP(unittest.TestCase):
    """Defects 2, 3, 4, 5 verified against REAL ThreadingHTTPServer instances on 127.0.0.1."""

    def test_cell4_warmup_and_multimodal_probe_slow_success_and_child_crash_abort(self) -> None:
        mode = {"behavior": "slow_ok"}

        class _SlowOrHangHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                b = mode["behavior"]
                if b == "slow_ok":
                    time.sleep(1.1)
                    body = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif b == "http_500":
                    body = json.dumps({"error": "cuda illegal memory access"}).encode("utf-8")
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif b == "hang_until_abort":
                    time.sleep(10.0)
                    try:
                        self.send_response(200)
                        self.end_headers()
                    except OSError:
                        pass

            def log_message(self, *args: Any) -> None:
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _SlowOrHangHandler)
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            # 1. Slow healthy response (> 1.0s) succeeds via both _post_loopback_warmup_json and _verify_slot_multimodal_readiness
            w_res = colab_server._post_loopback_warmup_json(
                port,
                "/v1/chat/completions",
                {"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "ping"}]},
                {"Content-Type": "application/json"},
            )
            self.assertEqual(w_res["choices"][0]["message"]["content"], "OK")

            mm_res = colab_server._verify_slot_multimodal_readiness("127.0.0.1", port, "qwen3.8-27b", engine="vllm")
            self.assertTrue(mm_res["ok"])
            self.assertTrue(mm_res["vision_verified"])

            # 2. HTTP 500 fails fast immediately
            mode["behavior"] = "http_500"
            with self.assertRaises(RuntimeError):
                colab_server._post_loopback_warmup_json(
                    port,
                    "/v1/chat/completions",
                    {"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "ping"}]},
                    {"Content-Type": "application/json"},
                )

            # 3. Backing child process crash aborts blocking read immediately (<= 2.0s) and surfaces log root cause
            mode["behavior"] = "hang_until_abort"
            with tempfile.TemporaryDirectory() as td:
                crash_log = Path(td) / "vllm_vision_crash.log"
                crash_log.write_text("RuntimeError: vision encoder CUDA OOM during image prefill\n", encoding="utf-8")
                dying_proc = subprocess.Popen([sys.executable, "-c", "import sys, time; time.sleep(0.25); sys.exit(1)"])
                try:
                    t0 = time.monotonic()
                    with self.assertRaises(RuntimeError) as ctx:
                        colab_server._verify_slot_multimodal_readiness(
                            "127.0.0.1",
                            port,
                            "qwen3.8-27b",
                            engine="vllm",
                            process=dying_proc,
                            log_path=str(crash_log),
                        )
                    self.assertLess(time.monotonic() - t0, 2.5)
                    self.assertIn("vision encoder CUDA OOM", str(ctx.exception))
                finally:
                    dying_proc.wait(timeout=5.0)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_proxy_streaming_no_read_cutoff_vision_proxy_and_client_disconnect_abort(self) -> None:
        upstream_aborted = threading.Event()
        prefill_started = threading.Event()
        mode = {"kind": "slow_sse"}

        class _MockEngineHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                if mode["kind"] == "slow_sse":
                    time.sleep(0.6)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    chunk1 = {"id": "c1", "choices": [{"index": 0, "delta": {"content": "hello "}, "finish_reason": None}]}
                    chunk2 = {"id": "c1", "choices": [{"index": 0, "delta": {"content": "world"}, "finish_reason": "stop"}]}
                    self.wfile.write(f"data: {json.dumps(chunk1)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    time.sleep(0.5)
                    self.wfile.write(f"data: {json.dumps(chunk2)}\n\n".encode("utf-8"))
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                elif mode["kind"] == "hang_prefill":
                    prefill_started.set()
                    # Detect peer close (SHUT_RDWR) via select/recv on request socket
                    self.connection.settimeout(0.05)
                    end_t = time.monotonic() + 5.0
                    while time.monotonic() < end_t:
                        try:
                            data = self.connection.recv(1)
                            if data == b"":
                                upstream_aborted.set()
                                return
                        except socket.timeout:
                            continue
                        except OSError:
                            upstream_aborted.set()
                            return

            def log_message(self, *args: Any) -> None:
                pass

        up_srv = ThreadingHTTPServer(("127.0.0.1", 0), _MockEngineHandler)
        up_port = int(up_srv.server_address[1])
        threading.Thread(target=up_srv.serve_forever, daemon=True).start()

        # Supervisor Port-8000 server wired to upstream slot
        slot = colab_server.EngineProcessSlot(
            alias="qwen3.8-27b",
            hf_repo_id="Qwen/Qwen3.8-27B",
            checkpoint_target="/tmp/fake",
            port=up_port,
            host="127.0.0.1",
            engine="llama.cpp",
            healthy=True,
            resolved_flags={"vision": True, "max_model_len": 32768},
        )
        engine = colab_server.BatchedQwen35ServingEngine(
            total_vram_gb=39.5,
            initial_vllm_slot=slot,
            gpu_tier="A100",
            catalog_payload=_make_local_v2_catalog(),
        )
        sup_srv = colab_server.create_openai_http_server(engine, host="127.0.0.1", port=0, bearer_token="sk-fs029-test")
        sup_port = int(sup_srv.server_address[1])
        threading.Thread(target=sup_srv.serve_forever, daemon=True).start()

        vis_proxy = plato_vision.LocalVisionTransportProxy(
            f"http://127.0.0.1:{sup_port}/v1",
            api_key="sk-fs029-test",
            vision_enabled=True,
        )
        vis_proxy.start()
        try:
            self.assertIsNone(vis_proxy.timeout_sec)
            # 1. Slow SSE turn passes through LocalVisionTransportProxy -> Port-8000 Supervisor -> Engine cleanly
            req = urllib.request.Request(
                f"{vis_proxy.base_url}/chat/completions",
                data=json.dumps({
                    "model": "qwen3.8-27b",
                    "messages": [{"role": "user", "content": "hi"}],
                    "stream": True,
                }).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": "Bearer sk-fs029-test"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                raw_sse = resp.read().decode("utf-8")
            self.assertIn("hello ", raw_sse)
            self.assertIn("world", raw_sse)
            self.assertIn("[DONE]", raw_sse)

            # 2. Immediate Esc / client socket close aborts upstream prefill within <= 0.6s
            mode["kind"] = "hang_prefill"
            raw_client = socket.create_connection(("127.0.0.1", sup_port), timeout=5.0)
            body_bytes = json.dumps({
                "model": "qwen3.8-27b",
                "messages": [{"role": "user", "content": "long prefill"}],
                "stream": True,
            }).encode("utf-8")
            raw_http = (
                f"POST /v1/chat/completions HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{sup_port}\r\n"
                f"Authorization: Bearer sk-fs029-test\r\n"
                f"Content-Type: application/json\r\n"
                f"Content-Length: {len(body_bytes)}\r\n"
                f"\r\n"
            ).encode("utf-8") + body_bytes
            raw_client.sendall(raw_http)
            self.assertTrue(prefill_started.wait(timeout=3.0), "Upstream prefill did not start")
            t_close = time.monotonic()
            raw_client.close()
            self.assertTrue(upstream_aborted.wait(timeout=1.0), "Client disconnect did not abort upstream socket")
            self.assertLess(time.monotonic() - t_close, 0.8)
        finally:
            vis_proxy.close()
            sup_srv.shutdown()
            sup_srv.server_close()
            up_srv.shutdown()
            up_srv.server_close()
            engine.close()

    def test_async_model_switch_and_async_stack_load_progression_and_fail_fast(self) -> None:
        cat = _make_local_v2_catalog()
        spawn_delay = {"sec": 0.45, "fail_next": False}

        def _slow_spawner(**kw: Any) -> colab_server.EngineProcessSlot:
            time.sleep(spawn_delay["sec"])
            if spawn_delay["fail_next"]:
                raise RuntimeError("Simulated CUDA OOM during async boot")
            return colab_server.EngineProcessSlot(
                alias=str(kw["model_alias"]),
                hf_repo_id=str(kw["hf_repo_id"]),
                checkpoint_target=str(kw["checkpoint_target"]),
                port=int(kw["port"]),
                host="127.0.0.1",
                engine="vllm",
                precision=str(kw.get("precision") or "Q4"),
                weights_gb=float(kw.get("weights_gb") or 4.7),
                healthy=True,
                max_model_len=32768,
                active_context_length=32768,
            )

        init_slot = colab_server.EngineProcessSlot(
            alias="qwen-4b",
            hf_repo_id="Qwen/Qwen3-4B-AWQ",
            checkpoint_target="/tmp/fake-4b",
            port=59001,
            host="127.0.0.1",
            engine="vllm",
            precision="Q4",
            weights_gb=2.2,
            healthy=True,
        )
        engine = colab_server.BatchedQwen35ServingEngine(
            total_vram_gb=39.5,
            free_vram_gb=39.0,
            gpu_tier="A100",
            compute_capability=(8, 0),
            initial_vllm_slot=init_slot,
            vllm_spawner=_slow_spawner,
            llama_spawner=_slow_spawner,
            catalog_payload=cat,
        )
        srv = colab_server.create_openai_http_server(engine, host="127.0.0.1", port=0, bearer_token="sk-async-test")
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base_v1 = f"http://127.0.0.1:{port}/v1"

        try:
            # 1. _attempt_inplace_endpoint_model_switch -> HTTP 202 -> live /switch-status -> succeeded
            ok_sw, err_sw = pcs._attempt_inplace_endpoint_model_switch(
                base_v1,
                "qwen-9b",
                bearer_token="sk-async-test",
                poll_interval_sec=0.08,
            )
            self.assertTrue(ok_sw, err_sw)
            self.assertEqual(engine.active_model_alias, "qwen-9b")

            # 2. _attempt_inplace_endpoint_stack_load -> HTTP 202 -> live /switch-status -> succeeded
            ok_st, err_st = pcs._attempt_inplace_endpoint_stack_load(
                base_v1,
                [
                    {"alias": "qwen-4b", "agent_count": 1, "precision": "Q4"},
                    {"alias": "qwen-8b", "agent_count": 1, "precision": "Q4"},
                ],
                stack_preset="custom",
                bearer_token="sk-async-test",
                poll_interval_sec=0.08,
            )
            self.assertTrue(ok_st, err_st)
            self.assertEqual(sorted(engine.loaded_models.keys()), ["qwen-4b", "qwen-8b"])

            # 3. Double-launch race guard: second async stack load while first is running returns HTTP 409
            spawn_delay["sec"] = 0.6
            r1 = engine.start_load_model_stack_async(
                [{"alias": "qwen-9b", "agent_count": 1, "precision": "Q4"}],
            )
            self.assertEqual(r1["http_status"], 202)
            r2 = engine.start_load_model_stack_async(
                [{"alias": "qwen-4b", "agent_count": 1, "precision": "Q4"}],
            )
            self.assertEqual(r2["http_status"], 409)
            self.assertEqual(r2["code"], "switch_in_progress")
            ok_wait, err_wait = pcs._poll_remote_switch_status(
                base_v1,
                {"Authorization": "Bearer sk-async-test"},
                target_label="qwen-9b",
                poll_interval_sec=0.08,
            )
            self.assertTrue(ok_wait, err_wait)

            # 4. PlatoSession.switch_model & configure_stack in isolated PLATODOOM_HOME
            spawn_delay["sec"] = 0.25
            with tempfile.TemporaryDirectory() as td:
                plato_home = Path(td) / "plato_home"
                ws_dir = Path(td) / "ws"
                ws_dir.mkdir(parents=True, exist_ok=True)
                with mock.patch.dict(
                    os.environ,
                    {
                        "PLATODOOM_HOME": str(plato_home),
                        "PLATODOOM_CONFIG_DIR": str(plato_home),
                        "PLATODOOM_RESPONSE_CACHE": "0",
                    },
                    clear=False,
                ):
                    sess = plato_session.PlatoSession(
                        workspace_dir=ws_dir,
                        model_alias="qwen-9b",
                        gpu_tier="A100",
                        endpoint_url=base_v1,
                        bearer_token="sk-async-test",
                        explicit_endpoint_requested=True,
                        auto_provision=False,
                    )
                    # Override default poll interval just for test speed
                    orig_poll = sess._poll_inflight_model_switch

                    def _fast_poll(bu, ta, bearer_token=None, **kw):
                        kw.setdefault("poll_interval_sec", 0.08)
                        return orig_poll(bu, ta, bearer_token=bearer_token, **kw)

                    with mock.patch.object(sess, "_poll_inflight_model_switch", side_effect=_fast_poll):
                        sw_res = sess.switch_model("qwen-8b")
                        self.assertTrue(sw_res.get("ok"), sw_res)
                        self.assertEqual(sess.active_model, "qwen-8b")

                        st_res = sess.configure_stack("light")
                        self.assertTrue(st_res.get("ok"), st_res)

                    # 5. Remote failure fails fast immediately with verbatim diagnostic
                    spawn_delay["fail_next"] = True
                    with mock.patch.object(sess, "_poll_inflight_model_switch", side_effect=_fast_poll):
                        with self.assertRaises(RuntimeError) as f_ctx:
                            sess.switch_model("qwen-4b")
                        self.assertIn("Simulated CUDA OOM during async boot", str(f_ctx.exception))
        finally:
            srv.shutdown()
            srv.server_close()
            engine.close()

    def test_poller_fails_fast_when_remote_server_dies_or_daemon_exits_mid_switch(self) -> None:
        polls = {"n": 0}
        srv_holder: Dict[str, Any] = {}

        class _DyingStatusHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                polls["n"] += 1
                body = json.dumps({"status": "running", "stage": "booting_vllm", "elapsed_sec": polls["n"] * 1.0}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                if polls["n"] >= 2:
                    def _kill_srv() -> None:
                        srv_holder["srv"].shutdown()
                        srv_holder["srv"].server_close()

                    threading.Thread(target=_kill_srv, daemon=True).start()

            def log_message(self, *args: Any) -> None:
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _DyingStatusHandler)
        srv_holder["srv"] = srv
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            # 1. Server shuts down after 2 healthy running polls -> fails fast via max_consecutive_unreachable=3
            ok, err = pcs._poll_remote_switch_status(
                f"http://127.0.0.1:{port}/v1",
                {"Authorization": "Bearer sk-test"},
                target_label="qwen3.8-27b",
                poll_interval_sec=0.05,
                max_consecutive_unreachable=3,
            )
            self.assertFalse(ok)
            self.assertIn("unreachable", err.lower())
            self.assertGreaterEqual(polls["n"], 2)

            # 2. Dead local daemon predicate fails fast on the very first unreachable poll
            ok2, err2 = pcs._poll_remote_switch_status(
                f"http://127.0.0.1:{port}/v1",
                {"Authorization": "Bearer sk-test"},
                target_label="qwen3.8-27b",
                poll_interval_sec=0.05,
                max_consecutive_unreachable=10,
                daemon_alive_fn=lambda: False,
            )
            self.assertFalse(ok2)
            self.assertIn("daemon terminated", err2.lower())
        finally:
            try:
                srv.shutdown()
            except Exception:
                pass
            srv.server_close()

    def test_generated_cell6_cloudflare_524_and_ngrok_3004_fallback_vs_real_failure(self) -> None:
        tunnel_mode = {"chat_status": 524, "chat_body": "Cloudflare 524 origin timeout"}
        loopback_hits = {"health": 0, "chat": 0}

        class _TunnelGatewayHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/health":
                    body = json.dumps({"status": "ok", "engine": "llama.cpp", "memory_placement": "hybrid_gpu_cpu_offload"}).encode("utf-8")
                    self.send_response(200)
                elif self.path == "/v1/models":
                    body = json.dumps({"object": "list", "data": [{"id": "qwen3.8-27b", "root": "Qwen/Qwen3.8-27B", "vision": False}]}).encode("utf-8")
                    self.send_response(200)
                else:
                    body = b"{}"
                    self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                body = tunnel_mode["chat_body"].encode("utf-8")
                self.send_response(int(tunnel_mode["chat_status"]))
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        class _LocalSupervisorHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/health":
                    loopback_hits["health"] += 1
                    body = json.dumps({"status": "ok", "engine": "llama.cpp"}).encode("utf-8")
                    self.send_response(200)
                else:
                    body = b"{}"
                    self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                loopback_hits["chat"] += 1
                body = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        tun_srv = ThreadingHTTPServer(("127.0.0.1", 0), _TunnelGatewayHandler)
        tun_port = int(tun_srv.server_address[1])
        loc_srv = ThreadingHTTPServer(("127.0.0.1", 0), _LocalSupervisorHandler)
        loc_port = int(loc_srv.server_address[1])
        threading.Thread(target=tun_srv.serve_forever, daemon=True).start()
        threading.Thread(target=loc_srv.serve_forever, daemon=True).start()

        try:
            cell6_src = pcs._build_cell6_verification_code(env_bootstrap="")
            unassign_calls: List[Tuple[str, str]] = []

            def _run_cell6() -> Dict[str, Any]:
                ns: Dict[str, Any] = {
                    "public_url": f"http://127.0.0.1:{tun_port}/v1",
                    "ACTIVE_MODEL_ALIAS": "qwen3.8-27b",
                    "_colab_fail_and_unassign": lambda stage, reason: unassign_calls.append((stage, reason)),
                }
                with mock.patch.dict(
                    os.environ,
                    {
                        "SANDCASTLE_HEADLESS_SERVING": "1",
                        "PLATODOOM_TUNNEL_TOKEN": "sk-cell6-test",
                        "PLATODOOM_CELL6_LOOPBACK_URL": f"http://127.0.0.1:{loc_port}/v1",
                        "PLATODOOM_CELL6_FORCE_PUBLIC_TARGET": "1",
                    },
                    clear=False,
                ):
                    exec(compile(cell6_src, "<cell6_fs029_test>", "exec"), ns)
                return ns

            # 1. Cloudflare HTTP 524 falls back cleanly to local loopback with 0 unassign calls
            ns_524 = _run_cell6()
            self.assertEqual(unassign_calls, [])
            self.assertTrue(ns_524["verified_info"]["ok"])
            self.assertEqual(loopback_hits["health"], 1)
            self.assertEqual(loopback_hits["chat"], 1)

            # 2. ngrok HTTP 503 ERR_NGROK_3004 falls back cleanly to local loopback with 0 unassign calls
            tunnel_mode["chat_status"] = 503
            tunnel_mode["chat_body"] = "ERR_NGROK_3004 upstream response timeout"
            ns_ngrok = _run_cell6()
            self.assertEqual(unassign_calls, [])
            self.assertTrue(ns_ngrok["verified_info"]["ok"])
            self.assertEqual(loopback_hits["chat"], 2)

            # 3. Genuine HTTP 500 error MUST fail and trigger _colab_fail_and_unassign immediately
            tunnel_mode["chat_status"] = 500
            tunnel_mode["chat_body"] = "Internal CUDA error"
            with self.assertRaises(RuntimeError):
                _run_cell6()
            self.assertEqual(len(unassign_calls), 1)
            self.assertEqual(unassign_calls[0][0], "cell6")
        finally:
            tun_srv.shutdown()
            tun_srv.server_close()
            loc_srv.shutdown()
            loc_srv.server_close()

    def test_open_http_request_none_timeout_and_fast_warm_discovery(self) -> None:
        class _ProbeHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/v1/models":
                    body = json.dumps({
                        "object": "list",
                        "data": [{"id": "qwen3.8-27b", "root": "Qwen/Qwen3.8-27B", "engine": "llama.cpp"}],
                    }).encode("utf-8")
                    self.send_response(200)
                else:
                    body = json.dumps({"status": "ok"}).encode("utf-8")
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                time.sleep(0.8)
                body = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _ProbeHandler)
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            # 1. Direct _open_http_request(timeout=None) succeeds cleanly via pooled httpx without TypeError
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                data=json.dumps({"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with api_client._open_http_request(req, timeout=None) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["choices"][0]["message"]["content"], "OK")

            # 2. Warm discovery stays fast (<= 1.0s) while verify_inference defaults inference_timeout_sec=None
            t0 = time.monotonic()
            warm = api_client.probe_colab_qwen_endpoint(
                f"http://127.0.0.1:{port}/v1",
                timeout_sec=0.65,
                verify_inference=False,
                expected_model="qwen3.8-27b",
            )
            self.assertTrue(warm["online"])
            self.assertLess(time.monotonic() - t0, 1.0)

            inf_probe = api_client.probe_colab_qwen_endpoint(
                f"http://127.0.0.1:{port}/v1",
                timeout_sec=0.65,
                verify_inference=True,
                expected_model="qwen3.8-27b",
            )
            self.assertTrue(inf_probe["online"])
            self.assertTrue(inf_probe["inference_verified"])

            # 3. _open_swarm_http_request(timeout=None) also succeeds cleanly
            swarm_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                data=json.dumps({"model": "qwen3.8-27b", "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with plato_swarm._open_swarm_http_request(swarm_req, timeout=None) as sresp:
                self.assertEqual(sresp.status, 200)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_standby_provisioner_defaults_to_zero_wall_clock_max_wait(self) -> None:
        captured: Dict[str, Any] = {}

        def _fake_ensure(**kwargs: Any) -> Dict[str, Any]:
            captured.update(kwargs)
            return {"endpoint_url": "https://standby.ngrok-free.app/v1", "status": "Online"}

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(pcs, "ensure_colab_serving_endpoint", side_effect=_fake_ensure):
                res = plato_standby.provision_standby_small_instance(
                    "qwen-4b",
                    gpu_tier="T4",
                    workspace_dir=td,
                )
        self.assertEqual(res["status"], "Online")
        self.assertIsNone(captured["max_wait_sec"])
        self.assertEqual(captured["timeout_sec"], 5.0)

    def test_swarm_load_stack_uses_async_202_and_polls_switch_status(self) -> None:
        cat = _make_local_v2_catalog()
        seen_async_flag = {"val": None}

        class _TinyChatBackend(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                ln = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(ln) if ln > 0 else b""
                body = json.dumps({
                    "id": "chatcmpl-swarm",
                    "object": "chat.completion",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": "OK"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        chat_srv = ThreadingHTTPServer(("127.0.0.1", 0), _TinyChatBackend)
        chat_port = int(chat_srv.server_address[1])
        threading.Thread(target=chat_srv.serve_forever, daemon=True).start()

        def _slow_spawner(**kw: Any) -> colab_server.EngineProcessSlot:
            time.sleep(0.25)
            return colab_server.EngineProcessSlot(
                alias=str(kw["model_alias"]),
                hf_repo_id=str(kw["hf_repo_id"]),
                checkpoint_target=str(kw["checkpoint_target"]),
                port=chat_port,
                host="127.0.0.1",
                engine="vllm",
                precision=str(kw.get("precision") or "Q4"),
                weights_gb=float(kw.get("weights_gb") or 2.2),
                healthy=True,
            )

        engine = colab_server.BatchedQwen35ServingEngine(
            total_vram_gb=39.5,
            free_vram_gb=39.0,
            gpu_tier="A100",
            compute_capability=(8, 0),
            vllm_spawner=_slow_spawner,
            llama_spawner=_slow_spawner,
            catalog_payload=cat,
        )
        orig_start = engine.start_load_model_stack_async

        def _spy_start(*args: Any, **kwargs: Any) -> Dict[str, Any]:
            seen_async_flag["val"] = True
            return orig_start(*args, **kwargs)

        engine.start_load_model_stack_async = _spy_start  # type: ignore[method-assign]
        srv = colab_server.create_openai_http_server(engine, host="127.0.0.1", port=0, bearer_token="sk-swarm-test")
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as td:
                plato_home = Path(td) / "plato_home"
                ws_dir = Path(td) / "ws"
                ws_dir.mkdir(parents=True, exist_ok=True)
                orig_poll = pcs._poll_remote_switch_status

                def _fast_poll(*args: Any, **kwargs: Any) -> Tuple[bool, str]:
                    kwargs.setdefault("poll_interval_sec", 0.05)
                    return orig_poll(*args, **kwargs)

                test_env = {
                    **os.environ,
                    "PLATODOOM_HOME": str(plato_home),
                    "PLATODOOM_CONFIG_DIR": str(plato_home),
                    "PLATODOOM_RESPONSE_CACHE": "0",
                }
                with mock.patch.object(pcs, "_poll_remote_switch_status", side_effect=_fast_poll), mock.patch.object(
                    plato_session.PlatoSession,
                    "run_turn",
                    return_value={"ok": True, "reply": "OK", "text": "OK"},
                ):
                    out = plato_swarm.run_single_gpu_multi_model_agents(
                        model_allocations={"qwen-4b": 1},
                        prompts_by_model_or_agent={"qwen-4b": ["smoke check"]},
                        workspace_dir=ws_dir,
                        gpu_tier="A100",
                        endpoint_url=f"http://127.0.0.1:{port}/v1",
                        bearer_token="sk-swarm-test",
                        auto_provision=False,
                        use_cache=False,
                        env=test_env,
                    )
                self.assertTrue(seen_async_flag["val"], "run_single_gpu_multi_model_agents did not invoke async /v1/internal/load-stack")
                self.assertEqual(engine.active_model_alias, "qwen-4b")
                self.assertTrue(out.get("endpoint_reachable"))
        finally:
            srv.shutdown()
            srv.server_close()
            chat_srv.shutdown()
            chat_srv.server_close()
            engine.close()


if __name__ == "__main__":
    unittest.main()
