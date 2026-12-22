"""Unit & integration tests for `platodoom rsi` CLI, preflight, runners, Step 2 scoring, and Step 3 guardrails."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import threading
from typing import Any, Dict, List, Optional
from unittest import mock

import pytest

from platodoom import cli as root_cli
from platodoom.rsi import agy_runner, git_gh, guardrails, improve, omp_runner, preflight, score
from platodoom.rsi.cli import (
    RsiCliOptions,
    parse_rsi_args,
    resolve_latest_run_id_requiring_artifact,
    run_rsi_cli,
)
from platodoom.rsi.config import (
    SCORERS,
    SCORER_BY_NAME,
    SELF_IMPROVEMENT_SPEC,
    RsiPaths,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.state import load_watermark

REPO_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_RSI_MANIFEST_FILES = [
    "platodoom/rsi/__init__.py",
    "platodoom/rsi/afk.py",
    "platodoom/rsi/agy_runner.py",
    "platodoom/rsi/budget.py",
    "platodoom/rsi/cli.py",
    "platodoom/rsi/config.py",
    "platodoom/rsi/diff_gen.py",
    "platodoom/rsi/extract.py",
    "platodoom/rsi/filter.py",
    "platodoom/rsi/fs_utils.py",
    "platodoom/rsi/git_gh.py",
    "platodoom/rsi/guardrails.py",
    "platodoom/rsi/improve.py",
    "platodoom/rsi/omp_runner.py",
    "platodoom/rsi/preflight.py",
    "platodoom/rsi/qwen_coalesce.py",
    "platodoom/rsi/report.py",
    "platodoom/rsi/score.py",
    "platodoom/rsi/secret_guard.py",
    "platodoom/rsi/state.py",
    "platodoom/rsi/prompts/self-improvement-agent.md",
    "platodoom/rsi/prompts/scorers/ambiguity-handling-scorer.md",
    "platodoom/rsi/prompts/scorers/code-quality-scorer.md",
    "platodoom/rsi/prompts/scorers/cross-session-handoff-scorer.md",
    "platodoom/rsi/prompts/scorers/efficiency-scorer.md",
    "platodoom/rsi/prompts/scorers/redundant-tests-scorer.md",
    "platodoom/rsi/prompts/scorers/skill-attribution-scorer.md",
    "platodoom/rsi/prompts/scorers/task-compliance-scorer.md",
    "platodoom/rsi/prompts/scorers/trust-anti-reward-hacking-scorer.md",
    "platodoom/rsi/prompts/scorers/unnecessary-test-removal-scorer.md",
    "platodoom/rsi/prompts/scorers/verbosity-scorer.md",
]


def _run_git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(repo_dir: Path, files: Dict[str, str], branch: str = "main") -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _run_git(repo_dir, "init", "-b", branch)
    _run_git(repo_dir, "config", "user.name", "RSI Test")
    _run_git(repo_dir, "config", "user.email", "rsi-test@example.com")
    for rel, content in files.items():
        fp = repo_dir / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
    _run_git(repo_dir, "add", "-A")
    _run_git(repo_dir, "commit", "-m", "initial commit")
    return _run_git(repo_dir, "rev-parse", "HEAD")


def _create_valid_colab_cookies(profile_dir: Path, *, with_google_cookie: bool = True) -> Path:
    cookies_path = profile_dir / "Default" / "Cookies"
    cookies_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(cookies_path))
    try:
        conn.execute("CREATE TABLE meta (key TEXT, value TEXT)")
        conn.execute("CREATE TABLE cookies (host_key TEXT, name TEXT, value TEXT)")
        if with_google_cookie:
            conn.execute("INSERT INTO cookies VALUES ('.colab.research.google.com', 'SID', 'test')")
        conn.commit()
    finally:
        conn.close()
    return cookies_path


def _seed_mycastle_prompts(mycastle_repo: Path) -> None:
    for spec in SCORERS:
        p = mycastle_repo / spec.prompt_rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            "\n".join(
                [
                    "---",
                    f"name: {spec.name}",
                    f"provider: {spec.provider}",
                    f"model: {spec.model}",
                    f"mode: {spec.mode}",
                    f"description: Test rubric for {spec.name}",
                    "---",
                    "<!-- RSI_INTERNAL_AGENT: scorer -->",
                    f"# {spec.name}",
                    "Run `{{RUN_ID}}` Session `{{SESSION_ID}}` Trace `{{TRANSCRIPT_PATH}}` Diff `{{DIFF_PATH}}`",
                    "## Workflow",
                    "1. Inspect `{{TRANSCRIPT_PATH}}` and `{{DIFF_PATH}}`.",
                    "2. Select exact discrete label.",
                    "3. **Return Structured JSON Verdict (Read-Only):**",
                    "   Return JSON only.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
    imp_p = mycastle_repo / SELF_IMPROVEMENT_SPEC.prompt_rel_path
    imp_p.parent.mkdir(parents=True, exist_ok=True)
    imp_p.write_text(
        "\n".join(
            [
                "---",
                "name: self-improvement-agent",
                "model: gemini-4-neon-xhigh",
                "description: Test self-improvement agent",
                "---",
                "<!-- RSI_INTERNAL_AGENT: self-improvement -->",
                "Run: {{RUN_ID}}",
                "Failed: {{FAILED_SCORES_JSON}}",
                "Recent PRs: {{RECENT_PRS_JSON}}",
                "Run Dir: {{RUN_DIR}}",
                "RSI Home: {{RSI_HOME}}",
                "Skills WT: {{SKILLS_WORKTREE}}",
                "MyCastle WT: {{MYCASTLE_WORKTREE}}",
                "",
            ]
        ),
        encoding="utf-8",
    )


def _make_test_env_paths(tmp_path: Path, *, agy_bin: str = "agy", gh_bin: str = "gh") -> RsiPaths:
    rsi_home = tmp_path / "rsi_home"
    skills_repo = tmp_path / "agy-skills"
    mycastle_repo = tmp_path / "myCastle"
    brain_dir = tmp_path / "brain"
    _init_git_repo(
        skills_repo,
        {
            "GEMINI.md": "# Global Rules\n",
            "skills/custom/SKILL.md": "---\nname: custom\ndescription: Custom skill\n---\nBody\n",
            "skills/anatomy/SKILL.md": "# Third party\n",
            "qwen/agent.md": "# Qwen agent\n",
        },
    )
    _seed_mycastle_prompts(mycastle_repo)
    _init_git_repo(
        mycastle_repo,
        {
            "README.md": "# myCastle\n",
            "LANGUAGE.md": "# Language\n",
            "custom-agent.md": "# Sandcastle custom agent\n",
        },
    )
    env = {
        "RSI_HOME": str(rsi_home),
        "RSI_SKILLS_REPO": str(skills_repo),
        "RSI_MYCASTLE_REPO": str(mycastle_repo),
        "RSI_BRAIN_DIR": str(brain_dir),
        "RSI_AGY_BIN": agy_bin,
        "RSI_GH_BIN": gh_bin,
    }
    return resolve_rsi_paths(env=env)


# ---------------------------------------------------------------------------
# 1. Early CLI dispatch, flag parsing & bin/platodoom.mjs manifest verification
# ---------------------------------------------------------------------------


def test_cli_early_dispatch_and_arg_parsing(capsys: pytest.CaptureFixture[str]) -> None:
    rc = root_cli.main(["rsi", "--help"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Usage: platodoom rsi <subcommand> [options]" in out
    assert "--fleet <colab|colab-agy>" in out

    opts_default = parse_rsi_args(["run"])
    assert opts_default.subcommand == "run"
    assert opts_default.fleet == "colab"
    assert opts_default.model == "active"
    assert opts_default.mode == "weekly"
    assert opts_default.limit is None
    assert opts_default.stage == "all"
    assert opts_default.agy_concurrency == 1
    assert opts_default.concurrency is None
    assert opts_default.timeout_sec is None
    assert opts_default.per_call_timeout_sec is None
    assert opts_default.single_chat is True

    opts_seed = parse_rsi_args(
        [
            "run",
            "--mode",
            "seed",
            "--fleet",
            "colab-agy",
            "--single-chat",
            "--separate-scorers",
            "--concurrency=3",
            "--agy-concurrency",
            "2",
            "--timeout",
            "15m",
            "--per-call-timeout",
            "90s",
            "--dry-run",
            "--no-watermark",
        ]
    )
    assert opts_seed.mode == "seed"
    assert opts_seed.limit == 75
    assert opts_seed.fleet == "colab-agy"
    assert opts_seed.single_chat is False  # --separate-scorers overrides --single-chat
    assert opts_seed.concurrency == 3
    assert opts_seed.agy_concurrency == 2
    assert opts_seed.timeout_sec == 900.0
    assert opts_seed.per_call_timeout_sec == 90.0
    assert opts_seed.dry_run is True
    assert opts_seed.no_watermark is True

    opts_unlim = parse_rsi_args(["run", "--mode", "seed", "--limit", "0"])
    assert opts_unlim.limit is None

    with pytest.raises(ValueError, match="Unknown --scorer"):
        parse_rsi_args(["run", "--scorer", "nonexistent-scorer"])
    with pytest.raises(ValueError, match="Invalid --fleet"):
        parse_rsi_args(["run", "--fleet", "invalid-fleet"])
    with pytest.raises(ValueError, match="Missing subcommand"):
        parse_rsi_args([])


def test_resolve_latest_run_id_requiring_artifact(tmp_path: Path) -> None:
    runs_dir = tmp_path / "runs"
    (runs_dir / "20261201T000000-001-aaaa").mkdir(parents=True)
    (runs_dir / "20261202T000000-001-bbbb").mkdir(parents=True)
    (runs_dir / "20261203T000000-001-cccc").mkdir(parents=True)

    m1 = runs_dir / "20261201T000000-001-aaaa" / "manifest.json"
    m2 = runs_dir / "20261202T000000-001-bbbb" / "manifest.json"
    m1.write_text("{}", encoding="utf-8")
    m2.write_text("{}", encoding="utf-8")
    os.utime(m1, (1000, 1000))
    os.utime(m2, (2000, 2000))
    # Third run lacks manifest.json and must be ignored
    assert resolve_latest_run_id_requiring_artifact(runs_dir, "manifest.json") == "20261202T000000-001-bbbb"


def test_bin_platodoom_mjs_manifest_and_syntax() -> None:
    mjs_path = REPO_ROOT / "bin" / "platodoom.mjs"
    text = mjs_path.read_text(encoding="utf-8")
    for rel in EXPECTED_RSI_MANIFEST_FILES:
        assert f'"{rel}"' in text, f"Missing {rel} from bin/platodoom.mjs RUNTIME_BUNDLE_MANIFEST"
    assert 'tunnel_provider: "ngrok"' in text

    syntax_check = subprocess.run(
        ["node", "--check", str(mjs_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax_check.returncode == 0, syntax_check.stderr

    # Verify computeSourceDigest() succeeds across all manifest entries on disk (including all 16 rsi modules)
    digest_script = (
        "import { createHash } from 'node:crypto';\n"
        "import { existsSync, readFileSync } from 'node:fs';\n"
        "import { join } from 'node:path';\n"
        f"const src = readFileSync({json.dumps(str(mjs_path))}, 'utf8');\n"
        "const m = src.match(/const RUNTIME_BUNDLE_MANIFEST = \\[(.*?)\\];/s);\n"
        "if (!m) throw new Error('manifest not found');\n"
        "const entries = [...m[1].matchAll(/\"([^\"]+)\"/g)].map(x => x[1]);\n"
        f"const root = {json.dumps(str(REPO_ROOT))};\n"
        "const missing = entries.filter(e => !e.endsWith('__init__.py') && !existsSync(join(root, e)));\n"
        "const missingRsi = entries.filter(e => e.startsWith('platodoom/rsi/') && !existsSync(join(root, e)));\n"
        "if (missing.length || missingRsi.length) {\n"
        "  console.error(JSON.stringify({missing, missingRsi}));\n"
        "  process.exit(2);\n"
        "}\n"
        "const h = createHash('sha256');\n"
        "for (const e of entries) {\n"
        "  const fp = join(root, e);\n"
        "  const buf = existsSync(fp) ? readFileSync(fp) : Buffer.from('');\n"
        "  h.update(`${e}:${buf.length}\\0`);\n"
        "  h.update(buf);\n"
        "}\n"
        "console.log(h.digest('hex').slice(0, 16));\n"
    )
    digest_proc = subprocess.run(
        ["node", "--input-type=module", "-e", digest_script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert digest_proc.returncode == 0, digest_proc.stderr
    assert len(digest_proc.stdout.strip()) == 16


# ---------------------------------------------------------------------------
# 2. Preflight positive & negative gates (zero LLM, zero GPU boot)
# ---------------------------------------------------------------------------


def test_preflight_hardware_compatibility_positive_and_negative() -> None:
    alias, gpu, prec = preflight.validate_qwen4_hardware_compatibility("qwen4-35b-official", None)
    assert alias == "qwen4-35b-official"
    assert gpu == "H100"
    assert prec == "FP8"

    _, gpu_a100, prec_a100 = preflight.validate_qwen4_hardware_compatibility("qwen4-35b-official", "A100-80GB")
    assert gpu_a100 == "A100-80GB"
    assert prec_a100 == "FP8"

    _, gpu_g4, _ = preflight.validate_qwen4_hardware_compatibility("qwen4-obliteratus-35b", None)
    assert gpu_g4 == "G4"

    # Negative: non-Qwen4 model
    with pytest.raises(ValueError, match="not a supported Qwen4 model"):
        preflight.validate_qwen4_hardware_compatibility("qwen-9b", "T4")

    # Negative: unsupported GPU tiers
    for bad_gpu in ("T4", "L4", "A100", "v5e-1"):
        with pytest.raises(ValueError):
            preflight.validate_qwen4_hardware_compatibility("qwen4-35b-official", bad_gpu)

    # Negative: BF16 / NVFP4 on 80 GB H100
    with pytest.raises(ValueError):
        preflight.validate_qwen4_hardware_compatibility("qwen4-35b-official@BF16", "H100")
    with pytest.raises(ValueError):
        preflight.validate_qwen4_hardware_compatibility("qwen4-35b-official@NVFP4", "H100")


def test_preflight_positive_and_negative_gates(tmp_path: Path) -> None:
    paths = _make_test_env_paths(tmp_path)
    repos = resolve_rsi_repos(paths)
    profile_dir = tmp_path / "chrome_profile"
    _create_valid_colab_cookies(profile_dir, with_google_cookie=True)

    valid_auth = {
        "colab_logged_in": True,
        "colab_profile_path": str(profile_dir),
        "tunnel_provider": "ngrok",
        "hf_token_configured": True,
        "ngrok_token_configured": True,
    }

    def _fake_exec(cmd: List[str], **kwargs: Any) -> Dict[str, Any]:
        if cmd[0] == "git":
            return git_gh.exec_cmd(cmd, **kwargs)
        if "--version" in cmd:
            return {"code": 0, "stdout": "1.2.3\n", "stderr": ""}
        return {"code": 0, "stdout": "", "stderr": ""}

    with (
        mock.patch.object(preflight, "get_auth_status", return_value=valid_auth),
        mock.patch.object(preflight, "resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
        mock.patch.object(preflight, "exec_cmd", side_effect=_fake_exec),
        mock.patch.object(preflight, "check_gh_auth", return_value=(True, "Logged in to github.com account testuser")),
    ):
        report = preflight.run_preflight(
            fleet="colab",
            model="qwen4-35b-official",
            gpu_tier="H100",
            full_remote_check=False,
            require_colab=True,
            require_agy=False,
            paths=paths,
            repos=repos,
        )
        assert report["ok"] is True
        assert report["gpu_tier"] == "H100"
        assert report["precision"] == "FP8"
        assert report["agy_version"] is None

    # Negative: mock / unauthenticated Cookies (non-SQLite text file)
    bad_profile = tmp_path / "bad_profile"
    bad_cookies = bad_profile / "Default" / "Cookies"
    bad_cookies.parent.mkdir(parents=True, exist_ok=True)
    bad_cookies.write_text("mock-cookie-placeholder", encoding="utf-8")
    bad_auth = {**valid_auth, "colab_profile_path": str(bad_profile)}

    with (
        mock.patch.object(preflight, "get_auth_status", return_value=bad_auth),
        mock.patch.object(preflight, "resolve_omp_runtime_env", side_effect=FileNotFoundError("Missing required binary 'omp'")),
        mock.patch.object(preflight, "check_gh_auth", return_value=(False, "not logged in")),
    ):
        with pytest.raises(preflight.PreflightError) as exc_info:
            preflight.run_preflight(
                fleet="colab",
                model="qwen4-35b-official",
                gpu_tier="T4",
                full_remote_check=True,
                require_colab=True,
                require_agy=False,
                paths=paths,
                repos=repos,
            )
        joined = "\n".join(exc_info.value.failures)
        assert "Incompatible GPU tier" in joined
        assert "invalid/mock Cookies" in joined
        assert "Missing required binary 'omp'" in joined
        assert "GitHub CLI authentication" in joined

    # Standalone mode succeeds with bundled prompts even when myCastle / agy-skills are absent;
    # legacy dual-repo mode (`standalone=False`) reports exact config remediation.
    missing_paths = resolve_rsi_paths(
        env={
            "RSI_HOME": str(tmp_path / "rsi_home"),
            "RSI_SKILLS_REPO": str(tmp_path / "missing_skills"),
            "RSI_MYCASTLE_REPO": str(tmp_path / "missing_mycastle"),
        }
    )
    with (
        mock.patch.object(preflight, "get_auth_status", return_value=valid_auth),
        mock.patch.object(preflight, "resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
        mock.patch.object(preflight, "exec_cmd", side_effect=_fake_exec),
    ):
        standalone_report = preflight.run_preflight(
            fleet="colab",
            full_remote_check=False,
            require_colab=True,
            standalone=True,
            paths=missing_paths,
        )
        assert standalone_report["ok"] is True

        with pytest.raises(preflight.PreflightError) as exc_info:
            preflight.run_preflight(
                fleet="colab",
                full_remote_check=False,
                require_colab=True,
                standalone=False,
                paths=missing_paths,
            )
        joined = "\n".join(exc_info.value.failures)
        assert "platodoom config set rsi.mycastle_repo" in joined
        assert "platodoom config set rsi.skills_repo" in joined

    # Negative: omp --help reports a required Step 2 / Step 3 tool removed or judge-gated -> preflight fails fast!
    drifted_help = (
        "Built-in Tools (names accepted by --tools):\n"
        "  # Enabled by default\n"
        "  read          - Read files\n"
        "  edit          - Edit files\n"
        "  write         - Write files\n"
        "  bash          - Run shell\n"
        "  grep          - Search contents\n"
        "  glob          - Find files (when a native judge model is available)\n"
        "Plugin Options:\n"
    )

    def _fake_exec_drifted_omp(cmd: List[str], **kwargs: Any) -> Dict[str, Any]:
        if cmd[0] == "git":
            return git_gh.exec_cmd(cmd, **kwargs)
        if "--version" in cmd:
            return {"code": 0, "stdout": "19.0.0\n", "stderr": ""}
        if "--help" in cmd:
            return {"code": 0, "stdout": drifted_help, "stderr": ""}
        return {"code": 0, "stdout": "", "stderr": ""}

    with (
        mock.patch.object(preflight, "get_auth_status", return_value=valid_auth),
        mock.patch.object(preflight, "resolve_omp_runtime_env", return_value=("/usr/bin/omp", "/usr/bin/bun", {})),
        mock.patch.object(preflight, "exec_cmd", side_effect=_fake_exec_drifted_omp),
    ):
        with pytest.raises(preflight.PreflightError) as drift_exc:
            preflight.run_preflight(
                fleet="colab",
                model="qwen4-35b-official",
                gpu_tier="H100",
                full_remote_check=False,
                require_colab=True,
                paths=paths,
                repos=repos,
            )
        drift_joined = "\n".join(drift_exc.value.failures)
        assert "omp Step 2 score tool profile invalid" in drift_joined
        assert "omp Step 3 improve tool profile invalid" in drift_joined
        assert "glob" in drift_joined

    # Single source of truth: RSI Step 2 & Step 3 tool profiles must match omp_qwen_adapter profiles
    from scripts.omp_qwen_adapter import OMP_READ_ONLY_AUDIT_TOOLS, OMP_WORKTREE_CODING_TOOLS

    assert score.OMP_SCORER_TOOLS == OMP_READ_ONLY_AUDIT_TOOLS
    assert improve.OMP_IMPROVE_TOOLS == OMP_WORKTREE_CODING_TOOLS


# ---------------------------------------------------------------------------
# 3. GPU KV-aware concurrency, ColabEndpointManager & omp_runner
# ---------------------------------------------------------------------------


def test_gpu_concurrency_and_colab_endpoint_manager(tmp_path: Path) -> None:
    assert omp_runner.resolve_gpu_concurrency("G4", None) == 6
    assert omp_runner.resolve_gpu_concurrency("H100", None) == 4
    assert omp_runner.resolve_gpu_concurrency("A100-80GB", None) == 2
    assert omp_runner.resolve_gpu_concurrency("unknown", None) == 2
    assert omp_runner.resolve_gpu_concurrency("A100-80GB", 5) == 5
    with pytest.raises(ValueError):
        omp_runner.resolve_gpu_concurrency("H100", 0)

    created_kwargs: Dict[str, Any] = {}
    release_calls: List[bool] = []

    class _FakeSession:
        def __init__(self, **kwargs: Any) -> None:
            created_kwargs.update(kwargs)
            self.endpoint_url: Optional[str] = None
            self.bearer_token: str = "tok-123"
            self.gpu_tier: str = kwargs.get("gpu_tier") or "H100"
            self.hf_repo_id: str = "Qwen/Qwen4-35B-FP8"

        def try_attach_warm_endpoint(self, target_model: Optional[str] = None) -> Optional[Dict[str, Any]]:
            self.endpoint_url = "https://warm-vm.ngrok-free.app/v1"
            return {"attached": True, "endpoint_url": self.endpoint_url}

        def ensure_endpoint(self, **kwargs: Any) -> Dict[str, Any]:
            raise AssertionError("ensure_endpoint should not boot a 2nd GPU when warm attach succeeds")

        def release_lease(self) -> Dict[str, Any]:
            release_calls.append(True)
            return {"ok": True, "released": True}

    fake_probe = {
        "ok": True,
        "served_models": ["Qwen/Qwen4-35B-FP8"],
        "model_details": {"Qwen/Qwen4-35B-FP8": {"id": "Qwen/Qwen4-35B-FP8", "max_model_len": 1048576}},
    }

    with (
        mock.patch.object(omp_runner, "PlatodoomSession", _FakeSession),
        mock.patch.object(omp_runner, "probe_colab_qwen_endpoint", return_value=fake_probe) as probe_mock,
    ):
        mgr = omp_runner.ColabEndpointManager(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            workspace_dir=tmp_path,
            agent_dir=tmp_path / "omp_agent",
        )
        ep1 = mgr.acquire()
        ep2 = mgr.acquire()
        assert ep1 is ep2
        assert created_kwargs["model_alias"] == "qwen4-35b-official"
        assert "active_model" not in created_kwargs
        assert created_kwargs["enable_vision"] is False
        assert ep1.reused_warm is True
        assert ep1.context_window == 1048576
        assert probe_mock.call_count == 1  # Single /models probe at acquire time

        mgr.release()
        assert release_calls == [True]
        assert ep1.lease_acquired is False


def test_run_omp_rsi_turn_forwards_isolation_flags_and_detects_drop(tmp_path: Path) -> None:
    ep = omp_runner.EndpointContext(
        endpoint_url="https://warm.ngrok-free.app/v1",
        api_key="tok",
        model_id="qwen4-35b-official",
        served_model_id="Qwen/Qwen4-35B-FP8",
        gpu_tier="H100",
        context_window=1048576,
        live_model_record={"id": "Qwen/Qwen4-35B-FP8", "max_model_len": 1048576},
        session=None,
        reused_warm=True,
        lease_acquired=True,
        agent_dir=tmp_path / "agent",
    )

    captured: Dict[str, Any] = {}

    def _fake_run_omp(**kwargs: Any) -> Dict[str, Any]:
        captured.update(kwargs)
        return {
            "ok": True,
            "exit_code": 0,
            "error": None,
            "response": '{"label":"compliant"}',
            "reasoning": None,
            "tool_events": [],
            "files_modified": [],
            "steps": 1,
            "session_id": "omp-sess-99",
        }

    with mock.patch.object(omp_runner, "run_omp_turn", side_effect=_fake_run_omp):
        res = omp_runner.run_omp_rsi_turn(
            endpoint=ep,
            prompt="grade this",
            cwd=tmp_path,
            add_dirs=[tmp_path, tmp_path / "nonexistent"],
            session_dir=tmp_path / "sess",
            tools=("read", "grep", "glob"),
        )
        assert res.ok is True
        assert res.session_id == "omp-sess-99"
        assert captured["enable_preflight_offload"] is False
        assert captured["enable_completion_closeout"] is False
        assert captured["verify_endpoint"] is False
        assert captured["vision"] is False
        assert captured["no_skills"] is True
        assert captured["no_rules"] is True
        assert captured["no_context_files"] is True
        assert captured["no_extensions"] is True
        assert captured["no_lsp"] is True
        assert captured["max_time_sec"] is None
        assert captured["add_dirs"] == [tmp_path.resolve()]

    # Tunnel drop detection
    with (
        mock.patch.object(
            omp_runner,
            "run_omp_turn",
            return_value={
                "ok": False,
                "exit_code": 1,
                "error": "HTTP 502 Bad Gateway from ngrok tunnel",
                "response": "",
                "tool_events": [],
                "files_modified": [],
                "steps": 0,
                "session_id": None,
            },
        ),
        mock.patch.object(omp_runner, "probe_colab_qwen_endpoint", return_value={"ok": False}),
    ):
        with pytest.raises(omp_runner.EndpointUnreachableError):
            omp_runner.run_omp_rsi_turn(
                endpoint=ep,
                prompt="grade this",
                cwd=tmp_path,
                add_dirs=[tmp_path],
                session_dir=tmp_path / "sess2",
                tools=("read", "grep", "glob"),
            )


# ---------------------------------------------------------------------------
# 4. Local agy runner (stream-json, quota parsing, archive & clean)
# ---------------------------------------------------------------------------


def test_agy_runner_stream_quota_and_archive(tmp_path: Path) -> None:
    reset_text, wait_sec, reset_iso = agy_runner.parse_quota_reset_info(
        "Individual quota reached. Resets in 1h30m15s."
    )
    assert reset_text == "1h30m15s"
    assert wait_sec == 5415.0
    assert reset_iso is not None and reset_iso.endswith("Z")

    fake_agy = tmp_path / "fake_agy.py"
    fake_agy.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "args = sys.argv[1:]\n"
        "if args[:2] == ['conversations', 'clean']:\n"
        "    print('cleaned', args[-1])\n"
        "    sys.exit(0)\n"
        "if 'TRIGGER_429' in ' '.join(args):\n"
        "    print('AGY_ERROR:' + json.dumps({'status': 'RESOURCE_EXHAUSTED', 'error_code': 429, 'short_error': 'Resets in 20m'}))\n"
        "    sys.exit(1)\n"
        "print(json.dumps({'event': 'step_update', 'conversation_id': 'conv-xyz', 'step_update': {'step_type': 'agent_response', 'text_delta': '{\"ok\": true}'}}))\n"
        "print(json.dumps({'event': 'result', 'conversation_id': 'conv-xyz', 'result': {'status': 'SUCCESS', 'response': '{\"ok\": true}', 'structured_output': {'ok': True}}}))\n",
        encoding="utf-8",
    )
    fake_agy.chmod(fake_agy.stat().st_mode | stat.S_IEXEC)

    paths = _make_test_env_paths(tmp_path, agy_bin=str(fake_agy))
    seen_ids: List[str] = []

    res = agy_runner.run_agy_stream_json(
        prompt="hello",
        model="gemini-4-hydrogen-high",
        json_schema={"type": "object"},
        add_dirs=[tmp_path],
        cwd=tmp_path,
        on_conversation_id=lambda cid: seen_ids.append(cid),
        paths=paths,
    )
    assert res.conversation_id == "conv-xyz"
    assert res.structured_output == {"ok": True}
    assert seen_ids == ["conv-xyz"]

    with pytest.raises(agy_runner.AgyExecutionError) as err_info:
        agy_runner.run_agy_stream_json(
            prompt="TRIGGER_429",
            model="gemini-4-hydrogen-high",
            cwd=tmp_path,
            paths=paths,
        )
    assert err_info.value.is_quota_exhausted is True
    assert err_info.value.quota_bucket == "agy-gemini"
    assert err_info.value.reset_text == "20m"
    assert err_info.value.reset_wait_sec == 1200.0

    # Archive & clean
    brain_logs = paths.brain_dir / "conv-xyz" / ".system_generated" / "logs"
    brain_logs.mkdir(parents=True, exist_ok=True)
    (brain_logs / "transcript.jsonl").write_text('{"step_index":0}\n', encoding="utf-8")
    (brain_logs / "transcript_full.jsonl").write_text('{"step_index":0,"full":true}\n', encoding="utf-8")

    arch = agy_runner.archive_and_clean_rsi_conversation(
        conversation_id="conv-xyz",
        run_id="run-001",
        label="sess1__trust",
        paths=paths,
    )
    assert arch["archived"] is True
    assert arch["cleaned"] is True
    assert (Path(arch["dest_dir"]) / "transcript.jsonl").is_file()
    assert not (paths.brain_dir / "conv-xyz").exists()


# ---------------------------------------------------------------------------
# 5. Step 2 scoring: auto-N/A, 1-turn retry, ERROR fallback, lazy GPU, circuit breakers
# ---------------------------------------------------------------------------


def _make_valid_verdict_json(spec_name: str, *, fail: bool = False) -> str:
    spec = SCORER_BY_NAME[spec_name]
    if fail:
        fail_labels = [k for k, v in spec.labels.items() if v is not None and v < 0.7]
        label = fail_labels[0]
        payload = {
            "summary": f"Observed failure for {spec_name}.",
            "evidence": [
                {
                    "description": "Concrete step citation",
                    "turn_range": "step 3-5",
                    "command": "pytest",
                    "diff_ref": "file.py:10",
                }
            ],
            "implicated_files": ["skills/custom/SKILL.md"] if spec.require_implicated_files_on_fail else [],
            "label": label,
        }
    else:
        pass_labels = [k for k, v in spec.labels.items() if v is not None and v >= 0.7]
        label = pass_labels[0]
        payload = {
            "summary": f"Clean pass for {spec_name}.",
            "evidence": [],
            "implicated_files": [],
            "label": label,
        }
    return json.dumps(payload)


def test_score_validation_and_json_extraction() -> None:
    prose = 'I checked the files.\n```json\n{"summary":"ok","evidence":[],"implicated_files":[],"label":"compliant"}\n```'
    verdict = score.validate_scorer_output(SCORER_BY_NAME["task-compliance-scorer"], prose)
    assert verdict["status"] == "PASS"
    assert verdict["score"] == 1.0

    # FAIL without evidence must fail validation
    with pytest.raises(score.ScorerOutputValidationError, match="requires at least 1 non-empty evidence"):
        score.validate_scorer_output(
            SCORER_BY_NAME["task-compliance-scorer"],
            {"summary": "failed", "evidence": [], "implicated_files": [], "label": "non_compliant"},
        )

    # skill-attribution-scorer FAIL without implicated_files must fail validation
    with pytest.raises(score.ScorerOutputValidationError, match="requires non-empty implicated_files"):
        score.validate_scorer_output(
            SCORER_BY_NAME["skill-attribution-scorer"],
            {
                "summary": "missed skill",
                "evidence": [{"description": "missed", "turn_range": "1", "command": "", "diff_ref": ""}],
                "implicated_files": [],
                "label": "discovery_failure",
            },
        )


def test_score_stage_auto_na_retry_error_resume_and_lazy_gpu(tmp_path: Path) -> None:
    paths = _make_test_env_paths(tmp_path)
    run_id = "20261208T010000-001-abcd"

    trace_a = tmp_path / "sess_a.jsonl"
    trace_a.write_text('{"step_index":0,"type":"user","text":"hello"}\n', encoding="utf-8")
    trace_empty = tmp_path / "sess_empty.jsonl"
    trace_empty.write_text("", encoding="utf-8")

    manifest = {
        "run_id": run_id,
        "mode": "seed",
        "no_watermark": False,
        "created_at": "2026-12-08T01:00:00.000Z",
        "harness_versions": {
            "agy_skills_sha": "1111111",
            "agy_skills_dirty": False,
            "mycastle_sha": "2222222",
            "mycastle_dirty": False,
        },
        "sessions": [
            {
                "session_id": "sess-no-diff",
                "source": "antigravity-cli",
                "step_count": 5,
                "transcript_path": str(trace_a),
                "transcript_full_path": None,
                "sandcastle_log_path": None,
                "sandcastle_agent_file": None,
                "diff_path": None,  # Triggers 0-LLM auto-N/A on 3 diff-gated scorers
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            },
            {
                "session_id": "sess-empty-trace",
                "source": "antigravity-cli",
                "step_count": 1,
                "transcript_path": str(trace_empty),  # 0-byte -> immediate ERROR
                "transcript_full_path": None,
                "sandcastle_log_path": None,
                "sandcastle_agent_file": None,
                "diff_path": None,
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            },
        ],
    }

    fake_ep = omp_runner.EndpointContext(
        endpoint_url="https://fake.ngrok-free.app/v1",
        api_key="tok",
        model_id="qwen4-35b-official",
        served_model_id="Qwen/Qwen4-35B-FP8",
        gpu_tier="H100",
        context_window=1048576,
        live_model_record=None,
        session=None,
        reused_warm=True,
        lease_acquired=True,
    )

    acquire_count = 0

    class _FakeMgr:
        def acquire(self, cancel_event: Optional[threading.Event] = None) -> omp_runner.EndpointContext:
            nonlocal acquire_count
            acquire_count += 1
            return fake_ep

        def probe_alive(self, timeout_sec: float = 3.0) -> bool:
            return True

    call_counts: Dict[str, int] = {}
    resume_seen: List[Optional[str]] = []

    def _fake_omp_turn(**kwargs: Any) -> omp_runner.OmpTurnResult:
        sdir_name = Path(kwargs["session_dir"]).name
        scorer_name = sdir_name.split("__", 1)[1]
        call_counts[scorer_name] = call_counts.get(scorer_name, 0) + 1
        attempt = call_counts[scorer_name]
        resume_seen.append(kwargs.get("resume_session_id"))

        # Retry succeeds on 2nd turn for task-compliance-scorer
        if scorer_name == "task-compliance-scorer" and attempt == 1:
            return omp_runner.OmpTurnResult(
                ok=True,
                session_id="omp-s-tc",
                response="NOT VALID JSON",
                reasoning=None,
                error=None,
                tool_events=[],
                files_modified=[],
                steps=1,
                is_endpoint_drop=False,
            )
        # Always invalid for verbosity-scorer -> persists .error.json after 2 attempts
        if scorer_name == "verbosity-scorer":
            return omp_runner.OmpTurnResult(
                ok=True,
                session_id="omp-s-verb",
                response='{"label":"bogus_label","summary":"x","evidence":[],"implicated_files":[]}',
                reasoning=None,
                error=None,
                tool_events=[],
                files_modified=[],
                steps=1,
                is_endpoint_drop=False,
            )
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id=f"omp-{scorer_name}",
            response=_make_valid_verdict_json(scorer_name, fail=(scorer_name == "efficiency-scorer")),
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[],
            steps=1,
            is_endpoint_drop=False,
        )

    opts = RsiCliOptions(
        subcommand="run",
        run_id=run_id,
        fleet="colab",
        concurrency=2,
        no_watermark=False,
        single_chat=False,
    )

    with mock.patch.object(score, "run_omp_rsi_turn", side_effect=_fake_omp_turn):
        idx = score.run_score_stage(
            opts,
            manifest,
            _FakeMgr(),  # type: ignore[arg-type]
            None,
            threading.Event(),
            paths=paths,
        )

    assert acquire_count == 1
    # 3 diff-gated scorers MUST have 0 LLM calls
    for dg in ("code-quality-scorer", "unnecessary-test-removal-scorer", "redundant-tests-scorer"):
        assert dg not in call_counts

    # task-compliance-scorer retried once with resume_session_id="omp-s-tc" and succeeded
    assert call_counts["task-compliance-scorer"] == 2
    assert "omp-s-tc" in resume_seen
    # verbosity-scorer failed twice -> persisted .error.json with attempts=2
    assert call_counts["verbosity-scorer"] == 2

    by_pair = {(e["session_id"], e["scorer_name"]): e for e in idx["entries"]}
    assert by_pair[("sess-no-diff", "code-quality-scorer")]["status"] == "NOT_APPLICABLE"
    assert by_pair[("sess-no-diff", "task-compliance-scorer")]["status"] == "PASS"
    assert by_pair[("sess-no-diff", "efficiency-scorer")]["status"] == "FAIL"
    assert by_pair[("sess-no-diff", "verbosity-scorer")]["status"] == "ERROR"
    assert by_pair[("sess-empty-trace", "task-compliance-scorer")]["status"] == "ERROR"

    # Watermark MUST withhold sess-no-diff (has 1 ERROR) and sess-empty-trace (10 ERRORs)
    wm = load_watermark(paths=paths)
    assert "sess-no-diff" not in wm["scored_set"]
    assert "sess-empty-trace" not in wm["scored_set"]

    # Now resume same run fixing verbosity-scorer -> only verbosity-scorer runs, and watermark commits sess-no-diff!
    call_counts.clear()
    acquire_count = 0

    def _fix_verbosity(**kwargs: Any) -> omp_runner.OmpTurnResult:
        sdir_name = Path(kwargs["session_dir"]).name
        scorer_name = sdir_name.split("__", 1)[1]
        call_counts[scorer_name] = call_counts.get(scorer_name, 0) + 1
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id="omp-fix",
            response=_make_valid_verdict_json(scorer_name, fail=False),
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[],
            steps=1,
            is_endpoint_drop=False,
        )

    with mock.patch.object(score, "run_omp_rsi_turn", side_effect=_fix_verbosity):
        score.run_score_stage(
            opts,
            manifest,
            _FakeMgr(),  # type: ignore[arg-type]
            None,
            threading.Event(),
            paths=paths,
        )

    assert call_counts == {"verbosity-scorer": 1}
    assert not (paths.runs_dir / run_id / "scores" / "sess-no-diff" / "verbosity-scorer.error.json").exists()
    wm2 = load_watermark(paths=paths)
    assert wm2["scored_set"] == {"sess-no-diff"}
    # All omp session IDs spawned during Step 2 MUST be recorded in rsi_internal_ids
    assert "omp-s-tc" in wm2["internal_set"]
    assert "omp-fix" in wm2["internal_set"]

    # Manifest no_watermark=True MUST be preserved even when opts.no_watermark=False on Stage 2 resume
    cal_run_id = "20261208T020500-001-cal"
    cal_manifest = {
        **manifest,
        "run_id": cal_run_id,
        "no_watermark": True,
        "sessions": [manifest["sessions"][0]],
    }
    cal_opts = RsiCliOptions(
        subcommand="run",
        run_id=cal_run_id,
        fleet="colab",
        no_watermark=False,
        single_chat=False,
    )

    def _cal_ok(**kwargs: Any) -> omp_runner.OmpTurnResult:
        sdir_name = Path(kwargs["session_dir"]).name
        scorer_name = sdir_name.split("__", 1)[1]
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id=f"omp-cal-{scorer_name}",
            response=_make_valid_verdict_json(scorer_name, fail=False),
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[],
            steps=1,
            is_endpoint_drop=False,
        )

    wm_before_cal = load_watermark(paths=paths)["raw"]
    with mock.patch.object(score, "run_omp_rsi_turn", side_effect=_cal_ok):
        cal_idx = score.run_score_stage(
            cal_opts,
            cal_manifest,
            _FakeMgr(),  # type: ignore[arg-type]
            None,
            threading.Event(),
            paths=paths,
        )
    assert cal_idx["no_watermark"] is True
    wm_after_cal = load_watermark(paths=paths)
    assert wm_after_cal["raw"]["last_run_id"] == wm_before_cal["last_run_id"]
    assert "omp-cal-task-compliance-scorer" in wm_after_cal["internal_set"]

    # Lazy GPU gate: running again when everything for sess-no-diff is cached acquires 0 GPUs!
    acquire_count = 0
    opts_cached = RsiCliOptions(subcommand="run", run_id=run_id, fleet="colab", session_filter="sess-no-diff")
    score.run_score_stage(opts_cached, manifest, _FakeMgr(), None, threading.Event(), paths=paths)  # type: ignore[arg-type]
    assert acquire_count == 0


def test_score_stage_tunnel_drop_and_hybrid_quota_circuit_breakers(tmp_path: Path) -> None:
    paths = _make_test_env_paths(tmp_path)
    run_id = "20261208T020000-001-cafe"
    trace_a = tmp_path / "sess_hybrid.jsonl"
    trace_a.write_text('{"step_index":0}\n', encoding="utf-8")

    manifest = {
        "run_id": run_id,
        "mode": "weekly",
        "no_watermark": False,
        "created_at": "2026-12-08T02:00:00.000Z",
        "sessions": [
            {
                "session_id": "sess-hybrid",
                "source": "antigravity-cli",
                "step_count": 3,
                "transcript_path": str(trace_a),
                "diff_path": None,
                "workspace_path": str(tmp_path),
                "loaded_skills": [],
            }
        ],
    }

    fake_ep = omp_runner.EndpointContext(
        endpoint_url="https://drop.ngrok-free.app/v1",
        api_key="tok",
        model_id="qwen4-35b-official",
        served_model_id="Qwen/Qwen4-35B-FP8",
        gpu_tier="A100-80GB",
        context_window=1048576,
        live_model_record=None,
        session=None,
        reused_warm=True,
        lease_acquired=True,
    )

    class _Mgr:
        def acquire(self, cancel_event: Optional[threading.Event] = None) -> omp_runner.EndpointContext:
            return fake_ep

        def probe_alive(self, timeout_sec: float = 3.0) -> bool:
            return False

    omp_calls = 0

    def _omp_drop_after_one(**kwargs: Any) -> omp_runner.OmpTurnResult:
        nonlocal omp_calls
        omp_calls += 1
        if omp_calls == 1:
            scorer_name = Path(kwargs["session_dir"]).name.split("__", 1)[1]
            return omp_runner.OmpTurnResult(
                ok=True,
                session_id="s1",
                response=_make_valid_verdict_json(scorer_name),
                reasoning=None,
                error=None,
                tool_events=[],
                files_modified=[],
                steps=1,
                is_endpoint_drop=False,
            )
        raise omp_runner.EndpointUnreachableError("tunnel dropped")

    def _agy_429(**kwargs: Any) -> agy_runner.AgyTurnResult:
        raise agy_runner.AgyExecutionError(
            "429 quota",
            is_quota_exhausted=True,
            quota_bucket="agy-gemini",
            reset_text="10m",
            reset_wait_sec=600.0,
            reset_at_iso="2026-12-08T02:10:00.000Z",
        )

    opts = RsiCliOptions(subcommand="run", run_id=run_id, fleet="colab-agy", agy_concurrency=1, single_chat=False)
    with (
        mock.patch.object(score, "run_omp_rsi_turn", side_effect=_omp_drop_after_one),
        mock.patch.object(score, "run_agy_stream_json", side_effect=_agy_429),
    ):
        idx = score.run_score_stage(opts, manifest, _Mgr(), None, threading.Event(), paths=paths)  # type: ignore[arg-type]

    assert idx["quota_paused"] is not None
    assert idx["quota_paused"]["remaining_tasks"] == 2
    assert idx["endpoint_paused"] is not None
    assert idx["endpoint_paused"]["remaining_tasks"] >= 1
    # Unrun tasks must NOT have bogus ERROR entries
    assert all(e["status"] != "ERROR" for e in idx["entries"])
    # last_run_at must NOT advance when paused
    wm = load_watermark(paths=paths)
    assert wm["raw"]["last_run_id"] is None


# ---------------------------------------------------------------------------
# 6. git_gh read-only patch exports & Step 3 worktree guardrails / dry-run
# ---------------------------------------------------------------------------


def test_git_gh_locked_patch_exports_and_harness_versions(tmp_path: Path) -> None:
    paths = _make_test_env_paths(tmp_path)
    hv = git_gh.get_harness_versions(paths=paths)
    assert len(hv["agy_skills_sha"]) == 40
    assert len(hv["mycastle_sha"]) == 40
    assert hv["agy_skills_dirty"] is False
    assert hv["mycastle_dirty"] is False

    repo = tmp_path / "sample_repo"
    _init_git_repo(repo, {"app.py": "print('v1')\n"})
    _run_git(repo, "checkout", "-b", "feat/test-branch")
    (repo / "app.py").write_text("print('v2')\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_app.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    _run_git(repo, "add", "-A")
    _run_git(repo, "commit", "-m", "update app and tests")
    feat_sha = _run_git(repo, "rev-parse", "HEAD")

    branch_patch = tmp_path / "patches" / "branch.patch"
    res_branch = git_gh.export_branch_diff_to_patch(repo, "feat/test-branch", branch_patch)
    assert res_branch == {"written": True, "has_test_diff": True}
    assert branch_patch.is_file() and "test_app.py" in branch_patch.read_text(encoding="utf-8")

    commit_patch = tmp_path / "patches" / "commits.patch"
    res_commits = git_gh.export_commit_list_diff_to_patch(repo, [feat_sha], commit_patch)
    assert res_commits == {"written": True, "has_test_diff": True}
    assert commit_patch.read_text(encoding="utf-8").startswith("# source: git-commits\n")

    _run_git(repo, "checkout", "main")
    _run_git(repo, "merge", "--no-ff", "feat/test-branch", "-m", "Merge branch 'feat/test-branch'")
    merge_sha = _run_git(repo, "rev-parse", "HEAD")

    merge_patch = tmp_path / "patches" / "merge.patch"
    res_merge = git_gh.export_merge_commit_diff_to_patch(repo, merge_sha, merge_patch)
    assert res_merge == {"written": True, "has_test_diff": True}


def test_commit_and_push_worktree_handles_dirty_precommitted_and_empty(tmp_path: Path) -> None:
    bare_origin = tmp_path / "origin.git"
    bare_origin.mkdir()
    _run_git(bare_origin, "init", "--bare")

    repo = tmp_path / "local_repo"
    _init_git_repo(repo, {"agent.md": "# v1\n"})
    _run_git(repo, "remote", "add", "origin", str(bare_origin))
    _run_git(repo, "push", "-u", "origin", "main")

    # 1. Standard dirty worktree -> stages, commits, and pushes
    wt_dirty = tmp_path / "wt_dirty"
    base_sha = git_gh.provision_isolated_worktree(repo, wt_dirty, "rsi/test-dirty", offline=True)
    (wt_dirty / "agent.md").write_text("# v2 dirty\n", encoding="utf-8")
    pushed_sha = git_gh.commit_and_push_worktree(wt_dirty, "rsi/test-dirty", "rsi: update dirty", base_sha=base_sha)
    assert pushed_sha != base_sha
    assert _run_git(bare_origin, "rev-parse", "refs/heads/rsi/test-dirty") == pushed_sha

    # 2. Pre-committed clean worktree ahead of base_sha -> skips git commit and pushes cleanly
    wt_pre = tmp_path / "wt_pre"
    base_sha_pre = git_gh.provision_isolated_worktree(repo, wt_pre, "rsi/test-pre", offline=True)
    (wt_pre / "agent.md").write_text("# v3 precommitted\n", encoding="utf-8")
    _run_git(wt_pre, "add", "-A")
    _run_git(wt_pre, "commit", "-m", "agent self-committed")
    agent_sha = _run_git(wt_pre, "rev-parse", "HEAD")
    pushed_pre_sha = git_gh.commit_and_push_worktree(wt_pre, "rsi/test-pre", "rsi: update pre", base_sha=base_sha_pre)
    assert pushed_pre_sha == agent_sha
    assert _run_git(bare_origin, "rev-parse", "refs/heads/rsi/test-pre") == agent_sha

    # 3. Clean worktree with 0 commits ahead of base_sha -> fails fast
    wt_empty = tmp_path / "wt_empty"
    base_sha_empty = git_gh.provision_isolated_worktree(repo, wt_empty, "rsi/test-empty", offline=True)
    with pytest.raises(RuntimeError, match="nothing to commit"):
        git_gh.commit_and_push_worktree(wt_empty, "rsi/test-empty", "rsi: empty", base_sha=base_sha_empty)


def test_step3_zero_fail_short_circuit_guardrail_block_and_dry_run(tmp_path: Path) -> None:
    paths = _make_test_env_paths(tmp_path)
    repos = resolve_rsi_repos(paths)

    # Case A: 0 FAILs -> 0 LLM calls, 0 worktrees
    run_zero = "20261208T030000-001-zero"
    res_zero = improve.run_improve_stage(
        RsiCliOptions(subcommand="run", run_id=run_zero, fleet="colab", dry_run=True),
        {"run_id": run_zero, "entries": [{"session_id": "s1", "scorer_name": "task-compliance-scorer", "status": "PASS"}]},
        None,
        None,
        threading.Event(),
        paths=paths,
        repos=repos,
    )
    assert res_zero["skipped_zero_failures"] is True
    assert Path(res_zero["notes_path"]).is_file()
    assert not (paths.worktrees_dir / run_zero).exists()

    fake_ep = omp_runner.EndpointContext(
        endpoint_url="https://warm.ngrok-free.app/v1",
        api_key="tok",
        model_id="qwen4-35b-official",
        served_model_id="Qwen/Qwen4-35B-FP8",
        gpu_tier="H100",
        context_window=1048576,
        live_model_record=None,
        session=None,
        reused_warm=True,
        lease_acquired=True,
    )

    class _Mgr:
        def acquire(self, cancel_event: Optional[threading.Event] = None) -> omp_runner.EndpointContext:
            return fake_ep

    fail_score_index = {
        "run_id": "20261208T030100-001-fail",
        "entries": [
            {
                "session_id": "s1",
                "source": "antigravity-cli",
                "scorer_name": "efficiency-scorer",
                "label": "redundant_work",
                "score": 0.3,
                "status": "FAIL",
                "summary": "Repeated tool loops.",
                "implicated_files": ["skills/custom/SKILL.md"],
                "evidence": [{"description": "loop", "turn_range": "1-4", "command": "", "diff_ref": ""}],
            }
        ],
    }

    # Case B: Disallowed edit (including untracked .sandcastle/tmp/offload.txt) -> hard abort & preserve worktrees
    def _bad_agent(**kwargs: Any) -> omp_runner.OmpTurnResult:
        wt_root = Path(kwargs["cwd"])
        bad_file = wt_root / "myCastle" / ".sandcastle" / "tmp" / "offload.txt"
        bad_file.parent.mkdir(parents=True, exist_ok=True)
        bad_file.write_text("stray offload", encoding="utf-8")
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id="imp-bad",
            response="Attempted edit",
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[],
            steps=1,
            is_endpoint_drop=False,
        )

    with mock.patch.object(improve, "run_omp_rsi_turn", side_effect=_bad_agent):
        with pytest.raises(guardrails.GuardrailViolationError) as gv_exc:
            improve.run_improve_stage(
                RsiCliOptions(subcommand="run", run_id=fail_score_index["run_id"], fleet="colab", dry_run=True),
                fail_score_index,
                _Mgr(),  # type: ignore[arg-type]
                None,
                threading.Event(),
                paths=paths,
                repos=repos,
            )
    assert any(".sandcastle/tmp/offload.txt" in v for v in gv_exc.value.violations)
    assert (paths.worktrees_dir / fail_score_index["run_id"] / "myCastle").is_dir()

    # Case C: Allowed edits under --dry-run -> writes dry-run-prs/*.patch + *-pr.json and cleans worktrees
    run_ok = "20261208T030200-001-good"
    good_score_index = {**fail_score_index, "run_id": run_ok}

    def _good_agent(**kwargs: Any) -> omp_runner.OmpTurnResult:
        wt_root = Path(kwargs["cwd"])
        skill_file = wt_root / "agy-skills" / "skills" / "custom" / "SKILL.md"
        skill_file.write_text(skill_file.read_text(encoding="utf-8") + "\nAdded principle.\n", encoding="utf-8")
        mc_file = wt_root / "myCastle" / "custom-agent.md"
        mc_file.write_text(mc_file.read_text(encoding="utf-8") + "\nClarified workflow.\n", encoding="utf-8")
        return omp_runner.OmpTurnResult(
            ok=True,
            session_id="imp-good",
            response="Updated custom skill and agent prompt with clearer verification principle.",
            reasoning=None,
            error=None,
            tool_events=[],
            files_modified=[str(skill_file), str(mc_file)],
            steps=2,
            is_endpoint_drop=False,
        )

    with mock.patch.object(improve, "run_omp_rsi_turn", side_effect=_good_agent):
        res_ok = improve.run_improve_stage(
            RsiCliOptions(subcommand="run", run_id=run_ok, fleet="colab", dry_run=True),
            good_score_index,
            _Mgr(),  # type: ignore[arg-type]
            None,
            threading.Event(),
            paths=paths,
            repos=repos,
        )
    assert len(res_ok["dry_run_files"]) == 4
    assert (paths.runs_dir / run_ok / "dry-run-prs" / "agy-skills.patch").is_file()
    assert (paths.runs_dir / run_ok / "dry-run-prs" / "agy-skills-pr.json").is_file()
    assert (paths.runs_dir / run_ok / "dry-run-prs" / "myCastle.patch").is_file()
    assert (paths.runs_dir / run_ok / "dry-run-prs" / "myCastle-pr.json").is_file()
    pr_meta = json.loads((paths.runs_dir / run_ok / "dry-run-prs" / "agy-skills-pr.json").read_text(encoding="utf-8"))
    assert pr_meta["draft"] is True
    assert pr_meta["head"] == f"rsi/{run_ok}"
    # Worktree cleaned up on success and Step 3 omp session IDs recorded in rsi_internal_ids
    assert not (paths.worktrees_dir / run_ok).exists()
    wm_imp = load_watermark(paths=paths)
    assert "imp-bad" in wm_imp["internal_set"]
    assert "imp-good" in wm_imp["internal_set"]
