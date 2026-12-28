"""FS-044 Part 3 of 6 End-to-End Runtime Verification Suite.

Verifies all Part 3 invariants against REAL isolated temp homes, REAL git repositories,
and REAL local loopback HTTP servers (Telegram Bot API + Colab `/health`, `/v1/models`,
`/v1/chat/completions`):

- T1: Authoritative `quota-queue.json` outage SSOT, bounded exponential backoff
      (`300s -> 600s -> 1200s -> 1800s` cap), atomic single-alert claim, recovery reset,
      and legacy `attempts >= 5` expiration normalization.
- T2: Two enrolled `platodoom-colab` repos + one `agy` repo under live `run_appliance_foreground`
      during Colab outage: strictly `1` consolidated Telegram outage alert (`0` duplicates over
      repeated ticks/catch-up syncs), `0` new run dirs during cooldown, `0` quota-queue attempt
      increments during cooldown, and unobstructed `agy` repo dispatch.
- T3: Fast passive warm-reconnect wakeup (`<= 1.5 s` probe, `<= 15 s` daemon SLA) clearing a
      30-minute cooldown (and separately an open circuit breaker) when a fresh loopback Colab
      endpoint registers on a new port/URL, evicting stale cached managers, emitting strictly `1`
      recovery Telegram message, and resuming queued work automatically.
- T4: Terminal cold-boot circuit breaker for all 3 fault classes (`COLAB_SESSION_LIMIT`,
      `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`) with strictly `0` repeated headless
      Selenium/`ensure_endpoint` spawns.
- T5: Operator visibility & control plane: Telegram `/status`, CLI `platodoom afk status [--json]`,
      Telegram `/resume`, Telegram `/provider set hybrid|agy`, CLI `platodoom afk provider set agy`,
      and pure `"agy"` `0`-Colab-probe short-circuit.
- T6: Part-2 preserved recovery branch (`afk-saved/<turn_id>` + SHA) compatibility inside the
      single consolidated `"Queued"` outage Telegram alert.
- T7: Outer-loop RSI hygiene — 15 identical zero-transcript outages collapse to `1` deduplicated
      record (`occurrence_count == 15`), `unreviewed_turn_failure_count == 0`, `0` empty-transcript
      LLM self-improvement runs/worktrees, bounded `<= 5` post-cooldown quota-queue attempts
      transitioning to `status == "expired"`, and standalone `platodoom/rsi/afk.py:run_afk_cycle`
      cooldown fast-path (`0` run dirs, `0` Colab boots).
"""

from __future__ import annotations

import datetime as _dt
import http.server
import json
import os
import re
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional
from unittest import mock

from platodoom.afk.appliance import run_appliance_foreground, run_catch_up_sync
from platodoom.afk.cli import run_afk_cli
from platodoom.afk.config_schema import (
    append_enrolled_repo,
    ensure_default_afk_configs,
    upsert_settings_providers_config,
)
from platodoom.afk.coordinator import (
    collect_afk_status_snapshot,
    execute_turn_for_signal,
    run_afk_cycle,
    run_single_spec_turn,
    try_recover_warm_colab_outage,
)
from platodoom.afk.event_queue import EventQueue
from platodoom.afk.human_questions import poll_and_process_telegram_updates
from platodoom.afk.llm_runner import (
    get_shared_colab_endpoint_manager,
    release_shared_colab_endpoint_managers,
)
from platodoom.afk.outer_loop_hook import (
    drain_due_quota_queue,
    evaluate_and_maybe_run_improve,
)
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    is_repo_blocked_by_provider_outage,
    probe_warm_colab_recovery,
)
from platodoom.rsi.afk import AfkLoopConfig
from platodoom.rsi.afk import run_afk_cycle as run_standalone_rsi_afk_cycle
from platodoom.rsi.config import RsiPaths, resolve_rsi_paths
from platodoom.rsi.fs_utils import ensure_dir_cached, read_json_safe, write_atomic_json
from platodoom.rsi.improve import run_improve_stage
from platodoom.rsi.omp_runner import ColabEndpointManager, TerminalColdBootError
from platodoom.rsi.state import (
    MAX_QUOTA_QUEUE_ATTEMPTS,
    PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC,
    claim_provider_outage_telegram_alert,
    clear_provider_cooldown,
    compute_provider_outage_backoff_sec,
    enqueue_quota_work,
    get_all_provider_outages,
    get_due_quota_work,
    get_unreviewed_failure_stats,
    is_cold_boot_circuit_open,
    is_provider_in_cooldown,
    load_quota_queue,
    load_unreviewed_failures,
    record_provider_cooldown,
    record_turn_failure_event,
    reset_cold_boot_circuit_breaker,
)
from scripts.provision_colab_serving import ColabColdBootError


def _git(repo_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(repo_dir: Path, *, with_spec: bool = True) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "FS044-Part3-Test")
    _git(repo_dir, "config", "user.email", "fs044-part3@platodoom.local")
    (repo_dir / "README.md").write_text("# FS044 Part 3 Test Repo\n", encoding="utf-8")
    (repo_dir / "app.py").write_text("print('init')\n", encoding="utf-8")
    (repo_dir / "QUALITY.md").write_text("# Quality\n- All checks must pass.\n", encoding="utf-8")
    if with_spec:
        (repo_dir / "specs").mkdir(parents=True, exist_ok=True)
        (repo_dir / "specs" / "001-cli.md").write_text(
            "# Spec 001\nUpdate `app.py` to print `HELLO_FS044_P3_OK`.\n",
            encoding="utf-8",
        )
    _git(repo_dir, "add", "-A")
    _git(repo_dir, "commit", "-m", "initial commit")
    return _git(repo_dir, "rev-parse", "HEAD")


class _LoopbackTelegram:
    """Real loopback HTTP server implementing Telegram Bot API (`getMe`, `getUpdates`, `sendMessage`)."""

    def __init__(self, *, bot_token: str = "123456:TEST_FS044_P3_TOKEN") -> None:
        self.bot_token = bot_token
        self.sent_messages: List[Dict[str, Any]] = []
        self._updates: List[Dict[str, Any]] = []
        self._next_update_id = 100
        self._next_msg_id = 500
        self._lock = threading.Lock()
        self._httpd: Optional[socketserver.TCPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def push_owner_message(self, text: str, *, chat_id: int = 777001, user_id: int = 777001) -> int:
        with self._lock:
            uid = self._next_update_id
            self._next_update_id += 1
            mid = self._next_msg_id
            self._next_msg_id += 1
            self._updates.append(
                {
                    "update_id": uid,
                    "message": {
                        "message_id": mid,
                        "from": {"id": user_id, "is_bot": False, "first_name": "Owner"},
                        "chat": {"id": chat_id, "type": "private"},
                        "text": text,
                    },
                }
            )
            return uid

    def start(self) -> str:
        parent = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                del fmt, args

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
                try:
                    payload = json.loads(raw) if raw.strip() else {}
                except json.JSONDecodeError:
                    payload = {}
                method = self.path.rsplit("/", 1)[-1]
                if method == "getMe":
                    resp = {"ok": True, "result": {"id": 999, "is_bot": True, "username": "platodoom_p3_bot"}}
                elif method == "getUpdates":
                    offset = payload.get("offset")
                    with parent._lock:
                        if isinstance(offset, int):
                            out = [u for u in parent._updates if int(u["update_id"]) >= offset]
                        else:
                            out = list(parent._updates)
                    resp = {"ok": True, "result": out}
                elif method == "sendMessage":
                    with parent._lock:
                        mid = parent._next_msg_id
                        parent._next_msg_id += 1
                        parent.sent_messages.append(
                            {
                                "message_id": mid,
                                "chat_id": str(payload.get("chat_id") or ""),
                                "text": str(payload.get("text") or ""),
                                "reply_to_message_id": payload.get("reply_to_message_id"),
                            }
                        )
                    resp = {"ok": True, "result": {"message_id": mid}}
                else:
                    resp = {"ok": True, "result": True}
                body = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        socketserver.TCPServer.allow_reuse_address = True
        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), _Handler)
        port = self._httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None


class _ToggleableLoopbackColab:
    """Real loopback HTTP Colab server supporting live online/offline toggling and `/health` + `/v1/models` + `/v1/chat/completions`."""

    def __init__(
        self,
        *,
        model_id: str = "qwen3.8-27b",
        gpu_tier: str = "H100",
        online: bool = True,
        offline_on_stage: Optional[str] = None,
    ) -> None:
        self.model_id = model_id
        self.gpu_tier = gpu_tier
        self._online = bool(online)
        self.offline_on_stage = offline_on_stage
        self.chat_calls = 0
        self.models_calls = 0
        self.health_calls = 0
        self._lock = threading.Lock()
        self._httpd: Optional[socketserver.TCPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.endpoint_url: str = ""

    def set_online(self, online: bool) -> None:
        with self._lock:
            self._online = bool(online)

    def _response_for_prompt(self, prompt_text: str) -> Dict[str, Any]:
        low = prompt_text.lower()
        if "spec-reviewer" in low or "spec_review" in low or "already-satisfied" in low:
            return {
                "outcome": "already-satisfied",
                "summary": "Spec already satisfied on warm reconnect verification.",
                "verified_evidence": ["README.md"],
                "questions": [],
                "verification_plan": {"target": "cli", "expected_outputs": ["OK"]},
                "allow_test_modification": False,
            }
        if "triage" in low or "task_brief" in low:
            return {
                "verdict": "ignore",
                "task_category": "maintenance",
                "verified_evidence": ["README.md"],
                "task_brief": {
                    "title": "Smoke verified",
                    "summary": "Smoke verified on live Colab",
                    "acceptance_criteria": ["OK"],
                    "verification_target": "cli",
                },
                "allow_test_modification": False,
                "human_note": "Already resolved during warm-reconnect test.",
            }
        if "holdout" in low or "visible_checklist" in low:
            return {
                "visible_checklist": [{"id": "V1", "description": "Check app.py", "command": "python3 app.py"}],
                "hidden_holdouts": [{"id": "H1", "description": "Check output", "command": "python3 app.py"}],
            }
        if "stage_models" in low or "roles" in low:
            return {
                "summary": "Minimal plan",
                "roles": ["architecture-implementer", "e2e-validator"],
                "stage_models": {"implement": f"platodoom:{self.model_id}", "validate": f"platodoom:{self.model_id}"},
                "max_agents": 2,
                "verification_commands": ["python3 app.py"],
            }
        return {
            "status": "PASS",
            "summary": "Verified OK",
            "checks": [{"id": "H1", "passed": True, "detail": "OK"}],
        }

    def start(self) -> str:
        parent = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                del fmt, args

            def _is_online(self) -> bool:
                with parent._lock:
                    return parent._online

            def do_GET(self) -> None:
                if not self._is_online():
                    self.send_response(503)
                    self.end_headers()
                    self.wfile.write(b'{"error":"Colab tunnel offline"}')
                    return
                if self.path.rstrip("/") == "/health":
                    with parent._lock:
                        parent.health_calls += 1
                    body = json.dumps(
                        {
                            "status": "ok",
                            "gpu_tier": parent.gpu_tier,
                            "active_model": parent.model_id,
                            "vram_total_gb": 80.0,
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path.rstrip("/").endswith("/models"):
                    with parent._lock:
                        parent.models_calls += 1
                    body = json.dumps(
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": parent.model_id,
                                    "root": parent.model_id,
                                    "max_model_len": 131072,
                                }
                            ],
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
                if not self._is_online():
                    self.send_response(502)
                    self.end_headers()
                    self.wfile.write(b'{"error":"502 Bad Gateway"}')
                    return
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    payload = {}
                msgs = payload.get("messages") or []
                prompt_text = "\n".join(str(m.get("content") or "") for m in msgs if isinstance(m, Mapping))
                if parent.offline_on_stage and parent.offline_on_stage.lower() in prompt_text.lower():
                    parent.set_online(False)
                    self.send_response(502)
                    self.end_headers()
                    self.wfile.write(b'{"error":"502 Bad Gateway - Colab dropped mid-stage"}')
                    return
                with parent._lock:
                    parent.chat_calls += 1
                ans_obj = parent._response_for_prompt(prompt_text)
                body = json.dumps(
                    {
                        "id": f"chatcmpl-{parent.chat_calls}",
                        "object": "chat.completion",
                        "model": parent.model_id,
                        "choices": [
                            {
                                "index": 0,
                                "message": {
                                    "role": "assistant",
                                    "content": json.dumps(ans_obj),
                                },
                                "finish_reason": "stop",
                            }
                        ],
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        socketserver.TCPServer.allow_reuse_address = True
        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), _Handler)
        port = self._httpd.server_address[1]
        self.endpoint_url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.endpoint_url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None


class TestFS044Part3OutageCooldownTelegramRsi(unittest.TestCase):
    """Comprehensive live-runtime verification suite for FS-044 Part 3 of 6."""

    def setUp(self) -> None:
        release_shared_colab_endpoint_managers()
        self._tmp = tempfile.TemporaryDirectory(prefix="fs044-part3-")
        self.tmp_dir = Path(self._tmp.name)
        self.fake_home = self.tmp_dir / "home"
        self.afk_home = self.fake_home / ".platodoom" / "afk"
        self.rsi_home = self.fake_home / ".platodoom" / "rsi"
        self.platodoom_home = self.fake_home / ".platodoom"
        self.fake_home.mkdir(parents=True, exist_ok=True)
        self.env: Dict[str, str] = {
            **os.environ,
            "HOME": str(self.fake_home),
            "PLATODOOM_HOME": str(self.platodoom_home),
            "PLATODOOM_AFK_HOME": str(self.afk_home),
            "PLATODOOM_RSI_HOME": str(self.rsi_home),
            "PLATODOOM_AFK_COLAB_TRANSPORT": "http",
            "PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC": "0.25",
        }
        # Strip any ambient colab endpoint overrides from developer shell
        for k in (
            "PLATODOOM_AFK_COLAB_ENDPOINT_URL",
            "PLATODOOM_COLAB_ENDPOINT_URL",
            "PLATODOOM_AFK_TELEGRAM_API_BASE_URL",
            "AFK_TELEGRAM_API_BASE_URL",
            "TELEGRAM_BOT_TOKEN",
        ):
            self.env.pop(k, None)
        self.paths: AfkPaths = ensure_afk_layout(resolve_afk_paths(env=self.env))
        self.rsi_paths: RsiPaths = resolve_rsi_paths(env=self.env)

    def tearDown(self) -> None:
        release_shared_colab_endpoint_managers()
        self._tmp.cleanup()

    def _configure_telegram_and_provider(
        self,
        *,
        tg: Optional[_LoopbackTelegram] = None,
        provider_mode: str = "platodoom-colab",
        colab_endpoint_url: Optional[str] = None,
        allow_cold_boot: bool = False,
        failover_policy: str = "queue",
        model: str = "qwen3.8-27b",
    ) -> Dict[str, Any]:
        ensure_default_afk_configs(self.paths)
        providers_patch: Dict[str, Any] = {
            "default": provider_mode,
            "platodoom_model": model,
            "failover_policy": failover_policy,
            "allow_cold_boot": allow_cold_boot,
            "colab_endpoint_url": colab_endpoint_url,
        }
        settings = upsert_settings_providers_config(
            providers_patch,
            settings_path=self.paths.settings_path,
            paths=self.paths,
        )
        if tg is not None:
            self.env["TELEGRAM_BOT_TOKEN"] = tg.bot_token
            self.env["PLATODOOM_AFK_TELEGRAM_API_BASE_URL"] = tg.base_url
            settings["telegram"] = {
                "enabled": True,
                "chat_id": "777001",
                "allowed_user_ids": ["777001"],
                "poll_timeout_seconds": 1,
                "max_message_chars": 3800,
            }
            write_atomic_json(self.paths.settings_path, settings, fsync_dir=True, mode=0o600)
        return settings

    def _enroll_repo(
        self,
        repo_id: str,
        repo_dir: Path,
        *,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        entry: Dict[str, Any] = {
            "id": repo_id,
            "local_path": str(repo_dir),
            "github_slug": None,
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
            "interface_type": "cli",
            "runtime": {"bootstrap": True},
        }
        if provider:
            entry["provider"] = provider
        doc = append_enrolled_repo(
            entry,
            repos_path=self.paths.repos_path,
            check_paths_exist=True,
            paths=self.paths,
        )
        return next(r for r in doc["repos"] if r["id"] == repo_id)

    def _register_warm_endpoint_file(
        self,
        *,
        endpoint_url: str,
        model_alias: str = "qwen3.8-27b",
        gpu_tier: str = "H100",
        slug: str = "warm-reconnect-session",
    ) -> Path:
        ep_dir = self.platodoom_home / "active_endpoints"
        ensure_dir_cached(ep_dir)
        ep_file = ep_dir / f"{slug}.json"
        write_atomic_json(
            ep_file,
            {
                "endpoint_url": endpoint_url,
                "status": "online",
                "alive": True,
                "daemon_alive": True,
                "active_model": model_alias,
                "model_alias": model_alias,
                "gpu_tier": gpu_tier,
                "vram_total_gb": 80.0,
                "session_slug": slug,
                "heartbeat_epoch": time.time(),
                "updated_at_epoch": time.time(),
            },
            fsync_dir=True,
            mode=0o600,
        )
        return ep_file

    # ------------------------------------------------------------------
    # T1: Authoritative Outage SSOT, Exponential Backoff & Single Claim
    # ------------------------------------------------------------------
    def test_t1_outage_ssot_exponential_backoff_and_single_alert_claim(self) -> None:
        self.assertEqual(PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC, (300.0, 600.0, 1200.0, 1800.0))
        self.assertEqual([compute_provider_outage_backoff_sec(i) for i in range(1, 7)], [300.0, 600.0, 1200.0, 1800.0, 1800.0, 1800.0])

        t0 = 1_760_000_000.0
        expected_waits = [300.0, 600.0, 1200.0, 1800.0, 1800.0]
        for idx, exp_wait in enumerate(expected_waits, start=1):
            now_t = t0 + idx * 10.0
            doc = record_provider_cooldown(
                "platodoom-colab",
                reason="COLAB_UNAVAILABLE",
                reason_code="COLAB_UNAVAILABLE",
                reason_detail=f"failure #{idx}",
                waiting_repos=["repo-a"] if idx == 1 else ["repo-b"],
                now_epoch=now_t,
                paths=self.rsi_paths,
            )
            rec = doc["provider_cooldowns"]["platodoom-colab"]
            self.assertTrue(rec["outage_active"])
            self.assertEqual(rec["consecutive_failures"], idx)
            self.assertEqual(rec["next_retry_at"], rec["reset_at_iso"])
            st = is_provider_in_cooldown("platodoom-colab", now_epoch=now_t, paths=self.rsi_paths)
            self.assertTrue(st["in_cooldown"])
            self.assertTrue(st["blocked"])
            self.assertAlmostEqual(st["wait_sec"], exp_wait, delta=1.0)

        # Verify 0o600 file permissions & schema completeness
        qq_file = self.rsi_paths.state_dir / "quota-queue.json"
        self.assertTrue(qq_file.is_file())
        self.assertEqual(stat.S_IMODE(qq_file.stat().st_mode), 0o600)
        raw_doc = read_json_safe(qq_file)
        rec = raw_doc["provider_cooldowns"]["platodoom-colab"]
        for req_key in (
            "outage_active",
            "reason_code",
            "first_failed_at",
            "last_failed_at",
            "consecutive_failures",
            "next_retry_at",
            "reset_at_iso",
            "telegram_notified_at",
            "circuit_breaker_tripped",
            "cold_boot_circuit_open",
            "waiting_repos",
        ):
            self.assertIn(req_key, rec)
        self.assertEqual(sorted(rec["waiting_repos"]), ["repo-a", "repo-b"])

        # Atomic single-alert Telegram claim: True once, False forever until recovery
        c1 = claim_provider_outage_telegram_alert(
            "platodoom-colab", waiting_repos=["repo-a", "repo-b"], paths=self.rsi_paths
        )
        c2 = claim_provider_outage_telegram_alert(
            "platodoom-colab", waiting_repos=["repo-c"], paths=self.rsi_paths
        )
        self.assertTrue(c1["should_notify"])
        self.assertFalse(c2["should_notify"])
        self.assertEqual(sorted(c2["outage"]["waiting_repos"]), ["repo-a", "repo-b", "repo-c"])

        # Recovery clears outage, resets consecutive_failures = 0, clears telegram_notified_at
        clr = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=self.rsi_paths)
        self.assertTrue(clr["cleared"])
        self.assertTrue(clr["was_outage_active"])
        self.assertTrue(clr["was_telegram_notified"])
        after = is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)
        self.assertFalse(after["in_cooldown"])
        self.assertFalse(after["blocked"])
        self.assertFalse(after["outage_active"])
        self.assertEqual(after["consecutive_failures"], 0)
        self.assertIsNone(after["telegram_notified_at"])

        # Legacy attempts=17 item normalizes automatically to status='expired'
        write_atomic_json(
            qq_file,
            {
                "version": 1,
                "pending_items": [
                    {
                        "id": "qq-legacy-17",
                        "kind": "improve",
                        "provider": "platodoom-colab",
                        "attempts": 17,
                        "status": "pending",
                    }
                ],
                "provider_cooldowns": {},
            },
            mode=0o600,
        )
        norm = load_quota_queue(paths=self.rsi_paths)
        self.assertEqual(norm["pending_items"][0]["status"], "expired")
        self.assertEqual(norm["pending_items"][0]["max_attempts"], MAX_QUOTA_QUEUE_ATTEMPTS)
        self.assertEqual(get_due_quota_work(paths=self.rsi_paths), [])

    # ------------------------------------------------------------------
    # T2: Two-Repo Outage Zero-Churn, Strictly 1 Telegram Alert & AGY Isolation
    # ------------------------------------------------------------------
    def test_t2_two_repo_outage_zero_churn_single_telegram_alert_and_agy_isolation(self) -> None:
        repo_a_dir = self.tmp_dir / "repo-a"
        repo_b_dir = self.tmp_dir / "repo-b"
        repo_agy_dir = self.tmp_dir / "repo-agy"
        _init_git_repo(repo_a_dir)
        _init_git_repo(repo_b_dir)
        _init_git_repo(repo_agy_dir, with_spec=False)

        tg = _LoopbackTelegram()
        tg.start()
        colab = _ToggleableLoopbackColab(online=False)
        colab_url = colab.start()
        try:
            settings = self._configure_telegram_and_provider(
                tg=tg,
                provider_mode="platodoom-colab",
                colab_endpoint_url=colab_url,
                allow_cold_boot=False,
                failover_policy="queue",
            )
            repo_a = self._enroll_repo("repo-a", repo_a_dir)
            repo_b = self._enroll_repo("repo-b", repo_b_dir)
            repo_agy = self._enroll_repo("repo-agy", repo_agy_dir, provider="agy")
            repos = [repo_a, repo_b, repo_agy]

            # Seed a deferred quota-queue item for platodoom-colab (attempts=0)
            enqueue_quota_work(
                {
                    "id": "qq-t2-colab",
                    "kind": "improve",
                    "provider": "platodoom-colab",
                    "run_id": "imp-t2",
                    "reasons": ["unreviewed_turn_failures=1"],
                },
                increment_attempt=False,
                paths=self.rsi_paths,
            )

            eq = EventQueue(
                queue_path=self.paths.event_queue_path,
                state_path=self.paths.afk_state_path,
            )
            for rid in ("repo-a", "repo-b"):
                eq.enqueue(
                    {
                        "kind": "work_signal",
                        "dedupe_key": f"telegram-task:{rid}:1",
                        "priority": 20,
                        "repo_id": rid,
                        "source": "telegram-task",
                        "signal": {
                            "signal_id": f"telegram-task:{rid}:1",
                            "repo_id": rid,
                            "source_type": "telegram-task",
                            "priority_tier": 1,
                            "summary": f"Work on {rid}",
                            "metadata": {"operator_request": f"Do task in {rid}"},
                        },
                    }
                )

            # Run live daemon for ~1.4s while Colab is offline
            stop_ev = threading.Event()
            daemon_thread = threading.Thread(
                target=run_appliance_foreground,
                kwargs={
                    "env": self.env,
                    "paths": self.paths,
                    "rsi_paths": self.rsi_paths,
                    "stop_event": stop_ev,
                },
                daemon=True,
            )
            daemon_thread.start()
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline:
                if is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)["in_cooldown"] and len(tg.sent_messages) >= 1:
                    break
                time.sleep(0.08)

            # Snapshot run dir count right after the single outage-detection turn
            runs_after_first = sorted(p.name for p in self.paths.runs_dir.iterdir() if p.is_dir())
            self.assertEqual(len(runs_after_first), 1, f"Expected 1 initial detection run dir, got {runs_after_first}")

            # Let daemon tick several more iterations + hammer catch-up sync & quota drain during cooldown
            time.sleep(0.9)
            for _ in range(4):
                cu = run_catch_up_sync(
                    repos=repos,
                    settings=settings,
                    event_queue=eq,
                    paths=self.paths,
                    rsi_paths=self.rsi_paths,
                    env=self.env,
                    poll_telegram=False,
                )
                self.assertEqual(cu["enqueued_signals"], 0)
                self.assertEqual(sorted(cu["skipped_cooled_down_repos"]), ["repo-a", "repo-b"])
                drain_due_quota_queue(
                    settings,
                    rsi_paths=self.rsi_paths,
                    afk_paths=self.paths,
                    env=self.env,
                )

            stop_ev.set()
            daemon_thread.join(timeout=6.0)

            # Also run run_afk_cycle repeatedly during cooldown: 0 new run dirs, 0 duplicate alerts
            for _ in range(3):
                cyc = run_afk_cycle(paths=self.paths, rsi_paths=self.rsi_paths, env=self.env)
                self.assertIn(cyc["status"], ("quota_paused", "no_work", "queued"))

            runs_after_cooldown = sorted(p.name for p in self.paths.runs_dir.iterdir() if p.is_dir())
            self.assertEqual(
                runs_after_cooldown,
                runs_after_first,
                f"Cooldown churn created extra run dirs: {runs_after_cooldown}",
            )

            # Strictly 1 consolidated Telegram outage alert across both enrolled Colab repos
            self.assertEqual(
                len(tg.sent_messages),
                1,
                f"Expected strictly 1 consolidated outage alert, got {len(tg.sent_messages)}: {tg.sent_messages}",
            )
            alert_text = tg.sent_messages[0]["text"]
            for expected_tok in (
                "Queued",
                "COLAB_UNAVAILABLE",
                "repo-a",
                "repo-b",
                "/resume",
                "/provider set hybrid",
                "/provider set agy",
            ):
                self.assertIn(expected_tok, alert_text, f"Missing '{expected_tok}' in alert:\n{alert_text}")

            # Quota-queue item MUST have 0 attempt increments during cooldown
            qq_doc = load_quota_queue(paths=self.rsi_paths)
            qq_item = next(it for it in qq_doc["pending_items"] if it["id"] == "qq-t2-colab")
            self.assertEqual(qq_item["attempts"], 0)

            # Provider-scoped isolation: `repo-agy` is NOT blocked & pops cleanly while Colab items remain preserved!
            self.assertTrue(is_repo_blocked_by_provider_outage(settings, repo_a, rsi_paths=self.rsi_paths, env=self.env)["blocked"])
            self.assertTrue(is_repo_blocked_by_provider_outage(settings, repo_b, rsi_paths=self.rsi_paths, env=self.env)["blocked"])
            self.assertFalse(is_repo_blocked_by_provider_outage(settings, repo_agy, rsi_paths=self.rsi_paths, env=self.env)["blocked"])

            eq.enqueue(
                {
                    "kind": "work_signal",
                    "dedupe_key": "telegram-task:repo-agy:99",
                    "priority": 40,
                    "repo_id": "repo-agy",
                    "source": "telegram-task",
                    "signal": {
                        "signal_id": "telegram-task:repo-agy:99",
                        "repo_id": "repo-agy",
                        "source_type": "telegram-task",
                        "priority_tier": 1,
                        "summary": "AGY repo task",
                    },
                }
            )
            repo_map = {r["id"]: r for r in repos}
            popped = eq.pop_next(
                repos=repos,
                can_dispatch=lambda it: not is_repo_blocked_by_provider_outage(
                    settings, repo_map.get(str(it.get("repo_id") or "")), rsi_paths=self.rsi_paths, env=self.env
                )["blocked"],
            )
            self.assertIsNotNone(popped)
            self.assertEqual(popped["repo_id"], "repo-agy")
            # Colab items still safely queued on disk
            remaining_repos = {it["repo_id"] for it in eq.get_summary()["items"]}
            self.assertTrue({"repo-a", "repo-b"}.issubset(remaining_repos))
        finally:
            colab.stop()
            tg.stop()

    # ------------------------------------------------------------------
    # T3: Fast Passive Warm-Reconnect (<= 15 s) & Stale Cache Eviction
    # ------------------------------------------------------------------
    def test_t3_fast_passive_warm_reconnect_within_15s_and_stale_cache_eviction(self) -> None:
        repo_a_dir = self.tmp_dir / "repo-t3"
        _init_git_repo(repo_a_dir)
        tg = _LoopbackTelegram()
        tg.start()
        dead_colab = _ToggleableLoopbackColab(online=False)
        dead_url = dead_colab.start()
        fresh_colab = _ToggleableLoopbackColab(model_id="qwen3.8-27b", gpu_tier="H100", online=True)
        try:
            # Configure WITHOUT hardcoded colab_endpoint_url so warm discovery uses live registry (production flow!)
            settings = self._configure_telegram_and_provider(
                tg=tg,
                provider_mode="platodoom-colab",
                colab_endpoint_url=None,
                allow_cold_boot=False,
                failover_policy="queue",
            )
            repo_a = self._enroll_repo("repo-t3", repo_a_dir)

            # Seed stale cached shared manager pointing to dead_url
            stale_mgr = get_shared_colab_endpoint_manager(
                model_alias="qwen3.8-27b",
                workspace_dir=repo_a_dir,
                settings=settings,
                env=self.env,
            )
            self.assertIsNotNone(stale_mgr)

            # Simulate an active 30-minute backoff + open circuit breaker + already-sent outage alert
            record_provider_cooldown(
                "platodoom-colab",
                cooldown_sec=1800.0,
                reason="COLAB_SESSION_LIMIT",
                reason_code="COLAB_SESSION_LIMIT",
                reason_detail="Too many sessions.",
                terminal_cold_boot=True,
                waiting_repos=["repo-t3"],
                paths=self.rsi_paths,
            )
            claim_provider_outage_telegram_alert(
                "platodoom-colab", waiting_repos=["repo-t3"], paths=self.rsi_paths
            )

            eq = EventQueue(
                queue_path=self.paths.event_queue_path,
                state_path=self.paths.afk_state_path,
            )
            eq.enqueue(
                {
                    "kind": "work_signal",
                    "dedupe_key": "telegram-task:repo-t3:resume",
                    "priority": 20,
                    "repo_id": "repo-t3",
                    "source": "telegram-task",
                    "signal": {
                        "signal_id": "telegram-task:repo-t3:resume",
                        "repo_id": "repo-t3",
                        "source_type": "telegram-task",
                        "priority_tier": 1,
                        "summary": "Resume after warm reconnect",
                        "metadata": {"operator_request": "Verify warm reconnect"},
                    },
                }
            )

            stop_ev = threading.Event()
            daemon_thread = threading.Thread(
                target=run_appliance_foreground,
                kwargs={
                    "env": self.env,
                    "paths": self.paths,
                    "rsi_paths": self.rsi_paths,
                    "stop_event": stop_ev,
                },
                daemon=True,
            )
            daemon_thread.start()
            # Brief hold while no live Colab exists -> 0 recovery alerts, 0 chat calls
            time.sleep(0.45)
            self.assertEqual(len(tg.sent_messages), 0)

            # Bring brand new loopback Colab online on a fresh port and register it as warm endpoint
            fresh_url = fresh_colab.start()
            self.assertNotEqual(fresh_url, dead_url)
            t_online = time.monotonic()
            self._register_warm_endpoint_file(
                endpoint_url=fresh_url,
                model_alias="qwen3.8-27b",
                gpu_tier="H100",
            )

            # Direct probe SLA verification (`<= 1.5 s`)
            probe = probe_warm_colab_recovery(settings, [repo_a], timeout_sec=1.2, env=self.env)
            self.assertTrue(probe["available"])
            self.assertLessEqual(probe["elapsed_ms"], 1500.0)

            # Wait for live daemon to recover, emit recovery Telegram, and execute the queued turn against fresh_colab
            recovered_sec: Optional[float] = None
            deadline = t_online + 15.0
            while time.monotonic() < deadline:
                cd_now = is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)
                if not cd_now["blocked"] and fresh_colab.chat_calls >= 1 and len(tg.sent_messages) >= 1:
                    recovered_sec = time.monotonic() - t_online
                    break
                time.sleep(0.08)

            stop_ev.set()
            daemon_thread.join(timeout=6.0)

            self.assertIsNotNone(
                recovered_sec,
                f"Warm reconnect did not complete within 15s (cd={is_provider_in_cooldown('platodoom-colab', paths=self.rsi_paths)}, chats={fresh_colab.chat_calls}, msgs={tg.sent_messages})",
            )
            self.assertLessEqual(recovered_sec, 15.0)
            self.assertGreaterEqual(fresh_colab.chat_calls, 1)

            cd_final = is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)
            self.assertFalse(cd_final["in_cooldown"])
            self.assertFalse(cd_final["circuit_breaker_tripped"])
            self.assertFalse(cd_final["outage_active"])
            self.assertEqual(cd_final["consecutive_failures"], 0)

            # Strictly 1 recovery Telegram message mentioning Colab back online + model + GPU + resuming
            recovery_msgs = [m["text"] for m in tg.sent_messages if "back online" in m["text"].lower()]
            self.assertEqual(len(recovery_msgs), 1, f"Expected 1 recovery Telegram msg, got {tg.sent_messages}")
            self.assertIn("qwen3.8-27b", recovery_msgs[0])
            self.assertIn("H100", recovery_msgs[0])
            self.assertIn("resuming queued work", recovery_msgs[0].lower())
        finally:
            fresh_colab.stop()
            dead_colab.stop()
            tg.stop()

    # ------------------------------------------------------------------
    # T4: Terminal Cold-Boot Circuit Breaker (All 3 Fault Classes)
    # ------------------------------------------------------------------
    def test_t4_terminal_cold_boot_circuit_breaker_zero_repeated_selenium_spawns(self) -> None:
        cases = [
            (
                "COLAB_SESSION_LIMIT",
                "Too many sessions. Terminate an existing session to continue.",
                "session_quota",
            ),
            (
                "COLAB_VLLM_INCOMPATIBLE",
                "vLLM binary does not support native automatic context-length sizing (--max-model-len auto / -1).",
                "engine_incompatible",
            ),
            (
                "COLAB_AUTH_EXPIRED",
                "Google Colab session redirected to accounts.google.com; requires Google sign-in.",
                "auth_expired",
            ),
        ]

        repo_dir = self.tmp_dir / "repo-t4"
        _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        try:
            settings = self._configure_telegram_and_provider(
                tg=tg,
                provider_mode="platodoom-colab",
                colab_endpoint_url=None,
                allow_cold_boot=True,
                failover_policy="queue",
            )
            repo = self._enroll_repo("repo-t4", repo_dir)

            for err_code, detail, category in cases:
                with self.subTest(error_code=err_code):
                    reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=self.rsi_paths)
                    release_shared_colab_endpoint_managers()
                    tg.sent_messages.clear()
                    ensure_calls = 0

                    class _FakeSession:
                        def __init__(self, *args: Any, **kwargs: Any) -> None:
                            del args, kwargs
                            self.endpoint_url = None
                            self.bearer_token = None
                            self.gpu_tier = None

                        def try_attach_warm_endpoint(self, **kwargs: Any) -> bool:
                            del kwargs
                            return False

                        def ensure_endpoint(self, **kwargs: Any) -> None:
                            nonlocal ensure_calls
                            del kwargs
                            ensure_calls += 1
                            raise ColabColdBootError(
                                detail,
                                error_code=err_code,
                                terminal_cold_boot=True,
                                reason=detail,
                                category=category,
                            )

                        def release_lease(self) -> None:
                            pass

                    sig = {
                        "signal_id": f"telegram-task:repo-t4:{err_code}",
                        "repo_id": "repo-t4",
                        "source_type": "telegram-task",
                        "priority_tier": 1,
                        "summary": f"Test {err_code}",
                        "metadata": {"operator_request": "Run turn"},
                    }

                    with (
                        mock.patch(
                            "platodoom.rsi.omp_runner.discover_warm_colab_endpoints",
                            return_value={"match_type": "none", "candidate": None},
                        ),
                        mock.patch(
                            "scripts.provision_colab_serving.discover_warm_colab_endpoints",
                            return_value={"match_type": "none", "candidate": None},
                        ),
                        mock.patch("platodoom.rsi.omp_runner.PlatodoomSession", _FakeSession),
                    ):
                        # First turn attempts 1 cold boot, hits terminal fault, trips circuit breaker, emits 1 Telegram alert
                        res1 = execute_turn_for_signal(
                            signal=sig,
                            repo=repo,
                            repos=[repo],
                            settings=settings,
                            paths=self.paths,
                            rsi_paths=self.rsi_paths,
                            env=self.env,
                        )
                        self.assertEqual(res1["status"], "queued")
                        self.assertEqual(res1["error_code"], err_code)
                        self.assertTrue(res1.get("circuit_open"))
                        self.assertEqual(ensure_calls, 1)

                        cb = is_cold_boot_circuit_open("platodoom-colab", paths=self.rsi_paths)
                        self.assertTrue(cb["open"])
                        self.assertEqual(cb["reason_code"], err_code)

                        # Subsequent acquire(), execute_turn_for_signal(), and run_afk_cycle() MUST make 0 further Selenium calls
                        runs_before = set(p.name for p in self.paths.runs_dir.iterdir() if p.is_dir())
                        mgr = ColabEndpointManager(
                            model_alias="qwen3.8-27b",
                            workspace_dir=repo_dir,
                            env=self.env,
                            auto_provision=True,
                        )
                        with self.assertRaises(TerminalColdBootError) as ctx_err:
                            mgr.acquire()
                        self.assertEqual(ctx_err.exception.error_code, err_code)
                        self.assertTrue(ctx_err.exception.circuit_already_open)

                        res2 = execute_turn_for_signal(
                            signal=sig,
                            repo=repo,
                            repos=[repo],
                            settings=settings,
                            paths=self.paths,
                            rsi_paths=self.rsi_paths,
                            env=self.env,
                        )
                        self.assertEqual(res2["status"], "queued")
                        self.assertIsNone(res2["run_dir"])
                        self.assertTrue(res2["circuit_open"])

                        cyc = run_afk_cycle(paths=self.paths, rsi_paths=self.rsi_paths, env=self.env)
                        self.assertEqual(cyc["status"], "quota_paused")

                        runs_after = set(p.name for p in self.paths.runs_dir.iterdir() if p.is_dir())
                        self.assertEqual(runs_after, runs_before)
                        self.assertEqual(ensure_calls, 1, f"Expected strictly 1 cold-boot call for {err_code}, got {ensure_calls}")
                        self.assertEqual(len(tg.sent_messages), 1)
                        self.assertIn(err_code, tg.sent_messages[0]["text"])
                        self.assertIn("waiting for warm Colab session", tg.sent_messages[0]["text"])
        finally:
            tg.stop()

    # ------------------------------------------------------------------
    # T5: Status Telemetry, /resume, /provider set hybrid|agy & Pure AGY
    # ------------------------------------------------------------------
    def test_t5_status_telemetry_telegram_resume_provider_switch_and_pure_agy_zero_probes(self) -> None:
        repo_dir = self.tmp_dir / "repo-t5"
        _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        try:
            settings = self._configure_telegram_and_provider(
                tg=tg,
                provider_mode="platodoom-colab",
                colab_endpoint_url=None,
                allow_cold_boot=False,
                failover_policy="queue",
            )
            repo = self._enroll_repo("repo-t5", repo_dir)
            repos = [repo]

            def _trip_cb() -> None:
                record_provider_cooldown(
                    "platodoom-colab",
                    reason="COLAB_SESSION_LIMIT",
                    reason_code="COLAB_SESSION_LIMIT",
                    reason_detail="Too many sessions.",
                    terminal_cold_boot=True,
                    waiting_repos=["repo-t5"],
                    paths=self.rsi_paths,
                )

            _trip_cb()

            # 1. CLI `platodoom afk status` & `--json` render outage & circuit-breaker state clearly
            cli_text_out: List[str] = []
            rc_txt = run_afk_cli(["status"], output_fn=cli_text_out.append, env=self.env)
            self.assertEqual(rc_txt, 0)
            joined_cli = "\n".join(cli_text_out)
            self.assertIn("COLAB_SESSION_LIMIT", joined_cli)
            self.assertIn("waiting for warm Colab session", joined_cli)

            cli_json_out: List[str] = []
            rc_json = run_afk_cli(["status", "--json"], output_fn=cli_json_out.append, env=self.env)
            self.assertEqual(rc_json, 0)
            snap_json = json.loads("\n".join(cli_json_out))
            self.assertIn("platodoom-colab", snap_json["provider_outages"])
            self.assertTrue(snap_json["provider_outages"]["platodoom-colab"]["circuit_breaker_tripped"])

            # 2. Telegram `/status` via real loopback getUpdates renders outage & circuit breaker
            tg.push_owner_message("/status")
            poll_res = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                timeout_seconds=0,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertTrue(poll_res["ok"])
            self.assertEqual(poll_res["processed"], 1)
            status_reply = tg.sent_messages[-1]["text"]
            self.assertIn("COLAB_SESSION_LIMIT", status_reply)
            self.assertIn("waiting for warm Colab session", status_reply)

            # 3. Telegram `/resume` resets circuit breaker & cooldown cleanly
            tg.push_owner_message("/resume")
            poll_res = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                timeout_seconds=0,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertTrue(poll_res["ok"])
            self.assertFalse(is_cold_boot_circuit_open("platodoom-colab", paths=self.rsi_paths)["open"])
            self.assertFalse(is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)["blocked"])
            self.assertIn("circuit breaker", tg.sent_messages[-1]["text"].lower())

            # 4. Telegram `/provider set hybrid` clears Colab block & wakes queued work
            _trip_cb()
            tg.push_owner_message("/provider set hybrid")
            poll_res = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                timeout_seconds=0,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertTrue(poll_res["ok"])
            self.assertFalse(is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)["blocked"])
            self.assertEqual(poll_res["active_settings"]["providers"]["default"], "hybrid")
            self.assertIn("resuming queued work", tg.sent_messages[-1]["text"].lower())

            # 5. Telegram `/provider set agy` clears Colab block & guarantees 0 Colab probes in pure `"agy"`
            _trip_cb()
            tg.push_owner_message("/provider set agy")
            poll_res = poll_and_process_telegram_updates(
                settings=poll_res["active_settings"],
                repos=repos,
                timeout_seconds=0,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertTrue(poll_res["ok"])
            agy_settings = poll_res["active_settings"]
            self.assertEqual(agy_settings["providers"]["default"], "agy")
            self.assertFalse(is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)["blocked"])

            with mock.patch("curation.api_client.probe_colab_qwen_endpoint", side_effect=AssertionError("Must not probe Colab in pure agy!")):
                p_res = probe_warm_colab_recovery(agy_settings, repos, env=self.env)
                self.assertTrue(p_res["skipped_pure_agy"])
                self.assertFalse(p_res["available"])
                self.assertEqual(p_res["elapsed_ms"], 0.0)
                self.assertIsNone(collect_live_colab_status_summary(agy_settings, repos, env=self.env))

            # 6. CLI `platodoom afk provider set agy --json` parity clears Colab outage block
            _trip_cb()
            prov_out: List[str] = []
            rc_prov = run_afk_cli(["provider", "set", "agy", "--json"], output_fn=prov_out.append, env=self.env)
            self.assertEqual(rc_prov, 0)
            prov_payload = json.loads("\n".join(prov_out))
            self.assertTrue(prov_payload["cleared_colab_outage"])
            self.assertFalse(is_provider_in_cooldown("platodoom-colab", paths=self.rsi_paths)["blocked"])
        finally:
            tg.stop()

    # ------------------------------------------------------------------
    # T6: Part-2 Preserved Work Compatibility Inside Consolidated Alert
    # ------------------------------------------------------------------
    def test_t6_part2_preserved_work_compatibility_in_consolidated_outage_alert(self) -> None:
        repo_a_dir = self.tmp_dir / "repo-t6a"
        repo_b_dir = self.tmp_dir / "repo-t6b"
        _init_git_repo(repo_a_dir)
        _init_git_repo(repo_b_dir)
        tg = _LoopbackTelegram()
        tg.start()

        # Custom loopback Colab returning valid Part 2 control-plane schemas, then dropping 503 on Judge
        class _DropOnJudgeColab(_ToggleableLoopbackColab):
            def _response_for_prompt(self, prompt_text: str) -> Dict[str, Any]:
                low = prompt_text.lower()
                if "spec-reviewer" in low or "sufficiency_assessment" in low:
                    return {
                        "outcome": "approved-as-is",
                        "sufficiency_assessment": "sufficient",
                        "spec_intent": "feature",
                        "verified_evidence": [{"path": "specs/001-cli.md", "detail": "CLI greeting spec"}],
                        "refinement_addendum": None,
                        "questions": [],
                        "verification_plan": {"target": "cli", "expected_outputs": ["app.py prints HELLO_FS044_P3_OK"]},
                        "allow_test_modification": False,
                        "summary": "Spec approved for Part 3 preserved-work test.",
                    }
                if "holdout-planner" in low or "holdout_scenarios" in low:
                    scenarios = []
                    for idx, cat in enumerate(
                        ["primary_journey", "empty_state", "invalid_input", "repeat_run", "boundary_stress"],
                        start=1,
                    ):
                        scenarios.append(
                            {
                                "id": f"H{idx}",
                                "category": cat,
                                "title": f"Verify CLI {cat}",
                                "description": f"Run app.py ({cat})",
                                "expected_outcome": "Prints HELLO_FS044_P3_OK",
                                "applicable_surfaces": ["cli"],
                                "probe": {
                                    "kind": "cli_commands",
                                    "gui_steps": [],
                                    "cli_commands": [
                                        {
                                            "argv": [sys.executable, "{worktree}/app.py"],
                                            "stdin": None,
                                            "expect_exit": "zero",
                                            "expect_stdout_regex": "HELLO_FS044_P3_OK",
                                            "expect_stderr_regex": None,
                                            "repeat_count": 1,
                                            "isolated_tmp_cwd": True,
                                        }
                                    ],
                                },
                            }
                        )
                    return {
                        "visible_user_checklist": [
                            "Update app.py to print HELLO_FS044_P3_OK",
                            "Ensure validation report marks STATUS: PASS",
                        ],
                        "holdout_scenarios": scenarios,
                    }
                if "disjoint_file_ownership_notes" in low or "stage_mcp_allowlist" in low:
                    return {
                        "seed_path": "specs/001-cli.md",
                        "enabled_agents": ["architecture-implementer", "e2e-validator"],
                        "stage_models": {
                            "architecture-implementer": "active",
                            "e2e-validator": "active",
                        },
                        "stage_mcp_allowlist": {
                            "architecture-implementer": [],
                            "e2e-validator": [],
                        },
                        "disjoint_file_ownership_notes": {
                            "architecture-implementer": "Owns app.py",
                        },
                        "max_pipeline_iterations": 1,
                        "verification_profile": "cli",
                        "rationale": "Minimal single-agent build + validation plan.",
                    }
                return super()._response_for_prompt(prompt_text)

        colab = _DropOnJudgeColab(offline_on_stage="satisfaction-judge")
        colab_url = colab.start()
        try:
            self._configure_telegram_and_provider(
                tg=tg,
                provider_mode="platodoom-colab",
                colab_endpoint_url=colab_url,
                allow_cold_boot=False,
                failover_policy="queue",
            )
            self._enroll_repo("repo-t6a", repo_a_dir)
            self._enroll_repo("repo-t6b", repo_b_dir)

            def _stage_a_runner(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                if role == "architecture-implementer":
                    (wt / "app.py").write_text("print('HELLO_FS044_P3_OK')\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    rep.write_text("STATUS: PASS\nVerified.\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                return {"log_path": str(kw["log_path"])}

            res = run_single_spec_turn(
                "repo-t6a",
                "specs/001-cli.md",
                max_polish_rounds=2,
                task_runner=_stage_a_runner,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertEqual(res["status"], "queued")
            self.assertEqual(res["error_code"], "COLAB_UNAVAILABLE")
            branch = res["preserved_branch"]
            sha = res["preserved_commit_sha"]
            self.assertIsNotNone(branch)
            self.assertIsNotNone(sha)
            self.assertEqual(branch, f"afk-saved/{res['turn_id']}")

            # Second repo hitting cooldown immediately MUST emit 0 duplicate Telegram alerts
            res_b = run_single_spec_turn(
                "repo-t6b",
                "specs/001-cli.md",
                max_polish_rounds=1,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertEqual(res_b["status"], "queued")
            self.assertIsNone(res_b["run_dir"])

            queued_msgs = [m["text"] for m in tg.sent_messages if "Queued" in m["text"]]
            self.assertEqual(len(queued_msgs), 1)
            self.assertIn(branch, queued_msgs[0])
            self.assertIn(sha, queued_msgs[0])
            self.assertIn("repo-t6a", queued_msgs[0])
            self.assertIn("repo-t6b", queued_msgs[0])
        finally:
            colab.stop()
            tg.stop()

    # ------------------------------------------------------------------
    # T7: Outer-Loop RSI Deduplication, Zero Empty-Transcript Improve,
    #     Bounded Quota Queue (<= 5) & Standalone RSI AFK Fast-Path
    # ------------------------------------------------------------------
    def test_t7_outer_loop_rsi_dedup_zero_empty_transcript_improve_bounded_quota_queue_and_standalone_afk(self) -> None:
        settings = self._configure_telegram_and_provider(
            provider_mode="platodoom-colab",
            colab_endpoint_url=None,
            allow_cold_boot=False,
            failover_policy="queue",
        )

        # 1. Record 15 consecutive identical zero-transcript provider outages with varying run IDs/URLs/ports
        for i in range(1, 16):
            res = record_turn_failure_event(
                {
                    "event_id": f"tfe-20261227T21{i:02d}00-001-abcd",
                    "turn_id": f"20261227T21{i:02d}00-001-abcd",
                    "repo_id": "demo-app",
                    "signal_id": "human-spec:demo-app:specs/001.md@abc",
                    "failure_category": "queued",
                    "error_code": "COLAB_SESSION_LIMIT",
                    "summary": f"Colab endpoint https://tunnel-{i}.trycloudflare.com:844{i % 10}/v1 failed at 2026-12-27T21:{i:02d}:00Z: Too many sessions. Terminate an existing session to continue.",
                    "session_ids": [],
                    "outage_episode_id": "2026-12-27T21:00:00.000Z",
                },
                paths=self.rsi_paths,
            )
            if i == 1:
                self.assertTrue(res["recorded"])
                self.assertFalse(res["deduplicated"])
            else:
                self.assertFalse(res["recorded"])
                self.assertTrue(res["deduplicated"])

        uf_doc = load_unreviewed_failures(paths=self.rsi_paths)
        self.assertEqual(len(uf_doc["turn_failure_events"]), 1)
        self.assertEqual(uf_doc["turn_failure_events"][0]["occurrence_count"], 15)

        stats = get_unreviewed_failure_stats(paths=self.rsi_paths)
        self.assertEqual(stats["unreviewed_turn_failure_count"], 0)
        self.assertEqual(stats["unreviewed_infra_outage_count"], 1)

        # 2. Both evaluate_and_maybe_run_improve AND direct run_improve_stage MUST spawn 0 worktrees/Colab/LLM calls
        with mock.patch("platodoom.rsi.improve.run_omp_rsi_turn", side_effect=AssertionError("Must not call LLM for empty-transcript outage!")):
            eval_res = evaluate_and_maybe_run_improve(
                settings=settings,
                rsi_paths=self.rsi_paths,
                afk_paths=self.paths,
                env=self.env,
            )
            self.assertFalse(eval_res["triggered"])
            self.assertEqual(eval_res["reasons"], [])

            direct_res = run_improve_stage(
                SimpleNamespace(run_id="imp-outage-only", fleet="colab", dry_run=True),
                {"run_id": "imp-outage-only", "entries": []},
                endpoint_mgr=None,
                logger=None,
                cancel_event=threading.Event(),
                paths=self.rsi_paths,
                standalone=True,
                turn_failure_events=uf_doc["turn_failure_events"],
            )
            self.assertTrue(direct_res["skipped_zero_failures"])
            self.assertTrue(direct_res["skipped_outage_only"])
            self.assertFalse((self.rsi_paths.worktrees_dir / "imp-outage-only").exists())

        # 3. Bounded quota-queue hygiene: 0 increments during cooldown, <= 5 real post-cooldown attempts -> expired
        mf_path = self.rsi_paths.runs_dir / "score-q-run" / "manifest.json"
        ensure_dir_cached(mf_path.parent)
        write_atomic_json(
            mf_path,
            {"run_id": "score-q-run", "mode": "afk-post-turn", "sessions": [{"session_id": "s-1"}]},
            mode=0o600,
        )
        enqueue_quota_work(
            {
                "id": "qq-score-bounded",
                "kind": "score",
                "provider": "platodoom-colab",
                "run_id": "score-q-run",
                "manifest_path": str(mf_path),
            },
            increment_attempt=False,
            paths=self.rsi_paths,
        )
        # Put platodoom-colab in active cooldown
        record_provider_cooldown(
            "platodoom-colab",
            cooldown_sec=300.0,
            reason="COLAB_UNAVAILABLE",
            reason_code="COLAB_UNAVAILABLE",
            paths=self.rsi_paths,
        )

        score_calls = 0

        def _failing_score_stage(*args: Any, **kwargs: Any) -> Dict[str, Any]:
            nonlocal score_calls
            del args, kwargs
            score_calls += 1
            return {
                "run_id": "score-q-run",
                "entries": [],
                "quota_paused": None,
                "endpoint_paused": {
                    "error": "Colab endpoint offline",
                    "error_code": "COLAB_UNAVAILABLE",
                    "cooldown_recorded": True,
                },
            }

        with mock.patch("platodoom.afk.outer_loop_hook.run_score_stage", side_effect=_failing_score_stage):
            # 5 drain ticks DURING cooldown -> 0 score calls, attempts remains strictly 0!
            for _ in range(5):
                dr = drain_due_quota_queue(settings, rsi_paths=self.rsi_paths, afk_paths=self.paths, env=self.env)
                self.assertEqual(dr["drained_scoring"], 0)
            self.assertEqual(score_calls, 0)
            it_mid = next(it for it in load_quota_queue(paths=self.rsi_paths)["pending_items"] if it["id"] == "qq-score-bounded")
            self.assertEqual(it_mid["attempts"], 0)

            # Now simulate 7 post-cooldown drain rounds (clearing cooldown & advancing not_before between attempts)
            for attempt_round in range(1, 8):
                clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=self.rsi_paths)
                # Make item immediately due on disk (simulating backoff elapsed)
                qq_file = self.rsi_paths.state_dir / "quota-queue.json"
                qq_raw = read_json_safe(qq_file)
                for p_it in qq_raw["pending_items"]:
                    if p_it["id"] == "qq-score-bounded":
                        p_it["not_before_iso"] = "2020-01-01T00:00:00.000Z"
                write_atomic_json(qq_file, qq_raw, mode=0o600)
                drain_due_quota_queue(settings, rsi_paths=self.rsi_paths, afk_paths=self.paths, env=self.env)

            # Strictly capped at MAX_QUOTA_QUEUE_ATTEMPTS (5), then status == 'expired'
            self.assertEqual(score_calls, MAX_QUOTA_QUEUE_ATTEMPTS)
            it_end = next(it for it in load_quota_queue(paths=self.rsi_paths)["pending_items"] if it["id"] == "qq-score-bounded")
            self.assertEqual(it_end["attempts"], MAX_QUOTA_QUEUE_ATTEMPTS)
            self.assertEqual(it_end["status"], "expired")
            self.assertIsNotNone(it_end["expired_at"])
            self.assertEqual(get_due_quota_work(paths=self.rsi_paths), [])

        # 4. Standalone `platodoom/rsi/afk.py:run_afk_cycle` cooldown fast-path (0 run dirs, 0 Colab boots)
        record_provider_cooldown(
            "platodoom-colab",
            cooldown_sec=300.0,
            reason="COLAB_SESSION_LIMIT",
            reason_code="COLAB_SESSION_LIMIT",
            terminal_cold_boot=True,
            paths=self.rsi_paths,
        )
        # Create one eligible unscored session in genuine `<scan_root>/.platodoom/sessions/<slug>/omp/` layout
        scan_root = self.tmp_dir / "standalone-workspace"
        sess_dir = scan_root / ".platodoom" / "sessions" / "20261227-genuine-chat"
        omp_dir = sess_dir / "omp"
        omp_dir.mkdir(parents=True, exist_ok=True)
        chat_file = omp_dir / "chat.jsonl"
        chat_file.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "type": "session",
                            "id": "20261227-genuine-chat",
                            "cwd": str(scan_root),
                            "timestamp": "2026-12-27T20:00:00.000Z",
                        }
                    ),
                    json.dumps(
                        {
                            "type": "message",
                            "timestamp": "2026-12-27T20:00:01.000Z",
                            "message": {
                                "role": "user",
                                "content": [{"type": "text", "text": "Fix parser bug in app.py"}],
                            },
                        }
                    ),
                    json.dumps(
                        {
                            "type": "message",
                            "timestamp": "2026-12-27T20:00:02.000Z",
                            "message": {
                                "role": "assistant",
                                "content": [{"type": "text", "text": "Fixed parser bug and verified tests."}],
                            },
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        old_mtime = time.time() - 1800.0
        os.utime(chat_file, (old_mtime, old_mtime))

        runs_before_standalone = set(p.name for p in self.rsi_paths.runs_dir.iterdir() if p.is_dir()) if self.rsi_paths.runs_dir.exists() else set()
        with mock.patch(
            "platodoom.rsi.afk.discover_warm_colab_endpoints",
            return_value={"match_type": "none", "candidate": None},
        ):
            sa_res = run_standalone_rsi_afk_cycle(
                SimpleNamespace(fleet="colab", model="qwen3.8-27b", force_rescore=False),
                AfkLoopConfig(sources="platodoom", include_recent=True, scan_roots=(scan_root,)),
                paths=self.rsi_paths,
                env=self.env,
            )
        self.assertEqual(sa_res["action"], "cooldown_paused")
        self.assertIsNone(sa_res["run_id"])
        self.assertEqual(sa_res["colab_boots"], 0)
        self.assertEqual(sa_res["llm_calls"], 0)
        self.assertTrue(sa_res["circuit_open"])
        runs_after_standalone = set(p.name for p in self.rsi_paths.runs_dir.iterdir() if p.is_dir()) if self.rsi_paths.runs_dir.exists() else set()
        self.assertEqual(runs_after_standalone, runs_before_standalone)


if __name__ == "__main__":
    unittest.main()
