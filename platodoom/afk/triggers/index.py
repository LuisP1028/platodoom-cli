"""Unified trigger scanner orchestrator (`scan_all_repos`) and fair P1/P2 work selector."""

from __future__ import annotations

import datetime as _dt
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.state import MAX_FLAKE_LOG_ENTRIES, update_afk_state
from platodoom.afk.triggers.exploratory_qa_scheduler import scan_exploratory_qa_trigger
from platodoom.afk.triggers.github_scanner import scan_github_triggers_batch
from platodoom.afk.triggers.goals_scanner import scan_goals_trigger
from platodoom.afk.triggers.live_error_scanner import (
    scan_github_actions_failures,
    scan_live_urls_with_shared_browser,
    scan_mac_server_logs,
)
from platodoom.afk.triggers.manual_queue_scanner import scan_manual_queue_trigger
from platodoom.afk.triggers.specs_scanner import scan_specs_trigger

REPO_SCAN_CONCURRENCY = 4


def _utc_now_iso(now_ms: Optional[float] = None) -> str:
    ts = (now_ms / 1000.0) if now_ms is not None else time.time()
    return _dt.datetime.fromtimestamp(ts, tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_ts_ms(raw: Any) -> Optional[float]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(s).timestamp() * 1000.0
    except ValueError:
        return None


def is_repo_within_rate_window(
    repo_id: str,
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    now_ms: float,
) -> bool:
    limits = settings.get("limits") if isinstance(settings.get("limits"), Mapping) else {}
    max_runs = limits.get("max_runs_per_repo_per_window")
    window_hours = limits.get("window_hours")
    if not isinstance(max_runs, int) or max_runs <= 0:
        return True
    if not isinstance(window_hours, (int, float)) or window_hours <= 0:
        return True
    cutoff = now_ms - float(window_hours) * 3_600_000.0
    timestamps = (state.get("run_timestamps_by_repo") or {}).get(repo_id) or []
    recent = sum(1 for ts in timestamps if (ms := _parse_ts_ms(ts)) is not None and ms >= cutoff)
    return recent < max_runs


def scan_all_repos(
    repos: Sequence[Mapping[str, Any]],
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    logger: Any = None,
    now_ms: Optional[float] = None,
    skip_live_urls: bool = False,
    include_proactive_qa: bool = True,
    proactivity_allowed: bool = True,
    live_url_probe_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    persist_state: bool = True,
    state_path: Optional[Path | str] = None,
    questions_path: Optional[Path | str] = None,
    paths: Optional[AfkPaths] = None,
    gh_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Runs all 6 deterministic scanners with parallel GraphQL + pool=4 and ONE atomic state flush."""
    t0 = time.monotonic()
    cur_ms = float(now_ms) if now_ms is not None else time.time() * 1000.0
    now_iso = _utc_now_iso(cur_ms)
    resolved_paths = paths or resolve_afk_paths()

    eligible = [
        r for r in (repos or ()) if isinstance(r, Mapping) and r.get("mode") in ("active", "maintenance")
    ]
    if not eligible:
        return {
            "signals": [],
            "pending_specs_by_repo": {},
            "pr_lifecycle_events": [],
            "human_feedback_events": [],
            "blocked_auto_unblocked": [],
            "open_github_issue_numbers_by_repo": {},
            "scan_duration_ms": int((time.monotonic() - t0) * 1000),
            "state": dict(state),
            "scanner_errors": [],
            "proactivity_deferred": not proactivity_allowed,
        }

    all_signals: List[Dict[str, Any]] = []
    pending_specs_by_repo: Dict[str, List[Dict[str, Any]]] = {}
    scanner_errors: List[Dict[str, Any]] = []
    log_cursor_updates: List[Dict[str, Any]] = []
    etag_updates: Dict[str, Optional[str]] = {}
    pages_updates: Dict[str, Dict[str, Any]] = {}
    handled_gha_updates: Dict[str, List[str]] = {}
    blob_cache_updates: List[tuple[str, str, Dict[str, Any]]] = []
    evidence_dir = resolved_paths.runs_dir / "scanner-evidence"

    def _scan_one_repo(repo: Mapping[str, Any]) -> List[Dict[str, Any]]:
        rid = str(repo["id"])
        repo_signals: List[Dict[str, Any]] = []

        # 1. Committed specs/
        try:
            sp = scan_specs_trigger(repo, state, now_iso=now_iso)
            repo_signals.extend(sp["signals"])
            if sp["pending_specs"]:
                pending_specs_by_repo[rid] = sp["pending_specs"]
            if sp["cache_entry"] and not sp["cached"]:
                blob_cache_updates.append((rid, "specs", sp["cache_entry"]))
        except Exception as exc:
            scanner_errors.append({"scanner": "specs", "repo_id": rid, "error": str(exc)})

        # 2. Local server logs
        try:
            lg = scan_mac_server_logs(repo, settings, state, now_iso=now_iso)
            repo_signals.extend(lg["signals"])
            log_cursor_updates.extend(lg["cursor_updates"])
        except Exception as exc:
            scanner_errors.append({"scanner": "mac-server-logs", "repo_id": rid, "error": str(exc)})

        # 3. GitHub Actions (skipped when github_slug is None)
        if repo.get("github_slug"):
            try:
                gha = scan_github_actions_failures(
                    repo, state, now_ms=cur_ms, evidence_dir=evidence_dir, gh_bin=gh_bin
                )
                repo_signals.extend(gha["signals"])
                etag_updates.update(gha["etag_updates"])
                if gha["handled_run_ids"]:
                    handled_gha_updates[rid] = gha["handled_run_ids"]
                if gha["pages_cache_update"]:
                    pages_updates[rid] = gha["pages_cache_update"]
            except Exception as exc:
                scanner_errors.append({"scanner": "github-actions", "repo_id": rid, "error": str(exc)})

        # 4. Manual queue AFK_QUEUE.md
        try:
            mq = scan_manual_queue_trigger(repo, state, now_iso=now_iso)
            repo_signals.extend(mq["signals"])
            if mq["cache_entry"] and not mq["cached"]:
                blob_cache_updates.append((rid, "manual_queue", mq["cache_entry"]))
        except Exception as exc:
            scanner_errors.append({"scanner": "manual-queue", "repo_id": rid, "error": str(exc)})

        # 5 & 6. Proactive scanners (deferred cleanly when proactivity_allowed=False)
        if proactivity_allowed:
            try:
                gl = scan_goals_trigger(repo, state, now_iso=now_iso)
                repo_signals.extend(gl["signals"])
                if gl["cache_entry"] and not gl["cached"]:
                    blob_cache_updates.append((rid, "goals", gl["cache_entry"]))
            except Exception as exc:
                scanner_errors.append({"scanner": "goals", "repo_id": rid, "error": str(exc)})

            if include_proactive_qa:
                try:
                    qa_sigs = scan_exploratory_qa_trigger(repo, settings, state, now_ms=cur_ms)
                    repo_signals.extend(qa_sigs)
                except Exception as exc:
                    scanner_errors.append({"scanner": "exploratory-qa", "repo_id": rid, "error": str(exc)})

        return repo_signals

    # Parallel phase: 1 batched GitHub GraphQL call + concurrency=4 per-repo pool
    gh_batch_res: Dict[str, Any] = {
        "signals": [],
        "pr_lifecycle_events": [],
        "human_feedback_events": [],
        "blocked_auto_unblocked": [],
        "open_github_issue_numbers_by_repo": {},
        "errors": [],
    }
    with ThreadPoolExecutor(max_workers=REPO_SCAN_CONCURRENCY + 1) as pool:
        f_gh = pool.submit(
            scan_github_triggers_batch,
            eligible,
            settings,
            state,
            now_iso=now_iso,
            gh_bin=gh_bin,
        )
        repo_futures = [pool.submit(_scan_one_repo, r) for r in eligible]

        try:
            gh_batch_res = f_gh.result()
        except Exception as exc:
            scanner_errors.append({"scanner": "github-graphql-batch", "error": str(exc)})

        for fut in repo_futures:
            all_signals.extend(fut.result())

    all_signals.extend(gh_batch_res.get("signals") or [])

    # Sequential live-URL browser probe hook (when provided by Part 2)
    live_url_res: Dict[str, Any] = {
        "signals": [],
        "probed_repo_timestamps": {},
        "flake_records": [],
    }
    if not skip_live_urls and live_url_probe_fn is not None:
        try:
            live_url_res = scan_live_urls_with_shared_browser(
                eligible,
                state,
                settings,
                now_ms=cur_ms,
                live_url_probe_fn=live_url_probe_fn,
            )
            all_signals.extend(live_url_res.get("signals") or [])
        except Exception as exc:
            scanner_errors.append({"scanner": "live-urls", "error": str(exc)})

    # Deduplicate signal_id & filter by per-repo rate window
    deduped_signals: List[Dict[str, Any]] = []
    seen_sids: Set[str] = set()
    for sig in all_signals:
        sid = str(sig.get("signal_id") or "")
        rid = str(sig.get("repo_id") or "")
        if not sid or sid in seen_sids:
            continue
        if rid and not is_repo_within_rate_window(rid, settings, state, cur_ms):
            continue
        seen_sids.add(sid)
        deduped_signals.append(sig)

    # Resolve externally unblocked Q-NNN questions
    blocked_unblocked = list(gh_batch_res.get("blocked_auto_unblocked") or [])
    if blocked_unblocked:
        from platodoom.afk.human_questions import resolve_open_questions_for_signal

        for ub in blocked_unblocked:
            tk = ub.get("task_key")
            if tk:
                try:
                    resolve_open_questions_for_signal(
                        tk,
                        status="resolved_externally",
                        reason=ub.get("human_answer") or "Unblocked on GitHub",
                        questions_path=questions_path or resolved_paths.human_questions_path,
                    )
                except Exception:
                    pass

    # Coalesce ALL scanner mutations into ONE atomic update_afk_state call!
    final_state = dict(state)
    has_mutations = bool(
        log_cursor_updates
        or etag_updates
        or pages_updates
        or handled_gha_updates
        or blob_cache_updates
        or blocked_unblocked
        or live_url_res.get("probed_repo_timestamps")
        or live_url_res.get("flake_records")
    )
    if persist_state and has_mutations:

        def _flush(draft: Dict[str, Any]) -> None:
            for cur in log_cursor_updates:
                draft["log_cursors"][cur["path"]] = {
                    "inode": cur["inode"],
                    "byte_offset": cur["byte_offset"],
                }
            for ep, etag in etag_updates.items():
                if etag:
                    draft["etag_by_endpoint"][ep] = etag
            for rid, pinfo in pages_updates.items():
                draft["pages_cache_by_repo"][rid] = pinfo
            for rid, rids in handled_gha_updates.items():
                existing = list(draft["handled_workflow_run_ids_by_repo"].get(rid) or [])
                for x in rids:
                    if x not in existing:
                        existing.append(x)
                draft["handled_workflow_run_ids_by_repo"][rid] = existing[-200:]
            for rid, kind_k, entry in blob_cache_updates:
                by_r = dict(draft["file_blob_sha_by_repo"].get(rid) or {})
                by_r[kind_k] = entry
                draft["file_blob_sha_by_repo"][rid] = by_r
            for rid, ts_val in (live_url_res.get("probed_repo_timestamps") or {}).items():
                draft["last_live_url_probe_by_repo"][rid] = ts_val
            if live_url_res.get("flake_records"):
                draft["flake_log"] = (
                    list(draft.get("flake_log") or []) + list(live_url_res["flake_records"])
                )[-MAX_FLAKE_LOG_ENTRIES:]
            for ub in blocked_unblocked:
                tk = ub.get("task_key")
                if tk:
                    prev = dict(draft["task_attempts"].get(tk) or {})
                    prev.update(
                        {
                            "count": 0,
                            "status": "active",
                            "blocked_at": None,
                            "blocked_reason": None,
                            "visited_fingerprints": [],
                            "human_unblocked": True,
                            "unblock_comment_id": ub.get("comment_id"),
                            "updated_at": now_iso,
                        }
                    )
                    draft["task_attempts"][tk] = prev

        final_state = update_afk_state(
            _flush,
            state_path=state_path or resolved_paths.afk_state_path,
        )

    return {
        "signals": deduped_signals,
        "pending_specs_by_repo": pending_specs_by_repo,
        "pr_lifecycle_events": list(gh_batch_res.get("pr_lifecycle_events") or []),
        "human_feedback_events": list(gh_batch_res.get("human_feedback_events") or []),
        "blocked_auto_unblocked": blocked_unblocked,
        "open_github_issue_numbers_by_repo": gh_batch_res.get("open_github_issue_numbers_by_repo") or {},
        "scan_duration_ms": int((time.monotonic() - t0) * 1000),
        "state": final_state,
        "scanner_errors": scanner_errors,
        "proactivity_deferred": not proactivity_allowed,
    }


def select_next_work_candidate(
    signals: Sequence[Mapping[str, Any]],
    repos: Sequence[Mapping[str, Any]],
    state: Mapping[str, Any],
    *,
    proactivity_allowed: bool = True,
) -> Dict[str, Any]:
    """Deterministic P1/P2 selector:
    - P1 reactive (with `human_unblocked` subrank 0), tie-broken by least-recently-served repo.
    - P2 proactive round-robin starting at `round_robin_index` across `active` repos ONLY when
      P1 is empty and `proactivity_allowed=True`.
    """
    repo_by_id = {str(r["id"]): r for r in (repos or ()) if isinstance(r, Mapping) and r.get("id")}
    task_attempts = state.get("task_attempts") if isinstance(state.get("task_attempts"), Mapping) else {}
    last_served = (
        state.get("last_served_at_by_repo")
        if isinstance(state.get("last_served_at_by_repo"), Mapping)
        else {}
    )

    p1: List[Dict[str, Any]] = []
    p2: List[Dict[str, Any]] = []
    skipped_blocked: List[str] = []

    for sig in signals or ():
        if not isinstance(sig, Mapping):
            continue
        sid = str(sig.get("signal_id") or "")
        rid = str(sig.get("repo_id") or "")
        repo = repo_by_id.get(rid)
        if repo is None or repo.get("mode") == "paused":
            continue
        attempt = task_attempts.get(sid) if isinstance(task_attempts, Mapping) else None
        if isinstance(attempt, Mapping):
            st = attempt.get("status")
            if st in ("blocked", "blocked-needs-human"):
                skipped_blocked.append(sid)
                continue
            if st in ("passed", "skipped", "ignored"):
                continue

        tier = int(sig.get("priority_tier") or 2)
        if tier == 1:
            p1.append(dict(sig))
        elif repo.get("mode") == "active":
            p2.append(dict(sig))

    if p1:

        def _p1_key(s: Dict[str, Any]) -> tuple:
            sid = str(s.get("signal_id") or "")
            rid = str(s.get("repo_id") or "")
            att = task_attempts.get(sid) if isinstance(task_attempts, Mapping) else None
            unblocked_rank = 0 if (isinstance(att, Mapping) and att.get("human_unblocked") is True) else 1
            subrank = int(s.get("priority_subrank") or 5)
            served_ms = _parse_ts_ms(last_served.get(rid))
            served_val = served_ms if served_ms is not None else -1.0
            return (unblocked_rank, subrank, served_val, rid, sid)

        p1.sort(key=_p1_key)
        return {
            "candidate": p1[0],
            "skipped_blocked": skipped_blocked,
            "p1_count": len(p1),
            "p2_count": len(p2),
        }

    if not p2 or not proactivity_allowed:
        return {
            "candidate": None,
            "skipped_blocked": skipped_blocked,
            "p1_count": 0,
            "p2_count": len(p2),
        }

    active_ids = [
        str(r["id"])
        for r in (repos or ())
        if isinstance(r, Mapping) and r.get("mode") == "active" and r.get("id")
    ]
    rr_idx = int(state.get("round_robin_index") or 0) % len(active_ids) if active_ids else 0
    rotated_order = active_ids[rr_idx:] + active_ids[:rr_idx]
    by_repo: Dict[str, List[Dict[str, Any]]] = {}
    for s in p2:
        by_repo.setdefault(str(s.get("repo_id") or ""), []).append(s)

    for rid in rotated_order:
        bucket = by_repo.get(rid)
        if bucket:
            bucket.sort(key=lambda s: (int(s.get("priority_subrank") or 5), str(s.get("signal_id") or "")))
            return {
                "candidate": bucket[0],
                "skipped_blocked": skipped_blocked,
                "p1_count": 0,
                "p2_count": len(p2),
            }

    return {
        "candidate": None,
        "skipped_blocked": skipped_blocked,
        "p1_count": 0,
        "p2_count": len(p2),
    }
