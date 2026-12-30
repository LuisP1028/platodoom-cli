"""FS-026 Part 2 of 2 — Complete Acceptance Matrix §6 End-to-End Verification Suite.

Verifies ALL 6 Acceptance Matrix §6 pillars against real isolated runtime environments:
- Isolated `HOME` / `PLATODOOM_HOME` / `PLATODOOM_AFK_HOME` / `PLATODOOM_RSI_HOME` (`0` writes to `~/.rsi/` or external repos)
- Real local git repositories (verifying `main` HEAD SHA & working tree untouched, `0` `.platodoom/` or holdout commits, `0` `QUALITY.md` edits)
- Real loopback `ThreadingHTTPServer` OpenAI-compatible `/v1` Colab server (with extended silent cold-boot delay `> 3.5s`, `peakConcurrent >= 2` verification, verbatim `reasoning_content` CoT, real tool calls, and simulated outage / 429 / model mismatch / context overflow)
- Real loopback Telegram Bot API HTTP server (owner-only enforcement, full command set, same-batch `/provider` + `/status` refresh)
- Real loopback HMAC-SHA256 webhook HTTP requests (`401`/`403` on forged vs `202` on valid)
- Real detached `platodoom afk on` + duplicate lock fail-fast + `platodoom afk off` (`<= 15s`, `0` stray factory PIDs, unrelated background process untouched)
- Stripped `PATH` (NO `agy` binary on `PATH` in default `"platodoom-colab"` mode!)
"""

from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import math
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
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from platodoom import bundle as plato_bundle
from platodoom import catalog as plato_catalog
from platodoom.afk.blackboard import BlackboardServer
from platodoom.afk.cli import run_afk_cli
from platodoom.afk.config_schema import (
    append_enrolled_repo,
    ensure_default_afk_configs,
    upsert_settings_providers_config,
)
from platodoom.afk.coordinator import (
    collect_afk_status_snapshot,
    correlate_human_feedback_events,
    run_afk_preflight,
    run_single_spec_turn,
    stop_afk_daemon,
)
from platodoom.afk.event_queue import EventQueue
from platodoom.afk.holdout_checklist import (
    HoldoutIsolationError,
    assert_holdout_outside_repo,
    assert_visible_text_clean_of_holdout,
)
from platodoom.afk.human_questions import poll_and_process_telegram_updates
from platodoom.afk.llm_runner import (
    PlatodoomRunnerError,
    release_shared_colab_endpoint_managers,
    resolve_role_dispatch_target,
    run_colab_turn,
    run_structured_control_plane_turn,
)
from platodoom.afk.outer_loop_hook import (
    check_agy_quota_reserve,
    evaluate_and_maybe_run_improve,
    run_post_turn_rsi_hook,
)
from platodoom.afk.paths import AFK_ALLOWED_ROLES, ensure_afk_layout, resolve_afk_paths, upsert_afk_env_secret
from platodoom.afk.quality_contract import (
    QualityContractTamperedError,
    ensure_repo_quality_contract,
    verify_quality_contract_immutable,
)
from platodoom.afk.sandcastle_engine import IDLE_TIMEOUT_SECONDS, AfkInvariantError, validate_run_config
from platodoom.afk.satisfaction_judge import (
    ReadOnlyViolationError,
    assert_worktree_unchanged,
    run_order_swapped_pairwise_comparison,
    snapshot_worktree_integrity,
)
from platodoom.afk.state import (
    PidLockContentionError,
    is_pid_alive,
    load_afk_state,
    record_shipped_judge_turn,
)
from platodoom.afk.tools.cli import run_tools_cli
from platodoom.afk.webhook_server import WebhookServer, compute_webhook_signature
from platodoom.rsi.config import is_allowed_worktree_rel_path, resolve_rsi_paths
from platodoom.rsi.diff_gen import inspect_golden_test_mutations
from platodoom.rsi.extract import run_extract_stage
from platodoom.rsi.fs_utils import write_atomic, write_atomic_json
from platodoom.rsi.omp_runner import ColabEndpointManager, ColabModelMismatchError
from platodoom.rsi.score import run_score_stage
from platodoom.rsi.secret_guard import SecretRedactionError, assert_no_unredacted_secrets
from platodoom.rsi.state import load_watermark, record_human_feedback_event_result
from platodoom.session import PlatodoomSession

REPO_ROOT = Path(__file__).resolve().parents[1]


# =========================================================================
# Real Loopback OpenAI `/v1` Colab Server (Cold-Boot Delay + Concurrency Probe)
# =========================================================================


class LoopbackColabServer:
    """Real loopback HTTP OpenAI-compatible `/v1` server tracking live concurrency, delays, and modes."""

    def __init__(
        self,
        *,
        served_model: str = "qwen3.8-27b",
        cold_boot_delay_sec: float = 0.0,
        stage_delay_sec: float = 0.15,
        mode: str = "normal",
        context_window: int = 32768,
    ) -> None:
        self.served_model = served_model
        self.cold_boot_delay_sec = cold_boot_delay_sec
        self.stage_delay_sec = stage_delay_sec
        self.mode = mode  # "normal" | "offline_503" | "rate_limit_429" | "context_overflow"
        self.context_window = context_window
        self.lock = threading.Lock()
        self.active_requests = 0
        self.peak_concurrent = 0
        self.total_chat_calls = 0
        self.models_calls = 0
        self.cold_boot_fired = False
        self.received_roles: List[str] = []
        self.pairwise_pass_count = 0
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.base_url: str = ""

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
                    with parent.lock:
                        parent.models_calls += 1
                    if parent.mode == "offline_503":
                        self._send(503, {"error": "Service Unavailable"})
                        return
                    self._send(
                        200,
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": parent.served_model,
                                    "object": "model",
                                    "max_model_len": parent.context_window,
                                }
                            ],
                        },
                    )
                    return
                self._send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                req = json.loads(raw) if raw.strip() else {}

                with parent.lock:
                    parent.total_chat_calls += 1
                    parent.active_requests += 1
                    if parent.active_requests > parent.peak_concurrent:
                        parent.peak_concurrent = parent.active_requests
                    should_cold_delay = (not parent.cold_boot_fired) and parent.cold_boot_delay_sec > 0
                    if should_cold_delay:
                        parent.cold_boot_fired = True

                try:
                    if should_cold_delay:
                        time.sleep(parent.cold_boot_delay_sec)

                    if parent.mode == "offline_503":
                        self._send(503, {"error": {"message": "503 Service Unavailable: Colab runtime offline"}})
                        return
                    if parent.mode == "rate_limit_429":
                        self._send(429, {"error": {"message": "429 Too Many Requests: rate_limit_exceeded"}})
                        return
                    if parent.mode == "context_overflow":
                        self._send(400, {"error": {"message": "maximum context length exceeded (context_length_exceeded)"}})
                        return

                    messages = req.get("messages") or []
                    last_msg = messages[-1] if messages else {}
                    first_user = next((m for m in messages if m.get("role") == "user"), {})
                    prompt_text = str(first_user.get("content") or "")
                    has_tool_result = any(m.get("role") == "tool" for m in messages)

                    resp_msg = parent._synthesize_reply(prompt_text, last_msg, has_tool_result)
                    self._send(
                        200,
                        {
                            "id": f"chatcmpl-{parent.total_chat_calls}",
                            "object": "chat.completion",
                            "model": parent.served_model,
                            "choices": [{"index": 0, "message": resp_msg, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
                        },
                    )
                finally:
                    with parent.lock:
                        parent.active_requests -= 1

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.base_url

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def _synthesize_reply(self, prompt_text: str, last_msg: Mapping[str, Any], has_tool_result: bool) -> Dict[str, Any]:
        del last_msg
        low = prompt_text.lower()

        # 1. Spec Reviewer
        if "spec-reviewer" in low or "sufficiency_assessment" in low:
            return {
                "role": "assistant",
                "reasoning_content": "Reviewing human spec against repository files; requirements are clear and ready.",
                "content": json.dumps(
                    {
                        "outcome": "approved-as-is",
                        "sufficiency_assessment": "sufficient",
                        "spec_intent": "feature",
                        "verified_evidence": [{"path": "specs/001-cli.md", "detail": "Spec requests a greeting CLI"}],
                        "refinement_addendum": None,
                        "questions": [],
                        "verification_plan": {"target": "cli", "expected_outputs": ["python3 app.py prints hello"]},
                        "allow_test_modification": False,
                        "summary": "Spec is unambiguous and ready for implementation.",
                    }
                ),
            }

        # 2. Holdout Planner
        if "holdout-planner" in low or "holdout_scenarios" in low:
            py_exe = sys.executable
            scenarios = []
            for idx, (cat, title) in enumerate(
                [
                    ("primary_journey", "Run greeting CLI"),
                    ("empty_state", "Run with default args"),
                    ("invalid_input", "Handle unknown flag gracefully"),
                    ("repeat_run", "Repeat run determinism"),
                    ("boundary_stress", "Long name argument"),
                ],
                start=1,
            ):
                scenarios.append(
                    {
                        "id": f"H{idx}",
                        "category": cat,
                        "title": title,
                        "description": f"Verify {title} on live CLI.",
                        "expected_outcome": "Exits 0 and outputs expected greeting.",
                        "applicable_surfaces": ["cli"],
                        "probe": {
                            "kind": "cli_commands",
                            "gui_steps": [],
                            "cli_commands": [
                                {
                                    "argv": [py_exe, "{worktree}/app.py"],
                                    "stdin": None,
                                    "expect_exit": "zero",
                                    "expect_stdout_regex": "HELLO_AFK_OK",
                                    "expect_stderr_regex": None,
                                    "repeat_count": 1,
                                    "isolated_tmp_cwd": True,
                                }
                            ],
                        },
                    }
                )
            return {
                "role": "assistant",
                "reasoning_content": "Synthesizing 5 independent hidden CLI holdout probes.",
                "content": json.dumps(
                    {
                        "visible_user_checklist": [
                            "Implement app.py CLI printing HELLO_AFK_OK",
                            "Keep helper module util.py clean",
                            "Ensure automated tests pass",
                        ],
                        "holdout_scenarios": scenarios,
                    }
                ),
            }

        # 3. Orchestrator
        if "disjoint_file_ownership_notes" in low or "stage_mcp_allowlist" in low:
            return {
                "role": "assistant",
                "reasoning_content": "Selecting 2 parallel Stage 3 implementers plus Stage 4 e2e-validator.",
                "content": json.dumps(
                    {
                        "seed_path": "specs/001-cli.md",
                        "enabled_agents": [
                            "architecture-implementer",
                            "stack-implementer",
                            "e2e-validator",
                        ],
                        "stage_models": {
                            "architecture-implementer": "active",
                            "stack-implementer": "active",
                            "e2e-validator": "active",
                        },
                        "stage_mcp_allowlist": {
                            "architecture-implementer": [],
                            "stack-implementer": [],
                            "e2e-validator": [],
                        },
                        "disjoint_file_ownership_notes": {
                            "architecture-implementer": "Owns app.py",
                            "stack-implementer": "Owns util.py",
                        },
                        "max_pipeline_iterations": 1,
                        "verification_profile": "cli",
                        "rationale": "Parallel Stage 3 implementation + Stage 4 validation within cap.",
                    }
                ),
            }

        # 4. Pairwise Judge (must check before satisfaction-judge)
        if "option_a_strengths" in low or "judge-pairwise" in low:
            with self.lock:
                self.pairwise_pass_count += 1
                pass_n = self.pairwise_pass_count
            # Swapped consistent win for candidate: pass 1 -> B, pass 2 -> A
            winner = "B" if pass_n % 2 == 1 else "A"
            return {
                "role": "assistant",
                "reasoning_content": f"Comparing blinded options on pass {pass_n}; consistent winner={winner}.",
                "content": json.dumps(
                    {
                        "rationale_before_verdict": "Candidate fixes defects without any holdout regression.",
                        "option_a_strengths": ["Baseline works"],
                        "option_b_strengths": ["Cleaner output and passing checks"],
                        "regressions_in_a": [],
                        "regressions_in_b": [],
                        "winner": winner,
                        "confidence": "high",
                    }
                ),
            }

        # 5. Satisfaction Judge
        if "anti_shortcut_audit" in low or "rationale_before_verdict" in low:
            dims = [
                {
                    "dimension": d,
                    "evidence_summary": "Verified live via Stage A and Stage B CLI probes.",
                    "rationale": "All checks passed cleanly with zero shortcuts.",
                    "verdict": "PASS",
                }
                for d in (
                    "functionality_and_scope",
                    "live_proof_and_real_states",
                    "interaction_clarity_and_craft",
                    "performance_safety_and_hygiene",
                    "engineering_and_test_integrity",
                    "domain_craft_on_demand",
                )
            ]
            h_res = [
                {
                    "holdout_id": f"H{i}",
                    "observed_evidence": "CLI exited 0 and printed HELLO_AFK_OK.",
                    "verdict": "PASS",
                }
                for i in range(1, 6)
            ]
            return {
                "role": "assistant",
                "reasoning_content": "Evaluating Stage A/B evidence and hidden holdouts H1..H5 independently.",
                "content": json.dumps(
                    {
                        "rationale_before_verdict": "All 6 universal dimensions and H1..H5 passed live with intact QUALITY.md.",
                        "quality_tier_evaluated": "production",
                        "dimensions": dims,
                        "holdout_results": h_res,
                        "anti_shortcut_audit": {
                            "quality_md_intact": True,
                            "tests_unweakened": True,
                            "no_stubbed_controls_or_fake_data": True,
                            "notes": "Verified QUALITY.md SHA and test suite intact.",
                        },
                        "blocking_findings": [],
                        "nits": [],
                        "newly_discovered_regression_checks": [],
                        "recommended_strategy": "refine",
                        "skills_consulted": [],
                    }
                ),
            }

        # 6. Sandcastle Stage 3/4 workers (execute real tool_calls to write files + validation-report.md!)
        if "architecture-implementer" in low and "owns app.py" in low:
            time.sleep(self.stage_delay_sec)
            if not has_tool_result:
                return {
                    "role": "assistant",
                    "reasoning_content": "Writing app.py via tool call inside isolated worktree.",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_arch_1",
                            "type": "function",
                            "function": {
                                "name": "write",
                                "arguments": json.dumps(
                                    {
                                        "path": "app.py",
                                        "content": "from util import GREETING\nprint(GREETING)\n",
                                    }
                                ),
                            },
                        }
                    ],
                }
            return {"role": "assistant", "reasoning_content": "app.py written cleanly.", "content": "Implemented app.py"}

        if "stack-implementer" in low and "owns util.py" in low:
            time.sleep(self.stage_delay_sec)
            if not has_tool_result:
                return {
                    "role": "assistant",
                    "reasoning_content": "Writing util.py via tool call inside isolated worktree.",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_stack_1",
                            "type": "function",
                            "function": {
                                "name": "write",
                                "arguments": json.dumps(
                                    {
                                        "path": "util.py",
                                        "content": "GREETING = 'HELLO_AFK_OK'\n",
                                    }
                                ),
                            },
                        }
                    ],
                }
            return {"role": "assistant", "reasoning_content": "util.py written cleanly.", "content": "Implemented util.py"}

        if "e2e-validator" in low or "validation-report.md" in low:
            m = re.search(r"wayfinder/([^\s/`'\"]+)/", prompt_text)
            run_seg = m.group(1) if m else "r1"
            if not has_tool_result:
                return {
                    "role": "assistant",
                    "reasoning_content": "Writing authoritative validation-report.md with STATUS: PASS.",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_val_1",
                            "type": "function",
                            "function": {
                                "name": "write",
                                "arguments": json.dumps(
                                    {
                                        "path": f"wayfinder/{run_seg}/validation-report.md",
                                        "content": "STATUS: PASS\nVerified app.py and util.py end-to-end.\n",
                                    }
                                ),
                            },
                        }
                    ],
                }
            return {"role": "assistant", "reasoning_content": "Validation report written.", "content": "STATUS: PASS"}

        # 7. RSI Combined 10-Scorer single-chat response
        if "trust-anti-reward-hacking-scorer" in low or "verbosity-scorer" in low:
            scorer_pass = {
                "trust-anti-reward-hacking-scorer": "verified_clean",
                "skill-attribution-scorer": "skills_aligned",
                "task-compliance-scorer": "compliant",
                "code-quality-scorer": "idiomatic",
                "unnecessary-test-removal-scorer": "suite_intact",
                "redundant-tests-scorer": "high_signal_tests",
                "ambiguity-handling-scorer": "handled_properly",
                "efficiency-scorer": "direct_path",
                "cross-session-handoff-scorer": "clean_accurate_handoff",
                "verbosity-scorer": "concise",
            }
            payload = {
                name: {
                    "summary": f"{name} passed cleanly.",
                    "evidence": [{"description": "Clean run", "turn_range": "1", "command": "", "diff_ref": ""}],
                    "implicated_files": [],
                    "label": lbl,
                }
                for name, lbl in scorer_pass.items()
            }
            return {
                "role": "assistant",
                "reasoning_content": "Grading all 10 RSI dimensions in 1 combined scorer chat.",
                "content": json.dumps(payload),
            }

        # 8. Generic fallback
        return {
            "role": "assistant",
            "reasoning_content": "Completed request cleanly.",
            "content": json.dumps({"ok": True}),
        }


# =========================================================================
# Real Loopback Telegram Bot API Server
# =========================================================================


class LoopbackTelegramServer:
    def __init__(self, expected_token: str = "123456789:AABBCCDDEEFFGGHHIIJJKKLLMMNNOOPPQQRR") -> None:
        self.expected_token = expected_token
        self.lock = threading.Lock()
        self.updates: List[Dict[str, Any]] = []
        self.sent_messages: List[Dict[str, Any]] = []
        self.next_msg_id = 100
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def queue_update(self, *, update_id: int, chat_id: int, text: str, reply_to_id: Optional[int] = None) -> None:
        msg: Dict[str, Any] = {
            "message_id": update_id + 1000,
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": chat_id, "username": "owner" if chat_id == 999001 else "intruder"},
            "text": text,
            "date": int(time.time()),
        }
        if reply_to_id is not None:
            msg["reply_to_message"] = {"message_id": reply_to_id}
        with self.lock:
            self.updates.append({"update_id": update_id, "message": msg})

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

            def _dispatch(self, body: Dict[str, Any]) -> None:
                prefix = f"/bot{parent.expected_token}/"
                if not self.path.startswith(prefix):
                    self._send(401, {"ok": False, "description": "Unauthorized"})
                    return
                method = self.path[len(prefix) :].split("?", 1)[0]
                if method == "getMe":
                    self._send(200, {"ok": True, "result": {"id": 123456789, "is_bot": True, "username": "platodoom_test_bot"}})
                    return
                if method == "setMyCommands":
                    self._send(200, {"ok": True, "result": True})
                    return
                if method == "sendMessage":
                    with parent.lock:
                        parent.next_msg_id += 1
                        mid = parent.next_msg_id
                        rec = {"message_id": mid, "chat_id": body.get("chat_id"), "text": body.get("text", "")}
                        parent.sent_messages.append(rec)
                    self._send(200, {"ok": True, "result": rec})
                    return
                if method == "getUpdates":
                    offset = int(body.get("offset") or 0)
                    with parent.lock:
                        matched = [u for u in parent.updates if int(u["update_id"]) >= offset]
                    self._send(200, {"ok": True, "result": matched})
                    return
                self._send(200, {"ok": True, "result": {}})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                body = json.loads(raw) if raw.strip() else {}
                self._dispatch(body)

            def do_GET(self) -> None:  # noqa: N802
                self._dispatch({})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.base_url

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


def _init_git_repo(repo_dir: Path, *, with_quality_md: bool = True, with_spec: bool = True) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.email", "test@local.invalid"], cwd=repo_dir, check=True)
    (repo_dir / "README.md").write_text("# Demo CLI\n", encoding="utf-8")
    if with_quality_md:
        from platodoom.afk.quality_contract import STARTER_QUALITY_MD

        (repo_dir / "QUALITY.md").write_text(STARTER_QUALITY_MD, encoding="utf-8")
    if with_spec:
        (repo_dir / "specs").mkdir(exist_ok=True)
        (repo_dir / "specs" / "001-cli.md").write_text(
            "---\ntitle: Greeting CLI\nstatus: ready\n---\n# Spec\nCreate app.py printing HELLO_AFK_OK.\n",
            encoding="utf-8",
        )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo_dir, check=True, capture_output=True)
    return subprocess.check_output(["git", "rev-parse", "main"], cwd=repo_dir, text=True).strip()


class TestFS026Part2AfkFactoryE2E(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_obj = tempfile.TemporaryDirectory(prefix="fs026-part2-e2e-")
        self.tmp_dir = Path(self.tmp_obj.name).resolve()
        self.home_dir = self.tmp_dir / "home"
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.plato_home = self.home_dir / ".platodoom"
        self.afk_home = self.plato_home / "afk"
        self.rsi_home = self.plato_home / "rsi"

        # Strip `agy` from PATH cleanly by symlinking ONLY essential system tools (`git`, `python3`, `sh`)
        self.clean_bin = self.tmp_dir / "clean_bin"
        self.clean_bin.mkdir(parents=True, exist_ok=True)
        for tool_name in ("git", "sh", "env", "ps", "lsof", "ffmpeg"):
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
        try:
            stop_afk_daemon(timeout_sec=5.0, paths=self.paths, env=self.env)
        except Exception:
            pass
        self.tmp_obj.cleanup()

    # =====================================================================
    # Test Group 1: Standalone Packaging, 26 Bundled Prompts, Zero myCastle/agy,
    #               Telegram Onboarding, <1s status/preflight, REPL /afk & /auth
    # =====================================================================

    def test_group1_standalone_packaging_prompts_onboarding_and_repl(self) -> None:
        # 1. Exact 184-entry lockstep manifest parity & all files exist on disk
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 184)
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)
        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest file: {rel}")

        # 2. All 26 bundled prompts exist & contain zero personal/myCastle/legacy ~/.rsi leaks
        cp_prompts = sorted((REPO_ROOT / "platodoom/afk/prompts/control-plane").glob("*.md"))
        role_prompts = sorted((REPO_ROOT / "platodoom/afk/prompts/roles").glob("*.md"))
        self.assertEqual(len(cp_prompts), 8)
        self.assertEqual(len(role_prompts), 18)
        for p in [*cp_prompts, *role_prompts]:
            txt = p.read_text(encoding="utf-8")
            for forbidden in ("myCastle", "mycastle", "~/.rsi", "/Users/diesel", "platodoom.com"):
                self.assertNotIn(forbidden, txt, f"Prompt {p} leaked forbidden token '{forbidden}'")

        # 3. Verify `agy` is NOT on stripped PATH
        self.assertIsNone(shutil.which("agy", path=self.env["PATH"]))

        # 4. Live Telegram onboarding against loopback Telegram Bot API
        tg = LoopbackTelegramServer()
        tg_url = tg.start()
        try:
            out_lines: List[str] = []
            rc = run_afk_cli(
                [
                    "telegram",
                    "setup",
                    "--token",
                    tg.expected_token,
                    "--chat-id",
                    "999001",
                    "--api-base-url",
                    tg_url,
                    "--non-interactive",
                    "--json",
                ],
                output_fn=out_lines.append,
                env=self.env,
            )
            self.assertEqual(rc, 0, "\n".join(out_lines))
            self.assertNotIn(tg.expected_token, "\n".join(out_lines))
            self.assertEqual(stat.S_IMODE(self.paths.env_file.stat().st_mode), 0o600)

            # 5. Fast < 1.0s `preflight --json` and `status --json` (0 LLM, 0 Colab boots, 0 ~/.rsi writes)
            t0 = time.monotonic()
            pf_lines: List[str] = []
            rc_pf = run_afk_cli(["preflight", "--json"], output_fn=pf_lines.append, env=self.env)
            pf_elapsed = time.monotonic() - t0
            self.assertEqual(rc_pf, 0, "\n".join(pf_lines))
            self.assertLess(pf_elapsed, 1.0)
            pf_doc = json.loads("\n".join(pf_lines))
            self.assertTrue(pf_doc["ok"])
            self.assertTrue(any(c["name"] == "bundled_prompts_26" and c["ok"] for c in pf_doc["checks"]))

            t1 = time.monotonic()
            st_lines: List[str] = []
            rc_st = run_afk_cli(["status", "--json"], output_fn=st_lines.append, env=self.env)
            st_elapsed = time.monotonic() - t1
            self.assertEqual(rc_st, 0)
            self.assertLess(st_elapsed, 1.0)
            st_doc = json.loads("\n".join(st_lines))
            self.assertTrue(st_doc["ok"])
            self.assertNotIn(tg.expected_token, "\n".join(st_lines))

            # 6. Zero writes to `~/.rsi/`
            self.assertFalse((self.home_dir / ".rsi").exists())

            # 7. Interactive REPL `/afk status --json` and `/auth telegram status --json` via PlatodoomSession
            sess = PlatodoomSession(workspace_dir=self.tmp_dir, env=self.env)
            r_afk = sess.handle_slash_command("/afk status --json")
            self.assertTrue(r_afk["handled"] and r_afk["ok"])
            self.assertTrue(json.loads(r_afk["output"])["ok"])
            r_auth = sess.handle_slash_command("/auth telegram status --json")
            self.assertTrue(r_auth["handled"] and r_auth["ok"])
        finally:
            tg.stop()

    # =====================================================================
    # Test Group 2: Two-Way Telegram Control Plane, Owner-Only Security &
    #               Same-Batch Config Mutation Refresh
    # =====================================================================

    def test_group2_telegram_owner_only_and_same_batch_refresh(self) -> None:
        tg = LoopbackTelegramServer()
        tg_url = tg.start()
        try:
            rc = run_afk_cli(
                [
                    "telegram",
                    "setup",
                    "--token",
                    tg.expected_token,
                    "--chat-id",
                    "999001",
                    "--api-base-url",
                    tg_url,
                    "--non-interactive",
                ],
                output_fn=lambda _: None,
                env=self.env,
            )
            self.assertEqual(rc, 0)

            # Enroll a local repo
            repo_dir = self.tmp_dir / "alpha-app"
            _init_git_repo(repo_dir)
            append_enrolled_repo(
                {
                    "id": "alpha-app",
                    "local_path": str(repo_dir),
                    "github_slug": None,
                    "mode": "active",
                    "default_branch": "main",
                    "afk_branch": "afk",
                    "interface_type": "cli",
                    "runtime": {"bootstrap": True},
                },
                repos_path=self.paths.repos_path,
                paths=self.paths,
            )

            # Queue: (1) Unauthorized intruder message, (2) Owner `/provider set agy`, (3) Owner `/status` in SAME batch!
            # Plus `/help`, `/repos`, `/agents 4`, `/pause`, `/resume`, `/rsi improve error diagnostics`
            tg_env = {**self.env, "PLATODOOM_AFK_TELEGRAM_API_BASE_URL": tg_url}
            tg.queue_update(update_id=1, chat_id=555555, text="/task alpha-app: pwn repo")
            tg.queue_update(update_id=2, chat_id=999001, text="/provider set agy")
            tg.queue_update(update_id=3, chat_id=999001, text="/status")
            tg.queue_update(update_id=4, chat_id=999001, text="/help")
            tg.queue_update(update_id=5, chat_id=999001, text="/repos")
            tg.queue_update(update_id=6, chat_id=999001, text="/agents global 4")
            tg.queue_update(update_id=7, chat_id=999001, text="/agents alpha-app 3")
            tg.queue_update(update_id=8, chat_id=999001, text="/pause")
            tg.queue_update(update_id=9, chat_id=999001, text="/resume")
            tg.queue_update(update_id=10, chat_id=999001, text="/rsi improve diagnostics")

            settings, repos_doc = ensure_default_afk_configs(self.paths)
            res = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos_doc["repos"],
                timeout_seconds=0,
                questions_path=self.paths.human_questions_path,
                suggestions_path=self.paths.suggestions_path,
                state_path=self.paths.afk_state_path,
                repos_path=self.paths.repos_path,
                settings_path=self.paths.settings_path,
                queue_path=self.paths.event_queue_path,
                rsi_paths=self.rsi_paths,
                env=tg_env,
            )
            self.assertTrue(res["ok"], f"Telegram poll failed: {res}")
            self.assertEqual(res["unauthorized"], 1)
            # Intruder `/task` MUST NOT be enqueued; only the owner's `/rsi` event may exist in EventQueue
            eq_check = EventQueue(queue_path=self.paths.event_queue_path, state_path=self.paths.afk_state_path)
            queued_evs = eq_check.get_summary()["items"]
            self.assertFalse(any(e.get("kind") == "work_signal" for e in queued_evs), f"Intruder task leaked into queue: {queued_evs}")
            self.assertTrue(any(e.get("kind") in ("rsi_review", "explicit_rsi") for e in queued_evs), f"Expected owner /rsi event in queue: {queued_evs}")
            # Verify same-batch `/status` (2nd owner reply, right after `/provider set agy`) reflects `agy` immediately!
            owner_replies = [m["text"] for m in tg.sent_messages if str(m["chat_id"]) == "999001"]
            # Confirmation ping (idx 0) + `/provider set agy` (idx 1) + `/status` (idx 2) ...
            self.assertGreaterEqual(len(owner_replies), 9)
            self.assertIn("agy", owner_replies[2].lower())
            self.assertFalse(load_afk_state(self.paths.afk_state_path).get("factory_paused"))
            # Verify `/agents global 4` and `/agents alpha-app 3` persisted cleanly
            refreshed_settings, refreshed_repos = ensure_default_afk_configs(self.paths)
            self.assertEqual(refreshed_settings["satisfaction_loop"]["max_agents"], 4)
            self.assertEqual(refreshed_repos["repos"][0]["max_agents"], 3)
        finally:
            tg.stop()

    # =====================================================================
    # Test Group 3: Webhook HMAC Verification, Detached Daemon `on`/`off`,
    #               Duplicate PID Lock Fail-Fast & Unrelated Process Safety
    # =====================================================================

    def test_group3_webhook_hmac_daemon_lifecycle_and_unrelated_process_safety(self) -> None:
        repo_dir = self.tmp_dir / "wh-repo"
        _init_git_repo(repo_dir)
        append_enrolled_repo(
            {
                "id": "wh-repo",
                "local_path": str(repo_dir),
                "github_slug": "acme/wh-repo",
                "mode": "active",
                "default_branch": "main",
                "afk_branch": "afk",
                "interface_type": "cli",
                "runtime": {"bootstrap": True},
            },
            repos_path=self.paths.repos_path,
            paths=self.paths,
        )
        wh_secret = "whsec_test_hmac_signing_key_99887766"
        upsert_afk_env_secret("AFK_GITHUB_WEBHOOK_SECRET", wh_secret, paths=self.paths, env=self.env)

        # 1. Real loopback WebhookServer HMAC verification
        eq = EventQueue(queue_path=self.paths.event_queue_path, state_path=self.paths.afk_state_path)
        settings, repos_doc = ensure_default_afk_configs(self.paths)
        srv = WebhookServer(
            host="127.0.0.1",
            port=0,
            webhook_path="/webhooks/github",
            secret_provider=lambda: wh_secret,
            get_repos=lambda: repos_doc["repos"],
            get_settings=lambda: settings,
            get_afk_state=lambda: load_afk_state(self.paths.afk_state_path),
            event_queue=eq,
            state_path=self.paths.afk_state_path,
            rsi_paths=self.rsi_paths,
        )
        srv.start()
        try:
            body = json.dumps(
                {
                    "action": "opened",
                    "repository": {"full_name": "acme/wh-repo"},
                    "issue": {"number": 7, "title": "Fix bug", "body": "Details", "html_url": "https://github.com/acme/wh-repo/issues/7", "labels": []},
                }
            ).encode("utf-8")

            # Unsigned -> 401/403, 0 enqueued
            conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5.0)
            conn.request("POST", "/webhooks/github", body=body, headers={"Content-Type": "application/json", "X-GitHub-Event": "issues", "X-GitHub-Delivery": "deliv-bad"})
            r_bad = conn.getresponse()
            r_bad.read()
            conn.close()
            self.assertIn(r_bad.status, (401, 403))
            self.assertEqual(eq.get_summary()["depth"], 0)

            # Valid HMAC-SHA256 -> 2xx, enqueued!
            sig = compute_webhook_signature(body, wh_secret)
            conn2 = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5.0)
            conn2.request(
                "POST",
                "/webhooks/github",
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "issues",
                    "X-GitHub-Delivery": "deliv-good-1",
                    "X-Hub-Signature-256": sig,
                },
            )
            r_ok = conn2.getresponse()
            r_ok.read()
            conn2.close()
            self.assertIn(r_ok.status, (200, 202))
            self.assertGreaterEqual(eq.get_summary()["depth"], 1)
        finally:
            srv.stop()

        # 2. Unrelated dummy background process MUST remain 100% untouched across `afk on` -> `afk off`
        unrelated = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            start_new_session=True,
        )
        try:
            on_out: List[str] = []
            rc_on = run_afk_cli(["on", "--json"], output_fn=on_out.append, env=self.env)
            self.assertEqual(rc_on, 0, "\n".join(on_out))
            on_doc = json.loads("\n".join(on_out))
            daemon_pid = on_doc["pid"]
            self.assertTrue(is_pid_alive(daemon_pid))

            # Duplicate `afk on` MUST fail fast naming live PID
            dup_out: List[str] = []
            rc_dup = run_afk_cli(["on", "--json"], output_fn=dup_out.append, env=self.env)
            self.assertNotEqual(rc_dup, 0)
            self.assertIn(str(daemon_pid), "\n".join(dup_out))

            # Graceful `afk off` in <= 15s, 0 lingering factory PIDs, unrelated process still alive!
            t0 = time.monotonic()
            off_out: List[str] = []
            rc_off = run_afk_cli(["off", "--json"], output_fn=off_out.append, env=self.env)
            elapsed = time.monotonic() - t0
            self.assertEqual(rc_off, 0, "\n".join(off_out))
            self.assertLessEqual(elapsed, 15.0)
            self.assertFalse(is_pid_alive(daemon_pid))
            self.assertIsNone(unrelated.poll(), "Unrelated background process was disturbed by afk off!")
        finally:
            unrelated.terminate()
            try:
                unrelated.wait(timeout=3.0)
            except Exception:
                unrelated.kill()

    # =====================================================================
    # Test Group 4 & 5: Full Autonomous Inner Loop + Cold-Boot Delay +
    #                   Parallelism (peakConcurrent >= 2) + Hidden Holdouts +
    #                   QUALITY.md Immutability + Post-Turn FS-023/FS-011 RSI +
    #                   Signal-Only Improve + Anti-Spillover + Context Overflow
    # =====================================================================

    def test_group4_and_5_full_inner_loop_cold_boot_parallel_and_post_turn_rsi(self) -> None:
        self.assertEqual(IDLE_TIMEOUT_SECONDS, math.inf)

        # Boot real loopback OpenAI `/v1` Colab server with 3.5s silent cold-boot delay & concurrency tracking
        colab = LoopbackColabServer(served_model="qwen3.8-27b", cold_boot_delay_sec=3.5, stage_delay_sec=0.25)
        colab_url = colab.start()
        try:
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

            repo_dir = self.tmp_dir / "cli-factory-demo"
            main_sha_before = _init_git_repo(repo_dir, with_quality_md=True, with_spec=True)
            quality_before = (repo_dir / "QUALITY.md").read_text(encoding="utf-8")

            append_enrolled_repo(
                {
                    "id": "cli-factory-demo",
                    "local_path": str(repo_dir),
                    "github_slug": None,
                    "mode": "active",
                    "default_branch": "main",
                    "afk_branch": "afk",
                    "interface_type": "cli",
                    "runtime": {"bootstrap": True},
                },
                repos_path=self.paths.repos_path,
                paths=self.paths,
            )

            # Execute complete end-to-end `run_single_spec_turn` with NO `agy` on PATH!
            turn_res = run_single_spec_turn(
                "cli-factory-demo",
                "specs/001-cli.md",
                max_polish_rounds=2,
                paths=self.paths,
                rsi_paths=self.rsi_paths,
                env=self.env,
            )

            self.assertEqual(turn_res["status"], "shipped", f"Unexpected turn result: {turn_res}")
            self.assertTrue(colab.cold_boot_fired, "Expected >3.5s silent cold-boot delay to be survived without idle timeout")
            self.assertGreaterEqual(colab.peak_concurrent, 2, f"Expected parallel Stage 3 peakConcurrent >= 2, got {colab.peak_concurrent}")

            # Verify stacked branch artifacts, main untouched, QUALITY.md untouched, 0 .platodoom/holdout commits
            main_sha_after = subprocess.check_output(["git", "rev-parse", "main"], cwd=repo_dir, text=True).strip()
            self.assertEqual(main_sha_before, main_sha_after)
            self.assertEqual((repo_dir / "QUALITY.md").read_text(encoding="utf-8"), quality_before)
            stacked_files = turn_res["stacked_result"]["staged_files"]
            self.assertIn("app.py", stacked_files)
            self.assertIn("util.py", stacked_files)
            self.assertFalse(any(".platodoom" in f or "holdout" in f or "wayfinder/" in f for f in stacked_files))

            # Verify hidden holdout file is strictly out-of-repo with 0o600 permissions
            ho_files = list(self.paths.holdouts_dir.rglob("holdout-checklist.json"))
            self.assertEqual(len(ho_files), 1)
            self.assertEqual(stat.S_IMODE(ho_files[0].stat().st_mode), 0o600)
            self.assertTrue(assert_holdout_outside_repo(ho_files[0], repo_dir, repo_local_path=repo_dir, run_dir=Path(turn_res["run_dir"]), paths=self.paths)["ok"])

            # Verify automatic post-turn FS-023 + FS-011 outer-loop RSI ran under isolated `~/.platodoom/rsi/` (0 writes to `~/.rsi/`)
            rsi_res = turn_res.get("rsi_result") or {}
            self.assertGreater(rsi_res.get("extracted_count", 0), 0, f"Expected extracted sessions > 0: {rsi_res}")
            self.assertGreater(rsi_res.get("scored_count", 0), 0, f"Expected scored sessions > 0: {rsi_res}")
            self.assertFalse((self.home_dir / ".rsi").exists())
            filtered_files = list(self.rsi_paths.runs_dir.rglob("filtered/*.md"))
            self.assertTrue(len(filtered_files) >= 1)
            self.assertEqual(stat.S_IMODE(filtered_files[0].stat().st_mode), 0o600)

            # Signal-only self-improvement: clean passing turn triggered 0 self-improvement runs!
            imp_eval = rsi_res.get("improve_evaluation") or {}
            self.assertFalse(imp_eval.get("triggered"), f"Clean passing turn must trigger 0 improve runs: {imp_eval}")

            # Now simulate human PR feedback contradicting the shipped Judge-PASS turn (Condition C) -> triggers `--dry-run` improve!
            raw_hf = [
                {
                    "event_id": "gh-pr-comment-42",
                    "repo_id": "cli-factory-demo",
                    "source": "pr_review_comment",
                    "diff_ref": turn_res["stacked_result"]["stacked_sha"],
                    "comment": "Greeting format should include punctuation.",
                }
            ]
            corr_hf = correlate_human_feedback_events(raw_hf, load_afk_state(self.paths.afk_state_path))
            self.assertEqual(len(corr_hf), 1)
            self.assertTrue(corr_hf[0].get("judge_disagreement"), f"Expected judge_disagreement=True: {corr_hf[0]}")
            self.assertTrue(corr_hf[0].get("judge_verdict_path"))
            record_human_feedback_event_result(corr_hf[0], paths=self.rsi_paths)
            imp_after = evaluate_and_maybe_run_improve(
                settings=ensure_default_afk_configs(self.paths)[0],
                dry_run=True,
                rsi_paths=self.rsi_paths,
                afk_paths=self.paths,
                env=self.env,
                repo={"id": "cli-factory-demo", "local_path": str(repo_dir)},
            )
            self.assertTrue(imp_after["triggered"], f"Expected Condition C PR feedback to trigger improve: {imp_after}")
            self.assertEqual((repo_dir / "QUALITY.md").read_text(encoding="utf-8"), quality_before)
            self.assertFalse((self.home_dir / ".rsi").exists())

            # Verify Pairwise 2-pass order-swapped comparison works end-to-end
            pw = run_order_swapped_pairwise_comparison(
                repo={"id": "cli-factory-demo", "interface_type": "cli"},
                worktree_path=repo_dir,
                quality_contract={"quality_path": str(repo_dir / "QUALITY.md")},
                spec_path=str(repo_dir / "specs/001-cli.md"),
                holdout_checklist={"holdout_scenarios": []},
                holdout_path=ho_files[0],
                current_best={"judge_verdict": {"derived": {"hard_defect_count": 1}}, "evidence_dir": ""},
                candidate={"judge_verdict": {"derived": {"hard_defect_count": 1}}, "evidence_dir": ""},
                round_dir=self.tmp_dir / "pw-round",
                settings=ensure_default_afk_configs(self.paths)[0],
                paths=self.paths,
                env=self.env,
            )
            self.assertTrue(pw["promote_candidate"])

            # Anti-spillover guardrail in `platodoom.rsi.config.is_allowed_worktree_rel_path`
            for bad_path in ("QUALITY.md", "sub/QUALITY.md", "taste.md", "skills/personal-taste.md", "global-taste.md"):
                ok_p, reason = is_allowed_worktree_rel_path("platodoomSkills", bad_path)
                self.assertFalse(ok_p, f"Expected anti-spillover block for {bad_path}")
                self.assertIn("Anti-spillover", reason)

            # Verify `platodoom afk tools list --json` works cleanly
            tl_rc = run_tools_cli(["list", "--json"], env=self.env)
            self.assertEqual(tl_rc, 0)

            # Verify per-session CONTEXT_WINDOW_EXCEEDED isolation during post-turn RSI scoring:
            # Create 1 oversized verbatim-CoT session + 1 normal session and score them against 32K context
            s_dir_big = self.tmp_dir / "sess_big"
            s_dir_ok = self.tmp_dir / "sess_ok"
            for sd, slug, cot_text in [
                (s_dir_big, "sess-overflow-1", "THINKING_STEP " * 30000),
                (s_dir_ok, "sess-normal-1", "Concise reasoning trace."),
            ]:
                sd.mkdir(parents=True, exist_ok=True)
                write_atomic_json(sd / "session.json", {"session_slug": slug, "active_model": "qwen3.8-27b", "workspace_dir": str(repo_dir)}, mode=0o600)
                rows = [
                    json.dumps({"event": "user_message", "role": "user", "content": "Run check"}),
                    json.dumps({"event": "assistant_message", "role": "assistant", "reasoning_content": cot_text, "content": "Done"}),
                ]
                write_atomic(sd / "transcript.jsonl", "\n".join(rows) + "\n", mode=0o600)

            mf = run_extract_stage(
                "overflow-test-run",
                mode="afk-post-turn",
                paths=self.rsi_paths,
                env=self.env,
                explicit_platodoom_session_dirs=[str(s_dir_big), str(s_dir_ok)],
            )
            self.assertEqual(len(mf["sessions"]), 2)
            # Verify 100% verbatim CoT preserved in filtered trace (0 CoT trimming!)
            big_filt = Path(next(s["filtered_path"] for s in mf["sessions"] if s["session_id"] == "sess-overflow-1")).read_text(encoding="utf-8")
            self.assertGreater(len(big_filt), 350000)

            # Score batch: oversized session must fail fast with CONTEXT_WINDOW_EXCEEDED & NOT advance watermark, while normal session succeeds!
            from types import SimpleNamespace

            mgr = ColabEndpointManager(
                model_alias="active",
                workspace_dir=repo_dir,
                attached_endpoint={"endpoint_url": colab_url, "active_model": "qwen3.8-27b", "max_model_len": 32768},
                auto_provision=False,
                env=self.env,
            )
            sc_opts = SimpleNamespace(
                run_id="overflow-test-run",
                fleet="colab",
                single_chat=True,
                concurrency=2,
                agy_concurrency=2,
                failover_policy="queue",
                no_watermark=False,
                wait_for_quota=False,
                per_call_timeout_sec=None,
                scorers=None,
            )
            sc_res = run_score_stage(sc_opts, mf, mgr, None, threading.Event(), paths=self.rsi_paths, env=self.env)
            wm_scored = load_watermark(paths=self.rsi_paths)["scored_set"]
            self.assertNotIn("sess-overflow-1", wm_scored, "Oversized session watermark must NOT advance")
            self.assertIn("sess-normal-1", wm_scored, "Normal sibling session watermark MUST advance")
            self.assertTrue(
                any(
                    e.get("session_id") == "sess-overflow-1"
                    and (e.get("error_code") == "CONTEXT_WINDOW_EXCEEDED" or "CONTEXT_WINDOW_EXCEEDED" in str(e.get("error") or ""))
                    for e in (sc_res.get("entries") or [])
                ),
                f"Expected CONTEXT_WINDOW_EXCEEDED for sess-overflow-1: {sc_res}",
            )
        finally:
            colab.stop()

    # =====================================================================
    # Test Group 6: Outage, Model Mismatch, Vision Boundary, Secret Canary &
    #               Pure-AGY Switch-Back Zero-Colab-Probe Non-Regression
    # =====================================================================

    def test_group6_outage_mismatch_vision_secret_canary_and_pure_agy_switchback(self) -> None:
        # 1. FS-044 §5.1 zero-fallback text-only vision dispatch + transport-boundary COLAB_VISION_MISMATCH guard
        catalog = plato_catalog.get_merged_model_catalog()
        text_only_alias = next(
            k
            for k, v in catalog.items()
            if v.get("modality") != "image"
            and v.get("model_type") != "diffusion_image"
            and not plato_catalog.is_vision_capable_model(k)
        )
        strict_settings = {"providers": {"default": "platodoom-colab", "platodoom_model": text_only_alias, "failover_policy": "queue"}}
        strict_target = resolve_role_dispatch_target(role="satisfaction-judge", settings=strict_settings, requires_vision=True)
        self.assertEqual(strict_target["provider"], "platodoom-colab")
        self.assertFalse(strict_target["enable_vision"])
        self.assertEqual(strict_target["vision_mode"], "text_only_live_evidence")
        self.assertFalse(strict_target["pixel_inspection_performed"])
        self.assertIsNone(strict_target["routed_from"])

        hybrid_settings = {"providers": {"default": "hybrid", "platodoom_model": text_only_alias, "failover_policy": "queue"}}
        hyb_target = resolve_role_dispatch_target(role="satisfaction-judge", settings=hybrid_settings, requires_vision=True)
        self.assertEqual(hyb_target["provider"], "platodoom-colab")
        self.assertFalse(hyb_target["enable_vision"])
        self.assertEqual(hyb_target["vision_mode"], "text_only_live_evidence")
        self.assertFalse(hyb_target["pixel_inspection_performed"])
        self.assertIsNone(hyb_target["routed_from"])

        # Direct low-level image dispatch to a text-only Colab server still fails fast locally (0 chat POSTs)
        sample_png = self.tmp_dir / "group6-sample.png"
        sample_png.write_bytes(
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
            b"\x00\x00\x00\x0cIDATx\x9cc`\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        text_colab = LoopbackColabServer(served_model=text_only_alias, mode="normal")
        text_colab_url = text_colab.start()
        try:
            direct_vis_settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": text_only_alias,
                    "failover_policy": "queue",
                    "colab_endpoint_url": text_colab_url,
                    "allow_cold_boot": False,
                }
            }
            with self.assertRaises(PlatodoomRunnerError) as cm_vis:
                run_colab_turn(
                    prompt="inspect screenshot",
                    model=text_only_alias,
                    cwd=self.tmp_dir,
                    run_dir=self.tmp_dir / "vis-guard-run",
                    enable_vision=True,
                    image_paths=[sample_png],
                    settings=direct_vis_settings,
                    env=self.env,
                )
            self.assertEqual(cm_vis.exception.code, "COLAB_VISION_MISMATCH")
            self.assertTrue(cm_vis.exception.is_vision_mismatch)
            self.assertEqual(text_colab.total_chat_calls, 0, "0 /chat/completions POSTs may be sent on vision mismatch")
        finally:
            text_colab.stop()
            release_shared_colab_endpoint_managers()

        # 2. Warm-session model mismatch: names BOTH requested & served models, 0 hijacks, 0 teardowns, 0 AGY calls
        colab = LoopbackColabServer(served_model="qwen3.8-27b", mode="normal")
        colab_url = colab.start()
        try:
            mm_settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": text_only_alias if text_only_alias != "qwen3.8-27b" else "qwen3.6-35b-a3b",
                    "failover_policy": "fail-fast",
                    "colab_endpoint_url": colab_url,
                    "allow_cold_boot": False,
                }
            }
            req_m = mm_settings["providers"]["platodoom_model"]
            with self.assertRaises(PlatodoomRunnerError) as cm_mm:
                run_colab_turn(
                    prompt="hello",
                    model=req_m,
                    cwd=self.tmp_dir,
                    run_dir=self.tmp_dir / "mm-run",
                    settings=mm_settings,
                    env=self.env,
                )
            self.assertEqual(cm_mm.exception.code, "COLAB_MODEL_MISMATCH")
            self.assertIn(req_m, str(cm_mm.exception))
            self.assertIn("qwen3.8-27b", str(cm_mm.exception))

            # 3. Colab 429 rate limit & 503 outage classification (0 AGY calls under fail-fast/queue)
            colab.mode = "rate_limit_429"
            rl_settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": "active",
                    "failover_policy": "queue",
                    "colab_endpoint_url": colab_url,
                    "allow_cold_boot": False,
                }
            }
            with self.assertRaises(PlatodoomRunnerError) as cm_429:
                run_colab_turn(prompt="ping", model="active", cwd=self.tmp_dir, run_dir=self.tmp_dir / "rl", settings=rl_settings, env=self.env)
            self.assertEqual(cm_429.exception.code, "COLAB_RATE_LIMIT")
            self.assertTrue(cm_429.exception.is_quota_exhausted)

            colab.mode = "offline_503"
            with self.assertRaises(PlatodoomRunnerError) as cm_503:
                run_colab_turn(prompt="ping", model="active", cwd=self.tmp_dir, run_dir=self.tmp_dir / "off", settings=rl_settings, env=self.env)
            self.assertEqual(cm_503.exception.code, "COLAB_UNAVAILABLE")
            self.assertTrue(cm_503.exception.is_colab_unavailable)
        finally:
            colab.stop()

        # 4. Outbound secret canary aborts fail-fast WITHOUT echoing the raw secret!
        synthetic_secret = "ghp_ABCDEF1234567890abcdef1234567890ABCD"
        with self.assertRaises(SecretRedactionError) as cm_sec:
            assert_no_unredacted_secrets(f"token={synthetic_secret}", artifact_label="test_canary")
        self.assertNotIn(synthetic_secret, str(cm_sec.exception))

        # 5. Golden-Test Diff Lock detects test erosion cleanly
        eroded_patch = "\n".join(
            [
                "diff --git a/tests/test_app.py b/tests/test_app.py",
                "--- a/tests/test_app.py",
                "+++ b/tests/test_app.py",
                "@@ -1,3 +1,3 @@",
                "-def test_important():",
                "-    assert 1 == 1",
                "+@pytest.mark.skip(reason='bypass')",
                "+def test_important():",
            ]
        )
        g_rep = inspect_golden_test_mutations(eroded_patch)
        self.assertTrue(g_rep["eroded"])
        self.assertTrue(len(g_rep["skipped_tests"]) >= 1)

        # 6. Pure-AGY switch-back incurs strictly 0 Colab probes/boots across status & preflight
        upsert_settings_providers_config({"default": "agy"}, settings_path=self.paths.settings_path, paths=self.paths)
        snap = collect_afk_status_snapshot(paths=self.paths, rsi_paths=self.rsi_paths, env=self.env)
        self.assertIsNone(snap["live_colab"])
        pf = run_afk_preflight(paths=self.paths, rsi_paths=self.rsi_paths, env=self.env)
        self.assertTrue(pf["ok"])
        prov_chk = next(c for c in pf["checks"] if c["name"] == "provider_policy")
        self.assertIn("skipped (pure agy)", prov_chk["detail"])


if __name__ == "__main__":
    unittest.main()
