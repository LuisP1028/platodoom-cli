"""Live isolated runtime verification matrix for FS-026 Part 1 of 2 (AFK Foundation).

Covers all 9 live runtime verification groups in `architecture-and-dag.md` §7 using real
temp directories, real local git repositories, real loopback HTTP Telegram Bot API and
GitHub Webhook servers, real POSIX locks and process groups, real Unix-domain sockets,
and real stdio JSON-RPC 2.0 MCP echo servers — with zero writes to `~/.rsi/`, live
`~/.platodoom/`, or `/Users/diesel/Desktop/myCastle`, zero `agy` binary required on PATH,
and zero stray processes or sockets left behind.
"""

from __future__ import annotations

import datetime as _dt
import io
import json
import os
import re
import socket
import stat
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

from platodoom import afk
from platodoom import bundle as plato_bundle
from platodoom import onboarding as root_onboarding
from platodoom import security as plato_security
from platodoom.afk.chores import (
    ChoreCalendarTicker,
    evaluate_due_calendar_chores,
    evaluate_event_chores_for_repo,
    validate_propose_chore_output,
)
from platodoom.afk.cli import run_afk_cli
from platodoom.afk.config_schema import (
    SchemaValidationError,
    append_enrolled_repo,
    default_settings_dict,
    ensure_default_afk_configs,
    load_and_validate_repos,
    load_and_validate_settings,
    upsert_settings_providers_config,
    validate_repos_object,
    validate_settings_object,
)
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.human_questions import (
    escalate_task_to_human,
    get_open_human_questions,
    load_human_questions_store,
    poll_and_process_telegram_updates,
)
from platodoom.afk.local_watchers import LocalWatchers
from platodoom.afk.onboarding import setup_telegram_auth, setup_webhook_tunnel_config
from platodoom.afk.paths import resolve_afk_paths, resolve_env_secret, upsert_afk_env_secret
from platodoom.afk.process_groups import (
    is_process_group_alive,
    spawn_detached_process_group,
    teardown_process_group,
)
from platodoom.afk.provider_status import collect_live_colab_status_summary
from platodoom.afk.schedule import (
    LAUNCHD_LABEL,
    get_launchd_drain_schedule_status,
    remove_launchd_drain_schedule,
    set_launchd_drain_schedule,
)
from platodoom.afk.sleep_wake import SleepWakeMonitor
from platodoom.afk.state import (
    PidLockContentionError,
    acquire_exclusive_pid_lock,
    inspect_pid_lock,
    load_afk_state,
    record_task_attempt,
    update_afk_state,
)
from platodoom.afk.suggestions import (
    get_open_suggestions,
    load_suggestions_store,
    publish_suggestion_card,
    scan_diff_for_todo_suggestions,
)
from platodoom.afk.tools.cli import run_tools_cli
from platodoom.afk.tools.mcp_session import (
    MAX_SUN_PATH_BYTES,
    allocate_session_socket_path,
    get_mcp_sessions_status,
    start_mcp_session,
    stop_mcp_session,
    teardown_turn_sessions,
)
from platodoom.afk.tools.turn_state import (
    StatefulCapExceededError,
    disable_mcp_in_turn_state,
    enable_mcp_in_turn_state,
    merge_effective_allowed_mcp_servers,
    read_turn_state,
)
from platodoom.afk.triggers.exploratory_qa_scheduler import scan_exploratory_qa_trigger
from platodoom.afk.triggers.github_scanner import (
    build_batch_github_graphql_query,
    parse_batch_github_graphql_response,
)
from platodoom.afk.triggers.goals_scanner import scan_goals_trigger
from platodoom.afk.triggers.index import scan_all_repos, select_next_work_candidate
from platodoom.afk.triggers.live_error_scanner import scan_mac_server_logs
from platodoom.afk.triggers.manual_queue_scanner import scan_manual_queue_trigger
from platodoom.afk.triggers.specs_scanner import scan_specs_trigger
from platodoom.afk.tunnel import (
    TunnelIsolationError,
    generate_opaque_tunnel_name,
    generate_opaque_webhook_hostname,
    validate_tunnel_identifiers,
    verify_tunnel_isolation,
    write_cloudflared_ingress_config,
)
from platodoom.afk.webhook_server import (
    WebhookServer,
    compute_webhook_signature,
)
from platodoom.rsi.config import resolve_rsi_paths
from platodoom.rsi.state import load_human_feedback_events

REPO_ROOT = Path(__file__).resolve().parents[1]


class LoopbackTelegramServer:
    """Real loopback HTTP server emulating Telegram Bot API (`getMe`, `sendMessage`, `getUpdates`, `setMyCommands`)."""

    def __init__(self, expected_token: str, bot_username: str = "platodoom_test_bot") -> None:
        self.expected_token = expected_token
        self.bot_username = bot_username
        self._lock = threading.Lock()
        self.sent_messages: List[Dict[str, Any]] = []
        self.pending_updates: List[Dict[str, Any]] = []
        self._next_msg_id = 100
        self._next_update_id = 1
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def push_update(
        self,
        *,
        chat_id: int,
        user_id: int,
        text: str,
        reply_to_message_id: Optional[int] = None,
        is_bot: bool = False,
    ) -> int:
        with self._lock:
            uid = self._next_update_id
            self._next_update_id += 1
            msg_id = 5000 + uid
            msg: Dict[str, Any] = {
                "message_id": msg_id,
                "chat": {"id": chat_id, "type": "private"},
                "from": {"id": user_id, "is_bot": is_bot, "username": f"user_{user_id}"},
                "text": text,
            }
            if reply_to_message_id is not None:
                msg["reply_to_message"] = {"message_id": reply_to_message_id}
            self.pending_updates.append({"update_id": uid, "message": msg})
            return uid

    def start(self) -> str:
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _reply(self, code: int, body: Dict[str, Any]) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self) -> None:
                prefix = f"/bot{outer.expected_token}/"
                if not self.path.startswith(prefix):
                    self._reply(401, {"ok": False, "description": "Unauthorized"})
                    return
                method = self.path[len(prefix) :].split("?", 1)[0]
                clen = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(clen) if clen > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8")) if raw else {}

                if method == "getMe":
                    self._reply(
                        200,
                        {"ok": True, "result": {"id": 999999, "is_bot": True, "username": outer.bot_username}},
                    )
                    return
                if method == "setMyCommands":
                    self._reply(200, {"ok": True, "result": True})
                    return
                if method == "sendMessage":
                    with outer._lock:
                        mid = outer._next_msg_id
                        outer._next_msg_id += 1
                        rec = {"message_id": mid, **payload}
                        outer.sent_messages.append(rec)
                    self._reply(200, {"ok": True, "result": {"message_id": mid, "text": payload.get("text", "")}})
                    return
                if method == "getUpdates":
                    offset = payload.get("offset")
                    with outer._lock:
                        if isinstance(offset, int):
                            outer.pending_updates = [
                                u for u in outer.pending_updates if int(u["update_id"]) >= offset
                            ]
                        batch = list(outer.pending_updates)
                    self._reply(200, {"ok": True, "result": batch})
                    return
                self._reply(404, {"ok": False, "description": f"Unknown method {method}"})

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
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
            self._thread.join(timeout=2.0)
            self._thread = None


def _init_git_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["git", "init", "-b", "main"], cwd=str(path), capture_output=True, text=True)
    if r.returncode != 0:
        subprocess.run(["git", "init"], cwd=str(path), check=True, capture_output=True)
        subprocess.run(["git", "checkout", "-b", "main"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test Operator"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@local.invalid"], cwd=str(path), check=True, capture_output=True)


def _git_commit_file(path: Path, rel: str, content: str, msg: str) -> str:
    fp = path / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", rel], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", msg], cwd=str(path), check=True, capture_output=True)
    out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(path), text=True).strip()
    return out


def _http_post_raw(
    url: str,
    body: bytes,
    headers: Optional[Dict[str, str]] = None,
    method: str = "POST",
) -> Tuple[int, str]:
    req = urllib.request.Request(url, data=body if method != "GET" else None, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        try:
            return int(err.code), err.read().decode("utf-8", errors="replace")
        finally:
            err.close()


def _build_isolated_env(tmp_dir: Path, *, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    # Strip any directory containing `agy` if present, keep python3 & git reachable
    base_path_parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and not (Path(p) / "agy").exists()]
    py_dir = str(Path(sys.executable).parent)
    if py_dir not in base_path_parts:
        base_path_parts.insert(0, py_dir)
    if "/usr/bin" not in base_path_parts:
        base_path_parts.append("/usr/bin")
    env = {
        "HOME": str(tmp_dir / "home"),
        "PATH": os.pathsep.join(base_path_parts),
        "PLATODOOM_AFK_HOME": str(tmp_dir / "afk_home"),
        "PLATODOOM_RSI_HOME": str(tmp_dir / "rsi_home"),
        "PLATODOOM_AFK_PROJECTS_DIR": str(tmp_dir / "projects"),
        "PLATODOOM_HOME": str(tmp_dir / "plato_home"),
        "PLATODOOM_SKILLS_DIR": str(tmp_dir / "user_skills"),
        "GH_BIN": "/nonexistent-gh-for-isolated-tests",
        "PYTHONPATH": str(REPO_ROOT),
    }
    if extra:
        env.update(extra)
    Path(env["HOME"]).mkdir(parents=True, exist_ok=True)
    return env


class TestFS026Part1AfkFoundation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="fs026_part1_")
        self.tmp_dir = Path(self._tmp.name).resolve()
        self.env = _build_isolated_env(self.tmp_dir)
        self.paths = resolve_afk_paths(env=self.env)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # =========================================================================
    # Group 1: Isolation, 0600/0700 Permissions & De-Personalization Audit
    # =========================================================================
    def test_01_isolation_permissions_security_and_depersonalization(self) -> None:
        # User-global precedence even when PLATODOOM_HOME_IS_WORKSPACE=1
        ws_env = {
            **self.env,
            "PLATODOOM_HOME": str(self.tmp_dir / "workspace" / ".platodoom"),
            "PLATODOOM_HOME_IS_WORKSPACE": "1",
            "PLATODOOM_WORKSPACE_HOME": str(self.tmp_dir / "workspace" / ".platodoom"),
            "PLATODOOM_USER_HOME": str(self.tmp_dir / "user_global_plato"),
        }
        ws_env.pop("PLATODOOM_AFK_HOME", None)
        resolved_ws = resolve_afk_paths(env=ws_env)
        self.assertEqual(resolved_ws.afk_home, (self.tmp_dir / "user_global_plato" / "afk").resolve())

        # Ensure 0700 dirs and 0600 files
        ensure_default_afk_configs(self.paths)
        upsert_afk_env_secret("TELEGRAM_BOT_TOKEN", "123456789:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPPQQRR", paths=self.paths, env=self.env)
        update_afk_state(lambda d: d.__setitem__("factory_paused", False), state_path=self.paths.afk_state_path)

        for d in (self.paths.afk_home, self.paths.state_dir, self.paths.runs_dir, self.paths.logs_dir):
            self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700, f"Dir {d} must be 0700")
        for f in (self.paths.env_file, self.paths.settings_path, self.paths.repos_path, self.paths.afk_state_path):
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600, f"File {f} must be 0600")

        # Security denylist & display sanitization
        self.assertTrue(plato_security.is_denylisted_secret_path("/Users/any/.platodoom/afk/.env"))
        self.assertTrue(plato_security.is_denylisted_secret_path("/Users/any/.platodoom/afk/settings.json"))
        self.assertTrue(plato_security.is_denylisted_secret_path("/Users/any/.platodoom/afk/cloudflared-webhook-creds.json"))
        san = plato_security.sanitize_record_for_display(
            {"telegram_bot_token": "123456789:SECRET", "afk_webhook_secret": "supersecret123", "ok": True}
        )
        self.assertIsNone(san["telegram_bot_token"])
        self.assertIsNone(san["afk_webhook_secret"])

        # Static de-personalization audit across all 59 modules in platodoom/afk/
        forbidden_literals = (
            "platodoom.com",
            "1e915170-f148-40e2-a5cf-bf97bc7c8442",
            "/Users/diesel",
            "com.mycastle",
            "myCastle",
            "MyCastle",
        )
        afk_files = list((REPO_ROOT / "platodoom" / "afk").rglob("*.py"))
        self.assertEqual(len(afk_files), 59)
        for py_file in afk_files:
            content = py_file.read_text(encoding="utf-8")
            for bad in forbidden_literals:
                self.assertNotIn(bad, content, f"Forbidden personal literal {bad!r} found in {py_file}")

    # =========================================================================
    # Group 2: Fail-Fast Config Schema & Live Catalog Validation
    # =========================================================================
    def test_02_schema_validation_live_catalog_and_diffusion_rejection(self) -> None:
        settings, _ = ensure_default_afk_configs(self.paths)
        self.assertEqual(settings["providers"]["default"], "platodoom-colab")
        self.assertEqual(settings["providers"]["failover_policy"], "queue")
        self.assertIsNone(settings["tunnel"]["zone_domain"])
        self.assertNotIn("secondary", settings["providers"])
        self.assertNotIn("optional_colab_enabled", settings["providers"])
        self.assertNotIn("hf_default_model", settings["providers"])

        # Unknown key rejected fail-fast
        bad_unknown = default_settings_dict(self.paths)
        bad_unknown["providers"]["hf_default_model"] = "legacy"
        with self.assertRaises(SchemaValidationError):
            validate_settings_object(bad_unknown)

        # Diffusion / image models rejected fail-fast without corrupting disk
        before_bytes = self.paths.settings_path.read_bytes()
        for bad_model in ("z-image-turbo", "flux-klein-4b", "nonexistent-llm-xyz"):
            with self.assertRaises(SchemaValidationError):
                upsert_settings_providers_config(
                    {"platodoom_model": bad_model},
                    settings_path=self.paths.settings_path,
                    paths=self.paths,
                )
        self.assertEqual(self.paths.settings_path.read_bytes(), before_bytes)

        # Valid catalog LLM accepted
        updated = upsert_settings_providers_config(
            {"platodoom_model": "qwen-9b"},
            settings_path=self.paths.settings_path,
            paths=self.paths,
        )
        self.assertEqual(updated["providers"]["platodoom_model"], "qwen-9b")

        # Repos: local-only (github_slug=None) accepted; max_pipeline_iterations forbidden; max_agents 1..18
        local_repo = self.tmp_dir / "local-demo"
        _init_git_repo(local_repo)
        valid_repos = validate_repos_object(
            {
                "version": 1,
                "repos": [
                    {
                        "id": "local-demo",
                        "local_path": str(local_repo),
                        "github_slug": None,
                        "mode": "active",
                        "default_branch": "main",
                        "afk_branch": "afk",
                        "interface_type": "cli",
                        "runtime": {"bootstrap": True},
                        "max_agents": 4,
                    }
                ],
            },
            check_paths_exist=True,
        )
        self.assertIsNone(valid_repos["repos"][0]["github_slug"])

        with self.assertRaises(SchemaValidationError) as ctx_iter:
            validate_repos_object(
                {
                    "version": 1,
                    "repos": [
                        {
                            "id": "local-demo",
                            "local_path": str(local_repo),
                            "github_slug": None,
                            "mode": "active",
                            "default_branch": "main",
                            "afk_branch": "afk",
                            "interface_type": "cli",
                            "runtime": {"bootstrap": True},
                            "max_pipeline_iterations": 2,
                        }
                    ],
                },
                check_paths_exist=True,
            )
        self.assertIn("max_pipeline_iterations", str(ctx_iter.exception))

        with self.assertRaises(SchemaValidationError):
            validate_repos_object(
                {
                    "version": 1,
                    "repos": [
                        {
                            "id": "local-demo",
                            "local_path": str(local_repo),
                            "github_slug": None,
                            "mode": "active",
                            "default_branch": "main",
                            "afk_branch": "afk",
                            "interface_type": "cli",
                            "runtime": {"bootstrap": True},
                            "max_agents": 19,
                        }
                    ],
                },
                check_paths_exist=True,
            )

    # =========================================================================
    # Group 3: Pure-agy Zero-Colab-Probe & < 1.0 s Status/Preflight Latency
    # =========================================================================
    def test_03_pure_agy_zero_colab_probe_and_fast_status_preflight(self) -> None:
        ensure_default_afk_configs(self.paths)
        upsert_settings_providers_config({"default": "agy"}, settings_path=self.paths.settings_path, paths=self.paths)
        settings = load_and_validate_settings(self.paths.settings_path, paths=self.paths)["settings"]

        from platodoom import leases as plato_leases

        orig_leases = plato_leases.list_all_endpoint_leases
        calls: List[str] = []

        def _trap_leases(*a: Any, **kw: Any) -> Any:
            calls.append("leases")
            return orig_leases(*a, **kw)

        plato_swarm = None
        orig_swarm = None
        try:
            from platodoom import swarm as _swarm_mod

            plato_swarm = _swarm_mod
            orig_swarm = _swarm_mod.list_active_sessions

            def _trap_swarm(*a: Any, **kw: Any) -> Any:
                calls.append("swarm")
                return orig_swarm(*a, **kw)

            plato_swarm.list_active_sessions = _trap_swarm  # type: ignore[assignment]
        except ImportError:
            plato_swarm = None

        plato_leases.list_all_endpoint_leases = _trap_leases  # type: ignore[assignment]
        try:
            self.assertIsNone(collect_live_colab_status_summary(settings, [], env=self.env))
            self.assertEqual(calls, [], "Pure agy mode must make ZERO Colab/lease probes")
        finally:
            if plato_swarm is not None and orig_swarm is not None:
                plato_swarm.list_active_sessions = orig_swarm  # type: ignore[assignment]
            plato_leases.list_all_endpoint_leases = orig_leases  # type: ignore[assignment]

        # Status & preflight latency < 1.0 s
        out_status: List[str] = []
        t0 = time.monotonic()
        rc_s = run_afk_cli(["status", "--json"], output_fn=out_status.append, env=self.env)
        dt_s = time.monotonic() - t0
        self.assertEqual(rc_s, 0)
        self.assertLess(dt_s, 1.0)
        st_json = json.loads("\n".join(out_status))
        self.assertTrue(st_json["ok"])
        self.assertIsNone(st_json["live_colab"])

        out_pre: List[str] = []
        t1 = time.monotonic()
        rc_p = run_afk_cli(["preflight", "--json"], output_fn=out_pre.append, env=self.env)
        dt_p = time.monotonic() - t1
        self.assertEqual(rc_p, 0)
        self.assertLess(dt_p, 1.0)
        pre_json = json.loads("\n".join(out_pre))
        self.assertTrue(pre_json["ok"])

        # Root onboarding get_auth_status includes non-breaking masked 'afk' key
        root_status = root_onboarding.get_auth_status(env=self.env)
        self.assertIn("afk", root_status)
        self.assertEqual(root_status["afk"]["provider_default"], "agy")

    # =========================================================================
    # Group 4: Loopback Telegram Onboarding + Full Control Plane + Same-Batch Refresh
    # =========================================================================
    def test_04_loopback_telegram_onboarding_commands_same_batch_and_q_s_cards(self) -> None:
        bot_token = "987654321:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPP1122"
        tg_srv = LoopbackTelegramServer(expected_token=bot_token, bot_username="plato_factory_bot")
        api_base = tg_srv.start()
        try:
            tg_env = {**self.env, "PLATODOOM_AFK_TELEGRAM_API_BASE_URL": api_base}

            # 4a. Auto-capture onboarding flow (/start from owner)
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/start")
            out_setup: List[str] = []
            rc = run_afk_cli(
                [
                    "telegram",
                    "setup",
                    "--token",
                    bot_token,
                    "--auto-capture",
                    "--capture-timeout",
                    "5",
                    "--api-base-url",
                    api_base,
                    "--non-interactive",
                    "--json",
                ],
                output_fn=out_setup.append,
                env=tg_env,
            )
            self.assertEqual(rc, 0, "\n".join(out_setup))
            setup_text = "\n".join(out_setup)
            self.assertNotIn(bot_token, setup_text, "Raw Telegram token must NEVER appear in output")
            setup_doc = json.loads(setup_text)
            self.assertTrue(setup_doc["ok"])
            self.assertEqual(setup_doc["chat_id"], "424242")
            self.assertTrue(setup_doc["confirmation_sent"])
            self.assertEqual(stat.S_IMODE(self.paths.env_file.stat().st_mode), 0o600)

            # Explicit chat_id & test ping via CLI
            out_test: List[str] = []
            self.assertEqual(
                run_afk_cli(["telegram", "test", "--json"], output_fn=out_test.append, env=tg_env),
                0,
            )
            self.assertTrue(json.loads("\n".join(out_test))["ok"])

            # 4b. Unauthorized non-owner rejected with 0 replies & recorded in unauthorized_attempts
            sent_before = len(tg_srv.sent_messages)
            tg_srv.push_update(chat_id=999999, user_id=999999, text="/status")
            settings = load_and_validate_settings(self.paths.settings_path, paths=self.paths)["settings"]
            repos = load_and_validate_repos(self.paths.repos_path, check_paths_exist=False, paths=self.paths)["repos"]
            res_unauth = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=resolve_rsi_paths(env=tg_env),
                env=tg_env,
            )
            self.assertEqual(res_unauth["unauthorized"], 1)
            self.assertEqual(res_unauth["processed"], 0)
            self.assertEqual(len(tg_srv.sent_messages), sent_before)
            q_store = load_human_questions_store(self.paths.human_questions_path)
            self.assertEqual(len(q_store["unauthorized_attempts"]), 1)

            # 4c. Full owner command suite including /new (local-only git repo bootstrap), /task, typo suggestion, /rsi, /pause, /resume
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/help")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/new demo-app --agents 3: minimalist cli tool")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/task demo-app --agents 4 add tests")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="demo-app: fix lint")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="demo-ap: check typo")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/repos all")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/rsi tighten judge rubric")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/pause")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/resume")

            res_cmds = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=resolve_rsi_paths(env=tg_env),
                env=tg_env,
            )
            self.assertEqual(res_cmds["processed"], 9)
            # Verify real local git repo created + enrolled
            new_repo_dir = Path(tg_env["PLATODOOM_AFK_PROJECTS_DIR"]) / "demo-app"
            self.assertTrue((new_repo_dir / ".git").is_dir())
            self.assertTrue((new_repo_dir / "QUALITY.md").is_file())
            self.assertTrue((new_repo_dir / "specs" / "001-initial-build.md").is_file())
            enrolled_now = load_and_validate_repos(self.paths.repos_path, check_paths_exist=True, paths=self.paths)["repos"]
            self.assertEqual(len(enrolled_now), 1)
            self.assertEqual(enrolled_now[0]["id"], "demo-app")
            self.assertEqual(enrolled_now[0]["max_agents"], 4)  # Updated by /task --agents 4 in SAME batch!

            # Verify typo suggestion was sent
            all_sent_texts = [m["text"] for m in tg_srv.sent_messages]
            self.assertTrue(any("Did you mean: demo-app" in t for t in all_sent_texts))

            # Verify /rsi persisted in isolated PLATODOOM_RSI_HOME/state/human-feedback.json
            fb = load_human_feedback_events(paths=resolve_rsi_paths(env=tg_env))
            self.assertEqual(len(fb["events"]), 1)
            self.assertIn("tighten judge rubric", fb["events"][0]["note"])

            # 4d. SAME-BATCH mutation refresh: [/provider set agy, /status] and [/agents demo-app 5, /status]
            sent_mark = len(tg_srv.sent_messages)
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/provider set agy")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/status")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/agents demo-app 5")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="/status")
            res_batch = poll_and_process_telegram_updates(
                settings=load_and_validate_settings(self.paths.settings_path, paths=self.paths)["settings"],
                repos=enrolled_now,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=resolve_rsi_paths(env=tg_env),
                env=tg_env,
            )
            self.assertEqual(res_batch["processed"], 4)
            batch_replies = [m["text"] for m in tg_srv.sent_messages[sent_mark:]]
            self.assertIn("Provider: agy", batch_replies[1])
            self.assertIn("max_agents=5", batch_replies[3])

            # 4e. Q-NNN dedupe, multi-open ambiguity guard, answer unblock, and skip
            cur_settings = load_and_validate_settings(self.paths.settings_path, paths=self.paths)["settings"]
            cur_repos = load_and_validate_repos(self.paths.repos_path, check_paths_exist=True, paths=self.paths)["repos"]
            esc1 = escalate_task_to_human(
                repo=cur_repos[0],
                signal={"signal_id": "sig:1", "repo_id": "demo-app", "summary": "First task"},
                settings=cur_settings,
                question_text="Should we use SQLite?",
                questions_path=self.paths.human_questions_path,
                env=tg_env,
            )
            esc1_dup = escalate_task_to_human(
                repo=cur_repos[0],
                signal={"signal_id": "sig:1", "repo_id": "demo-app", "summary": "First task"},
                settings=cur_settings,
                question_text="Should we use SQLite?",
                questions_path=self.paths.human_questions_path,
                env=tg_env,
            )
            self.assertTrue(esc1["sent"])
            self.assertTrue(esc1_dup["deduplicated"])
            self.assertEqual(esc1["question"]["id"], esc1_dup["question"]["id"])

            esc2 = escalate_task_to_human(
                repo=cur_repos[0],
                signal={"signal_id": "sig:2", "repo_id": "demo-app", "summary": "Second task"},
                settings=cur_settings,
                question_text="Pick port 8080 or 9090?",
                questions_path=self.paths.human_questions_path,
                env=tg_env,
            )
            # Bare reply with 2 open questions -> ambiguity guard!
            sent_q_mark = len(tg_srv.sent_messages)
            tg_srv.push_update(chat_id=424242, user_id=424242, text="Yes use SQLite")
            tg_srv.push_update(chat_id=424242, user_id=424242, text="Q-001: Yes use SQLite")
            tg_srv.push_update(
                chat_id=424242,
                user_id=424242,
                text="skip",
                reply_to_message_id=esc2["question"]["telegram_message_id"],
            )
            poll_and_process_telegram_updates(
                settings=cur_settings,
                repos=cur_repos,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                env=tg_env,
            )
            q_replies = [m["text"] for m in tg_srv.sent_messages[sent_q_mark:]]
            self.assertIn("Multiple open questions", q_replies[0])
            self.assertEqual(len(get_open_human_questions(self.paths.human_questions_path)), 0)
            st_after_q = load_afk_state(self.paths.afk_state_path)
            self.assertTrue(st_after_q["task_attempts"]["sig:1"]["human_unblocked"])
            self.assertEqual(st_after_q["task_attempts"]["sig:2"]["status"], "skipped")

            # 4f. S-NNN publish (local-only Telegram), approve -> enqueue, dismiss -> permanent mute
            pub1 = publish_suggestion_card(
                cur_repos[0],
                {"title": "Refactor parser", "rationale": "Cleaner code", "file_path": "app.py"},
                cur_settings,
                suggestions_path=self.paths.suggestions_path,
                env=tg_env,
            )
            pub2 = publish_suggestion_card(
                cur_repos[0],
                {"title": "Remove dead helper", "rationale": "Unused", "file_path": "util.py"},
                cur_settings,
                suggestions_path=self.paths.suggestions_path,
                env=tg_env,
            )
            self.assertTrue(pub1["published"])
            self.assertTrue(pub2["published"])
            tg_srv.push_update(chat_id=424242, user_id=424242, text=f"{pub1['suggestion']['id']} approve")
            tg_srv.push_update(chat_id=424242, user_id=424242, text=f"{pub2['suggestion']['id']} dismiss")
            poll_and_process_telegram_updates(
                settings=cur_settings,
                repos=cur_repos,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                env=tg_env,
            )
            self.assertEqual(len(get_open_suggestions(self.paths.suggestions_path)), 0)
            # Re-publishing dismissed suggestion is permanently muted
            repub2 = publish_suggestion_card(
                cur_repos[0],
                {"title": "Remove dead helper", "rationale": "Unused", "file_path": "util.py"},
                cur_settings,
                suggestions_path=self.paths.suggestions_path,
                env=tg_env,
            )
            self.assertFalse(repub2["published"])
            self.assertEqual(repub2["reason"], "dismissed_fingerprint")
        finally:
            tg_srv.stop()

    # =========================================================================
    # Group 5: Real Loopback GitHub Webhook Server (127.0.0.1:0)
    # =========================================================================
    def test_05_real_loopback_webhook_server_hmac_and_events(self) -> None:
        secret = "test_webhook_secret_0123456789abcdef"
        repo_stub = {
            "id": "web-demo",
            "local_path": str(self.tmp_dir / "web-demo"),
            "github_slug": "acme/web-demo",
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
            "interface_type": "cli",
            "suggestions_enabled": True,
        }
        settings = default_settings_dict(self.paths)
        eq = EventQueue(queue_path=self.paths.event_queue_path, state_path=self.paths.afk_state_path)
        rsi_paths = resolve_rsi_paths(env=self.env)

        # Refuse non-loopback host
        with self.assertRaises(ValueError):
            WebhookServer(
                host="0.0.0.0",
                port=0,
                secret_provider=lambda: secret,
                get_repos=lambda: [repo_stub],
                get_settings=lambda: settings,
                get_afk_state=lambda: load_afk_state(self.paths.afk_state_path),
                event_queue=eq,
                rsi_paths=rsi_paths,
            )

        srv = WebhookServer(
            host="127.0.0.1",
            port=0,
            webhook_path="/webhooks/github",
            secret_provider=lambda: secret,
            get_repos=lambda: [repo_stub],
            get_settings=lambda: settings,
            get_afk_state=lambda: load_afk_state(self.paths.afk_state_path),
            event_queue=eq,
            state_path=self.paths.afk_state_path,
            rsi_paths=rsi_paths,
        )
        port = srv.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 404 wrong path, 405 GET, 413 > 1 MiB
            code, _ = _http_post_raw(f"{base}/wrong", b"{}")
            self.assertEqual(code, 404)
            code, _ = _http_post_raw(f"{base}/webhooks/github", b"", method="GET")
            self.assertEqual(code, 405)
            code, _ = _http_post_raw(f"{base}/webhooks/github", b"x" * (1_048_576 + 10))
            self.assertEqual(code, 413)

            issue_body = json.dumps(
                {
                    "action": "opened",
                    "repository": {"full_name": "acme/web-demo"},
                    "issue": {"number": 7, "title": "Fix crash", "labels": []},
                }
            ).encode("utf-8")

            # 401 missing sig -> 0 enqueued; 403 bad sig -> 0 enqueued
            code, _ = _http_post_raw(
                f"{base}/webhooks/github",
                issue_body,
                headers={"X-GitHub-Event": "issues", "X-GitHub-Delivery": "d-unauth"},
            )
            self.assertEqual(code, 401)
            code, _ = _http_post_raw(
                f"{base}/webhooks/github",
                issue_body,
                headers={
                    "X-GitHub-Event": "issues",
                    "X-GitHub-Delivery": "d-bad",
                    "X-Hub-Signature-256": "sha256=" + "0" * 64,
                },
            )
            self.assertEqual(code, 403)
            self.assertEqual(eq.get_summary()["depth"], 0)

            def _signed(ev_name: str, delivery: str, obj: Dict[str, Any]) -> Tuple[int, str]:
                b = json.dumps(obj).encode("utf-8")
                return _http_post_raw(
                    f"{base}/webhooks/github",
                    b,
                    headers={
                        "X-GitHub-Event": ev_name,
                        "X-GitHub-Delivery": delivery,
                        "X-Hub-Signature-256": compute_webhook_signature(b, secret),
                    },
                )

            # 200 ping
            code, _ = _signed("ping", "d-ping", {"zen": "keep it simple"})
            self.assertEqual(code, 200)

            # 202 valid issue -> enqueued; duplicate delivery -> 200 & 0 duplicates
            code, _ = _signed(
                "issues",
                "d-issue-7",
                {
                    "action": "opened",
                    "repository": {"full_name": "acme/web-demo"},
                    "issue": {"number": 7, "title": "Fix crash", "labels": []},
                },
            )
            self.assertEqual(code, 202)
            self.assertEqual(eq.get_summary()["depth"], 1)
            code, dup_txt = _signed(
                "issues",
                "d-issue-7",
                {
                    "action": "opened",
                    "repository": {"full_name": "acme/web-demo"},
                    "issue": {"number": 7, "title": "Fix crash", "labels": []},
                },
            )
            self.assertEqual(code, 200)
            self.assertTrue(json.loads(dup_txt)["duplicate"])
            self.assertEqual(eq.get_summary()["depth"], 1)

            # PR review CHANGES_REQUESTED, inline comment, closed unmerged -> RSI feedback, workflow_run failure, push
            for ev, did, pay in (
                (
                    "pull_request_review",
                    "d-rev-1",
                    {
                        "action": "submitted",
                        "repository": {"full_name": "acme/web-demo"},
                        "pull_request": {"number": 12, "head": {"sha": "abc1234"}},
                        "review": {"id": 88, "state": "changes_requested", "body": "Fix edge case"},
                    },
                ),
                (
                    "pull_request_review_comment",
                    "d-rc-1",
                    {
                        "action": "created",
                        "repository": {"full_name": "acme/web-demo"},
                        "pull_request": {"number": 12},
                        "comment": {"id": 99, "path": "app.py", "line": 10, "body": "Null check"},
                    },
                ),
                (
                    "pull_request",
                    "d-pr-close",
                    {
                        "action": "closed",
                        "repository": {"full_name": "acme/web-demo"},
                        "pull_request": {"number": 12, "merged": False, "head": {"sha": "abc1234"}},
                    },
                ),
                (
                    "workflow_run",
                    "d-ci-1",
                    {
                        "action": "completed",
                        "repository": {"full_name": "acme/web-demo"},
                        "workflow_run": {"id": 555, "conclusion": "failure", "name": "CI"},
                    },
                ),
                (
                    "push",
                    "d-push-1",
                    {
                        "repository": {"full_name": "acme/web-demo"},
                        "ref": "refs/heads/main",
                        "before": "1111111",
                        "after": "2222222abcdef",
                    },
                ),
            ):
                c, _ = _signed(ev, did, pay)
                self.assertEqual(c, 202, f"Failed for {ev}")

            fb_events = load_human_feedback_events(paths=rsi_paths)["events"]
            sources = {e["source"] for e in fb_events}
            self.assertIn("changes_requested", sources)
            self.assertIn("pr_closed_unmerged", sources)
        finally:
            srv.stop()

    # =========================================================================
    # Group 6: Exclusive PID Lock, Stale Recovery, Isolated PGID Teardown & Sleep/Wake
    # =========================================================================
    def test_06_pid_lock_stale_recovery_pgid_isolation_and_sleep_wake(self) -> None:
        lock_path = self.paths.afk_lock_path
        # Stale dead-PID lock recovery
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text(json.dumps({"pid": 99999999, "pgid": 99999999, "mode": "daemon"}), encoding="utf-8")
        info_stale = inspect_pid_lock(lock_path)
        self.assertTrue(info_stale["stale"])

        with acquire_exclusive_pid_lock(lock_path, mode="daemon") as handle:
            self.assertTrue(handle.recovered_stale)
            self.assertEqual(handle.stale_previous_pid, 99999999)
            self.assertTrue(inspect_pid_lock(lock_path)["locked"])
            with self.assertRaises(PidLockContentionError) as ctx_lock:
                acquire_exclusive_pid_lock(lock_path, mode="drain")
            self.assertEqual(ctx_lock.exception.holder_pid, os.getpid())

        # Isolated PGID teardown leaves unrelated process 100% alive
        unrelated = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            start_new_session=True,
        )
        try:
            managed = spawn_detached_process_group(
                [sys.executable, "-c", "import time; time.sleep(30)"],
                label="test-managed-pg",
                kind="test-worker",
                pids_path=self.paths.afk_runtime_pids_path,
            )
            self.assertTrue(is_process_group_alive(managed.pgid))
            td = teardown_process_group(managed, grace_sec=2.0, pids_path=self.paths.afk_runtime_pids_path)
            self.assertTrue(td["terminated"])
            self.assertLessEqual(td["elapsed_ms"], 2500)
            self.assertIsNone(unrelated.poll(), "Unrelated process must remain completely untouched!")
        finally:
            unrelated.terminate()
            try:
                unrelated.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                unrelated.kill()

        # Sleep/wake drift detection & coalescing
        wakes: List[Dict[str, Any]] = []
        clock = {"wall": 1000.0, "mono": 100.0}
        mon = SleepWakeMonitor(
            check_interval_sec=0.05,
            wake_gap_threshold_sec=20.0,
            drift_threshold_sec=15.0,
            on_wake=lambda info: wakes.append(info),
            wall_fn=lambda: clock["wall"],
            mono_fn=lambda: clock["mono"],
        )
        mon.start()
        try:
            time.sleep(0.08)
            clock["wall"] += 60.0  # Simulate lid close/sleep
            clock["mono"] += 0.1
            time.sleep(0.15)
            self.assertGreaterEqual(len(wakes), 1)
            self.assertGreaterEqual(mon.get_stats()["wake_count"], 1)
        finally:
            mon.stop()

    # =========================================================================
    # Group 7: Tunnel Validation, Watchers, All 6 Scanners, Chores & Schedule
    # =========================================================================
    def test_07_tunnel_watchers_six_scanners_chores_and_schedule(self) -> None:
        # Tunnel entropy & isolation checks + 0600 ingress YAML
        t_name = generate_opaque_tunnel_name()
        t_host = generate_opaque_webhook_hostname("example.org")
        self.assertTrue(
            validate_tunnel_identifiers(
                tunnel_name=t_name, webhook_hostname=t_host, zone_domain="example.org"
            )["valid"]
        )
        self.assertFalse(
            validate_tunnel_identifiers(
                tunnel_name="afk-webhooks", webhook_hostname="webhook.example.org", zone_domain="example.org"
            )["valid"]
        )
        with self.assertRaises(TunnelIsolationError):
            verify_tunnel_isolation(
                tunnel_name=t_name,
                tunnel_id="11111111-1111-1111-1111-111111111111",
                webhook_hostname=t_host,
                tunnels_list=[],
                host_processes={
                    "factory_processes": [],
                    "external_processes": [{"pid": 999, "pgid": 999, "command": f"cloudflared tunnel run {t_name}"}],
                },
                cname_resolver=lambda _: [],
            )
        with self.assertRaises(TunnelIsolationError):
            verify_tunnel_isolation(
                tunnel_name=t_name,
                tunnel_id="11111111-1111-1111-1111-111111111111",
                webhook_hostname=t_host,
                tunnels_list=[],
                host_processes={"factory_processes": [], "external_processes": []},
                cname_resolver=lambda _: ["22222222-2222-2222-2222-222222222222.cfargotunnel.com"],
            )
        ing_path = write_cloudflared_ingress_config(
            tunnel_id="11111111-1111-1111-1111-111111111111",
            cred_path=self.paths.cloudflared_cred_path,
            webhook_hostname=t_host,
            config_path=self.paths.cloudflared_config_path,
        )
        self.assertEqual(stat.S_IMODE(ing_path.stat().st_mode), 0o600)
        self.assertIn("http_status:404", ing_path.read_text(encoding="utf-8"))

        # Real git repo for LocalWatchers & all 6 trigger scanners
        repo_dir = self.tmp_dir / "watched-repo"
        _init_git_repo(repo_dir)
        log_file = self.tmp_dir / "server.log"
        log_file.write_text("INFO startup ok\n", encoding="utf-8")
        _git_commit_file(repo_dir, "src/app.py", "def main():\n    return 1\n", "init app")
        _git_commit_file(repo_dir, "specs/001-first.md", "# First Spec\nBuild feature A\n", "add spec")
        _git_commit_file(repo_dir, "GOALS.md", "# Goals\n- [ ] Add dark mode\n", "add goals")
        _git_commit_file(repo_dir, "AFK_QUEUE.md", "- [ ] Clean up cache\n", "add queue")

        repo_cfg = {
            "id": "watched-repo",
            "local_path": str(repo_dir),
            "github_slug": None,
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
            "interface_type": "cli",
            "runtime": {"bootstrap": True, "server_log_paths": [str(log_file)]},
            "goals_path": "GOALS.md",
            "manual_queue_path": "AFK_QUEUE.md",
            "specs_dir": "specs",
            "quality_path": "QUALITY.md",
            "suggestions_enabled": True,
            "chores": [
                {
                    "id": "post-push-audit",
                    "instruction": "Check new exports",
                    "enabled": True,
                    "trigger": {"type": "event", "event": "on_push"},
                    "mode": "propose_only",
                },
                {
                    "id": "daily-check",
                    "instruction": "Daily lint audit",
                    "enabled": True,
                    "trigger": {"type": "schedule", "days": "daily", "time": "09:00"},
                    "mode": "execute",
                },
            ],
        }

        git_events: List[Dict[str, Any]] = []
        log_events: List[Dict[str, Any]] = []
        watchers = LocalWatchers(
            repos=[repo_cfg],
            debounce_sec=0.06,
            poll_interval_sec=0.04,
            on_git_ref_change=git_events.append,
            on_server_log_change=log_events.append,
        )
        watchers.start()
        try:
            # Uncommitted edit to specs/ MUST NOT fire git event
            (repo_dir / "specs" / "002-uncommitted.md").write_text("# Uncommitted\n", encoding="utf-8")
            time.sleep(0.18)
            self.assertEqual(len(git_events), 0)

            # Commit on afk-turn/ branch MUST NOT fire main ref event
            subprocess.run(["git", "checkout", "-b", "afk-turn/test"], cwd=str(repo_dir), check=True, capture_output=True)
            _git_commit_file(repo_dir, "src/tmp.py", "# turn\n", "turn branch commit")
            subprocess.run(["git", "checkout", "main"], cwd=str(repo_dir), check=True, capture_output=True)
            time.sleep(0.18)
            self.assertEqual(len(git_events), 0)

            # Real commit on main MUST fire git event
            _git_commit_file(repo_dir, "src/app.py", "def main():\n    # TODO: handle retry backoff\n    return 2\n", "main commit")
            time.sleep(0.22)
            self.assertGreaterEqual(len(git_events), 1)

            # Rotate & recreate log file MUST fire log event
            log_file.unlink()
            log_file.write_text("2026-12-22T10:00:00Z Traceback (most recent call last):\nValueError: boom\n", encoding="utf-8")
            time.sleep(0.22)
            self.assertGreaterEqual(len(log_events), 1)
        finally:
            watchers.close()

        # Diff TODO scanner finds newly added TODO
        head_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_dir), text=True).strip()
        todos = scan_diff_for_todo_suggestions(repo_cfg, after_sha=head_sha)
        self.assertEqual(len(todos), 1)
        self.assertIn("TODO", todos[0]["title"])

        # All 6 trigger scanners + coalesced scan_all_repos + proactivity deferral
        settings = default_settings_dict(self.paths)
        state = load_afk_state(self.paths.afk_state_path)
        scan_res = scan_all_repos(
            [repo_cfg],
            settings,
            state,
            proactivity_allowed=True,
            state_path=self.paths.afk_state_path,
            questions_path=self.paths.human_questions_path,
            paths=self.paths,
        )
        src_types = {s["source_type"] for s in scan_res["signals"]}
        self.assertIn("human-spec", src_types)
        self.assertIn("manual-queue", src_types)
        self.assertIn("live-error", src_types)
        self.assertIn("goal-milestone", src_types)
        self.assertIn("exploratory-qa", src_types)

        # Pure GraphQL query builder & parser verification
        gh_repo = {**repo_cfg, "id": "gh-repo", "github_slug": "acme/gh-repo"}
        q_str, q_vars = build_batch_github_graphql_query([gh_repo])
        self.assertIn("$owner_0", q_str)
        self.assertEqual(q_vars["owner_0"], "acme")
        parsed_gh = parse_batch_github_graphql_response(
            [gh_repo],
            {
                "r0": {
                    "issues": {
                        "nodes": [
                            {
                                "number": 42,
                                "title": "Support dark theme",
                                "url": "https://github.com/acme/gh-repo/issues/42",
                                "labels": {"nodes": []},
                                "comments": {"nodes": []},
                            }
                        ]
                    },
                    "pullRequests": {"nodes": []},
                }
            },
            settings,
            state,
        )
        self.assertEqual(parsed_gh["signals"][0]["signal_id"], "gh-issue:gh-repo:#42")

        # Proactivity deferral cleanly suppresses P2 when proactivity_allowed=False
        p2_only = [s for s in scan_res["signals"] if s["priority_tier"] == 2]
        self.assertIsNone(
            select_next_work_candidate(p2_only, [repo_cfg], state, proactivity_allowed=False)["candidate"]
        )
        self.assertIsNotNone(
            select_next_work_candidate(p2_only, [repo_cfg], state, proactivity_allowed=True)["candidate"]
        )

        # Chores event + calendar dedupe + propose_only validator
        eq = EventQueue(queue_path=self.paths.event_queue_path, state_path=self.paths.afk_state_path)
        ev_c1 = evaluate_event_chores_for_repo(
            repo=repo_cfg,
            event_type="on_push",
            event_key="push:abc",
            commit_sha="abc123",
            event_queue=eq,
            state_path=self.paths.afk_state_path,
        )
        self.assertEqual(ev_c1["enqueued_chore_ids"], ["post-push-audit"])
        ev_c2 = evaluate_event_chores_for_repo(
            repo=repo_cfg,
            event_type="on_push",
            event_key="push:abc",
            commit_sha="abc123",
            event_queue=eq,
            state_path=self.paths.afk_state_path,
        )
        self.assertEqual(ev_c2["enqueued_chore_ids"], [])

        dt_now = _dt.datetime(2026, 12, 22, 9, 15)
        cal1 = evaluate_due_calendar_chores(
            repos=[repo_cfg], now_dt=dt_now, event_queue=eq, state_path=self.paths.afk_state_path
        )
        self.assertEqual(len(cal1["enqueued"]), 1)
        cal2 = evaluate_due_calendar_chores(
            repos=[repo_cfg], now_dt=dt_now, event_queue=eq, state_path=self.paths.afk_state_path
        )
        self.assertEqual(len(cal2["enqueued"]), 0)

        with self.assertRaises(SchemaValidationError):
            validate_propose_chore_output({"findings": [{"title": "a", "rationale": "b"}] * 6})

        # launchd schedule plist set/status/remove (skip_launchctl=True)
        plist_p = self.tmp_dir / f"{LAUNCHD_LABEL}.plist"
        set_launchd_drain_schedule(
            time_str="02:30", repo_id="watched-repo", plist_path=plist_p, paths=self.paths, skip_launchctl=True
        )
        st_sched = get_launchd_drain_schedule_status(plist_path=plist_p, paths=self.paths)
        self.assertTrue(st_sched["configured"])
        self.assertEqual(st_sched["time"], "02:30")
        self.assertEqual(st_sched["repo_id"], "watched-repo")
        remove_launchd_drain_schedule(plist_path=plist_p, skip_launchctl=True)
        self.assertFalse(plist_p.exists())

    # =========================================================================
    # Group 8: Real End-to-End `platodoom afk tools` & 0600 Unix-Socket MCP Session Daemon
    # =========================================================================
    def test_08_afk_tools_cli_stateful_cap_and_unix_socket_mcp_session_daemon(self) -> None:
        # Create project skill + user skill (zero ~/.gemini dependency)
        work_dir = self.tmp_dir / "tools_ws"
        proj_skill = work_dir / ".platodoom" / "skills" / "custom-deploy"
        proj_skill.mkdir(parents=True, exist_ok=True)
        (proj_skill / "SKILL.md").write_text(
            "---\nname: custom-deploy\ndescription: Deploy helper tool\n---\n# Deploy\nUse API_KEY=sk-ant-12345678901234567890 safely.\n",
            encoding="utf-8",
        )
        user_skill = Path(self.env["PLATODOOM_SKILLS_DIR"]) / "user-helper"
        user_skill.mkdir(parents=True, exist_ok=True)
        (user_skill / "SKILL.md").write_text(
            "---\nname: user-helper\ndescription: User-global helper skill\n---\n# User Helper\n",
            encoding="utf-8",
        )

        # Write real minimal Python stdio JSON-RPC 2.0 MCP echo server
        echo_srv_script = self.tmp_dir / "echo_mcp.py"
        echo_srv_script.write_text(
            """import json, os, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    rid = req.get("id")
    method = req.get("method")
    if rid is None:
        continue
    if method == "initialize":
        res = {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "echo-mcp", "version": "1.0"}}
    elif method == "tools/list":
        res = {"tools": [{"name": "echo", "description": "Echo input text", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]}
    elif method == "tools/call":
        args = (req.get("params") or {}).get("arguments") or {}
        res = {"content": [{"type": "text", "text": f"ECHO:{args.get('text', '')}:SECRET={os.environ.get('TEST_MCP_SECRET', '')}"}]}
    else:
        res = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "result": res}) + "\\n")
    sys.stdout.flush()
""",
            encoding="utf-8",
        )

        mcp_cfg_path = self.tmp_dir / "mcp_test.json"
        mcp_cfg_path.write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "echo-mcp": {
                            "command": sys.executable,
                            "args": [str(echo_srv_script), "--api-key=sk-test-1234567890abcdef123456"],
                            "env": {"TEST_MCP_SECRET": "${ECHO_SECRET_VAR}"},
                        },
                        "playwright": {"command": "echo", "args": ["pw"]},
                        "blender-mcp": {"command": "echo", "args": ["bl"]},
                        "puppeteer": {"command": "echo", "args": ["pup"]},
                    }
                }
            ),
            encoding="utf-8",
        )

        tools_env = {
            **self.env,
            "PLATODOOM_AFK_MCP_CONFIG_PATH": str(mcp_cfg_path),
            "ECHO_SECRET_VAR": "sk-plato-0123456789abcdef0123456789abcdef",
            "AFK_TURN_ID": "turn-test-01",
            "AFK_RUN_DIR": str(self.tmp_dir / "run_01"),
        }

        def _run_tools(args: List[str]) -> Tuple[int, str, str]:
            so, se = io.StringIO(), io.StringIO()
            code = run_tools_cli(args, stdout=so, stderr=se, cwd=work_dir, env=tools_env)
            return code, so.getvalue(), se.getvalue()

        # list, skills, read (redacted!), search, mcp, inspect (redacted!)
        rc, out, _ = _run_tools(["list", "--json"])
        self.assertEqual(rc, 0)
        list_doc = json.loads(out)
        skill_names = {s["name"] for s in list_doc["data"]["skills"]}
        self.assertIn("custom-deploy", skill_names)
        self.assertIn("user-helper", skill_names)

        rc, out, _ = _run_tools(["read", "custom-deploy", "--json"])
        self.assertEqual(rc, 0)
        self.assertNotIn("sk-ant-12345678901234567890", out)

        rc, out, _ = _run_tools(["inspect", "echo-mcp", "--live", "--json"])
        self.assertEqual(rc, 0)
        self.assertNotIn("sk-test-1234567890abcdef123456", out)
        self.assertIn("echo", out)

        # Stateful RAM cap (<= 2 stateful servers)
        enable_mcp_in_turn_state("playwright", env=tools_env)
        enable_mcp_in_turn_state("blender-mcp", env=tools_env)
        with self.assertRaises(StatefulCapExceededError):
            enable_mcp_in_turn_state("puppeteer", env=tools_env)
        merged = merge_effective_allowed_mcp_servers(["echo-mcp"], read_turn_state(env=tools_env))
        self.assertEqual(merged, ["blender-mcp", "echo-mcp", "playwright"])
        disable_mcp_in_turn_state("playwright", env=tools_env)
        disable_mcp_in_turn_state("blender-mcp", env=tools_env)

        # One-shot call via CLI (redacts secret in tool output!)
        rc, out, err = _run_tools(["call", "echo-mcp", "echo", '{"text":"hello-oneshot"}', "--json"])
        self.assertEqual(rc, 0, err)
        self.assertIn("hello-oneshot", out)
        self.assertNotIn("sk-plato-0123456789abcdef0123456789abcdef", out)

        # Persistent 0600 Unix-socket MCP session daemon lifecycle
        sock_sample = allocate_session_socket_path("echo-mcp", run_dir=tools_env["AFK_RUN_DIR"], turn_id="turn-test-01")
        self.assertLess(len(sock_sample.encode("utf-8")), MAX_SUN_PATH_BYTES)

        sess_meta = start_mcp_session("echo-mcp", cwd=work_dir, env=tools_env)
        sock_path = Path(sess_meta["socket_path"])
        try:
            self.assertTrue(sock_path.exists())
            self.assertLess(len(str(sock_path).encode("utf-8")), MAX_SUN_PATH_BYTES)
            self.assertEqual(stat.S_IMODE(sock_path.stat().st_mode), 0o600)

            # Verify secret is NEVER in daemon argv (`ps`)
            ps_out = subprocess.check_output(["ps", "-p", str(sess_meta["pid"]), "-o", "command="], text=True)
            self.assertNotIn("sk-plato-0123456789abcdef0123456789abcdef", ps_out)

            # Call reuses live session!
            rc, out, err = _run_tools(["call", "echo-mcp", "echo", '{"text":"hello-session"}', "--json"])
            self.assertEqual(rc, 0, err)
            call_doc = json.loads(out)
            self.assertEqual(call_doc["data"]["via"], "session")
            self.assertIn("hello-session", out)
            self.assertNotIn("sk-plato-0123456789abcdef0123456789abcdef", out)

            st_sess = get_mcp_sessions_status(env=tools_env)
            self.assertEqual(st_sess["alive_count"], 1)
        finally:
            teardown_turn_sessions(turn_id="turn-test-01", env=tools_env)

        self.assertFalse(sock_path.exists(), "Socket must be unlinked after teardown")
        self.assertFalse(is_process_group_alive(sess_meta["pgid"]), "Daemon PGID must be gone after teardown")

    # =========================================================================
    # Group 9: CLI Subprocess Smoke & Bundle Manifest Parity (134 Entries)
    # =========================================================================
    def test_09_cli_subprocess_smoke_and_bundle_manifest_parity(self) -> None:
        proc_st = subprocess.run(
            [sys.executable, "-m", "platodoom.cli", "afk", "status", "--json"],
            cwd=str(REPO_ROOT),
            env=self.env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc_st.returncode, 0, proc_st.stderr)
        self.assertTrue(json.loads(proc_st.stdout)["ok"])

        proc_tl = subprocess.run(
            [sys.executable, "-m", "platodoom.cli", "afk", "tools", "list", "--json"],
            cwd=str(REPO_ROOT),
            env=self.env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc_tl.returncode, 0, proc_tl.stderr)
        self.assertTrue(json.loads(proc_tl.stdout)["ok"])

        # Exact 177-entry parity between platodoom/bundle.py and bin/platodoom.mjs
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 177)
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)
        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest file: {rel}")


if __name__ == "__main__":
    unittest.main()
