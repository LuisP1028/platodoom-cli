"""Tests for unified Telegram/GitHub `platodoom auth`, cross-directory warm Colab detection,
and Telegram enrollment of existing GitHub repositories (`/add` + auto-enroll on `<repo>: <task>`).
"""

from __future__ import annotations

import http.server
import json
import os
from pathlib import Path
import socketserver
import subprocess
import threading
import unittest
from unittest import mock

from platodoom import onboarding as root_onboarding
from platodoom.afk.appliance import launch_detached_appliance
from platodoom.afk.config_schema import ensure_default_afk_configs, load_and_validate_repos
from platodoom.afk.coordinator import collect_afk_status_snapshot, stop_afk_daemon
from platodoom.afk.event_queue import EventQueue
from platodoom.afk.human_questions import poll_and_process_telegram_updates
from platodoom.afk.onboarding import setup_telegram_auth
from platodoom.afk.paths import ensure_afk_layout, resolve_afk_paths
from platodoom.afk.provider_status import collect_live_colab_status_summary
from platodoom.afk.telegram_commands import TelegramRuntimeHooks, route_authorized_telegram_message
from platodoom.leases import acquire_lease, release_lease
from platodoom.session import PlatodoomSession
from scripts.provision_colab_serving import discover_warm_colab_endpoints


class _LoopbackOpenAIServer:
    """Minimal live HTTP `/v1/models` server simulating a manual Colab vLLM endpoint."""

    def __init__(self, model_id: str, bearer: str, gpu_tier: str = "A100") -> None:
        self.model_id = model_id
        self.bearer = bearer
        self.gpu_tier = gpu_tier
        self._srv: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url = ""

    def start(self) -> str:
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path.rstrip("/") in ("/v1/models", "/models"):
                    auth = self.headers.get("Authorization") or ""
                    if parent.bearer and auth != f"Bearer {parent.bearer}":
                        self.send_response(401)
                        self.end_headers()
                        return
                    payload = json.dumps(
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": parent.model_id,
                                    "object": "model",
                                    "max_model_len": 228352,
                                    "gpu_tier": parent.gpu_tier,
                                }
                            ],
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                self.send_response(404)
                self.end_headers()

        class ReusableTCP(socketserver.TCPServer):
            allow_reuse_address = True

        self._srv = ReusableTCP(("127.0.0.1", 0), Handler)
        port = self._srv.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None


class _LoopbackTelegramApi:
    """Minimal live HTTP Telegram Bot API server supporting getMe, getUpdates, sendMessage, setMyCommands."""

    def __init__(self, expected_token: str, bot_username: str = "plato_test_bot") -> None:
        self.expected_token = expected_token
        self.bot_username = bot_username
        self.updates: list[dict] = []
        self.sent_messages: list[dict] = []
        self._srv: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url = ""

    def start(self) -> str:
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: object) -> None:
                return

            def do_POST(self) -> None:
                prefix = f"/bot{parent.expected_token}/"
                if not self.path.startswith(prefix):
                    self.send_response(401)
                    self.end_headers()
                    return
                method = self.path[len(prefix) :].split("?", 1)[0]
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
                body = json.loads(raw) if raw.strip() else {}

                if method == "getMe":
                    resp = {"ok": True, "result": {"id": 99, "is_bot": True, "username": parent.bot_username}}
                elif method == "getUpdates":
                    offset = int(body.get("offset") or 0)
                    due = [u for u in parent.updates if int(u["update_id"]) >= offset]
                    resp = {"ok": True, "result": due}
                elif method == "sendMessage":
                    parent.sent_messages.append(body)
                    resp = {"ok": True, "result": {"message_id": len(parent.sent_messages)}}
                elif method == "setMyCommands":
                    resp = {"ok": True, "result": True}
                else:
                    resp = {"ok": False, "description": f"unknown method {method}"}

                out = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        class ReusableTCP(socketserver.TCPServer):
            allow_reuse_address = True

        self._srv = ReusableTCP(("127.0.0.1", 0), Handler)
        port = self._srv.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None


def _init_bare_git_repo(bare_dir: Path, *, with_web_marker: bool = False) -> Path:
    """Creates a real bare git repo with one commit on `main` to serve as a real clone source."""
    work = bare_dir.parent / f"{bare_dir.name}_src"
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@local.invalid"], cwd=str(work), check=True, capture_output=True)
    (work / "README.md").write_text("# Demo Repo\n", encoding="utf-8")
    if with_web_marker:
        (work / "index.html").write_text("<html><body>hi</body></html>\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "clone", "--bare", str(work), str(bare_dir)], check=True, capture_output=True)
    return bare_dir


class TestAfkAuthWarmAndGithubEnroll(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name).resolve()

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_01_cross_directory_warm_manual_session_detected_and_deduplicated(self) -> None:
        fake_home = self.tmp / "home"
        user_plato = fake_home / ".platodoom"
        ws_a = self.tmp / "workspace_a"
        ws_b = self.tmp / "workspace_b"
        ws_a_plato = ws_a / ".platodoom"
        ws_b_plato = ws_b / ".platodoom"
        for d in (user_plato, ws_a_plato, ws_b_plato):
            d.mkdir(parents=True, exist_ok=True)

        bearer = "tok-manual-live-1234"
        srv = _LoopbackOpenAIServer("qwen4-cyberfrost-35b", bearer=bearer)
        url = srv.start()
        try:
            env_a = {
                **os.environ,
                "HOME": str(fake_home),
                "PLATODOOM_HOME": str(ws_a_plato),
                "PLATODOOM_USER_HOME": str(user_plato),
                "PLATODOOM_WORKSPACE_HOME": str(ws_a_plato),
                "PLATODOOM_HOME_IS_WORKSPACE": "1",
            }
            env_b = {
                **os.environ,
                "HOME": str(fake_home),
                "PLATODOOM_HOME": str(ws_b_plato),
                "PLATODOOM_USER_HOME": str(user_plato),
                "PLATODOOM_WORKSPACE_HOME": str(ws_b_plato),
                "PLATODOOM_HOME_IS_WORKSPACE": "1",
            }

            # Create live manual session in Workspace A
            sess = PlatodoomSession(
                model_alias="qwen4-cyberfrost-35b",
                workspace_dir=ws_a,
                no_colab=True,
                env=env_a,
            )
            sess.endpoint_url = url
            sess.bearer_token = bearer
            sess.gpu_tier = "A100"
            sess.endpoint_launch_mode = "manual"
            sess.ownership_mode = "manual_colab"
            sess.gpu_role = "owner"
            sess.owner_session_slug = sess.session_slug
            sess.save_state()

            # Acquire live owner lease (stored in shared user_plato/leases)
            acquire_lease(
                url,
                session_slug=sess.session_slug,
                role="owner",
                consumer_type="cli",
                model_alias="qwen4-cyberfrost-35b",
                gpu_tier="A100",
                launch_mode="manual",
                workspace_dir=ws_a,
                env=env_a,
            )

            # Plant 2 historical stale chats in Workspace A reusing the same static URL
            for old_slug in ("platodoom-chat-old1", "platodoom-chat-old2"):
                old_dir = ws_a_plato / "sessions" / old_slug
                old_dir.mkdir(parents=True, exist_ok=True)
                (old_dir / "endpoint.json").write_text(
                    json.dumps(
                        {
                            "session_slug": old_slug,
                            "endpoint_url": url,
                            "active_model": "qwen4-cyberfrost-35b",
                            "gpu_tier": "A100",
                            "launch_mode": "manual",
                            "status": "Online",
                            "updated_at_epoch": 100.0,
                        }
                    ),
                    encoding="utf-8",
                )

            # Plant a stale URL-less subagent session with status="running" (must NEVER be counted as warm)
            stale_sub = user_plato / "sessions" / "desktop-old-codebase-mapper"
            stale_sub.mkdir(parents=True, exist_ok=True)
            (stale_sub / "session.json").write_text(
                json.dumps({"session_slug": "desktop-old-codebase-mapper", "status": "running"}),
                encoding="utf-8",
            )

            # Mirror must exist in user_plato/active_endpoints/<slug>.json
            mirror = user_plato / "active_endpoints" / f"{sess.session_slug}.json"
            self.assertTrue(mirror.is_file(), "Workspace session must mirror live endpoint to user_home/active_endpoints")

            # From Workspace B (completely different directory!), AFK status sees EXACTLY 1 warm session!
            settings = {"providers": {"default": "platodoom-colab", "platodoom_model": "active"}}
            summary_b = collect_live_colab_status_summary(settings, [], env=env_b)
            self.assertIsNotNone(summary_b)
            assert summary_b is not None
            self.assertEqual(summary_b["active_session_count"], 1, f"Expected 1 deduplicated warm session, got {summary_b}")
            self.assertTrue(summary_b["warm_available"])
            self.assertEqual(summary_b["alive_sessions"][0]["session_slug"], sess.session_slug)
            self.assertEqual(summary_b["alive_sessions"][0]["model_alias"], "qwen4-cyberfrost-35b")

            # From Workspace A (where 2 stale chats ALSO exist), still deduplicated to EXACTLY 1!
            summary_a = collect_live_colab_status_summary(settings, [], env=env_a)
            self.assertIsNotNone(summary_a)
            assert summary_a is not None
            self.assertEqual(summary_a["active_session_count"], 1)

            # Warm endpoint discovery from Workspace B finds and probes Workspace A's live endpoint!
            warm = discover_warm_colab_endpoints(
                repo_dir=ws_b,
                target_model="active",
                allow_leased_switch=False,
                probe_timeout_sec=2.0,
                env=env_b,
            )
            self.assertEqual(warm["match_type"], "exact_model_loaded")
            self.assertEqual(warm["candidate"]["endpoint_url"], url)

            # Once lease is released and no daemon is alive, stale manual "Online" entries report 0 warm
            release_lease(url, session_slug=sess.session_slug, env=env_a)
            summary_after = collect_live_colab_status_summary(settings, [], env=env_b)
            self.assertIsNotNone(summary_after)
            assert summary_after is not None
            self.assertEqual(summary_after["active_session_count"], 0)
        finally:
            srv.stop()

    def test_02_unified_platodoom_auth_includes_telegram_and_github(self) -> None:
        fake_home = self.tmp / "home"
        plato_home = fake_home / ".platodoom"
        plato_home.mkdir(parents=True, exist_ok=True)

        token = "123456789:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPP9988"
        tg_api = _LoopbackTelegramApi(expected_token=token, bot_username="plato_auth_bot")
        api_base = tg_api.start()
        try:
            env = {
                **os.environ,
                "HOME": str(fake_home),
                "PLATODOOM_HOME": str(plato_home),
                "PLATODOOM_USER_HOME": str(plato_home),
                "PLATODOOM_AFK_TELEGRAM_API_BASE_URL": api_base,
            }
            env.pop("TELEGRAM_BOT_TOKEN", None)

            # Even before Telegram is configured, format_auth_status ALWAYS surfaces Telegram & GitHub!
            with mock.patch(
                "platodoom.afk.onboarding.check_github_onboarding_status",
                return_value={
                    "ok": False,
                    "authenticated": False,
                    "username": None,
                    "scopes": [],
                    "has_repo_scope": False,
                    "has_admin_hook_scope": False,
                    "detail": "not logged in",
                    "remediation": "Run `gh auth login`",
                },
            ):
                st_before = root_onboarding.get_auth_status(env=env, include_github=True)
                rendered_before = root_onboarding.format_auth_status(st_before)
                self.assertIn("Telegram Bot (AFK Factory)", rendered_before)
                self.assertIn("Not configured", rendered_before)
                self.assertIn("GitHub CLI (AFK Factory)", rendered_before)
                self.assertIn("Not signed in", rendered_before)

            # Queue owner /start message for Telegram auto-capture in Step 4/5
            tg_api.updates.append(
                {
                    "update_id": 101,
                    "message": {
                        "message_id": 1,
                        "from": {"id": 777111, "is_bot": False},
                        "chat": {"id": 777111},
                        "text": "/start",
                    },
                }
            )

            # Drive all 5 steps:
            # 1) skip Colab ("s")
            # 2) skip HF ("")
            # 3) keep Cloudflare ("")
            # 4) configure Telegram ("y", paste token, press Enter to auto-capture chat_id)
            # 5) sign into GitHub ("y")
            inputs = iter(["s", "", "", "y", token, "", "y"])
            outputs: list[str] = []
            gh_login_called = []

            def fake_gh_login() -> dict:
                gh_login_called.append(True)
                return {
                    "ok": True,
                    "authenticated": True,
                    "username": "octocat",
                    "scopes": ["repo", "admin:repo_hook"],
                    "has_repo_scope": True,
                    "has_admin_hook_scope": True,
                    "detail": "logged in",
                }

            with mock.patch(
                "platodoom.afk.onboarding.check_github_onboarding_status",
                side_effect=[
                    {
                        "ok": False,
                        "authenticated": False,
                        "username": None,
                        "scopes": [],
                        "has_repo_scope": False,
                        "has_admin_hook_scope": False,
                        "detail": "not logged in",
                    },
                    {
                        "ok": True,
                        "authenticated": True,
                        "username": "octocat",
                        "scopes": ["repo", "admin:repo_hook"],
                        "has_repo_scope": True,
                        "has_admin_hook_scope": True,
                        "detail": "logged in",
                    },
                ],
            ):
                res = root_onboarding.run_interactive_onboarding(
                    force=True,
                    input_fn=lambda _p: next(inputs),
                    output_fn=outputs.append,
                    gh_login_fn=fake_gh_login,
                    env=env,
                )

            joined_out = "\n".join(outputs)
            self.assertNotIn(token, joined_out, "Raw Telegram token must never appear in stdout")
            self.assertIn("[Step 4/5] Telegram Bot", joined_out)
            self.assertIn("[Step 5/5] GitHub CLI", joined_out)
            self.assertTrue(res["configured_anything"])
            self.assertTrue(res["afk"]["telegram_configured"])
            self.assertTrue(res["github"]["authenticated"])
            self.assertEqual(len(gh_login_called), 1)
            self.assertEqual(len(tg_api.sent_messages), 1)
            self.assertEqual(str(tg_api.sent_messages[0]["chat_id"]), "777111")
        finally:
            tg_api.stop()

    def test_03_telegram_enroll_existing_github_repo_explicit_and_auto_task(self) -> None:
        fake_home = self.tmp / "home"
        plato_home = fake_home / ".platodoom"
        projects_dir = self.tmp / "projects"
        plato_home.mkdir(parents=True, exist_ok=True)
        projects_dir.mkdir(parents=True, exist_ok=True)

        bare_cli = _init_bare_git_repo(self.tmp / "remote_cli.git", with_web_marker=False)
        bare_web = _init_bare_git_repo(self.tmp / "remote_web.git", with_web_marker=True)

        env = {
            **os.environ,
            "HOME": str(fake_home),
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_USER_HOME": str(plato_home),
        }
        paths = ensure_afk_layout(resolve_afk_paths(env=env))
        settings, _ = ensure_default_afk_configs(paths)
        settings["projects"]["default_projects_dir"] = str(projects_dir)
        eq = EventQueue(queue_path=paths.event_queue_path, state_path=paths.afk_state_path)

        fake_remotes = {
            "existing-cli": {
                "nameWithOwner": "octocat/existing-cli",
                "name": "existing-cli",
                "isPrivate": True,
                "defaultBranchRef": {"name": "main"},
                "url": "https://github.com/octocat/existing-cli",
                "bare": bare_cli,
            },
            "auto-web": {
                "nameWithOwner": "octocat/auto-web",
                "name": "auto-web",
                "isPrivate": False,
                "defaultBranchRef": {"name": "main"},
                "url": "https://github.com/octocat/auto-web",
                "bare": bare_web,
            },
        }

        def fake_resolve(ref: str, **_kw: object) -> dict | None:
            short = ref.split("/")[-1].strip().lower()
            meta = fake_remotes.get(short)
            if not meta:
                return None
            return {k: v for k, v in meta.items() if k != "bare"}

        def fake_clone(github_slug: str, dest_dir: Path, **_kw: object) -> Path:
            short = github_slug.split("/")[-1].strip().lower()
            bare = fake_remotes[short]["bare"]
            subprocess.run(["git", "clone", str(bare), str(dest_dir)], check=True, capture_output=True)
            return Path(dest_dir)

        replies: list[str] = []
        offsets: list[int] = []
        q_helpers = {"get_open_questions": lambda: [], "get_all_questions": lambda: []}
        hooks = TelegramRuntimeHooks(event_queue=eq)

        with (
            mock.patch(
                "platodoom.afk.project_bootstrap.check_gh_auth_detailed",
                return_value={
                    "ok": True,
                    "authenticated": True,
                    "username": "octocat",
                    "scopes": ["repo"],
                    "has_repo_scope": True,
                    "has_admin_hook_scope": False,
                    "detail": "ok",
                },
            ),
            mock.patch("platodoom.afk.project_bootstrap.resolve_github_repo_metadata", side_effect=fake_resolve),
            mock.patch("platodoom.afk.project_bootstrap.clone_github_repo", side_effect=fake_clone),
        ):
            # Case A: Explicit `/add existing-cli`
            r1 = route_authorized_telegram_message(
                message={"message_id": 10, "text": "/add existing-cli"},
                update_id=10,
                settings=settings,
                repos=[],
                advance_offset=offsets.append,
                reply_safe=lambda txt, _mid: replies.append(txt),
                question_helpers=q_helpers,
                runtime_hooks=hooks,
                repos_path=paths.repos_path,
                state_path=paths.afk_state_path,
                queue_path=paths.event_queue_path,
                env=env,
            )
            self.assertEqual(r1["handled_as"], "enroll_repo")
            self.assertTrue(r1["config_updated"])
            self.assertTrue((projects_dir / "existing-cli" / "README.md").is_file())
            self.assertIn("Cloned & enrolled 'existing-cli'", replies[-1])

            # Re-running `/add existing-cli` is cleanly idempotent
            enrolled_now = load_and_validate_repos(paths.repos_path)["repos"]
            r1_dup = route_authorized_telegram_message(
                message={"message_id": 11, "text": "/add existing-cli"},
                update_id=11,
                settings=settings,
                repos=enrolled_now,
                advance_offset=offsets.append,
                reply_safe=lambda txt, _mid: replies.append(txt),
                question_helpers=q_helpers,
                runtime_hooks=hooks,
                repos_path=paths.repos_path,
                state_path=paths.afk_state_path,
                queue_path=paths.event_queue_path,
                env=env,
            )
            self.assertFalse(r1_dup["config_updated"])
            self.assertIn("Already enrolled 'existing-cli'", replies[-1])

            # Case B: Auto-enroll existing GitHub repo directly on `<repo>: <task>`
            r2 = route_authorized_telegram_message(
                message={"message_id": 12, "text": "octocat/auto-web: add dark mode toggle"},
                update_id=12,
                settings=settings,
                repos=enrolled_now,
                advance_offset=offsets.append,
                reply_safe=lambda txt, _mid: replies.append(txt),
                question_helpers=q_helpers,
                runtime_hooks=hooks,
                repos_path=paths.repos_path,
                state_path=paths.afk_state_path,
                queue_path=paths.event_queue_path,
                env=env,
            )
            self.assertEqual(r2["handled_as"], "repo_task")
            self.assertTrue(r2["config_updated"])
            self.assertIsNotNone(r2["enqueued_task"])
            self.assertEqual(r2["enqueued_task"]["repo_id"], "auto-web")
            self.assertTrue((projects_dir / "auto-web" / "index.html").is_file())
            self.assertIn("Cloned & enrolled GitHub repo 'auto-web'", replies[-1])
            self.assertIn("Queued task", replies[-1])

            # Verify inferred interface_type=gui for auto-web and cli for existing-cli
            final_repos = {r["id"]: r for r in load_and_validate_repos(paths.repos_path)["repos"]}
            self.assertEqual(final_repos["existing-cli"]["interface_type"], "cli")
            self.assertEqual(final_repos["auto-web"]["interface_type"], "gui")

            # Case C: Truly nonexistent repo replies cleanly with no crash
            r3 = route_authorized_telegram_message(
                message={"message_id": 13, "text": "ghost-repo-404: fix bugs"},
                update_id=13,
                settings=settings,
                repos=list(final_repos.values()),
                advance_offset=offsets.append,
                reply_safe=lambda txt, _mid: replies.append(txt),
                question_helpers=q_helpers,
                runtime_hooks=hooks,
                repos_path=paths.repos_path,
                state_path=paths.afk_state_path,
                queue_path=paths.event_queue_path,
                env=env,
            )
            self.assertIsNone(r3["enqueued_task"])
            self.assertIn("Unknown repository 'ghost-repo-404'", replies[-1])

    def test_04_detached_daemon_stays_alive_and_replies_to_telegram_messages(self) -> None:
        import time

        fake_home = self.tmp / "home"
        plato_home = fake_home / ".platodoom"
        plato_home.mkdir(parents=True, exist_ok=True)

        token = "555666777:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPP3344"
        tg_api = _LoopbackTelegramApi(expected_token=token, bot_username="plato_daemon_bot")
        api_base = tg_api.start()
        env = {
            **os.environ,
            "HOME": str(fake_home),
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_USER_HOME": str(plato_home),
            "PLATODOOM_AFK_TELEGRAM_API_BASE_URL": api_base,
        }
        paths = ensure_afk_layout(resolve_afk_paths(env=env))
        try:
            # Configure Telegram first (non-interactive against loopback API)
            setup_telegram_auth(
                token=token,
                chat_id="888999",
                allowed_user_ids=["888999"],
                api_base_url=api_base,
                send_confirmation=False,
                non_interactive=True,
                env=env,
                paths=paths,
            )

            # Launch the REAL detached daemon (`platodoom afk on`)
            started = launch_detached_appliance(timeout_sec=10.0, env=env, paths=paths)
            self.assertTrue(started["ok"])
            daemon_pid = started["pid"]

            # Wait 1.5s across multiple EventQueue.wait_for_next ticks and verify daemon is STILL alive
            time.sleep(1.5)
            snap = collect_afk_status_snapshot(paths=paths, env=env)
            self.assertTrue(snap["daemon"]["alive"], f"Detached daemon died unexpectedly: {snap}")
            self.assertEqual(snap["daemon"]["pid"], daemon_pid)

            # Push a real Telegram `/status` command and verify the live detached daemon actually replies!
            tg_api.updates.append(
                {
                    "update_id": 501,
                    "message": {
                        "message_id": 51,
                        "from": {"id": 888999, "is_bot": False},
                        "chat": {"id": 888999},
                        "text": "/status",
                    },
                }
            )
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline and not tg_api.sent_messages:
                time.sleep(0.15)

            self.assertTrue(
                len(tg_api.sent_messages) >= 1,
                f"Detached daemon failed to reply to Telegram /status! Log:\n"
                f"{(paths.logs_dir / 'afk-daemon.log').read_text(encoding='utf-8', errors='replace') if (paths.logs_dir / 'afk-daemon.log').exists() else '<no log>'}",
            )
            reply_text = str(tg_api.sent_messages[-1].get("text") or "")
            self.assertIn("PlatoDoom AFK Factory", reply_text)

            # Confirm daemon log contains zero TypeError / crashes
            log_text = (paths.logs_dir / "afk-daemon.log").read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("TypeError", log_text)
            self.assertNotIn("unexpected keyword argument", log_text)
        finally:
            try:
                stop_afk_daemon(timeout_sec=8.0, paths=paths, env=env)
            except Exception:
                pass
            tg_api.stop()

    def test_05_warm_discovery_prefers_newest_token_for_reused_static_url(self) -> None:
        ws_dir = self.tmp / "workspace"
        ws_plato = ws_dir / ".platodoom"
        user_plato = self.tmp / "user_home" / ".platodoom"
        stale_sess_dir = ws_plato / "sessions" / "platodoom-chat-staleold"
        live_sess_dir = ws_plato / "sessions" / "platodoom-chat-livenew"
        stale_sess_dir.mkdir(parents=True, exist_ok=True)
        live_sess_dir.mkdir(parents=True, exist_ok=True)
        (ws_plato / "leases").mkdir(parents=True, exist_ok=True)
        (user_plato / "active_endpoints").mkdir(parents=True, exist_ok=True)

        srv = _LoopbackOpenAIServer(
            model_id="qwen4-obliteratus-35b",
            bearer="sk-live-newest-token",
            gpu_tier="L4",
        )
        url = srv.start()
        try:
            # Stale workspace session + stale workspace lease pointing to the SAME static URL with expired token
            (stale_sess_dir / "endpoint.json").write_text(
                json.dumps(
                    {
                        "endpoint_url": url,
                        "bearer_token": "sk-stale-dec24-token",
                        "active_model": "qwen4-cyberfrost-35b",
                        "gpu_tier": "A100",
                        "status": "Online",
                        "heartbeat_epoch": 1700000000.0,
                        "session_slug": "platodoom-chat-staleold",
                        "launch_mode": "manual",
                        "manual_launch": True,
                    }
                ),
                encoding="utf-8",
            )
            (ws_plato / "leases" / "stalelease.json").write_text(
                json.dumps(
                    {
                        "endpoint_url": url,
                        "owner_workspace_dir": str(ws_dir),
                        "owner_session_slug": "platodoom-chat-staleold",
                        "status": "active",
                        "updated_at_epoch": 1700000000.0,
                    }
                ),
                encoding="utf-8",
            )
            # Newer live session sharing the exact same URL with today's bearer token
            live_payload = {
                "endpoint_url": url,
                "bearer_token": "sk-live-newest-token",
                "active_model": "qwen4-obliteratus-35b",
                "gpu_tier": "L4",
                "status": "Online",
                "heartbeat_epoch": 1800000000.0,
                "session_slug": "platodoom-chat-livenew",
                "owner_session_slug": "platodoom-chat-livenew",
                "launch_mode": "manual",
                "manual_launch": True,
            }
            (live_sess_dir / "endpoint.json").write_text(json.dumps(live_payload), encoding="utf-8")
            (user_plato / "active_endpoints" / "platodoom-chat-livenew.json").write_text(
                json.dumps(live_payload), encoding="utf-8"
            )

            env = {
                **os.environ,
                "PLATODOOM_HOME": str(ws_plato),
                "PLATODOOM_USER_HOME": str(user_plato),
                "PLATODOOM_HOME_IS_WORKSPACE": "1",
            }
            res = discover_warm_colab_endpoints(
                repo_dir=self.tmp / "other-worktree",
                target_model="active",
                allow_leased_switch=False,
                probe_timeout_sec=2.0,
                env=env,
            )
            self.assertEqual(res["match_type"], "exact_model_loaded", f"Unexpected warm discovery result: {res}")
            self.assertEqual(res["candidate"]["bearer_token"], "sk-live-newest-token")
            self.assertEqual(res["candidate"]["active_model"], "qwen4-obliteratus-35b")
            self.assertEqual(res["candidate"]["gpu_tier"], "L4")
        finally:
            srv.stop()

    def test_06_concurrent_telegram_pollers_never_double_dispatch_same_update(self) -> None:
        fake_home = self.tmp / "home_conc"
        plato_home = fake_home / ".platodoom"
        plato_home.mkdir(parents=True, exist_ok=True)
        token = "777888999:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPP5566"
        tg_api = _LoopbackTelegramApi(expected_token=token, bot_username="plato_conc_bot")
        api_base = tg_api.start()
        env = {
            **os.environ,
            "HOME": str(fake_home),
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_USER_HOME": str(plato_home),
            "PLATODOOM_AFK_TELEGRAM_API_BASE_URL": api_base,
        }
        paths = ensure_afk_layout(resolve_afk_paths(env=env))
        try:
            setup_telegram_auth(
                token=token,
                chat_id="888999",
                allowed_user_ids=["888999"],
                api_base_url=api_base,
                send_confirmation=False,
                non_interactive=True,
                env=env,
                paths=paths,
            )
            settings, repos_doc = ensure_default_afk_configs(paths)
            tg_api.updates.append(
                {
                    "update_id": 901,
                    "message": {
                        "message_id": 91,
                        "from": {"id": 888999, "is_bot": False},
                        "chat": {"id": 888999},
                        "text": "/help",
                    },
                }
            )
            barrier = threading.Barrier(2)
            results: list[dict] = []
            errors: list[Exception] = []

            def _worker() -> None:
                try:
                    barrier.wait(timeout=5.0)
                    r = poll_and_process_telegram_updates(
                        settings=settings,
                        repos=repos_doc.get("repos") or [],
                        timeout_seconds=0,
                        questions_path=paths.human_questions_path,
                        suggestions_path=paths.suggestions_path,
                        state_path=paths.afk_state_path,
                        repos_path=paths.repos_path,
                        settings_path=paths.settings_path,
                        queue_path=paths.event_queue_path,
                        env=env,
                    )
                    results.append(r)
                except Exception as exc:
                    errors.append(exc)

            t1 = threading.Thread(target=_worker)
            t2 = threading.Thread(target=_worker)
            t1.start()
            t2.start()
            t1.join(timeout=10.0)
            t2.join(timeout=10.0)

            self.assertEqual(errors, [])
            self.assertEqual(len(results), 2)
            total_processed = sum(int(r.get("processed") or 0) for r in results)
            self.assertEqual(total_processed, 1, f"Duplicate dispatch detected: {results}")
            self.assertEqual(len(tg_api.sent_messages), 1, f"Expected 1 Telegram reply, got: {tg_api.sent_messages}")
        finally:
            tg_api.stop()


if __name__ == "__main__":
    unittest.main()
