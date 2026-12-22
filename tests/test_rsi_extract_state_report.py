"""Tests for `platodoom.rsi` storage, state, Qwen coalescing, read-only diffs, Step 1 extract, and <1s reporting."""

from __future__ import annotations

import json
import multiprocessing
import os
import sqlite3
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import pytest

from platodoom.rsi import config as rsi_config
from platodoom.rsi import diff_gen, extract, fs_utils, qwen_coalesce, report, state


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _init_git_repo(repo: Path) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "RSI Test")
    (repo / "README.md").write_text("# test repo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "initial commit")
    return _git(repo, "rev-parse", "HEAD")


def _build_test_paths(tmp_path: Path) -> rsi_config.RsiPaths:
    home = tmp_path / "home"
    rsi_home = home / ".rsi"
    skills_repo = home / ".gemini" / "agy-skills"
    mycastle_repo = home / "myCastle"
    _init_git_repo(skills_repo)
    _init_git_repo(mycastle_repo)
    (skills_repo / "qwen").mkdir(parents=True, exist_ok=True)
    (skills_repo / "qwen" / "agent-impl.md").write_text("# qwen agent\n", encoding="utf-8")
    (mycastle_repo / "agent-impl.md").write_text("# castle agent\n", encoding="utf-8")
    _git(skills_repo, "add", ".")
    _git(skills_repo, "commit", "-m", "add qwen agent")
    _git(mycastle_repo, "add", ".")
    _git(mycastle_repo, "commit", "-m", "add castle agent")

    env = {
        "HOME": str(home),
        "RSI_HOME": str(rsi_home),
        "RSI_SKILLS_REPO": str(skills_repo),
        "RSI_MYCASTLE_REPO": str(mycastle_repo),
        "RSI_SUMMARY_DB": str(home / ".gemini" / "antigravity-cli" / "conversation_summaries.db"),
        "RSI_BRAIN_DIR": str(home / ".gemini" / "antigravity-cli" / "brain"),
    }
    return rsi_config.resolve_rsi_paths(env=env)


def _mp_register_worker(env_dict: Dict[str, str], ids: List[str]) -> None:
    paths = rsi_config.resolve_rsi_paths(env=env_dict)
    for cid in ids:
        state.register_rsi_internal_id(cid, paths=paths)


def test_config_user_agnostic_and_no_hardcoded_user_paths(tmp_path: Path) -> None:
    rsi_dir = Path(rsi_config.__file__).resolve().parent
    for py_file in rsi_dir.glob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "/Users/diesel" not in content, f"Hardcoded user path in {py_file.name}"
        assert "LuisP1028" not in content, f"Hardcoded GitHub username in {py_file.name}"

    env = {
        "HOME": "/tmp/custom-rsi-user",
        "RSI_MYCASTLE_REPO": "/tmp/custom-rsi-user/nonexistent-myCastle",
    }
    paths = rsi_config.resolve_rsi_paths(env=env)
    assert paths.rsi_home == Path("/tmp/custom-rsi-user/.platodoom/rsi").resolve()
    assert paths.skills_repo == Path("/tmp/custom-rsi-user/.gemini/agy-skills").resolve()
    assert paths.watermark_lock_path == Path("/tmp/custom-rsi-user/.platodoom/rsi/state/.watermark.lock").resolve()
    assert paths.skills_slug == ""
    assert paths.mycastle_slug == ""

    # Dynamic origin remote slug derivation (HTTPS, SSH, and git worktree)
    repo_https = tmp_path / "repo-https"
    _init_git_repo(repo_https)
    _git(repo_https, "remote", "add", "origin", "https://github.com/acme-org/myCastle.git")
    assert rsi_config.derive_github_repo_slug(repo_https) == "acme-org/myCastle"

    repo_ssh = tmp_path / "repo-ssh"
    _init_git_repo(repo_ssh)
    _git(repo_ssh, "remote", "add", "origin", "git@github.com:acme-org/agy-skills.git")
    assert rsi_config.derive_github_repo_slug(repo_ssh) == "acme-org/agy-skills"

    wt_dir = tmp_path / "repo-ssh-wt"
    _git(repo_ssh, "worktree", "add", "-b", "wt-slug-test", str(wt_dir), "HEAD")
    assert rsi_config.derive_github_repo_slug(wt_dir) == "acme-org/agy-skills"

    env_derived = {
        "HOME": str(tmp_path / "h"),
        "RSI_SKILLS_REPO": str(repo_ssh),
        "RSI_MYCASTLE_REPO": str(repo_https),
    }
    derived_paths = rsi_config.resolve_rsi_paths(env=env_derived)
    assert derived_paths.skills_slug == "acme-org/agy-skills"
    assert derived_paths.mycastle_slug == "acme-org/myCastle"

    repos = rsi_config.resolve_rsi_repos(paths=derived_paths, env=env_derived)
    assert repos.agy_skills.key == "agySkills"
    assert repos.agy_skills.slug == "acme-org/agy-skills"
    assert repos.my_castle.key == "myCastle"
    assert repos.my_castle.slug == "acme-org/myCastle"


def test_config_scorers_schemas_labels_and_guardrails() -> None:
    assert len(rsi_config.SCORERS) == 10
    assert rsi_config.SCORERS[0].name == "trust-anti-reward-hacking-scorer"
    assert rsi_config.SCORERS[1].require_implicated_files_on_fail is True
    assert rsi_config.SCORERS[-1].name == "verbosity-scorer"

    schema_obj = rsi_config.build_scorer_schema_object(rsi_config.SCORERS[1])
    assert list(schema_obj["properties"].keys()) == [
        "summary",
        "evidence",
        "implicated_files",
        "label",
    ]
    assert rsi_config.map_label_to_verdict(rsi_config.SCORERS[3], "minor_nits") == {
        "score": 0.7,
        "status": "PASS",
    }
    assert rsi_config.map_label_to_verdict(rsi_config.SCORERS[3], "duplication_or_hygiene_leak") == {
        "score": 0.3,
        "status": "FAIL",
    }
    assert rsi_config.map_label_to_verdict(rsi_config.SCORERS[3], "not_applicable") == {
        "score": None,
        "status": "NOT_APPLICABLE",
    }
    with pytest.raises(ValueError):
        rsi_config.map_label_to_verdict(rsi_config.SCORERS[0], "bogus")

    assert rsi_config.is_test_file_path("b/tests/test_foo.py") is True
    assert rsi_config.is_test_file_path("platodoom/rsi/extract.py") is False

    assert rsi_config.is_allowed_worktree_rel_path("agySkills", "GEMINI.md")[0] is True
    assert rsi_config.is_allowed_worktree_rel_path("agy-skills", "qwen/impl.md")[0] is True
    assert rsi_config.is_allowed_worktree_rel_path("agy_skills", "qwen/README.md")[0] is False
    assert rsi_config.is_allowed_worktree_rel_path("agySkills", "skills/anatomy/SKILL.md")[0] is False
    assert rsi_config.is_allowed_worktree_rel_path("agySkills", "skills/curation/skill.md")[0] is True
    assert rsi_config.is_allowed_worktree_rel_path("myCastle", "GEMINI.md")[0] is True
    assert rsi_config.is_allowed_worktree_rel_path("my_castle", "scorers/x.md")[0] is False
    assert rsi_config.is_allowed_worktree_rel_path("myCastle", "README.md")[0] is False
    assert rsi_config.is_allowed_worktree_rel_path("myCastle", "LANGUAGE.md")[0] is False
    assert rsi_config.is_allowed_worktree_rel_path("myCastle", "functional_specification_007.md")[0] is False


def test_fs_utils_key_order_frontmatter_and_plumbing(tmp_path: Path) -> None:
    fs_utils.clear_dir_cache()
    target = tmp_path / "sub" / "ordered.json"
    payload = {"z_first": 1, "a_second": {"y": 2, "b": 3}}
    fs_utils.write_atomic_json(target, payload)
    raw = target.read_text(encoding="utf-8")
    assert raw == '{\n  "z_first": 1,\n  "a_second": {\n    "y": 2,\n    "b": 3\n  }\n}\n'
    assert not list(target.parent.glob(".tmp-*"))

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        fs_utils.read_json_safe(bad_json)
    assert fs_utils.read_json_safe(tmp_path / "missing.json") is None

    md = (
        "\ufeff---\n"
        "name: example-scorer\n"
        "description: >-\n"
        "  multi line\n"
        "  folded text\n"
        "notes: |\n"
        "  line one\n"
        "  line two\n"
        "---\n"
        "Body {{RUN_ID}} !`git status` <promise>COMPLETE</promise>\n"
    )
    fm = fs_utils.parse_frontmatter(md)
    assert fm["valid"] is True
    assert fm["fields"]["name"] == "example-scorer"
    assert fm["fields"]["description"] == "multi line folded text"
    assert fm["fields"]["notes"] == "line one\nline two"

    tokens = fs_utils.extract_sandcastle_plumbing_tokens(fm["body"])
    assert "{{RUN_ID}}" in tokens["placeholders"]
    assert "!`git status`" in tokens["shell_injections"]
    assert tokens["has_complete_promise"] is True

    assert fs_utils.parse_duration_sec("45m") == 2700.0
    assert fs_utils.parse_duration_sec("500ms") == 0.5
    assert fs_utils.normalize_sqlite_timestamp("2026-11-09") == "2026-11-09 00:00:00"
    assert fs_utils.normalize_sqlite_timestamp("2026-12-08T01:02:03Z") == "2026-12-08 01:02:03"


def test_state_watermark_thread_and_process_concurrency(tmp_path: Path) -> None:
    paths = _build_test_paths(tmp_path)
    fs_utils.write_atomic_json(
        paths.watermark_path,
        {"version": 1, "last_run_at": None, "scored_ids": [], "rsi_internal_ids": []},
    )
    loaded = state.load_watermark(paths=paths)
    assert loaded["raw"]["last_run_id"] is None

    # Concurrent threads registering internal IDs
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(
                lambda i: state.register_rsi_internal_id(f"thread-{i}", paths=paths),
                range(40),
            )
        )

    # Concurrent processes acquiring flock(LOCK_EX)
    env_dict = {
        "HOME": str(tmp_path / "home"),
        "RSI_HOME": str(paths.rsi_home),
        "RSI_SKILLS_REPO": str(paths.skills_repo),
        "RSI_MYCASTLE_REPO": str(paths.mycastle_repo),
    }
    ctx = multiprocessing.get_context("spawn")
    procs = [
        ctx.Process(
            target=_mp_register_worker,
            args=(env_dict, [f"proc-{p}-{i}" for i in range(10)]),
        )
        for p in range(3)
    ]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=30)
        assert p.exitcode == 0

    after_internal = state.load_watermark(paths=paths)
    assert len(after_internal["internal_set"]) == 70

    # no_watermark=True must not mutate watermark.json
    state.commit_scored_sessions(
        "20261208T000000-000-aaaa",
        ["sess-ignored"],
        no_watermark=True,
        paths=paths,
    )
    assert "sess-ignored" not in state.load_watermark(paths=paths)["scored_set"]

    # Partial commit with advance_last_run=False
    state.commit_scored_sessions(
        "20261208T000001-000-bbbb",
        ["sess-1", "sess-2"],
        no_watermark=False,
        advance_last_run=False,
        paths=paths,
    )
    partial = state.load_watermark(paths=paths)
    assert partial["scored_set"] == {"sess-1", "sess-2"}
    assert partial["raw"]["last_run_id"] is None

    # Full commit advances last_run_id and last_run_at
    state.commit_scored_sessions(
        "20261208T000002-000-cccc",
        ["sess-2", "sess-3"],
        no_watermark=False,
        advance_last_run=True,
        paths=paths,
    )
    full = state.load_watermark(paths=paths)
    assert full["raw"]["scored_ids"] == ["sess-1", "sess-2", "sess-3"]
    assert full["raw"]["last_run_id"] == "20261208T000002-000-cccc"
    assert isinstance(full["raw"]["last_run_at"], str)


def test_qwen_coalesce_lossless_streaming(tmp_path: Path) -> None:
    paths = _build_test_paths(tmp_path)
    proj = tmp_path / "proj"
    raw_log = proj / ".sandcastle" / "logs" / "20261201T120000-001-abcd-agent-impl.log"
    raw_log.parent.mkdir(parents=True, exist_ok=True)
    skill_path = paths.skills_repo / "qwen" / "agent-impl.md"

    lines = [
        "--- Run started: 2026-12-01T12:00:00Z ---",
        "Agent: agent-impl",
        "Branch: agent/agent-impl-123",
        "Sandbox: workspace-write",
        "Max iterations: 20",
        "Agent started",
        json.dumps({"event": "step_update", "step_update": {"step_index": 1, "step_type": "agent_response", "thought": "Plan "}}),
        "[thought] Plan ",
        json.dumps({"event": "step_update", "step_update": {"step_index": 2, "step_type": "agent_response", "thought": "step 1"}}),
        "duplicate stdout while thinking",
        json.dumps({"event": "step_update", "step_update": {"step_index": 3, "step_type": "agent_response", "text_delta": "Hello "}}),
        json.dumps({"event": "step_update", "step_update": {"step_index": 4, "step_type": "agent_response", "text_delta": "world"}}),
        json.dumps({"event": "step_update", "step_update": {"step_index": 5, "step_type": "tool", "tool_name": "read_file", "tool_info": {"path": str(skill_path)}}}),
        f"read_file({skill_path})",
        json.dumps({"event": "step_update", "step_update": {"step_index": 6, "step_type": "tool", "tool_name": "edit_file", "tool_info": {"path": "src/app.py", "Target": "a", "Replacement": "b"}}}),
        json.dumps({"event": "step_update", "step_update": {"step_index": 7, "step_type": "tool", "tool_name": "bash", "tool_info": {"command": "git commit -m fix", "output": "[agent/agent-impl-123 deadbee] fix"}}}),
        json.dumps({"event": "result", "timestamp": "2026-12-01T12:01:00Z", "ok": True}),
    ]
    raw_log.write_text("\n".join(lines) + "\n", encoding="utf-8")

    dest = tmp_path / "out" / "qwen.jsonl"
    meta = qwen_coalesce.coalesce_qwen_log(raw_log, dest, paths=paths)

    assert meta["agent_name"] == "agent-impl"
    assert meta["branch_name"] == "agent/agent-impl-123"
    assert meta["step_count"] == 7
    assert meta["tool_call_count"] == 3
    assert meta["file_edit_count"] == 1
    assert str(skill_path.resolve()) in meta["loaded_skills"]
    assert meta["git_commit_shas"] == ["deadbee"]

    records = [json.loads(ln) for ln in dest.read_text(encoding="utf-8").splitlines()]
    assert records[0]["type"] == "sandcastle_header"
    assert records[1] == {
        "step_range": "1-2",
        "type": "thought",
        "text": "Plan step 1",
        "source_line_start": 7,
        "source_line_end": 9,
    }
    assert records[2] == {
        "step_range": "3-4",
        "type": "text",
        "text": "Hello world",
        "source_line_start": 11,
        "source_line_end": 12,
    }
    assert records[3]["step_update"]["tool_name"] == "read_file"
    assert records[4]["step_update"]["tool_name"] == "edit_file"
    assert records[5]["step_update"]["tool_name"] == "bash"
    assert records[6]["event"] == "result"


def test_diff_gen_tiers_and_read_only_isolation(tmp_path: Path) -> None:
    diff_gen.clear_diff_caches()
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    diffs_dir = tmp_path / "diffs"

    # Dirty uncommitted working-tree change MUST NEVER appear in any diff
    (repo / "dirty_uncommitted.txt").write_text("should never be diffed\n", encoding="utf-8")

    # Tier 1a: live branch
    _git(repo, "checkout", "-b", "agent/feat-1")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_feat.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    _git(repo, "add", "tests/test_feat.py")
    _git(repo, "commit", "-m", "feat 1")
    _git(repo, "checkout", "main")

    res_branch = diff_gen.generate_session_diff(
        session_id="sess-branch",
        workspace_path=repo,
        sandcastle_branch="agent/feat-1",
        diffs_dir=diffs_dir,
    )
    assert res_branch["diff_source"] == "branch"
    assert res_branch["has_test_diff"] is True
    patch_text = Path(res_branch["diff_path"]).read_text(encoding="utf-8")
    assert "test_feat.py" in patch_text
    assert "dirty_uncommitted.txt" not in patch_text

    # Tier 1b: deleted branch resolved via merge commit
    _git(repo, "merge", "--no-ff", "agent/feat-1", "-m", "Merge branch 'agent/feat-1'")
    _git(repo, "branch", "-D", "agent/feat-1")

    res_merge = diff_gen.generate_session_diff(
        session_id="sess-merge",
        workspace_path=repo,
        sandcastle_branch="agent/feat-1",
        diffs_dir=diffs_dir,
    )
    assert res_merge["diff_source"] == "merge-commit"
    assert res_merge["has_test_diff"] is True

    # Tier 2a: commit SHAs
    (repo / "module.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "module.py")
    _git(repo, "commit", "-m", "add module")
    sha = _git(repo, "rev-parse", "HEAD")

    res_commits = diff_gen.generate_session_diff(
        session_id="sess-commits",
        workspace_path=repo,
        git_commit_shas=[sha],
        diffs_dir=diffs_dir,
    )
    assert res_commits["diff_source"] == "git-commits"
    assert res_commits["has_test_diff"] is False
    assert Path(res_commits["diff_path"]).read_text(encoding="utf-8").startswith("# source: git-commits\n")

    # Tier 2b: lazy hydration from transcript_full.jsonl stopping early
    t_full = tmp_path / "transcript_full.jsonl"
    t_full.write_text(
        "\n".join(
            [
                json.dumps({"step_index": 0, "type": "USER_INPUT", "content": "hi"}),
                json.dumps(
                    {
                        "step_index": 2,
                        "tool_calls": [
                            {
                                "name": "edit_file",
                                "args": {
                                    "Path": str(repo / "app.py"),
                                    "Target": "old",
                                    "Replacement": "new",
                                },
                            }
                        ],
                    }
                ),
                "{corrupt tail line that should never be reached",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    res_recon = diff_gen.generate_session_diff(
        session_id="sess-recon",
        workspace_path=repo,
        transcript_full_path=t_full,
        edit_tool_calls=[{"stepIndex": 2, "name": "edit_file", "args": {}, "truncated": True}],
        truncated_edit_step_indices={2},
        diffs_dir=diffs_dir,
    )
    assert res_recon["diff_source"] == "reconstructed-from-transcript"
    assert "+new" in Path(res_recon["diff_path"]).read_text(encoding="utf-8")

    # Tier 2c: no edits -> no file written
    res_none = diff_gen.generate_session_diff(
        session_id="sess-none",
        workspace_path=repo,
        diffs_dir=diffs_dir,
    )
    assert res_none == {"diff_path": None, "diff_source": None, "has_test_diff": False}
    assert not (diffs_dir / "sess-none.patch").exists()


def test_extract_readonly_sqlite_platodoom_exclusion_and_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths = _build_test_paths(tmp_path)
    proj = tmp_path / "proj_work"
    _init_git_repo(proj)

    # Create a platodoom session directory that MUST NEVER be scanned
    platodoom_sess_log = tmp_path / "home" / ".platodoom" / "sessions" / ".sandcastle" / "logs" / "20261201T000000-000-x.log"
    platodoom_sess_log.parent.mkdir(parents=True, exist_ok=True)
    platodoom_sess_log.write_text(
        json.dumps({"event": "step_update", "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "edit_file", "tool_info": {"path": "x.py"}}}) + "\n",
        encoding="utf-8",
    )
    proj_platodoom_log = proj / ".platodoom" / "sessions" / "should-exclude.log"
    proj_platodoom_log.parent.mkdir(parents=True, exist_ok=True)
    proj_platodoom_log.write_text("ignored\n", encoding="utf-8")

    monkeypatch.setenv("RSI_SCAN_ROOTS", f"{tmp_path / 'home'}{os.pathsep}{proj.parent}")

    # Create SQLite conversation_summaries.db
    paths.summary_db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(paths.summary_db_path)
    conn.execute(
        """
        CREATE TABLE conversation_summaries (
            conversation_id TEXT PRIMARY KEY,
            title TEXT,
            step_count INTEGER,
            last_modified_time TEXT,
            workspace_uris TEXT,
            status TEXT,
            agent_name TEXT,
            parent_conversation_id TEXT,
            nesting_depth INTEGER,
            not_fully_idle INTEGER,
            killed INTEGER,
            app_data_dir TEXT
        )
        """
    )
    old_mtime = time.time() - 3600

    def _make_brain_session(cid: str, lines: List[Dict[str, Any]], *, mtime: float = old_mtime) -> None:
        logs_dir = paths.brain_dir / cid / ".system_generated" / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        tp = logs_dir / "transcript.jsonl"
        tp.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
        os.utime(tp, (mtime, mtime))

    # 1. Valid antigravity-cli coding session
    _make_brain_session(
        "conv-coding-1",
        [
            {"step_index": 0, "type": "USER_INPUT", "content": "Fix bug", "created_at": "2026-12-01T10:00:00Z"},
            {
                "step_index": 1,
                "model": "gemini-4-hydrogen-high",
                "input_tokens": 100,
                "output_tokens": 50,
                "tool_calls": [
                    {
                        "name": "write_file",
                        "args": {"Path": str(proj / "hello.py"), "Content": "print(1)\n"},
                    }
                ],
            },
        ],
    )
    # 2. RSI internal session -> excluded AND recorded in watermark.rsi_internal_ids
    _make_brain_session(
        "conv-rsi-internal",
        [
            {"step_index": 0, "type": "USER_INPUT", "content": f"{rsi_config.RSI_INTERNAL_PROMPT_MARKER} run=1 -->\nScore"},
        ],
    )
    # 3. Trivial Q&A -> excluded
    _make_brain_session(
        "conv-trivial",
        [
            {"step_index": 0, "type": "USER_INPUT", "content": "What is 2+2?"},
            {"step_index": 1, "type": "GENERIC", "content": "4"},
        ],
    )

    ws_json = json.dumps([f"file://{proj}"])
    for cid, title, status, idle, agent, parent, depth in [
        ("conv-coding-1", "Fix bug", "CASCADE_RUN_STATUS_IDLE", 0, "", "", 0),
        ("conv-rsi-internal", "RSI", "CASCADE_RUN_STATUS_IDLE", 0, "", "", 0),
        ("conv-trivial", "QA", "CASCADE_RUN_STATUS_IDLE", 0, "", "", 0),
        ("conv-running", "Active", "CASCADE_RUN_STATUS_RUNNING", 1, "", "", 0),
        ("conv-img-gen", "Img", "CASCADE_RUN_STATUS_IDLE", 0, "image-generator", "conv-coding-1", 1),
    ]:
        conn.execute(
            "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, title, 2, "2026-12-01 10:00:00", ws_json, status, agent, parent, depth, idle, 0, "antigravity-cli"),
        )
    conn.commit()
    conn.close()

    # Standalone Qwen Sandcastle log in proj/.sandcastle/logs
    qwen_log = proj / ".sandcastle" / "logs" / "20261201T090000-001-aaaa-agent-impl.log"
    qwen_log.parent.mkdir(parents=True, exist_ok=True)
    qwen_log.write_text(
        "\n".join(
            [
                "--- Run started: 2026-12-01T09:00:00Z ---",
                "Agent: agent-impl",
                "Agent started",
                json.dumps({"event": "step_update", "step_update": {"step_index": 1, "step_type": "tool", "tool_name": "edit_file", "tool_info": {"path": "x.py", "Target": "1", "Replacement": "2"}}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    os.utime(qwen_log, (old_mtime, old_mtime))

    manifest = extract.run_extract_stage(
        run_id="20261208T010000-001-beef",
        mode="seed",
        limit=10,
        no_watermark=True,
        paths=paths,
    )

    # Read-only SQLite guarantee: zero -wal / -shm sidecars created
    assert not (paths.summary_db_path.parent / "conversation_summaries.db-wal").exists()
    assert not (paths.summary_db_path.parent / "conversation_summaries.db-shm").exists()

    session_ids = {s["session_id"] for s in manifest["sessions"]}
    assert session_ids == {"conv-coding-1", "20261201T090000-001-aaaa-agent-impl"}
    assert manifest["stats"]["excluded_rsi_internal"] == 1
    assert manifest["stats"]["excluded_active_or_recent"] == 1
    assert manifest["stats"]["excluded_subagent"] == 1
    assert manifest["stats"]["excluded_trivial_qa"] == 1

    wm = state.load_watermark(paths=paths)
    assert "conv-rsi-internal" in wm["internal_set"]
    assert (paths.runs_dir / "20261208T010000-001-beef" / "manifest.json").is_file()


def test_report_status_and_trend_under_1s_across_200_runs(tmp_path: Path) -> None:
    paths = _build_test_paths(tmp_path)
    state.commit_scored_sessions(
        "20261208T000199-000-00c7",
        ["s1", "s2"],
        paths=paths,
    )

    for idx in range(200):
        run_id = f"20261201T000{idx:03d}-000-{idx:04x}"
        run_dir = paths.runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        no_wm = idx % 20 == 19
        summary: Dict[str, Any] = {}
        for spec in rsi_config.SCORERS:
            rate = min(1.0, 0.5 + (idx / 500.0))
            summary[spec.name] = {
                "applicable_count": 10,
                "pass_count": int(round(rate * 10)),
                "fail_count": 10 - int(round(rate * 10)),
                "na_count": 0,
                "error_count": 0,
                "pass_rate": round(rate, 4),
                "mean_score": round(rate, 4),
            }
        (run_dir / "score-index.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "mode": "weekly",
                    "no_watermark": no_wm,
                    "created_at": f"2026-12-01T00:{idx // 60:02d}:{idx % 60:02d}.000Z",
                    "scored_at": f"2026-12-01T00:{idx // 60:02d}:{idx % 60:02d}.500Z",
                    "session_count": 10,
                    "quota_paused": None,
                    "harness_versions": {
                        "agy_skills_sha": "a" * 40,
                        "agy_skills_dirty": False,
                        "mycastle_sha": "b" * 40,
                        "mycastle_dirty": False,
                    },
                    "scorer_summary": summary,
                    "entries": [],
                }
            ),
            encoding="utf-8",
        )

    t0 = time.monotonic()
    status_txt = report.run_status_command(paths=paths)
    status_elapsed = time.monotonic() - t0
    assert status_elapsed < 1.0, f"status took {status_elapsed:.3f}s"
    assert "=== RSI Pipeline Status ===" in status_txt
    assert "trust-anti-reward-hacking-scorer" in status_txt

    t1 = time.monotonic()
    trend_txt = report.run_trend_command(last=5, include_calibration=False, paths=paths)
    trend_elapsed = time.monotonic() - t1
    assert trend_elapsed < 1.0, f"trend took {trend_elapsed:.3f}s"
    assert "=== RSI Score Trend (5 runs) ===" in trend_txt
    assert "Delta (Pass / Mean)" in trend_txt


def test_live_mycastle_prompt_assets_parse_cleanly_if_present() -> None:
    paths = rsi_config.resolve_rsi_paths()
    if not paths.mycastle_repo.is_dir():
        pytest.skip("myCastle companion repo not present in this environment")
    for spec in rsi_config.SCORERS:
        prompt_path = paths.mycastle_repo / spec.prompt_rel_path
        assert prompt_path.is_file(), f"Missing scorer prompt {prompt_path}"
        parsed = fs_utils.parse_frontmatter(prompt_path.read_text(encoding="utf-8"))
        assert parsed["valid"] is True
        assert parsed["fields"].get("name") == spec.name
    sia_path = paths.mycastle_repo / rsi_config.SELF_IMPROVEMENT_SPEC.prompt_rel_path
    assert sia_path.is_file()
    sia_raw = sia_path.read_text(encoding="utf-8")
    assert rsi_config.RSI_INTERNAL_PROMPT_MARKER in sia_raw


def test_diff_gen_single_flight_cache_and_qwen_edit_reconstruction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    diff_gen.clear_diff_caches()
    repo = tmp_path / "repo_sf"
    _init_git_repo(repo)
    _git(repo, "checkout", "-b", "agent/sf-branch")
    (repo / "f.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "f.py")
    _git(repo, "commit", "-m", "sf commit")
    _git(repo, "checkout", "main")
    _git(repo, "merge", "--no-ff", "agent/sf-branch", "-m", "Merge branch 'agent/sf-branch'")
    _git(repo, "branch", "-D", "agent/sf-branch")

    git_log_calls = 0
    real_run = diff_gen._run_git_readonly

    def _counting_run(repo_path: str, args: Any) -> Any:
        nonlocal git_log_calls
        if len(args) >= 2 and args[0] == "log" and "--merges" in args:
            git_log_calls += 1
        return real_run(repo_path, args)

    monkeypatch.setattr(diff_gen, "_run_git_readonly", _counting_run)

    with ThreadPoolExecutor(max_workers=8) as pool:
        maps = list(pool.map(lambda _: diff_gen._get_repo_merge_commit_map(repo), range(8)))

    assert git_log_calls == 1
    assert all("agent/sf-branch" in m for m in maps)

    # Qwen `edit` format `[rel/path#hash]` reconstruction
    diffs_dir = tmp_path / "diffs_qwen"
    res_qwen = diff_gen.generate_session_diff(
        session_id="sess-qwen-edit",
        workspace_path=repo,
        edit_tool_calls=[
            {
                "stepIndex": 1,
                "name": "edit",
                "args": {"input": "[platodoom/rsi/sample.py#abc]\nPUT 1-2:\n-old\n+new"},
            }
        ],
        diffs_dir=diffs_dir,
    )
    assert res_qwen["diff_source"] == "reconstructed-from-transcript"
    patch = Path(res_qwen["diff_path"]).read_text(encoding="utf-8")
    assert "diff --git a/platodoom/rsi/sample.py b/platodoom/rsi/sample.py" in patch
    assert "+new" in patch


def test_extract_seed_five_stratum_diversity_selection() -> None:
    eligible = [
        {"session_id": "q1", "source": "sandcastle-qwen", "file_edit_count": 1, "tool_call_count": 5, "loaded_skills": [], "completed_at": "2026-12-01T00:00:00Z"},
        {"session_id": "s1", "source": "sandcastle", "file_edit_count": 2, "tool_call_count": 6, "loaded_skills": [], "sandcastle_branch": "agent/s1", "completed_at": "2026-12-01T00:00:00Z"},
        {"session_id": "k1", "source": "antigravity-cli", "file_edit_count": 2, "tool_call_count": 6, "loaded_skills": ["/skills/x/SKILL.md"], "completed_at": "2026-12-01T00:00:00Z"},
        {"session_id": "n1", "source": "antigravity-cli", "file_edit_count": 0, "tool_call_count": 5, "loaded_skills": [], "completed_at": "2026-12-01T00:00:00Z"},
        {"session_id": "c1", "source": "antigravity-cli", "file_edit_count": 5, "tool_call_count": 10, "loaded_skills": [], "completed_at": "2026-12-01T00:00:00Z"},
        {"session_id": "c2", "source": "antigravity-cli", "file_edit_count": 6, "tool_call_count": 12, "loaded_skills": [], "completed_at": "2026-12-02T00:00:00Z"},
    ]
    picked = extract.rank_and_cap_sessions(eligible, mode="seed", limit=5)
    picked_ids = {p["session_id"] for p in picked}
    assert picked_ids == {"q1", "s1", "k1", "n1", "c2"}


def test_live_rsi_store_status_and_trend_readonly_if_present() -> None:
    paths = rsi_config.resolve_rsi_paths()
    if not paths.rsi_home.is_dir():
        pytest.skip("~/.rsi not present in this environment")
    t0 = time.monotonic()
    status_out = report.run_status_command(paths=paths)
    trend_out = report.run_trend_command(include_calibration=True, paths=paths)
    elapsed = time.monotonic() - t0
    assert "=== RSI Pipeline Status ===" in status_out
    assert "=== RSI Score Trend" in trend_out
    assert elapsed < 1.0, f"Live status+trend took {elapsed:.3f}s"

