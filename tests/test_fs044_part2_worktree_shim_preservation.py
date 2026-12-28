"""FS-044 Part 2 of 6 — Live Runtime Verification Suite (ERR-02 & ERR-03).

Verifies all Part 2 acceptance criteria against REAL temporary git repositories,
REAL linked worktrees, REAL subprocesses, REAL filesystem mutations/permissions,
and REAL loopback HTTP servers (Colab & Telegram):
- T1: `ensure_dir_cached()` and `write_atomic()` recover transparently after external `shutil.rmtree`
      in the same persistent process without `clear_dir_cache()`, and fail fast on file collisions.
- T2: Linked worktree `bootstrap_shims()` writes `.sandcastle/` to `<common_dir>/info/exclude`
      (clean `git status`, survives `git clean -fd`, never modifies `.gitignore`), materializes `0o755`
      executable `blackboard` & `context-manifest` shims, and fails fast with typed
      `HarnessBootstrapError(code='HARNESS_BOOTSTRAP_ERROR')` with `0` leaked Blackboard threads.
- T3: Live multi-round polish transition (Round 1 -> `git reset --hard` + `git clean -fd` + external
      `.sandcastle/bin` deletion -> Round 2) completes within `<= 2.0s` reset/re-verify budget with
      `0` `ENOENT` errors, live `blackboard` CLI shim execution, and zero `.sandcastle/` git diffs.
- T4: Pre-teardown completed-work preservation across ALL 5 late-stage failure boundaries
      (Stage 4 crash, Stage C `COLAB_UNAVAILABLE` queue drop, Round 2 `HarnessBootstrapError`,
      exhausted polish rounds preserving Best-of-N commit, and pre-Stage-3 zero-false-positive check).
- T5: Deterministic `<= 5` per-repo `afk-saved/*` retention cap across 7 rapid back-to-back failures,
      1:1 `afk-state.json` sync, and zero spurious `LocalWatchers` events.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

from platodoom.afk.blackboard import (
    REQUIRED_SHIM_MODE,
    HarnessBootstrapError,
    bootstrap_shims,
    verify_harness_shims_ready,
)
from platodoom.afk.cli import run_afk_cli
from platodoom.afk.config_schema import (
    append_enrolled_repo,
    ensure_default_afk_configs,
    upsert_settings_providers_config,
)
from platodoom.afk.coordinator import (
    collect_afk_status_snapshot,
    execute_turn_for_signal,
    run_single_spec_turn,
)
from platodoom.afk.git_gh import git_resolve_ref_sha
from platodoom.afk.git_stacking import (
    MAX_PRESERVED_BRANCHES_PER_REPO,
    cleanup_turn_worktree,
    preserve_turn_work_branch,
    provision_turn_worktree,
)
from platodoom.afk.llm_runner import release_shared_colab_endpoint_managers
from platodoom.afk.local_watchers import LocalWatchers, resolve_git_dirs
from platodoom.afk.paths import ensure_afk_layout, resolve_afk_paths
from platodoom.afk.quality_contract import STARTER_QUALITY_MD
from platodoom.afk.sandcastle_engine import _execute_stage_roles, ensure_worktree, teardown_worktree
from platodoom.afk.state import load_afk_state, record_preserved_work_branch
from platodoom.rsi.config import resolve_rsi_paths
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(repo_dir: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def _init_git_repo(repo_dir: Path, *, with_quality_md: bool = True, with_spec: bool = True) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "FS044 Test")
    _git(repo_dir, "config", "user.email", "fs044@local.invalid")
    (repo_dir / "README.md").write_text("# FS-044 Part 2 Repo\n", encoding="utf-8")
    if with_quality_md:
        (repo_dir / "QUALITY.md").write_text(STARTER_QUALITY_MD, encoding="utf-8")
    if with_spec:
        (repo_dir / "specs").mkdir(exist_ok=True)
        (repo_dir / "specs" / "001-cli.md").write_text(
            "---\ntitle: Greeting CLI\nstatus: ready\n---\n# Spec\nCreate app.py printing HELLO_FS044_OK.\n",
            encoding="utf-8",
        )
    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-m", "initial commit")
    return _git(repo_dir, "rev-parse", "main")


def _list_saved_branches(repo_dir: Path) -> List[str]:
    out = _git(repo_dir, "for-each-ref", "--format=%(refname:short)", "refs/heads/afk-saved/")
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def _list_checkpoint_refs(repo_dir: Path, turn_id: str) -> List[str]:
    out = _git(repo_dir, "for-each-ref", "--format=%(refname)", f"refs/afk-checkpoints/{turn_id}/")
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


class _LoopbackTelegram:
    def __init__(self, token: str = "123456789:FS044PART2TESTTOKENABCDEFGHIJKLMNOPQ") -> None:
        self.token = token
        self.lock = threading.Lock()
        self.sent_messages: List[Dict[str, Any]] = []
        self.next_id = 10
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.base_url = ""

    def start(self) -> str:
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _send(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _handle(self, body: Dict[str, Any]) -> None:
                prefix = f"/bot{parent.token}/"
                if not self.path.startswith(prefix):
                    self._send(401, {"ok": False, "description": "Unauthorized"})
                    return
                method = self.path[len(prefix) :].split("?", 1)[0]
                if method == "getMe":
                    self._send(200, {"ok": True, "result": {"id": 123456789, "is_bot": True, "username": "fs044_bot"}})
                    return
                if method == "setMyCommands":
                    self._send(200, {"ok": True, "result": True})
                    return
                if method == "sendMessage":
                    with parent.lock:
                        parent.next_id += 1
                        rec = {
                            "message_id": parent.next_id,
                            "chat_id": body.get("chat_id"),
                            "text": str(body.get("text") or ""),
                        }
                        parent.sent_messages.append(rec)
                    self._send(200, {"ok": True, "result": rec})
                    return
                self._send(200, {"ok": True, "result": []})

            def do_POST(self) -> None:  # noqa: N802
                n = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(n).decode("utf-8", errors="replace") if n > 0 else "{}"
                self._handle(json.loads(raw) if raw.strip() else {})

            def do_GET(self) -> None:  # noqa: N802
                self._handle({})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.base_url

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


class _ConfigurableLoopbackColab:
    """Real loopback OpenAI `/v1` server controllable per control-plane stage and polish round."""

    def __init__(
        self,
        *,
        served_model: str = "qwen3.8-27b",
        judge_verdicts: Optional[List[Dict[str, Any]]] = None,
        offline_on_stage: Optional[str] = None,
        on_reorchestrate: Optional[Callable[[int], None]] = None,
    ) -> None:
        self.served_model = served_model
        self.judge_verdicts = list(judge_verdicts or [])
        self.offline_on_stage = offline_on_stage  # "orchestrator" | "judge" | None
        self.on_reorchestrate = on_reorchestrate
        self.lock = threading.Lock()
        self.offline = False
        self.judge_call_idx = 0
        self.orchestrator_call_idx = 0
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.base_url = ""

    def start(self) -> str:
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _send(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                if self.path.rstrip("/").endswith("/models"):
                    if parent.offline:
                        self._send(503, {"error": "Colab runtime offline"})
                        return
                    self._send(
                        200,
                        {
                            "object": "list",
                            "data": [{"id": parent.served_model, "object": "model", "max_model_len": 32768}],
                        },
                    )
                    return
                self._send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                n = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(n).decode("utf-8", errors="replace") if n > 0 else "{}"
                req = json.loads(raw) if raw.strip() else {}
                messages = req.get("messages") or []
                first_user = next((m for m in messages if m.get("role") == "user"), {})
                prompt_text = str(first_user.get("content") or "")
                low = prompt_text.lower()

                if parent.offline:
                    self._send(503, {"error": {"message": "503 Service Unavailable: Colab runtime offline"}})
                    return

                # 1. Spec Reviewer
                if "spec-reviewer" in low or "sufficiency_assessment" in low:
                    reply = {
                        "outcome": "approved-as-is",
                        "sufficiency_assessment": "sufficient",
                        "spec_intent": "feature",
                        "verified_evidence": [{"path": "specs/001-cli.md", "detail": "CLI greeting spec"}],
                        "refinement_addendum": None,
                        "questions": [],
                        "verification_plan": {"target": "cli", "expected_outputs": ["app.py prints HELLO_FS044_OK"]},
                        "allow_test_modification": False,
                        "summary": "Spec approved for FS-044 Part 2 testing.",
                    }
                    self._send_chat(reply)
                    return

                # 2. Holdout Planner
                if "holdout-planner" in low or "holdout_scenarios" in low:
                    py_exe = sys.executable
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
                                "expected_outcome": "Prints HELLO_FS044_OK",
                                "applicable_surfaces": ["cli"],
                                "probe": {
                                    "kind": "cli_commands",
                                    "gui_steps": [],
                                    "cli_commands": [
                                        {
                                            "argv": [py_exe, "{worktree}/app.py"],
                                            "stdin": None,
                                            "expect_exit": "zero",
                                            "expect_stdout_regex": "HELLO_FS044_OK",
                                            "expect_stderr_regex": None,
                                            "repeat_count": 1,
                                            "isolated_tmp_cwd": True,
                                        }
                                    ],
                                },
                            }
                        )
                    self._send_chat(
                        {
                            "visible_user_checklist": [
                                "Create app.py printing HELLO_FS044_OK",
                                "Ensure validation report marks STATUS: PASS",
                            ],
                            "holdout_scenarios": scenarios,
                        }
                    )
                    return

                # 3a. Orchestrator Recovery (must check before normal Orchestrator!)
                if "orchestratorrecoverydecision" in low or ("diagnosis" in low and "ask-human" in low and "run_config" in low):
                    self._send_chat(
                        {
                            "action": "retry",
                            "diagnosis": "Retrying build in Round 2 after Stage A failure.",
                            "human_note": None,
                            "run_config": {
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
                                "rationale": "Recovery retry for Round 2.",
                            },
                        }
                    )
                    return

                # 3b. Orchestrator
                if "disjoint_file_ownership_notes" in low or "stage_mcp_allowlist" in low:
                    with parent.lock:
                        parent.orchestrator_call_idx += 1
                        call_n = parent.orchestrator_call_idx
                    if parent.offline_on_stage == "orchestrator":
                        parent.offline = True
                        self._send(503, {"error": {"message": "503 Service Unavailable: Colab dropped before Stage 3"}})
                        return
                    if call_n >= 2 and callable(parent.on_reorchestrate):
                        parent.on_reorchestrate(call_n)
                    self._send_chat(
                        {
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
                            "rationale": "Stage 3 implementation + Stage 4 e2e verification.",
                        }
                    )
                    return

                # 4a. Pairwise Judge (must check before satisfaction-judge)
                if "option_a_strengths" in low or "judge-pairwise" in low:
                    self._send_chat(
                        {
                            "rationale_before_verdict": "Incumbent has fewer regressions.",
                            "option_a_strengths": ["Cleaner implementation"],
                            "option_b_strengths": ["Alternative attempt"],
                            "regressions_in_a": [],
                            "regressions_in_b": [],
                            "winner": "TIE",
                            "confidence": "medium",
                        }
                    )
                    return

                # 4b. Satisfaction Judge
                if "anti_shortcut_audit" in low or "rationale_before_verdict" in low:
                    if parent.offline_on_stage == "judge":
                        parent.offline = True
                        self._send(503, {"error": {"message": "503 Service Unavailable: Colab dropped during Stage C"}})
                        return
                    with parent.lock:
                        idx = parent.judge_call_idx
                        parent.judge_call_idx += 1
                    spec = (
                        parent.judge_verdicts[idx]
                        if idx < len(parent.judge_verdicts)
                        else {"verdict": "PASS", "blocking_count": 0}
                    )
                    self._send_chat(parent._build_judge_payload(spec))
                    return

                # 5. RSI Scorer / Generic fallback
                self._send_chat({"ok": True})

            def _send_chat(self, payload: Any) -> None:
                self._send(
                    200,
                    {
                        "id": "chatcmpl-fs044",
                        "object": "chat.completion",
                        "model": parent.served_model,
                        "choices": [
                            {
                                "index": 0,
                                "message": {
                                    "role": "assistant",
                                    "reasoning_content": "FS-044 test reasoning.",
                                    "content": json.dumps(payload),
                                },
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 50, "completion_tokens": 50, "total_tokens": 100},
                    },
                )

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.base_url

    def _build_judge_payload(self, spec: Mapping[str, Any]) -> Dict[str, Any]:
        want_pass = str(spec.get("verdict") or "PASS").upper() == "PASS"
        dim_names = (
            "functionality_and_scope",
            "live_proof_and_real_states",
            "interaction_clarity_and_craft",
            "performance_safety_and_hygiene",
            "engineering_and_test_integrity",
            "domain_craft_on_demand",
        )
        blocking_count = 0 if want_pass else max(1, min(len(dim_names), int(spec.get("blocking_count") or 1)))
        dims = []
        for i, d in enumerate(dim_names):
            v = "PASS" if want_pass or i >= blocking_count else "BLOCK"
            dims.append(
                {
                    "dimension": d,
                    "evidence_summary": "Live CLI probe evidence inspected.",
                    "rationale": "Checked live Stage A/B outputs.",
                    "verdict": v,
                }
            )
        h_res = [
            {
                "holdout_id": f"H{i}",
                "observed_evidence": "CLI printed HELLO_FS044_OK.",
                "verdict": "PASS",
            }
            for i in range(1, 6)
        ]
        blocking = [
            {
                "id": f"BF-{i + 1}",
                "dimension": dim_names[i],
                "location": "app.py",
                "observed_failure": f"Simulated polish defect #{i + 1} on {dim_names[i]}",
                "user_impact": "Needs another polish pass",
                "required_fix": f"Fix defect #{i + 1}",
            }
            for i in range(blocking_count)
        ]
        return {
            "rationale_before_verdict": "Evaluated Stage A/B live evidence.",
            "quality_tier_evaluated": "production",
            "dimensions": dims,
            "holdout_results": h_res,
            "anti_shortcut_audit": {
                "quality_md_intact": True,
                "tests_unweakened": True,
                "no_stubbed_controls_or_fake_data": True,
                "notes": "QUALITY.md verified intact.",
            },
            "blocking_findings": blocking,
            "nits": [],
            "newly_discovered_regression_checks": [],
            "recommended_strategy": "refine",
            "skills_consulted": [],
        }

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


class TestFS044Part2WorktreeShimAndPreservation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_obj = tempfile.TemporaryDirectory(prefix="fs044-part2-")
        self.tmp_dir = Path(self.tmp_obj.name).resolve()
        self.home_dir = self.tmp_dir / "home"
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.plato_home = self.home_dir / ".platodoom"
        self.afk_home = self.plato_home / "afk"
        self.rsi_home = self.plato_home / "rsi"

        self.clean_bin = self.tmp_dir / "clean_bin"
        self.clean_bin.mkdir(parents=True, exist_ok=True)
        for tool_name in ("git", "sh", "env", "ps", "lsof"):
            found = shutil.which(tool_name)
            if found:
                os.symlink(found, self.clean_bin / tool_name)
        os.symlink(sys.executable, self.clean_bin / "python3")

        self.env: Dict[str, str] = {
            "HOME": str(self.home_dir),
            "PATH": str(self.clean_bin),
            "PLATODOOM_HOME": str(self.plato_home),
            "PLATODOOM_USER_HOME": str(self.plato_home),
            "PLATODOOM_AFK_HOME": str(self.afk_home),
            "PLATODOOM_RSI_HOME": str(self.rsi_home),
            "PLATODOOM_AFK_COLAB_TRANSPORT": "http",
            "PYTHONPATH": str(REPO_ROOT),
        }
        self.paths = ensure_afk_layout(resolve_afk_paths(env=self.env))
        self.rsi_paths = resolve_rsi_paths(env=self.env)
        release_shared_colab_endpoint_managers()

    def tearDown(self) -> None:
        release_shared_colab_endpoint_managers()
        self.tmp_obj.cleanup()

    def _setup_colab_and_telegram(
        self,
        *,
        colab_url: str,
        tg: _LoopbackTelegram,
        repo_id: str,
        repo_dir: Path,
        max_polish_rounds: int = 3,
    ) -> Dict[str, Any]:
        rc = run_afk_cli(
            [
                "telegram",
                "setup",
                "--token",
                tg.token,
                "--chat-id",
                "999001",
                "--api-base-url",
                tg.base_url,
                "--non-interactive",
            ],
            output_fn=lambda _: None,
            env=self.env,
        )
        self.assertEqual(rc, 0)
        ensure_default_afk_configs(self.paths)
        upsert_settings_providers_config(
            {
                "default": "platodoom-colab",
                "platodoom_model": "active",
                "failover_policy": "queue",
                "colab_endpoint_url": colab_url,
                "allow_cold_boot": False,
            },
            settings_path=self.paths.settings_path,
            paths=self.paths,
        )
        repo_rec = {
            "id": repo_id,
            "local_path": str(repo_dir),
            "github_slug": None,
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
            "interface_type": "cli",
            "max_polish_rounds": max_polish_rounds,
            "specs_dir": "specs",
            "runtime": {"bootstrap": True},
        }
        append_enrolled_repo(repo_rec, repos_path=self.paths.repos_path, paths=self.paths)
        self.env["PLATODOOM_AFK_TELEGRAM_API_BASE_URL"] = tg.base_url
        return repo_rec

    # =====================================================================
    # T1: `ensure_dir_cached` & `write_atomic` Post-Deletion Recovery
    # =====================================================================

    def test_t1_ensure_dir_cached_and_write_atomic_post_deletion_recovery(self) -> None:
        target_dir = self.tmp_dir / "cached-dir" / "nested" / "bin"
        created = ensure_dir_cached(target_dir)
        self.assertEqual(created, target_dir)
        self.assertTrue(target_dir.is_dir())

        # Externally delete the cached directory WITHOUT calling clear_dir_cache()
        shutil.rmtree(target_dir.parent.parent)
        self.assertFalse(target_dir.exists())

        # Same-process call MUST detect missing directory on physical disk and recreate it
        recreated = ensure_dir_cached(target_dir)
        self.assertEqual(recreated, target_dir)
        self.assertTrue(target_dir.is_dir())

        # Delete again and write atomically with mode=0o755 — zero ENOENT!
        shutil.rmtree(target_dir)
        self.assertFalse(target_dir.exists())
        shim_file = target_dir / "blackboard"
        write_atomic(shim_file, "#!/bin/sh\necho ok\n", mode=0o755)
        self.assertTrue(shim_file.is_file())
        self.assertEqual(stat.S_IMODE(shim_file.stat().st_mode), 0o755)
        self.assertIn("echo ok", shim_file.read_text(encoding="utf-8"))

        # File-at-directory collision MUST fail fast (even if previously cached as a dir)
        shutil.rmtree(target_dir)
        target_dir.write_text("regular-file-blocker", encoding="utf-8")
        with self.assertRaises((FileExistsError, NotADirectoryError)):
            ensure_dir_cached(target_dir)

        fresh_blocker = self.tmp_dir / "fresh-blocker"
        fresh_blocker.write_text("not-a-dir", encoding="utf-8")
        with self.assertRaises((FileExistsError, NotADirectoryError)):
            ensure_dir_cached(fresh_blocker)

    # =====================================================================
    # T2: Linked Worktree `bootstrap_shims`, `<common_dir>/info/exclude` &
    #     Fail-Fast `HarnessBootstrapError` (0 leaked Blackboard threads)
    # =====================================================================

    def test_t2_linked_worktree_shims_common_exclude_and_fail_fast(self) -> None:
        repo_dir = self.tmp_dir / "repo-t2"
        _init_git_repo(repo_dir)
        repo = {"id": "repo-t2", "local_path": str(repo_dir)}
        wt_info = provision_turn_worktree(repo, "turn-t2", "refs/heads/main", paths=self.paths)
        wt = Path(wt_info["worktree_path"])
        try:
            shims = bootstrap_shims(wt)
            self.assertTrue(shims["blackboard_shim"].is_file())
            self.assertTrue(shims["context_manifest_shim"].is_file())

            # Both shims are strictly 0o755 & executable
            for key in ("blackboard_shim", "context_manifest_shim"):
                p = shims[key]
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), REQUIRED_SHIM_MODE)
                self.assertTrue(os.access(p, os.X_OK | os.R_OK))

            # `.sandcastle/` written to <common_dir>/info/exclude, NEVER tracked `.gitignore`
            git_dirs = resolve_git_dirs(wt)
            self.assertIsNotNone(git_dirs)
            wt_git_dir, common_dir = git_dirs
            self.assertNotEqual(wt_git_dir, common_dir)
            common_exclude = common_dir / "info" / "exclude"
            self.assertTrue(common_exclude.is_file())
            self.assertIn(".sandcastle/", common_exclude.read_text(encoding="utf-8").splitlines())
            self.assertFalse((wt / ".gitignore").exists())

            # Linked worktree `git status --porcelain` MUST be clean and `git clean -fd` preserves shims
            self.assertEqual(_git(wt, "status", "--porcelain"), "")
            (wt / "temp_untracked.txt").write_text("clean-me", encoding="utf-8")
            _git(wt, "clean", "-fd")
            self.assertFalse((wt / "temp_untracked.txt").exists())
            self.assertTrue(shims["blackboard_shim"].is_file())
            self.assertTrue(shims["context_manifest_shim"].is_file())

            # Execute materialized `context-manifest` shim directly
            cm_proc = subprocess.run(
                [str(shims["context_manifest_shim"])],
                cwd=str(wt),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("context-manifest ready", cm_proc.stdout)

            # (a) Non-executable 0o644 shim -> read-only verify_harness_shims_ready raises HarnessBootstrapError
            os.chmod(shims["blackboard_shim"], 0o644)
            with self.assertRaises(HarnessBootstrapError) as ctx_a:
                verify_harness_shims_ready(wt)
            self.assertEqual(ctx_a.exception.code, "HARNESS_BOOTSTRAP_ERROR")
            self.assertIn("HARNESS_BOOTSTRAP_ERROR", str(ctx_a.exception))

            # (b) Deleted `.sandcastle/bin` -> pure read-only verify raises HarnessBootstrapError without recreating
            shutil.rmtree(wt / ".sandcastle" / "bin")
            with self.assertRaises(HarnessBootstrapError) as ctx_b:
                verify_harness_shims_ready(wt)
            self.assertEqual(ctx_b.exception.code, "HARNESS_BOOTSTRAP_ERROR")
            self.assertFalse((wt / ".sandcastle" / "bin").exists())

            # (c) File-at-directory collision -> bootstrap_shims & _execute_stage_roles fail fast with 0 leaked threads
            (wt / ".sandcastle" / "bin").write_text("corrupt-blocker-file", encoding="utf-8")
            with self.assertRaises(HarnessBootstrapError) as ctx_c:
                bootstrap_shims(wt)
            self.assertEqual(ctx_c.exception.code, "HARNESS_BOOTSTRAP_ERROR")

            bb_threads_before = [t.name for t in threading.enumerate() if t.name.startswith("platodoom-blackboard-")]
            plan_branch = "agent/plan-t2-leak"
            plan_wt = ensure_worktree(plan_branch, wt, "HEAD")
            try:
                settings, _ = ensure_default_afk_configs(self.paths)
                with self.assertRaises(HarnessBootstrapError) as ctx_d:
                    _execute_stage_roles(
                        stage_num=3,
                        stage_name="implementation",
                        roles=["architecture-implementer"],
                        run_config={
                            "seed_path": "specs/001-cli.md",
                            "verification_profile": "cli",
                            "stage_models": {"architecture-implementer": "active"},
                            "stage_mcp_allowlist": {"architecture-implementer": []},
                            "disjoint_file_ownership_notes": {},
                        },
                        plan_wt=plan_wt,
                        plan_branch=plan_branch,
                        repo_dir=wt,
                        run_id="t2-leak",
                        run_dir=self.tmp_dir / "t2-run",
                        prompts_dir=self.paths.role_prompts_dir,
                        settings=settings,
                        repo=repo,
                        max_concurrent=1,
                        active_session=None,
                        cancel_event=None,
                        task_runner=lambda **kw: {"ok": True},
                        env=self.env,
                        logger=None,
                    )
                self.assertEqual(ctx_d.exception.code, "HARNESS_BOOTSTRAP_ERROR")
            finally:
                teardown_worktree(plan_branch, plan_wt, wt, delete_branch=True)

            bb_threads_after = [t.name for t in threading.enumerate() if t.name.startswith("platodoom-blackboard-")]
            self.assertEqual(bb_threads_before, bb_threads_after)
        finally:
            cleanup_turn_worktree(repo, wt, wt_info["turn_branch"])

    # =====================================================================
    # T3: Real Multi-Round Reset + External `.sandcastle/bin` Wipe -> Round 2
    # =====================================================================

    def test_t3_multi_round_reset_external_wipe_and_live_blackboard_cli(self) -> None:
        repo_dir = self.tmp_dir / "repo-t3"
        _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()

        turn_wt_holder: Dict[str, Optional[Path]] = {"wt": None}
        wipe_events: List[str] = []

        def _wipe_before_round2(call_n: int) -> None:
            # Simulate external `.sandcastle/bin` deletion (like `git clean -fdx` or external cleanup)
            # right BEFORE Round 2 resets worktree and dispatches agents — WITHOUT clearing _ENSURED_DIRS!
            wt = turn_wt_holder["wt"]
            if wt is not None and (wt / ".sandcastle" / "bin").exists():
                shutil.rmtree(wt / ".sandcastle" / "bin")
                (wt / "untracked_round1_junk.tmp").write_text("must-be-cleaned", encoding="utf-8")
                wipe_events.append(f"wiped-before-orch-{call_n}")

        colab = _ConfigurableLoopbackColab(
            judge_verdicts=[
                {"verdict": "BLOCK", "blocking_count": 1},  # Round 1 -> forces Round 2 reset + polish
                {"verdict": "PASS", "blocking_count": 0},   # Round 2 -> PASS!
            ],
            on_reorchestrate=_wipe_before_round2,
        )
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(
                colab_url=colab_url,
                tg=tg,
                repo_id="repo-t3",
                repo_dir=repo_dir,
                max_polish_rounds=2,
            )
            bb_outputs: List[str] = []
            round2_shim_ready_sec: List[float] = []
            round_calls = {"arch": 0}

            def _live_task_runner(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                extra_env = dict(kw["extra_env"])
                # Resolve the enclosing turn worktree (parent of `.sandcastle/worktrees/<agent>`)
                enclosing_wt = wt.parent.parent.parent
                turn_wt_holder["wt"] = enclosing_wt

                if role == "architecture-implementer":
                    round_calls["arch"] += 1
                    r_idx = round_calls["arch"]
                    # On Round 2, confirm junk file was cleaned and shims exist at 0o755
                    if r_idx == 2:
                        self.assertFalse((enclosing_wt / "untracked_round1_junk.tmp").exists())
                        t0 = time.monotonic()
                        verified = verify_harness_shims_ready(enclosing_wt)
                        round2_shim_ready_sec.append(time.monotonic() - t0)
                        self.assertEqual(stat.S_IMODE(verified["blackboard_shim"].stat().st_mode), 0o755)
                        self.assertEqual(stat.S_IMODE(verified["context_manifest_shim"].stat().st_mode), 0o755)
                        # Test pre-dispatch recovery gate: delete bin mid-turn right before next stage runs
                    # Invoke REAL materialized `blackboard` CLI shim against live BlackboardServer!
                    bb_proc = subprocess.run(
                        ["blackboard", "post-finding", f"round-{r_idx}-finding-ok"],
                        cwd=str(wt),
                        env=extra_env,
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                    bb_outputs.append(bb_proc.stdout)
                    (wt / "app.py").write_text(
                        f"print('HELLO_FS044_OK round={r_idx}')\n",
                        encoding="utf-8",
                    )
                    return {"log_path": str(kw["log_path"]), "conversation_id": f"conv-arch-r{r_idx}", "provider": "platodoom-colab"}

                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    rep.write_text("STATUS: PASS\nAll live checks passed.\n", encoding="utf-8")
                    # Also test `blackboard read` shim in Stage 4
                    bb_proc = subprocess.run(
                        ["blackboard", "read", "--since", "0"],
                        cwd=str(wt),
                        env=extra_env,
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                    bb_outputs.append(bb_proc.stdout)
                    return {"log_path": str(kw["log_path"]), "conversation_id": "conv-val", "provider": "platodoom-colab"}

                return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}

            t_start = time.monotonic()
            res = run_single_spec_turn(
                "repo-t3",
                "specs/001-cli.md",
                max_polish_rounds=2,
                task_runner=_live_task_runner,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertEqual(res["status"], "shipped", f"Unexpected turn result: {res}")
            self.assertEqual(res["polish_result"]["total_rounds_run"], 2)
            self.assertTrue(wipe_events, "Expected Round 1 -> Round 2 external .sandcastle/bin wipe to fire")
            self.assertTrue(round2_shim_ready_sec and round2_shim_ready_sec[0] <= 2.0)
            self.assertTrue(any("PUBLISHED_FINDING" in out for out in bb_outputs))
            self.assertTrue(any("round-2-finding-ok" in out for out in bb_outputs))

            # Verify stacked `afk` branch has zero `.sandcastle/` artifacts
            stacked_sha = res["stacked_result"]["stacked_sha"]
            changed = _git(repo_dir, "diff", "--name-only", f"main..{stacked_sha}").splitlines()
            self.assertIn("app.py", changed)
            self.assertFalse(any(".sandcastle" in p for p in changed), f"Leaked .sandcastle in {changed}")
            self.assertIn("round=2", _git(repo_dir, "show", f"{stacked_sha}:app.py"))

            # Direct micro-benchmark of reset + clean + bootstrap_shims + verify budget (<= 2.0s)
            repo = {"id": "repo-t3", "local_path": str(repo_dir)}
            bench_wt_info = provision_turn_worktree(repo, "turn-t3-bench", "refs/heads/main", paths=self.paths)
            bench_wt = Path(bench_wt_info["worktree_path"])
            try:
                bootstrap_shims(bench_wt)
                shutil.rmtree(bench_wt / ".sandcastle" / "bin")
                t_bench = time.monotonic()
                _git(bench_wt, "reset", "--hard", bench_wt_info["base_sha"])
                _git(bench_wt, "clean", "-fd")
                bootstrap_shims(bench_wt)
                verify_harness_shims_ready(bench_wt)
                elapsed_bench = time.monotonic() - t_bench
                self.assertLessEqual(elapsed_bench, 2.0, f"Reset+shim budget exceeded: {elapsed_bench:.3f}s")
            finally:
                cleanup_turn_worktree(repo, bench_wt, bench_wt_info["turn_branch"])
            self.assertGreater(time.monotonic() - t_start, 0.0)
        finally:
            colab.stop()
            tg.stop()

    # =====================================================================
    # T4: Pre-Teardown Work Preservation Across All 5 Late-Stage Boundaries
    # =====================================================================

    def test_t4a_stage4_crash_preserves_stage3_plan_commit(self) -> None:
        repo_dir = self.tmp_dir / "repo-t4a"
        main_sha = _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        colab = _ConfigurableLoopbackColab()
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4a", repo_dir=repo_dir, max_polish_rounds=1)

            def _crash_in_stage4(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                if role == "architecture-implementer":
                    (wt / "app.py").write_text("print('HELLO_FS044_OK from_stage3_only')\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                if role == "e2e-validator":
                    raise RuntimeError("Simulated Stage 4 crash after Stage 3 merged into plan_wt")
                return {"log_path": str(kw["log_path"])}

            with self.assertRaisesRegex(RuntimeError, "Simulated Stage 4 crash"):
                run_single_spec_turn(
                    "repo-t4a",
                    "specs/001-cli.md",
                    max_polish_rounds=1,
                    task_runner=_crash_in_stage4,
                    paths=self.paths,
                    rsi_paths=self.rsi_paths,
                    env=self.env,
                )

            saved = _list_saved_branches(repo_dir)
            self.assertEqual(len(saved), 1, f"Expected 1 saved branch, got {saved}")
            branch = saved[0]
            turn_id = branch.split("/", 1)[1]
            self.assertIn("from_stage3_only", _git(repo_dir, "show", f"{branch}:app.py"))
            self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
            self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)
            self.assertEqual(_list_checkpoint_refs(repo_dir, turn_id), [])
            self.assertFalse((self.paths.worktrees_dir / "repo-t4a" / turn_id).exists())

            state = load_afk_state(self.paths.afk_state_path)
            saved_entries = state["preserved_work_by_repo"].get("repo-t4a") or []
            self.assertEqual(len(saved_entries), 1)
            self.assertEqual(saved_entries[0]["preserved_branch"], branch)
            expected_sha = git_resolve_ref_sha(repo_dir, f"refs/heads/{branch}")
            self.assertEqual(saved_entries[0]["preserved_commit_sha"], expected_sha)
            # `task_attempts` also carries exact branch & SHA
            attempt = next(iter(state["task_attempts"].values()))
            self.assertEqual(attempt["preserved_branch"], branch)
            self.assertEqual(attempt["preserved_commit_sha"], expected_sha)
            # Telegram notification carries exact branch & SHA
            self.assertTrue(
                any(branch in m["text"] and str(expected_sha) in m["text"] for m in tg.sent_messages),
                f"Telegram messages lacked preserved branch/sha: {tg.sent_messages}",
            )
        finally:
            colab.stop()
            tg.stop()

    def test_t4b_stage_c_colab_drop_preserves_stage_a_verified_commit(self) -> None:
        repo_dir = self.tmp_dir / "repo-t4b"
        main_sha = _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        colab = _ConfigurableLoopbackColab(offline_on_stage="judge")
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4b", repo_dir=repo_dir, max_polish_rounds=2)

            def _build_and_validate(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                if role == "architecture-implementer":
                    (wt / "app.py").write_text("print('HELLO_FS044_OK stage_a_verified')\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    rep.write_text("STATUS: PASS\nStage 4 verified.\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                return {"log_path": str(kw["log_path"])}

            res = run_single_spec_turn(
                "repo-t4b",
                "specs/001-cli.md",
                max_polish_rounds=2,
                task_runner=_build_and_validate,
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
            self.assertEqual(_list_saved_branches(repo_dir), [branch])
            self.assertEqual(git_resolve_ref_sha(repo_dir, f"refs/heads/{branch}"), sha)
            self.assertIn("stage_a_verified", _git(repo_dir, "show", f"{branch}:app.py"))
            self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
            self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)
            self.assertEqual(_list_checkpoint_refs(repo_dir, res["turn_id"]), [])

            # Snapshot & state report exact preserved branch and SHA
            snap = collect_afk_status_snapshot(paths=self.paths, rsi_paths=self.rsi_paths, env=self.env)
            snap_entries = snap["preserved_work_by_repo"].get("repo-t4b") or []
            self.assertEqual(len(snap_entries), 1)
            self.assertEqual(snap_entries[0]["preserved_branch"], branch)
            self.assertEqual(snap_entries[0]["preserved_commit_sha"], sha)
            self.assertEqual(snap_entries[0]["error_code"], "COLAB_UNAVAILABLE")

            # Single Telegram queued alert reports exact branch & SHA
            queued_msgs = [m["text"] for m in tg.sent_messages if "Queued" in m["text"]]
            self.assertEqual(len(queued_msgs), 1)
            self.assertIn(branch, queued_msgs[0])
            self.assertIn(sha, queued_msgs[0])
        finally:
            colab.stop()
            tg.stop()

    def test_t4c_round2_harness_bootstrap_error_preserves_round1_work(self) -> None:
        repo_dir = self.tmp_dir / "repo-t4c"
        main_sha = _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        turn_wt_holder: Dict[str, Optional[Path]] = {"wt": None}

        def _sabotage_round2_bin(_call_n: int) -> None:
            wt = turn_wt_holder["wt"]
            if wt is not None:
                bin_dir = wt / ".sandcastle" / "bin"
                if bin_dir.exists():
                    shutil.rmtree(bin_dir)
                ensure_dir_cached(bin_dir.parent)
                # Regular file collision guarantees deterministic unrecoverable HARNESS_BOOTSTRAP_ERROR
                bin_dir.write_text("file-blocking-shim-dir", encoding="utf-8")

        colab = _ConfigurableLoopbackColab(
            judge_verdicts=[{"verdict": "BLOCK", "blocking_count": 1}],
            on_reorchestrate=_sabotage_round2_bin,
        )
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4c", repo_dir=repo_dir, max_polish_rounds=2)

            def _round1_runner(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                turn_wt_holder["wt"] = wt.parent.parent.parent
                if role == "architecture-implementer":
                    (wt / "app.py").write_text("print('HELLO_FS044_OK round1_before_r2_bootstrap_fail')\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    rep.write_text("STATUS: PASS\nRound 1 validated.\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                return {"log_path": str(kw["log_path"])}

            with self.assertRaises(HarnessBootstrapError) as ctx:
                run_single_spec_turn(
                    "repo-t4c",
                    "specs/001-cli.md",
                    max_polish_rounds=2,
                    task_runner=_round1_runner,
                    paths=self.paths,
                    rsi_paths=self.rsi_paths,
                    env=self.env,
                )
            self.assertEqual(ctx.exception.code, "HARNESS_BOOTSTRAP_ERROR")

            saved = _list_saved_branches(repo_dir)
            self.assertEqual(len(saved), 1)
            branch = saved[0]
            self.assertIn("round1_before_r2_bootstrap_fail", _git(repo_dir, "show", f"{branch}:app.py"))
            self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
            self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)

            state = load_afk_state(self.paths.afk_state_path)
            saved_entries = state["preserved_work_by_repo"]["repo-t4c"]
            self.assertEqual(saved_entries[0]["error_code"], "HARNESS_BOOTSTRAP_ERROR")
            self.assertTrue(
                any(branch in m["text"] and saved_entries[0]["preserved_commit_sha"] in m["text"] for m in tg.sent_messages)
            )
        finally:
            colab.stop()
            tg.stop()

    def test_t4d_exhausted_polish_rounds_preserves_best_of_n_round1_over_regressed_round2(self) -> None:
        repo_dir = self.tmp_dir / "repo-t4d"
        main_sha = _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        colab = _ConfigurableLoopbackColab(
            judge_verdicts=[
                {"verdict": "BLOCK", "blocking_count": 1},  # Round 1: 1 defect (Best-of-N winner!)
                {"verdict": "BLOCK", "blocking_count": 3},  # Round 2: 3 defects (regression -> rejected!)
            ]
        )
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4d", repo_dir=repo_dir, max_polish_rounds=2)
            calls = {"arch": 0}

            def _two_round_runner(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                if role == "architecture-implementer":
                    calls["arch"] += 1
                    tag = "v1_best_of_n" if calls["arch"] == 1 else "v2_regressed"
                    (wt / "app.py").write_text(f"print('HELLO_FS044_OK {tag}')\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    rep.write_text("STATUS: PASS\nCLI ran.\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                return {"log_path": str(kw["log_path"])}

            res = run_single_spec_turn(
                "repo-t4d",
                "specs/001-cli.md",
                max_polish_rounds=2,
                task_runner=_two_round_runner,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertEqual(res["status"], "blocked")
            self.assertIsNone(res["stacked_result"])
            self.assertEqual(res["error_code"], "POLISH_ROUNDS_EXHAUSTED")
            branch = res["preserved_branch"]
            sha = res["preserved_commit_sha"]
            self.assertEqual(branch, f"afk-saved/{res['turn_id']}")
            self.assertEqual(_list_saved_branches(repo_dir), [branch])
            # MUST preserve Best-of-N Round 1 (`v1_best_of_n`), NOT regressed Round 2 (`v2_regressed`)!
            preserved_code = _git(repo_dir, "show", f"{branch}:app.py")
            self.assertIn("v1_best_of_n", preserved_code)
            self.assertNotIn("v2_regressed", preserved_code)
            self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
            self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)
            self.assertEqual(_list_checkpoint_refs(repo_dir, res["turn_id"]), [])

            state = load_afk_state(self.paths.afk_state_path)
            self.assertEqual(state["preserved_work_by_repo"]["repo-t4d"][0]["preserved_commit_sha"], sha)
            attempt = next(iter(state["task_attempts"].values()))
            self.assertEqual(attempt["preserved_branch"], branch)
            self.assertEqual(attempt["preserved_commit_sha"], sha)
            self.assertTrue(any(branch in m["text"] and sha in m["text"] for m in tg.sent_messages))
        finally:
            colab.stop()
            tg.stop()

    def test_t4e_pre_stage3_failure_creates_zero_saved_branches_even_after_quality_anchor(self) -> None:
        # Omit QUALITY.md so `ensure_repo_quality_contract` commits starter QUALITY.md before orchestrator fails!
        repo_dir = self.tmp_dir / "repo-t4e"
        _init_git_repo(repo_dir, with_quality_md=False)
        tg = _LoopbackTelegram()
        tg.start()
        colab = _ConfigurableLoopbackColab(offline_on_stage="orchestrator")
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4e", repo_dir=repo_dir, max_polish_rounds=1)
            res = run_single_spec_turn(
                "repo-t4e",
                "specs/001-cli.md",
                max_polish_rounds=1,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )
            self.assertEqual(res["status"], "queued")
            self.assertIsNone(res["preserved_branch"])
            self.assertIsNone(res["preserved_commit_sha"])
            self.assertEqual(_list_saved_branches(repo_dir), [])
            state = load_afk_state(self.paths.afk_state_path)
            self.assertEqual(state["preserved_work_by_repo"].get("repo-t4e", []), [])
        finally:
            colab.stop()
            tg.stop()

    def test_t4f_round1_stage_a_fail_then_round2_reset_and_crash_preserves_round1_impl(self) -> None:
        # Round 1 builds app.py (committed) but Stage 4 returns FAIL so Stage A fails (`best_checkpoint` is None).
        # Round 2 resets eff_wt to `anchor_sha` and then crashes in Stage 3; Round 1's `round-1-impl` ref
        # MUST still preserve Round 1's committed implementation work!
        repo_dir = self.tmp_dir / "repo-t4f"
        main_sha = _init_git_repo(repo_dir)
        tg = _LoopbackTelegram()
        tg.start()
        colab = _ConfigurableLoopbackColab()
        colab_url = colab.start()
        try:
            self._setup_colab_and_telegram(colab_url=colab_url, tg=tg, repo_id="repo-t4f", repo_dir=repo_dir, max_polish_rounds=2)
            calls = {"arch": 0}

            def _r1_fail_stage_a_r2_crash(**kw: Any) -> Dict[str, Any]:
                role = kw["role"]
                wt = Path(kw["worktree_path"])
                if role == "architecture-implementer":
                    calls["arch"] += 1
                    if calls["arch"] == 1:
                        (wt / "app.py").write_text("print('HELLO_FS044_OK round1_impl_survived_reset')\n", encoding="utf-8")
                        return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                    raise RuntimeError("Simulated Round 2 crash after git reset --hard anchor_sha")
                if role == "e2e-validator":
                    m = re.search(r"wayfinder/([^\s/`'\"]+)/", kw["prompt"])
                    run_seg = m.group(1) if m else "r1"
                    rep = wt / "wayfinder" / run_seg / "validation-report.md"
                    ensure_dir_cached(rep.parent)
                    # Force Stage A failure in Round 1 (so best_checkpoint stays None and Round 2 resets to anchor_sha)
                    rep.write_text("STATUS: FAIL\nSimulated Round 1 validation failure.\n", encoding="utf-8")
                    return {"log_path": str(kw["log_path"]), "provider": "platodoom-colab"}
                return {"log_path": str(kw["log_path"])}

            with self.assertRaisesRegex(RuntimeError, "Simulated Round 2 crash"):
                run_single_spec_turn(
                    "repo-t4f",
                    "specs/001-cli.md",
                    max_polish_rounds=2,
                    task_runner=_r1_fail_stage_a_r2_crash,
                    paths=self.paths,
                    rsi_paths=self.rsi_paths,
                    env=self.env,
                )

            saved = _list_saved_branches(repo_dir)
            self.assertEqual(len(saved), 1)
            branch = saved[0]
            self.assertIn("round1_impl_survived_reset", _git(repo_dir, "show", f"{branch}:app.py"))
            self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
            self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)
        finally:
            colab.stop()
            tg.stop()

    # =====================================================================
    # T5: Deterministic `<= 5` Retention Cap + `LocalWatchers` Ignore
    # =====================================================================

    def test_t5_deterministic_five_branch_cap_and_local_watchers_ignore(self) -> None:
        repo_dir = self.tmp_dir / "repo-t5"
        main_sha = _init_git_repo(repo_dir)
        repo = {
            "id": "repo-t5",
            "local_path": str(repo_dir),
            "mode": "active",
            "default_branch": "main",
            "afk_branch": "afk",
        }
        _git(repo_dir, "update-ref", "refs/heads/afk", main_sha)

        # Create 7 distinct commits on a detached helper worktree so `main` stays untouched
        wt_info = provision_turn_worktree(repo, "seed-commits", "refs/heads/main", paths=self.paths)
        seed_wt = Path(wt_info["worktree_path"])
        shas: List[str] = []
        try:
            for idx in range(1, 8):
                (seed_wt / f"work_{idx}.txt").write_text(f"payload-{idx}\n", encoding="utf-8")
                _git(seed_wt, "add", f"work_{idx}.txt")
                _git(seed_wt, "commit", "-m", f"work commit {idx}")
                shas.append(_git(seed_wt, "rev-parse", "HEAD"))
        finally:
            cleanup_turn_worktree(repo, seed_wt, wt_info["turn_branch"])

        git_events: List[Dict[str, Any]] = []
        watcher = LocalWatchers(
            repos=[repo],
            debounce_sec=0.05,
            poll_interval_sec=0.05,
            on_git_ref_change=git_events.append,
        )
        watcher.start()
        try:
            t0 = time.monotonic()
            for idx, sha in enumerate(shas, start=1):
                tid = f"turn-{idx:02d}"
                pres = preserve_turn_work_branch(repo=repo, turn_id=tid, commit_sha=sha)
                record_preserved_work_branch(
                    "repo-t5",
                    turn_id=tid,
                    branch=pres["preserved_branch"],
                    commit_sha=pres["preserved_commit_sha"],
                    reason=f"simulated failure #{idx}",
                    error_code="COLAB_UNAVAILABLE",
                    pruned_branches=pres["pruned_branches"],
                    state_path=self.paths.afk_state_path,
                )
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 5.0)

            # Give watcher several poll cycles to verify 0 spurious ref events
            time.sleep(0.25)
            watcher._poll_once()
            time.sleep(0.1)
        finally:
            watcher.close()

        # Strictly 5 newest branches retained (`turn-03` .. `turn-07`), oldest 2 pruned
        live_branches = sorted(_list_saved_branches(repo_dir))
        expected_kept = [f"afk-saved/turn-{i:02d}" for i in range(3, 8)]
        self.assertEqual(len(live_branches), MAX_PRESERVED_BRANCHES_PER_REPO)
        self.assertEqual(live_branches, expected_kept)

        # Verify `afk-state.json` matches live git refs 1:1
        state = load_afk_state(self.paths.afk_state_path)
        state_entries = state["preserved_work_by_repo"]["repo-t5"]
        self.assertEqual(len(state_entries), MAX_PRESERVED_BRANCHES_PER_REPO)
        self.assertEqual(sorted(e["preserved_branch"] for e in state_entries), expected_kept)

        # Verify `main` and `afk` untouched and 0 watcher events emitted
        self.assertEqual(_git(repo_dir, "rev-parse", "main"), main_sha)
        self.assertEqual(_git(repo_dir, "rev-parse", "afk"), main_sha)
        self.assertEqual(git_events, [], f"Expected 0 LocalWatchers events for afk-saved/*, got {git_events}")


if __name__ == "__main__":
    unittest.main()
