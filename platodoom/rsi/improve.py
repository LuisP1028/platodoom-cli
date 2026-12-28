"""Step 3 Single-Pass Self-Improvement Agent, write-surface guardrails, and Draft PR orchestrator."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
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
    resolve_prompt_asset_path,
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
    ColabModelMismatchError,
    EndpointUnreachableError,
    TerminalColdBootError,
    run_omp_rsi_turn,
)
from platodoom.rsi.secret_guard import assert_no_unredacted_secrets, redact_secrets_strict
from platodoom.rsi.state import (
    classify_turn_failure_infra,
    mark_failures_reviewed,
    mark_human_feedback_processed,
    mark_turn_failures_reviewed,
    record_provider_cooldown,
    register_rsi_internal_id,
)
from scripts.omp_qwen_adapter import OMP_WORKTREE_CODING_TOOLS

QUOTA_WAIT_BUFFER_SEC = 15.0
DEFAULT_QUOTA_FALLBACK_WAIT_SEC = 15 * 60.0
OMP_IMPROVE_TOOLS: Tuple[str, ...] = OMP_WORKTREE_CODING_TOOLS
_FENCED_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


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
        "filtered_path": entry.get("filtered_path"),
        "transcript_path": entry.get("transcript_path"),
        "transcript_full_path": entry.get("transcript_full_path"),
        "sandcastle_log_path": entry.get("sandcastle_log_path"),
        "sandcastle_agent_file": entry.get("sandcastle_agent_file"),
        "diff_path": entry.get("diff_path"),
        "raw_sources": entry.get("raw_sources"),
        "workspace_path": entry.get("workspace_path"),
        "loaded_skills": list(entry.get("loaded_skills") or []),
    }


def _provision_standalone_skills_worktree(
    live_skills_dir: Path,
    worktree_dir: Path,
    branch_name: str,
) -> Tuple[str, bool]:
    """Creates an isolated staging git sandbox for `~/.platodoom/skills/` without mutating live skills.

    Returns `(base_sha, is_git_worktree)`.
    """
    if file_exists(live_skills_dir) and file_exists(live_skills_dir / ".git"):
        sha = provision_isolated_worktree(
            live_skills_dir,
            worktree_dir,
            branch_name,
            offline=True,
        )
        return sha, True

    if file_exists(worktree_dir):
        shutil.rmtree(worktree_dir, ignore_errors=True)
    ensure_dir_cached(worktree_dir)

    if file_exists(live_skills_dir) and live_skills_dir.is_dir():
        for src_md in live_skills_dir.rglob("*.md"):
            rel = src_md.relative_to(live_skills_dir)
            if any(part.lower() == "anatomy" for part in rel.parts):
                continue
            dst = worktree_dir / rel
            ensure_dir_cached(dst.parent)
            try:
                shutil.copy2(src_md, dst)
            except OSError:
                pass

    def _git_local(*args: str) -> str:
        proc = subprocess.run(
            ["git", "-C", str(worktree_dir), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()

    _git_local("init", "-b", "main")
    _git_local("config", "user.name", "platodoom-rsi")
    _git_local("config", "user.email", "rsi@platodoom.local")
    _git_local("add", "-A")
    _git_local("commit", "--allow-empty", "-m", "baseline skills snapshot")
    base_sha = _git_local("rev-parse", "HEAD")
    _git_local("checkout", "-b", branch_name)
    return base_sha, False


def _extract_or_synthesize_proposals(
    agent_text: str,
    failed_entries: Sequence[Mapping[str, Any]],
    changed_files: Sequence[Mapping[str, Any]],
    run_id: str,
) -> List[Dict[str, Any]]:
    """Extracts structured JSON proposals from the agent response or synthesizes concrete entries."""
    for m in _FENCED_JSON_BLOCK_RE.finditer(agent_text or ""):
        body = m.group(1).strip()
        if not body.startswith("["):
            continue
        try:
            parsed = json.loads(body)
            if isinstance(parsed, list) and all(isinstance(x, dict) for x in parsed):
                return parsed
        except json.JSONDecodeError:
            continue

    by_scorer: Dict[str, List[Mapping[str, Any]]] = {}
    for fe in failed_entries:
        sc = str(fe.get("scorer_name") or "unknown")
        by_scorer.setdefault(sc, []).append(fe)

    proposals: List[Dict[str, Any]] = []
    changed_paths = [str(cf.get("rel_path") or "") for cf in changed_files if cf.get("rel_path")]
    for idx, (scorer_name, items) in enumerate(sorted(by_scorer.items()), start=1):
        sids = sorted({str(it.get("session_id") or "") for it in items if it.get("session_id")})
        pointers: List[str] = []
        implicated: List[str] = []
        summaries: List[str] = []
        for it in items:
            if it.get("summary"):
                summaries.append(str(it["summary"]))
            for imp in (it.get("implicated_files") or ()):
                if isinstance(imp, str) and imp and imp not in implicated:
                    implicated.append(imp)
            for ev in (it.get("evidence") or ()):
                if isinstance(ev, Mapping):
                    tr = str(ev.get("turn_range") or "").strip()
                    dr = str(ev.get("diff_ref") or "").strip()
                    src_p = str(it.get("filtered_path") or it.get("transcript_path") or "")
                    if tr:
                        pointers.append(f"{src_p}:{tr}" if src_p else tr)
                    if dr:
                        pointers.append(dr)
        proposals.append(
            {
                "id": f"{run_id}-proposal-{idx}",
                "scorer_name": scorer_name,
                "target_file": changed_paths[0] if changed_paths else (implicated[0] if implicated else "skills/review-needed.md"),
                "root_cause": summaries[0] if summaries else f"Repeated failure in {scorer_name}",
                "failing_sessions": sids,
                "raw_line_pointers": list(dict.fromkeys(pointers))[:12],
                "proposed_change": (agent_text or "").strip()[:800] or "Review failing sessions and tighten local skill guidance.",
                "requires_deterministic_check": False,
            }
        )
    return proposals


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
    standalone: Optional[bool] = None,
    human_feedback_events: Optional[Sequence[Mapping[str, Any]]] = None,
    turn_failure_events: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Executes Step 3 Single-Pass Self-Improvement Agent inside isolated staging worktrees,
    enforces the deterministic minimal markdown write-surface guard, scrubs secrets & writes
    `0o600` `self-improvement-notes.md`, `proposals.json`, and `dry-run-prs/` (or Draft PRs in legacy mode).
    """
    eff_paths = paths if paths is not None else resolve_rsi_paths()
    eff_repos = repos if repos is not None else resolve_rsi_repos(paths=eff_paths)

    # Standalone mode is the default for FS-023 whenever `standalone=True` OR companion repos are not explicitly supplied.
    if standalone is None:
        has_legacy_repos = (
            file_exists(eff_repos.agy_skills.local_path / ".git")
            and file_exists(eff_repos.my_castle.local_path / ".git")
            and (repos is not None or bool(getattr(opts, "legacy_dual_repo", False)))
        )
        is_standalone = not has_legacy_repos
    else:
        is_standalone = bool(standalone)

    run_id = str(getattr(opts, "run_id", None) or score_index.get("run_id") or "").strip()
    if not run_id:
        raise ValueError("run_improve_stage requires run_id")

    fleet = str(getattr(opts, "fleet", "colab") or "colab")
    dry_run = bool(getattr(opts, "dry_run", True if is_standalone else False))
    wait_for_quota = bool(getattr(opts, "wait_for_quota", False))
    per_call_timeout_sec = getattr(opts, "per_call_timeout_sec", None)

    run_dir = eff_paths.runs_dir / run_id
    ensure_dir_cached(run_dir)
    notes_path = run_dir / "self-improvement-notes.md"
    proposals_path = run_dir / "proposals.json"

    raw_entries = score_index.get("entries") if isinstance(score_index.get("entries"), list) else []
    failed_entries = [
        _to_compact_failed_entry(e)
        for e in raw_entries
        if isinstance(e, Mapping) and e.get("status") == "FAIL"
    ]
    eff_human_feedback: List[Dict[str, Any]] = [
        dict(ev)
        for ev in (
            human_feedback_events
            if human_feedback_events is not None
            else (score_index.get("human_feedback_events") or ())
        )
        if isinstance(ev, Mapping)
    ]
    raw_turn_failures: List[Dict[str, Any]] = [
        dict(ev)
        for ev in (
            turn_failure_events
            if turn_failure_events is not None
            else (score_index.get("turn_failure_events") or ())
        )
        if isinstance(ev, Mapping)
    ]
    filtered_outage_events: List[Dict[str, Any]] = []
    eff_turn_failures: List[Dict[str, Any]] = []
    for ev in raw_turn_failures:
        if classify_turn_failure_infra(ev)["is_pure_outage_no_transcript"]:
            filtered_outage_events.append(ev)
        else:
            eff_turn_failures.append(ev)
    error_count = sum(1 for e in raw_entries if isinstance(e, Mapping) and e.get("status") == "ERROR")

    if error_count > 0 and logger is not None:
        logger.warn(
            f"Step 3 [improve]: Note — {error_count} scorer entry/entries had status=ERROR in "
            f"score-index.json (proceeding with {len(failed_entries)} valid FAIL entry/entries)."
        )

    # Zero-failure short-circuit: 0 LLM calls, 0 GPU boots, 0 git worktrees (only when ALL actionable signal sources are empty)
    if not failed_entries and not eff_human_feedback and not eff_turn_failures:
        skipped_outage_only = len(filtered_outage_events) > 0
        if skipped_outage_only:
            zero_msg = (
                f"Filtered {len(filtered_outage_events)} pure zero-transcript infrastructure outage event(s) "
                f"in run {run_id}; Self-Improvement Agent skipped with zero edits.\n"
            )
        else:
            zero_msg = f"Zero failed scorer entries, turn failures, or human feedback in run {run_id}; Self-Improvement Agent skipped with zero edits.\n"
        write_atomic(notes_path, zero_msg, mode=0o600)
        write_atomic_json(proposals_path, {"run_id": run_id, "proposals": []}, mode=0o600)
        sys.stdout.write(f"\n{zero_msg}")
        if logger is not None:
            logger.info(
                "Step 3 [improve]: 0 actionable failure/feedback signals "
                f"(filtered_outage_events={len(filtered_outage_events)}); skipped LLM call."
            )
        return {
            "notes_path": str(notes_path),
            "proposals_path": str(proposals_path),
            "pr_urls": [],
            "dry_run_files": [],
            "skipped_zero_failures": True,
            "skipped_outage_only": skipped_outage_only,
            "filtered_outage_events": len(filtered_outage_events),
            "quota_paused": None,
            "endpoint_paused": None,
        }

    worktree_root = eff_paths.worktrees_dir / run_id
    branch_name = f"rsi/{run_id}"
    skills_worktree = (
        worktree_root / "platodoom-skills"
        if is_standalone
        else worktree_root / eff_repos.agy_skills.dir_name
    )
    mycastle_worktree = worktree_root / eff_repos.my_castle.dir_name

    unique_fail_sessions = len({e["session_id"] for e in failed_entries if e.get("session_id")})
    if logger is not None:
        logger.info(
            f"Step 3 [improve]: {len(failed_entries)} FAIL entries across {unique_fail_sessions} session(s); "
            f"provisioning isolated worktree(s) (standalone={is_standalone}, dry_run={dry_run}, fleet={fleet})..."
        )

    preserve_worktrees = False
    skills_provisioned = False
    skills_is_git_wt = False
    mycastle_provisioned = False
    skills_base_sha = ""
    mycastle_base_sha = ""

    try:
        recent_prs: List[Dict[str, Any]] = []
        if is_standalone:
            skills_base_sha, skills_is_git_wt = _provision_standalone_skills_worktree(
                eff_paths.platodoom_skills_dir,
                skills_worktree,
                branch_name,
            )
            skills_provisioned = True
        else:
            def _fetch_recent_prs() -> List[Dict[str, Any]]:
                if dry_run:
                    return []
                with ThreadPoolExecutor(max_workers=2) as pr_pool:
                    f_sk = pr_pool.submit(list_recent_rsi_prs, eff_repos.agy_skills.slug, str(eff_paths.gh_bin))
                    f_mc = pr_pool.submit(list_recent_rsi_prs, eff_repos.my_castle.slug, str(eff_paths.gh_bin))
                    return [*f_sk.result(), *f_mc.result()]

            def _prov_skills() -> str:
                nonlocal skills_provisioned, skills_is_git_wt
                sha = provision_isolated_worktree(
                    eff_repos.agy_skills.local_path,
                    skills_worktree,
                    branch_name,
                    offline=dry_run,
                )
                skills_provisioned = True
                skills_is_git_wt = True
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

        prompt_path = resolve_prompt_asset_path(SELF_IMPROVEMENT_SPEC.prompt_rel_path, eff_paths)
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
                "{{MYCASTLE_WORKTREE}}": str(mycastle_worktree if not is_standalone else "none"),
                "{{PROPOSALS_PATH}}": str(proposals_path),
            },
        )
        if eff_human_feedback or eff_turn_failures:
            extra_sections: List[str] = [
                "",
                "## Additional AFK Factory Signal Context (Anti-Spillover Enforced: NEVER edit QUALITY.md or create global taste files)",
            ]
            if eff_turn_failures:
                extra_sections.append("### Unreviewed AFK Turn Failure Events")
                extra_sections.append(f"```json\n{json.dumps(eff_turn_failures, indent=2, ensure_ascii=False)}\n```")
            if eff_human_feedback:
                extra_sections.append("### Human PR Review / Operator Feedback & Correlated Judge Calibration Evidence")
                extra_sections.append(f"```json\n{json.dumps(eff_human_feedback, indent=2, ensure_ascii=False)}\n```")
            rendered_prompt = rendered_prompt.rstrip() + "\n" + "\n".join(extra_sections) + "\n"
        scrubbed_prompt, _ = redact_secrets_strict(rendered_prompt)
        assert_no_unredacted_secrets(scrubbed_prompt, artifact_label=f"outbound_improve_prompt:{run_id}")
        rendered_prompt = scrubbed_prompt

        add_dirs: List[Path] = [eff_paths.rsi_home, skills_worktree]
        if not is_standalone:
            add_dirs.extend([eff_paths.brain_dir, mycastle_worktree])
        for fe in failed_entries:
            for key in ("filtered_path", "transcript_path", "transcript_full_path", "sandcastle_log_path", "diff_path", "sandcastle_agent_file"):
                val = fe.get(key)
                if isinstance(val, str) and val.strip():
                    add_dirs.append(Path(val).parent)
            ws = fe.get("workspace_path")
            if isinstance(ws, str) and ws.strip():
                add_dirs.append(Path(ws))
        for hf in eff_human_feedback:
            for key in ("judge_verdict_path", "judge_evidence_dir"):
                val = hf.get(key)
                if isinstance(val, str) and val.strip():
                    p = Path(val)
                    add_dirs.append(p if p.is_dir() else p.parent)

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
                is_term = isinstance(exc, TerminalColdBootError)
                err_code = (
                    exc.error_code
                    if is_term
                    else ("COLAB_MODEL_MISMATCH" if isinstance(exc, ColabModelMismatchError) else "COLAB_UNAVAILABLE")
                )
                already_recorded = bool(getattr(exc, "recorded_in_state", False))
                record_provider_cooldown(
                    "platodoom-colab",
                    reason=err_code,
                    reason_code=err_code,
                    reason_detail=str(exc),
                    terminal_cold_boot=is_term,
                    increment_failure=not already_recorded,
                    paths=eff_paths,
                )
                resume_cmd = _build_improve_resume_command(run_id, fleet, dry_run)
                if logger is not None:
                    logger.warn(
                        f"Step 3 [improve]: Paused cleanly because Colab endpoint became unreachable ({err_code}: {exc}). "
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
                        "error_code": err_code,
                        "terminal_cold_boot": is_term,
                        "cooldown_recorded": True,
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

        raw_notes_text = f"{(agent_response_text or '').strip() or 'No edits warranted.'}\n"
        scrubbed_notes, _ = redact_secrets_strict(raw_notes_text)
        assert_no_unredacted_secrets(scrubbed_notes, artifact_label=f"self_improvement_notes:{run_id}")
        write_atomic(notes_path, scrubbed_notes, mode=0o600)
        sys.stdout.write(f"\n=== Self-Improvement Notes ({run_id}) ===\n{scrubbed_notes}\n")

        # Write-surface guardrail validation
        if is_standalone:
            skills_verdict = verify_worktree_edits(
                repo_key="platodoomSkills",
                worktree_path=skills_worktree,
                base_sha=skills_base_sha,
            )
            mycastle_verdict = {"ok": True, "changed_files": [], "full_patch": "", "violations": []}
        else:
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
            preserved = {"skills_worktree": skills_worktree}
            if not is_standalone:
                preserved["mycastle_worktree"] = mycastle_worktree
            raise GuardrailViolationError(all_violations, preserved)

        all_changed = [*skills_verdict["changed_files"], *mycastle_verdict["changed_files"]]
        proposals_list = _extract_or_synthesize_proposals(
            scrubbed_notes, failed_entries, all_changed, run_id
        )
        proposals_payload_str, _ = redact_secrets_strict(
            json.dumps({"run_id": run_id, "proposals": proposals_list}, indent=2, ensure_ascii=False) + "\n"
        )
        assert_no_unredacted_secrets(proposals_payload_str, artifact_label=f"proposals:{run_id}")
        write_atomic(proposals_path, proposals_payload_str, mode=0o600)

        # Mark reviewed failures, turn failures, and processed human feedback
        if not bool(getattr(opts, "no_watermark", False)):
            reviewed_keys = [
                (run_id, str(fe.get("session_id") or ""), str(fe.get("scorer_name") or ""))
                for fe in failed_entries
                if fe.get("session_id") and fe.get("scorer_name")
            ]
            if reviewed_keys:
                mark_failures_reviewed(run_id, reviewed_keys, paths=eff_paths)
            tfe_ids = [str(ev.get("event_id") or "") for ev in eff_turn_failures if ev.get("event_id")]
            if tfe_ids:
                mark_turn_failures_reviewed(run_id, tfe_ids, paths=eff_paths)
            hf_ids = [str(ev.get("event_id") or "") for ev in eff_human_feedback if ev.get("event_id")]
            if hf_ids:
                mark_human_feedback_processed(hf_ids, run_id, paths=eff_paths)

        if is_standalone:
            from platodoom.rsi.config import RsiRepoSpec

            standalone_skills_spec = RsiRepoSpec(
                key="platodoomSkills",
                dir_name="platodoom-skills",
                local_path=eff_paths.platodoom_skills_dir,
                slug="platodoom-skills",
            )
            repo_work_items = (
                [
                    {
                        "repo": standalone_skills_spec,
                        "worktree_path": skills_worktree,
                        "base_sha": skills_base_sha,
                        "verdict": skills_verdict,
                    }
                ]
                if skills_verdict["changed_files"]
                else []
            )
        else:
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
                "proposals_path": str(proposals_path),
                "pr_urls": [],
                "dry_run_files": [],
                "skipped_zero_failures": False,
                "quota_paused": None,
                "endpoint_paused": None,
            }

        pr_urls: List[str] = []
        dry_run_files: List[str] = []
        is_draft = True  # Always open Draft PRs (never auto-merged)

        if dry_run or is_standalone:
            dry_run_dir = run_dir / "dry-run-prs"
            ensure_dir_cached(dry_run_dir)
            for item in repo_work_items:
                repo = item["repo"]
                verdict = item["verdict"]
                title = _build_batch_pr_title(run_id, repo.dir_name, verdict["changed_files"])
                patch_file = dry_run_dir / f"{repo.dir_name}.patch"
                pr_meta_file = dry_run_dir / f"{repo.dir_name}-pr.json"
                scrubbed_patch, _ = redact_secrets_strict(verdict["full_patch"])
                assert_no_unredacted_secrets(scrubbed_patch, artifact_label=f"improve_patch:{repo.dir_name}")
                pr_meta = {
                    "repo": repo.slug or repo.dir_name,
                    "head": branch_name,
                    "base": "main",
                    "draft": is_draft,
                    "title": title,
                    "bodyPath": str(notes_path),
                    "proposalsPath": str(proposals_path),
                    "changedFiles": [
                        {"relPath": cf["rel_path"], "status": cf["status"]}
                        for cf in verdict["changed_files"]
                    ],
                }
                write_atomic(patch_file, scrubbed_patch, mode=0o600)
                write_atomic_json(pr_meta_file, pr_meta, mode=0o600)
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
            "proposals_path": str(proposals_path),
            "pr_urls": pr_urls,
            "dry_run_files": dry_run_files,
            "skipped_zero_failures": False,
            "quota_paused": None,
            "endpoint_paused": None,
        }
    finally:
        if not preserve_worktrees:
            if skills_provisioned and skills_is_git_wt:
                try:
                    target_repo_p = eff_paths.platodoom_skills_dir if is_standalone else eff_repos.agy_skills.local_path
                    cleanup_worktree(target_repo_p, skills_worktree, branch_name)
                except Exception:
                    pass
            if mycastle_provisioned:
                try:
                    cleanup_worktree(eff_repos.my_castle.local_path, mycastle_worktree, branch_name)
                except Exception:
                    pass
            if file_exists(worktree_root):
                shutil.rmtree(worktree_root, ignore_errors=True)
