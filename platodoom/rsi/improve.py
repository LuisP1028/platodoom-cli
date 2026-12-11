"""Step 3 Single-Pass Self-Improvement Agent, write-surface guardrails, and Draft PR orchestrator."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sys
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.rsi.agy_runner import (
    AgyExecutionError,
    archive_and_clean_rsi_conversation,
    run_agy_stream_json,
)
from platodoom.rsi.config import (
    SELF_IMPROVEMENT_SPEC,
    RsiPaths,
    RsiRepos,
    resolve_rsi_paths,
    resolve_rsi_repos,
)
from platodoom.rsi.fs_utils import (
    ensure_dir_cached,
    file_exists,
    parse_frontmatter,
    write_atomic,
    write_atomic_json,
)
from platodoom.rsi.git_gh import (
    cleanup_worktree,
    commit_and_push_worktree,
    create_batch_pr,
    list_recent_rsi_prs,
    provision_isolated_worktree,
)
from platodoom.rsi.guardrails import GuardrailViolationError, verify_worktree_edits
from platodoom.rsi.omp_runner import (
    ColabEndpointManager,
    EndpointUnreachableError,
    run_omp_rsi_turn,
)
from platodoom.rsi.state import register_rsi_internal_id
from scripts.omp_qwen_adapter import OMP_WORKTREE_CODING_TOOLS

QUOTA_WAIT_BUFFER_SEC = 15.0
DEFAULT_QUOTA_FALLBACK_WAIT_SEC = 15 * 60.0
OMP_IMPROVE_TOOLS: Tuple[str, ...] = OMP_WORKTREE_CODING_TOOLS


def _to_compact_failed_entry(entry: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "session_id": entry.get("session_id"),
        "source": entry.get("source"),
        "scorer_name": entry.get("scorer_name"),
        "label": entry.get("label"),
        "score": entry.get("score"),
        "status": entry.get("status"),
        "summary": entry.get("summary"),
        "implicated_files": list(entry.get("implicated_files") or []),
        "evidence": list(entry.get("evidence") or []),
        "score_md_path": entry.get("score_md_path"),
        "transcript_path": entry.get("transcript_path"),
        "transcript_full_path": entry.get("transcript_full_path"),
        "sandcastle_log_path": entry.get("sandcastle_log_path"),
        "sandcastle_agent_file": entry.get("sandcastle_agent_file"),
        "diff_path": entry.get("diff_path"),
        "workspace_path": entry.get("workspace_path"),
        "loaded_skills": list(entry.get("loaded_skills") or []),
    }


def _render_self_improvement_prompt(template_body: str, variables: Mapping[str, str]) -> str:
    rendered = template_body
    for placeholder, value in variables.items():
        rendered = rendered.replace(placeholder, str(value))
    return rendered


def _build_batch_pr_title(
    run_id: str,
    repo_dir_name: str,
    changed_files: Sequence[Mapping[str, Any]],
) -> str:
    names = [str(f.get("rel_path") or "") for f in changed_files if f.get("rel_path")]
    preview = ", ".join(names[:3])
    suffix = f" (+{len(names) - 3} more)" if len(names) > 3 else ""
    raw = f"rsi({run_id}): update {preview or repo_dir_name}{suffix}"
    return raw if len(raw) <= 120 else f"{raw[:117]}..."


def _build_improve_resume_command(run_id: str, fleet: str, dry_run: bool) -> str:
    parts = ["platodoom", "rsi", "run", "--run-id", run_id, "--stage", "improve"]
    if fleet and fleet != "colab":
        parts.extend(["--fleet", fleet])
    if dry_run:
        parts.append("--dry-run")
    return " ".join(parts)


def run_improve_stage(
    opts: Any,
    score_index: Mapping[str, Any],
    endpoint_mgr: Optional[ColabEndpointManager],
    logger: Any,
    cancel_event: threading.Event,
    deadline_epoch: Optional[float] = None,
    *,
    paths: Optional[RsiPaths] = None,
    repos: Optional[RsiRepos] = None,
) -> Dict[str, Any]:
    """
    Executes Step 3 Single-Pass Self-Improvement Agent inside isolated git worktrees,
    enforces the deterministic minimal markdown write-surface guard, and either exports
    `dry-run-prs/` or commits/pushes and opens <= 1 GitHub Draft PR per modified repo.
    """
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    eff_repos = repos if repos is not None else resolve_rsi_repos(paths=eff_paths)

    run_id = str(getattr(opts, "run_id", None) or score_index.get("run_id") or "").strip()
    if not run_id:
        raise ValueError("run_improve_stage requires run_id")

    fleet = str(getattr(opts, "fleet", "colab") or "colab")
    dry_run = bool(getattr(opts, "dry_run", False))
    wait_for_quota = bool(getattr(opts, "wait_for_quota", False))
    per_call_timeout_sec = getattr(opts, "per_call_timeout_sec", None)

    run_dir = eff_paths.runs_dir / run_id
    ensure_dir_cached(run_dir)
    notes_path = run_dir / "self-improvement-notes.md"

    raw_entries = score_index.get("entries") if isinstance(score_index.get("entries"), list) else []
    failed_entries = [
        _to_compact_failed_entry(e)
        for e in raw_entries
        if isinstance(e, Mapping) and e.get("status") == "FAIL"
    ]
    error_count = sum(1 for e in raw_entries if isinstance(e, Mapping) and e.get("status") == "ERROR")

    if error_count > 0 and logger is not None:
        logger.warn(
            f"Step 3 [improve]: Note — {error_count} scorer entry/entries had status=ERROR in "
            f"score-index.json (proceeding with {len(failed_entries)} valid FAIL entry/entries)."
        )

    # Zero-failure short-circuit: 0 LLM calls, 0 GPU boots, 0 git worktrees
    if not failed_entries:
        zero_msg = f"Zero failed scorer entries in run {run_id}; Self-Improvement Agent skipped with zero edits.\n"
        write_atomic(notes_path, zero_msg)
        sys.stdout.write(f"\n{zero_msg}")
        if logger is not None:
            logger.info("Step 3 [improve]: 0 FAIL entries in score-index.json; skipped LLM call.")
        return {
            "notes_path": str(notes_path),
            "pr_urls": [],
            "dry_run_files": [],
            "skipped_zero_failures": True,
            "quota_paused": None,
            "endpoint_paused": None,
        }

    worktree_root = eff_paths.worktrees_dir / run_id
    skills_worktree = worktree_root / eff_repos.agy_skills.dir_name
    mycastle_worktree = worktree_root / eff_repos.my_castle.dir_name
    branch_name = f"rsi/{run_id}"

    unique_fail_sessions = len({e["session_id"] for e in failed_entries if e.get("session_id")})
    if logger is not None:
        logger.info(
            f"Step 3 [improve]: {len(failed_entries)} FAIL entries across {unique_fail_sessions} session(s); "
            f"provisioning isolated worktrees ({'dry-run' if dry_run else 'live'}, fleet={fleet})..."
        )

    preserve_worktrees = False
    skills_provisioned = False
    mycastle_provisioned = False

    try:
        def _fetch_recent_prs() -> List[Dict[str, Any]]:
            if dry_run:
                return []
            with ThreadPoolExecutor(max_workers=2) as pr_pool:
                f_sk = pr_pool.submit(list_recent_rsi_prs, eff_repos.agy_skills.slug, str(eff_paths.gh_bin))
                f_mc = pr_pool.submit(list_recent_rsi_prs, eff_repos.my_castle.slug, str(eff_paths.gh_bin))
                return [*f_sk.result(), *f_mc.result()]

        def _prov_skills() -> str:
            nonlocal skills_provisioned
            sha = provision_isolated_worktree(
                eff_repos.agy_skills.local_path,
                skills_worktree,
                branch_name,
                offline=dry_run,
            )
            skills_provisioned = True
            return sha

        def _prov_mycastle() -> str:
            nonlocal mycastle_provisioned
            sha = provision_isolated_worktree(
                eff_repos.my_castle.local_path,
                mycastle_worktree,
                branch_name,
                offline=dry_run,
            )
            mycastle_provisioned = True
            return sha

        with ThreadPoolExecutor(max_workers=3) as prep_pool:
            prs_fut = prep_pool.submit(_fetch_recent_prs)
            sk_fut = prep_pool.submit(_prov_skills)
            mc_fut = prep_pool.submit(_prov_mycastle)

            recent_prs = prs_fut.result()
            skills_base_sha = sk_fut.result()
            mycastle_base_sha = mc_fut.result()

        prompt_path = eff_paths.mycastle_repo / SELF_IMPROVEMENT_SPEC.prompt_rel_path
        raw_prompt_file = prompt_path.read_text(encoding="utf-8")
        fm = parse_frontmatter(raw_prompt_file)
        if not fm.get("valid"):
            raise ValueError(f"Invalid frontmatter in {prompt_path}: {fm.get('error')}")
        prompt_body = str(fm.get("body") or "").lstrip()

        rendered_prompt = _render_self_improvement_prompt(
            prompt_body,
            {
                "{{RUN_ID}}": run_id,
                "{{FAILED_SCORES_JSON}}": json.dumps(failed_entries, indent=2, ensure_ascii=False),
                "{{RECENT_PRS_JSON}}": json.dumps(recent_prs, indent=2, ensure_ascii=False),
                "{{RUN_DIR}}": str(run_dir),
                "{{RSI_HOME}}": str(eff_paths.rsi_home),
                "{{SKILLS_WORKTREE}}": str(skills_worktree),
                "{{MYCASTLE_WORKTREE}}": str(mycastle_worktree),
            },
        )

        add_dirs: List[Path] = [eff_paths.rsi_home, eff_paths.brain_dir, skills_worktree, mycastle_worktree]
        for fe in failed_entries:
            for key in ("transcript_path", "transcript_full_path", "sandcastle_log_path", "diff_path", "sandcastle_agent_file"):
                val = fe.get(key)
                if isinstance(val, str) and val.strip():
                    add_dirs.append(Path(val).parent)
            ws = fe.get("workspace_path")
            if isinstance(ws, str) and ws.strip():
                add_dirs.append(Path(ws))

        effective_timeout_sec: Optional[float] = None
        if deadline_epoch is not None:
            effective_timeout_sec = max(30.0, float(deadline_epoch) - time.time())
        elif per_call_timeout_sec is not None and float(per_call_timeout_sec) > 0:
            effective_timeout_sec = float(per_call_timeout_sec)

        agent_response_text = ""

        if fleet == "colab":
            if endpoint_mgr is None:
                raise RuntimeError("ColabEndpointManager is required for Step 3 under --fleet colab")
            try:
                endpoint = endpoint_mgr.acquire(cancel_event=cancel_event)
                session_dir = run_dir / "internal-transcripts" / "self-improvement-agent"
                agent_dir = run_dir / "internal-transcripts" / ".omp-agent"
                def _record_omp_improve_session_id(omp_sid: str) -> None:
                    if omp_sid:
                        register_rsi_internal_id(omp_sid, paths=eff_paths)

                omp_res = run_omp_rsi_turn(
                    endpoint=endpoint,
                    prompt=rendered_prompt,
                    cwd=worktree_root,
                    add_dirs=add_dirs,
                    session_dir=session_dir,
                    tools=OMP_IMPROVE_TOOLS,
                    max_time_sec=effective_timeout_sec,
                    cancel_event=cancel_event,
                    endpoint_mgr=endpoint_mgr,
                    agent_dir=agent_dir,
                    on_session_id=_record_omp_improve_session_id,
                )
                if omp_res.session_id:
                    _record_omp_improve_session_id(omp_res.session_id)
            except EndpointUnreachableError as exc:
                resume_cmd = _build_improve_resume_command(run_id, fleet, dry_run)
                if logger is not None:
                    logger.warn(
                        f"Step 3 [improve]: Paused cleanly because Colab endpoint became unreachable ({exc}). "
                        f"Resume later with:\n  {resume_cmd}"
                    )
                return {
                    "notes_path": str(notes_path),
                    "pr_urls": [],
                    "dry_run_files": [],
                    "skipped_zero_failures": False,
                    "quota_paused": None,
                    "endpoint_paused": {
                        "error": str(exc),
                        "resume_command": resume_cmd,
                    },
                }

            if not omp_res.ok:
                raise RuntimeError(f"Step 3 omp self-improvement agent failed: {omp_res.error or 'unknown error'}")
            agent_response_text = omp_res.response
        else:
            # Hybrid `--fleet colab-agy`: Step 3 runs via `agy` on gemini-4-neon-xhigh
            while True:
                active_conv_id: List[Optional[str]] = [None]

                def _capture_conv_id(cid: str) -> None:
                    if cid:
                        active_conv_id[0] = cid
                        register_rsi_internal_id(cid, paths=eff_paths)

                try:
                    agy_res = run_agy_stream_json(
                        prompt=rendered_prompt,
                        model=SELF_IMPROVEMENT_SPEC.model,
                        add_dirs=add_dirs,
                        cwd=worktree_root,
                        timeout_sec=effective_timeout_sec,
                        cancel_event=cancel_event,
                        on_conversation_id=_capture_conv_id,
                        paths=eff_paths,
                    )
                    if agy_res.conversation_id and not active_conv_id[0]:
                        active_conv_id[0] = agy_res.conversation_id
                    agent_response_text = agy_res.response_text
                    break
                except AgyExecutionError as err:
                    if err.conversation_id and not active_conv_id[0]:
                        active_conv_id[0] = err.conversation_id
                    if err.is_quota_exhausted:
                        if wait_for_quota and not cancel_event.is_set():
                            wait_sec = (
                                float(err.reset_wait_sec)
                                if (err.reset_wait_sec and err.reset_wait_sec > 0)
                                else DEFAULT_QUOTA_FALLBACK_WAIT_SEC
                            ) + QUOTA_WAIT_BUFFER_SEC
                            wake_iso = (
                                datetime.now(timezone.utc) + timedelta(seconds=wait_sec)
                            ).isoformat(timespec="milliseconds").replace("+00:00", "Z")
                            if logger is not None:
                                reset_desc = f"resets in {err.reset_text}" if err.reset_text else "unknown reset"
                                logger.warn(
                                    f"Step 3 [improve]: Quota exhausted ({reset_desc}). "
                                    f"--wait-for-quota enabled: sleeping {int(wait_sec)}s until {wake_iso}..."
                                )
                            cancel_event.wait(timeout=wait_sec)
                            if not cancel_event.is_set():
                                continue
                        resume_cmd = _build_improve_resume_command(run_id, fleet, dry_run)
                        if logger is not None:
                            reset_desc = (
                                f"resets in {err.reset_text} ~ {err.reset_at_iso}"
                                if err.reset_text
                                else "reset time unavailable"
                            )
                            logger.warn(
                                f"Step 3 [improve]: Paused cleanly due to quota exhaustion ({reset_desc}). "
                                f"Resume later with:\n  {resume_cmd}"
                            )
                        return {
                            "notes_path": str(notes_path),
                            "pr_urls": [],
                            "dry_run_files": [],
                            "skipped_zero_failures": False,
                            "quota_paused": {
                                "bucket": err.quota_bucket or "agy-gemini",
                                "reset_text": err.reset_text,
                                "reset_at": err.reset_at_iso,
                                "resume_command": resume_cmd,
                            },
                            "endpoint_paused": None,
                        }
                    raise
                finally:
                    if active_conv_id[0]:
                        archive_and_clean_rsi_conversation(
                            conversation_id=active_conv_id[0],
                            run_id=run_id,
                            label="self-improvement-agent",
                            logger=logger,
                            paths=eff_paths,
                        )

        notes_text = f"{(agent_response_text or '').strip() or 'No edits warranted.'}\n"
        write_atomic(notes_path, notes_text)
        sys.stdout.write(f"\n=== Self-Improvement Notes ({run_id}) ===\n{notes_text}\n")

        # Parallel write-surface guardrail validation across both worktrees
        with ThreadPoolExecutor(max_workers=2) as guard_pool:
            f_sk_v = guard_pool.submit(
                verify_worktree_edits,
                repo_key=eff_repos.agy_skills.key,
                worktree_path=skills_worktree,
                base_sha=skills_base_sha,
            )
            f_mc_v = guard_pool.submit(
                verify_worktree_edits,
                repo_key=eff_repos.my_castle.key,
                worktree_path=mycastle_worktree,
                base_sha=mycastle_base_sha,
            )
            skills_verdict = f_sk_v.result()
            mycastle_verdict = f_mc_v.result()

        all_violations = [*skills_verdict["violations"], *mycastle_verdict["violations"]]
        if all_violations:
            preserve_worktrees = True
            if logger is not None:
                logger.error(
                    f"Write-surface guard failed; preserving isolated worktrees for inspection at {worktree_root}"
                )
                for v in all_violations:
                    logger.error(f"  Violation: {v}")
            raise GuardrailViolationError(
                all_violations,
                {
                    "skills_worktree": skills_worktree,
                    "mycastle_worktree": mycastle_worktree,
                },
            )

        repo_work_items = [
            item
            for item in (
                {
                    "repo": eff_repos.agy_skills,
                    "worktree_path": skills_worktree,
                    "base_sha": skills_base_sha,
                    "verdict": skills_verdict,
                },
                {
                    "repo": eff_repos.my_castle,
                    "worktree_path": mycastle_worktree,
                    "base_sha": mycastle_base_sha,
                    "verdict": mycastle_verdict,
                },
            )
            if item["verdict"]["changed_files"]
        ]

        if not repo_work_items:
            if logger is not None:
                logger.info("Step 3 [improve]: Agent made zero worktree edits (clean restraint run).")
            return {
                "notes_path": str(notes_path),
                "pr_urls": [],
                "dry_run_files": [],
                "skipped_zero_failures": False,
                "quota_paused": None,
                "endpoint_paused": None,
            }

        pr_urls: List[str] = []
        dry_run_files: List[str] = []
        is_draft = True  # Always open Draft PRs (never auto-merged)

        if dry_run:
            dry_run_dir = run_dir / "dry-run-prs"
            ensure_dir_cached(dry_run_dir)
            for item in repo_work_items:
                repo = item["repo"]
                verdict = item["verdict"]
                title = _build_batch_pr_title(run_id, repo.dir_name, verdict["changed_files"])
                patch_file = dry_run_dir / f"{repo.dir_name}.patch"
                pr_meta_file = dry_run_dir / f"{repo.dir_name}-pr.json"
                pr_meta = {
                    "repo": repo.slug or repo.dir_name,
                    "head": branch_name,
                    "base": "main",
                    "draft": is_draft,
                    "title": title,
                    "bodyPath": str(notes_path),
                    "changedFiles": [
                        {"relPath": cf["rel_path"], "status": cf["status"]}
                        for cf in verdict["changed_files"]
                    ],
                }
                write_atomic(patch_file, verdict["full_patch"])
                write_atomic_json(pr_meta_file, pr_meta)
                dry_run_files.extend([str(patch_file), str(pr_meta_file)])
                if logger is not None:
                    logger.info(
                        f"Step 3 [improve --dry-run]: Wrote validated diff & Draft PR payload "
                        f"for {repo.slug} -> {patch_file}, {pr_meta_file}"
                    )
        else:
            def _publish_one(item: Dict[str, Any]) -> str:
                repo = item["repo"]
                verdict = item["verdict"]
                title = _build_batch_pr_title(run_id, repo.dir_name, verdict["changed_files"])
                commit_and_push_worktree(
                    item["worktree_path"],
                    branch_name,
                    title,
                    base_sha=item["base_sha"],
                )
                url = create_batch_pr(
                    repo_slug=repo.slug,
                    head_branch=branch_name,
                    title=title,
                    body_file_path=notes_path,
                    is_draft=is_draft,
                    gh_bin=str(eff_paths.gh_bin),
                )
                if logger is not None:
                    logger.info(f"Step 3 [improve]: Opened DRAFT batch PR for {repo.slug}: {url}")
                return url

            try:
                with ThreadPoolExecutor(max_workers=len(repo_work_items)) as pub_pool:
                    pr_urls.extend(list(pub_pool.map(_publish_one, repo_work_items)))
            except Exception as pr_err:
                preserve_worktrees = True
                if logger is not None:
                    logger.error(
                        f"Failed committing/opening batch PR; worktrees preserved at {worktree_root}: {pr_err}"
                    )
                raise

        return {
            "notes_path": str(notes_path),
            "pr_urls": pr_urls,
            "dry_run_files": dry_run_files,
            "skipped_zero_failures": False,
            "quota_paused": None,
            "endpoint_paused": None,
        }
    finally:
        if not preserve_worktrees:
            if skills_provisioned:
                try:
                    cleanup_worktree(eff_repos.agy_skills.local_path, skills_worktree, branch_name)
                except Exception:
                    pass
            if mycastle_provisioned:
                try:
                    cleanup_worktree(eff_repos.my_castle.local_path, mycastle_worktree, branch_name)
                except Exception:
                    pass
            if file_exists(worktree_root):
                shutil.rmtree(worktree_root, ignore_errors=True)
