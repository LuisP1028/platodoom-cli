"""Automatic post-turn Outer-Loop RSI Integration (FS-023 + FS-011) under `~/.platodoom/rsi/`.

Reuses `platodoom/rsi/{extract,score,improve,state,config,agy_runner,omp_runner}` directly:
- Zero duplicate filters: calls FS-023 `run_extract_stage` with O(k) explicit turn targets
  -> native FS-011 zero-LLM filter (`0o600` filtered trace with `100%` verbatim redacted CoT
  + `0o600` redacted diff, suppressed duplicate `.sandcastle/logs/*.log`).
- Grades in **1 scorer chat per session** (`single_chat=True`) with per-session
  `CONTEXT_WINDOW_EXCEEDED` isolation (never aborts batch or AFK daemon).
- Signal-only self-improvement wiring ALL 4 conditions (zero dead keys, `0` runs on clean passes):
  1. `trigger_on_failed_or_blocked_turn` & `unreviewed_turn_failure_count >= 1`,
  2. explicit `/rsi` (`slash_rsi` / `telegram_rsi`),
  3. `trigger_on_human_pr_feedback` & automatic PR feedback / Judge calibration,
  4. scored failures exceeding `failed_run_threshold` OR oldest failure `>= max_failure_age_days`.
- Zero writes into legacy `~/.rsi/` or external repositories.
"""

from __future__ import annotations

import os
from pathlib import Path
import threading
import time
from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.llm_runner import get_shared_colab_endpoint_manager
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths
from platodoom.afk.provider_status import resolve_effective_provider_config
from platodoom.rsi.agy_runner import query_agy_usage_json
from platodoom.rsi.config import RsiPaths, resolve_rsi_paths
from platodoom.rsi.extract import run_extract_stage
from platodoom.rsi.fs_utils import generate_run_id, read_json_safe, write_atomic_json
from platodoom.rsi.improve import run_improve_stage
from platodoom.rsi.score import run_score_stage
from platodoom.rsi.state import (
    MAX_QUOTA_QUEUE_ATTEMPTS,
    classify_turn_failure_infra,
    dequeue_quota_work,
    enqueue_quota_work,
    get_due_quota_work,
    get_unreviewed_failure_stats,
    is_provider_in_cooldown,
    load_last_improve_run,
    load_quota_queue,
    record_human_feedback_event_result,
    record_improve_run,
    record_provider_cooldown,
    record_quota_work_attempt_failure,
    record_turn_failure_event,
)

_USAGE_CACHE_LOCK = threading.Lock()
_IN_MEM_AGY_USAGE_CACHE: Optional[Dict[str, Any]] = None
_AGY_CACHE_TTL_SEC = 180.0


def read_persisted_agy_usage_cache(paths: Optional[AfkPaths] = None) -> Optional[Dict[str, Any]]:
    """Zero-network `< 1ms` reader for `platodoom afk status`."""
    resolved = paths or resolve_afk_paths()
    loaded = read_json_safe(resolved.agy_usage_cache_path)
    return dict(loaded) if isinstance(loaded, dict) else None


def reset_agy_usage_cache() -> None:
    global _IN_MEM_AGY_USAGE_CACHE
    with _USAGE_CACHE_LOCK:
        _IN_MEM_AGY_USAGE_CACHE = None


def should_trigger_rsi_for_feedback_event(
    event: Mapping[str, Any],
    settings: Optional[Mapping[str, Any]],
) -> bool:
    """Explicit `/rsi` always triggers; automatic PR feedback respects `settings.rsi.trigger_on_human_pr_feedback`."""
    src = str(event.get("source") or event.get("trigger") or "").strip().lower()
    if src in ("slash_rsi", "telegram_rsi", "explicit_rsi", "/rsi"):
        return True
    rsi_cfg = (
        settings.get("rsi")
        if isinstance(settings, Mapping) and isinstance(settings.get("rsi"), Mapping)
        else {}
    )
    return bool(rsi_cfg.get("trigger_on_human_pr_feedback", True))


def check_agy_quota_reserve(
    settings: Optional[Mapping[str, Any]],
    *,
    repo: Optional[Mapping[str, Any]] = None,
    logger: Any = None,
    cancel_event: Optional[threading.Event] = None,
    bypass_cache: bool = False,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Checks provider cooldowns and (ONLY in AGY/hybrid scope) `agy usage --json` reserve floor."""
    del logger
    eff_afk = paths or resolve_afk_paths(env=env)
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    eff_prov = resolve_effective_provider_config(settings, repo)
    limits = (
        settings.get("limits")
        if isinstance(settings, Mapping) and isinstance(settings.get("limits"), Mapping)
        else {}
    )
    reserve_pct = float(limits.get("agy_quota_reserve_percent", 15.0))

    # In `platodoom-colab` mode: NEVER probe `agy usage --json` (0 AGY calls)
    if eff_prov["provider_mode"] == "platodoom-colab":
        cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)
        blocked = bool(cd["in_cooldown"] or cd["circuit_breaker_tripped"])
        return {
            "exhausted": blocked,
            "reserve_reached": blocked,
            "provider": "platodoom-colab",
            "remaining_percent": 0.0 if blocked else 100.0,
            "reserve_percent": reserve_pct,
            "reset_at_iso": cd.get("reset_at_iso"),
            "next_retry_at": cd.get("next_retry_at"),
            "wait_sec": cd.get("wait_sec", 0.0),
            "reason": cd.get("reason") if blocked else None,
            "reason_code": cd.get("reason_code") if blocked else None,
            "circuit_open": bool(cd.get("circuit_breaker_tripped")),
            "agy_skipped": True,
        }

    # Check local AGY cooldown first
    agy_cd = is_provider_in_cooldown("agy-gemini", paths=eff_rsi)
    if agy_cd["blocked"]:
        return {
            "exhausted": True,
            "reserve_reached": True,
            "provider": "agy-gemini",
            "remaining_percent": 0.0,
            "reserve_percent": reserve_pct,
            "reset_at_iso": agy_cd.get("reset_at_iso"),
            "next_retry_at": agy_cd.get("next_retry_at"),
            "wait_sec": agy_cd.get("wait_sec", 0.0),
            "reason": agy_cd.get("reason") or "agy_cooldown",
            "reason_code": agy_cd.get("reason_code") or "AGY_QUOTA_EXHAUSTED",
            "circuit_open": bool(agy_cd.get("circuit_breaker_tripped")),
            "agy_skipped": False,
        }

    global _IN_MEM_AGY_USAGE_CACHE
    usage_doc: Optional[Dict[str, Any]] = None
    now = time.monotonic()
    with _USAGE_CACHE_LOCK:
        if (
            not bypass_cache
            and isinstance(_IN_MEM_AGY_USAGE_CACHE, dict)
            and (now - float(_IN_MEM_AGY_USAGE_CACHE.get("_cached_mono", 0.0))) < _AGY_CACHE_TTL_SEC
        ):
            usage_doc = dict(_IN_MEM_AGY_USAGE_CACHE)

    if usage_doc is None:
        queried = query_agy_usage_json(cancel_event=cancel_event, paths=eff_rsi, env=env)
        if isinstance(queried, dict):
            usage_doc = dict(queried)
            usage_doc["_cached_mono"] = now
            with _USAGE_CACHE_LOCK:
                _IN_MEM_AGY_USAGE_CACHE = dict(usage_doc)
            try:
                ensure_afk_layout(eff_afk)
                persist_doc = {k: v for k, v in usage_doc.items() if not k.startswith("_")}
                write_atomic_json(eff_afk.agy_usage_cache_path, persist_doc, fsync_dir=False, mode=0o600)
            except OSError:
                pass

    if not usage_doc:
        return {
            "exhausted": False,
            "reserve_reached": False,
            "provider": "agy-gemini",
            "remaining_percent": 100.0,
            "reserve_percent": reserve_pct,
            "reset_at_iso": None,
            "next_retry_at": None,
            "wait_sec": 0.0,
            "reason": None,
            "reason_code": None,
            "circuit_open": False,
            "agy_skipped": False,
        }

    bucket = (usage_doc.get("by_quota_bucket") or {}).get("agy-gemini") or {}
    min_frac = float(bucket.get("min_remaining_fraction", 1.0))
    rem_pct = round(min_frac * 100.0, 2)
    exhausted = bool(bucket.get("exhausted")) or rem_pct <= 0.0
    reserve_hit = exhausted or (rem_pct <= reserve_pct)
    return {
        "exhausted": exhausted,
        "reserve_reached": reserve_hit,
        "provider": "agy-gemini",
        "remaining_percent": rem_pct,
        "reserve_percent": reserve_pct,
        "reset_at_iso": bucket.get("reset_at_iso"),
        "next_retry_at": bucket.get("reset_at_iso"),
        "wait_sec": 0.0,
        "reason": f"agy remaining {rem_pct:.1f}% <= reserve {reserve_pct:.1f}%" if reserve_hit else None,
        "reason_code": "AGY_QUOTA_EXHAUSTED" if reserve_hit else None,
        "circuit_open": False,
        "agy_skipped": False,
    }


def _resolve_rsi_fleet_and_model(
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    eff = resolve_effective_provider_config(settings, repo)
    mode = eff["provider_mode"]
    providers = (
        settings.get("providers")
        if isinstance(settings, Mapping) and isinstance(settings.get("providers"), Mapping)
        else {}
    )
    scorer_model = str(providers.get("rsi_scorer_model") or eff["platodoom_model"] or "active")
    improver_model = str(providers.get("rsi_improver_model") or eff["platodoom_model"] or "active")
    if mode == "agy":
        fleet = "agy"
    elif mode == "hybrid":
        fleet = "colab-agy"
    else:
        fleet = "colab"
    return {
        "fleet": fleet,
        "provider_mode": mode,
        "failover_policy": eff["failover_policy"],
        "platodoom_model": eff["platodoom_model"],
        "scorer_model": scorer_model,
        "improver_model": improver_model,
    }


def evaluate_and_maybe_run_improve(
    *,
    settings: Mapping[str, Any],
    trigger_run_id: Optional[str] = None,
    dry_run: Optional[bool] = None,
    quiet: bool = False,
    active_session: Any = None,
    logger: Any = None,
    cancel_event: Optional[threading.Event] = None,
    rsi_paths: Optional[RsiPaths] = None,
    afk_paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    repo: Optional[Mapping[str, Any]] = None,
    enqueue_on_pause: bool = True,
) -> Dict[str, Any]:
    """Evaluates ALL 4 signal-only self-improvement conditions (0 runs on clean passes; 0 dead config keys)."""
    del quiet
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    eff_afk = afk_paths or resolve_afk_paths(env=env)
    rsi_cfg = settings.get("rsi") if isinstance(settings.get("rsi"), Mapping) else {}
    stats = get_unreviewed_failure_stats(paths=eff_rsi)

    reasons: List[str] = []

    # 1. Failed or blocked AFK turn event
    if bool(rsi_cfg.get("trigger_on_failed_or_blocked_turn", True)) and stats["unreviewed_turn_failure_count"] >= 1:
        reasons.append(f"unreviewed_turn_failures={stats['unreviewed_turn_failure_count']}")

    # 2. Explicit operator `/rsi` feedback
    explicit_hf = [
        ev
        for ev in stats["unreviewed_human_feedback_events"]
        if str(ev.get("source") or ev.get("trigger") or "").strip().lower()
        in ("slash_rsi", "telegram_rsi", "explicit_rsi", "/rsi")
    ]
    if explicit_hf:
        reasons.append(f"explicit_rsi_feedback={len(explicit_hf)}")

    # 3. Automatic human PR review / judge-disagreement feedback
    auto_pr_hf = [ev for ev in stats["unreviewed_human_feedback_events"] if ev not in explicit_hf]
    if bool(rsi_cfg.get("trigger_on_human_pr_feedback", True)) and auto_pr_hf:
        reasons.append(f"human_pr_feedback={len(auto_pr_hf)}")

    # 4. Scored failures threshold OR staleness age (zero dead keys!)
    fail_threshold = int(rsi_cfg.get("failed_run_threshold", 5))
    max_age_days = float(rsi_cfg.get("max_failure_age_days", 7.0))
    if stats["distinct_failed_sessions"] > 0 and (
        stats["distinct_failed_sessions"] >= fail_threshold
        or stats["oldest_failure_age_days"] >= max_age_days
    ):
        reasons.append(
            f"scored_failures={stats['distinct_failed_sessions']} (threshold={fail_threshold}, oldest={stats['oldest_failure_age_days']}d)"
        )

    if not reasons:
        return {
            "triggered": False,
            "reasons": [],
            "stats": stats,
            "improve_run_id": None,
            "improve_result": None,
            "quota_paused": None,
        }

    # Check quota reserve before launching self-improvement
    quota = check_agy_quota_reserve(
        settings, repo=repo, cancel_event=cancel_event, paths=eff_afk, rsi_paths=eff_rsi, env=env
    )
    if quota["reserve_reached"]:
        if enqueue_on_pause:
            enqueue_quota_work(
                {
                    "kind": "improve",
                    "provider": quota.get("provider") or "platodoom-colab",
                    "run_id": trigger_run_id or generate_run_id(),
                    "reasons": reasons,
                    "status": "deferred_waiting_for_provider",
                    "not_before_iso": quota.get("next_retry_at") or quota.get("reset_at_iso"),
                },
                increment_attempt=False,
                paths=eff_rsi,
            )
        return {
            "triggered": False,
            "reasons": reasons,
            "stats": stats,
            "improve_run_id": None,
            "improve_result": None,
            "quota_paused": quota,
            "endpoint_paused": None,
        }

    fleet_info = _resolve_rsi_fleet_and_model(settings, repo)
    imp_run_id = trigger_run_id or generate_run_id()
    eff_dry_run = bool(dry_run) if dry_run is not None else bool(rsi_cfg.get("improve_dry_run", True))

    endpoint_mgr = None
    if fleet_info["fleet"] == "colab":
        ws = Path(str(repo["local_path"])) if (repo and repo.get("local_path")) else eff_rsi.rsi_home
        endpoint_mgr = get_shared_colab_endpoint_manager(
            model_alias=fleet_info["platodoom_model"],
            workspace_dir=ws,
            settings=settings,
            active_session=active_session,
            enable_vision=False,
            env=env,
            logger=logger,
        )

    opts = SimpleNamespace(
        run_id=imp_run_id,
        fleet=fleet_info["fleet"],
        dry_run=eff_dry_run,
        wait_for_quota=False,
        per_call_timeout_sec=None,
        no_watermark=False,
    )
    score_index = {
        "run_id": imp_run_id,
        "entries": list(stats["unreviewed_failures"]),
        "human_feedback_events": list(stats["unreviewed_human_feedback_events"]),
        "turn_failure_events": list(stats["unreviewed_turn_failure_events"]),
    }
    eff_cancel = cancel_event if cancel_event is not None else threading.Event()
    imp_res = run_improve_stage(
        opts,
        score_index,
        endpoint_mgr,
        logger,
        eff_cancel,
        paths=eff_rsi,
        standalone=True,
        human_feedback_events=stats["unreviewed_human_feedback_events"],
        turn_failure_events=stats["unreviewed_turn_failure_events"],
    )

    if imp_res.get("quota_paused") or imp_res.get("endpoint_paused"):
        ep_p = imp_res.get("endpoint_paused")
        q_p = imp_res.get("quota_paused")
        prov_key = "platodoom-colab" if ep_p else str((q_p or {}).get("bucket") or "agy-gemini")
        if ep_p and not ep_p.get("cooldown_recorded"):
            eff_code = str(ep_p.get("error_code") or "COLAB_UNAVAILABLE")
            record_provider_cooldown(
                "platodoom-colab",
                reason=eff_code,
                reason_code=eff_code,
                reason_detail=str(ep_p.get("error") or ""),
                terminal_cold_boot=bool(ep_p.get("terminal_cold_boot")),
                paths=eff_rsi,
            )
        cd_now = is_provider_in_cooldown(prov_key, paths=eff_rsi)
        if enqueue_on_pause:
            enqueue_quota_work(
                {
                    "kind": "improve",
                    "provider": prov_key,
                    "run_id": imp_run_id,
                    "reasons": reasons,
                    "status": "deferred_waiting_for_provider",
                    "not_before_iso": (q_p or {}).get("reset_at") or cd_now.get("next_retry_at"),
                    "last_error": str((ep_p or {}).get("error") or (q_p or {}).get("reset_text") or "provider_paused"),
                },
                increment_attempt=True,
                paths=eff_rsi,
            )
    else:
        record_improve_run(
            {
                "run_id": imp_run_id,
                "reasons": reasons,
                "dry_run": eff_dry_run,
                "notes_path": imp_res.get("notes_path"),
                "proposals_path": imp_res.get("proposals_path"),
            },
            paths=eff_rsi,
        )

    return {
        "triggered": True,
        "reasons": reasons,
        "stats": stats,
        "improve_run_id": imp_run_id,
        "improve_result": imp_res,
        "quota_paused": imp_res.get("quota_paused"),
        "endpoint_paused": imp_res.get("endpoint_paused"),
    }


def trigger_explicit_rsi_review(
    event: Mapping[str, Any],
    settings: Mapping[str, Any],
    *,
    dry_run: Optional[bool] = None,
    active_session: Any = None,
    logger: Any = None,
    cancel_event: Optional[threading.Event] = None,
    rsi_paths: Optional[RsiPaths] = None,
    afk_paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Persists an explicit operator `/rsi` event and immediately runs signal-only self-improvement."""
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    rec = dict(event)
    rec.setdefault("source", "telegram_rsi")
    record_human_feedback_event_result(rec, paths=eff_rsi)
    return evaluate_and_maybe_run_improve(
        settings=settings,
        dry_run=dry_run,
        active_session=active_session,
        logger=logger,
        cancel_event=cancel_event,
        rsi_paths=eff_rsi,
        afk_paths=afk_paths,
        env=env,
    )


def _classify_turn_failure_event(turn_result: Mapping[str, Any], repo: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    status = str(turn_result.get("status") or "").strip().lower()
    if status in ("shipped", "completed", "no_work", "skipped", "already_satisfied", "proposed", "interrupted", "queued"):
        return None
    sat = turn_result.get("satisfaction_summary") if isinstance(turn_result.get("satisfaction_summary"), Mapping) else {}
    sat_status = str(sat.get("final_status") or "").upper()
    is_fail = status in ("failed", "blocked", "escalated", "stage_a_failed", "stage_b_failed", "judge_blocked") or sat_status in ("BLOCK", "INSUFFICIENT_EVIDENCE")
    if not is_fail:
        return None
    merged_sids: List[str] = []
    seen_sids: set[str] = set()
    for raw_sid in [*list(turn_result.get("session_ids") or ()), *list(turn_result.get("agent_conversation_ids") or ())]:
        if isinstance(raw_sid, str) and raw_sid.strip() and raw_sid.strip() not in seen_sids:
            seen_sids.add(raw_sid.strip())
            merged_sids.append(raw_sid.strip())
    rec: Dict[str, Any] = {
        "event_id": f"tfe-{turn_result.get('turn_id', 'turn')}",
        "turn_id": turn_result.get("turn_id"),
        "repo_id": repo.get("id"),
        "signal_id": turn_result.get("signal_id"),
        "failure_category": status or sat_status or "turn_failed",
        "error_code": turn_result.get("error_code"),
        "summary": str(turn_result.get("error") or turn_result.get("escalation_note") or sat.get("summary") or f"AFK turn ended with status={status}"),
        "session_ids": merged_sids,
        "judge_verdict_path": sat.get("verdict_path"),
    }
    cls = classify_turn_failure_infra(rec)
    rec["is_infra_outage"] = cls["is_infra_outage"]
    rec["has_transcripts"] = cls["has_transcripts"]
    if cls["error_code"] and not rec.get("error_code"):
        rec["error_code"] = cls["error_code"]
    if cls["outage_fingerprint"]:
        rec["outage_fingerprint"] = cls["outage_fingerprint"]
    return rec


def run_post_turn_rsi_hook(
    *,
    turn_result: Mapping[str, Any],
    repo: Mapping[str, Any],
    settings: Mapping[str, Any],
    enrolled_repos: Sequence[Mapping[str, Any]] = (),
    human_feedback_events: Sequence[Mapping[str, Any]] = (),
    dry_run: Optional[bool] = None,
    active_session: Any = None,
    logger: Any = None,
    cancel_event: Optional[threading.Event] = None,
    rsi_paths: Optional[RsiPaths] = None,
    afk_paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Automatic post-turn outer-loop RSI hook reusing FS-023 + FS-011 natively under `~/.platodoom/rsi/`."""
    del enrolled_repos
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    eff_afk = afk_paths or resolve_afk_paths(env=env)
    eff_cancel = cancel_event if cancel_event is not None else threading.Event()
    turn_id = str(turn_result.get("turn_id") or generate_run_id())
    rsi_cfg = settings.get("rsi") if isinstance(settings.get("rsi"), Mapping) else {}

    # 1. Record newly observed correlated human feedback events
    recorded_hf = 0
    for hf in human_feedback_events or ():
        if isinstance(hf, Mapping):
            res = record_human_feedback_event_result(hf, paths=eff_rsi)
            if res.get("recorded"):
                recorded_hf += 1

    # 2. Record inner-loop turn failure event ONLY on actual defect/block/failure
    recorded_tfe = False
    tfe = _classify_turn_failure_event(turn_result, repo)
    if tfe is not None:
        tfe_res = record_turn_failure_event(tfe, paths=eff_rsi)
        recorded_tfe = bool(tfe_res.get("recorded"))

    # 3. O(k) targeted FS-023 extraction + FS-011 zero-LLM filtering
    explicit_sids = list(turn_result.get("agent_conversation_ids") or ())
    explicit_logs = list(turn_result.get("log_paths") or ())
    explicit_bbs = list(turn_result.get("blackboard_log_paths") or ())
    explicit_plato_dirs = list(turn_result.get("platodoom_session_dirs") or ())
    extra_meta = dict(turn_result.get("extra_session_meta_by_id") or {})

    extracted_count = 0
    scored_count = 0
    overflow_skipped_count = 0
    quota_paused = None
    rsi_run_id = f"afk-{turn_id}"

    has_artifacts = bool(explicit_sids or explicit_logs or explicit_bbs or explicit_plato_dirs)
    if has_artifacts and bool(rsi_cfg.get("post_turn_scoring_enabled", True)):
        manifest = run_extract_stage(
            rsi_run_id,
            mode="afk-post-turn",
            force_rescore=False,
            no_watermark=False,
            logger=logger,
            cancel_event=eff_cancel,
            paths=eff_rsi,
            sources="platodoom,sandcastle,agy",
            include_recent=True,
            env=env,
            explicit_session_ids=explicit_sids,
            explicit_log_paths=explicit_logs,
            explicit_blackboard_paths=explicit_bbs,
            explicit_platodoom_session_dirs=explicit_plato_dirs,
            extra_session_meta_by_id=extra_meta,
        )
        sessions = list(manifest.get("sessions") or ())
        extracted_count = len(sessions)

        if extracted_count > 0:
            quota = check_agy_quota_reserve(
                settings, repo=repo, cancel_event=eff_cancel, paths=eff_afk, rsi_paths=eff_rsi, env=env
            )
            if quota["reserve_reached"]:
                quota_paused = quota
                enqueue_quota_work(
                    {
                        "kind": "score",
                        "provider": quota.get("provider") or "platodoom-colab",
                        "run_id": rsi_run_id,
                        "turn_id": turn_id,
                        "manifest_path": str(eff_rsi.runs_dir / rsi_run_id / "manifest.json"),
                        "status": "deferred_waiting_for_provider",
                        "not_before_iso": quota.get("next_retry_at") or quota.get("reset_at_iso"),
                    },
                    increment_attempt=False,
                    paths=eff_rsi,
                )
            else:
                fleet_info = _resolve_rsi_fleet_and_model(settings, repo)
                score_conc = max(1, int(rsi_cfg.get("post_turn_score_concurrency") or 2))
                endpoint_mgr = None
                if fleet_info["fleet"] in ("colab", "colab-agy"):
                    ws = Path(str(repo["local_path"])) if repo.get("local_path") else eff_rsi.rsi_home
                    endpoint_mgr = get_shared_colab_endpoint_manager(
                        model_alias=fleet_info["platodoom_model"],
                        workspace_dir=ws,
                        settings=settings,
                        active_session=active_session,
                        enable_vision=False,
                        env=env,
                        logger=logger,
                    )

                score_opts = SimpleNamespace(
                    run_id=rsi_run_id,
                    fleet=fleet_info["fleet"],
                    single_chat=True,
                    concurrency=score_conc,
                    agy_concurrency=score_conc,
                    failover_policy=fleet_info["failover_policy"],
                    no_watermark=False,
                    wait_for_quota=False,
                    per_call_timeout_sec=None,
                    scorers=None,
                )
                try:
                    score_res = run_score_stage(
                        score_opts,
                        manifest,
                        endpoint_mgr,
                        logger,
                        eff_cancel,
                        paths=eff_rsi,
                        env=env,
                    )
                    entries_list = list(score_res.get("entries") or ())
                    scored_sids = {
                        str(e.get("session_id"))
                        for e in entries_list
                        if isinstance(e, Mapping)
                        and e.get("session_id")
                        and str(e.get("status") or "").upper() in ("PASS", "FAIL", "NOT_APPLICABLE")
                    }
                    overflow_sids = {
                        str(e.get("session_id"))
                        for e in entries_list
                        if isinstance(e, Mapping)
                        and e.get("session_id")
                        and str(e.get("error_code") or "") == "CONTEXT_WINDOW_EXCEEDED"
                    }
                    scored_count = len(scored_sids)
                    overflow_skipped_count = len(overflow_sids)
                    if score_res.get("quota_paused") or score_res.get("endpoint_paused"):
                        quota_paused = score_res.get("quota_paused") or score_res.get("endpoint_paused")
                        ep_p = score_res.get("endpoint_paused")
                        q_p = score_res.get("quota_paused")
                        prov_key = "platodoom-colab" if ep_p else "agy-gemini"
                        cd_now = is_provider_in_cooldown(prov_key, paths=eff_rsi)
                        enqueue_quota_work(
                            {
                                "kind": "score",
                                "provider": prov_key,
                                "run_id": rsi_run_id,
                                "turn_id": turn_id,
                                "manifest_path": str(eff_rsi.runs_dir / rsi_run_id / "manifest.json"),
                                "status": "deferred_waiting_for_provider",
                                "not_before_iso": (q_p or {}).get("reset_at") or cd_now.get("next_retry_at"),
                                "last_error": str((ep_p or {}).get("error") or "provider_paused"),
                            },
                            increment_attempt=True,
                            paths=eff_rsi,
                        )
                except Exception as exc:
                    if logger is not None and hasattr(logger, "warn"):
                        logger.warn(f"[outer_loop_hook] Post-turn scoring encountered error: {exc}")

    # 4. Signal-only self-improvement evaluation (0 LLM calls on clean passes!)
    improve_eval = evaluate_and_maybe_run_improve(
        settings=settings,
        trigger_run_id=f"imp-{turn_id}",
        dry_run=dry_run,
        active_session=active_session,
        logger=logger,
        cancel_event=eff_cancel,
        rsi_paths=eff_rsi,
        afk_paths=eff_afk,
        env=env,
        repo=repo,
    )

    return {
        "turn_id": turn_id,
        "rsi_run_id": rsi_run_id,
        "extracted_count": extracted_count,
        "scored_count": scored_count,
        "overflow_skipped_count": overflow_skipped_count,
        "quota_paused": quota_paused,
        "recorded_feedback_count": recorded_hf,
        "recorded_turn_failure": recorded_tfe,
        "improve_evaluation": improve_eval,
    }


def drain_due_quota_queue(
    settings: Mapping[str, Any],
    *,
    active_session: Any = None,
    logger: Any = None,
    cancel_event: Optional[threading.Event] = None,
    rsi_paths: Optional[RsiPaths] = None,
    afk_paths: Optional[AfkPaths] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resumes due deferred scoring/improve work in `quota-queue.json` once provider cooldown expires.

    Guarantees `0` subprocess spawns and `0` attempt increments for items whose provider is in active
    cooldown or circuit-broken, and bounds real post-cooldown retries at `<= MAX_QUOTA_QUEUE_ATTEMPTS` (5).
    """
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    eff_afk = afk_paths or resolve_afk_paths(env=env)
    eff_prov_cfg = resolve_effective_provider_config(settings)
    default_provider = (
        "platodoom-colab" if eff_prov_cfg["provider_mode"] == "platodoom-colab" else "agy-gemini"
    )

    due = get_due_quota_work(paths=eff_rsi)
    drained_scoring = 0
    drained_improve = 0
    skipped_cooldown_count = 0
    completed_ids: List[str] = []

    for item in due:
        item_id = str(item.get("id") or "")
        item_prov = str(item.get("provider") or default_provider).strip() or default_provider
        cd_chk = is_provider_in_cooldown(item_prov, paths=eff_rsi)
        if cd_chk["blocked"]:
            skipped_cooldown_count += 1
            continue

        kind = str(item.get("kind") or "")
        if kind == "improve":
            res = evaluate_and_maybe_run_improve(
                settings=settings,
                trigger_run_id=str(item.get("run_id") or generate_run_id()),
                active_session=active_session,
                logger=logger,
                cancel_event=cancel_event,
                rsi_paths=eff_rsi,
                afk_paths=eff_afk,
                env=env,
                enqueue_on_pause=False,
            )
            if res.get("triggered") and (res.get("quota_paused") or res.get("endpoint_paused")):
                ep_p = res.get("endpoint_paused")
                q_p = res.get("quota_paused")
                cd_after = is_provider_in_cooldown(item_prov, paths=eff_rsi)
                record_quota_work_attempt_failure(
                    item_id,
                    reason=str((ep_p or {}).get("error") or (q_p or {}).get("reason") or "improve_paused"),
                    not_before_iso=(q_p or {}).get("reset_at") or cd_after.get("next_retry_at"),
                    max_attempts=MAX_QUOTA_QUEUE_ATTEMPTS,
                    paths=eff_rsi,
                )
            elif (not res.get("triggered")) and res.get("quota_paused"):
                # Pre-execution cooldown / quota reserve hit — leave untouched with 0 attempt increment
                skipped_cooldown_count += 1
            else:
                drained_improve += 1
                completed_ids.append(item_id)
        elif kind == "score":
            mf_path = item.get("manifest_path")
            mf = read_json_safe(mf_path) if mf_path else None
            if not isinstance(mf, dict):
                completed_ids.append(item_id)
                continue
            quota = check_agy_quota_reserve(
                settings, cancel_event=cancel_event, paths=eff_afk, rsi_paths=eff_rsi, env=env
            )
            if quota["reserve_reached"]:
                skipped_cooldown_count += 1
                continue
            fleet_info = _resolve_rsi_fleet_and_model(settings)
            ep_mgr = (
                get_shared_colab_endpoint_manager(
                    model_alias=fleet_info["platodoom_model"],
                    workspace_dir=eff_rsi.rsi_home,
                    settings=settings,
                    active_session=active_session,
                    env=env,
                    logger=logger,
                )
                if fleet_info["fleet"] in ("colab", "colab-agy")
                else None
            )
            score_opts = SimpleNamespace(
                run_id=str(item.get("run_id") or mf.get("run_id") or generate_run_id()),
                fleet=fleet_info["fleet"],
                single_chat=True,
                concurrency=max(1, int((settings.get("rsi") or {}).get("post_turn_score_concurrency") or 2)),
                agy_concurrency=2,
                failover_policy=fleet_info["failover_policy"],
                no_watermark=False,
                wait_for_quota=False,
                per_call_timeout_sec=None,
                scorers=None,
            )
            sres = run_score_stage(
                score_opts,
                mf,
                ep_mgr,
                logger,
                cancel_event or threading.Event(),
                paths=eff_rsi,
                env=env,
            )
            if sres.get("quota_paused") or sres.get("endpoint_paused"):
                ep_p = sres.get("endpoint_paused")
                q_p = sres.get("quota_paused")
                cd_after = is_provider_in_cooldown(item_prov, paths=eff_rsi)
                record_quota_work_attempt_failure(
                    item_id,
                    reason=str((ep_p or {}).get("error") or "score_paused"),
                    not_before_iso=(q_p or {}).get("reset_at") or cd_after.get("next_retry_at"),
                    max_attempts=MAX_QUOTA_QUEUE_ATTEMPTS,
                    paths=eff_rsi,
                )
            else:
                drained_scoring += 1
                completed_ids.append(item_id)

    if completed_ids:
        dequeue_quota_work(completed_ids, paths=eff_rsi)

    qq_after = load_quota_queue(paths=eff_rsi)
    all_pending = list(qq_after.get("pending_items") or ())
    active_items = [
        it
        for it in all_pending
        if str(it.get("status") or "").lower() != "expired"
        and int(it.get("attempts") or 0) < int(it.get("max_attempts") or MAX_QUOTA_QUEUE_ATTEMPTS)
    ]
    expired_count = len(all_pending) - len(active_items)
    # Also count items skipped earlier by get_due_quota_work due to provider cooldown
    for it in active_items:
        it_prov = str(it.get("provider") or default_provider).strip() or default_provider
        if is_provider_in_cooldown(it_prov, paths=eff_rsi)["blocked"]:
            skipped_cooldown_count = max(skipped_cooldown_count, 1)

    return {
        "drained_scoring": drained_scoring,
        "drained_improve": drained_improve,
        "remaining_scoring": sum(1 for r in active_items if r.get("kind") == "score"),
        "remaining_improve": sum(1 for r in active_items if r.get("kind") == "improve"),
        "skipped_cooldown_count": skipped_cooldown_count,
        "expired_count": expired_count,
    }
