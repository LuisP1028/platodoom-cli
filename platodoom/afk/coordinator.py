"""Authoritative Steps 1-6 AFK Factory Turn Coordinator, daemon shutdown & `< 1s` status/preflight.

Shared identically by `platodoom afk on`, `drain`, `run-once`, and `run-spec`:
- Step 1: Disk floor + orphan PGID sweep + due quota-queue drain + Telegram poll + quota gate
- Step 2-3: Zero-LLM trigger scan + Condition C feedback correlation BEFORE dedup + fair selection
- Step 4: Branch sync (remote OR local-only) -> isolated turn worktree -> QUALITY.md anchor ->
  control plane -> hidden holdouts -> Best-of-N polish loop -> verified git stacking
- Step 5: Unconditional `finally` teardown (`-pgid`, MCP turn sessions, checkpoints, turn worktree)
- Step 6: Immediate post-turn FS-023/FS-011 outer-loop RSI hook (skipped on operational interruptions)
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import hashlib
import json
import os
import shutil
import signal as _signal
import stat
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence

from platodoom.afk.blackboard import HarnessBootstrapError
from platodoom.afk.chores import (
    PROPOSE_CHORE_JSON_SCHEMA,
    run_propose_only_chore_turn,
    validate_propose_chore_output,
)
from platodoom.afk.config_schema import (
    SchemaValidationError,
    ensure_default_afk_configs,
    load_and_validate_repos,
    load_and_validate_settings,
)
from platodoom.afk.control_plane import (
    handle_triage_terminal_verdict,
    is_transient_infra_error,
    run_exploratory_qa_turn,
    run_orchestrator_stage,
    run_spec_review_stage,
    run_spec_stage,
    run_triage_stage,
)
from platodoom.afk.event_queue import EventQueue
from platodoom.afk.git_gh import check_gh_auth_detailed, git_get_blob_sha
from platodoom.afk.git_stacking import (
    cleanup_turn_worktree,
    preserve_turn_work_branch,
    provision_turn_worktree,
    resolve_latest_preservable_commit,
    stack_verified_turn_and_update_pr,
    sync_repo_afk_branch_before_turn,
)
from platodoom.afk.gui_runtime import (
    cleanup_orphaned_processes,
    cleanup_turn_runtime_processes,
    sample_process_rss_mib_by_pids,
)
from platodoom.afk.holdout_checklist import generate_dual_checklists
from platodoom.afk.human_questions import (
    escalate_task_to_human,
    get_open_human_questions,
    load_human_questions_store,
    poll_and_process_telegram_updates,
)
from platodoom.afk.llm_runner import (
    PlatodoomRunnerError,
    release_shared_colab_endpoint_managers,
    run_structured_control_plane_turn,
)
from platodoom.afk.onboarding import get_afk_auth_status_summary
from platodoom.afk.outer_loop_hook import (
    check_agy_quota_reserve,
    drain_due_quota_queue,
    read_persisted_agy_usage_cache,
    run_post_turn_rsi_hook,
    trigger_explicit_rsi_review,
)
from platodoom.afk.paths import (
    AFK_ALLOWED_ROLES,
    AfkPaths,
    ensure_afk_layout,
    resolve_afk_paths,
)
from platodoom.afk.polish_loop import (
    cleanup_turn_checkpoints,
    run_satisfaction_polish_loop,
)
from platodoom.afk.process_groups import is_process_group_alive, send_signal_to_group
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    is_pure_agy_configuration,
    is_repo_blocked_by_provider_outage,
    list_waiting_repos_for_provider,
    probe_warm_colab_recovery,
    resolve_effective_provider_config,
)
from platodoom.afk.quality_contract import ensure_repo_quality_contract
from platodoom.afk.satisfaction_judge import (
    assert_worktree_unchanged,
    snapshot_worktree_integrity,
)
from platodoom.afk.schedule import get_launchd_drain_schedule_status
from platodoom.afk.sleep_wake import (
    is_operational_interruption_error,
    throw_if_operational_interruption,
)
from platodoom.afk.state import (
    PidLockContentionError,
    acquire_exclusive_pid_lock,
    find_shipped_judge_turn,
    inspect_pid_lock,
    is_pid_alive,
    load_afk_state,
    load_runtime_pgids,
    mark_spec_completed,
    record_preserved_work_branch,
    record_repo_served,
    record_shipped_judge_turn,
    record_task_attempt,
    update_afk_state,
)
from platodoom.afk.suggestions import (
    get_open_suggestions,
    load_suggestions_store,
    publish_suggestion_card,
)
from platodoom.afk.telegram import (
    format_provider_outage_alert,
    format_provider_recovery_alert,
    resolve_telegram_credentials,
    send_telegram_message,
    verify_telegram_bot,
)
from platodoom.afk.tools.mcp_session import teardown_turn_sessions
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.triggers.index import scan_all_repos, select_next_work_candidate
from platodoom.afk.visual_evidence import detect_playwright_runtime, prune_retention_artifacts
from platodoom.rsi.config import RsiPaths, resolve_rsi_paths
from platodoom.rsi.fs_utils import ensure_dir_cached, generate_run_id, read_json_safe, write_atomic, write_atomic_json
from platodoom.rsi.omp_runner import EndpointUnreachableError, TerminalColdBootError
from platodoom.rsi.state import (
    MAX_QUOTA_QUEUE_ATTEMPTS,
    claim_provider_outage_telegram_alert,
    clear_provider_cooldown,
    get_all_provider_outages,
    get_unreviewed_failure_stats,
    is_provider_in_cooldown,
    load_quota_queue,
    load_watermark,
    record_provider_cooldown,
    record_turn_failure_event,
)
from scripts.provision_colab_serving import (
    ColabColdBootError,
    TERMINAL_COLD_BOOT_ERROR_CODES,
    classify_colab_cold_boot_error,
)

_CONTROL_PLANE_PROMPT_NAMES = (
    "triage.md",
    "spec.md",
    "spec-reviewer.md",
    "orchestrator.md",
    "exploratory-qa.md",
    "holdout-planner.md",
    "satisfaction-judge.md",
    "judge-pairwise.md",
)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def correlate_human_feedback_events(
    events: Sequence[Mapping[str, Any]],
    afk_state: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    """Enriches PR feedback events with correlated shipped Judge/Pairwise session metadata BEFORE dedup."""
    enriched: List[Dict[str, Any]] = []
    for raw_ev in events or ():
        if not isinstance(raw_ev, Mapping):
            continue
        ev = dict(raw_ev)
        repo_id = str(ev.get("repo_id") or "").strip()
        if repo_id:
            matched = find_shipped_judge_turn(
                afk_state,
                repo_id=repo_id,
                pr_number=ev.get("pr_number"),
                diff_ref=ev.get("diff_ref") or ev.get("commit_sha"),
            )
            if isinstance(matched, Mapping):
                ev.setdefault("judge_conversation_ids", list(matched.get("judge_conversation_ids") or ()))
                ev.setdefault("pairwise_conversation_ids", list(matched.get("pairwise_conversation_ids") or ()))
                ev.setdefault("session_ids", list(matched.get("session_ids") or ()))
                ev.setdefault("judge_verdict_path", matched.get("judge_verdict_path"))
                ev.setdefault("judge_evidence_dir", matched.get("judge_evidence_dir"))
                ev.setdefault("winning_round", matched.get("winning_round"))
                ev.setdefault("judge_status", matched.get("judge_status"))
                ev["judge_disagreement"] = bool(str(matched.get("judge_status") or "").upper() == "PASS")
        enriched.append(ev)
    return enriched


def _set_active_turn_state(paths: AfkPaths, active_turn: Optional[Dict[str, Any]]) -> None:
    update_afk_state(
        lambda st: st.__setitem__("active_turn", active_turn),
        state_path=paths.afk_state_path,
    )


def _format_preserved_work_suffix(
    preserved_branch: Optional[str],
    preserved_commit_sha: Optional[str],
) -> str:
    if not preserved_branch or not preserved_commit_sha:
        return ""
    return f"\nPreserved branch: `{preserved_branch}` ({preserved_commit_sha})"


def _notify_telegram_optional(
    settings: Mapping[str, Any],
    text: str,
    *,
    paths: AfkPaths,
    env: Optional[Mapping[str, str]],
) -> None:
    creds = resolve_telegram_credentials(settings, env=env, paths=paths)
    if not (creds.get("enabled") and creds.get("token") and creds.get("chat_id")):
        return
    try:
        send_telegram_message(
            creds["token"],
            creds["chat_id"],
            redact_text(text),
            api_base_url=creds["api_base_url"],
            timeout_sec=5.0,
        )
    except Exception:
        pass


def try_recover_warm_colab_outage(
    *,
    settings: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    active_session: Any = None,
    timeout_sec: float = 1.2,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    notify_telegram: bool = True,
) -> Dict[str, Any]:
    """Single shared warm-reconnect recovery helper for both `coordinator.py` and `appliance.py`.

    Passively probes live warm Colab (`<= 1.5 s`, `0` cold boots, `0` worktrees, `0` run dirs).
    When reachable, evicts stale cached endpoint managers, clears cooldown & cold-boot circuit breaker,
    resets `consecutive_failures = 0`, and emits strictly `1` concise recovery Telegram message.
    """
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)
    if not (cd.get("outage_active") or cd.get("in_cooldown") or cd.get("circuit_breaker_tripped")):
        return {"recovered": False, "probed": False, "cooldown": cd}

    probe = probe_warm_colab_recovery(
        settings,
        repos,
        active_session=active_session,
        timeout_sec=timeout_sec,
        env=env,
    )
    if not probe.get("available"):
        return {"recovered": False, "probed": True, "probe": probe, "cooldown": cd}

    release_shared_colab_endpoint_managers()
    cleared = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)
    recovery_notified = False
    if notify_telegram and (cleared.get("was_outage_active") or cleared.get("was_telegram_notified")):
        msg = format_provider_recovery_alert(
            provider_key="platodoom-colab",
            model_alias=probe.get("model_alias"),
            gpu_tier=probe.get("gpu_tier"),
            via="warm_reconnect",
        )
        _notify_telegram_optional(settings, msg, paths=eff_paths, env=env)
        recovery_notified = True
    return {
        "recovered": True,
        "probed": True,
        "probe": probe,
        "cleared": cleared,
        "recovery_notified": recovery_notified,
    }


def _extract_provider_outage_metadata(exc: BaseException) -> Dict[str, Any]:
    """Walks exception chain (`__cause__` / `__context__`) to classify outage & terminal cold-boot metadata."""
    is_outage = False
    is_terminal = False
    error_code: Optional[str] = None
    already_recorded = False
    reset_at_iso: Optional[str] = None
    is_agy_quota = False
    text_parts: List[str] = []

    visited: set[int] = set()
    cur: Optional[BaseException] = exc
    hops = 0
    while cur is not None and id(cur) not in visited and hops < 8:
        visited.add(id(cur))
        hops += 1
        msg = str(cur)
        if msg:
            text_parts.append(msg)

        if isinstance(cur, TerminalColdBootError):
            is_outage = True
            is_terminal = True
            error_code = cur.error_code
            if cur.recorded_in_state:
                already_recorded = True
        elif isinstance(cur, ColabColdBootError):
            is_outage = True
            c_code = str(cur.error_code or "COLAB_PROVISIONING_ERROR").strip()
            if cur.terminal_cold_boot or c_code.upper() in TERMINAL_COLD_BOOT_ERROR_CODES:
                is_terminal = True
                error_code = c_code
            elif not error_code:
                error_code = c_code
        elif isinstance(cur, EndpointUnreachableError):
            is_outage = True
        elif isinstance(cur, PlatodoomRunnerError):
            if cur.reset_at_iso and not reset_at_iso:
                reset_at_iso = cur.reset_at_iso
            # Local COLAB_VISION_MISMATCH is a transport capability guard breach, NOT a dead server outage
            if cur.is_colab_unavailable or cur.is_quota_exhausted or cur.is_model_mismatch:
                is_outage = True
            if (
                str(cur.code or "").upper() == "AGY_QUOTA_EXHAUSTED"
                or (cur.is_quota_exhausted and not cur.is_colab_unavailable and "agy" in msg.lower())
            ):
                is_agy_quota = True
            if not error_code and cur.code:
                error_code = cur.code

        nxt = cur.__cause__ if cur.__cause__ is not None else cur.__context__
        cur = nxt if isinstance(nxt, BaseException) else None

    combined_text = " | ".join(text_parts)
    if not is_terminal and not is_agy_quota:
        cls = classify_colab_cold_boot_error(combined_text, explicit_error_code=error_code)
        cls_code = str(cls.get("error_code") or "").strip()
        if cls.get("terminal_cold_boot") or cls_code.upper() in TERMINAL_COLD_BOOT_ERROR_CODES:
            is_terminal = True
            is_outage = True
            error_code = cls_code

    return {
        "is_provider_outage": is_outage,
        "is_terminal_cold_boot": is_terminal,
        "error_code": error_code or ("AGY_QUOTA_EXHAUSTED" if is_agy_quota else "COLAB_UNAVAILABLE"),
        "already_recorded": already_recorded,
        "reset_at_iso": reset_at_iso,
        "is_agy_quota": is_agy_quota,
    }


def _format_provider_outage_status_lines(provider_outages: Mapping[str, Any]) -> List[str]:
    lines: List[str] = []
    for pk, info in sorted((provider_outages or {}).items()):
        if not isinstance(info, Mapping):
            continue
        code = str(info.get("reason_code") or info.get("reason") or "OUTAGE")
        fails = int(info.get("consecutive_failures") or 0)
        waiting = list(info.get("waiting_repos") or ())
        wait_part = f" | waiting={','.join(waiting)}" if waiting else ""
        if info.get("circuit_breaker_tripped"):
            lines.append(
                f"  Outage [{pk}] : {code} (failures={fails}) — waiting for warm Colab session (circuit breaker open){wait_part}"
            )
        elif info.get("in_cooldown"):
            wait_s = int(round(float(info.get("wait_sec") or 0.0)))
            nxt = info.get("next_retry_at") or info.get("reset_at_iso") or "unknown"
            lines.append(
                f"  Outage [{pk}] : {code} (failures={fails}) — next probe {nxt} (~{wait_s}s){wait_part}"
            )
        else:
            lines.append(f"  Outage [{pk}] : {code} (failures={fails}){wait_part}")
    return lines


def execute_turn_for_signal(
    *,
    signal: Mapping[str, Any],
    repo: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    settings: Mapping[str, Any],
    afk_state: Optional[Mapping[str, Any]] = None,
    human_feedback_events: Sequence[Mapping[str, Any]] = (),
    pr_lifecycle_events: Sequence[Mapping[str, Any]] = (),
    max_polish_rounds: Optional[int] = None,
    dry_run: bool = False,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes one complete Steps 4-6 autonomous turn for a selected work signal."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    repo_id = str(repo.get("id") or "repo")
    sig_id = str(signal.get("signal_id") or f"sig-{generate_run_id()}")
    source_type = str(signal.get("source_type") or "unknown")
    eff_prov_start = resolve_effective_provider_config(settings, repo)

    # Hard Zero-Churn Pre-run_dir Cooldown & Circuit-Breaker Gate (0 run dirs, 0 worktrees, 0 cold boots)
    block = is_repo_blocked_by_provider_outage(settings, repo, rsi_paths=eff_rsi, env=env)
    if block["blocked"] and block["provider"] == "platodoom-colab":
        rec = try_recover_warm_colab_outage(
            settings=settings,
            repos=repos or (repo,),
            active_session=active_session,
            timeout_sec=1.2,
            paths=eff_paths,
            rsi_paths=eff_rsi,
            env=env,
            notify_telegram=True,
        )
        if rec.get("recovered"):
            block = is_repo_blocked_by_provider_outage(settings, repo, rsi_paths=eff_rsi, env=env)

    if block["blocked"]:
        return {
            "status": "queued",
            "turn_id": None,
            "repo_id": repo_id,
            "signal_id": sig_id,
            "source_type": source_type,
            "run_dir": None,
            "cooldown_active": True,
            "circuit_open": bool(block.get("circuit_breaker_tripped")),
            "provider": block.get("provider"),
            "error_code": block.get("reason_code") or "COLAB_UNAVAILABLE",
            "error": block.get("reason_detail")
            or f"Provider '{block.get('provider')}' is in cooldown/circuit-open",
            "next_retry_at": block.get("next_retry_at"),
            "wait_sec": block.get("wait_sec", 0.0),
            "stacked_result": None,
            "satisfaction_summary": None,
            "escalation": None,
            "rsi_result": None,
            "provider_attribution": [],
            "agent_conversation_ids": [],
            "log_paths": [],
            "blackboard_log_paths": [],
            "platodoom_session_dirs": [],
            "preserved_branch": None,
            "preserved_commit_sha": None,
        }

    pending_recovery_notice = False
    if eff_prov_start["provider_mode"] == "platodoom-colab":
        colab_cd_before = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)
        if colab_cd_before.get("outage_active") or colab_cd_before.get("telegram_notified_at"):
            rec = try_recover_warm_colab_outage(
                settings=settings,
                repos=repos or (repo,),
                active_session=active_session,
                timeout_sec=1.2,
                paths=eff_paths,
                rsi_paths=eff_rsi,
                env=env,
                notify_telegram=True,
            )
            if not rec.get("recovered"):
                pending_recovery_notice = True

    turn_id = generate_run_id()
    run_dir = eff_paths.runs_dir / turn_id
    ensure_dir_cached(run_dir)

    _set_active_turn_state(
        eff_paths,
        {
            "turn_id": turn_id,
            "repo_id": repo_id,
            "signal_id": sig_id,
            "source_type": source_type,
            "started_at": _utc_now_iso(),
            "signal": dict(signal),
        },
    )

    worktree_info: Optional[Dict[str, Any]] = None
    anchor_sha: Optional[str] = None
    turn_run_ids: List[str] = []
    best_ckpt_sha: Optional[str] = None
    turn_result: Dict[str, Any] = {
        "status": "failed",
        "turn_id": turn_id,
        "repo_id": repo_id,
        "signal_id": sig_id,
        "source_type": source_type,
        "run_dir": str(run_dir),
        "stacked_result": None,
        "satisfaction_summary": None,
        "escalation": None,
        "rsi_result": None,
        "provider_attribution": [],
        "agent_conversation_ids": [],
        "log_paths": [],
        "blackboard_log_paths": [],
        "platodoom_session_dirs": [],
        "preserved_branch": None,
        "preserved_commit_sha": None,
        "error": None,
        "error_code": None,
    }
    skip_rsi = False

    def _preserve_work_if_needed(
        *,
        reason: Optional[str] = None,
        error_code: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if turn_result.get("preserved_branch"):
            return {
                "preserved_branch": turn_result["preserved_branch"],
                "preserved_commit_sha": turn_result["preserved_commit_sha"],
            }
        if turn_result.get("stacked_result") is not None:
            return None
        if turn_result.get("status") in (
            "shipped",
            "completed",
            "already_satisfied",
            "proposed",
            "skipped",
            "escalated",
        ):
            return None
        if worktree_info is None:
            return None

        cand = resolve_latest_preservable_commit(
            repo_path=repo["local_path"],
            turn_id=turn_id,
            worktree_path=worktree_info["worktree_path"],
            anchor_sha=anchor_sha,
            preferred_sha=best_ckpt_sha,
            turn_run_ids=turn_run_ids,
        )
        if cand is None:
            return None

        pres = preserve_turn_work_branch(
            repo=repo,
            turn_id=turn_id,
            commit_sha=cand["commit_sha"],
            logger=logger,
        )
        turn_result["preserved_branch"] = pres["preserved_branch"]
        turn_result["preserved_commit_sha"] = pres["preserved_commit_sha"]
        record_preserved_work_branch(
            repo_id,
            turn_id=turn_id,
            branch=pres["preserved_branch"],
            commit_sha=pres["preserved_commit_sha"],
            signal_id=sig_id,
            source_ref=cand.get("source_ref"),
            reason=reason or turn_result.get("error"),
            error_code=error_code or turn_result.get("error_code"),
            pruned_branches=pres.get("pruned_branches") or (),
            state_path=eff_paths.afk_state_path,
        )
        return pres

    try:
        # Step 4a: Branch sync (remote OR local-only) + Isolated worktree + QUALITY.md anchor
        sync_res = sync_repo_afk_branch_before_turn(
            repo,
            settings,
            pr_lifecycle_events=pr_lifecycle_events,
            cancel_event=cancel_event,
            paths=eff_paths,
            logger=logger,
        )
        if sync_res.get("conflict_blocked"):
            turn_result["status"] = "blocked"
            turn_result["error"] = sync_res.get("conflict_reason")
            record_task_attempt(
                sig_id,
                passed=False,
                error=sync_res.get("conflict_reason"),
                blocked=True,
                blocked_reason=sync_res.get("conflict_reason"),
                state_path=eff_paths.afk_state_path,
            )
            return turn_result

        worktree_info = provision_turn_worktree(repo, turn_id, sync_res["base_ref"], paths=eff_paths)
        anchor_sha = str(worktree_info.get("base_sha") or "").strip() or None
        wt_path = Path(worktree_info["worktree_path"])
        quality_contract = ensure_repo_quality_contract(
            wt_path,
            quality_rel_path=str(repo.get("quality_path") or "QUALITY.md"),
            logger=logger,
        )
        anchor_sha = (
            str(quality_contract.get("quality_anchor_sha") or worktree_info.get("base_sha") or "").strip()
            or None
        )

        # Branch A1: Exploratory QA
        if source_type == "exploratory-qa":
            qa_res = run_exploratory_qa_turn(
                repo=repo,
                worktree_path=wt_path,
                run_dir=run_dir,
                turn_id=turn_id,
                settings=settings,
                active_session=active_session,
                cancel_event=cancel_event,
                paths=eff_paths,
                env=env,
                logger=logger,
            )
            if qa_res.get("session_dir"):
                turn_result["platodoom_session_dirs"].append(str(qa_res["session_dir"]))
            published_cards = []
            for finding in [*qa_res.get("confirmed_bugs", ()), *qa_res.get("proposals", ())]:
                pub = publish_suggestion_card(
                    repo,
                    {
                        "title": str(finding.get("summary") or "QA Finding")[:140],
                        "rationale": str(finding.get("suggested_issue_body") or finding.get("summary") or ""),
                        "source": "exploratory-qa",
                        "evidence_paths": list(finding.get("evidence_paths") or ()),
                    },
                    settings,
                    logger=logger,
                    suggestions_path=eff_paths.suggestions_path,
                    env=env,
                )
                published_cards.append(pub.get("suggestion"))
            turn_result["status"] = "proposed"
            turn_result["vision_mode"] = qa_res.get("vision_mode")
            turn_result["pixel_inspection_performed"] = qa_res.get("pixel_inspection_performed")
            turn_result["live_model"] = qa_res.get("live_model")
            turn_result["live_gpu"] = qa_res.get("live_gpu")
            turn_result["qa_result"] = {**qa_res, "published_cards": published_cards}
            return turn_result

        # Branch A2: Propose-Only Chore (read-only)
        sig_meta = signal.get("metadata") if isinstance(signal.get("metadata"), Mapping) else {}
        if source_type == "propose-chore" or (source_type == "custom-chore" and sig_meta.get("chore_mode") == "propose_only"):
            chore = sig_meta.get("chore") or {
                "id": sig_meta.get("chore_id") or "chore",
                "instruction": sig_meta.get("chore_instruction") or signal.get("summary") or "",
                "mode": "propose_only",
            }

            @contextlib.contextmanager
            def _ro_guard(path_arg: Path) -> Iterator[None]:
                snap = snapshot_worktree_integrity(path_arg)
                try:
                    yield
                finally:
                    assert_worktree_unchanged(path_arg, snap, label=f"propose-chore:{chore.get('id')}")

            def _chore_llm(*, prompt: str, json_schema: Dict[str, Any], cwd: Path, **kw: Any) -> Dict[str, Any]:
                del kw
                r = run_structured_control_plane_turn(
                    prompt=prompt,
                    model="gemini-4-neon-high",
                    role="triage",
                    settings=settings,
                    repo=repo,
                    schema_obj=json_schema or PROPOSE_CHORE_JSON_SCHEMA,
                    validate_fn=validate_propose_chore_output,
                    add_dirs=(cwd, run_dir),
                    cwd=cwd,
                    run_dir=run_dir,
                    allowed_mcp_servers=(),
                    read_only=True,
                    deny_shell=True,
                    fail_on_read_only_violation=True,
                    cancel_event=cancel_event,
                    active_session=active_session,
                    env=env,
                    logger=logger,
                    label=f"propose-chore-{chore.get('id', 'chore')}",
                )
                if r.get("session_dir"):
                    turn_result["platodoom_session_dirs"].append(str(r["session_dir"]))
                return r["parsed"]

            ch_res = run_propose_only_chore_turn(
                repo=repo,
                chore=chore,
                event_meta=sig_meta,
                worktree_path=wt_path,
                run_dir=run_dir,
                turn_id=turn_id,
                settings=settings,
                structured_llm_runner=_chore_llm,
                worktree_integrity_guard=_ro_guard,
                logger=logger,
                suggestions_path=eff_paths.suggestions_path,
                env=env,
            )
            turn_result["status"] = "proposed"
            turn_result["chore_result"] = ch_res
            return turn_result

        # Branch B1 (human-spec -> spec-reviewer) OR Branch B2 (everything else -> triage -> optional spec)
        triage_verdict: Dict[str, Any] = {}
        triage_verdict_path = run_dir / "triage-verdict.json"
        seed_path: Optional[str] = None
        spec_rel_path: Optional[str] = None
        spec_content_hash: Optional[str] = None

        if source_type == "human-spec":
            spec_rel_path = str(sig_meta.get("spec_path") or (signal.get("raw_evidence_paths") or [""])[0]).strip()
            abs_spec = Path(spec_rel_path) if os.path.isabs(spec_rel_path) else (wt_path / spec_rel_path)
            orig_text = abs_spec.read_text(encoding="utf-8", errors="replace") if abs_spec.is_file() else str(signal.get("summary") or "")
            spec_content_hash = str(sig_meta.get("spec_content_hash") or hashlib.sha256(orig_text.encode("utf-8")).hexdigest()[:16])

            sr = run_spec_review_stage(
                signal=signal,
                repo=repo,
                worktree_path=wt_path,
                run_dir=run_dir,
                turn_id=turn_id,
                original_spec_text=orig_text,
                spec_rel_path=spec_rel_path,
                is_revision=bool(sig_meta.get("is_revision")),
                quality_contract=quality_contract,
                settings=settings,
                active_session=active_session,
                cancel_event=cancel_event,
                paths=eff_paths,
                env=env,
                logger=logger,
            )
            if sr.get("session_dir"):
                turn_result["platodoom_session_dirs"].append(str(sr["session_dir"]))
            if sr.get("provider"):
                turn_result["provider_attribution"].append(
                    {"stage": "spec-reviewer", "role": "spec-reviewer", "provider": sr["provider"], "model_used": sr.get("model_used")}
                )
            sr_verdict = sr["verdict"]
            if sr_verdict["outcome"] == "already-satisfied":
                mark_spec_completed(
                    repo_id,
                    spec_rel_path,
                    content_hash=spec_content_hash,
                    turn_id=turn_id,
                    outcome="already-satisfied",
                    state_path=eff_paths.afk_state_path,
                )
                turn_result["status"] = "already_satisfied"
                return turn_result
            if sr_verdict["outcome"] == "ask-human":
                qs = sr_verdict.get("questions") or []
                q_text = "\n".join(f"- {q['question']}" for q in qs) or sr_verdict["summary"]
                esc = escalate_task_to_human(
                    repo=repo,
                    signal=signal,
                    settings=settings,
                    source_stage="spec-reviewer",
                    title=f"Spec clarification ({spec_rel_path})",
                    question_text=q_text,
                    spec_path=spec_rel_path,
                    spec_content_hash=spec_content_hash,
                    run_dir=str(run_dir),
                    logger=logger,
                    questions_path=eff_paths.human_questions_path,
                    env=env,
                )
                turn_result["status"] = "escalated"
                turn_result["escalation"] = esc
                return turn_result

            seed_path = sr["seed_path"]
            triage_verdict = {
                "verdict": "run-afk",
                "task_category": "feature-milestone",
                "verified_evidence": sr_verdict.get("verified_evidence") or [],
                "task_brief": {
                    "title": f"Spec: {spec_rel_path}",
                    "summary": sr_verdict["summary"],
                    "acceptance_criteria": (sr_verdict.get("verification_plan") or {}).get("expected_outputs") or ["Satisfy spec"],
                    "verification_target": (sr_verdict.get("verification_plan") or {}).get("target") or str(repo.get("interface_type") or "cli"),
                },
                "allow_test_modification": bool(sr_verdict.get("allow_test_modification")),
                "human_note": None,
            }
            write_atomic_json(triage_verdict_path, triage_verdict, fsync_dir=False, mode=0o600)
        else:
            tr = run_triage_stage(
                signal=signal,
                repo=repo,
                worktree_path=wt_path,
                run_dir=run_dir,
                turn_id=turn_id,
                quality_contract=quality_contract,
                settings=settings,
                active_session=active_session,
                cancel_event=cancel_event,
                paths=eff_paths,
                env=env,
                logger=logger,
            )
            if tr.get("session_dir"):
                turn_result["platodoom_session_dirs"].append(str(tr["session_dir"]))
            if tr.get("provider"):
                turn_result["provider_attribution"].append(
                    {"stage": "triage", "role": "triage", "provider": tr["provider"], "model_used": tr.get("model_used")}
                )
            triage_verdict = tr["verdict"]
            triage_verdict_path = Path(tr["verdict_path"])

            if triage_verdict["verdict"] in ("ignore", "ask-human", "propose-feature"):
                term = handle_triage_terminal_verdict(
                    verdict=triage_verdict,
                    signal=signal,
                    repo=repo,
                    settings=settings,
                    run_dir=run_dir,
                    paths=eff_paths,
                    env=env,
                    logger=logger,
                )
                turn_result["status"] = "skipped" if term["action"] == "ignore" else ("escalated" if term["action"] == "ask-human" else "proposed")
                turn_result["escalation"] = term
                return turn_result

            if triage_verdict["verdict"] == "needs-spec":
                sp = run_spec_stage(
                    signal=signal,
                    triage=triage_verdict,
                    triage_verdict_path=triage_verdict_path,
                    repo=repo,
                    worktree_path=wt_path,
                    run_dir=run_dir,
                    turn_id=turn_id,
                    quality_contract=quality_contract,
                    settings=settings,
                    active_session=active_session,
                    cancel_event=cancel_event,
                    paths=eff_paths,
                    env=env,
                    logger=logger,
                )
                seed_path = sp["spec_path"]
                if sp.get("session_dir"):
                    turn_result["platodoom_session_dirs"].append(str(sp["session_dir"]))
            else:
                vis_dir = run_dir / "visible-seeds"
                ensure_dir_cached(vis_dir)
                brief = triage_verdict.get("task_brief") or {}
                seed_file = vis_dir / "triage-seed.md"
                write_atomic(
                    seed_file,
                    f"# {brief.get('title') or signal.get('summary') or turn_id}\n\n"
                    f"{brief.get('summary') or ''}\n\n"
                    "## Acceptance Criteria\n"
                    + "\n".join(f"- {c}" for c in (brief.get("acceptance_criteria") or ()))
                    + "\n",
                    mode=0o600,
                )
                seed_path = str(seed_file)

        # Step 4c: Hidden out-of-repo holdouts + initial Orchestrator RunConfig (NEVER receives holdout_path!)
        dual = generate_dual_checklists(
            repo=repo,
            signal=signal,
            triage=triage_verdict,
            spec_path=seed_path,
            quality_contract=quality_contract,
            worktree_path=wt_path,
            run_dir=run_dir,
            turn_id=turn_id,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        if dual.get("session_dir"):
            turn_result["platodoom_session_dirs"].append(str(dual["session_dir"]))

        orch = run_orchestrator_stage(
            signal=signal,
            repo=repo,
            worktree_path=wt_path,
            run_dir=run_dir,
            turn_id=turn_id,
            seed_path=seed_path,
            visible_checklist_path=dual["visible_checklist_path"],
            triage_verdict_path=triage_verdict_path,
            quality_contract=quality_contract,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        if orch.get("session_dir"):
            turn_result["platodoom_session_dirs"].append(str(orch["session_dir"]))
        if orch.get("provider"):
            turn_result["provider_attribution"].append(
                {"stage": "orchestrator", "role": "orchestrator", "provider": orch["provider"], "model_used": orch.get("model_used")}
            )

        # Step 4d: Best-of-N Satisfaction Polish Loop
        polish_res = run_satisfaction_polish_loop(
            repo=repo,
            signal=signal,
            triage=triage_verdict,
            triage_verdict_path=triage_verdict_path,
            worktree_path=wt_path,
            quality_contract=quality_contract,
            base_seed_path=seed_path,
            visible_checklist_path=dual["visible_checklist_path"],
            holdout_path=dual["holdout_path"],
            initial_orchestrator=orch,
            run_dir=run_dir,
            turn_id=turn_id,
            max_polish_rounds=max_polish_rounds,
            settings=settings,
            active_session=active_session,
            cancel_event=cancel_event,
            task_runner=task_runner,
            paths=eff_paths,
            env=env,
            logger=logger,
        )
        sat_sum = polish_res.get("satisfaction_summary") or {}
        turn_result["satisfaction_summary"] = sat_sum
        turn_result["vision_mode"] = sat_sum.get("vision_mode")
        turn_result["pixel_inspection_performed"] = sat_sum.get("pixel_inspection_performed")
        turn_result["live_model"] = sat_sum.get("live_model")
        turn_result["live_gpu"] = sat_sum.get("live_gpu")
        turn_result["agent_conversation_ids"].extend(polish_res.get("agent_conversation_ids") or ())
        turn_result["agent_conversation_ids"].extend(polish_res.get("judge_conversation_ids") or ())
        turn_result["agent_conversation_ids"].extend(polish_res.get("pairwise_conversation_ids") or ())
        turn_result["log_paths"].extend(polish_res.get("log_paths") or ())
        turn_result["blackboard_log_paths"].extend(polish_res.get("blackboard_log_paths") or ())
        turn_result["platodoom_session_dirs"].extend(polish_res.get("platodoom_session_dirs") or ())
        turn_result["provider_attribution"].extend(polish_res.get("provider_attribution") or ())
        turn_result["polish_result"] = polish_res

        turn_run_ids = list(polish_res.get("turn_run_ids") or ())
        best_ckpt = polish_res.get("best_checkpoint")
        best_ckpt_sha = (
            str(best_ckpt["commit_sha"])
            if isinstance(best_ckpt, Mapping) and best_ckpt.get("commit_sha")
            else (str(polish_res.get("latest_verified_commit_sha") or "").strip() or None)
        )
        if polish_res["status"] == "passed" and best_ckpt is not None and not dry_run:
            # Step 4e: Verified Stacking onto `afk_branch` (NEVER touches `main`!)
            stk = stack_verified_turn_and_update_pr(
                repo=repo,
                worktree_path=wt_path,
                source_commit_sha=best_ckpt["commit_sha"],
                turn_id=turn_id,
                signal=signal,
                triage=triage_verdict,
                visual_bundle=(best_ckpt.get("stage_b_result") or {}).get("visual_bundle"),
                satisfaction_summary=polish_res["satisfaction_summary"],
                settings=settings,
                run_dir=run_dir,
                turn_run_ids=turn_run_ids,
                paths=eff_paths,
                logger=logger,
            )
            turn_result["stacked_result"] = stk
            turn_result["status"] = "shipped"

            record_task_attempt(sig_id, passed=True, state_path=eff_paths.afk_state_path)
            record_repo_served(
                repo_id,
                priority_tier=int(signal.get("priority_tier") or 1),
                active_repo_ids=[str(r.get("id")) for r in repos if isinstance(r, Mapping) and r.get("id")],
                state_path=eff_paths.afk_state_path,
            )
            if spec_rel_path and spec_content_hash:
                mark_spec_completed(
                    repo_id,
                    spec_rel_path,
                    content_hash=spec_content_hash,
                    turn_id=turn_id,
                    outcome="stacked",
                    pr_url=stk.get("pr_url"),
                    commit_sha=stk.get("stacked_sha"),
                    state_path=eff_paths.afk_state_path,
                )
            record_shipped_judge_turn(
                repo_id,
                {
                    "turn_id": turn_id,
                    "pr_number": stk.get("pr_number"),
                    "pr_url": stk.get("pr_url"),
                    "stacked_sha": stk.get("stacked_sha"),
                    "judge_conversation_ids": list(polish_res.get("judge_conversation_ids") or ()),
                    "pairwise_conversation_ids": list(polish_res.get("pairwise_conversation_ids") or ()),
                    "session_ids": list(turn_result["agent_conversation_ids"]),
                    "judge_verdict_path": best_ckpt.get("verdict_path"),
                    "judge_evidence_dir": best_ckpt.get("evidence_dir"),
                    "winning_round": best_ckpt.get("round_num"),
                    "total_rounds": sat_sum.get("total_rounds_run") or sat_sum.get("rounds_executed"),
                    "judge_status": sat_sum.get("final_status"),
                    "vision_mode": sat_sum.get("vision_mode"),
                    "pixel_inspection_performed": sat_sum.get("pixel_inspection_performed"),
                    "live_model": sat_sum.get("live_model"),
                    "live_gpu": sat_sum.get("live_gpu"),
                },
                state_path=eff_paths.afk_state_path,
            )
            vision_note = ""
            if sat_sum.get("vision_mode") == "text_only_live_evidence":
                model_part = f" | model={sat_sum['live_model']}" if sat_sum.get("live_model") else ""
                gpu_part = f" ({sat_sum['live_gpu']})" if sat_sum.get("live_gpu") else ""
                vision_note = (
                    f"\nVision: text_only_live_evidence "
                    f"(pixel_inspection_performed=false{model_part}{gpu_part})"
                )
            _notify_telegram_optional(
                settings,
                f"✓ Shipped `{repo_id}` ({turn_id}) -> `{stk['stacked_branch']}@{stk['stacked_sha'][:8]}` "
                f"[status={sat_sum.get('final_status')}]"
                + (f"\nPR: {stk['pr_url']}" if stk.get("pr_url") else " (local-only)")
                + vision_note,
                paths=eff_paths,
                env=env,
            )
        elif dry_run and polish_res["status"] == "passed" and best_ckpt is not None:
            turn_result["status"] = "completed"
        else:
            turn_result["status"] = "blocked"
            turn_result["error_code"] = "POLISH_ROUNDS_EXHAUSTED"
            turn_result["error"] = (
                polish_res.get("escalation_note")
                or polish_res.get("last_failure")
                or "No passing checkpoint"
            )
            _preserve_work_if_needed(
                reason=turn_result["error"],
                error_code="POLISH_ROUNDS_EXHAUSTED",
            )
            record_task_attempt(
                sig_id,
                passed=False,
                error=turn_result["error"],
                blocked=bool(polish_res.get("escalation_note")),
                blocked_reason=polish_res.get("escalation_note"),
                preserved_branch=turn_result["preserved_branch"],
                preserved_commit_sha=turn_result["preserved_commit_sha"],
                state_path=eff_paths.afk_state_path,
            )
            _notify_telegram_optional(
                settings,
                f"⚠ Blocked `{repo_id}` turn `{turn_id}` (POLISH_ROUNDS_EXHAUSTED): {turn_result['error']}"
                + _format_preserved_work_suffix(
                    turn_result["preserved_branch"], turn_result["preserved_commit_sha"]
                ),
                paths=eff_paths,
                env=env,
            )
    except HarnessBootstrapError as err:
        turn_result["status"] = "failed"
        turn_result["error"] = str(err)
        turn_result["error_code"] = err.code
        _preserve_work_if_needed(reason=str(err), error_code=err.code)
        record_task_attempt(
            sig_id,
            passed=False,
            error=str(err),
            preserved_branch=turn_result["preserved_branch"],
            preserved_commit_sha=turn_result["preserved_commit_sha"],
            state_path=eff_paths.afk_state_path,
        )
        _notify_telegram_optional(
            settings,
            f"✗ Failed `{repo_id}` turn `{turn_id}` ({err.code}): {err}"
            + _format_preserved_work_suffix(
                turn_result["preserved_branch"], turn_result["preserved_commit_sha"]
            ),
            paths=eff_paths,
            env=env,
        )
        raise
    except (PlatodoomRunnerError, TerminalColdBootError, ColabColdBootError, EndpointUnreachableError) as err:
        eff_prov = resolve_effective_provider_config(settings, repo)
        meta = _extract_provider_outage_metadata(err)
        eff_code = meta["error_code"]
        is_terminal = bool(meta["is_terminal_cold_boot"])
        provider_key = "agy-gemini" if meta["is_agy_quota"] else "platodoom-colab"
        is_queueable_outage = bool(meta["is_provider_outage"] or is_terminal)

        if is_queueable_outage:
            _preserve_work_if_needed(reason=str(err), error_code=eff_code)
            if provider_key == "platodoom-colab":
                release_shared_colab_endpoint_managers()
            waiting_repos = list_waiting_repos_for_provider(
                settings,
                repos or (repo,),
                provider_key,
                include_repo_id=repo_id,
            )
            qq_doc = record_provider_cooldown(
                provider_key,
                reset_at_iso=meta["reset_at_iso"],
                cooldown_sec=None,
                reason=eff_code,
                reason_code=eff_code,
                reason_detail=str(err),
                terminal_cold_boot=is_terminal,
                waiting_repos=waiting_repos,
                increment_failure=not meta["already_recorded"],
                paths=eff_rsi,
            )
            cd_rec = (qq_doc.get("provider_cooldowns") or {}).get(provider_key) or {}
            try:
                record_turn_failure_event(
                    {
                        "event_id": f"tfe-{turn_id}",
                        "turn_id": turn_id,
                        "repo_id": repo_id,
                        "signal_id": sig_id,
                        "failure_category": "queued" if eff_prov["failover_policy"] == "queue" else "failed",
                        "error_code": eff_code,
                        "summary": str(err),
                        "session_ids": [],
                        "is_infra_outage": True,
                        "has_transcripts": False,
                        "outage_episode_id": cd_rec.get("first_failed_at"),
                    },
                    paths=eff_rsi,
                )
            except Exception:
                pass

            creds = resolve_telegram_credentials(settings, env=env, paths=eff_paths)
            if creds.get("enabled") and creds.get("token") and creds.get("chat_id"):
                claim = claim_provider_outage_telegram_alert(
                    provider_key,
                    waiting_repos=waiting_repos,
                    paths=eff_rsi,
                )
                if claim.get("should_notify"):
                    outage_rec = claim.get("outage") or cd_rec
                    alert_text = format_provider_outage_alert(
                        provider_key=provider_key,
                        reason_code=eff_code,
                        reason_detail=str(err),
                        waiting_repos=outage_rec.get("waiting_repos") or waiting_repos,
                        terminal_cold_boot=is_terminal or bool(cd_rec.get("circuit_breaker_tripped")),
                        next_retry_at=cd_rec.get("next_retry_at"),
                        preserved_branch=turn_result.get("preserved_branch"),
                        preserved_commit_sha=turn_result.get("preserved_commit_sha"),
                    )
                    _notify_telegram_optional(settings, alert_text, paths=eff_paths, env=env)

            if eff_prov["failover_policy"] == "queue":
                skip_rsi = True
                turn_result["status"] = "queued"
                turn_result["error"] = str(err)
                turn_result["error_code"] = eff_code
                turn_result["circuit_open"] = bool(is_terminal or cd_rec.get("circuit_breaker_tripped"))
                turn_result["next_retry_at"] = cd_rec.get("next_retry_at")
                return turn_result

        turn_result["status"] = "failed"
        turn_result["error"] = str(err)
        turn_result["error_code"] = eff_code
        _preserve_work_if_needed(reason=str(err), error_code=eff_code)
        if not is_queueable_outage and turn_result["preserved_branch"]:
            _notify_telegram_optional(
                settings,
                f"✗ Failed `{repo_id}` turn `{turn_id}` ({eff_code}): {err}"
                + _format_preserved_work_suffix(
                    turn_result["preserved_branch"], turn_result["preserved_commit_sha"]
                ),
                paths=eff_paths,
                env=env,
            )
        raise
    except Exception as exc:
        exc_code = getattr(exc, "code", None)
        if is_operational_interruption_error(exc, cancel_event) or is_transient_infra_error(exc):
            skip_rsi = True
            turn_result["status"] = "interrupted"
            turn_result["error"] = str(exc)
            turn_result["error_code"] = str(exc_code) if exc_code else None
            _preserve_work_if_needed(reason=str(exc), error_code=turn_result["error_code"])
            if turn_result["preserved_branch"]:
                _notify_telegram_optional(
                    settings,
                    f"⏸ Interrupted `{repo_id}` turn `{turn_id}`: {exc}"
                    + _format_preserved_work_suffix(
                        turn_result["preserved_branch"], turn_result["preserved_commit_sha"]
                    ),
                    paths=eff_paths,
                    env=env,
                )
            raise
        turn_result["status"] = "failed"
        turn_result["error"] = str(exc)
        turn_result["error_code"] = str(exc_code) if exc_code else None
        _preserve_work_if_needed(reason=str(exc), error_code=turn_result["error_code"])
        record_task_attempt(
            sig_id,
            passed=False,
            error=str(exc),
            preserved_branch=turn_result["preserved_branch"],
            preserved_commit_sha=turn_result["preserved_commit_sha"],
            state_path=eff_paths.afk_state_path,
        )
        if turn_result["preserved_branch"]:
            _notify_telegram_optional(
                settings,
                f"✗ Failed `{repo_id}` turn `{turn_id}`: {exc}"
                + _format_preserved_work_suffix(
                    turn_result["preserved_branch"], turn_result["preserved_commit_sha"]
                ),
                paths=eff_paths,
                env=env,
            )
        raise
    finally:
        # Step 5a: Idempotent pre-teardown safety net preserving verified work BEFORE ephemeral cleanup
        try:
            _preserve_work_if_needed(
                reason=turn_result.get("error"),
                error_code=turn_result.get("error_code"),
            )
        except Exception as pres_exc:
            if logger is not None and hasattr(logger, "warn"):
                logger.warn(f"[coordinator] Pre-teardown work preservation warning: {pres_exc}")

        # Step 5: Unconditional cleanup (0 stray PIDs, 0 lingering worktrees, 0 leftover checkpoint refs)
        try:
            teardown_turn_sessions(
                turn_id=turn_id,
                turn_state_path=run_dir / "tools-turn-state.json",
                pids_path=eff_paths.afk_runtime_pids_path,
                env=env,
                paths=eff_paths,
            )
        except Exception:
            pass
        try:
            cleanup_turn_runtime_processes(turn_id, paths=eff_paths)
        except Exception:
            pass
        try:
            cleanup_turn_checkpoints(repo["local_path"], turn_id)
        except Exception:
            pass
        if worktree_info is not None:
            try:
                cleanup_turn_worktree(repo, worktree_info["worktree_path"], worktree_info.get("turn_branch"))
            except Exception:
                pass
        try:
            _set_active_turn_state(eff_paths, None)
        except Exception:
            pass

        # Step 6: Automatic post-turn outer-loop RSI hook (skipped on operational interruptions / queued)
        if not skip_rsi and not (cancel_event is not None and cancel_event.is_set()):
            try:
                corr_hf = correlate_human_feedback_events(
                    human_feedback_events,
                    afk_state or load_afk_state(eff_paths.afk_state_path),
                )
                rsi_res = run_post_turn_rsi_hook(
                    turn_result=turn_result,
                    repo=repo,
                    settings=settings,
                    enrolled_repos=repos,
                    human_feedback_events=corr_hf,
                    dry_run=dry_run or None,
                    active_session=active_session,
                    logger=logger,
                    cancel_event=cancel_event,
                    rsi_paths=eff_rsi,
                    afk_paths=eff_paths,
                    env=env,
                )
                turn_result["rsi_result"] = rsi_res
            except (NameError, TypeError, AttributeError, ImportError, SyntaxError):
                raise
            except Exception as rsi_exc:
                turn_result["rsi_error"] = str(rsi_exc)
                if logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[coordinator] Post-turn RSI hook warning: {rsi_exc}")

    if pending_recovery_notice and turn_result.get("status") in (
        "shipped",
        "completed",
        "already_satisfied",
        "proposed",
        "skipped",
        "escalated",
    ):
        try:
            cleared = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)
            if cleared.get("was_outage_active") or cleared.get("was_telegram_notified"):
                model_hint = eff_prov_start.get("platodoom_model")
                for attr in turn_result.get("provider_attribution") or ():
                    if isinstance(attr, Mapping) and attr.get("provider") == "platodoom-colab" and attr.get("model_used"):
                        model_hint = str(attr["model_used"])
                        break
                _notify_telegram_optional(
                    settings,
                    format_provider_recovery_alert(
                        provider_key="platodoom-colab",
                        model_alias=model_hint,
                        via="guarded_retry",
                    ),
                    paths=eff_paths,
                    env=env,
                )
        except Exception:
            pass

    return turn_result


def run_afk_cycle(
    *,
    target_repo_id: Optional[str] = None,
    max_polish_rounds: Optional[int] = None,
    dry_run: bool = False,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes one complete Steps 1-6 scheduling cycle (disk, orphans, quota, triggers, 1 turn)."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    settings, repos_doc = ensure_default_afk_configs(eff_paths)
    repos = list(repos_doc.get("repos") or [])
    if target_repo_id:
        repos = [r for r in repos if r.get("id") == target_repo_id]
        if not repos:
            raise KeyError(f"Enrolled repo '{target_repo_id}' not found")

    # Step 1: Disk headroom + orphan sweep + retention prune + due quota drain + Telegram poll
    min_free = float((settings.get("retention") or {}).get("min_free_disk_gib") or 10.0)
    free_gib = shutil.disk_usage(eff_paths.afk_home).free / (1024**3)
    if free_gib < min_free:
        return {"status": "disk_low", "free_gib": round(free_gib, 2), "min_free_gib": min_free}

    cleanup_orphaned_processes(only_dead_owners=True, paths=eff_paths)
    prune_retention_artifacts(settings, paths=eff_paths, logger=logger)
    drain_due_quota_queue(settings, active_session=active_session, logger=logger, cancel_event=cancel_event, rsi_paths=eff_rsi, afk_paths=eff_paths, env=env)

    creds = resolve_telegram_credentials(settings, env=env, paths=eff_paths)
    if creds.get("enabled") and creds.get("token") and creds.get("chat_id"):
        try:
            poll_res = poll_and_process_telegram_updates(
                settings=settings,
                repos=repos,
                timeout_seconds=0,
                questions_path=eff_paths.human_questions_path,
                suggestions_path=eff_paths.suggestions_path,
                state_path=eff_paths.afk_state_path,
                repos_path=eff_paths.repos_path,
                settings_path=eff_paths.settings_path,
                queue_path=eff_paths.event_queue_path,
                rsi_paths=eff_rsi,
                env=env,
            )
            if poll_res.get("config_updated") or any(
                isinstance(o, Mapping) and o.get("handled_as") in ("resume", "provider")
                for o in (poll_res.get("outcomes") or ())
            ):
                settings, repos_doc = ensure_default_afk_configs(eff_paths)
                repos = list(repos_doc.get("repos") or [])
                if target_repo_id:
                    repos = [r for r in repos if r.get("id") == target_repo_id]
        except Exception:
            pass

    state = load_afk_state(eff_paths.afk_state_path)
    if state.get("factory_paused"):
        return {"status": "paused"}

    # Fast passive warm-reconnect check before dispatching queued or discovered work
    try_recover_warm_colab_outage(
        settings=settings,
        repos=repos,
        active_session=active_session,
        timeout_sec=1.2,
        paths=eff_paths,
        rsi_paths=eff_rsi,
        env=env,
        notify_telegram=True,
    )

    repo_by_id = {str(r["id"]): r for r in repos if isinstance(r, Mapping) and r.get("id")}

    def _can_dispatch_queue_item(item: Mapping[str, Any]) -> bool:
        kind = str(item.get("kind") or "")
        if kind in ("explicit_rsi", "rsi_review"):
            return not is_repo_blocked_by_provider_outage(
                settings, None, rsi_paths=eff_rsi, env=env
            )["blocked"]
        if kind in ("work_signal", "propose_chore"):
            sig_obj = item.get("signal") if isinstance(item.get("signal"), Mapping) else {}
            rid = item.get("repo_id") or sig_obj.get("repo_id")
            repo_m = repo_by_id.get(str(rid)) if rid else None
            return not is_repo_blocked_by_provider_outage(
                settings, repo_m, rsi_paths=eff_rsi, env=env
            )["blocked"]
        return True

    # Check EventQueue first for high-priority Telegram / webhook signals (non-destructive cooldown gate!)
    eq = EventQueue(queue_path=eff_paths.event_queue_path, state_path=eff_paths.afk_state_path)
    queued_item = eq.pop_next(
        paused=bool(state.get("factory_paused")),
        repos=repos,
        afk_state=state,
        target_repo_id=target_repo_id,
        can_dispatch=_can_dispatch_queue_item,
    )
    if queued_item and queued_item.get("kind") in ("explicit_rsi", "rsi_review"):
        rsi_res = trigger_explicit_rsi_review(
            queued_item.get("payload") or {},
            settings,
            dry_run=dry_run or None,
            active_session=active_session,
            logger=logger,
            cancel_event=cancel_event,
            rsi_paths=eff_rsi,
            afk_paths=eff_paths,
            env=env,
        )
        return {"status": "rsi_reviewed", "rsi_result": rsi_res}
    if queued_item and queued_item.get("kind") == "work_signal" and isinstance(queued_item.get("signal"), Mapping):
        sig = queued_item["signal"]
        repo_match = next((r for r in repos if r.get("id") == sig.get("repo_id")), None)
        if repo_match is not None and repo_match.get("mode") != "paused":
            turn_res = execute_turn_for_signal(
                signal=sig,
                repo=repo_match,
                repos=repos,
                settings=settings,
                afk_state=state,
                max_polish_rounds=max_polish_rounds,
                dry_run=dry_run,
                active_session=active_session,
                cancel_event=cancel_event,
                task_runner=task_runner,
                paths=eff_paths,
                rsi_paths=eff_rsi,
                env=env,
                logger=logger,
            )
            if isinstance(turn_res, Mapping) and turn_res.get("status") == "queued":
                eq.requeue_front(queued_item)
            return turn_res

    non_paused_repos = [r for r in repos if isinstance(r, Mapping) and r.get("mode") != "paused"]
    eligible_repos = [
        r
        for r in non_paused_repos
        if not is_repo_blocked_by_provider_outage(settings, r, rsi_paths=eff_rsi, env=env)["blocked"]
    ]
    if non_paused_repos and not eligible_repos:
        return {
            "status": "quota_paused",
            "cooldown_active": True,
            "provider_outages": get_all_provider_outages(only_active=True, paths=eff_rsi),
        }

    # Global quota check ONLY when no per-repo eligible override can run independently
    if not eligible_repos:
        quota = check_agy_quota_reserve(settings, cancel_event=cancel_event, paths=eff_paths, rsi_paths=eff_rsi, env=env)
        if quota["reserve_reached"]:
            return {"status": "quota_paused", "quota": quota}

    # Step 2-3: Zero-LLM trigger scan (strictly unblocked repos) + feedback correlation + fair selection
    scan = scan_all_repos(
        eligible_repos,
        settings,
        state,
        logger=logger,
        state_path=eff_paths.afk_state_path,
        questions_path=eff_paths.human_questions_path,
        paths=eff_paths,
        gh_bin=eff_paths.gh_bin,
    )
    hf_events = correlate_human_feedback_events(scan.get("human_feedback_events") or (), state)
    pick = select_next_work_candidate(scan.get("signals") or (), eligible_repos, state)
    chosen_sig = pick.get("candidate") or pick.get("signal")
    if not chosen_sig:
        if hf_events:
            run_post_turn_rsi_hook(
                turn_result={"turn_id": generate_run_id(), "status": "no_work"},
                repo=repos[0] if repos else {"id": "none", "local_path": str(eff_paths.afk_home)},
                settings=settings,
                enrolled_repos=repos,
                human_feedback_events=hf_events,
                dry_run=dry_run or None,
                active_session=active_session,
                logger=logger,
                cancel_event=cancel_event,
                rsi_paths=eff_rsi,
                afk_paths=eff_paths,
                env=env,
            )
        return {"status": "no_work", "scanned_signals": len(scan.get("signals") or ())}

    repo_match = next((r for r in repos if r.get("id") == chosen_sig.get("repo_id")), None)
    if repo_match is None:
        return {"status": "no_work", "reason": "selected repo not enrolled"}

    return execute_turn_for_signal(
        signal=chosen_sig,
        repo=repo_match,
        repos=repos,
        settings=settings,
        afk_state=state,
        human_feedback_events=hf_events,
        pr_lifecycle_events=scan.get("pr_lifecycle_events") or (),
        max_polish_rounds=max_polish_rounds,
        dry_run=dry_run,
        active_session=active_session,
        cancel_event=cancel_event,
        task_runner=task_runner,
        paths=eff_paths,
        rsi_paths=eff_rsi,
        env=env,
        logger=logger,
    )


def run_single_spec_turn(
    repo_id: str,
    spec_path: Path | str,
    *,
    max_polish_rounds: Optional[int] = None,
    force: bool = False,
    dry_run: bool = False,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes an explicit human specification file immediately under exclusive `afk.lock`."""
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    settings, repos_doc = ensure_default_afk_configs(eff_paths)
    repos = list(repos_doc.get("repos") or [])
    repo = next((r for r in repos if r.get("id") == repo_id), None)
    if repo is None:
        raise KeyError(f"Enrolled repo '{repo_id}' not found in {eff_paths.repos_path}")
    if repo.get("mode") == "paused" and not force:
        raise RuntimeError(f"Repo '{repo_id}' is currently paused. Pass --force to override or resume it first.")

    repo_root = Path(str(repo["local_path"])).expanduser().resolve()
    sp = Path(spec_path).expanduser()
    abs_sp = sp.resolve() if sp.is_absolute() else (repo_root / sp).resolve()
    if not abs_sp.is_file():
        raise FileNotFoundError(f"Specification file not found: {abs_sp}")
    try:
        rel_sp = str(abs_sp.relative_to(repo_root)).replace("\\", "/")
    except ValueError:
        rel_sp = str(abs_sp)

    content_hash = (
        git_get_blob_sha(repo_root, "HEAD", rel_sp)
        or hashlib.sha256(abs_sp.read_bytes()).hexdigest()[:16]
    )

    sig = {
        "signal_id": f"human-spec:{repo_id}:{rel_sp}@{content_hash[:12]}",
        "repo_id": repo_id,
        "source_type": "human-spec",
        "priority_tier": 1,
        "priority_subrank": 1,
        "summary": f"Run spec {rel_sp} ({repo_id})",
        "raw_evidence_paths": [rel_sp],
        "metadata": {
            "spec_path": rel_sp,
            "spec_content_hash": content_hash,
            "forced": bool(force),
        },
        "discovered_at": _utc_now_iso(),
    }

    lock_handle = acquire_exclusive_pid_lock(
        eff_paths.afk_lock_path,
        mode="run-spec",
        metadata={"repo_id": repo_id, "spec_path": rel_sp},
        logger=logger,
    )
    try:
        return execute_turn_for_signal(
            signal=sig,
            repo=repo,
            repos=repos,
            settings=settings,
            afk_state=load_afk_state(eff_paths.afk_state_path),
            max_polish_rounds=max_polish_rounds,
            dry_run=dry_run,
            active_session=active_session,
            cancel_event=cancel_event,
            task_runner=task_runner,
            paths=eff_paths,
            rsi_paths=eff_rsi,
            env=env,
            logger=logger,
        )
    finally:
        lock_handle.release()


def drain_afk_queue(
    *,
    target_repo_id: Optional[str] = None,
    max_tasks: int = 10,
    max_polish_rounds: Optional[int] = None,
    dry_run: bool = False,
    wait_for_human: bool = False,
    timeout_sec: Optional[float] = None,
    active_session: Any = None,
    cancel_event: Optional[threading.Event] = None,
    task_runner: Any = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Acquires exclusive `afk.lock` and drains queued/discovered work sequentially until done."""
    del wait_for_human
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=env))
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    t0 = time.monotonic()
    deadline = (t0 + float(timeout_sec)) if (timeout_sec and float(timeout_sec) > 0) else None

    lock_handle = acquire_exclusive_pid_lock(
        eff_paths.afk_lock_path,
        mode="drain",
        metadata={"target_repo_id": target_repo_id, "max_tasks": max_tasks},
        logger=logger,
    )
    results: List[Dict[str, Any]] = []
    stop_reason = "queue_empty"
    try:
        for _ in range(max(1, int(max_tasks))):
            if cancel_event is not None and cancel_event.is_set():
                stop_reason = "cancelled"
                break
            if deadline is not None and time.monotonic() >= deadline:
                stop_reason = "timeout"
                break
            res = run_afk_cycle(
                target_repo_id=target_repo_id,
                max_polish_rounds=max_polish_rounds,
                dry_run=dry_run,
                active_session=active_session,
                cancel_event=cancel_event,
                task_runner=task_runner,
                paths=eff_paths,
                rsi_paths=eff_rsi,
                env=env,
                logger=logger,
            )
            st = str(res.get("status") or "")
            if st in ("no_work", "paused", "quota_paused", "disk_low"):
                stop_reason = st
                break
            results.append(res)
            if st == "queued":
                stop_reason = "provider_queued"
                break
        else:
            stop_reason = "max_tasks_reached"
    finally:
        lock_handle.release()

    return {
        "ok": True,
        "tasks_completed": len(results),
        "results": results,
        "stop_reason": stop_reason,
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }


def stop_afk_daemon(
    timeout_sec: float = 15.0,
    *,
    paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Stops the AFK daemon + webhook + isolated tunnel + factory child PGIDs in `<= 15s`.

    NEVER terminates unrelated host processes or tears down borrowed interactive warm Colab GPUs.
    """
    del logger
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    lock_info = inspect_pid_lock(eff_paths.afk_lock_path)
    daemon_doc = read_json_safe(eff_paths.daemon_status_path)
    daemon_pid = lock_info.get("pid") or (daemon_doc.get("pid") if isinstance(daemon_doc, dict) else None)
    daemon_pgid = (daemon_doc.get("pgid") if isinstance(daemon_doc, dict) else None) or daemon_pid

    was_running = bool(isinstance(daemon_pid, int) and daemon_pid > 1 and is_pid_alive(daemon_pid))
    if was_running and isinstance(daemon_pid, int):
        # Signal daemon (preferring its own PGID only if it is detached from our own process group)
        own_pgid = os.getpgrp()
        if isinstance(daemon_pgid, int) and daemon_pgid > 1 and daemon_pgid != own_pgid:
            send_signal_to_group(daemon_pgid, _signal.SIGTERM)
        else:
            try:
                os.kill(daemon_pid, _signal.SIGTERM)
            except OSError:
                pass

        grace_deadline = t0 + max(1.0, min(float(timeout_sec) - 2.0, 11.0))
        while time.monotonic() < grace_deadline and is_pid_alive(daemon_pid):
            time.sleep(0.08)

        if is_pid_alive(daemon_pid):
            if isinstance(daemon_pgid, int) and daemon_pgid > 1 and daemon_pgid != own_pgid:
                send_signal_to_group(daemon_pgid, _signal.SIGKILL)
            else:
                try:
                    os.kill(daemon_pid, _signal.SIGKILL)
                except OSError:
                    pass
            hard_deadline = t0 + max(1.5, float(timeout_sec))
            while time.monotonic() < hard_deadline and is_pid_alive(daemon_pid):
                time.sleep(0.05)

    # Sweep ONLY factory-owned child PGIDs tracked in `afk-runtime-pids.json`
    sweep = cleanup_orphaned_processes(only_dead_owners=False, paths=eff_paths, grace_sec=2.0)
    release_shared_colab_endpoint_managers()

    # Remove stale lock file if daemon is confirmed gone
    if not (isinstance(daemon_pid, int) and daemon_pid > 1 and is_pid_alive(daemon_pid)):
        try:
            eff_paths.afk_lock_path.unlink(missing_ok=True)
        except OSError:
            pass

    ensure_afk_layout(eff_paths)
    write_atomic_json(
        eff_paths.daemon_status_path,
        {
            "state": "off",
            "pid": None,
            "pgid": None,
            "stopped_at": _utc_now_iso(),
            "last_pid": daemon_pid,
        },
        fsync_dir=False,
        mode=0o600,
    )

    stopped = not (isinstance(daemon_pid, int) and daemon_pid > 1 and is_pid_alive(daemon_pid))
    return {
        "ok": stopped,
        "stopped": stopped,
        "was_running": was_running,
        "pid": daemon_pid,
        "reaped_pgids": sweep.get("reaped_pgids") or [],
        "elapsed_sec": round(time.monotonic() - t0, 3),
    }


def collect_afk_status_snapshot(
    *,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Fast (`< 1.0s`, `0` LLM calls, `0` Colab boots, `0` Colab probes in pure `'agy'`) status snapshot."""
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    settings, repos_doc = ensure_default_afk_configs(eff_paths)
    repos = list(repos_doc.get("repos") or [])
    state = load_afk_state(eff_paths.afk_state_path)
    lock_info = inspect_pid_lock(eff_paths.afk_lock_path)
    daemon_doc = read_json_safe(eff_paths.daemon_status_path)
    if not isinstance(daemon_doc, dict):
        daemon_doc = {"state": "on" if lock_info["alive"] else "off", "pid": lock_info.get("pid")}

    eff_prov = resolve_effective_provider_config(settings)
    live_colab = collect_live_colab_status_summary(settings, repos, env=env)
    queue_sum = EventQueue(
        queue_path=eff_paths.event_queue_path,
        state_path=eff_paths.afk_state_path,
    ).get_summary()
    open_qs = get_open_human_questions(load_human_questions_store(eff_paths.human_questions_path))
    open_sugs = get_open_suggestions(load_suggestions_store(eff_paths.suggestions_path))
    sched = get_launchd_drain_schedule_status(paths=eff_paths)
    auth_sum = get_afk_auth_status_summary(env=env, paths=eff_paths)

    # RSI local file stats (zero LLM, zero network)
    wm = load_watermark(paths=eff_rsi)["raw"]
    rsi_stats = get_unreviewed_failure_stats(paths=eff_rsi)
    qq = load_quota_queue(paths=eff_rsi)
    qq_items = list(qq.get("pending_items") or ())
    active_qq_count = sum(
        1
        for it in qq_items
        if isinstance(it, Mapping)
        and str(it.get("status") or "").lower() != "expired"
        and int(it.get("attempts") or 0) < int(it.get("max_attempts") or MAX_QUOTA_QUEUE_ATTEMPTS)
    )
    expired_qq_count = len(qq_items) - active_qq_count
    provider_outages = get_all_provider_outages(only_active=True, paths=eff_rsi)
    agy_cache = read_persisted_agy_usage_cache(paths=eff_paths)

    tracked_pids = [
        int(r["pid"])
        for r in load_runtime_pgids(eff_paths.afk_runtime_pids_path)
        if isinstance(r, Mapping) and isinstance(r.get("pid"), int) and r["pid"] > 1
    ]
    if lock_info.get("alive") and isinstance(lock_info.get("pid"), int):
        tracked_pids.append(int(lock_info["pid"]))
    rss_mib = sample_process_rss_mib_by_pids(tracked_pids)

    return {
        "ok": True,
        "afk_home": str(eff_paths.afk_home),
        "rsi_home": str(eff_rsi.rsi_home),
        "daemon": {**lock_info, **daemon_doc, "alive": bool(lock_info.get("alive")), "rss_mib": rss_mib},
        "paused": bool(state.get("factory_paused")),
        "active_turn": state.get("active_turn"),
        "provider": eff_prov,
        "provider_outages": provider_outages,
        "live_colab": live_colab,
        "agy_usage_cache": agy_cache,
        "auth": auth_sum,
        "repos": [
            {
                "id": r.get("id"),
                "mode": r.get("mode"),
                "github_slug": r.get("github_slug"),
                "interface_type": r.get("interface_type"),
                "provider": r.get("provider"),
                "max_agents": r.get("max_agents"),
            }
            for r in repos
        ],
        "queue": {"depth": queue_sum["depth"], "by_kind": queue_sum["by_kind"]},
        "open_questions_count": len(open_qs),
        "open_suggestions_count": len(open_sugs),
        "preserved_work_by_repo": state.get("preserved_work_by_repo") or {},
        "schedule": sched,
        "rsi": {
            "scored_count": len(wm.get("scored_ids") or ()),
            "unreviewed_failed_sessions": rsi_stats["distinct_failed_sessions"],
            "unreviewed_turn_failures": rsi_stats["unreviewed_turn_failure_count"],
            "unreviewed_infra_outages": rsi_stats["unreviewed_infra_outage_count"],
            "unreviewed_human_feedback": rsi_stats["unreviewed_human_feedback_count"],
            "quota_queue_pending": active_qq_count,
            "quota_queue_expired": expired_qq_count,
        },
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }


def run_afk_preflight(
    *,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    check_network: bool = False,
) -> Dict[str, Any]:
    """Read-only preflight validating configs, 0600 perms, disk, all 26 prompts, Playwright, and providers (`< 1s` local)."""
    del rsi_paths
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    checks: List[Dict[str, Any]] = []
    ok = True

    settings: Optional[Dict[str, Any]] = None
    repos: List[Dict[str, Any]] = []
    try:
        s_res = load_and_validate_settings(eff_paths.settings_path, create_if_missing=True, paths=eff_paths)
        settings = s_res["settings"]
        r_res = load_and_validate_repos(
            eff_paths.repos_path, check_paths_exist=False, create_if_missing=True, paths=eff_paths
        )
        repos = list(r_res.get("repos") or [])
        checks.append({"name": "config_schema", "ok": True, "detail": "settings.json and repos.json valid"})
    except SchemaValidationError as exc:
        ok = False
        checks.append({"name": "config_schema", "ok": False, "detail": redact_text(str(exc))})

    # 1. Bundled 26 prompts verification (8 control-plane + 18 Sandcastle roles)
    missing_prompts: List[str] = []
    for name in _CONTROL_PLANE_PROMPT_NAMES:
        if not (eff_paths.control_plane_prompts_dir / name).is_file():
            missing_prompts.append(f"control-plane/{name}")
    for role in AFK_ALLOWED_ROLES:
        if not (eff_paths.role_prompts_dir / f"{role}.md").is_file():
            missing_prompts.append(f"roles/{role}.md")
    prompts_ok = len(missing_prompts) == 0
    checks.append(
        {
            "name": "bundled_prompts_26",
            "ok": prompts_ok,
            "detail": "all 26 bundled AFK prompts present (8 control-plane + 18 Sandcastle roles)"
            if prompts_ok
            else f"missing prompts: {', '.join(missing_prompts)}",
        }
    )
    if not prompts_ok:
        ok = False

    # 2. 0600 file permissions check
    bad_perms: List[str] = []
    for fp in (eff_paths.env_file, eff_paths.settings_path, eff_paths.repos_path):
        if fp.is_file():
            mode = stat.S_IMODE(fp.stat().st_mode)
            if mode & 0o077:
                bad_perms.append(f"{fp.name}={oct(mode)}")
    checks.append(
        {
            "name": "file_permissions_0600",
            "ok": len(bad_perms) == 0,
            "detail": "all present config/secret files are 0600" if not bad_perms else f"overly permissive: {', '.join(bad_perms)}",
        }
    )
    if bad_perms:
        ok = False

    # 3. Disk headroom
    min_free = float(((settings or {}).get("retention") or {}).get("min_free_disk_gib") or 10.0)
    try:
        usage = shutil.disk_usage(eff_paths.afk_home if eff_paths.afk_home.exists() else Path.home())
        free_gib = usage.free / (1024**3)
        disk_ok = free_gib >= min_free
        checks.append({"name": "disk_headroom", "ok": disk_ok, "detail": f"{free_gib:.1f} GiB free (min {min_free:.1f} GiB)"})
        if not disk_ok:
            ok = False
    except OSError as exc:
        checks.append({"name": "disk_headroom", "ok": False, "detail": str(exc)})

    # 4. Provider readiness (strict 0 Colab probe in pure `"agy"` mode)
    if settings is not None:
        eff_prov = resolve_effective_provider_config(settings)
        pure_agy = is_pure_agy_configuration(settings, repos)
        colab_sum = None if pure_agy else collect_live_colab_status_summary(settings, repos, env=env)
        checks.append(
            {
                "name": "provider_policy",
                "ok": True,
                "detail": (
                    f"mode={eff_prov['provider_mode']}, model={eff_prov['platodoom_model']}, "
                    f"failover={eff_prov['failover_policy']}, warm_colab="
                    f"{'skipped (pure agy)' if pure_agy else (colab_sum or {}).get('active_session_count', 0)}"
                ),
            }
        )

    # 5. Playwright + ffmpeg readiness (required ONLY when active GUI repos are enrolled)
    has_gui_repo = any(
        isinstance(r, Mapping) and r.get("mode") != "paused" and str(r.get("interface_type") or "").lower() == "gui"
        for r in repos
    )
    if has_gui_repo:
        pw_rt = detect_playwright_runtime(env=env)
        gui_ok = bool(pw_rt["available"])
        checks.append({"name": "gui_browser_runtime", "ok": gui_ok, "detail": pw_rt["detail"]})
        if not gui_ok:
            ok = False
    else:
        checks.append({"name": "gui_browser_runtime", "ok": True, "detail": "no active GUI repos enrolled (not required)"})

    # 6. Telegram config
    if settings is not None:
        creds = resolve_telegram_credentials(settings, env=env, paths=eff_paths)
        if not creds["enabled"]:
            checks.append({"name": "telegram", "ok": True, "detail": "disabled (optional)"})
        elif not creds["token"] or not creds["chat_id"]:
            ok = False
            checks.append({"name": "telegram", "ok": False, "detail": "enabled in settings.json but missing token or chat_id"})
        else:
            is_loopback = creds["api_base_url"].startswith(("http://127.0.0.1", "http://localhost"))
            if check_network or is_loopback:
                try:
                    me = verify_telegram_bot(creds["token"], api_base_url=creds["api_base_url"], timeout_sec=1.5)
                    checks.append({"name": "telegram", "ok": True, "detail": f"reachable (@{me.get('username')})"})
                except Exception as exc:
                    ok = False
                    checks.append({"name": "telegram", "ok": False, "detail": redact_text(str(exc))})
            else:
                checks.append({"name": "telegram", "ok": True, "detail": "configured (pass --check-network to probe getMe)"})

    # 7. Tunnel & GitHub CLI
    if settings is not None:
        tun = settings.get("tunnel") or {}
        if not tun.get("zone_domain"):
            checks.append({"name": "webhook_tunnel", "ok": True, "detail": "unconfigured (Telegram + local watchers mode)"})
        else:
            cf_ok = bool(eff_paths.cloudflared_bin)
            checks.append({"name": "webhook_tunnel", "ok": cf_ok, "detail": f"configured ({tun.get('webhook_hostname')}, cloudflared={'found' if cf_ok else 'missing'})"})
            if not cf_ok:
                ok = False

    has_remote = any(bool(r.get("github_slug")) for r in repos)
    if has_remote or check_network:
        gh_st = check_gh_auth_detailed(gh_bin=eff_paths.gh_bin, timeout_sec=1.5)
        checks.append(
            {
                "name": "github_cli",
                "ok": bool(gh_st["ok"]) if has_remote else True,
                "detail": f"authenticated as {gh_st['username']}" if gh_st["ok"] else "unauthenticated (local-only mode still supported)",
            }
        )
        if has_remote and not gh_st["ok"]:
            ok = False
    else:
        checks.append({"name": "github_cli", "ok": True, "detail": "no remote GitHub repos enrolled (skipped)"})

    return {
        "ok": ok,
        "afk_home": str(eff_paths.afk_home),
        "checks": checks,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }


# =========================================================================
# Part 2 CLI Handlers Registered Lazily Into `platodoom/afk/cli.py`
# =========================================================================


def _pop_flag(args: List[str], flag: str) -> Optional[str]:
    for i, tok in enumerate(args):
        if tok == flag and i + 1 < len(args):
            val = args[i + 1]
            del args[i : i + 2]
            return val
        if tok.startswith(f"{flag}="):
            val = tok.split("=", 1)[1]
            del args[i]
            return val
    return None


def _pop_bool(args: List[str], flag: str) -> bool:
    if flag in args:
        args.remove(flag)
        return True
    return False


def handle_afk_off_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    del active_session
    as_json = _pop_bool(args, "--json")
    to_s = _pop_flag(args, "--timeout")
    timeout = float(to_s) if to_s else 15.0
    res = stop_afk_daemon(timeout_sec=timeout, paths=paths, env=env)
    if as_json:
        output_fn(redact_text(json.dumps(res, indent=2)))
    else:
        if not res["was_running"]:
            output_fn(f"PlatoDoom AFK Factory was already stopped (reaped {len(res['reaped_pgids'])} orphan PGID(s)).")
        else:
            output_fn(
                f"✓ Stopped PlatoDoom AFK Factory (pid={res['pid']}, reaped={len(res['reaped_pgids'])} PGID(s), {res['elapsed_sec']}s)"
            )
    return 0 if res["ok"] else 1


def handle_afk_status_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    del active_session
    as_json = _pop_bool(args, "--json")
    snap = collect_afk_status_snapshot(paths=paths, env=env)
    if as_json:
        output_fn(redact_text(json.dumps(snap, indent=2)))
    else:
        state_lbl = "PAUSED" if snap["paused"] else ("RUNNING" if snap["daemon"].get("alive") else "STANDBY")
        eff = snap["provider"]
        lc = snap["live_colab"]
        auth = snap["auth"]
        rsi = snap["rsi"]
        lines = [
            f"PlatoDoom AFK Factory Status: {state_lbl}",
            f"  AFK Home     : {snap['afk_home']}",
            f"  Daemon       : pid={snap['daemon'].get('pid') or 'none'} | rss={snap['daemon'].get('rss_mib', 0.0)} MiB",
            f"  Provider     : {eff['provider_mode']} (model={eff['platodoom_model']}, failover={eff['failover_policy']})",
            f"  Colab Warm   : {lc['active_session_count'] if lc is not None else 'skipped (pure agy)'}",
            *_format_provider_outage_status_lines(snap.get("provider_outages") or {}),
            f"  Telegram     : {'configured' if auth['telegram_configured'] else 'not configured'} ({auth['telegram_token_preview'] or 'unset'})",
            f"  Webhook      : {'configured' if auth['webhook_tunnel_configured'] else 'local-only / skipped'}",
            f"  Enrolled     : {len(snap['repos'])} repo(s) | Queue: {snap['queue']['depth']} | Q-NNN: {snap['open_questions_count']} | S-NNN: {snap['open_suggestions_count']}",
            f"  Outer RSI    : scored={rsi['scored_count']} | unreviewed_failures={rsi['unreviewed_failed_sessions']} | turn_failures={rsi['unreviewed_turn_failures']} | feedback={rsi['unreviewed_human_feedback']} | quota_q={rsi['quota_queue_pending']}",
            f"  Schedule     : {snap['schedule']['time'] if snap['schedule'].get('configured') else 'not scheduled'}",
        ]
        output_fn(redact_text("\n".join(lines)))
    return 0


def handle_afk_preflight_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    del active_session
    as_json = _pop_bool(args, "--json")
    check_net = _pop_bool(args, "--check-network")
    report = run_afk_preflight(paths=paths, env=env, check_network=check_net)
    if as_json:
        output_fn(redact_text(json.dumps(report, indent=2)))
    else:
        lines = [f"PlatoDoom AFK Preflight: {'PASS' if report['ok'] else 'FAIL'} ({report['elapsed_ms']} ms)"]
        for c in report["checks"]:
            lines.append(f"  {'✓' if c['ok'] else '✗'} {c['name']}: {c['detail']}")
        output_fn(redact_text("\n".join(lines)))
    return 0 if report["ok"] else 1


def handle_afk_run_once_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    as_json = _pop_bool(args, "--json")
    dry_run = _pop_bool(args, "--dry-run")
    repo_id = _pop_flag(args, "--repo")
    max_rounds_s = _pop_flag(args, "--max-rounds")
    max_rounds = int(max_rounds_s) if max_rounds_s and max_rounds_s.isdigit() else None
    try:
        res = run_afk_cycle(
            target_repo_id=repo_id,
            max_polish_rounds=max_rounds,
            dry_run=dry_run,
            active_session=active_session,
            paths=paths,
            env=env,
        )
        output_fn(redact_text(json.dumps(res, indent=2, default=str)) if as_json else f"run-once complete: status={res.get('status')}")
        return 0 if res.get("status") not in ("failed",) else 1
    except Exception as exc:
        msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": msg}, indent=2) if as_json else f"Error: {msg}")
        return 1


def handle_afk_drain_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    as_json = _pop_bool(args, "--json")
    dry_run = _pop_bool(args, "--dry-run")
    wait_h = _pop_bool(args, "--wait-for-human")
    repo_id = _pop_flag(args, "--repo")
    max_tasks_s = _pop_flag(args, "--max-tasks")
    max_rounds_s = _pop_flag(args, "--max-rounds")
    timeout_s = _pop_flag(args, "--timeout")
    try:
        res = drain_afk_queue(
            target_repo_id=repo_id,
            max_tasks=int(max_tasks_s) if max_tasks_s and max_tasks_s.isdigit() else 10,
            max_polish_rounds=int(max_rounds_s) if max_rounds_s and max_rounds_s.isdigit() else None,
            dry_run=dry_run,
            wait_for_human=wait_h,
            timeout_sec=float(timeout_s) if timeout_s else None,
            active_session=active_session,
            paths=paths,
            env=env,
        )
        output_fn(
            redact_text(json.dumps(res, indent=2, default=str))
            if as_json
            else f"drain complete: tasks={res['tasks_completed']} (stop_reason={res['stop_reason']})"
        )
        return 0
    except PidLockContentionError as exc:
        msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": msg, "holder_pid": exc.holder_pid}, indent=2) if as_json else f"Error: {msg}")
        return 1
    except Exception as exc:
        msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": msg}, indent=2) if as_json else f"Error: {msg}")
        return 1


def handle_afk_run_spec_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    as_json = _pop_bool(args, "--json")
    dry_run = _pop_bool(args, "--dry-run")
    force = _pop_bool(args, "--force")
    repo_id = _pop_flag(args, "--repo")
    max_rounds_s = _pop_flag(args, "--max-rounds")
    max_rounds = int(max_rounds_s) if max_rounds_s and max_rounds_s.isdigit() else None
    if not repo_id or not args:
        output_fn("Usage: platodoom afk run-spec --repo <repo-id> <spec-path> [--max-rounds N] [--force] [--dry-run] [--json]")
        return 2
    spec_path = args[0]
    try:
        res = run_single_spec_turn(
            repo_id,
            spec_path,
            max_polish_rounds=max_rounds,
            force=force,
            dry_run=dry_run,
            active_session=active_session,
            paths=paths,
            env=env,
        )
        output_fn(
            redact_text(json.dumps(res, indent=2, default=str))
            if as_json
            else f"run-spec complete: status={res.get('status')} (turn_id={res.get('turn_id')})"
        )
        return 0 if res.get("status") not in ("failed", "blocked") else 1
    except Exception as exc:
        msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": msg}, indent=2) if as_json else f"Error: {msg}")
        return 1
