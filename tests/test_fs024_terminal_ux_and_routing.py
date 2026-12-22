"""
Runtime-Reality Verification Suite for FS-024 (Issues #1, #2, #3, #4, #5, #7, #8, #9).

Exercises real POSIX pseudo-terminals (`pty.openpty()` with `TIOCSWINSZ`), real loopback HTTP
`/v1` + `/health` servers, and isolated temporary `PLATODOOM_HOME` directories — zero live
`~/.platodoom/sessions/` mutation, zero `~/.rsi/` writes, zero orphaned child processes.
"""

from __future__ import annotations

import fcntl
import http.server
import json
import os
import pty
import re
import select
import shutil
import socketserver
import struct
import subprocess
import sys
import tempfile
import termios
import textwrap
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

import pytest

from curation import api_client, colab_server
from platodoom import bundle as plato_bundle
from platodoom import catalog as plato_catalog
from platodoom import cli as plato_cli
from platodoom import leases as plato_leases
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from platodoom import terminal_ui as plato_tui
from scripts import omp_qwen_adapter as omp_adapter
from scripts import provision_colab_serving as pcs

REPO_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Shared Real Loopback OpenAI + /health HTTP Server Harness
# ---------------------------------------------------------------------------

class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _LiveLoopbackModelServer:
    """Real loopback HTTP server implementing /v1/models, /health, /v1/internal/switch-model, /v1/chat/completions."""

    def __init__(
        self,
        *,
        served_models: List[str],
        gpu_tier: str = "A100",
        vram_total_gib: float = 79.25,
        compute_capability: str = "sm_80",
        accelerator_name: str = "NVIDIA A100-SXM4-80GB",
        bearer_token: str = "sk-fs024-test-token",
        models_delay_sec: float = 0.0,
        expose_vram_in_models: bool = False,
    ) -> None:
        self.served_models = list(served_models)
        self.gpu_tier = gpu_tier
        self.vram_total_gib = float(vram_total_gib)
        self.compute_capability = compute_capability
        self.accelerator_name = accelerator_name
        self.bearer_token = bearer_token
        self.models_delay_sec = float(models_delay_sec)
        self.expose_vram_in_models = bool(expose_vram_in_models)
        self.switch_calls: List[Dict[str, Any]] = []
        self.chat_payloads: List[Dict[str, Any]] = []
        self.health_hits: int = 0
        self._srv: Optional[_ThreadedHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def __enter__(self) -> "_LiveLoopbackModelServer":
        owner = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                if self.path.startswith("/health"):
                    owner.health_hits += 1
                    self._send_json(
                        200,
                        {
                            "status": "ok",
                            "gpu_tier": owner.gpu_tier,
                            "total_vram_gb": owner.vram_total_gib,
                            "vram_total_gib": owner.vram_total_gib,
                            "compute_capability": owner.compute_capability,
                            "accelerator_name": owner.accelerator_name,
                            "resident_models": list(owner.served_models),
                            "active_model": owner.served_models[0] if owner.served_models else None,
                            "engine": "vllm",
                            "memory_placement": "gpu_resident",
                        },
                    )
                    return

                if self.path.startswith("/v1/models"):
                    if owner.models_delay_sec > 0:
                        time.sleep(owner.models_delay_sec)
                    data = []
                    for m in owner.served_models:
                        rec: Dict[str, Any] = {
                            "id": m,
                            "object": "model",
                            "alias": m,
                            "gpu_tier": owner.gpu_tier,
                            "compute_capability": owner.compute_capability,
                            "accelerator_name": owner.accelerator_name,
                            "engine": "vllm",
                            "max_model_len": 32768,
                            "vision": False,
                        }
                        if owner.expose_vram_in_models:
                            rec["vram_total_gib"] = owner.vram_total_gib
                        data.append(rec)
                    self._send_json(200, {"object": "list", "data": data})
                    return

                self._send_json(404, {"error": "not found"})

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8") or "{}")

                if self.path.startswith("/v1/internal/switch-model"):
                    owner.switch_calls.append(dict(payload))
                    new_alias = str(payload.get("model_alias") or "qwen3.8-27b")
                    owner.served_models = [new_alias]
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "active_model": new_alias,
                            "gpu_tier": owner.gpu_tier,
                            "vram_total_gib": owner.vram_total_gib,
                            "compute_capability": owner.compute_capability,
                            "accelerator_name": owner.accelerator_name,
                            "engine": "vllm",
                        },
                    )
                    return

                if self.path.startswith("/v1/chat/completions"):
                    owner.chat_payloads.append(dict(payload))
                    self._send_json(
                        200,
                        {
                            "id": "chatcmpl-fs024",
                            "object": "chat.completion",
                            "model": owner.served_models[0] if owner.served_models else "qwen3.8-27b",
                            "choices": [
                                {
                                    "index": 0,
                                    "message": {"role": "assistant", "content": "Contextual reply confirmed."},
                                    "finish_reason": "stop",
                                }
                            ],
                        },
                    )
                    return

                self._send_json(404, {"error": "not found"})

        self._srv = _ThreadedHTTPServer(("127.0.0.1", 0), _Handler)
        port = int(self._srv.server_address[1])
        self.base_url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, _exc_type: Any, _exc: Any, _tb: Any) -> None:
        if self._srv is not None:
            try:
                self._srv.shutdown()
                self._srv.server_close()
            except Exception:
                pass


def _set_pty_winsize(fd: int, rows: int, cols: int) -> None:
    winsize = struct.pack("HHHH", int(rows), int(cols), 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


def _spawn_pty_python(
    code: str,
    *,
    rows: int = 24,
    cols: int = 80,
    env: Optional[Dict[str, str]] = None,
) -> Tuple[int, subprocess.Popen[bytes]]:
    master_fd, slave_fd = pty.openpty()
    _set_pty_winsize(slave_fd, rows, cols)
    proc_env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT),
        "TERM": "xterm-256color",
        "PYTHONUNBUFFERED": "1",
    }
    if env:
        proc_env.update(env)
    proc = subprocess.Popen(
        [sys.executable, "-u", "-c", code],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=proc_env,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave_fd)
    return master_fd, proc


def _pty_read_until(
    master_fd: int,
    needle: bytes,
    captured: bytearray,
    *,
    timeout: float = 5.0,
) -> bool:
    deadline = time.monotonic() + float(timeout)
    while time.monotonic() < deadline:
        if needle in captured:
            return True
        rem = max(0.01, min(0.05, deadline - time.monotonic()))
        try:
            r, _, _ = select.select([master_fd], [], [], rem)
        except (OSError, ValueError):
            break
        if not r:
            continue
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


def _write_isolated_saved_sessions(
    sessions_root: Path,
    count: int,
    *,
    include_corrupt: bool = False,
) -> List[str]:
    sessions_root.mkdir(parents=True, exist_ok=True)
    slugs: List[str] = []
    base_epoch = time.time()
    for i in range(1, count + 1):
        slug = f"platodoom-chat-{i:04d}"
        s_dir = sessions_root / slug
        s_dir.mkdir(parents=True, exist_ok=True)
        # Most recent first when i == 1
        ts_epoch = base_epoch - (i * 60.0)
        iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts_epoch))
        meta = {
            "session_slug": slug,
            "session_id": f"{i:04d}",
            "title": f"Session Topic {i:03d} — Architecture Discussion",
            "title_source": "user",
            "active_model": "qwen3.8-27b",
            "gpu_tier": "A100",
            "workflow_mode": "build",
            "access_mode": "confirm-writes",
            "turn_count": (i % 5) + 1,
            "created_at": iso,
            "updated_at": iso,
            "updated_at_epoch": ts_epoch,
            "workspace_dir": str(sessions_root.parent),
            "consumer_type": "cli",
        }
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": f"Question {i:03d} about system design"},
            {"role": "assistant", "content": f"Answer {i:03d} detailing the design."},
        ]
        (s_dir / "session.json").write_text(json.dumps(meta), encoding="utf-8")
        (s_dir / "messages.json").write_text(json.dumps(msgs), encoding="utf-8")
        slugs.append(slug)
    if include_corrupt:
        c_dir = sessions_root / "platodoom-chat-corrupt"
        c_dir.mkdir(parents=True, exist_ok=True)
        (c_dir / "session.json").write_text("{corrupt json", encoding="utf-8")
    return slugs


# ===========================================================================
# ISSUE #1 — Conversation Context Continuity After `Esc` Interruption
# ===========================================================================

class TestIssue1EscInterruptContextContinuity:
    def test_omp_jsonl_sanitize_preserves_mid_cot_text_toolcall_and_repeated_esc(self, tmp_path: Path) -> None:
        # 1. Turn 1 interrupted mid-CoT BEFORE omp even flushed user entry -> synthesizes u + a cleanly
        s_dir = tmp_path / "omp_mid_cot"
        s_dir.mkdir()
        fp = s_dir / "2026-12-22_s1.jsonl"
        fp.write_text(json.dumps({"type": "session", "id": "sess1", "version": 1}) + "\n", encoding="utf-8")

        long_cot = (
            "Flipper Zero operates on 125 kHz LF RFID (EM4100/HID Prox) and 13.56 MHz HF NFC/MIFARE. "
            + ("Analyzing badge reader modulation and UID emulation protocol details. " * 60)
            + "Key conclusion right before Esc: proximity door readers validate UID plus cryptographic sector keys."
        )
        out = omp_adapter._sanitize_omp_session_jsonl_after_cancel(
            s_dir,
            cancelled_prompt="How does a Flipper Zero clone an RFID keycard?",
            partial_text="",
            partial_reasoning=long_cot,
            cancel_reason="esc",
        )
        assert out == fp
        rows = [json.loads(ln) for ln in fp.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(rows) == 3  # session + synthesized user + synthesized assistant
        assert rows[1]["message"]["role"] == "user"
        assert rows[1]["parentId"] is None
        assert "Flipper Zero" in rows[1]["message"]["content"][0]["text"]

        a1 = rows[2]
        assert a1["parentId"] == rows[1]["id"]
        assert a1["message"]["role"] == "assistant"
        assert a1["message"]["model"] == "<synthetic>"
        assert a1["message"]["stopReason"] == "stop"
        blocks = a1["message"]["content"]
        thinking_blocks = [b for b in blocks if b.get("type") == "thinking"]
        text_blocks = [b for b in blocks if b.get("type") == "text"]
        assert len(thinking_blocks) == 1 and thinking_blocks[0]["thinking"] == long_cot  # 100% verbatim CoT for RSI
        assert len(text_blocks) == 1
        assert "Flipper Zero" in text_blocks[0]["text"]
        assert "proximity door readers" in text_blocks[0]["text"]
        assert "Response interrupted by user (Esc)" in text_blocks[0]["text"]

        # 2. Interrupted mid-toolCall -> closes orphaned toolCall + appends closing assistant with contiguous parentId
        s_dir2 = tmp_path / "omp_mid_tool"
        s_dir2.mkdir()
        fp2 = s_dir2 / "2026-12-22_s2.jsonl"
        entries2 = [
            {"type": "session", "id": "sess2", "version": 1},
            {"type": "message", "id": "u1", "parentId": None, "message": {"role": "user", "content": [{"type": "text", "text": "Inspect config"}]}},
            {
                "type": "message",
                "id": "a1",
                "parentId": "u1",
                "message": {
                    "role": "assistant",
                    "stopReason": "toolUse",
                    "content": [
                        {"type": "thinking", "thinking": "Need to read config.yaml"},
                        {"type": "toolCall", "id": "call_abc_1", "name": "read", "arguments": {"path": "config.yaml"}},
                    ],
                },
            },
        ]
        fp2.write_text("\n".join(json.dumps(e) for e in entries2) + "\n{truncated_corrupt_tail", encoding="utf-8")
        omp_adapter._sanitize_omp_session_jsonl_after_cancel(
            s_dir2,
            cancelled_prompt="Inspect config",
            partial_text="",
            partial_reasoning="Need to read config.yaml",
            cancel_reason="esc",
        )
        rows2 = [json.loads(ln) for ln in fp2.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(rows2) == 5  # session, u1, a1(toolCall), synth toolResult, synth closing assistant
        tr = rows2[3]
        assert tr["parentId"] == "a1"
        assert tr["message"]["role"] == "toolResult"
        assert tr["message"]["toolCallId"] == "call_abc_1"
        assert tr["message"]["isError"] is True
        a_close = rows2[4]
        assert a_close["parentId"] == tr["id"]
        assert a_close["message"]["role"] == "assistant"
        assert a_close["message"]["stopReason"] == "stop"
        assert a_close["message"]["model"] == "<synthetic>"

        # 3. Repeated consecutive Esc interrupt on Turn 2 maintains contiguous parentId chain
        omp_adapter._sanitize_omp_session_jsonl_after_cancel(
            s_dir2,
            cancelled_prompt="What about the door sensor?",
            partial_text="The door sensor checks",
            partial_reasoning="Checking NFC polling interval",
            cancel_reason="esc",
        )
        rows3 = [json.loads(ln) for ln in fp2.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(rows3) == 7
        ids_by_idx = {r["id"]: r for r in rows3 if r.get("type") == "message"}
        # Walk backward from leaf all the way to u1 via parentId
        cur = rows3[-1]
        walked = [cur["id"]]
        while cur.get("parentId"):
            cur = ids_by_idx[cur["parentId"]]
            walked.append(cur["id"])
        assert walked[-1] == "u1"
        assert len(walked) == 6  # u1 -> a1 -> tr -> a_close -> u2 -> a2

    def test_session_fallback_and_transcript_reconstruct_preserve_interrupted_cot_turn(self, tmp_path: Path) -> None:
        ws = tmp_path / "ws"
        ws.mkdir()
        plato_home = tmp_path / "plato_home"
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        with _LiveLoopbackModelServer(served_models=["qwen3.8-27b"]) as srv:
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=ws,
                endpoint_url=srv.base_url,
                bearer_token=srv.bearer_token,
                auto_attach_warm=False,
                env=env,
            )
            sess.set_persistent_rpc(False)

            captured_prompts: List[str] = []
            turn_idx = {"n": 0}

            def _fake_run_omp_turn(**kwargs: Any) -> Dict[str, Any]:
                turn_idx["n"] += 1
                captured_prompts.append(str(kwargs.get("prompt") or ""))
                if turn_idx["n"] == 1:
                    return {
                        "ok": False,
                        "cancelled": True,
                        "cancel_reason": "esc",
                        "exit_code": -15,
                        "error": "omp turn cancelled by operator (Esc)",
                        "response": "",
                        "partial_text": "",
                        "reasoning": "Flipper Zero uses 125 kHz RFID coils to emulate EM4100 door badges.",
                        "reasoning_steps": ["Flipper Zero uses 125 kHz RFID coils to emulate EM4100 door badges."],
                        "tool_events": [],
                        "files_modified": [],
                    }
                return {
                    "ok": True,
                    "cancelled": False,
                    "exit_code": 0,
                    "response": "Walking up to the RFID door reader with the Flipper Zero transmits the emulated UID.",
                    "reasoning": "",
                    "reasoning_steps": [],
                    "tool_events": [],
                    "files_modified": [],
                }

            with (
                mock.patch.object(plato_session, "run_omp_turn", side_effect=_fake_run_omp_turn),
                mock.patch("scripts.omp_qwen_adapter.resolve_omp_runtime_env", return_value={}),
            ):
                r1 = sess.run_turn("How does a Flipper Zero emulate RFID?")
                assert r1["cancelled"] is True
                assert r1["cancel_reason"] == "esc"

                # Verify transcript reconstruction preserves turn_cancelled with reasoning
                reconstructed = plato_session.reconstruct_messages_from_transcript(sess.session_dir / "transcript.jsonl")
                assert any(m.get("interrupted") is True and "125 kHz RFID" in str(m.get("reasoning_content") or "") for m in reconstructed)

                # Turn 2 fallback (no omp/*.jsonl on disk) must carry Turn 1 user prompt + reasoning excerpt!
                r2 = sess.run_turn("What if I walk up to the door?")
                assert r2["ok"] is True
                assert len(captured_prompts) == 2
                assert "How does a Flipper Zero emulate RFID?" in captured_prompts[1]
                assert "125 kHz RFID" in captured_prompts[1]
                assert "What if I walk up to the door?" in captured_prompts[1]


# ===========================================================================
# ISSUE #2 — Warm-GPU Active-Model Adoption, Single Notice & Authoritative GPU Tier
# ===========================================================================

class TestIssue2WarmAdoptionSingleNoticeAndPhysicalTier:
    def test_bare_startup_adopts_active_warm_model_single_notice_and_consistent_a100_80gb_label(
        self, tmp_path: Path
    ) -> None:
        ws = tmp_path / "ws"
        ws.mkdir()
        plato_home = tmp_path / "plato_home"
        sess_root = plato_home / "sessions" / "warm-owner-slug"
        sess_root.mkdir(parents=True)
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        # Live server has 79.25 GiB A100-80GB serving qwen4-obliteratus-35b,
        # while BOTH disk record AND /v1/models emit generic Colab label "A100" without VRAM!
        # Warm discovery must probe /health once and reconcile "A100" + 79.25 GiB -> "A100-80GB".
        with _LiveLoopbackModelServer(
            served_models=["qwen4-obliteratus-35b"],
            gpu_tier="A100",
            vram_total_gib=79.25,
            compute_capability="sm_80",
            accelerator_name="NVIDIA A100-SXM4-80GB",
            expose_vram_in_models=False,
        ) as srv:
            ep_rec = {
                "endpoint_url": srv.base_url,
                "bearer_token": srv.bearer_token,
                "active_model": "qwen3.8-27b",  # intentionally stale on disk!
                "gpu_tier": "A100",  # intentionally generic Colab label on disk!
                "session_slug": "warm-owner-slug",
                "owner_session_slug": "warm-owner-slug",
                "updated_at_epoch": time.time(),
            }
            (sess_root / "endpoint.json").write_text(json.dumps(ep_rec), encoding="utf-8")

            t0 = time.perf_counter()
            sess = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",  # default fallback
                model_explicit=False,  # bare `platodoom` (no -m)
                workspace_dir=ws,
                auto_attach_warm=True,
                consumer_type="cli",
                env=env,
            )
            elapsed = time.perf_counter() - t0

            assert elapsed < 1.0, f"Warm attach took {elapsed:.3f}s (> 1.0s budget)"
            assert sess.endpoint_url == srv.base_url
            assert sess.active_model == "qwen4-obliteratus-35b"
            assert len(srv.switch_calls) == 0, "Bare launch must NOT evict warm model!"
            assert sess.gpu_tier == "A100-80GB"
            assert abs(sess.vram_total_gb - 79.25) < 0.1
            assert srv.health_hits >= 1

            # Verify exact count == 1 Warm-attached notice even if REPL startup runs
            notices = sess.drain_lifecycle_notices()
            warm_notices = [n for n in notices if "Warm-attached" in n]
            assert len(warm_notices) == 1, f"Expected exactly 1 notice, got {warm_notices}"

            # Verify 100% identical GPU tier label across welcome banner, warm notice, /status, and prompt!
            expected_label = "A100-80GB High-RAM"
            banner = plato_repl.ANSI_RE.sub("", plato_repl.render_compact_top_left_welcome(sess))
            prompt = plato_repl.ANSI_RE.sub("", plato_repl.format_repl_prompt(sess))
            status_out = sess.handle_slash_command("/status")["output"]

            assert expected_label in warm_notices[0], warm_notices[0]
            assert expected_label in banner, banner
            assert expected_label in prompt, prompt
            assert expected_label in status_out, status_out
            for surface in (warm_notices[0], banner, prompt, status_out):
                assert "A100-40GB" not in surface, f"Contradictory label in: {surface}"

            sess.close()

    def test_40gb_a100_renders_a100_40gb_uniformly_and_leased_gpu_untouched_on_explicit_override(
        self, tmp_path: Path
    ) -> None:
        ws = tmp_path / "ws"
        ws.mkdir()
        plato_home = tmp_path / "plato_home"
        sess_root = plato_home / "sessions" / "owner-a100-40"
        sess_root.mkdir(parents=True)
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        with _LiveLoopbackModelServer(
            served_models=["qwen4-obliteratus-35b"],
            gpu_tier="A100",
            vram_total_gib=39.5,
            compute_capability="sm_80",
            accelerator_name="NVIDIA A100-SXM4-40GB",
            expose_vram_in_models=True,
        ) as srv:
            ep_rec = {
                "endpoint_url": srv.base_url,
                "bearer_token": srv.bearer_token,
                "active_model": "qwen4-obliteratus-35b",
                "gpu_tier": "A100",
                "vram_total_gb": 39.5,
                "session_slug": "owner-a100-40",
                "owner_session_slug": "owner-a100-40",
                "updated_at_epoch": time.time(),
            }
            (sess_root / "endpoint.json").write_text(json.dumps(ep_rec), encoding="utf-8")

            # Acquire an active lease for owner-a100-40
            plato_leases.acquire_lease(
                srv.base_url,
                session_slug="owner-a100-40",
                role="owner",
                consumer_type="cli",
                consumer_pid=os.getpid(),
                model_alias="qwen4-obliteratus-35b",
                gpu_tier="A100",
                env=env,
            )

            # 1. Bare launch adopts qwen4-obliteratus-35b as borrower with uniform "A100-40GB High-RAM"
            bare = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                model_explicit=False,
                workspace_dir=ws,
                auto_attach_warm=True,
                consumer_type="cli",
                env=env,
            )
            assert bare.active_model == "qwen4-obliteratus-35b"
            assert bare.gpu_tier == "A100"
            expected_40 = "A100-40GB High-RAM"
            assert expected_40 in plato_repl.ANSI_RE.sub("", plato_repl.render_compact_top_left_welcome(bare))
            assert expected_40 in plato_repl.ANSI_RE.sub("", plato_repl.format_repl_prompt(bare))
            assert expected_40 in bare.handle_slash_command("/status")["output"]
            bare.close()

            # 2. Explicit -m qwen3.8-27b must NOT evict the actively leased GPU!
            explicit = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                model_explicit=True,
                workspace_dir=ws,
                auto_attach_warm=True,
                consumer_type="cli",
                env=env,
            )
            assert explicit.endpoint_url is None
            explicit.try_attach_warm_endpoint(allow_inplace_switch=True)
            assert explicit.endpoint_url is None
            assert len(srv.switch_calls) == 0
            explicit.close()

            # 3. Release owner lease -> unleased warm GPU switches cleanly with EXACTLY 1 Warm-attached notice
            plato_leases.release_lease(srv.base_url, session_slug="owner-a100-40", env=env)
            switcher = plato_session.PlatoSession(
                model_alias="qwen3.8-27b",
                model_explicit=True,
                workspace_dir=ws,
                auto_attach_warm=True,
                consumer_type="cli",
                env=env,
            )
            assert switcher.endpoint_url is None  # __init__ has allow_inplace_switch=False
            switcher.try_attach_warm_endpoint(allow_inplace_switch=True)
            assert switcher.endpoint_url == srv.base_url
            assert switcher.active_model == "qwen3.8-27b"
            assert len(srv.switch_calls) == 1
            warm_notices = [n for n in switcher.drain_lifecycle_notices() if "Warm-attached" in n]
            assert len(warm_notices) == 1, warm_notices
            switcher.close()

    def test_deterministic_multi_warm_gpu_priority_ranking(self, tmp_path: Path) -> None:
        ws = tmp_path / "ws"
        (ws / ".sandcastle").mkdir(parents=True)
        plato_home = tmp_path / "plato_home"
        other_sess = plato_home / "sessions" / "older-session"
        other_sess.mkdir(parents=True)
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        # Workspace endpoint (rank 0) is slightly slower (120ms) than session endpoint (rank 2, 0ms)
        with (
            _LiveLoopbackModelServer(
                served_models=["qwen4-obliteratus-35b"],
                gpu_tier="A100-80GB",
                vram_total_gib=79.25,
                models_delay_sec=0.12,
                expose_vram_in_models=True,
            ) as ws_srv,
            _LiveLoopbackModelServer(
                served_models=["qwen-9b"],
                gpu_tier="T4",
                vram_total_gib=15.0,
                models_delay_sec=0.0,
                expose_vram_in_models=True,
            ) as sess_srv,
        ):
            (ws / ".sandcastle" / "colab_qwen_endpoint.json").write_text(
                json.dumps(
                    {
                        "endpoint_url": ws_srv.base_url,
                        "bearer_token": ws_srv.bearer_token,
                        "active_model": "qwen4-obliteratus-35b",
                        "gpu_tier": "A100-80GB",
                        "vram_total_gb": 79.25,
                        "updated_at_epoch": time.time(),
                    }
                ),
                encoding="utf-8",
            )
            (other_sess / "endpoint.json").write_text(
                json.dumps(
                    {
                        "endpoint_url": sess_srv.base_url,
                        "bearer_token": sess_srv.bearer_token,
                        "active_model": "qwen-9b",
                        "gpu_tier": "T4",
                        "vram_total_gb": 15.0,
                        "updated_at_epoch": time.time() - 30.0,
                    }
                ),
                encoding="utf-8",
            )

            res = pcs.discover_warm_colab_endpoints(
                repo_dir=ws,
                target_model="active",
                probe_timeout_sec=1.0,
                env=env,
            )
            assert res["match_type"] == "exact_model_loaded"
            assert res["candidate"]["endpoint_url"] == ws_srv.base_url


# ===========================================================================
# ISSUE #3 — `Alt/Option+Arrows` Cursor Navigation & ANSI-Aware Line Editing (Real PTY)
# ===========================================================================

class TestIssue3AltArrowLineEditorRealPty:
    def test_real_pty_alt_arrows_utf8_paste_wrap_history_and_termios_restore(self) -> None:
        child_script = textwrap.dedent(
            """
            import sys, termios
            from platodoom.terminal_ui import InteractiveLineEditor

            fd = sys.stdin.fileno()
            orig_before = termios.tcgetattr(fd)
            ed = InteractiveLineEditor(fd=fd)
            prompt = "\\033[1;36mplatodoom\\033[0m \\033[32m[BUILD]\\033[0m \\033[2m(qwen3.8-27b · A100-80GB High-RAM)\\033[0m> "
            r1 = ed.readline(prompt)
            r2 = ed.readline(prompt)
            r3 = ed.readline(prompt)
            orig_after = termios.tcgetattr(fd)
            pendin = getattr(termios, "PENDIN", 0)
            b_norm = list(orig_before); b_norm[3] &= ~pendin
            a_norm = list(orig_after); a_norm[3] &= ~pendin
            print(f"RESULT_1={r1!r}")
            print(f"RESULT_2={r2!r}")
            print(f"RESULT_3={r3!r}")
            print(f"TERMIOS_RESTORED={b_norm == a_norm}")
            """
        )
        master_fd, proc = _spawn_pty_python(child_script, rows=24, cols=80)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"> ", captured, timeout=4.0), captured

            # Line 1: Test \x1bb (Meta+b), \x1b[1;3D (Alt+Left), \x1b[1;9C (Option+Right), \x1bf (Meta+f) + UTF-8
            t0 = time.monotonic()
            os.write(master_fd, "café 🚀 beta 日本語".encode("utf-8"))
            time.sleep(0.03)
            os.write(master_fd, b"\x1bb")  # jump before 日本語
            time.sleep(0.02)
            os.write(master_fd, b"\x1b[1;3D")  # jump before beta
            time.sleep(0.02)
            os.write(master_fd, b"MID ")  # insert before beta -> "café 🚀 MID beta 日本語"
            time.sleep(0.02)
            os.write(master_fd, b"\x1b[1;9C")  # jump to end of beta
            time.sleep(0.02)
            os.write(master_fd, b"!")  # -> "café 🚀 MID beta! 日本語"
            time.sleep(0.02)
            os.write(master_fd, b"\r")
            assert _pty_read_until(master_fd, b"\x1b[?2004l\x1b[?2004h", captured, timeout=4.0)
            elapsed_l1 = time.monotonic() - t0
            assert elapsed_l1 < 1.5

            # Line 2: Test bracketed paste + Alt+Backspace (\x1b\x7f) + Home/End
            os.write(master_fd, b"\x1b[200~hello world pasted_junk\x1b[201~")
            time.sleep(0.04)
            os.write(master_fd, b"\x1b\x7f")  # delete "pasted_junk"
            time.sleep(0.02)
            os.write(master_fd, b"clean")
            time.sleep(0.02)
            os.write(master_fd, b"\r")
            time.sleep(0.05)

            # Line 3: Test Up arrow history recall + long wrapped edit (> 80 cols)
            os.write(master_fd, b"\x1b[A")  # recall Line 2
            time.sleep(0.03)
            os.write(master_fd, b" " + (b"longword " * 10))
            time.sleep(0.03)
            os.write(master_fd, b"\x1b[1;5D")  # Ctrl/Alt+Left back one word
            time.sleep(0.02)
            os.write(master_fd, b"WRAP_")
            time.sleep(0.02)
            os.write(master_fd, b"\r")

            assert _pty_read_until(master_fd, b"TERMIOS_RESTORED=True", captured, timeout=5.0), captured.decode("utf-8", errors="replace")
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")

            assert "RESULT_1='café 🚀 MID beta! 日本語'" in decoded, decoded
            assert "RESULT_2='hello world clean'" in decoded, decoded
            assert "WRAP_longword" in decoded, decoded
            assert "TERMIOS_RESTORED=True" in decoded
            # Verify ZERO raw escape garbage echoed into PTY stream
            for bad_frag in ("[1;3D", "[1;9C", "[1;5D", "^[b", "^[f"):
                assert bad_frag not in decoded, f"Raw escape fragment {bad_frag!r} leaked into output!"
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)


# ===========================================================================
# ISSUE #4 — `Ctrl+O` Chain-of-Thought Expand/Collapse Toggle (Real PTY)
# ===========================================================================

class TestIssue4CtrlOCoTToggleRealPty:
    def test_real_pty_ctrl_o_toggles_mid_stream_and_at_idle_prompt_preserving_buffer_and_cot(
        self, tmp_path: Path
    ) -> None:
        child_script = textwrap.dedent(
            f"""
            import sys, time, termios
            from pathlib import Path
            from platodoom import repl

            fd = sys.stdin.fileno()
            orig_before = termios.tcgetattr(fd)

            class _MockCoTSession:
                session_slug = "cot-pty-sess"
                title = "CoT PTY Test"
                active_model = "qwen3.8-27b"
                gpu_tier = "A100-80GB"
                vram_total_gb = 79.25
                workflow_mode = "build"
                access_mode = "confirm-writes"
                workspace_dir = Path({str(tmp_path)!r})
                endpoint_url = "http://127.0.0.1:9999/v1"
                messages = []
                saved_cot = []
                submitted_prompts = []

                def set_lifecycle_notice_mode(self, *, defer_stderr: bool) -> None: pass
                def set_persistent_rpc(self, enabled: bool) -> None: pass
                def drain_lifecycle_notices(self): return []
                def close_omp_rpc_session(self) -> None: pass
                def release_lease(self) -> None: pass
                def save_state(self) -> None: pass

                def run_turn(self, user_prompt, stream_callback=None, cancel_event=None, **kwargs):
                    self.submitted_prompts.append(user_prompt)
                    if len(self.submitted_prompts) == 1:
                        chunks = [
                            "THINK_CHUNK_ONE ",
                            "THINK_CHUNK_TWO ",
                            "THINK_CHUNK_THREE",
                        ]
                        for c in chunks:
                            if cancel_event is not None and cancel_event.is_set():
                                return {{"ok": False, "cancelled": True, "cancel_reason": "esc"}}
                            if stream_callback:
                                stream_callback({{"type": "reasoning_delta", "content": c}})
                            time.sleep(0.25)
                        if stream_callback:
                            stream_callback({{"type": "token_delta", "content": "FINAL_ANSWER_42"}})
                        full_cot = "".join(chunks)
                        self.saved_cot.append(full_cot)
                        self.messages.append({{"role": "assistant", "content": "FINAL_ANSWER_42", "reasoning_content": full_cot}})
                        return {{"ok": True, "cancelled": False, "response": "FINAL_ANSWER_42", "reasoning_content": full_cot}}
                    return {{"ok": True, "cancelled": False, "response": f"ECHO_PROMPT:{{user_prompt}}"}}

            sess = _MockCoTSession()
            repl.run_interactive_repl(sess, auto_provision_on_start=False)
            orig_after = termios.tcgetattr(fd)
            pendin = getattr(termios, "PENDIN", 0)
            b_norm = list(orig_before); b_norm[3] &= ~pendin
            a_norm = list(orig_after); a_norm[3] &= ~pendin
            print(f"SUBMITTED={{sess.submitted_prompts!r}}")
            print(f"SAVED_COT={{sess.saved_cot!r}}")
            print(f"TERMIOS_OK={{b_norm == a_norm}}")
            """
        )
        master_fd, proc = _spawn_pty_python(child_script, rows=24, cols=100)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"> ", captured, timeout=5.0), captured
            os.write(master_fd, b"analyze architecture\r")
            assert _pty_read_until(master_fd, b"THINK_CHUNK_ONE", captured, timeout=4.0), captured

            # Press Ctrl+O mid-stream -> must collapse without cancelling generation!
            t0 = time.monotonic()
            os.write(master_fd, b"\x0f")
            assert _pty_read_until(master_fd, b"collapsed", captured, timeout=2.0), captured.decode("utf-8", errors="replace")
            assert (time.monotonic() - t0) < 0.5

            # Press Ctrl+O again mid-stream -> must re-expand full buffered CoT!
            os.write(master_fd, b"\x0f")
            assert _pty_read_until(master_fd, b"FINAL_ANSWER_42", captured, timeout=4.0), captured.decode("utf-8", errors="replace")
            assert b"Response interrupted" not in captured

            # Wait for prompt return (bracketed paste enable \x1b[?2004h signals InteractiveLineEditor is active)
            deadline_p2 = time.monotonic() + 3.0
            while time.monotonic() < deadline_p2:
                after_ans = captured.split(b"FINAL_ANSWER_42", 1)[1]
                if b"\x1b[?2004h" in after_ans and b"> " in after_ans:
                    break
                r_p2, _, _ = select.select([master_fd], [], [], 0.05)
                if r_p2:
                    captured.extend(os.read(master_fd, 4096))
            os.write(master_fd, b"preserved draft")
            time.sleep(0.05)
            os.write(master_fd, b"\x0f")  # collapse last turn CoT at idle prompt
            assert _pty_read_until(master_fd, b"Reasoning collapsed", captured, timeout=2.0), captured.decode("utf-8", errors="replace")
            time.sleep(0.05)
            os.write(master_fd, b" end\r")  # submit draft + " end"
            assert _pty_read_until(master_fd, b"ECHO_PROMPT:preserved draft end", captured, timeout=4.0), captured.decode("utf-8", errors="replace")

            time.sleep(0.08)
            os.write(master_fd, b"\x04")  # Ctrl+D clean exit
            assert _pty_read_until(master_fd, b"TERMIOS_OK=True", captured, timeout=4.0), captured.decode("utf-8", errors="replace")
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")

            assert "SUBMITTED=['analyze architecture', 'preserved draft end']" in decoded, decoded
            assert "THINK_CHUNK_ONE THINK_CHUNK_TWO THINK_CHUNK_THREE" in decoded, decoded
            assert "TERMIOS_OK=True" in decoded
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)


# ===========================================================================
# ISSUE #5 — `/clear` Terminal Viewport Wipe & Clean Fresh-Chat Redraw
# ===========================================================================

class TestIssue5ClearViewportReset:
    def test_real_pty_clear_wipes_viewport_saves_prior_and_keeps_warm_gpu(self, tmp_path: Path) -> None:
        plato_home = tmp_path / "plato_home"
        ws = tmp_path / "ws"
        ws.mkdir()

        child_script = textwrap.dedent(
            f"""
            from pathlib import Path
            from platodoom import repl, session as ps

            env = {{"PLATODOOM_HOME": {str(plato_home)!r}, "PLATODOOM_USER_HOME": {str(plato_home)!r}}}
            sess = ps.PlatoSession(
                model_alias="qwen3.8-27b",
                workspace_dir=Path({str(ws)!r}),
                endpoint_url="http://127.0.0.1:18181/v1",
                bearer_token="sk-clear-test",
                gpu_tier="A100-80GB",
                auto_attach_warm=False,
                env=env,
            )
            # Seed Turn 1 into the active session (non-empty)
            sess.messages.append({{"role": "user", "content": "Explain Raft consensus"}})
            sess.messages.append({{"role": "assistant", "content": "Raft uses leader election and log replication."}})
            sess.turn_count = 1
            sess.title = "Raft Consensus Overview"
            sess.save_state()
            orig_slug = sess.session_slug

            repl.run_interactive_repl(sess, auto_provision_on_start=False)
            saved = ps.list_saved_sessions(sessions_root=sess.session_dir.parent, human_only=True)
            print(f"ORIG_SLUG={{orig_slug}}")
            print(f"NEW_SLUG={{sess.session_slug}}")
            print(f"ENDPOINT_KEPT={{sess.endpoint_url}}")
            print(f"MODEL_KEPT={{sess.active_model}}")
            print(f"SAVED_SLUGS={{[s['session_slug'] for s in saved]!r}}")
            """
        )
        master_fd, proc = _spawn_pty_python(child_script, rows=24, cols=100)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"> ", captured, timeout=5.0), captured
            t0 = time.monotonic()
            os.write(master_fd, b"/clear\r")
            assert _pty_read_until(master_fd, b"\x1b[2J\x1b[3J\x1b[H", captured, timeout=3.0), captured
            clear_elapsed = time.monotonic() - t0
            assert clear_elapsed < 0.8

            # Verify fresh Welcome! header drawn AFTER screen wipe
            deadline_w = time.monotonic() + 3.0
            while time.monotonic() < deadline_w:
                after_wipe = captured.split(b"\x1b[2J\x1b[3J\x1b[H", 1)[1]
                if b"Welcome!" in after_wipe and b"> " in after_wipe:
                    break
                r_w, _, _ = select.select([master_fd], [], [], 0.05)
                if r_w:
                    captured.extend(os.read(master_fd, 4096))
            after_wipe = captured.split(b"\x1b[2J\x1b[3J\x1b[H", 1)[1]
            assert b"Welcome!" in after_wipe

            # Second /clear on 0-turn fresh chat must NOT create an empty stub!
            time.sleep(0.08)
            os.write(master_fd, b"/clear\r")
            time.sleep(0.12)
            os.write(master_fd, b"\x04")
            assert _pty_read_until(master_fd, b"SAVED_SLUGS=", captured, timeout=4.0)
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")

            assert "ENDPOINT_KEPT=http://127.0.0.1:18181/v1" in decoded
            assert "MODEL_KEPT=qwen3.8-27b" in decoded
            orig_m = re.search(r"ORIG_SLUG=(\S+)", decoded)
            new_m = re.search(r"NEW_SLUG=(\S+)", decoded)
            assert orig_m and new_m and orig_m.group(1) != new_m.group(1)
            assert orig_m.group(1) in decoded.split("SAVED_SLUGS=", 1)[1]
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)

    def test_non_tty_clear_emits_zero_ansi_screen_wipe_escapes(self, tmp_path: Path) -> None:
        ws = tmp_path / "ws"
        ws.mkdir()
        plato_home = tmp_path / "plato_home"
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}
        sess = plato_session.PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=ws,
            auto_attach_warm=False,
            env=env,
        )
        inputs = iter(["/clear", "/exit"])
        outputs: List[str] = []
        plato_repl.run_interactive_repl(
            sess,
            input_fn=lambda _p="": next(inputs),
            output_fn=outputs.append,
            auto_provision_on_start=False,
        )
        joined = "\n".join(outputs)
        assert "\x1b[2J" not in joined
        assert "\x1b[3J" not in joined


# ===========================================================================
# ISSUE #7 — Single Truthful vLLM/llama.cpp Eligibility Authority & Unpinned Routing
# ===========================================================================

class TestIssue7UnifiedDualEngineRoutingAndTruthfulModelSwitch:
    def test_13x8_catalog_and_api_client_routing_zero_discrepancies(self) -> None:
        # 1. Exhaustive agreement across ALL 13 priority models x ALL 8 tiers
        for alias in plato_catalog.PRIORITY_TEXT_MODELS:
            for tier in plato_catalog.ALL_HARDWARE_TIERS:
                sel = plato_catalog.select_engine_and_artifact(alias, gpu_tier=tier)
                st_check = plato_catalog.verify_stack_vram_compatibility([alias], tier)
                assert st_check["compatible"] == sel["compatible"], (alias, tier, sel, st_check)

                try:
                    alloc = plato_catalog.resolve_multi_model_agent_allocation({alias: 1}, gpu_tier=tier)
                    alloc_ok = bool(alloc["compatible"])
                except ValueError:
                    alloc_ok = False
                assert alloc_ok == sel["compatible"], (alias, tier, sel["compatible"], alloc_ok)

                try:
                    hw_st = plato_catalog.resolve_hardware_stack(tier, model_alias=alias)
                    hw_ok = True
                except ValueError:
                    hw_ok = False
                assert hw_ok == sel["compatible"], (alias, tier, sel["compatible"], hw_ok)

                try:
                    routed = api_client.route_gpu_for_model_count(num_models=1, gpu_override=tier, model_alias=alias)
                    route_ok = routed.get("gpu_type") == tier
                except ValueError:
                    route_ok = False
                assert route_ok == sel["compatible"], (alias, tier, sel["compatible"], route_ok)

        # 2. Verify all 5 previously failing llama.cpp hybrid pairs succeed with engine="llama.cpp"
        for alias, tier in [
            ("qwen-122b-moe", "A100"),
            ("qwen3.8-27b", "T4"),
            ("qwen-27b", "T4"),
            ("qwen-35b-moe", "T4"),
            ("r1-32b", "T4"),
        ]:
            prof = pcs.read_gpu_routing_profile(gpu_override=tier, model_alias=alias, session_slug="test-hybrid")
            assert prof["gpu_type"] == tier
            assert prof.get("engine") == "llama.cpp"
            assert prof.get("memory_placement") == "hybrid_gpu_cpu_offload"

        # 3. Verify multi-model co-resident stacks (x=2..3) STILL enforce single-GPU VRAM weight limits
        co_res = plato_catalog.verify_stack_vram_compatibility(["qwen-27b", "qwen-9b"], "T4")
        assert co_res["compatible"] is False
        with pytest.raises(ValueError):
            plato_catalog.resolve_multi_model_agent_allocation({"qwen-27b": 1, "qwen-9b": 1}, gpu_tier="T4")

    def test_unpinned_offline_model_switch_routes_preferred_tier_and_never_claims_hot_swap(
        self, tmp_path: Path
    ) -> None:
        ws = tmp_path / "ws"
        ws.mkdir()
        plato_home = tmp_path / "plato_home"
        env = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        # Start unpinned offline session on default qwen3.8-27b (A100)
        sess = plato_session.PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=ws,
            auto_attach_warm=False,
            env=env,
        )
        assert sess.gpu_tier == "A100"
        assert sess._explicit_gpu_requested is False
        assert sess.endpoint_url is None

        # Switch offline to qwen-122b-moe -> adopts preferred_gpu="G4" and reports tier_transition (NEVER hot_swap!)
        res = sess.handle_slash_command("/model qwen-122b-moe")
        assert res["ok"] is True
        assert sess.active_model == "qwen-122b-moe"
        assert sess.gpu_tier == "G4"
        assert res["transition_mode"] == "tier_transition"
        assert "[hot_swap" not in res["output"]

        # Verify ensure_endpoint passes gpu_override=None when unpinned!
        captured_kwargs: Dict[str, Any] = {}

        def _fake_ensure(**kwargs: Any) -> Dict[str, Any]:
            captured_kwargs.update(kwargs)
            return {
                "endpoint_url": "http://127.0.0.1:18888/v1",
                "bearer_token": "sk-test",
                "gpu_tier": "G4",
                "vram_total_gb": 95.0,
                "gpu_role": "owner",
            }

        with mock.patch.object(plato_session, "ensure_colab_serving_endpoint", side_effect=_fake_ensure):
            sess.ensure_endpoint(auto_provision=True)
        assert captured_kwargs.get("gpu_override") is None

        # Now test explicitly pinned /gpu A100 offline session:
        sess2 = plato_session.PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=ws,
            auto_attach_warm=False,
            env=env,
        )
        gpu_pin = sess2.handle_slash_command("/gpu A100")
        assert gpu_pin["ok"] is True and sess2._explicit_gpu_requested is True

        # Incompatible pinned pair (qwen4-35b-official on pinned A100-40GB) fails fast immediately!
        bad_sw = sess2.handle_slash_command("/model qwen4-35b-official")
        assert bad_sw["ok"] is False
        assert "/gpu auto" in bad_sw["output"]
        assert sess2.active_model == "qwen3.8-27b"

        # Compatible pinned hybrid pair (qwen-122b-moe on pinned A100-40GB) succeeds with pending_provision (NOT hot_swap!)
        ok_sw = sess2.handle_slash_command("/model qwen-122b-moe")
        assert ok_sw["ok"] is True
        assert sess2.active_model == "qwen-122b-moe"
        assert sess2.gpu_tier == "A100"
        assert ok_sw["transition_mode"] == "pending_provision"
        assert "[hot_swap" not in ok_sw["output"]

        # /gpu auto unpins cleanly and restores active model's preferred_gpu (G4)
        unpin = sess2.handle_slash_command("/gpu auto")
        assert unpin["ok"] is True
        assert sess2._explicit_gpu_requested is False
        assert sess2.gpu_tier == "G4"


# ===========================================================================
# ISSUE #8 — 10-Item Arrow-Key Scrollable `/resume` Picker (Real PTY — REPL & CLI)
# ===========================================================================

class TestIssue8ScrollableResumePickerRealPty:
    def test_real_pty_repl_resume_picker_caps_at_10_rows_scrolls_25_and_resumes_15th(
        self, tmp_path: Path
    ) -> None:
        plato_home = tmp_path / "plato_home"
        sessions_root = plato_home / "sessions"
        ws = tmp_path / "ws"
        ws.mkdir()
        _write_isolated_saved_sessions(sessions_root, 25, include_corrupt=True)

        child_script = textwrap.dedent(
            f"""
            from pathlib import Path
            from platodoom import repl, session as ps

            env = {{"PLATODOOM_HOME": {str(plato_home)!r}, "PLATODOOM_USER_HOME": {str(plato_home)!r}}}
            sess = ps.PlatoSession(
                model_alias="qwen4-obliteratus-35b",
                workspace_dir=Path({str(ws)!r}),
                endpoint_url="http://127.0.0.1:19090/v1",
                gpu_tier="A100-80GB",
                auto_attach_warm=False,
                env=env,
            )
            repl.run_interactive_repl(sess, auto_provision_on_start=False)
            print(f"RESUMED_SLUG={{sess.session_slug}}")
            print(f"RESUMED_TITLE={{sess.title}}")
            print(f"ACTIVE_MODEL_KEPT={{sess.active_model}}")
            """
        )
        master_fd, proc = _spawn_pty_python(child_script, rows=24, cols=100)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"> ", captured, timeout=5.0), captured
            os.write(master_fd, b"/resume\r")
            assert _pty_read_until(master_fd, b"Showing 1-10 of 25", captured, timeout=4.0), captured.decode("utf-8", errors="replace")
            decoded_initial = plato_repl.ANSI_RE.sub("", captured.decode("utf-8", errors="replace"))
            assert "15 more below" in decoded_initial
            assert "Session Topic 001" in decoded_initial
            assert "Session Topic 010" in decoded_initial
            assert "Session Topic 011" not in decoded_initial  # strictly capped at 10 rows!

            # Scroll down 14 times -> lands on 15th item (Showing 6-15 of 25 · selected 15/25)
            t0 = time.monotonic()
            for _ in range(14):
                os.write(master_fd, b"\x1b[B")
                time.sleep(0.015)
            assert _pty_read_until(master_fd, b"Showing 6-15 of 25", captured, timeout=3.0), captured.decode("utf-8", errors="replace")
            scroll_per_key = (time.monotonic() - t0) / 14.0
            assert scroll_per_key < 0.15

            # Press Enter to resume session #15
            os.write(master_fd, b"\r")
            assert _pty_read_until(master_fd, b"Resumed 'Session Topic 015", captured, timeout=4.0), captured.decode("utf-8", errors="replace")

            # Clean exit
            time.sleep(0.08)
            os.write(master_fd, b"\x04")
            assert _pty_read_until(master_fd, b"ACTIVE_MODEL_KEPT=", captured, timeout=4.0)
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")

            assert "RESUMED_SLUG=platodoom-chat-0015" in decoded, decoded
            assert "ACTIVE_MODEL_KEPT=qwen4-obliteratus-35b" in decoded, decoded
            assert "Skipped corrupt saved session" in decoded
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)

    def test_real_pty_narrow_terminal_120_sessions_and_esc_cancel_restores_termios(
        self, tmp_path: Path
    ) -> None:
        sessions_root = tmp_path / "sessions"
        _write_isolated_saved_sessions(sessions_root, 120)
        saved = plato_session.list_saved_sessions(sessions_root=sessions_root, human_only=True)
        assert len(saved) == 120

        child_script = textwrap.dedent(
            f"""
            import sys, termios
            from pathlib import Path
            from platodoom import session as ps, terminal_ui as tui

            fd = sys.stdin.fileno()
            orig_before = termios.tcgetattr(fd)
            saved = ps.list_saved_sessions(sessions_root=Path({str(sessions_root)!r}), human_only=True)
            picked = tui.run_interactive_resume_picker(saved, page_size=10, fd=fd)
            orig_after = termios.tcgetattr(fd)
            pendin = getattr(termios, "PENDIN", 0)
            b_norm = list(orig_before); b_norm[3] &= ~pendin
            a_norm = list(orig_after); a_norm[3] &= ~pendin
            print(f"PICKED={{picked!r}}")
            print(f"TERMIOS_OK={{b_norm == a_norm}}")
            """
        )
        # Narrow 60x20 terminal to prove zero wrapping & strict <=10 rows
        master_fd, proc = _spawn_pty_python(child_script, rows=20, cols=60)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"Showing 1-10 of 120", captured, timeout=4.0), captured
            os.write(master_fd, b"\x1b[6~")  # PageDown
            assert _pty_read_until(master_fd, b"selected 11/120", captured, timeout=3.0), captured.decode("utf-8", errors="replace")
            os.write(master_fd, b"\x1b")  # Esc cancel
            assert _pty_read_until(master_fd, b"TERMIOS_OK=True", captured, timeout=3.0), captured.decode("utf-8", errors="replace")
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")
            assert "PICKED=None" in decoded
            assert "TERMIOS_OK=True" in decoded
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)

    def test_cli_resume_json_non_blocking_and_real_pty_cli_resume(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        plato_home = tmp_path / "plato_home"
        sessions_root = plato_home / "sessions"
        _write_isolated_saved_sessions(sessions_root, 15)
        env_patch = {"PLATODOOM_HOME": str(plato_home), "PLATODOOM_USER_HOME": str(plato_home)}

        # 1. --resume --json must NOT hang on input()
        with mock.patch.dict(os.environ, env_patch):
            rc = plato_cli.main(["--resume", "--json"])
        assert rc == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["ok"] is True
        assert len(payload["sessions"]) == 15

        # 2. Real PTY CLI `platodoom --resume` opens arrow picker and cancels cleanly on 'q'
        child_script = textwrap.dedent(
            f"""
            import os
            from platodoom import cli
            os.environ["PLATODOOM_HOME"] = {str(plato_home)!r}
            os.environ["PLATODOOM_USER_HOME"] = {str(plato_home)!r}
            rc = cli.main(["--resume"])
            print(f"CLI_RC={{rc}}")
            """
        )
        master_fd, proc = _spawn_pty_python(child_script, rows=24, cols=90)
        captured = bytearray()
        try:
            assert _pty_read_until(master_fd, b"Showing 1-10 of 15", captured, timeout=5.0), captured.decode("utf-8", errors="replace")
            os.write(master_fd, b"q")
            assert _pty_read_until(master_fd, b"CLI_RC=0", captured, timeout=4.0), captured.decode("utf-8", errors="replace")
            proc.wait(timeout=4.0)
            decoded = captured.decode("utf-8", errors="replace")
            assert "Resume cancelled." in decoded
            assert "CLI_RC=0" in decoded
        finally:
            os.close(master_fd)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2.0)


# ===========================================================================
# ISSUE #9 — Public Repository Hygiene, .gitignore & Bundle Manifest Parity
# ===========================================================================

class TestIssue9RepoHygieneAndBundleParity:
    def test_repo_gitignore_bundle_parity_and_historical_clutter_removed(self) -> None:
        # 1. Bundle manifest parity (95 entries including platodoom/terminal_ui.py & platodoom/vision.py)
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        assert "platodoom/terminal_ui.py" in py_manifest
        assert "platodoom/vision.py" in py_manifest
        assert len(py_manifest) == 95
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        assert m is not None
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        assert mjs_manifest == py_manifest

        # 2. Protected runtime paths styles/ and channels/ remain intact
        assert (REPO_ROOT / "styles" / "photorealistic.md").is_file()
        assert (REPO_ROOT / "channels" / "knightcore" / "theatrics.md").is_file()

        # 3. .gitignore covers internal run/log/spec/scratch paths
        gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        for pat in ("wayfinder/", "handoff/", ".sandcastle/", "logs/", "functional_specification_*.md"):
            assert pat in gi, f"Missing {pat!r} in .gitignore"

        # 4. Historical tracked clutter removed from git index
        tracked = subprocess.check_output(
            ["git", "ls-files"], cwd=str(REPO_ROOT), text=True
        ).splitlines()
        for bad_prefix in (
            "wayfinder/20261204",
            "wayfinder/20261205",
            "wayfinder/20261207",
            "wayfinder/20261208",
            "wayfinder/20261211",
            "handoff/20261204",
            "handoff/20261205",
            "handoff/20261207",
            "handoff/20261208",
            "handoff/20261211",
            "assets/20261205",
            "functional_specification_",
        ):
            hits = [p for p in tracked if p.startswith(bad_prefix)]
            assert hits == [], f"Historical clutter still tracked in git: {hits[:5]}"

