"""
Comprehensive Verification Suite for Functional Specification 019:
- Pillar 1: Standalone PlatoDoom Agent Skills (`~/.platodoom/skills/`), Frontmatter-Only CLI,
  `disable-model-invocation` dormancy, Direct `/<skill-name>` slash invocation, Subagent path propagation,
  and RC-1/RC-2 isolation (`no_skills=True`, zero repo-local/Gemini bleed).
- Pillar 2: Active-Model Local-Mac Sandcastles (`platodoom/sandcastle.py`, `/sandcastle`, `platodoom sandcastle`)
  with real git worktrees, live local OpenAI-compatible HTTP server, all-selected & hybrid `selected`+`agy` routing,
  borrower lease lifecycle, cancellation, and zero secret leakage.
- Pillar 3: Active-Model AFK RSI Factory (`platodoom/rsi/*`, `/rsi`) generalized across catalog/custom models
  with non-destructive warm session borrowing.
- Pillar 4: AGY-Style `/clear`, interactive `/resume` picker, RC-4 compute preservation across cross-model
  resume, clutter filtering, corrupt-session resilience, and <= 1,000-char lightweight model-generated naming.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

import pytest

from platodoom import cli as root_cli
from platodoom.config import resolve_skills_root_dir, resolve_user_platodoom_home
from platodoom.leases import acquire_lease, inspect_endpoint_leases
from platodoom.repl import format_resume_picker, run_interactive_repl
from platodoom.rsi import cli as rsi_cli
from platodoom.rsi import omp_runner as rsi_omp_runner
from platodoom.rsi import preflight as rsi_preflight
from platodoom.rsi.agy_runner import AgyTurnResult
from platodoom.sandcastle import (
    SandcastleOptions,
    parse_sandcastle_args,
    resolve_active_colab_context,
    resolve_role_routing,
    run_sandcastle,
)
from platodoom.session import (
    BUILTIN_SLASH_COMMANDS,
    PlatoSession,
    build_lightweight_title_excerpt,
    derive_fallback_conversation_title,
    generate_lightweight_conversation_title,
    invoke_subagent,
    is_placeholder_or_raw_title,
    list_saved_sessions,
    sanitize_generated_title,
)
from platodoom.skills import (
    SEED_AUTO_INVOCABLE_SKILLS,
    SEED_SLASH_ONLY_SKILLS,
    build_skill_discovery_prompt_pointer,
    detect_builtin_skill_collisions,
    list_discoverable_skills,
    read_standalone_skill,
    run_skills_cli,
    scan_standalone_skills,
    search_discoverable_skills,
    seed_standalone_skills,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Helpers: Ephemeral In-Process OpenAI Server & Fixtures (Always Closed in finally)
# ---------------------------------------------------------------------------

class _LocalOpenAIServer:
    """In-process OpenAI-compatible `/v1/models` and `/v1/chat/completions` server (strictly torn down on exit)."""

    def __init__(
        self,
        *,
        served_model_id: str = "Qwen/Qwen3.8-27B",
        max_model_len: int = 32768,
        expected_token: Optional[str] = "secret-test-token-12345",
        title_response: str = "<think>reasoning</think>\nRedis Cache Architecture Review",
        fail_chat_status: Optional[int] = None,
    ) -> None:
        self.served_model_id = served_model_id
        self.max_model_len = max_model_len
        self.expected_token = expected_token
        self.title_response = title_response
        self.fail_chat_status = fail_chat_status
        self.model_requests: List[Dict[str, Any]] = []
        self.chat_requests: List[Dict[str, Any]] = []
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def __enter__(self) -> "_LocalOpenAIServer":
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _check_auth(self) -> bool:
                if not outer.expected_token:
                    return True
                auth = self.headers.get("Authorization", "")
                return auth == f"Bearer {outer.expected_token}"

            def do_GET(self) -> None:
                if self.path.rstrip("/") in ("/v1/models", "/models"):
                    if not self._check_auth():
                        self.send_response(401)
                        self.end_headers()
                        self.wfile.write(b'{"error":"unauthorized"}')
                        return
                    outer.model_requests.append({"path": self.path, "auth": self.headers.get("Authorization", "")})
                    body = json.dumps(
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": outer.served_model_id,
                                    "object": "model",
                                    "root": outer.served_model_id,
                                    "max_model_len": outer.max_model_len,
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
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                try:
                    payload = json.loads(raw)
                except Exception:
                    payload = {}
                outer.chat_requests.append(payload)
                if not self._check_auth():
                    self.send_response(401)
                    self.end_headers()
                    self.wfile.write(b'{"error":"unauthorized"}')
                    return
                if outer.fail_chat_status is not None:
                    self.send_response(outer.fail_chat_status)
                    self.end_headers()
                    self.wfile.write(b'{"error":"injected failure"}')
                    return
                resp_obj = {
                    "id": "chatcmpl-test-1",
                    "object": "chat.completion",
                    "model": outer.served_model_id,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": outer.title_response},
                            "finish_reason": "stop",
                        }
                    ],
                }
                body = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        port = self._server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)


def _create_mock_gemini_skills_source(root: Path) -> Path:
    """Creates a realistic 17-skill source mirroring `~/.gemini/antigravity-cli/skills/` quirks."""
    root.mkdir(parents=True, exist_ok=True)
    for folder in SEED_AUTO_INVOCABLE_SKILLS:
        sdir = root / folder
        sdir.mkdir(parents=True, exist_ok=True)
        if folder == "domain_modeling":
            (sdir / "skill.md").write_text(
                "---\nname: domain-modeling\ndescription: Build and sharpen a domain model.\n---\n# Domain Modeling Body\n",
                encoding="utf-8",
            )
            (sdir / "CONTEXT-FORMAT.md").write_text("# Context Format Reference\n", encoding="utf-8")
        elif folder == "grill-me":
            # Intentionally true in source; seeder MUST flip to false in destination!
            (sdir / "skill.md").write_text(
                "---\nname: grill-me\ndescription: A relentless interview to sharpen a plan.\ndisable-model-invocation: true\n---\n# Grill Me Body\n",
                encoding="utf-8",
            )
        elif folder in ("select-sandcastle-agents", "design-agent-harness"):
            (sdir / "SKILL.md").write_text(
                f"---\nname: {folder}\ndescription: >-\n  Multi-line description for {folder}\n  spanning two lines.\n---\n# {folder} Body\n",
                encoding="utf-8",
            )
        else:
            (sdir / "skill.md").write_text(
                f"---\nname: {folder}\ndescription: Description for {folder} documentation and workflow.\n---\n# {folder} Body\nUNIQUE_BODY_MARKER_{folder}\n",
                encoding="utf-8",
            )

    for folder in SEED_SLASH_ONLY_SKILLS:
        sdir = root / folder
        sdir.mkdir(parents=True, exist_ok=True)
        if folder == "feature-addition":
            # Intentionally missing `name:` in source; seeder MUST normalize `name: feature-addition`
            (sdir / "skill.md").write_text(
                "---\ntitle: Feature Addition\ndescription: Autonomous multi-stage feature workflow.\n---\n# Feature Addition Body\n",
                encoding="utf-8",
            )
        elif folder == "anatomy":
            (sdir / "SKILL.md").write_text(
                "---\nname: anatomy\ndescription: Build isometric SVG figures.\nmetadata:\n  opencode/slash: \"true\"\n---\n# Anatomy Body\n",
                encoding="utf-8",
            )
            (sdir / "examples").mkdir(exist_ok=True)
            (sdir / "examples" / "demo.mjs").write_text("console.log('ok');\n", encoding="utf-8")
            (sdir / ".git").mkdir(exist_ok=True)
            (sdir / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        else:
            (sdir / "skill.md").write_text(
                f"---\nname: {folder}\ndescription: Slash-only skill {folder}.\ndisable-model-invocation: true\n---\n# {folder} Body\nMANUAL_ONLY_MARKER_{folder}\n",
                encoding="utf-8",
            )
    return root


def _init_temp_git_repo(repo_dir: Path) -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@platodoom.local"], cwd=str(repo_dir), check=True)
    subprocess.run(["git", "config", "user.name", "PlatoDoom Test"], cwd=str(repo_dir), check=True)
    (repo_dir / "README.md").write_text("# Demo Repo\n", encoding="utf-8")
    (repo_dir / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    return repo_dir


# ---------------------------------------------------------------------------
# PILLAR 1: Standalone Skills, Discovery CLI, Slash Invocation, RC-1 & RC-2
# ---------------------------------------------------------------------------

def test_pillar1_seed_17_skills_normalization_and_gemini_decoupling(tmp_path: Path) -> None:
    src = _create_mock_gemini_skills_source(tmp_path / "gemini_skills")
    dst = tmp_path / "platodoom_skills"

    res = seed_standalone_skills(source_dir=src, dest_dir=dst, force=True)
    assert res["ok"] is True
    assert res["total_skills"] == 17
    assert res["auto_invocable_count"] == 11
    assert res["slash_only_count"] == 6
    assert res["warnings"] == []

    # Verify .git inside anatomy was NOT copied while examples/demo.mjs and CONTEXT-FORMAT.md WERE copied
    assert not (dst / "anatomy" / ".git").exists()
    assert (dst / "anatomy" / "examples" / "demo.mjs").is_file()
    assert (dst / "domain_modeling" / "CONTEXT-FORMAT.md").is_file()

    # Verify grill-me flipped to false and feature-addition normalized with explicit name + true
    grill = read_standalone_skill("grill-me", caller_mode="agent", skills_dir=dst)
    assert grill["ok"] is True
    assert grill["disable_model_invocation"] is False

    fa_admin = read_standalone_skill("feature-addition", caller_mode="user", skills_dir=dst)
    assert fa_admin["ok"] is True
    assert fa_admin["name"] == "feature-addition"
    assert fa_admin["disable_model_invocation"] is True

    # Source file in gemini_skills MUST remain untouched (read-only seed source)
    assert "disable-model-invocation: true" in (src / "grill-me" / "skill.md").read_text(encoding="utf-8")

    # Mutating/deleting source directory afterward has ZERO effect on standalone skills
    (src / "research" / "skill.md").unlink()
    after = read_standalone_skill("research", caller_mode="agent", skills_dir=dst)
    assert after["ok"] is True


def test_pillar1_discovery_cli_frontmatter_only_budget_gating_and_malformed_warning(tmp_path: Path) -> None:
    src = _create_mock_gemini_skills_source(tmp_path / "gemini_skills")
    dst = tmp_path / "platodoom_skills"
    seed_standalone_skills(source_dir=src, dest_dir=dst, force=True)

    # Inject a broken YAML skill folder — must warn without crashing healthy skills
    broken_dir = dst / "broken-skill"
    broken_dir.mkdir()
    (broken_dir / "SKILL.md").write_text("---\nname: [unclosed\ndescription: oops\n---\nbody\n", encoding="utf-8")

    listed = list_discoverable_skills(include_all=False, skills_dir=dst)
    assert listed["ok"] is True
    assert listed["count"] == 11
    assert listed["elapsed_ms"] <= 150.0
    assert len(listed["warnings"]) == 1
    assert "broken-skill" in listed["warnings"][0]["skill_dir"]

    listed_names = {s["name"] for s in listed["skills"]}
    for item in listed["skills"]:
        assert set(item.keys()) == {"name", "description"}
        assert "UNIQUE_BODY_MARKER" not in item["description"]
    for slash_only in SEED_SLASH_ONLY_SKILLS:
        assert slash_only not in listed_names

    # Search preserves literal '?' and excludes manual-only skills
    searched = search_discoverable_skills("documentation-sufficient?", include_all=False, skills_dir=dst)
    assert searched["ok"] is True
    assert searched["count"] >= 1
    assert searched["skills"][0]["name"] == "documentation-sufficient?"
    assert searched["elapsed_ms"] <= 150.0

    # Agent read of disable-model-invocation: true skill MUST be denied
    denied = read_standalone_skill("anatomy", caller_mode="agent", skills_dir=dst)
    assert denied["ok"] is False
    assert denied["denied"] is True

    # CLI exit code is non-zero on agent read of slash-only skill
    rc_denied = run_skills_cli(["--skills-dir", str(dst), "read", "wayfinder"])
    assert rc_denied == 1

    # Uninitialized skills dir fails gracefully and NEVER falls back to ~/.gemini
    missing_dir = tmp_path / "uninitialized_skills"
    missing_list = list_discoverable_skills(skills_dir=missing_dir)
    assert missing_list["ok"] is False
    assert missing_list["exists"] is False
    assert missing_list["count"] == 0


def test_pillar1_direct_slash_invocation_collisions_and_rc1_rc2_isolation(tmp_path: Path) -> None:
    src = _create_mock_gemini_skills_source(tmp_path / "gemini_skills")
    skills_dst = tmp_path / "user_home" / "skills"
    seed_standalone_skills(source_dir=src, dest_dir=skills_dst, force=True)

    # Also add a skill whose name collides with built-in `/clear`
    coll_dir = skills_dst / "clear"
    coll_dir.mkdir()
    (coll_dir / "SKILL.md").write_text(
        "---\nname: clear\ndescription: Colliding test skill.\ndisable-model-invocation: false\n---\n# Clear skill\n",
        encoding="utf-8",
    )

    ws = tmp_path / "repo_ws"
    ws.mkdir()
    # Plant a rogue repo-local skill in <ws>/.platodoom/skills/ — MUST NEVER be scanned!
    rogue = ws / ".platodoom" / "skills" / "rogue-repo-skill"
    rogue.mkdir(parents=True)
    (rogue / "SKILL.md").write_text(
        "---\nname: rogue-repo-skill\ndescription: Rogue repo skill that must never be loaded.\n---\n# Rogue\n",
        encoding="utf-8",
    )

    # Verify RC-1 path isolation when PLATODOOM_HOME_IS_WORKSPACE=1
    env = {
        **os.environ,
        "PLATODOOM_HOME": str(ws / ".platodoom"),
        "PLATODOOM_WORKSPACE_HOME": str(ws / ".platodoom"),
        "PLATODOOM_HOME_IS_WORKSPACE": "1",
        "PLATODOOM_USER_HOME": str(tmp_path / "user_home"),
    }
    env.pop("PLATODOOM_CONFIG_DIR", None)
    env.pop("PLATODOOM_SKILLS_DIR", None)
    assert resolve_user_platodoom_home(env=env) == (tmp_path / "user_home").resolve()
    assert resolve_skills_root_dir(env=env) == skills_dst.resolve()

    sess = PlatoSession(
        model_alias="qwen3.8-27b",
        workspace_dir=ws,
        endpoint_url="http://127.0.0.1:1/v1",
        bearer_token="top-secret-bearer-token-999",
        auto_attach_warm=False,
        no_colab=True,
        env=env,
    )

    # Built-in `/clear` MUST win over skill named `clear`, and `/skills` MUST report the collision
    skills_cmd = sess.handle_slash_command("/skills")
    assert skills_cmd["ok"] is True
    assert any(c["command"] == "/clear" for c in skills_cmd["collisions"])
    assert "rogue-repo-skill" not in skills_cmd["output"]

    # Direct slash invocation works for BOTH auto-invocable (including literal `?` & alias) AND slash-only skills
    for cmd_str, expected_name in (
        ("/documentation-sufficient? inspect spec 019", "documentation-sufficient?"),
        ("/grill-me review caching architecture", "grill-me"),
        ("/domain_modeling define billing terms", "domain-modeling"),
        ("/wayfinder chart migration", "wayfinder"),
        ("/anatomy draw piston diagram", "anatomy"),
    ):
        res = sess.handle_slash_command(cmd_str)
        assert res["ok"] is True, f"Failed for {cmd_str}: {res}"
        assert res["skill_invocation"] is True
        assert res["skill_name"] == expected_name
        assert res["elapsed_ms"] <= 50.0
        assert "<active_skill_instructions>" in res["follow_up_prompt"]
        assert res["display_user_prompt"] == cmd_str
        if expected_name == "domain-modeling":
            assert "CONTEXT-FORMAT.md" in res["follow_up_prompt"]

    # Unknown slash command fails fast with suggestions
    unk = sess.handle_slash_command("/gril-me test")
    assert unk["ok"] is False
    assert "/grill-me" in unk["suggestions"]

    # Verify RC-2 (`no_skills=True`, < 150 tok pointer, zero manual-only names in root prompt)
    # and RC-3 (zero bearer tokens in omp child env; only PLATODOOM_ACTIVE_SESSION_DIR pointer)
    captured_omp_kwargs: Dict[str, Any] = {}

    def _fake_omp_turn(**kwargs: Any) -> Dict[str, Any]:
        captured_omp_kwargs.update(kwargs)
        return {"ok": True, "response": "Done.", "tool_events": [], "files_modified": [], "steps": 1}

    with (
        mock.patch.object(sess, "_recover_or_classify_endpoint", return_value={"ok": True, "probe": {}}),
        mock.patch("scripts.omp_qwen_adapter.resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
        mock.patch("platodoom.session.run_omp_turn", side_effect=_fake_omp_turn),
    ):
        sess.run_turn("hello there")

    assert captured_omp_kwargs["no_skills"] is True
    append_p = str(captured_omp_kwargs.get("append_system_prompt") or "")
    pointer = build_skill_discovery_prompt_pointer()
    assert len(pointer.split()) < 120
    assert "platodoom skills list" in append_p
    for slash_only in SEED_SLASH_ONLY_SKILLS:
        assert slash_only not in append_p
        assert slash_only not in sess.messages[0]["content"]
    assert "<available_skills>" not in sess.messages[0]["content"]

    child_env = captured_omp_kwargs["base_env"]
    assert child_env["PLATODOOM_ACTIVE_SESSION_DIR"] == str(sess.session_dir)
    assert "top-secret-bearer-token-999" not in json.dumps(child_env)

    # Verify subagent explicit SKILL.md path propagation (including manual-only skill)
    sub_captured: List[Dict[str, Any]] = []

    def _fake_sub_omp(**kwargs: Any) -> Dict[str, Any]:
        sub_captured.append(dict(kwargs))
        return {"ok": True, "response": "Subagent ok", "tool_events": [], "files_modified": [], "steps": 1}

    with (
        mock.patch.object(PlatoSession, "_recover_or_classify_endpoint", return_value={"ok": True, "probe": {}}),
        mock.patch("scripts.omp_qwen_adapter.resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
        mock.patch("platodoom.session.run_omp_turn", side_effect=_fake_sub_omp),
    ):
        sub_res = invoke_subagent(
            role="planner",
            prompt="Plan the module",
            parent_session=sess,
            skill_paths=["wayfinder", "documentation-sufficient?"],
        )

    assert sub_res["ok"] is True
    assert len(sub_res["skill_paths"]) == 2
    assert any(p.endswith("wayfinder/skill.md") for p in sub_res["skill_paths"])
    assert any(p.endswith("documentation-sufficient?/skill.md") for p in sub_res["skill_paths"])
    assert str((skills_dst / "wayfinder" / "skill.md").resolve()) in sub_captured[0]["prompt"]


def test_pillar1_node_launcher_never_reads_repo_local_skills(tmp_path: Path) -> None:
    src = _create_mock_gemini_skills_source(tmp_path / "gemini_skills")
    user_home = tmp_path / "isolated_user_home"
    seed_standalone_skills(source_dir=src, dest_dir=user_home / "skills", force=True)

    ws = tmp_path / "test_repo_ws"
    ws.mkdir()
    rogue = ws / ".platodoom" / "skills" / "rogue-local-only"
    rogue.mkdir(parents=True)
    (rogue / "SKILL.md").write_text(
        "---\nname: rogue-local-only\ndescription: Must never appear.\n---\n# Rogue\n",
        encoding="utf-8",
    )

    env = dict(os.environ)
    env.pop("PLATODOOM_HOME", None)
    env.pop("PLATODOOM_CONFIG_DIR", None)
    env.pop("PLATODOOM_SKILLS_DIR", None)
    env["PLATODOOM_USER_HOME"] = str(user_home)

    proc = subprocess.run(
        ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "skills", "list", "--json"],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["count"] == 11
    assert Path(data["skills_dir"]).resolve() == (user_home / "skills").resolve()
    names = {s["name"] for s in data["skills"]}
    assert "rogue-local-only" not in names


# ---------------------------------------------------------------------------
# PILLAR 2: Active-Model Local-Mac Sandcastles
# ---------------------------------------------------------------------------

def test_pillar2_sandcastle_all_selected_isolated_worktree_lease_and_secret_hygiene(tmp_path: Path) -> None:
    repo = _init_temp_git_repo(tmp_path / "repo")
    plato_home = tmp_path / "plato_home"
    src = _create_mock_gemini_skills_source(tmp_path / "gemini_skills")
    seed_standalone_skills(source_dir=src, dest_dir=plato_home / "skills", force=True)

    secret_token = "plato-secret-sandcastle-token-xyz987"
    with _LocalOpenAIServer(
        served_model_id="Qwen/Qwen3.8-27B",
        max_model_len=32768,
        expected_token=secret_token,
    ) as srv:
        env = {**os.environ, "PLATODOOM_HOME": str(plato_home), "PLATODOOM_SKILLS_DIR": str(plato_home / "skills")}
        sess = PlatoSession(
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            workspace_dir=repo,
            endpoint_url=srv.base_url,
            bearer_token=secret_token,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        acquire_lease(
            srv.base_url,
            session_slug=sess.session_slug,
            role="owner",
            consumer_type="cli",
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            env=env,
        )

        # Verify RC-3 env pointer resolution (zero token in env)
        agent_env = {**env, "PLATODOOM_ACTIVE_SESSION_DIR": str(sess.session_dir)}
        resolved_ctx = resolve_active_colab_context(env=agent_env, verify_live=True)
        assert resolved_ctx["endpoint_url"] == srv.base_url
        assert resolved_ctx["api_key"] == secret_token
        assert resolved_ctx["max_model_len"] == 32768

        omp_calls: List[Dict[str, Any]] = []
        leases_seen_midrun: List[int] = []

        def _fake_stage_omp(**kwargs: Any) -> Dict[str, Any]:
            omp_calls.append(dict(kwargs))
            l_state = inspect_endpoint_leases(srv.base_url, viewer_session_slug=sess.session_slug, env=env)
            leases_seen_midrun.append(int(l_state.get("active_borrower_count") or 0))
            # Simulate implementer writing a file inside the isolated worktree only
            wt = Path(kwargs["cwd"])
            if "Stage Objective (Implementation" in str(kwargs.get("prompt") or ""):
                (wt / "feature.py").write_text("VALUE = 42\n", encoding="utf-8")
            return {
                "ok": True,
                "response": f"Completed stage with token echo {secret_token}",
                "files_modified": ["feature.py"],
                "tool_events": [],
                "steps": 1,
            }

        progress_events: List[Dict[str, Any]] = []
        opts = parse_sandcastle_args(
            ["Add feature module", "--skill", "wayfinder"],
            workspace_dir=repo,
        )
        with mock.patch("platodoom.sandcastle.run_omp_turn", side_effect=_fake_stage_omp):
            res = run_sandcastle(
                opts,
                active_session=sess,
                env=env,
                progress_callback=progress_events.append,
            )

        assert res.ok is True
        assert res.status == "completed"
        assert res.branch.startswith("sandcastle/")
        wt_path = Path(res.worktree_path)
        assert wt_path.is_dir()
        assert (wt_path / "feature.py").is_file()
        assert Path(res.report_path).is_file()

        # Primary working tree MUST remain 100% untouched & clean!
        assert not (repo / "feature.py").exists()
        primary_status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert primary_status == ""

        # Every stage used selected active Colab model with no_skills=True & propagated wayfinder skill path
        assert len(omp_calls) == 3
        for call in omp_calls:
            assert call["endpoint_url"] == srv.base_url
            assert call["model_id"] == "Qwen/Qwen3.8-27B"
            assert call["context_window"] == 32768
            assert call["no_skills"] is True
            assert "wayfinder/skill.md" in str(call.get("append_system_prompt") or "")

        # Borrower lease was acquired during run and released cleanly on exit; owner lease intact!
        assert any(cnt >= 1 for cnt in leases_seen_midrun)
        after_leases = inspect_endpoint_leases(srv.base_url, viewer_session_slug=sess.session_slug, env=env)
        assert after_leases["active_borrower_count"] == 0
        assert after_leases["owner_session_slug"] == sess.session_slug
        assert sess.endpoint_url == srv.base_url
        assert sess.active_model == "qwen3.8-27b"

        # Secret hygiene: zero bearer tokens in state.json, blackboard.jsonl, logs, or summary.md
        state_text = (repo / ".sandcastle" / "runs" / res.run_id / "state.json").read_text(encoding="utf-8")
        bb_text = (repo / ".sandcastle" / "runs" / res.run_id / "blackboard.jsonl").read_text(encoding="utf-8")
        summary_text = Path(res.report_path).read_text(encoding="utf-8")
        assert secret_token not in state_text
        assert secret_token not in bb_text
        assert secret_token not in summary_text
        assert any(e.get("event") == "run_started" for e in progress_events)
        assert any(e.get("event") == "run_finished" for e in progress_events)


def test_pillar2_sandcastle_hybrid_routing_roster_cancel_and_fail_fast(tmp_path: Path) -> None:
    repo = _init_temp_git_repo(tmp_path / "repo_hybrid")
    plato_home = tmp_path / "plato_home"
    roster_file = tmp_path / "roster.json"
    roster_file.write_text(
        json.dumps(
            {
                "roles": {
                    "scan": "selected",
                    "plan": "agy:gemini-4-hydrogen-high",
                    "implement": "selected",
                }
            }
        ),
        encoding="utf-8",
    )

    # Unsupported backend prefix fails fast
    bad_opts = parse_sandcastle_args(["task", "--role", "plan=openai:gpt-5"], workspace_dir=repo)
    with pytest.raises(ValueError, match="Unsupported Sandcastle backend prefix"):
        resolve_role_routing(bad_opts, active_model="qwen3.8-27b")

    # Missing active Colab endpoint fails fast BEFORE creating any worktree
    opts_no_ep = parse_sandcastle_args(["task"], workspace_dir=repo)
    empty_env = {"PATH": os.environ.get("PATH", ""), "PLATODOOM_HOME": str(plato_home)}
    with pytest.raises(RuntimeError, match="No active Colab model endpoint"):
        run_sandcastle(opts_no_ep, active_session=None, env=empty_env)

    # Hybrid execution: scan & implement -> selected Colab, plan -> AGY
    with _LocalOpenAIServer(served_model_id="deepseek-ai/DeepSeek-R1-Distill-Qwen-14B", max_model_len=16384, expected_token=None) as srv:
        env = {**os.environ, "PLATODOOM_HOME": str(plato_home)}
        sess = PlatoSession(
            model_alias="r1-14b",
            gpu_tier="L4",
            workspace_dir=repo,
            endpoint_url=srv.base_url,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        opts = parse_sandcastle_args(["Refactor parser", "--roster", str(roster_file)], workspace_dir=repo)
        targets = resolve_role_routing(opts, active_model="r1-14b")
        assert [(t.stage, t.backend, t.model) for t in targets] == [
            ("scan", "selected", "r1-14b"),
            ("plan", "agy", "gemini-4-hydrogen-high"),
            ("implement", "selected", "r1-14b"),
        ]

        agy_calls: List[Dict[str, Any]] = []
        omp_calls: List[Dict[str, Any]] = []

        def _fake_omp(**kwargs: Any) -> Dict[str, Any]:
            omp_calls.append(dict(kwargs))
            return {"ok": True, "response": "omp ok", "files_modified": [], "tool_events": [], "steps": 1}

        def _fake_agy(**kwargs: Any) -> AgyTurnResult:
            agy_calls.append(dict(kwargs))
            return AgyTurnResult(
                conversation_id="conv-1",
                status="ok",
                response_text="agy plan ok",
                structured_output=None,
                duration_seconds=0.12,
                usage=None,
            )

        with (
            mock.patch("platodoom.sandcastle._verify_agy_cli_available", return_value="agy 1.0"),
            mock.patch("platodoom.sandcastle.run_omp_turn", side_effect=_fake_omp),
            mock.patch("platodoom.sandcastle.run_agy_stream_json", side_effect=_fake_agy),
        ):
            res = run_sandcastle(opts, active_session=sess, env=env)

        assert res.ok is True
        assert len(omp_calls) == 2
        assert len(agy_calls) == 1
        assert agy_calls[0]["model"] == "gemini-4-hydrogen-high"

        # Clean cancellation mid-run preserves owner session & warm endpoint
        cancel_ev = threading.Event()

        def _cancel_on_first_stage(**kwargs: Any) -> Dict[str, Any]:
            cancel_ev.set()
            return {"ok": False, "cancelled": True, "response": "", "error": "cancelled", "tool_events": [], "files_modified": []}

        opts_cancel = parse_sandcastle_args(["Long task"], workspace_dir=repo)
        with mock.patch("platodoom.sandcastle.run_omp_turn", side_effect=_cancel_on_first_stage):
            c_res = run_sandcastle(opts_cancel, active_session=sess, env=env, cancel_event=cancel_ev)
        assert c_res.ok is False
        assert c_res.cancelled is True
        assert c_res.status == "cancelled"
        assert sess.endpoint_url == srv.base_url


# ---------------------------------------------------------------------------
# PILLAR 3: Active-Model AFK RSI Factory
# ---------------------------------------------------------------------------

def test_pillar3_rsi_generalized_models_and_warm_non_destructive_borrow(tmp_path: Path) -> None:
    # Generalized validator accepts non-Qwen4 catalog models & custom HF repos
    alias1, gpu1, _ = rsi_preflight.validate_model_hardware_compatibility("qwen3.8-27b", "A100")
    assert alias1 == "qwen3.8-27b"
    assert gpu1 == "A100"

    alias2, gpu2, _ = rsi_preflight.validate_model_hardware_compatibility("qwen-9b", "T4")
    assert alias2 == "qwen-9b"
    assert gpu2 == "T4"

    alias3, gpu3, _ = rsi_preflight.validate_model_hardware_compatibility("meta-llama/Llama-3.3-70B-Instruct", "H100")
    assert alias3 == "meta-llama/Llama-3.3-70B-Instruct"
    assert gpu3 == "H100"

    # Legacy Qwen4 validator preserves strict Qwen4 invariant for existing tests
    with pytest.raises(ValueError, match="not a supported Qwen4 model"):
        rsi_preflight.validate_qwen4_hardware_compatibility("qwen-9b", "T4")

    # Warm borrow of active interactive session: zero duplicate boot, real context_window, borrower-only release
    plato_home = tmp_path / "plato_home"
    ws = tmp_path / "ws"
    ws.mkdir()
    with _LocalOpenAIServer(served_model_id="Qwen/Qwen3.8-27B", max_model_len=32768, expected_token="rsi-tok-123") as srv:
        env = {**os.environ, "PLATODOOM_HOME": str(plato_home)}
        sess = PlatoSession(
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            workspace_dir=ws,
            endpoint_url=srv.base_url,
            bearer_token="rsi-tok-123",
            max_model_len=32768,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        acquire_lease(
            srv.base_url,
            session_slug=sess.session_slug,
            role="owner",
            consumer_type="cli",
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            env=env,
        )

        mgr = rsi_omp_runner.ColabEndpointManager(
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            workspace_dir=ws,
            active_session=sess,
            env=env,
        )
        with mock.patch.object(rsi_omp_runner, "PlatodoomSession", side_effect=AssertionError("Must not cold-boot a second session!")):
            ctx = mgr.acquire()

        assert ctx.borrowed_external_session is True
        assert ctx.reused_warm is True
        assert ctx.endpoint_url == srv.base_url
        assert ctx.context_window == 32768  # real served max_model_len (NOT hardcoded 1048576)
        assert ctx.borrower_lease_slug is not None

        mid_leases = inspect_endpoint_leases(srv.base_url, viewer_session_slug=sess.session_slug, env=env)
        assert mid_leases["active_borrower_count"] == 1
        assert mid_leases["owner_session_slug"] == sess.session_slug

        mgr.release()
        end_leases = inspect_endpoint_leases(srv.base_url, viewer_session_slug=sess.session_slug, env=env)
        assert end_leases["active_borrower_count"] == 0
        assert end_leases["owner_session_slug"] == sess.session_slug
        assert sess.endpoint_url == srv.base_url

        # In-session `/rsi preflight` with no endpoint fails fast
        disconnected = PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=ws,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        disconnected.endpoint_url = None
        captured: List[str] = []
        rc_fail = rsi_cli.run_rsi_cli(["preflight", "--dry-run"], active_session=disconnected, output_fn=captured.append, env=env)
        assert rc_fail == 1
        assert any("No active Colab model endpoint" in line for line in captured)


# ---------------------------------------------------------------------------
# PILLAR 4: `/clear`, `/resume` Picker, RC-4 Compute Preservation & Naming
# ---------------------------------------------------------------------------

def test_pillar4_lightweight_naming_1000_char_cap_and_failure_isolation(tmp_path: Path) -> None:
    huge_paste = "SELECT * FROM events; " * 1000  # > 22 KB!
    huge_reply = "Here is a very long analysis " * 500
    excerpt = build_lightweight_title_excerpt(huge_paste, huge_reply, max_total_chars=1000)
    assert len(excerpt) <= 1000
    assert sanitize_generated_title("<think>thinking...</think>\nSQL Event Query Optimization.") == "SQL Event Query Optimization"
    assert is_placeholder_or_raw_title("platodoom-chat-03782be2") is True
    assert is_placeholder_or_raw_title("Resumed Conversation") is True
    assert not is_placeholder_or_raw_title(derive_fallback_conversation_title("Fix redis cache eviction race"))

    plato_home = tmp_path / "plato_home"
    ws = tmp_path / "ws"
    ws.mkdir()
    env = {**os.environ, "PLATODOOM_HOME": str(plato_home)}

    # Live local HTTP server verifies strictly <= 1000-char naming payload, once-only firing, and /rename protection
    with _LocalOpenAIServer(
        served_model_id="Qwen/Qwen3.8-27B",
        expected_token="name-tok-1",
        title_response="<think>ok</think>\nRedis Eviction Policy Debugging",
    ) as srv:
        sess = PlatoSession(
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            workspace_dir=ws,
            endpoint_url=srv.base_url,
            bearer_token="name-tok-1",
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        sess.messages.append({"role": "user", "content": huge_paste})
        sess.messages.append({"role": "assistant", "content": huge_reply})
        sess.turn_count = 1
        sess._schedule_lightweight_title_generation(huge_paste, huge_reply, sync=True)

        assert sess.title == "Redis Eviction Policy Debugging"
        assert sess.title_source == "model"
        assert sess.title_generated is True
        assert len(srv.chat_requests) == 1
        sent_user_content = srv.chat_requests[0]["messages"][1]["content"]
        assert len(sent_user_content) <= 1000
        assert srv.chat_requests[0]["max_tokens"] == 24

        # Second call does NOT re-trigger naming
        sess._schedule_lightweight_title_generation("Turn 2 message", "Turn 2 reply", sync=True)
        assert len(srv.chat_requests) == 1

        # Manual /rename sets title_source="user" and is persisted
        sess.rename_conversation("Custom Architecture Session")
        assert sess.title == "Custom Architecture Session"
        assert sess.title_source == "user"

        # End-to-end async trigger via run_turn() with auto_name_conversation=True
        srv.chat_requests.clear()
        sess_auto = PlatoSession(
            model_alias="qwen3.8-27b",
            gpu_tier="A100",
            workspace_dir=ws,
            endpoint_url=srv.base_url,
            bearer_token="name-tok-1",
            auto_attach_warm=False,
            auto_name_conversation=True,
            no_colab=True,
            env=env,
        )
        with (
            mock.patch.object(sess_auto, "_recover_or_classify_endpoint", return_value={"ok": True, "probe": {}}),
            mock.patch("scripts.omp_qwen_adapter.resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
            mock.patch(
                "platodoom.session.run_omp_turn",
                return_value={"ok": True, "response": "Checked the Redis LRU eviction settings.", "tool_events": [], "files_modified": [], "steps": 1},
            ),
        ):
            r_auto = sess_auto.run_turn("Why is Redis evicting hot session keys under memory pressure?")
        assert r_auto["ok"] is True
        assert sess_auto._title_thread is not None
        sess_auto._title_thread.join(timeout=5.0)
        assert sess_auto.title == "Redis Eviction Policy Debugging"
        assert sess_auto.title_source == "model"
        saved_meta = json.loads((sess_auto.session_dir / "session.json").read_text(encoding="utf-8"))
        assert saved_meta["title"] == "Redis Eviction Policy Debugging"
        assert saved_meta["title_source"] == "model"
        assert len(srv.chat_requests) == 1
        assert len(srv.chat_requests[0]["messages"][1]["content"]) <= 1000

    # Failure isolation: HTTP 500 logs `title_generation_error` and retains clean fallback (never raw slug)
    with _LocalOpenAIServer(expected_token=None, fail_chat_status=500) as bad_srv:
        sess_err = PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=ws,
            endpoint_url=bad_srv.base_url,
            auto_attach_warm=False,
            no_colab=True,
            env=env,
        )
        sess_err._schedule_lightweight_title_generation(
            "Debug websocket reconnect backoff",
            "Let's inspect the backoff loop.",
            sync=True,
        )
        assert not is_placeholder_or_raw_title(sess_err.title)
        assert "Debug websocket reconnect backoff" in sess_err.title
        transcript_text = (sess_err.session_dir / "transcript.jsonl").read_text(encoding="utf-8")
        assert "title_generation_error" in transcript_text


def test_pillar4_clear_and_resume_picker_filtering_and_rc4_compute_preservation(tmp_path: Path) -> None:
    plato_home = tmp_path / "plato_home"
    ws = tmp_path / "ws"
    ws.mkdir()
    env = {**os.environ, "PLATODOOM_HOME": str(plato_home)}
    sessions_root = plato_home / "sessions"
    sessions_root.mkdir(parents=True)

    # 1. Seed legacy human conversation originally on a DIFFERENT model/GPU (qwen-9b on T4) with raw slug title!
    old_slug = "platodoom-chat-aa11bb22"
    old_dir = sessions_root / old_slug
    old_dir.mkdir()
    (old_dir / "session.json").write_text(
        json.dumps(
            {
                "session_id": "aa11bb22",
                "session_slug": old_slug,
                "session_type": "interactive",
                "title": old_slug,  # Legacy raw slug — MUST be upgraded cleanly!
                "active_model": "qwen-9b",
                "model_alias": "qwen-9b",
                "gpu_tier": "T4",
                "vram_total_gb": 15.0,
                "workflow_mode": "build",
                "access_mode": "confirm-writes",
                "workspace_dir": str(ws),
                "turn_count": 2,
                "message_count": 5,
                "updated_at": "2026-12-18T10:00:00Z",
                "updated_at_epoch": time.time() - 3600,
            }
        ),
        encoding="utf-8",
    )
    (old_dir / "messages.json").write_text(
        json.dumps(
            [
                {"role": "system", "content": "sys"},
                {"role": "user", "content": "Design zero-downtime Postgres migration"},
                {"role": "assistant", "content": "Use expand-and-contract steps."},
                {"role": "user", "content": "Add rollback plan"},
                {"role": "assistant", "content": "Keep old column populated until verified."},
            ]
        ),
        encoding="utf-8",
    )

    # 2. Seed internal clutter directories that MUST be filtered out of human_only `/resume`
    for junk_name in ("fs020-live-verify", "swarm-project-1234"):
        jd = sessions_root / junk_name
        jd.mkdir()
        (jd / "session.json").write_text(json.dumps({"session_slug": junk_name, "turn_count": 3}), encoding="utf-8")

    zero_dir = sessions_root / "platodoom-chat-00000000"
    zero_dir.mkdir()
    (zero_dir / "session.json").write_text(
        json.dumps({"session_slug": "platodoom-chat-00000000", "session_type": "interactive", "turn_count": 0}),
        encoding="utf-8",
    )

    # 3. Seed a corrupt saved session directory — MUST be skipped with warning, never crashing `/resume`
    corrupt_dir = sessions_root / "platodoom-chat-deadbeef"
    corrupt_dir.mkdir()
    (corrupt_dir / "session.json").write_text("{corrupt json", encoding="utf-8")

    # Start live interactive session on qwen3.8-27b / A100 with warm endpoint
    warm_url = "https://warm-live-test.ngrok.app/v1"
    sess = PlatoSession(
        model_alias="qwen3.8-27b",
        gpu_tier="A100",
        workspace_dir=ws,
        endpoint_url=warm_url,
        bearer_token="live-warm-token",
        max_model_len=65536,
        auto_attach_warm=False,
        no_colab=True,
        env=env,
    )
    sess.gpu_role = "owner"
    sess.owner_session_slug = sess.session_slug
    acquire_lease(
        warm_url,
        session_slug=sess.session_slug,
        role="owner",
        consumer_type="cli",
        model_alias="qwen3.8-27b",
        gpu_tier="A100",
        env=env,
    )

    # `/clear` on 0-turn session creates ZERO junk directories
    slug_before_empty_clear = sess.session_slug
    dirs_before_empty_clear = set(p.name for p in sessions_root.iterdir())
    empty_clear = sess.handle_slash_command("/clear")
    assert empty_clear["ok"] is True
    assert empty_clear["saved_previous"] is False
    assert sess.session_slug == slug_before_empty_clear
    assert set(p.name for p in sessions_root.iterdir()) == dirs_before_empty_clear

    # Add 1 real turn, give it a model title, then `/clear` -> saves & switches cleanly in <= 250 ms
    sess.messages.append({"role": "user", "content": "Profile CUDA kernel occupancy"})
    sess.messages.append({"role": "assistant", "content": "Inspect warp stall reasons first."})
    sess.turn_count = 1
    sess.title = "CUDA Kernel Occupancy Profiling"
    sess.title_source = "model"
    sess.title_generated = True

    t0 = time.perf_counter()
    clear_res = sess.handle_slash_command("/clear")
    clear_ms = (time.perf_counter() - t0) * 1000.0
    assert clear_res["ok"] is True
    assert clear_res["saved_previous"] is True
    assert clear_ms <= 250.0
    assert sess.session_slug != slug_before_empty_clear
    assert sess.turn_count == 0
    assert sess.endpoint_url == warm_url
    assert sess.active_model == "qwen3.8-27b"
    assert sess.gpu_tier == "A100"
    assert sess.max_model_len == 65536

    # Bare `/resume` human-filtered list: just-cleared conversation is #1, legacy raw slug upgraded, junk & corrupt filtered!
    warnings: List[Dict[str, str]] = []
    human_list = list_saved_sessions(sessions_root=sessions_root, human_only=True, warnings_out=warnings)
    assert len(human_list) == 2
    assert len(warnings) == 1
    assert warnings[0]["slug"] == "platodoom-chat-deadbeef"
    assert human_list[0]["title"] == "CUDA Kernel Occupancy Profiling"
    assert human_list[1]["title"] == "Design zero-downtime Postgres migration"
    picker_text = format_resume_picker(human_list, active_slug=sess.session_slug)
    assert "platodoom-chat-" not in picker_text
    assert "fs020-live-verify" not in picker_text
    assert "CUDA Kernel Occupancy Profiling" in picker_text
    assert "Design zero-downtime Postgres migration" in picker_text

    # Test interactive REPL bare `/resume` cancel (Enter) -> zero state mutation, then pick #2 (qwen-9b/T4 conversation)
    outputs: List[str] = []
    scripted_inputs = iter(["/resume", "", "/resume", "2", "/exit"])
    rc = run_interactive_repl(
        sess,
        input_fn=lambda _prompt="": next(scripted_inputs),
        output_fn=outputs.append,
    )
    assert rc == 0
    joined_out = "\n".join(outputs)
    assert "Resume cancelled." in joined_out
    assert "Design zero-downtime Postgres migration" in joined_out
    assert "Last Conversation Turn" in joined_out

    # HARD COMPUTE-PRESERVATION INVARIANT (RC-4):
    # Resumed old qwen-9b/T4 conversation MUST keep live connected qwen3.8-27b / A100 / warm_url / 65536 untouched!
    assert sess.session_slug == old_slug
    assert sess.title == "Design zero-downtime Postgres migration"
    assert sess.turn_count == 2
    assert sess.active_model == "qwen3.8-27b"
    assert sess.gpu_tier == "A100"
    assert sess.endpoint_url == warm_url
    assert sess.bearer_token == "live-warm-token"
    assert sess.max_model_len == 65536
    assert "Originally created on 'qwen-9b'" in joined_out
